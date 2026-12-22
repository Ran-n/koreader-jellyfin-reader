#!/usr/bin/env bash
# ------------------------------------------------------------------------------
#+ Authors: 	Ran# <ran.hash@proton.me>
#+ Created: 	2026/12/22 12:38:05.388684
#+ Revised: 	2026/12/22 12:39:43.252837
# ------------------------------------------------------------------------------

# The checks CI runs, and the same ones to run here before a push: `bash tools/ci.sh`. The workflows
# (.github/workflows/tests.yml, .gitlab-ci.yml) call one job each; the setup only CI needs (uv, the apt
# packages, the KOReader download) stays in them.
#
#   tests  pytest, then the format and lint check of the tests and the two release tools. Any OS.
#   e2e    the plugin in the real KOReader (its Linux build) against the fake Jellyfin. Linux only, and it
#          needs KOREADER_DIR: the unpacked KOReader folder that holds reader.lua (CONTRIBUTING.md).
#
# No argument: tests, then e2e when this is Linux and KOREADER_DIR is set. Otherwise e2e is reported as
# not run, so a skipped check is never silent.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# CI runs Python 3.12 (the setup-uv step of each workflow): the same here, so the tests match
export UV_PYTHON="${UV_PYTHON:-3.12}"

LINT_PATHS=(tests tools/build-release.py tools/koreader-jellyfin-reader-sign.py)

is_linux() {
    [[ "$(uname -s)" == Linux ]]
}

tests() {
    uv run --locked pytest tests -q
    uv run --locked ruff format --check "${LINT_PATHS[@]}"
    uv run --locked ruff check "${LINT_PATHS[@]}"
}

e2e() {
    if ! is_linux; then
        echo "ci.sh: e2e runs the Linux KOReader build; on Windows run it in WSL (CONTRIBUTING.md)" >&2
        exit 1
    fi
    : "${KOREADER_DIR:?ci.sh: KOREADER_DIR must be the unpacked KOReader folder (the one holding reader.lua)}"
    if [[ ! -f "$KOREADER_DIR/reader.lua" ]]; then
        echo "ci.sh: no reader.lua in KOREADER_DIR=$KOREADER_DIR" >&2
        exit 1
    fi
    if command -v xvfb-run >/dev/null; then
        xvfb-run -a uv run --locked python tests/e2e/run.py --koreader "$KOREADER_DIR"
    else
        # No virtual display: run.py draws off-screen when DISPLAY is unset, so a desktop's display is hidden.
        env -u DISPLAY -u WAYLAND_DISPLAY uv run --locked python tests/e2e/run.py --koreader "$KOREADER_DIR"
    fi
}

case "${1:-}" in
    "")
        tests
        if is_linux && [[ -n "${KOREADER_DIR:-}" ]]; then
            e2e
        else
            echo "ci.sh: e2e not run here (needs Linux and KOREADER_DIR; see CONTRIBUTING.md)"
        fi
        ;;
    tests) tests ;;
    e2e) e2e ;;
    *)
        echo "usage: bash tools/ci.sh [tests | e2e]" >&2
        exit 2
        ;;
esac
