#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["cryptography>=44", "blake3>=1"]
# ///
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:13:24.695227
Revised: 2026/11/30 22:13:24.695227

koreader-jellyfin-reader-sign: release keys and minisign-format signatures for the plugin's zip.

What it writes is what the plugin's updater (jellyfinreader/update/minisign.lua) checks, and what
`minisign -Vm <file> -P <key>` accepts. The secret key is one line of hex; it is never printed,
and `-` reads it from a hidden prompt or a pipe so it never has to rest in a plain file.
Run: uv run --script tools/koreader-jellyfin-reader-sign.py <command> ...
"""

import base64
import getpass
import hashlib
import os
import re
import sys
from pathlib import Path

import blake3
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

APP = "koreader-jellyfin-reader"
REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "jellyfinreader.koplugin"
KEYS_FILE = PLUGIN / "jellyfinreader" / "update" / "keys.lua"
UNTRUSTED_COMMENT = f"untrusted comment: signature from {APP}-sign"
TRUSTED_PREFIX = "trusted comment: "

USAGE = f"""\
{APP}-sign — release keys and signatures for {APP}

  {APP}-sign keygen <secret-file>          make a new key (never overwrites); prints its public key
  {APP}-sign public <secret-file>          print the public key (hex, then minisign's form)
  {APP}-sign sign <secret-file> <file>...  write <file>.minisig next to each release file
  {APP}-sign verify <file>...              check each file against the keys built into the plugin
  {APP}-sign keys                          print the built-in keys, signing key first

<secret-file> may be `-`: a hidden prompt in a terminal, otherwise standard input."""


class SignError(Exception):
    """A reason shown to the person running the tool."""


def version():
    """The plugin's version, from _meta.lua."""
    found = re.search(r'version\s*=\s*"([^"]+)"', (PLUGIN / "_meta.lua").read_text(encoding="utf-8"))
    if not found:
        raise SignError("_meta.lua has no version")
    return found.group(1)


def public_bytes(key):
    return key.public_bytes(Encoding.Raw, PublicFormat.Raw)


def key_id(public):
    """minisign's key ID: here the first 8 bytes of the BLAKE3 hash of the public key."""
    return blake3.blake3(public).digest()[:8]


def to_minisign(public):
    return base64.b64encode(b"Ed" + key_id(public) + public).decode()


def from_minisign(text):
    raw = base64.b64decode(text, validate=True)
    if len(raw) != 42 or raw[:2] != b"Ed" or raw[2:10] != key_id(raw[10:]):
        raise SignError(f"{text} isn't one of this tool's public keys")
    return raw[10:]


def built_in_keys():
    """The public keys in keys.lua, signing key first."""
    found = re.findall(r'"([0-9a-fA-F]{64})"', KEYS_FILE.read_text(encoding="utf-8"))
    if len(found) != 2:
        raise SignError(f"{KEYS_FILE.name} should hold two keys, found {len(found)}")
    return [bytes.fromhex(key) for key in found]


def secret_from_hex(text):
    try:
        raw = bytes.fromhex(text.strip())
    except ValueError:
        raise SignError("that isn't a release secret key: not hex") from None
    if len(raw) != 32:
        raise SignError("that isn't a release secret key: wrong length")
    return Ed25519PrivateKey.from_private_bytes(raw)


def read_secret(source, stdin=sys.stdin):
    if source == "-":
        text = getpass.getpass("Release secret key: ") if stdin.isatty() else stdin.read()
    else:
        try:
            text = Path(source).read_text(encoding="utf-8")
        except OSError as error:
            raise SignError(f"couldn't read {source}: {error.strerror}") from None
    return secret_from_hex(text)


def describe(public):
    return f"{public.hex()}\n{to_minisign(public)}\n"


def keygen(path):
    key = Ed25519PrivateKey.generate()
    secret = key.private_bytes_raw().hex()
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SignError(f"{path} already exists; it is never overwritten") from None
    with os.fdopen(fd, "w", encoding="ascii") as file:
        file.write(secret + "\n")
        file.flush()
        os.fsync(file.fileno())
    return describe(public_bytes(key.public_key()))


def statement(release_version, name, blake3_hex):
    """The release statement signed in the trusted comment."""
    return f"{APP}-release-v2 version:{release_version} file:{name} blake3:{blake3_hex.lower()}"


def digests(path):
    data = Path(path).read_bytes()
    return blake3.blake3(data).hexdigest(), hashlib.blake2b(data, digest_size=64).digest()


def sign_text(key, blake2b, comment):
    if "\n" in comment or "\r" in comment:
        raise SignError("the trusted comment must be one line")
    file_signature = key.sign(blake2b)
    global_signature = key.sign(file_signature + comment.encode())
    first = b"ED" + key_id(public_bytes(key.public_key())) + file_signature
    return (
        f"{UNTRUSTED_COMMENT}\n{base64.b64encode(first).decode()}\n"
        f"{TRUSTED_PREFIX}{comment}\n{base64.b64encode(global_signature).decode()}\n"
    )


def parse(text):
    """The four lines of a .minisig: (key ID, file signature, trusted comment, global signature)."""
    lines = [line.removesuffix("\r") for line in text.split("\n")]
    if len(lines) < 4 or not lines[0].startswith("untrusted comment: "):
        raise SignError("it doesn't start with an untrusted comment")
    try:
        first = base64.b64decode(lines[1], validate=True)
        global_signature = base64.b64decode(lines[3], validate=True)
    except ValueError:
        raise SignError("a signature line isn't base64") from None
    if first[:2] != b"ED" or len(first) != 74 or len(global_signature) != 64:
        raise SignError("it isn't a prehashed minisign signature")
    if not lines[2].startswith(TRUSTED_PREFIX):
        raise SignError("the trusted comment line is missing its prefix")
    return first[2:10], first[10:], lines[2][len(TRUSTED_PREFIX) :], global_signature


def check_name(path, release_version):
    name = Path(path).name
    prefix = f"{APP}-{release_version}"
    if not (name.startswith(prefix + ".") or name.startswith(prefix + "-")):
        raise SignError(f"{name} isn't a {prefix} release file; sign from the release tag's checkout")
    return name


def sign_assets(key, paths, release_version):
    names = [check_name(path, release_version) for path in paths]
    written = []
    for path, name in zip(paths, names, strict=True):
        blake3_hex, blake2b = digests(path)
        target = Path(path).with_name(name + ".minisig")
        target.write_text(
            sign_text(key, blake2b, statement(release_version, name, blake3_hex)), encoding="ascii", newline="\n"
        )
        written.append(str(target))
    return written


def verify_one(path, release_version, keys):
    name = check_name(path, release_version)
    signature_file = Path(path).with_name(name + ".minisig")
    try:
        text = signature_file.read_text(encoding="ascii")
    except OSError as error:
        raise SignError(f"couldn't read {signature_file}: {error.strerror}") from None
    signer_id, file_signature, comment, global_signature = parse(text)
    blake3_hex, blake2b = digests(path)
    for public in keys:
        if key_id(public) != signer_id:
            continue
        verifier = Ed25519PublicKey.from_public_bytes(public)
        try:
            verifier.verify(global_signature, file_signature + comment.encode())
        except InvalidSignature:
            continue
        if comment != statement(release_version, name, blake3_hex):
            raise SignError(f"{name}: the signed statement is for another file or version")
        try:
            verifier.verify(file_signature, blake2b)
        except InvalidSignature:
            raise SignError(f"{name}: the signature isn't for this file's bytes") from None
        return f"{name}: signed by {to_minisign(public)}"
    raise SignError(f"{name}: not signed by a built-in key")


def run(arguments, stdin=sys.stdin):
    command = arguments[0] if arguments else None

    def secret():
        if len(arguments) < 2:
            raise SignError(f"no secret file given\n\n{USAGE}")
        return arguments[1]

    def files(start):
        if len(arguments) <= start:
            raise SignError(f"no files given\n\n{USAGE}")
        return arguments[start:]

    if command == "keygen":
        return keygen(secret())
    if command == "public":
        return describe(public_bytes(read_secret(secret(), stdin).public_key()))
    if command == "sign":
        key = read_secret(secret(), stdin)
        return "\n".join(sign_assets(key, files(2), version())) + "\n"
    if command == "verify":
        keys = built_in_keys()
        return "\n".join(verify_one(path, version(), keys) for path in files(1)) + "\n"
    if command == "keys":
        return "".join(to_minisign(key) + "\n" for key in built_in_keys())
    if command in ("--help", "-h"):
        return USAGE + "\n"
    raise SignError(USAGE if command is None else f"unknown command {command!r}\n\n{USAGE}")


def main():
    try:
        sys.stdout.write(run(sys.argv[1:]))
    except SignError as error:
        sys.stderr.write(f"{APP}-sign: {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
