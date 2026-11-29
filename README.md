[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/11/29 20:56:25.758293 )
[//]: # (+ Revised: 	2026/11/29 21:44:01.492660 )
[//]: # ( ---------------------------------------------------------------------- )

<div align="center">

# koreader-manga-next

### The next chapter is already on your e-reader

A small add-on for [KOReader](https://koreader.rocks) that reads manga from your own
[Jellyfin](https://jellyfin.org) server one chapter at a time. It keeps the next chapter ready,
clears the ones you've read, and fetches new releases by itself, so your e-reader never fills up.

[![Download koreader-manga-next](https://img.shields.io/badge/Download-koreader--manga--next-2f6f5e?style=for-the-badge)](https://github.com/Ran-n/koreader-manga-next/releases/latest)

[![GitHub-releases](https://img.shields.io/badge/GitHub-releases-181717?style=flat-square&logo=github)](https://github.com/Ran-n/koreader-manga-next/releases)
[![GitLab-releases](https://img.shields.io/badge/GitLab-releases-FC6D26?style=flat-square&logo=gitlab)](https://gitlab.com/Ran-n/koreader-manga-next/-/releases)
[![Codeberg-releases](https://img.shields.io/badge/Codeberg-releases-2185D0?style=flat-square&logo=codeberg)](https://codeberg.org/ran-n/koreader-manga-next/releases)

[![Version](https://img.shields.io/github/v/release/Ran-n/koreader-manga-next?style=flat-square)](https://github.com/Ran-n/koreader-manga-next/releases/latest)
[![Runs on KOReader](https://img.shields.io/badge/runs%20on-KOReader-555?style=flat-square)](https://koreader.rocks)
[![Status: early](https://img.shields.io/badge/status-early-orange?style=flat-square)](CHANGELOG.md)
[![License: PBL v2.0](https://img.shields.io/badge/license-PBL%20v2.0-blue?style=flat-square)](LICENSE)

[Why](#why-koreader-manga-next) · [How it works](#a-reading-session) · [Install](#install) ·
[Getting started](#getting-started) · [Settings](#settings) · [Privacy](#privacy-and-your-data) ·
[Questions](#questions) · [Tests](#run-the-tests)

</div>

> [!NOTE]
> Early version. The chapter lookup and download have been tested against a real Jellyfin server,
> and the pure logic has unit tests; the behaviour inside KOReader (opening, cleaning up, checking
> for new chapters) has not been tried on a device yet. See the [changelog](CHANGELOG.md).

---

## Why koreader-manga-next?

A long manga runs to a thousand chapters or more, far more than an e-reader should hold, and
KOReader's catalogue sync can't tell a chapter from a book: it would fill the device with whatever
was added last. This add-on keeps manga on demand instead.

- **Always the next chapter.** Open chapter 100 and chapter 101 downloads in the background.
- **Space stays free.** Chapters older than the one before the chapter you open are deleted.
- **New releases arrive on their own.** When you've caught up, the add-on looks for the next chapter
  whenever the device wakes or connects to Wi-Fi, and downloads it as soon as your server has it.
- **One tap to keep reading.** At the end of a chapter, **Open next file** opens the next one,
  fetching it first if needed.
- **Only your server.** It talks to the Jellyfin catalogue you already use in KOReader, with the same
  address and login. Nothing else is contacted.

---

## A reading session

1. You open KOReader's catalogue, search for `0100` and download *One Piece - Chapter 0100*.
   The add-on saves it in your KOReader home folder, next to your books.
2. You open it. A few seconds later chapter 101 is there too; you keep reading.
3. At the end, KOReader asks what to do; you tap **Open next file** and chapter 101 opens.
   Chapter 102 starts downloading, and chapter 99 is deleted.
4. Weeks later you've read everything. When chapter 1201 comes out and your server has it, the next
   time the e-reader wakes with Wi-Fi it downloads the chapter and shows
   "One Piece: chapter 1201 is on the Kindle."

---

## Install

You need KOReader on your e-reader, a Jellyfin server with the official
[OPDS plugin](https://github.com/jellyfin/jellyfin-plugin-opds), and your manga in a Jellyfin
**Books** library, one file per chapter, named `<Series> - Chapter NNNN.cbz`
(for example `One Piece - Chapter 0101.cbz`).

1. Download `koreader-manga-next-<version>.zip` from the
   [latest release](https://github.com/Ran-n/koreader-manga-next/releases/latest) and unpack it.
2. Connect the e-reader to your computer and close KOReader.
3. Copy `2-manga-next.lua` and the `manga-next` folder into `koreader/patches/` on the e-reader
   (create the `patches` folder if it isn't there).
4. Start KOReader. User patches load at start-up.

To remove it, delete those two items from `koreader/patches/`.

---

## Getting started

1. In KOReader, add your Jellyfin catalogue if you haven't yet: **OPDS catalog › Add catalog**,
   URL `http://<your-server>:8096/opds/Books/RecentlyAdded`, with your Jellyfin user and password.
2. Open the catalogue, search for the chapter you want to start at (`0100` works) and download it.
3. Open it and keep reading; the next chapter follows.
4. Optional: if you also sync books from the same catalogue, limit the file types that Sync downloads
   (in the OPDS catalogue's sync settings) to your book formats, for example `epub, azw3, mobi, pdf`,
   so Sync leaves chapters to this add-on.

---

## Settings

Change them on the e-reader in **Tools → Manga next** (in the file browser or while reading).
Each change applies at once and is kept in KOReader's settings, so updating the add-on doesn't
reset it. **Reset to defaults** goes back to the values below, which are at the top of
`manga-next/core.lua`.

| Menu item | Setting | Default | What it does |
| --- | --- | --- | --- |
| Fetch chapters automatically | `enabled` | on | Off: nothing is downloaded or deleted, and **Open next file** works as usual |
| Catalogue | `catalog_title` | first Jellyfin one | Which KOReader catalogue's address and login to use |
| Chapters kept ready | `ahead` | `1` | Chapters kept ready after the one you're reading, 1–10 (more helps when you read offline) |
| Read chapters kept | `keep_behind` | `1` | Read chapters kept before the one you're reading, 0–10 |
| Check for new chapters every | `check_interval` | 30 min | Time between checks for new chapters, 5 min to 24 h |
| Chapter folder | `manga_dir` | home folder | Folder that holds the chapters |
| One folder per series | `series_folders` | off | On: each series gets its own subfolder of the chapter folder |

**Check for new chapters now** looks for new chapters straight away. Changing the folder settings
doesn't move chapters you already have.

---

## Privacy and your data

- **Only your server.** The add-on contacts the Jellyfin address of your KOReader catalogue and
  nothing else. No account, no telemetry.
- **Your login stays where it is.** It reads the catalogue's address, user and password from
  KOReader's own `opds.lua`; it stores no copy.
- **Plain HTTP is plain.** If your catalogue address is `http://`, the login and the chapters cross
  the network unencrypted, as they already do for KOReader's catalogue.

> [!WARNING]
> Chapters older than `keep_behind` before the one you open are **deleted from the e-reader**,
> together with KOReader's notes and highlights for them. They stay on your server and can be
> downloaded again. Only files named `<Series> - Chapter NNNN.cbz` in the chapter folder are ever
> deleted; books and other files in your home folder are never touched.

---

## Questions

<details><summary><b>Is it free?</b></summary>

Yes for personal and non-commercial use. Commercial use shares revenue with the authors; see the
[license](LICENSE).
</details>

<details><summary><b>Do I need an account or a key?</b></summary>

No. It uses the Jellyfin login you already gave KOReader's catalogue.
</details>

<details><summary><b>Which devices does it work on?</b></summary>

Any device that runs KOReader with user patches. It was written on a Kindle; chapters go into your
KOReader home folder on any device.
</details>

<details><summary><b>Does it replace KOReader's catalogue Sync?</b></summary>

For manga, yes. Sync downloads whatever was added last and can't tell chapters from books; keep
Sync for books by limiting its file types (see [Getting started](#getting-started)).
</details>

<details><summary><b>Why can't it find a chapter?</b></summary>

It searches the catalogue for the exact title `<Series> - Chapter NNNN`. Check that Jellyfin shows
the chapter with that name (if Jellyfin takes the name from the file's built-in info, that title
must match too), and that your server has that chapter at all.
</details>

<details><summary><b>How do I update it?</b></summary>

Replace the two items in `koreader/patches/` with the new ones, with KOReader closed.
</details>

<details><summary><b>How do I report a problem?</b></summary>

See [Reporting Bugs](CONTRIBUTING.md#reporting-bugs) and open an issue on
[GitHub](https://github.com/Ran-n/koreader-manga-next/issues),
[GitLab](https://gitlab.com/Ran-n/koreader-manga-next/-/issues) or
[Codeberg](https://codeberg.org/ran-n/koreader-manga-next/issues).
</details>

---

## Run the tests

The pure logic is tested off the device with [uv](https://docs.astral.sh/uv/) and
[lupa](https://github.com/scoder/lupa) (Lua in Python):

```sh
git clone https://github.com/Ran-n/koreader-manga-next.git
cd koreader-manga-next
uv run --no-project --with pytest --with lupa pytest tests -q
```

---

## Contributing

Contributions are welcome; [CONTRIBUTING.md](CONTRIBUTING.md) explains how. Contributors are recorded
in [CONTRIBUTORS](CONTRIBUTORS), which is also the license's revenue-share record.

---

## Technical details

| Document | What's in it |
| --- | --- |
| [`2-manga-next.lua`](2-manga-next.lua) | The patch KOReader loads: behaviour and hooks |
| [`manga-next/core.lua`](manga-next/core.lua) | Default settings and pure helpers (names, search, what to keep) |
| [`manga-next/fetch.lua`](manga-next/fetch.lua) | Catalogue search and downloads, run in a subprocess |
| [`manga-next/library.lua`](manga-next/library.lua) | The chapter files on the e-reader, grouped by series |
| [`manga-next/settings.lua`](manga-next/settings.lua) | Saved settings: defaults, checks and reset |
| [`manga-next/menu.lua`](manga-next/menu.lua) | The Tools → Manga next menu |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to report problems and submit changes |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each version |
| [CONTRIBUTORS](CONTRIBUTORS) | Who owns and shares in the project |

**Built with:** Lua on KOReader's user-patch mechanism; tests in Python with pytest and lupa.

---

## License

[PayBack License (PBL) v2.0](LICENSE): free for personal and non-commercial use; commercial use
shares revenue with the contributors.
