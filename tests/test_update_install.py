#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:11:39.006285
Revised: 2026/11/30 22:11:39.006285

Tests for update/install.lua with a fake file system: the swap, refusals that leave the plugin as it
was, a failed swap put back, and the sweep of leftovers.
"""

import pytest

ROOT = "/k/plugins/jellyfinreader.koplugin"
GOOD = {
    "jellyfinreader.koplugin/": None,
    "jellyfinreader.koplugin/_meta.lua": "meta new",
    "jellyfinreader.koplugin/main.lua": "main new",
    "jellyfinreader.koplugin/jellyfinreader/": None,
    "jellyfinreader.koplugin/jellyfinreader/core.lua": "core new",
}


class FakeDisk:
    def __init__(self, lua, zips):
        self.lua, self.zips = lua, zips
        self.files = {f"{ROOT}/_meta.lua": "meta old", f"{ROOT}/main.lua": "main old"}
        self.ages, self.fail_rename = {}, set()

    def dirs(self):
        return {path.rsplit("/", 1)[0] for path in self.files}

    def table(self):
        lua = self.lua
        return lua.table_from({
            "entries": lambda zip_path: lua.table_from([
                lua.table_from({"path": p, "directory": data is None}) for p, data in self.zips[zip_path].items()
            ]),
            "read": lambda zip_path, path: self.zips[zip_path][path],
            "makeDir": lambda _: None,
            "writeFile": self.write,
            "rename": self.rename,
            "purge": self.purge,
            "isDir": lambda path: any(f.startswith(path + "/") for f in self.files),
            "files": lambda d: lua.table_from([p.rsplit("/", 1)[1] for p in self.files if p.rsplit("/", 1)[0] == d]),
            "age": lambda path: self.ages.get(path, 0),
        })

    def write(self, path, data):
        self.files[path] = data
        return True

    def rename(self, src, dst):
        if (src, dst) in self.fail_rename:
            return None, "Device or resource busy"
        for path in [p for p in self.files if p.startswith(src + "/")]:
            self.files[dst + path[len(src) :]] = self.files.pop(path)
        return True

    def purge(self, d):
        for path in [p for p in self.files if p.startswith(d + "/")]:
            del self.files[path]

    def under(self, d):
        return {p[len(d) + 1 :]: v for p, v in self.files.items() if p.startswith(d + "/")}


@pytest.fixture
def setup(lua, load):
    def make(zips=None):
        disk = FakeDisk(lua, zips or {"u.zip": GOOD})
        return load("update/install")(disk.table()), disk

    return make


def test_swap_installs_the_new_files_only(setup):
    install, disk = setup()
    assert install.apply("u.zip", ROOT) is True
    assert disk.under(ROOT) == {"_meta.lua": "meta new", "main.lua": "main new", "jellyfinreader/core.lua": "core new"}
    assert not disk.under(ROOT + ".old") and not disk.under(ROOT + ".new")


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        ({"jellyfinreader.koplugin/../evil.lua": "x"}, "outside the plugin folder"),
        ({"other.koplugin/main.lua": "x"}, "outside the plugin folder"),
        ({"jellyfinreader.koplugin//etc/x": "x"}, "outside the plugin folder"),
        ({"jellyfinreader.koplugin/a\\b.lua": "x"}, "outside the plugin folder"),
    ],
)
def test_entries_outside_the_folder_refuse_the_zip(setup, extra, reason):
    install, disk = setup({"u.zip": GOOD | extra})
    ok, why = install.apply("u.zip", ROOT)
    assert ok is None and reason in why
    assert disk.under(ROOT) == {"_meta.lua": "meta old", "main.lua": "main old"} and not disk.under(ROOT + ".new")


def test_a_zip_that_is_not_the_plugin_is_refused(setup):
    zip_files = {k: v for k, v in GOOD.items() if not k.endswith("core.lua")}
    install, disk = setup({"u.zip": zip_files})
    assert install.apply("u.zip", ROOT) == (None, "the zip isn't a Jellyfin reader plugin (no jellyfinreader/core.lua)")
    assert disk.under(ROOT)["main.lua"] == "main old"


def test_a_failed_swap_puts_the_old_plugin_back(setup):
    install, disk = setup()
    disk.fail_rename.add((ROOT + ".new", ROOT))
    assert install.apply("u.zip", ROOT) == (None, "Device or resource busy")
    assert disk.under(ROOT) == {"_meta.lua": "meta old", "main.lua": "main old"}


def test_sweep_removes_old_downloads_and_half_swaps(setup, lua):
    install, disk = setup()
    updates = "/k/cache/jellyfinreader-updates"
    disk.files |= {
        f"{ROOT}.old/main.lua": "x",
        f"{updates}/jellyfinreader-update-0.5.0.zip": "old",
        f"{updates}/jellyfinreader-update-0.6.0.zip": "young",
        f"{updates}/other.zip": "kept",
    }
    disk.ages = {f"{updates}/jellyfinreader-update-0.5.0.zip": 41 * 60, f"{updates}/other.zip": 99 * 60}
    removed = []
    lua.globals().os.remove = lambda path: removed.append(path)
    install.sweep(ROOT, updates)
    assert removed == [f"{updates}/jellyfinreader-update-0.5.0.zip"]
    assert not disk.under(ROOT + ".old")
