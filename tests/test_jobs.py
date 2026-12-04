#!/usr/bin/env python3
"""
Tests for jobs.lua: progress, single downloads and fetching ahead, with a fake client and files.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:09.209917
Revised: 2026/12/04 10:06:35.255108
"""

import pytest


class FakeClient:
    """A series a1 -> a2 -> a3 (then nothing yet); records downloads."""

    def __init__(self, lua, fail_download=None, fail_next=False):
        self.lua = lua
        self.items = {
            i: {"Id": i, "Name": f"S - Chapter {i[1:]}", "Series": "S", "Format": "cbz"} for i in ("a1", "a2", "a3")
        }
        self.downloads = []
        self.progresses = []
        self.fail_download = fail_download
        self.fail_next = fail_next

    def next(self, item_id):
        if self.fail_next:
            return None, "server answered 500"
        if item_id == "gone":
            return None, "server answered 404"
        nxt = {"a1": "a2", "a2": "a3"}.get(item_id)
        return self.lua.table_from(self.items[nxt]) if nxt else False

    def download(self, item_id, path, open_file, sink_for):
        if item_id == self.fail_download:
            return None, "server answered 500"
        self.downloads.append((item_id, path))
        return True

    def item(self, item_id):
        if item_id not in self.items:
            return None, "server answered 404"
        return self.lua.table_from({**self.items[item_id], "Percent": 40.5, "Played": False}), None

    def progress(self, item_id, percent, finished):
        self.progresses.append((item_id, percent, finished))
        if item_id == "gone":
            return None, "server answered 404"
        if item_id == "down":
            return None, "server answered 500"
        return self.lua.table_from({})


@pytest.fixture
def run(lua, load, core):
    core.CONFIG.folder = "/books"
    core.CONFIG.series_folders = False
    jobs = load("jobs")(core)
    files = set()
    made = []
    env = lua.table_from({
        "exists": lambda path: path in files,
        "makeDir": lambda d: made.append(d),
        "openFile": lambda p: p,
        "sinkFor": lambda f: f,
    })

    def go(client, *job_list):
        table = lua.table_from([lua.table_from(j) for j in job_list])
        return [dict(r.items()) for r in jobs.run(client, table, env).values()]

    go.files = files
    go.made = made
    return go


def test_ahead_fetches_until_caught_up(lua, run):
    client = FakeClient(lua)
    results = run(client, {"kind": "ahead", "from": "a1", "count": 5})
    assert client.downloads == [
        ("a2", "/books/S - Chapter 2.cbz"),
        ("a3", "/books/S - Chapter 3.cbz"),
    ]
    assert [(r["kind"], r["entry"].id, r["entry"].prev) for r in results] == [
        ("item", "a2", "a1"),
        ("item", "a3", "a2"),
    ]
    assert run.made == ["/books", "/books"]


def test_ahead_skips_known_files_but_counts_them(lua, run):
    client = FakeClient(lua)
    run.files.add("/books/known-a2.cbz")
    known = lua.table_from({"a2": "/books/known-a2.cbz"})
    results = run(client, {"kind": "ahead", "from": "a1", "count": 2, "known": known})
    assert client.downloads == [("a3", "/books/S - Chapter 3.cbz")]
    assert len(results) == 1


def test_existing_file_is_adopted_without_downloading(lua, run):
    client = FakeClient(lua)
    run.files.add("/books/S - Chapter 2.cbz")
    results = run(client, {"kind": "ahead", "from": "a1", "count": 1})
    assert client.downloads == []
    assert results[0]["entry"].path == "/books/S - Chapter 2.cbz"


def test_download_error_stops_the_chain(lua, run):
    client = FakeClient(lua, fail_download="a2")
    results = run(client, {"kind": "ahead", "from": "a1", "count": 2})
    assert [(r["kind"], r.get("what"), r.get("message")) for r in results] == [
        ("error", "S - Chapter 2", "server answered 500")
    ]


def test_next_error_is_reported(lua, run):
    results = run(FakeClient(lua, fail_next=True), {"kind": "ahead", "from": "a1", "count": 1})
    assert (results[0]["kind"], results[0]["message"]) == (
        "error",
        "server answered 500",
    )


def test_file_job_downloads_to_the_given_path_even_when_it_exists(lua, run):
    client = FakeClient(lua)
    item = lua.table_from({"Id": "d", "Name": "Dune", "Format": "epub"})
    run.files.add("/scratch/Dune.epub")
    results = run(client, {"kind": "file", "item": item, "path": "/scratch/Dune.epub"})
    assert client.downloads == [("d", "/scratch/Dune.epub")]
    assert run.made == ["/scratch"]
    assert [(r["kind"], r["id"], r["path"]) for r in results] == [("file", "d", "/scratch/Dune.epub")]


def test_file_job_reports_a_failed_download(lua, run):
    client = FakeClient(lua, fail_download="d")
    item = lua.table_from({"Id": "d", "Name": "Dune", "Format": "epub"})
    results = run(client, {"kind": "file", "item": item, "path": "/scratch/Dune.epub"})
    assert [(r["kind"], r["what"], r["message"]) for r in results] == [("error", "Dune", "server answered 500")]


def test_next_from_a_gone_item_is_gone_not_an_error(lua, run):
    results = run(FakeClient(lua), {"kind": "ahead", "from": "gone", "count": 2})
    assert results == [{"kind": "gone", "what": "next item", "id": "gone"}]


def test_progress_for_a_gone_item_is_dropped_without_an_error(lua, run):
    results = run(FakeClient(lua), {"kind": "progress", "id": "gone", "percent": 67, "finished": False})
    assert [r["kind"] for r in results] == ["progress", "gone"]
    assert results[0]["id"] == "gone" and results[0]["sent"].percent == 67
    assert results[1] == {"kind": "gone", "what": "progress", "id": "gone"}


def test_progress_kept_queued_on_other_errors(lua, run):
    results = run(FakeClient(lua), {"kind": "progress", "id": "down", "percent": 10, "finished": False})
    assert [(r["kind"], r["message"]) for r in results] == [("error", "server answered 500")]


def test_item_and_progress_jobs(lua, run):
    client = FakeClient(lua)
    item = lua.table_from(client.items["a3"])
    results = run(
        client,
        {"kind": "progress", "id": "a1", "percent": 50, "finished": False},
        {"kind": "item", "item": item},
    )
    assert client.progresses == [("a1", 50, False)]
    assert results[0]["kind"] == "progress" and results[0]["sent"].percent == 50
    assert results[1]["entry"].id == "a3" and results[1]["entry"].prev is None


def test_position_job_reports_jellyfins_position(lua, run):
    results = run(FakeClient(lua), {"kind": "position", "id": "a2"}, {"kind": "position", "id": "zz"})
    assert results[0] == {"kind": "position", "id": "a2", "percent": 40.5, "played": False}
    assert results[1] == {"kind": "gone", "what": "position", "id": "zz"}
