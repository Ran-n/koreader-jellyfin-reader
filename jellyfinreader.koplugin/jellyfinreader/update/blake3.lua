--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:34.811428
+ Revised: 	2026/11/30 22:11:34.811428
]]

--[[--
BLAKE3 (32-byte output) in LuaJIT with the bit library: the hash of the release .b3 files and of the
release statement. Incremental, so a download is hashed as it arrives.
Usage: local Blake3 = dofile(".../blake3.lua")
  local h = Blake3.new(); h:update(data) ...; h:hex() -> 64 lowercase hex characters
  Blake3.digest(data) -> the 32 bytes
--]]--

local bit = require("bit")
local band, bor, bxor, ror, rshift, tobit = bit.band, bit.bor, bit.bxor, bit.ror, bit.rshift, bit.tobit

local IV = { 0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19 }
for i = 1, 8 do IV[i] = tobit(IV[i]) end
local PERMUTATION = { 3, 7, 4, 11, 8, 1, 5, 14, 2, 12, 13, 6, 10, 15, 16, 9 } -- 1-based
local CHUNK_START, CHUNK_END, PARENT, ROOT = 1, 2, 4, 8
local BLOCK, CHUNK = 64, 1024

local function g(s, a, b, c, d, x, y)
    s[a] = tobit(s[a] + s[b] + x); s[d] = ror(bxor(s[d], s[a]), 16)
    s[c] = tobit(s[c] + s[d]); s[b] = ror(bxor(s[b], s[c]), 12)
    s[a] = tobit(s[a] + s[b] + y); s[d] = ror(bxor(s[d], s[a]), 8)
    s[c] = tobit(s[c] + s[d]); s[b] = ror(bxor(s[b], s[c]), 7)
end

-- The 16-word state after compressing one block; cv and m are 1-based word arrays.
local function compress(cv, m, counter, block_len, flags)
    local s = { cv[1], cv[2], cv[3], cv[4], cv[5], cv[6], cv[7], cv[8], IV[1], IV[2], IV[3], IV[4],
        tobit(counter % 4294967296), tobit(math.floor(counter / 4294967296)), block_len, flags }
    local w = { unpack(m, 1, 16) }
    for round = 1, 7 do
        g(s, 1, 5, 9, 13, w[1], w[2]); g(s, 2, 6, 10, 14, w[3], w[4])
        g(s, 3, 7, 11, 15, w[5], w[6]); g(s, 4, 8, 12, 16, w[7], w[8])
        g(s, 1, 6, 11, 16, w[9], w[10]); g(s, 2, 7, 12, 13, w[11], w[12])
        g(s, 3, 8, 9, 14, w[13], w[14]); g(s, 4, 5, 10, 15, w[15], w[16])
        if round < 7 then
            local p = {}
            for i = 1, 16 do p[i] = w[PERMUTATION[i]] end
            w = p
        end
    end
    for i = 1, 8 do
        s[i] = bxor(s[i], s[i + 8])
        s[i + 8] = bxor(s[i + 8], cv[i])
    end
    return s
end

-- Little-endian words of a block (zero-padded to 64 bytes).
local function words(block)
    local m = {}
    for i = 0, 15 do
        local b1, b2, b3, b4 = block:byte(i * 4 + 1, i * 4 + 4)
        m[i + 1] = tobit(bor(b1 or 0, (b2 or 0) * 256, (b3 or 0) * 65536, (b4 or 0) * 16777216))
    end
    return m
end

local function first8(s) return { s[1], s[2], s[3], s[4], s[5], s[6], s[7], s[8] } end

local function parentWords(left, right)
    local m = {}
    for i = 1, 8 do m[i], m[i + 8] = left[i], right[i] end
    return m
end

local Hasher = {}
Hasher.__index = Hasher

local function newChunk(counter)
    return { cv = { unpack(IV) }, counter = counter, buffer = "", blocks = 0 }
end

function Hasher.new()
    return setmetatable({ chunk = newChunk(0), stack = {} }, Hasher)
end

-- The chunk's last block, not yet compressed: { cv, m, counter, len, flags }.
local function chunkOutput(chunk)
    local flags = bor(chunk.blocks == 0 and CHUNK_START or 0, CHUNK_END)
    return { cv = chunk.cv, m = words(chunk.buffer), counter = chunk.counter, len = #chunk.buffer, flags = flags }
end

local function chainingValue(out)
    return first8(compress(out.cv, out.m, out.counter, out.len, out.flags))
end

local function parentOutput(left, right)
    return { cv = { unpack(IV) }, m = parentWords(left, right), counter = 0, len = BLOCK, flags = PARENT }
end

function Hasher:addChunkValue(cv, total)
    while band(total, 1) == 0 do
        cv = chainingValue(parentOutput(table.remove(self.stack), cv))
        total = rshift(total, 1)
    end
    table.insert(self.stack, cv)
end

-- Compresses the chunk's buffered full block when more input follows it.
local function chunkUpdate(chunk, data)
    local pos = 1
    while pos <= #data do
        if #chunk.buffer == BLOCK then
            local flags = chunk.blocks == 0 and CHUNK_START or 0
            chunk.cv = first8(compress(chunk.cv, words(chunk.buffer), chunk.counter, BLOCK, flags))
            chunk.blocks = chunk.blocks + 1
            chunk.buffer = ""
        end
        local take = math.min(BLOCK - #chunk.buffer, #data - pos + 1)
        chunk.buffer = chunk.buffer .. data:sub(pos, pos + take - 1)
        pos = pos + take
    end
end

local function chunkLength(chunk) return chunk.blocks * BLOCK + #chunk.buffer end

function Hasher:update(data)
    local pos = 1
    while pos <= #data do
        if chunkLength(self.chunk) == CHUNK then
            local total = self.chunk.counter + 1
            self:addChunkValue(chainingValue(chunkOutput(self.chunk)), total)
            self.chunk = newChunk(total)
        end
        local take = math.min(CHUNK - chunkLength(self.chunk), #data - pos + 1)
        chunkUpdate(self.chunk, data:sub(pos, pos + take - 1))
        pos = pos + take
    end
    return self
end

function Hasher:digest()
    local out = chunkOutput(self.chunk)
    for i = #self.stack, 1, -1 do
        out = parentOutput(self.stack[i], chainingValue(out))
    end
    local s = compress(out.cv, out.m, 0, out.len, bor(out.flags, ROOT))
    local bytes = {}
    for i = 1, 8 do
        local w = s[i]
        for shift = 0, 24, 8 do table.insert(bytes, string.char(band(rshift(w, shift), 0xFF))) end
    end
    return table.concat(bytes)
end

function Hasher:hex()
    return (self:digest():gsub(".", function(c) return string.format("%02x", c:byte()) end))
end

return {
    new = Hasher.new,
    digest = function(data) return Hasher.new():update(data):digest() end,
}
