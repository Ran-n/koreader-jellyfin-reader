#!/usr/bin/env python3
"""
Tests for http.lua with stand-in sockets: the request it makes, the host looked up once per
LOOKUP_KEPT, the Host header, and errors raised as plain text.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 11:30:00.000000
Revised: 2026/11/30 16:50:58.331721
"""

import pytest

SOCKETS = """
lookups, requests, clock = 0, {}, 1000
os.time = function() return clock end
package.preload["socket"] = function()
    return {
        skip = function(_, ...) return select(2, ...) end,
        dns = { toip = function(host)
            lookups = lookups + 1
            if host == "nowhere.example" then return nil, "host not found" end
            return "192.0.2.7"
        end },
    }
end
package.preload["ltn12"] = function()
    return {
        source = { string = function(s) return s end },
        sink = { table = function(t) return function(chunk) if chunk then table.insert(t, chunk) end return 1 end end },
    }
end
package.preload["socketutil"] = function()
    return { set_timeout = function() end, reset_timeout = function() end }
end
package.preload["socket.http"] = function()
    return { request = function(req)
        table.insert(requests, req)
        if req.url:find("broken") then error("closed") end
        req.sink("ok")
        return 1, 200
    end }
end
"""


@pytest.fixture
def request_fn(lua, load, core):
    lua.execute(SOCKETS)
    return load("http")(core)


def test_host_looked_up_once_and_sent_as_host_header(lua, request_fn):
    code, body = request_fn(lua.table_from({"url": "http://jf.example:8096/Reader/Libraries"}))
    assert (code, body) == (200, "ok")
    request_fn(lua.table_from({"url": "http://jf.example:8096/Items/1/Images/Primary"}))
    g = lua.globals()
    assert g.lookups == 1
    first = g.requests[1]
    assert first.url == "http://192.0.2.7:8096/Reader/Libraries"
    assert first.headers.Host == "jf.example:8096"


def test_lookup_repeated_after_ten_minutes(lua, request_fn):
    request_fn(lua.table_from({"url": "http://jf.example/a"}))
    lua.globals().clock = 1000 + 601
    request_fn(lua.table_from({"url": "http://jf.example/b"}))
    assert lua.globals().lookups == 2


def test_failed_lookup_leaves_the_name_for_the_request_to_report(lua, request_fn):
    request_fn(lua.table_from({"url": "http://nowhere.example/a"}))
    req = lua.globals().requests[1]
    assert req.url == "http://nowhere.example/a" and req.headers.Host is None


def test_addresses_and_https_are_left_alone(core):
    assert core.withAddress("http://198.51.100.2:8096/x", "192.0.2.7") == "http://198.51.100.2:8096/x"
    assert core.withAddress("https://jf.example/x", "192.0.2.7") == "https://jf.example/x"
    assert core.withAddress("http://jf.example/x", None) == "http://jf.example/x"
    assert core.withAddress("http://jf.example/x?a=b", "192.0.2.7") == ("http://192.0.2.7/x?a=b", "jf.example")


def test_network_errors_raised_as_plain_text(lua, request_fn):
    with pytest.raises(Exception, match="closed"):
        request_fn(lua.table_from({"url": "http://jf.example/broken"}))
