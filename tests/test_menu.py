#!/usr/bin/env python3
"""
Tests for menu.lua with stand-ins for KOReader's widgets: every item and its callback.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:09.512706
Revised: 2026/11/30 22:11:37.727593
"""

import pytest
from stubs import install


class TouchMenu:
    def __init__(self):
        self.updates = 0

    def updateItems(self, *_):
        self.updates += 1


@pytest.fixture
def env(lua, load, core, settings_file):
    g = install(lua)
    settings = load("settings")(core, settings_file, lua.eval('function() return "/mnt/us/books", nil end'))
    settings.load()
    calls = []
    offer = {}
    updater = lua.table_from({
        "version": "0.4.0",
        "is_release": True,
        "statusLine": lambda *_: "Jellyfin reader is up to date (checked 10:00).",
        "offer": lambda *_: offer.get("now"),
        "busy": lambda *_: False,
        "check": lambda manual: calls.append(("update check", manual)),
        "unskip": lambda *_: calls.append("unskip"),
        "install": lambda *_: calls.append("install"),
    })
    actions = lua.table_from({
        "browse": lambda *_: calls.append("browse"),
        "checkNow": lambda *_: calls.append("check"),
        "catalogTitles": lambda *_: lua.table_from(["Libros", "Other"]),
        "version": "0.4.0",
        "updater": updater,
    })
    g.offer = offer
    entry = load("menu")(core, settings).item(actions)
    by_label = {(i.text or i.text_func()).split(":")[0]: i for i in entry.sub_item_table.values()}
    return g, core, settings, entry, by_label, calls


def test_entry_and_items(env):
    _, _, _, entry, by_label, _ = env
    assert (entry.text, entry.sorting_hint) == ("Jellyfin reader", "tools")
    assert list(by_label) == [
        "Browse Jellyfin",
        "Fetch and tidy automatically",
        "Server",
        "Kept ready after the one being read",
        "Read ones kept",
        "Check for new ones every",
        "Show covers when browsing",
        "Sync reading progress with Jellyfin",
        "Download folder",
        "One folder per series",
        "Check for new ones now",
        "Updates",
        "About",
        "Reset to defaults",
    ]


def test_texts_show_current_values(env):
    _, _, _, _, by_label, _ = env
    assert by_label["Server"].text_func() == "Server: first Jellyfin catalogue"
    assert by_label["Kept ready after the one being read"].text_func() == "Kept ready after the one being read: 1"
    assert by_label["Check for new ones every"].text_func() == "Check for new ones every: 30 min"
    assert by_label["Download folder"].text_func() == "Download folder: /mnt/us/books"


def test_actions(env):
    _, _, _, _, by_label, calls = env
    by_label["Browse Jellyfin"].callback()
    by_label["Check for new ones now"].callback()
    assert calls == ["browse", "check"]


def test_toggles(env):
    _, core, _, _, by_label, _ = env
    by_label["Sync reading progress with Jellyfin"].callback()
    by_label["Show covers when browsing"].callback()
    by_label["One folder per series"].callback()
    assert (core.CONFIG.report_progress, core.CONFIG.series_folders, core.CONFIG.show_covers) == (False, True, False)


def test_spin_saves_seconds(env):
    g, core, _, _, by_label, _ = env
    touch = TouchMenu()
    by_label["Check for new ones every"].callback(touch)
    spin = g.seen.shown[len(g.seen.shown)]
    assert (spin.value, spin.value_min, spin.value_max, spin.default_value) == (30, 5, 1440, 30)
    spin.value = 10
    spin.callback(spin)
    assert core.CONFIG.check_interval == 600 and touch.updates == 1
    by_label["Kept ready after the one being read"].callback(touch)
    spin = g.seen.shown[len(g.seen.shown)]
    assert (spin.value_min, spin.value_max) == (0, 10)


def test_server_choice(env):
    _, core, _, _, by_label, _ = env
    choices = list(by_label["Server"].sub_item_table_func().values())
    assert [c.text for c in choices] == ["First Jellyfin catalogue", "Libros", "Other"]
    choices[2].callback()
    assert core.CONFIG.catalog_title == "Other" and choices[2].checked_func() is True
    choices[0].callback()
    assert core.CONFIG.catalog_title is None


def test_folder_choice(env):
    g, core, _, _, by_label, _ = env
    home, choose = list(by_label["Download folder"].sub_item_table_func().values())
    choose.callback(TouchMenu())
    picker = g.seen.shown[len(g.seen.shown)]
    assert picker.start == "/mnt/us/books"
    picker.onConfirm("/mnt/us/comics")
    assert core.CONFIG.folder == "/mnt/us/comics" and choose.text_func() == "Folder: /mnt/us/comics"
    home.callback()
    assert core.CONFIG.folder == "/mnt/us/books"


def test_reset(env):
    _, core, settings, _, by_label, _ = env
    settings.set("ahead", 5)
    by_label["Reset to defaults"].callback(TouchMenu())
    assert core.CONFIG.ahead == 1


def texts(items):
    return [(i.text or i.text_func()) for i in items.values()]


def test_updates_section(env, lua):
    g, core, _, _, by_label, calls = env
    items = by_label["Updates"].sub_item_table_func()
    assert texts(items) == [
        "Version 0.4.0",
        "Jellyfin reader is up to date (checked 10:00).",
        "Check for updates automatically",
        "Check now",
        "Stop skipping ",
        "Update and restart",
    ]
    version, status, automatic, check_now, unskip, update = items.values()
    assert not version.enabled_func() and not status.enabled_func()
    assert automatic.checked_func() is True
    automatic.callback()
    assert core.CONFIG.check_updates is False
    check_now.callback()
    assert calls == [("update check", True)]
    assert unskip.enabled_func() is False and update.enabled_func() is False
    core.CONFIG.skipped_version = "0.5.0"
    assert unskip.text_func() == "Stop skipping 0.5.0" and unskip.enabled_func() is True
    g.offer["now"] = lua.table_from({"version": "0.5.0"})
    assert update.text_func() == "Update to 0.5.0 and restart" and update.enabled_func() is True
    update.callback()
    unskip.callback()
    assert calls[1:] == ["install", "unskip"]


def test_about_section(env):
    _, _, _, _, by_label, _ = env
    assert texts(by_label["About"].sub_item_table_func()) == [
        "Jellyfin reader 0.4.0",
        "By Ran#",
        "License: PayBack License (PBL) v2.0",
        "github.com/Ran-n/koreader-jellyfin-reader",
        "gitlab.com/Ran-n/koreader-jellyfin-reader",
        "codeberg.org/ran-n/koreader-jellyfin-reader",
    ]
