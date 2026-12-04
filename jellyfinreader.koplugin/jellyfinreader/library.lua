--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:55.749101
+ Revised: 	2026/12/04 10:06:35.231914
]]

--[[--
Jellyfin reader library: the downloaded items on the device. Takes in background results, deletes
read items no longer kept (only files this plugin downloaded), and lists the queued progress.
Usage: local Library = dofile(".../library.lua")(core, Store, Retention)
--]]--

local DocSettings = require("docsettings")
local ReadHistory = require("readhistory")
local lfs = require("libs/libkoreader-lfs")
local logger = require("logger")

return function(M, Store, Retention)
    local Library = {}

    function Library.exists(path)
        return path ~= nil and lfs.attributes(path, "mode") == "file"
    end

    -- { [id] = path } of every downloaded item, for the background jobs.
    function Library.known()
        local known = {}
        for _, entry in ipairs(Store.list()) do known[entry.id] = entry.path end
        return known
    end

    -- The downloaded entry for an item from the API, if its file is still there.
    function Library.localEntry(item)
        local entry = Store.get(item.Id)
        if entry and Library.exists(entry.path) then return entry end
    end

    local function remove(entry)
        local ok, err = os.remove(entry.path)
        if not ok and Library.exists(entry.path) then
            return logger.warn("jellyfinreader: couldn't delete", entry.path, err)
        end
        pcall(function() DocSettings:open(entry.path):purge() end)
        pcall(function() ReadHistory:fileDeleted(entry.path) end)
        Store.remove(entry.id)
    end

    -- Deletes the read items of entry's series beyond the keep_behind most recent ones.
    function Library.tidy(entry)
        if not entry.series then return end
        for _, id in ipairs(Retention.stale(Store.ofSeries(entry.series), entry.id, M.CONFIG.keep_behind)) do
            remove(Store.get(id))
        end
    end

    -- Stores what the background task did; returns its error messages.
    function Library.absorb(results)
        local errors = {}
        for _, result in ipairs(results) do
            if result.kind == "item" then
                Store.put(result.entry)
            elseif result.kind == "progress" then
                Store.clearProgress(result.id, result.sent)
            elseif result.kind == "gone" then
                logger.warn("jellyfinreader:", result.what, "skipped, Jellyfin no longer has item", result.id)
            elseif result.kind == "error" then
                table.insert(errors, string.format("%s: %s", result.what or "?", result.message or "failed"))
            end
        end
        return errors
    end

    function Library.progressJobs()
        local jobs = {}
        for id, progress in pairs(Store.pendingProgress()) do
            table.insert(jobs, { kind = "progress", id = id, percent = progress.percent, finished = progress.finished })
        end
        return jobs
    end

    -- Jobs that fetch what follows the last opened item of every series.
    function Library.aheadJobs()
        local jobs = {}
        if M.CONFIG.ahead == 0 then return jobs end
        local known = Library.known()
        for _, entry in pairs(Retention.readingPositions(Store.list())) do
            table.insert(jobs, { kind = "ahead", from = entry.id, count = M.CONFIG.ahead, known = known })
        end
        return jobs
    end

    return Library
end
