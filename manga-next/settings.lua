-- ------------------------------------------------------------------------------
--+ Authors: 	Ran# <ran.hash@proton.me>
--+ Created: 	2026/11/29 21:40:35.689638
--+ Revised: 	2026/11/29 21:40:35.689638
-- ------------------------------------------------------------------------------

--[[--
manga-next settings: the defaults from core.lua's CONFIG plus what the reader chose in the
Manga next menu, saved in KOReader's settings under SETTINGS_KEY. No KOReader modules: the store
and the home folders are passed in, so this file is unit-tested off-device.
Usage: local Settings = dofile(".../settings.lua")(core, G_reader_settings, homeDirs)
  homeDirs() returns KOReader's home folder setting and the device's default home folder.
--]]--

local SETTINGS_KEY = "manga_next"

-- What the menu may set, with the smallest and largest numbers it accepts.
local LIMITS = {
    ahead = { min = 1, max = 10 },
    keep_behind = { min = 0, max = 10 },
    check_interval = { min = 5 * 60, max = 24 * 60 * 60 },
}

local function isBoolean(_, value) return type(value) == "boolean" end
local function isText(_, value) return type(value) == "string" and value ~= "" end
local function inLimits(key, value)
    local limits = LIMITS[key]
    return type(value) == "number" and value == math.floor(value) and value >= limits.min and value <= limits.max
end

local VALID = {
    enabled = isBoolean,
    series_folders = isBoolean,
    catalog_title = isText,
    manga_dir = isText,
    ahead = inLimits,
    keep_behind = inLimits,
    check_interval = inLimits,
}

return function(M, store, homeDirs)
    local Settings = { LIMITS = LIMITS, DEFAULTS = {} }
    for key in pairs(VALID) do Settings.DEFAULTS[key] = M.CONFIG[key] end

    function Settings.saved()
        return store:readSetting(SETTINGS_KEY) or {}
    end

    -- Rebuilds M.CONFIG from the defaults and the valid saved values (others are ignored), then
    -- resolves the chapter folder. Returns false when there is no folder to keep chapters in.
    function Settings.load()
        for key in pairs(VALID) do M.CONFIG[key] = Settings.DEFAULTS[key] end
        for key, value in pairs(Settings.saved()) do
            if VALID[key] and VALID[key](key, value) then M.CONFIG[key] = value end
        end
        M.CONFIG.manga_dir = M.resolveMangaDir(M.CONFIG.manga_dir, homeDirs())
        return M.CONFIG.manga_dir ~= nil
    end

    -- Saves one setting (nil = back to its default) and applies it at once.
    function Settings.set(key, value)
        assert(VALID[key], "unknown manga-next setting " .. tostring(key))
        local saved = Settings.saved()
        saved[key] = value
        store:saveSetting(SETTINGS_KEY, saved)
        return Settings.load()
    end

    function Settings.isDefault(key)
        return Settings.saved()[key] == nil
    end

    function Settings.reset()
        store:delSetting(SETTINGS_KEY)
        return Settings.load()
    end

    return Settings
end
