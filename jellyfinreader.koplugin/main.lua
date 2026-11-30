--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:55.925073
+ Revised: 	2026/11/30 22:15:47.723974
]]

--[[--
Jellyfin reader: books, comics and manga from Jellyfin (with its Reader plugin) in KOReader.
- Tools > Jellyfin reader > Browse Jellyfin: libraries > series > items; Open, Stream or Download.
- Downloaded items: opening one fetches the next `ahead` items of its series in the background and
  deletes read ones beyond `keep_behind`; "Open next file" opens the next item (fetching it if needed).
- Streamed comics: pages come straight from Jellyfin, nothing is stored; the last page leads on
  to the next item. Streamed books are downloaded to a scratch folder and deleted on close.
- Reading progress goes to Jellyfin (queued while offline); a downloaded item opens where another
  device left it.
- On start, wake-up and Wi-Fi connect (at most every check_interval) new items are fetched.
- Once a day it asks GitHub and GitLab for a newer release and installs it when the reader agrees,
  after checking its signature (update/).
The server and login come from KOReader's OPDS catalogue for the Jellyfin (Search > OPDS catalog).
This file wires the modules together and hooks KOReader's events; the flows are in reading.lua.
--]]--

local DataStorage = require("datastorage")
local Device = require("device")
local LuaSettings = require("luasettings")
local ReaderStatus = require("apps/reader/modules/readerstatus")
local UIManager = require("ui/uimanager")
local WidgetContainer = require("ui/widget/container/widgetcontainer")
local logger = require("logger")
-- KOReader's rapidjson (C) when it ships one: a series of a thousand chapters is a big list for the
-- pure-Lua json module on an e-reader.
local json = (function()
    local ok, rapidjson = pcall(require, "rapidjson")
    if not ok then return require("json") end
    return { encode = rapidjson.encode, decode = rapidjson.decode, null = rapidjson.null }
end)()

-- Modules live in a subfolder: KOReader puts every plugin folder on the Lua search path, so a
-- top-level covermenu.lua (or menu.lua, core.lua...) would replace other plugins' modules.
local plugin_dir = debug.getinfo(1, "S").source:match("^@(.*/)[^/]*$") .. "jellyfinreader/"
-- Each module file is read once: an update replaces the files on disk, and until KOReader restarts
-- the running plugin must not mix new files with the ones it already uses.
local chunks = {}
local function chunk(name)
    chunks[name] = chunks[name] or dofile(plugin_dir .. name .. ".lua")
    return chunks[name]
end
local function load(name, ...) return chunk(name)(...) end
for _, name in ipairs({ "covermenu", "listview" }) do chunk(name) end -- used later, by the browser

local M = chunk("core")
local Settings = load("settings", M, G_reader_settings, function()
    return G_reader_settings:readSetting("home_dir"), Device.home_dir
end)
Settings.load()
local CONFIG = M.CONFIG

local function opdsServers()
    return LuaSettings:open(DataStorage:getSettingsDir() .. "/opds.lua"):readSetting("servers")
end

local Api = load("api", M, json, load("http", M))
local Store = load("store", LuaSettings:open(DataStorage:getSettingsDir() .. "/jellyfinreader.lua"))
local Library = load("library", M, Store, chunk("retention"))
local Cover = load("cover", M)
local Browser = load("browser", M,
    function(fetch) return load("covermenu", Cover, fetch) end,
    function(...) return load("listview", ...) end,
    Cover)
local Menu = load("menu", M, Settings)
local Background = load("background", Api, load("jobs", M), DataStorage:getSettingsDir() .. "/jellyfinreader-results.lua")
local Reading = load("reading", M, {
    Store = Store,
    Library = Library,
    Background = Background,
    Streamer = chunk("streamer"),
    opdsServers = opdsServers,
})
local safely = Reading.safely
local BookStream = load("bookstream", M, Reading, DataStorage:getDataDir() .. "/jellyfinreader-stream")
local Follow = load("follow", M, Store, Reading.notify)
local Updater = dofile(plugin_dir .. "update/koreader.lua")(plugin_dir, {
    M = M, Settings = Settings, Background = Background, notify = Reading.notify, json = json,
})

local function documentPath(ui) return ui and ui.document and ui.document.file end

local function entryOfDocument(ui)
    local file = documentPath(ui)
    return file and Store.byPath(file)
end

-- "Open next file" on a downloaded series item opens the next item of the series.
local original_next = ReaderStatus.onOpenNextOrPreviousFileInFolder
function ReaderStatus:onOpenNextOrPreviousFileInFolder(prev)
    local entry = not prev and CONFIG.enabled and entryOfDocument(self.ui)
    if not entry or not entry.series then return original_next(self, prev) end
    safely(Reading.openNextOf, self.ui, entry)
    return true
end

-- KOReader's own catalogue can't read Jellyfin's feeds without this (see core.stripBom).
local function patchOpdsOnce()
    local ok, OPDSBrowser = pcall(require, "opdsbrowser")
    if not ok or OPDSBrowser.jellyfin_bom_patched then return end
    OPDSBrowser.jellyfin_bom_patched = true
    local original_fetch = OPDSBrowser.fetchFeed
    OPDSBrowser.fetchFeed = function(self, item_url, headers_only)
        local result = original_fetch(self, item_url, headers_only)
        if headers_only then return result end
        return M.stripBom(result)
    end
end

local function readingPosition(ui)
    local page = ui.getCurrentPage and ui:getCurrentPage()
    local count = ui.document and ui.document:getPageCount()
    local summary = ui.doc_settings and ui.doc_settings:readSetting("summary")
    return M.percent(page, count), (summary and summary.status == "complete") or (page ~= nil and page == count)
end

local JellyfinReader = WidgetContainer:extend{ name = "jellyfinreader", is_doc_only = false }

function JellyfinReader:init()
    patchOpdsOnce()
    -- In the file manager only: in the reader, the open book may be a streamed one.
    if not self.ui.document then safely(BookStream.sweep) end
    self.ui.menu:registerToMainMenu(self)
    UIManager:scheduleIn(15, function() safely(Reading.checkIfDue) end)
    safely(Updater.start)
end

function JellyfinReader:browse()
    local target = Reading.server()
    if not target then return end
    local client = Api.new(target)
    local ui = self.ui
    Browser.show(client, {
        localPath = function(item)
            local entry = Library.localEntry(item)
            return entry and entry.path
        end,
        open = function(item)
            local entry = Library.localEntry(item)
            if entry then return Reading.openLocal(ui, entry.path) end
            Reading.fetchItem(item, ui)
        end,
        stream = function(item, hooks) safely(Reading.streamItem, ui, client, item, hooks) end,
        streamFile = function(item) safely(BookStream.open, ui, item) end,
        download = function(item) Reading.fetchItem(item, nil) end,
    })
end

function JellyfinReader:addToMainMenu(menu_items)
    menu_items.jellyfin_reader = Menu.item{
        browse = function() safely(self.browse, self) end,
        checkNow = function() safely(Reading.checkAll, true) end,
        catalogTitles = function() return M.catalogTitles(opdsServers()) end,
        version = Updater.version,
        updater = Updater,
    }
end

function JellyfinReader:onReaderReady()
    if BookStream.itemOf(documentPath(self.ui)) then return safely(BookStream.ready, self.ui) end
    local entry = entryOfDocument(self.ui)
    if not entry then return end
    local follow = Follow.watch(self.ui, entry) -- notes the page it opened on, before any turn
    UIManager:scheduleIn(2, function() safely(Reading.onOpened, entry, follow) end)
end

function JellyfinReader:onCloseDocument()
    local path = documentPath(self.ui)
    local entry = entryOfDocument(self.ui)
    if not entry and not BookStream.itemOf(path) then return end
    local ok, percent, finished = pcall(readingPosition, self.ui)
    if not ok then return logger.warn("jellyfinreader: reading position:", percent) end
    if entry then return safely(Reading.queueProgress, entry.id, percent, finished) end
    safely(BookStream.closed, path, percent, finished)
end

function JellyfinReader:onEndOfBook()
    local entry = entryOfDocument(self.ui)
    local streamed = BookStream.itemOf(documentPath(self.ui))
    local id = (entry and entry.id) or (streamed and streamed.Id)
    if id then safely(Reading.queueProgress, id, 100, true) end
end

local function scheduleCheck()
    UIManager:scheduleIn(5, function()
        safely(Reading.flushProgress)
        safely(Reading.checkIfDue)
        safely(Updater.checkIfDue)
    end)
end
JellyfinReader.onResume = scheduleCheck
JellyfinReader.onNetworkConnected = scheduleCheck

return JellyfinReader
