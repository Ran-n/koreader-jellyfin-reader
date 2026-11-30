#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 16:38:34.715243
Revised: 2026/11/30 16:38:34.715243

Tests for follow.lua: a downloaded item jumps to Jellyfin's position when another device moved it,
and stays put when it was closed, a page was turned, or the position is this device's own.
"""

import pytest
from reading_env import add, texts

PATH = "/b/Dunes.epub"


class FakeUi:
    """An open book of 306 pages; records the events it gets."""

    def __init__(self, lua, page=6, path=PATH):
        self.page = page
        self.events = []
        self.table = lua.table_from({
            "document": lua.table_from({"file": path, "getPageCount": lambda _: 306}),
            "getCurrentPage": lambda _: self.page,
            "handleEvent": lambda _, event: self.events.append((event.name, event.arg)),
        })


@pytest.fixture
def follow(lua, env, load, core):
    g, store, _, _, reading = env
    add(lua, g, store, id="d", path=PATH, name="Dunes")
    return g, store, load("follow")(core, store, reading.notify)


def position(lua, percent, played=False):
    return lua.table_from({"kind": "position", "id": "d", "percent": percent, "played": played})


def test_jumps_to_where_another_device_left_it(lua, follow):
    g, store, watcher = follow
    ui = FakeUi(lua)
    watcher.watch(ui.table, store.get("d"))(position(lua, 60))
    assert ui.events == [("GotoPage", 184)]
    assert store.get("d").synced == 60
    assert texts(g)[-1] == "Jellyfin: went to page 184, where you were on another device."


def test_its_own_position_doesnt_move_it(lua, follow):
    g, store, watcher = follow
    store.setSynced("d", 60)
    ui = FakeUi(lua, page=100)
    watcher.watch(ui.table, store.get("d"))(position(lua, 60))
    assert ui.events == [] and texts(g) == []


def test_a_page_turned_before_the_answer_wins(lua, follow):
    _, store, watcher = follow
    ui = FakeUi(lua)
    follow_it = watcher.watch(ui.table, store.get("d"))
    ui.page = 7
    follow_it(position(lua, 60))
    assert ui.events == [] and store.get("d").synced is None


@pytest.mark.parametrize("open_path", [None, "/b/Other.epub"])
def test_a_closed_or_other_book_is_left_alone(lua, follow, open_path):
    _, store, watcher = follow
    ui = FakeUi(lua)
    follow_it = watcher.watch(ui.table, store.get("d"))
    ui.table.document = lua.table_from({"file": open_path}) if open_path else None
    follow_it(position(lua, 60))
    assert ui.events == []


def test_a_finished_item_stays(lua, follow):
    _, store, watcher = follow
    ui = FakeUi(lua)
    watcher.watch(ui.table, store.get("d"))(position(lua, 100, played=True))
    assert ui.events == []


def test_no_pages_no_watch(lua, follow):
    _, store, watcher = follow
    assert watcher.watch(lua.table_from({}), store.get("d")) is None
