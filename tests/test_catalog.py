#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 21:30:20.070332
Revised: 2026/11/29 22:27:37.590359
"""

"""Tests for the catalogue side of manga-next/core.lua: choosing the catalogue, URLs, search and feed parsing."""

import pytest


def servers(lua, *entries):
    return lua.table_from([lua.table_from(entry) for entry in entries])


GUTENBERG = {"title": "Project Gutenberg", "url": "https://m.gutenberg.org/ebooks.opds/?format=opds"}
HOME = {"title": "Home", "url": "http://books.example.org/opds/Books/RecentlyAdded", "username": "u", "password": "p"}
OTHER = {"title": "Other", "url": "http://other.example.org/opds/Books", "username": "x", "password": "y"}

FEED = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Search - Jellyfin</title>
<entry><title>One Piece - Chapter 1101</title>
  <link rel="http://opds-spec.org/acquisition" href="/opds/download/a1101" type="application/zip"/></entry>
<entry><title>One Piece - Chapter 0101</title>
  <link rel="http://opds-spec.org/image" href="/opds/cover/b"/>
  <link rel="http://opds-spec.org/acquisition" href="/opds/download/b0101?x=1&amp;y=2" type="application/zip"/></entry>
<entry><title>No link here</title></entry>
</feed>"""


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


def test_pick_catalog_takes_the_first_jellyfin_catalogue(lua, core):
    picked = core.pickCatalog(servers(lua, GUTENBERG, HOME, OTHER), None)
    assert (picked.root, picked.user, picked.password) == ("http://books.example.org/opds", "u", "p")


def test_pick_catalog_by_title(lua, core):
    assert core.pickCatalog(servers(lua, HOME, OTHER), "Other").root == "http://other.example.org/opds"
    assert core.pickCatalog(servers(lua, HOME, OTHER), "Missing") is None


def test_pick_catalog_without_jellyfin_catalogues(lua, core):
    assert core.pickCatalog(servers(lua, GUTENBERG), None) is None
    assert core.pickCatalog(None, None) is None


def test_catalog_titles_lists_jellyfin_catalogues_only(lua, core, as_list):
    assert as_list(core.catalogTitles(servers(lua, GUTENBERG, HOME, OTHER))) == ["Home", "Other"]
    assert as_list(core.catalogTitles(None)) == []


def test_strip_bom_makes_jellyfin_feeds_start_with_a_tag(lua, core):
    with_bom = lua.eval('"\\239\\187\\191<?xml version=\\"1.0\\"?><feed/>"')
    assert core.stripBom(with_bom) == '<?xml version="1.0"?><feed/>'
    assert core.stripBom("<feed/>") == "<feed/>"
    assert core.stripBom(None) is None
    assert core.stripBom(False) is False


def test_absolute_url(core):
    root = "http://jellyfin.local:8096/opds"
    assert core.absoluteUrl(root, "/opds/download/abc") == "http://jellyfin.local:8096/opds/download/abc"
    assert core.absoluteUrl(root, "http://other/x") == "http://other/x"


def test_url_encode(core):
    assert core.urlEncode("One Piece Chapter 0101") == "One%20Piece%20Chapter%200101"
    assert core.urlEncode("Re:Zero/&") == "Re%3AZero%2F%26"


def test_search_term_is_the_exact_title(core):
    assert core.searchTerm("One Piece", 101) == "One Piece - Chapter 0101"


def test_parse_entries_keeps_entries_with_acquisition_links(core, as_list):
    entries = as_list(core.parseEntries(FEED))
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


def test_find_chapter_href_falls_back_to_series_and_number(core):
    entries = core.parseEntries(
        '<entry><title>Chapter 101 (One Piece)</title><link rel="http://opds-spec.org/acquisition" href="/d/1"/></entry>'
    )
    assert core.findChapterHref(entries, "One Piece", 101) == "/d/1"
