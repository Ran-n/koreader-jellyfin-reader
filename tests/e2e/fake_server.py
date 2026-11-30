#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:23:49.185848
Revised: 2026/11/30 22:23:49.185848

A stand-in for Jellyfin with the Reader plugin, for the end-to-end test: one library ("Manga") with
one series of three CBZ chapters, Basic login e2e/e2e, and a log of every request.
"""

import json
import re
import struct
import threading
import zipfile
import zlib
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from urllib.parse import parse_qs, urlparse

LIBRARY = "a0000000-0000-0000-0000-000000000001"
SERIES = "Test Series"
CHAPTERS = [f"c0000000-0000-0000-0000-00000000000{n}" for n in (1, 2, 3)]
LOGIN = "Basic " + b64encode(b"e2e:e2e").decode()


def png(shade):
    """A 40x60 grey PNG."""

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\x00" + bytes([shade]) * 40 for _ in range(60))
    header = struct.pack(">IIBBBBB", 40, 60, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def cbz(number):
    data = BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for page in range(3):
            archive.writestr(f"p{page + 1}.png", png(60 * page + 10 * number))
    return data.getvalue()


class Library:
    def __init__(self):
        self.files = {cid: cbz(n) for n, cid in enumerate(CHAPTERS, 1)}
        self.progress = {}
        self.requests = []
        self.lock = threading.Lock()

    def item(self, cid):
        number = CHAPTERS.index(cid) + 1
        percent, played = self.progress.get(cid, (None, False))
        return {
            "Id": cid,
            "Name": f"{SERIES} - Chapter {number:04d}",
            "Series": SERIES,
            "Volume": None,
            "Number": float(number),
            "Format": "cbz",
            "FileName": f"{SERIES} - Chapter {number:04d}.cbz",
            "Size": len(self.files[cid]),
            "Streamable": True,
            "Played": played,
            "Percent": percent,
        }


def handler(library):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, code, body=b"", kind="application/json"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def route(self, method):
            url = urlparse(self.path)
            with library.lock:
                library.requests.append(f"{method} {url.path}")
            if self.headers.get("Authorization") != LOGIN:
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="Jellyfin"')
                self.send_header("Content-Length", "0")
                return self.end_headers()
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if method == "POST" else b""
            return self.answer(method, url, body)

        def answer(self, method, url, body):
            path = url.path
            if path == "/Reader/Libraries":
                return self.send(200, [{"Id": LIBRARY, "Name": "Manga"}])
            if path == f"/Reader/Libraries/{LIBRARY}/Series":
                unread = sum(1 for c in CHAPTERS if not library.progress.get(c, (0, False))[1])
                return self.send(
                    200,
                    [
                        {
                            "Name": SERIES,
                            "IsSeries": True,
                            "Count": 3,
                            "Unread": unread,
                            "NextId": None,
                            "FirstId": CHAPTERS[0],
                        }
                    ],
                )
            if path == f"/Reader/Libraries/{LIBRARY}/Items":
                if parse_qs(url.query).get("series") != [SERIES]:
                    return self.send(200, [])
                return self.send(200, [library.item(c) for c in CHAPTERS])
            found = re.fullmatch(r"/Reader/Items/([0-9a-f-]+)(/.*)?", path)
            if not found or found.group(1) not in library.files:
                return self.send(404)
            return self.itemAnswer(method, found.group(1), found.group(2) or "", body)

        def itemAnswer(self, method, cid, rest, body):
            if rest == "" and method == "GET":
                return self.send(200, library.item(cid))
            if rest == "/Next":
                at = CHAPTERS.index(cid)
                return self.send(200, library.item(CHAPTERS[at + 1])) if at + 1 < len(CHAPTERS) else self.send(204)
            if rest == "/File":
                return self.send(200, library.files[cid], "application/octet-stream")
            if rest == "/Pages":
                return self.send(200, {"Count": 3})
            page = re.fullmatch(r"/Pages/(\d+)", rest)
            if page:
                with zipfile.ZipFile(BytesIO(library.files[cid])) as archive:
                    return self.send(200, archive.read(f"p{int(page.group(1)) + 1}.png"), "image/png")
            if rest == "/Progress" and method == "POST":
                sent = json.loads(body)
                library.progress[cid] = (sent["percent"], sent["finished"])
                return self.send(200, library.item(cid))
            return self.send(404)

        def do_GET(self):
            self.route("GET")

        def do_POST(self):
            self.route("POST")

    return Handler


def start(port=0):
    """Starts the server on 127.0.0.1; returns (server, library). server.server_address[1] is the port."""
    library = Library()
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(library))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, library
