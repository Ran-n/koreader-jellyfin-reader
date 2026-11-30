--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:47.508776
+ Revised: 	2026/11/30 08:14:47.508776
]]

--[[--
Jellyfin reader API client: the calls of the Jellyfin "Reader" server plugin (/Reader/...).
No KOReader modules: the HTTP request function and the JSON codec are passed in, so this file is
unit-tested off-device.
Usage: local Api = dofile(".../api.lua")(core, json, request)
  request{ method, url, body, sink, user, password } returns the HTTP status and, without a sink,
  the response body. Api.new(server) returns a client; server = { base, user, password }.
--]]--

return function(M, json, request)
    local Api = {}

    -- JSON null may decode to a placeholder (truthy) value: turn it into nil everywhere.
    local function dropNulls(value)
        if json.null ~= nil and value == json.null then return nil end
        if type(value) ~= "table" then return value end
        local clean = {}
        for k, v in pairs(value) do clean[k] = dropNulls(v) end
        return clean
    end

    function Api.new(server)
        local client = {}
        local root = server.base .. "/Reader/"

        local function call(method, path, body, sink)
            local ok, code, text = pcall(request, {
                method = method,
                url = root .. path,
                body = body and json.encode(body),
                sink = sink,
                user = server.user,
                password = server.password,
            })
            if not ok then return nil, M.networkMessage(code) end
            return code, text
        end

        -- Decoded JSON for a 200; false for 204 (nothing there); nil and an error otherwise.
        local function getJson(method, path, body)
            local code, text = call(method, path, body)
            if code == 204 then return false end
            if code ~= 200 then
                if code == 401 then return nil, "wrong user name or password" end
                return nil, code and ("server answered " .. tostring(code)) or text
            end
            local ok, data = pcall(json.decode, text)
            if not ok or type(data) ~= "table" then return nil, "server sent something unreadable" end
            return dropNulls(data)
        end

        -- The first call of every browse: a 404 here means the server has no Reader plugin.
        function client.libraries()
            local data, err = getJson("GET", "Libraries")
            if err == "server answered 404" then
                return nil, server.base .. " has no Jellyfin Reader plugin (is this catalogue your Jellyfin?)"
            end
            return data, err
        end

        function client.series(library_id)
            return getJson("GET", "Libraries/" .. library_id .. "/Series")
        end

        function client.items(library_id, series)
            return getJson("GET", "Libraries/" .. library_id .. "/Items?series=" .. M.urlEncode(series))
        end

        function client.item(id) return getJson("GET", "Items/" .. id) end

        -- The next item in the series; false when there's none yet.
        function client.next(id) return getJson("GET", "Items/" .. id .. "/Next") end

        function client.pageCount(id)
            local data, err = getJson("GET", "Items/" .. id .. "/Pages")
            return data and data.Count, err
        end

        -- Fetches one page image into memory (streaming); nil and an error on failure.
        function client.page(id, index, sink)
            local code, err = call("GET", "Items/" .. id .. "/Pages/" .. index, nil, sink)
            if code == 200 then return true end
            return nil, code and ("server answered " .. tostring(code)) or err
        end

        -- An item's cover as JPEG data, resized by Jellyfin; nil when it has none or on failure.
        function client.cover(id, width, height)
            local ok, code, data = pcall(request, {
                method = "GET",
                url = M.coverUrl(server.base, id, width, height),
                user = server.user,
                password = server.password,
            })
            if ok and code == 200 and data and #data > 0 then return data end
        end

        function client.progress(id, percent, finished)
            return getJson("POST", "Items/" .. id .. "/Progress", { percent = percent, finished = finished == true })
        end

        -- Downloads the whole file to path (through path .. ".part"). open_file(path) returns a file.
        function client.download(id, path, open_file, sink_for)
            local part = path .. ".part"
            local file = open_file(part)
            if not file then return nil, "can't write " .. part end
            local code, err = call("GET", "Items/" .. id .. "/File", nil, sink_for(file))
            if code ~= 200 then
                os.remove(part)
                return nil, code and ("server answered " .. tostring(code)) or err
            end
            os.remove(path)
            local renamed, rename_err = os.rename(part, path)
            if not renamed then return nil, rename_err end
            return true
        end

        return client
    end

    return Api
end
