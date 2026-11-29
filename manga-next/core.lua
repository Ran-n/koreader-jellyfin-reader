-- ------------------------------------------------------------------------------
--+ Authors: 	Ran# <ran.hash@proton.me>
--+ Created: 	2026/11/29 20:21:56.276989
--+ Revised: 	2026/11/29 20:21:56.357742
-- ------------------------------------------------------------------------------

--[[--
manga-next core: default settings and pure helpers (no KOReader modules), unit-tested off-device
(tests/). Loaded by ../2-manga-next.lua with dofile(). The values below are the defaults; the
reader changes them on the device in Tools > Manga next, which keeps them across updates.
--]]--

local M = {}

M.CONFIG = {
    enabled = true, -- false: the patch fetches and deletes nothing

    -- OPDS catalogue (KOReader's opds.lua) whose address and login are used: the one with this
    -- title, or when nil the first catalogue served by Jellyfin's OPDS plugin (URL with /opds).
    catalog_title = nil,
    -- Folder that holds the chapters; nil = KOReader's home folder.
    manga_dir = nil,
    -- false: chapters sit directly in manga_dir; true: one subfolder per series.
    series_folders = false,
    ahead = 1, -- chapters kept ready after the one being read
    keep_behind = 1, -- read chapters kept before the one being read
    check_interval = 30 * 60, -- seconds between checks for new chapters
}

-- The configured folder, else KOReader's home folder setting, else the device's default home.
function M.resolveMangaDir(configured, home_dir, device_home)
    for _, dir in ipairs({ configured or "", home_dir or "", device_home or "" }) do
        if dir ~= "" then return (dir:gsub("/+$", "")) end
    end
end

function M.parseChapterName(basename)
    local prefix, digits = basename:match("^(.-)%s+%-%s+Chapter%s+(%d+)%.[cC][bB][zZ]$")
    if not prefix then return nil end
    -- OPDS downloads may carry "<author> - " in front: the series is the last part.
    local series = prefix:match("^.*%s%-%s(.-)$") or prefix
    return series, tonumber(digits)
end

function M.chapterFileName(series, n)
    return string.format("%s - Chapter %04d.cbz", series, n)
end

-- Jellyfin's search matches the title as typed ("One Piece Chapter 0101" finds nothing).
function M.searchTerm(series, n)
    return (M.chapterFileName(series, n):gsub("%.cbz$", ""))
end

function M.seriesDir(series)
    if not M.CONFIG.series_folders then return M.CONFIG.manga_dir end
    return M.CONFIG.manga_dir .. "/" .. (series:gsub('[/\\:%*%?"<>|]', "_"))
end

function M.opdsRoot(catalog_url)
    return catalog_url:match("^(.-/opds)/") or catalog_url:match("^(.-/opds)$")
end

-- Jellyfin's OPDS plugin starts every feed with a UTF-8 byte order mark; KOReader only reads a
-- feed whose first character is "<", so without this it shows nothing.
function M.stripBom(text)
    if type(text) ~= "string" then return text end
    return (text:gsub("^\239\187\191", ""))
end

-- Titles of the catalogues in servers (opds.lua "servers") that Jellyfin's OPDS plugin serves.
function M.catalogTitles(servers)
    local titles = {}
    for _, server in ipairs(servers or {}) do
        if server.title and server.url and M.opdsRoot(server.url) then table.insert(titles, server.title) end
    end
    return titles
end

-- servers: KOReader's opds.lua "servers" list. Returns { root, user, password } or nil.
function M.pickCatalog(servers, title)
    for _, server in ipairs(servers or {}) do
        local root = server.url and M.opdsRoot(server.url)
        if root and (title == nil or server.title == title) then
            return { root = root, user = server.username, password = server.password }
        end
    end
end

function M.absoluteUrl(root, href)
    if href:match("^https?://") then return href end
    return root:match("^(https?://[^/]+)") .. href
end

function M.urlEncode(s)
    return (s:gsub("[^%w%-%._~]", function(c) return string.format("%%%02X", c:byte()) end))
end

local function unescapeXml(s)
    return (s:gsub("&lt;", "<"):gsub("&gt;", ">"):gsub("&quot;", '"'):gsub("&apos;", "'"):gsub("&amp;", "&"))
end

local function attribute(tag, name)
    return tag:match(name .. '%s*=%s*"([^"]*)"') or tag:match(name .. "%s*=%s*'([^']*)'")
end

local function acquisitionHref(entry_xml)
    for tag in entry_xml:gmatch("<link%s[^>]*>") do
        local rel = attribute(tag, "rel") or ""
        if rel:find("opds-spec.org/acquisition", 1, true) then return attribute(tag, "href") end
    end
end

function M.parseEntries(xml)
    local entries = {}
    for entry_xml in xml:gmatch("<entry[%s>].-</entry>") do
        local title = entry_xml:match("<title[^>]*>(.-)</title>")
        local href = acquisitionHref(entry_xml)
        if title and href then
            table.insert(entries, { title = unescapeXml(title), href = unescapeXml(href) })
        end
    end
    return entries
end

local function normalize(s)
    return (s:lower():gsub("[%s%-_]+", " "))
end

function M.titleIsChapter(title, series, n)
    if not normalize(title):find(normalize(series), 1, true) then return false end
    for digits in title:gmatch("%d+") do
        if tonumber(digits) == n then return true end
    end
    return false
end

function M.findChapterHref(entries, series, n)
    local exact = normalize((M.chapterFileName(series, n):gsub("%.cbz$", "")))
    for _, entry in ipairs(entries) do
        if normalize(entry.title) == exact then return entry.href end
    end
    for _, entry in ipairs(entries) do
        if M.titleIsChapter(entry.title, series, n) then return entry.href end
    end
end

-- chapters: { [n] = { path = ..., opened = bool } }
function M.wanted(current, chapters, ahead)
    local list = {}
    for n = current + 1, current + ahead do
        if not chapters[n] then table.insert(list, n) end
    end
    return list
end

function M.stale(current, chapters, keep_behind)
    local list = {}
    for n in pairs(chapters) do
        if n < current - keep_behind then table.insert(list, n) end
    end
    table.sort(list)
    return list
end

function M.readingPosition(chapters)
    local opened, lowest
    for n, info in pairs(chapters) do
        if info.opened and (not opened or n > opened) then opened = n end
        if not lowest or n < lowest then lowest = n end
    end
    return opened or lowest
end

function M.formatResultLine(kind, series, value)
    local clean = tostring(value):gsub("[\t\n]", " ")
    return string.format("%s\t%s\t%s\n", kind, series, clean)
end

function M.parseResultLine(line)
    return line:match("^(%a+)\t(.-)\t(.*)$")
end

return M
