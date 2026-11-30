#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:37.521734
Revised: 2026/11/30 22:11:37.521734

Tests for tools/build-release.py: the zip holds the tracked plugin files plus the release marker, the
same commit gives the same bytes, and the .b3 line is b3sum's.
"""

import importlib.machinery
import importlib.util
import zipfile

import blake3
import pytest
from update_env import REPO


@pytest.fixture(scope="module")
def build_tool():
    loader = importlib.machinery.SourceFileLoader("jfr_build", str(REPO / "tools" / "build-release.py"))
    spec = importlib.util.spec_from_loader("jfr_build", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_zip_contents_and_marker(build_tool, tmp_path):
    target, checksum = build_tool.build(tmp_path)
    assert target.name == f"koreader-jellyfin-reader-{build_tool.version()}.zip"
    with zipfile.ZipFile(target) as archive:
        names = archive.namelist()
        files = [n for n in names if not n.endswith("/")]
        assert files == sorted([*build_tool.tracked_files(), build_tool.MARKER])
        assert all(n.startswith("jellyfinreader.koplugin/") for n in names)
        assert b'build = "release"' in archive.read(build_tool.MARKER)
        assert {(i.external_attr >> 16) & 0o777 for i in archive.infolist() if not i.is_dir()} == {0o644}
    assert checksum.read_text() == f"{blake3.blake3(target.read_bytes()).hexdigest()}  {target.name}\n"


def test_same_commit_same_bytes(build_tool, tmp_path):
    first, _ = build_tool.build(tmp_path / "a")
    second, _ = build_tool.build(tmp_path / "b")
    assert first.read_bytes() == second.read_bytes()


def test_the_marker_never_sits_in_the_repo():
    assert not (REPO / "jellyfinreader.koplugin" / "jellyfinreader" / "release.lua").exists()
    assert "release.lua" in (REPO / ".gitignore").read_text()
