--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:53.908662
+ Revised: 	2026/11/30 22:11:33.990037
]]

--[[--
Jellyfin reader core: default settings and pure helpers (no KOReader modules), unit-tested
off-device (tests/). The values in CONFIG are the defaults; the reader changes them on the device
in Tools > Jellyfin reader, which keeps them across updates.
--]]--

local M = {}

M.CONFIG = {
    enabled = true, -- false: nothing is fetched, deleted or reported in the background
    -- OPDS catalogue (KOReader's opds.lua) whose server and login are used: the one with this
    -- title, or when nil the first catalogue served by a Jellyfin (URL with /opds).
    catalog_title = nil,
    -- Folder for downloaded items; nil = KOReader's home folder.
    folder = nil,
    -- false: items sit directly in folder; true: one subfolder per series.
    series_folders = false,
    ahead = 1, -- items of a series kept downloaded after the one being read
    keep_behind = 1, -- read items of a series kept before the one being read
    check_interval = 30 * 60, -- seconds between checks for new items
    report_progress = true, -- send reading progress to Jellyfin
    show_covers = true, -- covers beside libraries, series and items when browsing
    check_updates = true, -- ask GitHub and GitLab once a day for a newer release of this plugin
    last_update_check = nil, -- kept by the updater
    skipped_version = nil, -- kept by the updater
}

-- A plain message for a network failure (LuaSocket's error text, maybe with a Lua position in front).
local NETWORK_MESSAGES = {
    { "name resolution", "can't find the server: check the Wi-Fi and the catalogue's address" },
    { "host not found", "can't find the server: check the Wi-Fi and the catalogue's address" },
    { "timeout", "the server didn't answer in time" },
    { "refused", "the server refused the connection: is Jellyfin running?" },
    { "unreachable", "can't reach the server: check the Wi-Fi" },
    { "closed", "the connection to the server broke off" },
}

function M.networkMessage(err)
    local text = tostring(err or ""):lower()
    for _, pair in ipairs(NETWORK_MESSAGES) do
        if text:find(pair[1], 1, true) then return pair[2] end
    end
    return "can't reach the server"
end

-- The first letter of a name, for a default cover: its first character that isn't a space or
-- punctuation, as a whole UTF-8 sequence, in upper case when it's ASCII; "?" when there's none.
function M.initial(name)
    local i = (name or ""):find("[^%s%p]")
    if not i then return "?" end
    local byte = name:byte(i)
    local length = byte >= 240 and 4 or byte >= 224 and 3 or byte >= 192 and 2 or 1
    return name:sub(i, i + length - 1):upper()
end

-- Whether a name matches what the reader searched for. A number matches a number in the name
-- whatever its leading zeros ("100" finds "Chapter 0100", not "Chapter 1000"); other text matches
-- anywhere in the name, ignoring case.
function M.matches(name, query)
    query = (query or ""):match("^%s*(.-)%s*$"):lower()
    if query == "" then return true end
    name = (name or ""):lower()
    if not query:match("^%d+$") then return name:find(query, 1, true) ~= nil end
    local wanted = tonumber(query)
    for digits in name:gmatch("%d+") do
        if tonumber(digits) == wanted then return true end
    end
    return false
end

-- The same URL with its host replaced by an address already looked up, so a page of covers
-- doesn't ask the DNS once per cover. Returns the URL and the original host:port for the Host
-- header, or the URL unchanged (and nil) when it isn't plain http or already uses an address.
function M.withAddress(url, address)
    local authority, host = url:match("^http://(([^/:]+)[^/]*)")
    if not host or not address or host:match("^[%d%.]+$") then return url end
    return "http://" .. address .. url:sub(#"http://" + #host + 1), authority
end

-- Address of an item's cover in Jellyfin, resized on the server to fit width x height, as JPEG.
function M.coverUrl(base, id, width, height)
    return string.format("%s/Items/%s/Images/Primary?fillWidth=%d&fillHeight=%d&quality=80&format=Jpg",
        base, id, width, height)
end

-- The configured folder, else KOReader's home folder setting, else the device's default home.
function M.resolveFolder(configured, home_dir, device_home)
    for _, dir in ipairs({ configured or "", home_dir or "", device_home or "" }) do
        if dir ~= "" then return (dir:gsub("/+$", "")) end
    end
end

-- Jellyfin's address from an OPDS catalogue URL: everything before "/opds".
function M.serverBase(catalog_url)
    return catalog_url:match("^(https?://.-)/opds/") or catalog_url:match("^(https?://.-)/opds$")
end

-- Titles of the catalogues in servers (opds.lua "servers") that a Jellyfin serves.
function M.catalogTitles(servers)
    local titles = {}
    for _, server in ipairs(servers or {}) do
        if server.title and server.url and M.serverBase(server.url) then table.insert(titles, server.title) end
    end
    return titles
end

-- Returns { base, user, password, title } for the chosen catalogue, or nil. Without a title, the
-- first one with a login: Jellyfin always asks for one, while public catalogues whose address also
-- ends in /opds (KOReader lists Gallica by default) don't.
function M.pickServer(servers, title)
    local fallback
    for _, server in ipairs(servers or {}) do
        local base = server.url and M.serverBase(server.url)
        if base and (title == nil or server.title == title) then
            local picked = { base = base, user = server.username, password = server.password, title = server.title }
            if title or (server.username and server.username ~= "") then return picked end
            fallback = fallback or picked
        end
    end
    return fallback
end

-- Jellyfin's OPDS plugin starts every feed with a UTF-8 byte order mark; KOReader only reads a
-- feed whose first character is "<", so without this its catalogue shows nothing.
function M.stripBom(text)
    if type(text) ~= "string" then return text end
    return (text:gsub("^\239\187\191", ""))
end

function M.urlEncode(s)
    return (s:gsub("[^%w%-%._~]", function(c) return string.format("%%%02X", c:byte()) end))
end

-- A name safe as a file or folder name on every e-reader file system.
function M.safeName(name)
    local clean = name:gsub('[/\\:%*%?"<>|%c]', "_"):gsub("^[%s%.]+", ""):gsub("[%s%.]+$", "")
    if #clean > 150 then clean = clean:sub(1, 150) end
    return clean ~= "" and clean or "item"
end

-- File name for an item from the server ({ Name, Format }).
function M.fileName(item)
    return M.safeName(item.Name) .. "." .. M.safeName(item.Format or "bin")
end

function M.itemDir(series)
    if not M.CONFIG.series_folders or not series then return M.CONFIG.folder end
    return M.CONFIG.folder .. "/" .. M.safeName(series)
end

function M.itemPath(item)
    return M.itemDir(item.Series) .. "/" .. M.fileName(item)
end

-- Progress 0-100 from the current page and the page count.
function M.percent(page, count)
    if not page or not count or count <= 1 then return page and page >= 1 and 100 or 0 end
    return math.floor(math.max(0, math.min(1, (page - 1) / (count - 1))) * 10000 + 0.5) / 100
end

-- The page (1..count) at a percent made by M.percent.
function M.pageAt(percent, count)
    if not count or count <= 1 then return 1 end
    return math.floor(math.max(0, math.min(100, percent)) / 100 * (count - 1) + 0.5) + 1
end

-- The page to go to when a downloaded item opens on page: Jellyfin's position ({ percent, played })
-- when another device moved it, i.e. it isn't what this device last agreed on (synced, a percent)
-- and the reader isn't there already; nil otherwise. A finished item stays where it is.
function M.pageToFollow(remote, synced, page, count)
    if remote.played or (remote.percent or 0) <= 0 then return nil end
    local target = M.pageAt(remote.percent, count)
    if target == page or (synced and M.pageAt(synced, count) == target) then return nil end
    return target
end

return M
