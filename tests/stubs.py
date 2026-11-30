#!/usr/bin/env python3
"""
Stand-ins for the KOReader modules the UI-side files require, installed through package.preload.

They record what was shown, opened, deleted and scheduled in the global table `seen`.
`online` (global) decides NetworkMgr:isOnline(); `files` (global set-like table) is what exists.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:08.601708
Revised: 2026/11/30 22:11:37.303281
"""

KOREADER_STUBS = """
seen = { shown = {}, opened = {}, removed = {}, purged = {}, history = {}, forgotten = {}, closed = 0 }
online = true
files = {}
dirs = {}
sidecars = {}

local function class(name)
    local proto = { class = name }
    proto.__index = proto
    function proto.new(_, o) o = o or {}; o.class = name; return setmetatable(o, proto) end
    function proto.extend(_, o) o = o or {}; o.__index = o; return setmetatable(o, { __index = proto }) end
    return proto
end

local function preload(name, value) package.preload[name] = function() return value end end

preload("ui/uimanager", {
    show = function(_, w) table.insert(seen.shown, w) end,
    close = function(_, w) seen.closed = seen.closed + 1; if w and w.onCloseWidget then w:onCloseWidget() end end,
    nextTick = function(_, fn) fn() end,
    scheduleIn = function(_, _, fn) seen.scheduled = fn end,
    forceRePaint = function() end,
    askForRestart = function(_, text) seen.restart = text end,
})
preload("ui/widget/infomessage", class("info"))
preload("ui/network/manager", { isOnline = function() return online end })
preload("logger", {
    warn = function(...) seen.warned = table.concat({ ... }, " ") end,
    err = function(...) seen.logged_error = table.concat({ ... }, " ") end,
    info = function() end,
    dbg = function() end,
})
preload("apps/filemanager/filemanagerutil", {
    openFile = function(ui, path) table.insert(seen.opened, path) end,
})
preload("libs/libkoreader-lfs", {
    attributes = function(path, what)
        if files[path] then return "file" end
        if dirs[path] then return "directory" end
    end,
    -- The names directly in folder, among the fake files.
    dir = function(folder)
        local names = {}
        for path in pairs(files) do
            local name = path:sub(1, #folder + 1) == folder .. "/" and path:sub(#folder + 2)
            if name and not name:find("/") then table.insert(names, name) end
        end
        table.sort(names)
        local i = 0
        return function() i = i + 1; return names[i] end
    end,
})
local function sidecar(_, path) return { purge = function() table.insert(seen.purged, path) end } end
preload("docsettings", { open = sidecar, hasSidecarFile = function(_, path) return sidecars[path] == true end })
preload("readhistory", {
    fileDeleted = function(_, path) table.insert(seen.history, path) end,
    removeItemByPath = function(_, path) table.insert(seen.forgotten, path) end,
})
preload("ui/event", { new = function(_, name, arg) return { name = name, arg = arg } end })

local SpinWidget = class("spin")
local DownloadMgr = class("folder")
function DownloadMgr.chooseDir(self, dir) self.start = dir; table.insert(seen.shown, self) end
preload("ui/widget/spinwidget", SpinWidget)
preload("ui/downloadmgr", DownloadMgr)
local ButtonDialog = class("buttons")
function ButtonDialog.getAddedWidgetAvailableWidth() return 500 end
function ButtonDialog.addWidget(self, widget) self.added = self.added or {}; table.insert(self.added, widget) end
preload("ui/widget/buttondialog", ButtonDialog)
preload("ui/widget/container/centercontainer", class("center"))
preload("ui/geometry", class("geom"))

local Menu = class("menu")
Menu.perpage = 7
-- Like KOReader's: a first item number picks the page holding it; none means page 1.
function Menu.switchItemTable(self, title, items, first)
    self.title, self.item_table = title, items
    self.page = first and math.floor((first - 1) / self.perpage) + 1 or 1
end
preload("ui/widget/menu", Menu)

local InputDialog = class("input")
function InputDialog.getInputText(self) return self.typed end
function InputDialog.onShowKeyboard(self) self.keyboard = true end
preload("ui/widget/inputdialog", InputDialog)

-- os.remove that only touches the fake files.
os.remove = function(path)
    if files[path] then files[path] = nil; table.insert(seen.removed, path); return true end
    return nil, "no such file"
end
"""


def install(lua):
    lua.execute(KOREADER_STUBS)
    return lua.globals()
