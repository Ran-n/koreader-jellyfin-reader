--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:52.416339
+ Revised: 	2026/11/30 22:11:32.500532
]]

--[[--
Jellyfin reader background: runs jobs.lua in a subprocess so reading never waits on the network.
Tasks queue up and run one at a time; on_done(results) runs in KOReader's main process.
Usage: local Background = dofile(".../background.lua")(Api, Jobs, results_path)
  Background.run(server, jobs, on_done); Background.runWork(work, on_done) for other work (updates)
--]]--

local LuaSettings = require("luasettings")
local UIManager = require("ui/uimanager")
local ffiUtil = require("ffi/util")
local lfs = require("libs/libkoreader-lfs")
local logger = require("logger")
local ltn12 = require("ltn12")
local util = require("util")

return function(Api, Jobs, results_path)
    local Background = {}
    local queue = {}
    local running = false

    local env = {
        exists = function(path) return lfs.attributes(path, "mode") == "file" end,
        makeDir = function(dir) util.makePath(dir) end,
        openFile = function(path) return io.open(path, "wb") end,
        sinkFor = function(file) return ltn12.sink.file(file) end,
    }

    local function readResults()
        if lfs.attributes(results_path, "mode") ~= "file" then
            return { { kind = "error", what = "download", message = "the background task stopped early" } }
        end
        local results = LuaSettings:open(results_path):readSetting("results") or {}
        os.remove(results_path)
        return results
    end

    local startNext

    local function finish(task, results)
        running = false
        local ok, err = pcall(task.on_done, results)
        if not ok then logger.warn("jellyfinreader: after background task:", err) end
        startNext()
    end

    local function start(task)
        running = true
        os.remove(results_path)
        local pid = ffiUtil.runInSubProcess(function()
            local results = task.work(env)
            local file = LuaSettings:open(results_path)
            file:saveSetting("results", results)
            file:flush()
        end)
        if not pid then
            return finish(task, { { kind = "error", what = "download", message = "couldn't start a background task" } })
        end
        local function poll()
            if not ffiUtil.isSubProcessDone(pid) then return UIManager:scheduleIn(1, poll) end
            finish(task, readResults())
        end
        UIManager:scheduleIn(1, poll)
    end

    startNext = function()
        if running or #queue == 0 then return end
        start(table.remove(queue, 1))
    end

    function Background.run(server, jobs, on_done)
        if #jobs == 0 then return end
        local work = function() return Jobs.run(Api.new(server), jobs, env) end
        table.insert(queue, { work = work, on_done = on_done })
        startNext()
    end

    -- Runs work() in the subprocess; it returns a list of plain tables (results), kept for on_done.
    function Background.runWork(work, on_done)
        table.insert(queue, { work = work, on_done = on_done })
        startNext()
    end

    function Background.busy() return running end

    return Background
end
