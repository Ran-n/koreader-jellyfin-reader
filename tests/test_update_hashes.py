#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:38.700497
Revised: 2026/11/30 22:11:38.700497

Tests for update/blake3.lua and update/blake2b.lua against Python's reference hashes, whole and fed in
odd pieces, across the block and chunk edges where tree hashing changes.
"""

import hashlib
import random

import blake3
import pytest

SIZES = [0, 1, 63, 64, 65, 127, 128, 129, 1023, 1024, 1025, 2048, 2049, 3072, 4097, 8193, 70000]


def data_of(size):
    return random.Random(size).randbytes(size)


@pytest.mark.parametrize("size", SIZES)
def test_blake3_matches_the_reference(update_module, size):
    data = data_of(size)
    assert bytes(update_module("blake3").digest(data)) == blake3.blake3(data).digest()


@pytest.mark.parametrize("size", SIZES)
def test_blake2b_matches_the_reference(update_module, size):
    data = data_of(size)
    assert bytes(update_module("blake2b").digest(data)) == hashlib.blake2b(data).digest()


@pytest.mark.parametrize("piece", [1, 37, 64, 1000, 65536])
def test_incremental_equals_whole(update_module, piece):
    data = data_of(5000)
    b3, b2 = update_module("blake3").new(), update_module("blake2b").new()
    for i in range(0, len(data), piece):
        b3.update(b3, data[i : i + piece])
        b2.update(b2, data[i : i + piece])
    assert b3.hex(b3).decode() == blake3.blake3(data).hexdigest()
    assert bytes(b2.digest(b2)) == hashlib.blake2b(data).digest()


def test_known_vector(update_module):
    # BLAKE3 of the empty input, from the reference implementation's test vectors.
    empty = update_module("blake3").new()
    assert empty.hex(empty) == b"af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262"
