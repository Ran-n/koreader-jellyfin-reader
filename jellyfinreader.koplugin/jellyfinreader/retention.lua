--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 13:32:37.223517
+ Revised: 	2026/11/30 13:32:37.223517
]]

--[[--
Jellyfin reader retention: which downloaded items to delete, and where each series' reading
stands. Pure functions on the store's entries (store.lua), unit-tested off-device (tests/).
Usage: local Retention = dofile(".../retention.lua")
--]]--

local Retention = {}

-- Set of the ids fetched ahead of current_id, one after the other (entry.prev = the one before).
local function aheadOf(entries, current_id)
    local after, chain = {}, {}
    for _, entry in ipairs(entries) do
        if entry.prev then after[entry.prev] = entry.id end
    end
    local id = after[current_id]
    while id and not chain[id] do
        chain[id] = true
        id = after[id]
    end
    return chain
end

-- entries: store entries of one series { id, prev, opened (time or nil), kept }. Returns the ids to
-- delete: items opened before the current one, beyond the keep_behind most recently opened, then
-- items fetched ahead of some other item but never opened and not ahead of the current one (left
-- behind when the reader jumped elsewhere). Items downloaded by hand and items kept on purpose stay.
function Retention.stale(entries, current_id, keep_behind)
    local opened, ids = {}, {}
    local ahead = aheadOf(entries, current_id)
    for _, entry in ipairs(entries) do
        local mine = entry.id ~= current_id and not entry.kept
        if mine and entry.opened then table.insert(opened, entry) end
        if mine and not entry.opened and entry.prev and not ahead[entry.id] then table.insert(ids, entry.id) end
    end
    table.sort(opened, function(a, b) return a.opened > b.opened end)
    for i = keep_behind + 1, #opened do table.insert(ids, opened[i].id) end
    return ids
end

-- The most recently opened entry of each series: where checking for new items starts.
-- entries: all store entries. Returns { [series] = entry }.
function Retention.readingPositions(entries)
    local latest = {}
    for _, entry in ipairs(entries) do
        local best = entry.series and latest[entry.series]
        if entry.series and entry.opened and (not best or entry.opened > best.opened) then
            latest[entry.series] = entry
        end
    end
    return latest
end

return Retention
