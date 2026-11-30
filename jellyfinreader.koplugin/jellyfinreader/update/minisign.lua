--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:36.150543
+ Revised: 	2026/11/30 22:11:36.150543
]]

--[[--
minisign's signature format, prehashed mode only (what tools/koreader-jellyfin-reader-sign.py writes):
  untrusted comment: signature from koreader-jellyfin-reader-sign
  base64("ED" + key ID + Ed25519 signature over the file's BLAKE2b-512 hash)
  trusted comment: koreader-jellyfin-reader-release-v2 version:<v> file:<name> blake3:<hex>
  base64(Ed25519 signature over (first signature + trusted comment text))
The key ID is the first 8 bytes of the BLAKE3 hash of the public key.
Usage: local Minisign = dofile(".../minisign.lua")(Blake3, Ed25519)
  Minisign.parse(text) -> signature or nil, reason
  Minisign.acceptStatement(signature, keys, expected) -> key or nil, reason (before a download)
  Minisign.acceptFile(signature, key, blake2b) -> true or nil, reason (after it)
  keys: the public keys as 32-byte strings.
--]]--

local APP = "koreader-jellyfin-reader"
local B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local B64_VALUE = {}
for i = 1, #B64 do B64_VALUE[B64:byte(i)] = i - 1 end

-- Standard base64 with padding; nil for anything else.
local function decodeBase64(text)
    if #text % 4 ~= 0 or text:find("[^%w%+/=]") or text:find("=[^=]") then return nil end
    local out = {}
    for i = 1, #text, 4 do
        local a, b, c, d = text:byte(i, i + 3)
        local va, vb, vc, vd = B64_VALUE[a], B64_VALUE[b], B64_VALUE[c] or 0, B64_VALUE[d] or 0
        if not va or not vb then return nil end
        local n = ((va * 64 + vb) * 64 + vc) * 64 + vd
        out[#out + 1] = string.char(math.floor(n / 65536) % 256)
        if c ~= 61 then out[#out + 1] = string.char(math.floor(n / 256) % 256) end
        if d ~= 61 then out[#out + 1] = string.char(n % 256) end
    end
    return table.concat(out)
end

local function hex(bytes)
    return (bytes:gsub(".", function(c) return string.format("%02x", c:byte()) end))
end

return function(Blake3, Ed25519)
    local Minisign = { APP = APP }

    function Minisign.keyId(public_key) return Blake3.digest(public_key):sub(1, 8) end

    function Minisign.fromHex(text)
        if type(text) ~= "string" or not text:match("^%x+$") or #text % 2 ~= 0 then return nil end
        return (text:gsub("%x%x", function(pair) return string.char(tonumber(pair, 16)) end))
    end

    Minisign.hex = hex

    -- The release statement: signing the version and name as well as the hash means a genuine older
    -- release can't be served as the offered one.
    function Minisign.statement(version, file_name, blake3_hex)
        return string.format("%s-release-v2 version:%s file:%s blake3:%s", APP, version, file_name, blake3_hex:lower())
    end

    function Minisign.parse(text)
        if type(text) ~= "string" then return nil, "it isn't text" end
        local lines = {}
        for line in (text .. "\n"):gmatch("([^\n]*)\n") do lines[#lines + 1] = (line:gsub("\r$", "")) end
        if not (lines[1] or ""):find("^untrusted comment: ") then
            return nil, "it doesn't start with an untrusted comment"
        end
        if (lines[2] or "") == "" then return nil, "the signature line is missing" end
        local first = decodeBase64(lines[2])
        if not first then return nil, "a signature line isn't base64" end
        if first:sub(1, 2) == "Ed" then return nil, "it is in minisign's legacy mode, which isn't accepted" end
        if first:sub(1, 2) ~= "ED" then return nil, "the signature algorithm is unknown" end
        if #first ~= 74 then return nil, "the signature has the wrong length" end
        local comment = (lines[3] or ""):match("^trusted comment: (.*)$")
        if not comment then return nil, "the trusted comment line is missing its prefix" end
        if (lines[4] or "") == "" then return nil, "the global signature line is missing" end
        local global = decodeBase64(lines[4])
        if not global then return nil, "a signature line isn't base64" end
        if #global ~= 64 then return nil, "the global signature has the wrong length" end
        return { key_id = first:sub(3, 10), file_signature = first:sub(11), comment = comment, global = global }
    end

    function Minisign.acceptStatement(signature, keys, expected)
        local signer
        for _, key in ipairs(keys) do
            if Minisign.keyId(key) == signature.key_id
                and Ed25519.verify(key, signature.file_signature .. signature.comment, signature.global) then
                signer = key
                break
            end
        end
        if not signer then return nil, "it isn't signed with the plugin's release key" end
        if signature.comment ~= expected then return nil, "the signed statement is for another file or version" end
        return signer
    end

    function Minisign.acceptFile(signature, key, blake2b)
        if Ed25519.verify(key, blake2b, signature.file_signature) then return true end
        return nil, "the signature isn't for these bytes"
    end

    return Minisign
end
