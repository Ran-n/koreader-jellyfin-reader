--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 11:07:36.171095
+ Revised: 	2026/11/30 11:11:48.387951
]]

--[[--
Jellyfin reader list view: the list widget the browser shows (with covers or plain), its levels
(each keeps its title, entries and page, and a back arrow while there's a level below) and the
search box behind the search button.
Usage: local ListView = dofile(".../listview.lua")(core, makeCoverMenu)
  ListView.newList(client) -> menu; ListView.newLevels(menu) -> levels with current(), open(title,
  entries), back(), render(); ListView.askSearch(title, search) calls search(query).
--]]--

local InputDialog = require("ui/widget/inputdialog")
local Menu = require("ui/widget/menu")
local UIManager = require("ui/uimanager")

return function(M, makeCoverMenu)
    local ListView = {}

    function ListView.newList(client)
        local List = M.CONFIG.show_covers and makeCoverMenu(client.cover) or Menu
        local menu = List:new{
            title = "Jellyfin",
            item_table = {},
            covers_fullscreen = true,
            is_borderless = true,
            is_popout = false,
            title_bar_left_icon = "appbar.search",
        }
        -- KOReader's Menu closes itself after a tap when close_callback is set; here a tap opens the
        -- next level instead. The close button still works: with no parent table, Menu:onClose closes.
        function menu:onMenuSelect(entry)
            if entry.callback then entry.callback() end
            return true
        end
        return menu
    end

    -- The levels shown in one list widget; each is { title, entries, page }.
    function ListView.newLevels(menu)
        local levels = {}

        function levels.current() return levels[#levels] end

        function levels.render()
            local level = levels.current()
            menu.paths = {} -- Menu shows its back arrow while paths isn't empty
            for i = 2, #levels do menu.paths[i - 1] = true end
            local first = level.page and (level.page - 1) * (menu.perpage or 1) + 1
            menu:switchItemTable(level.title, level.entries, first)
        end

        function levels.open(title, entries)
            if levels.current() then levels.current().page = menu.page end
            table.insert(levels, { title = title, entries = entries })
            levels.render()
        end

        function levels.back()
            if #levels > 1 then table.remove(levels) end
            levels.render()
        end

        return levels
    end

    function ListView.askSearch(title, search)
        local dialog
        dialog = InputDialog:new{
            title = "Search in " .. title,
            input_hint = "a name, or a number such as 100",
            buttons = { {
                { text = "Cancel", id = "close", callback = function() UIManager:close(dialog) end },
                { text = "Search", is_enter_default = true, callback = function()
                    local query = dialog:getInputText()
                    UIManager:close(dialog)
                    search(query)
                end },
            } },
        }
        UIManager:show(dialog)
        dialog:onShowKeyboard()
    end

    return ListView
end
