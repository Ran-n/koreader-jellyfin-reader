-- ------------------------------------------------------------------------------
--+ Authors: 	Ran# <ran.hash@proton.me>
--+ Created: 	2026/11/29 20:21:56.990682
--+ Revised: 	2026/11/29 20:21:57.095409
-- ------------------------------------------------------------------------------

--[[--
KOReader user patch (Kindle: koreader/patches/2-manga-next.lua): manga chapters on demand.

Chapters are "<Series> - Chapter NNNN.cbz" files in KOReader's home folder, fetched from the
Jellyfin OPDS catalogue chosen in manga-next/core.lua (its address and login come from opds.lua).
- Opening chapter N fetches N+1..N+ahead in the background and deletes chapters below
  N-keep_behind, so the Kindle only holds a few chapters per series.
- "Open next file" at the end of a chapter opens chapter N+1 (fetching it if needed).
- On start, wake-up and Wi-Fi connect (at most every check_interval), every series gets the
  chapters after the last one opened, as soon as the server has them.
- A chapter downloaded by hand from the OPDS catalogue is saved under its chapter file name
  (in its series folder when series_folders is on).
Settings: Tools > Manga next (saved in KOReader's settings; defaults in manga-next/core.lua).
Install: copy this file and the manga-next/ folder into koreader/patches/ on the device.
--]]--

local DataStorage = require("datastorage")
local FileManager = require("apps/filemanager/filemanager")
local InfoMessage = require("ui/widget/infomessage")
local NetworkMgr = require("ui/network/manager")
local ReaderStatus = require("apps/reader/modules/readerstatus")
local UIManager = require("ui/uimanager")
local ffiUtil = require("ffi/util")
local lfs = require("libs/libkoreader-lfs")
local logger = require("logger")
local userpatch = require("userpatch")
local util = require("util")

local module_dir = DataStorage:getPatchesDir() .. "/manga-next/"
local M = dofile(module_dir .. "core.lua")
local Settings = dofile(module_dir .. "settings.lua")(M, G_reader_settings, function()
    return G_reader_settings:readSetting("home_dir"), require("device").home_dir
end)
if not Settings.load() then
    logger.warn("manga-next: no home folder set and no manga_dir in core.lua; patch inactive")
    return
end
local Fetch = dofile(module_dir .. "fetch.lua")(M)
local Library = dofile(module_dir .. "library.lua")(M)
local CONFIG = M.CONFIG

local busy = false
local last_check = 0

local function notify(text)
    UIManager:show(InfoMessage:new{ text = text, timeout = 4 })
end

local function safely(fn, ...)
    local ok, err = pcall(fn, ...)
    if not ok then
        logger.warn("manga-next:", err)
        notify("Manga: something went wrong (details in crash.log).")
    end
end

local function isFile(path)
    return lfs.attributes(path, "mode") == "file"
end

local function chapterOf(path)
    return M.parseChapterName(select(2, util.splitFilePathName(path)))
end

local function reportResults(results, announce)
    local lines = {}
    for _, e in ipairs(results.err) do
        table.insert(lines, string.format("%s: couldn't get the next chapter (%s).", e.series, e.value))
    end
    if announce then
        for _, e in ipairs(results.ok) do
            table.insert(lines, string.format("%s: chapter %s is on the Kindle.", e.series, e.value))
        end
    end
    if #lines > 0 then notify(table.concat(lines, "\n")) end
end

-- Runs Fetch.fetchJobs(jobs) in a subprocess so reading isn't blocked; on_done(results) after.
local function fetchInBackground(jobs, on_done)
    if busy or #jobs == 0 then return end
    busy = true
    util.makePath(CONFIG.manga_dir)
    local pid = ffiUtil.runInSubProcess(function() Fetch.fetchJobs(jobs) end)
    if not pid then
        busy = false
        return notify("Manga: couldn't start the download.")
    end
    local function poll()
        if not ffiUtil.isSubProcessDone(pid) then return UIManager:scheduleIn(2, poll) end
        busy = false
        safely(on_done, Fetch.readResults())
    end
    UIManager:scheduleIn(2, poll)
end

local function onChapterOpened(file)
    local series, n = chapterOf(file)
    if not series then return end
    local chapters = Library.chaptersOf(series)
    for _, old in ipairs(M.stale(n, chapters, CONFIG.keep_behind)) do
        FileManager:deleteFile(chapters[old].path, true)
    end
    local numbers = M.wanted(n, chapters, CONFIG.ahead)
    if #numbers == 0 or not NetworkMgr:isOnline() then return end
    fetchInBackground({ { series = series, numbers = numbers } }, function(results)
        reportResults(results, false)
    end)
end

local function checkAllSeries()
    if busy or lfs.attributes(CONFIG.manga_dir, "mode") ~= "directory" or not NetworkMgr:isOnline() then return end
    last_check = os.time()
    local jobs = {}
    for _, dir in ipairs(Library.chapterFolders()) do
        for series, chapters in pairs(Library.listChapters(dir)) do
            local numbers = M.wanted(M.readingPosition(chapters), chapters, CONFIG.ahead)
            if #numbers > 0 then table.insert(jobs, { series = series, numbers = numbers }) end
        end
    end
    fetchInBackground(jobs, function(results) reportResults(results, true) end)
end

local function checkIfDue()
    if CONFIG.enabled and os.time() - last_check >= CONFIG.check_interval then checkAllSeries() end
end

local function openChapter(ui, path)
    UIManager:nextTick(function()
        require("apps/filemanager/filemanagerutil").openFile(ui, path)
    end)
end

local function openNextChapter(status, series, n)
    local path = M.seriesDir(series) .. "/" .. M.chapterFileName(series, n + 1)
    if isFile(path) then return openChapter(status.ui, path) end
    if not NetworkMgr:isOnline() then
        return notify(string.format("Chapter %d isn't on the Kindle yet. Turn on Wi-Fi to get it.", n + 1))
    end
    notify(string.format("Getting chapter %d…", n + 1))
    fetchInBackground({ { series = series, numbers = { n + 1 } } }, function(results)
        if isFile(path) then return openChapter(status.ui, path) end
        reportResults(results, false)
        if #results.err == 0 then notify(string.format("Chapter %d isn't out yet.", n + 1)) end
    end)
end

-- Hooks -------------------------------------------------------------------------------------

local function addHandler(class, name, fn)
    local original = class[name]
    class[name] = function(self, ...)
        safely(fn, self, ...)
        if original then return original(self, ...) end
    end
end

addHandler(ReaderStatus, "onReaderReady", function(self)
    local file = self.document and self.document.file
    if file and CONFIG.enabled then UIManager:scheduleIn(2, function() safely(onChapterOpened, file) end) end
end)

local original_next = ReaderStatus.onOpenNextOrPreviousFileInFolder
function ReaderStatus:onOpenNextOrPreviousFileInFolder(prev)
    local file = self.document and self.document.file
    local series, n
    if file and not prev and CONFIG.enabled then series, n = chapterOf(file) end
    if not series then return original_next(self, prev) end
    safely(openNextChapter, self, series, n)
    return true
end

local function scheduleCheck()
    UIManager:scheduleIn(5, function() safely(checkIfDue) end)
end
for _, class in ipairs({ ReaderStatus, FileManager }) do
    addHandler(class, "onResume", scheduleCheck)
    addHandler(class, "onNetworkConnected", scheduleCheck)
end

-- Jellyfin feeds readable by KOReader's catalogue (strip the byte order mark), and chapters
-- downloaded by hand from the catalogue get the chapter file name (and series folder, if on).
userpatch.registerPatchPluginFunc("opds", function()
    local OPDSBrowser = require("opdsbrowser")
    if OPDSBrowser.manga_next_patched then return end
    OPDSBrowser.manga_next_patched = true
    local original_fetch = OPDSBrowser.fetchFeed
    OPDSBrowser.fetchFeed = function(self, item_url, headers_only)
        local result = original_fetch(self, item_url, headers_only)
        if headers_only then return result end
        return M.stripBom(result)
    end
    local original_path = OPDSBrowser.getLocalDownloadPath
    OPDSBrowser.getLocalDownloadPath = function(self, filename, filetype, remote_url)
        local path = original_path(self, filename, filetype, remote_url)
        local series, n = chapterOf(path)
        if self.sync or not series or not CONFIG.enabled then return path end
        util.makePath(M.seriesDir(series))
        return M.seriesDir(series) .. "/" .. M.chapterFileName(series, n)
    end
end)

-- Tools > Manga next, in the file browser and in the reader.
local Menu = dofile(module_dir .. "menu.lua")(M, Settings, {
    catalogTitles = Fetch.catalogTitles,
    checkNow = function()
        if busy then return notify("Manga: already downloading.") end
        if not NetworkMgr:isOnline() then return notify("Manga: turn on Wi-Fi first.") end
        notify("Manga: checking for new chapters…")
        safely(checkAllSeries)
    end,
})
Menu.install()

UIManager:scheduleIn(15, function() safely(checkIfDue) end)
