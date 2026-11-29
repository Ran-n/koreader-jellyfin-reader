#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 21:30:19.476058
Revised: 2026/11/29 21:30:19.630776
"""

"""Shared fixtures: manga-next/core.lua loaded in a Lua runtime through lupa."""

from pathlib import Path

import pytest
from lupa import LuaRuntime

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def lua():
    return LuaRuntime(unpack_returned_tuples=True)


@pytest.fixture(scope="module")
def core(lua):
    return lua.eval(f"dofile([[{REPO / 'manga-next' / 'core.lua'}]])")


@pytest.fixture
def as_list():
    """Lua array table -> Python list."""
    return lambda lua_table: [lua_table[i] for i in range(1, len(lua_table) + 1)]
