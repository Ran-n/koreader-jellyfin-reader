--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:56.084737
+ Revised: 	2026/11/30 22:11:34.253224
]]

--[[--
Jellyfin reader menu: Tools > Jellyfin reader, with the browser and the settings.
Every change is saved through settings.lua and applies at once.
Usage: local Menu = dofile(".../menu.lua")(core, Settings)
  Menu.item(actions) returns a fresh main-menu entry; actions = { browse(), checkNow(), catalogTitles(),
  version, updater } (updater: update/updater.lua plus its version and is_release).
--]]--

local DownloadMgr = require("ui/downloadmgr")
local SpinWidget = require("ui/widget/spinwidget")
local UIManager = require("ui/uimanager")

return function(M, Settings)
    local CONFIG = M.CONFIG
    local Menu = {}

    local function refresh(touchmenu)
        if touchmenu then touchmenu:updateItems() end
    end

    local function toggle(key, text, help, separator)
        return {
            text = text,
            separator = separator,
            help_text = help,
            checked_func = function() return CONFIG[key] end,
            callback = function() Settings.set(key, not CONFIG[key]) end,
        }
    end

    -- A number picker; scale shows seconds as minutes (60).
    local function spin(key, label, unit, scale)
        local limits = Settings.LIMITS[key]
        return {
            text_func = function()
                local text = string.format("%s: %d", label, CONFIG[key] / scale)
                return unit ~= "" and (text .. " " .. unit) or text
            end,
            keep_menu_open = true,
            callback = function(touchmenu)
                UIManager:show(SpinWidget:new{
                    title_text = label,
                    value = CONFIG[key] / scale,
                    value_min = limits.min / scale,
                    value_max = limits.max / scale,
                    default_value = Settings.DEFAULTS[key] / scale,
                    unit = unit,
                    callback = function(widget)
                        Settings.set(key, widget.value * scale)
                        refresh(touchmenu)
                    end,
                })
            end,
        }
    end

    local function radio(text, checked, choose)
        return { text = text, radio = true, checked_func = checked, callback = choose }
    end

    local function catalogItems(actions)
        local items = {
            radio("First Jellyfin catalogue", function() return Settings.isDefault("catalog_title") end,
                function() Settings.set("catalog_title", nil) end),
        }
        for _, title in ipairs(actions.catalogTitles()) do
            table.insert(items, radio(title, function() return CONFIG.catalog_title == title end,
                function() Settings.set("catalog_title", title) end))
        end
        return items
    end

    local function folderItems()
        return {
            radio("KOReader home folder", function() return Settings.isDefault("folder") end,
                function() Settings.set("folder", nil) end),
            {
                text_func = function()
                    return Settings.isDefault("folder") and "Choose a folder…" or ("Folder: " .. CONFIG.folder)
                end,
                checked_func = function() return not Settings.isDefault("folder") end,
                keep_menu_open = true,
                callback = function(touchmenu)
                    DownloadMgr:new{
                        onConfirm = function(path)
                            Settings.set("folder", path)
                            refresh(touchmenu)
                        end,
                    }:chooseDir(CONFIG.folder)
                end,
            },
        }
    end

    local function info(text) return { text = text, enabled_func = function() return false end } end

    -- Updates: version, status, automatic checks, check now, skipping, install.
    local function updateItems(updater)
        local items = { info("Version " .. updater.version), { text_func = updater.statusLine,
            enabled_func = function() return false end, separator = true } }
        if not updater.is_release then return items end
        table.insert(items, toggle("check_updates", "Check for updates automatically",
            "Once a day, when there is Wi-Fi, the plugin asks GitHub and GitLab for a newer release. Only "
                .. "the plugin's name and version are sent."))
        table.insert(items, { text = "Check now", callback = function() updater.check(true) end })
        table.insert(items, {
            text_func = function() return "Stop skipping " .. tostring(CONFIG.skipped_version or "") end,
            enabled_func = function() return CONFIG.skipped_version ~= nil end,
            callback = function() updater.unskip() end,
        })
        table.insert(items, {
            text_func = function()
                local offer = updater.offer()
                return offer and ("Update to " .. offer.version .. " and restart") or "Update and restart"
            end,
            enabled_func = function() return updater.offer() ~= nil and not updater.busy() end,
            callback = function() updater.install() end,
        })
        return items
    end

    local function aboutItems(version)
        return {
            info("Jellyfin reader " .. version),
            info("By Ran#"),
            info("License: PayBack License (PBL) v2.0"),
            info("github.com/Ran-n/koreader-jellyfin-reader"),
            info("gitlab.com/Ran-n/koreader-jellyfin-reader"),
            info("codeberg.org/ran-n/koreader-jellyfin-reader"),
        }
    end

    local function submenu(text_func, items_func, help)
        return { text_func = text_func, sub_item_table_func = items_func, help_text = help }
    end

    function Menu.item(actions)
        return {
            text = "Jellyfin reader",
            sorting_hint = "tools",
            sub_item_table = {
                {
                    text = "Browse Jellyfin",
                    callback = function() actions.browse() end,
                    separator = true,
                },
                toggle("enabled", "Fetch and tidy automatically",
                    "Off: nothing is downloaded, deleted or reported in the background, "
                        .. "and Open next file works as usual."),
                submenu(function() return "Server: " .. (CONFIG.catalog_title or "first Jellyfin catalogue") end,
                    function() return catalogItems(actions) end,
                    "The OPDS catalogue (Search > OPDS catalog) whose Jellyfin address and login are used."),
                spin("ahead", "Kept ready after the one being read", "", 1),
                spin("keep_behind", "Read ones kept", "", 1),
                spin("check_interval", "Check for new ones every", "min", 60),
                toggle("show_covers", "Show covers when browsing",
                    "Off: plain lists, more per page and quicker over a slow connection."),
                toggle("report_progress", "Sync reading progress with Jellyfin",
                    "Jellyfin then shows what you read, other devices continue where you left off, and a "
                        .. "downloaded item opens where another device left it."),
                submenu(function() return "Download folder: " .. CONFIG.folder end, folderItems,
                    "Items already downloaded stay where they are."),
                toggle("series_folders", "One folder per series",
                    "Items already downloaded stay where they are.", true),
                {
                    text = "Check for new ones now",
                    callback = function() actions.checkNow() end,
                },
                submenu(function() return "Updates" end, function() return updateItems(actions.updater) end),
                submenu(function() return "About" end, function() return aboutItems(actions.version) end),
                {
                    text = "Reset to defaults",
                    keep_menu_open = true,
                    callback = function(touchmenu)
                        Settings.reset()
                        refresh(touchmenu)
                    end,
                },
            },
        }
    end

    return Menu
end
