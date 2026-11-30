#!/usr/bin/env python3
"""
Tests for browser.lua and listview.lua: search, the page kept per level, answers asked once, and
the statuses after a stream.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 11:20:00.000000
Revised: 2026/11/30 11:11:38.839105
"""

from browser_env import last_shown, notices, press, rows, search, select


def test_going_back_shows_the_page_left_and_asks_the_server_once(browsing):
    _, menu, _, _, _, asked = browsing
    select(menu, "Manga")
    select(menu, "One Piece")
    menu.page = 3  # the reader turned two pages
    menu.onReturn()
    assert menu.title == "Manga" and menu.page == 1
    select(menu, "One Piece")
    assert menu.page == 1  # a level opened again starts at its first page
    menu.onReturn()
    select(menu, "One Piece")
    assert asked == {"series": 1, "items": 1}


def test_after_a_stream_the_page_stays_and_statuses_follow(browsing, lua):
    g, menu, calls, *_ = browsing
    select(menu, "Manga")
    select(menu, "One Piece")
    menu.page = 1
    select(menu, "One Piece - Chapter 0002")
    press(last_shown(g, "buttons"), "Stream (nothing stored)")
    item, hooks = calls[-1][1], calls[-1][2]
    assert item == "c2"
    menu.page = 1
    streamed = next(e.item for e in menu.item_table.values() if e.item.Id == "c2")
    streamed.Percent = 80
    hooks.closed(streamed)
    following = lua.table_from({"Id": "c3", "Percent": 25})  # the next chapter, a table of its own
    hooks.closed(following)
    hooks.done()
    assert rows(menu)[1:3] == [("One Piece - Chapter 0002", "80%"), ("One Piece - Chapter 0003", "25%")]
    assert menu.title == "One Piece" and menu.page == 1


def test_search_button_finds_a_number_whatever_its_zeros(browsing):
    g, menu, *_ = browsing
    assert menu.title_bar_left_icon == "appbar.search"
    select(menu, "Manga")
    select(menu, "One Piece")
    dialog = search(g, menu, "12")
    assert dialog.title == "Search in One Piece" and dialog.keyboard is True
    assert last_shown(g, "buttons").title == "One Piece - Chapter 0012"  # one match: its buttons
    assert menu.title == "One Piece"


def test_search_with_several_matches_lists_them_and_back_returns(browsing):
    g, menu, *_ = browsing
    select(menu, "Manga")
    select(menu, "One Piece")
    menu.page = 2
    search(g, menu, "chapter 002")
    assert menu.title == '"chapter 002" in One Piece'
    assert [r[0] for r in rows(menu)] == [f"One Piece - Chapter {n:04d}" for n in range(20, 30)]
    assert len(menu.paths) == 3
    menu.onReturn()
    assert menu.title == "One Piece" and menu.page == 2


def test_search_with_no_match_says_so(browsing):
    g, menu, *_ = browsing
    search(g, menu, "zzz")
    assert notices(g)[-1] == 'Jellyfin: nothing in Jellyfin matches "zzz".'
    assert menu.title == "Jellyfin"
