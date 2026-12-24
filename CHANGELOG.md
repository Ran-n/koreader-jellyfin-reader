<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/29 20:56:26.779511
+ Revised: 	2026/12/24 01:12:43.999120
-->

# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Added `tools/ci.sh`, which runs the checks CI runs: `tests` (pytest and the lint) and `e2e` (the end-to-end test in the real KOReader, on Linux); `bash tools/ci.sh` before a push runs the first, and the second too where KOReader is set up

### Changed

- Changed the checks to run on the PC before each push; GitHub runs them only for pull requests and by hand, and the end-to-end test, which needs Linux, also for version tags
- Changed the GitHub workflow to call `tools/ci.sh` instead of inline commands, so local and CI checks cannot drift

### Removed

- Removed the GitLab pipeline, which repeated the tests and the lint
- Removed Codeberg from the About menu, the README and the release steps; the plugin is published on GitHub and GitLab only

## [0.4.1] - 2026-12-04

### Fixed

- An item Jellyfin no longer has (deleted, or re-imported under a new id) no longer shows "server answered 404"
  on every open and check: its waiting reading progress is dropped, and its position and next-item lookups are
  skipped, noted only in KOReader's log (`crash.log`)

## [0.4.0] - 2026-11-30

### Added

- Added the updater: once a day, with Wi-Fi, the plugin asks GitHub and GitLab for a newer release and offers it; it installs it only after checking its minisign signature and BLAKE3 checksum before and after the download, then asks to restart KOReader
- Added Tools → Jellyfin reader → Updates (version, last check, Check for updates automatically, Check now, Stop skipping, Update and restart) and About (version, author, license, addresses)
- Added `.minisig` signatures to every release file, with the release keys in the README to check a download by hand
- Added `tools/build-release.py` and `tools/koreader-jellyfin-reader-sign.py` for building and signing a release, and a Releases section in CONTRIBUTING
- Added continuous integration on GitHub and GitLab running the tests and the linter, and an end-to-end test on GitHub that runs the plugin in the real KOReader against a fake Jellyfin: browse, download and open, the next chapter fetched ahead, streaming and progress

### Changed

- Changed the plugin to read each of its files once at start, so an installed update never mixes with the running code before KOReader restarts
- Changed the tests to run with `uv run pytest tests -q`, with their libraries in `pyproject.toml`

## [0.3.0] - 2026-11-30

### Added

- Added a browser for Jellyfin's book libraries: libraries, series in reading order and items, showing what's on the device and how far you read
- Added covers beside libraries, series and items in the browser, with the Show covers when browsing setting to turn them off; a list shows at once and its covers follow, with a letter box for items without one
- Added the item's cover above its Open, Stream and Download buttons
- Added a search button to the browser that finds a name, or a number whatever its leading zeros, in the list on screen
- Added a page kept per browser level: going back or closing a stream shows the page you left, and lists aren't asked again while the browser is open
- Added page-by-page streaming of CBZ comics and manga, which fetches the next page while you read and moves on to the next item after the last page
- Added streaming of books and other non-CBZ items: downloaded to a scratch folder, opened where Jellyfin says you were, and deleted when closed, keeping KOReader's position and highlights
- Added downloads of any book, comic or manga, with the next items of a series kept ready for offline reading
- Added Open next file for downloaded series items, fetching the next item when it isn't on the device yet
- Added deletion of read series items beyond the ones kept, and of items fetched ahead of a place you jumped away from, limited to files this plugin downloaded
- Added checks for new items on start, wake-up and Wi-Fi connect
- Added reading progress sent to Jellyfin, queued while offline, and downloaded items opening where another device left them
- Added the Tools → Jellyfin reader menu with every setting, kept across updates
- Added the fix for KOReader's own catalogue showing nothing with Jellyfin feeds (byte order mark)

### Changed

- Renamed the project from koreader-manga-next to koreader-jellyfin-reader (the old addresses redirect)
- Changed the add-on from a manga-only user patch into a KOReader plugin (`jellyfinreader.koplugin`) for any book, comic or manga, which needs the Reader plugin on the Jellyfin server
- Changed how the next item is found: Jellyfin's reading order instead of searching the catalogue for a chapter file name

### Removed

- Removed the `2-manga-next.lua` user patch and its `manga-next` folder; delete them from `koreader/patches/` when installing the plugin; its settings are carried over and removed from KOReader's settings

## [0.2.1] - 2026-11-29

### Fixed

- Fixed KOReader showing nothing when a Jellyfin catalogue is opened or synced: Jellyfin starts its feeds with a byte order mark, which KOReader doesn't read

## [0.2.0] - 2026-11-29

### Added

- Added the Tools → Manga next menu to change every setting on the e-reader, kept across updates
- Added the `enabled` setting to stop fetching and deleting chapters without removing the add-on
- Added Check for new chapters now and Reset to defaults to the menu
- Added the `series_folders` setting to keep one subfolder per series, as before

### Changed

- Changed where chapters are kept: directly in KOReader's home folder instead of one subfolder per series

## [0.1.1] - 2026-11-29

### Changed

- Changed the default number of chapters kept ready after the one you read from two to one (`ahead`)

## [0.1.0] - 2026-11-29

### Added

- Added the KOReader user patch `2-manga-next.lua`, which keeps the next two chapters of the manga you read ready on the device
- Added deletion of chapters older than the one before the chapter you open, so a series takes only a few chapters of space
- Added "Open next file" support at the end of a chapter: it opens the next chapter, downloading it first when needed
- Added a check for new chapters at start-up, wake-up and Wi-Fi connect, at most every 30 minutes
- Added saving of chapters downloaded by hand from the OPDS catalogue into their series folder
- Added chapter lookup through the search of Jellyfin's OPDS plugin, using the catalogue's address and login from KOReader
- Added automatic choice of the first Jellyfin catalogue in KOReader when `catalog_title` is not set
- Added one folder per series inside KOReader's home folder for the chapters, unless `manga_dir` names another folder
- Added unit tests for the patch's pure helpers, run off-device with lupa
