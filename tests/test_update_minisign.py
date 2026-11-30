#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:39.193078
Revised: 2026/11/30 22:11:39.193078

Tests for update/minisign.lua and update/ed25519.lua with what the signing tool writes: accepted only
for its own statement, key and bytes; every malformed signature named. A contract test checks the
tool's output with libsodium (PyNaCl), the library minisign itself uses.
"""

import base64
import hashlib

import blake3
import nacl.bindings
import pytest
from update_env import lua_list

DATA = b"PK\x03\x04 a plugin zip"
NAME = "koreader-jellyfin-reader-0.4.0.zip"


def statement(tool, data=DATA, version="0.4.0", name=NAME):
    return tool.statement(version, name, blake3.blake3(data).hexdigest())


@pytest.fixture
def signed(sign_tool, key_pair):
    secret, public = key_pair
    text = sign_tool.sign_text(secret, hashlib.blake2b(DATA).digest(), statement(sign_tool))
    return text, public


def pair(result):
    """A Lua call's (value, reason): one returned value comes back alone, two as a tuple."""
    value, reason = result if isinstance(result, tuple) else (result, None)
    return value, reason.decode() if isinstance(reason, bytes) else reason


def accept(minisign, jit, text, keys, expected):
    signature, reason = pair(minisign.parse(text.encode()))
    if signature is None:
        return None, reason
    key, reason = pair(minisign.acceptStatement(signature, lua_list(jit, keys), expected.encode()))
    if key is None:
        return None, reason
    return pair(minisign.acceptFile(signature, key, hashlib.blake2b(DATA).digest()))


def test_a_genuine_signature_is_accepted(minisign, jit, sign_tool, signed):
    text, public = signed
    assert accept(minisign, jit, text, [public], statement(sign_tool)) == (True, None)


def test_either_trusted_key_is_enough(minisign, jit, sign_tool, signed, key_pair):
    text, public = signed
    other = sign_tool.public_bytes(sign_tool.Ed25519PrivateKey.generate().public_key())
    assert accept(minisign, jit, text, [other, public], statement(sign_tool))[0] is True


def test_a_strangers_key_is_refused(minisign, jit, sign_tool, signed):
    text, _ = signed
    stranger = sign_tool.public_bytes(sign_tool.Ed25519PrivateKey.generate().public_key())
    assert accept(minisign, jit, text, [stranger], statement(sign_tool)) == (
        None,
        "it isn't signed with the plugin's release key",
    )


@pytest.mark.parametrize(
    "expected",
    [
        {"version": "0.3.0"},
        {"name": "koreader-jellyfin-reader-0.4.0-other.zip"},
        {"data": b"other bytes"},
    ],
)
def test_another_statement_is_refused(minisign, jit, sign_tool, signed, expected):
    text, public = signed
    assert accept(minisign, jit, text, [public], statement(sign_tool, **expected)) == (
        None,
        "the signed statement is for another file or version",
    )


def test_other_bytes_fail_the_file_signature(minisign, jit, sign_tool, signed):
    text, public = signed
    signature = minisign.parse(text.encode())
    ok, reason = pair(minisign.acceptFile(signature, public, hashlib.blake2b(b"tampered").digest()))
    assert (ok, reason) == (None, "the signature isn't for these bytes")


def test_the_untrusted_comment_and_crlf_change_nothing(minisign, jit, sign_tool, signed):
    text, public = signed
    changed = text.replace("signature from koreader-jellyfin-reader-sign", "anything").replace("\n", "\r\n")
    assert accept(minisign, jit, changed, [public], statement(sign_tool))[0] is True


def test_a_changed_key_id_is_refused(minisign, jit, sign_tool, signed):
    text, public = signed
    lines = text.split("\n")
    raw = bytearray(base64.b64decode(lines[1]))
    raw[2] ^= 1
    lines[1] = base64.b64encode(bytes(raw)).decode()
    assert accept(minisign, jit, "\n".join(lines), [public], statement(sign_tool))[0] is None


def test_a_changed_trusted_comment_is_refused(minisign, jit, sign_tool, signed):
    text, public = signed
    forged = text.replace("version:0.4.0", "version:9.9.9")
    expected = statement(sign_tool, version="9.9.9")
    assert accept(minisign, jit, forged, [public], expected)[0] is None


def lines_with(text, index, value):
    lines = text.split("\n")
    lines[index] = value
    return "\n".join(lines)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda t: "", "it doesn't start with an untrusted comment"),
        (lambda t: lines_with(t, 1, "not base64!"), "a signature line isn't base64"),
        (lambda t: lines_with(t, 1, base64.b64encode(b"Ed" + bytes(72)).decode()), "legacy mode"),
        (lambda t: lines_with(t, 1, base64.b64encode(b"XX" + bytes(72)).decode()), "algorithm is unknown"),
        (lambda t: lines_with(t, 1, base64.b64encode(b"ED" + bytes(10)).decode()), "wrong length"),
        (lambda t: lines_with(t, 2, "comment: x"), "missing its prefix"),
        (lambda t: lines_with(t, 3, base64.b64encode(bytes(10)).decode()), "global signature has the wrong length"),
        (lambda t: "\n".join(t.split("\n")[:3]), "the global signature line is missing"),
        (lambda t: t.split("\n")[0], "the signature line is missing"),
    ],
)
def test_malformed_signatures_are_named(minisign, signed, change, reason):
    text, _ = signed
    signature, why = pair(minisign.parse(change(text).encode()))
    assert signature is None and reason in why


def test_malformed_keys_and_signatures_never_verify(ed25519):
    assert ed25519.verify(b"short", b"m", bytes(64)) is False
    assert ed25519.verify(bytes(32), b"m", b"short") is False
    assert ed25519.verify(bytes(32), b"m", bytes(64)) is False


def test_contract_with_libsodium(sign_tool, signed):
    """What the tool writes holds under libsodium, as minisign -Vm checks it."""
    text, public = signed
    lines = text.split("\n")
    first = base64.b64decode(lines[1])
    comment = lines[2].removeprefix("trusted comment: ")
    global_signature = base64.b64decode(lines[3])
    assert first[:2] == b"ED" and first[2:10] == blake3.blake3(public).digest()[:8]
    nacl.bindings.crypto_sign_open(first[10:] + hashlib.blake2b(DATA).digest(), public)
    nacl.bindings.crypto_sign_open(global_signature + first[10:] + comment.encode(), public)


def test_key_id_and_minisign_form(minisign, sign_tool, key_pair):
    _, public = key_pair
    assert bytes(minisign.keyId(public)) == blake3.blake3(public).digest()[:8]
    text = sign_tool.to_minisign(public)
    assert text.startswith("RW") and len(text) == 56 and sign_tool.from_minisign(text) == public
