#!/usr/bin/env python3
"""
Tests for browser.lua: libraries > series > items, the status texts and the item buttons.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:08.906506
Revised: 2026/11/30 15:05:43.860943
"""

import pytest
from browser_env import DUNE, LIBS, SERIES, buttons, last_shown, notices, press, rows, select
from stubs import install


def test_navigation_and_back(browsing):
    _, menu, *_ = browsing
    assert menu.title == "Jellyfin" and [r[0] for r in rows(menu)] == ["Manga", "Libros"]
    assert len(menu.paths) == 0
    select(menu, "Manga")
    assert rows(menu) == [("Dune", ""), ("One Piece", "29/30 unread")]
    select(menu, "One Piece")
    assert rows(menu)[:2] == [("One Piece - Chapter 0001", "on device · read"), ("One Piece - Chapter 0002", "42%")]
    assert len(menu.paths) == 2
    menu.onReturn()
    assert menu.title == "Manga" and len(menu.paths) == 1
    menu.onReturn()
    assert menu.title == "Jellyfin" and len(menu.paths) == 0
    menu.onReturn()  # nothing below the top level
    assert menu.title == "Jellyfin"


def test_a_tap_opens_the_next_level_and_keeps_the_browser_open(browsing):
    g, menu, *_ = browsing
    assert menu.close_callback is None
    closed = g.seen.closed
    entry = next(e for e in menu.item_table.values() if e.text == "Manga")
    assert menu.onMenuSelect(menu, entry) is True
    assert menu.title == "Manga" and g.seen.closed == closed + 1  # only the Loading message


def test_item_buttons_and_which_close_the_browser(browsing):
    g, menu, calls, *_ = browsing
    select(menu, "Manga")
    select(menu, "One Piece")
    select(menu, "One Piece - Chapter 0001")
    assert buttons(last_shown(g, "buttons")) == ["Open", "Stream (nothing stored)"]
    closed = g.seen.closed
    press(last_shown(g, "buttons"), "Stream (nothing stored)")
    assert g.seen.closed == closed + 1  # the buttons only: the browser stays under the stream
    select(menu, "One Piece - Chapter 0002")
    assert buttons(last_shown(g, "buttons")) == ["Stream (nothing stored)", "Download and open", "Download"]
    press(last_shown(g, "buttons"), "Download")
    assert g.seen.closed == closed + 2
    select(menu, "One Piece - Chapter 0002")
    press(last_shown(g, "buttons"), "Download and open")
    assert g.seen.closed == closed + 4  # the buttons and the browser
    assert [c[:2] for c in calls] == [("stream", "c1"), ("download", "c2"), ("open", "c2")]


def test_standalone_book_goes_straight_to_its_buttons(browsing):
    g, menu, *_ = browsing
    select(menu, "Manga")
    select(menu, "Dune")
    assert buttons(last_shown(g, "buttons")) == ["Stream (nothing stored)", "Download and open", "Download"]


def test_streaming_a_book_closes_the_browser_like_open(browsing):
    g, menu, calls, *_ = browsing
    select(menu, "Manga")
    select(menu, "Dune")
    closed = g.seen.closed
    press(last_shown(g, "buttons"), "Stream (nothing stored)")
    assert g.seen.closed == closed + 2  # the buttons and the browser
    assert calls == [("streamFile", "d")]


def test_server_errors_are_shown(browsing):
    g, menu, *_ = browsing
    select(menu, "Libros")
    assert notices(g)[-1] == "Jellyfin: server answered 500"
    assert menu.title == "Jellyfin"


def test_no_browser_when_the_server_cant_be_reached(lua, load, core):
    g = install(lua)
    client = lua.table_from({"libraries": lambda: (None, "can't reach the server")})
    browser = load("browser")(core, lambda f: None, lambda *a: load("listview")(*a), None)
    assert browser.show(client, lua.table_from({})) is None
    assert notices(g) == ["Jellyfin: can't reach the server"]


def test_cover_ids_and_the_cover_list(browsing):
    _, menu, _, made, client, _ = browsing
    assert made == [client.cover]
    assert [e.cover_id for e in menu.item_table.values()] == ["L", "B"]
    select(menu, "Manga")
    assert [e.cover_id for e in menu.item_table.values()] == ["d", "c1"]
    select(menu, "One Piece")
    assert [e.cover_id for e in menu.item_table.values()][:2] == ["c1", "c2"]


def test_plain_list_when_covers_are_off(lua, load, core, to_lua):
    install(lua)
    core.CONFIG.show_covers = False
    client = lua.table_from({"libraries": lambda: to_lua(LIBS)})

    def no_list(fetch):
        return pytest.fail("cover list built")

    browser = load("browser")(core, no_list, lambda *a: load("listview")(*a), None)
    menu = browser.show(client, lua.table_from({}))
    assert menu["class"] == "menu"


def test_item_buttons_show_the_cover_and_free_it_on_close(browsing, lua):
    g, menu, _, _, client, _ = browsing
    select(menu, "Manga")
    select(menu, "One Piece")
    select(menu, "One Piece - Chapter 0002")
    dialog = last_shown(g, "buttons")
    asked = lua.globals().covers.asked
    assert len(asked) == 1 and asked[1].id == "c2" and asked[1].fetch == client.cover
    assert (asked[1].w, asked[1].h) == (200, 300)  # 40 % of the dialog's 500, at 2:3
    box = dialog.added[1]
    assert box.not_focusable and box[1].id == "c2" and box.dimen.w == 500
    press(dialog, "Download")
    assert lua.globals().covers.freed == 1


def test_item_buttons_without_covers_when_they_are_off(lua, load, core, to_lua):
    g = install(lua)
    core.CONFIG.show_covers = False
    client = lua.table_from({
        "libraries": lambda: to_lua(LIBS),
        "series": lambda lib: to_lua(SERIES[:1]),
        "item": lambda item_id: to_lua(DUNE),
    })
    actions = lua.table_from({"localPath": lambda item: None})
    browser = load("browser")(core, lambda f: None, lambda *a: load("listview")(*a), None)
    menu = browser.show(client, actions)
    select(menu, "Manga")
    select(menu, "Dune")
    assert last_shown(g, "buttons").added is None
