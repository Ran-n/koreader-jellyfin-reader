#!/usr/bin/env python3
"""
Tests for reading.lua: next item, fetching, progress and checks.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:09.661577
Revised: 2026/11/30 16:13:12.707617
"""

from reading_env import add, texts


def test_next_opens_the_local_copy_without_network(lua, env):
    g, store, background, _, reading = env
    g.online = False
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", name="A")
    add(lua, g, store, id="b", path="/b/b.cbz", series="S", prev="a")
    reading.openNextOf(lua.table_from({}), store.get("a"))
    assert list(g.seen.opened.values()) == ["/b/b.cbz"]
    assert background.tasks == []


def test_next_offline_without_a_copy_says_so(lua, env):
    g, store, _, _, reading = env
    g.online = False
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", name="A")
    reading.openNextOf(lua.table_from({}), store.get("a"))
    assert texts(g) == ["Jellyfin: the next one isn't on the device yet. Turn on Wi-Fi to get it."]


def test_next_online_fetches_then_opens(lua, env):
    g, store, background, _, reading = env
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", name="A")
    g.files["/b/b.cbz"] = True
    background.answers.append([
        {
            "kind": "item",
            "entry": {"id": "b", "path": "/b/b.cbz", "series": "S", "prev": "a"},
        }
    ])
    reading.openNextOf(lua.table_from({}), store.get("a"))
    server, jobs = background.tasks[0]
    assert (server.base, server.user) == ("http://jf.example", "kindle")
    assert (jobs[0]["kind"], jobs[0]["from"], jobs[0]["count"]) == ("ahead", "a", 1)
    assert list(g.seen.opened.values()) == ["/b/b.cbz"]


def test_next_online_when_caught_up(lua, env):
    g, store, _, _, reading = env
    add(
        lua,
        g,
        store,
        id="a",
        path="/b/a.cbz",
        series="S",
        name="One Piece - Chapter 1200",
    )
    reading.openNextOf(lua.table_from({}), store.get("a"))
    assert texts(g)[-1] == "Jellyfin: you're up to date, nothing after One Piece - Chapter 1200 yet."


def test_errors_are_shown(lua, env):
    g, store, background, _, reading = env
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", name="A")
    background.answers.append([
        {
            "kind": "error",
            "what": "next item",
            "message": "wrong user name or password",
        }
    ])
    reading.openNextOf(lua.table_from({}), store.get("a"))
    assert texts(g)[-1] == "Jellyfin:\nnext item: wrong user name or password"


def test_opening_marks_tidies_and_fetches_ahead(lua, env):
    g, store, background, _, reading = env
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", opened=1)
    add(lua, g, store, id="b", path="/b/b.cbz", series="S", opened=2)
    add(lua, g, store, id="c", path="/b/c.cbz", series="S")
    store.queueProgress("b", 100, True)
    reading.onOpened(store.get("c"))
    assert store.get("c").opened is not None
    assert list(g.seen.removed.values()) == ["/b/a.cbz"]
    kinds = [j["kind"] for j in background.tasks[0][1]]
    assert kinds == ["progress", "ahead"]


def test_fetch_item_and_open(lua, env):
    g, _, background, _, reading = env
    g.files["/b/Dune.epub"] = True
    background.answers.append([{"kind": "item", "entry": {"id": "d", "path": "/b/Dune.epub"}}])
    reading.fetchItem(
        lua.table_from({"Id": "d", "Name": "Dune", "Format": "epub"}),
        lua.table_from({}),
    )
    assert list(g.seen.opened.values()) == ["/b/Dune.epub"]
    assert background.tasks[0][1][0]["kind"] == "item"


def test_download_only_tells_when_done(lua, env):
    g, _, background, _, reading = env
    g.files["/b/Dune.epub"] = True
    background.answers.append([{"kind": "item", "entry": {"id": "d", "path": "/b/Dune.epub"}}])
    reading.fetchItem(lua.table_from({"Id": "d", "Name": "Dune", "Format": "epub"}), None)
    assert texts(g)[-1] == "Jellyfin: Dune is on the device."
    assert len(g.seen.opened) == 0


def test_offline_fetch_asks_for_wifi(lua, env):
    g, _, background, _, reading = env
    g.online = False
    reading.fetchItem(lua.table_from({"Id": "d", "Name": "Dune", "Format": "epub"}), None)
    assert texts(g)[-1] == "Jellyfin: turn on Wi-Fi first."
    assert background.tasks == []


def test_no_server_explains_how_to_add_one(lua, load, core, env, to_lua):
    g, store, _, _, _ = env
    deps = lua.table_from({
        "Store": store,
        "Library": None,
        "Background": None,
        "Streamer": None,
        "opdsServers": lambda: None,
    })
    reading = load("reading")(core, deps)
    assert reading.server() is None
    assert "add your Jellyfin as an OPDS catalogue first" in texts(g)[-1]


def test_progress_is_queued_and_sent(lua, env):
    g, store, background, _, reading = env
    reading.queueProgress("a", 40, False)
    assert background.tasks[0][1] == [{"kind": "progress", "id": "a", "percent": 40, "finished": False}]
    g.online = False
    reading.queueProgress("b", 10, False)
    assert store.pendingProgress()["b"].percent == 10


def test_progress_off_sends_nothing(lua, env, core):
    _, store, background, _, reading = env
    core.CONFIG.report_progress = False
    reading.queueProgress("a", 40, False)
    assert background.tasks == [] and store.pendingProgress()["a"] is None


def test_check_now_and_scheduled_checks(lua, env, core):
    g, store, background, _, reading = env
    reading.checkAll(True)
    assert texts(g)[-1] == "Jellyfin: nothing downloaded to follow yet."
    add(lua, g, store, id="a", path="/b/a.cbz", series="S", opened=3)
    add(lua, g, store, id="gone", path="/b/gone.cbz", series="S")
    g.files["/b/gone.cbz"] = None
    reading.checkAll(True)
    assert store.get("gone") is None
    assert background.tasks[-1][1][0]["kind"] == "ahead"
    assert texts(g)[-1] == "Jellyfin: up to date."
    count = len(background.tasks)
    reading.checkIfDue()  # just checked: not due
    assert len(background.tasks) == count
    core.CONFIG.check_interval = 0
    reading.checkIfDue()
    assert len(background.tasks) == count + 1


def test_opening_fetches_jellyfins_position_before_what_comes_next(lua, env):
    g, store, background, _, reading = env
    add(lua, g, store, id="c", path="/b/c.cbz", series="S")
    store.queueProgress("c", 10, False)
    background.answers.append([{"kind": "position", "id": "c", "percent": 60, "played": False}])
    followed = []
    reading.onOpened(store.get("c"), lambda position: followed.append(position.percent))
    assert [j["kind"] for j in background.tasks[0][1]] == ["progress", "position", "ahead"]
    assert followed == [60]


def test_opening_without_fetching_still_syncs_the_position(lua, env, core):
    g, store, background, _, reading = env
    core.CONFIG.enabled = False
    add(lua, g, store, id="c", path="/b/c.cbz", series="S")
    reading.onOpened(store.get("c"), lambda position: None)
    assert [j["kind"] for j in background.tasks[0][1]] == ["position"]
    assert store.get("c").opened is None


def test_opening_skips_the_position_when_progress_isnt_synced(lua, env, core):
    g, store, background, _, reading = env
    core.CONFIG.report_progress = False
    add(lua, g, store, id="c", path="/b/c.cbz", series="S")
    reading.onOpened(store.get("c"), lambda position: None)
    assert [j["kind"] for j in background.tasks[0][1]] == ["ahead"]
