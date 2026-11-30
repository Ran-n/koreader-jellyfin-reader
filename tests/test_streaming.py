#!/usr/bin/env python3
"""
Tests for reading.lua's streaming: resume point, progress, the next item, refusals.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:10.079843
Revised: 2026/11/30 11:11:38.959749
"""

import pytest
from reading_env import texts


class StreamClient:
    def __init__(self, lua, count=20, next_item=False):
        self.lua, self.count, self.next_item = lua, count, next_item

    def pageCount(self, _):
        return (self.count, None) if self.count else (None, "server answered 409")

    def next(self, _):
        return self.lua.table_from(self.next_item) if self.next_item else False


def test_stream_resumes_reports_and_goes_on_to_the_next(lua, env):
    _, _, background, streamer, reading = env
    nxt = {"Id": "n", "Name": "Next"}
    client = lua.table_from({
        "pageCount": lambda _id: StreamClient(lua).pageCount(_id),
        "next": lambda _id: StreamClient(lua, next_item=nxt).next(_id),
    })
    reading.streamItem(
        lua.table_from({}),
        client,
        lua.table_from({"Id": "a", "Name": "A", "Percent": 50}),
    )
    assert streamer.opened == [("a", 20, 10)]
    streamer.on_close(20, 20, True)
    assert background.tasks[0][1][0] == {
        "kind": "progress",
        "id": "a",
        "percent": 100,
        "finished": True,
    }
    assert streamer.opened[-1] == ("n", 20, 1)
    streamer.on_close(5, 20, False)
    sent = {job["id"]: job["percent"] for job in background.tasks[1][1]}
    assert sent["n"] == pytest.approx(21.05)


def test_stream_refused_shows_why(lua, env):
    g, _, _, streamer, reading = env
    client = lua.table_from({"pageCount": lambda _id: (None, "server answered 409")})
    reading.streamItem(lua.table_from({}), client, lua.table_from({"Id": "a", "Name": "A"}))
    assert texts(g)[-1] == "Jellyfin: can't stream A (server answered 409)."
    assert streamer.opened == []


def test_stream_says_loading_and_updates_the_item_and_the_hooks(lua, env):
    g, _, _, streamer, reading = env
    closed, done = [], []
    hooks = lua.table_from({"closed": lambda item: closed.append(item.Id), "done": lambda: done.append(True)})
    item = lua.table_from({"Id": "a", "Name": "A"})
    client = lua.table_from({"pageCount": lambda _id: (10, None)})
    reading.streamItem(lua.table_from({}), client, item, hooks)
    shown = [w for w in g.seen.shown.values() if w["class"] == "info"]
    assert shown[0].text == "Loading…" and g.seen.closed >= 1
    streamer.on_close(4, 10, False)
    assert item.Percent == pytest.approx(33.33) and not item.Played
    assert closed == ["a"] and done == [True]


def test_stream_chain_ends_with_done_once_nothing_follows(lua, env):
    _, _, _, streamer, reading = env
    closed, done = [], []
    hooks = lua.table_from({"closed": lambda item: closed.append(item.Id), "done": lambda: done.append(True)})
    client = lua.table_from({
        "pageCount": lambda _id: (3, None),
        "next": lambda _id: lua.table_from({"Id": "b", "Name": "B"}) if _id == "a" else False,
    })
    item = lua.table_from({"Id": "a", "Name": "A"})
    reading.streamItem(lua.table_from({}), client, item, hooks)
    streamer.on_close(3, 3, True)
    assert item.Played is True and item.Percent == 100
    assert done == []  # B is being streamed now
    streamer.on_close(3, 3, True)  # past the end of B: nothing after it yet
    assert closed == ["a", "b"] and done == [True]


def test_refused_stream_still_ends_the_chain(lua, env):
    _, _, _, _, reading = env
    done = []
    client = lua.table_from({"pageCount": lambda _id: (None, "server answered 409")})
    reading.streamItem(
        lua.table_from({}),
        client,
        lua.table_from({"Id": "a", "Name": "A"}),
        lua.table_from({"done": lambda: done.append(1)}),
    )
    assert done == [1]
