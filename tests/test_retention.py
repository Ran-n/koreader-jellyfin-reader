#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 13:32:37.247158
Revised: 2026/11/30 13:32:37.247158

Tests for retention.lua: which downloaded items are deleted and where each series' reading stands.
"""

import pytest


@pytest.fixture
def retention(load):
    return load("retention")


def entries(lua, *rows):
    return lua.table_from([lua.table_from(r) for r in rows])


def test_stale_keeps_the_most_recent_read_ones_and_everything_unread(lua, retention, as_list):
    rows = entries(
        lua,
        {"id": "a", "opened": 10},
        {"id": "b", "opened": 20, "prev": "a"},
        {"id": "c", "opened": 30, "prev": "b"},
        {"id": "d", "opened": 40, "prev": "c"},  # current
        {"id": "e", "prev": "d"},  # fetched ahead of the current one, never opened
        {"id": "f", "prev": "e"},
        {"id": "h"},  # downloaded by hand, never opened
        {"id": "k", "opened": 5, "kept": True},
    )
    assert as_list(retention.stale(rows, "d", 1)) == ["b", "a"]
    assert as_list(retention.stale(rows, "d", 0)) == ["c", "b", "a"]
    assert as_list(retention.stale(rows, "d", 10)) == []


def test_a_jump_drops_what_was_fetched_ahead_of_the_old_place(lua, retention, as_list):
    # Read chapter 1 (2 fetched ahead), then downloaded and opened chapter 1000 (1001 fetched ahead).
    rows = entries(
        lua,
        {"id": "c1", "opened": 10},
        {"id": "c2", "prev": "c1"},
        {"id": "c1000", "opened": 20},
        {"id": "c1001", "prev": "c1000"},
    )
    assert as_list(retention.stale(rows, "c1000", 1)) == ["c2"]  # chapter 1 stays as the read one kept
    rows = entries(
        lua,
        {"id": "c1", "opened": 10},
        {"id": "c1000", "opened": 20},
        {"id": "c1001", "opened": 30, "prev": "c1000"},
        {"id": "c1002", "prev": "c1001"},
    )
    assert as_list(retention.stale(rows, "c1001", 1)) == ["c1"]


def test_going_back_drops_what_was_fetched_ahead_of_the_later_place(lua, retention, as_list):
    rows = entries(
        lua,
        {"id": "c1", "opened": 30},  # reopened after chapter 1000
        {"id": "c1000", "opened": 20},
        {"id": "c1001", "prev": "c1000"},
    )
    assert as_list(retention.stale(rows, "c1", 1)) == ["c1001"]


def test_a_loop_in_the_ahead_chain_ends(lua, retention, as_list):
    rows = entries(lua, {"id": "a", "opened": 1, "prev": "b"}, {"id": "b", "prev": "a"})
    assert as_list(retention.stale(rows, "a", 1)) == []


def test_reading_positions_are_the_last_opened_per_series(lua, retention):
    rows = entries(
        lua,
        {"id": "a", "series": "S", "opened": 10},
        {"id": "b", "series": "S", "opened": 30},
        {"id": "c", "series": "S"},
        {"id": "x", "series": "T", "opened": 5},
        {"id": "book", "opened": 50},
    )
    positions = retention.readingPositions(rows)
    assert positions["S"].id == "b"
    assert positions["T"].id == "x"
    assert sorted(positions.keys()) == ["S", "T"]
