--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:15:07.100488
+ Revised: 	2026/11/30 11:11:48.512451
]]

--[[--
Jellyfin reader streaming: shows a comic page by page straight from Jellyfin, nothing stored.
Each page is fetched when it's shown, and the next one while it's read. Turning past the last
page ends the item.
Usage: local Streamer = dofile(".../streamer.lua")
  Streamer.open(client, item, count, start_page, on_close)
  on_close(page, count, reached_end) is called once when the viewer closes.
--]]--

local ImageViewer = require("ui/widget/imageviewer")
local RenderImage = require("ui/renderimage")
local UIManager = require("ui/uimanager")
local ltn12 = require("ltn12")
local logger = require("logger")

local Streamer = {}
local PREFETCH_DELAY = 0.5 -- seconds after a page is shown

local function placeholder()
    return RenderImage:renderImageFile("resources/koreader.png", false)
end

-- Pages for the viewer, fetched when shown. While a page is on screen the next one is fetched
-- (PREFETCH_DELAY later, once the page is painted), so turning to it doesn't wait for the network.
-- Returns the page table and stop(), which drops what was fetched ahead.
local function pageSource(client, item, count)
    local ahead, stopped, showing = {}, false, nil

    local function fetch(number)
        local chunks = {}
        local ok, err = client.page(item.Id, number - 1, ltn12.sink.table(chunks))
        if ok then return table.concat(chunks) end
        logger.warn("jellyfinreader: page", number, "of", item.Name, "failed:", err)
    end

    local function fetchAhead(number)
        if number > count or ahead[number] then return end
        UIManager:scheduleIn(PREFETCH_DELAY, function()
            -- only while it's still the next page: a jump since makes it pointless
            if not stopped and number == showing + 1 and not ahead[number] then ahead[number] = fetch(number) end
        end)
    end

    local pages = { image_disposable = true }
    setmetatable(pages, {
        __index = function(_, number)
            if type(number) ~= "number" then return placeholder() end
            showing = number
            local data = ahead[number] or fetch(number)
            ahead = { [number + 1] = ahead[number + 1] } -- keep only what's still ahead
            fetchAhead(number + 1)
            return data and RenderImage:renderImageData(data, #data, false) or placeholder()
        end,
    })
    return pages, function() stopped, ahead = true, {} end
end

function Streamer.open(client, item, count, start_page, on_close)
    local pages, stop = pageSource(client, item, count)
    local viewer = ImageViewer:new{
        image = pages,
        images_list_nb = count,
        fullscreen = true,
        with_title_bar = false,
        image_disposable = false, -- the page source frees each page instead
    }
    local reached_end = false

    local show_next = viewer.onShowNextImage
    function viewer:onShowNextImage()
        if self._images_list_cur < self._images_list_nb then return show_next(self) end
        reached_end = true
        UIManager:close(self)
        return true
    end

    local close_widget = viewer.onCloseWidget
    function viewer:onCloseWidget()
        local page, total = self._images_list_cur, self._images_list_nb
        stop()
        UIManager:nextTick(function() on_close(page, total, reached_end) end)
        return close_widget(self)
    end

    UIManager:show(viewer)
    if start_page and start_page > 1 then viewer:switchToImageNum(math.min(start_page, count)) end
    return viewer
end

return Streamer
