--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:36.449521
+ Revised: 	2026/11/30 22:15:47.754144
]]

--[[--
Jellyfin reader updater: when to check, what the reader sees, and the install. The checks and the
download run in the background subprocess (release.lua, download.lua); the swap runs here.
Usage: local Updater = dofile(".../updater.lua")(deps)
  deps = { M, Settings, Background, Release, Install, notify, version, is_release, root, updates_dir, work }
  work = { check(current, skipped) -> status, download(offer, path) -> result }: run in the subprocess.
  Updater.start() once; Updater.checkIfDue() on wake-up and Wi-Fi; menu.lua shows statusLine(), offer(),
  and calls check(true), skip, unskip and install.
--]]--

local ButtonDialog = require("ui/widget/buttondialog")
local NetworkMgr = require("ui/network/manager")
local UIManager = require("ui/uimanager")
local logger = require("logger")

local FIRST_CHECK = 60 -- seconds after start, so it doesn't compete with start-up
local AFTER_SUCCESS = 24 * 60 * 60
local AFTER_FAILURE = 60 * 60
local NAME = "Jellyfin reader"
local KNOWN = { up_to_date = true, available = true, no_build = true, skipped = true, failed = true }

return function(deps)
    local CONFIG, Settings = deps.M.CONFIG, deps.Settings
    local Updater = { version = deps.version, is_release = deps.is_release }
    local state = { status = nil, checked_at = nil, offer = nil, failed_at = nil, busy = false, dismissed = nil,
        installed = nil }

    local function clock(at) return os.date("%H:%M", at) end

    -- The status line (section "Updates" of the menu).
    function Updater.statusLine()
        if not deps.is_release then return "This copy was built from source. Update it with git pull and copy it again." end
        if state.installed then return string.format("%s %s is installed. It starts when KOReader restarts.", NAME, state.installed) end
        if state.busy then return "Checking for updates…" end
        local status = state.status
        if not status then return "Not checked yet." end
        local at = clock(state.checked_at)
        if status.kind == "up_to_date" then return string.format("%s is up to date (checked %s).", NAME, at) end
        if status.kind == "available" then return string.format("%s %s is available (checked %s).", NAME, status.version, at) end
        if status.kind == "no_build" then return string.format("%s %s is out, but has no download yet.", NAME, status.version) end
        if status.kind == "skipped" then
            return string.format("%s %s is available; you chose to skip it (checked %s).", NAME, status.version, at)
        end
        return "Couldn't check for updates: " .. table.concat(status.reasons or {}, "; ") .. "."
    end

    local function lastCheck()
        local last = CONFIG.last_update_check or 0
        local now = os.time()
        if last > now then last = now end -- clock set back: wait at most one interval
        return last
    end

    function Updater.due()
        if not deps.is_release or not CONFIG.check_updates or state.busy or state.installed then return false end
        local now = os.time()
        if state.failed_at and now - state.failed_at < AFTER_FAILURE then return false end
        return now - lastCheck() >= AFTER_SUCCESS
    end

    local install

    local function offerBanner(status)
        local dialog
        dialog = ButtonDialog:new{
            title = string.format("%s %s is available.", NAME, status.version),
            buttons = {
                { { text = "Update and restart", callback = function()
                    UIManager:close(dialog)
                    install()
                end } },
                { { text = "Skip this version", callback = function()
                    UIManager:close(dialog)
                    Updater.skip(status.version)
                end }, { text = "Later", callback = function()
                    UIManager:close(dialog)
                    state.dismissed = status.version
                end } },
            },
        }
        UIManager:show(dialog)
    end

    local function checked(status, manual)
        state.busy = false
        if not status or not KNOWN[status.kind] then -- the subprocess failed (see background.lua)
            status = { kind = "failed", reasons = { status and status.message or "the check stopped early" } }
        end
        state.status, state.checked_at = status, os.time()
        if status.kind == "failed" then
            state.failed_at = os.time()
            logger.warn("jellyfinreader update: check failed:", table.concat(status.reasons or {}, "; "))
            if manual then deps.notify(Updater.statusLine()) end
            return
        end
        state.failed_at = nil
        Settings.set("last_update_check", os.time())
        logger.info("jellyfinreader update: checked:", status.kind, status.version or "")
        state.offer = status.kind == "available" and status or nil
        if status.kind == "available" and (manual or state.dismissed ~= status.version) then
            return offerBanner(status)
        end
        if manual then deps.notify(Updater.statusLine()) end
    end

    function Updater.check(manual)
        if not deps.is_release or state.busy then return end
        if not NetworkMgr:isOnline() then
            if manual then deps.notify("Jellyfin reader: turn on Wi-Fi first.") end
            return
        end
        state.busy = true
        local current, skipped = deps.version, CONFIG.skipped_version
        deps.Background.runWork(function() return { deps.work.check(current, skipped) } end,
            function(results) checked(results[1], manual) end)
    end

    function Updater.checkIfDue()
        if Updater.due() then Updater.check(false) end
    end

    local function installed(result)
        state.busy = false
        if not result or result.kind ~= "update_ready" then
            local message = result and result.message or (NAME .. " couldn't be downloaded: the download stopped early.")
            logger.err("jellyfinreader update:", message)
            return deps.notify(message)
        end
        local ok, reason = deps.Install.apply(result.path, deps.root)
        os.remove(result.path)
        if not ok then
            local message = string.format("%s couldn't replace itself at %s: %s. Download it from the release page "
                .. "instead: %s", NAME, deps.root, tostring(reason), state.offer and state.offer.page or "")
            logger.err("jellyfinreader update:", message)
            return deps.notify(message)
        end
        logger.info("jellyfinreader update: installed", result.version)
        state.installed, state.offer = result.version, nil
        UIManager:askForRestart(string.format("%s %s is installed. Restart KOReader now to start it?", NAME,
            result.version))
    end

    install = function()
        local offer = state.offer
        if not offer or state.busy then return end
        if not NetworkMgr:isOnline() then return deps.notify("Jellyfin reader: turn on Wi-Fi first.") end
        state.busy = true
        deps.notify(string.format("Downloading %s %s…", NAME, offer.version))
        local path = string.format("%s/%s%s.zip", deps.updates_dir, deps.Install.PREFIX, offer.version)
        logger.info("jellyfinreader update: download started", offer.version)
        deps.Background.runWork(function() return { deps.work.download(offer, path) } end,
            function(results) installed(results[1]) end)
    end
    Updater.install = install

    function Updater.skip(version)
        Settings.set("skipped_version", version)
        state.offer = nil
        state.status = { kind = "skipped", version = version }
        state.checked_at = state.checked_at or os.time()
    end

    function Updater.unskip()
        Settings.set("skipped_version", nil)
        Updater.check(true)
    end

    -- Once per KOReader start (the file manager and the reader each make a plugin instance).
    function Updater.start()
        if not deps.is_release or state.started then return end
        state.started = true
        local ok, err = pcall(deps.Install.sweep, deps.root, deps.updates_dir)
        if not ok then logger.warn("jellyfinreader update: leftovers:", err) end
        UIManager:scheduleIn(FIRST_CHECK, function()
            local done, why = pcall(Updater.checkIfDue)
            if not done then logger.warn("jellyfinreader update:", why) end
        end)
    end

    function Updater.offer() return state.offer end
    function Updater.busy() return state.busy end

    return Updater
end
