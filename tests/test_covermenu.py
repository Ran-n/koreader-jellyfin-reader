#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 11:11:48.590088
Revised: 2026/11/30 13:32:37.484125

Tests for covermenu.lua with a stand-in Menu that lays out rows like KOReader's: narrower rows,
a cover beside each, covers fetched once and freed on close."""

import pytest
from conftest import module_path

WIDGETS = """
freed = 0
local function widget(name)
    local proto = { class = name }
    proto.__index = proto
    function proto.new(_, o) o = o or {}; return setmetatable(o, proto) end
    return proto
end
package.preload["ui/widget/container/centercontainer"] = function() return widget("center") end
package.preload["ui/geometry"] = function() return widget("geom") end
package.preload["ui/widget/container/framecontainer"] = function() return widget("frame") end
package.preload["ui/widget/textwidget"] = function() return widget("text") end
package.preload["ui/font"] = function() return { getFace = function(_, name, size) return name .. size end } end
package.preload["ui/widget/imagewidget"] = function() return widget("image") end
package.preload["ui/size"] = function() return { padding = { small = 2, default = 5 }, border = { thin = 1 } } end
package.preload["logger"] = function() return { warn = function(...) warned = table.concat({ ... }, " ") end } end
package.preload["ui/renderimage"] = function()
    return { renderImageData = function(_, data, size, frames, w, h)
        if data == "BAD" then error("not an image") end
        return { data = data, w = w, h = h, free = function() freed = freed + 1 end }
    end }
end
scheduled = {}
package.preload["ui/uimanager"] = function()
    return { scheduleIn = function(_, delay, fn) table.insert(scheduled, fn) end }
end
package.preload["ui/widget/horizontalgroup"] = function()
    local g = widget("hgroup"); return g
end
local Menu = {}
Menu.__index = Menu
function Menu:extend(o) o = o or {}; o.__index = o; return setmetatable(o, { __index = self }) end
function Menu:new(o) o = o or {}; setmetatable(o, self); o:init(); return o end
function Menu:init() self.item_group = { resetLayout = function() end }; self:_recalculateDimen() end
function Menu:_recalculateDimen(keep)
    if keep and self.item_dimen then return end -- like KOReader's: no new size when asked to keep it
    self.item_dimen = { w = 600, h = 124 }
end
function Menu:updateItems()
    self:_recalculateDimen()
    for i = #self.item_group, 1, -1 do self.item_group[i] = nil end
    for i, entry in ipairs(self.item_table) do self.item_group[i] = { entry = entry, w = self.item_dimen.w } end
end
function Menu:onCloseWidget() self.closed = true end
package.preload["ui/widget/menu"] = function() return Menu end
"""


@pytest.fixture
def env(lua, core):
    lua.execute(WIDGETS)
    fetched = []

    def fetch(item_id, w, h):
        fetched.append((item_id, w, h))
        return {"a": "JPEG-A", "bad": "BAD"}.get(item_id)

    cover = lua.eval(f"dofile([[{module_path('cover')}]])")(core)
    cover_menu = lua.eval(f"dofile([[{module_path('covermenu')}]])")(cover, fetch)
    items = lua.table_from([
        lua.table_from({"text": "A", "cover_id": "a"}),
        lua.table_from({"text": "none", "cover_id": "missing"}),
        lua.table_from({"text": "broken", "cover_id": "bad"}),
        lua.table_from({"text": "no id"}),
    ])
    menu = cover_menu.new(cover_menu, lua.table_from({"item_table": items}))
    return lua, menu, fetched


def test_fewer_taller_rows_narrowed_for_the_cover(env):
    _, menu, _ = env
    assert menu.items_per_page == 7
    menu.updateItems(menu)
    w, h = menu.coverSize(menu)
    assert (w, h) == (80, 120)
    assert menu.item_dimen.w == 600 - (80 + 10)
    row = menu.item_group[1]
    assert row[2].entry.text == "A" and row[1].dimen.w == 90


def run_scheduled(lua):
    pending = lua.globals().scheduled
    jobs = [pending[i] for i in range(1, len(pending) + 1)]
    for i in range(len(pending), 0, -1):
        pending[i] = None
    for job in jobs:
        job()


def test_page_shows_at_once_then_covers_arrive_fetched_once(env):
    lua, menu, fetched = env
    menu.updateItems(menu)
    assert fetched == []  # nothing fetched before the page is on screen
    assert menu.item_group[1][1][1]["class"] == "frame"  # a letter box meanwhile
    run_scheduled(lua)
    assert fetched == [("a", 80, 120), ("missing", 80, 120), ("bad", 80, 120)]
    image = menu.item_group[1][1][1]
    assert image.image.data == "JPEG-A" and image.scale_factor == 0 and image.image_disposable is False
    frame = menu.item_group[2][1][1]  # no cover in Jellyfin: the default one
    assert frame["class"] == "frame" and frame.bordersize == 1
    assert frame[1].dimen.w == 78 and frame[1][1].text == "N" and frame[1][1].face == "cfont40"
    assert menu.item_group[4][1][1][1][1].text == "N"  # no cover id at all
    assert "not an image" in lua.globals().warned
    menu.updateItems(menu)
    assert len(lua.globals().scheduled) == 0 and len(fetched) == 3  # all known now: nothing to fetch


def test_a_page_turned_before_its_covers_came_fetches_only_the_new_one(env):
    lua, menu, fetched = env
    menu.updateItems(menu)
    menu.updateItems(menu)  # turned again before the first fetch ran
    run_scheduled(lua)
    assert len(fetched) == 3


def test_closed_list_fetches_nothing_and_frees_every_cover(env):
    lua, menu, fetched = env
    menu.updateItems(menu)
    run_scheduled(lua)
    menu.updateItems(menu)
    menu.onCloseWidget(menu)
    assert lua.globals().freed == 1 and menu.closed is True
    menu.covers["late"] = None
    menu.item_table[1].cover_id = "late"
    menu.cover_closed = True
    menu.updateItems(menu)
    run_scheduled(lua)
    assert ("late", 80, 120) not in fetched


def test_drawing_again_with_covers_keeps_the_row_width(env):
    lua, menu, _ = env
    menu.updateItems(menu)
    run_scheduled(lua)  # draws again keeping the size
    menu.updateItems(menu, 1, True)
    assert menu.item_dimen.w == 600 - (80 + 10)


def test_cover_widget_for_the_item_buttons(lua, core):
    lua.execute(WIDGETS)
    cover = lua.eval(f"dofile([[{module_path('cover')}]])")(core)
    image, free = cover.widget(
        lambda item_id, w, h: "JPEG-" + item_id, lua.table_from({"Id": "x", "Name": "X"}), 200, 300
    )
    assert image.image.data == "JPEG-x" and (image.width, image.height) == (200, 300)
    assert image.image_disposable is False
    free()
    assert lua.globals().freed == 1
    box, free = cover.widget(lambda *a: None, lua.table_from({"Id": "y", "Name": "yes"}), 200, 300)
    assert box[1][1].text == "Y"  # the letter box when Jellyfin has no cover
    free()
    assert lua.globals().freed == 1
