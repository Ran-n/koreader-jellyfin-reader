#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 21:30:20.679034
Revised: 2026/11/29 21:43:16.981248
"""

"""Tests for manga-next/core.lua: chapter names, folders, what to keep and fetch, and result lines.

Run from the repository root: uv run --no-project --with pytest --with lupa pytest tests -q
"""

import pytest
from conftest import REPO

SYNTAX_CHECKED = [
    "2-manga-next.lua",
    "manga-next/core.lua",
    "manga-next/fetch.lua",
    "manga-next/library.lua",
    "manga-next/settings.lua",
    "manga-next/menu.lua",
]


def chapters(lua, spec):
    """spec: {n: opened} -> Lua table { [n] = { path, opened } }."""
    table = lua.table()
    for n, opened in spec.items():
        table[n] = lua.table_from({"path": f"/c/{n}.cbz", "opened": opened})
    return table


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


@pytest.fixture
def books_dir(core):
    core.CONFIG.manga_dir = "/mnt/us/books"
    yield core
    core.CONFIG.manga_dir = None
    core.CONFIG.series_folders = False


def test_series_dir_is_the_manga_folder_by_default(books_dir):
    assert books_dir.seriesDir("One Piece") == "/mnt/us/books"


def test_series_dir_with_series_folders_replaces_unsafe_characters(books_dir):
    books_dir.CONFIG.series_folders = True
    assert books_dir.seriesDir('Re:Zero / "Part" 2?') == "/mnt/us/books/Re_Zero _ _Part_ 2_"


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


def test_wanted_lists_missing_chapters_ahead(lua, core, as_list):
    assert as_list(core.wanted(100, chapters(lua, {100: True, 101: False}), 2)) == [102]
    assert as_list(core.wanted(100, chapters(lua, {}), 3)) == [101, 102, 103]
    assert as_list(core.wanted(100, chapters(lua, {101: False, 102: False}), 2)) == []


def test_stale_keeps_the_previous_chapter(lua, core, as_list):
    present = chapters(lua, {97: True, 98: True, 99: True, 100: True, 101: False})
    assert as_list(core.stale(100, present, 1)) == [97, 98]
    assert as_list(core.stale(100, chapters(lua, {99: True, 100: True}), 1)) == []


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
    source = (REPO / relative).read_text(encoding="utf-8")
    compiles = lua.eval("function(s, n) local f, e = load(s, n) return f ~= nil, e end")
    ok, error = compiles(source, "=" + relative)
    assert ok, error
