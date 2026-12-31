#!/bin/sh
# Cases for merge/install_from_main.sh, the afterMerge helper (record
# merge-reinstalls-from-main): the links in ~/.claude point at one pinned checkout,
# a worktree of the clone on a detached HEAD at main's commit, at the sibling path <clone>-live.
# The helper moves that checkout to main, then runs its install.sh from there on every platform.
# Shell script, following the layout of hooks/test_install_src.sh: named cases, each isolated, a
# pass/fail line per case, a SKIP line for a case this host cannot run, and a summary exit code.
#
# Run it from the repository root:
#
#   sh merge/test_install_from_main.sh [case ...]   # names given: run only those cases
#
# Every case builds its own temp git repos. The clone is $d/clone on branch main, the caller is a
# linked worktree at $d/linked, and the pinned checkout is $d/clone-live. The installers are marker
# stubs, except cases 8 and 9, which run the real install.sh. Each stub writes a marker file into
# its own folder, so a case can see which tree ran it. HOME and CLAUDE_CONFIG_DIR point into the
# temp dir, so the real ~/.claude is never touched. INSTALL_FROM_MAIN_UNDER_TEST lets a case point
# at another copy of the script. Cases 22 to 31 run the SessionStart hook command that settings.json
# carries; HOOK_SETTINGS_UNDER_TEST lets a case point at another settings file.

set -u

# A git hook may export these. The fixtures must not inherit them.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
# The fetches of the helper and of its hook set GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never themselves. A caller's value of
# either must not reach a case, or a case could pass with the product's own setting gone.
unset GIT_TERMINAL_PROMPT GCM_INTERACTIVE
# A cloud session exports this, and install.sh then writes settings.json as a file, not a link.
# Case 24 sets it itself.
unset CLAUDE_CODE_REMOTE
# The helper and the hook read this to choose the ref the pin follows. A caller's value must not reach a case; the cases
# that mean it (49 and 57) set it themselves.
unset CLAUDE_SETTINGS_REF

HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/../lint/_test_git.sh"  # test-run signing opt-out
REPO_ROOT="$(cd "$HERE/.." && pwd)"
SCRIPT="${INSTALL_FROM_MAIN_UNDER_TEST:-$REPO_ROOT/merge/install_from_main.sh}"
case "$SCRIPT" in /*) ;; *) SCRIPT="$PWD/$SCRIPT" ;; esac

PASS=0
FAIL=0
SKIP=0

ok() { PASS=$((PASS + 1)); printf 'ok   - %s\n' "$1"; }
bad() { FAIL=$((FAIL + 1)); printf 'FAIL - %s: %s\n' "$1" "$2"; }
skip() { SKIP=$((SKIP + 1)); printf 'SKIP - %s: %s\n' "$1" "$2"; }

# Canonicalize: on macOS, mktemp -d returns /var/folders/..., where /var is a symlink to
# /private/var. git reports worktree paths in resolved form, so every path built here goes
# through pwd -P before a comparison.
realpwd() { ( cd "$1" 2>/dev/null && pwd -P ); }

# One run folder per test run (test-temp-standard): lint/_test_temp.py makes it under the repo's one temp
# root and sweeps sibling run folders older than a day. Every temp path in this file sits under it.
work=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import _test_temp; print(_test_temp.run_folder())' "$REPO_ROOT/lint") || work=""
[ -n "$work" ] || { echo "FAIL - run folder: lint/_test_temp.py made no run folder"; exit 1; }
mkdir -p "$work" || { echo "FAIL - run folder: the folder could not be made"; exit 1; }  # the python step above may have removed it at its exit
work=$(realpwd "$work")
cleanup() { rm -rf "$work"; }
trap cleanup EXIT

# The real-install cases run install.sh under the real uname, and install.sh writes the user PATH through reg.exe on
# Windows. The stub goes first on PATH for every run here. Case 9 also passes its override, since its env -i drops PATH's.
# shellcheck source=../testing/reg_stub.sh
. "$REPO_ROOT/testing/reg_stub.sh"  # the one home of the reg.exe stub
reg_stub_suite "$work/reg-stub"

# Install-log stamps carry the zone offset, so a reader in another zone sees the true time. stamp_problems
# LOG PREFIX OFFSET prints one line per problem: each line of LOG that names PREFIX (e.g. "install_from_main.sh:")
# must start with YYYY-MM-DDTHH:MM:SS, a sign, HH:MM and a space, and its offset must be OFFSET. No output
# means it holds. hooks/test_install_src.sh has the same step: each suite keeps its own copy, since they share no helper file.
STAMP_RE='^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9][+-][0-9][0-9]:[0-9][0-9] '
stamp_problems() {
  lines=$(grep -F "$2" "$1" 2>/dev/null)
  [ -n "$lines" ] || { echo "no line of the install log names $2"; return; }
  n=$(printf '%s\n' "$lines" | grep -v -E "$STAMP_RE" | grep -c .)
  [ "$n" -eq 0 ] || echo "$n line(s) name $2 without an ISO 8601 stamp and offset, first: $(printf '%s\n' "$lines" | grep -v -E "$STAMP_RE" | head -n 1)"
  n=$(printf '%s\n' "$lines" | cut -c20-25 | grep -v -x -F -e "$3" | grep -c .)
  [ "$n" -eq 0 ] || echo "$n line(s) name $2 with an offset other than $3"
}

# Marker installers for a clone at $1. install.sh writes ran-sh.txt into its own folder, then
# exits with $STUB_EXIT (default 0). install.ps1 writes ran-ps1.txt into its own folder.
stub_installers() {
  cat > "$1/install.sh" <<'EOF'
#!/bin/sh
printf ran > "$(dirname "$0")/ran-sh.txt"
exit "${STUB_EXIT:-0}"
EOF
  cat > "$1/install.ps1" <<'EOF'
Set-Content -Path (Join-Path $PSScriptRoot 'ran-ps1.txt') -Value 'ran'
EOF
}

# The real install.sh with its landed-dirs.txt, plus a small CLAUDE.md and settings.json. The
# landed directories are created empty, as hooks/test_install_src.sh does: a full copy makes
# the install slow here, because each landed file gets its own link.
payload_files() {
  git -c core.autocrlf=false -C "$REPO_ROOT" archive HEAD install.sh landed-dirs.txt | tar -x -C "$1"
  printf '# fixture CLAUDE.md\n' > "$1/CLAUDE.md"
  printf '{}\n' > "$1/settings.json"
  while IFS= read -r sub || [ -n "$sub" ]; do
    sub=$(printf '%s' "$sub" | tr -d '\r' | sed 's/#.*//; s/^[[:space:]]*//; s/[[:space:]]*$//')
    if [ -n "$sub" ]; then mkdir -p "$1/$sub"; fi
  done < "$1/landed-dirs.txt"
}

# Fake clone at $1 on branch main, with one commit. $2 is stub (marker installers), link (marker installers that
# also link the config dir's settings.json, cases 68 to 70), file (a marker installer that writes the config dir's
# settings.json in place, a regular file, case 68), peek (a marker installer that records the lock while the helper holds
# it, case 83) or payload (the real install.sh and its manifest).
# autocrlf is off: this host sets it on, and that would turn the scripts into CRLF.
live_clone() {
  mkdir -p "$1"
  git -C "$1" init -q -b main
  git -C "$1" config core.autocrlf false
  git -C "$1" config user.email t@example.com
  git -C "$1" config user.name t
  if [ "$2" = payload ]; then
    payload_files "$1"
    git -C "$1" remote add origin https://github.com/swlshiv/claude-settings.git
  elif [ "$2" = link ]; then
    stub_installers "$1"
    link_installer "$1"
    printf '{}\n' > "$1/settings.json"
  elif [ "$2" = file ]; then
    file_installer "$1"
    printf '{"clone": "%s"}\n' "$(basename "$1")" > "$1/settings.json"
  elif [ "$2" = peek ]; then
    stub_installers "$1"
    peek_installer "$1"
  else
    stub_installers "$1"
  fi
  git -C "$1" add -A
  git -C "$1" commit -q -m init
}

# The marker installer for link: it also links the config dir's settings.json to its own folder, the act install.sh
# makes (its ln -sfn to $SRC/settings.json). A stub stands in for install.sh because payload_files reads this repo's
# git archive, and the copy red-run makes has no .git.
link_installer() {
  cat > "$1/install.sh" <<'EOF'
#!/bin/sh
here=$(cd "$(dirname "$0")" && pwd)
printf ran > "$here/ran-sh.txt"
ln -sfn "$here/settings.json" "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
EOF
}

# The marker installer for file: it writes the config dir's settings.json in place, as install.sh does now, so the
# file is a regular copy of the clone's own settings.json and no link names the clone.
file_installer() {
  cat > "$1/install.sh" <<'EOF'
#!/bin/sh
here=$(cd "$(dirname "$0")" && pwd)
printf ran > "$here/ran-sh.txt"
cfg="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
mkdir -p "$cfg"
cat "$here/settings.json" > "$cfg/settings.json"
EOF
}

# The marker installer for peek: it records the lock file's first line and the token the helper passed it, while the
# helper holds the lock (the helper runs its installer under its own lock). The two values go to $HOME, outside the
# pinned checkout, so the helper's checkout move cannot touch them.
peek_installer() {
  cat > "$1/install.sh" <<'EOF'
#!/bin/sh
here=$(cd "$(dirname "$0")" && pwd)
printf ran > "$here/ran-sh.txt"
head -n 1 "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/.claude-settings-install.lock" > "$HOME/peek-lock.txt" 2>/dev/null
printf '%s\n' "${CLAUDE_SETTINGS_LOCK_TOKEN:-}" > "$HOME/peek-token.txt"
EOF
}

# Prints the folder the link $1 names, canonical, or its raw target when that folder is gone. Prints nothing when $1 is no link.
link_dir() {
  [ -L "$1" ] || return 0
  ld_t=$(readlink "$1")
  realpwd "${ld_t%/*}" || printf '%s' "$ld_t"
}

# pin_at_main CLONE: a pinned checkout at CLONE-live, detached at main's commit.
pin_at_main() {
  git -C "$1" worktree add -q --detach "$1-live" "$(git -C "$1" rev-parse main)"
}

# pin_behind_main CLONE: a locked pinned checkout at CLONE-live, as install.sh makes it, at main's
# commit c0; then main moves one commit on, so the pin is behind main. Sets c0.
pin_behind_main() {
  c0=$(git -C "$1" rev-parse main)
  git -C "$1" worktree add -q --detach --lock --reason "claude-settings live pin" "$1-live" "$c0"
  git -C "$1" commit -q --allow-empty -m next
}

# A uname that reports Linux, in dir $1. The helper takes its POSIX path only on Linux.
make_shim() {
  mkdir -p "$1"
  printf '#!/bin/sh\necho Linux\n' > "$1/uname"
  chmod +x "$1/uname"
}

# Run the helper with cwd $1 and HOME $h. Sets rc, outs (stdout), errs (stderr), out (both).
# SHIM, when set, goes first on PATH. MSYS makes install.sh's ln create real links here.
run_live() {
  ( cd "$1" && env HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" MSYS=winsymlinks:nativestrict \
      PATH="${SHIM:+$SHIM:}$PATH" bash "$SCRIPT" ) > "$work/run.out" 2> "$work/run.err"
  rc=$?
  outs=$(cat "$work/run.out")
  errs=$(cat "$work/run.err")
  out=$(cat "$work/run.out" "$work/run.err")
}

# Probe for real symlinks once. install.sh links into CLAUDE_CONFIG_DIR, so case 8 needs them.
printf x > "$work/probe-src"
LINKS_OK=no
if MSYS=winsymlinks:nativestrict ln -s "$work/probe-src" "$work/probe-link" 2>/dev/null \
   && [ -L "$work/probe-link" ]; then LINKS_OK=yes; fi

# ---- Case 1: run from a linked worktree -> the pinned checkout's install runs ---------------
case1() {
  name="case1: run from a linked worktree runs the install from the pinned checkout, not the clone or the caller"
  d="$work/case1"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  run_live "$d/linked"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "script exited $rc: $out"
  elif [ ! -f "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "install did not run from the pinned checkout: $out"
  elif [ -e "$d/clone/ran-sh.txt" ] || [ -e "$d/linked/ran-sh.txt" ]; then
    bad "$name" "install ran from the clone or from the calling worktree"
  else
    ok "$name"
  fi
}

# ---- Case 2: run from the clone itself -> the pinned checkout's install runs, not the clone's --
case2() {
  name="case2: run from the clone runs the install from the pinned checkout, not the clone itself"
  d="$work/case2"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  run_live "$d/clone"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "script exited $rc: $out"
  elif [ ! -f "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "install did not run from the pinned checkout: $out"
  elif [ -e "$d/clone/ran-sh.txt" ]; then
    bad "$name" "install ran from the clone"
  else
    ok "$name"
  fi
}

# ---- Case 3: no worktree holds main, but the branch exists -> pinned moves, install runs --
# The helper reads main's commit from the branch, so it does not need a worktree on main. The
# pinned checkout moves to the new main, and the install runs from it.
case3() {
  name="case3: no worktree holds main, the pinned checkout still moves to main's commit and the install runs"
  d="$work/case3"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  git -C "$d/clone" worktree add -q -b feature "$d/linked"
  printf 'feature\n' > "$d/linked/feature.txt"
  git -C "$d/linked" add feature.txt
  git -C "$d/linked" commit -q -m feature
  c1=$(git -C "$d/linked" rev-parse HEAD)
  git -C "$d/clone" switch -q -c trunk
  git -C "$d/clone" branch -q -f main "$c1"
  run_live "$d/linked"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "script exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" != "$c1" ]; then
    bad "$name" "pinned checkout is not at main's commit $c1: $out"
  elif [ ! -f "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "install did not run from the pinned checkout: $out"
  else
    ok "$name"
  fi
}

# ---- Case 4: no branch named main -> one stderr line naming the pinned path, exit non-zero ---
# The pinned checkout cannot move, so the helper fails loudly. The line must say the install did
# not run and name the pinned path. It must not name `git switch main`: that remedy is retired.
case4() {
  name="case4: no branch named main prints one stderr line naming the pinned path, exits non-zero, runs no install"
  d="$work/case4"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  git -C "$d/clone" switch -q -c trunk
  git -C "$d/clone" branch -q -D main
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  run_live "$d/linked"
  lines=$(printf '%s\n' "$errs" | grep -c .)

  if [ "$rc" -eq 0 ]; then
    bad "$name" "script exited 0, expected non-zero so the merge tool reports FAILED: $out"
  elif [ -n "$outs" ]; then
    bad "$name" "text went to stdout, expected stderr only: $outs"
  elif [ "$lines" -ne 1 ]; then
    bad "$name" "expected one stderr line, got $lines: $errs"
  else
    case "$errs" in
      *"git switch main"*) bad "$name" "stderr still names the retired remedy git switch main: $errs"; return ;;
      *"not run"*"clone-live"*) ;;
      *) bad "$name" "stderr line does not say the install did not run and name the pinned path: $errs"; return ;;
    esac
    if [ -e "$d/clone/ran-sh.txt" ] || [ -e "$d/linked/ran-sh.txt" ]; then
      bad "$name" "an install ran although no branch named main exists"
    else
      ok "$name"
    fi
  fi
}

# ---- Case 5: the pinned checkout's install exits non-zero -> script exits with that code ----
case5() {
  name="case5: a failing install from the pinned checkout makes the script exit with the same code"
  d="$work/case5"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  STUB_EXIT=7
  export STUB_EXIT
  run_live "$d/linked"
  unset STUB_EXIT

  if [ "$rc" -ne 7 ]; then
    bad "$name" "expected exit 7, got $rc: $out"
  elif [ ! -f "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "install did not run from the pinned checkout, so the code proves nothing: $out"
  elif [ -e "$d/clone/ran-sh.txt" ] || [ -e "$d/linked/ran-sh.txt" ]; then
    bad "$name" "install ran from the clone or from the calling worktree"
  else
    ok "$name"
  fi
}

# ---- Case 6: a clone path with a space -> the pinned checkout is found and its install runs --
case6() {
  name="case6: a clone path with a space: the pinned checkout is found and its install runs"
  d="$work/case6"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/main tree" stub
  pin_at_main "$d/main tree"
  git -C "$d/main tree" worktree add -q -b caller "$d/linked"
  run_live "$d/linked"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "script exited $rc: $out"
  elif [ ! -f "$d/main tree-live/ran-sh.txt" ]; then
    bad "$name" "install did not run from the pinned checkout: $out"
  elif [ -e "$d/main tree/ran-sh.txt" ] || [ -e "$d/linked/ran-sh.txt" ]; then
    bad "$name" "install ran from the clone or from the calling worktree"
  else
    ok "$name"
  fi
}

# ---- Case 7: a merge moves main -> the pinned checkout moves to main's commit, detached ----
case7() {
  name="case7: after a merge moves main, the pinned checkout moves to main's commit, detached"
  d="$work/case7"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  c0=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" worktree add -q --detach "$d/clone-live" "$c0"
  git -C "$d/clone" switch -q -c lane
  printf 'lane\n' > "$d/clone/lane.txt"
  git -C "$d/clone" add lane.txt
  git -C "$d/clone" commit -q -m lane
  git -C "$d/clone" switch -q main
  git -C "$d/clone" merge -q --no-ff -m merge lane
  c1=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  run_live "$d/linked"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "script exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" != "$c1" ]; then
    bad "$name" "pinned checkout is not at main's commit $c1: $out"
  elif git -C "$d/clone-live" symbolic-ref -q HEAD >/dev/null 2>&1; then
    bad "$name" "pinned checkout is on a branch, expected a detached HEAD"
  elif [ ! -f "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "install did not run from the pinned checkout: $out"
  elif [ -e "$d/clone/ran-sh.txt" ] || [ -e "$d/linked/ran-sh.txt" ]; then
    bad "$name" "install ran from the clone or from the calling worktree"
  else
    ok "$name"
  fi
}

# ---- Case 8: a branch switch in the clone does not change the config's settings.json --------
case8() {
  name="case8: a branch switch in the clone does not change the config's settings.json, which is a regular file equal to the pin's"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the link check cannot run"; return; fi
  d="$work/case8"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" payload
  # The origin stays GitHub's URL, which install.sh checks, but every fetch goes to a path with no repository.
  # This case pins the fail-open on a fetch failure only: the fetch fails here at once, with no network, and the
  # helper installs local main with its WARN line. A reachable origin is not this case: a local-only commit is
  # refused (case43), and an origin whose main is unrelated to local main is refused (case45).
  git -C "$d/clone" config "url.$d/no-origin.git.insteadOf" https://github.com/swlshiv/claude-settings.git
  c0=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" worktree add -q --detach "$d/clone-live" "$c0"
  git -C "$d/clone" worktree add -q -b feature "$d/linked"
  git -C "$d/clone" switch -q -c lane
  printf 'lane\n' > "$d/clone/settings.json"
  git -C "$d/clone" commit -q -am lane
  printf 'main\n' > "$d/linked/settings.json"
  git -C "$d/linked" commit -q -am main
  c1=$(git -C "$d/linked" rev-parse HEAD)
  git -C "$d/clone" branch -f main "$c1"
  # The real install.sh takes the install lock too. A helper that holds the lock while it runs
  # install.sh makes install.sh wait on it and fail, so the short wait turns that into a visible red.
  export CLAUDE_SETTINGS_LOCK_WAIT=5
  run_live "$d/linked"
  unset CLAUDE_SETTINGS_LOCK_WAIT
  cfg="$h/.claude-cfg"

  if printf '%s' "$out" | grep -q 'holds the lock'; then
    bad "$name" "install.sh found the install lock held: the helper holds the lock across its install.sh call, so the install waits on itself: $out"
  elif grep -q 'exit=[1-9]' "$cfg/claude-settings-install.log" 2>/dev/null; then
    bad "$name" "an install log end line exited non-zero: $(cat "$cfg/claude-settings-install.log")"
  elif [ "$rc" -ne 0 ]; then
    bad "$name" "script exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" != "$c1" ]; then
    bad "$name" "pinned checkout is not at main's commit $c1: $out"
  elif git -C "$d/clone-live" symbolic-ref -q HEAD >/dev/null 2>&1; then
    bad "$name" "pinned checkout is on a branch, expected a detached HEAD"
  elif [ "$(git -C "$d/clone" symbolic-ref -q HEAD)" != refs/heads/lane ]; then
    bad "$name" "the helper changed the clone's branch"
  elif [ -L "$cfg/settings.json" ] || [ ! -f "$cfg/settings.json" ]; then
    bad "$name" "settings.json in CLAUDE_CONFIG_DIR is not a regular file, so the install did not write it in place: $out"
  elif ! cmp -s "$cfg/settings.json" "$d/clone-live/settings.json"; then
    bad "$name" "the config's settings.json is not a copy of the pin's settings.json, so it may follow the clone's branch"
  else
    ok "$name"
  fi
}

# ---- Case 9: no pinned checkout -> the real install makes one at main's commit ------------
case9() {
  name="case9: with no pinned checkout, the install makes one at main's commit"
  d="$work/case9"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$h"
  live_clone "$d/clone" payload
  c0=$(git -C "$d/clone" rev-parse main)
  out=$(cd "$d/clone" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" MSYS=winsymlinks:nativestrict bash ./install.sh 2>&1)
  rc=$?
  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n 1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}" ;; esac

  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" != "$c0" ]; then
    bad "$name" "no pinned checkout at main's commit $c0 after the install"
  elif git -C "$d/clone-live" symbolic-ref -q HEAD >/dev/null 2>&1; then
    bad "$name" "pinned checkout is on a branch, expected a detached HEAD"
  elif [ "$(realpwd "$pointer")" != "$(realpwd "$d/clone-live")" ]; then
    bad "$name" "CLAUDE.md pointer [$pointer] does not name the pinned checkout"
  else
    ok "$name"
  fi
}

# ---- Case 10: the pinned path cannot be moved -> one stderr line, non-zero, no install -----
# A plain directory sits at the pinned path, so no move can make it a worktree at main. The
# helper must not delete it. The line must say the install did not run and name the pinned path.
case10() {
  name="case10: a pinned path that cannot be moved prints one stderr line, exits non-zero, runs no install"
  d="$work/case10"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  mkdir -p "$d/clone-live"
  printf 'keep\n' > "$d/clone-live/keep.txt"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  run_live "$d/linked"
  lines=$(printf '%s\n' "$errs" | grep -c .)

  if [ "$rc" -eq 0 ]; then
    bad "$name" "script exited 0, expected non-zero so the merge tool reports FAILED: $out"
  elif [ "$lines" -ne 1 ]; then
    bad "$name" "expected one stderr line, got $lines: $errs"
  else
    case "$errs" in
      *"not run"*"clone-live"*) ;;
      *) bad "$name" "stderr line does not say the install did not run and name the pinned path: $errs"; return ;;
    esac
    if [ -e "$d/clone/ran-sh.txt" ] || [ -e "$d/linked/ran-sh.txt" ] || [ -e "$d/clone-live/ran-sh.txt" ]; then
      bad "$name" "an install ran anyway"
    elif [ ! -f "$d/clone-live/keep.txt" ]; then
      bad "$name" "the file in the blocking directory was removed"
    else
      ok "$name"
    fi
  fi
}

# ---- Case 11: a Windows uname -> the after-merge step runs install.sh from the pinned checkout, never install.ps1 ----------
# install.sh is the one installer on every platform (decision install-sh-stays-off-windows, migration step 4b). The uname
# is faked, so this runs on any host. A powershell.exe call from the helper leaves ran-ps1.txt in $HOME.
case11() {
  name="case11: on Windows (faked MINGW uname) the after-merge step runs install.sh from the pinned checkout, never install.ps1"
  d="$work/case11"; h="$d/home"; mkdir -p "$h" "$d/shim"; SHIM="$d/shim"; make_mingw_shim "$SHIM"
  live_clone "$d/clone" stub
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  run_live "$d/linked"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "script exited $rc: $out"
  elif [ -e "$h/ran-ps1.txt" ]; then
    bad "$name" "install.ps1 ran: the helper dispatched to PowerShell"
  elif [ ! -f "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "install.sh did not run from the pinned checkout: $out"
  else
    ok "$name"
  fi
}

# ---- Case 12: link mode, the pinned checkout moves from A to B while the links are loaded -----
# A link in ~/.claude points into <clone>-live, and the move
# is the git switch in this helper, which writes the files one at a time. Link mode carries the
# placeholder in every guard file, so guard.py's INSTALL_ID check cannot see a mix here: the case
# samples the loads itself. The fixture's guard_core.py and guard_sib.py carry a marker that differs
# between A and B. A smudge filter holds the switch on hooks/guard_pause.txt, which sorts between
# them. While it holds, guard_core.py is B and guard_sib.py is still A. Each load must read all-A or
# all-B. The stub guard retries a failed load for a few seconds, as guard.py does, so a load that
# falls between git's unlink and write of a file is not a crash.
guard_fixture() {  # $1 clone, $2 marker: the stub guard and its two modules at one commit
  mkdir -p "$1/hooks"
  printf '%s\n' 'import guard_core' 'import guard_sib' 'print(guard_core.MARK, guard_sib.MARK)' > "$1/hooks/guard.py"
  printf 'MARK = "%s"\n' "$2" > "$1/hooks/guard_core.py"
  printf 'MARK = "%s"\n' "$2" > "$1/hooks/guard_sib.py"
  printf 'marker %s\n' "$2" > "$1/hooks/guard_pause.txt"
  printf 'hooks/guard_pause.txt filter=pause\n' > "$1/.gitattributes"
}

# One guard load through the links, retried up to 3 s as guard.py retries a failed load. Prints the
# pair the stub prints, or nothing when no attempt loaded. $1 is the config dir; $h is the home.
link_probe() {
  i=0; got=""
  while [ "$i" -lt 15 ]; do
    got=$(env CLAUDE_CONFIG_DIR="$1" HOME="$h" PYTHONPATH= python3 -B "$1/hooks/guard.py" 2>/dev/null) \
      && [ -n "$got" ] && break
    got=""; i=$((i + 1)); sleep 0.2
  done
  printf '%s' "$got"
}

case12() {
  name="case12: a pinned-checkout move from A to B, sampled through the links, never loads a mix or a crash"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the link check cannot run"; return; fi
  d="$work/case12"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  guard_fixture "$d/clone" A
  git -C "$d/clone" add -A
  git -C "$d/clone" commit -q -m A
  pin_at_main "$d/clone"
  git -C "$d/clone" switch -q -c trunk
  guard_fixture "$d/clone" B
  git -C "$d/clone" add -A
  git -C "$d/clone" commit -q -m B
  git -C "$d/clone" branch -q -f main trunk
  pause="$d/pause-smudge.sh"
  cat > "$pause" <<'EOF'
#!/bin/sh
# Smudge filter for hooks/guard_pause.txt. While $PAUSE_FLAG exists, it logs the call and sleeps
# $PAUSE_SECS before git writes the file. Otherwise it passes the content through.
if [ -e "$PAUSE_FLAG" ]; then printf '%s\n' "$1" >> "$PAUSE_LOG"; sleep "$PAUSE_SECS"; fi
cat
EOF
  git -C "$d/clone" config filter.pause.smudge "sh \"$pause\" %f"
  git -C "$d/clone" config checkout.workers 1
  cfg="$h/.claude-cfg"; mkdir -p "$cfg/hooks"
  for f in guard.py guard_core.py guard_sib.py; do
    MSYS=winsymlinks:nativestrict ln -s "$d/clone-live/hooks/$f" "$cfg/hooks/$f" \
      || { bad "$name" "could not link $f into $cfg/hooks"; return; }
  done

  PAUSE_FLAG="$d/pause.flag"; PAUSE_LOG="$d/pause.log"; : > "$PAUSE_FLAG"; : > "$PAUSE_LOG"
  ( cd "$d/clone" && env HOME="$h" CLAUDE_CONFIG_DIR="$cfg" PATH="$SHIM:$PATH" \
      PAUSE_FLAG="$PAUSE_FLAG" PAUSE_LOG="$PAUSE_LOG" PAUSE_SECS=2 bash "$SCRIPT" ) > "$d/helper.out" 2>&1 &
  hp=$!
  # Bounded sampler: it reads local files through the links while the move runs, and stops when the
  # move exits or after 400 loads.
  loads=0; mixed=0; crashes=0; seen=""; n=0
  while kill -0 "$hp" 2>/dev/null && [ "$n" -lt 400 ]; do
    n=$((n + 1))
    got=$(link_probe "$cfg")
    loads=$((loads + 1))
    case "$got" in
      "A A"|"B B") ;;
      "A B"|"B A") mixed=$((mixed + 1)); seen="$got" ;;
      *) crashes=$((crashes + 1)) ;;
    esac
  done
  wait "$hp"; hrc=$?
  paused=$(grep -c . "$PAUSE_LOG")
  final=$(link_probe "$cfg")
  pin_head=$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)
  want_head=$(git -C "$d/clone" rev-parse main 2>/dev/null)

  if [ "$hrc" -ne 0 ]; then bad "$name" "the helper exited $hrc: $(cat "$d/helper.out")"
  elif [ "$pin_head" != "$want_head" ]; then bad "$name" "the pinned checkout is at [$pin_head], want main at [$want_head]"
  elif [ "$mixed" -gt 0 ]; then bad "$name" "$mixed of $loads loads read a mix ($seen) while the pinned checkout moved from A to B"
  elif [ "$crashes" -gt 0 ]; then bad "$name" "$crashes of $loads loads crashed, with no marker pair after retries"
  elif [ "$paused" -lt 1 ]; then bad "$name" "precondition: the switch never held, so no load was sampled inside it"
  elif [ "$loads" -lt 3 ]; then bad "$name" "precondition: only $loads loads ran during the switch"
  elif [ "$final" != "B B" ]; then bad "$name" "after the move a load read [$final], want [B B]"
  else ok "$name"
  fi
}

# ---- Case 13: <clone>-live deleted but still registered -> the line carries git's message --
# The folder is gone, but git still lists the worktree, so `worktree add` refuses the path. Freeing
# the path is the wrong remedy: the stale registration must be pruned. The helper must not discard
# git's stderr, so the line carries git's own message or names the stale registration. The line may
# be more than one stderr line, because git's message comes first.
case13() {
  name="case13: <clone>-live deleted but still registered: the stderr line carries git's message or names the stale registration"
  d="$work/case13"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  rm -rf "$d/clone-live"
  if ! git -C "$d/clone" worktree list --porcelain | grep -q 'clone-live$'; then
    bad "$name" "fixture: git no longer lists the stale pinned checkout"; return
  fi
  run_live "$d/linked"

  if [ "$rc" -eq 0 ]; then
    bad "$name" "script exited 0, expected non-zero so the merge tool reports FAILED: $out"
  elif [ -n "$outs" ]; then
    bad "$name" "text went to stdout, expected stderr only: $outs"
  else
    case "$errs" in
      *"not run"*"clone-live"*) ;;
      *) bad "$name" "stderr line does not say the install did not run and name the pinned path: $errs"; return ;;
    esac
    case "$errs" in
      *registered*|*prune*) ;;
      *) bad "$name" "stderr carries neither git's message nor the stale registration: $errs"; return ;;
    esac
    if [ -e "$d/clone/ran-sh.txt" ] || [ -e "$d/linked/ran-sh.txt" ]; then
      bad "$name" "an install ran although the pinned checkout could not be made"
    else
      ok "$name"
    fi
  fi
}

# Prints the id of the first start line in the install log $1, or nothing. Each install-log line
# holds "id=<id> pid=<pid>", as install.sh writes them.
first_start_id() { grep -w start "$1" 2>/dev/null | sed -n 's/.* id=\([^ ]*\).*/\1/p' | head -n 1; }

# ---- Case 14: no symlink rights -> the pinned checkout stays usable; the run installs or refuses ----
# The pin is behind main. The first move renames the plain pin, then point_at needs a link. With no
# link rights the helper must not stop there: the pin path would be gone, no install would run, and the pointer
# in CLAUDE.md would dangle. Accepted: the pin moves in place and the install runs, or the run refuses
# before it moves anything. The shim ln fails on every call, so no real link is made.
case14() {
  name="case14: no symlink rights: the pinned checkout stays usable, and the run either installs or refuses before any move"
  d="$work/case14"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  printf '#!/bin/sh\nexit 1\n' > "$SHIM/ln"; chmod +x "$SHIM/ln"
  live_clone "$d/clone" stub
  pin_behind_main "$d/clone"
  c1=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  short0=$(git -C "$d/clone" rev-parse --short=12 "$c0")
  if [ "$c0" = "$c1" ] || [ -L "$d/clone-live" ] || [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c0" ]; then
    bad "$name" "precondition: clone-live is not a plain worktree at the old main"; return
  fi
  run_live "$d/linked"
  pin_head=$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)

  if [ ! -e "$d/clone-live" ]; then
    bad "$name" "clone-live is gone after the run (rc $rc), so the links and the CLAUDE.md pointer dangle: $out"
  elif [ -e "$d/clone-live.tmp" ]; then
    bad "$name" "clone-live.tmp was left behind"
  elif [ "$rc" -eq 0 ]; then
    if [ "$pin_head" != "$c1" ]; then
      bad "$name" "exit 0, but clone-live is at [$pin_head], want main [$c1]"
    elif [ ! -f "$d/clone-live/ran-sh.txt" ]; then
      bad "$name" "exit 0, but the install did not run from clone-live: $out"
    elif [ "$(realpwd "$(git -C "$d/clone-live" rev-parse --path-format=absolute --git-common-dir)")" \
         != "$(realpwd "$(git -C "$d/clone" rev-parse --path-format=absolute --git-common-dir)")" ]; then
      bad "$name" "exit 0, but clone-live is not a worktree of the clone"
    else
      ok "$name"
    fi
  elif [ "$pin_head" != "$c0" ]; then
    bad "$name" "the run refused (rc $rc) but already moved clone-live to [$pin_head]; a refusal must move nothing"
  elif [ -e "$d/clone-live-$short0" ] || [ -e "$d/clone/ran-sh.txt" ] || [ -e "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "the run refused but moved the pin aside or ran an install"
  else
    ok "$name"
  fi
}

# ---- Case 15: another run holds the install lock -> the helper waits, refuses, moves nothing ----
# The pin move holds the lock the installers hold. A lock file
# with a fresh mtime is a live run's, so this run waits CLAUDE_SETTINGS_LOCK_WAIT seconds, then exits
# non-zero with nothing written. The lock is not this run's, so the run must leave it as it is.
case15() {
  name="case15: another run holds the install lock: the helper refuses after the wait, moves no pin, runs no install, keeps the lock"
  d="$work/case15"; h="$d/home"; mkdir -p "$h/.claude-cfg"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_behind_main "$d/clone"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  lock="$h/.claude-cfg/.claude-settings-install.lock"
  printf '4242\n' > "$lock"
  export CLAUDE_SETTINGS_LOCK_WAIT=2
  run_live "$d/linked"
  unset CLAUDE_SETTINGS_LOCK_WAIT
  pin_head=$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)

  if [ "$rc" -eq 0 ]; then
    bad "$name" "exit 0 while another run held the install lock: $out"
  elif [ "$pin_head" != "$c0" ]; then
    bad "$name" "the helper moved clone-live to [$pin_head] while another run held the lock; want [$c0]"
  elif [ -e "$d/clone/ran-sh.txt" ] || [ -e "$d/linked/ran-sh.txt" ] || [ -e "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "an install ran while another run held the lock"
  elif [ "$(cat "$lock" 2>/dev/null)" != 4242 ]; then
    bad "$name" "the helper removed or replaced a lock it did not take"
  else
    case "$errs" in
      *lock*) ok "$name" ;;
      *) bad "$name" "the refusal does not name the lock: $errs" ;;
    esac
  fi
}

# ---- Case 16: each helper run logs one start line and one end line, with its id and pid -------
# The install log is the one install.sh writes. A start line and an end line share an id= and a
# pid=, and a second run gets a new id. The wording around them is not pinned.
case16() {
  name="case16: each helper run writes one start and one end line, each with its id and pid; a second run gets a new id"
  d="$work/case16"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  log="$h/.claude-cfg/claude-settings-install.log"
  run_live "$d/linked"; rc1=$rc; out1=$out
  run_live "$d/linked"; rc2=$rc; out2=$out
  if [ "$rc1" -ne 0 ] || [ "$rc2" -ne 0 ]; then
    bad "$name" "a run exited non-zero ($rc1, $rc2): $out1 | $out2"; return
  fi
  starts=$(cat "$log" 2>/dev/null | grep -cw start)
  ends=$(cat "$log" 2>/dev/null | grep -cw end)
  if [ "$starts" -ne 2 ] || [ "$ends" -ne 2 ]; then
    bad "$name" "want one start and one end per run (2 each), got starts=$starts ends=$ends in the install log"; return
  fi
  ids=$(sed -n 's/.* id=\([^ ]*\).*/\1/p' "$log" | sort -u)
  if [ "$(printf '%s\n' "$ids" | grep -c .)" -ne 2 ]; then
    bad "$name" "two runs must log two different ids, got: [$ids]"; return
  fi
  for id in $ids; do
    sp=$(grep -w start "$log" | grep "id=$id " | sed -n 's/.* pid=\([^ ]*\).*/\1/p')
    ep=$(grep -w end "$log" | grep "id=$id " | sed -n 's/.* pid=\([^ ]*\).*/\1/p')
    case "$sp" in ''|*[!0-9]*) bad "$name" "start line for id=$id has no numeric pid: [$sp]"; return ;; esac
    if [ "$sp" != "$ep" ]; then bad "$name" "end line for id=$id has pid [$ep], start has [$sp]"; return; fi
  done
  ok "$name"
}

# ---- Case 17: a move that fails -> an end line, the folder in the way kept, no lock left behind ----
# The folder sits where the new pinned tree goes, so the move fails before it moves the pin. The
# run must still close its log pair and must not leave the install lock behind, or every later
# install waits out the 10-minute stale age.
case17() {
  name="case17: a move that fails ends with an end line, keeps the folder in the way, and leaves no lock behind"
  d="$work/case17"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_behind_main "$d/clone"
  short1=$(git -C "$d/clone" rev-parse --short=12 main)
  mkdir -p "$d/clone-live-$short1"; printf 'keep\n' > "$d/clone-live-$short1/keep.txt"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  run_live "$d/linked"
  log="$h/.claude-cfg/claude-settings-install.log"
  lock="$h/.claude-cfg/.claude-settings-install.lock"
  pin_head=$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)
  sid=$(first_start_id "$log")

  if [ "$rc" -eq 0 ]; then
    bad "$name" "exit 0 with a folder in the way of the new pinned tree: $out"
  elif [ ! -f "$d/clone-live-$short1/keep.txt" ]; then
    bad "$name" "the folder in the way was removed"
  elif [ "$pin_head" != "$c0" ]; then
    bad "$name" "a failed move still moved clone-live to [$pin_head]; want [$c0]"
  elif [ -z "$sid" ]; then
    bad "$name" "no start line for the failed run: [$(cat "$log" 2>/dev/null)]"
  elif ! grep -w end "$log" 2>/dev/null | grep -q "id=$sid "; then
    bad "$name" "no end line for start id=$sid: the failed run left its log pair open"
  elif [ -e "$lock" ]; then
    bad "$name" "the failed run left the install lock behind; every later install waits out the 10-minute stale age"
  else
    ok "$name"
  fi
}

# ---- Case 18: two racing runs -> run B waits for run A's lock; the install log never interleaves ----
# Run A is held inside its move: the smudge filter pauses A's checkout of the new pinned tree for
# PAUSE_SECS. Run B starts during that pause. Under the install lock, B waits until A ends, so A ends
# first, and the install log reads start, end, start, end (as install.sh logs them, start after the
# lock is held). Without the lock, B moves the pin while A holds it. The case waits for A's pause,
# with a cap; a precondition fails the case when A never reaches it.
case18() {
  name="case18: two racing runs: run B waits for run A to end, the install-log pairs never interleave, the pin ends at main"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here; the race needs the links that the move makes"; return; fi
  d="$work/case18"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$cfg"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  guard_fixture "$d/clone" A
  git -C "$d/clone" add -A
  git -C "$d/clone" commit -q -m A
  pin_at_main "$d/clone"
  git -C "$d/clone" switch -q -c trunk
  guard_fixture "$d/clone" B
  git -C "$d/clone" add -A
  git -C "$d/clone" commit -q -m B
  git -C "$d/clone" branch -q -f main trunk
  pause="$d/pause-smudge.sh"
  cat > "$pause" <<'EOF'
#!/bin/sh
# Smudge filter for hooks/guard_pause.txt. While $PAUSE_FLAG exists, it logs the call and sleeps
# $PAUSE_SECS before git writes the file. Otherwise it passes the content through.
if [ -e "$PAUSE_FLAG" ]; then printf '%s\n' "$1" >> "$PAUSE_LOG"; sleep "$PAUSE_SECS"; fi
cat
EOF
  git -C "$d/clone" config filter.pause.smudge "sh \"$pause\" %f"
  git -C "$d/clone" config checkout.workers 1
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  PAUSE_FLAG="$d/pause.flag"; PAUSE_LOG="$d/pause.log"; ORDER="$d/order.txt"
  : > "$PAUSE_FLAG"; : > "$PAUSE_LOG"; : > "$ORDER"
  log="$cfg/claude-settings-install.log"

  # One helper run from the linked worktree. It appends "<letter> <exit code>" to ORDER when it ends.
  ( ( cd "$d/linked" && env HOME="$h" CLAUDE_CONFIG_DIR="$cfg" PATH="$SHIM:$PATH" \
        PAUSE_FLAG="$PAUSE_FLAG" PAUSE_LOG="$PAUSE_LOG" PAUSE_SECS=8 CLAUDE_SETTINGS_LOCK_WAIT=30 \
        bash "$SCRIPT" ) > "$d/A.out" 2>&1; printf 'A %s\n' "$?" >> "$ORDER" ) &
  ap=$!
  i=0
  while [ ! -s "$PAUSE_LOG" ] && [ "$i" -lt 600 ] && kill -0 "$ap" 2>/dev/null; do
    sleep 0.1; i=$((i + 1))
  done
  if [ ! -s "$PAUSE_LOG" ]; then
    rm -f "$PAUSE_FLAG"; wait "$ap"
    bad "$name" "precondition: run A never reached its move, so run B did not race it: $(cat "$d/A.out")"; return
  fi
  ( ( cd "$d/linked" && env HOME="$h" CLAUDE_CONFIG_DIR="$cfg" PATH="$SHIM:$PATH" \
        PAUSE_FLAG="$PAUSE_FLAG" PAUSE_LOG="$PAUSE_LOG" PAUSE_SECS=8 CLAUDE_SETTINGS_LOCK_WAIT=30 \
        bash "$SCRIPT" ) > "$d/B.out" 2>&1; printf 'B %s\n' "$?" >> "$ORDER" ) &
  bp=$!
  rm -f "$PAUSE_FLAG"
  wait "$ap" "$bp"

  first=$(head -n 1 "$ORDER" | cut -c1)
  arc=$(grep '^A ' "$ORDER" | cut -d' ' -f2)
  brc=$(grep '^B ' "$ORDER" | cut -d' ' -f2)
  seq=$(grep -ow -e start -e end "$log" 2>/dev/null | paste -sd' ' -)
  ids_seq=$(sed -n 's/.* id=\([^ ]*\).*/\1/p' "$log" 2>/dev/null | paste -sd' ' -)
  pin_head=$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)
  want=$(git -C "$d/clone" rev-parse main)

  if [ "$first" != A ]; then
    bad "$name" "B ended before A: the move takes no install lock, so run B moved the pinned checkout while run A held it (order: $(paste -sd' ' "$ORDER"))"
  elif [ "$arc" != 0 ] || [ "$brc" != 0 ]; then
    bad "$name" "a racing run exited non-zero (A=$arc, B=$brc): $(cat "$d/A.out") | $(cat "$d/B.out")"
  elif [ "$seq" != "start end start end" ]; then
    bad "$name" "install-log events interleave: [$seq]"
  else
    set -- $ids_seq
    if [ "$#" -ne 4 ] || [ "$1" != "$2" ] || [ "$3" != "$4" ] || [ "$1" = "$3" ]; then
      bad "$name" "install-log start and end lines do not pair by id: [$ids_seq]"
    elif [ "$pin_head" != "$want" ]; then
      bad "$name" "the pinned checkout is at [$pin_head] after the race, want main [$want]"
    elif [ -e "$d/clone-live.tmp" ]; then
      bad "$name" "clone-live.tmp was left behind by the race"
    else
      ok "$name"
    fi
  fi
}

# Prints the exit codes of the end lines for id $2 in install log $1, one per line, sorted and unique.
end_exits() { grep -w end "$1" 2>/dev/null | grep "id=$2 " | sed -n 's/.* exit=\([^ ]*\).*/\1/p' | sort -u; }

# ---- Case 19: run B waits on the lock, main moves X -> Y meanwhile; B must not move the pin back to X ----
# The helper reads main's commit before it takes the lock, so
# a run that waits on the lock can act on a commit that is no longer main when it gets the lock. The
# lock is a fake holder (case15's pattern), which keeps the race deterministic. The case plays run A's
# part: main moves to Y, the pin moves to Y, and the lock is let go. B is the real run, and it started
# when main was X. The pin must end at Y, never back at X.
case19() {
  name="case19: a run that waited on the lock works from main's commit after the wait, so it never moves the pin back to the older commit"
  d="$work/case19"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$cfg"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  X=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  lock="$cfg/.claude-settings-install.lock"
  printf '4242\n' > "$lock"
  # B's first sleep is its wait on the held lock. This stand-in marks it, then runs the real sleep.
  printf '#!/bin/sh\n: > "%s"\nexec "%s" "$@"\n' "$d/waiting" "$(command -v sleep)" > "$SHIM/sleep"
  chmod +x "$SHIM/sleep"
  ( cd "$d/linked" && env HOME="$h" CLAUDE_CONFIG_DIR="$cfg" MSYS=winsymlinks:nativestrict \
      PATH="$SHIM:$PATH" CLAUDE_SETTINGS_LOCK_WAIT=30 bash "$SCRIPT" ) > "$d/B.out" 2>&1 &
  bp=$!
  i=0
  while [ ! -e "$d/waiting" ] && [ "$i" -lt 600 ] && kill -0 "$bp" 2>/dev/null; do
    sleep 0.1; i=$((i + 1))
  done
  if [ ! -e "$d/waiting" ] || ! kill -0 "$bp" 2>/dev/null; then
    rm -f "$lock"; wait "$bp"
    bad "$name" "precondition: run B never waited on the held fake lock: $(cat "$d/B.out")"; return
  fi
  git -C "$d/clone" commit -q --allow-empty -m Y
  Y=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone-live" switch -q --detach "$Y"   # run A's move: the pin goes to Y
  pin_mid=$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)
  rm -f "$lock"                                    # run A lets go; B takes the lock
  wait "$bp"; brc=$?
  pin_head=$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)

  if [ "$X" = "$Y" ] || [ "$pin_mid" != "$Y" ]; then
    bad "$name" "precondition: the pin did not move to main's new commit [$Y] (pin at [$pin_mid])"
  elif [ "$pin_head" = "$X" ]; then
    bad "$name" "run B moved the pin back to the older commit [$X]; want main [$Y]. B read main before it waited on the lock: $(cat "$d/B.out")"
  elif [ "$pin_head" != "$Y" ]; then
    bad "$name" "the pin is at [$pin_head] after the lock wait, want main [$Y]: $(cat "$d/B.out")"
  elif [ "$brc" -ne 0 ]; then
    bad "$name" "run B exited $brc: $(cat "$d/B.out")"
  else
    ok "$name"
  fi
}

# ---- Case 20: the installer check fails (no install.sh) -> the end line carries the run's exit 1 ----
# release_lock logs the end line before the installer check, so a run that fails at that check logs
# exit=0 and then exits 1. The end line for the run's id must carry the real exit.
case20() {
  name="case20: a run that fails at the installer check logs an end line with its real non-zero exit"
  d="$work/case20"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  git -C "$d/clone" rm -q install.sh
  git -C "$d/clone" commit -q -m "no install.sh"
  pin_at_main "$d/clone"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  run_live "$d/linked"
  log="$h/.claude-cfg/claude-settings-install.log"
  sid=$(first_start_id "$log")
  ends=$(end_exits "$log" "$sid")

  if [ "$rc" -eq 0 ]; then
    bad "$name" "exit 0 although the pinned checkout has no install.sh: $out"
  elif [ -z "$sid" ]; then
    bad "$name" "no start line for the run: [$(cat "$log" 2>/dev/null)]"
  elif [ "$ends" != "$rc" ]; then
    bad "$name" "the end line for id=$sid says exit=[$ends], the run exited $rc: $(cat "$log")"
  else
    ok "$name"
  fi
}

# ---- Case 21: the installer runs and exits 7 -> the end line carries exit=7, the run's real exit ----
case21() {
  name="case21: an installer that exits 7 leaves an end line with exit=7, the run's real exit"
  d="$work/case21"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  STUB_EXIT=7
  export STUB_EXIT
  run_live "$d/linked"
  unset STUB_EXIT
  log="$h/.claude-cfg/claude-settings-install.log"
  sid=$(first_start_id "$log")
  ends=$(end_exits "$log" "$sid")

  if [ "$rc" -ne 7 ]; then
    bad "$name" "expected exit 7, got $rc: $out"
  elif [ ! -f "$d/clone-live/ran-sh.txt" ]; then
    bad "$name" "install did not run from the pinned checkout, so the end line proves nothing: $out"
  elif [ -z "$sid" ]; then
    bad "$name" "no start line for the run: [$(cat "$log" 2>/dev/null)]"
  elif [ "$ends" != 7 ]; then
    bad "$name" "the end line for id=$sid says exit=[$ends], want exit=7: $(cat "$log")"
  else
    ok "$name"
  fi
}

# ---- SessionStart hook (settings.json): the pull that keeps the live pin at main ---------------
# The hook command as settings.json carries it: the one SessionStart command that reads CLAUDE.md.
# Printed with no trailing newline, so no carriage return rides along on Windows.
HOOK_SETTINGS="${HOOK_SETTINGS_UNDER_TEST:-$REPO_ROOT/settings.json}"
hook_command() {
  python3 -c '
import json, sys
hits = [h["command"] for e in json.load(sys.stdin)["hooks"]["SessionStart"]
        for h in e["hooks"] if "CLAUDE.md" in h.get("command", "")]
if len(hits) != 1:
    sys.exit("want one SessionStart command that reads CLAUDE.md, found %d" % len(hits))
sys.stdout.buffer.write(hits[0].encode("utf-8"))
' < "$HOOK_SETTINGS"
}

# A bare origin, and a clone holding one commit. The pinned checkout <clone>-live is detached and
# locked, as install.sh makes it, at c0. Then origin's stable (the branch the pin follows) moves to c1, and origin's
# main moves one commit past it to m1, unless $3 is same (c0, c1 and m1 are all c0).
# $2 says where main is:
# trunk (the clone's checkout is on trunk, so main is free), main (the clone's own checkout is on
# main), or linked (a linked worktree <dir>/linked holds main). The clone holds the real merge/install_from_main.sh, a stub install.sh that appends the
# commit it ran from to $HOME/ran-install.txt, and a stub install.ps1. The config dir's CLAUDE.md
# points at the pin. $4 = payload puts the real install.sh in the clone instead of the stub (case 58).
hook_fixture() {
  d="$1"
  make_shim "$d/shim"
  mkdir -p "$d/home/.claude-cfg"
  git init -q --bare -b main "$d/origin.git"
  git init -q -b main "$d/clone"
  git -C "$d/clone" config core.autocrlf false
  git -C "$d/clone" config user.email t@example.com
  git -C "$d/clone" config user.name t
  mkdir -p "$d/clone/merge"
  cp "$REPO_ROOT/merge/install_from_main.sh" "$d/clone/merge/install_from_main.sh"
  if [ "${4:-stub}" = payload ]; then
    payload_files "$d/clone"   # the real install.sh and landed-dirs.txt (case 58)
  else
    cat > "$d/clone/install.sh" <<'EOF'
#!/bin/sh
printf '%s\n' "$(git -C "$(dirname "$0")" rev-parse HEAD)" >> "$HOME/ran-install.txt"
EOF
    printf 'stub\n' > "$d/clone/install.ps1"
  fi
  printf 'notes\n' > "$d/clone/notes.txt"
  git -C "$d/clone" add -A
  git -C "$d/clone" commit -q -m init
  git -C "$d/clone" remote add origin "$d/origin.git"
  git -C "$d/clone" push -q origin main
  git -C "$d/clone" push -q origin main:refs/heads/stable
  c0=$(git -C "$d/clone" rev-parse main)
  case "${2:-trunk}" in
    trunk) git -C "$d/clone" switch -q -c trunk ;;
    linked) git -C "$d/clone" switch -q -c trunk && git -C "$d/clone" worktree add -q "$d/linked" main ;;
  esac
  git -C "$d/clone" worktree add -q --detach --lock --reason "claude-settings live pin" "$d/clone-live" "$c0"
  printf '@%s/CLAUDE.md\n' "$d/clone-live" > "$d/home/.claude-cfg/CLAUDE.md"
  c1="$c0"; m1="$c0"
  if [ "${3:-ahead}" = ahead ]; then
    git clone -q "$d/origin.git" "$d/pusher"
    git -C "$d/pusher" config user.email t@example.com
    git -C "$d/pusher" config user.name t
    git -C "$d/pusher" commit -q --allow-empty -m next
    git -C "$d/pusher" push -q origin HEAD:refs/heads/stable
    c1=$(git -C "$d/pusher" rev-parse HEAD)
    git -C "$d/pusher" commit -q --allow-empty -m "main moves on"
    git -C "$d/pusher" push -q origin main
    m1=$(git -C "$d/pusher" rev-parse HEAD)
  fi
}

# Runs the hook command as the harness does: sh -c, in cwd $1, with HOME and CLAUDE_CONFIG_DIR in
# the fixture and its Linux uname first on PATH. $2 = remote sets CLAUDE_CODE_REMOTE. Sets cmd, hrc
# and hout. Returns 1 when settings.json has no such command.
# The install-log lines a hook run wrote, without the helper's own start and end lines.
hook_log_lines() { grep -v 'install_from_main.sh:' "$1" 2>/dev/null; }

# Waits for the detached work of each hook run so far. run_hook gives each hook fd 3 on a pipe, which the detached
# child inherits (it redirects only 0-2), so the pipe's reader ends, and writes hook-N.done, when that child exits.
HOOK_RUNS=0
HOOK_SETTLED=0

# Polls until the file $1 exists. The 120 s cap is a hang guard only.
wait_file() {
  n=0
  while [ ! -e "$1" ] && [ "$n" -lt 2400 ]; do sleep 0.05; n=$((n + 1)); done
  [ -e "$1" ]
}

settle() {
  while [ "$HOOK_SETTLED" -lt "$HOOK_RUNS" ]; do
    HOOK_SETTLED=$((HOOK_SETTLED + 1))
    wait_file "$work/hook-$HOOK_SETTLED.done" || bad "settle" "the detached work of hook run $HOOK_SETTLED never ended"
  done
}

# Runs the hook command as the harness does: sh -c, in cwd $1, with HOME and CLAUDE_CONFIG_DIR in
# the fixture and its Linux uname first on PATH. $2 = remote sets CLAUDE_CODE_REMOTE. Sets cmd, hrc,
# hout.
# Returns 1 when settings.json has no such command. $3 = nowait skips the settle wait, so a second
# run can start while the first is still detached. HOOK_SHELL names the shell that runs it (default sh).
run_hook() {
  cmd=$(hook_command) || cmd=""
  [ -n "$cmd" ] || return 1
  HOOK_RUNS=$((HOOK_RUNS + 1)); run="$work/hook-$HOOK_RUNS"; rm -f "$run.rc" "$run.done"
  { { (
    cd "$1" || exit 1
    unset CLAUDE_CODE_REMOTE
    if [ "${2:-}" = remote ]; then CLAUDE_CODE_REMOTE=1; export CLAUDE_CODE_REMOTE; fi
    HOME="$1/home"; CLAUDE_CONFIG_DIR="$1/home/.claude-cfg"; PATH="$1/shim:$PATH"
    export HOME CLAUDE_CONFIG_DIR PATH
    "${HOOK_SHELL:-sh}" -c "$cmd"
  ) > "$work/hook.out" 2> "$work/hook.err"
    echo "$?" > "$run.rc.tmp"; mv "$run.rc.tmp" "$run.rc"
  } 3>&1 | { cat > /dev/null; : > "$run.done"; }; } &
  wait_file "$run.rc" || { bad "run_hook" "the hook never returned"; return 1; }
  hrc=$(cat "$run.rc")
  hout=$(cat "$work/hook.out" "$work/hook.err")
  [ "${3:-}" = nowait ] || settle
  return 0
}

# The pull lock the SessionStart refresh holds: a directory in the config dir, made with mkdir and removed when the
# child exits. pull_lock prints its path for the fixture DIR $1.
pull_lock() { printf '%s' "$1/home/.claude-cfg/.claude-settings-pull.lock"; }

# Polls, up to 10 s, until the pull lock at $1 is gone. The child removes it at exit.
wait_pull_lock_gone() {
  i=0
  while [ -e "$1" ] && [ "$i" -lt 50 ]; do sleep 0.2; i=$((i + 1)); done
}

# Puts a git shim first on the PATH run_hook gives the hook ($1/shim). It logs every git call to $HOME/git-all.txt,
# then runs the real git, so the counts include the hook's own worktree list, its helper's calls and origin's fetches.
# It also logs each call's prompt settings to $HOME/git-env.txt: GIT_TERMINAL_PROMPT and GCM_INTERACTIVE as the child sees
# them ("unset" when absent), then the same arguments. git-all.txt keeps its format, since its cases count its lines.
log_all_git() {
  real=$(command -v git)
  cat > "$1/shim/git" <<EOF
#!/bin/sh
echo "\$*" >> "\$HOME/git-all.txt"
printf 'GIT_TERMINAL_PROMPT=%s GCM_INTERACTIVE=%s %s\n' "\${GIT_TERMINAL_PROMPT-unset}" "\${GCM_INTERACTIVE-unset}" "\$*" >> "\$HOME/git-env.txt"
exec "$real" "\$@"
EOF
  chmod +x "$1/shim/git"
}

# ---- Case 22: origin ahead -> local main and the pin move to origin/main, then the install runs from the pin ----
case22() {
  name="case22: SessionStart hook with origin ahead moves local main to origin/main and the pinned checkout to origin/stable, then the installer runs from the pin"
  d="$work/case22"; hook_fixture "$d"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone" rev-parse main)" = "$m1" ] \
    || why="$why; local main is $(git -C "$d/clone" rev-parse main), want origin/main $m1"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c1" ] \
    || why="$why; the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want $c1"
  [ "$(tail -n 1 "$d/home/ran-install.txt" 2>/dev/null)" = "$c1" ] \
    || why="$why; the installer did not run from the pin at $c1: [$(cat "$d/home/ran-install.txt" 2>/dev/null)]"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 23: main checked out in the clone with a tracked change -> tree, change and pin stay; one skip line ----
case23() {
  name="case23: SessionStart hook with main checked out in the clone and a tracked change that blocks the fast-forward leaves the tree and the change alone, moves the pin to origin/stable, and logs one line naming main"
  d="$work/case23"; hook_fixture "$d" main
  # A dirty tree is skipped only when the change blocks
  # the fast-forward, so origin's main now changes notes.txt, and the local edit below blocks it.
  printf 'origin edit\n' >> "$d/pusher/notes.txt"
  git -C "$d/pusher" add notes.txt
  git -C "$d/pusher" commit -q -m "origin edits notes"
  git -C "$d/pusher" push -q origin HEAD:refs/heads/main
  printf 'local edit\n' >> "$d/clone/notes.txt"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone" rev-parse HEAD)" = "$c0" ] \
    || why="$why; the clone's checkout moved to $(git -C "$d/clone" rev-parse HEAD)"
  [ "$(tail -n 1 "$d/clone/notes.txt")" = "local edit" ] \
    || why="$why; the tracked change is gone or changed"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c1" ] \
    || why="$why; the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want origin/stable $c1"
  # The helper's own start and end lines do not count: only the skip line is the hook's to write.
  skip=$(grep -v 'install_from_main.sh:' "$d/home/.claude-cfg/claude-settings-install.log" 2>/dev/null)
  n=$(printf '%s\n' "$skip" | grep -c .)
  if [ "$n" -ne 1 ]; then
    why="$why; want one skip line in the install log, got $n: [$skip]"
  elif ! printf '%s\n' "$skip" | grep -q main; then
    why="$why; the skip line does not name main: [$skip]"
  fi
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 24: CLAUDE_CODE_REMOTE set -> exit 0 with no fetch, no move, no install, no log ----
case24() {
  name="case24: SessionStart hook with CLAUDE_CODE_REMOTE set exits 0 with no fetch, no move, no install and no log"
  d="$work/case24"; hook_fixture "$d"
  run_hook "$d" remote || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone" rev-parse refs/remotes/origin/main)" = "$c0" ] || why="$why; origin/main was fetched"
  [ "$(git -C "$d/clone" rev-parse main)" = "$c0" ] || why="$why; main moved"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c0" ] || why="$why; the pinned checkout moved"
  [ ! -e "$d/home/ran-install.txt" ] || why="$why; the installer ran"
  [ ! -e "$d/home/.claude-cfg/claude-settings-install.log" ] || why="$why; the install log was written"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# A Windows uname, and stubs for the two tools the helper's MINGW branch may call: powershell.exe
# appends the commit of the folder it was given to $HOME/ran-ps1.txt, so a call to it leaves a line there,
# and cygpath -w echoes the path it is given.
make_mingw_shim() {
  printf '#!/bin/sh\necho MINGW64_NT-10.0-26200\n' > "$1/uname"
  cat > "$1/powershell.exe" <<'EOF'
#!/bin/sh
for a; do last="$a"; done
printf '%s\n' "$(git -C "$(dirname "$last")" rev-parse HEAD)" >> "$HOME/ran-ps1.txt"
EOF
  cat > "$1/cygpath" <<'EOF'
#!/bin/sh
for a; do last="$a"; done
printf '%s\n' "$last"
EOF
  chmod +x "$1/uname" "$1/powershell.exe" "$1/cygpath"
}

# ---- Case 25: main checked out in the clone, no tracked change, an untracked file -> the clone and the pin move to origin/main; the file stays ----
case25() {
  name="case25: SessionStart hook with main checked out in the clone, no tracked change and an untracked file, moves the clone to origin/main and the pin to origin/stable, and keeps the file"
  d="$work/case25"; hook_fixture "$d" main
  printf 'mine\n' > "$d/clone/scratch.txt"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone" rev-parse HEAD)" = "$m1" ] \
    || why="$why; the clone's checkout is at $(git -C "$d/clone" rev-parse HEAD), want origin/main $m1"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c1" ] \
    || why="$why; the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want origin/stable $c1"
  [ "$(cat "$d/clone/scratch.txt" 2>/dev/null)" = "mine" ] \
    || why="$why; the untracked file is gone or changed"
  [ "$(tail -n 1 "$d/home/ran-install.txt" 2>/dev/null)" = "$c1" ] \
    || why="$why; the installer did not run from the pin at $c1: [$(cat "$d/home/ran-install.txt" 2>/dev/null)]"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 26: Windows uname -> the hook moves the clone and the pin to origin/main, then install.sh runs from the pin ----
case26() {
  name="case26: SessionStart hook under a Windows uname moves the clone to origin/main and the pin to origin/stable, then runs install.sh from the pin, never install.ps1"
  d="$work/case26"; hook_fixture "$d" main
  make_mingw_shim "$d/shim"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone" rev-parse HEAD)" = "$m1" ] \
    || why="$why; the clone's checkout is at $(git -C "$d/clone" rev-parse HEAD), want origin/main $m1"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c1" ] \
    || why="$why; the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want origin/stable $c1"
  [ "$(tail -n 1 "$d/home/ran-install.txt" 2>/dev/null)" = "$c1" ] \
    || why="$why; install.sh did not run from the pin at $c1: [$(cat "$d/home/ran-install.txt" 2>/dev/null)]"
  [ ! -e "$d/home/ran-ps1.txt" ] || why="$why; install.ps1 ran"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 27: main checked out in a clean linked worktree -> that tree fast-forwards and the pin ends at origin/main ----
case27() {
  name="case27: SessionStart hook with main checked out in a clean linked worktree fast-forwards that worktree to origin/main and moves the pin to origin/stable"
  d="$work/case27"; hook_fixture "$d" linked
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/linked" rev-parse HEAD)" = "$m1" ] \
    || why="$why; the linked worktree is at $(git -C "$d/linked" rev-parse HEAD), want origin/main $m1"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c1" ] \
    || why="$why; the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want $c1"
  [ "$(tail -n 1 "$d/home/ran-install.txt" 2>/dev/null)" = "$c1" ] \
    || why="$why; the installer did not run from the pin at $c1: [$(cat "$d/home/ran-install.txt" 2>/dev/null)]"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 28: a dirty pinned checkout -> the pin is not moved, its change stays, one log line names it ----
case28() {
  name="case28: SessionStart hook with a dirty pinned checkout leaves the pin unmoved with its change, and logs one line that names it"
  d="$work/case28"; hook_fixture "$d" trunk
  printf 'pin edit\n' >> "$d/clone-live/notes.txt"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ ! -L "$d/clone-live" ] || why="$why; the pin path is now a link"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c0" ] \
    || why="$why; the pinned checkout moved to $(git -C "$d/clone-live" rev-parse HEAD), want $c0"
  if git -C "$d/clone-live" symbolic-ref -q HEAD >/dev/null 2>&1; then why="$why; the pin was switched to a branch"; fi
  [ "$(tail -n 1 "$d/clone-live/notes.txt")" = "pin edit" ] \
    || why="$why; the pin's change is gone or changed"
  skip=$(hook_log_lines "$d/home/.claude-cfg/claude-settings-install.log")
  n=$(printf '%s\n' "$skip" | grep -c .)
  if [ "$n" -ne 1 ]; then
    why="$why; want one log line for the dirty pin, got $n: [$skip]"
  elif ! printf '%s\n' "$skip" | grep -q clone-live; then
    why="$why; the log line does not name the pin: [$skip]"
  fi
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 29: origin unreachable -> the hook returns before its detached work ends; the detached work logs git's fetch reason ----
case29() {
  name="case29: SessionStart hook with an unreachable origin returns before its detached work ends, and the detached work logs one line with git's fetch reason"
  d="$work/case29"; hook_fixture "$d" trunk
  git -C "$d/clone" remote set-url origin "$d/no-such.git"
  # git's ls-remote waits for home/release; a wait that gives up leaves a file that fails the case.
  mkdir -p "$d/shim"
  printf '#!/bin/sh\ncase " $* " in *" ls-remote "*) : > "$HOME/gated"; n=0; while [ ! -e "$HOME/release" ] && [ "$n" -lt 600 ]; do sleep 0.05; n=$((n + 1)); done; [ -e "$HOME/release" ] || : > "$HOME/gate-expired" ;; esac\nexec "%s" "$@"\n' \
    "$(command -v git)" > "$d/shim/git"
  chmod +x "$d/shim/git"
  run_hook "$d" "" nowait || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ ! -e "$d/home/gate-expired" ] || why="$why; the hook waited for its detached work"
  : > "$d/home/release"
  settle
  [ -e "$d/home/gated" ] || why="$why; the hook never reached the gate, so the case proves nothing about its return"
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  skip=$(hook_log_lines "$d/home/.claude-cfg/claude-settings-install.log")
  n=$(printf '%s\n' "$skip" | grep -c .)
  if [ "$n" -ne 1 ]; then
    why="$why; want one log line for the fetch failure, got $n: [$skip]"
  elif ! printf '%s\n' "$skip" | grep -q "fatal:"; then
    why="$why; the log line has no git reason: [$skip]"
  fi
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 30: pin and local main already at origin/main -> the installer does not run ----
case30() {
  name="case30: SessionStart hook with the pin and local main already at origin/main does not run the installer"
  d="$work/case30"; hook_fixture "$d" trunk same
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone" rev-parse main)" = "$c0" ] || why="$why; local main moved"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c0" ] || why="$why; the pinned checkout moved"
  [ ! -e "$d/home/ran-install.txt" ] || why="$why; the installer ran: [$(cat "$d/home/ran-install.txt")]"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 31: local main diverged from origin, clean tree on main -> the tree stays; one log line with git's reason ----
# Per the ruling of 11 Nov, 14:19 CST: the installer fetches and uses origin's main.
case31() {
  name="case31: SessionStart hook with local main diverged from origin leaves the clean tree on main unchanged; the log gets git's reason, then the pin install's refusal"
  d="$work/case31"; hook_fixture "$d" main
  git -C "$d/clone" commit -q --allow-empty -m local
  cl=$(git -C "$d/clone" rev-parse HEAD)
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone" rev-parse HEAD)" = "$cl" ] \
    || why="$why; the clone's checkout moved to $(git -C "$d/clone" rev-parse HEAD), want $cl"
  skip=$(hook_log_lines "$d/home/.claude-cfg/claude-settings-install.log")
  n=$(printf '%s\n' "$skip" | grep -c .)
  if [ "$n" -ne 2 ]; then
    why="$why; want two log lines (the fast-forward's git reason, then the pin install's refusal), got $n: [$skip]"
  else
    first=$(printf '%s\n' "$skip" | sed -n 1p)
    second=$(printf '%s\n' "$skip" | sed -n 2p)
    printf '%s\n' "$first" | grep -q "fatal:" || why="$why; line 1 has no git reason: [$first]"
    printf '%s\n' "$second" | grep -q "the pin install failed" || why="$why; line 2 does not name the pin install's failure: [$second]"
    printf '%s\n' "$second" | grep -q "install not run" || why="$why; line 2 has no refusal from the helper: [$second]"
  fi
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# Waits, up to 30 s, until the checkout at $1 has HEAD $2: a detached child may still be moving it.
waitfor_head() {
  i=0
  while [ "$i" -lt 60 ]; do
    [ "$(git -C "$1" rev-parse HEAD 2>/dev/null)" = "$2" ] && return 0
    sleep 0.5; i=$((i + 1))
  done
  return 1
}

# ---- Case 32: two runs back to back; the second loses the ref-lock race -> no fetch failure logged ----
case32() {
  name="case32: two hook runs back to back, the second losing the ref-lock race, log no fetch failure, and the pin ends at origin/stable and main at origin/main, with one install"
  d="$work/case32"; hook_fixture "$d" trunk ahead
  # The first fetch to reach its ref update holds the ref lock until home/release (a reference-transaction hook).
  printf '#!/bin/sh\n[ "$1" = prepared ] || exit 0\ncat > /dev/null\n[ -f "$HOME/slow-refs" ] || exit 0\nrm -f "$HOME/slow-refs"\n: > "$HOME/holding"\nn=0; while [ ! -e "$HOME/release" ] && [ "$n" -lt 2400 ]; do sleep 0.05; n=$((n + 1)); done\nexit 0\n' \
    > "$d/clone/.git/hooks/reference-transaction"
  chmod +x "$d/clone/.git/hooks/reference-transaction"
  : > "$d/home/slow-refs"
  run_hook "$d" "" nowait || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  first_hrc=$hrc
  wait_file "$d/home/holding" || { bad "$name" "scope: the first run's fetch never took the ref lock"; : > "$d/home/release"; settle; return; }
  run_hook "$d" "" nowait || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  second_done=yes
  wait_file "$work/hook-$HOOK_RUNS.done" || second_done=no
  : > "$d/home/release"
  waitfor_head "$d/clone-live" "$c1"
  settle
  why=""
  [ "$first_hrc" -eq 0 ] && [ "$hrc" -eq 0 ] || why="$why; a hook exited non-zero: $first_hrc, $hrc"
  [ "$second_done" = yes ] || why="$why; the second run did not end while the first held the ref lock"
  [ "$(git -C "$d/clone" rev-parse main)" = "$m1" ] || why="$why; local main is $(git -C "$d/clone" rev-parse main), want origin/main $m1"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c1" ] || why="$why; the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want $c1"
  skip=$(hook_log_lines "$d/home/.claude-cfg/claude-settings-install.log")
  if printf '%s\n' "$skip" | grep -q "fetch of origin/main failed"; then
    why="$why; the log reports a fetch failure for a lost ref-lock race: [$skip]"
  fi
  installs=$(grep -c . "$d/home/ran-install.txt" 2>/dev/null)
  [ "${installs:-0}" -eq 1 ] || why="$why; want one install, got ${installs:-0}"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 33: a half-populated tree at main's commit is not reused; the pin ends on a complete tree ----
case33() {
  name="case33: a half-populated <clone>-live-<sha> at origin/stable's commit is repaired or replaced, not reused; the pin ends on a complete tree at origin/stable"
  d="$work/case33"; hook_fixture "$d" trunk ahead
  # The tree a kill leaves behind: at the pin's commit (origin/stable), with one tracked file missing.
  git -C "$d/clone" fetch -q origin main
  short=$(printf '%s' "$c1" | cut -c1-12)
  git -C "$d/clone" worktree add -q --detach --lock --reason "claude-settings live pin" "$d/clone-live-$short" "$c1"
  rm -f "$d/clone-live-$short/install.sh"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  waitfor_head "$d/clone-live" "$c1"
  settle
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c1" ] || why="$why; the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want $c1"
  incomplete=$(git -C "$d/clone-live" status --porcelain --untracked-files=no)
  [ -z "$incomplete" ] || why="$why; the pinned tree is incomplete: [$incomplete]"
  [ "$(tail -n 1 "$d/home/ran-install.txt" 2>/dev/null)" = "$c1" ] \
    || why="$why; the installer did not run from a complete pin at $c1: [$(cat "$d/home/ran-install.txt" 2>/dev/null)]"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# Network calls of the hook, read from a git shim's log. origin_calls NAME LOG counts the logged calls of git NAME
# whose remote is origin; origin_call_line NAME LOG prints the first of them. A call logs at the start of its line
# when the hook runs it without a `-c` option, so the name may start the line or follow a space. A `fetch -q .` of the
# clone's own refs (the local main move) names no origin, so it is not counted.
origin_calls() { grep -cE "(^| )$1( -[^ ]+)* origin( |\$)" "$2" 2>/dev/null; }
origin_call_line() { grep -E "(^| )$1( -[^ ]+)* origin( |\$)" "$2" 2>/dev/null | head -n 1; }

# wanted_refs GIT_DIR: the refs the narrowed SessionStart fetch names for the origin in GIT_DIR. main is always named;
# stable and roadmap are named only when origin holds them, since git fails a whole fetch on a refspec the remote lacks.
wanted_refs() {
  wr_out="refs/heads/main"
  for wr_r in stable roadmap; do
    git -C "$1" show-ref --verify -q "refs/heads/$wr_r" && wr_out="$wr_out refs/heads/$wr_r"
  done
  printf '%s\n' "$wr_out"
}

# narrow_fetch_problem LINE WANT: prints why the logged fetch LINE does not name exactly the full ref names WANT (as
# wanted_refs prints them), and nothing when it does. Each refspec must also write its branch to origin's remote-tracking
# ref, refs/remotes/origin/<branch>, so a destination under refs/heads/ is a problem too. A fetch that names no refspec
# fetches every branch of origin. Flags are not pinned.
narrow_fetch_problem() {
  python3 -c '
import sys
tokens = sys.argv[1].split()
rest = tokens[tokens.index("fetch") + 1:] if "fetch" in tokens else []
refspecs = [token for token in rest if not token.startswith("-")][1:]
want = sorted(sys.argv[2].split())
if not refspecs:
    sys.stdout.write("the fetch names no refspec, so it fetches every branch of origin: [%s]" % sys.argv[1])
    sys.exit(0)
pairs = sorted(tuple(token.lstrip("+").partition(":")[::2]) for token in refspecs)
got = [src for src, _ in pairs]
if got != want:
    sys.stdout.write("the fetch names [%s], want [%s]: [%s]" % (" ".join(got), " ".join(want), sys.argv[1]))
    sys.exit(0)
for src, dst in pairs:
    expect = "refs/remotes/origin/" + src[len("refs/heads/"):]
    if dst != expect:
        sys.stdout.write("the fetch writes %s to %s, want %s: [%s]" % (src, dst or "nothing", expect, sys.argv[1]))
        break
' "$1" "$2"
}

# ---- Case 34: nothing moves -> the install log is unchanged, no installer starts, one ls-remote and one narrowed fetch ----
case34() {
  name="case34: when nothing moves the hook writes nothing to the install log, starts no installer, makes one ls-remote and one fetch of origin that names each of main, stable and roadmap that origin holds, and removes the pull lock at exit"
  d="$work/case34"; hook_fixture "$d" main same
  # origin also holds roadmap, which the roster reads, so the one fetch must keep naming it.
  git -C "$d/origin.git" update-ref refs/heads/roadmap "$c0"
  # A git that logs its fetch and ls-remote calls and then runs the real git.
  real=$(command -v git)
  cat > "$d/shim/git" <<EOF
#!/bin/sh
case " \$* " in *" fetch "*|*" ls-remote "*) echo "\$*" >> "\$HOME/git-net.txt" ;; esac
exec "$real" "\$@"
EOF
  chmod +x "$d/shim/git"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  log="$d/home/.claude-cfg/claude-settings-install.log"
  [ ! -s "$log" ] || why="$why; the install log was written: [$(cat "$log")]"
  [ ! -e "$d/home/ran-install.txt" ] || why="$why; the installer ran"
  # One fetch and one ls-remote of origin: the counts also show the counting shim reached the hook at all.
  net="$d/home/git-net.txt"
  fetches=$(origin_calls fetch "$net")
  lsr=$(origin_calls ls-remote "$net")
  if [ "${fetches:-0}" -ne 1 ]; then why="$why; the hook ran ${fetches:-0} fetches of origin, want exactly 1"
  elif [ "${lsr:-0}" -ne 1 ]; then why="$why; the hook ran ${lsr:-0} ls-remote calls of origin, want exactly 1"
  else
    prob=$(narrow_fetch_problem "$(origin_call_line fetch "$net")" "$(wanted_refs "$d/origin.git")")
    [ -z "$prob" ] || why="$why; $prob"
  fi
  wait_pull_lock_gone "$(pull_lock "$d")"
  [ ! -e "$(pull_lock "$d")" ] || why="$why; the pull lock is still there after the run: the refresh did not remove it at exit"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 35: a stale tree in the way makes the pin move fail -> one log line with the helper's reason ----
case35() {
  name="case35: a failed pin move logs one line with the helper's own reason, not only end exit=1"
  d="$work/case35"; hook_fixture "$d" trunk ahead
  short=$(printf '%s' "$c1" | cut -c1-12)
  mkdir -p "$d/clone-live-$short"
  printf 'stale\n' > "$d/clone-live-$short/junk.txt"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c0" ] || why="$why; the pinned checkout moved"
  [ "$(cat "$d/clone-live-$short/junk.txt" 2>/dev/null)" = "stale" ] || why="$why; the stale tree changed"
  skip=$(hook_log_lines "$d/home/.claude-cfg/claude-settings-install.log")
  n=$(printf '%s\n' "$skip" | grep -c .)
  if [ "$n" -ne 1 ]; then
    why="$why; want one log line for the failed move, got $n: [$skip]"
  elif ! printf '%s\n' "$skip" | grep -q "in the way"; then
    why="$why; the log line has no helper reason: [$skip]"
  fi
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# A clone whose settings.json and other.txt are tracked, with a pin behind main (pin_behind_main).
# settings.json holds two keys; reorder_settings rewrites a tree's copy with the keys swapped.
settings_fixture() {
  h="$1/home"; mkdir -p "$h"
  live_clone "$1/clone" stub
  printf '{"a": 1, "b": [1, 2]}\n' > "$1/clone/settings.json"
  printf 'x\n' > "$1/clone/other.txt"
  git -C "$1/clone" add -A; git -C "$1/clone" commit -q -m files
  pin_behind_main "$1/clone"
}
reorder_settings() { printf '{"b": [1, 2], "a": 1}\n' > "$1/settings.json"; }

# ---- Case 36: a pin whose settings.json only has its keys reordered moves to main, and the file equals main's ----
case36() {
  name="case36: a pin with only a reordered settings.json moves to main and its settings.json equals main's"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case36"; settings_fixture "$d"
  reorder_settings "$d/clone-live"
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 0 ] || why="$why; helper exited $rc: $out"
  [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" = "$(git -C "$d/clone" rev-parse main)" ] || why="$why; the pin did not move to main"
  cmp -s "$d/clone-live/settings.json" "$d/clone/settings.json" || why="$why; the pin's settings.json differs from main's"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 37: a pin whose settings.json the app saved with one changed value moves; the app's copy is kept ----
# The app rewrites the linked settings.json (a first-time prompt, /config), and that file is then the pin's only tracked
# change. The move restores it, keeps the saved bytes as settings.json.bak in the pin, and names the changed key on stderr.
# The saved file also reorders its keys: order alone is no change, so key "b" is not named. Cases 59 to 63 hold the other
# key kinds, the target commit, and the refusals that stay.
case37() {
  name="case37: a pin whose only change is a settings.json with a changed value moves to main, restores the file, keeps the app's copy as settings.json.bak and names the changed key"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case37"; settings_fixture "$d"
  printf '{"b": [1, 2], "a": 2}\n' > "$d/clone-live/settings.json"
  cp "$d/clone-live/settings.json" "$d/app-saved.json"
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 0 ] || why="$why; helper exited $rc, want 0: $out"
  [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" = "$(git -C "$d/clone" rev-parse main)" ] || why="$why; the pin did not move to main"
  cmp -s "$d/clone-live/settings.json" "$d/clone/settings.json" || why="$why; the pin's settings.json is not main's"
  cmp -s "$d/clone-live/settings.json.bak" "$d/app-saved.json" || why="$why; settings.json.bak in the moved pin is not the app's saved file"
  [ -e "$d/clone-live/ran-sh.txt" ] || why="$why; the installer did not run from the moved pin"
  [ "$(printf '%s\n' "$errs" | grep -c 'WARN: settings.json key')" -eq 1 ] || why="$why; want one key line, got: $errs"
  printf '%s\n' "$errs" | grep 'key "a"' | grep -q 'is changed' || why="$why; no line says key a is changed"
  printf '%s\n' "$errs" | grep 'key "a"' | grep -q 'settings.json.bak' || why="$why; the key a line does not name settings.json.bak"
  printf '%s\n' "$errs" | grep -q 'key "b"' && why="$why; key b was named though only its order differs: $errs"
  [ -z "$(find "$h/.claude-cfg" -maxdepth 1 -name '*settings.json.bak*' 2>/dev/null)" ] || why="$why; a temp copy of the app's file is left in the config dir: $(ls -A "$h/.claude-cfg")"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 38: a reordered settings.json plus a change to another tracked file is refused ----
case38() {
  name="case38: a reordered settings.json plus another tracked change is refused and nothing is touched"
  d="$work/case38"; settings_fixture "$d"
  reorder_settings "$d/clone-live"
  printf 'edited\n' > "$d/clone-live/other.txt"
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 1 ] || why="$why; helper exited $rc, want 1"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c0" ] || why="$why; the pin moved"
  [ "$(cat "$d/clone-live/other.txt")" = "edited" ] || why="$why; the other change was lost"
  grep -q '^{"b"' "$d/clone-live/settings.json" || why="$why; settings.json was restored despite the refusal"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 39: an old live tree holding only a reordered settings.json is swept ----
case39() {
  name="case39: an old -live-<hex> tree with only a reordered settings.json is swept"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case39"; settings_fixture "$d"
  git -C "$d/clone" worktree add -q --detach "$d/clone-live-aaaaaaaaaaaa" "$c0"
  reorder_settings "$d/clone-live-aaaaaaaaaaaa"
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 0 ] || why="$why; helper exited $rc: $out"
  [ ! -e "$d/clone-live-aaaaaaaaaaaa" ] || why="$why; the old tree is still there"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 40: under TZ=America/Chicago every install_from_main.sh log line carries the zone offset ----
# The offset is the one that zone has now: date +%z under the same TZ, with a colon added. It is never a
# fixed value. The container runs UTC, where the offset is +00:00, so the precondition refuses that: a run
# that ignored TZ fails here instead of passing.
case40() {
  name="case40: under TZ=America/Chicago each install_from_main.sh log line starts with ISO 8601 time and the zone offset"
  d="$work/case40"; h="$d/home"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  pin_at_main "$d/clone"
  git -C "$d/clone" worktree add -q -b caller "$d/linked"
  log="$h/.claude-cfg/claude-settings-install.log"
  want=$(TZ=America/Chicago date +%z | sed 's/\(..\)$/:\1/')
  ( cd "$d/linked" && env TZ=America/Chicago HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" PATH="$SHIM:$PATH" bash "$SCRIPT" ) > "$work/case40.out" 2>&1; rc=$?
  why=""
  if [ -z "$want" ] || [ "$want" = "+00:00" ]; then
    why="TZ=America/Chicago gave the offset [$want]; the check would prove nothing"
  elif [ "$rc" -ne 0 ]; then
    why="script exited $rc: $(cat "$work/case40.out")"
  else
    why=$(stamp_problems "$log" 'install_from_main.sh:' "$want")
  fi
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "$why"; fi
}

# ---- Case 41: the SessionStart hook's fetch-failed log line carries the zone offset (its w helper) ----
# When origin cannot be fetched, the hook writes one install log line through its w helper. That line is an
# install log line like the others, so it carries the zone offset too. The hook runs under bash in
# TZ=America/Chicago, and origin is a path that does not exist, so the fetch fails. The offset is the zone's
# own (date +%z under the same TZ, a colon added), never a fixed value; the precondition refuses +00:00.
case41() {
  name="case41: the SessionStart hook's fetch-failed log line starts with ISO 8601 time and the zone offset under TZ=America/Chicago"
  d="$work/case41"; mkdir -p "$d"
  hook_fixture "$d" trunk same
  git -C "$d/clone" remote set-url origin "$d/no-such-origin.git"
  want=$(TZ=America/Chicago date +%z | sed 's/\(..\)$/:\1/')
  log="$d/home/.claude-cfg/claude-settings-install.log"
  TZ=America/Chicago; export TZ
  HOOK_SHELL=bash; export HOOK_SHELL
  run_hook "$d"; ran=$?
  unset TZ HOOK_SHELL
  why=""
  if [ "$ran" -ne 0 ]; then
    why="settings.json has no SessionStart command that reads CLAUDE.md"
  elif [ "$hrc" -ne 0 ]; then
    why="hook exited $hrc: $hout"
  elif [ -z "$want" ] || [ "$want" = "+00:00" ]; then
    why="TZ=America/Chicago gave the offset [$want]; the check would prove nothing"
  else
    why=$(stamp_problems "$log" 'session-start hook:' "$want")
  fi
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "$why"; fi
}

# ---- Case 42: a stale local main (origin/main one commit ahead, local main an ancestor) -> the helper fast-forwards local
# main and installs origin's main. A fetch never moves local main, so the helper must fetch first. hook_fixture: origin ahead.
case42() {
  name="case42: a stale local main behind origin/main: the helper fast-forwards local main to origin/main and installs origin's stable in the pin"
  d="$work/case42"; hook_fixture "$d" trunk ahead
  h="$d/home"; SHIM="$d/shim"
  run_live "$d/clone"
  if [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif [ "$(git -C "$d/clone" rev-parse main)" != "$m1" ]; then
    bad "$name" "local main is $(git -C "$d/clone" rev-parse main), want origin's main $m1"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c1" ]; then
    bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want $c1"
  elif [ "$(tail -n 1 "$h/ran-install.txt" 2>/dev/null)" != "$c1" ]; then
    bad "$name" "the installer did not run from the pin at $c1: [$(tail -n 1 "$h/ran-install.txt" 2>/dev/null)]"
  else ok "$name"; fi
}

# ---- Case 43: a local main holding a commit origin lacks is refused: the helper exits non-zero, runs no install, and moves
# neither local main nor the pin. The clone's checkout is main (hook_fixture main), so the local commit lands on main itself.
# Refusal is the outcome asserted here.
case43() {
  name="case43: a local main holding a commit origin lacks is refused: the helper exits non-zero, runs no install, and moves neither main nor the pin"
  d="$work/case43"; hook_fixture "$d" main same
  h="$d/home"; SHIM="$d/shim"
  git -C "$d/clone" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local only"
  local_main=$(git -C "$d/clone" rev-parse main)
  run_live "$d/clone"
  if [ "$rc" -eq 0 ]; then bad "$name" "helper exited 0 and installed local main $local_main, which origin lacks"
  elif [ -e "$h/ran-install.txt" ]; then bad "$name" "an install ran from the unpushed local main"
  elif [ "$(git -C "$d/clone" rev-parse main)" != "$local_main" ]; then bad "$name" "local main moved from its local commit"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c0" ]; then
    bad "$name" "the pinned checkout moved to $(git -C "$d/clone-live" rev-parse HEAD), want $c0"
  else ok "$name"; fi
}

# ---- Case 44: the helper's output or install log names the commit it installed. Local main is moved to origin's main
# first, so the pin is behind and the helper moves and installs it.
case44() {
  name="case44: the helper's output or install log names the commit it installed"
  d="$work/case44"; hook_fixture "$d" trunk ahead
  h="$d/home"; SHIM="$d/shim"
  git -C "$d/clone" fetch -q origin main
  if ! git -C "$d/clone" cat-file -e "$m1" 2>/dev/null || ! git -C "$d/clone" update-ref refs/heads/main "$m1"; then
    bad "$name" "FIXTURE the clone cannot move local main to origin's main $m1"; return
  fi
  run_live "$d/clone"
  short=$(printf '%s' "$c1" | cut -c1-7)
  if [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want origin's stable $c1"
  elif ! { printf '%s\n' "$out"; cat "$h/.claude-cfg/claude-settings-install.log" 2>/dev/null; } | grep -q "$short"; then
    bad "$name" "neither the output nor the install log names the installed commit $short"
  else ok "$name"; fi
}

# ---- Case 45: origin's main shares no history with local main, and origin is reachable -> the helper refuses: exit 1,
# one 'install not run' line, no install, and neither local main nor the pin moves. The local-only commit puts local main
# ahead of the pin, so a helper that installs local main anyway would move the pin and install that commit.
case45() {
  name="case45: origin's main unrelated to local main (no merge-base, origin reachable): the helper refuses with exit 1 and one 'install not run' line, runs no install, moves neither main nor the pin"
  d="$work/case45"; hook_fixture "$d" main same
  h="$d/home"; SHIM="$d/shim"
  git clone -q "$d/origin.git" "$d/unrelated"
  git -C "$d/unrelated" config user.email t@example.com
  git -C "$d/unrelated" config user.name t
  git -C "$d/unrelated" checkout -q --orphan other
  git -C "$d/unrelated" commit -q --allow-empty -m "unrelated root"
  git -C "$d/unrelated" push -q -f origin other:main
  unrelated=$(git -C "$d/unrelated" rev-parse HEAD)
  if git -C "$d/origin.git" merge-base --is-ancestor "$c0" "$unrelated" 2>/dev/null; then
    bad "$name" "FIXTURE origin's main [$unrelated] descends from the clone's root [$c0], so the histories share a commit"; return
  fi
  git -C "$d/clone" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local only"
  local_main=$(git -C "$d/clone" rev-parse main)
  run_live "$d/clone"

  if [ "$rc" -eq 0 ]; then
    bad "$name" "helper exited 0 and installed local main $local_main, which shares no history with origin's main $unrelated"
  elif ! printf '%s\n' "$errs" | grep -q '^install not run: '; then
    bad "$name" "stderr has no 'install not run' line: $errs"
  elif [ -e "$h/ran-install.txt" ]; then
    bad "$name" "an install ran from local main $local_main"
  elif [ "$(git -C "$d/clone" rev-parse main)" != "$local_main" ]; then
    bad "$name" "local main moved from $local_main to $(git -C "$d/clone" rev-parse main)"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c0" ]; then
    bad "$name" "the pinned checkout moved to $(git -C "$d/clone-live" rev-parse HEAD), want $c0"
  else ok "$name"; fi
}

# ---- Case 46: the helper pins origin's stable commit, not local main, when stable is behind main ----
# The stable branch is what sessions install from (restart-plan R42 part 2). Origin's main moves one commit on, and
# the pinned checkout must stay at stable. The pin starts at stable, so an install that moved it to main is a change.
case46() {
  name="case46: the helper pins origin's stable commit, not local main, when stable is behind main"
  d="$work/case46"; h="$d/home"; SHIM="$d/shim"; mkdir -p "$h"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  git init -q --bare -b main "$d/origin.git"
  git -C "$d/clone" remote add origin "$d/origin.git"
  git -C "$d/clone" push -q origin main
  s0=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" push -q origin main:refs/heads/stable
  git -C "$d/clone" commit -q --allow-empty -m "main moves on"
  git -C "$d/clone" push -q origin main
  c1=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" worktree add -q --detach --lock --reason "claude-settings live pin" "$d/clone-live" "$s0"
  if [ "$(git -C "$d/origin.git" rev-parse refs/heads/stable)" != "$s0" ] || [ "$c1" = "$s0" ]; then
    bad "$name" "FIXTURE origin's stable is not $s0, or main $c1 did not move past it"
    return
  fi

  run_live "$d/clone"
  if [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$s0" ]; then
    bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want origin's stable $s0 (main is $c1)"
  else ok "$name"; fi
}

# ---- Case 47: the pin at origin's stable tip, main one commit past it -> one narrowed fetch of origin, no helper, no move ----
# The hook's compare is with stable, not main: main is ahead here, so a compare with main would start the helper.
case47() {
  name="case47: SessionStart hook with the pin at origin's stable tip and main one commit ahead runs one fetch of origin that names each of main, stable and roadmap that origin holds, no helper, no move"
  d="$work/case47"; hook_fixture "$d" trunk same
  # origin also holds roadmap, which the roster reads, so the one fetch must keep naming it.
  git -C "$d/origin.git" update-ref refs/heads/roadmap "$c0"
  git clone -q "$d/origin.git" "$d/pusher47"
  git -C "$d/pusher47" config user.email t@example.com
  git -C "$d/pusher47" config user.name t
  git -C "$d/pusher47" commit -q --allow-empty -m "main moves on"
  git -C "$d/pusher47" push -q origin HEAD:refs/heads/main
  m1=$(git -C "$d/pusher47" rev-parse HEAD)
  if [ "$(git -C "$d/clone" rev-parse refs/remotes/origin/stable)" != "$c0" ] \
     || [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c0" ] || [ "$m1" = "$c0" ]; then
    bad "$name" "FIXTURE the pin is not at origin's stable $c0, or main did not move past it"
    return
  fi
  if [ "$(git -C "$d/clone" rev-parse refs/remotes/origin/main)" != "$c0" ]; then
    bad "$name" "FIXTURE the clone already fetched main $m1 before the hook ran"
    return
  fi
  # A git that logs its fetch arguments and then runs the real git.
  real=$(command -v git)
  cat > "$d/shim/git" <<EOF
#!/bin/sh
case " \$* " in *" fetch "*) echo "\$*" >> "\$HOME/git-fetches.txt" ;; esac
exec "$real" "\$@"
EOF
  chmod +x "$d/shim/git"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  # The local main move is a fetch from the clone itself ("fetch -q . ..."), not from origin, so only origin's fetches count.
  fetches=$(origin_calls fetch "$d/home/git-fetches.txt")
  last=$(origin_call_line fetch "$d/home/git-fetches.txt")
  prob=$(narrow_fetch_problem "$last" "$(wanted_refs "$d/origin.git")")
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ -e "$d/home/ran-install.txt" ]; then bad "$name" "the helper ran an install from $(tail -n 1 "$d/home/ran-install.txt"), want no helper with the pin at stable $c0"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c0" ]; then bad "$name" "the pinned checkout moved to $(git -C "$d/clone-live" rev-parse HEAD), want stable $c0"
  elif [ -s "$d/home/.claude-cfg/claude-settings-install.log" ]; then bad "$name" "the install log was written: [$(cat "$d/home/.claude-cfg/claude-settings-install.log")]"
  elif [ "${fetches:-0}" -ne 1 ]; then bad "$name" "the hook ran ${fetches:-0} fetches of origin, want exactly 1"
  elif [ -n "$prob" ]; then bad "$name" "$prob"
  else ok "$name"; fi
}

# ---- Case 48: the pin at origin's main, stable behind it -> the helper moves the pin to stable and installs from it ----
case48() {
  name="case48: SessionStart hook with the pin at origin's main and stable behind it moves the pin to origin's stable and runs the installer from it"
  d="$work/case48"; hook_fixture "$d" trunk ahead
  git -C "$d/clone" fetch -q origin main
  m1=$(git -C "$d/clone" rev-parse refs/remotes/origin/main)
  git -C "$d/clone-live" checkout -q --detach "$m1"
  if [ "$(git -C "$d/clone" rev-parse refs/remotes/origin/stable)" != "$c0" ] \
     || [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$m1" ] || [ "$m1" = "$c1" ]; then
    bad "$name" "FIXTURE the pin is not at origin's main $m1, or origin/stable is not still $c0"
    return
  fi
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want origin's stable $c1 (main is $m1)"
  elif [ "$(tail -n 1 "$d/home/ran-install.txt" 2>/dev/null)" != "$c1" ]; then bad "$name" "the installer did not run last from the pin at $c1: [$(cat "$d/home/ran-install.txt" 2>/dev/null)]"
  else ok "$name"; fi
}

# ---- Case 49: CLAUDE_SETTINGS_REF=main -> the hook's compare is with main, so the pin at main is current and no helper runs ----
# The hook's p= honours
# CLAUDE_SETTINGS_REF=main, so a pin at local main is on the recovery ref and the helper does not run.
case49() {
  name="case49: SessionStart hook with CLAUDE_SETTINGS_REF=main and the pin at origin's main does not re-run the helper, and the pin stays at main"
  d="$work/case49"; hook_fixture "$d" trunk ahead
  git -C "$d/clone" fetch -q origin main
  m1=$(git -C "$d/clone" rev-parse refs/remotes/origin/main)
  git -C "$d/clone-live" checkout -q --detach "$m1"
  if [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$m1" ] || [ "$m1" = "$c1" ]; then
    bad "$name" "FIXTURE the pin is not at origin's main $m1"
    return
  fi
  CLAUDE_SETTINGS_REF=main
  export CLAUDE_SETTINGS_REF
  run_hook "$d"
  unset CLAUDE_SETTINGS_REF
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ -e "$d/home/ran-install.txt" ]; then bad "$name" "the hook re-ran the helper with CLAUDE_SETTINGS_REF=main, which installed from [$(cat "$d/home/ran-install.txt")]"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$m1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want local main $m1 with CLAUDE_SETTINGS_REF=main"
  else ok "$name"; fi
}

# ---- Case 50: no origin/stable -> the helper pins local main and prints one WARN line naming stable (never silent) ----
case50() {
  name="case50: the helper with no origin/stable pins local main and prints one WARN line naming stable"
  d="$work/case50"; h="$d/home"; SHIM="$d/shim"; mkdir -p "$h"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  git init -q --bare -b main "$d/origin.git"
  git -C "$d/clone" remote add origin "$d/origin.git"
  git -C "$d/clone" push -q origin main
  c0=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" worktree add -q --detach --lock --reason "claude-settings live pin" "$d/clone-live" "$c0"
  git -C "$d/clone" commit -q --allow-empty -m "main moves on"
  git -C "$d/clone" push -q origin main
  c1=$(git -C "$d/clone" rev-parse main)
  if git -C "$d/origin.git" rev-parse -q --verify refs/heads/stable >/dev/null; then
    bad "$name" "FIXTURE origin has a stable branch, so the no-stable fallback is not what runs"
    return
  fi
  run_live "$d/clone"
  if [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want local main $c1"
  elif [ "$(printf '%s\n' "$errs" | grep -c 'WARN.*stable')" -ne 1 ]; then bad "$name" "the fallback to local main is silent or repeated: want one WARN line naming stable on stderr: $errs"
  else ok "$name"; fi
}

# ---- Case 51: origin/stable pruned from the clone -> the helper pins local main and prints one WARN line naming stable ----
case51() {
  name="case51: the helper with origin/stable pruned pins local main and prints one WARN line naming stable"
  d="$work/case51"; h="$d/home"; SHIM="$d/shim"; mkdir -p "$h"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  git init -q --bare -b main "$d/origin.git"
  git -C "$d/clone" remote add origin "$d/origin.git"
  git -C "$d/clone" push -q origin main
  git -C "$d/clone" push -q origin main:refs/heads/stable
  c0=$(git -C "$d/clone" rev-parse main)
  git -C "$d/clone" worktree add -q --detach --lock --reason "claude-settings live pin" "$d/clone-live" "$c0"
  git -C "$d/clone" commit -q --allow-empty -m "main moves on"
  git -C "$d/clone" push -q origin main
  c1=$(git -C "$d/clone" rev-parse main)
  git -C "$d/origin.git" update-ref -d refs/heads/stable
  git -C "$d/clone" fetch -q --prune origin
  if git -C "$d/clone" rev-parse -q --verify refs/remotes/origin/stable >/dev/null; then
    bad "$name" "FIXTURE the prune left origin/stable in the clone"
    return
  fi
  run_live "$d/clone"
  if [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want local main $c1"
  elif [ "$(printf '%s\n' "$errs" | grep -c 'WARN.*stable')" -ne 1 ]; then bad "$name" "the fallback after the prune is silent or repeated: want one WARN line naming stable on stderr: $errs"
  else ok "$name"; fi
}

# held_main_fixture DIR FILE: a clone checked out on main with a local edit to notes.txt, a pin at origin's stable (c0), and
# origin's main one commit past it that changes FILE (c1). The pin's stable branch sits at c0, so the pin is current.
held_main_fixture() {
  live_clone "$1/clone" stub
  printf 'notes\n' > "$1/clone/notes.txt"
  git -C "$1/clone" add -A
  git -C "$1/clone" commit -q -m notes
  git init -q --bare -b main "$1/origin.git"
  git -C "$1/clone" remote add origin "$1/origin.git"
  git -C "$1/clone" push -q origin main
  git -C "$1/clone" push -q origin main:refs/heads/stable
  c0=$(git -C "$1/clone" rev-parse main)
  git -C "$1/clone" worktree add -q --detach --lock --reason "claude-settings live pin" "$1/clone-live" "$c0"
  git clone -q "$1/origin.git" "$1/pusher"
  git -C "$1/pusher" config user.email t@example.com
  git -C "$1/pusher" config user.name t
  printf 'origin %s\n' "$2" >> "$1/pusher/$2"
  git -C "$1/pusher" add -A
  git -C "$1/pusher" commit -q -m "origin moves main"
  git -C "$1/pusher" push -q origin HEAD:refs/heads/main
  c1=$(git -C "$1/pusher" rev-parse HEAD)
  printf 'local edit\n' >> "$1/clone/notes.txt"
}

# ---- Case 52: a held main whose tracked change does not block the fast-forward is fast-forwarded ----
case52() {
  name="case52: the helper fast-forwards a held main whose tracked change does not block the fast-forward"
  d="$work/case52"; h="$d/home"; SHIM="$d/shim"; mkdir -p "$h"; make_shim "$SHIM"
  held_main_fixture "$d" other.txt
  run_live "$d/clone"
  if [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif [ "$(git -C "$d/clone" rev-parse main)" != "$c1" ]; then bad "$name" "the held main is $(git -C "$d/clone" rev-parse main), want origin's main $c1: a fast-forward the change does not block was skipped"
  elif [ "$(tail -n 1 "$d/clone/notes.txt")" != "local edit" ]; then bad "$name" "the tracked change was lost or changed"
  elif printf '%s\n' "$errs" | grep -q 'WARN.*tracked'; then bad "$name" "a WARN about tracked changes for a fast-forward that is not blocked: $errs"
  else ok "$name"; fi
}

# ---- Case 53: a held main whose tracked change blocks the fast-forward is left alone, and one WARN line names main ----
case53() {
  name="case53: the helper leaves a held main alone when its tracked change blocks the fast-forward, and prints one WARN line naming main"
  d="$work/case53"; h="$d/home"; SHIM="$d/shim"; mkdir -p "$h"; make_shim "$SHIM"
  held_main_fixture "$d" notes.txt
  run_live "$d/clone"
  if [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif [ "$(git -C "$d/clone" rev-parse main)" != "$c0" ]; then bad "$name" "the held main moved to $(git -C "$d/clone" rev-parse main), want it left at $c0: a blocked fast-forward ran"
  elif [ "$(tail -n 1 "$d/clone/notes.txt")" != "local edit" ]; then bad "$name" "the tracked change was lost or changed"
  elif [ "$(printf '%s\n' "$errs" | grep -c 'WARN.*main')" -ne 1 ]; then bad "$name" "want one WARN line naming main for the blocked fast-forward: $errs"
  else ok "$name"; fi
}

# hook_log_warns LOG: the install-log lines that carry a WARN and name stable. Prints the count.
hook_log_warns() { grep -c 'WARN.*stable' "$1" 2>/dev/null; }

# ---- Case 54: SessionStart hook with no origin/stable keeps the pin at main and logs one WARN line naming stable ----
case54() {
  name="case54: SessionStart hook with no origin/stable keeps the pin at main and logs one WARN line naming stable"
  d="$work/case54"; hook_fixture "$d" trunk same
  git -C "$d/origin.git" update-ref -d refs/heads/stable
  git -C "$d/clone" update-ref -d refs/remotes/origin/stable
  if git -C "$d/clone" rev-parse -q --verify refs/remotes/origin/stable >/dev/null; then
    bad "$name" "FIXTURE the clone still holds origin/stable"
    return
  fi
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  warns=$(hook_log_warns "$d/home/.claude-cfg/claude-settings-install.log")
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c0" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want main $c0"
  elif [ "${warns:-0}" -ne 1 ]; then bad "$name" "the install log has ${warns:-0} WARN lines naming stable, want one"
  else ok "$name"; fi
}

# ---- Case 55: origin's stable deleted, the clone's copy stale -> the hook moves the pin to main and logs one WARN line naming stable ----
case55() {
  name="case55: SessionStart hook with origin's stable deleted moves the pin to origin's main and logs one WARN line naming stable"
  d="$work/case55"; hook_fixture "$d" trunk same
  git clone -q "$d/origin.git" "$d/pusher55"
  git -C "$d/pusher55" config user.email t@example.com
  git -C "$d/pusher55" config user.name t
  git -C "$d/pusher55" commit -q --allow-empty -m "main moves on"
  git -C "$d/pusher55" push -q origin HEAD:refs/heads/main
  m1=$(git -C "$d/pusher55" rev-parse HEAD)
  git -C "$d/origin.git" update-ref -d refs/heads/stable
  if [ "$(git -C "$d/clone" rev-parse refs/remotes/origin/stable)" != "$c0" ] || [ "$m1" = "$c0" ]; then
    bad "$name" "FIXTURE the clone's origin/stable is not the stale $c0, or main did not move past it"
    return
  fi
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  warns=$(hook_log_warns "$d/home/.claude-cfg/claude-settings-install.log")
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$m1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want origin's main $m1 after the stable branch went"
  elif [ "${warns:-0}" -ne 1 ]; then bad "$name" "the install log has ${warns:-0} WARN lines naming stable, want one"
  else ok "$name"; fi
}

# ---- Case 56: the hook fast-forwards a held main whose tracked change does not block the fast-forward ----
case56() {
  name="case56: SessionStart hook with main checked out in the clone and a tracked change that does not block the fast-forward fast-forwards main"
  d="$work/case56"; hook_fixture "$d" main
  printf 'local edit\n' >> "$d/clone/notes.txt"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "$(git -C "$d/clone" rev-parse HEAD)" != "$m1" ]; then bad "$name" "the clone's checkout is at $(git -C "$d/clone" rev-parse HEAD), want origin's main $m1: a fast-forward the change does not block was skipped"
  elif [ "$(tail -n 1 "$d/clone/notes.txt")" != "local edit" ]; then bad "$name" "the tracked change was lost or changed"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want stable $c1"
  else ok "$name"; fi
}

# ---- Case 57: CLAUDE_SETTINGS_REF=main moves a pin at origin's stable to origin's main ----
# Case 49 starts with the pin already at main. Here the pin sits at origin's stable, which main has moved past,
# so the helper must move it to main's commit and not leave it on stable.
case57() {
  name="case57: the helper with CLAUDE_SETTINGS_REF=main moves a pin at origin's stable to origin's main and installs from it"
  d="$work/case57"; h="$d/home"; SHIM="$d/shim"
  hook_fixture "$d" trunk ahead
  git -C "$d/clone" fetch -q origin
  git -C "$d/clone-live" checkout -q --detach "$c1"
  if [ "$(git -C "$d/clone" rev-parse refs/remotes/origin/stable)" != "$c1" ] \
     || [ "$(git -C "$d/clone" rev-parse refs/remotes/origin/main)" != "$m1" ] \
     || [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c1" ] || [ "$m1" = "$c1" ]; then
    bad "$name" "FIXTURE the pin is not at origin's stable $c1, or origin's main $m1 is not past it"
    return
  fi
  CLAUDE_SETTINGS_REF=main
  export CLAUDE_SETTINGS_REF
  run_live "$d/clone"
  unset CLAUDE_SETTINGS_REF
  if [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$m1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want origin's main $m1 under CLAUDE_SETTINGS_REF=main: the pin stayed on stable"
  elif [ "$(tail -n 1 "$h/ran-install.txt" 2>/dev/null)" != "$m1" ]; then bad "$name" "the installer did not run last from the pin at $m1: [$(cat "$h/ran-install.txt" 2>/dev/null)]"
  else ok "$name"; fi
}

# ---- Case 58: origin's stable deleted, the clone's copy stale -> the real install.sh exits 0, writes its links, one WARN ----
# The pin sits at the stale copy of stable (c0). Origin has no stable branch, so the helper pins local main (m1)
# and prints one WARN line. Its install.sh is the real one, so it must read the commit the helper pinned, not the stale copy.
case58() {
  name="case58: the helper with origin's stable deleted and the clone's copy stale runs the real install.sh, which exits 0, writes the config's settings.json in place and prints one WARN naming stable"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the link check cannot run"; return; fi
  d="$work/case58"; h="$d/home"; SHIM="$d/shim"
  hook_fixture "$d" trunk ahead payload
  git -C "$d/origin.git" update-ref -d refs/heads/stable
  if git -C "$d/origin.git" rev-parse -q --verify refs/heads/stable >/dev/null; then
    bad "$name" "FIXTURE origin still has a stable branch"
    return
  fi
  if [ "$(git -C "$d/clone" rev-parse refs/remotes/origin/stable)" != "$c0" ] \
     || [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$c0" ] \
     || [ "$(git -C "$d/origin.git" rev-parse refs/heads/main)" != "$m1" ] || [ "$m1" = "$c0" ]; then
    bad "$name" "FIXTURE the clone's origin/stable is not the stale $c0, the pin is not at it, or origin's main is not past it"
    return
  fi
  run_live "$d/clone"
  cfg="$h/.claude-cfg"
  warns=$(printf '%s\n' "$out" | grep -c 'WARN')
  if printf '%s' "$out" | grep -q 'is not detached at'; then
    bad "$name" "install.sh refused the pin: it read the stale origin/stable copy, not the commit the helper pinned: $out"
  elif [ "$rc" -ne 0 ]; then bad "$name" "helper exited $rc: $out"
  elif grep -q 'exit=[1-9]' "$cfg/claude-settings-install.log" 2>/dev/null; then bad "$name" "an install log end line exited non-zero: $(cat "$cfg/claude-settings-install.log")"
  elif [ -L "$cfg/settings.json" ] || [ ! -f "$cfg/settings.json" ]; then bad "$name" "settings.json in CLAUDE_CONFIG_DIR is not a regular file, so the install did not write it in place: $out"
  elif ! cmp -s "$cfg/settings.json" "$d/clone-live/settings.json"; then bad "$name" "the config's settings.json is not a copy of the pinned checkout's file"
  elif [ "$(git -C "$d/clone-live" rev-parse HEAD)" != "$m1" ]; then bad "$name" "the pinned checkout is at $(git -C "$d/clone-live" rev-parse HEAD), want local main $m1 once origin's stable is gone"
  elif [ "$warns" -ne 1 ]; then bad "$name" "want one WARN line in the run's output, got $warns: $out"
  elif ! printf '%s\n' "$out" | grep -q 'WARN.*stable'; then bad "$name" "the one WARN line does not name stable: $out"
  else ok "$name"; fi
}

# ---- Cases 59 to 63: a settings.json the app saved is the pin's only change (the rule case37 shows) ----
# 59 and 60 are the moves: every key kind, and the target commit. 61 to 63 are the refusals that stay (a second dirty file,
# bad JSON, JSON that is no object): the pin stays at its commit, the file keeps the app's bytes, no .bak is made, and no
# key line says the file was restored. Each refusal has the same one-file change as a move, so it is the control for it.

# no_key_lines: adds to why when $errs says a settings.json key was restored.
no_key_lines() { if printf '%s\n' "$errs" | grep -q 'WARN: settings.json key'; then why="$why; a key line was printed for a refused pin: $errs"; fi; }

# ---- Case 59: added, changed and removed keys each get one line ----
case59() {
  name="case59: an app-saved settings.json with a key added, one changed and one removed moves to main and names each key once"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case59"; settings_fixture "$d"
  printf '{"a": 2, "c": true}\n' > "$d/clone-live/settings.json"
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 0 ] || why="$why; helper exited $rc, want 0: $out"
  [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" = "$(git -C "$d/clone" rev-parse main)" ] || why="$why; the pin did not move to main"
  [ "$(printf '%s\n' "$errs" | grep -c 'WARN: settings.json key')" -eq 3 ] || why="$why; want three key lines, got: $errs"
  printf '%s\n' "$errs" | grep 'key "c"' | grep -q 'is added' || why="$why; no line says key c is added"
  printf '%s\n' "$errs" | grep 'key "a"' | grep -q 'is changed' || why="$why; no line says key a is changed"
  printf '%s\n' "$errs" | grep 'key "b"' | grep -q 'is missing' || why="$why; no line says key b is missing"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 60: the keys are read against the target commit, not against the pin's own commit ----
# Main's tip adds key z after the pin's commit. The app's file has no z, so against the target z is missing; against the
# pin's own commit it would be no difference. Each line names the target commit's short hash.
case60() {
  name="case60: the key lines compare the app's file with the commit the pin moves to, and name that commit"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case60"; settings_fixture "$d"
  printf '{"a": 1, "b": [1, 2], "z": 9}\n' > "$d/clone/settings.json"
  git -C "$d/clone" add settings.json; git -C "$d/clone" commit -q -m "main adds z"
  printf '{"a": 1, "b": [1, 2], "q": 1}\n' > "$d/clone-live/settings.json"
  want_short=$(git -C "$d/clone" rev-parse --short main)
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 0 ] || why="$why; helper exited $rc, want 0: $out"
  [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" = "$(git -C "$d/clone" rev-parse main)" ] || why="$why; the pin did not move to main"
  cmp -s "$d/clone-live/settings.json" "$d/clone/settings.json" || why="$why; the pin's settings.json is not main's"
  printf '%s\n' "$errs" | grep 'key "q"' | grep -q 'is added' || why="$why; no line says key q is added"
  printf '%s\n' "$errs" | grep 'key "z"' | grep -q 'is missing' || why="$why; no line says key z is missing against the target commit"
  [ "$(printf '%s\n' "$errs" | grep 'WARN: settings.json key' | grep -c "$want_short")" -eq 2 ] || why="$why; each key line should name the target commit $want_short"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 61: a second dirty file refuses, and the app's file is left as the app saved it ----
case61() {
  name="case61: an app-saved settings.json plus a change to another tracked file is refused, not moved, and settings.json is not restored"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case61"; settings_fixture "$d"
  printf '{"a": 1, "b": [1, 2], "c": true}\n' > "$d/clone-live/settings.json"
  cp "$d/clone-live/settings.json" "$d/app-saved.json"
  printf 'edited\n' > "$d/clone-live/other.txt"
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 1 ] || why="$why; helper exited $rc, want 1"
  printf '%s' "$errs" | grep -q "tracked changes" || why="$why; no tracked-changes line: $errs"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c0" ] || why="$why; the pin moved"
  [ "$(cat "$d/clone-live/other.txt")" = "edited" ] || why="$why; the other change was lost"
  cmp -s "$d/clone-live/settings.json" "$d/app-saved.json" || why="$why; settings.json no longer holds the app's bytes"
  [ ! -e "$d/clone-live/settings.json.bak" ] || why="$why; a settings.json.bak was made for a refused pin"
  no_key_lines
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# settings_refused DIR CONTENT: the pin's settings.json is CONTENT, which the helper must refuse to save. Sets why.
settings_refused() {
  d="$1"; settings_fixture "$d"
  printf '%s\n' "$2" > "$d/clone-live/settings.json"
  cp "$d/clone-live/settings.json" "$d/app-saved.json"
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 1 ] || why="$why; helper exited $rc, want 1"
  printf '%s' "$errs" | grep -q "tracked changes" || why="$why; no tracked-changes line: $errs"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c0" ] || why="$why; the pin moved"
  cmp -s "$d/clone-live/settings.json" "$d/app-saved.json" || why="$why; settings.json no longer holds the app's bytes"
  [ ! -e "$d/clone-live/settings.json.bak" ] || why="$why; a settings.json.bak was made for a refused pin"
  no_key_lines
}

# ---- Case 62: a settings.json that is not valid JSON refuses ----
case62() {
  name="case62: a settings.json that does not parse as JSON is refused as before, not moved, not restored, no .bak"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  settings_refused "$work/case62" '{"a": 1, "b": [1, 2],'
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 63: a settings.json that parses but is no JSON object refuses ----
# An empty list: no key of main's is in it, so a run that skipped the object check would save it and call every key removed.
case63() {
  name="case63: a settings.json that parses as JSON but is not an object is refused as before, not moved, not restored, no .bak"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  settings_refused "$work/case63" '[]'
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Cases 64 to 67: every copy the pin move saves is kept, and a copy that cannot be made is said ----
# The app saves settings.json again after each move, so a second save must not replace the first copy: the copies are
# settings.json.bak, .bak.2, .bak.3 in the pin, and a move that saves nothing carries them to the new tree.

# next_save CONTENT: main moves one commit on, the app saves CONTENT as the pin's settings.json (nothing when CONTENT is empty),
# and the helper runs. Sets rc, errs and out. Needs $d, the settings_fixture folder.
next_save() {
  git -C "$d/clone" commit -q --allow-empty -m next
  [ -z "$1" ] || printf '%s\n' "$1" > "$d/clone-live/settings.json"
  run_live "$d/clone"
}

# ---- Case 64: a second save keeps the first copy and writes .bak.2 ----
case64() {
  name="case64: a second app-saved settings.json is saved as settings.json.bak.2 and the first settings.json.bak is kept"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case64"; settings_fixture "$d"
  why=""
  next_save '{"a": 1, "b": [1, 2], "c": true}'
  [ "$rc" -eq 0 ] || why="$why; the first move exited $rc: $out"
  next_save '{"a": 1, "b": [1, 2], "d": 7}'
  [ "$rc" -eq 0 ] || why="$why; the second move exited $rc: $out"
  grep -q '"c": true' "$d/clone-live/settings.json.bak" 2>/dev/null || why="$why; settings.json.bak is not the first save"
  grep -q '"d": 7' "$d/clone-live/settings.json.bak.2" 2>/dev/null || why="$why; settings.json.bak.2 is not the second save"
  printf '%s\n' "$errs" | grep 'key "d"' | grep -q 'settings.json.bak.2' || why="$why; the second save's key line does not name settings.json.bak.2"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 65: a move that saves nothing keeps every copy and prints nothing ----
case65() {
  name="case65: a move with no app-saved settings.json keeps settings.json.bak and .bak.2 in the pin and prints nothing"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case65"; settings_fixture "$d"
  why=""
  next_save '{"a": 1, "b": [1, 2], "c": true}'
  next_save '{"a": 1, "b": [1, 2], "d": 7}'
  next_save ""
  [ "$rc" -eq 0 ] || why="$why; the move exited $rc: $out"
  [ "$(git -C "$d/clone-live" rev-parse HEAD 2>/dev/null)" = "$(git -C "$d/clone" rev-parse main)" ] || why="$why; the pin did not move to main"
  grep -q '"c": true' "$d/clone-live/settings.json.bak" 2>/dev/null || why="$why; settings.json.bak is gone from the moved pin"
  grep -q '"d": 7' "$d/clone-live/settings.json.bak.2" 2>/dev/null || why="$why; settings.json.bak.2 is gone from the moved pin"
  [ -z "$errs" ] || why="$why; a move that saved nothing printed: $errs"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 66: a third save of the same bytes is a new copy ----
case66() {
  name="case66: a third app-saved settings.json with the second save's bytes is saved as settings.json.bak.3"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  d="$work/case66"; settings_fixture "$d"
  why=""
  next_save '{"a": 1, "b": [1, 2], "c": true}'
  next_save '{"a": 1, "b": [1, 2], "d": 7}'
  next_save '{"a": 1, "b": [1, 2], "d": 7}'
  [ "$rc" -eq 0 ] || why="$why; the third move exited $rc: $out"
  [ -f "$d/clone-live/settings.json.bak.3" ] || why="$why; no settings.json.bak.3 in the pin"
  grep -q '"d": 7' "$d/clone-live/settings.json.bak.3" 2>/dev/null || why="$why; settings.json.bak.3 is not the third save"
  grep -q '"c": true' "$d/clone-live/settings.json.bak" 2>/dev/null || why="$why; settings.json.bak is not the first save"
  grep -q '"d": 7' "$d/clone-live/settings.json.bak.2" 2>/dev/null || why="$why; settings.json.bak.2 is not the second save"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 67: a copy that cannot be made is said, and the pin is refused as before ----
# A dangling link at settings.json.bak makes the copy fail on any host, root or not: its target folder does not exist.
case67() {
  name="case67: when the copy of the app's settings.json cannot be made the run prints a WARN naming it and refuses, with the file and the pin as they were"
  command -v python3 >/dev/null 2>&1 || { skip "$name" "no python3"; return; }
  [ "$LINKS_OK" = yes ] || { skip "$name" "no symlink rights here, so the dangling link cannot be made"; return; }
  d="$work/case67"; settings_fixture "$d"
  printf '{"a": 1, "b": [1, 2], "c": true}\n' > "$d/clone-live/settings.json"
  cp "$d/clone-live/settings.json" "$d/app-saved.json"
  ln -s "$d/no-such-folder/copy" "$d/clone-live/settings.json.bak"
  run_live "$d/clone"
  why=""
  [ "$rc" -eq 1 ] || why="$why; helper exited $rc, want 1"
  printf '%s\n' "$errs" | grep 'WARN' | grep -q 'could not save a copy' || why="$why; no WARN says the copy could not be saved: $errs"
  printf '%s' "$errs" | grep -q "tracked changes" || why="$why; no tracked-changes line"
  [ "$(git -C "$d/clone-live" rev-parse HEAD)" = "$c0" ] || why="$why; the pin moved"
  cmp -s "$d/clone-live/settings.json" "$d/app-saved.json" || why="$why; settings.json no longer holds the app's bytes"
  no_key_lines
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 68: a run from a clone the live install does not name is refused; the install and the disk stay ----
# The live install names clone A, as A's first install left it: a link to A's pin (mode link, an older install's
# act), or a regular settings.json that A's install wrote in place (mode file, the install's act now). A run from
# clone B must not move it: it must exit non-zero and run no install. The file-mode rows after it are the runs that
# must still install: a rerun from clone A, a rerun from a linked worktree of A, and a regular settings.json that no
# clone record names.
case68() {
  refused_from_clone_b link
  refused_from_clone_b file
  allowed_file_rerun root
  allowed_file_rerun worktree
  allowed_file_no_record
}

# refuse_names_a MODE DIR CFG: true when the live install names clone A ($DIR/clonea). Mode link: the link names A's
# pin. Mode file: the regular settings.json holds A's copy (live_clone's file kind writes {"clone": "clonea"}).
refuse_names_a() {
  if [ "$1" = link ]; then
    [ "$(link_dir "$3/settings.json")" = "$(realpwd "$2/clonea-live")" ]
  else
    [ -f "$3/settings.json" ] && [ ! -L "$3/settings.json" ] && [ "$(cat "$3/settings.json")" = '{"clone": "clonea"}' ]
  fi
}

# refused_from_clone_b MODE: clone A installs, then clone B runs. Each row ends the same way: B's run is refused,
# the live install still names A, and no install runs.
refused_from_clone_b() {
  mode="$1"
  name="case68 ($mode): a run from a clone the live install does not name is refused, the live install still names that clone, and no install runs"
  if [ "$mode" = link ] && [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the live link cannot be checked"; return; fi
  d="$work/case68-$mode"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clonea" "$mode"
  live_clone "$d/cloneb" "$mode"
  run_live "$d/clonea"
  if [ "$rc" -ne 0 ] || ! refuse_names_a "$mode" "$d" "$cfg"; then
    bad "$name" "setup: the first install from clone A did not leave the live install naming A (exit $rc): $out"; return
  fi
  rm -f "$d/clonea-live/ran-sh.txt"
  run_live "$d/cloneb"

  if [ "$rc" -eq 0 ]; then
    bad "$name" "the run from clone B was not refused: it exited 0: $out"
  elif ! refuse_names_a "$mode" "$d" "$cfg"; then
    bad "$name" "a run from clone B was refused, but the live install no longer names clone A"
  elif [ -e "$d/clonea-live/ran-sh.txt" ] || [ -e "$d/cloneb-live/ran-sh.txt" ]; then
    bad "$name" "an install ran although the run from clone B was refused"
  else
    ok "$name"
  fi
}

# allowed_file_rerun KIND: clone A installs, then A reruns (KIND root), or a linked worktree of A reruns (KIND worktree).
# Both runs come from clone A, so the record must not refuse them: exit 0, the install runs from A's pin, and the
# record still names A. The setup check comes first, so a rerun that passes is a rerun past a record that names A.
allowed_file_rerun() {
  kind="$1"
  name="case68 (file, same clone, $kind): a rerun from clone A, or from a linked worktree of A, is allowed, the install runs from A's pin, and the record still names A"
  d="$work/case68-same-$kind"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clonea" file
  run_live "$d/clonea"
  if [ "$rc" -ne 0 ] || [ "$(cat "$cfg/state/settings-clone" 2>/dev/null)" != "$(realpwd "$d/clonea/.git")" ]; then
    bad "$name" "setup: the first install from clone A did not record clone A (exit $rc): $out"; return
  fi
  rm -f "$d/clonea-live/ran-sh.txt"
  if [ "$kind" = worktree ]; then
    git -C "$d/clonea" worktree add -q -b lane "$d/linked"
    run_live "$d/linked"
  else
    run_live "$d/clonea"
  fi
  why=""
  [ "$rc" -eq 0 ] || why="$why; the rerun exited $rc: $out"
  [ -e "$d/clonea-live/ran-sh.txt" ] || why="$why; the install did not run from clone A's pin"
  [ "$(cat "$cfg/state/settings-clone" 2>/dev/null)" = "$(realpwd "$d/clonea/.git")" ] || why="$why; the record no longer names clone A"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# allowed_file_no_record: a regular settings.json that no clone record names is no refusal. The run from clone A
# installs and writes the record, as a first install does.
allowed_file_no_record() {
  name="case68 (file, no record): a regular settings.json that no clone record names does not refuse a run from clone A; the install runs and the record names A"
  d="$work/case68-norecord"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$cfg"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clonea" file
  printf '{"person": 1}\n' > "$cfg/settings.json"
  if [ -e "$cfg/state/settings-clone" ]; then bad "$name" "setup: a clone record exists before the first run"; return; fi
  run_live "$d/clonea"
  why=""
  [ "$rc" -eq 0 ] || why="$why; the run exited $rc: $out"
  [ -e "$d/clonea-live/ran-sh.txt" ] || why="$why; the install did not run from clone A's pin"
  [ "$(cat "$cfg/state/settings-clone" 2>/dev/null)" = "$(realpwd "$d/clonea/.git")" ] || why="$why; the record does not name clone A"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 69: a run from the clone the live link names still installs from its pin ----
# The control for case 68. The run comes from clone A's root and from a linked worktree of A, as a lane's run does.
case69() {
  name="case69: a run from the clone the live link names, from its root or from a linked worktree of it, still installs from its pin"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the live link cannot be checked"; return; fi
  d="$work/case69"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clonea" link
  git -C "$d/clonea" worktree add -q -b lane "$d/linked"
  run_live "$d/clonea"
  if [ "$rc" -ne 0 ] || [ "$(link_dir "$cfg/settings.json")" != "$(realpwd "$d/clonea-live")" ]; then
    bad "$name" "setup: the first install from clone A did not leave the live link at A's pin (exit $rc): $out"; return
  fi
  why=""
  for from in "$d/clonea" "$d/linked"; do
    rm -f "$d/clonea-live/ran-sh.txt"
    run_live "$from"
    if [ "$rc" -ne 0 ]; then why="a run from $from exited $rc: $out"; break
    elif [ ! -f "$d/clonea-live/ran-sh.txt" ]; then why="a run from $from did not install from clone A's pin"; break
    elif [ "$(link_dir "$cfg/settings.json")" != "$(realpwd "$d/clonea-live")" ]; then why="a run from $from moved the live link off clone A's pin"; break
    fi
  done
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "$why"; fi
}

# ---- Case 70: with no live link yet, a first run from a clone proceeds and makes the link ----
# The control for case 68. Nothing names a clone yet, so the first install may come from any clone.
case70() {
  name="case70: with no live link yet, a first run from a clone installs from its pin and makes the live link name that pin"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the live link cannot be checked"; return; fi
  d="$work/case70"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/cloneb" link
  if [ -e "$cfg/settings.json" ] || [ -L "$cfg/settings.json" ]; then
    bad "$name" "setup: a live link exists before the first run"; return
  fi
  run_live "$d/cloneb"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "a first run from clone B exited $rc: $out"
  elif [ ! -f "$d/cloneb-live/ran-sh.txt" ]; then
    bad "$name" "the first run did not install from clone B's pin: $out"
  elif [ "$(link_dir "$cfg/settings.json")" != "$(realpwd "$d/cloneb-live")" ]; then
    bad "$name" "the first run did not make the live link name clone B's pin: the link names $(link_dir "$cfg/settings.json")"
  else
    ok "$name"
  fi
}

# ---- Case 71: a live link whose pin is gone does not refuse a run from another clone ----
# The control for case 68. A link that names a pin that is gone is dead, so a run from clone B must not be refused:
# it installs from B's pin and points the link there.
case71() {
  name="case71: a live link whose pin is gone does not refuse a run from another clone: the install runs from its pin and the link names it"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the live link cannot be checked"; return; fi
  d="$work/case71"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clonea" link
  live_clone "$d/cloneb" link
  run_live "$d/clonea"
  if [ "$rc" -ne 0 ] || [ "$(link_dir "$cfg/settings.json")" != "$(realpwd "$d/clonea-live")" ]; then
    bad "$name" "setup: the first install from clone A did not leave the live link at A's pin (exit $rc): $out"; return
  fi
  rm_err=$(git -C "$d/clonea" worktree remove -f -f "$d/clonea-live" 2>&1)
  rm -rf "$d/clonea-live"
  if [ ! -L "$cfg/settings.json" ] || [ -e "$cfg/settings.json" ]; then
    bad "$name" "setup: the live link does not dangle once A's pin is removed: $rm_err"; return
  fi
  run_live "$d/cloneb"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "a run from clone B was refused although the live link's pin is gone: exit $rc: $out"
  elif [ ! -f "$d/cloneb-live/ran-sh.txt" ]; then
    bad "$name" "no install ran from clone B's pin: $out"
  elif [ "$(link_dir "$cfg/settings.json")" != "$(realpwd "$d/cloneb-live")" ]; then
    bad "$name" "the link does not name clone B's pin after the run: it names $(link_dir "$cfg/settings.json")"
  else
    ok "$name"
  fi
}

# ---- Case 72: a live link through the cloud generation names no clone, so a run from a clone proceeds ----
# On a cloud install settings.json links through .cs-current to installs/<id>, which is no git checkout. That link
# names no clone's pin, so a run from a clone must not be refused for it.
case72() {
  name="case72: a live link through the cloud generation (.cs-current to installs/<id>, no git checkout) does not refuse a run from a clone"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the live link cannot be checked"; return; fi
  d="$work/case72"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$cfg/installs/abc"; SHIM="$d/shim"; make_shim "$SHIM"
  printf '{}\n' > "$cfg/installs/abc/settings.json"
  ln -s installs/abc "$cfg/.cs-current"
  ln -s "$cfg/.cs-current/settings.json" "$cfg/settings.json"
  if [ ! -L "$cfg/.cs-current" ] || [ ! -f "$cfg/settings.json" ]; then
    bad "$name" "setup: the cloud generation does not resolve to a settings.json in installs/abc"; return
  fi
  live_clone "$d/cloneb" link
  run_live "$d/cloneb"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "a run from clone B was refused although the live link runs through the cloud generation: exit $rc: $out"
  elif [ ! -f "$d/cloneb-live/ran-sh.txt" ]; then
    bad "$name" "no install ran from clone B's pin: $out"
  else
    ok "$name"
  fi
}

# ---- Case 73: a clone moved since its install still runs, and its pin takes the live link ----
# Install from clone R, then move R to S2. R-live stays on disk, but its git link to R is broken, so it is no working
# checkout of this clone. A run from S2 must install from S2's pin and repoint the link there.
case73() {
  name="case73: a run from a clone moved since its install proceeds, installs from its new pin and repoints the live link there"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here, so the live link cannot be checked"; return; fi
  d="$work/case73"; h="$d/home"; cfg="$h/.claude-cfg"; mkdir -p "$h"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/r" link
  run_live "$d/r"
  if [ "$rc" -ne 0 ] || [ "$(link_dir "$cfg/settings.json")" != "$(realpwd "$d/r-live")" ]; then
    bad "$name" "setup: the first install from clone R did not leave the live link at R's pin (exit $rc): $out"; return
  fi
  mv "$d/r" "$d/s2"
  if git -C "$d/r-live" rev-parse --git-dir >/dev/null 2>&1; then
    bad "$name" "setup: R-live still reads as a git checkout after R moved, so the moved clone does not hold its scope"; return
  fi
  run_live "$d/s2"

  if [ "$rc" -ne 0 ]; then
    bad "$name" "a run from the moved clone was refused: exit $rc: $out"
  elif [ ! -f "$d/s2-live/ran-sh.txt" ]; then
    bad "$name" "no install ran from the moved clone's pin: $out"
  elif [ "$(link_dir "$cfg/settings.json")" != "$(realpwd "$d/s2-live")" ]; then
    bad "$name" "the live link does not name the moved clone's pin after the run: it names $(link_dir "$cfg/settings.json")"
  else
    ok "$name"
  fi
}

# ---- Case 74: origin's roadmap force-moved to a commit with no history in common with the clone's copy -> the one fetch moves it ----
# The roster reads origin/roadmap, so the refresh must keep naming it. The clone's copy starts at c0, and origin's roadmap is
# rewritten to a commit that does not descend from c0. Only a forced refspec moves the copy; a fetch without the plus refuses
# the update, and the refresh logs that failure.
case74() {
  name="case74: SessionStart hook with origin's roadmap force-moved past the clone's origin/roadmap moves origin/roadmap to origin's tip and logs no failed fetch"
  d="$work/case74"; hook_fixture "$d" main same
  git clone -q "$d/origin.git" "$d/pusher74"
  git -C "$d/pusher74" config user.email t@example.com
  git -C "$d/pusher74" config user.name t
  r1=$(git -C "$d/pusher74" commit-tree "$(git -C "$d/pusher74" rev-parse "$c0^{tree}")" -m "roadmap rewritten")
  git -C "$d/pusher74" push -q -f origin "$r1:refs/heads/roadmap"
  git -C "$d/clone" update-ref refs/remotes/origin/roadmap "$c0"
  if [ "$(git -C "$d/origin.git" rev-parse refs/heads/roadmap)" != "$r1" ] \
     || git -C "$d/pusher74" merge-base --is-ancestor "$c0" "$r1"; then
    bad "$name" "FIXTURE origin's roadmap is not $r1, or $r1 descends from $c0"
    return
  fi
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  got=$(git -C "$d/clone" rev-parse -q --verify refs/remotes/origin/roadmap)
  log=$(hook_log_lines "$d/home/.claude-cfg/claude-settings-install.log")
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "$got" != "$r1" ]; then bad "$name" "origin/roadmap is ${got:-absent} after the refresh, want origin's forced roadmap $r1"
  elif printf '%s\n' "$log" | grep -q -F "fetch of origin/main failed"; then bad "$name" "the refresh's fetch failed on the forced roadmap: [$log]"
  else ok "$name"; fi
}

# ---- Case 75: origin holds no main, but its stable and roadmap are one commit past the clone's copies -> the refresh moves both ----
# A fetch that names a branch origin lacks fails as a whole, so the refresh names main only when origin holds it. The clone's
# origin/stable and origin/roadmap start at c0, so the refresh must move both. The clone's origin/main is one commit ahead of
# local main, as a copy left from an earlier fetch of a main that origin has since deleted. With origin holding no main, the
# refresh must not fast-forward local main to that copy.
case75() {
  name="case75: SessionStart hook with origin holding no main moves origin/stable and origin/roadmap one commit ahead, logs no failed fetch of origin/main, and leaves local main"
  d="$work/case75"; hook_fixture "$d" trunk ahead
  git -C "$d/clone" fetch -q origin main
  git -C "$d/origin.git" update-ref -d refs/heads/main
  git -C "$d/pusher" push -q origin "$c1:refs/heads/roadmap"
  git -C "$d/clone" update-ref refs/remotes/origin/stable "$c0"
  git -C "$d/clone" update-ref refs/remotes/origin/roadmap "$c0"
  if git -C "$d/origin.git" rev-parse -q --verify refs/heads/main >/dev/null \
     || [ "$(git -C "$d/origin.git" rev-parse -q --verify refs/heads/stable)" != "$c1" ] \
     || [ "$(git -C "$d/origin.git" rev-parse -q --verify refs/heads/roadmap)" != "$c1" ] \
     || [ "$(git -C "$d/clone" rev-parse -q --verify refs/remotes/origin/main)" != "$m1" ] \
     || [ "$(git -C "$d/clone" rev-parse -q --verify refs/heads/main)" != "$c0" ] \
     || [ "$c1" = "$c0" ]; then
    bad "$name" "FIXTURE origin still holds main, or its stable or roadmap is not one commit past $c0, or the clone's origin/main is not $m1 over local main $c0"
    return
  fi
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  log=$(cat "$d/home/.claude-cfg/claude-settings-install.log" 2>/dev/null)
  stable=$(git -C "$d/clone" rev-parse -q --verify refs/remotes/origin/stable)
  roadmap=$(git -C "$d/clone" rev-parse -q --verify refs/remotes/origin/roadmap)
  local_main=$(git -C "$d/clone" rev-parse -q --verify refs/heads/main)
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif printf '%s\n' "$log" | grep -q -F "fetch of origin/main failed"; then bad "$name" "the refresh named origin/main, which origin does not hold, so its fetch failed: $log"
  elif [ "$stable" != "$c1" ]; then bad "$name" "origin/stable is ${stable:-absent} after the refresh, want origin's stable $c1"
  elif [ "$roadmap" != "$c1" ]; then bad "$name" "origin/roadmap is ${roadmap:-absent} after the refresh, want origin's roadmap $c1"
  elif [ "$local_main" != "$c0" ]; then bad "$name" "local main is ${local_main:-absent} after the refresh, want it left at $c0: origin holds no main to fast-forward it to"
  else ok "$name"; fi
}

# ---- Case 76: CLAUDE_SETTINGS_REF=main -> one plain fetch of origin and no ls-remote ----
# Under main the refresh names no branch to narrow to, so it keeps the plain fetch and makes no ls-remote call. Origin is
# not ahead here, so the pin needs no installer: an installer runs its own origin fetch, which the count would include.
case76() {
  name="case76: SessionStart hook with CLAUDE_SETTINGS_REF=main makes one plain fetch of origin and no ls-remote"
  d="$work/case76"; hook_fixture "$d" trunk same
  # A git that logs its fetch and ls-remote calls and then runs the real git.
  real=$(command -v git)
  cat > "$d/shim/git" <<EOF
#!/bin/sh
case " \$* " in *" fetch "*|*" ls-remote "*) echo "\$*" >> "\$HOME/git-net.txt" ;; esac
exec "$real" "\$@"
EOF
  chmod +x "$d/shim/git"
  CLAUDE_SETTINGS_REF=main
  export CLAUDE_SETTINGS_REF
  run_hook "$d"
  unset CLAUDE_SETTINGS_REF
  net="$d/home/git-net.txt"
  fetches=$(origin_calls fetch "$net")
  last=$(origin_call_line fetch "$net")
  lsr=$(grep -cE '(^| )ls-remote' "$net" 2>/dev/null)
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "${fetches:-0}" -ne 1 ]; then bad "$name" "the hook ran ${fetches:-0} fetches of origin, want exactly 1"
  elif ! printf '%s\n' "$last" | grep -q ' fetch -q origin$'; then bad "$name" "the fetch of origin is [$last], want fetch -q origin with no refspec"
  elif [ "${lsr:-0}" -ne 0 ]; then bad "$name" "the hook ran ${lsr:-0} ls-remote calls, want none under CLAUDE_SETTINGS_REF=main"
  else ok "$name"; fi
}

# ---- Case 77: origin unreachable, CLAUDE_SETTINGS_REF unset -> one git network call, as main's one fetch makes ----
# A failed ls-remote must not be followed by a second network call, so the refresh makes no more calls than main.
case77() {
  name="case77: SessionStart hook with origin unreachable and CLAUDE_SETTINGS_REF unset makes one git network call, as main's one fetch does"
  d="$work/case77"; hook_fixture "$d" trunk
  git -C "$d/clone" remote set-url origin "$d/no-such.git"
  real=$(command -v git)
  cat > "$d/shim/git" <<EOF
#!/bin/sh
case " \$* " in *" fetch "*|*" ls-remote "*) echo "\$*" >> "\$HOME/git-net.txt" ;; esac
exec "$real" "\$@"
EOF
  chmod +x "$d/shim/git"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  net="$d/home/git-net.txt"
  lsr=$(origin_calls ls-remote "$net")
  fetches=$(origin_calls fetch "$net")
  calls=$(( ${lsr:-0} + ${fetches:-0} ))
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "$calls" -ne 1 ]; then bad "$name" "the hook made $calls git network calls to origin (${lsr:-0} ls-remote, ${fetches:-0} fetch), want 1 as main's one fetch does: [$(cat "$net" 2>/dev/null)]"
  else ok "$name"; fi
}

# ---- Case 78: ls-remote fails, origin reachable -> no fetch, one install-log line naming the ls-remote error, no WARN ----
# The shim fails the refresh's ls-remote with a named error and lets every other git call run.
case78() {
  name="case78: SessionStart hook whose ls-remote fails with origin reachable makes no fetch, logs one fetch-failed line naming the ls-remote error, and writes no WARN"
  d="$work/case78"; hook_fixture "$d" trunk ahead
  real=$(command -v git)
  cat > "$d/shim/git" <<EOF
#!/bin/sh
case " \$* " in *" fetch "*|*" ls-remote "*) echo "\$*" >> "\$HOME/git-net.txt" ;; esac
case " \$* " in *" ls-remote "*) echo "fatal: simulated ls-remote failure" >&2; exit 128 ;; esac
exec "$real" "\$@"
EOF
  chmod +x "$d/shim/git"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  net="$d/home/git-net.txt"
  fetches=$(origin_calls fetch "$net")
  wait_pull_lock_gone "$(pull_lock "$d")"
  log=$(hook_log_lines "$d/home/.claude-cfg/claude-settings-install.log")
  lines=$(printf '%s\n' "$log" | grep -c .)
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "${fetches:-0}" -ne 0 ]; then bad "$name" "the hook ran ${fetches:-0} fetches of origin after its ls-remote failed, want none"
  elif ! printf '%s\n' "$log" | grep -q "fetch of origin/main failed: .*simulated ls-remote failure"; then bad "$name" "the install log has no line naming the failed ls-remote: [$log]"
  elif [ "$lines" -ne 1 ]; then bad "$name" "the install log has $lines lines, want the one fetch-failed line: [$log]"
  elif printf '%s\n' "$log" | grep -q "origin has no"; then bad "$name" "the install log has a WARN about a missing branch when ls-remote failed: [$log]"
  elif [ -e "$(pull_lock "$d")" ]; then bad "$name" "the pull lock is still there after the failed fetch: the refresh did not remove it at exit"
  else ok "$name"; fi
}

# ---- Case 79: the one refresh fetch writes main, stable and roadmap to origin's remote-tracking refs, and no local branch ----
# Origin holds main, stable and roadmap one commit past the clone's copies. Local stable and roadmap start at c0 and must stay there.
case79() {
  name="case79: SessionStart hook with origin's main, stable and roadmap one commit ahead moves origin/main, origin/stable and origin/roadmap, and no local branch but main"
  d="$work/case79"; hook_fixture "$d" trunk ahead
  git -C "$d/origin.git" update-ref refs/heads/roadmap "$c1"
  git -C "$d/clone" update-ref refs/remotes/origin/main "$c0"
  git -C "$d/clone" update-ref refs/remotes/origin/stable "$c0"
  git -C "$d/clone" update-ref refs/remotes/origin/roadmap "$c0"
  git -C "$d/clone" update-ref refs/heads/stable "$c0"
  git -C "$d/clone" update-ref refs/heads/roadmap "$c0"
  real=$(command -v git)
  cat > "$d/shim/git" <<EOF
#!/bin/sh
case " \$* " in *" fetch "*|*" ls-remote "*) echo "\$*" >> "\$HOME/git-net.txt" ;; esac
exec "$real" "\$@"
EOF
  chmod +x "$d/shim/git"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  ref() { git -C "$d/clone" rev-parse -q --verify "$1" 2>/dev/null || echo absent; }
  net="$d/home/git-net.txt"
  last=$(origin_call_line fetch "$net")
  prob=$(narrow_fetch_problem "$last" "$(wanted_refs "$d/origin.git")")
  if [ "$hrc" -ne 0 ]; then bad "$name" "hook exited $hrc: $hout"
  elif [ "$(ref refs/remotes/origin/main)" != "$m1" ]; then bad "$name" "origin/main is $(ref refs/remotes/origin/main) after the refresh, want origin's main $m1"
  elif [ "$(ref refs/remotes/origin/stable)" != "$c1" ]; then bad "$name" "origin/stable is $(ref refs/remotes/origin/stable) after the refresh, want origin's stable $c1"
  elif [ "$(ref refs/remotes/origin/roadmap)" != "$c1" ]; then bad "$name" "origin/roadmap is $(ref refs/remotes/origin/roadmap) after the refresh, want origin's roadmap $c1"
  elif [ "$(ref refs/heads/stable)" != "$c0" ]; then bad "$name" "local stable moved to $(ref refs/heads/stable), want it unchanged at $c0"
  elif [ "$(ref refs/heads/roadmap)" != "$c0" ]; then bad "$name" "local roadmap moved to $(ref refs/heads/roadmap), want it unchanged at $c0"
  elif [ "$(ref refs/heads/main)" != "$m1" ]; then bad "$name" "local main is $(ref refs/heads/main) after the refresh, want the fast-forward to $m1"
  elif [ -n "$prob" ]; then bad "$name" "$prob"
  else ok "$name"; fi
}

# ---- Case 80: a fresh pull lock held by another refresh -> no fetch, one stamped skip line naming the lock, the lock kept ----
# The refresh takes the pull lock with mkdir. A start that finds it held exits quietly. Its one skip line goes to the
# install log through the hook's w function. The start did not take the lock, so it must not remove it. The shim logs
# every git call, so the zero fetch and ls-remote counts are real: the hook's own worktree list reaches the shim.
case80() {
  name="case80: SessionStart hook with a fresh pull lock held by another refresh makes no fetch or ls-remote, exits 0, writes one stamped install-log line naming the lock, and keeps the lock"
  d="$work/case80"; hook_fixture "$d" trunk ahead
  lock=$(pull_lock "$d")
  mkdir "$lock" || { bad "$name" "FIXTURE the held lock could not be made"; return; }
  if [ -n "$(ls -A "$lock")" ] || [ -n "$(find "$lock" -maxdepth 0 -mmin +10)" ]; then
    bad "$name" "FIXTURE the held lock is not an empty, fresh directory"; return
  fi
  log_all_git "$d"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  all="$d/home/git-all.txt"
  fetches=$(origin_calls fetch "$all")
  lsr=$(origin_calls ls-remote "$all")
  log="$d/home/.claude-cfg/claude-settings-install.log"
  line=$(cat "$log" 2>/dev/null)
  n=$(cat "$log" 2>/dev/null | grep -c .)
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ -s "$all" ] || why="$why; the git shim was never reached, so the zero counts prove nothing"
  [ "${fetches:-0}" -eq 0 ] || why="$why; the held start ran ${fetches} fetches of origin, want none"
  [ "${lsr:-0}" -eq 0 ] || why="$why; the held start ran ${lsr} ls-remote calls of origin, want none"
  [ ! -e "$d/home/ran-install.txt" ] || why="$why; the installer ran under a held lock"
  if [ "${n:-0}" -ne 1 ]; then
    why="$why; want one install-log line, got ${n:-0}: [$line]"
  elif ! printf '%s\n' "$line" | grep -qE "$STAMP_RE"; then
    why="$why; the skip line has no ISO 8601 stamp with its offset: [$line]"
  else
    case "$line" in *"session-start hook: refresh skipped: "*) ;; *) why="$why; the line is not 'session-start hook: refresh skipped: ...': [$line]" ;; esac
    case "$line" in *claude-settings-pull.lock*) ;; *) why="$why; the line does not name the pull lock: [$line]" ;; esac
  fi
  [ -d "$lock" ] || why="$why; the skipped start removed the lock another refresh holds"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 81: a pull lock older than 10 minutes -> cleared, the refresh runs, no skip line, the lock removed at exit ----
# settings.json clears a stale lock with the find -mmin +10 test, and this case pins that clear.
# touch -t gives the lock a fixed old stamp, so the verdict reads no clock.
case81() {
  name="case81: SessionStart hook with a pull lock older than 10 minutes clears it, runs the refresh, writes no skip line, and removes the lock at exit"
  d="$work/case81"; hook_fixture "$d" trunk ahead
  lock=$(pull_lock "$d")
  mkdir "$lock" && touch -t 200101010000 "$lock" || { bad "$name" "FIXTURE the stale lock could not be made"; return; }
  log_all_git "$d"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  wait_pull_lock_gone "$lock"
  all="$d/home/git-all.txt"
  fetches=$(origin_calls fetch "$all")
  log="$d/home/.claude-cfg/claude-settings-install.log"
  why=""
  [ "$hrc" -eq 0 ] || why="$why; hook exited $hrc: $hout"
  [ "${fetches:-0}" -ge 1 ] || why="$why; the stale lock was not cleared: the refresh made ${fetches:-0} fetches of origin, want at least 1"
  if grep -q 'refresh skipped' "$log" 2>/dev/null; then why="$why; a skip line was written for a stale lock: [$(cat "$log")]"; fi
  [ ! -e "$lock" ] || why="$why; the pull lock is still there after the run"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

# ---- Case 82: a stale install lock that the helper's rm and mv both refuse -> the wait still ends, exit 1, one line ----
# take_lock breaks a lock older than ten minutes by renaming it, and each try counts toward the wait. When that rename is
# refused, the try must still count, so the wait ends. The shims refuse every rm or mv whose argument is the lock path and
# log each refusal. The fresh-lock run is the control: a live run's lock ends the wait at once, as it does today. The shims
# copy hooks/test_install_src.sh's lockrm1 shims, because the two suites share no sourced helper file and each keeps its own
# copy (stamp_problems says the same of its step).
# lock_wait_run AGE: one helper run from the clone against the lock, aged AGE (fresh or old), with the shims on PATH. Sets
# lw_ended (yes, or no when the helper was still alive at the cap and was killed), lw_rc and lw_out. The run is in the
# background with a 20 s cap, so a helper that spins fails the case instead of hanging the suite.
lock_wait_run() {
  printf '19990101000000777\n' > "$lock"
  if [ "$1" = old ]; then touch -t 202001010000 "$lock"; fi
  ( cd "$d/clone" && exec env HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" CLAUDE_SETTINGS_LOCK_WAIT=1 MSYS=winsymlinks:nativestrict \
      PATH="$SHIM:$PATH" bash "$SCRIPT" ) > "$work/case82-run" 2>&1 &
  lw_pid=$!
  lw_n=0
  while kill -0 "$lw_pid" 2>/dev/null && [ "$lw_n" -lt 400 ]; do lw_n=$((lw_n + 1)); sleep 0.05; done
  lw_ended=yes
  if kill -0 "$lw_pid" 2>/dev/null; then lw_ended=no; kill "$lw_pid" 2>/dev/null; fi
  wait "$lw_pid" 2>/dev/null; lw_rc=$?
  lw_out=$(cat "$work/case82-run")
}

case82() {
  name="case82: a stale install lock that the helper's rm and mv both refuse ends the wait within 20 s, exits 1, and prints one line naming the lock"
  d="$work/case82"; h="$d/home"; mkdir -p "$h/.claude-cfg"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  lock="$h/.claude-cfg/.claude-settings-install.lock"; ev="$d/refusals"; : > "$ev"
  for tool in rm mv; do
    real=$(command -v "$tool")
    cat > "$SHIM/$tool" <<EOF
#!/bin/sh
for a in "\$@"; do
  if [ "\$a" = "$lock" ]; then printf 'refused $tool\n' >> "$ev"; echo "$tool: refused for the test" >&2; exit 1; fi
done
exec "$real" "\$@"
EOF
    chmod +x "$SHIM/$tool"
  done

  lock_wait_run fresh
  fresh_ended=$lw_ended; fresh_rc=$lw_rc; fresh_out=$lw_out; fresh_lines=$(printf '%s\n' "$lw_out" | grep -c lock)
  lock_wait_run old
  refusals=$(grep -c '^refused' "$ev")
  lines=$(printf '%s\n' "$lw_out" | grep -c lock)

  if [ "$fresh_ended" != yes ] || [ "$fresh_rc" -ne 1 ] || [ "$fresh_lines" != 1 ]; then
    bad "$name" "precondition: a fresh lock held by another run ends the wait with exit 1 and one line naming the lock (ended $fresh_ended, exit $fresh_rc, $fresh_lines lock lines): $fresh_out"
  elif [ "$lw_ended" = no ]; then
    bad "$name" "the helper spun past 20 s on a stale lock that rm and mv both refused: a try whose break fails does not count toward the wait"
  elif [ "$lw_rc" -ne 1 ]; then bad "$name" "exit $lw_rc on a stale lock that could not be removed, want 1: $lw_out"
  elif [ "$refusals" -lt 1 ]; then bad "$name" "precondition: no rm or mv was refused on the lock, so the case proves nothing"
  elif [ "$lines" != 1 ]; then bad "$name" "want one line naming the lock, got $lines: $lw_out"
  elif [ "$(head -n 1 "$lock" 2>/dev/null)" != 19990101000000777 ]; then bad "$name" "the helper changed a lock it did not take"
  else ok "$name"
  fi
}

# ---- Case 83: a lock older than ten minutes is broken, and the helper takes it under its own id ----------
# case82's shims refuse the break. This case has none, so the break must succeed. The helper then holds the lock under its
# own id while its installer runs (the peek installer records what it sees), and no .stale file or lock is left at exit.
case83() {
  name="case83: a lock older than 10 minutes is broken and the helper takes it: exit 0, its installer sees the helper's id in the lock, no .stale file is left, the lock is gone at exit"
  d="$work/case83"; h="$d/home"; mkdir -p "$h/.claude-cfg"
  live_clone "$d/clone" peek
  pin_at_main "$d/clone"
  lock="$h/.claude-cfg/.claude-settings-install.lock"; log="$h/.claude-cfg/claude-settings-install.log"
  printf '19990101000000777\n' > "$lock"; touch -t 202001010000 "$lock"
  if [ -z "$(find "$lock" -mmin +10 2>/dev/null)" ]; then bad "$name" "precondition: the lock is not older than 10 minutes, so the run breaks nothing"; return; fi
  ( cd "$d/clone" && exec env HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" CLAUDE_SETTINGS_LOCK_WAIT=1 MSYS=winsymlinks:nativestrict \
      bash "$SCRIPT" ) > "$d/run.out" 2>&1 &
  pid=$!
  n=0
  while kill -0 "$pid" 2>/dev/null && [ "$n" -lt 400 ]; do n=$((n + 1)); sleep 0.05; done
  ended=yes
  if kill -0 "$pid" 2>/dev/null; then ended=no; kill "$pid" 2>/dev/null; fi
  wait "$pid" 2>/dev/null; rc=$?
  out=$(cat "$d/run.out")
  run_id=$(sed -n 's/.*install_from_main\.sh: start id=\([^ ]*\).*/\1/p' "$log" 2>/dev/null | head -n 1)
  seen=$(cat "$h/peek-lock.txt" 2>/dev/null)
  token=$(cat "$h/peek-token.txt" 2>/dev/null)
  stale=$(find "$h/.claude-cfg" -name '*.stale.*' 2>/dev/null)

  if [ "$ended" = no ]; then bad "$name" "the helper spun past 20 s on a stale lock: $out"
  elif [ "$rc" -ne 0 ]; then bad "$name" "exit $rc, want 0: $out"
  elif [ -z "$run_id" ]; then bad "$name" "no start line names the run's id, so the case proves nothing: $(cat "$log" 2>/dev/null)"
  elif [ "$token" != "$run_id" ]; then bad "$name" "the installer got token [$token], want the run's id [$run_id]"
  elif [ "$seen" != "$run_id" ]; then bad "$name" "the lock held [$seen] while the installer ran, want the run's id [$run_id]"
  elif [ -n "$stale" ]; then bad "$name" "a .stale file is left behind: $stale"
  elif [ -e "$lock" ]; then bad "$name" "the lock is still there after the run: $(cat "$lock")"
  else ok "$name"
  fi
}

# ---- Case 84: run directly, with no hook, the helper's fetches of main and of $REF each carry GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never ----
# The helper sets both itself on each sync_main fetch. Without the hook's export, a missing GCM_INTERACTIVE there is not hidden.
case84() {
  name="case84: install_from_main.sh run directly: its fetches of main and of REF each carry GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never"
  d="$work/case84"; hook_fixture "$d"
  log_all_git "$d"
  h="$d/home"
  SHIM="$d/shim" run_live "$d/clone"
  fetches=$(grep ' fetch ' "$h/git-env.txt" 2>/dev/null)
  if [ -z "$(printf '%s\n' "$fetches" | grep 'refs/heads/main:')" ] || [ -z "$(printf '%s\n' "$fetches" | grep 'refs/heads/stable:')" ]; then
    bad "$name" "scope: want a fetch of main and one of stable, got [$fetches], run exit $rc: $out"
  elif [ -n "$(printf '%s\n' "$fetches" | grep -v '^GIT_TERMINAL_PROMPT=0 ')" ]; then
    bad "$name" "scope: a fetch ran without GIT_TERMINAL_PROMPT=0: $(printf '%s\n' "$fetches" | grep -v '^GIT_TERMINAL_PROMPT=0 ' | head -n 1)"
  elif [ -n "$(printf '%s\n' "$fetches" | grep -v ' GCM_INTERACTIVE=never ')" ]; then
    bad "$name" "a fetch ran without GCM_INTERACTIVE=never: $(printf '%s\n' "$fetches" | grep -v ' GCM_INTERACTIVE=never ' | head -n 1)"
  else ok "$name"
  fi
}

# ---- Case 85: the SessionStart hook's own ls-remote and every fetch it makes carry GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never ----
# settings.json's hook exports GIT_TERMINAL_PROMPT=0 and runs the ls-remote itself, so only the hook command can set GCM_INTERACTIVE for it.
case85() {
  name="case85: the SessionStart hook's own ls-remote and each fetch it makes carry GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never"
  d="$work/case85"; hook_fixture "$d"
  log_all_git "$d"
  run_hook "$d" || { bad "$name" "no SessionStart command reads CLAUDE.md in $HOOK_SETTINGS"; return; }
  net=$(grep -E ' (ls-remote|fetch) ' "$d/home/git-env.txt" 2>/dev/null)
  if [ -z "$(printf '%s\n' "$net" | grep ' ls-remote ')" ]; then
    bad "$name" "scope: the hook made no ls-remote, so the case proves nothing: $hout"
  elif [ -n "$(printf '%s\n' "$net" | grep -v '^GIT_TERMINAL_PROMPT=0 ')" ]; then
    bad "$name" "scope: a network call ran without GIT_TERMINAL_PROMPT=0: $(printf '%s\n' "$net" | grep -v '^GIT_TERMINAL_PROMPT=0 ' | head -n 1)"
  elif [ -n "$(printf '%s\n' "$net" | grep -v ' GCM_INTERACTIVE=never ')" ]; then
    bad "$name" "a network call ran without GCM_INTERACTIVE=never: $(printf '%s\n' "$net" | grep -v ' GCM_INTERACTIVE=never ' | head -n 1)"
  else ok "$name"
  fi
}

# ---- Cases 86 to 90: a tool that waits keeps its folder across later pin moves -------------------
# A tool resolves its real folder once, at start (bin/sim-test, bin/compile-queue), then may wait for hours. The stand-in
# does the same: it waits for a go file, then reads ../hooks/limits.json and runs its sibling from that folder.

# waiter_fixture DIR: a clone with the stand-in, its sibling and a limits file; its pin is a link at folder A ($a).
waiter_fixture() {
  d="$1"; h="$d/home"; mkdir -p "$h/.claude-cfg/bin"; SHIM="$d/shim"; make_shim "$SHIM"
  live_clone "$d/clone" stub
  mkdir -p "$d/clone/bin" "$d/clone/hooks"
  cat > "$d/clone/bin/waiter.sh" <<'EOF'
#!/bin/sh
# $1 is the case folder.
self=$0
while [ -L "$self" ]; do self=$(readlink "$self"); done
dir=$(cd "$(dirname "$self")" && pwd -P)
printf '%s\n' "$dir" > "$1/started"
n=0
while [ ! -e "$1/go" ]; do n=$((n + 1)); [ "$n" -lt 3000 ] || exit 3; sleep 0.1; done
{ cat "$dir/../hooks/limits.json"; sh "$dir/sibling.sh"; } > "$1/answer" 2>&1
EOF
  printf 'echo sibling-ran\n' > "$d/clone/bin/sibling.sh"
  printf 'limits-read\n' > "$d/clone/hooks/limits.json"
  git -C "$d/clone" add -A
  git -C "$d/clone" commit -q -m waiter
  pin_at_main "$d/clone"
  move_pin_on "$d"
  a=$(realpwd "$d/clone-live")
}

# move_pin_on DIR: main moves one commit on and the helper moves the pin to it. Adds to $why when that fails.
move_pin_on() {
  git -C "$1/clone" commit -q --allow-empty -m next
  run_live "$1/clone"
  if [ "$rc" -ne 0 ]; then why="$why; a move exited $rc: $out"
  elif [ "$(git -C "$1/clone-live" rev-parse HEAD 2>/dev/null)" != "$(git -C "$1/clone" rev-parse main)" ]; then
    why="$why; a move left the pin behind main: $out"
  fi
}

# start_waiter DIR PATH: runs the stand-in by PATH, as a tool is run, and returns once it has resolved its folder.
start_waiter() {
  sh "$2" "$1" > "$1/waiter.out" 2>&1 &
  wpid=$!
  n=0
  while [ ! -s "$1/started" ] && [ "$n" -lt 600 ]; do n=$((n + 1)); sleep 0.1; done
  [ -s "$1/started" ] || why="$why; FIXTURE the stand-in did not start: $(cat "$1/waiter.out")"
}

end_waiter() { : > "$1/go"; wait "$wpid" 2>/dev/null; }

# held_case NAME DIR PATH: the stand-in started by PATH while the pin is at A outlives two moves; then, once it has
# ended, the next move removes A. The caller has run waiter_fixture DIR.
held_case() {
  start_waiter "$2" "$3"
  [ "$(cat "$2/started" 2>/dev/null)" = "$a/bin" ] || why="$why; FIXTURE the stand-in did not start from A ($a): $(cat "$2/started" 2>/dev/null)"
  move_pin_on "$2"
  move_pin_on "$2"
  [ -f "$a/hooks/limits.json" ] || why="$why; two moves removed the folder a live process started from"
  end_waiter "$2"
  [ "$(cat "$2/answer" 2>/dev/null)" = "$(printf 'limits-read\nsibling-ran')" ] \
    || why="$why; the waiter could not read its limits and run its sibling after its wait: $(cat "$2/answer" 2>/dev/null)"
  move_pin_on "$2"
  [ ! -e "$a" ] || why="$why; the folder is still there after its process ended and the pin moved again"
  if [ -z "$why" ]; then ok "$1"; else bad "$1" "${why#; }"; fi
}

case86() {
  name="case86: a tool started through <clone>-live keeps its folder across two moves, and the next move after it ends removes the folder"
  why=""; waiter_fixture "$work/case86"
  held_case "$name" "$d" "$d/clone-live/bin/waiter.sh"
}

case87() {
  name="case87: a tool started through the config dir's bin link keeps its folder across two moves"
  if [ "$LINKS_OK" != yes ]; then skip "$name" "no symlink rights here"; return; fi
  why=""; waiter_fixture "$work/case87"
  MSYS=winsymlinks:nativestrict ln -s "$d/clone-live/bin/waiter.sh" "$h/.claude-cfg/bin/waiter.sh" \
    || { bad "$name" "FIXTURE could not link the stand-in into the config dir"; return; }
  held_case "$name" "$d" "$h/.claude-cfg/bin/waiter.sh"
}

case88() {
  name="case88: a tool started after a move does not hold the folder of the pin before that move"
  why=""; waiter_fixture "$work/case88"
  move_pin_on "$d"
  start_waiter "$d" "$d/clone-live/bin/waiter.sh"
  [ "$(cat "$d/started" 2>/dev/null)" != "$a/bin" ] || why="$why; FIXTURE the stand-in started from A"
  move_pin_on "$d"
  [ ! -e "$a" ] || why="$why; folder A stayed for a process that started after the pin left it"
  end_waiter "$d"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

case89() {
  name="case89: when ps fails, a move removes no folder, exits 0 and moves the pin"
  why=""; waiter_fixture "$work/case89"
  printf '#!/bin/sh\nexit 1\n' > "$SHIM/ps"; chmod +x "$SHIM/ps"
  move_pin_on "$d"
  move_pin_on "$d"
  [ -f "$a/hooks/limits.json" ] || why="$why; a folder was removed though ps could not say which processes run"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

case90() {
  name="case90: a process whose command names the sha folder itself keeps that folder across two moves"
  why=""; waiter_fixture "$work/case90"
  held_case "$name" "$d" "$a/bin/waiter.sh"
}

case91() {
  name="case91: a folder pinned after a waiter started is removed, while the waiter's own folder stays"
  why=""; waiter_fixture "$work/case91"
  start_waiter "$d" "$d/clone-live/bin/waiter.sh"
  [ "$(cat "$d/started" 2>/dev/null)" = "$a/bin" ] || why="$why; FIXTURE the stand-in did not start from A ($a): $(cat "$d/started" 2>/dev/null)"
  move_pin_on "$d"
  b=$(realpwd "$d/clone-live")
  [ "$b" != "$a" ] && [ -d "$b" ] || why="$why; FIXTURE the move made no folder B: $b"
  move_pin_on "$d"
  move_pin_on "$d"
  [ -f "$a/hooks/limits.json" ] || why="$why; the folder the waiter started from was removed"
  [ ! -e "$b" ] || why="$why; folder B stayed, though no live process started from it and two newer pins exist"
  end_waiter "$d"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "${why#; }"; fi
}

ALL="case1 case2 case3 case4 case5 case6 case7 case8 case9 case10 case11 case12 case13 case14 case15 case16 case17 case18 case19 case20 case21 case22 case23 case24 case25 case26 case27 case28 case29 case30 case31 case32 case33 case34 case35 case36 case37 case38 case39 case40 case41 case42 case43 case44 case45 case46 case47 case48 case49 case50 case51 case52 case53 case54 case55 case56 case57 case58 case59 case60 case61 case62 case63 case64 case65 case66 case67 case68 case69 case70 case71 case72 case73 case74 case75 case76 case77 case78 case79 case80 case81 case82 case83 case84 case85 case86 case87 case88 case89 case90 case91"
# A name that is no case never runs, and a case that is not in ALL never runs: each fails the suite, so a typo in this
# list cannot pass as a smaller suite.
is_case() { case "$(type "$1" 2>&1)" in *function*) return 0 ;; *) return 1 ;; esac; }
for c in $ALL; do is_case "$c" || bad "$c" "ALL names it, but no case function has that name"; done
for c in $(grep -o '^case[0-9][0-9]*()' "$0" 2>/dev/null | tr -d '()'); do
  case " $ALL " in *" $c "*) ;; *) bad "$c" "the case is defined but ALL does not list it, so it never runs" ;; esac
done
if [ $# -gt 0 ]; then WANT="$*"; else WANT="$ALL"; fi
for c in $WANT; do
  if is_case "$c"; then "$c"; else bad "$c" "no case function has that name"; fi
done

printf '%s passed, %s failed, %s skipped\n' "$PASS" "$FAIL" "$SKIP"
[ "$FAIL" -eq 0 ]
