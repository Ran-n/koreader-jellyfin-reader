[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/11/29 20:56:26.779511 )
[//]: # (+ Revised: 	2026/11/29 22:31:27.290934 )
[//]: # ( ---------------------------------------------------------------------- )

# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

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
