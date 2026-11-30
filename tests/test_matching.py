#!/usr/bin/env python3
"""
Tests for core.matches: what the browser's search finds.

Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 11:30:00.000000
Revised: 2026/11/30 11:11:38.885858
"""

import pytest


@pytest.mark.parametrize(
    ("name", "query", "found"),
    [
        ("One Piece - Chapter 0100", "100", True),
        ("One Piece - Chapter 0100", " 0100 ", True),
        ("One Piece - Chapter 1000", "100", False),
        ("One Piece - Chapter 0010", "100", False),
        ("One Piece - Chapter 0100", "chapter 01", True),
        ("One Piece - Chapter 0100", "PIECE", True),
        ("Dune", "piece", False),
        ("Dune", "", True),
        ("Dune", None, True),
        (None, "x", False),
        ("a.b (c)", "(c", True),  # plain text, not a Lua pattern
    ],
)
def test_matches(core, name, query, found):
    assert core.matches(name, query) is found
