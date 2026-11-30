<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/29 20:56:25.758293
+ Revised: 	2026/11/30 22:23:58.453110
-->

<div align="center">

# koreader-jellyfin-reader

### Your Jellyfin books, comics and manga on your e-reader, streamed or downloaded

A [KOReader](https://koreader.rocks) plugin for your own [Jellyfin](https://jellyfin.org) server.
Browse your book libraries, stream a comic page by page or a book without keeping it, or keep the next items
of a series downloaded so you can read offline. When you finish one, the next one opens, and your
progress goes back to Jellyfin.

[![Download koreader-jellyfin-reader](https://img.shields.io/badge/Download-koreader--jellyfin--reader-2f6f5e?style=for-the-badge)](https://github.com/Ran-n/koreader-jellyfin-reader/releases/latest)

[![GitHub-releases](https://img.shields.io/badge/GitHub-releases-181717?style=flat-square&logo=github)](https://github.com/Ran-n/koreader-jellyfin-reader/releases)
[![GitLab-releases](https://img.shields.io/badge/GitLab-releases-FC6D26?style=flat-square&logo=gitlab)](https://gitlab.com/Ran-n/koreader-jellyfin-reader/-/releases)
[![Codeberg-releases](https://img.shields.io/badge/Codeberg-releases-2185D0?style=flat-square&logo=codeberg)](https://codeberg.org/ran-n/koreader-jellyfin-reader/releases)

[![Version](https://img.shields.io/github/v/release/Ran-n/koreader-jellyfin-reader?style=flat-square)](https://github.com/Ran-n/koreader-jellyfin-reader/releases/latest)
[![Runs on KOReader](https://img.shields.io/badge/runs%20on-KOReader-555?style=flat-square)](https://koreader.rocks)
[![Needs: Jellyfin Reader plugin](https://img.shields.io/badge/needs-Jellyfin%20Reader%20plugin-6b4fbb?style=flat-square)](https://github.com/Ran-n/jellyfin-plugin-reader)
[![Status: early](https://img.shields.io/badge/status-early-orange?style=flat-square)](CHANGELOG.md)
[![License: PBL v2.0](https://img.shields.io/badge/license-PBL%20v2.0-blue?style=flat-square)](LICENSE)

[Why](#why-koreader-jellyfin-reader) · [How it works](#a-reading-session) · [Install](#install) ·
[Getting started](#getting-started) · [Settings](#settings) · [Privacy](#privacy-and-your-data) ·
[Questions](#questions) · [Check a download](#check-a-download) · [Tests](#run-the-tests)

</div>

> [!NOTE]
> Early version, in use on a Kindle with KOReader 2026.07. The plugin's logic and flows have unit
> tests with stand-ins for KOReader, and browsing, streaming, downloading and following another
> device's position were tried in the real KOReader. See the [changelog](CHANGELOG.md).

---

## Why koreader-jellyfin-reader?

KOReader's OPDS catalogue downloads whole files and knows nothing about series: it can't tell
chapter 101 from a novel, can't open "the next one" and never tells Jellyfin what you read. This
plugin talks to Jellyfin's **Reader** plugin instead, which knows your libraries, series and
reading order.

- **Stream or download, like a video app.** Comics and manga (CBZ) can be streamed page by page,
  nothing stored. Books stream too: opened where you left off and deleted when you close them.
  Anything can be downloaded to read offline.
- **Always the next one.** Open an item of a series and the next one downloads in the background;
  **Open next file** at the end opens it, fetching it first if needed. Streaming moves on by itself
  when you turn past the last page.
- **Space stays free.** Read items of a series beyond the last one are deleted, and so is what was
  fetched ahead of a place you jumped away from (only files this plugin downloaded; never your
  other books).
- **New releases arrive on their own.** When you've caught up, the plugin checks when the device
  wakes or connects to Wi-Fi, and downloads the next item once your server has it.
- **Progress in Jellyfin.** Finished items are marked read in Jellyfin, and the browser shows how far
  you got. Progress made offline is sent later. A downloaded item opens where another device left it
  (a second or two after it opens, unless you've turned a page by then).
- **Books, comics and manga alike.** EPUB, PDF, MOBI, CBZ and the rest open in KOReader as usual.
- **Updates itself.** Once a day it looks for a newer release, and installs it when you say so, after
  checking that it is signed with the project's release key.

---

## A reading session

1. **Tools › Jellyfin reader › Browse Jellyfin › Manga › One Piece** lists every chapter in reading
   order, with what's on the device and how far you got.
2. You tap the search button (top left), type `100`, and chapter 100's buttons appear. You choose
   **Stream**: pages appear one by one, the next one already fetched while you read. Swiping past
   the last page marks it read in Jellyfin and streams chapter 101. Closing the stream brings you
   back to the same page of the chapter list.
3. Before a trip you choose **Download and open** on chapter 150 instead. Chapter 151 downloads in
   the background, so it's there on the plane; **Open next file** opens it.
4. Weeks later chapter 1201 comes out. Next time the e-reader wakes with Wi-Fi it's downloaded.
5. In **Libros** you tap a novel and **Download and open**; it opens like any book.

---

## Install

You need KOReader on your e-reader and a Jellyfin server (10.11) with the
[Reader plugin](https://github.com/Ran-n/jellyfin-plugin-reader) and your books, comics or manga in
Jellyfin **Books** libraries. Series come from the files' metadata (ComicInfo `Series` and `Number`
for comics, Calibre `series` and `series_index` for EPUB).

1. Download `koreader-jellyfin-reader-<version>.zip` from the
   [latest release](https://github.com/Ran-n/koreader-jellyfin-reader/releases/latest) and unpack it.
2. Connect the e-reader to your computer and close KOReader.
3. Copy the `jellyfinreader.koplugin` folder into `koreader/plugins/` on the e-reader.
4. Start KOReader.

From 0.4 on, the plugin finds its own updates (**Tools › Jellyfin reader › Updates**); copy a newer
release by hand only if you turned that off.

If you used an earlier version (0.2 or older, a user patch), remove `2-manga-next.lua` and the
`manga-next` folder from `koreader/patches/`: this plugin replaces them, and takes over their settings.
Chapters it downloaded are picked up again when you open them from the browser, without
downloading them twice.

---

## Getting started

1. In KOReader, add your Jellyfin as an OPDS catalogue if you haven't yet: **Search › OPDS catalog ›
   +**, URL `http://<your-server>:8096/opds`, with your Jellyfin user and password. The plugin uses
   this address and login: the first catalogue with a login whose address has `/opds`, or the one
   you pick in **Tools › Jellyfin reader › Server**.
2. Open **Tools › Jellyfin reader › Browse Jellyfin**.
3. Pick a library, a series and an item; choose **Stream**, **Download and open** or **Download**.
   The search button (top left) finds a name, or a number such as `100` (chapter 0100, not 1000),
   in the list on screen; one match opens straight away.

---

## Settings

On the e-reader in **Tools › Jellyfin reader**. Each change applies at once and is kept in
KOReader's settings. **Reset to defaults** goes back to the values below (top of `core.lua`).

| Menu item | Setting | Default | What it does |
| --- | --- | --- | --- |
| Fetch and tidy automatically | `enabled` | on | Off: nothing is downloaded, deleted or checked in the background |
| Server | `catalog_title` | first Jellyfin catalogue | Which KOReader catalogue's address and login to use |
| Kept ready after the one being read | `ahead` | `1` | Items of a series downloaded ahead, 0–10 (0: only when you ask) |
| Read ones kept | `keep_behind` | `1` | Read items of a series kept on the device, 0–10 |
| Check for new ones every | `check_interval` | 30 min | Time between checks for new items, 5 min to 24 h |
| Show covers when browsing | `show_covers` | on | Covers beside libraries, series and items; off: plain lists, more per page |
| Sync reading progress with Jellyfin | `report_progress` | on | Marks finished items read, keeps your place, and opens downloaded items where another device left them |
| Download folder | `folder` | home folder | Where downloads go |
| One folder per series | `series_folders` | off | On: each series gets its own subfolder |
| Updates › Check for updates automatically | `check_updates` | on | Once a day, with Wi-Fi, asks GitHub and GitLab for a newer release |

**Check for new ones now** checks straight away. **Updates** shows the version and the last check, with
**Check now**, **Stop skipping** a version you skipped, and **Update and restart**. **About** shows the
version, author, license and the project's addresses.

---

## Privacy and your data

- **Your server, and the update check.** The plugin contacts the Jellyfin address of your KOReader
  catalogue. Once a day it also asks GitHub and GitLab for the latest release, sending only the plugin's
  name and version (turn it off in **Updates**). No account, no telemetry.
- **Your login stays where it is.** It reads the address, user and password from KOReader's own
  `opds.lua`; it stores no copy.
- **What it keeps:** `koreader/settings/jellyfinreader.lua` lists the files it downloaded and any
  progress waiting to be sent; the last update check and a skipped version sit with its settings.
- **Updates are checked twice.** Before anything of a new release is downloaded, its signature must hold
  for that version, file name and checksum under the release key built into the plugin; after the
  download, the bytes must match both. Anything else is deleted and named.
- **Plain HTTP is plain.** With an `http://` address the login, pages and files cross the network
  unencrypted, as they already do for KOReader's catalogue.

> [!WARNING]
> Read items of a series beyond **Read ones kept** are **deleted from the e-reader**, together with
> KOReader's notes and highlights for them. So are unopened items fetched ahead of a place you left
> (reading chapter 1, then jumping to 1000, deletes the chapter 2 fetched ahead of 1). They stay on your server. Only files this plugin
> downloaded are ever deleted, and books without a series never are.

---

## Questions

<details><summary><b>Do I need the server plugin?</b></summary>

Yes. Jellyfin alone has no reading order, no "next item", no page streaming and no way to report
progress for books; the [Reader plugin](https://github.com/Ran-n/jellyfin-plugin-reader) adds them.
</details>

<details><summary><b>Can I stream EPUB or PDF?</b></summary>

Yes, though not page by page: KOReader lays a book out from the whole file. **Stream** downloads it
to a scratch folder (`koreader/jellyfinreader-stream`), opens it where Jellyfin says you were, and
deletes it when you close it, after sending your progress. KOReader's own record of the book
(position, highlights) is kept, so streaming it again resumes exactly. A book already on the device
offers **Open** instead. CBR (RAR) comics stream the same way.
</details>

<details><summary><b>What does streaming lack?</b></summary>

Streamed pages are shown in KOReader's image viewer: zoom and pan work, but there are no
highlights, bookmarks or reading modes. Download the item for the full reader.
</details>

<details><summary><b>Does it work away from home?</b></summary>

Yes, if your Jellyfin is reachable from outside and the catalogue address is the outside one.
Downloaded items work with no network at all.
</details>

<details><summary><b>Is it free?</b></summary>

Yes for personal and non-commercial use. Commercial use shares revenue with the authors; see the
[license](LICENSE).
</details>

---

## Check a download

Every release file has a `.b3` (BLAKE3) and a `.minisig` beside it. Check one by hand with
[minisign](https://jedisct1.github.io/minisign/):

```
minisign -Vm koreader-jellyfin-reader-<version>.zip -P RWTBqi5qy4YpF1Pa3jsYYJQ7b6WARgdaomiCIpKFLHJ3wRwNvWxLVB1t
```

That key signs every release. If it is ever lost, releases are signed with the backup key
`RWS4/DsD6YMDRZwJ2vLoSlESPsvAl2jjDjTBe2gFelNWLJZFiVH6RSh4`, which the plugin trusts too.

---

## Run the tests

```
uv run pytest tests -q
```

They load the plugin's Lua files in Lua through [lupa](https://github.com/scoder/lupa), with
stand-ins for KOReader's modules; the updater's run in LuaJIT with a real libcrypto. Lint with
`uv run ruff check tests tools`. CI also runs the plugin in the real KOReader against a fake Jellyfin
(`tests/e2e/`). Releases: see [CONTRIBUTING](CONTRIBUTING.md#releases).

## Files

| File | What it holds |
| --- | --- |
| `jellyfinreader.koplugin/main.lua` | Wiring and KOReader hooks (menu, reader events, Open next file) |
| `jellyfinreader.koplugin/jellyfinreader/` | The modules below, kept in a subfolder so their names never clash with other plugins' modules |
| `reading.lua`, `bookstream.lua`, `follow.lua` | The flows: stream, download, next item, progress, checks; books read without keeping them; going to where another device left a book |
| `api.lua`, `http.lua` | The Reader API client and the HTTP request |
| `jobs.lua`, `background.lua` | Network work and the subprocess that runs it |
| `store.lua`, `library.lua`, `retention.lua` | What was downloaded, tidying (which items go), queued progress |
| `browser.lua`, `listview.lua`, `covermenu.lua`, `cover.lua` | Library browser; its list, levels and search box; its cover list; fetching and drawing a cover |
| `streamer.lua`, `menu.lua` | Page streaming; settings menu |
| `core.lua`, `settings.lua` | Defaults and pure helpers; saved settings |
| `update/` | The updater: release check (`release.lua`), HTTPS (`fetch.lua`), BLAKE3, BLAKE2b, Ed25519 and minisign checks, verified download, install, its state (`updater.lua`) and its KOReader wiring (`koreader.lua`); `keys.lua` holds the release keys |
| `tools/build-release.py`, `tools/koreader-jellyfin-reader-sign.py` | The release zip and its `.b3`; release keys and signatures |
| `tests/e2e/` | The end-to-end test: a fake Jellyfin, the driver KOReader runs as a user patch, and the runner |

## License

[PayBack License (PBL) v2.0](LICENSE). Ownership and revenue shares: [CONTRIBUTORS](CONTRIBUTORS).
