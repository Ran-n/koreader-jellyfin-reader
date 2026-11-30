--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:56.230705
+ Revised: 	2026/11/30 16:13:12.482518
]]

--[[--
Jellyfin reader flows: streaming, fetching, "next", progress and the checks for new items, tying
the API, the background runner and the local library together.
Usage: local Reading = dofile(".../reading.lua")(core, deps)
  deps = { Store, Library, Background, Streamer, opdsServers() }
--]]--

local InfoMessage = require("ui/widget/infomessage")
local NetworkMgr = require("ui/network/manager")
local UIManager = require("ui/uimanager")
local logger = require("logger")

return function(M, deps)
    local CONFIG = M.CONFIG
    local Store, Library, Background, Streamer = deps.Store, deps.Library, deps.Background, deps.Streamer
    local Reading = {}
    local last_check = 0

    function Reading.notify(text)
        UIManager:show(InfoMessage:new{ text = text, timeout = 4 })
    end
    local notify = Reading.notify

    function Reading.safely(fn, ...)
        local ok, err = pcall(fn, ...)
        if not ok then
            logger.warn("jellyfinreader:", err)
            notify("Jellyfin: something went wrong (details in crash.log).")
        end
    end
    local safely = Reading.safely

    function Reading.server()
        local found = M.pickServer(deps.opdsServers(), CONFIG.catalog_title)
        if not found then
            notify("Jellyfin: add your Jellyfin as an OPDS catalogue first (Search > OPDS catalog > +), "
                .. "with an address ending in /opds.")
        end
        return found
    end

    local function reportErrors(errors)
        if #errors > 0 then notify("Jellyfin:\n" .. table.concat(errors, "\n")) end
    end

    -- Runs jobs in the background (only when online and a server is set).
    -- options: after(errors, results) instead of showing the errors; quiet = no "turn on Wi-Fi" message.
    function Reading.background(jobs, options)
        options = options or {}
        if #jobs == 0 then return end
        if not NetworkMgr:isOnline() then
            if not options.quiet then notify("Jellyfin: turn on Wi-Fi first.") end
            return
        end
        local target = Reading.server()
        if not target then return end
        Background.run(target, jobs, function(results)
            local errors = Library.absorb(results)
            if options.after then options.after(errors, results) else reportErrors(errors) end
        end)
    end
    local background = Reading.background

    function Reading.openLocal(ui, path)
        UIManager:nextTick(function() require("apps/filemanager/filemanagerutil").openFile(ui, path) end)
    end

    function Reading.flushProgress()
        if CONFIG.report_progress then background(Library.progressJobs(), { quiet = true }) end
    end

    function Reading.queueProgress(id, percent, finished)
        if not CONFIG.report_progress then return end
        Store.queueProgress(id, percent, finished)
        Reading.flushProgress()
    end

    -- Streaming ------------------------------------------------------------------------------

    -- hooks (optional): closed(item) after each item's viewer closes, with item.Percent and
    -- item.Played updated; done() once nothing more is streamed (not after the next item opens).
    local function streamNext(ui, client, item, hooks)
        local next_item, err = client.next(item.Id)
        if next_item then return Reading.streamItem(ui, client, next_item, hooks) end
        if next_item == false then
            notify("Jellyfin: nothing after " .. item.Name .. " yet.")
        else
            notify("Jellyfin: " .. tostring(err))
        end
        if hooks and hooks.done then hooks.done() end
    end

    -- Opening a stream waits for the page count and the first page: say so meanwhile.
    local function loading()
        local info = InfoMessage:new{ text = "Loading…" }
        UIManager:show(info)
        UIManager:forceRePaint()
        return function() UIManager:close(info) end
    end

    function Reading.streamItem(ui, client, item, hooks)
        hooks = hooks or {}
        local loaded = loading()
        local count, err = client.pageCount(item.Id)
        if not count or count == 0 then
            loaded()
            notify("Jellyfin: can't stream " .. item.Name .. " (" .. tostring(err or "no pages") .. ").")
            if hooks.done then hooks.done() end
            return
        end
        local start = item.Played and 1 or math.floor((item.Percent or 0) / 100 * (count - 1)) + 1
        Streamer.open(client, item, count, start, function(page, total, reached_end)
            local finished = reached_end or page == total
            item.Percent, item.Played = reached_end and 100 or M.percent(page, total), item.Played or finished
            Reading.queueProgress(item.Id, item.Percent, finished)
            if hooks.closed then hooks.closed(item) end
            if reached_end then return safely(streamNext, ui, client, item, hooks) end
            if hooks.done then hooks.done() end
        end)
        loaded()
    end

    -- Downloaded items -----------------------------------------------------------------------

    -- open_ui: the UI to open the item in once it's downloaded, or nil to only download it.
    function Reading.fetchItem(item, open_ui)
        notify("Jellyfin: getting " .. item.Name .. "…")
        background({ { kind = "item", item = item } }, { after = function(errors)
            reportErrors(errors)
            local entry = Library.localEntry(item)
            if entry and open_ui then return Reading.openLocal(open_ui, entry.path) end
            if entry then notify("Jellyfin: " .. item.Name .. " is on the device.") end
        end })
    end

    function Reading.openNextOf(ui, entry)
        local known = Store.nextOf(entry.id)
        if known and Library.exists(known.path) then return Reading.openLocal(ui, known.path) end
        if not NetworkMgr:isOnline() then
            return notify("Jellyfin: the next one isn't on the device yet. Turn on Wi-Fi to get it.")
        end
        notify("Jellyfin: getting the next one…")
        local job = { kind = "ahead", from = entry.id, count = 1, known = Library.known() }
        background({ job }, { after = function(errors)
            local fetched = Store.nextOf(entry.id)
            if fetched and Library.exists(fetched.path) then return Reading.openLocal(ui, fetched.path) end
            if #errors > 0 then return reportErrors(errors) end
            notify("Jellyfin: you're up to date, nothing after " .. entry.name .. " yet.")
        end })
    end

    -- follow(position): called with Jellyfin's position for entry ({ percent, played }) once it's
    -- fetched, to go there when another device moved it; nil to skip that.
    function Reading.onOpened(entry, follow)
        local jobs = CONFIG.report_progress and Library.progressJobs() or {}
        if follow and CONFIG.report_progress then table.insert(jobs, { kind = "position", id = entry.id }) end
        if CONFIG.enabled then
            Store.markOpened(entry.id, os.time())
            Library.tidy(entry)
            if CONFIG.ahead > 0 and entry.series then
                table.insert(jobs, { kind = "ahead", from = entry.id, count = CONFIG.ahead, known = Library.known() })
            end
        end
        background(jobs, { quiet = true, after = function(errors, results)
            reportErrors(errors)
            for _, result in ipairs(results) do
                if result.kind == "position" then safely(follow, result) end
            end
        end })
    end

    -- announce: say "up to date" when nothing went wrong (a check asked for from the menu).
    function Reading.checkAll(announce)
        last_check = os.time()
        Store.prune(Library.exists)
        local jobs = CONFIG.report_progress and Library.progressJobs() or {}
        for _, job in ipairs(Library.aheadJobs()) do table.insert(jobs, job) end
        if #jobs == 0 then
            if announce then notify("Jellyfin: nothing downloaded to follow yet.") end
            return
        end
        background(jobs, { quiet = not announce, after = function(errors)
            reportErrors(errors)
            if announce and #errors == 0 then notify("Jellyfin: up to date.") end
        end })
    end

    function Reading.checkIfDue()
        if CONFIG.enabled and os.time() - last_check >= CONFIG.check_interval then Reading.checkAll(false) end
    end

    return Reading
end
