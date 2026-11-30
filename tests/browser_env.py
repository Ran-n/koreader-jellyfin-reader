#!/usr/bin/env python3
"""
Shared set-up for the browser tests: a fake server with a 30-chapter series, the item actions,
and helpers to tap entries, find dialogs, press buttons and search.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 11:20:00.000000
Revised: 2026/11/30 15:05:43.835790
"""

import pytest
from stubs import install

LIBS = [{"Id": "L", "Name": "Manga"}, {"Id": "B", "Name": "Libros"}]
SERIES = [
    {"Name": "Dune", "IsSeries": False, "Count": 1, "Unread": 1, "FirstId": "d"},
    {"Name": "One Piece", "IsSeries": True, "Count": 30, "Unread": 29, "FirstId": "c1"},
]
ITEMS = [
    {"Id": "c1", "Name": "One Piece - Chapter 0001", "Streamable": True, "Played": True},
    {"Id": "c2", "Name": "One Piece - Chapter 0002", "Streamable": True, "Percent": 42.7},
] + [{"Id": f"c{n}", "Name": f"One Piece - Chapter {n:04d}", "Streamable": True} for n in range(3, 31)]
DUNE = {"Id": "d", "Name": "Dune", "Streamable": False}


def fake_cover(lua):
    """Cover.widget stand-in: records each cover asked for and each image freed (in `covers`)."""
    lua.execute("covers = { asked = {}, freed = 0 }")
    return lua.eval("""{ widget = function(fetch, item, w, h)
        table.insert(covers.asked, { id = item.Id, w = w, h = h, fetch = fetch })
        return { class = "cover", id = item.Id }, function() covers.freed = covers.freed + 1 end
    end }""")


@pytest.fixture
def browsing(lua, load, core, to_lua):
    g = install(lua)
    calls = []
    asked = {"series": 0, "items": 0}

    def series(lib):
        asked["series"] += 1
        return to_lua(SERIES) if lib == "L" else (None, "server answered 500")

    def items(lib, name):
        asked["items"] += 1
        return to_lua(ITEMS)

    client = lua.table_from({
        "libraries": lambda: to_lua(LIBS),
        "series": series,
        "items": items,
        "item": lambda item_id: to_lua(DUNE),
    })
    on_device = {"c1": "/b/c1.cbz"}
    actions = lua.table_from({
        "localPath": lambda item: on_device.get(item.Id),
        "open": lambda item: calls.append(("open", item.Id)),
        "stream": lambda item, hooks: calls.append(("stream", item.Id, hooks)),
        "streamFile": lambda item: calls.append(("streamFile", item.Id)),
        "download": lambda item: calls.append(("download", item.Id)),
    })
    made = []

    def make_cover_menu(fetch):
        made.append(fetch)
        return lua.eval('require("ui/widget/menu")')

    core.CONFIG.show_covers = True
    browser = load("browser")(core, make_cover_menu, lambda *a: load("listview")(*a), fake_cover(lua))
    menu = browser.show(client, actions)
    return g, menu, calls, made, client, asked


def rows(menu):
    return [(e.text, e.mandatory) for e in menu.item_table.values()]


def select(menu, text):
    next(e for e in menu.item_table.values() if e.text == text).callback()


def last_shown(g, kind):
    return next(w for w in reversed(list(g.seen.shown.values())) if w["class"] == kind)


def buttons(dialog):
    return [b.text for row in dialog.buttons.values() for b in row.values()]


def press(dialog, text):
    next(b for row in dialog.buttons.values() for b in row.values() if b.text == text).callback()


def notices(g):
    return [w.text for w in g.seen.shown.values() if w["class"] == "info" and w.timeout]


def search(g, menu, query):
    menu.onLeftButtonTap(menu)
    dialog = last_shown(g, "input")
    dialog.typed = query
    press(dialog, "Search")
    return dialog
