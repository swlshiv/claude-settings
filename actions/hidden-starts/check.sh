#!/usr/bin/env bash
# Runs the no-window scan (lint/check_no_window_spawn.py, scope child) on the caller's checkout: the root input under
# GITHUB_WORKSPACE, else GITHUB_WORKSPACE itself, else the current folder. CI=true is set here. The scan's exit code is this
# step's, except one: a tracked file the scan could not read exits 2 there (UNKNOWN) and 1 here, so a repo not fully read is
# red, never a pass. A bad call or a root that is not a checkout stays 2.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
scan="$here/../../lint/check_no_window_spawn.py"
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
out="$(CI=true "$py" "$scan" --root "$root" --scope child 2>&1)"; code=$?
printf '%s\n' "$out"
if [ "$code" -eq 2 ] && printf '%s\n' "$out" | grep -q '^check_no_window_spawn: UNKNOWN: [0-9][0-9]* files could not be read'; then
  echo "hidden-starts: a repo not fully read is not clean; a file above could not be read"
  exit 1
fi
exit "$code"
