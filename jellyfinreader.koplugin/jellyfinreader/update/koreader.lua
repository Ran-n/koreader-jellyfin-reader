--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:36.013786
+ Revised: 	2026/11/30 22:11:36.013786
]]

--[[--
Jellyfin reader updater wiring: builds updater.lua with KOReader's HTTPS, archive and file functions.
Every update module is read here, at start: an update replaces the files on disk, and the running
plugin must not mix them with what it loaded until KOReader restarts.
Usage: local Updater = dofile(".../update/koreader.lua")(plugin_dir, deps)
  plugin_dir: ".../jellyfinreader.koplugin/jellyfinreader/"; deps = { M, Settings, Background, notify, json }
--]]--

local DataStorage = require("datastorage")
local ffiUtil = require("ffi/util")
local lfs = require("libs/libkoreader-lfs")
local socketutil = require("socketutil")
local util = require("util")

local MAX_ANSWER = 1024 * 1024 -- a forge's release JSON

return function(plugin_dir, deps)
    local function chunk(name) return dofile(plugin_dir .. "update/" .. name .. ".lua") end
    local Blake3, Blake2b = chunk("blake3"), chunk("blake2b")
    local Release = chunk("release")(deps.json)
    local makeFetch, makeMinisign, makeEd25519, makeDownload = chunk("fetch"), chunk("minisign"), chunk("ed25519"),
        chunk("download")
    local key_hex = chunk("keys")

    local root = plugin_dir:gsub("jellyfinreader/$", "")
    local meta = dofile(root .. "_meta.lua")
    local is_release = lfs.attributes(plugin_dir .. "release.lua", "mode") == "file"
    local updates_dir = DataStorage:getDataDir() .. "/cache/jellyfinreader-updates"

    local function fetch()
        local function request(options) return require("ssl.https").request(options) end
        return makeFetch(request, Release.APP .. "/" .. meta.version)
    end

    local work = {}

    function work.check(current, skipped)
        socketutil:set_timeout(10, 30)
        local client = fetch()
        local ok, status = pcall(Release.check, function(url) return client.text(url, MAX_ANSWER) end, current, skipped)
        socketutil:reset_timeout()
        if not ok then return { kind = "failed", reasons = { tostring(status) } } end
        return status
    end

    function work.download(offer, path)
        local ok, result = pcall(function()
            local Minisign = makeMinisign(Blake3, makeEd25519())
            local keys = {}
            for _, hex in ipairs(key_hex) do table.insert(keys, Minisign.fromHex(hex)) end
            util.makePath(updates_dir)
            socketutil:set_timeout(60, 30 * 60)
            return makeDownload({ Fetch = fetch(), Minisign = Minisign, Blake3 = Blake3, Blake2b = Blake2b, keys = keys })
                .run(offer, path, { openFile = function(file) return io.open(file, "wb") end, remove = os.remove })
        end)
        socketutil:reset_timeout()
        if ok then return result end
        return { kind = "update_error", version = offer.version,
            message = "Jellyfin reader " .. offer.version .. " couldn't be downloaded: " .. tostring(result) }
    end

    local function reader(zip)
        local Archiver = require("ffi/archiver")
        local archive = Archiver.Reader:new()
        if not archive:open(zip) then return nil, "the download isn't a readable zip" end
        return archive
    end

    local fs = {
        entries = function(zip)
            local archive, reason = reader(zip)
            if not archive then return nil, reason end
            local list = {}
            for entry in archive:iterate() do
                table.insert(list, { path = entry.path, directory = entry.mode == "directory" })
            end
            archive:close()
            return list
        end,
        read = function(zip, path)
            local archive, reason = reader(zip)
            if not archive then return nil, reason end
            local data = archive:extractToMemory(path)
            archive:close()
            if not data then return nil, "a file in the zip couldn't be read" end
            return data
        end,
        makeDir = function(dir) util.makePath(dir) end,
        writeFile = function(path, data)
            local file, err = io.open(path, "wb")
            if not file then return nil, err end
            local ok, write_err = file:write(data)
            file:close()
            if not ok then return nil, write_err end
            return true
        end,
        rename = os.rename,
        purge = function(dir) ffiUtil.purgeDir(dir) end,
        isDir = function(path) return lfs.attributes(path, "mode") == "directory" end,
        files = function(dir)
            if lfs.attributes(dir, "mode") ~= "directory" then return {} end
            local names = {}
            for name in lfs.dir(dir) do
                if name ~= "." and name ~= ".." then table.insert(names, name) end
            end
            return names
        end,
        age = function(path)
            local changed = lfs.attributes(path, "modification")
            return changed and os.time() - changed
        end,
    }

    return chunk("updater")({
        M = deps.M,
        Settings = deps.Settings,
        Background = deps.Background,
        Release = Release,
        Install = chunk("install")(fs),
        notify = deps.notify,
        version = meta.version,
        is_release = is_release,
        root = root:gsub("/$", ""),
        updates_dir = updates_dir,
        work = work,
    })
end
