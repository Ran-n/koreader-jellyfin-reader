-- ------------------------------------------------------------------------------
--+ Authors: 	Ran# <ran.hash@proton.me>
--+ Created: 	2026/11/29 20:21:56.503250
--+ Revised: 	2026/11/29 20:21:56.574024
-- ------------------------------------------------------------------------------

--[[--
manga-next fetch: finds chapters in the Jellyfin OPDS catalogue and downloads them.
fetchJobs() runs in a subprocess and writes one result line per chapter to resultFile();
readResults() reads them back in KOReader's main process.
Usage: local Fetch = dofile(".../fetch.lua")(core)
--]]--

local DataStorage = require("datastorage")
local LuaSettings = require("luasettings")
local http = require("socket.http")
local lfs = require("libs/libkoreader-lfs")
local ltn12 = require("ltn12")
local socket = require("socket")
local socketutil = require("socketutil")
local util = require("util")

return function(M)
    local Fetch = {}

    -- In the chapter folder, which the reader may change from the menu.
    local function resultFile()
        return M.CONFIG.manga_dir .. "/.manga-next-result"
    end

    local function opdsServers()
        return LuaSettings:open(DataStorage:getSettingsDir() .. "/opds.lua"):readSetting("servers")
    end

    local function loadCatalog()
        return M.pickCatalog(opdsServers(), M.CONFIG.catalog_title)
    end

    -- Titles of KOReader's catalogues served by Jellyfin, for the menu.
    function Fetch.catalogTitles()
        return M.catalogTitles(opdsServers())
    end

    local function httpGet(catalog, url, sink)
        socketutil:set_timeout(socketutil.FILE_BLOCK_TIMEOUT, socketutil.FILE_TOTAL_TIMEOUT)
        local code = socket.skip(1, http.request{
            url = url,
            sink = sink,
            user = catalog.user,
            password = catalog.password,
            headers = { ["Accept-Encoding"] = "identity" },
        })
        socketutil:reset_timeout()
        return code
    end

    -- The chapter's download URL; nil when the server doesn't have it (yet); nil + error on failure.
    local function searchChapter(catalog, series, n)
        local chunks = {}
        local url = catalog.root .. "/Search/" .. M.urlEncode(M.searchTerm(series, n))
        local code = httpGet(catalog, url, ltn12.sink.table(chunks))
        if code ~= 200 then return nil, "server answered " .. tostring(code) end
        local href = M.findChapterHref(M.parseEntries(table.concat(chunks)), series, n)
        return href and M.absoluteUrl(catalog.root, href)
    end

    local function downloadTo(catalog, url, path)
        local part = path .. ".part"
        local file = io.open(part, "wb")
        if not file then return false end
        local code = httpGet(catalog, url, ltn12.sink.file(file))
        if code == 200 and (lfs.attributes(part, "size") or 0) > 0 then
            return os.rename(part, path)
        end
        os.remove(part)
        return false
    end

    local function fetchJob(catalog, job, out)
        local dir = M.seriesDir(job.series)
        util.makePath(dir)
        for _, n in ipairs(job.numbers) do
            local url, err = searchChapter(catalog, job.series, n)
            if err then return out:write(M.formatResultLine("err", job.series, err)) end
            if not url then return end -- caught up: the server doesn't have chapter n yet
            if not downloadTo(catalog, url, dir .. "/" .. M.chapterFileName(job.series, n)) then
                return out:write(M.formatResultLine("err", job.series, "download of chapter " .. n .. " failed"))
            end
            out:write(M.formatResultLine("ok", job.series, n))
        end
    end

    -- jobs: list of { series =, numbers = { n, ... } }
    function Fetch.fetchJobs(jobs)
        local out = io.open(resultFile(), "w")
        if not out then return end
        local catalog = loadCatalog()
        if not catalog then
            local wanted = M.CONFIG.catalog_title and ("named " .. M.CONFIG.catalog_title) or "from Jellyfin"
            out:write(M.formatResultLine("err", "-", "no OPDS catalogue " .. wanted))
        else
            for _, job in ipairs(jobs) do fetchJob(catalog, job, out) end
        end
        out:close()
    end

    function Fetch.readResults()
        local results = { ok = {}, err = {} }
        local file = io.open(resultFile(), "r")
        if not file then return results end
        for line in file:lines() do
            local kind, series, value = M.parseResultLine(line)
            if kind and results[kind] then table.insert(results[kind], { series = series, value = value }) end
        end
        file:close()
        os.remove(resultFile())
        return results
    end

    return Fetch
end
