#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["blake3>=1"]
# ///
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:13:24.594137
Revised: 2026/11/30 22:15:26.972078

build-release: the release zip koreader-jellyfin-reader-<version>.zip and its .b3 in dist/.

The zip holds the plugin folder as git tracks it, plus jellyfinreader/release.lua, the marker that
tells the plugin it is a release copy (one that checks for updates). Entries are sorted and dated
1980-01-01 with mode 644, so the same commit always gives the same bytes.
Run: uv run --script tools/build-release.py [--out <folder>]   (then sign with koreader-jellyfin-reader-sign)
"""

import argparse
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import blake3

APP = "koreader-jellyfin-reader"
REPO = Path(__file__).resolve().parent.parent
PLUGIN = "jellyfinreader.koplugin"
MARKER = f"{PLUGIN}/jellyfinreader/release.lua"
MARKER_TEXT = (
    '-- Present only in release zips: this copy checks GitHub and GitLab for updates.\nreturn { build = "release" }\n'
)
EPOCH = (1980, 1, 1, 0, 0, 0)


def version():
    text = (REPO / PLUGIN / "_meta.lua").read_text(encoding="utf-8")
    return re.search(r'version\s*=\s*"([^"]+)"', text).group(1)


def tracked_files():
    listed = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z", "--", PLUGIN], check=True, capture_output=True
    ).stdout.decode()
    return sorted(name for name in listed.split("\0") if name and name != MARKER)


def entry(name):
    info = zipfile.ZipInfo(name, EPOCH)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o40755 << 16) | 0x10 if name.endswith("/") else 0o100644 << 16
    return info


def folders(files):
    found = set()
    for name in files:
        parts = name.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            found.add("/".join(parts[:i]) + "/")
    return sorted(found)


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    name = f"{APP}-{version()}.zip"
    target = out / name
    files = tracked_files()
    with zipfile.ZipFile(target, "w") as archive:
        for folder in folders([*files, MARKER]):
            archive.writestr(entry(folder), b"")
        for file in sorted([*files, MARKER]):
            data = MARKER_TEXT.encode() if file == MARKER else (REPO / file).read_bytes()
            archive.writestr(entry(file), data)
    checksum = out / (name + ".b3")
    checksum.write_text(f"{blake3.blake3(target.read_bytes()).hexdigest()}  {name}\n", encoding="ascii", newline="\n")
    return target, checksum


def main():
    parser = argparse.ArgumentParser(description="The release zip and its .b3, in dist/ unless --out says otherwise.")
    parser.add_argument("--out", type=Path, default=REPO / "dist", help="folder for the zip and its .b3 (dist/)")
    target, checksum = build(parser.parse_args().out)
    print(target)
    print(checksum)
    return 0


if __name__ == "__main__":
    sys.exit(main())
