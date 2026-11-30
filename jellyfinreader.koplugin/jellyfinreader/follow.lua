--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 16:38:34.690579
+ Revised: 	2026/11/30 16:38:34.690579
]]

--[[--
Jellyfin reader follow: a downloaded item goes to Jellyfin's position when another device moved it.
The page it opened on is noted at once; when Jellyfin's position arrives (a background "position"
job), the book jumps there unless it was closed, a page was turned meanwhile, or the position is
what this device itself last sent (see core.pageToFollow).
Usage: local Follow = dofile(".../follow.lua")(core, Store, notify)
  Follow.watch(ui, entry) returns follow(position) for Reading.onOpened, or nil when ui has no pages.
--]]--

local Event = require("ui/event")

return function(M, Store, notify)
    local Follow = {}

    local function openPath(ui) return ui.document and ui.document.file end

    function Follow.watch(ui, entry)
        if not ui.getCurrentPage then return nil end
        local opened_on = ui:getCurrentPage()
        return function(position)
            if openPath(ui) ~= entry.path or ui:getCurrentPage() ~= opened_on then return end
            local stored = Store.get(entry.id)
            local page = M.pageToFollow(position, stored and stored.synced, opened_on, ui.document:getPageCount())
            if not page then return end
            ui:handleEvent(Event:new("GotoPage", page))
            Store.setSynced(entry.id, position.percent)
            notify(string.format("Jellyfin: went to page %d, where you were on another device.", page))
        end
    end

    return Follow
end
