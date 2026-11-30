--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:36.277620
+ Revised: 	2026/11/30 22:11:36.277620
]]

--[[--
Jellyfin reader update check, without KOReader modules: versions, the two forges' answers, and the
decision what to offer. The network is passed in, so every rule is unit-tested.
Usage: local Release = dofile(".../release.lua")(json)
  Release.parseVersion("v1.2.3") -> { 1, 2, 3, pre = "" } or nil
  Release.check(get, current, skipped) -> status; get(url) returns the body or nil, reason.
Statuses: { kind = "up_to_date" }, { kind = "available", version, asset, page },
          { kind = "no_build", version }, { kind = "skipped", version },
          { kind = "failed", reasons = { "GitHub: ...", "GitLab: ..." } }
  asset = { name, url, checksum_url, signature_url }.
--]]--

local APP = "koreader-jellyfin-reader"
local REPOSITORY = "Ran-n/koreader-jellyfin-reader"
local SOURCES = {
    { name = "GitHub", url = "https://api.github.com/repos/" .. REPOSITORY .. "/releases/latest" },
    { name = "GitLab", url = "https://gitlab.com/api/v4/projects/" .. REPOSITORY:gsub("/", "%%2F")
        .. "/releases/permalink/latest" },
}

return function(json)
    local Release = { APP = APP, SOURCES = SOURCES }

    function Release.parseVersion(text)
        if type(text) ~= "string" or #text > 64 then return nil end
        local major, minor, patch, rest = text:match("^v?(%d+)%.(%d+)%.(%d+)(.*)$")
        if not major then return nil end
        local pre = rest:match("^%-([%w%.%-]+)$")
        if rest ~= "" and not pre and not rest:match("^%+[%w%.%-]+$") then return nil end
        return { tonumber(major), tonumber(minor), tonumber(patch), pre = pre or "", text = text:gsub("^v", "") }
    end

    -- semver's pre-release order: numeric parts compare as numbers and sort before text parts.
    local function comparePre(a, b)
        if a == b then return 0 end
        if a == "" then return 1 end
        if b == "" then return -1 end
        local pa, pb = {}, {}
        for part in a:gmatch("[^%.]+") do pa[#pa + 1] = part end
        for part in b:gmatch("[^%.]+") do pb[#pb + 1] = part end
        for i = 1, math.max(#pa, #pb) do
            local x, y = pa[i], pb[i]
            if not x then return -1 end
            if not y then return 1 end
            local nx, ny = tonumber(x), tonumber(y)
            if nx and ny then
                if nx ~= ny then return nx < ny and -1 or 1 end
            elseif nx or ny then
                return nx and -1 or 1
            elseif x ~= y then
                return x < y and -1 or 1
            end
        end
        return 0
    end

    -- -1, 0 or 1 as a is older than, the same as or newer than b.
    function Release.compare(a, b)
        for i = 1, 3 do
            if a[i] ~= b[i] then return a[i] < b[i] and -1 or 1 end
        end
        return comparePre(a.pre, b.pre)
    end

    function Release.assetName(version) return APP .. "-" .. version .. ".zip" end

    local function field(value, name)
        if value == nil or value == json.null then error("the answer has no " .. name, 0) end
        return value
    end

    local function parseGithub(answer)
        local files = {}
        for _, asset in ipairs(field(answer.assets, "assets")) do
            files[field(asset.name, "asset name")] = field(asset.browser_download_url, "browser_download_url")
        end
        return { tag = field(answer.tag_name, "tag_name"), page = field(answer.html_url, "html_url"), files = files }
    end

    local function parseGitlab(answer)
        local files = {}
        for _, link in ipairs(field(field(answer.assets, "assets").links, "assets.links")) do
            local url = link.direct_asset_url
            if url == nil or url == json.null then url = link.url end
            files[field(link.name, "link name")] = field(url, "link url")
        end
        local links = field(answer._links, "_links")
        return { tag = field(answer.tag_name, "tag_name"), page = field(links.self, "_links.self"), files = files }
    end

    local PARSERS = { GitHub = parseGithub, GitLab = parseGitlab }

    -- One source's latest release: { version, page, files } or nil, reason.
    local function latest(get, source)
        local body, reason = get(source.url)
        if not body then return nil, reason end
        local ok, answer = pcall(json.decode, body)
        if not ok or type(answer) ~= "table" then return nil, "the answer wasn't readable" end
        local parsed_ok, parsed = pcall(PARSERS[source.name], answer)
        if not parsed_ok then return nil, tostring(parsed) end
        local version = Release.parseVersion(parsed.tag)
        if not version then return nil, "the release tag isn't a version" end
        parsed.version = version
        return parsed
    end

    -- Every source is asked; the newest version wins, an earlier source on a tie.
    local function newest(get)
        local best, reasons = nil, {}
        for _, source in ipairs(SOURCES) do
            local found, reason = latest(get, source)
            if found then
                if not best or Release.compare(found.version, best.version) > 0 then best = found end
            else
                table.insert(reasons, source.name .. ": " .. tostring(reason))
            end
        end
        return best, reasons
    end

    function Release.check(get, current, skipped)
        local best, reasons = newest(get)
        if not best then return { kind = "failed", reasons = reasons } end
        local running = Release.parseVersion(current)
        local newer = Release.compare(best.version, running) > 0
        if not newer or (best.version.pre ~= "" and running.pre == "") then return { kind = "up_to_date" } end
        local version = best.version.text
        local skip = skipped and Release.parseVersion(skipped)
        if skip and Release.compare(skip, best.version) >= 0 then return { kind = "skipped", version = version } end
        local name = Release.assetName(version)
        local asset = {
            name = name,
            url = best.files[name],
            checksum_url = best.files[name .. ".b3"],
            signature_url = best.files[name .. ".minisig"],
        }
        if not (asset.url and asset.checksum_url and asset.signature_url) then
            return { kind = "no_build", version = version }
        end
        return { kind = "available", version = version, asset = asset, page = best.page }
    end

    return Release
end
