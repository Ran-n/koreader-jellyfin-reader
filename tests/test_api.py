#!/usr/bin/env python3
"""
Tests for api.lua against a recorded fake of the HTTP request function.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:15:08.763952
Revised: 2026/11/30 08:15:08.763952
"""

import json

import pytest


class FakeServer:
    """Answers request{...} from a dict of (method, path) -> (status, body); records every call."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, opts):
        path = opts.url.removeprefix("http://jf.example/Reader/")
        self.calls.append((opts.method, path, opts.body, opts.user, opts.password))
        status, body = self.routes.get((opts.method, path), (404, ""))
        if isinstance(status, Exception):
            raise status
        if opts.sink:
            opts.sink(body)
            return status, None
        return status, body


@pytest.fixture
def make_client(lua, load, core, json_codec):
    def make(routes):
        server = FakeServer(routes)
        api = load("api")(core, json_codec, server)
        client = api.new(lua.table_from({"base": "http://jf.example", "user": "kindle", "password": "pw"}))
        return client, server

    return make


ITEM = {
    "Id": "a1",
    "Name": "One Piece - Chapter 0101",
    "Series": "One Piece",
    "Format": "cbz",
    "Volume": None,
}


def test_get_calls_send_the_login_and_decode_json(make_client, as_list):
    client, server = make_client({("GET", "Libraries"): (200, json.dumps([{"Id": "L", "Name": "Manga"}]))})
    libraries = as_list(client.libraries()[0])
    assert [(lib.Id, lib.Name) for lib in libraries] == [("L", "Manga")]
    assert server.calls == [("GET", "Libraries", None, "kindle", "pw")]


def test_series_name_is_url_encoded(make_client):
    client, server = make_client({("GET", "Libraries/L/Items?series=One%20Piece"): (200, "[]")})
    assert len(client["items"]("L", "One Piece")) == 0
    assert server.calls[0][1] == "Libraries/L/Items?series=One%20Piece"


def test_next_is_false_when_the_server_has_nothing_yet(make_client):
    client, _ = make_client({("GET", "Items/a1/Next"): (204, "")})
    assert client.next("a1") is False


def test_nulls_become_nil(make_client):
    client, _ = make_client({("GET", "Items/a1"): (200, json.dumps(ITEM))})
    item = client.item("a1")
    assert item.Volume is None and item.Series == "One Piece"


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (401, "wrong user name or password"),
        (500, "server answered 500"),
        (404, "http://jf.example has no Jellyfin Reader plugin (is this catalogue your Jellyfin?)"),
    ],
)
def test_errors_are_plain_messages(make_client, status, message):
    client, _ = make_client({("GET", "Libraries"): (status, "")})
    assert client.libraries() == (None, message)


def test_other_calls_keep_a_plain_404(make_client):
    client, _ = make_client({})
    assert client.item("zz") == (None, "server answered 404")


def test_cover_is_fetched_resized_from_jellyfin(make_client):
    url = "http://jf.example/Items/a1/Images/Primary?fillWidth=80&fillHeight=120&quality=80&format=Jpg"
    client, server = make_client({("GET", url): (200, "JPEG")})
    assert client.cover("a1", 80, 120) == "JPEG"
    assert server.calls[0][3:] == ("kindle", "pw")
    assert client.cover("missing", 80, 120) is None


def test_network_failures_and_garbage(make_client):
    client, _ = make_client({("GET", "Libraries"): (RuntimeError("host not found"), "")})
    data, err = client.libraries()
    assert data is None and err == "can't find the server: check the Wi-Fi and the catalogue's address"
    client, _ = make_client({("GET", "Libraries"): (200, "<html>")})
    assert client.libraries() == (None, "server sent something unreadable")


def test_page_count_and_page(make_client, lua):
    client, _ = make_client({
        ("GET", "Items/a1/Pages"): (200, '{"Count": 19}'),
        ("GET", "Items/a1/Pages/0"): (200, "IMG"),
    })
    assert client.pageCount("a1")[0] == 19
    got = []
    assert client.page("a1", 0, lambda chunk: got.append(chunk)) is True
    assert got == ["IMG"]
    assert client.page("a1", 5, lambda _: None) == (None, "server answered 404")


def test_progress_posts_json(make_client):
    client, server = make_client({("POST", "Items/a1/Progress"): (200, json.dumps(ITEM))})
    assert client.progress("a1", 42.5, False).Id == "a1"
    assert json.loads(server.calls[0][2]) == {"percent": 42.5, "finished": False}


def test_download_writes_through_a_part_file(make_client, tmp_path, lua):
    client, _ = make_client({("GET", "Items/a1/File"): (200, "DATA")})
    target = tmp_path / "ch.cbz"
    opened = []

    def open_file(path):
        opened.append(path)
        return path

    def sink_for(path):
        return lambda chunk: (open(path, "a").write(chunk), 1)[1]

    assert client.download("a1", str(target), open_file, sink_for) is True
    assert opened == [str(target) + ".part"]
    assert target.read_text() == "DATA"
    assert not (tmp_path / "ch.cbz.part").exists()


def test_failed_download_leaves_nothing(make_client, tmp_path):
    client, _ = make_client({})
    target = tmp_path / "ch.cbz"

    def sink_for(path):
        return lambda chunk: (open(path, "a").write(chunk or ""), 1)[1]

    assert client.download("a1", str(target), lambda p: p, sink_for) == (
        None,
        "server answered 404",
    )
    assert list(tmp_path.iterdir()) == []
