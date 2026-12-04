#!/usr/bin/env python3
"""
Tests for library.lua: taking in results, deleting read items, queued progress and checks.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:09.352331
Revised: 2026/12/04 10:06:35.277580
"""

import pytest
from stubs import install


@pytest.fixture
def env(lua, load, core, settings_file):
    g = install(lua)
    core.CONFIG.keep_behind = 1
    core.CONFIG.ahead = 2
    store = load("store")(settings_file)
    library = load("library")(core, store, load("retention"))
    return g, core, store, library


def add(lua, g, store, **entry):
    g.files[entry["path"]] = True
    store.put(lua.table_from(entry))


def test_tidy_deletes_only_old_read_items_of_the_series(lua, env):
    g, _, store, library = env
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", opened=1)
    add(lua, g, store, id="b", path="/b/b.cbz", series="S", opened=2)
    add(lua, g, store, id="c", path="/b/c.cbz", series="S", opened=3)
    add(lua, g, store, id="d", path="/b/d.cbz", series="S")
    add(lua, g, store, id="x", path="/b/x.cbz", series="T", opened=0)
    library.tidy(store.get("c"))
    assert list(g.seen.removed.values()) == ["/b/a.cbz"]
    assert list(g.seen.purged.values()) == ["/b/a.cbz"]
    assert list(g.seen.history.values()) == ["/b/a.cbz"]
    assert store.get("a") is None and store.get("b") is not None and store.get("x") is not None


def test_tidy_ignores_standalone_books(lua, env):
    g, _, store, library = env
    add(lua, g, store, id="book", path="/b/book.epub", opened=1)
    library.tidy(store.get("book"))
    assert len(g.seen.removed) == 0


def test_a_file_that_cannot_be_deleted_stays_listed(lua, env):
    g, _, store, library = env
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", opened=1)
    add(lua, g, store, id="b", path="/b/b.cbz", series="S", opened=2)
    add(lua, g, store, id="c", path="/b/c.cbz", series="S", opened=3)
    lua.execute('os.remove = function() return nil, "read-only" end')
    library.tidy(store.get("c"))
    assert store.get("a") is not None
    assert "couldn't delete" in g.seen.warned


def test_absorb(lua, env, to_lua):
    _, _, store, library = env
    store.queueProgress("p", 10, False)
    results = to_lua([
        {
            "kind": "item",
            "entry": {"id": "n", "path": "/b/n.cbz", "series": "S", "prev": "m"},
        },
        {"kind": "progress", "id": "p", "sent": {"percent": 10, "finished": False}},
        {
            "kind": "error",
            "what": "S - Chapter 3",
            "message": "server answered 500",
        },
    ])
    errors = list(library.absorb(results).values())
    assert errors == ["S - Chapter 3: server answered 500"]
    assert store.get("n").prev == "m"
    assert store.pendingProgress()["p"] is None


def test_absorb_logs_a_gone_item_without_an_error(lua, env, to_lua):
    g, _, store, library = env
    store.queueProgress("gone", 67, False)
    sent = {"percent": 67, "finished": False}
    results = to_lua([
        {"kind": "progress", "id": "gone", "sent": sent},
        {"kind": "gone", "what": "progress", "id": "gone"},
    ])
    assert len(library.absorb(results)) == 0
    assert store.pendingProgress()["gone"] is None
    assert "no longer has item" in g.seen.warned


def test_local_entry_needs_the_file(lua, env):
    g, _, store, library = env
    add(lua, g, store, id="a", path="/b/a.cbz")
    assert library.localEntry(lua.table_from({"Id": "a"})).path == "/b/a.cbz"
    g.files["/b/a.cbz"] = None
    assert library.localEntry(lua.table_from({"Id": "a"})) is None
    assert library.localEntry(lua.table_from({"Id": "zz"})) is None


def test_jobs_for_progress_and_checks(lua, env):
    g, core, store, library = env
    store.queueProgress("a", 50, False)
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", opened=5)
    add(lua, g, store, id="b", path="/b/b.cbz", series="S")
    progress = list(library.progressJobs().values())
    assert [(j.kind, j.id, j.percent) for j in progress] == [("progress", "a", 50)]
    ahead = list(library.aheadJobs().values())
    assert [(j.kind, j["from"], j.count) for j in ahead] == [("ahead", "a", 2)]
    assert ahead[0].known["b"] == "/b/b.cbz"
    core.CONFIG.ahead = 0
    assert len(library.aheadJobs()) == 0
