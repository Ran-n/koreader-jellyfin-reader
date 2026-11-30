#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:38.115331
Revised: 2026/11/30 22:11:38.115331

Tests for tools/koreader-jellyfin-reader-sign.py: key files, signing, checking, and that the README
publishes the keys built into the plugin.
"""

import io
import re

import pytest
from update_env import REPO


def test_keygen_never_overwrites(sign_tool, tmp_path):
    path = tmp_path / "release.key"
    printed = sign_tool.keygen(str(path))
    hex_key, minisign_key = printed.split()
    assert len(path.read_text().strip()) == 64 and len(hex_key) == 64 and minisign_key.startswith("RW")
    with pytest.raises(sign_tool.SignError, match="never overwritten"):
        sign_tool.keygen(str(path))


def test_public_from_a_file_and_a_pipe(sign_tool, tmp_path):
    path = tmp_path / "release.key"
    printed = sign_tool.keygen(str(path))
    assert sign_tool.run(["public", str(path)]) == printed
    piped = io.StringIO("  " + path.read_text() + "\r\n")
    assert sign_tool.run(["public", "-"], stdin=piped) == printed


@pytest.mark.parametrize(("text", "reason"), [("zz", "not hex"), ("abcd", "wrong length")])
def test_a_bad_secret_is_named(sign_tool, text, reason):
    with pytest.raises(sign_tool.SignError, match=reason):
        sign_tool.secret_from_hex(text)


def test_sign_then_verify(sign_tool, tmp_path, key_pair, monkeypatch):
    secret, public = key_pair
    monkeypatch.setattr(sign_tool, "built_in_keys", lambda: [public])
    version = sign_tool.version()
    asset = tmp_path / f"koreader-jellyfin-reader-{version}.zip"
    asset.write_bytes(b"zip bytes")
    sign_tool.sign_assets(secret, [str(asset)], version)
    assert sign_tool.verify_one(str(asset), version, [public]).startswith(asset.name + ": signed by RW")
    asset.write_bytes(b"other bytes")
    with pytest.raises(sign_tool.SignError, match="another file or version"):
        sign_tool.verify_one(str(asset), version, [public])


def test_only_this_versions_files_are_signed(sign_tool, tmp_path, key_pair):
    secret, _ = key_pair
    other = tmp_path / "koreader-jellyfin-reader-0.0.1.zip"
    other.write_bytes(b"x")
    with pytest.raises(sign_tool.SignError, match="sign from the release tag's checkout"):
        sign_tool.sign_assets(secret, [str(other)], sign_tool.version())


def test_comment_must_be_one_line(sign_tool, key_pair):
    with pytest.raises(sign_tool.SignError, match="one line"):
        sign_tool.sign_text(key_pair[0], bytes(64), "two\nlines")


def test_built_in_keys_are_two_distinct_valid_keys(sign_tool):
    keys = sign_tool.built_in_keys()
    assert len(keys) == 2 and keys[0] != keys[1] and all(len(k) == 32 for k in keys)


def test_readme_publishes_the_built_in_keys(sign_tool):
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    published = re.findall(r"\bRW[A-Za-z0-9+/]{54}\b", readme)
    assert published == sign_tool.run(["keys"]).split()


def test_version_matches_the_changelog(sign_tool):
    changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.M).group(1) == sign_tool.version()
