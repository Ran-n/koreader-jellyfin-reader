--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:35.358663
+ Revised: 	2026/11/30 22:11:35.358663
]]

--[[--
Jellyfin reader update downloads over HTTPS only: redirects followed by hand (each one must stay on
HTTPS), answers capped in size, short plain reasons with no URL. The request function is passed in.
LuaSocket hands a redirect's body to the sink as well, so each answer is collected (within the cap)
and only the final one's is passed on.
Usage: local Fetch = dofile(".../fetch.lua")(request, user_agent)
  request{ url, method, headers, sink, redirect = false } returns (1, code, headers) like LuaSocket.
  Fetch.text(url, max_bytes, accept) -> body or nil, reason
  Fetch.each(url, max_bytes, take) -> true or nil, reason; take(chunk) for each part of the body,
  in order; it returns nil, reason to stop.
--]]--

local MAX_REDIRECTS = 5

-- A short reason for a LuaSocket / LuaSec error: no URL, no header.
local REASONS = {
    { "timeout", "the request timed out" },
    { "host not found", "the server couldn't be found" },
    { "name resolution", "the server couldn't be found" },
    { "ssl", "the secure connection failed" },
    { "certificate", "the secure connection failed" },
    { "handshake", "the secure connection failed" },
}

local function reasonFor(err)
    local text = tostring(err or ""):lower()
    for _, pair in ipairs(REASONS) do
        if text:find(pair[1], 1, true) then return pair[2] end
    end
    return "the connection failed"
end

return function(request, user_agent)
    local Fetch = { reasonFor = reasonFor }

    -- One answer's body, within max_bytes: parts, or nil and "too large".
    local function collector(max_bytes)
        local parts, size, too_large = {}, 0, false
        local function sink(chunk)
            if not chunk then return 1 end
            size = size + #chunk
            if size > max_bytes then
                too_large = true
                return nil, "the answer was too large"
            end
            parts[#parts + 1] = chunk
            return 1
        end
        return sink, function() return not too_large and parts end
    end

    -- Follows redirects; returns the final answer's parts or nil, reason.
    local function get(url, accept, max_bytes)
        for _ = 0, MAX_REDIRECTS do
            if not url:match("^https://") then return nil, "the server didn't use HTTPS" end
            local sink, parts = collector(max_bytes)
            local ok, first, code, response = pcall(request, { url = url, method = "GET", sink = sink, redirect = false,
                headers = { ["User-Agent"] = user_agent, ["Accept"] = accept } })
            if not parts() then return nil, "the answer was too large" end
            if not ok then return nil, reasonFor(first) end
            if type(code) ~= "number" then return nil, reasonFor(code) end
            if code >= 300 and code < 400 then
                local location = response and (response.location or response.Location)
                if not location then return nil, "the server answered " .. code end
                url = location
            elseif code ~= 200 then
                return nil, "the server answered " .. code
            else
                return parts()
            end
        end
        return nil, "the server redirected too often"
    end

    function Fetch.text(url, max_bytes, accept)
        local parts, reason = get(url, accept or "application/json", max_bytes)
        if not parts then return nil, reason end
        return table.concat(parts)
    end

    function Fetch.each(url, max_bytes, take)
        local parts, reason = get(url, "application/octet-stream", max_bytes)
        if not parts then return nil, reason end
        for _, part in ipairs(parts) do
            local ok, why = take(part)
            if not ok then return nil, why end
        end
        return true
    end

    return Fetch
end
