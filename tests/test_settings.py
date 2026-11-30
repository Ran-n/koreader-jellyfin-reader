#!/usr/bin/env python3
"""
Tests for settings.lua: defaults, saved values, validation and the folder fallback.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:09.801338
Revised: 2026/11/30 22:11:37.851681
"""

import pytest


@pytest.fixture
def env(lua, load, core, settings_file):
    homes = lua.eval('function() return "/mnt/us/books", "/mnt/us" end')
    settings = load("settings")(core, settings_file, homes)
    assert settings.load() is True
    return core, settings, settings_file


def test_defaults(env):
    core, settings, _ = env
    c = core.CONFIG
    assert (c.enabled, c.ahead, c.keep_behind, c.check_interval, c.folder) == (
        True,
        1,
        1,
        1800,
        "/mnt/us/books",
    )
    assert (c.series_folders, c.report_progress, c.show_covers, c.catalog_title) == (False, True, True, None)
    assert settings.isDefault("ahead") is True


def test_set_saves_and_applies(env):
    core, settings, store = env
    settings.set("ahead", 3)
    settings.set("folder", "/mnt/us/manga")
    assert (core.CONFIG.ahead, core.CONFIG.folder) == (3, "/mnt/us/manga")
    assert store.data.jellyfin_reader.ahead == 3
    settings.set("ahead", None)
    assert core.CONFIG.ahead == 1 and settings.isDefault("ahead")


def test_unknown_key_is_refused(env):
    _, settings, _ = env
    with pytest.raises(Exception, match="unknown Jellyfin reader setting"):
        settings.set("nope", 1)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("ahead", 11),
        ("ahead", -1),
        ("ahead", 1.5),
        ("check_interval", 60),
        ("enabled", "yes"),
        ("folder", ""),
    ],
)
def test_invalid_saved_values_are_ignored(lua, env, key, value):
    core, settings, store = env
    default = settings.DEFAULTS[key]
    store.data.jellyfin_reader = lua.table_from({key: value})
    settings.load()
    expected = "/mnt/us/books" if key == "folder" else default
    assert core.CONFIG[key] == expected


def test_reset(env):
    core, settings, _ = env
    settings.set("keep_behind", 0)
    settings.reset()
    assert core.CONFIG.keep_behind == 1


def test_no_folder_at_all(lua, load, core, settings_file):
    settings = load("settings")(core, settings_file, lua.eval("function() return nil, nil end"))
    assert settings.load() is False


def test_the_old_patch_settings_are_carried_over_once(lua, load, core, settings_file):
    settings_file.data.manga_next = lua.table_from({"ahead": 4, "manga_dir": "/mnt/us/manga", "gone": 1})
    homes = lua.eval('function() return "/mnt/us/books", "/mnt/us" end')
    load("settings")(core, settings_file, homes).load()
    assert (core.CONFIG.ahead, core.CONFIG.folder) == (4, "/mnt/us/manga")
    assert settings_file.data.manga_next is None


def test_new_settings_win_over_the_old_patch_ones(lua, load, core, settings_file):
    settings_file.data.jellyfin_reader = lua.table_from({"ahead": 2})
    settings_file.data.manga_next = lua.table_from({"ahead": 4})
    homes = lua.eval('function() return "/mnt/us/books", "/mnt/us" end')
    load("settings")(core, settings_file, homes).load()
    assert core.CONFIG.ahead == 2 and settings_file.data.manga_next is None


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("skipped_version", "latest"),
        ("skipped_version", "1." * 20 + "0"),
        ("last_update_check", -5),
        ("check_updates", "yes"),
    ],
)
def test_update_state_is_validated(env, key, value):
    core, settings, _ = env
    settings.set(key, value)
    assert core.CONFIG[key] != value


def test_reset_keeps_the_updaters_state(env):
    core, settings, _ = env
    settings.set("skipped_version", "0.5.0")
    settings.set("last_update_check", 1000)
    settings.set("check_updates", False)
    settings.reset()
    assert (core.CONFIG.skipped_version, core.CONFIG.last_update_check, core.CONFIG.check_updates) == (
        "0.5.0",
        1000,
        True,
    )
