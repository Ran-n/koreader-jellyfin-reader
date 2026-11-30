#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 15:05:43.685853
Revised: 2026/11/30 16:13:12.610115

Tests for bookstream.lua: a book downloaded to the scratch folder, opened at Jellyfin's position,
its progress queued and the file deleted on close, and leftovers swept.
"""

import pytest
from reading_env import texts

FOLDER = "/ko/jellyfinreader-stream"
PATH = FOLDER + "/Dune.epub"


@pytest.fixture
def stream(env, load, core):
    g, _, background, _, reading = env
    return g, background, load("bookstream")(core, reading, FOLDER)


def dune(lua, **extra):
    return lua.table_from({"Id": "d", "Name": "Dune", "Format": "epub", **extra})


def ui_of(lua, path):
    events = []
    ui = lua.table_from({
        "document": lua.table_from({"file": path, "getPageCount": lambda self: 201}),
        "handleEvent": lambda self, event: events.append((event.name, event.arg)),
    })
    return ui, events


def opened(lua, g, bookstream, item):
    g.files[PATH] = True  # what the background download leaves
    bookstream.open(lua.table_from({}), item)


def test_open_downloads_to_the_scratch_folder_and_opens_it(lua, stream):
    g, background, bookstream = stream
    opened(lua, g, bookstream, dune(lua))
    job = background.tasks[0][1][0]
    assert (job["kind"], job["path"]) == ("file", PATH)
    assert list(g.seen.opened.values()) == [PATH]
    assert bookstream.itemOf(PATH).Id == "d"
    assert texts(g)[0] == "Jellyfin: getting Dune…"


def test_ready_goes_to_the_page_at_jellyfins_position_once(lua, stream):
    g, _, bookstream = stream
    opened(lua, g, bookstream, dune(lua, Percent=42.5))
    ui, events = ui_of(lua, PATH)
    bookstream.ready(ui)
    bookstream.ready(ui)
    assert events == [("GotoPage", 86)]


@pytest.mark.parametrize(
    "extra, sidecar",
    [({"Percent": 42.5}, True), ({"Percent": 100, "Played": True}, False), ({}, False)],
)
def test_ready_leaves_the_position_to_koreader(lua, stream, extra, sidecar):
    g, _, bookstream = stream
    g.sidecars[PATH] = sidecar  # KOReader remembers where it was
    opened(lua, g, bookstream, dune(lua, **extra))
    ui, events = ui_of(lua, PATH)
    bookstream.ready(ui)
    assert events == []


def test_closed_queues_progress_and_deletes_the_file_after_the_reader(lua, stream):
    g, background, bookstream = stream
    opened(lua, g, bookstream, dune(lua))
    bookstream.closed(PATH, 30.0, False)
    assert background.tasks[-1][1] == [{"kind": "progress", "id": "d", "percent": 30.0, "finished": False}]
    assert g.files[PATH]  # still there until the reader is done with it
    g.seen.scheduled()
    assert g.files[PATH] is None and list(g.seen.forgotten.values()) == [PATH]
    assert bookstream.itemOf(PATH) is None


def test_closed_ignores_other_books(stream):
    g, background, bookstream = stream
    bookstream.closed("/b/other.epub", 30.0, False)
    assert background.tasks == [] and g.seen.scheduled is None


def test_a_failed_download_opens_nothing(lua, stream):
    g, background, bookstream = stream
    background.answers.append([{"kind": "error", "what": "Dune", "message": "server answered 500"}])
    bookstream.open(lua.table_from({}), dune(lua))
    assert len(g.seen.opened) == 0 and bookstream.itemOf(PATH) is None
    assert texts(g)[-1] == "Jellyfin:\nDune: server answered 500"


def test_a_missing_file_is_reported(lua, stream):
    g, _, bookstream = stream
    bookstream.open(lua.table_from({}), dune(lua))
    assert len(g.seen.opened) == 0
    assert texts(g)[-1] == "Jellyfin: couldn't get Dune."


def test_sweep_deletes_leftover_books_but_not_open_ones(lua, stream):
    g, _, bookstream = stream
    g.dirs[FOLDER] = True
    opened(lua, g, bookstream, dune(lua))
    g.files[FOLDER + "/Old.pdf"] = True
    g.files[FOLDER + "/Old.sdr/metadata.pdf.lua"] = True  # KOReader's record stays
    g.files["/b/mine.epub"] = True
    bookstream.sweep()
    assert list(g.seen.removed.values()) == [FOLDER + "/Old.pdf"]
    assert list(g.seen.forgotten.values()) == [FOLDER + "/Old.pdf"]


def test_sweep_without_the_folder_does_nothing(stream):
    g, _, bookstream = stream
    g.files["/b/mine.epub"] = True
    bookstream.sweep()
    assert len(g.seen.removed) == 0
