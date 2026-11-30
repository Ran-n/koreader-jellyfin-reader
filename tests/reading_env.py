#!/usr/bin/env python3
"""
Shared set-up for the reading.lua tests: a fake background runner that answers each task with
prepared results, a fake streamer, and the env fixture wiring them to the real store and library.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:08.445132
Revised: 2026/11/30 13:32:37.553560
"""

import pytest
from stubs import install

SERVERS = [
    {
        "title": "Libros",
        "url": "http://jf.example/opds/Books",
        "username": "kindle",
        "password": "pw",
    }
]


class FakeBackground:
    def __init__(self, lua, to_lua):
        self.lua, self.to_lua = lua, to_lua
        self.tasks = []
        self.answers = []

    def run(self, server, jobs, on_done):
        self.tasks.append((server, [dict(j.items()) for j in jobs.values()]))
        on_done(self.to_lua(self.answers.pop(0) if self.answers else []))


class FakeStreamer:
    def __init__(self):
        self.opened = []

    def open(self, client, item, count, start, on_close):
        self.opened.append((item.Id, count, start))
        self.on_close = on_close


@pytest.fixture
def env(lua, load, core, settings_file, to_lua):
    g = install(lua)
    core.CONFIG.folder = "/b"
    core.CONFIG.ahead = 1
    core.CONFIG.keep_behind = 1
    core.CONFIG.enabled = True
    core.CONFIG.report_progress = True
    core.CONFIG.check_interval = 1800
    store = load("store")(settings_file)
    library = load("library")(core, store, load("retention"))
    background = FakeBackground(lua, to_lua)
    streamer = FakeStreamer()
    deps = lua.table_from({
        "Store": store,
        "Library": library,
        "Background": lua.table_from({"run": lambda *a: background.run(*a)}),
        "Streamer": lua.table_from({"open": lambda *a: streamer.open(*a)}),
        "opdsServers": lambda: to_lua(SERVERS),
    })
    reading = load("reading")(core, deps)
    return g, store, background, streamer, reading


def texts(g):
    """Texts of the messages shown so far."""
    return [w.text for w in g.seen.shown.values() if w["class"] == "info"]


def add(lua, g, store, **entry):
    g.files[entry["path"]] = True
    store.put(lua.table_from(entry))
