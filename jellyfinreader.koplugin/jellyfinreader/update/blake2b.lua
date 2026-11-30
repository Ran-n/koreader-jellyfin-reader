--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:34.547472
+ Revised: 	2026/11/30 22:11:34.547472
]]

--[[--
BLAKE2b-512 in LuaJIT with 64-bit integers (FFI): what a minisign file signature covers.
Incremental, so a download is hashed as it arrives. Little-endian hosts only (every e-reader).
Usage: local Blake2b = dofile(".../blake2b.lua")
  local h = Blake2b.new(); h:update(data) ...; h:digest() -> the 64 bytes
--]]--

local bit = require("bit")
local ffi = require("ffi")
local bxor, ror, bnot = bit.bxor, bit.ror, bit.bnot

assert(ffi.abi("le"), "BLAKE2b here needs a little-endian system")

local u64 = ffi.typeof("uint64_t")
local IV = {
    0x6a09e667f3bcc908ULL, 0xbb67ae8584caa73bULL, 0x3c6ef372fe94f82bULL, 0xa54ff53a5f1d36f1ULL,
    0x510e527fade682d1ULL, 0x9b05688c2b3e6c1fULL, 0x1f83d9abfb41bd6bULL, 0x5be0cd19137e2179ULL,
}
local SIGMA = {
    { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 },
    { 14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3 },
    { 11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4 },
    { 7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8 },
    { 9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13 },
    { 2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1, 9 },
    { 12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11 },
    { 13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10 },
    { 6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5 },
    { 10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0 },
}
local BLOCK = 128

local function g(v, a, b, c, d, x, y)
    v[a] = v[a] + v[b] + x; v[d] = ror(bxor(v[d], v[a]), 32)
    v[c] = v[c] + v[d]; v[b] = ror(bxor(v[b], v[c]), 24)
    v[a] = v[a] + v[b] + y; v[d] = ror(bxor(v[d], v[a]), 16)
    v[c] = v[c] + v[d]; v[b] = ror(bxor(v[b], v[c]), 63)
end

local block_words = ffi.new("uint64_t[16]")

local function compress(h, block, counter, last)
    ffi.fill(block_words, BLOCK)
    ffi.copy(block_words, block, #block)
    local m, v = {}, {}
    for i = 0, 15 do m[i] = block_words[i] end
    for i = 0, 7 do v[i], v[i + 8] = h[i], IV[i + 1] end
    v[12] = bxor(v[12], u64(counter))
    if last then v[14] = bnot(v[14]) end
    for round = 0, 11 do
        local s = SIGMA[round % 10 + 1]
        g(v, 0, 4, 8, 12, m[s[1]], m[s[2]]); g(v, 1, 5, 9, 13, m[s[3]], m[s[4]])
        g(v, 2, 6, 10, 14, m[s[5]], m[s[6]]); g(v, 3, 7, 11, 15, m[s[7]], m[s[8]])
        g(v, 0, 5, 10, 15, m[s[9]], m[s[10]]); g(v, 1, 6, 11, 12, m[s[11]], m[s[12]])
        g(v, 2, 7, 8, 13, m[s[13]], m[s[14]]); g(v, 3, 4, 9, 14, m[s[15]], m[s[16]])
    end
    for i = 0, 7 do h[i] = bxor(h[i], v[i], v[i + 8]) end
end

local Hasher = {}
Hasher.__index = Hasher

function Hasher.new()
    local h = {}
    for i = 0, 7 do h[i] = IV[i + 1] end
    h[0] = bxor(h[0], 0x01010040ULL) -- parameter block: 64-byte digest, no key, fanout and depth 1
    return setmetatable({ h = h, buffer = "", counter = 0 }, Hasher)
end

-- A full buffered block is compressed only once more input follows: the last block is special.
function Hasher:update(data)
    local pos = 1
    while pos <= #data do
        if #self.buffer == BLOCK then
            self.counter = self.counter + BLOCK
            compress(self.h, self.buffer, self.counter, false)
            self.buffer = ""
        end
        local take = math.min(BLOCK - #self.buffer, #data - pos + 1)
        self.buffer = self.buffer .. data:sub(pos, pos + take - 1)
        pos = pos + take
    end
    return self
end

function Hasher:digest()
    local h = {}
    for i = 0, 7 do h[i] = self.h[i] end
    compress(h, self.buffer, self.counter + #self.buffer, true)
    local out = ffi.new("uint64_t[8]")
    for i = 0, 7 do out[i] = h[i] end
    return ffi.string(out, 64)
end

return {
    new = Hasher.new,
    digest = function(data) return Hasher.new():update(data):digest() end,
}
