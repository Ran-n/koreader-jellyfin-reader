#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:38.522107
Revised: 2026/11/30 22:11:38.522107

Tests for update/fetch.lua with a fake LuaSocket request: HTTPS only, redirects by hand, size caps,
short reasons, and that a redirect's own body is never passed on.
"""

import pytest


class FakeNetwork:
    """Answers by URL: (code, body, location) or an exception text to raise."""

    def __init__(self, lua, answers):
        self.lua, self.answers, self.asked = lua, answers, []

    def request(self, options):
        self.asked.append((options.url, options.headers["User-Agent"], options.headers["Accept"], options.redirect))
        answer = self.answers[options.url]
        if isinstance(answer, str):
            raise RuntimeError(answer)
        code, body, location = answer
        for i in range(0, len(body), 4):
            if options.sink(body[i : i + 4]) is None:
                return None, "sink stopped"
        options.sink(None)
        return 1, code, self.lua.table_from({"location": location} if location else {})


@pytest.fixture
def fetch(lua, load):
    def make(answers):
        network = FakeNetwork(lua, answers)
        return load("update/fetch")(network.request, "koreader-jellyfin-reader/0.4.0"), network

    return make


def test_text_follows_redirects_and_drops_their_bodies(fetch):
    client, network = fetch({
        "https://a.example/x": (302, "moved here", "https://b.example/y"),
        "https://b.example/y": (200, "the answer", None),
    })
    assert client.text("https://a.example/x", 100) == "the answer"
    assert network.asked == [
        ("https://a.example/x", "koreader-jellyfin-reader/0.4.0", "application/json", False),
        ("https://b.example/y", "koreader-jellyfin-reader/0.4.0", "application/json", False),
    ]


def test_each_passes_parts_in_order(fetch, lua):
    client, _ = fetch({"https://a.example/z": (200, "0123456789", None)})
    parts = []
    take = lua.eval("function(store) return function(chunk) store(chunk); return true end end")(parts.append)
    assert client.each("https://a.example/z", 100, take) is True
    assert "".join(parts) == "0123456789"


@pytest.mark.parametrize(
    ("answers", "reason"),
    [
        ({"https://a.example/x": (200, "x" * 101, None)}, "the answer was too large"),
        ({"https://a.example/x": (503, "", None)}, "the server answered 503"),
        ({"https://a.example/x": (302, "", "http://plain.example/")}, "the server didn't use HTTPS"),
        ({"https://a.example/x": (302, "", None)}, "the server answered 302"),
        ({"https://a.example/x": (302, "", "https://a.example/x")}, "the server redirected too often"),
        ({"https://a.example/x": "timeout"}, "the request timed out"),
        ({"https://a.example/x": "host not found"}, "the server couldn't be found"),
        ({"https://a.example/x": "SSL handshake failed"}, "the secure connection failed"),
        ({"https://a.example/x": "closed"}, "the connection failed"),
    ],
)
def test_failures_have_short_reasons(fetch, answers, reason):
    client, _ = fetch(answers)
    assert client.text("https://a.example/x", 100) == (None, reason)


def test_plain_http_is_refused_before_asking(fetch):
    client, network = fetch({})
    assert client.text("http://a.example/x", 100) == (None, "the server didn't use HTTPS")
    assert network.asked == []


def test_a_stopped_take_stops(fetch, lua):
    client, _ = fetch({"https://a.example/z": (200, "0123456789", None)})
    take = lua.eval('function() return nil, "the file couldn\'t be written" end')
    assert client.each("https://a.example/z", 100, take) == (None, "the file couldn't be written")
