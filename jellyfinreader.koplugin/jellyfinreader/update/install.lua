--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:35.737322
+ Revised: 	2026/11/30 22:11:35.737322
]]

--[[--
Jellyfin reader update install: unpacks a checked release zip beside the plugin folder, then swaps the
folders (the old one is put back if the swap fails) and removes the old one. KOReader keeps running
the code it loaded until it restarts. Also removes what an interrupted update left behind.
Usage: local Install = dofile(".../install.lua")(fs)
  fs = { entries(zip) -> list of { path, directory } or nil, reason; read(zip, path) -> data or nil, reason;
         makeDir(dir); writeFile(path, data) -> true or nil, reason; rename(from, to) -> true or nil, reason;
         purge(dir); isDir(path); files(dir) -> names; age(path) -> seconds since it changed }
  Install.apply(zip, root) -> true or nil, reason; root: the plugin folder, no trailing slash.
  Install.sweep(root, updates_dir) removes leftovers.
--]]--

local TOP = "jellyfinreader.koplugin/"
local REQUIRED = { "_meta.lua", "main.lua", "jellyfinreader/core.lua" }
local PREFIX = "jellyfinreader-update-"
local LEFTOVER_AGE = 40 * 60 -- the download limit plus ten minutes

return function(fs)
    local Install = { PREFIX = PREFIX }

    -- The path inside the plugin folder, or nil when the entry would land outside it.
    local function inside(path)
        if path:sub(1, #TOP) ~= TOP then return nil end
        local rest = path:sub(#TOP + 1)
        if rest == "" then return "" end -- the top folder itself
        if rest:find("\\", 1, true) or rest:sub(1, 1) == "/" then return nil end
        for part in rest:gmatch("[^/]+") do
            if part == ".." or part == "." then return nil end
        end
        return rest
    end

    local function unpackTo(zip, target)
        local entries, reason = fs.entries(zip)
        if not entries then return nil, reason end
        local found = {}
        for _, entry in ipairs(entries) do
            local rest = inside(entry.path)
            if not rest then return nil, "the zip holds a file outside the plugin folder" end
            if not entry.directory then
                local data, why = fs.read(zip, entry.path)
                if not data then return nil, why end
                local dir = (target .. "/" .. rest):match("^(.*)/")
                fs.makeDir(dir)
                local ok, err = fs.writeFile(target .. "/" .. rest, data)
                if not ok then return nil, err end
                found[rest] = true
            end
        end
        for _, name in ipairs(REQUIRED) do
            if not found[name] then return nil, "the zip isn't a Jellyfin reader plugin (no " .. name .. ")" end
        end
        return true
    end

    function Install.apply(zip, root)
        local new, old = root .. ".new", root .. ".old"
        for _, dir in ipairs({ new, old }) do
            if fs.isDir(dir) then fs.purge(dir) end
        end
        local ok, reason = unpackTo(zip, new)
        if not ok then
            fs.purge(new)
            return nil, reason
        end
        ok, reason = fs.rename(root, old)
        if not ok then
            fs.purge(new)
            return nil, reason
        end
        ok, reason = fs.rename(new, root)
        if not ok then
            fs.rename(old, root)
            fs.purge(new)
            return nil, reason
        end
        fs.purge(old)
        return true
    end

    -- Unfinished downloads older than LEFTOVER_AGE (a younger one may still be arriving) and the
    -- folders of an interrupted swap. Other files are left alone.
    function Install.sweep(root, updates_dir)
        for _, dir in ipairs({ root .. ".new", root .. ".old" }) do
            if fs.isDir(dir) then fs.purge(dir) end
        end
        for _, name in ipairs(fs.files(updates_dir) or {}) do
            local path = updates_dir .. "/" .. name
            if name:sub(1, #PREFIX) == PREFIX and (fs.age(path) or 0) > LEFTOVER_AGE then os.remove(path) end
        end
    end

    return Install
end
