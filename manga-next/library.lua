-- ------------------------------------------------------------------------------
--+ Authors: 	Ran# <ran.hash@proton.me>
--+ Created: 	2026/11/29 21:29:26.626720
--+ Revised: 	2026/11/29 21:29:26.626720
-- ------------------------------------------------------------------------------

--[[--
manga-next library: the chapter files on the device, grouped by series.
Usage: local Library = dofile(".../library.lua")(core)
--]]--

local DocSettings = require("docsettings")
local lfs = require("libs/libkoreader-lfs")

return function(M)
    local Library = {}

    -- { [series] = { [n] = { path, opened } } } for the chapter files directly in dir.
    function Library.listChapters(dir)
        local by_series = {}
        if lfs.attributes(dir, "mode") ~= "directory" then return by_series end
        for name in lfs.dir(dir) do
            local series, n = M.parseChapterName(name)
            if series then
                local path = dir .. "/" .. name
                by_series[series] = by_series[series] or {}
                by_series[series][n] = { path = path, opened = DocSettings:hasSidecarFile(path) }
            end
        end
        return by_series
    end

    -- { [n] = { path, opened } } for one series.
    function Library.chaptersOf(series)
        return Library.listChapters(M.seriesDir(series))[series] or {}
    end

    -- Folders that may hold chapters: the series folders, or just the manga folder itself.
    function Library.chapterFolders()
        local root = M.CONFIG.manga_dir
        if not M.CONFIG.series_folders then return { root } end
        local dirs = {}
        if lfs.attributes(root, "mode") ~= "directory" then return dirs end
        for name in lfs.dir(root) do
            local dir = root .. "/" .. name
            if name:sub(1, 1) ~= "." and lfs.attributes(dir, "mode") == "directory" then table.insert(dirs, dir) end
        end
        return dirs
    end

    return Library
end
