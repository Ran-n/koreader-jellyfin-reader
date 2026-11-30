#!/usr/bin/env python3
"""
Tests for store.lua: the index of downloaded items and the queued progress.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:09.942172
Revised: 2026/11/30 16:13:12.682192
"""

import pytest


@pytest.fixture
def store(load, settings_file):
    return load("store")(settings_file)


def put(lua, store, **entry):
    store.put(lua.table_from(entry))


def test_put_get_and_lookups(lua, store, as_list, settings_file):
    put(lua, store, id="a", path="/b/a.cbz", series="S")
    put(lua, store, id="b", path="/b/b.cbz", series="S", prev="a")
    put(lua, store, id="x", path="/b/x.epub")
    assert store.get("a").path == "/b/a.cbz"
    assert store.byPath("/b/b.cbz").id == "b"
    assert store.byPath("/nope") is None
    assert store.nextOf("a").id == "b"
    assert store.nextOf("b") is None
    assert [e.id for e in as_list(store.ofSeries("S"))] == ["a", "b"]
    assert [e.id for e in as_list(store.list())] == ["a", "b", "x"]
    assert settings_file.flushes == 3


def test_put_keeps_when_it_was_opened(lua, store):
    put(lua, store, id="a", path="/b/a.cbz")
    store.markOpened("a", 100)
    put(lua, store, id="a", path="/b/a.cbz", prev="z")
    assert (store.get("a").opened, store.get("a").prev) == (100, "z")
    store.markOpened("missing", 5)  # no error


def test_remove_and_prune(lua, store, as_list):
    put(lua, store, id="a", path="/b/a.cbz")
    put(lua, store, id="b", path="/b/b.cbz")
    store.remove("a")
    assert store.get("a") is None
    store.prune(lambda path: path != "/b/b.cbz")
    assert as_list(store.list()) == []


def test_progress_queue_keeps_finished_and_clears_only_what_was_sent(lua, store):
    store.queueProgress("a", 100, True)
    store.queueProgress("a", 10, False)
    assert (
        store.pendingProgress()["a"].percent,
        store.pendingProgress()["a"].finished,
    ) == (10, True)
    store.clearProgress("a", lua.table_from({"percent": 5, "finished": True}))
    assert store.pendingProgress()["a"] is not None
    store.clearProgress("a", lua.table_from({"percent": 10, "finished": True}))
    assert store.pendingProgress()["a"] is None


def test_synced_follows_queued_progress_and_survives_a_new_put(lua, store):
    put(lua, store, id="a", path="/b/a.epub")
    store.queueProgress("a", 30, False)
    assert store.get("a").synced == 30
    store.setSynced("a", 55)
    put(lua, store, id="a", path="/b/a.epub")
    assert store.get("a").synced == 55
    store.queueProgress("missing", 5, False)  # progress of an item not downloaded: no entry made
    assert store.get("missing") is None
