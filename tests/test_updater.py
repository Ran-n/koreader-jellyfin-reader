#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:39.461035
Revised: 2026/11/30 22:15:47.782528

Tests for update/updater.lua with stand-ins for KOReader: when it checks, what the reader is shown,
skipping, and the install that ends in a restart question. The subprocess work is faked.
"""

import pytest
from stubs import install

OFFER = {"kind": "available", "version": "0.5.0", "page": "https://forge.example/r/0.5.0", "asset": {"name": "a"}}


class FakeBackground:
    def __init__(self, to_lua):
        self.to_lua, self.ran = to_lua, 0

    def runWork(self, work, on_done):
        self.ran += 1
        on_done(work())


@pytest.fixture
def setup(lua, load, core, settings_file, to_lua):
    def make(answers=None, apply=(True, None), is_release=True):
        g = install(lua)
        settings = load("settings")(core, settings_file, lua.eval('function() return "/mnt/us", nil end'))
        settings.load()
        answers = list(answers or [OFFER])
        notes, applied = [], []
        background = FakeBackground(to_lua)
        deps = lua.table_from({
            "M": core,
            "Settings": settings,
            "Background": lua.table_from({"runWork": lambda w, done: background.runWork(w, done)}),
            "Install": lua.table_from({
                "PREFIX": "jellyfinreader-update-",
                "apply": lambda zip_path, root: applied.append((zip_path, root)) or apply,
                "sweep": lambda *_: None,
            }),
            "notify": notes.append,
            "version": "0.4.0",
            "is_release": is_release,
            "root": "/k/plugins/jellyfinreader.koplugin",
            "updates_dir": "/k/cache/jellyfinreader-updates",
            "work": lua.table_from({
                "check": lambda current, skipped: to_lua(answers.pop(0)),
                "download": lambda offer, path: to_lua({
                    "kind": "update_ready",
                    "version": offer.version,
                    "path": path,
                }),
            }),
        })
        updater = load("update/updater")(deps)
        return updater, g, core, notes, applied, background

    return make


def dialog(g):
    shown = [w for w in g.seen.shown.values() if w["class"] == "buttons"]
    return shown[-1] if shown else None


def press(dialog_widget, text):
    for row in dialog_widget.buttons.values():
        for button in row.values():
            if button.text == text:
                return button.callback()
    raise AssertionError(f"no button {text}")


def test_built_from_source_never_checks(setup):
    updater, _, _, _, _, background = setup(is_release=False)
    updater.checkIfDue()
    updater.check(True)
    assert background.ran == 0
    assert updater.statusLine().startswith("This copy was built from source")


def test_an_offer_shows_the_banner_and_installs(setup):
    updater, g, core, notes, applied, _ = setup()
    updater.checkIfDue()
    banner = dialog(g)
    assert banner.title == "Jellyfin reader 0.5.0 is available."
    assert updater.statusLine().startswith("Jellyfin reader 0.5.0 is available (checked ")
    assert core.CONFIG.last_update_check > 0
    press(banner, "Update and restart")
    assert applied == [
        ("/k/cache/jellyfinreader-updates/jellyfinreader-update-0.5.0.zip", "/k/plugins/jellyfinreader.koplugin")
    ]
    assert g.seen.restart == "Jellyfin reader 0.5.0 is installed. Restart KOReader now to start it?"
    assert updater.statusLine() == "Jellyfin reader 0.5.0 is installed. It starts when KOReader restarts."
    assert notes == ["Downloading Jellyfin reader 0.5.0…"]


def test_checks_wait_a_day_after_success(setup):
    updater, _, _, _, _, background = setup(answers=[{"kind": "up_to_date"}])
    updater.checkIfDue()
    updater.checkIfDue()
    assert background.ran == 1 and "is up to date (checked" in updater.statusLine()


def test_a_failed_check_retries_after_an_hour_and_stores_no_time(setup):
    updater, _, core, notes, _, background = setup(
        answers=[{"kind": "failed", "reasons": ["GitHub: the request timed out"]}]
    )
    updater.checkIfDue()
    updater.checkIfDue()
    assert background.ran == 1 and core.CONFIG.last_update_check is None
    assert updater.statusLine() == "Couldn't check for updates: GitHub: the request timed out."
    assert notes == []  # an automatic check only updates the status line


def test_a_manual_failed_check_says_why(setup):
    updater, _, _, notes, _, _ = setup(answers=[{"kind": "failed", "reasons": ["GitLab: the server answered 503"]}])
    updater.check(True)
    assert notes == ["Couldn't check for updates: GitLab: the server answered 503."]


def test_a_crashed_check_is_a_failure(setup):
    updater, _, _, _, _, _ = setup(answers=[{"kind": "error", "message": "the background task stopped early"}])
    updater.check(True)
    assert updater.statusLine() == "Couldn't check for updates: the background task stopped early."


def test_turned_off_means_no_automatic_check(setup):
    updater, _, core, _, _, background = setup()
    core.CONFIG.check_updates = False
    updater.checkIfDue()
    assert background.ran == 0


def test_offline_manual_check_asks_for_wifi(setup, lua):
    updater, g, _, notes, _, background = setup()
    g.online = False
    updater.check(True)
    assert notes == ["Jellyfin reader: turn on Wi-Fi first."] and background.ran == 0


def test_skip_and_stop_skipping(setup):
    updater, g, core, _, _, _ = setup(answers=[OFFER, OFFER])
    updater.check(False)
    press(dialog(g), "Skip this version")
    assert core.CONFIG.skipped_version == "0.5.0" and updater.offer() is None
    assert updater.statusLine().startswith("Jellyfin reader 0.5.0 is available; you chose to skip it")
    updater.unskip()
    assert core.CONFIG.skipped_version is None and updater.offer().version == "0.5.0"


def test_later_hides_the_banner_until_another_version(setup):
    second = dict(OFFER)
    updater, g, _, _, _, _ = setup(answers=[OFFER, OFFER, second | {"version": "0.6.0"}])
    updater.check(False)
    press(dialog(g), "Later")
    count = len(g.seen.shown)
    updater.check(False)
    assert len(g.seen.shown) == count
    updater.check(False)
    assert dialog(g).title == "Jellyfin reader 0.6.0 is available."


def test_a_failed_swap_is_named_with_the_release_page(setup, lua):
    updater, g, _, notes, _, _ = setup(apply=(None, "Device or resource busy"))
    updater.check(True)
    press(dialog(g), "Update and restart")
    assert notes[-1] == (
        "Jellyfin reader couldn't replace itself at /k/plugins/jellyfinreader.koplugin: Device or resource busy. "
        "Download it from the release page instead: https://forge.example/r/0.5.0"
    )
    assert g.seen.restart is None


def test_start_runs_once_and_only_for_release_copies(setup, lua):
    updater, g, _, _, _, _ = setup()
    updater.start()
    first = g.seen.scheduled
    g.seen.scheduled = None
    updater.start()
    assert first is not None and g.seen.scheduled is None
    source, g2, _, _, _, _ = setup(is_release=False)
    g2.seen.scheduled = None
    source.start()
    assert g2.seen.scheduled is None
