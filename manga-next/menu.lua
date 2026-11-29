-- ------------------------------------------------------------------------------
--+ Authors: 	Ran# <ran.hash@proton.me>
--+ Created: 	2026/11/29 21:40:36.219673
--+ Revised: 	2026/11/29 21:40:36.219673
-- ------------------------------------------------------------------------------

--[[--
manga-next menu: Tools > Manga next, where the reader sets how the patch behaves.
Every change is saved through settings.lua and applies at once.
Usage: local Menu = dofile(".../menu.lua")(core, Settings, { checkNow = fn, catalogTitles = fn })
  Menu.item() returns a fresh main-menu entry (KOReader's menu sorter changes the one it gets).
--]]--

local DownloadMgr = require("ui/downloadmgr")
local SpinWidget = require("ui/widget/spinwidget")
local UIManager = require("ui/uimanager")

return function(M, Settings, actions)
    local CONFIG = M.CONFIG
    local Menu = {}

    local function refresh(touchmenu)
        if touchmenu then touchmenu:updateItems() end
    end

    local function toggle(key, text, help)
        return {
            text = text,
            separator = key == "series_folders",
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

    local function catalogItems()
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
            radio("KOReader home folder", function() return Settings.isDefault("manga_dir") end,
                function() Settings.set("manga_dir", nil) end),
            {
                text_func = function()
                    return Settings.isDefault("manga_dir") and "Choose a folder…" or ("Folder: " .. CONFIG.manga_dir)
                end,
                checked_func = function() return not Settings.isDefault("manga_dir") end,
                keep_menu_open = true,
                callback = function(touchmenu)
                    DownloadMgr:new{
                        onConfirm = function(path)
                            Settings.set("manga_dir", path)
                            refresh(touchmenu)
                        end,
                    }:chooseDir(CONFIG.manga_dir)
                end,
            },
        }
    end

    local function submenu(text_func, items_func, help)
        return { text_func = text_func, sub_item_table_func = items_func, help_text = help }
    end

    function Menu.item()
        return {
            text = "Manga next",
            sorting_hint = "tools",
            sub_item_table = {
                toggle("enabled", "Fetch chapters automatically",
                    "Off: nothing is downloaded or deleted, and Open next file works as usual."),
                submenu(function() return "Catalogue: " .. (CONFIG.catalog_title or "first Jellyfin one") end,
                    catalogItems, "The OPDS catalogue whose address and login are used."),
                spin("ahead", "Chapters kept ready", "", 1),
                spin("keep_behind", "Read chapters kept", "", 1),
                spin("check_interval", "Check for new chapters every", "min", 60),
                submenu(function() return "Chapter folder: " .. CONFIG.manga_dir end, folderItems,
                    "Chapters already downloaded stay where they are."),
                toggle("series_folders", "One folder per series", "Chapters already downloaded stay where they are."),
                {
                    text = "Check for new chapters now",
                    callback = function() actions.checkNow() end,
                },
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

    -- Adds the entry to the Tools menu of the file browser and of the reader.
    function Menu.install()
        local menus = { (require("apps/reader/modules/readermenu")), (require("apps/filemanager/filemanagermenu")) }
        for _, MenuClass in ipairs(menus) do
            local original = MenuClass.setUpdateItemTable
            MenuClass.setUpdateItemTable = function(self, ...)
                self.menu_items.manga_next = Menu.item()
                return original(self, ...)
            end
        end
    end

    return Menu
end
