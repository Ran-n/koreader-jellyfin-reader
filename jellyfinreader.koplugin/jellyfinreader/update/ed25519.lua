--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:35.232261
+ Revised: 	2026/11/30 22:11:35.232261
]]

--[[--
Ed25519 signature check through the libcrypto KOReader ships (LibreSSL; OpenSSL works the same), by
its EVP interface: a raw public key and a one-shot DigestVerify.
Usage: local Ed25519 = dofile(".../ed25519.lua")(libcrypto)
  libcrypto: an ffi.load'ed libcrypto, or nil for KOReader's own (ffi.loadlib("crypto", "57")).
  Ed25519.verify(public_key, message, signature) -> true when the 64-byte signature holds for
  message under the 32-byte public key; false otherwise (a malformed key or signature included).
--]]--

local ffi = require("ffi")

local DECLARATIONS = {
    "typedef struct engine_st ENGINE;",
    "typedef struct evp_pkey_st EVP_PKEY;",
    "typedef struct evp_pkey_ctx_st EVP_PKEY_CTX;",
    "typedef struct evp_md_st EVP_MD;",
    "typedef struct evp_md_ctx_st EVP_MD_CTX;",
    "int OBJ_sn2nid(const char *);",
    "EVP_PKEY *EVP_PKEY_new_raw_public_key(int, ENGINE *, const unsigned char *, size_t);",
    "void EVP_PKEY_free(EVP_PKEY *);",
    "EVP_MD_CTX *EVP_MD_CTX_new(void);",
    "void EVP_MD_CTX_free(EVP_MD_CTX *);",
    "int EVP_DigestVerifyInit(EVP_MD_CTX *, EVP_PKEY_CTX **, const EVP_MD *, ENGINE *, EVP_PKEY *);",
    "int EVP_DigestVerify(EVP_MD_CTX *, const unsigned char *, size_t, const unsigned char *, size_t);",
}

-- Each on its own: KOReader's ffi/crypto_h may have declared some already (a second one is refused).
for _, declaration in ipairs(DECLARATIONS) do pcall(ffi.cdef, declaration) end

local function koreaderCrypto()
    require("ffi/loadlib")
    return ffi.loadlib("crypto", "57")
end

return function(libcrypto)
    libcrypto = libcrypto or koreaderCrypto()
    local nid = libcrypto.OBJ_sn2nid("ED25519")
    assert(nid > 0, "this libcrypto has no Ed25519")

    local Ed25519 = {}

    function Ed25519.verify(public_key, message, signature)
        if type(public_key) ~= "string" or #public_key ~= 32 or type(signature) ~= "string" or #signature ~= 64 then
            return false
        end
        local key = libcrypto.EVP_PKEY_new_raw_public_key(nid, nil, public_key, 32)
        if key == nil then return false end
        local context = libcrypto.EVP_MD_CTX_new()
        local ok = false
        if context ~= nil then
            ok = libcrypto.EVP_DigestVerifyInit(context, nil, nil, nil, key) == 1
                and libcrypto.EVP_DigestVerify(context, signature, 64, message, #message) == 1
            libcrypto.EVP_MD_CTX_free(context)
        end
        libcrypto.EVP_PKEY_free(key)
        return ok
    end

    return Ed25519
end
