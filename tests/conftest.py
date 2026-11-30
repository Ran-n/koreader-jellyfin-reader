#!/usr/bin/env python3
"""
Shared fixtures: the plugin's Lua modules in a Lua runtime (lupa), with stand-ins for KOReader.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:08.284269
Revised: 2026/11/30 22:11:37.068390
"""

import json
from pathlib import Path

import pytest
from lupa import LuaRuntime

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "jellyfinreader.koplugin" / "jellyfinreader"
pytest_plugins = ["reading_env", "browser_env", "update_env"]

# A LuaSettings stand-in: readSetting / saveSetting / delSetting / flush on a plain table.
FAKE_SETTINGS = """
local data = {}
return {
    data = data,
    flushes = 0,
    readSetting = function(self, key) return data[key] end,
    saveSetting = function(self, key, value) data[key] = value end,
    delSetting = function(self, key) data[key] = nil end,
    flush = function(self) self.flushes = self.flushes + 1 end,
}
"""


@pytest.fixture
def lua():
    return LuaRuntime(unpack_returned_tuples=True)


def module_path(name):
    return str(PLUGIN / f"{name}.lua").replace("\\", "/")


@pytest.fixture
def load(lua):
    """load(name) -> the module's return value (a factory for most modules)."""
    return lambda name: lua.eval(f"dofile([[{module_path(name)}]])")


@pytest.fixture
def core(load):
    return load("core")


@pytest.fixture
def settings_file(lua):
    return lua.execute(FAKE_SETTINGS)


@pytest.fixture
def as_list():
    """Lua array table -> Python list."""
    return lambda t: [t[i] for i in range(1, len(t) + 1)] if t is not None else []


@pytest.fixture
def to_lua(lua):
    def convert(value):
        if isinstance(value, dict):
            return lua.table_from({k: convert(v) for k, v in value.items() if v is not None})
        if isinstance(value, list):
            return lua.table_from([convert(v) for v in value])
        return value

    return convert


def from_lua(value):
    if hasattr(value, "items") and not isinstance(value, dict):
        pairs = dict(value.items())
        if pairs and all(isinstance(k, int) for k in pairs):
            return [from_lua(pairs[i]) for i in range(1, len(pairs) + 1)]
        return {k: from_lua(v) for k, v in pairs.items()}
    return value


@pytest.fixture
def json_codec(lua, to_lua):
    """The json module KOReader provides, backed by Python's json."""
    return lua.table_from({
        "encode": lambda value: json.dumps(from_lua(value)),
        "decode": lambda text: to_lua(json.loads(text)),
    })


@pytest.fixture(name="from_lua")
def from_lua_fixture():
    """Lua tables -> Python dicts and lists, recursively."""
    return from_lua
