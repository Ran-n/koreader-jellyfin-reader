--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 15:05:43.659347
+ Revised: 	2026/11/30 16:13:12.531807
]]

--[[--
Jellyfin reader book streaming: a book (EPUB, PDF, ...) read without keeping it. KOReader needs the
whole file to lay out a book, so it is downloaded to a scratch folder, opened where Jellyfin says
the reader was, and deleted once the book closes, after its progress is queued for Jellyfin.
KOReader's own record of the book (its sidecar: position, highlights) stays, so streaming it again
resumes exactly where it was left.
Usage: local BookStream = dofile(".../bookstream.lua")(core, Reading, folder)
  BookStream.open(ui, item) downloads and opens item; BookStream.itemOf(path) is the streamed item
  open at path, if any; BookStream.ready(ui) goes to Jellyfin's position once the book is open;
  BookStream.closed(path, percent, finished) queues the progress and deletes the file;
  BookStream.sweep() deletes files left over (KOReader stopped while a book was open).
--]]--

local DocSettings = require("docsettings")
local Event = require("ui/event")
local ReadHistory = require("readhistory")
local UIManager = require("ui/uimanager")
local lfs = require("libs/libkoreader-lfs")
local logger = require("logger")

local REMOVE_DELAY = 1 -- seconds: the reader finishes closing the file first

return function(M, Reading, folder)
    local BookStream = {}
    local streamed = {} -- path -> { item, resume = percent to go to once open, or nil }

    local function isFile(path) return lfs.attributes(path, "mode") == "file" end

    local function remove(path)
        local ok, err = os.remove(path)
        if not ok and isFile(path) then return logger.warn("jellyfinreader: couldn't delete", path, err) end
        local forgotten, history_err = pcall(function() ReadHistory:removeItemByPath(path) end)
        if not forgotten then logger.warn("jellyfinreader: history of", path, history_err) end
    end

    function BookStream.sweep()
        if lfs.attributes(folder, "mode") ~= "directory" then return end
        for name in lfs.dir(folder) do
            local path = folder .. "/" .. name
            if isFile(path) and not streamed[path] then remove(path) end
        end
    end

    function BookStream.itemOf(path)
        local known = path and streamed[path]
        return known and known.item
    end

    -- Where to open: Jellyfin's position, unless KOReader remembers its own or the item was finished.
    local function resumeAt(item, path)
        if item.Played or (item.Percent or 0) <= 0 or DocSettings:hasSidecarFile(path) then return nil end
        return item.Percent
    end

    function BookStream.open(ui, item)
        local path = folder .. "/" .. M.fileName(item)
        local resume = resumeAt(item, path)
        Reading.notify("Jellyfin: getting " .. item.Name .. "…")
        Reading.background({ { kind = "file", item = item, path = path } }, { after = function(errors)
            if #errors > 0 then return Reading.notify("Jellyfin:\n" .. table.concat(errors, "\n")) end
            if not isFile(path) then return Reading.notify("Jellyfin: couldn't get " .. item.Name .. ".") end
            streamed[path] = { item = item, resume = resume }
            Reading.openLocal(ui, path)
        end })
    end

    function BookStream.ready(ui)
        local known = streamed[ui.document.file]
        if not (known and known.resume) then return end
        ui:handleEvent(Event:new("GotoPage", M.pageAt(known.resume, ui.document:getPageCount())))
        known.resume = nil
    end

    function BookStream.closed(path, percent, finished)
        local known = streamed[path]
        if not known then return end
        streamed[path] = nil
        Reading.queueProgress(known.item.Id, percent, finished)
        UIManager:scheduleIn(REMOVE_DELAY, function() remove(path) end)
    end

    return BookStream
end
