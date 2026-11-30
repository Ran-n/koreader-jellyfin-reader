--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:15:04.697650
+ Revised: 	2026/11/30 16:13:12.507757
]]

--[[--
Jellyfin reader store: what this plugin downloaded (id, file, series, the item it follows, when it
was opened) and reading progress not sent yet. Only files listed here are ever deleted.
No KOReader modules: the settings file object (LuaSettings) is passed in, so this is unit-tested.
Usage: local Store = dofile(".../store.lua")(settings_file)
--]]--

return function(file)
    local Store = {}

    local function items() return file:readSetting("items") or {} end
    local function pending() return file:readSetting("pending") or {} end

    local function save(key, value)
        file:saveSetting(key, value)
        file:flush()
    end

    function Store.get(id) return items()[id] end

    -- entry: { id, path, name, series, prev = id of the item before it, kept = true to never delete,
    -- opened = when it was opened, synced = see setSynced }
    function Store.put(entry)
        local all = items()
        local old = all[entry.id] or {}
        entry.opened = entry.opened or old.opened
        entry.synced = entry.synced or old.synced
        all[entry.id] = entry
        save("items", all)
    end

    function Store.remove(id)
        local all = items()
        all[id] = nil
        save("items", all)
    end

    function Store.byPath(path)
        for _, entry in pairs(items()) do
            if entry.path == path then return entry end
        end
    end

    -- The entry fetched as the one after id.
    function Store.nextOf(id)
        for _, entry in pairs(items()) do
            if entry.prev == id then return entry end
        end
    end

    function Store.list()
        local list = {}
        for _, entry in pairs(items()) do table.insert(list, entry) end
        table.sort(list, function(a, b) return a.id < b.id end)
        return list
    end

    function Store.ofSeries(series)
        local list = {}
        for _, entry in ipairs(Store.list()) do
            if entry.series == series then table.insert(list, entry) end
        end
        return list
    end

    function Store.markOpened(id, time)
        local all = items()
        if not all[id] then return end
        all[id].opened = time
        save("items", all)
    end

    -- Drops entries whose file is gone (deleted by hand). exists(path) tells whether a file exists.
    function Store.prune(exists)
        local all, changed = items(), false
        for id, entry in pairs(all) do
            if not exists(entry.path) then
                all[id] = nil
                changed = true
            end
        end
        if changed then save("items", all) end
    end

    -- The position (a percent) this device and Jellyfin last agreed on: sent, or gone to.
    function Store.setSynced(id, percent)
        local all = items()
        if not all[id] then return end
        all[id].synced = percent
        save("items", all)
    end

    function Store.queueProgress(id, percent, finished)
        Store.setSynced(id, percent)
        local all = pending()
        local old = all[id]
        all[id] = { percent = percent, finished = finished or (old and old.finished) or false }
        save("pending", all)
    end

    function Store.pendingProgress() return pending() end

    function Store.clearProgress(id, sent)
        local all = pending()
        local current = all[id]
        if current and current.percent == sent.percent and current.finished == sent.finished then
            all[id] = nil
            save("pending", all)
        end
    end

    return Store
end
