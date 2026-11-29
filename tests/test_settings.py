#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 21:40:36.606821
Revised: 2026/11/29 21:43:16.476249
"""

"""Tests for manga-next/settings.lua: defaults, saved values from the menu, validation and reset."""

import pytest
from conftest import REPO

FAKE_STORE = """
local store = { data = {} }
function store:readSetting(key) return self.data[key] end
function store:saveSetting(key, value) self.data[key] = value end
function store:delSetting(key) self.data[key] = nil end
return store
"""


@pytest.fixture
def env(lua):
    """A fresh core, a fake G_reader_settings and settings.lua bound to them (home folder /mnt/us/books)."""
    core = lua.eval(f"dofile([[{REPO / 'manga-next' / 'core.lua'}]])")
    store = lua.execute(FAKE_STORE)
    homes = lua.eval('function() return "/mnt/us/books", "/mnt/us/documents" end')
    settings = lua.eval(f"dofile([[{REPO / 'manga-next' / 'settings.lua'}]])")(core, store, homes)
    return core, store, settings


def save(lua, store, values):
    store.data["manga_next"] = lua.table_from(values)


def test_load_without_saved_settings_uses_the_defaults(env):
    core, _, settings = env
    assert settings.load() is True
    config = core.CONFIG
    assert (config.enabled, config.ahead, config.keep_behind, config.check_interval) == (True, 1, 1, 1800)
    assert (config.manga_dir, config.series_folders, config.catalog_title) == ("/mnt/us/books", False, None)


def test_load_applies_valid_saved_values(lua, env):
    core, store, settings = env
    values = {"ahead": 3, "keep_behind": 0, "check_interval": 600, "series_folders": True, "enabled": False}
    save(lua, store, values | {"manga_dir": "/mnt/us/manga/", "catalog_title": "Home"})
    settings.load()
    for key, value in values.items():
        assert core.CONFIG[key] == value
    assert (core.CONFIG.manga_dir, core.CONFIG.catalog_title) == ("/mnt/us/manga", "Home")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("ahead", 0),
        ("ahead", 11),
        ("ahead", 1.5),
        ("ahead", "2"),
        ("keep_behind", -1),
        ("check_interval", 60),
        ("enabled", "yes"),
        ("manga_dir", ""),
        ("catalog_title", 5),
    ],
)
def test_load_ignores_invalid_values(lua, env, key, value):
    core, store, settings = env
    settings.load()
    before = core.CONFIG[key]
    save(lua, store, {key: value, "unknown_key": 1})
    settings.load()
    assert core.CONFIG[key] == before
    assert core.CONFIG["unknown_key"] is None


def test_set_saves_and_applies_at_once(env):
    core, store, settings = env
    settings.load()
    settings.set("ahead", 4)
    assert core.CONFIG.ahead == 4
    assert store.data["manga_next"]["ahead"] == 4
    assert settings.isDefault("ahead") is False


def test_set_nil_goes_back_to_the_default(env):
    core, _, settings = env
    settings.set("manga_dir", "/mnt/us/manga")
    assert core.CONFIG.manga_dir == "/mnt/us/manga"
    settings.set("manga_dir", None)
    assert core.CONFIG.manga_dir == "/mnt/us/books"
    assert settings.isDefault("manga_dir") is True


def test_set_rejects_unknown_settings(env):
    _, _, settings = env
    with pytest.raises(Exception, match="unknown manga%-next setting|unknown manga-next setting"):
        settings.set("nope", 1)


def test_reset_forgets_everything(env):
    core, store, settings = env
    settings.set("ahead", 5)
    settings.set("series_folders", True)
    settings.reset()
    assert store.data["manga_next"] is None
    assert (core.CONFIG.ahead, core.CONFIG.series_folders) == (1, False)


def test_load_reports_no_folder(lua):
    core = lua.eval(f"dofile([[{REPO / 'manga-next' / 'core.lua'}]])")
    store = lua.execute(FAKE_STORE)
    no_homes = lua.eval("function() return nil, nil end")
    settings = lua.eval(f"dofile([[{REPO / 'manga-next' / 'settings.lua'}]])")(core, store, no_homes)
    assert settings.load() is False


def test_limits_match_the_defaults(env):
    _, _, settings = env
    for key in ("ahead", "keep_behind", "check_interval"):
        limits = settings.LIMITS[key]
        assert limits["min"] <= settings.DEFAULTS[key] <= limits["max"]
