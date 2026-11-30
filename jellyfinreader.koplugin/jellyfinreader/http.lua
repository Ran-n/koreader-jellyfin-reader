--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:54.066349
+ Revised: 	2026/11/30 11:11:48.463426
]]

--[[--
Jellyfin reader HTTP: one request with KOReader's sockets, Basic login and timeouts. A host name
is looked up once every few minutes, not once per request (a page of covers is many requests).
Usage: local request = dofile(".../http.lua")(core)
  request{ method, url, body, sink, user, password } returns the status code and, without a sink,
  the response body.
--]]--

local http = require("socket.http")
local ltn12 = require("ltn12")
local socket = require("socket")
local socketutil = require("socketutil")

local LOOKUP_KEPT = 10 * 60 -- seconds

return function(M)
    local lookups = {} -- host -> { address, at }

    local function address(url)
        local host = url:match("^http://([^/:]+)")
        if not host then return nil end
        local known = lookups[host]
        if not known or os.time() - known.at > LOOKUP_KEPT then
            local found = socket.dns.toip(host)
            if not found then return nil end -- the request itself then reports why
            known = { address = found, at = os.time() }
            lookups[host] = known
        end
        return known.address
    end

    return function(opts)
        local chunks = {}
        local headers = { ["Accept-Encoding"] = "identity", ["Accept"] = "application/json" }
        if opts.body then
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = tostring(#opts.body)
        end
        local url, authority = M.withAddress(opts.url, address(opts.url))
        if authority then headers["Host"] = authority end
        local requester = url:match("^https:") and require("ssl.https") or http
        socketutil:set_timeout(socketutil.FILE_BLOCK_TIMEOUT, socketutil.FILE_TOTAL_TIMEOUT)
        local ok, code = pcall(function()
            return socket.skip(1, requester.request{
                url = url,
                method = opts.method or "GET",
                headers = headers,
                source = opts.body and ltn12.source.string(opts.body),
                sink = opts.sink or ltn12.sink.table(chunks),
                user = opts.user,
                password = opts.password,
            })
        end)
        socketutil:reset_timeout()
        if not ok then error(code, 0) end
        if type(code) ~= "number" then error(tostring(code), 0) end
        return code, not opts.sink and table.concat(chunks) or nil
    end
end
