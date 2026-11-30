#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:23:49.210594
Revised: 2026/11/30 22:28:44.768466

End-to-end test with the real KOReader (its Linux build, drawing off-screen) against the fake
Jellyfin in fake_server.py. CI downloads KOReader; locally: an unpacked KOReader folder.

Run: uv run python tests/e2e/run.py --koreader <folder with reader.lua>
Exit code 0 when every step passed and the server saw the expected requests.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import fake_server

REPO = Path(__file__).resolve().parent.parent.parent
STEPS = [
    "ok plugin loaded",
    "ok browsed to chapter 1",
    "ok chapter 1 downloaded and opened",
    "ok chapter 2 fetched ahead",
    "ok closed the chapter",
    "ok chapter 3 streaming",
    "DONE",
]
C1, C2, C3 = fake_server.CHAPTERS
REQUESTS = [
    "GET /Reader/Libraries",
    f"GET /Reader/Items/{C1}/File",
    f"GET /Reader/Items/{C1}/Next",
    f"GET /Reader/Items/{C2}/File",
    f"POST /Reader/Items/{C1}/Progress",
    f"GET /Reader/Items/{C3}/Pages",
    f"GET /Reader/Items/{C3}/Pages/0",
    f"POST /Reader/Items/{C3}/Progress",
]


def lua_string(text):
    return "[[" + text + "]]"


def prepare(home, books, port):
    """KOReader's data folder: settings, the OPDS catalogue, the plugin and the driver patch."""
    (home / "settings").mkdir(parents=True)
    (home / "patches").mkdir()
    (home / "plugins").mkdir()
    books.mkdir()
    (home / "settings.reader.lua").write_text(
        "return {\n"
        f"    home_dir = {lua_string(str(books))},\n"
        "    quickstart_shown_version = 999999999,\n"
        "    lastfile = nil,\n"
        "}\n",
        encoding="utf-8",
    )
    catalogue = f"{{ title = 'Jellyfin', url = 'http://127.0.0.1:{port}/opds', username = 'e2e', password = 'e2e' }}"
    (home / "settings" / "opds.lua").write_text(f"return {{ servers = {{ {catalogue} }} }}\n", encoding="utf-8")
    shutil.copytree(REPO / "jellyfinreader.koplugin", home / "plugins" / "jellyfinreader.koplugin")
    shutil.copy(Path(__file__).with_name("2-e2e-driver.lua"), home / "patches" / "2-e2e-driver.lua")


def run(koreader, timeout):
    server, library = fake_server.start()
    with tempfile.TemporaryDirectory(prefix="jfr-e2e-") as scratch:
        home, books = Path(scratch) / "home", Path(scratch) / "books"
        prepare(home, books, server.server_address[1])
        # Off-screen unless a display is set (CI runs it under xvfb-run).
        drawing = {} if os.environ.get("DISPLAY") else {"SDL_VIDEODRIVER": "offscreen"}
        env = (
            os.environ
            | drawing
            | {
                "KO_HOME": str(home),
                "E2E_BOOKS": str(books),
                "EMULATE_READER_W": "600",
                "EMULATE_READER_H": "800",
            }
        )
        try:
            finished = subprocess.run(
                ["./luajit", "reader.lua", str(books)],
                cwd=koreader,
                env=env,
                timeout=timeout,
                capture_output=True,
                text=True,
                check=False,
            )
            output = finished.stdout + finished.stderr
        except subprocess.TimeoutExpired as expired:
            output = f"KOReader still running after {timeout} s\n{expired.stdout or ''}{expired.stderr or ''}"
        result = home / "e2e-result.txt"
        lines = result.read_text(encoding="utf-8").splitlines() if result.exists() else []
    server.shutdown()
    return lines, library.requests, output


def main():
    parser = argparse.ArgumentParser(description="Run the plugin in the real KOReader against a fake Jellyfin.")
    parser.add_argument("--koreader", type=Path, required=True, help="unpacked KOReader folder (holds reader.lua)")
    parser.add_argument("--timeout", type=int, default=240, help="seconds KOReader may run")
    arguments = parser.parse_args()
    lines, requests, output = run(arguments.koreader, arguments.timeout)
    print("\n".join(lines) or "(no result lines)")
    missing_steps = [step for step in STEPS if step not in lines]
    missing_requests = [request for request in REQUESTS if request not in requests]
    failures = [line for line in lines if line.startswith("FAIL")]
    if missing_steps or missing_requests or failures:
        print("\nmissing steps:", missing_steps, "\nmissing requests:", missing_requests)
        print("\nrequests seen:", *requests, sep="\n  ")
        print("\nKOReader's output (last 80 lines):", *output.splitlines()[-80:], sep="\n")
        return 1
    print(f"\nall {len(STEPS) - 1} steps passed; the server saw every expected request")
    return 0


if __name__ == "__main__":
    sys.exit(main())
