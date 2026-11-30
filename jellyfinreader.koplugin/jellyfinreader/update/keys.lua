--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 22:11:35.854355
+ Revised: 	2026/11/30 22:11:35.854355
]]

--[[--
Jellyfin reader release keys: the Ed25519 public keys (hex, 32 bytes) whose signatures the updater
accepts. The first signs every release; the second is a backup kept apart, used only to replace a
lost or stolen first key. tools/koreader-jellyfin-reader-sign.py reads this file too.
--]]--

return {
    "53dade3b1860943b6fa58046075aa268822292852c7277c11c0dbd6c4b541d6d",
    "9c09daf2e84a51123ecbc09768e30e34c17b68057a53562c96458951fa452878",
}
