#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:39.599582
Revised: 2026/11/30 22:11:39.599582

Shared set-up for the updater tests: the update modules in LuaJIT (the Lua KOReader runs, with its ffi
and bit libraries), a libcrypto for Ed25519 like the one KOReader ships, the signing tool loaded as a
module, and a throwaway key pair.

The libcrypto is found from JFR_LIBCRYPTO, else Git for Windows' copy, else the system's.
"""

import ctypes.util
import importlib.machinery
import importlib.util
import os
from pathlib import Path

import pytest
from lupa.luajit21 import LuaRuntime

REPO = Path(__file__).resolve().parent.parent
UPDATE = REPO / "jellyfinreader.koplugin" / "jellyfinreader" / "update"
SIGN_TOOL = REPO / "tools" / "koreader-jellyfin-reader-sign.py"
GIT_LIBCRYPTO = Path("C:/Program Files/Git/mingw64/bin/libcrypto-3-x64.dll")


def libcrypto_path():
    if os.environ.get("JFR_LIBCRYPTO"):
        return os.environ["JFR_LIBCRYPTO"]
    if GIT_LIBCRYPTO.exists():
        return str(GIT_LIBCRYPTO)
    found = ctypes.util.find_library("crypto")
    if not found:
        pytest.fail("no libcrypto found: set JFR_LIBCRYPTO to one (the updater tests need Ed25519)")
    return found


def load_sign_tool():
    loader = importlib.machinery.SourceFileLoader("jfr_sign_tool", str(SIGN_TOOL))
    spec = importlib.util.spec_from_loader("jfr_sign_tool", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def sign_tool():
    return load_sign_tool()


@pytest.fixture
def jit():
    """A LuaJIT runtime that passes strings as bytes both ways (hashes and signatures are binary)."""
    return LuaRuntime(encoding=None, unpack_returned_tuples=True)


@pytest.fixture
def update_module(jit):
    """update_module(name) -> the file's return value."""
    return lambda name: jit.eval(f"dofile([[{(UPDATE / f'{name}.lua').as_posix()}]])".encode())


@pytest.fixture
def ed25519(jit, update_module):
    lib = jit.eval(f"require('ffi').load([[{libcrypto_path()}]])".encode())
    return update_module("ed25519")(lib)


@pytest.fixture
def minisign(update_module, ed25519):
    return update_module("minisign")(update_module("blake3"), ed25519)


@pytest.fixture
def key_pair(sign_tool):
    """A fresh secret key and its 32-byte public key."""
    secret = sign_tool.Ed25519PrivateKey.generate()
    return secret, sign_tool.public_bytes(secret.public_key())


def lua_list(jit, values):
    table = jit.table()
    for i, value in enumerate(values, 1):
        table[i] = value
    return table
