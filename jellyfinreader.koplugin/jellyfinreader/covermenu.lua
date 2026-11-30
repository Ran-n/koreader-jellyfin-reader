--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 11:07:36.196783
+ Revised: 	2026/11/30 13:32:37.305215
]]

--[[--
Jellyfin reader cover list: KOReader's Menu with each row narrowed to make room for a cover on its
left. Rows are taller (fewer per page). The page shows at once, with a letter box where a cover
isn't fetched yet; the visible page's covers are fetched right after and kept in memory until the
list closes. An entry's cover_id names the Jellyfin item whose cover it shows.
Usage: local CoverMenu = dofile(".../covermenu.lua")(Cover, fetch)
  Cover is cover.lua's module; fetch(id, width, height) returns JPEG data or nil.
  CoverMenu:new{...} takes Menu's options.
--]]--

local CenterContainer = require("ui/widget/container/centercontainer")
local Geom = require("ui/geometry")
local HorizontalGroup = require("ui/widget/horizontalgroup")
local Menu = require("ui/widget/menu")
local Size = require("ui/size")
local UIManager = require("ui/uimanager")

local ROWS_PER_PAGE = 7
local MAX_CACHED = 80
local COVERS_DELAY = 0.1 -- seconds: lets the page paint before its covers are fetched

return function(Cover, fetch)
    local CoverMenu = Menu:extend{ items_per_page = ROWS_PER_PAGE }

    function CoverMenu:init()
        self.covers, self.cover_order, self.missing = {}, {}, {}
        self.generation = 0
        Menu.init(self)
    end

    function CoverMenu:coverSize()
        local h = self.item_dimen.h - 2 * Size.padding.small
        return math.floor(h * 2 / 3), h -- books and comics are about 2:3
    end

    function CoverMenu:_recalculateDimen(...)
        Menu._recalculateDimen(self, ...)
        -- Asked to keep the size, Menu leaves the rows as they are: already narrowed.
        if self.item_dimen.w == self.narrowed_w then return end
        local w = self:coverSize()
        self.cover_box_w = w + 2 * Size.padding.default
        self.item_dimen.w = self.item_dimen.w - self.cover_box_w
        self.narrowed_w = self.item_dimen.w
    end

    function CoverMenu:remember(id, bb)
        self.covers[id] = bb
        table.insert(self.cover_order, id)
        if #self.cover_order > MAX_CACHED then
            local old = table.remove(self.cover_order, 1)
            if self.covers[old] then self.covers[old]:free() end
            self.covers[old] = nil
        end
    end

    -- The cover as a blitbuffer (false when the item has none), fetched once.
    function CoverMenu:cover(id)
        if self.covers[id] ~= nil then return self.covers[id] end
        local w, h = self:coverSize()
        self:remember(id, Cover.render(fetch, id, w, h))
        return self.covers[id]
    end

    function CoverMenu:coverWidget(entry)
        local w, h = self:coverSize()
        local id = entry.cover_id
        if id and self.covers[id] == nil then table.insert(self.missing, id) end
        local bb = id and self.covers[id]
        local box = Geom:new{ w = self.cover_box_w, h = self.item_dimen.h }
        local shown = bb and Cover.image(bb, w, h) or Cover.placeholder(entry.text, w, h)
        return CenterContainer:new{ dimen = box, shown }
    end

    function CoverMenu:updateItems(...)
        self.missing = {}
        Menu.updateItems(self, ...)
        for i, row in ipairs(self.item_group) do
            if row.entry then self.item_group[i] = HorizontalGroup:new{ self:coverWidget(row.entry), row } end
        end
        self.item_group:resetLayout()
        if #self.missing > 0 then self:fetchMissing() end
    end

    -- Fetches the covers the page on screen lacks, then draws it again. A newer page (turned before
    -- this ran) or a closed list makes it give up.
    function CoverMenu:fetchMissing()
        self.generation = self.generation + 1
        local generation, missing = self.generation, self.missing
        UIManager:scheduleIn(COVERS_DELAY, function()
            if self.cover_closed or generation ~= self.generation then return end
            for _, id in ipairs(missing) do self:cover(id) end
            self:updateItems(1, true)
        end)
    end

    function CoverMenu:onCloseWidget()
        self.cover_closed = true
        for _, bb in pairs(self.covers) do
            if bb then bb:free() end
        end
        self.covers, self.cover_order = {}, {}
        return Menu.onCloseWidget(self)
    end

    return CoverMenu
end
