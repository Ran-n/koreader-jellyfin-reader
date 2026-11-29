#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 21:41:51.886226
Revised: 2026/11/29 21:43:16.252824
"""

"""Tests for manga-next/menu.lua with stand-ins for KOReader's widgets: every item, callback and the menu hook."""

import pytest
from conftest import REPO
from test_settings import FAKE_STORE

# Stand-ins: the last widget shown and the menu classes the patch hooks.
STUBS = """
shown = nil
local function widget(class)
    local proto = {}
    function proto.new(_, o) o.class = class; return setmetatable(o, { __index = proto }) end
    return proto
end
local SpinWidget = widget("spin")
local DownloadMgr = widget("folder")
function DownloadMgr.chooseDir(self, dir) self.start = dir; shown = self end
package.preload["ui/widget/spinwidget"] = function() return SpinWidget end
package.preload["ui/downloadmgr"] = function() return DownloadMgr end
package.preload["ui/uimanager"] = function() return { show = function(_, w) shown = w end } end
local function menuClass() return { setUpdateItemTable = function(self) self.sorted = true end } end
package.preload["apps/reader/modules/readermenu"] = function() return menuClass() end
package.preload["apps/filemanager/filemanagermenu"] = function() return menuClass() end
"""


class TouchMenu:
    def __init__(self):
        self.updates = 0

    def updateItems(self, *_):
        self.updates += 1


@pytest.fixture
def env(lua):
    lua.execute(STUBS)
    core = lua.eval(f"dofile([[{REPO / 'manga-next' / 'core.lua'}]])")
    store = lua.execute(FAKE_STORE)
    homes = lua.eval('function() return "/mnt/us/books", nil end')
    settings = lua.eval(f"dofile([[{REPO / 'manga-next' / 'settings.lua'}]])")(core, store, homes)
    settings.load()
    calls = []
    actions = lua.table_from(
        {
            "checkNow": lambda *_: calls.append("check"),
            "catalogTitles": lambda *_: lua.table_from(["Home", "Other"]),
        }
    )
    menu = lua.eval(f"dofile([[{REPO / 'manga-next' / 'menu.lua'}]])")(core, settings, actions)
    return lua, core, settings, menu, calls


def items(env):
    _, _, _, menu, _ = env
    entry = menu.item()
    table = entry.sub_item_table
    return entry, {(item.text or item.text_func()).split(":")[0]: item for item in table.values()}


def test_entry_goes_in_the_tools_menu(env):
    entry, by_label = items(env)
    assert (entry.text, entry.sorting_hint) == ("Manga next", "tools")
    assert list(by_label) == [
        "Fetch chapters automatically",
        "Catalogue",
        "Chapters kept ready",
        "Read chapters kept",
        "Check for new chapters every",
        "Chapter folder",
        "One folder per series",
        "Check for new chapters now",
        "Reset to defaults",
    ]


def test_texts_show_the_current_values(env):
    _, by_label = items(env)
    assert by_label["Catalogue"].text_func() == "Catalogue: first Jellyfin one"
    assert by_label["Chapters kept ready"].text_func() == "Chapters kept ready: 1"
    assert by_label["Check for new chapters every"].text_func() == "Check for new chapters every: 30 min"
    assert by_label["Chapter folder"].text_func() == "Chapter folder: /mnt/us/books"


def test_toggles_flip_and_save(env):
    _, core, settings, _, _ = env
    _, by_label = items(env)
    toggle = by_label["One folder per series"]
    assert toggle.checked_func() is False
    toggle.callback()
    assert core.CONFIG.series_folders is True and settings.isDefault("series_folders") is False
    by_label["Fetch chapters automatically"].callback()
    assert core.CONFIG.enabled is False


def test_spin_shows_minutes_and_saves_seconds(env):
    lua, core, _, _, _ = env
    _, by_label = items(env)
    touchmenu = TouchMenu()
    by_label["Check for new chapters every"].callback(touchmenu)
    spin = lua.globals().shown
    assert (spin["class"], spin.value, spin.value_min, spin.value_max, spin.default_value) == ("spin", 30, 5, 1440, 30)
    spin.value = 10
    spin.callback(spin)
    assert core.CONFIG.check_interval == 600
    assert touchmenu.updates == 1


def test_catalogue_choices(env):
    _, core, _, _, _ = env
    _, by_label = items(env)
    choices = list(by_label["Catalogue"].sub_item_table_func().values())
    assert [c.text for c in choices] == ["First Jellyfin catalogue", "Home", "Other"]
    assert choices[0].checked_func() is True
    choices[2].callback()
    assert core.CONFIG.catalog_title == "Other"
    assert (choices[0].checked_func(), choices[2].checked_func()) == (False, True)
    choices[0].callback()
    assert core.CONFIG.catalog_title is None


def test_folder_choice_and_back_to_home(env):
    lua, core, _, _, _ = env
    _, by_label = items(env)
    home, choose = list(by_label["Chapter folder"].sub_item_table_func().values())
    assert choose.text_func() == "Choose a folder…"
    choose.callback(TouchMenu())
    picker = lua.globals().shown
    assert (picker["class"], picker.start) == ("folder", "/mnt/us/books")
    picker.onConfirm("/mnt/us/manga")
    assert core.CONFIG.manga_dir == "/mnt/us/manga"
    assert choose.text_func() == "Folder: /mnt/us/manga"
    assert home.checked_func() is False
    home.callback()
    assert core.CONFIG.manga_dir == "/mnt/us/books"


def test_check_now_and_reset(env):
    _, core, settings, _, calls = env
    _, by_label = items(env)
    by_label["Check for new chapters now"].callback()
    assert calls == ["check"]
    settings.set("ahead", 6)
    by_label["Reset to defaults"].callback(TouchMenu())
    assert core.CONFIG.ahead == 1


def test_install_adds_the_entry_before_the_menu_is_sorted(env):
    lua, _, _, menu, _ = env
    menu.install()
    for module in ("apps/reader/modules/readermenu", "apps/filemanager/filemanagermenu"):
        cls = lua.eval(f'require("{module}")')
        instance = lua.table_from({"menu_items": lua.table()})
        cls.setUpdateItemTable(instance)
        assert instance.menu_items.manga_next.text == "Manga next"
        assert instance.sorted is True
