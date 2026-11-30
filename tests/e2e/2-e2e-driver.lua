--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:23:49.237342
+ Revised: 	2026/11/30 22:35:37.833847
]]

--[[--
End-to-end driver, installed as a KOReader user patch by tests/e2e/run.py (never on a device). Once
the file manager is up it uses the plugin like a reader would: browse, Download and open a chapter,
wait for the next one to be fetched ahead, close it, stream another one page by page, then quits.
Each step writes "ok <step>" or "FAIL <step>: <why>" to <data dir>/e2e-result.txt; run.py checks
those lines and the requests the fake server saw.
--]]--

local DataStorage = require("datastorage")
local UIManager = require("ui/uimanager")
local lfs = require("libs/libkoreader-lfs")

local BOOKS = os.getenv("E2E_BOOKS")
local out = assert(io.open(DataStorage:getDataDir() .. "/e2e-result.txt", "w"))

local function log(line)
    out:write(line, "\n")
    out:flush()
end

local function finish()
    log("DONE")
    out:close()
    UIManager:quit()
end

-- Polls cond() every half second; then(value) once it is truthy, or a FAIL line after timeout seconds.
local function waitFor(step, cond, timeout, after)
    local started = os.time()
    local function poll()
        local ok, value = pcall(cond)
        if ok and value then return after(value) end
        if os.time() - started > timeout then
            log("FAIL " .. step .. ": " .. (ok and "timed out" or tostring(value)))
            return finish()
        end
        UIManager:scheduleIn(0.5, poll)
    end
    poll()
end

-- What is on screen, top first, for failure messages.
local function windows()
    local names = {}
    local stack = UIManager._window_stack
    for i = #stack, 1, -1 do
        local w = stack[i].widget
        table.insert(names, string.format("%s(%s)", tostring(w.name or w.title or "?"), tostring(w.text or "")))
    end
    return table.concat(names, ", ")
end

-- The topmost window that has a field (item_table for a list, buttons for a dialog).
local function topWith(field)
    local stack = UIManager._window_stack
    for i = #stack, 1, -1 do
        if stack[i].widget[field] then return stack[i].widget end
    end
    error("no window with " .. field .. " among: " .. windows())
end

local function row(text)
    local menu = topWith("item_table")
    for _, entry in ipairs(menu.item_table) do
        if entry.text == text then return entry end
    end
    error("no row " .. text .. " in " .. tostring(menu.title) .. "; windows: " .. windows())
end

local function button(text)
    for _, buttons in ipairs(topWith("buttons").buttons) do
        for _, b in ipairs(buttons) do
            if b.text == text then return b end
        end
    end
    error("no button " .. text .. "; windows: " .. windows())
end

local function plugin()
    local FileManager = require("apps/filemanager/filemanager")
    return FileManager.instance and FileManager.instance.jellyfinreader
end

local function exists(path) return lfs.attributes(path, "mode") == "file" end
local function chapter(n) return string.format("%s/Test Series - Chapter %04d.cbz", BOOKS, n) end

-- Browser: Manga > Test Series > the chapter's buttons.
local function chapterButtons(n)
    plugin():browse()
    row("Manga").callback()
    row("Test Series").callback()
    row(string.format("Test Series - Chapter %04d", n)).callback()
end

local streamChapter3

local function closeReader()
    require("apps/reader/readerui").instance:onHome()
    waitFor("back in the file manager", plugin, 20, function()
        log("ok closed the chapter")
        UIManager:scheduleIn(1, streamChapter3)
    end)
end

local function downloadChapter1()
    log("ok plugin loaded")
    local ok, err = pcall(function() chapterButtons(1); button("Download and open").callback() end)
    if not ok then
        log("FAIL browse to chapter 1: " .. tostring(err))
        return finish()
    end
    log("ok browsed to chapter 1")
    waitFor("download and open chapter 1", function()
        local reader = require("apps/reader/readerui").instance
        return reader and reader.document and reader.document.file == chapter(1)
    end, 60, function()
        log("ok chapter 1 downloaded and opened")
        waitFor("chapter 2 fetched ahead", function() return exists(chapter(2)) end, 60, function()
            log("ok chapter 2 fetched ahead")
            closeReader()
        end)
    end)
end

streamChapter3 = function()
    local ok, err = pcall(function() chapterButtons(3); button("Stream (nothing stored)").callback() end)
    if not ok then
        log("FAIL stream chapter 3: " .. tostring(err))
        return finish()
    end
    -- Closed only once drawn, as a reader would: ImageViewer's refresh needs the frame's size.
    waitFor("chapter 3 streamed", function()
        local viewer = topWith("image")
        return viewer.main_frame and viewer.main_frame.dimen and viewer
    end, 30, function(viewer)
        log("ok chapter 3 streaming")
        if exists(chapter(3)) then log("FAIL streaming stored chapter 3") end
        UIManager:close(viewer)
        UIManager:scheduleIn(5, finish) -- time for the progress to be sent
    end)
end

UIManager:scheduleIn(3, function()
    waitFor("plugin loaded", plugin, 60, downloadChapter1)
end)
