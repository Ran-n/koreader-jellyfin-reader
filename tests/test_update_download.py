#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:38.227372
Revised: 2026/11/30 22:11:38.227372

Tests for update/download.lua with the real hashes and signatures and a fake network: nothing of the
zip is asked for until the signed statement holds; a bad download is deleted and named plainly.
"""

import hashlib

import blake3
import pytest
from update_env import lua_list

VERSION = "0.5.0"
NAME = f"koreader-jellyfin-reader-{VERSION}.zip"
ZIP = b"PK\x03\x04" + bytes(range(256)) * 40
PAGE = "https://github.example/releases/v0.5.0"


class FakeForge:
    """Serves the zip, its .b3 and its .minisig; records what was asked for."""

    def __init__(self, files):
        self.files, self.asked = files, []

    def text(self, url, max_bytes, accept):
        self.asked.append(url)
        return self.files[url]

    def each(self, url, max_bytes, take):
        self.asked.append(url)
        data = self.files[url]
        for i in range(0, len(data), 1000):
            result = take(data[i : i + 1000])
            if result is not True:
                return result
        return True


@pytest.fixture
def setup(jit, update_module, minisign, sign_tool, key_pair, tmp_path):
    secret, public = key_pair

    def run(zip_served=ZIP, signed_bytes=ZIP, version=VERSION, b3_text=None, key=secret, keys=None):
        signature = sign_tool.sign_text(
            key,
            hashlib.blake2b(signed_bytes).digest(),
            sign_tool.statement(version, NAME, blake3.blake3(signed_bytes).hexdigest()),
        )
        files = {
            b"z": zip_served,
            b"b": (b3_text if b3_text is not None else f"{blake3.blake3(signed_bytes).hexdigest()}  {NAME}\n").encode(),
            b"s": signature.encode(),
        }
        forge = FakeForge(files)
        download = update_module("download")(
            jit.table_from({
                b"Fetch": jit.table_from({b"text": forge.text, b"each": forge.each}),
                b"Minisign": minisign,
                b"Blake3": update_module("blake3"),
                b"Blake2b": update_module("blake2b"),
                b"keys": lua_list(jit, keys if keys is not None else [public]),
            })
        )
        offer = jit.table_from({
            b"version": VERSION.encode(),
            b"page": PAGE.encode(),
            b"asset": jit.table_from({
                b"name": NAME.encode(),
                b"url": b"z",
                b"checksum_url": b"b",
                b"signature_url": b"s",
            }),
        })
        path = tmp_path / "jellyfinreader-update-0.5.0.zip"
        env = jit.eval(b"{ openFile = function(p) return io.open(p, 'wb') end, remove = os.remove }")
        result = download.run(offer, str(path).encode(), env)
        return {k.decode(): (v.decode() if isinstance(v, bytes) else v) for k, v in result.items()}, forge, path

    return run


def test_a_genuine_release_is_ready(setup):
    result, forge, path = setup()
    assert result["kind"] == "update_ready" and result["version"] == VERSION
    assert path.read_bytes() == ZIP
    assert forge.asked == [b"b", b"s", b"z"]


def test_a_strangers_signature_asks_nothing_of_the_zip(setup, sign_tool):
    stranger = sign_tool.Ed25519PrivateKey.generate()
    result, forge, path = setup(key=stranger)
    assert result["message"] == (
        "The download of Jellyfin reader 0.5.0 isn't signed with Jellyfin reader's release key, so it wasn't installed."
    )
    assert b"z" not in forge.asked and not path.exists()


def test_a_genuine_older_signature_is_refused_before_the_zip(setup):
    result, forge, _ = setup(version="0.4.0")
    assert "isn't signed" in result["message"] and b"z" not in forge.asked


def test_a_checksum_for_other_bytes_is_refused_before_the_zip(setup):
    result, forge, _ = setup(b3_text="0" * 64)
    assert "isn't signed" in result["message"] and b"z" not in forge.asked


def test_other_bytes_are_deleted(setup):
    result, _, path = setup(zip_served=ZIP[:-1] + b"!")
    assert (
        result["message"] == "The download of Jellyfin reader 0.5.0 didn't match its checksum, so it wasn't installed."
    )
    assert not path.exists()


def test_an_unreadable_checksum_file(setup):
    result, forge, _ = setup(b3_text="nonsense")
    assert result["message"] == (
        "Jellyfin reader 0.5.0 couldn't be downloaded: its checksum file isn't readable. "
        f"Try again, or download it from {PAGE}"
    )
    assert forge.asked == [b"b"]


def test_no_keys_trusted_means_not_signed(setup):
    result, _, _ = setup(keys=[])
    assert "isn't signed" in result["message"]
