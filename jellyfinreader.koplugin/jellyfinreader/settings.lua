--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:56.371193
+ Revised: 	2026/11/30 22:11:34.393244
]]

--[[--
Jellyfin reader settings: the defaults from core.lua's CONFIG plus what the reader chose in the
Jellyfin reader menu, saved in KOReader's settings under SETTINGS_KEY. No KOReader modules: the
store and the home folders are passed in, so this file is unit-tested off-device. Settings of the
0.2 user patch are carried over once.
Usage: local Settings = dofile(".../settings.lua")(core, G_reader_settings, homeDirs)
  homeDirs() returns KOReader's home folder setting and the device's default home folder.
--]]--

local SETTINGS_KEY = "jellyfin_reader"
-- Where the 0.2 user patch kept its settings; carried over once, then removed.
local OLD_KEY = "manga_next"
local OLD_NAMES = { manga_dir = "folder" }

-- What the menu may set, with the smallest and largest numbers it accepts.
local LIMITS = {
    ahead = { min = 0, max = 10 },
    keep_behind = { min = 0, max = 10 },
    check_interval = { min = 5 * 60, max = 24 * 60 * 60 },
}

local function isBoolean(_, value) return type(value) == "boolean" end
local function isText(_, value) return type(value) == "string" and value ~= "" end
local function inLimits(key, value)
    local limits = LIMITS[key]
    return type(value) == "number" and value == math.floor(value) and value >= limits.min and value <= limits.max
end

local function isTime(_, value) return type(value) == "number" and value >= 0 and value == math.floor(value) end
local function isVersion(_, value)
    return type(value) == "string" and #value <= 32 and value:match("^%d+%.%d+%.%d+[%w%.%-%+]*$") ~= nil
end

-- Saved with the settings but not settings: Reset to defaults keeps them.
local STATE = { "last_update_check", "skipped_version" }

local VALID = {
    enabled = isBoolean,
    series_folders = isBoolean,
    report_progress = isBoolean,
    show_covers = isBoolean,
    catalog_title = isText,
    folder = isText,
    ahead = inLimits,
    keep_behind = inLimits,
    check_interval = inLimits,
    check_updates = isBoolean,
    last_update_check = isTime, -- when the last update check succeeded
    skipped_version = isVersion, -- a release the reader chose to skip
}

return function(M, store, homeDirs)
    local Settings = { LIMITS = LIMITS, DEFAULTS = {} }
    for key in pairs(VALID) do Settings.DEFAULTS[key] = M.CONFIG[key] end

    -- Moves the 0.2 user patch's settings under SETTINGS_KEY (unless there are new ones already).
    local function carryOver()
        local old = store:readSetting(OLD_KEY)
        if old == nil then return end
        if store:readSetting(SETTINGS_KEY) == nil and type(old) == "table" then
            local carried = {}
            for key, value in pairs(old) do carried[OLD_NAMES[key] or key] = value end
            store:saveSetting(SETTINGS_KEY, carried)
        end
        store:delSetting(OLD_KEY)
    end

    function Settings.saved()
        return store:readSetting(SETTINGS_KEY) or {}
    end

    -- Rebuilds M.CONFIG from the defaults and the valid saved values (others are ignored), then
    -- resolves the download folder. Returns false when there is no folder to keep items in.
    function Settings.load()
        carryOver()
        for key in pairs(VALID) do M.CONFIG[key] = Settings.DEFAULTS[key] end
        for key, value in pairs(Settings.saved()) do
            if VALID[key] and VALID[key](key, value) then M.CONFIG[key] = value end
        end
        M.CONFIG.folder = M.resolveFolder(M.CONFIG.folder, homeDirs())
        return M.CONFIG.folder ~= nil
    end

    -- Saves one setting (nil = back to its default) and applies it at once.
    function Settings.set(key, value)
        assert(VALID[key], "unknown Jellyfin reader setting " .. tostring(key))
        local saved = Settings.saved()
        saved[key] = value
        store:saveSetting(SETTINGS_KEY, saved)
        return Settings.load()
    end

    function Settings.isDefault(key)
        return Settings.saved()[key] == nil
    end

    -- Back to the defaults; what the updater keeps (STATE) isn't a setting and stays.
    function Settings.reset()
        local kept = {}
        for _, key in ipairs(STATE) do kept[key] = Settings.saved()[key] end
        store:delSetting(SETTINGS_KEY)
        if next(kept) then store:saveSetting(SETTINGS_KEY, kept) end
        return Settings.load()
    end

    return Settings
end
