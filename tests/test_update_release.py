#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:39.308035
Revised: 2026/11/30 22:11:39.308035

Tests for update/release.lua: versions, both forges' answers, and what is offered.
"""

import json

import pytest

NAME = "koreader-jellyfin-reader-{v}.zip"


def github(version, files=None, tag=None):
    names = files if files is not None else [NAME.format(v=version) + s for s in ("", ".b3", ".minisig")]
    return {
        "tag_name": tag or f"v{version}",
        "html_url": f"https://github.example/r/{version}",
        "assets": [{"name": n, "browser_download_url": f"https://gh.example/{n}"} for n in names],
    }


def gitlab(version, files=None):
    names = files if files is not None else [NAME.format(v=version) + s for s in ("", ".b3", ".minisig")]
    return {
        "tag_name": f"v{version}",
        "_links": {"self": f"https://gitlab.example/r/{version}"},
        "assets": {"links": [{"name": n, "direct_asset_url": f"https://gl.example/{n}"} for n in names]},
    }


@pytest.fixture
def release(load, json_codec):
    return load("update/release")(json_codec)


def getter(answers):
    """get(url): GitHub's or GitLab's answer (a dict, or a failure reason as a str)."""

    def get(url):
        answer = answers["GitHub" if "github" in url else "GitLab"]
        if isinstance(answer, str):
            return None, answer
        return json.dumps(answer)

    return get


def check(release, from_lua, answers, current="0.4.0", skipped=None):
    return from_lua(release.check(getter(answers), current, skipped))


@pytest.mark.parametrize(
    ("text", "parsed"),
    [("v1.2.3", (1, 2, 3, "")), ("1.2.3-rc.1", (1, 2, 3, "rc.1")), ("1.2.3+build", (1, 2, 3, ""))],
)
def test_versions(release, text, parsed):
    v = release.parseVersion(text)
    assert (v[1], v[2], v[3], v.pre) == parsed


@pytest.mark.parametrize("text", ["1.2", "x1.2.3", "1.2.3 beta", "", None])
def test_not_versions(release, text):
    assert release.parseVersion(text) is None


@pytest.mark.parametrize(
    ("a", "b", "order"),
    [
        ("1.0.0", "1.0.1", -1),
        ("1.10.0", "1.9.0", 1),
        ("1.0.0-rc.1", "1.0.0", -1),
        ("1.0.0-rc.2", "1.0.0-rc.10", -1),
        ("1.0.0-alpha", "1.0.0-1", 1),
        ("2.0.0", "2.0.0", 0),
    ],
)
def test_order(release, a, b, order):
    assert release.compare(release.parseVersion(a), release.parseVersion(b)) == order


def test_newer_release_is_offered_with_its_files(release, from_lua):
    status = check(release, from_lua, {"GitHub": github("0.5.0"), "GitLab": github("0.5.0")})
    assert status["kind"] == "available" and status["version"] == "0.5.0"
    assert status["asset"] == {
        "name": "koreader-jellyfin-reader-0.5.0.zip",
        "url": "https://gh.example/koreader-jellyfin-reader-0.5.0.zip",
        "checksum_url": "https://gh.example/koreader-jellyfin-reader-0.5.0.zip.b3",
        "signature_url": "https://gh.example/koreader-jellyfin-reader-0.5.0.zip.minisig",
    }
    assert status["page"] == "https://github.example/r/0.5.0"


def test_one_forge_can_not_hide_a_release(release, from_lua):
    status = check(release, from_lua, {"GitHub": github("0.4.0"), "GitLab": gitlab("0.6.0")})
    assert (status["version"], status["asset"]["url"]) == (
        "0.6.0",
        "https://gl.example/koreader-jellyfin-reader-0.6.0.zip",
    )


def test_a_failing_forge_is_ignored_while_the_other_answers(release, from_lua):
    status = check(release, from_lua, {"GitHub": "the server answered 503", "GitLab": gitlab("0.5.0")})
    assert status["kind"] == "available"


def test_all_failing_names_each_reason(release, from_lua):
    status = check(release, from_lua, {"GitHub": "the request timed out", "GitLab": {"tag_name": "v1.0.0"}})
    assert status == {
        "kind": "failed",
        "reasons": ["GitHub: the request timed out", "GitLab: the answer has no assets"],
    }


def test_same_or_older_is_up_to_date(release, from_lua):
    assert check(release, from_lua, {"GitHub": github("0.4.0"), "GitLab": github("0.3.0")})["kind"] == "up_to_date"


def test_pre_release_only_for_pre_release_users(release, from_lua):
    answers = {"GitHub": github("0.5.0-rc.1"), "GitLab": "down"}
    assert check(release, from_lua, answers)["kind"] == "up_to_date"
    assert check(release, from_lua, answers, current="0.5.0-beta.1")["kind"] == "available"


def test_unsigned_or_incomplete_release_is_never_offered(release, from_lua):
    files = [NAME.format(v="0.5.0"), NAME.format(v="0.5.0") + ".b3"]
    status = check(release, from_lua, {"GitHub": github("0.5.0", files), "GitLab": "down"})
    assert status == {"kind": "no_build", "version": "0.5.0"}


def test_skipped_until_a_newer_one(release, from_lua):
    answers = {"GitHub": github("0.5.0"), "GitLab": "down"}
    assert check(release, from_lua, answers, skipped="0.5.0") == {"kind": "skipped", "version": "0.5.0"}
    answers["GitHub"] = github("0.5.1")
    assert check(release, from_lua, answers, skipped="0.5.0")["kind"] == "available"


def test_a_tag_that_is_not_a_version_fails_that_forge(release, from_lua):
    status = check(release, from_lua, {"GitHub": github("0.5.0", tag="latest"), "GitLab": "down"})
    assert status["reasons"][0] == "GitHub: the release tag isn't a version"


def test_unreadable_answer(release, from_lua):
    def get(url):
        return "not json"

    status = from_lua(release.check(get, "0.4.0", None))
    assert status["reasons"] == ["GitHub: the answer wasn't readable", "GitLab: the answer wasn't readable"]


def test_sources(release):
    urls = [s.url for s in release.SOURCES.values()]
    assert urls == [
        "https://api.github.com/repos/Ran-n/koreader-jellyfin-reader/releases/latest",
        "https://gitlab.com/api/v4/projects/Ran-n%2Fkoreader-jellyfin-reader/releases/permalink/latest",
    ]
