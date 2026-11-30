#!/usr/bin/env python3
"""
Tests for streamer.lua with a stand-in image viewer: pages fetched when shown, the next one
fetched ahead while a page is read, and nothing fetched after the viewer closes.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 11:30:00.000000
Revised: 2026/11/30 11:11:38.935142
"""

import pytest
from conftest import module_path

VIEWER = """
scheduled, closed_with = {}, nil
package.preload["ui/uimanager"] = function()
    return {
        scheduleIn = function(_, _, fn) table.insert(scheduled, fn) end,
        nextTick = function(_, fn) fn() end,
        show = function() end,
        close = function(_, w) w:onCloseWidget() end,
    }
end
package.preload["ui/renderimage"] = function()
    return {
        renderImageData = function(_, data) return { data = data } end,
        renderImageFile = function() return { data = "placeholder" } end,
    }
end
package.preload["ltn12"] = function()
    return { sink = { table = function(t) return function(c) if c then table.insert(t, c) end return 1 end end } }
end
package.preload["logger"] = function() return { warn = function() end } end
local Viewer = {}
Viewer.__index = Viewer
function Viewer:new(o)
    o = setmetatable(o, self)
    o._images_list_cur, o._images_list_nb = 1, o.images_list_nb
    o.shown = o.image[1]
    return o
end
function Viewer:switchToImageNum(n) self._images_list_cur = n; self.shown = self.image[n] end
function Viewer:onShowNextImage() self:switchToImageNum(self._images_list_cur + 1) end
function Viewer:onCloseWidget() end
package.preload["ui/widget/imageviewer"] = function() return Viewer end
"""


@pytest.fixture
def stream(lua):
    lua.execute(VIEWER)
    fetched = []

    def page(_item_id, index, sink):
        fetched.append(index + 1)
        if index == 2:
            return None, "server answered 500"
        sink(f"P{index + 1}")
        return True

    client = lua.table_from({"page": page})
    streamer = lua.eval(f"dofile([[{module_path('streamer')}]])")
    closes = []
    viewer = streamer.open(client, lua.table_from({"Id": "a", "Name": "A"}), 4, 1, lambda *a: closes.append(a))
    return lua, viewer, fetched, closes


def run_scheduled(lua):
    pending = lua.globals().scheduled
    jobs = [pending[i] for i in range(1, len(pending) + 1)]
    for i in range(len(pending), 0, -1):
        pending[i] = None
    for job in jobs:
        job()


def test_next_page_is_fetched_while_reading_and_used(stream):
    lua, viewer, fetched, _ = stream
    assert viewer.shown.data == "P1" and fetched == [1]
    run_scheduled(lua)
    assert fetched == [1, 2]
    viewer.onShowNextImage(viewer)
    assert viewer.shown.data == "P2" and fetched == [1, 2]  # no second fetch


def test_failed_page_shows_the_placeholder_and_the_last_fetches_nothing_more(stream):
    lua, viewer, fetched, _ = stream
    viewer.switchToImageNum(viewer, 3)
    assert viewer.shown.data == "placeholder"
    viewer.switchToImageNum(viewer, 4)
    run_scheduled(lua)
    assert fetched == [1, 3, 4]  # nothing ahead of page 4 of 4; the jumps dropped what was ahead


def test_closing_stops_fetching_ahead(stream):
    lua, viewer, fetched, closes = stream
    lua.eval('require("ui/uimanager")').close(None, viewer)
    run_scheduled(lua)
    assert fetched == [1] and closes == [(1, 4, False)]


def test_past_the_last_page_ends_the_item(stream):
    _, viewer, _, closes = stream
    viewer.switchToImageNum(viewer, 4)
    viewer.onShowNextImage(viewer)
    assert closes == [(4, 4, True)]
