#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 20:21:56.725146
Revised: 2026/11/29 20:21:56.795714
"""

"""Unit tests for manga-next/core.lua (the KOReader patch's pure helpers), run through lupa.

Run from the repository root: uv run --no-project --with pytest --with lupa pytest tests -q
"""

from pathlib import Path

import pytest
from lupa import LuaRuntime

CORE = Path(__file__).resolve().parent.parent / "manga-next" / "core.lua"
SYNTAX_CHECKED = ["2-manga-next.lua", "manga-next/fetch.lua", "manga-next/core.lua"]


@pytest.fixture(scope="module")
def lua():
    return LuaRuntime(unpack_returned_tuples=True)


@pytest.fixture(scope="module")
def core(lua):
    return lua.eval(f"dofile([[{CORE}]])")


def chapters(lua, spec):
    """spec: {n: opened} -> Lua table { [n] = { path, opened } }."""
    table = lua.table()
    for n, opened in spec.items():
        table[n] = lua.table_from({"path": f"/c/{n}.cbz", "opened": opened})
    return table


def to_list(lua_table):
    return [lua_table[i] for i in range(1, len(lua_table) + 1)]


@pytest.mark.parametrize(
    ("name", "series", "number"),
    [
        ("One Piece - Chapter 0100.cbz", "One Piece", 100),
        ("One Piece - One Piece - Chapter 0101.cbz", "One Piece", 101),
        ("Eiichiro Oda - One Piece - Chapter 1200.CBZ", "One Piece", 1200),
        ("Spy x Family - Chapter 0007.cbz", "Spy x Family", 7),
    ],
)
def test_parse_chapter_name(core, name, series, number):
    assert core.parseChapterName(name) == (series, number)


@pytest.mark.parametrize("name", ["Spare.epub", "One Piece Chapter 0100.cbz", "Chapter 5.cbz", "x - Chapter 1.pdf"])
def test_parse_chapter_name_rejects_other_files(core, name):
    assert core.parseChapterName(name) is None


def test_chapter_file_name_round_trips(core):
    name = core.chapterFileName("One Piece", 101)
    assert name == "One Piece - Chapter 0101.cbz"
    assert core.parseChapterName(name) == ("One Piece", 101)


def test_search_term_is_the_exact_title(core):
    assert core.searchTerm("One Piece", 101) == "One Piece - Chapter 0101"


def test_series_dir_replaces_unsafe_characters(core):
    core.CONFIG.manga_dir = "/mnt/us/books"
    try:
        assert core.seriesDir('Re:Zero / "Part" 2?') == "/mnt/us/books/Re_Zero _ _Part_ 2_"
    finally:
        core.CONFIG.manga_dir = None


@pytest.mark.parametrize(
    ("configured", "home", "device", "expected"),
    [
        (None, "/mnt/us/books", "/mnt/us/documents", "/mnt/us/books"),
        ("/mnt/us/manga/", "/mnt/us/books", None, "/mnt/us/manga"),
        (None, None, "/mnt/onboard", "/mnt/onboard"),
        (None, "", "/mnt/onboard", "/mnt/onboard"),
        (None, None, None, None),
    ],
)
def test_resolve_manga_dir(core, configured, home, device, expected):
    assert core.resolveMangaDir(configured, home, device) == expected


@pytest.mark.parametrize(
    ("url", "root"),
    [
        ("http://books.example.org/opds/Books/RecentlyAdded", "http://books.example.org/opds"),
        ("http://jellyfin.local:8096/opds", "http://jellyfin.local:8096/opds"),
        ("http://example.org/feed.xml", None),
    ],
)
def test_opds_root(core, url, root):
    assert core.opdsRoot(url) == root


def servers(lua, *entries):
    return lua.table_from([lua.table_from(entry) for entry in entries])


GUTENBERG = {"title": "Project Gutenberg", "url": "https://m.gutenberg.org/ebooks.opds/?format=opds"}
HOME = {"title": "Home", "url": "http://books.example.org/opds/Books/RecentlyAdded", "username": "u", "password": "p"}
OTHER = {"title": "Other", "url": "http://other.example.org/opds/Books", "username": "x", "password": "y"}


def test_pick_catalog_takes_the_first_jellyfin_catalogue(lua, core):
    picked = core.pickCatalog(servers(lua, GUTENBERG, HOME, OTHER), None)
    assert (picked.root, picked.user, picked.password) == ("http://books.example.org/opds", "u", "p")


def test_pick_catalog_by_title(lua, core):
    assert core.pickCatalog(servers(lua, HOME, OTHER), "Other").root == "http://other.example.org/opds"
    assert core.pickCatalog(servers(lua, HOME, OTHER), "Missing") is None


def test_pick_catalog_without_jellyfin_catalogues(lua, core):
    assert core.pickCatalog(servers(lua, GUTENBERG), None) is None
    assert core.pickCatalog(None, None) is None


def test_absolute_url(core):
    root = "http://jellyfin.local:8096/opds"
    assert core.absoluteUrl(root, "/opds/download/abc") == "http://jellyfin.local:8096/opds/download/abc"
    assert core.absoluteUrl(root, "http://other/x") == "http://other/x"


def test_url_encode(core):
    assert core.urlEncode("One Piece Chapter 0101") == "One%20Piece%20Chapter%200101"
    assert core.urlEncode("Re:Zero/&") == "Re%3AZero%2F%26"


FEED = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Search - Jellyfin</title>
<entry><title>One Piece - Chapter 1101</title>
  <link rel="http://opds-spec.org/acquisition" href="/opds/download/a1101" type="application/zip"/></entry>
<entry><title>One Piece - Chapter 0101</title>
  <link rel="http://opds-spec.org/image" href="/opds/cover/b"/>
  <link rel="http://opds-spec.org/acquisition" href="/opds/download/b0101?x=1&amp;y=2" type="application/zip"/></entry>
<entry><title>No link here</title></entry>
</feed>"""


def test_parse_entries_keeps_entries_with_acquisition_links(lua, core):
    entries = to_list(core.parseEntries(FEED))
    assert [(e.title, e.href) for e in entries] == [
        ("One Piece - Chapter 1101", "/opds/download/a1101"),
        ("One Piece - Chapter 0101", "/opds/download/b0101?x=1&y=2"),
    ]


def test_find_chapter_href_prefers_exact_title(core):
    entries = core.parseEntries(FEED)
    assert core.findChapterHref(entries, "One Piece", 101) == "/opds/download/b0101?x=1&y=2"
    assert core.findChapterHref(entries, "One Piece", 1101) == "/opds/download/a1101"
    assert core.findChapterHref(entries, "One Piece", 102) is None
    assert core.findChapterHref(entries, "Naruto", 101) is None


def test_find_chapter_href_falls_back_to_series_and_number(lua, core):
    entries = core.parseEntries(
        '<entry><title>Chapter 101 (One Piece)</title><link rel="http://opds-spec.org/acquisition" href="/d/1"/></entry>'
    )
    assert core.findChapterHref(entries, "One Piece", 101) == "/d/1"


def test_wanted_lists_missing_chapters_ahead(lua, core):
    assert to_list(core.wanted(100, chapters(lua, {100: True, 101: False}), 2)) == [102]
    assert to_list(core.wanted(100, chapters(lua, {}), 3)) == [101, 102, 103]
    assert to_list(core.wanted(100, chapters(lua, {101: False, 102: False}), 2)) == []


def test_stale_keeps_the_previous_chapter(lua, core):
    present = chapters(lua, {97: True, 98: True, 99: True, 100: True, 101: False})
    assert to_list(core.stale(100, present, 1)) == [97, 98]
    assert to_list(core.stale(100, chapters(lua, {99: True, 100: True}), 1)) == []


def test_reading_position(lua, core):
    assert core.readingPosition(chapters(lua, {100: True, 101: True, 102: False})) == 101
    assert core.readingPosition(chapters(lua, {100: False, 101: False})) == 100
    assert core.readingPosition(chapters(lua, {})) is None


def test_result_lines_round_trip(core):
    line = core.formatResultLine("err", "One Piece", "server\tanswered\n500")
    assert line == "err\tOne Piece\tserver answered 500\n"
    assert core.parseResultLine(line.rstrip("\n")) == ("err", "One Piece", "server answered 500")
    assert core.parseResultLine("garbage") is None


@pytest.mark.parametrize("relative", SYNTAX_CHECKED)
def test_files_compile(lua, relative):
    source = (CORE.parent.parent / relative).read_text(encoding="utf-8")
    compiles = lua.eval("function(s, n) local f, e = load(s, n) return f ~= nil, e end")
    ok, error = compiles(source, "=" + relative)
    assert ok, error
