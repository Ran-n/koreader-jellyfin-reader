--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 13:32:37.200168
+ Revised: 	2026/11/30 13:32:37.200168
]]

--[[--
Jellyfin reader covers: an item's cover fetched from Jellyfin and rendered at a given size, and the
default cover (a framed box with the name's first letter) for items Jellyfin has no image for.
Used by the cover list (covermenu.lua) and by the item buttons (browser.lua).
Usage: local Cover = dofile(".../cover.lua")(core)
  Cover.render(fetch, id, w, h) returns a blitbuffer, or false when there is none;
  fetch(id, width, height) returns JPEG data or nil.
  Cover.placeholder(name, w, h) returns the default cover widget.
  Cover.widget(fetch, item, w, h) returns a cover widget and a function that frees its image.
--]]--

local CenterContainer = require("ui/widget/container/centercontainer")
local Font = require("ui/font")
local FrameContainer = require("ui/widget/container/framecontainer")
local Geom = require("ui/geometry")
local ImageWidget = require("ui/widget/imagewidget")
local RenderImage = require("ui/renderimage")
local Size = require("ui/size")
local TextWidget = require("ui/widget/textwidget")
local logger = require("logger")

return function(M)
    local Cover = {}

    function Cover.render(fetch, id, w, h)
        local ok, bb = pcall(function()
            local data = fetch(id, w, h)
            return data and RenderImage:renderImageData(data, #data, false, w, h)
        end)
        if not ok then logger.warn("jellyfinreader: cover of", id, "failed:", bb) end
        return (ok and bb) or false
    end

    function Cover.placeholder(name, w, h)
        local border = Size.border.thin
        return FrameContainer:new{
            bordersize = border,
            padding = 0,
            margin = 0,
            CenterContainer:new{
                dimen = Geom:new{ w = w - 2 * border, h = h - 2 * border },
                TextWidget:new{ text = M.initial(name or ""), face = Font:getFace("cfont", math.floor(h / 3)) },
            },
        }
    end

    -- The image stays owned by the caller (image_disposable false): free it when the widget closes.
    function Cover.image(bb, w, h)
        return ImageWidget:new{ image = bb, image_disposable = false, width = w, height = h, scale_factor = 0 }
    end

    function Cover.widget(fetch, item, w, h)
        local bb = Cover.render(fetch, item.Id, w, h)
        local shown = bb and Cover.image(bb, w, h) or Cover.placeholder(item.Name, w, h)
        return shown, function() if bb then bb:free() end end
    end

    return Cover
end
