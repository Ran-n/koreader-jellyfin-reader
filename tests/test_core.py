#!/usr/bin/env python3
"""
Tests for core.lua: server choice, names and paths, progress and which downloads to keep.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:09.064341
Revised: 2026/11/30 16:13:12.634667
"""

import pytest
from conftest import PLUGIN


def servers(lua, *entries):
    return lua.table_from([lua.table_from(e) for e in entries])


GUTENBERG = {
    "title": "Project Gutenberg",
    "url": "https://m.gutenberg.org/ebooks.opds/?format=opds",
}
HOME = {
    "title": "Home",
    "url": "http://books.example.org/opds/Books/RecentlyAdded",
    "username": "u",
    "password": "p",
}
OTHER = {
    "title": "Other",
    "url": "https://other.example.org:8920/jf/opds",
    "username": "x",
    "password": "y",
}


def test_every_module_parses(lua):
    check = lua.eval("function(p) local _, err = loadfile(p); return err end")
    for path in sorted([*PLUGIN.glob("*.lua"), *PLUGIN.parent.glob("*.lua")]):
        assert check(str(path).replace("\\", "/")) is None, path.name


@pytest.mark.parametrize(
    ("url", "base"),
    [
        (
            "http://books.example.org/opds/Books/RecentlyAdded",
            "http://books.example.org",
        ),
        ("https://other.example.org:8920/jf/opds", "https://other.example.org:8920/jf"),
        ("http://example.org/feed.xml", None),
    ],
)
def test_server_base(core, url, base):
    assert core.serverBase(url) == base


def test_pick_server_takes_the_first_jellyfin_or_the_named_one(lua, core):
    picked = core.pickServer(servers(lua, GUTENBERG, HOME, OTHER), None)
    assert (picked.base, picked.user, picked.password, picked.title) == (
        "http://books.example.org",
        "u",
        "p",
        "Home",
    )
    assert core.pickServer(servers(lua, HOME, OTHER), "Other").base == "https://other.example.org:8920/jf"
    assert core.pickServer(servers(lua, HOME), "Missing") is None
    assert core.pickServer(None, None) is None


GALLICA = {"title": "Gallica (French)", "url": "https://gallica.bnf.fr/opds"}


def test_pick_server_skips_public_catalogues_without_a_login(lua, core):
    picked = core.pickServer(servers(lua, GALLICA, HOME), None)
    assert picked.base == "http://books.example.org"
    assert core.pickServer(servers(lua, GALLICA), None).base == "https://gallica.bnf.fr"
    assert core.pickServer(servers(lua, GALLICA, HOME), "Gallica (French)").base == "https://gallica.bnf.fr"


@pytest.mark.parametrize(
    ("name", "letter"),
    [
        ("one piece", "O"),
        ("  [Extra] x", "E"),
        ("\u00c1lvaro", "\u00c1"),
        ("\u00e9t\u00e9", "\u00e9"),
        ("...", "?"),
        ("", "?"),
        (None, "?"),
    ],
)
def test_initial(core, name, letter):
    assert core.initial(name) == letter


def test_cover_url(core):
    assert core.coverUrl("http://jf.example", "a1", 80, 120) == (
        "http://jf.example/Items/a1/Images/Primary?fillWidth=80&fillHeight=120&quality=80&format=Jpg"
    )


def test_catalog_titles(lua, core, as_list):
    assert as_list(core.catalogTitles(servers(lua, GUTENBERG, HOME, OTHER))) == [
        "Home",
        "Other",
    ]
    assert as_list(core.catalogTitles(None)) == []


def test_strip_bom(lua, core):
    assert core.stripBom(lua.eval('"\\239\\187\\191<feed/>"')) == "<feed/>"
    assert core.stripBom("<feed/>") == "<feed/>"
    assert core.stripBom(None) is None


def test_resolve_folder(core):
    assert core.resolveFolder("/mnt/us/manga/", "/mnt/us/books", "/mnt/us") == "/mnt/us/manga"
    assert core.resolveFolder(None, "/mnt/us/books", "/mnt/us") == "/mnt/us/books"
    assert core.resolveFolder(None, None, "/mnt/us") == "/mnt/us"
    assert core.resolveFolder(None, None, None) is None


@pytest.mark.parametrize(
    ("name", "safe"),
    [
        ("One Piece - Chapter 0101", "One Piece - Chapter 0101"),
        ('Re:Zero / "Ex"?', "Re_Zero _ _Ex__"),
        ("  .hidden. ", "hidden"),
        ("...", "item"),
    ],
)
def test_safe_name(core, name, safe):
    assert core.safeName(name) == safe


def test_safe_name_is_capped(core):
    assert len(core.safeName("x" * 400)) == 150


def test_url_encode(core):
    assert core.urlEncode("One Piece (Todos)") == "One%20Piece%20%28Todos%29"


def test_item_path_flat_and_in_series_folders(lua, core):
    core.CONFIG.folder = "/mnt/us/books"
    item = lua.table_from({"Name": "One Piece - Chapter 0101", "Format": "cbz", "Series": "One Piece"})
    core.CONFIG.series_folders = False
    assert core.itemPath(item) == "/mnt/us/books/One Piece - Chapter 0101.cbz"
    core.CONFIG.series_folders = True
    assert core.itemPath(item) == "/mnt/us/books/One Piece/One Piece - Chapter 0101.cbz"
    book = lua.table_from({"Name": "Dune", "Format": "epub"})
    assert core.itemPath(book) == "/mnt/us/books/Dune.epub"


@pytest.mark.parametrize(
    ("page", "count", "percent"),
    [
        (1, 20, 0),
        (20, 20, 100),
        (10, 19, 50),
        (1, 1, 100),
        (None, 10, 0),
        (3, None, 100),
    ],
)
def test_percent(core, page, count, percent):
    assert core.percent(page, count) == percent


def test_only_main_and_meta_sit_in_the_plugin_folder():
    # KOReader puts every plugin folder on the Lua search path: any other top-level .lua file would
    # replace a module of the same name in other plugins (covermenu.lua broke Cover browser once).
    assert sorted(p.name for p in PLUGIN.parent.glob("*.lua")) == ["_meta.lua", "main.lua"]


@pytest.mark.parametrize(
    ("err", "message"),
    [
        (
            ".../http.lua:41: temporary failure in name resolution",
            "can't find the server: check the Wi-Fi and the catalogue's address",
        ),
        ("timeout", "the server didn't answer in time"),
        ("connection refused", "the server refused the connection: is Jellyfin running?"),
        ("network is unreachable", "can't reach the server: check the Wi-Fi"),
        ("closed", "the connection to the server broke off"),
        ("something odd", "can't reach the server"),
        (None, "can't reach the server"),
    ],
)
def test_network_message(core, err, message):
    assert core.networkMessage(err) == message


@pytest.mark.parametrize(
    ("percent", "count", "page"),
    [(0, 20, 1), (100, 20, 20), (50, 19, 10), (42.5, 201, 86), (70, 1, 1), (70, None, 1), (120, 10, 10)],
)
def test_page_at_undoes_percent(core, percent, count, page):
    assert core.pageAt(percent, count) == page


@pytest.mark.parametrize(
    ("remote", "synced", "page", "target"),
    [
        ({"percent": 50}, None, 1, 51),  # never synced here: follow Jellyfin
        ({"percent": 50}, 10, 11, 51),  # another device moved it
        ({"percent": 50}, 50, 11, None),  # what this device sent itself
        ({"percent": 50.2}, 50, 11, None),  # same page as what was sent
        ({"percent": 50}, None, 51, None),  # already there
        ({"percent": 0}, None, 1, None),  # never read
        ({}, None, 1, None),
        ({"percent": 100, "played": True}, 10, 11, None),  # finished elsewhere: stay
    ],
)
def test_page_to_follow(lua, core, remote, synced, page, target):
    assert core.pageToFollow(lua.table_from(remote), synced, page, 101) == target
