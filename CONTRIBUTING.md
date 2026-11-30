[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/11/29 20:56:26.167558 )
[//]: # (+ Revised: 	2026/11/30 08:20:37.110828 )
[//]: # ( ---------------------------------------------------------------------- )

Thank you for your interest in contributing.

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Reporting Bugs](#reporting-bugs)
- [Suggesting Features](#suggesting-features)
- [Submitting Changes](#submitting-changes)
- [Code Style](#code-style)
- [Commit Style](#commit-style)
- [License](#license)

---

## Code of Conduct

Treat everyone with respect. Harassment, discrimination, personal attacks, and bad-faith participation are not acceptable.
Discuss ideas and technical decisions constructively, and respect people's privacy.
For conduct concerns or reports unsuitable for public discussion, contact the maintainer using the Founder's Email field
in [CONTRIBUTORS](CONTRIBUTORS).

---

## Reporting Bugs

Open an issue on [GitHub](https://github.com/Ran-n/koreader-jellyfin-reader/issues) containing:

- A clear, specific title
- Steps to reproduce the problem, from what you tapped to what went wrong
- Expected behavior and actual behavior
- Your device, your KOReader version, your Jellyfin version and the Reader plugin's version
- The lines mentioning `jellyfinreader` from KOReader's `crash.log`, with addresses and passwords removed

Search existing reports first.

---

## Suggesting Features

Open an issue that describes the problem, your proposed solution, and the alternatives you considered.

---

## Submitting Changes

1. Fork the repository and clone your fork.
2. Create a focused branch from `main`.
3. Make the change, add tests, and update the relevant documentation.
4. Update the changelog when preparing the commit, then commit using the style below.
5. Open a pull request against `main`.
6. Describe why the change is needed and how you verified it (on which device and KOReader version, if you tried it).

Run the tests from the repository root with `uv run --no-project --with pytest --with lupa pytest tests -q`
and lint them with `uv run --no-project --with ruff ruff check tests`. KOReader's modules are replaced by
the stand-ins in `tests/stubs.py`; add one there when a file needs a new module.

Keep each pull request focused on one concern.
Do not include credentials, server addresses, private configuration, or unrelated generated files.

---

## Code Style

- Logic that needs no KOReader module goes in `core.lua`, with a test.
- Server calls go in `api.lua`; network work that runs in the subprocess goes in `jobs.lua`; neither touches the UI.
- What was downloaded and queued lives in `store.lua`; file operations on the device go in `library.lua`.
- User-facing flows go in `reading.lua`; `main.lua` only wires modules and hooks KOReader events.
- A new setting needs a default in `core.lua`, a check in `settings.lua`, a menu item and a README row.
- Items from the server keep Jellyfin's field names (`Id`, `Name`, `Series`); the store uses lower case.
- A function has at most 40 code lines and at most 4 parameters; nesting is at most 3 blocks deep; files stay under 200 lines.
- Every error reaches the reader as a short plain message or is logged with `logger.warn`; none is swallowed.
- Code must run on LuaJIT (Lua 5.1): no `table.unpack`, `goto` or integer division.

---

## Commit Style

Use a bracketed prefix in the title and a Conventional Commits body.

| Title prefix | Conventional Commits type | Purpose |
| --- | --- | --- |
| `[A]` | `feat` | Add a feature |
| `[R]` | `refactor` | Restructure existing code |
| `[F]` | `fix` | Fix a defect |
| `[D]` | `docs` | Change documentation |
| `[T]` | `test` | Add or change tests |
| `[C]` | `chore` | Maintain repository tooling or configuration |
| `[P]` | `perf` | Improve performance |
| `[B]` | `build` | Change builds or dependencies |
| `[S]` | `style` | Change formatting or code style |

Rules:

- Use the bracketed prefix in the title; do not replace it with a Conventional Commits prefix.
- Use a lowercase imperative verb in the Conventional Commits body; scope is optional.
- Identify breaking changes with `feat!` / `fix!` in the body or a `BREAKING CHANGE:` footer.
- Never add a `Co-Authored-By` line.
- Update [CHANGELOG.md](CHANGELOG.md) in the same commit.

Example:

```text
[F] Keep the place when a streamed page fails

fix: show a placeholder page instead of closing the viewer
```

---

## License

Contributions are governed by the [PayBack License (PBL) v2.0](LICENSE).
Personal and non-commercial use is free; commercial use is subject to its revenue-sharing terms.

Contributing does not transfer your copyright. Non-trivial contributions may entitle you to revenue sharing,
subject to listing in [CONTRIBUTORS](CONTRIBUTORS) and the license's quorum-vote process.
