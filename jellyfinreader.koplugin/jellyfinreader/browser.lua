--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:53.668532
+ Revised: 	2026/11/30 16:08:06.024077
]]

--[[--
Jellyfin reader browser: libraries > series > items, with what's on the device and how far the
reader got. Tapping an item shows its cover with Open (on the device), Stream (any item not on it) and Download. The search
button (top left) finds names or numbers in the list on screen. Each level keeps its page, so going
back or closing a stream shows the page the reader left; server answers are kept while it's open.
Usage: local Browser = dofile(".../browser.lua")(core, makeCoverMenu, makeListView, Cover)
  makeCoverMenu(fetch) builds the cover list (covermenu.lua), used while show_covers is on;
  makeListView is listview.lua's factory; Cover is cover.lua's module.
  Browser.show(client, actions); actions = { localPath(item), open(item), stream(item, hooks),
  streamFile(item), download(item) }; hooks = { closed(item), done() } as Reading.streamItem takes
  them. stream streams a comic's pages (the browser stays open under it); streamFile opens a book
  without keeping it (bookstream.lua), which closes the browser like Open.
  Each action gets the item as the API returns it (Id, Name, Series, Format, Streamable, ...).
--]]--

local ButtonDialog = require("ui/widget/buttondialog")
local CenterContainer = require("ui/widget/container/centercontainer")
local Geom = require("ui/geometry")
local InfoMessage = require("ui/widget/infomessage")
local UIManager = require("ui/uimanager")
local logger = require("logger")

local COVER_WIDTH = 0.4 -- of the dialog's width; books and comics are about 2:3

return function(M, makeCoverMenu, makeListView, Cover)
    local ListView = makeListView(M, makeCoverMenu)
    local Browser = {}

    local function notify(text)
        UIManager:show(InfoMessage:new{ text = text, timeout = 4 })
    end

    -- Runs a blocking server call with a "Loading…" message on screen.
    local function loading(fn)
        local info = InfoMessage:new{ text = "Loading…" }
        UIManager:show(info)
        UIManager:forceRePaint()
        local result, err = fn()
        UIManager:close(info)
        if result == nil then notify("Jellyfin: " .. tostring(err)) end
        return result
    end

    function Browser.status(item, local_path)
        local parts = {}
        if local_path then table.insert(parts, "on device") end
        if item.Played then
            table.insert(parts, "read")
        elseif item.Percent then
            table.insert(parts, string.format("%d%%", math.floor(item.Percent)))
        end
        return table.concat(parts, " · ")
    end

    function Browser.seriesStatus(series)
        if not series.IsSeries then return "" end
        return string.format("%d/%d unread", series.Unread, series.Count)
    end

    -- Puts the item's cover above the dialog's buttons; the image is freed when the dialog closes.
    function Browser.addCover(dialog, fetch, item)
        local width = dialog:getAddedWidgetAvailableWidth()
        local w = math.floor(width * COVER_WIDTH)
        local h = math.floor(w * 3 / 2)
        local shown, free = Cover.widget(fetch, item, w, h)
        dialog:addWidget(CenterContainer:new{ dimen = Geom:new{ w = width, h = h }, not_focusable = true, shown })
        local close = dialog.onCloseWidget
        function dialog:onCloseWidget(...)
            free()
            if close then return close(self, ...) end
        end
    end

    function Browser.show(client, actions)
        local list = loading(client.libraries)
        if not list then return nil end
        if #list == 0 then notify("Jellyfin: this user sees no book libraries.") end
        local menu = ListView.newList(client)
        local levels = ListView.newLevels(menu)
        local answers, byId = {}, {}

        local function remembered(key, fn)
            if answers[key] == nil then answers[key] = loading(fn) end
            return answers[key]
        end

        -- After a stream: statuses on the current page follow what was read.
        local hooks = {
            closed = function(item)
                local known = byId[item.Id]
                if known and known ~= item then known.Percent, known.Played = item.Percent, item.Played end
            end,
            done = function()
                local level = levels.current()
                level.page = menu.page
                for _, entry in ipairs(level.entries) do
                    if entry.item then entry.mandatory = Browser.status(entry.item, actions.localPath(entry.item)) end
                end
                levels.render()
            end,
        }

        local function itemDialog(item)
            local dialog
            local function button(text, run)
                return { { text = text, callback = function() UIManager:close(dialog); run() end } }
            end
            local function leaving(action)
                return function() UIManager:close(menu); action(item) end
            end
            local here = actions.localPath(item)
            local rows = {}
            if here then table.insert(rows, button("Open", leaving(actions.open))) end
            if item.Streamable then
                table.insert(rows, button("Stream (nothing stored)", function() actions.stream(item, hooks) end))
            elseif not here then
                table.insert(rows, button("Stream (nothing stored)", leaving(actions.streamFile)))
            end
            if not here then
                table.insert(rows, button("Download and open", leaving(actions.open)))
                table.insert(rows, button("Download", function() actions.download(item) end))
            end
            dialog = ButtonDialog:new{ title = item.Name, buttons = rows }
            if M.CONFIG.show_covers then
                local ok, err = pcall(Browser.addCover, dialog, client.cover, item)
                if not ok then logger.warn("jellyfinreader: no cover on the item buttons:", err) end
            end
            UIManager:show(dialog)
        end

        local function itemsOf(library, series)
            local items = remembered("items " .. library.Id .. " " .. series.Name, function()
                return client.items(library.Id, series.Name)
            end)
            if not items then return end
            local entries = {}
            for _, item in ipairs(items) do
                byId[item.Id] = item
                table.insert(entries, {
                    text = item.Name,
                    cover_id = item.Id,
                    item = item,
                    mandatory = Browser.status(item, actions.localPath(item)),
                    callback = function() itemDialog(item) end,
                })
            end
            levels.open(series.Name, entries)
        end

        local function standalone(series)
            local item = remembered("item " .. series.FirstId, function() return client.item(series.FirstId) end)
            if item then itemDialog(item) end
        end

        local function seriesOf(library)
            local found = remembered("series " .. library.Id, function() return client.series(library.Id) end)
            if not found then return end
            local entries = {}
            for _, series in ipairs(found) do
                table.insert(entries, {
                    text = series.Name,
                    cover_id = series.FirstId,
                    mandatory = Browser.seriesStatus(series),
                    callback = function()
                        if series.IsSeries then return itemsOf(library, series) end
                        standalone(series)
                    end,
                })
            end
            levels.open(library.Name, entries)
        end

        -- One match opens straight away (a chapter's buttons, a series' items).
        local function search(query)
            local level = levels.current()
            local found = {}
            for _, entry in ipairs(level.entries) do
                if M.matches(entry.text, query) then table.insert(found, entry) end
            end
            if #found == 0 then
                return notify("Jellyfin: nothing in " .. level.title .. ' matches "' .. query .. '".')
            end
            if #found == 1 then return found[1].callback() end
            levels.open('"' .. query .. '" in ' .. level.title, found)
        end

        function menu:onLeftButtonTap() ListView.askSearch(levels.current().title, search) end
        menu.onReturn = function() levels.back() end

        local entries = {}
        for _, library in ipairs(list) do
            table.insert(entries, {
                text = library.Name,
                cover_id = library.Id,
                callback = function() seriesOf(library) end,
            })
        end
        UIManager:show(menu)
        levels.open("Jellyfin", entries)
        return menu
    end

    return Browser
end
