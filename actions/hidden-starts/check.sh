#!/usr/bin/env bash
# Runs the no-window scan (lint/no_window_scan.py, scope child) on the caller's checkout: the root input under
# GITHUB_WORKSPACE, else GITHUB_WORKSPACE itself, else the current folder. CI=true is set here, so a file the scan cannot
# read is red on a local run too. The scan's exit code is this step's: 1 flagged or unread, 2 a bad call (not a checkout).
set -u
here="$(cd "$(dirname "$0")" && pwd)"
scan="$here/../../lint/no_window_scan.py"
base="${GITHUB_WORKSPACE:-$(pwd)}"
sub="${ROOT_INPUT-}"
case "$sub" in
  *..*|/*) echo "hidden-starts: root must be a folder inside the workspace, not '$sub'"; exit 2 ;;
esac
root="$base"
[ -z "$sub" ] || root="$base/$sub"
# python3 is the name on Linux and macOS runners; a Windows runner has python.
py=python3
if ! python3 -c "" >/dev/null 2>&1; then py=python; fi
CI=true exec "$py" "$scan" --root "$root" --scope child
