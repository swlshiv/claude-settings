#!/usr/bin/env bash
# Red and green runs for actions/hidden-starts. Each case builds a fixture git repo and runs check.sh inside it, as action.yml
# does. check.sh runs lint/check_no_window_spawn.py with --scope child. CI is stripped from the environment in every case, so check.sh must set CI=true itself (its unreadable-file case is red
# only then). GITHUB_WORKSPACE is the fixture, as on a runner.
#  - flagged-ps-red-named: a .ps1 that starts a window. Red, and the line is named.
#  - clean-ps-green: a hidden start. Green.
#  - nowindow-reason-green: a visible start with a `nowindow:` reason. Green.
#  - child-scope-raw-python-green: a raw python subprocess call. The child scope reads no python call rule, so green.
#  - unreadable-red-named: a .py file the scan cannot read. Red and named.
#  - workspace-root-is-github-workspace: run from another folder, check.sh reads GITHUB_WORKSPACE. Red and named.
#  - non-git-exit-2: a plain folder. Exit 2.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
check="$here/check.sh"
[ -f "$check" ] || { echo "FAIL - actions/hidden-starts/check.sh is missing"; exit 1; }
# One run folder per test run (test-temp-standard): lint/_test_temp.py makes it under the repo's one temp root.
work=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import _test_temp; print(_test_temp.run_folder())' "$root/lint") || work=""
[ -n "$work" ] || { echo "FAIL - run folder: lint/_test_temp.py made no run folder"; exit 1; }
mkdir -p "$work" || { echo "FAIL - run folder: the folder could not be made"; exit 1; }  # the python step above may have removed it at its exit
trap 'rm -rf "$work"' EXIT
export GIT_CONFIG_GLOBAL=/dev/null GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
bad=0
out=""
got=0

fixture() { # name: a fresh git repo under the run folder, with no tracked files yet. Prints its path.
  d="$work/$1"
  mkdir -p "$d" && git -C "$d" init -q && printf '%s\n' "$d"
}

track() { # dir rel body: write one file under dir and track it
  mkdir -p "$1/$(dirname "$2")" && printf '%b' "$3" > "$1/$2" && git -C "$1" add -- "$2"
}

check_in() { # cwd workspace: run check.sh from cwd with GITHUB_WORKSPACE set, and CI stripped. Sets out and got.
  out="$(cd "$1" && env -u CI GITHUB_WORKSPACE="$2" bash "$check" 2>&1)"; got=$?
}

expect() { # want-exit label dir [text]: check.sh on dir; the text, when given, must be in its output
  check_in "$3" "$3"
  if [ "$got" -eq "$1" ] && { [ -z "${4:-}" ] || printf '%s' "$out" | grep -q -F -- "$4"; }; then echo "ok   $2"
  else echo "FAIL $2 (exit $got, wanted $1)"; printf '%s\n' "$out" | sed 's/^/     /'; bad=1; fi
}

flagged="$(fixture flagged-ps)" || { echo "fixture setup failed: flagged-ps"; exit 1; }
track "$flagged" toolchain/red_start.ps1 'Start-Process notepad.exe\n'
clean="$(fixture clean-ps)" || { echo "fixture setup failed: clean-ps"; exit 1; }
track "$clean" toolchain/ok_hidden.ps1 'Start-Process -FilePath notepad.exe -WindowStyle Hidden\n'
nowindow="$(fixture nowindow-ps)" || { echo "fixture setup failed: nowindow-ps"; exit 1; }
track "$nowindow" toolchain/ok_fg.ps1 'Start-Process notepad.exe  # nowindow: the owner asked to see the file\n'
rawpy="$(fixture child-raw-py)" || { echo "fixture setup failed: child-raw-py"; exit 1; }
track "$rawpy" hooks/raw.py "import subprocess\nsubprocess.run(['x'])\n"
unread="$(fixture unreadable)" || { echo "fixture setup failed: unreadable"; exit 1; }
track "$unread" toolchain/unclosed_probe.py 'x = """\nstart never closed\n'
plain="$work/not-git"; mkdir -p "$plain" && printf '$x = 1\n' > "$plain/a.ps1"
git -C "$plain" rev-parse --git-dir >/dev/null 2>&1 && { echo "fixture setup failed: the plain folder is a git checkout"; exit 1; }

expect 1 flagged-ps-red-named "$flagged" "toolchain/red_start.ps1:1:"
expect 0 clean-ps-green "$clean"
expect 0 nowindow-reason-green "$nowindow"
expect 0 child-scope-raw-python-green "$rawpy"
expect 1 unreadable-red-named "$unread" "toolchain/unclosed_probe.py"
expect 2 non-git-exit-2 "$plain"

# The root defaults to the caller's workspace, not the folder check.sh runs from: run in the clean repo with the flagged one as
# GITHUB_WORKSPACE, and the flagged start must be named.
check_in "$clean" "$flagged"
if [ "$got" -eq 1 ] && printf '%s' "$out" | grep -q -F -- "toolchain/red_start.ps1:1:"; then echo "ok   workspace-root-is-github-workspace"
else echo "FAIL workspace-root-is-github-workspace (exit $got, wanted 1)"; printf '%s\n' "$out" | sed 's/^/     /'; bad=1; fi
exit $bad
