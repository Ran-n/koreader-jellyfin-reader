--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:35.092707
+ Revised: 	2026/11/30 22:11:35.092707
]]

--[[--
Jellyfin reader update download, run in the background subprocess. Nothing of the zip is requested
before its .b3 and .minisig are fetched and the signed statement holds for this version, file name
and hash; after the download its BLAKE3 hash and its file signature are checked too. A file that
fails any check is deleted.
Usage: local Download = dofile(".../download.lua")(deps)
  deps = { Fetch, Minisign, Blake3, Blake2b, keys (32-byte strings) }
  Download.run(offer, path, env) -> { kind = "update_ready", version, path }
                                 or { kind = "update_error", version, message }
  offer: an "available" status from release.lua; env = { openFile(path), remove(path) }.
--]]--

local SMALL = 1024 -- .b3 and .minisig
local MAX_ZIP = 20 * 1024 * 1024 -- a plugin zip is tens of KiB; nothing near this is ever expected
local NAME = "Jellyfin reader"

return function(deps)
    local Fetch, Minisign, Blake3, Blake2b = deps.Fetch, deps.Minisign, deps.Blake3, deps.Blake2b
    local Download = {}

    local function failure(offer, message)
        return { kind = "update_error", version = offer.version, message = message }
    end

    local function notSigned(offer)
        return failure(offer, string.format("The download of %s %s isn't signed with %s's release key, so it "
            .. "wasn't installed.", NAME, offer.version, NAME))
    end

    local function couldNot(offer, reason)
        return failure(offer, string.format("%s %s couldn't be downloaded: %s. Try again, or download it from %s",
            NAME, offer.version, reason, offer.page))
    end

    -- The signed statement, checked before the zip: the key that signed it, the hash, or a failure.
    local function proof(offer)
        local b3, reason = Fetch.text(offer.asset.checksum_url, SMALL, "text/plain")
        if not b3 then return nil, nil, couldNot(offer, reason) end
        local hash = b3:match("^(%x+)")
        if not hash or #hash < 64 then return nil, nil, couldNot(offer, "its checksum file isn't readable") end
        hash = hash:sub(1, 64):lower()
        local text
        text, reason = Fetch.text(offer.asset.signature_url, SMALL, "text/plain")
        if not text then return nil, nil, couldNot(offer, reason) end
        local signature = Minisign.parse(text)
        if not signature then return nil, nil, notSigned(offer) end
        local expected = Minisign.statement(offer.version, offer.asset.name, hash)
        local key = Minisign.acceptStatement(signature, deps.keys, expected)
        if not key then return nil, nil, notSigned(offer) end
        return { key = key, signature = signature }, hash
    end

    local function fetchZip(offer, path, env)
        local file = env.openFile(path)
        if not file then return nil, nil, "the file couldn't be written" end
        local blake3, blake2b = Blake3.new(), Blake2b.new()
        local ok, reason = Fetch.each(offer.asset.url, MAX_ZIP, function(chunk)
            blake3:update(chunk)
            blake2b:update(chunk)
            if not file:write(chunk) then return nil, "the file couldn't be written" end
            return true
        end)
        file:close()
        if not ok then return nil, nil, reason end
        return blake3:hex(), blake2b:digest()
    end

    function Download.run(offer, path, env)
        local signed, hash, refused = proof(offer)
        if not signed then return refused end
        local blake3, blake2b, reason = fetchZip(offer, path, env)
        if not blake3 then
            env.remove(path)
            return couldNot(offer, reason)
        end
        if blake3 ~= hash then
            env.remove(path)
            return failure(offer, string.format("The download of %s %s didn't match its checksum, so it wasn't "
                .. "installed.", NAME, offer.version))
        end
        if not Minisign.acceptFile(signed.signature, signed.key, blake2b) then
            env.remove(path)
            return notSigned(offer)
        end
        return { kind = "update_ready", version = offer.version, path = path }
    end

    return Download
end
