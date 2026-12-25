#!/bin/sh
# Cases for install.sh's checkout-detection (Task C) and session_start.sh's divergence
# check (Task E). Shell script, following the layout of hooks/test_guard.py: named cases,
# each isolated, a pass/fail line per case, and a summary exit code.
#
# Run it from the repository root:
#
#   sh hooks/test_install_src.sh [case ...]   # names given: run only those cases
#   sh hooks/test_install_src.sh --list       # print the case names this run selects, run nothing, exit 0
#   INSTALL_SRC_SHARD=1/2 sh hooks/test_install_src.sh   # run shard 1 of 2: every other case by run order
#
# Every case uses a temp HOME and a temp CLAUDE_CONFIG_DIR so the real /root/.claude is
# never touched. SESSION_START_SH lets a case point at a different copy of
# the hook, the same way GUARD_UNDER_TEST works in hooks/test_guard.py.
#
# The whole suite runs on Linux and macOS in CI. On Windows CI, checks.yml names the cases it runs.
# The win_sh cases expect install.sh to run under a Windows uname, with MSYS=winsymlinks:nativestrict set for its
# links (migration step 2a of decision install-sh-stays-off-windows). Windows has its own test, under the real Git
# Bash uname: hooks/test_install_windows.sh.

set -u

# Selection, read before any case runs. INSTALL_SRC_SHARD=i/k runs only the cases at run-list positions p with
# (p - 1) % k == i - 1, round-robin in run order. Unset runs every case. A set value that is not i/k with
# 1 <= i <= k exits 2 before any case runs; an empty value is bad too, so a CI matrix that passes none fails
# loudly instead of running every case on each leg. --list prints the selected names and exits 0, running nothing.
# Names left in "$@" filter the cases, as before.
LIST_ONLY=0
for arg in "$@"; do
  shift
  if [ "$arg" = "--list" ]; then LIST_ONLY=1; else set -- "$@" "$arg"; fi
done
ONLY=" $* "
SHARD_I=1
SHARD_K=1
shard_bad() {
  printf 'INSTALL_SRC_SHARD=%s is not i/k with 1 <= i <= k (for example 1/2); no case ran\n' "$INSTALL_SRC_SHARD" >&2
  exit 2
}
if [ "${INSTALL_SRC_SHARD+set}" = set ]; then
  case "$INSTALL_SRC_SHARD" in
    */*/*|*/|/*|'') shard_bad ;;
    */*) ;;
    *) shard_bad ;;
  esac
  SHARD_I=${INSTALL_SRC_SHARD%%/*}
  SHARD_K=${INSTALL_SRC_SHARD#*/}
  for n in "$SHARD_I" "$SHARD_K"; do
    case "$n" in ''|0*|*[!0-9]*) shard_bad ;; esac
    [ "${#n}" -le 9 ] || shard_bad
  done
  [ "$SHARD_I" -le "$SHARD_K" ] || shard_bad
fi
# True when the case at run-list position $1 (1-based) belongs to this shard.
shard_has() { [ $(( ($1 - 1) % SHARD_K )) -eq $(( SHARD_I - 1 )) ]; }
# True when case $1 passes the name filter in ONLY.
name_wanted() { [ "$ONLY" = "  " ] || case "$ONLY" in *" $1 "*) return 0 ;; *) return 1 ;; esac; }
# check_names SEEN [name ...]: exit 2 when a name asked for is on no run line. SEEN holds every run-line name, each between
# spaces, the other shards' too, so a shard that holds none of the names asked for stays green.
check_names() {
  seen=$1; shift; unknown=
  for n in "$@"; do
    case "$seen" in *" $n "*) ;; *) unknown="$unknown $n" ;; esac
  done
  [ -z "$unknown" ] || { printf 'no case has the name:%s\n' "$unknown" >&2; exit 2; }
}
# --list: print the names this run selects, then exit before any setup. The names come only from the final region
# (the filter comment to the end of the file), so a `run` word above it is text, never a case.
if [ "$LIST_ONLY" = 1 ]; then
  list_pos=0
  list_seen=" "
  for name in $(sed -n '/^# Optional case filter/,$p' "$0" | sed -n 's/^run \([A-Za-z0-9_]*\)$/\1/p'); do
    list_pos=$((list_pos + 1))
    list_seen="$list_seen$name "
    if shard_has "$list_pos" && name_wanted "$name"; then printf '%s\n' "$name"; fi
  done
  check_names "$list_seen" "$@"
  exit 0
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/../lint/_test_git.sh"  # test-run signing opt-out
REPO_ROOT="$(cd "$HERE/.." && pwd)"
TRACKED_ROOT=$REPO_ROOT
# shellcheck source=../testing/tracked_tree.sh
. "$TRACKED_ROOT/testing/tracked_tree.sh"  # copies what git lists, so no fixture lists files
# shellcheck source=../testing/reg_stub.sh
. "$TRACKED_ROOT/testing/reg_stub.sh"  # the reg.exe stub every install run here reaches (install.sh writes the user PATH on Windows)
INSTALL_SH="${INSTALL_SH_UNDER_TEST:-$REPO_ROOT/install.sh}"
SESSION_START_SH_DEFAULT="${SESSION_START_SH_UNDER_TEST:-$REPO_ROOT/hooks/session_start.sh}"

PASS=0
FAIL=0
SKIP=0

ok() { PASS=$((PASS + 1)); printf 'ok   - %s\n' "$1"; }
bad() { FAIL=$((FAIL + 1)); printf 'FAIL - %s: %s\n' "$1" "$2"; }
# True when DIR holds an entry whose name has .bak. in it.
has_bak() { for e in "$1"/*.bak.*; do [ -e "$e" ] && return 0; done; return 1; }
skip() { SKIP=$((SKIP + 1)); printf 'SKIP - %s: %s\n' "$1" "$2"; }

# Canonicalize: on macOS, mktemp -d returns a /var/folders/... path where /var is itself
# a symlink to /private/var. install.sh's checkout detection goes through
# `git rev-parse --show-toplevel`, which resolves that symlink, so the pointer it writes
# names /private/var/folders/.... Resolving every temp dir to its physical path right
# after creating it means every path built from it already matches what install.sh will
# write, with no separate resolve step needed at each comparison.
realpwd() { ( cd "$1" 2>/dev/null && pwd -P ); }

# Normalize a Windows-style path (C:/Users/... or C:\Users\...) to the POSIX/MSYS form
# (/c/Users/...). install.sh, run under bash on Windows, can write either form into the
# pointer, depending on which tool built it. The values this script builds itself
# (mktemp, pwd -P) already come out in POSIX form. Routing BOTH sides of a comparison
# through this makes each case robust to either input form, instead of assuming the two
# already agree. A no-op on an already-POSIX path.
normalize_path() {
  p=$(printf '%s' "$1" | tr '\\' '/')
  case "$p" in
    [A-Za-z]:/*)
      drive=$(printf '%s' "${p%%:*}" | tr 'A-Z' 'a-z')
      rest=${p#*:}
      p="/$drive$rest"
      ;;
  esac
  printf '%s' "$p"
}

# The directories install.sh lands, read from the same manifest install.sh itself reads
# (landed-dirs.txt at the repo root), not a hand-kept list here. Keeps case8 honest about
# every landed directory, not just the two it happened to name by hand.
landed_dirs() {
  manifest_lines "$REPO_ROOT/landed-dirs.txt"
}

# The entries of manifest file $1, one per line, read as the installers read one: CR, `#` comments, outer blanks and
# empty lines dropped. landed-dirs.txt and hooks/guard-set.txt are the two manifests.
manifest_lines() {
  tr -d '\r' < "$1" | sed 's/#.*//; s/^[[:space:]]*//; s/[[:space:]]*$//' | grep -v '^$'
}
GUARD_SET_MANIFEST="$REPO_ROOT/hooks/guard-set.txt"  # the one list of the guard set's files: the installers and ci-scope.sh read it

# One run folder per test run (test-temp-standard): lint/_test_temp.py makes it under the repo's one temp
# root and sweeps sibling run folders older than a day. Every temp path in this file sits under it.
work=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import _test_temp; print(_test_temp.run_folder())' "$REPO_ROOT/lint") || work=""
[ -n "$work" ] || { echo "FAIL - run folder: lint/_test_temp.py made no run folder"; exit 1; }
mkdir -p "$work" || { echo "FAIL - run folder: the folder could not be made"; exit 1; }  # the python step above may have removed it at its exit
work=$(realpwd "$work")
cleanup() { rm -rf "$work"; }
trap cleanup EXIT

# Every case here runs with this reg.exe stub first on PATH. A case env -i keeps PATH, so its install finds the stub and never
# the real reg.exe. reg_check1 reads the stub's calls: a call that names the default key means a case ran with no override.
reg_stub_suite "$work/reg-stub"

# The hook's fetch bound is 2 s by default. A local fetch on a loaded Windows runner can take
# longer, so a case that expects a behind count would read "freshness unknown" instead. The cases
# test what prints after the fetch ran, so every hook run here gets a 30 s bound, under the CI
# step's 3 min cap. caseF6 and caseG7 set 0 inline: they test the bound itself.
export CLAUDE_SETTINGS_FETCH_TIMEOUT=30

# Detect once whether this account can create a real symbolic link, and reuse the answer
# everywhere below. Windows needs SeCreateSymbolicLinkPrivilege for `ln -s`. Developer Mode,
# or an elevated account, grants it. Without that privilege, MSYS/git-bash's `ln -sfn` still
# exits 0. It copies the target's bytes into a plain file instead of linking it. A case that
# only checks the exit code never sees this. Checking `[ -L ]` on the result does. This is a
# capability probe, never an OS-name check. A Windows machine with Developer Mode on still
# runs every case below for real.
probe_dir=$(mktemp -d "$work/probe.XXXXXX")
printf 'probe\n' > "$probe_dir/target"
# Git Bash makes a real link only with MSYS=winsymlinks:nativestrict. The suite sets it as install.sh does: the person's
# own value stays and the setting is appended after it. Exported, so the probe and every fixture's own ln see it too:
# a bare ln -s in a fixture copies the target unless MSYS is set, and then the fixture's link check fails.
case " ${MSYS:-} " in
  *" winsymlinks:nativestrict "*) ;;
  *) MSYS="${MSYS:+$MSYS }winsymlinks:nativestrict" ;;
esac
export MSYS
ln -sfn "$probe_dir/target" "$probe_dir/link" 2>/dev/null
if [ -L "$probe_dir/link" ]; then
  SYMLINK_CAPABLE=1
else
  SYMLINK_CAPABLE=0
fi
rm -rf "$probe_dir"
NO_SYMLINK_REASON="this account cannot create a real symlink (SeCreateSymbolicLinkPrivilege is not held, turn on Developer Mode or run elevated on Windows)"

# A stub uname for one answer: its dir goes first on PATH for the run that needs it. The same dir holds the Windows stubs
# a faked-Windows run can reach: reg and reg.exe, from reg_stub_make (testing/reg_stub.sh), so no such run reaches the real
# reg.exe (install.sh writes the user PATH through reg.exe on MINGW, decision install-sh-stays-off-windows, migration step 3).
#   cygpath       cygpath -w PATH prints the C:\ form of a POSIX path, as Git for Windows does.
make_uname_stub() {
  reg_stub_make "$1"
  printf '#!/bin/sh\necho %s\n' "$2" > "$1/uname"
  chmod +x "$1/uname"
  cat > "$1/cygpath" <<'STUB'
#!/bin/sh
[ "$1" = -w ] || exit 2
case "$2" in
  /[A-Za-z]/*)
    drive=${2#/}; drive=${drive%%/*}; rest=${2#/$drive}
    printf '%s:%s\n' "$(printf '%s' "$drive" | tr 'a-z' 'A-Z')" "$(printf '%s' "$rest" | tr '/' '\\')" ;;
  *) printf 'C:%s\n' "$(printf '%s' "$2" | tr '/' '\\')" ;;
esac
STUB
  chmod +x "$1/cygpath"
}

# Build the tarball once, from this repo's own tracked files, so the curl stub serves
# exactly what GitHub's archive/refs/heads/<ref>.tar.gz would serve: a top-level
# "claude-settings-main" directory holding every tracked file.
tarsrc="$work/tarsrc/claude-settings-main"; mkdir -p "$tarsrc"
# A copy with no .git (a source export, such as a red run's copy) has no ls-files list, so it walks the tree.
( cd "$REPO_ROOT" && if [ -e .git ]; then git ls-files -z; else find . -path ./.git -prune -o -type f -print0; fi ) \
  | tar -cf - --null -T - | tar -xf - -C "$tarsrc"
tar -czf "$work/repo.tar.gz" -C "$work/tarsrc" claude-settings-main

# Make a bare-bones fake checkout of the repo at $1, with CLAUDE.md/settings.json content
# of our choosing. $3, if given, is the origin URL (default: the legitimate https form);
# pass an adversarial or alternate-form origin to drive the origin-matching cases.
make_checkout() {
  dir="$1"
  md_body="$2"
  origin="${3:-https://github.com/swlshiv/claude-settings.git}"
  mkdir -p "$dir"
  cp "$REPO_ROOT/landed-dirs.txt" "$dir/landed-dirs.txt"
  for sub in $(landed_dirs); do mkdir -p "$dir/$sub"; done
  # -b master: init.defaultBranch=main (Xcode's git) would start the clone on main, which install.sh pins.
  ( cd "$dir" && git init -q -b master && git config user.email t@example.com && git config user.name t \
      && git remote add origin "$origin" )
  printf '%s\n' "$md_body" > "$dir/CLAUDE.md"
  printf '{}\n' > "$dir/settings.json"
  ( cd "$dir" && git add -A && git commit -q -m init )
}

# A curl stub for the fetch-fallback path: writes minimal fixtures instead of hitting
# GitHub. Installed at $1/curl.
# $2 = fail-tarball: the tarball URL exits 1, so a case can prove a path never fetched it. Every fetch
# that carries an output file is logged to $stub_bin/calls.
make_curl_stub() {
  stub_bin="$1"
  mkdir -p "$stub_bin"
  if [ "${2:-}" = fail-tarball ]; then : > "$stub_bin/fail-tarball"; fi
  # $work is captured at generation time (unquoted heredoc marker); everything else is
  # escaped so it stays a literal to be evaluated when the stub itself runs.
  cat > "$stub_bin/curl" <<EOF
#!/bin/sh
# usage: curl -fsSL <url> -o <out>
out=""
prev=""
for a in "\$@"; do
  if [ "\$prev" = "-o" ]; then out="\$a"; fi
  prev="\$a"
done
[ -n "\$out" ] || exit 1
printf '%s\n' "\$*" >> "$stub_bin/calls"
case "\$*" in
  *.tar.gz*) [ -e "$stub_bin/fail-tarball" ] && exit 1; cp "$work/repo.tar.gz" "\$out" ;;
  *CLAUDE.md*) printf '# fallback mirror CLAUDE.md\n' > "\$out" ;;
  *settings.json*) printf '{}\n' > "\$out" ;;
  *) printf '# stub\n' > "\$out" ;;
esac
exit 0
EOF
  chmod +x "$stub_bin/curl"
}

# ---- Case 1: piped cloud install, checkout present -> SRC is the checkout ----------------
case1() {
  name="case1: piped cloud install with checkout present uses the checkout"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/case1-checkout"
  make_checkout "$co" "# repo CLAUDE.md case1"

  # Simulate `curl ... | bash -s -- --cloud`: bash reads the script off its own stdin
  # (BASH_SOURCE[0] is then "-", never a real file), exactly like the piped install.
  # The checkout sits under $work, under TMPDIR where set; env -i drops TMPDIR, so the temp skip is off (see the tempskip cases).
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$co")" ]; then
    bad "$name" "pointer target [$pointer] != checkout [$co]"
  elif [ -d "$h/claude-settings" ]; then
    bad "$name" "$h/claude-settings was created; a mirror should not have been fetched"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- Case 2: piped cloud install, no checkout anywhere -> old fallback mirror -------------
case2() {
  name="case2: piped cloud install with no checkout fetches the fallback mirror"
  h=$(new_home); cfg="$h/.claude-cfg"; scratch="$work/case2-scratch"
  mkdir -p "$scratch"

  # Stub curl: instead of hitting GitHub, write minimal local fixtures.
  stub_bin="$work/case2-bin"
  make_curl_stub "$stub_bin"

  # Disable the bounded root search for this case: this container's own /home/user is a
  # real matching checkout, and without this override the search would find it instead
  # of exercising the fallback this case is about.
  out=$(cd "$scratch" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$scratch" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac
  expect="$h/claude-settings"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$expect")" ]; then
    bad "$name" "pointer target [$pointer] != fallback mirror [$expect]"
  elif [ ! -f "$expect/CLAUDE.md" ]; then
    bad "$name" "fallback mirror CLAUDE.md was not fetched"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- Case 3: local ./install.sh from a clone -> unchanged, SRC is the clone --------------
case3() {
  name="case3: local install.sh from a clone points the pointer at the pinned checkout <clone>-live"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/case3-checkout"
  make_checkout "$co" "# repo CLAUDE.md case3"
  git -C "$co" branch -q -M main
  cp "$INSTALL_SH" "$co/install.sh"

  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        bash ./install.sh 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$co-live")" ]; then
    bad "$name" "pointer target [$pointer] != pinned checkout [$co-live]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- Origin-matching cases: exact owner/name, not substring ------------------------------
# Each drives a piped cloud install with a checkout at the given origin, and asserts
# whether that checkout is accepted (SRC = checkout, no fetch) or rejected (falls through
# to the fetch-fallback mirror, curl stubbed so nothing hits the network).
origin_case() {
  case_name="$1"; origin_url="$2"; should_match="$3"   # should_match: yes|no
  alias_prefix="${4:-}"   # an alias origin: insteadOf in the checkout's own config maps this prefix onto https://github.com/

  h=$(new_home); cfg="$h/.claude-cfg"
  co="$work/origin-$(printf '%s' "$case_name" | tr -c 'a-zA-Z0-9' '-')-checkout"
  make_checkout "$co" "# origin case content" "$origin_url"
  if [ -n "$alias_prefix" ]; then git -C "$co" config "url.https://github.com/.insteadOf" "$alias_prefix"; fi

  stub_bin="$work/origin-$(printf '%s' "$case_name" | tr -c 'a-zA-Z0-9' '-')-bin"
  make_curl_stub "$stub_bin"

  # Same reason as case2: keep this container's real /home/user checkout out of the
  # rejection cases, so a wrongly-permissive origin match can't be masked by the search.
  # The temp skip is off too: env -i drops TMPDIR, and the checkout sits under $work, so the accepted rows need the skip off to be picked.
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac

  if [ $rc -ne 0 ]; then
    bad "$case_name" "install.sh exited $rc: $out"
  elif [ "$should_match" = "yes" ]; then
    if [ "$(normalize_path "$pointer")" = "$(normalize_path "$co")" ]; then ok "$case_name"; else
      bad "$case_name" "expected checkout accepted, pointer=[$pointer] checkout=[$co]"
    fi
  else
    if [ "$(normalize_path "$pointer")" = "$(normalize_path "$co")" ]; then
      bad "$case_name" "adversarial origin [$origin_url] was wrongly accepted as swlshiv/claude-settings"
    elif [ "$(normalize_path "$pointer")" = "$(normalize_path "$h/claude-settings")" ] && [ -f "$h/claude-settings/CLAUDE.md" ]; then
      ok "$case_name"
    else
      bad "$case_name" "expected fallback mirror, got pointer=[$pointer]"
    fi
  fi
  rm -rf "$h"
}

case_origins() {
  # REPO is swlshiv/claude-settings.
  origin_case "origin: old owner https with .git is refused"        "https://github.com/shivinate7/claude-settings.git" no
  origin_case "origin: old owner https without .git is refused"     "https://github.com/shivinate7/claude-settings"     no
  origin_case "origin: old owner ssh with .git is refused"          "git@github.com:shivinate7/claude-settings.git"     no
  origin_case "origin: old owner ssh without .git is refused"       "git@github.com:shivinate7/claude-settings"         no
  origin_case "origin: name-suffix-evil does not match" "https://github.com/shivinate7/claude-settings-evil.git" no
  origin_case "origin: owner-prefix-evil does not match" "https://github.com/evil-shivinate7/claude-settings.git" no
  origin_case "origin: owner-notshivinate7 does not match" "https://github.com/notshivinate7/claude-settings.git" no
  origin_case "origin: old owner ssh with explicit port is refused" "ssh://git@github.com:22/shivinate7/claude-settings.git" no
  origin_case "origin: wrong host (gitlab.com) does not match" "https://gitlab.com/shivinate7/claude-settings.git" no
  origin_case "origin: extra leading path segment does not match" "https://github.com/mirror/shivinate7/claude-settings.git" no
  origin_case "origin: bare path with no host does not match" "file:///local/shivinate7/claude-settings" no
  # The repo moved to the swlshiv org: its origins match in the same forms as the old owner's.
  origin_case "origin: swlshiv https with .git matches"        "https://github.com/swlshiv/claude-settings.git"   yes
  origin_case "origin: swlshiv https without .git matches"     "https://github.com/swlshiv/claude-settings"       yes
  origin_case "origin: swlshiv ssh with .git matches"          "git@github.com:swlshiv/claude-settings.git"       yes
  origin_case "origin: swlshiv ssh without .git matches"       "git@github.com:swlshiv/claude-settings"           yes
  origin_case "origin: swlshiv name-suffix-evil does not match" "https://github.com/swlshiv/claude-settings-evil.git" no
  origin_case "origin: swlshiv owner-prefix-evil does not match" "https://github.com/evil-swlshiv/claude-settings.git" no
  origin_case "origin: someoneelse owner does not match"      "https://github.com/someoneelse/claude-settings.git" no
}

# ---- origin_alias1: an alias origin (gh:) names the repo only through insteadOf: the match must read the rewritten URL ----
# The raw config value is gh:swlshiv/claude-settings.git. The row runs on its own, so a red run names this case.
origin_alias1() {
  origin_case "origin: gh: alias with insteadOf matches" "gh:swlshiv/claude-settings.git" yes gh:
}

# ---- Case 7: no $CLAUDE_PROJECT_DIR, cwd not the checkout -> bounded root search finds it --
case7() {
  name="case7: no CLAUDE_PROJECT_DIR, cwd elsewhere, checkout under \$HOME is still found"
  h=$(new_home); cfg="$h/.claude-cfg"
  co="$h/some-project-dir"     # one level under $HOME, as the bounded search expects
  make_checkout "$co" "# case7 content"
  notacheckout="$work/case7-elsewhere"; mkdir -p "$notacheckout"

  # Root list narrowed to the temp $h for this case, standing in for "$HOME": production
  # always includes $HOME itself, this just avoids also scanning the container's real
  # /home/user and /root (which would pass anyway, but would not prove this case's point).
  out=$(cd "$notacheckout" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$notacheckout" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" CLAUDE_SETTINGS_SEARCH_ROOTS="$h" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$co")" ]; then
    bad "$name" "pointer target [$pointer] != checkout [$co] (cwd-only detection would miss this)"
  elif [ -d "$h/claude-settings" ]; then
    bad "$name" "$h/claude-settings was created; a mirror should not have been fetched"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- Case 8: fallback mirror lands every tracked file under every landed directory, no hand list
# Guards against a hand-maintained per-file fetch list drifting behind git: every file
# `git ls-files` reports under a directory landed-dirs.txt names must land both in the fetched
# mirror ($h/claude-settings/<path>) and in the config dir land_dir() copies it into for cloud
# installs ($cfg/<path>, since --cloud always copies rather than symlinks). The directory list
# itself comes from landed-dirs.txt (see landed_dirs() above), not a hand-kept "hooks lint"
# pair here, so this case cannot go blind to a directory the manifest adds.
case8() {
  name="case8: fallback mirror lands every tracked file under every landed directory, subfolders included"
  h=$(new_home); cfg="$h/.claude-cfg"; scratch="$work/case8-scratch"
  mkdir -p "$scratch"

  stub_bin="$work/case8-bin"
  make_curl_stub "$stub_bin"

  out=$(cd "$scratch" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$scratch" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  missing=""
  # landed_dirs prints one directory per line; each becomes its own ls-files argument, so the split is meant.
  # shellcheck disable=SC2046
  for path in $(git -C "$REPO_ROOT" ls-files $(landed_dirs)); do
    [ -f "$h/claude-settings/$path" ] || missing="$missing mirror:$path"
    [ -f "$cfg/$path" ] || missing="$missing landed:$path"
  done

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ -n "$missing" ]; then
    bad "$name" "missing files:$missing"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- Pointer-as-candidate cases: an existing ~/.claude/CLAUDE.md pointer is tried first --
# Each case pre-seeds $cfg/CLAUDE.md with a pointer line before running install.sh, with
# cwd elsewhere and no CLAUDE_PROJECT_DIR, and (unless the case is specifically about
# depth) a root-scan list that cannot reach the pointer's target either, so only the
# pointer candidate itself can produce a match.
seed_pointer() {
  # $1 = cfg dir, $2 = the "@<path>" line's path half (already ~-form or absolute)
  mkdir -p "$1"
  printf '@%s/CLAUDE.md\n' "$2" > "$1/CLAUDE.md"
}

pointer_case1() {
  name="pointer1: pointer names a checkout two levels under \$HOME, root scan can't reach it"
  h=$(new_home); cfg="$h/.claude-cfg"
  co="$h/Developer/claude-settings"     # two levels deep, mirrors the owner's layout
  make_checkout "$co" "# pointer1 content"
  seed_pointer "$cfg" "$co"
  elsewhere="$work/pointer1-elsewhere"; mkdir -p "$elsewhere"
  stub_bin="$work/pointer1-bin"; make_curl_stub "$stub_bin"

  # CLAUDE_SETTINGS_SEARCH_ROOTS=$h only scans one level under $h ("Developer"), which
  # is not itself a git toplevel, so the bounded scan cannot find $co on its own here.
  out=$(cd "$elsewhere" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$elsewhere" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" CLAUDE_SETTINGS_SEARCH_ROOTS="$h" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$co")" ]; then
    bad "$name" "pointer target [$pointer] != checkout [$co] (root scan alone would miss this)"
  elif [ -d "$h/claude-settings" ]; then
    bad "$name" "$h/claude-settings was created; a mirror should not have been fetched"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

pointer_case2() {
  name="pointer2: pointer names a directory that does not exist, falls through to fallback"
  h=$(new_home); cfg="$h/.claude-cfg"
  seed_pointer "$cfg" "$h/no-such-checkout"
  elsewhere="$work/pointer2-elsewhere"; mkdir -p "$elsewhere"
  stub_bin="$work/pointer2-bin"; make_curl_stub "$stub_bin"

  out=$(cd "$elsewhere" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$elsewhere" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac
  expect="$h/claude-settings"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$expect")" ]; then
    bad "$name" "pointer target [$pointer] != fallback mirror [$expect]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

pointer_case3() {
  name="pointer3: pointer names a directory that is not a git checkout, falls through"
  h=$(new_home); cfg="$h/.claude-cfg"
  notgit="$h/not-a-checkout"; mkdir -p "$notgit"
  seed_pointer "$cfg" "$notgit"
  elsewhere="$work/pointer3-elsewhere"; mkdir -p "$elsewhere"
  stub_bin="$work/pointer3-bin"; make_curl_stub "$stub_bin"

  out=$(cd "$elsewhere" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$elsewhere" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac
  expect="$h/claude-settings"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$expect")" ]; then
    bad "$name" "pointer target [$pointer] != fallback mirror [$expect]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

pointer_case4() {
  name="pointer4: pointer names a checkout with a rejected origin, is not accepted"
  h=$(new_home); cfg="$h/.claude-cfg"
  co="$h/evil-checkout"
  make_checkout "$co" "# pointer4 content" "https://gitlab.com/shivinate7/claude-settings.git"
  seed_pointer "$cfg" "$co"
  elsewhere="$work/pointer4-elsewhere"; mkdir -p "$elsewhere"
  stub_bin="$work/pointer4-bin"; make_curl_stub "$stub_bin"

  out=$(cd "$elsewhere" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$elsewhere" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac
  expect="$h/claude-settings"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" = "$(normalize_path "$co")" ]; then
    bad "$name" "pointer to a rejected-origin checkout was wrongly accepted"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$expect")" ]; then
    bad "$name" "pointer target [$pointer] != fallback mirror [$expect]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

pointer_case5() {
  name="pointer5: no pointer file at all, cwd-based detection is unaffected"
  h=$(new_home); cfg="$h/.claude-cfg"
  co="$work/pointer5-checkout"
  make_checkout "$co" "# pointer5 content"
  # No seed_pointer call: $cfg does not exist yet, same as a first-ever install.

  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$co")" ]; then
    bad "$name" "pointer target [$pointer] != checkout [$co]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

pointer_case6() {
  name="pointer6: pointer line uses the ~/ form, expands and matches"
  h=$(new_home); cfg="$h/.claude-cfg"
  co="$h/Developer/claude-settings"
  make_checkout "$co" "# pointer6 content"
  # The pointer line must hold a literal "~/", so install.sh expands it; $HOME would test another form.
  # shellcheck disable=SC2088
  seed_pointer "$cfg" "~/Developer/claude-settings"
  elsewhere="$work/pointer6-elsewhere"; mkdir -p "$elsewhere"
  stub_bin="$work/pointer6-bin"; make_curl_stub "$stub_bin"

  out=$(cd "$elsewhere" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$elsewhere" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?

  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$co")" ]; then
    bad "$name" "pointer target [$pointer] != checkout [$co]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- tempskip cases: the source search skips a candidate under a temp folder or a scratchpad ---------
# CLAUDE_SETTINGS_TEMP_ROOTS (space-separated) replaces only the fixed roots (/tmp and the like) for one run; TMPDIR
# always counts. Each case names its own temp folder, since its fixtures sit under $work, and $work sits under TMPDIR
# where set. The scratchpad component rule does not depend on the list.

# under_root DIR ROOT: true when DIR's physical path sits under ROOT's. A case checks its fixture's place first.
under_root() { ur_d=$(realpwd "$1"); ur_r=$(realpwd "$2"); case "$ur_d" in "$ur_r"/*) return 0 ;; esac; return 1; }

# tempskip_fixed_clone NAME HOME WANT BIN SCRATCH: the last cloud install (rc, out) cloned the fixture at WANT
# into HOME's fixed clone path, and its pointer names that clone. SCRATCH, when set, is the one checkout that
# must not become the pointer target.
tempskip_fixed_clone() {
  tf_name="$1"; tf_h="$2"; tf_want="$3"; tf_bin="$4"; tf_scratch="$5"
  tf_co="$tf_h/claude-settings"
  tf_ptr=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$tf_h/.claude-cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$tf_ptr" in "~"/*) tf_ptr="$tf_h${tf_ptr#\~}";; esac
  if [ $rc -ne 0 ]; then
    bad "$tf_name" "install.sh exited $rc: $(install_problems)"
  elif grep -q 'tar\.gz' "$tf_bin/calls" 2>/dev/null; then
    bad "$tf_name" "install.sh fetched the tarball; the clone did not land at $tf_co"
  elif [ -n "$tf_scratch" ] && [ "$(normalize_path "$tf_ptr")" = "$(normalize_path "$tf_scratch")" ]; then
    bad "$tf_name" "scratch checkout [$tf_scratch] under the temp folder became the pointer target"
  elif [ "$(normalize_path "$tf_ptr")" != "$(normalize_path "$tf_co")" ]; then
    bad "$tf_name" "pointer target [$tf_ptr] != the fixed clone [$tf_co]"
  elif [ ! -d "$tf_co/.git" ]; then
    bad "$tf_name" "no clone at $tf_co/.git"
  elif [ "$(git -C "$tf_co" rev-parse HEAD)" != "$tf_want" ]; then
    bad "$tf_name" "clone HEAD is $(git -C "$tf_co" rev-parse HEAD), want the fixture main $tf_want"
  elif [ "$(git -C "$tf_co" config --get claude-settings.cloudMirror)" != true ]; then
    bad "$tf_name" "clone has no claude-settings.cloudMirror marker"
  else
    ok "$tf_name"
  fi
}

# tempskip_picked_case NAME HOME CO: the pointer names the checkout CO (a control).
tempskip_picked_case() {
  tp_name="$1"; tp_h="$2"; tp_co="$3"
  tp_ptr=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$tp_h/.claude-cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$tp_ptr" in "~"/*) tp_ptr="$tp_h${tp_ptr#\~}";; esac
  if [ $rc -ne 0 ]; then
    bad "$tp_name" "install.sh exited $rc: $(install_problems)"
  elif [ "$(normalize_path "$tp_ptr")" != "$(normalize_path "$tp_co")" ]; then
    bad "$tp_name" "pointer target [$tp_ptr] != checkout [$tp_co]: a clone outside the listed temp folder was skipped"
  else
    ok "$tp_name"
  fi
}

# tempskip_fallback_case NAME HOME CO: the pointer names the fallback mirror, and the checkout CO was not the source.
tempskip_fallback_case() {
  tb_name="$1"; tb_h="$2"; tb_co="$3"
  tb_ptr=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$tb_h/.claude-cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$tb_ptr" in "~"/*) tb_ptr="$tb_h${tb_ptr#\~}";; esac
  tb_expect="$tb_h/claude-settings"
  if [ $rc -ne 0 ]; then
    bad "$tb_name" "install.sh exited $rc: $(install_problems)"
  elif [ "$(normalize_path "$tb_ptr")" = "$(normalize_path "$tb_co")" ]; then
    bad "$tb_name" "checkout [$tb_co] was taken as the source, not skipped"
  elif [ "$(normalize_path "$tb_ptr")" != "$(normalize_path "$tb_expect")" ]; then
    bad "$tb_name" "pointer target [$tb_ptr] != fallback mirror [$tb_expect]"
  else
    ok "$tb_name"
  fi
}

# ---- tempskip_a: a pointer at a clone under a scratchpad folder is ignored, and the skip logs one line ----
tempskip_a() {
  name="tempskip_a: a pointer at a clone under a scratchpad folder is ignored, and the skip logs one line"
  h=$(new_home); cfg="$h/.claude-cfg"
  co="$work/a-clone/scratchpad/claude-settings"   # no listed temp folder holds it: only the scratchpad component can skip it
  make_checkout "$co" "# tempskip_a content"
  seed_pointer "$cfg" "$co"
  cwd="$work/cwd-a"; mkdir -p "$cwd" "$work/tr-a"
  stub_bin="$work/bin-a"; make_curl_stub "$stub_bin"
  case "/$(realpwd "$co")/" in */scratchpad/*) ;; *) bad "$name" "fixture $co has no scratchpad component"; rm -rf "$h"; return ;; esac
  cloud_install "$h" "$cwd" "$stub_bin" "" CLAUDE_SETTINGS_TEMP_ROOTS="$work/tr-a"
  if [ $rc -eq 0 ]; then
    # The skip names the clone it skipped: exactly one line of the run's output, under either spelling of its path.
    named=$(printf '%s\n' "$out" | grep -c -F -e "$co" -e "$(realpwd "$co")")
    if [ "$named" != 1 ]; then bad "$name" "the scratchpad skip logged $named line(s) naming $co, want one"; rm -rf "$h"; return; fi
  fi
  tempskip_fallback_case "$name" "$h" "$co"
  rm -rf "$h"
}

# ---- tempskip_b: a clone at PWD under a temp folder is not picked -------------------------------
tempskip_b() {
  name="tempskip_b: a clone at PWD under a temp folder is not picked"
  h=$(new_home); tr="$work/tr-b"; co="$tr/pwd-clone"; mkdir -p "$tr"
  make_checkout "$co" "# tempskip_b content"
  stub_bin="$work/bin-b"; make_curl_stub "$stub_bin"
  if ! under_root "$co" "$tr"; then bad "$name" "fixture $co is not under the temp folder $tr"; rm -rf "$h"; return; fi
  cloud_install "$h" "$co" "$stub_bin" "" CLAUDE_SETTINGS_TEMP_ROOTS="$tr" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root"
  tempskip_fallback_case "$name" "$h" "$co"
  rm -rf "$h"
}

# ---- tempskip_c: a clone one level under a search root in a temp folder is not picked ------------
tempskip_c() {
  name="tempskip_c: a clone one level under a search root in a temp folder is not picked"
  h=$(new_home); tr="$work/tr-c"; root="$tr/search"; co="$root/clone"; mkdir -p "$root"
  make_checkout "$co" "# tempskip_c content"
  cwd="$work/cwd-c"; mkdir -p "$cwd"
  stub_bin="$work/bin-c"; make_curl_stub "$stub_bin"
  if ! under_root "$co" "$tr"; then bad "$name" "fixture $co is not under the temp folder $tr"; rm -rf "$h"; return; fi
  cloud_install "$h" "$cwd" "$stub_bin" "" CLAUDE_SETTINGS_TEMP_ROOTS="$tr" CLAUDE_SETTINGS_SEARCH_ROOTS="$root"
  tempskip_fallback_case "$name" "$h" "$co"
  rm -rf "$h"
}

# ---- tempskip_d1, tempskip_d2: controls, a clone outside the listed temp folder is still picked ---
tempskip_d1() {
  name="tempskip_d1: control, a clone at PWD outside the listed temp folder is still picked"
  h=$(new_home); tr="$work/tr-d1"; co="$work/d1/pwd-clone"; mkdir -p "$tr"
  make_checkout "$co" "# tempskip_d1 content"
  stub_bin="$work/bin-d1"; make_curl_stub "$stub_bin"
  cloud_install "$h" "$co" "$stub_bin" "" CLAUDE_SETTINGS_TEMP_ROOTS="$tr" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root"
  tempskip_picked_case "$name" "$h" "$co"
  rm -rf "$h"
}

tempskip_d2() {
  name="tempskip_d2: control, a clone one level under a search root outside the listed temp folder is still picked"
  h=$(new_home); tr="$work/tr-d2"; root="$work/d2/search"; co="$root/clone"; mkdir -p "$tr" "$root"
  make_checkout "$co" "# tempskip_d2 content"
  cwd="$work/cwd-d2"; mkdir -p "$cwd"
  stub_bin="$work/bin-d2"; make_curl_stub "$stub_bin"
  cloud_install "$h" "$cwd" "$stub_bin" "" CLAUDE_SETTINGS_TEMP_ROOTS="$tr" CLAUDE_SETTINGS_SEARCH_ROOTS="$root"
  tempskip_picked_case "$name" "$h" "$co"
  rm -rf "$h"
}

# ---- tempskip_p3: PWD and TMPDIR under a temp folder, a scratch checkout there, no eligible source ----
tempskip_p3() {
  name="tempskip_p3: PWD and TMPDIR under a temp folder with no eligible source: the clone lands at the fixed path"
  h=$(new_home); fx="$work/p3-fx"; tr="$work/tr-p3"; scratch="$tr/scratch"; mkdir -p "$tr"
  make_github_fixture "$fx"; want=$(fixture_sha "$fx")
  write_redirect "$h" "$fx/bare.git"
  make_checkout "$scratch" "# tempskip_p3 scratch checkout"
  stub_bin="$work/bin-p3"; make_curl_stub "$stub_bin" fail-tarball
  if ! under_root "$scratch" "$tr"; then bad "$name" "fixture $scratch is not under the temp folder $tr"; rm -rf "$h"; return; fi
  cloud_install "$h" "$scratch" "$stub_bin" "" TMPDIR="$tr" CLAUDE_SETTINGS_TEMP_ROOTS="$tr" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root"
  tempskip_fixed_clone "$name" "$h" "$want" "$stub_bin" "$scratch"
  rm -rf "$h"
}

# ---- tempskip_p3c: control, the same temp PWD and TMPDIR with no checkout there lands the clone at the fixed path ----
tempskip_p3c() {
  name="tempskip_p3c: control, PWD and TMPDIR under a temp folder with no checkout there: the clone lands at the fixed path"
  h=$(new_home); fx="$work/p3c-fx"; tr="$work/tr-p3c"; cwd="$tr/cwd"; mkdir -p "$cwd"
  make_github_fixture "$fx"; want=$(fixture_sha "$fx")
  write_redirect "$h" "$fx/bare.git"
  stub_bin="$work/bin-p3c"; make_curl_stub "$stub_bin" fail-tarball
  cloud_install "$h" "$cwd" "$stub_bin" "" TMPDIR="$tr" CLAUDE_SETTINGS_TEMP_ROOTS="$tr" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root"
  tempskip_fixed_clone "$name" "$h" "$want" "$stub_bin" ""
  rm -rf "$h"
}

# ---- tempskip_local1: pin, a local curl-piped install (no --cloud) skips a temp clone at PWD ---------
# The skip is kept on purpose, so this case pins it: removing the skip fails the case. Its red is a mutant run.
tempskip_local1() {
  name="tempskip_local1: pin, a local curl-piped install skips a clone at PWD under a temp folder and takes the fallback"
  h=$(new_home); tr="$work/tr-local1"; co="$tr/pwd-clone"; mkdir -p "$tr"
  make_checkout "$co" "# tempskip_local1 content"
  stub_bin="$work/bin-local1"; make_curl_stub "$stub_bin"
  if ! under_root "$co" "$tr"; then bad "$name" "fixture $co is not under the temp folder $tr"; rm -rf "$h"; return; fi
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" \
        GIT_CEILING_DIRECTORIES="$co" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_TEMP_ROOTS="$tr" CLAUDE_SETTINGS_REF=main bash -s < "$INSTALL_SH" 2>&1)
  rc=$?
  tempskip_fallback_case "$name" "$h" "$co"
  rm -rf "$h"
}

# ---- tempskip_space1: TMPDIR with a space: a clone at PWD under that folder is skipped as a temp clone ----
# The temp-roots override stays at cloud_install's default, so TMPDIR is the only root that can skip the clone. under_temp
# must read TMPDIR as one path: a space in it may not split it into two roots.
tempskip_space1() {
  name="tempskip_space1: TMPDIR with a space: a clone at PWD under that folder is skipped as a temp clone"
  h=$(new_home); tr="$work/tr space"; co="$tr/pwd-clone"; mkdir -p "$tr"
  make_checkout "$co" "# tempskip_space1 content"
  stub_bin="$work/bin-space1"; make_curl_stub "$stub_bin"
  if ! under_root "$co" "$tr"; then bad "$name" "fixture $co is not under the temp folder $tr"; rm -rf "$h"; return; fi
  cloud_install "$h" "$co" "$stub_bin" "" TMPDIR="$tr" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root"
  tempskip_fallback_case "$name" "$h" "$co"
  rm -rf "$h"
}

# ---- tempskip_space_ctl1: control, the same clone under a folder with a space and no TMPDIR is picked ----
# It shows the space alone does not hide a clone at PWD, so tempskip_space1 passes only through the TMPDIR skip.
tempskip_space_ctl1() {
  name="tempskip_space_ctl1: control, a clone at PWD under a folder with a space and no TMPDIR is picked"
  h=$(new_home); ctl="$work/ctl space"; co="$ctl/pwd-clone"; mkdir -p "$ctl"
  make_checkout "$co" "# tempskip_space_ctl1 content"
  stub_bin="$work/bin-space-ctl1"; make_curl_stub "$stub_bin"
  if ! under_root "$co" "$ctl"; then bad "$name" "fixture $co is not under the folder $ctl"; rm -rf "$h"; return; fi
  cloud_install "$h" "$co" "$stub_bin" "" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root"
  tempskip_picked_case "$name" "$h" "$co"
  rm -rf "$h"
}

# ---- swapkill1: a run killed between the two swap moves leaves an old copy, and the next run sweeps it ----
# clone_mirror moves the old mirror aside, then the new clone in. The kill lands on that second move, so the
# old copy is left at claude-settings.old.<pid>, and no later run removes it.
swapkill1() {
  name="swapkill1: a run killed between the two swap moves leaves an old copy, and the next run sweeps it"
  h=$(new_home); fx="$work/swapkill1-fx"; cwd="$work/swapkill1-cwd"; mkdir -p "$cwd"
  make_github_fixture "$fx"
  write_redirect "$h" "$fx/bare.git"
  # An old copy with no .git: the swap is taken only for a folder like this, and moves it aside before the clone goes in.
  mkdir -p "$h/claude-settings"; printf 'old copy\n' > "$h/claude-settings/OLD-COPY.txt"
  stub_bin="$work/bin-swapkill1"; make_curl_stub "$stub_bin"
  real_mv=$(command -v mv)
  cat > "$stub_bin/mv" <<EOF
#!/bin/sh
case "\$1" in
  *claude-settings.clone.*) : > "$stub_bin/swap-reached"; kill -9 "\$PPID"; exit 1 ;;
esac
exec "$real_mv" "\$@"
EOF
  chmod +x "$stub_bin/mv"
  cloud_install "$h" "$cwd" "$stub_bin" ""   # the killed run
  if [ ! -e "$stub_bin/swap-reached" ]; then
    bad "$name" "the killed run never reached the swap, so the case cannot test it"; rm -rf "$h"; return
  fi
  if ! ls -d "$h"/claude-settings.old.* >/dev/null 2>&1; then
    bad "$name" "the killed run left no old copy at claude-settings.old.*, so there is nothing to sweep"; rm -rf "$h"; return
  fi
  # The killed run also leaves its install lock, and the next run would wait on that lock for 60 s and exit 1 before
  # it reaches the sweep's result. The lock is removed here, so this case tests the sweep and the swap alone.
  lock="$h/.claude-cfg/.claude-settings-install.lock"
  if [ ! -e "$lock" ]; then
    bad "$name" "the killed run left no install lock at $lock, so the next run would not be the one this case tests"; rm -rf "$h"; return
  fi
  touch -t 202001010000 "$h"/claude-settings.old.*   # old enough for any sweep's age cut
  rm -f "$stub_bin/mv" "$lock"
  cloud_install "$h" "$cwd" "$stub_bin" ""   # the next run: it must sweep the old copy and exit 0
  left=$(ls -d "$h"/claude-settings.old.* 2>/dev/null)
  if [ "$rc" -ne 0 ]; then bad "$name" "the next run exited $rc, want 0: $(install_problems)"
  elif [ -n "$left" ]; then bad "$name" "a later run left an old copy behind: $left"
  else ok "$name"; fi
  rm -rf "$h"
}

# ---- clock and cap stubs: the cloud budget cases (cloud_tarball_cap1, cloud_tarball_floor1) ----------------
# make_clock_bin DIR K: a date stub in DIR. Its `+%s` answers are a synthetic clock: the first is the real now, and each
# later one is K seconds after it, so cloud_left (install.sh) reads exactly K seconds spent. Every other format goes to
# the real date, by the absolute path taken here.
make_clock_bin() {
  mcb_bin="$1"; mcb_k="$2"; mkdir -p "$mcb_bin"
  mcb_real=$(command -v date)
  cat > "$mcb_bin/date" <<EOF
#!/bin/sh
if [ "\$*" = "+%s" ]; then
  if [ -e "$mcb_bin/clock" ]; then echo \$((\$(cat "$mcb_bin/clock") + $mcb_k))
  else "$mcb_real" +%s > "$mcb_bin/clock"; cat "$mcb_bin/clock"; fi
  exit 0
fi
exec "$mcb_real" "\$@"
EOF
  chmod +x "$mcb_bin/date"
}
# cap_curl_stub DIR: the curl stub of the cap cases, in DIR (its curl moves to curl-base). A tarball fetch sets
# tarball-reached and writes the value after --max-time or -m to max-time, or none when the fetch has no cap. A fetch
# with a cap exits 28 (timed out at once); a fetch with no cap exits 1, so no case waits on a hang.
cap_curl_stub() {
  ccs_bin="$1"
  mv "$ccs_bin/curl" "$ccs_bin/curl-base"
  cat > "$ccs_bin/curl" <<EOF
#!/bin/sh
case "\$*" in
  *.tar.gz*)
    : > "$ccs_bin/tarball-reached"
    ccs_cap=none; ccs_prev=""
    for ccs_a in "\$@"; do
      if [ "\$ccs_prev" = "--max-time" ] || [ "\$ccs_prev" = "-m" ]; then ccs_cap="\$ccs_a"; fi
      ccs_prev="\$ccs_a"
    done
    echo "\$ccs_cap" > "$ccs_bin/max-time"
    [ "\$ccs_cap" = none ] && exit 1
    exit 28 ;;
esac
exec "$ccs_bin/curl-base" "\$@"
EOF
  chmod +x "$ccs_bin/curl"
}
# cap_stub_bin DIR K: the stub folder of a cap case: the curl stubs of make_curl_stub and cap_curl_stub, and a clock
# with K seconds spent (make_clock_bin).
cap_stub_bin() {
  make_curl_stub "$1"
  cap_curl_stub "$1"
  make_clock_bin "$1" "$2"
}

# ---- cloud_tarball_cap1: a tarball fetch gets a cap no larger than the budget left, and the install ends with it ----
# The clock makes 12 s of the 50 s budget spent, so 38 s are left when the fetch starts: the fetch's cap must be 1 to 38.
# The install runs under $TMO, the suite's hang guard (150 s; none on a leg with no timeout(1)). Its cap sits well above
# a run that ends in seconds, and a loop that counts polls would not measure seconds on a slow machine.
cloud_tarball_cap1() {
  name="cloud_tarball_cap1: a tarball fetch gets a cap no larger than the budget left, and the install ends with it"
  h=$(new_home); cwd="$work/cap1-cwd"; mkdir -p "$cwd"
  stub_bin="$work/bin-cap1"; cap_stub_bin "$stub_bin" 12
  ( cd "$cwd" && exec $TMO env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" \
      CLAUDE_SETTINGS_REF=main GIT_CEILING_DIRECTORIES="$cwd" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
      CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" bash -s -- --cloud < "$INSTALL_SH" > "$work/cap1.log" 2>&1 ) &
  ci_pid=$!
  wait "$ci_pid"; ci_rc=$?
  c1_cap=$(cat "$stub_bin/max-time" 2>/dev/null)
  if [ ! -e "$stub_bin/tarball-reached" ]; then
    bad "$name" "the install never fetched the tarball, so the case cannot test the cap"
  elif [ -z "$c1_cap" ] || [ "$c1_cap" = none ]; then
    bad "$name" "the tarball fetch had no --max-time, so it has no cap"
  elif ! { [ "$c1_cap" -ge 1 ] && [ "$c1_cap" -le 38 ]; } 2>/dev/null; then
    bad "$name" "the tarball fetch's cap is [$c1_cap], want a number from 1 to 38: the 50 s budget less the 12 s spent"
  elif [ "$ci_rc" = 124 ]; then
    bad "$name" "install.sh was still running at the hang guard's cap with the tarball fetch hung: the fetch has no cap"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- cloud_tarball_floor1: a tarball fetch with under 5 s of the cloud budget left is not attempted ----------
# The control spends 45 s of the budget, so 5 s are left: the fetch is attempted with a cap of 5. The case spends 46 s,
# so 4 s are left: the fetch is refused before curl runs, and the install logs that it could not fetch.
cloud_tarball_floor1() {
  name="cloud_tarball_floor1: a tarball fetch with under 5 s of the cloud budget left is not attempted"
  cwd="$work/floor1-cwd"; mkdir -p "$cwd"
  ctl_bin="$work/bin-floor1-ctl"; cap_stub_bin "$ctl_bin" 45
  h=$(new_home); cloud_install "$h" "$cwd" "$ctl_bin" ""
  ctl_cap=$(cat "$ctl_bin/max-time" 2>/dev/null)
  rm -rf "$h"
  if [ ! -e "$ctl_bin/tarball-reached" ] || [ "$ctl_cap" != 5 ]; then
    bad "$name" "scope: the control with 5 s left did not fetch the tarball with a cap of 5 (cap [$ctl_cap]), so the case cannot test the floor"
    return
  fi
  bin="$work/bin-floor1"; cap_stub_bin "$bin" 46
  h=$(new_home); cloud_install "$h" "$cwd" "$bin" ""
  if [ -e "$bin/tarball-reached" ]; then
    bad "$name" "the tarball fetch ran with 4 s of the budget left, cap [$(cat "$bin/max-time")]: the 5 s floor is not enforced"
  elif ! printf '%s\n' "$out" | grep -q 'could not fetch'; then
    bad "$name" "the install did not log that it could not fetch the tarball: $(install_problems)"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- tarball_prune1: a tarball install after main drops a file removes the landed copy -----------------
# Run 1 serves a tarball that ships hooks/retired-hook.sh and lands it. Run 2 serves main, which no longer ships it.
tarball_prune1() {
  name="tarball_prune1: a tarball install after main drops a file removes the landed copy"
  h=$(new_home); cwd="$work/prune1-cwd"; mkdir -p "$cwd"
  stub_bin="$work/bin-prune1"; make_curl_stub "$stub_bin"
  mv "$stub_bin/curl" "$stub_bin/curl-base"
  rm -rf "$work/prune1-t1"; mkdir -p "$work/prune1-t1"
  cp -R "$tarsrc" "$work/prune1-t1/"
  printf 'retired\n' > "$work/prune1-t1/claude-settings-main/hooks/retired-hook.sh"
  tar -czf "$stub_bin/serve.tar.gz" -C "$work/prune1-t1" claude-settings-main
  cat > "$stub_bin/curl" <<EOF
#!/bin/sh
case "\$*" in
  *.tar.gz*)
    out=""; prev=""
    for a in "\$@"; do if [ "\$prev" = "-o" ]; then out="\$a"; fi; prev="\$a"; done
    cp "$stub_bin/serve.tar.gz" "\$out" || exit 1; exit 0 ;;
esac
exec "$stub_bin/curl-base" "\$@"
EOF
  chmod +x "$stub_bin/curl"
  cloud_install "$h" "$cwd" "$stub_bin" ""
  landed="$h/.claude-cfg/hooks/retired-hook.sh"
  if [ $rc -ne 0 ] || { [ ! -e "$landed" ] && [ ! -L "$landed" ]; }; then
    bad "$name" "run 1 did not land hooks/retired-hook.sh (rc $rc): $(install_problems)"; rm -rf "$h"; return
  fi
  # An own file in the checkout, beside the shipped hooks and outside the tarball record: run 2 must keep it.
  own="$h/claude-settings/hooks/own-hook.sh"; printf 'mine\n' > "$own"
  record="$h/.claude-cfg/backups/tarball-files.txt"
  if [ ! -f "$record" ] || grep -qx 'hooks/own-hook.sh' "$record"; then
    bad "$name" "scope: run 1 did not write the tarball record without the own file: $record"; rm -rf "$h"; return
  fi
  cp "$work/repo.tar.gz" "$stub_bin/serve.tar.gz"
  cloud_install "$h" "$cwd" "$stub_bin" ""
  if [ $rc -ne 0 ]; then
    bad "$name" "run 2 exited $rc: $(install_problems)"
  elif [ -e "$landed" ] || [ -L "$landed" ]; then
    bad "$name" "main no longer ships hooks/retired-hook.sh, yet its landed copy is still there after a tarball install"
  elif [ ! -f "$own" ]; then
    bad "$name" "run 2 removed an own file the tarball never shipped: $own"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- Case 4/5/6: session_start.sh divergence check ----------------------------------------
case4() {
  name="case4: session_start.sh with pointer == checkout prints no extra line"
  co="$work/case4-checkout"; cfg="$work/case4-cfg"
  make_checkout "$co" "# same content"
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$co" > "$cfg/CLAUDE.md"

  out=$(cd "$co" && CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/c4err")
  rc=$?
  errsize=$(wc -c < "$work/c4err" | tr -d '[:space:]'); rm -f "$work/c4err"
  lines=$(printf '%s\n' "$out" | grep -c 'differ from this checkout')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$lines" != "0" ]; then
    bad "$name" "unexpected divergence line: $out"
  else
    ok "$name"
  fi
}

case5() {
  name="case5: two clones of one origin, differing CLAUDE.md, prints exactly one line"
  co="$work/case5-checkout"; other="$work/case5-other"; cfg="$work/case5-cfg"
  # Both trees are real clones of the same origin URL (make_checkout's default), so the
  # fix's same-repository check passes and the raw content differs, so the line must print.
  make_checkout "$co" "# checkout content, v1"
  make_checkout "$other" "# global content, different"
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$other" > "$cfg/CLAUDE.md"

  out=$(cd "$co" && CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/c5err")
  rc=$?
  errsize=$(wc -c < "$work/c5err" | tr -d '[:space:]'); rm -f "$work/c5err"
  lines=$(printf '%s\n' "$out" | grep -c 'differ from this checkout')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$lines" != "1" ]; then
    bad "$name" "expected exactly 1 divergence line, got $lines: $out"
  else
    ok "$name"
  fi
}

case6() {
  name="case6: session_start.sh outside a git tree prints only the own-session line, exit 0"
  outside="$work/case6-not-a-repo"; cfg="$work/case6-cfg"
  mkdir -p "$outside" "$cfg"
  printf '@%s/CLAUDE.md\n' "$work/case6-checkout" > "$cfg/CLAUDE.md"

  # CLAUDE_CODE_REMOTE and CLAUDE_CODE_REMOTE_SESSION_ID unset: a cloud session prints its session-tier line by design.
  out=$(cd "$outside" && CLAUDE_CONFIG_DIR="$cfg" GIT_CEILING_DIRECTORIES="$outside" \
        env -u CLAUDE_CODE_REMOTE -u CLAUDE_CODE_REMOTE_SESSION_ID sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/c6err")
  rc=$?
  errsize=$(wc -c < "$work/c6err" | tr -d '[:space:]'); rm -f "$work/c6err"

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$(printf '%s\n' "$out" | wc -l | tr -d '[:space:]')" != 1 ] || [ "${out#your own session: }" = "$out" ]; then
    # decision session-self-line: every session gets that line.
    bad "$name" "unexpected output: $out"
  else
    ok "$name"
  fi
}

case9() {
  name="case9: unrelated repo with its own CLAUDE.md stays silent (the banchi repro)"
  co="$work/case9-checkout"; pointer_co="$work/case9-pointer-checkout"; cfg="$work/case9-cfg"
  # $co is its own repo, a different origin than the pointer target, with its own,
  # differing CLAUDE.md. banchi is not a claude-settings clone.
  make_checkout "$co" "# unrelated repo content" "https://github.com/someone/banchi.git"
  make_checkout "$pointer_co" "# global content, different"
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$pointer_co" > "$cfg/CLAUDE.md"

  out=$(cd "$co" && CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/c9err")
  rc=$?
  errsize=$(wc -c < "$work/c9err" | tr -d '[:space:]'); rm -f "$work/c9err"
  lines=$(printf '%s\n' "$out" | grep -c 'differ from this checkout')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$lines" != "0" ]; then
    bad "$name" "unrelated repo wrongly printed a divergence line: $out"
  else
    ok "$name"
  fi
}

case10() {
  name="case10: an unreadable pointer remote stays silent"
  co="$work/case10-checkout"; pointer_co="$work/case10-pointer-notgit"; cfg="$work/case10-cfg"
  make_checkout "$co" "# checkout content"
  # Pointer target exists and has a CLAUDE.md, but is not a git repo at all, so
  # `git remote get-url origin` fails there. The read failure must stay silent, never print.
  mkdir -p "$pointer_co"
  printf '# global content, different\n' > "$pointer_co/CLAUDE.md"
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$pointer_co" > "$cfg/CLAUDE.md"

  out=$(cd "$co" && CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/c10err")
  rc=$?
  errsize=$(wc -c < "$work/c10err" | tr -d '[:space:]'); rm -f "$work/c10err"
  lines=$(printf '%s\n' "$out" | grep -c 'differ from this checkout')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$lines" != "0" ]; then
    bad "$name" "unreadable remote wrongly printed a divergence line: $out"
  else
    ok "$name"
  fi
}

# ---- land_dir prune cases: local mode removes an entry only for a file that is both ------
# a symlink land_dir made and points at a source file that is now gone. Each case runs
# install.sh (copied into the checkout, local mode, no --cloud) against a real checkout so
# git tracking is never a variable: local mode reads SCRIPT_DIR/CLAUDE.md and
# SCRIPT_DIR/settings.json directly, the same detection case3 exercises, with no git
# requirement on the files under hooks/.
run_local_install() {
  # $1 = checkout dir, $2 = HOME, $3 = CLAUDE_CONFIG_DIR, $4 = optional dir of stubs put first on PATH
  ( cd "$1" && env -i "$REG_STUB_ENV" PATH="${4:+$4:}$PATH" HOME="$2" CLAUDE_CONFIG_DIR="$3" bash ./install.sh 2>&1 )
}

prune_case1() {
  name="prune1: source file removed leaves no destination entry"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/prune1-checkout"
  retired_checkout "$co" prune1
  printf '#!/bin/sh\necho hi\n' > "$co/hooks/temp_hook.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  rm -f "$co/hooks/temp_hook.sh"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -e "$cfg/hooks/temp_hook.sh" ] || [ -L "$cfg/hooks/temp_hook.sh" ]; then
    bad "$name" "stale entry $cfg/hooks/temp_hook.sh survived the second install"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

prune_case2() {
  name="prune2: hand-placed regular file in config dir survives prune"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/prune2-checkout"
  make_checkout "$co" "# prune2 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg/hooks"
  printf 'a person wrote this by hand\n' > "$cfg/hooks/manual.sh"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  content=$(cat "$cfg/hooks/manual.sh" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ ! -f "$cfg/hooks/manual.sh" ] || [ -L "$cfg/hooks/manual.sh" ]; then
    bad "$name" "manual.sh is gone or was replaced by a symlink"
  elif [ "$content" != "a person wrote this by hand" ]; then
    bad "$name" "manual.sh content changed: $content"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

prune_case3() {
  name="prune3: symlink pointing outside \$SRC/\$sub survives prune"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/prune3-checkout"
  make_checkout "$co" "# prune3 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg/hooks"
  outside_target="$work/prune3-outside-target.sh"
  printf 'not from this checkout\n' > "$outside_target"
  ln -sfn "$outside_target" "$cfg/hooks/external.sh"
  # The pointed-to file then disappears too, so the only thing distinguishing this link
  # from a stale one land_dir made is where it points, not whether that target exists.
  rm -f "$outside_target"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ ! -L "$cfg/hooks/external.sh" ]; then
    bad "$name" "external.sh was removed or replaced"
  elif [ "$(readlink "$cfg/hooks/external.sh")" != "$outside_target" ]; then
    bad "$name" "external.sh target changed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

prune_case4() {
  name="prune4: a .bak.* file land_dir created survives prune"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/prune4-checkout"
  make_checkout "$co" "# prune4 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf '#!/bin/sh\necho new\n' > "$co/hooks/foo.sh"
  mkdir -p "$cfg/hooks"
  printf 'old hand-placed content\n' > "$cfg/hooks/foo.sh"

  # First install: foo.sh in the config dir is a regular file, not land_dir's own symlink,
  # so land_dir backs it up to foo.sh.bak.<timestamp> before linking. That backup is the
  # thing this case protects.
  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  bak=$(ls "$cfg/hooks/"foo.sh.bak.* 2>/dev/null | head -n1)

  rm -f "$co/hooks/foo.sh"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -z "$bak" ]; then
    bad "$name" "no .bak.* file was created by the first install"
  elif [ ! -f "$bak" ]; then
    bad "$name" "$bak was removed by the second install"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

prune_case5() {
  name="prune5: source file still present keeps its link, and it still resolves"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/prune5-checkout"
  make_checkout "$co" "# prune5 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf '#!/bin/sh\necho keep\n' > "$co/hooks/keep.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ ! -L "$cfg/hooks/keep.sh" ]; then
    bad "$name" "keep.sh is not a symlink"
  elif [ "$(cat "$cfg/hooks/keep.sh" 2>/dev/null)" != "$(printf '#!/bin/sh\necho keep')" ]; then
    bad "$name" "keep.sh does not resolve to the source content"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

prune_case6() {
  name="prune6: cloud mode prunes a recorded copy whose source is gone"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/prune6-checkout"
  retired_checkout "$co" prune6
  printf '#!/bin/sh\necho cloud\n' > "$co/hooks/cloud_hook.sh"

  out1=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        bash ./install.sh --cloud 2>&1); rc1=$?
  rm -f "$co/hooks/cloud_hook.sh"
  out2=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        bash ./install.sh --cloud 2>&1); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -e "$cfg/hooks/cloud_hook.sh" ] || [ -L "$cfg/hooks/cloud_hook.sh" ]; then
    bad "$name" "cloud_hook.sh survived the second cloud run; run 1 recorded it and its source is gone"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- retired files: a file main stopped shipping is removed; an owner's file is never touched ----
# The manifest is $CLAUDE_DIR/backups/install-manifest.txt. A file is shipped when git lists it under
# $SRC. An untracked file that no ignore rule covers still lands, so a retired local file must also be
# ignored (retired_untrack). A dangling link is already pruned today. A retired cloud copy takes a plain `git rm`.
retired_commit() { ( cd "$1" && git add -A && git commit -q -m "$2" ); }

# Retire tracked file $2 of checkout $1 the way the incident looks: git stops tracking it, an ignore
# rule keeps it on disk, and the link into it does not dangle.
retired_untrack() {
  printf '%s\n' "$2" >> "$1/.gitignore"
  git -C "$1" rm -q --cached -- "$2" && git -C "$1" add .gitignore && git -C "$1" commit -q -m "retire $2"
}

# A checkout with the files every retired case keeps: one hook and one skill, both shipped, so no
# landed folder is ever empty. $1 is the checkout, $2 names the case in its commit message.
retired_checkout() {
  make_checkout "$1" "# $2 content"
  cp "$INSTALL_SH" "$1/install.sh"
  printf '#!/bin/sh\necho keep\n' > "$1/hooks/keep_hook.sh"
  mkdir -p "$1/skills/keep-skill"
  printf 'keep\n' > "$1/skills/keep-skill/SKILL.md"
  retired_commit "$1" "$2 base"
}

# One install of checkout $1 into home $2, config dir $3. $4 is local or cloud. Prints its output.
retired_run() {
  if [ "$4" = cloud ]; then
    ( cd "$1" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$2" CLAUDE_CONFIG_DIR="$3" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" bash ./install.sh --cloud 2>&1 )
  else
    run_local_install "$1" "$2" "$3"
  fi
}

# retired-files.txt at the checkout root, one argument per line, committed.
retired_list() {
  co="$1"; shift
  printf '%s\n' "$@" > "$co/retired-files.txt"
  retired_commit "$co" "retired list"
}

retired_case1() {
  name="retired1: a link to a file main stopped tracking is removed on the next local run"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired1-checkout"
  retired_checkout "$co" retired1
  printf '#!/bin/sh\necho retired\n' > "$co/hooks/retired_hook.sh"
  retired_commit "$co" "ship retired_hook"
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  recorded=$(grep -c '^hooks/retired_hook.sh' "$cfg/backups/install-manifest.txt" 2>/dev/null)
  retired_untrack "$co" hooks/retired_hook.sh
  out2=$(retired_run "$co" "$h" "$cfg" local); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -e "$cfg/hooks/retired_hook.sh" ] || [ -L "$cfg/hooks/retired_hook.sh" ]; then
    bad "$name" "the link to the retired file survived the second run"
  elif [ "$recorded" != 1 ]; then
    bad "$name" "run 1 did not record hooks/retired_hook.sh in $cfg/backups/install-manifest.txt"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case2() {
  name="retired2: a cloud copy of a hook or skill main stopped tracking is removed on the next run"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired2-checkout"
  retired_checkout "$co" retired2
  printf '#!/bin/sh\necho copy\n' > "$co/hooks/retired_copy.sh"
  mkdir -p "$co/skills/retired-skill"; printf 'old skill\n' > "$co/skills/retired-skill/SKILL.md"
  retired_commit "$co" "ship retired copies"
  out1=$(retired_run "$co" "$h" "$cfg" cloud); rc1=$?
  git -C "$co" rm -q hooks/retired_copy.sh && git -C "$co" rm -q -r skills/retired-skill \
    && git -C "$co" commit -q -m "retire the copies"
  out2=$(retired_run "$co" "$h" "$cfg" cloud); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -e "$cfg/hooks/retired_copy.sh" ]; then
    bad "$name" "the retired hook copy survived the second cloud run"
  elif [ -e "$cfg/skills/retired-skill" ]; then
    bad "$name" "the retired skill copy survived the second cloud run"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case3() {
  name="retired3: an owner's file the manifest does not list is kept on the next run"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired3-checkout"
  retired_checkout "$co" retired3
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  printf 'mine\n' > "$cfg/hooks/owner_tool.py"
  out2=$(retired_run "$co" "$h" "$cfg" local); rc2=$?
  got=$(cat "$cfg/hooks/owner_tool.py" 2>/dev/null)

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$got" != mine ]; then
    bad "$name" "owner_tool.py holds [$got] after the second run, expected [mine]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# retired4 covers the cloud link case only. A cloud install lands each file as a link into its generation (decision
# install-hooks-whole), so a hand edit goes into that generation. The next run, where main has retired the file, removes
# the link, the edit goes with it, and nothing under the config dir keeps a copy outside the generation. The run names
# the file it removed. A copy-mode install keeps the edit: retired18 covers that.
retired_case4() {
  name="retired4: in a cloud install, a hand edit of a recorded hook that main retires is removed with no backup, and the next run names it"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired4-checkout"
  retired_checkout "$co" retired4
  printf 'print("v1")\n' > "$co/hooks/edited_hook.py"
  retired_commit "$co" "ship edited_hook"
  out1=$(retired_run "$co" "$h" "$cfg" cloud); rc1=$?
  printf 'print("mine")\n' > "$cfg/hooks/edited_hook.py"
  git -C "$co" rm -q hooks/edited_hook.py && git -C "$co" commit -q -m "retire edited_hook"
  out2=$(retired_run "$co" "$h" "$cfg" cloud); rc2=$?
  kept=$(grep -rl --exclude-dir=installs 'print("mine")' "$cfg" 2>/dev/null)

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -e "$cfg/hooks/edited_hook.py" ] || [ -L "$cfg/hooks/edited_hook.py" ]; then
    bad "$name" "edited_hook.py is still under hooks/ after the run that main retired it"
  elif [ -n "$kept" ]; then
    bad "$name" "the hand edit survives outside the generation, under: $kept"
  elif ! printf '%s\n' "$out2" | grep -q 'edited_hook.py'; then
    bad "$name" "the second run does not name edited_hook.py in its output"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case5() {
  name="retired5: an owner's real folder under a listed skill name, with no manifest, is moved to backups/retired"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired5-checkout"
  retired_checkout "$co" retired5
  retired_list "$co" 'skills/tile-windows'
  mkdir -p "$cfg/skills/tile-windows"; printf 'owner skill text\n' > "$cfg/skills/tile-windows/SKILL.md"
  out=$(retired_run "$co" "$h" "$cfg" local); rc=$?
  kept=$(grep -rl 'owner skill text' "$cfg/backups/retired" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ -e "$cfg/skills/tile-windows" ] || [ -L "$cfg/skills/tile-windows" ]; then
    bad "$name" "the owner's folder is still under skills/"
  elif [ -z "$kept" ]; then
    bad "$name" "SKILL.md is not under $cfg/backups/retired (deleted, or moved elsewhere)"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case6() {
  name="retired6: a clone folder holding only an ignored file is not landed, and an old link into it is removed"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired6-checkout"
  retired_checkout "$co" retired6
  printf '*.local\n' > "$co/.gitignore"
  mkdir -p "$co/skills/tile-windows"; printf 'tile\n' > "$co/skills/tile-windows/SKILL.md"
  retired_commit "$co" "ship tile-windows"
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  # main drops tile-windows. git stops tracking it, and the folder keeps only an ignored file.
  # ghost-skill was never tracked, and holds only an ignored file too.
  git -C "$co" rm -q -r skills/tile-windows && git -C "$co" commit -q -m "retire tile-windows"
  mkdir -p "$co/skills/tile-windows" "$co/skills/ghost-skill"
  printf 'cache\n' > "$co/skills/tile-windows/cache.local"
  printf 'cache\n' > "$co/skills/ghost-skill/cache.local"
  out2=$(retired_run "$co" "$h" "$cfg" local); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -e "$cfg/skills/tile-windows" ] || [ -L "$cfg/skills/tile-windows" ]; then
    bad "$name" "the old link to the untracked tile-windows folder survived"
  elif [ -e "$cfg/skills/ghost-skill" ] || [ -L "$cfg/skills/ghost-skill" ]; then
    bad "$name" "ghost-skill was landed though git tracks nothing under it"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case7() {
  name="retired7: a failed link in a folder removes no retired link in that same folder"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired7-checkout"
  retired_checkout "$co" retired7
  printf '#!/bin/sh\necho gone\n' > "$co/hooks/gone_hook.sh"
  retired_commit "$co" "ship gone_hook"
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  # main drops gone_hook.sh: git stops tracking it and deletes it, so its link dangles.
  git -C "$co" rm -q hooks/gone_hook.sh && git -C "$co" commit -q -m "retire gone_hook"
  # main adds fail_hook.sh. A stub ln refuses any link whose name holds fail_hook: a failed landing in hooks.
  printf '#!/bin/sh\necho fail\n' > "$co/hooks/fail_hook.sh"
  retired_commit "$co" "ship fail_hook"
  fake="$work/retired7-bin"; mkdir -p "$fake"
  real_ln=$(command -v ln)
  printf '#!/bin/sh\ncase "$*" in *fail_hook*) echo "ln: injected failure" >&2; exit 1;; esac\nexec %s "$@"\n' "$real_ln" > "$fake/ln"
  chmod +x "$fake/ln"
  out2=$( PATH="$fake:$PATH"; export PATH; retired_run "$co" "$h" "$cfg" local ); rc2=$?

  if [ $rc1 -ne 0 ]; then
    bad "$name" "run 1 exited $rc1: $out1"
  elif [ -e "$cfg/hooks/fail_hook.sh" ] || [ -L "$cfg/hooks/fail_hook.sh" ]; then
    bad "$name" "the injected ln failure did not happen: fail_hook.sh was landed"
  elif [ ! -L "$cfg/hooks/gone_hook.sh" ]; then
    bad "$name" "the link to gone_hook.sh was removed in a folder whose landing failed (run 2 exit $rc2)"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# Cloud twin of retired7. A cloud run removes a retired copy only after its switch, so a run whose copy fails removes none.
retired_case7b() {
  name="retired7b: a cloud run whose staged copy fails removes no retired copy and exits non-zero"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired7b-checkout"
  retired_checkout "$co" retired7b
  printf '#!/bin/sh\necho gone\n' > "$co/hooks/gone_copy.sh"
  retired_commit "$co" "ship gone_copy"
  out1=$(retired_run "$co" "$h" "$cfg" cloud); rc1=$?
  git -C "$co" rm -q hooks/gone_copy.sh && git -C "$co" commit -q -m "retire gone_copy"
  # The copy of keep_hook.sh fails where the run stages it: a cp shim refuses that one destination, the stage
  # installs/<id>.tmp/hooks/ (decision install-hooks-whole). The older copy mode copied it to its temp name
  # hooks/keep_hook.sh.cs-new, so the shim refuses that name too. Either way the copy is the injected failure.
  fake="$work/retired7b-bin"; mkdir -p "$fake"
  real_cp=$(command -v cp)
  printf '#!/bin/sh\ncase "$*" in *.tmp/hooks/keep_hook.sh*|*/hooks/keep_hook.sh.cs-new*) echo "cp: injected failure" >&2; exit 1;; esac\nexec %s "$@"\n' "$real_cp" > "$fake/cp"
  chmod +x "$fake/cp"
  out2=$( PATH="$fake:$PATH"; export PATH; retired_run "$co" "$h" "$cfg" cloud ); rc2=$?

  if [ $rc1 -ne 0 ]; then
    bad "$name" "run 1 exited $rc1: $out1"
  elif ! printf '%s\n' "$out2" | grep -q 'injected failure'; then
    bad "$name" "the injected copy failure did not happen, so the case proves nothing: $out2"
  elif [ $rc2 -eq 0 ]; then
    bad "$name" "run 2 exited 0 although its copy of keep_hook.sh failed: $out2"
  elif [ ! -e "$cfg/hooks/gone_copy.sh" ]; then
    bad "$name" "gone_copy.sh was removed by a run whose copy failed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case8() {
  name="retired8: a second local run after a removal removes nothing more and exits 0"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired8-checkout"
  retired_checkout "$co" retired8
  printf '#!/bin/sh\necho retired\n' > "$co/hooks/retired_hook.sh"
  retired_commit "$co" "ship retired_hook"
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  retired_untrack "$co" hooks/retired_hook.sh
  out2=$(retired_run "$co" "$h" "$cfg" local); rc2=$?
  before=$(find "$cfg" | sort)
  out3=$(retired_run "$co" "$h" "$cfg" local); rc3=$?
  after=$(find "$cfg" | sort)

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ] || [ $rc3 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2 rc3=$rc3: $out1 / $out2 / $out3"
  elif [ -e "$cfg/hooks/retired_hook.sh" ] || [ -L "$cfg/hooks/retired_hook.sh" ]; then
    bad "$name" "the retired link survived run 2"
  elif [ "$before" != "$after" ]; then
    bad "$name" "run 3 changed the config tree: before [$(printf '%s' "$before" | tr '\n' ' ')] after [$(printf '%s' "$after" | tr '\n' ' ')]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case9() {
  name="retired9: with no manifest, a run acts only on the names retired-files.txt lists"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired9-checkout"
  retired_checkout "$co" retired9
  printf '#!/bin/sh\necho old\n' > "$co/hooks/listed_gone.sh"
  retired_list "$co" 'hooks/listed_gone.sh' 'hooks/keep_hook.sh' "$(printf 'hooks/crlf_listed.py\r')" \
    '# hooks/commented.py'
  # Now main stops tracking listed_gone.sh and ignores it. The file stays on disk, and an old link still points at it.
  retired_untrack "$co" hooks/listed_gone.sh
  mkdir -p "$cfg/hooks"
  ln -s "$co/hooks/listed_gone.sh" "$cfg/hooks/listed_gone.sh"
  printf 'listed owner\n' > "$cfg/hooks/crlf_listed.py"
  printf 'commented owner\n' > "$cfg/hooks/commented.py"
  printf 'plain owner\n' > "$cfg/hooks/owner_plain.py"
  out=$(retired_run "$co" "$h" "$cfg" local); rc=$?

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ -L "$cfg/hooks/listed_gone.sh" ]; then
    bad "$name" "the listed link to an ignored, retired file survived"
  elif [ -e "$cfg/hooks/crlf_listed.py" ] || [ -z "$(grep -rl 'listed owner' "$cfg/backups/retired" 2>/dev/null)" ]; then
    bad "$name" "the listed file (CRLF line) is not moved to backups/retired"
  elif [ "$(cat "$cfg/hooks/commented.py" 2>/dev/null)" != 'commented owner' ]; then
    bad "$name" "commented.py was acted on; a # line in retired-files.txt must name nothing"
  elif [ ! -L "$cfg/hooks/keep_hook.sh" ]; then
    bad "$name" "keep_hook.sh is still tracked and listed, yet its link was removed"
  elif [ "$(cat "$cfg/hooks/owner_plain.py" 2>/dev/null)" != 'plain owner' ]; then
    bad "$name" "owner_plain.py, which the list does not name, was changed or removed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case10() {
  name="retired10: a landed folder whose shipped set is empty removes no link into it"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired10-checkout"
  retired_checkout "$co" retired10
  printf '#!/bin/sh\necho retired\n' > "$co/hooks/retired_hook.sh"
  retired_commit "$co" "ship retired_hook"
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  # main ships nothing under hooks now. git drops the folder and its files, so every link into it dangles.
  git -C "$co" rm -q -r hooks && git -C "$co" commit -q -m "retire hooks"
  out2=$(retired_run "$co" "$h" "$cfg" local); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ ! -L "$cfg/hooks/keep_hook.sh" ] || [ ! -L "$cfg/hooks/retired_hook.sh" ]; then
    bad "$name" "a link into the emptied hooks folder was removed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case11() {
  name="retired11: guard.d, *.bak.* and *.cs-old are never removed, even when retired-files.txt lists them"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired11-checkout"
  retired_checkout "$co" retired11
  retired_list "$co" 'hooks/old.py.bak.1' 'hooks/old.py.cs-old' 'hooks/guard.d'
  mkdir -p "$cfg/hooks/guard.d/abc"; printf 'guard set\n' > "$cfg/hooks/guard.d/abc/guard.py"
  ln -s "$co/hooks/old.py.bak.1" "$cfg/hooks/old.py.bak.1"
  ln -s "$co/hooks/old.py.cs-old" "$cfg/hooks/old.py.cs-old"
  out=$(retired_run "$co" "$h" "$cfg" local); rc=$?

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(cat "$cfg/hooks/guard.d/abc/guard.py" 2>/dev/null)" != 'guard set' ]; then
    bad "$name" "guard.d/abc/guard.py was removed or changed"
  elif [ ! -L "$cfg/hooks/old.py.bak.1" ] || [ ! -L "$cfg/hooks/old.py.cs-old" ]; then
    bad "$name" "a *.bak.* or *.cs-old link was removed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case12() {
  name="retired12: a cloud owner's plain file under a listed name, with no manifest, is moved to backups/retired"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired12-checkout"
  retired_checkout "$co" retired12
  retired_list "$co" 'hooks/config_report.py'
  mkdir -p "$cfg/hooks"; printf 'report v1\n' > "$cfg/hooks/config_report.py"
  out=$(retired_run "$co" "$h" "$cfg" cloud); rc=$?
  kept=$(grep -rl 'report v1' "$cfg/backups/retired" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ -e "$cfg/hooks/config_report.py" ] || [ -L "$cfg/hooks/config_report.py" ]; then
    bad "$name" "config_report.py is still under hooks/"
  elif [ -z "$kept" ]; then
    bad "$name" "config_report.py is not under $cfg/backups/retired (deleted, or moved elsewhere)"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

retired_case13() {
  name="retired13: with a manifest, a dangling link the manifest does not record is kept"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired13-checkout"
  retired_checkout "$co" retired13
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  mkdir -p "$cfg/hooks"; ln -s "$co/hooks/orphan.sh" "$cfg/hooks/orphan.sh"
  out2=$(retired_run "$co" "$h" "$cfg" local); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ ! -L "$cfg/hooks/orphan.sh" ]; then
    bad "$name" "the unrecorded dangling link was removed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# retired14 helper: an owner's real folder sits at a name main still ships. The name is shipped for two
# runs, then main drops it and a third run follows. Prints why the owner's file was lost, or nothing.
retired_owner_dir_flow() {
  mode="$1"; h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired14-$mode-checkout"
  retired_checkout "$co" "retired14-$mode"
  # A second shipped file keeps bin/ from being an empty shipped set once shipped_tool.sh is dropped.
  printf '#!/bin/sh\necho shipped\n' > "$co/bin/shipped_tool.sh"
  printf '#!/bin/sh\necho keep\n' > "$co/bin/keep_tool.sh"
  retired_commit "$co" "ship bin files"
  out1=$(retired_run "$co" "$h" "$cfg" "$mode"); rc1=$?
  rm -f "$cfg/bin/shipped_tool.sh"
  mkdir -p "$cfg/bin/shipped_tool.sh"; printf 'owner keeps this\n' > "$cfg/bin/shipped_tool.sh/owner.txt"
  out2=$(retired_run "$co" "$h" "$cfg" "$mode"); rc2=$?
  kept2=$(grep -rl 'owner keeps this' "$cfg" 2>/dev/null)
  git -C "$co" rm -q bin/shipped_tool.sh && git -C "$co" commit -q -m "retire shipped_tool"
  out3=$(retired_run "$co" "$h" "$cfg" "$mode"); rc3=$?
  kept3=$(grep -rl 'owner keeps this' "$cfg" 2>/dev/null)

  # In cloud mode a kept owner folder fails the landing (exit 1, no install record), so run 2 wants 1 there.
  want2=0; [ "$mode" = cloud ] && want2=1
  if [ $rc1 -ne 0 ] || [ $rc2 -ne $want2 ] || [ $rc3 -ne 0 ]; then
    echo "install.sh exited rc1=$rc1 rc2=$rc2 (want $want2) rc3=$rc3: $out1 / $out2 / $out3"
  elif [ -z "$kept2" ]; then
    echo "owner.txt was lost by the run that still ships the name"
  elif [ -z "$kept3" ]; then
    echo "owner.txt was lost when main dropped the name"
  fi
  rm -rf "$h"
}

retired_case14() {
  name="retired14: an owner's real folder at a name main still ships keeps its file through that run and the run after main drops the name (local and cloud)"
  loc=$(retired_owner_dir_flow local)
  cld=$(retired_owner_dir_flow cloud)
  if [ -n "$loc" ] || [ -n "$cld" ]; then
    bad "$name" "local: ${loc:-ok}; cloud: ${cld:-ok}"
  else
    ok "$name"
  fi
}

# retired15: no manifest, and the clone has a main branch, so install.sh lands from the pin <clone>-live.
# A listed link into the clone itself (not the pin) must be deleted, not moved to backups/retired.
retired_case15() {
  name="retired15: with no manifest, a listed link into the clone is deleted, not moved, when the install lands from the pin"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired15-checkout"
  retired_checkout "$co" retired15
  force_main_branch "$co"
  retired_list "$co" 'hooks/old_listed.sh'
  mkdir -p "$cfg/hooks"; ln -s "$co/hooks/old_listed.sh" "$cfg/hooks/old_listed.sh"
  out=$(retired_run "$co" "$h" "$cfg" local); rc=$?
  moved=$(find "$cfg/backups/retired" -name '*old_listed*' 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ -e "$cfg/hooks/old_listed.sh" ] || [ -L "$cfg/hooks/old_listed.sh" ]; then
    bad "$name" "the listed link into the clone survived"
  elif [ -n "$moved" ]; then
    bad "$name" "the listed link into the clone was moved to backups/retired, not deleted: $moved"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# git_shim DIR LOG [SNIPPET]: a git shim in DIR, put first on PATH by the run that uses it. It logs its arguments to LOG, runs
# SNIPPET (shell code that exits 1 to fail the call), then runs the real git. The real git is found here, before PATH changes.
git_shim() {
  real_git=$(command -v git)
  mkdir -p "$1"
  printf '#!/bin/sh\nprintf "%%s\\n" "$*" >> "%s"\n%s\nexec "%s" "$@"\n' "$2" "${3:-:}" "$real_git" > "$1/git"
  chmod +x "$1/git"
}

# stub_npm DIR: an npm and an npx in DIR that do nothing and exit 0. A cloud install runs `npm ci`, then `npx playwright install`,
# which downloads a browser from the network. A case that puts DIR first on PATH for its install never reaches the network.
stub_npm() {
  mkdir -p "$1"
  printf '#!/bin/sh\nexit 0\n' > "$1/npm"; printf '#!/bin/sh\nexit 0\n' > "$1/npx"
  chmod +x "$1/npm" "$1/npx"
}

# retired16: one install starts git ls-files at most once per landed folder. The second run has a
# manifest, so it also checks every recorded entry: the case that multiplies the calls.
retired_case16() {
  name="retired16: one install starts git ls-files at most once per landed folder"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired16-checkout"
  retired_checkout "$co" retired16
  printf '#!/bin/sh\necho a\n' > "$co/hooks/a_hook.sh"
  printf '#!/bin/sh\necho b\n' > "$co/hooks/b_hook.sh"
  mkdir -p "$co/skills/second-skill"; printf 'two\n' > "$co/skills/second-skill/SKILL.md"
  for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
    printf '#!/bin/sh\necho %s\n' "$i" > "$co/bin/tool_$i.sh"
  done
  retired_commit "$co" "ship more files"
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  log="$work/retired16-git.log"; : > "$log"
  git_shim "$work/retired16-bin" "$log"
  out2=$( PATH="$work/retired16-bin:$PATH"; export PATH; retired_run "$co" "$h" "$cfg" local ); rc2=$?
  calls=$(grep -c 'ls-files' "$log" 2>/dev/null); calls=${calls:-0}
  folders=$(landed_dirs | wc -l | tr -d ' ')

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$calls" -lt 1 ]; then
    bad "$name" "the git shim logged no ls-files call, so the count proves nothing"
  elif [ "$calls" -gt "$folders" ]; then
    bad "$name" "$calls git ls-files calls for $folders landed folders"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# retired17: a removal that fails keeps its manifest line, and the next run removes the entry once the
# folder is writable again. As root, chmod blocks no write, so the case skips and says so.
retired_case17() {
  name="retired17: a removal that fails keeps its manifest line; the next run, folder writable again, removes the entry"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired17-checkout"
  retired_checkout "$co" retired17
  printf '#!/bin/sh\necho gone\n' > "$co/hooks/gone_retry.sh"
  retired_commit "$co" "ship gone_retry"
  out1=$(retired_run "$co" "$h" "$cfg" local); rc1=$?
  recorded1=$(grep -c '^hooks/gone_retry.sh' "$cfg/backups/install-manifest.txt" 2>/dev/null); recorded1=${recorded1:-0}
  rm -f "$co/hooks/gone_retry.sh"
  retired_commit "$co" "retire gone_retry"

  chmod a-w "$cfg/hooks"
  if ( : > "$cfg/hooks/probe" ) 2>/dev/null; then
    rm -f "$cfg/hooks/probe"; chmod u+w "$cfg/hooks"
    skip "$name" "chmod does not block writes here (running as root), so the failed-removal path cannot run"
    rm -rf "$h"
    return
  fi
  out2=$(retired_run "$co" "$h" "$cfg" local); rc2=$?
  recorded2=$(grep -c '^hooks/gone_retry.sh' "$cfg/backups/install-manifest.txt" 2>/dev/null); recorded2=${recorded2:-0}
  link2=no; [ -L "$cfg/hooks/gone_retry.sh" ] && link2=yes
  chmod u+w "$cfg/hooks"
  out3=$(retired_run "$co" "$h" "$cfg" local); rc3=$?
  recorded3=$(grep -c '^hooks/gone_retry.sh' "$cfg/backups/install-manifest.txt" 2>/dev/null); recorded3=${recorded3:-0}

  if [ $rc1 -ne 0 ] || [ $rc3 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc3=$rc3: $out1 / $out3"
  elif [ "$recorded1" != 1 ]; then
    bad "$name" "run 1 did not record hooks/gone_retry.sh in the manifest"
  elif [ "$link2" != yes ]; then
    bad "$name" "the link was gone after the run with a read-only folder, so the removal did not fail as set up (run 2 exit $rc2)"
  elif [ "$recorded2" != 1 ]; then
    bad "$name" "the removal failed, and the manifest dropped its line, so the next run cannot retry it"
  elif [ -L "$cfg/hooks/gone_retry.sh" ] || [ -e "$cfg/hooks/gone_retry.sh" ]; then
    bad "$name" "the run with the folder writable again left the entry in place"
  elif [ "$recorded3" != 0 ]; then
    bad "$name" "the manifest still lists the entry after it was removed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# retired18: in copy mode, a recorded hook the owner hand-edited is kept when
# main retires it, and the next run logs that it is the owner's file. The stub ln copies each file, as a PC without
# symlink rights does. The cloud link case is retired4.
retired_case18() {
  name="retired18: in copy mode, a hand-edited recorded hook that main retires is kept, and the next run names it as the owner's"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/retired18-checkout"
  retired_checkout "$co" retired18
  printf 'print("v1")\n' > "$co/hooks/edited_hook.py"
  retired_commit "$co" "ship edited_hook"
  copy_bin="$work/retired18-copy-bin"; make_fake_ln_bin "$copy_bin"
  out1=$(run_local_install "$co" "$h" "$cfg" "$copy_bin"); rc1=$?
  printf 'print("mine")\n' > "$cfg/hooks/edited_hook.py"
  git -C "$co" rm -q hooks/edited_hook.py && git -C "$co" commit -q -m "retire edited_hook"
  out2=$(run_local_install "$co" "$h" "$cfg" "$copy_bin"); rc2=$?
  got=$(cat "$cfg/hooks/edited_hook.py" 2>/dev/null)

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$got" != 'print("mine")' ]; then
    bad "$name" "edited_hook.py holds [$got] after the second run, expected the owner's edit"
  elif ! printf '%s\n' "$out2" | grep -q 'edited_hook\.py: it is not what the last install put there, so it is yours'; then
    bad "$name" "the second run does not name edited_hook.py as the owner's file: $out2"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- Case F1-F5: session_start.sh origin-freshness check ---------------------------------
# These cases use a real local bare repo as "origin", so `git fetch` succeeds with no
# network and the behind-count is exact. They also confirm the fetch never runs, and
# never blocks, when it cannot help: wrong branch, no reachable remote, no git tree,
# no pointer file.

# Ensure a checkout's current branch is named "main", regardless of this machine's
# init.defaultBranch. Cases below depend on the branch name, not on ambient git config.
force_main_branch() {
  ( cd "$1" && git branch -m main >/dev/null 2>&1 )
}

# behind_fixture NAME MARKED: the pointer cases' state under $work/NAME-*. A checkout on main at
# $work/NAME-checkout, its origin a bare repo two commits ahead of it, and a pointer config at
# $work/NAME-cfg that names the checkout. MARKED=1 sets claude-settings.cloudMirror on the checkout,
# as install.sh's clone does. Sets co, cfg and fx_err: fx_err is empty when the fixture built the
# behind-by-2 state. That check compares the checkout and the bare repo directly, never the hook, so
# a fixture failure is never reported as a hook failure.
behind_fixture() {
  co="$work/$1-checkout"; cfg="$work/$1-cfg"; bare="$work/$1-origin.git"
  extra="$work/$1-extra"
  fx_err=""
  git init -q --bare "$bare"
  # A bare repo's HEAD follows init.defaultBranch, which this machine may set to main but a GitHub
  # runner leaves unset, defaulting to master. Force it, as force_main_branch does for checkouts.
  git -C "$bare" symbolic-ref HEAD refs/heads/main
  make_checkout "$co" "# $1 content" "$bare"
  force_main_branch "$co"
  ( cd "$co" && git push -q origin main )
  # Advance origin two commits past the checkout's own main, from a second clone. Captured, not
  # swallowed: a setup step whose exit status nobody reads can silently fail to build the state.
  extra_log=$( { git clone -q "$bare" "$extra" \
      && cd "$extra" && git config user.email t@example.com && git config user.name t \
      && echo a >> extra.txt && git add extra.txt && git commit -q -m extra1 \
      && echo b >> extra.txt && git add extra.txt && git commit -q -m extra2 \
      && git push -q origin main ; } 2>&1 )
  extra_rc=$?
  co_main=$(cd "$co" && git rev-parse main 2>/dev/null)
  bare_main=$(cd "$bare" && git rev-parse main 2>/dev/null)
  behind_built=$(cd "$bare" && git rev-list --count "$co_main..$bare_main" 2>/dev/null)
  if [ "$extra_rc" -ne 0 ]; then
    fx_err="FIXTURE failed to advance origin: $extra_log"
  elif [ "$behind_built" != "2" ]; then
    fx_err="FIXTURE did not build the behind-by-2 state (checkout vs origin main differ by [$behind_built])"
  fi
  if [ "$2" = 1 ]; then git -C "$co" config claude-settings.cloudMirror true; fi
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$co" > "$cfg/CLAUDE.md"
}

# pointer_hook_run REMOTE: runs the hook in $co with the pointer config $cfg. REMOTE is the value of
# CLAUDE_CODE_REMOTE; empty leaves it unset. SOURCE, if given, sends hook input with that session source and runs
# in $session_co, a session repo apart from the pointer clone; without it the input is empty and the hook runs in $co.
# Sets out, rc and errsize (the stderr byte count).
pointer_hook_run() {
  hr_cwd=$co; hr_in=""
  if [ -n "${2:-}" ]; then hr_cwd=$session_co; hr_in=$(printf '{"source":"%s","cwd":"%s"}' "$2" "$session_co"); fi
  if [ -n "$1" ]; then
    out=$(cd "$hr_cwd" && printf '%s' "$hr_in" | env CLAUDE_CODE_REMOTE="$1" CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" 2>"$work/pointer-err")
  else
    out=$(cd "$hr_cwd" && printf '%s' "$hr_in" | env -u CLAUDE_CODE_REMOTE CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" 2>"$work/pointer-err")
  fi
  rc=$?
  errsize=$(wc -c < "$work/pointer-err" | tr -d '[:space:]')
}

caseF1() {
  name="caseF1: pointer on main and behind origin/main prints the stale line"
  behind_fixture caseF1 0
  if [ -n "$fx_err" ]; then bad "$name" "$fx_err"; return; fi
  pointer_hook_run ""

  if [ "$rc" -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif ! printf '%s\n' "$out" | grep -q "$co is 2 commits behind origin/main"; then
    bad "$name" "expected stale line naming 2 commits behind, got: $out"
  else
    ok "$name"
  fi
}

# ---- caseF7, caseF8: the freshness check in a cloud session, on a clone install.sh made ----
# A clone install.sh made carries the cloudMirror marker, and the resume refreshes it, so a behind
# count on it is not a warning. An unmarked clone behind origin still warns in a cloud session.
caseF7() {
  name="caseF7: a marked cloud clone behind origin prints no behind or freshness line in a cloud session"
  behind_fixture caseF7 1
  if [ -n "$fx_err" ]; then bad "$name" "$fx_err"; return; fi
  pointer_hook_run true

  if [ "$rc" -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif ! printf '%s\n' "$out" | grep -qF "checkout $co on main,"; then
    bad "$name" "the hook did not run: no checkout line: $out"
  elif printf '%s\n' "$out" | grep -q 'commits behind origin/main\|freshness unknown'; then
    bad "$name" "a marked cloud clone printed a freshness line: $out"
  else
    ok "$name"
  fi
}

caseF8() {
  name="caseF8: an unmarked clone behind origin still warns in a cloud session"
  behind_fixture caseF8 0
  if [ -n "$fx_err" ]; then bad "$name" "$fx_err"; return; fi
  pointer_hook_run true

  if [ "$rc" -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif ! printf '%s\n' "$out" | grep -qF "$co is 2 commits behind origin/main"; then
    bad "$name" "expected stale line naming 2 commits behind, got: $out"
  else
    ok "$name"
  fi
}

# ---- caseF11, caseF12: which session sources fetch in a marked cloud clone ----
# The clone is as install.sh makes it: depth 1, one branch, over file:// (a plain path ignores --depth), on main.
# mirror_fixture NAME REF: behind_fixture's origin with a stable branch, and that clone of REF at $co, which the
# pointer names. session_co is an empty repo with no origin, so no other check in the hook fetches in $co.
mirror_fixture() {
  behind_fixture "$1" 0
  [ -z "$fx_err" ] || return 0
  co="$work/$1-mirror"; session_co="$work/$1-session"
  fx_log=$( { git -C "$extra" push -q origin main:stable \
      && git clone -q --depth 1 --branch "$2" "file://$bare" "$co" \
      && git -C "$co" checkout -q -B main \
      && git -C "$co" config claude-settings.cloudMirror true \
      && git init -q "$session_co" ; } 2>&1 ) || { fx_err="FIXTURE failed to build the mirror: $fx_log"; return 0; }
  [ "$(git -C "$co" rev-parse --is-shallow-repository)" = true ] || fx_err="FIXTURE the mirror is not shallow"
  printf '@%s/CLAUDE.md\n' "$co" > "$cfg/CLAUDE.md"
}

# mirror_move REF TAG: origin's REF moves by a merge of a side branch cut at the first commit, so a fetch with no
# depth bound would bring history behind the new tip. Sets want to the new tip.
mirror_move() {
  fx_log=$( { cd "$extra" \
      && git checkout -q -b "side-$2" "$(git rev-list --max-parents=0 main)" \
      && echo "$2" > "side-$2.txt" && git add "side-$2.txt" && git commit -q -m "side $2" \
      && git checkout -q main && git merge -q --no-ff -m "merge $2" "side-$2" \
      && git push -q origin "main:$1" ; } 2>&1 ) || fx_err="FIXTURE failed to move origin's $1: $fx_log"
  want=$(git -C "$bare" rev-parse "$1")
}

caseF11() {
  name="caseF11: a compact, clear or fork start fetches the followed ref of a marked cloud clone at depth 1"
  for f11 in stable:compact stable:clear stable:fork main:compact; do
    ref=${f11%:*}; src=${f11#*:}
    mirror_fixture "caseF11-$ref-$src" "$ref"
    if [ -z "$fx_err" ]; then mirror_move "$ref" "$src"; fi
    if [ -n "$fx_err" ]; then bad "$name" "$fx_err"; return; fi
    if [ "$(git -C "$co" rev-parse "origin/$ref")" = "$want" ]; then bad "$name" "FIXTURE the mirror already has the new $ref"; return; fi
    if [ "$ref" = main ]; then export CLAUDE_SETTINGS_REF=main; fi
    pointer_hook_run true "$src"
    unset CLAUDE_SETTINGS_REF

    if [ "$rc" -ne 0 ]; then
      bad "$name" "$src: exit $rc"; return
    elif [ "$errsize" != "0" ]; then
      bad "$name" "$src: wrote to stderr"; return
    elif [ "$(git -C "$co" rev-parse "origin/$ref")" != "$want" ]; then
      bad "$name" "$src: the mirror's origin/$ref did not advance"; return
    elif [ "$(git -C "$co" rev-list --count "origin/$ref")" != 1 ]; then
      bad "$name" "$src: the fetch pulled history behind the new tip"; return
    elif [ "$(grep -c . "$co/.git/FETCH_HEAD")" != 1 ]; then
      bad "$name" "$src: the fetch took more than the followed ref"; return
    elif printf '%s\n' "$out" | grep -q 'commits behind\|freshness unknown'; then
      bad "$name" "$src: a marked cloud clone printed a freshness line: $out"; return
    fi
  done
  ok "$name"
}

caseF12() {
  name="caseF12 (green control): a startup or resume start fetches nothing in a marked cloud clone"
  mirror_fixture caseF12 stable
  if [ -z "$fx_err" ]; then mirror_move stable one; fi
  if [ -n "$fx_err" ]; then bad "$name" "$fx_err"; return; fi
  had=$(git -C "$co" rev-parse origin/stable)
  for src in startup resume; do
    pointer_hook_run true "$src"
    if [ "$rc" -ne 0 ]; then
      bad "$name" "$src: exit $rc"; return
    elif ! printf '%s\n' "$out" | grep -qF "checkout $session_co"; then
      bad "$name" "$src: the hook did not run: no checkout line: $out"; return
    elif [ "$(git -C "$co" rev-parse origin/stable)" != "$had" ]; then
      bad "$name" "$src: the hook fetched in the mirror, which the refresh hook already does"; return
    fi
  done
  ok "$name"
}

# ---- caseF9, caseF10: a pointer checkout detached at a commit, not on a branch ----
# caseF9 is the defect: a checkout detached at origin/main's tip reads as off main while its local main lags.
# caseF10 is the control: a checkout detached at a commit that is neither local main nor origin/main still prints
# the off-main line. Each case checks its own fixture first, so a broken setup never reads as a hook result.
caseF9() {
  name="caseF9: a checkout detached at origin/main's tip, with a stale local main, prints no off-main line"
  behind_fixture caseF9 0
  if [ -n "$fx_err" ]; then bad "$name" "$fx_err"; return; fi
  ( cd "$co" && git fetch -q origin && git checkout -q --detach refs/remotes/origin/main ) \
    || { bad "$name" "FIXTURE could not detach at origin/main"; return; }
  fx_head=$(git -C "$co" rev-parse HEAD); fx_main=$(git -C "$co" rev-parse refs/heads/main)
  fx_tip=$(git -C "$co" rev-parse refs/remotes/origin/main)
  if [ "$fx_head" != "$fx_tip" ] || [ "$fx_head" = "$fx_main" ]; then
    bad "$name" "FIXTURE is not detached at origin/main with a stale local main"; return
  fi
  pointer_hook_run ""

  if [ "$rc" -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif printf '%s\n' "$out" | grep -qE "not main|detached HEAD"; then
    bad "$name" "an off-main line for a checkout at origin/main: $out"
  else
    ok "$name"
  fi
}

caseF10() {
  name="caseF10: a checkout detached at a commit that is neither main nor origin/main prints the off-main line"
  behind_fixture caseF10 0
  if [ -n "$fx_err" ]; then bad "$name" "$fx_err"; return; fi
  ( cd "$co" && git fetch -q origin && git checkout -q --detach refs/remotes/origin/main~1 ) \
    || { bad "$name" "FIXTURE could not detach at the commit before origin/main"; return; }
  fx_head=$(git -C "$co" rev-parse HEAD); fx_main=$(git -C "$co" rev-parse refs/heads/main)
  fx_tip=$(git -C "$co" rev-parse refs/remotes/origin/main)
  if [ "$fx_head" = "$fx_tip" ] || [ "$fx_head" = "$fx_main" ]; then
    bad "$name" "FIXTURE is at main or origin/main, not at a third commit"; return
  fi
  pointer_hook_run ""

  if [ "$rc" -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif ! printf '%s\n' "$out" | grep -q "is on a detached HEAD, not main"; then
    bad "$name" "expected the off-main line for a detached third commit, got: $out"
  else
    ok "$name"
  fi
}

caseF2() {
  name="caseF2: pointer on main and up to date with origin/main prints no stale line"
  co="$work/caseF2-checkout"; cfg="$work/caseF2-cfg"; bare="$work/caseF2-origin.git"
  git init -q --bare "$bare"
  git -C "$bare" symbolic-ref HEAD refs/heads/main
  make_checkout "$co" "# caseF2 content" "$bare"
  force_main_branch "$co"
  ( cd "$co" && git push -q origin main )
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$co" > "$cfg/CLAUDE.md"

  out=$(cd "$co" && CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/cF2err")
  rc=$?
  errsize=$(wc -c < "$work/cF2err" | tr -d '[:space:]'); rm -f "$work/cF2err"
  lines=$(printf '%s\n' "$out" | grep -c 'commits behind origin/main')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$lines" != "0" ]; then
    bad "$name" "unexpected stale line when up to date: $out"
  else
    ok "$name"
  fi
}

caseF3() {
  name="caseF3: pointer on a branch other than main still reports the branch, never fetches"
  co="$work/caseF3-checkout"; cfg="$work/caseF3-cfg"; bare="$work/caseF3-origin.git"
  git init -q --bare "$bare"
  git -C "$bare" symbolic-ref HEAD refs/heads/main
  make_checkout "$co" "# caseF3 content" "$bare"
  ( cd "$co" && git push -q origin HEAD:main && git checkout -q -b feature-branch )
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$co" > "$cfg/CLAUDE.md"

  out=$(cd "$co" && CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/cF3err")
  rc=$?
  errsize=$(wc -c < "$work/cF3err" | tr -d '[:space:]'); rm -f "$work/cF3err"
  branch_lines=$(printf '%s\n' "$out" | grep -c 'is on feature-branch, not main')
  stale_lines=$(printf '%s\n' "$out" | grep -c 'commits behind origin/main')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$branch_lines" != "1" ]; then
    bad "$name" "expected the existing branch report, got: $out"
  elif [ "$stale_lines" != "0" ]; then
    bad "$name" "freshness check ran on a non-main branch: $out"
  else
    ok "$name"
  fi
}

caseF4() {
  # A failed fetch must never read as "up to date". It must say freshness is
  # unknown, per CLAUDE.md: "report a read that could not run as unknown,
  # never as clear or broken." Silence here would be indistinguishable from
  # a clean check.
  name="caseF4: no reachable origin reports freshness unknown, no error, exit 0"
  co="$work/caseF4-checkout"; cfg="$work/caseF4-cfg"
  # A local path that does not exist: fails the same way a dead network host would
  # (fetch cannot reach it), but fails immediately, so the case stays fast and offline.
  make_checkout "$co" "# caseF4 content" "$work/caseF4-no-such-remote"
  force_main_branch "$co"
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$co" > "$cfg/CLAUDE.md"

  out=$(cd "$co" && CLAUDE_CONFIG_DIR="$cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/cF4err")
  rc=$?
  errsize=$(wc -c < "$work/cF4err" | tr -d '[:space:]'); rm -f "$work/cF4err"
  stale_lines=$(printf '%s\n' "$out" | grep -c 'commits behind origin/main')
  unknown_lines=$(printf '%s\n' "$out" | grep -c 'freshness unknown')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$stale_lines" != "0" ]; then
    bad "$name" "reported a commit count with no reachable origin: $out"
  elif [ "$unknown_lines" != "1" ]; then
    bad "$name" "expected exactly 1 freshness-unknown line, got $unknown_lines: $out"
  else
    ok "$name"
  fi
}

caseF6() {
  # Forces the other failure shape: the fetch is reachable but does not land
  # inside the timeout, so it gets killed. This must report unknown too, not
  # silence and not a stale count read off a ref the fetch never updated.
  # CLAUDE_SETTINGS_FETCH_TIMEOUT=0 makes the kill race the fetch instead of
  # waiting the full 2 seconds, and the origin's upload-pack is wrapped in a
  # real sleep so the fetch cannot win that race.
  name="caseF6: a fetch killed by the timeout reports freshness unknown, not silence"
  co="$work/caseF6-checkout"; cfg="$work/caseF6-cfg"; bare="$work/caseF6-origin.git"
  git init -q --bare "$bare"
  git -C "$bare" symbolic-ref HEAD refs/heads/main
  make_checkout "$co" "# caseF6 content" "$bare"
  force_main_branch "$co"
  ( cd "$co" && git push -q origin main )
  slow_helper="$work/caseF6-slow-upload.sh"
  cat > "$slow_helper" <<EOF
#!/bin/sh
sleep 5
exec git-upload-pack "\$1"
EOF
  chmod +x "$slow_helper"
  git config -f "$co/.git/config" remote.origin.url "ext::sh $slow_helper $bare"
  git config -f "$co/.git/config" protocol.ext.allow always
  mkdir -p "$cfg"
  printf '@%s/CLAUDE.md\n' "$co" > "$cfg/CLAUDE.md"

  out=$(cd "$co" && CLAUDE_CONFIG_DIR="$cfg" CLAUDE_SETTINGS_FETCH_TIMEOUT=0 \
        sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/cF6err")
  rc=$?
  errsize=$(wc -c < "$work/cF6err" | tr -d '[:space:]'); rm -f "$work/cF6err"
  stale_lines=$(printf '%s\n' "$out" | grep -c 'commits behind origin/main')
  unknown_lines=$(printf '%s\n' "$out" | grep -c 'freshness unknown')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$stale_lines" != "0" ]; then
    bad "$name" "reported a commit count off a fetch that was killed: $out"
  elif [ "$unknown_lines" != "1" ]; then
    bad "$name" "expected exactly 1 freshness-unknown line, got $unknown_lines: $out"
  else
    ok "$name"
  fi
}

# ---- skills case: a whole skill directory lands as one symlink, a pre-existing skill this
# repo does not ship is left alone. A per-file loop (`for f in .../skills/*; do [ -f "$f" ] ||
# continue`) skips every directory entry, so skills/fresh-prose/ never lands: this case pins
# that.
skills_case1() {
  name="skills1: a shipped skill lands as one whole-directory symlink, a person's own skill is untouched"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/skills1-checkout"
  make_checkout "$co" "# skills1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$co/skills/fresh-prose"
  printf '%s\n' "---" "name: fresh-prose" "---" "shipped skill" > "$co/skills/fresh-prose/SKILL.md"
  mkdir -p "$cfg/skills/my-own"
  printf 'a person wrote this skill by hand\n' > "$cfg/skills/my-own/SKILL.md"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  own_content=$(cat "$cfg/skills/my-own/SKILL.md" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ ! -f "$cfg/skills/fresh-prose/SKILL.md" ]; then
    bad "$name" "$cfg/skills/fresh-prose/SKILL.md does not exist after install"
  elif [ ! -L "$cfg/skills/fresh-prose" ]; then
    bad "$name" "$cfg/skills/fresh-prose is not a whole-directory symlink"
  elif [ "$(readlink "$cfg/skills/fresh-prose")" != "$co/skills/fresh-prose" ]; then
    bad "$name" "$cfg/skills/fresh-prose does not link to $co/skills/fresh-prose"
  elif [ ! -f "$cfg/skills/my-own/SKILL.md" ] || [ -L "$cfg/skills/my-own" ]; then
    bad "$name" "my-own (not shipped by this repo) was moved, linked, or removed"
  elif [ "$own_content" != "a person wrote this skill by hand" ]; then
    bad "$name" "my-own/SKILL.md content changed: $own_content"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- skills case, cloud mode: an existing real directory is backed up, never rm -rf'd ------
skills_case2() {
  name="skills2: cloud mode backs up a pre-existing real skill directory before overwriting it"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/skills2-checkout"
  make_checkout "$co" "# skills2 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$co/skills/fresh-prose"
  printf 'new content\n' > "$co/skills/fresh-prose/SKILL.md"
  mkdir -p "$cfg/skills/fresh-prose"
  printf 'old content a person may have edited\n' > "$cfg/skills/fresh-prose/SKILL.md"
  mkdir -p "$cfg/skills/my-own"
  printf 'a person wrote this skill by hand\n' > "$cfg/skills/my-own/SKILL.md"

  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
        bash ./install.sh --cloud 2>&1); rc=$?
  bak=$(ls -d "$cfg/backups/skills/"fresh-prose.* 2>/dev/null | head -n1)
  own_content=$(cat "$cfg/skills/my-own/SKILL.md" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ -z "$bak" ]; then
    bad "$name" "no backup under backups/skills; the old content was dropped"
  elif [ "$(cat "$bak/SKILL.md" 2>/dev/null)" != "old content a person may have edited" ]; then
    bad "$name" "backed-up directory does not hold the pre-existing content"
  elif [ "$(cat "$cfg/skills/fresh-prose/SKILL.md" 2>/dev/null)" != "new content" ]; then
    bad "$name" "fresh-prose was not refreshed with the new content"
  elif [ ! -f "$cfg/skills/my-own/SKILL.md" ]; then
    bad "$name" "my-own (not shipped by this repo) was removed"
  elif [ "$own_content" != "a person wrote this skill by hand" ]; then
    bad "$name" "my-own/SKILL.md content changed: $own_content"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- cloud settings: on startup and resume only the refresh hook fires; every other source keeps its hooks ----
# An entry fires on a source when its matcher is "", "*" or missing, or when the matcher, as an anchored regex,
# matches the source. The assertions read what fires per source, never a matcher's spelling. The expected hooks are
# read from the checkout's settings.json.
cloud_settings1() {
  name="cloud_settings1: cloud settings.json fires only the refresh hook, with no timeout field, on startup and resume, and on compact, clear and fork the same SessionStart hooks as the checkout's settings.json"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/cloud_settings1-checkout"
  make_checkout "$co" "# cloud_settings1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  # The repo's entries, plus three that fire on every source: matcher "", matcher "*" and no matcher key.
  jq '.hooks.SessionStart += [
        {"matcher": "", "hooks": [{"type": "command", "command": "echo MATCH_EMPTY"}]},
        {"matcher": "*", "hooks": [{"type": "command", "command": "echo MATCH_STAR"}]},
        {"hooks": [{"type": "command", "command": "echo MATCH_MISSING"}]}]' "$REPO_ROOT/settings.json" > "$co/settings.json"
  ( cd "$co" && git add -A && git commit -q -m settings )

  # CLAUDE_CODE_REMOTE is set, as in a cloud container. The repo's startup pull hook exits on it. Without it,
  # the startup entries install.sh runs here would start a background fetch.
  # The checkout sits under $work, a temp folder, so install.sh would skip it and fetch the tarball. This case
  # reads this checkout's settings.json, so the temp root names a folder that holds nothing. The curl stub
  # answers any fetch that still runs, so no case reaches the network.
  stub_bin="$work/cloud_settings1-bin"; make_curl_stub "$stub_bin"
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" CLAUDE_CODE_REMOTE=true \
        CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" bash ./install.sh --cloud 2>&1); rc=$?
  fires='def fires($s): (.matcher // "") as $m | if ($m == "" or $m == "*") then true else ($s | test("^(" + $m + ")$")) end;'
  # The hooks that fire on source $1 in the settings file $2, as one JSON list.
  fired() { jq -c --arg s "$1" "$fires"' [.hooks.SessionStart[] | select(fires($s)) | .hooks[]]' "$2" 2>/dev/null; }
  session_starts=$(fired compact "$cfg/settings.json" | jq '[.[] | select(.command | contains("hooks/session_start.sh"))] | length' 2>/dev/null)
  refresh_only=$(jq -c '[.hooks.SessionStart[-1].hooks[]]' "$cfg/settings.json" 2>/dev/null)
  lost=""
  for src in compact clear fork; do
    [ "$(fired "$src" "$cfg/settings.json")" = "$(fired "$src" "$co/settings.json")" ] || lost="$lost $src"
  done
  beside=""
  for src in startup resume; do
    [ "$(fired "$src" "$cfg/settings.json")" = "$refresh_only" ] || beside="$beside $src"
  done
  last=$(jq -r '.hooks.SessionStart[-1].matcher' "$cfg/settings.json" 2>/dev/null)
  tail_cmd=$(jq -r '.hooks.SessionStart[-1].hooks[0].command' "$cfg/settings.json" 2>/dev/null)
  # The refresh hook carries no timeout field. install.sh runs every dropped startup entry under it, and each of those has
  # the app's command-hook limit (decision hang-stop), so a cap of ours here would cut a slow entry early.
  tail_tmo=$(jq -r '(.hooks.SessionStart[-1].hooks[0] // {}) | if has("timeout") then (.timeout | tostring) else "none" end' "$cfg/settings.json" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$session_starts" != 1 ]; then
    bad "$name" "expected one SessionStart hook running session_start.sh on compact, found ${session_starts:-none}"
  elif [ -n "$lost" ]; then
    bad "$name" "the hooks that fire differ from the checkout's settings.json on:$lost"
  elif [ -n "$beside" ]; then
    bad "$name" "something other than the refresh hook alone fires on:$beside"
  elif [ "$last" != "startup|resume" ]; then
    bad "$name" "the startup entry is not the refresh hook: its matcher is ${last:-none}"
  elif [ "$tail_tmo" != none ]; then
    bad "$name" "the refresh hook sets timeout ${tail_tmo:-unreadable}: its entry should carry no timeout field, so the app's command-hook limit applies"
  else
    case "$tail_cmd" in
      'i=$(cat); u='*'/install.sh; '*'s=$(curl -fsSL "$u") || '*'printf "%s\n" "$s" | CS_HOOK_INPUT="$i" bash -s -- --cloud') ok "$name" ;;
      *) bad "$name" "the refresh hook does not pass its stdin to install.sh: $tail_cmd" ;;
    esac
  fi
  rm -rf "$h"
}

# ---- cloud settings: Claude Code waits for the enabled plugins before the first turn (decision cloud-mods-before-launch) ----
# A new cloud container has no plugin on disk. Without the wait, Claude Code installs them behind the first turn and never
# loads them. The wait is bounded, so a GitHub that never answers cannot hold the start. The repo's own env keys stay.
cloud_settings2() {
  name="cloud_settings2: cloud settings.json makes Claude Code wait, with a bound, for the enabled plugins, and keeps the checkout's env keys"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  h=$(new_home); co="$work/cloud_settings2-checkout"
  jq '{env, enabledPlugins, extraKnownMarketplaces}' "$REPO_ROOT/settings.json" > "$work/cloud_settings2.json"
  hookfix_checkout "$co" "$work/cloud_settings2.json"
  hookfix_install "$h" "$co"
  got="$h/.claude-cfg/settings.json"
  wait_on=$(jq -r '.env.CLAUDE_CODE_SYNC_PLUGIN_INSTALL // "unset"' "$got" 2>/dev/null)
  bound=$(jq -r '.env.CLAUDE_CODE_SYNC_PLUGIN_INSTALL_TIMEOUT_MS // "unset"' "$got" 2>/dev/null)
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out $err"
  elif [ "$wait_on" != 1 ]; then
    bad "$name" "CLAUDE_CODE_SYNC_PLUGIN_INSTALL is ${wait_on:-unreadable}, want 1"
  elif ! { [ "$bound" -gt 0 ] && [ "$bound" -le 60000 ]; } 2>/dev/null; then
    bad "$name" "CLAUDE_CODE_SYNC_PLUGIN_INSTALL_TIMEOUT_MS is ${bound:-unreadable}, want a number of milliseconds from 1 to 60000"
  elif ! jq -e --slurpfile want "$co/settings.json" '. as $g | $want[0] as $w
         | ($w.env | to_entries | all(.value == $g.env[.key])) and $w.enabledPlugins == $g.enabledPlugins
           and $w.extraKnownMarketplaces == $g.extraKnownMarketplaces' "$got" >/dev/null 2>&1; then
    bad "$name" "an env key or a plugin key of the checkout's settings.json is lost or changed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- cloud startup entries: install.sh runs the dropped ones itself, from the fresh hooks copy ----
# True when $1 holds the text $2.
contains() { case "$1" in *"$2"*) return 0 ;; esac; return 1; }
# True when $1 holds the text $2, and then the text $3 after it.
in_order() { case "$1" in *"$2"*"$3"*) return 0 ;; esac; return 1; }
# hk_envrun CHECKOUT [NAME=VALUE...]: one piped cloud install of CHECKOUT under `env -i` with the given
# assignments, as the setup script runs it. The temp skip is off (the checkout sits under $work, under TMPDIR where set)
# unless a given assignment sets it; env -i drops TMPDIR, so the TMPDIR check finds nothing. Sets rc, out (stdout only)
# and err (stderr only).
hk_envrun() {
  hk_co=$1; shift
  hk_so=$(mktemp "$work/hk-out.XXXXXX"); hk_se=$(mktemp "$work/hk-err.XXXXXX")
  ( cd "$hk_co" && env -i "$REG_STUB_ENV" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" "$@" CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" > "$hk_so" 2> "$hk_se" ); rc=$?
  out=$(cat "$hk_so"); err=$(cat "$hk_se")
}
# hookfix_checkout DIR [SETTINGS]: a checkout whose settings.json is the file SETTINGS, or else four entries:
# compact, clear|fork, a startup|resume entry running mark_a.sh, and a startup entry running mark_b.sh.
# mark_a.sh prints FRESH_A and the stdin it read; mark_b.sh prints FRESH_B. The compact and clear|fork entries
# print text that no case may see from the install.
hookfix_checkout() {
  co=$1
  make_checkout "$co" "# hookfix content"
  copy_tracked "$co" hooks || return 1
  cp "$INSTALL_SH" "$co/install.sh"
  cat > "$co/hooks/mark_a.sh" <<'SH'
#!/bin/sh
echo "FRESH_A stdin=$(cat)"
SH
  printf '#!/bin/sh\necho FRESH_B\n' > "$co/hooks/mark_b.sh"
  if [ -n "${2:-}" ]; then
    cp "$2" "$co/settings.json"
  else
    cat > "$co/settings.json" <<'JSON'
{"hooks": {"SessionStart": [
  {"matcher": "compact", "hooks": [{"type": "command", "command": "echo COMPACT_KEPT"}]},
  {"matcher": "clear|fork", "hooks": [{"type": "command", "command": "echo CLEAR_KEPT"}]},
  {"matcher": "startup|resume", "hooks": [{"type": "command", "command": "sh \"${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hooks/mark_a.sh\""}]},
  {"matcher": "startup", "hooks": [{"type": "command", "command": "sh \"${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hooks/mark_b.sh\""}]}
]}}
JSON
  fi
  ( cd "$co" && git add -A && git commit -q -m hookfix )
}
# hookfix_install HOME CHECKOUT [CS_HOOK_INPUT]: the cloud run of hookfix_checkout, with CLAUDE_CODE_REMOTE set as a
# cloud container sets it. A third argument is CS_HOOK_INPUT; without one the variable is unset.
hookfix_install() {
  if [ "$#" -ge 3 ]; then
    hk_envrun "$2" PATH="$PATH" HOME="$1" CLAUDE_CONFIG_DIR="$1/.claude-cfg" CLAUDE_CODE_REMOTE=true CS_HOOK_INPUT="$3"
  else
    hk_envrun "$2" PATH="$PATH" HOME="$1" CLAUDE_CONFIG_DIR="$1/.claude-cfg" CLAUDE_CODE_REMOTE=true
  fi
}

# A stale copy in the config dir must never run: the install copies the checkout's hooks, then runs the entries from them.
cloud_startup1() {
  name="cloud_startup1: cloud install runs the dropped startup entries from the fresh hooks copy, never the stale one"
  h=$(new_home); co="$work/cloud_startup1-checkout"
  hookfix_checkout "$co"
  mkdir -p "$h/.claude-cfg/hooks"
  printf 'echo STALE_A\n' > "$h/.claude-cfg/hooks/mark_a.sh"
  printf 'echo STALE_B\n' > "$h/.claude-cfg/hooks/mark_b.sh"
  hookfix_install "$h" "$co"
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif ! grep -q FRESH_A "$h/.claude-cfg/hooks/mark_a.sh"; then
    bad "$name" "the config dir's mark_a.sh is still the stale copy after install"
  elif ! in_order "$out" FRESH_A FRESH_B; then
    bad "$name" "install.sh did not print FRESH_A then FRESH_B on stdout: the dropped startup entries did not run"
  elif contains "$out" STALE_; then
    bad "$name" "install.sh printed a STALE_ marker: a stale hooks copy ran"
  elif contains "$out" COMPACT_KEPT || contains "$out" CLEAR_KEPT; then
    bad "$name" "install.sh ran a kept compact or clear|fork entry"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# Each run entry reads the hook JSON from stdin: CS_HOOK_INPUT's text, or empty stdin when it is unset. Piped,
# install.sh is its own stdin, so an entry must never read the rest of the script.
cloud_startup2() {
  name="cloud_startup2: each run entry reads CS_HOOK_INPUT as its stdin, and an entry never reads the rest of the install script"
  h=$(new_home); co="$work/cloud_startup2-checkout"
  hookfix_checkout "$co"
  hookfix_install "$h" "$co" '{"source":"resume"}'
  h2=""
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif ! printf '%s\n' "$out" | grep -qxF 'FRESH_A stdin={"source":"resume"}'; then
    bad "$name" "the startup|resume entry did not read CS_HOOK_INPUT as its stdin"
  else
    h2=$(new_home)
    hookfix_install "$h2" "$co"
    if [ "$rc" -ne 0 ]; then
      bad "$name" "the run with CS_HOOK_INPUT unset: install.sh exited $rc: $err"
    elif ! printf '%s\n' "$out" | grep -qxF 'FRESH_A stdin='; then
      bad "$name" "with CS_HOOK_INPUT unset, the startup|resume entry did not get empty stdin"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
  [ -n "$h2" ] && rm -rf "$h2"
}

cloud_startup3() {
  name="cloud_startup3: CS_HOOK_INPUT with source resume runs the startup|resume entry and not the startup-only entry"
  h=$(new_home); co="$work/cloud_startup3-checkout"
  hookfix_checkout "$co"
  hookfix_install "$h" "$co" '{"source":"resume"}'
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif ! contains "$out" FRESH_A; then
    bad "$name" "the startup|resume entry did not run for source resume"
  elif contains "$out" FRESH_B; then
    bad "$name" "the startup-only entry ran for source resume"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

cloud_startup4() {
  name="cloud_startup4: an unreadable CS_HOOK_INPUT takes source startup, so both startup entries run in order"
  h=$(new_home); co="$work/cloud_startup4-checkout"
  hookfix_checkout "$co"
  hookfix_install "$h" "$co" 'not json'
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif ! in_order "$out" FRESH_A FRESH_B; then
    bad "$name" "the startup entries did not both run in order for an unreadable CS_HOOK_INPUT"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# The generated refresh hook, run as Claude Code runs it with a resume on stdin, passes that source on to install.sh.
cloud_startup5() {
  name="cloud_startup5: the refresh hook in settings.json passes its stdin to install.sh, so a resume runs only the startup|resume entry"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  h=$(new_home); co="$work/cloud_startup5-checkout"
  hookfix_checkout "$co"
  hookfix_install "$h" "$co"
  refresh=$(jq -r '.hooks.SessionStart[-1].hooks[0].command' "$h/.claude-cfg/settings.json" 2>/dev/null)
  if [ "$rc" -ne 0 ]; then
    bad "$name" "the first install exited $rc: $err"
  elif [ -z "$refresh" ]; then
    bad "$name" "the generated settings.json has no refresh hook command"
  else
    stub="$work/cloud_startup5-bin"; mkdir -p "$stub"
    printf '#!/bin/sh\ncat "%s"\n' "$co/install.sh" > "$stub/curl"; chmod +x "$stub/curl"
    hk_so=$(mktemp "$work/hk-out.XXXXXX")
    ( cd "$co" && printf '%s' '{"source":"resume"}' | env -i "$REG_STUB_ENV" PATH="$stub:$PATH" HOME="$h" \
        CLAUDE_CONFIG_DIR="$h/.claude-cfg" CLAUDE_CODE_REMOTE=true CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
        sh -c "$refresh" > "$hk_so" 2>&1 ); hook_rc=$?
    hook_out=$(cat "$hk_so")
    if ! contains "$hook_out" FRESH_A; then
      bad "$name" "the refresh hook ran with source resume, and the startup|resume entry did not run (rc $hook_rc)"
    elif contains "$hook_out" FRESH_B; then
      bad "$name" "the refresh hook ran with source resume, and the startup-only entry ran"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}

# A run entry gets CLAUDE_CODE_REMOTE=true even when the install's own environment lacks it.
# Green on the builder's first try: the run already sets it. Its red would need a mutant.
cloud_startup6() {
  name="cloud_startup6: a run entry gets CLAUDE_CODE_REMOTE=true even when the install's own environment lacks it"
  h=$(new_home); co="$work/cloud_startup6-checkout"
  cat > "$work/cloud_startup6-settings.json" <<'JSON'
{"hooks": {"SessionStart": [
  {"matcher": "startup", "hooks": [{"type": "command", "command": "echo \"REMOTE=${CLAUDE_CODE_REMOTE:-unset}\""}]}
]}}
JSON
  hookfix_checkout "$co" "$work/cloud_startup6-settings.json"
  hk_envrun "$co" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg"
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif ! printf '%s\n' "$out" | grep -qxF 'REMOTE=true'; then
    bad "$name" "the run entry did not see CLAUDE_CODE_REMOTE=true"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# Entries with matcher "", "*" or no matcher key fire for every source, so install runs them too.
cloud_startup7() {
  name="cloud_startup7: SessionStart entries with matcher empty, * or no matcher key run in install"
  h=$(new_home); co="$work/cloud_startup7-checkout"
  cat > "$work/cloud_startup7-settings.json" <<'JSON'
{"hooks": {"SessionStart": [
  {"matcher": "", "hooks": [{"type": "command", "command": "echo MATCH_EMPTY"}]},
  {"matcher": "*", "hooks": [{"type": "command", "command": "echo MATCH_STAR"}]},
  {"hooks": [{"type": "command", "command": "echo MATCH_MISSING"}]}
]}}
JSON
  hookfix_checkout "$co" "$work/cloud_startup7-settings.json"
  hookfix_install "$h" "$co" '{"source":"resume"}'
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif ! contains "$out" MATCH_EMPTY; then
    bad "$name" "the entry with matcher empty did not run"
  elif ! contains "$out" MATCH_STAR; then
    bad "$name" "the entry with matcher * did not run"
  elif ! contains "$out" MATCH_MISSING; then
    bad "$name" "the entry with no matcher key did not run"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# A run entry is cut at its own timeout field, the cut is logged, and the next entry still runs. The success
# marker is split in the command text, so the logged command never contains it.
cloud_startup8() {
  name="cloud_startup8: a run entry is cut at its timeout of 1 second, the cut is logged, and the next entry still runs"
  h=$(new_home); co="$work/cloud_startup8-checkout"
  cat > "$work/cloud_startup8-settings.json" <<'JSON'
{"hooks": {"SessionStart": [
  {"matcher": "startup", "hooks": [{"type": "command", "command": "sleep 20; echo \"SLOW\"\"_DONE\" #ENTRY_SLOW", "timeout": 1}]},
  {"matcher": "startup", "hooks": [{"type": "command", "command": "sh \"${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hooks/mark_b.sh\""}]}
]}}
JSON
  hookfix_checkout "$co" "$work/cloud_startup8-settings.json"
  hookfix_install "$h" "$co"
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif ! contains "$out" FRESH_B; then
    bad "$name" "the entry after the timed-out one did not run"
  elif contains "$out" SLOW_DONE; then
    bad "$name" "the entry ran past its timeout of 1 second"
  elif ! contains "$out" ENTRY_SLOW; then
    bad "$name" "the timed-out entry is not named in the install log"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# An entry with no timeout field gets the app's command-hook limit, not 10 seconds (decision hang-stop).
# install.sh bounds each entry by `timeout BOUND sh -c COMMAND`, so a stub `timeout` on PATH
# writes its arguments to a log and runs the entry at once: no real wait. The entry's own marker (#ENTRY_...) picks its
# line. A control entry with timeout 3 must log 3 first; the entry with no timeout must log the command-hook-timeout row
# of hooks/limits.json, read through its one reader. The stub runs other timeout calls (git's transfer bound) with
# the real timeout when there is one, so only the entries' bounds change.
cloud_startup9() {
  name="cloud_startup9: a run entry with no timeout field is bounded at the app's command-hook limit, and a control entry with timeout 3 at 3"
  if ! command -v python3 >/dev/null 2>&1; then skip "$name" "python3 not found"; return; fi
  h=$(new_home); co="$work/cloud_startup9-checkout"
  want=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import limits; print(limits.limit("command-hook-timeout"))' "$REPO_ROOT/hooks") || want=
  cat > "$work/cloud_startup9-settings.json" <<'JSON'
{"hooks": {"SessionStart": [
  {"matcher": "startup", "hooks": [{"type": "command", "command": "echo CTRL_DONE #ENTRY_CTRL", "timeout": 3}]},
  {"matcher": "startup", "hooks": [{"type": "command", "command": "echo NOTMO_DONE #ENTRY_NOTMO"}]}
]}}
JSON
  tmo_dir="$work/cloud_startup9-tmo"; mkdir -p "$tmo_dir"
  tmo_log="$work/cloud_startup9-bounds.txt"; : > "$tmo_log"
  old_path=$PATH
  printf '%s\n' '#!/bin/sh' "echo \"\$*\" >> '$tmo_log'" \
    'case "$*" in *"#ENTRY_"*) shift; exec "$@" ;; esac' \
    "real=\$(PATH='$old_path' command -v timeout 2>/dev/null) || real=" \
    'if [ -n "$real" ]; then exec "$real" "$@"; fi' \
    'shift; exec "$@"' > "$tmo_dir/timeout"
  chmod +x "$tmo_dir/timeout"
  hookfix_checkout "$co" "$work/cloud_startup9-settings.json"
  PATH="$tmo_dir:$PATH"
  hookfix_install "$h" "$co"
  PATH=$old_path
  ctrl=$(grep -F '#ENTRY_CTRL' "$tmo_log" | cut -d' ' -f1)
  notmo=$(grep -F '#ENTRY_NOTMO' "$tmo_log" | cut -d' ' -f1)
  if [ -z "$want" ]; then
    bad "$name" "hooks/limits.py could not read the command-hook-timeout row"
  elif [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif [ "$ctrl" != 3 ]; then
    bad "$name" "the control entry with timeout 3 was bounded at '$ctrl', want 3: install.sh does not read its timeout field"
  elif [ "$notmo" != "$want" ]; then
    bad "$name" "the entry with no timeout field was bounded at '$notmo', want $want (the command-hook-timeout row): the app's limit should apply, not 10 seconds"
  elif ! contains "$out" NOTMO_DONE; then
    bad "$name" "the entry with no timeout field did not run"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# Matchers are anchored: startup|re does not run for resume. The anchor also applies to the cloud settings.json:
# startup_x does not fire on startup, so it stays there.
cloud_startup10() {
  name="cloud_startup10: an anchored matcher does not run for another source, and a matcher that only contains startup stays in the cloud settings.json"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  h=$(new_home); co="$work/cloud_startup10-checkout"
  cat > "$work/cloud_startup10-settings.json" <<'JSON'
{"hooks": {"SessionStart": [
  {"matcher": "startup|re", "hooks": [{"type": "command", "command": "echo FRESH_R"}]},
  {"matcher": "startup_x", "hooks": [{"type": "command", "command": "echo KEPT_X"}]}
]}}
JSON
  hookfix_checkout "$co" "$work/cloud_startup10-settings.json"
  hookfix_install "$h" "$co" '{"source":"resume"}'
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $err"
  elif contains "$out" FRESH_R; then
    bad "$name" "the startup|re entry ran for source resume: the matcher is not anchored"
  elif [ "$(jq '[.hooks.SessionStart[] | select(.matcher == "startup_x")] | length' "$h/.claude-cfg/settings.json" 2>/dev/null)" != 1 ]; then
    bad "$name" "startup_x was dropped from the cloud settings.json, though it does not fire on startup"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# Local mode writes settings.json in place as a regular copy, and runs no startup entry.
cloud_startup_local1() {
  name="cloud_startup_local1 (green control): a local install writes settings.json as a copy and runs no startup entry"
  h=$(new_home); co="$work/cloud_startup_local1-checkout"
  hookfix_checkout "$co"
  local_out=$(run_local_install "$co" "$h" "$h/.claude-cfg")
  if [ -L "$h/.claude-cfg/settings.json" ]; then
    bad "$name" "$h/.claude-cfg/settings.json is a symlink, not a regular file"
  elif ! cmp -s "$h/.claude-cfg/settings.json" "$co/settings.json"; then
    bad "$name" "$h/.claude-cfg/settings.json is not a copy of the checkout's settings.json"
  elif contains "$local_out" FRESH_A || contains "$local_out" FRESH_B; then
    bad "$name" "a local install ran a startup entry"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# playwright_checkout DIR: a checkout with install.sh and a package-lock.json, so a local install reaches the Playwright install.
# Not hookfix_checkout: its copy_tracked lists files with git ls-files, which a red run's copy (no .git) cannot do.
playwright_checkout() {
  make_checkout "$1" "# playwright content"
  cp "$INSTALL_SH" "$1/install.sh"
  ( cd "$1" && printf '{}\n' > package-lock.json && git add -A && git commit -q -m lock )
}
# playwright_local CO HOME NAME UNAME [VAR=VALUE]...: a local install of CO under the uname stub UNAME, with npm and npx stubs
# first on PATH. LOCALAPPDATA is HOME/LocalAppData, not the Windows fallback HOME/AppData/Local, so a line that names the
# fallback fails. Each VAR=VALUE is set for that install's child process only: the install reads it, and this shell never
# sets it. env -i strips every other variable. A defaults that fails and writes nothing comes first on PATH, so a macOS
# install never reads or writes the real Xcode preference.
# Sets pw_out (stdout and stderr), pw_rc and pw_calls (the npx stub's record).
playwright_local() {
  pl_co="$1"; pl_h="$2"; pl_name="$3"; pl_uname="$4"; shift 4
  pw_bin="$work/$pl_name-uname"; pw_npm="$work/$pl_name-npm"
  make_uname_stub "$pw_bin" "$pl_uname"
  printf '#!/bin/sh\nexit 1\n' > "$pw_bin/defaults"
  chmod +x "$pw_bin/defaults"
  npm_stub_bin "$pw_npm"
  [ -z "${PW_NPM_TREE:-}" ] || npm_tree_stub "$pw_npm"
  mkdir -p "$pl_h/AppData/Local" "$pl_h/LocalAppData"
  pw_out=$(cd "$pl_co" && env -i "$REG_STUB_ENV" PATH="$pw_bin:$pw_npm:$PATH" HOME="$pl_h" CLAUDE_CONFIG_DIR="$pl_h/.claude-cfg" \
    LOCALAPPDATA="$pl_h/LocalAppData" "$@" bash ./install.sh 2>&1); pw_rc=$?
  pw_calls="$pw_npm/npx.calls"
}
# pw_land: the lines of pw_out that say where the browsers land. Sets land_n (how many) and land_line (the first one).
pw_land() {
  land_n=$(printf '%s\n' "$pw_out" | grep -c 'playwright browsers land in')
  land_line=$(printf '%s\n' "$pw_out" | grep -m 1 'playwright browsers land in')
}

# ---- playwright, Windows: the browser install logs one line that says where the browsers land ----
# With no PLAYWRIGHT_BROWSERS_PATH, a Windows install puts the browsers in %LOCALAPPDATA%\ms-playwright, so the line
# must name that path, not only the folder name.
tools_playwright1() {
  name="tools_playwright1: a Windows install logs one line that names the LOCALAPPDATA folder where the Playwright browsers land"
  h=$(new_home); co="$work/tools_playwright1-checkout"
  playwright_checkout "$co"
  playwright_local "$co" "$h" tools_playwright1 MINGW64_NT-10.0-26200
  if [ "$pw_rc" -ne 0 ]; then
    bad "$name" "the local install exited $pw_rc: $(printf '%s' "$pw_out" | tail -n 5 | tr '\n' ' ')"
  else
    pw_land
    if [ "$land_n" -ne 1 ]; then
      bad "$name" "$land_n lines say where the browsers land, not one"
    elif ! contains "$land_line" "$h/LocalAppData/ms-playwright"; then
      bad "$name" "the line '$land_line' does not name $h/LocalAppData/ms-playwright, the LOCALAPPDATA folder"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}
# Green control for tools_playwright1: the same install reaches the browser build, once, through npx.
tools_playwright2() {
  name="tools_playwright2 (green control): a Windows install runs playwright install chromium-headless-shell once"
  h=$(new_home); co="$work/tools_playwright2-checkout"
  playwright_checkout "$co"
  playwright_local "$co" "$h" tools_playwright2 MINGW64_NT-10.0-26200
  calls_n=$(grep -c 'playwright install chromium-headless-shell' "$pw_calls" 2>/dev/null)
  if [ "$pw_rc" -ne 0 ]; then
    bad "$name" "the local install exited $pw_rc"
  elif [ "$calls_n" != 1 ]; then
    bad "$name" "the npx stub recorded the browser install ${calls_n:-no} times, not once"
  elif ! contains "$pw_out" "playwright chromium-headless-shell installed"; then
    bad "$name" "the install did not log that the browser build ran"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# PLAYWRIGHT_BROWSERS_PATH=0 is playwright's sentinel for the browsers inside node_modules/playwright-core, so the line
# must name that folder and not the bare value 0.
tools_playwright3() {
  name="tools_playwright3: with PLAYWRIGHT_BROWSERS_PATH=0 a Windows install logs that the browsers land in node_modules/playwright-core/.local-browsers"
  h=$(new_home); co="$work/tools_playwright3-checkout"
  playwright_checkout "$co"
  playwright_local "$co" "$h" tools_playwright3 MINGW64_NT-10.0-26200 PLAYWRIGHT_BROWSERS_PATH=0
  if [ "$pw_rc" -ne 0 ]; then
    bad "$name" "the local install exited $pw_rc: $(printf '%s' "$pw_out" | tail -n 5 | tr '\n' ' ')"
  else
    pw_land
    if [ "$land_n" -ne 1 ]; then
      bad "$name" "$land_n lines say where the browsers land, not one"
    elif ! contains "$land_line" "node_modules/playwright-core/.local-browsers"; then
      bad "$name" "the line '$land_line' does not name node_modules/playwright-core/.local-browsers for PLAYWRIGHT_BROWSERS_PATH=0"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}
# With PLAYWRIGHT_BROWSERS_PATH set to a folder, the browsers land in that folder, so the line names it, not the platform default.
tools_playwright4() {
  name="tools_playwright4: with PLAYWRIGHT_BROWSERS_PATH set to a folder, a Windows install logs that the browsers land in that folder"
  h=$(new_home); co="$work/tools_playwright4-checkout"; want="$work/tools_playwright4-browsers"
  playwright_checkout "$co"
  playwright_local "$co" "$h" tools_playwright4 MINGW64_NT-10.0-26200 "PLAYWRIGHT_BROWSERS_PATH=$want"
  if [ "$pw_rc" -ne 0 ]; then
    bad "$name" "the local install exited $pw_rc: $(printf '%s' "$pw_out" | tail -n 5 | tr '\n' ' ')"
  else
    pw_land
    if [ "$land_n" -ne 1 ]; then
      bad "$name" "$land_n lines say where the browsers land, not one"
    elif ! contains "$land_line" "$want"; then
      bad "$name" "the line '$land_line' does not name $want, the folder in PLAYWRIGHT_BROWSERS_PATH"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}
# ---- playwright, macOS: with no PLAYWRIGHT_BROWSERS_PATH, the browsers line names the macOS default folder under HOME ----
# Its branch is Darwin, which no other playwright case reaches: each of them runs under a Windows uname.
tools_playwright5() {
  name="tools_playwright5: a macOS install logs one line that names HOME/Library/Caches/ms-playwright, the macOS default"
  h=$(new_home); co="$work/tools_playwright5-checkout"
  playwright_checkout "$co"
  playwright_local "$co" "$h" tools_playwright5 Darwin
  if [ "$pw_rc" -ne 0 ]; then
    bad "$name" "the local install exited $pw_rc: $(printf '%s' "$pw_out" | tail -n 5 | tr '\n' ' ')"
  else
    pw_land
    if [ "$land_n" -ne 1 ]; then
      bad "$name" "$land_n lines say where the browsers land, not one"
    elif ! contains "$land_line" "$h/Library/Caches/ms-playwright"; then
      bad "$name" "the line '$land_line' does not name $h/Library/Caches/ms-playwright, the macOS default"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}
# ---- playwright, Linux: with XDG_CACHE_HOME set, the browsers line names the folder under it ----
# The Linux branch: its cache folder is XDG_CACHE_HOME, else HOME/.cache. This case sets the variable, so a line that names HOME/.cache fails.
tools_playwright6() {
  name="tools_playwright6: a Linux install with XDG_CACHE_HOME set logs one line that names XDG_CACHE_HOME/ms-playwright"
  h=$(new_home); co="$work/tools_playwright6-checkout"; want="$work/tools_playwright6-xdg"
  playwright_checkout "$co"
  playwright_local "$co" "$h" tools_playwright6 Linux "XDG_CACHE_HOME=$want"
  if [ "$pw_rc" -ne 0 ]; then
    bad "$name" "the local install exited $pw_rc: $(printf '%s' "$pw_out" | tail -n 5 | tr '\n' ' ')"
  else
    pw_land
    if [ "$land_n" -ne 1 ]; then
      bad "$name" "$land_n lines say where the browsers land, not one"
    elif ! contains "$land_line" "$want/ms-playwright"; then
      bad "$name" "the line '$land_line' does not name $want/ms-playwright, the XDG_CACHE_HOME folder"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}

# npm_tree_stub DIR: replaces npm_stub_bin's stubs with ones that leave what the real tools leave, so a later install can
# find it. npm records its arguments in DIR/npm.calls. `npm ci` removes node_modules, then writes each locked package, the
# chromium-headless-shell and ffmpeg revisions in playwright-core/browsers.json, and npm's own
# node_modules/.package-lock.json (the lock's installed packages without the root entry). As npm does, it leaves an
# optional package of another platform out of both. With NPM_STUB_FAIL=1 it writes the packages only and exits 1. npx
# records its arguments in DIR/npx.calls; `playwright install chromium-headless-shell` writes that build and ffmpeg, which
# playwright fetches with it, each with its INSTALLATION_COMPLETE marker, where playwright puts them, and --dry-run only
# prints those folders. Both read browsers.json as playwright does.
npm_tree_stub() {
  cat > "$1/npm" <<'STUB'
#!/usr/bin/env python3
import json, os, shutil, sys
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "npm.calls"), "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
if sys.argv[1:2] != ["ci"]:
    sys.exit(0)
lock = json.load(open("package-lock.json"))
shutil.rmtree("node_modules", ignore_errors=True)
os.makedirs("node_modules")
packages = {k: v for k, v in lock["packages"].items()
            if k and not (v.get("optional") and "os" in v and sys.platform not in v["os"])}
for path, meta in packages.items():
    os.makedirs(path)
    with open(os.path.join(path, "package.json"), "w") as f:
        json.dump({"name": path.split("node_modules/")[-1], "version": meta["version"]}, f)
with open("node_modules/playwright-core/browsers.json", "w") as f:
    json.dump({"browsers": [{"name": "chromium-headless-shell", "revision": "1248", "installByDefault": True},
                            {"name": "ffmpeg", "revision": "1013", "installByDefault": True}]}, f)
if os.environ.get("NPM_STUB_FAIL") == "1":
    sys.exit(1)
lock["packages"] = packages
with open("node_modules/.package-lock.json", "w") as f:
    json.dump(lock, f, indent=2)
STUB
  cat > "$1/npx" <<'STUB'
#!/usr/bin/env python3
import json, os, subprocess, sys
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "npx.calls"), "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
if sys.argv[1:3] != ["playwright", "install"]:
    sys.exit(0)
revs = {b["name"]: b["revision"] for b in json.load(open("node_modules/playwright-core/browsers.json"))["browsers"]}
var = os.environ.get
root = var("PLAYWRIGHT_BROWSERS_PATH")
if root == "0":
    root = os.path.abspath("node_modules/playwright-core/.local-browsers")
elif not root:
    system = subprocess.check_output(["uname", "-s"], text=True).strip()
    if system == "Darwin":
        cache = os.path.join(var("HOME"), "Library/Caches")
    elif system == "Linux":
        cache = var("XDG_CACHE_HOME") or os.path.join(var("HOME"), ".cache")
    else:
        cache = var("LOCALAPPDATA")
    root = os.path.join(cache, "ms-playwright")
for name in ("chromium-headless-shell", "ffmpeg"):
    build = os.path.join(root, name.replace("-", "_") + "-" + revs[name])
    if "--dry-run" in sys.argv:
        print("browser: " + name + "\n  Install location:    " + build)
        continue
    os.makedirs(build, exist_ok=True)
    open(os.path.join(build, "INSTALLATION_COMPLETE"), "w").close()
STUB
  chmod +x "$1/npm" "$1/npx"
}

# npmskip_setup NAME: a checkout with a lock of two packages, and a fresh HOME. Sets h, co and npmskip_name.
npmskip_setup() {
  npmskip_name=$1; h=$(new_home); co="$work/$1-checkout"
  playwright_checkout "$co"
  cat > "$co/package-lock.json" <<'LOCK'
{
  "name": "claude-settings",
  "lockfileVersion": 3,
  "requires": true,
  "packages": {
    "": {"name": "claude-settings", "dependencies": {"playwright-core": "1.64.1", "typescript": "5.9.3"}},
    "node_modules/playwright-core": {"version": "1.64.1"},
    "node_modules/typescript": {"version": "5.9.3"}
  }
}
LOCK
  printf '{"name": "claude-settings", "dependencies": {"playwright-core": "1.64.1", "typescript": "5.9.3"}}\n' > "$co/package.json"
  git -C "$co" add package.json package-lock.json && git -C "$co" commit -q -m packages
}
# npmskip_bump: the checkout's lock now wants another typescript.
npmskip_bump() { sed 's/5\.9\.3/5.9.4/g' "$co/package-lock.json" > "$co/lock.new" && mv "$co/lock.new" "$co/package-lock.json"; }
# npmskip_run [VAR=VALUE]...: one local install under a Linux uname with the tree stubs. Sets pw_out, pw_rc, and this
# run's own counts: n_ci (`npm ci` calls) and n_pw (browser installs, a --dry-run not counted).
npmskip_run() {
  rm -f "$work/$npmskip_name-npm/npm.calls" "$work/$npmskip_name-npm/npx.calls"
  PW_NPM_TREE=1
  playwright_local "$co" "$h" "$npmskip_name" Linux "$@"
  PW_NPM_TREE=
  n_ci=$(cat "$work/$npmskip_name-npm/npm.calls" 2>/dev/null | grep -c '^ci ')
  n_pw=$(cat "$pw_calls" 2>/dev/null | grep -v -- '--dry-run' | grep -c 'playwright install chromium-headless-shell')
}
# npmskip_want CI PW WHEN: the last run exited 0 and made CI `npm ci` calls and PW browser installs. Else it fails the case.
npmskip_want() {
  if [ "$pw_rc" -ne 0 ]; then
    bad "$name" "$3: the install exited $pw_rc: $(printf '%s' "$pw_out" | tail -n 5 | tr '\n' ' ')"
  elif [ "$n_ci" != "$1" ]; then
    bad "$name" "$3: npm ci ran $n_ci times, want $1"
  elif [ "$n_pw" != "$2" ]; then
    bad "$name" "$3: the browser install ran $n_pw times, want $2"
  else
    return 0
  fi
  return 1
}
# npmskip_primed [VAR=VALUE]...: a first install, then a second one with nothing changed, which runs neither step.
npmskip_primed() {
  npmskip_run "$@"
  npmskip_want 1 1 "FIXTURE first install" || return 1
  npmskip_run "$@"
  npmskip_want 0 0 "a second install with nothing changed"
}

# ---- npmskip1: an unchanged tree and a present browser build skip both steps, and one line says so for each ----
npmskip1() {
  name="npmskip1: a second local install with nothing changed skips npm ci and the browser install, and logs one line for each"
  npmskip_setup npmskip1
  if npmskip_primed; then
    ci_n=$(printf '%s\n' "$pw_out" | grep -c 'npm ci skipped.*package-lock\.json')
    pw_n=$(printf '%s\n' "$pw_out" | grep -c 'playwright install skipped.*chromium-headless-shell')
    if [ "$ci_n" != 1 ]; then
      bad "$name" "$ci_n lines hold 'npm ci skipped' and then package-lock.json, want one"
    elif [ "$pw_n" != 1 ]; then
      bad "$name" "$pw_n lines hold 'playwright install skipped' and then chromium-headless-shell, want one"
    elif contains "$pw_out" "npm ci ran in"; then
      bad "$name" "the install logs 'npm ci ran' for a skipped npm ci"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}

# ---- npmskip2: a changed package-lock.json runs both steps again, though the browser build is present ----
npmskip2() {
  name="npmskip2: after package-lock.json changes, npm ci and the browser install run, and the next install skips again"
  npmskip_setup npmskip2
  if npmskip_primed; then
    npmskip_bump
    npmskip_run
    if npmskip_want 1 1 "package-lock.json changed"; then
      npmskip_run
      npmskip_want 0 0 "the install after the changed lock" && ok "$name"
    fi
  fi
  rm -rf "$h"
}

# ---- npmskip3: no node_modules, or no readable proof in it, runs npm ci ----
# The proof is whatever regular file the install trusts at the top of node_modules (npm's .package-lock.json, or a stamp):
# the case removes every one, then puts a folder in each one's place, which no read succeeds on, for root too.
npmskip3() {
  name="npmskip3: npm ci runs when node_modules is missing, or its proof files are missing or unreadable"
  npmskip_setup npmskip3
  if npmskip_primed; then
    rm -rf "$co/node_modules"
    npmskip_run
    if npmskip_want 1 1 "node_modules is missing"; then
      find "$co/node_modules" -maxdepth 1 -type f -exec rm -f {} +
      npmskip_run
      if npmskip_want 1 1 "the proof files in node_modules are missing"; then
        for f in "$co/node_modules"/.[!.]* "$co/node_modules"/*; do
          [ -f "$f" ] || continue
          rm -f "$f"; mkdir "$f"
        done
        npmskip_run
        npmskip_want 1 1 "the proof files in node_modules cannot be read" && ok "$name"
      fi
    fi
  fi
  rm -rf "$h"
}

# ---- npmskip4: a failed npm ci leaves no proof, so the next install runs it again ----
npmskip4() {
  name="npmskip4: after a failed npm ci, the next install with the same lock runs npm ci again"
  npmskip_setup npmskip4
  if npmskip_primed; then
    npmskip_bump
    npmskip_run NPM_STUB_FAIL=1
    if npmskip_want 1 0 "package-lock.json changed and npm ci fails"; then
      npmskip_run
      npmskip_want 1 1 "the install after a failed npm ci" && ok "$name"
    fi
  fi
  rm -rf "$h"
}

# ---- npmskip5: a browser build that is gone, half made or not checkable is installed again, with npm ci still skipped ----
npmskip5() {
  name="npmskip5: with npm ci skipped, the browser install runs when the wanted build is purged, has no completion marker, or cannot be checked"
  npmskip_setup npmskip5
  if npmskip_primed; then
    build="$h/.cache/ms-playwright/chromium_headless_shell-1248"
    if [ ! -f "$build/INSTALLATION_COMPLETE" ]; then
      bad "$name" "FIXTURE no build at $build"
    else
      # Another revision stays, as in a real cache: it is not the wanted build.
      mv "$build" "${build%1248}1200"
      npmskip_run
      if npmskip_want 0 1 "the wanted build is purged and an older one stays"; then
        rm -f "$build/INSTALLATION_COMPLETE"
        npmskip_run
        if npmskip_want 0 1 "the wanted build has no INSTALLATION_COMPLETE marker"; then
          printf 'not json\n' > "$co/node_modules/playwright-core/browsers.json"
          npmskip_run
          npmskip_want 0 1 "browsers.json cannot be parsed, so the check fails" && ok "$name"
        fi
      fi
    fi
  fi
  rm -rf "$h"
}

# ---- npmskip6: the build is looked for where PLAYWRIGHT_BROWSERS_PATH puts it ----
npmskip6() {
  name="npmskip6: the browser install is skipped or run by the build in the PLAYWRIGHT_BROWSERS_PATH folder, 0 included"
  npmskip_setup npmskip6
  if npmskip_primed "PLAYWRIGHT_BROWSERS_PATH=$work/npmskip6-browsers"; then
    # The build is in that folder only. A second folder holds none, though the first still does.
    npmskip_run "PLAYWRIGHT_BROWSERS_PATH=$work/npmskip6-empty"
    if npmskip_want 0 1 "PLAYWRIGHT_BROWSERS_PATH names a folder with no build"; then
      npmskip_run PLAYWRIGHT_BROWSERS_PATH=0
      if npmskip_want 0 1 "PLAYWRIGHT_BROWSERS_PATH=0 and no build in node_modules"; then
        npmskip_run PLAYWRIGHT_BROWSERS_PATH=0
        npmskip_want 0 0 "PLAYWRIGHT_BROWSERS_PATH=0 and the build in node_modules" && ok "$name"
      fi
    fi
  fi
  rm -rf "$h"
}

# ---- npmskip7: node_modules emptied of everything but dot files runs npm ci again ----
npmskip7() {
  name="npmskip7: after rm -rf node_modules/*, which leaves the dot files, npm ci runs"
  npmskip_setup npmskip7
  if npmskip_primed; then
    rm -rf "$co/node_modules"/*
    npmskip_run
    npmskip_want 1 1 "node_modules holds only its dot files" && ok "$name"
  fi
  rm -rf "$h"
}

# ---- npmskip8: one installed package gone runs npm ci again ----
npmskip8() {
  name="npmskip8: with one installed package's folder gone and the rest in place, npm ci runs"
  npmskip_setup npmskip8
  if npmskip_primed; then
    if [ ! -f "$co/node_modules/typescript/package.json" ]; then
      bad "$name" "FIXTURE no installed typescript in $co/node_modules"
    else
      rm -rf "$co/node_modules/typescript"
      npmskip_run
      npmskip_want 1 1 "node_modules/typescript is gone" && ok "$name"
    fi
  fi
  rm -rf "$h"
}

# ---- npmskip9: an optional package of another platform, absent as npm leaves it, keeps the skip ----
npmskip9() {
  name="npmskip9: (green control): a locked optional package of another platform is not installed, and the next install still skips"
  npmskip_setup npmskip9
  sed 's|"node_modules/typescript": {"version": "5.9.3"}|&,\
    "node_modules/other-os": {"version": "1.0.0", "optional": true, "os": ["aix"]}|' "$co/package-lock.json" > "$co/lock.new" &&
    mv "$co/lock.new" "$co/package-lock.json"
  git -C "$co" commit -q -am optional
  if npmskip_primed; then
    if ! grep -q 'node_modules/other-os' "$co/package-lock.json" || [ -e "$co/node_modules/other-os" ]; then
      bad "$name" "FIXTURE the lock does not name other-os, or npm installed it"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}

# ---- npmskip10: a changed package.json runs npm ci, though the lock is unchanged ----
npmskip10() {
  name="npmskip10: after package.json changes with package-lock.json unchanged, npm ci runs"
  npmskip_setup npmskip10
  if npmskip_primed; then
    printf '{"name": "claude-settings", "dependencies": {"playwright-core": "1.64.1", "typescript": "5.9.3", "left-pad": "1.3.0"}}\n' > "$co/package.json"
    npmskip_run
    npmskip_want 1 1 "package.json changed and the lock did not" && ok "$name"
  fi
  rm -rf "$h"
}

# ---- npmskip11: ffmpeg, which the same browser install fetches, is checked too ----
npmskip11() {
  name="npmskip11: with npm ci skipped and the headless shell whole, a missing or unmarked ffmpeg build runs the browser install"
  npmskip_setup npmskip11
  if npmskip_primed; then
    build="$h/.cache/ms-playwright/ffmpeg-1013"
    if [ ! -f "$build/INSTALLATION_COMPLETE" ]; then
      bad "$name" "FIXTURE no build at $build"
    else
      rm -rf "$build"
      npmskip_run
      if npmskip_want 0 1 "the ffmpeg build is gone and the headless shell is whole"; then
        rm -f "$build/INSTALLATION_COMPLETE"
        npmskip_run
        npmskip_want 0 1 "the ffmpeg build has no INSTALLATION_COMPLETE marker" && ok "$name"
      fi
    fi
  fi
  rm -rf "$h"
}

# relink_setup NAME: a checkout with 40 agent files and 5 skills, landed once by a local install. Sets h, co, cfg.
relink_setup() {
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/$1-checkout"
  make_checkout "$co" "# $1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  i=0
  while [ "$i" -lt 40 ]; do i=$((i + 1)); printf 'agent %s\n' "$i" > "$co/agents/rl$i.md"; done
  for i in 1 2 3 4 5; do mkdir -p "$co/skills/rl$i"; printf 'skill %s\n' "$i" > "$co/skills/rl$i/SKILL.md"; done
  ( cd "$co" && git add -A && git commit -q -m landed )
  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
}

# ---- readlink1: links that are already right cost no readlink start each ----
# The bound is 20: today's install starts at least one per landed file (45 here), and 20 leaves room for one batched
# read per landed folder and for reads that do not grow with the file count.
readlink1() {
  name="readlink1: a second local install with every link right starts at most 20 readlink processes for 45 landed entries"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"; return
  fi
  relink_setup readlink1
  bin="$work/readlink1-bin"; log="$work/readlink1-calls"
  mkdir -p "$bin"; : > "$log"
  printf '#!/bin/sh\necho "$*" >> "%s"\nexec "%s" "$@"\n' "$log" "$(command -v readlink)" > "$bin/readlink"
  chmod +x "$bin/readlink"
  if [ "$rc" -ne 0 ] || [ ! -L "$cfg/agents/rl40.md" ] || [ ! -L "$cfg/skills/rl5" ]; then
    bad "$name" "FIXTURE the first install exited $rc or landed no links: $(printf '%s' "$out" | tail -n 5 | tr '\n' ' ')"
  else
    out=$(run_local_install "$co" "$h" "$cfg" "$bin"); rc=$?
    n=$(wc -l < "$log" | tr -d ' ')
    if [ "$rc" -ne 0 ]; then
      bad "$name" "the second install exited $rc: $(printf '%s' "$out" | tail -n 5 | tr '\n' ' ')"
    elif [ "$n" -gt 20 ]; then
      bad "$name" "the second install started readlink $n times, want at most 20"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}

# ---- relink1: a link or file that is not the shipped link is replaced; a person's own name is left alone ----
# A link that reaches the right file by another path is rewritten too: the install record holds the checkout's path, and
# a later install removes a dropped file's link only while the link still reads as recorded.
relink1() {
  name="relink1: a local install replaces a wrong, dangling or other-path link and a file at a shipped name, and keeps a person's own names"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"; return
  fi
  relink_setup relink1
  if [ "$rc" -ne 0 ] || [ ! -L "$cfg/agents/rl1.md" ] || [ ! -L "$cfg/skills/rl1" ]; then
    bad "$name" "FIXTURE the first install exited $rc or landed no links: $(printf '%s' "$out" | tail -n 5 | tr '\n' ' ')"
    rm -rf "$h"; return
  fi
  alias="$work/relink1-alias"; ln -s "$co" "$alias"
  printf 'other\n' > "$h/other.md"
  ln -sfn "$h/other.md" "$cfg/agents/rl1.md"
  ln -sfn "$h/gone.md" "$cfg/agents/rl2.md"
  rm -f "$cfg/agents/rl3.md"; printf 'mine\n' > "$cfg/agents/rl3.md"
  ln -sfn "$alias/agents/rl4.md" "$cfg/agents/rl4.md"
  rm -f "$cfg/skills/rl1"; ln -s "$alias/skills/rl1" "$cfg/skills/rl1"
  printf 'mine\n' > "$cfg/agents/own.md"
  ln -s "$h/other.md" "$cfg/agents/own-link.md"
  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  wrong=
  for p in agents/rl1.md agents/rl2.md agents/rl3.md agents/rl4.md skills/rl1; do
    [ -L "$cfg/$p" ] && [ "$(readlink "$cfg/$p")" = "$co/$p" ] || wrong="$wrong $p"
  done
  if [ "$rc" -ne 0 ]; then
    bad "$name" "the second install exited $rc: $(printf '%s' "$out" | tail -n 5 | tr '\n' ' ')"
  elif [ -n "$wrong" ]; then
    bad "$name" "not a link to the checkout's own path:$wrong"
  elif [ "$(cat "$h/other.md")" != other ]; then
    bad "$name" "the file a wrong link pointed at was changed"
  elif [ -L "$cfg/agents/own.md" ] || [ "$(cat "$cfg/agents/own.md" 2>/dev/null)" != mine ]; then
    bad "$name" "a person's own file at a name the repo does not ship was changed"
  elif [ "$(readlink "$cfg/agents/own-link.md")" != "$h/other.md" ]; then
    bad "$name" "a person's own link at a name the repo does not ship was changed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- skills backups, cloud mode: a repeat run replaces its own copy, and a needed backup lands outside skills/ ----
# Each cloud run installs again, so a backup inside skills/ piled up and loaded as one more skill each.
skills_bak_setup() {
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/$1-checkout"
  make_checkout "$co" "# $1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$co/skills/fresh-prose"
  printf 'v1\n' > "$co/skills/fresh-prose/SKILL.md"
}
# SKILLS_BAK_PATH, when set, is the PATH of this run: a case puts a shim folder first on it.
skills_bak_run() {
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="${SKILLS_BAK_PATH:-$PATH}" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
        bash ./install.sh --cloud 2>&1); rc=$?
}

skills_bak1() {
  name="skills_bak1: two cloud runs leave no backup anywhere"
  skills_bak_setup skills_bak1
  skills_bak_run; skills_bak_run
  stray=$(find "$cfg" -name '*.bak.*' ! -name 'settings.json.bak.*' ! -name 'CLAUDE.md.bak.*' 2>/dev/null | head -n3)
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif has_bak "$cfg/skills"; then bad "$name" "skills/ holds a .bak.* entry: $(ls "$cfg/skills")"
  elif [ -n "$stray" ] || [ -n "$(ls "$cfg/backups/skills" 2>/dev/null)" ]; then bad "$name" "a backup was made: $stray $(ls "$cfg/backups/skills" 2>/dev/null)"
  elif [ "$(cat "$cfg/skills/fresh-prose/SKILL.md")" != "v1" ]; then bad "$name" "skill content wrong"
  else ok "$name"; fi
  rm -rf "$h"
}

# A hand edit of a linked skill is backed up, and never kept in skills/ (decision copy-mode-overwrites-no-backup, its skill
# paragraph: a skill backup goes to backups/skills/<name>.<time>, and a copy that is neither the recorded tree nor the
# source is backed up). A cloud run links each skill through its generation (decision install-hooks-whole), so the edit
# lands in the live generation's skills/<name>. The refresh backs that folder up, the new generation's skill is the
# shipped one, and an unedited skill gets no backup. The one-time move of an older real copy is skills2.
skills_bak2() {
  name="skills_bak2: a hand edit of a linked skill is backed up under backups/skills/, never kept in skills/; an unedited skill is not"
  skills_bak_setup skills_bak2
  mkdir -p "$co/skills/plain-skill"
  printf 'plain v1\n' > "$co/skills/plain-skill/SKILL.md"
  skills_bak_run
  if [ $rc -ne 0 ]; then
    bad "$name" "the first install exited $rc: $out"; rm -rf "$h"; return
  fi
  if [ ! -L "$cfg/skills/fresh-prose" ] || [ "$(cat "$cfg/skills/plain-skill/SKILL.md" 2>/dev/null)" != "plain v1" ]; then
    bad "$name" "scope: the skills did not land as links through the generation, so no edit reaches one"; rm -rf "$h"; return
  fi
  printf 'hand edit\n' > "$cfg/skills/fresh-prose/SKILL.md"
  skills_bak_run
  bak=$(ls -d "$cfg/backups/skills/"fresh-prose.* 2>/dev/null | head -n1)
  held=$(ls "$cfg/backups/skills" 2>/dev/null)
  edited=$(cat "$bak/SKILL.md" 2>/dev/null)
  misplaced=$(find -L "$cfg/skills" -type f -exec grep -l 'hand edit' {} + 2>/dev/null)
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif [ -z "$bak" ]; then bad "$name" "no backup of the hand-edited skill under backups/skills/ after the refresh"
  elif [ "$edited" != "hand edit" ]; then bad "$name" "the backup under $bak does not hold the hand edit"
  elif [ "$held" != "${bak##*/}" ]; then bad "$name" "backups/skills holds more than the edited skill: $held"
  elif has_bak "$cfg/skills"; then bad "$name" "skills/ holds a .bak.* entry: $(ls "$cfg/skills")"
  elif [ -n "$misplaced" ]; then bad "$name" "the hand edit is under skills/, not only in backups/skills/: $misplaced"
  elif [ "$(cat "$cfg/skills/fresh-prose/SKILL.md")" != "v1" ]; then bad "$name" "skills/fresh-prose is not the shipped content after the refresh"
  else ok "$name"; fi
  rm -rf "$h"
}

skills_bak3() {
  name="skills_bak3: a source change between cloud runs makes no backup"
  skills_bak_setup skills_bak3
  skills_bak_run
  printf 'v2\n' > "$co/skills/fresh-prose/SKILL.md"
  skills_bak_run
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif has_bak "$cfg/skills"; then bad "$name" "skills/ holds a .bak.* entry: $(ls "$cfg/skills")"
  elif [ -n "$(ls "$cfg/backups/skills" 2>/dev/null)" ]; then bad "$name" "a backup was made: $(ls "$cfg/backups/skills")"
  elif [ "$(cat "$cfg/skills/fresh-prose/SKILL.md")" != "v2" ]; then bad "$name" "skill was not refreshed to v2"
  else ok "$name"; fi
  rm -rf "$h"
}

skills_bak4() {
  name="skills_bak4: an old skills/x.bak.* is moved to backups/skills, content kept"
  skills_bak_setup skills_bak4
  mkdir -p "$cfg/skills/fresh-prose.bak.20260101000000"
  printf 'old backup\n' > "$cfg/skills/fresh-prose.bak.20260101000000/SKILL.md"
  skills_bak_run
  moved=$(ls -d "$cfg/backups/skills/"fresh-prose.bak.20260101000000 2>/dev/null | head -n1)
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif has_bak "$cfg/skills"; then bad "$name" "skills/ still holds a .bak.* entry: $(ls "$cfg/skills")"
  elif [ -z "$moved" ] || [ "$(cat "$moved/SKILL.md" 2>/dev/null)" != "old backup" ]; then bad "$name" "old backup not found intact under backups/skills"
  else ok "$name"; fi
  rm -rf "$h"
}

skills_bak5() {
  name="skills_bak5: a copy identical to the source, with no record, is replaced with no backup"
  skills_bak_setup skills_bak5
  mkdir -p "$cfg/skills/fresh-prose"
  printf 'v1\n' > "$cfg/skills/fresh-prose/SKILL.md"
  skills_bak_run
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif has_bak "$cfg/skills"; then bad "$name" "skills/ holds a .bak.* entry"
  elif [ -n "$(ls "$cfg/backups/skills" 2>/dev/null)" ]; then bad "$name" "a backup was made: $(ls "$cfg/backups/skills")"
  else ok "$name"; fi
  rm -rf "$h"
}

skills_bak6() {
  name="skills_bak6: a skill folder named x.bak.v2 stays in skills/"
  skills_bak_setup skills_bak6
  mkdir -p "$cfg/skills/foo.bak.v2"
  printf 'mine\n' > "$cfg/skills/foo.bak.v2/SKILL.md"
  skills_bak_run
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif [ "$(cat "$cfg/skills/foo.bak.v2/SKILL.md" 2>/dev/null)" != "mine" ]; then bad "$name" "foo.bak.v2 was moved out of skills/"
  else ok "$name"; fi
  rm -rf "$h"
}

# ---- skills backups, runtime files: a __pycache__ written into the live generation is not a hand edit ----
# A skill's script run through the live link writes __pycache__/*.pyc into the generation. Those files are not
# edits, so an unedited skill that holds one is not backed up.
skills_bak7() {
  name="skills_bak7: a __pycache__ file written into the live generation's skill is not a hand edit, so an unedited skill is not backed up"
  skills_bak_setup skills_bak7
  skills_bak_run
  if [ $rc -ne 0 ]; then bad "$name" "the first install exited $rc: $out"; rm -rf "$h"; return; fi
  live="$cfg/.cs-current/skills/fresh-prose"
  if [ ! -f "$live/SKILL.md" ]; then bad "$name" "scope: no live generation skill at $live"; rm -rf "$h"; return; fi
  mkdir -p "$live/__pycache__" && printf 'bytecode\n' > "$live/__pycache__/x.cpython-311.pyc"
  skills_bak_run
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif [ -n "$(ls "$cfg/backups/skills" 2>/dev/null)" ]; then bad "$name" "an unedited skill was backed up: $(ls "$cfg/backups/skills")"
  elif has_bak "$cfg/skills"; then bad "$name" "skills/ holds a .bak.* entry: $(ls "$cfg/skills")"
  elif [ "$(cat "$cfg/skills/fresh-prose/SKILL.md")" != "v1" ]; then bad "$name" "skill content wrong"
  else ok "$name"; fi
  rm -rf "$h"
}

# A hand edit of a skill file beside a __pycache__ file is still backed up: the runtime file does not hide the edit.
skills_bak8() {
  name="skills_bak8: a hand edit of a skill file beside a __pycache__ file is still backed up under backups/skills/"
  skills_bak_setup skills_bak8
  skills_bak_run
  if [ $rc -ne 0 ]; then bad "$name" "the first install exited $rc: $out"; rm -rf "$h"; return; fi
  live="$cfg/.cs-current/skills/fresh-prose"
  if [ ! -f "$live/SKILL.md" ]; then bad "$name" "scope: no live generation skill at $live"; rm -rf "$h"; return; fi
  mkdir -p "$live/__pycache__" && printf 'bytecode\n' > "$live/__pycache__/x.cpython-311.pyc"
  printf 'hand edit\n' > "$cfg/skills/fresh-prose/SKILL.md"
  skills_bak_run
  bak=$(ls -d "$cfg/backups/skills/"fresh-prose.* 2>/dev/null | head -n1)
  held=$(ls "$cfg/backups/skills" 2>/dev/null)
  edited=$(cat "$bak/SKILL.md" 2>/dev/null)
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif [ -z "$bak" ]; then bad "$name" "no backup of the hand-edited skill under backups/skills/ after the refresh"
  elif [ "$edited" != "hand edit" ]; then bad "$name" "the backup under $bak does not hold the hand edit"
  elif [ "$held" != "${bak##*/}" ]; then bad "$name" "backups/skills holds more than the edited skill: $held"
  elif has_bak "$cfg/skills"; then bad "$name" "skills/ holds a .bak.* entry: $(ls "$cfg/skills")"
  elif [ "$(cat "$cfg/skills/fresh-prose/SKILL.md")" != "v1" ]; then bad "$name" "skills/fresh-prose is not the shipped content after the refresh"
  else ok "$name"; fi
  rm -rf "$h"
}

# A refresh whose switch fails after a hand-edited skill was backed up leaves that skill whole in the live generation:
# the backup is a copy. A mv in its place would take the live folder out before the switch.
skills_bak9() {
  name="skills_bak9: a refresh that fails at the switch, after a hand-edited skill is backed up, leaves that skill whole in the live generation"
  skills_bak_setup skills_bak9
  printf 'helper\n' > "$co/skills/fresh-prose/helper.txt"
  skills_bak_run
  if [ $rc -ne 0 ]; then bad "$name" "the first install exited $rc: $out"; rm -rf "$h"; return; fi
  live="$cfg/.cs-current/skills/fresh-prose"
  if [ "$(cat "$live/SKILL.md" 2>/dev/null)" != "v1" ] || [ "$(cat "$live/helper.txt" 2>/dev/null)" != "helper" ]; then
    bad "$name" "scope: the live generation's skill is not the shipped one"; rm -rf "$h"; return
  fi
  printf 'hand edit\n' > "$cfg/skills/fresh-prose/SKILL.md"
  before_gen=$(readlink "$cfg/.cs-current")
  fake="$work/skills_bak9-bin"; mkdir -p "$fake"
  real_mv=$(command -v mv)
  printf '#!/bin/sh\ncase "$*" in *.cs-current.cs-new*) echo "mv: injected failure" >&2; exit 1;; esac\nexec %s "$@"\n' "$real_mv" > "$fake/mv"
  chmod +x "$fake/mv"
  SKILLS_BAK_PATH="$fake:$PATH"; skills_bak_run; SKILLS_BAK_PATH=
  bak=$(ls -d "$cfg/backups/skills/"fresh-prose.* 2>/dev/null | head -n1)
  if ! printf '%s\n' "$out" | grep -q 'injected failure'; then bad "$name" "scope: the injected switch failure did not happen, so the case proves nothing: $out"
  elif [ -z "$bak" ]; then bad "$name" "scope: no backup was made before the failure, so the failure was not after the backup"
  elif [ $rc -eq 0 ]; then bad "$name" "install.sh exited 0 although the switch failed"
  elif [ "$(readlink "$cfg/.cs-current")" != "$before_gen" ]; then bad "$name" "the live generation moved although the switch failed"
  elif [ "$(cat "$live/SKILL.md" 2>/dev/null)" != "hand edit" ] || [ "$(cat "$live/helper.txt" 2>/dev/null)" != "helper" ]; then
    bad "$name" "the hand-edited skill is not whole in the live generation after the failed refresh"
  else ok "$name"; fi
  rm -rf "$h"
}

# A failed backup fails the run: backups/skills is a file, so the hand-edited skill cannot be backed up. The run exits
# non-zero, the live generation stays as it was, its new generation folder is removed, and the edit stays in the live skill.
skills_bak10() {
  name="skills_bak10: a refresh whose backup of a hand-edited skill fails exits non-zero, keeps the live generation, removes its new generation, and keeps the edit"
  skills_bak_setup skills_bak10
  skills_bak_run
  if [ $rc -ne 0 ]; then bad "$name" "the first install exited $rc: $out"; rm -rf "$h"; return; fi
  live="$cfg/.cs-current/skills/fresh-prose"
  if [ ! -f "$live/SKILL.md" ]; then bad "$name" "scope: no live generation skill at $live"; rm -rf "$h"; return; fi
  printf 'hand edit\n' > "$cfg/skills/fresh-prose/SKILL.md"
  mkdir -p "$cfg/backups" && printf 'not a folder\n' > "$cfg/backups/skills"
  before_gen=$(readlink "$cfg/.cs-current")
  before_installs=$(ls -A "$cfg/installs")
  skills_bak_run
  if [ $rc -eq 0 ]; then bad "$name" "install.sh exited 0 although its backup failed: $out"
  elif ! printf '%s\n' "$out" | grep -q 'could not back up'; then bad "$name" "the run did not fail at the backup: $(install_problems)"
  elif [ "$(readlink "$cfg/.cs-current")" != "$before_gen" ]; then bad "$name" "the live generation moved although the backup failed"
  elif [ "$(ls -A "$cfg/installs")" != "$before_installs" ]; then bad "$name" "a generation folder was left after the failed refresh: $(ls -A "$cfg/installs")"
  elif [ "$(cat "$live/SKILL.md" 2>/dev/null)" != "hand edit" ] || [ "$(cat "$cfg/skills/fresh-prose/SKILL.md" 2>/dev/null)" != "hand edit" ]; then
    bad "$name" "the hand edit is not in the live skill after the failed refresh"
  else ok "$name"; fi
  rm -rf "$h"
}

# ---- copy-mode case: a fake `ln` that copies instead of linking must not pile up .bak entries
# across repeated runs. Git Bash's `ln -sfn` on a Windows account without symlink rights makes a
# real copy, so the next run sees a real file/dir where land_dir()/land_skills_dir() expect a
# symlink, and backs it up before copying again. A stub `ln` first on PATH that always copies
# reproduces this without a no-symlink-rights host.
# settings.json is written in place: a repeat run backs it up only when its content differs from what
# the last install wrote (a user or app edit), and keeps only the newest settings.json.bak.*. Skill
# and agent copies still leave no .bak entries.
# The real ln, captured before any stub dir goes first on PATH.
REAL_LN=$(command -v ln)
# make_msys_ln_bin DIR LOG: an ln that appends to LOG the MSYS value each call sees (unset when MSYS is not exported),
# then runs the real ln. The check reads the environment each link ran in, never install.sh's log text.
make_msys_ln_bin() {
  mkdir -p "$1"
  cat > "$1/ln" <<EOF
#!/bin/sh
echo "\${MSYS-unset}" >> "$2"
exec "$REAL_LN" "\$@"
EOF
  chmod +x "$1/ln"
}

# make_fake_ln_bin DIR [FAIL_PATTERN]: a stub `ln` that copies instead of linking. With FAIL_PATTERN, a call
# whose arguments match it fails with exit 1 and appends its arguments to DIR/refused; every other call copies.
make_fake_ln_bin() {
  stub_bin="$1"
  mkdir -p "$stub_bin"
  {
    echo '#!/bin/sh'
    if [ -n "${2-}" ]; then
      printf 'case "$*" in\n  %s) echo "$*" >> "%s/refused"; echo "ln: injected failure" >&2; exit 1 ;;\nesac\n' "$2" "$stub_bin"
    fi
    cat <<'EOF'
# usage: ln -sfn <target> <linkname>  (flags ignored; copies instead of linking)
last1=""; last2=""
for a in "$@"; do
  case "$a" in
    -*) continue ;;
  esac
  last1="$last2"
  last2="$a"
done
target="$last1"; dest="$last2"
[ -n "$dest" ] || exit 1
rm -rf "$dest"
cp -R "$target" "$dest"
EOF
  } > "$stub_bin/ln"
  chmod +x "$stub_bin/ln"
}

copymode_case1() {
  name="copymode1: two runs under a copying \`ln\` leave no skill/agent .bak, no settings.json.bak for an unedited settings.json, settings.json rewritten in place, and land current content"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/copymode1-checkout"
  make_checkout "$co" "# copymode1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$co/skills/sample-skill"
  printf 'v1\n' > "$co/skills/sample-skill/SKILL.md"
  printf 'agent v1\n' > "$co/agents/sample.md"

  fake_bin="$work/copymode1-bin"
  make_fake_ln_bin "$fake_bin"
  run1=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$fake_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
         bash ./install.sh 2>&1); rc1=$?
  ino1=$(ls -i "$cfg/settings.json" 2>/dev/null | awk '{print $1}')

  # Change a skill's source content, and the settings.json source, between runs, the way a
  # real `git pull` would. Nobody edited the settings.json copy run 1 wrote, so run 2 backs up nothing.
  printf 'v2\n' > "$co/skills/sample-skill/SKILL.md"
  printf '{"v": 2}\n' > "$co/settings.json"

  run2=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$fake_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
         bash ./install.sh 2>&1); rc2=$?

  baks=$(find "$cfg" -name '*.bak.*' ! -name 'settings.json.bak.*' 2>/dev/null)
  sbak_count=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')
  ino2=$(ls -i "$cfg/settings.json" 2>/dev/null | awk '{print $1}')
  settings_got=$(cat "$cfg/settings.json" 2>/dev/null)
  skill_got=$(cat "$cfg/skills/sample-skill/SKILL.md" 2>/dev/null)
  agent_got=$(cat "$cfg/agents/sample.md" 2>/dev/null)
  agent_src=$(cat "$co/agents/sample.md" 2>/dev/null)

  if [ $rc1 -ne 0 ]; then
    bad "$name" "run 1 exited $rc1: $run1"
  elif [ $rc2 -ne 0 ]; then
    bad "$name" "run 2 exited $rc2: $run2"
  elif [ -n "$baks" ]; then
    bad "$name" "run 2 left skill/agent .bak entries under $cfg:$baks"
  elif [ "$sbak_count" != 0 ]; then
    bad "$name" "expected no settings.json.bak.* after run 2 (the copy was not edited), found $sbak_count"
  elif [ -L "$cfg/settings.json" ]; then
    bad "$name" "settings.json is a symlink after run 2, not a regular file"
  elif [ -z "$ino1" ] || [ "$ino1" != "$ino2" ]; then
    bad "$name" "settings.json was replaced, not written in place (inode [$ino1] became [$ino2])"
  elif [ "$settings_got" != '{"v": 2}' ]; then
    bad "$name" "settings.json holds [$settings_got] after run 2, source changed to {\"v\": 2}"
  elif [ ! -f "$cfg/skills/sample-skill/SKILL.md" ]; then
    bad "$name" "$cfg/skills/sample-skill/SKILL.md does not exist after run 2"
  elif [ "$skill_got" != "v2" ]; then
    bad "$name" "sample-skill/SKILL.md holds [$skill_got] after run 2, source changed to v2"
  elif [ "$agent_got" != "$agent_src" ]; then
    bad "$name" "agents/sample.md [$agent_got] does not match source [$agent_src] after run 2"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- backup cases: a person's own CLAUDE.md or settings.json is never lost ------------------
backup_case1() {
  name="backup1: a pre-existing CLAUDE.md with its own content is backed up before the pointer replaces it"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/backup1-checkout"
  make_checkout "$co" "# backup1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg"
  printf 'my own notes\n' > "$cfg/CLAUDE.md"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  bak=$(ls "$cfg"/CLAUDE.md.bak.* 2>/dev/null | head -n1)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ -z "$bak" ]; then
    bad "$name" "no CLAUDE.md.bak.* file; the person's own CLAUDE.md was overwritten"
  elif [ "$(cat "$bak")" != "my own notes" ]; then
    bad "$name" "the backup does not hold the original content"
  elif grep -q "my own notes" "$cfg/CLAUDE.md"; then
    bad "$name" "CLAUDE.md still holds the old content, no pointer written"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

backup_case2() {
  name="backup2: a pre-existing real settings.json is moved to settings.json.orig on the first install, and settings.json is then a regular copy of the source"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/backup2-checkout"
  make_checkout "$co" "# backup2 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg"
  printf '{"mine": true}\n' > "$cfg/settings.json"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  orig=$(cat "$cfg/settings.json.orig" 2>/dev/null)
  bak_count=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$orig" != '{"mine": true}' ]; then
    bad "$name" "no settings.json.orig holding the person's own settings.json: [$orig]"
  elif [ "$bak_count" != 0 ]; then
    bad "$name" "the first install wrote a settings.json.bak.*; the first-ever settings.json belongs in settings.json.orig"
  elif [ -L "$cfg/settings.json" ]; then
    bad "$name" "settings.json is a symlink after install, not a regular file"
  elif ! cmp -s "$cfg/settings.json" "$co/settings.json"; then
    bad "$name" "settings.json is not a copy of the checkout's settings.json"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- settings.json repeat-run cases -------------------------------------------------------------
# On a repeat local install (the first-run marker exists), a settings.json whose content differs from
# what the last install wrote is backed up before it is overwritten in place, and only the newest
# settings.json.bak.* is kept. Backups of other files are never touched. A settings.json that already
# holds the source gets no backup.
settings_repeat_case1() {
  name="settings_repeat1: repeat run backs up an edited settings.json, then writes the source copy"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/settings_repeat1-checkout"
  make_checkout "$co" "# settings_repeat1 content"
  cp "$INSTALL_SH" "$co/install.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  rm -f "$cfg/settings.json"
  printf '{"old": 1}\n' > "$cfg/settings.json"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?
  bak=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | head -n1)
  bak_count=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ ! -e "$cfg/.claude-settings-installed" ]; then
    bad "$name" "setup error: the first-run marker is missing, so run 2 was not a repeat run"
  elif [ "$bak_count" != 1 ]; then
    bad "$name" "expected one settings.json.bak.* after the repeat run, found $bak_count"
  elif [ "$(cat "$bak")" != '{"old": 1}' ]; then
    bad "$name" "the backup holds [$(cat "$bak")], expected the old settings.json content"
  elif [ -L "$cfg/settings.json" ]; then
    bad "$name" "settings.json is a symlink after the repeat run, not a regular file"
  elif ! cmp -s "$cfg/settings.json" "$co/settings.json"; then
    bad "$name" "settings.json is not a copy of the checkout's settings.json"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

settings_repeat_case2() {
  name="settings_repeat2: repeat run keeps only the newest settings.json.bak.*"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/settings_repeat2-checkout"
  make_checkout "$co" "# settings_repeat2 content"
  cp "$INSTALL_SH" "$co/install.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  printf '{"older": "first"}\n' > "$cfg/settings.json.bak.20260101000000.1001"
  printf '{"older": "second"}\n' > "$cfg/settings.json.bak.20260301000000.1002"
  rm -f "$cfg/settings.json"
  printf '{"old": 2}\n' > "$cfg/settings.json"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?
  newest=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | head -n1)
  bak_count=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$bak_count" != 1 ]; then
    bad "$name" "expected one settings.json.bak.* after the repeat run, found $bak_count"
  elif [ -e "$cfg/settings.json.bak.20260101000000.1001" ] || [ -e "$cfg/settings.json.bak.20260301000000.1002" ]; then
    bad "$name" "an older settings.json.bak.* survived the repeat run"
  elif [ "$(cat "$newest")" != '{"old": 2}' ]; then
    bad "$name" "the newest backup holds [$(cat "$newest")], expected the content run 2 replaced"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

settings_repeat_case3() {
  name="settings_repeat3: the settings.json prune leaves CLAUDE.md.bak.* and other .bak files alone"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/settings_repeat3-checkout"
  make_checkout "$co" "# settings_repeat3 content"
  cp "$INSTALL_SH" "$co/install.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  printf 'old claude backup\n' > "$cfg/CLAUDE.md.bak.20260101000000"
  mkdir -p "$cfg/hooks"
  printf 'old hook backup\n' > "$cfg/hooks/manual.sh.bak.20260101000000"
  rm -f "$cfg/settings.json"
  printf '{"plain": 3}\n' > "$cfg/settings.json"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?
  claude_bak=$(cat "$cfg/CLAUDE.md.bak.20260101000000" 2>/dev/null)
  hook_bak=$(cat "$cfg/hooks/manual.sh.bak.20260101000000" 2>/dev/null)
  bak=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | head -n1)
  bak_count=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$claude_bak" != 'old claude backup' ]; then
    bad "$name" "CLAUDE.md.bak.20260101000000 was removed or changed: [$claude_bak]"
  elif [ "$hook_bak" != 'old hook backup' ]; then
    bad "$name" "hooks/manual.sh.bak.20260101000000 was removed or changed: [$hook_bak]"
  elif [ "$bak_count" != 1 ]; then
    bad "$name" "expected one settings.json.bak.* after the repeat run, found $bak_count"
  elif [ "$(cat "$bak")" != '{"plain": 3}' ]; then
    bad "$name" "the settings.json backup holds [$(cat "$bak")], expected the plain settings.json"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# Two rows, one per link target. The unedited row: the target is the checkout's own settings.json, so nothing is backed
# up. The edited row (settings_repeat4_edited below): the target holds an app edit, so the edit is backed up first.
settings_repeat_case4() {
  settings_repeat4_unedited
  settings_repeat4_edited
}

settings_repeat4_unedited() {
  name="settings_repeat4: an old installer's link to the checkout is replaced by a regular copy, with no backup, the checkout's settings.json untouched, and old settings.json.bak.* stay"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/settings_repeat4-checkout"
  make_checkout "$co" "# settings_repeat4 content"
  cp "$INSTALL_SH" "$co/install.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  printf '{"older": "first"}\n' > "$cfg/settings.json.bak.20260101000000.1001"
  printf '{"older": "second"}\n' > "$cfg/settings.json.bak.20260301000000.1002"
  # The link an older installer left: settings.json pointing at the checkout's own file.
  rm -f "$cfg/settings.json"
  ln -s "$co/settings.json" "$cfg/settings.json"
  saved="$work/settings_repeat4-source.json"
  cp "$co/settings.json" "$saved"
  before=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | sort)
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?
  after=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | sort)

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -z "$before" ] || [ "$after" != "$before" ]; then
    bad "$name" "settings.json.bak.* set changed on a run that replaces a link: before [$before] after [$after]"
  elif [ "$(cat "$cfg/settings.json.bak.20260101000000.1001")" != '{"older": "first"}' ] || \
       [ "$(cat "$cfg/settings.json.bak.20260301000000.1002")" != '{"older": "second"}' ]; then
    bad "$name" "an old settings.json.bak.* changed content"
  elif [ -L "$cfg/settings.json" ]; then
    bad "$name" "settings.json is still a symlink after the repeat run, not a regular file"
  elif ! cmp -s "$cfg/settings.json" "$co/settings.json"; then
    bad "$name" "settings.json is not a copy of the checkout's settings.json"
  elif ! cmp -s "$co/settings.json" "$saved"; then
    bad "$name" "the checkout's settings.json changed: the install wrote through the old link"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# settings_repeat4_edited: an old installer's link whose target holds an app edit. The edit differs from the source and
# from the hash of the last write, so the repeat run backs it up to a settings.json.bak.* before it writes settings.json
# in place. The target is a file of its own, not the checkout's, and must be left as it was.
settings_repeat4_edited() {
  name="settings_repeat4 (edited target): an old installer's link whose target holds an app edit is replaced by a regular copy, the edit is saved to settings.json.bak.* first, and the link's target is left as it was"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/settings_repeat4e-checkout"
  make_checkout "$co" "# settings_repeat4 content"
  cp "$INSTALL_SH" "$co/install.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  tgt="$work/settings_repeat4e-app-target.json"
  printf '{"app": "edit"}\n' > "$tgt"
  rm -f "$cfg/settings.json"
  ln -s "$tgt" "$cfg/settings.json"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?
  edit_bak=""
  for f in "$cfg"/settings.json.bak.*; do
    if [ -e "$f" ] && [ "$(cat "$f")" = '{"app": "edit"}' ]; then edit_bak="$f"; fi
  done

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ ! -e "$cfg/.claude-settings-installed" ]; then
    bad "$name" "setup error: the first-run marker is missing, so run 2 was not a repeat run"
  elif [ -z "$edit_bak" ]; then
    bad "$name" "no settings.json.bak.* holds the app's edit: the link's target was replaced with no backup"
  elif [ -L "$cfg/settings.json" ]; then
    bad "$name" "settings.json is still a symlink after the repeat run, not a regular file"
  elif ! cmp -s "$cfg/settings.json" "$co/settings.json"; then
    bad "$name" "settings.json is not a copy of the checkout's settings.json"
  elif [ "$(cat "$tgt")" != '{"app": "edit"}' ]; then
    bad "$name" "the link's target changed: the install wrote through the old link"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- settings.json first-ever, clock and move cases ---------------------------------------------
# The first local install moves a plain settings.json to settings.json.orig. A repeat install backs
# up an edited settings.json to settings.json.bak.<stamp> and keeps only the newest. A later install never prunes or
# overwrites settings.json.orig. The stub bin below fixes the clock, so two runs share a stamp,
# logs each settings.json.bak.* move, and can make that move fail.
REAL_MV=$(command -v mv)
REAL_CP=$(command -v cp)
REAL_DATE=$(command -v date)

# $1 = stub bin dir, $2 = log file for settings.json.bak.* destinations, $3 = ok or fail.
# ln copies (copy mode: a repeat run finds a plain settings.json). date returns a fixed stamp.
# mv and cp log their last argument when it is a settings.json.bak.* path, and exit 1 in fail
# mode. The backup may be made by either, so both are stubbed. Every other call goes to the real tool.
make_settings_bin() {
  bin="$1"; log="$2"; mode="$3"
  make_fake_ln_bin "$bin"
  cat > "$bin/date" <<EOF
#!/bin/sh
case "\$*" in
  "+%Y%m%d%H%M%S") echo 20260301120000 ;;
  *) exec "$REAL_DATE" "\$@" ;;
esac
EOF
  cat > "$bin/mv" <<EOF
#!/bin/sh
case "\$*" in
  *settings.json.bak.*)
    for a in "\$@"; do d="\$a"; done
    printf '%s\n' "\$d" >> "$log"
    [ "$mode" = fail ] && exit 1
    ;;
esac
exec "$REAL_MV" "\$@"
EOF
  cat > "$bin/cp" <<EOF
#!/bin/sh
case "\$*" in
  *settings.json.bak.*)
    for a in "\$@"; do d="\$a"; done
    printf '%s\n' "\$d" >> "$log"
    [ "$mode" = fail ] && exit 1
    ;;
esac
exec "$REAL_CP" "\$@"
EOF
  chmod +x "$bin/date" "$bin/mv" "$bin/cp"
}

# $1 = checkout, $2 = HOME, $3 = CLAUDE_CONFIG_DIR, $4 = stub bin dir placed first on PATH.
run_with_bin() {
  ( cd "$1" && env -i "$REG_STUB_ENV" PATH="$4:$PATH" HOME="$2" CLAUDE_CONFIG_DIR="$3" bash ./install.sh 2>&1 )
}

orig_case1() {
  name="orig1: copy-mode runs 2 and 3 leave the user's first settings.json in .orig and no settings.json.bak.* (the copy was never edited)"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/orig1-checkout"
  make_checkout "$co" "# orig1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  log="$work/orig1-mv.log"; : > "$log"
  make_settings_bin "$work/orig1-bin" "$log" ok
  mkdir -p "$cfg"
  printf '{"mine": 1}\n' > "$cfg/settings.json"

  out1=$(run_with_bin "$co" "$h" "$cfg" "$work/orig1-bin"); rc1=$?
  out2=$(run_with_bin "$co" "$h" "$cfg" "$work/orig1-bin"); rc2=$?
  out3=$(run_with_bin "$co" "$h" "$cfg" "$work/orig1-bin"); rc3=$?
  orig=$(cat "$cfg/settings.json.orig" 2>/dev/null)
  bak_count=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ] || [ $rc3 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2 rc3=$rc3: $out1 / $out2 / $out3"
  elif [ "$orig" != '{"mine": 1}' ]; then
    bad "$name" "settings.json.orig holds [$orig], expected the user's own settings.json"
  elif [ "$bak_count" != 0 ]; then
    bad "$name" "expected no settings.json.bak.* after runs 2 and 3 (nobody edited the copy), found $bak_count"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

orig_case2() {
  name="orig2: a repeat run never prunes or overwrites an existing settings.json.orig"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/orig2-checkout"
  make_checkout "$co" "# orig2 content"
  cp "$INSTALL_SH" "$co/install.sh"
  log="$work/orig2-mv.log"; : > "$log"
  make_settings_bin "$work/orig2-bin" "$log" ok

  out1=$(run_with_bin "$co" "$h" "$cfg" "$work/orig2-bin"); rc1=$?
  printf '{"orig": "kept"}\n' > "$cfg/settings.json.orig"
  printf '{"older": "bak"}\n' > "$cfg/settings.json.bak.20260101000000.1001"
  printf '{"plain": 2}\n' > "$cfg/settings.json"
  out2=$(run_with_bin "$co" "$h" "$cfg" "$work/orig2-bin"); rc2=$?
  orig=$(cat "$cfg/settings.json.orig" 2>/dev/null)
  bak_count=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$orig" != '{"orig": "kept"}' ]; then
    bad "$name" "settings.json.orig changed to [$orig]"
  elif [ "$bak_count" != 1 ]; then
    bad "$name" "expected one settings.json.bak.* after the repeat run, found $bak_count"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

bakname_case1() {
  name="bakname1: repeat runs 2 and 3 in the same second back up to distinct names"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/bakname1-checkout"
  make_checkout "$co" "# bakname1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  log="$work/bakname1-mv.log"; : > "$log"
  make_settings_bin "$work/bakname1-bin" "$log" ok
  mkdir -p "$cfg"
  printf '{"mine": 2}\n' > "$cfg/settings.json"

  out1=$(run_with_bin "$co" "$h" "$cfg" "$work/bakname1-bin"); rc1=$?
  : > "$log"  # run 1 is the first install: its move to .orig is not a settings.json.bak.* move
  printf '{"second": 2}\n' > "$cfg/settings.json"
  out2=$(run_with_bin "$co" "$h" "$cfg" "$work/bakname1-bin"); rc2=$?
  printf '{"third": 3}\n' > "$cfg/settings.json"
  out3=$(run_with_bin "$co" "$h" "$cfg" "$work/bakname1-bin"); rc3=$?
  moves=$(grep -c . "$log")
  distinct=$(sort -u "$log" | grep -c .)
  newest=$(cat "$(ls "$cfg"/settings.json.bak.* 2>/dev/null | head -n1)" 2>/dev/null)

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ] || [ $rc3 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2 rc3=$rc3: $out1 / $out2 / $out3"
  elif [ "$moves" != 2 ]; then
    bad "$name" "expected two settings.json.bak.* moves (runs 2 and 3), logged $moves"
  elif [ "$distinct" != 2 ]; then
    bad "$name" "runs 2 and 3 both backed up to the same name [$(tr '\n' ' ' < "$log")]; the second overwrote the first"
  elif [ "$newest" != '{"third": 3}' ]; then
    bad "$name" "the surviving backup holds [$newest], expected the run 3 content"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

bakfail_case1() {
  name="bakfail1: a failed settings.json backup move exits non-zero, prunes nothing, leaves settings.json as it was"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/bakfail1-checkout"
  make_checkout "$co" "# bakfail1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  log="$work/bakfail1-mv.log"; : > "$log"
  make_settings_bin "$work/bakfail1-bin" "$log" fail

  out1=$(run_with_bin "$co" "$h" "$cfg" "$work/bakfail1-bin"); rc1=$?
  printf '{"older": "a"}\n' > "$cfg/settings.json.bak.20260101000000.1001"
  printf '{"older": "b"}\n' > "$cfg/settings.json.bak.20260301000000.1002"
  printf '{"keep": 3}\n' > "$cfg/settings.json"
  out2=$(run_with_bin "$co" "$h" "$cfg" "$work/bakfail1-bin"); rc2=$?
  older_a=$(cat "$cfg/settings.json.bak.20260101000000.1001" 2>/dev/null)
  older_b=$(cat "$cfg/settings.json.bak.20260301000000.1002" 2>/dev/null)
  current=$(cat "$cfg/settings.json" 2>/dev/null)

  if [ $rc1 -ne 0 ]; then
    bad "$name" "setup run 1 exited $rc1: $out1"
  elif [ $rc2 -eq 0 ]; then
    bad "$name" "install.sh exited 0 after the backup move failed, expected non-zero: $out2"
  elif [ "$older_a" != '{"older": "a"}' ] || [ "$older_b" != '{"older": "b"}' ]; then
    bad "$name" "an older settings.json.bak.* was pruned or changed after the failed move"
  elif [ "$current" != '{"keep": 3}' ]; then
    bad "$name" "settings.json was replaced after the failed move, now [$current]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# Prints the settings.json.bak.<14 digits>.<pid> files under $1, one per line. A legacy
# settings.json.bak.<14 digits> (no pid, written by the older installer) is not printed.
fresh_baks() {
  for f in "$1"/settings.json.bak.*; do
    [ -e "$f" ] || continue
    case "$(basename "$f")" in
      settings.json.bak.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].[0-9]*)
        printf '%s\n' "$f" ;;
    esac
  done
}

# A legacy settings.json.bak.<14 digits> from the older installer is the first-ever backup in
# the owner's real config. The prune must never delete it.
legacy_case1() {
  name="legacy1: a repeat run keeps a legacy settings.json.bak.<14 digits> and adds one .bak.<T>.<pid>"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/legacy1-checkout"
  make_checkout "$co" "# legacy1 content"
  cp "$INSTALL_SH" "$co/install.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  printf '{"legacy": true}\n' > "$cfg/settings.json.bak.20260916213147"
  rm -f "$cfg/settings.json"
  printf '{"old": 1}\n' > "$cfg/settings.json"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?
  legacy=$(cat "$cfg/settings.json.bak.20260916213147" 2>/dev/null)
  fresh=$(fresh_baks "$cfg")
  fresh_count=$(printf '%s\n' "$fresh" | grep -c .)
  total=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$legacy" != '{"legacy": true}' ]; then
    bad "$name" "the legacy settings.json.bak.20260916213147 was pruned or changed: [$legacy]"
  elif [ "$fresh_count" != 1 ]; then
    bad "$name" "expected one new settings.json.bak.<T>.<pid>, found $fresh_count"
  elif [ "$(cat "$fresh")" != '{"old": 1}' ]; then
    bad "$name" "the new backup holds [$(cat "$fresh")], expected the plain settings.json"
  elif [ "$total" != 2 ]; then
    bad "$name" "expected two settings.json.bak.* (legacy and new), found $total"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# First install with settings.json.orig already present: .orig is kept as it is, and the plain
# settings.json goes to a fresh .bak.<T>.<pid>.
orig_case3() {
  name="orig3: a first install with settings.json.orig present keeps .orig and backs the plain file to .bak.<T>.<pid>"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/orig3-checkout"
  make_checkout "$co" "# orig3 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg"
  printf '{"orig": "kept"}\n' > "$cfg/settings.json.orig"
  printf '{"mine": 3}\n' > "$cfg/settings.json"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  orig=$(cat "$cfg/settings.json.orig" 2>/dev/null)
  fresh=$(fresh_baks "$cfg")
  fresh_count=$(printf '%s\n' "$fresh" | grep -c .)
  total=$(ls "$cfg"/settings.json.bak.* 2>/dev/null | wc -l | tr -d ' ')

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$orig" != '{"orig": "kept"}' ]; then
    bad "$name" "settings.json.orig changed to [$orig]"
  elif [ "$fresh_count" != 1 ]; then
    bad "$name" "expected one new settings.json.bak.<T>.<pid>, found $fresh_count"
  elif [ "$(cat "$fresh")" != '{"mine": 3}' ]; then
    bad "$name" "the new backup holds [$(cat "$fresh")], expected the plain settings.json"
  elif [ "$total" != 1 ]; then
    bad "$name" "expected one settings.json.bak.* in total, found $total"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- bin case: the shim lands, and only the three stale Banchi files go ------------------------
bin_case1() {
  name="bin1: claude-janitor shim lands; listed janitor files leave bin/ (reap.py, session-teardown.sh moved to backups/retired); janitor.py and decoys kept"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/bin1-checkout"
  make_checkout "$co" "# bin1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  cp "$REPO_ROOT/bin/claude-janitor" "$co/bin/claude-janitor"
  cp "$REPO_ROOT/retired-files.txt" "$co/retired-files.txt"
  mkdir -p "$cfg/bin"
  printf 'old shim\n' > "$cfg/bin/claude-janitor"
  # Listed in the real retired-files.txt: reap.py is a link to a file outside the clone (moved to
  # backups/retired), session-teardown.sh a plain file (moved). janitor.py is listed but the clone still
  # ships it, so it stays. Decoys that must all survive: foo.sh, claude-janitor-old, a dir named
  # janitor-dir. bin2 covers a dir named janitor.py.
  printf 'x\n' > "$cfg/bin/session-teardown.sh"
  printf 'x\n' > "$cfg/bin/foo.sh"
  printf 'x\n' > "$cfg/bin/claude-janitor-old"
  mkdir -p "$cfg/bin/janitor-dir"
  ln -s "$h/elsewhere" "$cfg/bin/reap.py"
  printf 'x\n' > "$co/bin/janitor.py"
  ln -s "$co/bin/janitor.py" "$cfg/bin/janitor.py"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  got=$(ls -A "$cfg/bin" | sed "s/\.bak\.[0-9]*/.bak/" | sort | tr '\n' ' ')
  want="claude-janitor claude-janitor-old claude-janitor.bak foo.sh janitor-dir janitor.py "

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$(readlink "$cfg/bin/claude-janitor")" != "$co/bin/claude-janitor" ]; then
    bad "$name" "claude-janitor is not a link to the repo shim"
  elif [ "$got" != "$want" ]; then
    bad "$name" "bin/ holds [$got], expected [$want]"
  elif [ -z "$(find "$cfg/backups/retired" -name '*reap.py*' 2>/dev/null)" ]; then
    bad "$name" "reap.py, a listed link to a file outside the clone, is not under backups/retired"
  elif [ -z "$(find "$cfg/backups/retired" -name '*session-teardown.sh*' 2>/dev/null)" ]; then
    bad "$name" "session-teardown.sh, a listed plain file, is not under backups/retired"
  elif [ "$(readlink "$cfg/bin/janitor.py")" != "$co/bin/janitor.py" ]; then
    bad "$name" "repo-linked janitor.py was changed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

bin_case2() {
  name="bin2: a directory named janitor.py is left alone"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/bin2-checkout"
  make_checkout "$co" "# bin2 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg/bin/janitor.py"
  printf 'x\n' > "$cfg/bin/janitor.py/inner"
  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif [ ! -f "$cfg/bin/janitor.py/inner" ]; then bad "$name" "the directory was removed"
  else ok "$name"; fi
  rm -rf "$h"
}

# ---- PATH cases: install.sh puts ~/.claude/bin on PATH through the rc file of $SHELL ---------
PATH_MARK='# claude-settings: ~/.claude/bin on PATH'
PATH_LINE='export PATH="$HOME/.claude/bin:$PATH"'
run_path_install() {
  # $1 = checkout, $2 = HOME, $3 = CLAUDE_CONFIG_DIR, $4 = SHELL value,
  # $5 = install.sh argument (optional, e.g. --cloud), $6 = one extra VAR=value (optional, e.g. CLAUDE_CODE_REMOTE=true)
  # The checkouts sit under $work, a temp folder: the temp root names a folder that holds nothing, so install.sh
  # takes the checkout. The curl stub on PATH answers any fetch that still runs, so no case reaches the network.
  [ -e "$work/path-bin/curl" ] || make_curl_stub "$work/path-bin"
  ( cd "$1" && env -i "$REG_STUB_ENV" PATH="$work/path-bin:$PATH" HOME="$2" CLAUDE_CONFIG_DIR="$3" SHELL="$4" \
      CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" ${6:+"$6"} bash ./install.sh ${5:+"$5"} 2>&1 )
}

path_case1() {
  name="path1: zsh SHELL gets the marked block in ~/.zshrc once, not in ~/.bashrc, second run adds nothing"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/path1-checkout"
  make_checkout "$co" "# path1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf '# my zshrc\n' > "$h/.zshrc"
  if [ -e "$h/.bashrc" ] || grep -q "claude-settings" "$h/.zshrc"; then
    bad "$name" "fixture precondition failed: rc files not clean"; rm -rf "$h"; return
  fi
  out1=$(run_path_install "$co" "$h" "$cfg" /usr/bin/zsh); rc1=$?
  after1=$(cat "$h/.zshrc")
  out2=$(run_path_install "$co" "$h" "$cfg" /usr/bin/zsh); rc2=$?
  marks=$(grep -cF "$PATH_MARK" "$h/.zshrc"); lines=$(grep -cF "$PATH_LINE" "$h/.zshrc")
  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$marks" != 1 ] || [ "$lines" != 1 ]; then bad "$name" "the ~/.zshrc holds $marks marks and $lines export lines, expected 1 and 1"
  elif [ "$(cat "$h/.zshrc")" != "$after1" ]; then bad "$name" "second run changed ~/.zshrc"
  elif ! head -1 "$h/.zshrc" | grep -qF "# my zshrc"; then bad "$name" "existing rc content was not kept"
  elif [ -e "$h/.bashrc" ]; then bad "$name" "a zsh SHELL also wrote ~/.bashrc"
  else ok "$name"; fi
  rm -rf "$h"
}

path_case2() {
  name="path2: bash SHELL gets the marked block in ~/.bashrc, not in ~/.zshrc"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/path2-checkout"
  make_checkout "$co" "# path2 content"
  cp "$INSTALL_SH" "$co/install.sh"
  if [ -e "$h/.bashrc" ] || [ -e "$h/.zshrc" ]; then
    bad "$name" "fixture precondition failed: rc files exist"; rm -rf "$h"; return
  fi
  out=$(run_path_install "$co" "$h" "$cfg" /bin/bash); rc=$?
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif ! grep -qF "$PATH_MARK" "$h/.bashrc" 2>/dev/null; then bad "$name" "the ~/.bashrc has no marker line"
  elif ! grep -qF "$PATH_LINE" "$h/.bashrc"; then bad "$name" "the ~/.bashrc has no export line"
  elif [ -e "$h/.zshrc" ]; then bad "$name" "a bash SHELL wrote ~/.zshrc"
  else ok "$name"; fi
  rm -rf "$h"
}

path_case3() {
  name="path3: SHELL unset under set -u does not abort install and writes ~/.bashrc"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/path3-checkout"
  make_checkout "$co" "# path3 content"
  cp "$INSTALL_SH" "$co/install.sh"
  if [ -e "$h/.bashrc" ]; then bad "$name" "fixture precondition failed: ~/.bashrc exists"; rm -rf "$h"; return; fi
  # bash re-creates SHELL at startup, so `env -i bash ./install.sh` would not leave it unset.
  # Unset it inside the shell, assert it is unset (exit 99 if not), then source the installer.
  out=$( cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
         bash -c 'unset SHELL; [ -z "${SHELL+x}" ] || exit 99; source ./install.sh' 2>&1 ); rc=$?
  if [ $rc -eq 99 ]; then bad "$name" "fixture precondition failed: SHELL could not be unset"
  elif [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif ! grep -qF "$PATH_MARK" "$h/.bashrc" 2>/dev/null; then bad "$name" "the ~/.bashrc has no marker line"
  else ok "$name"; fi
  rm -rf "$h"
}

path_case4_cloud() {
  name="path4: cloud mode (--cloud under bash, CLAUDE_CODE_REMOTE=true under zsh) puts one marked block in the rc of the SHELL value, keeps its content, and leaves the other rc alone"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/path4-checkout"
  make_checkout "$co" "# path4 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf '# my bashrc\n' > "$h/.bashrc"; printf '# my zshrc\n' > "$h/.zshrc"
  if grep -qF "$PATH_MARK" "$h/.bashrc" "$h/.zshrc"; then
    bad "$name" "fixture precondition failed: an rc file already holds the marker"; rm -rf "$h"; return
  fi
  # Scenario 1: --cloud under SHELL=/bin/bash, run twice. Snapshot each rc after each run.
  out1=$(run_path_install "$co" "$h" "$cfg" /bin/bash --cloud); rc1=$?
  b1=$(cat "$h/.bashrc")
  out2=$(run_path_install "$co" "$h" "$cfg" /bin/bash --cloud); rc2=$?
  b2=$(cat "$h/.bashrc"); z2=$(cat "$h/.zshrc")
  m1=$(grep -cF "$PATH_MARK" "$h/.bashrc"); l1=$(grep -cF "$PATH_LINE" "$h/.bashrc")
  # The block now sits above the original lines, so its position is path5_top's check. Here: drop the block, keep the rest.
  kept_b=$(grep -vxF "$PATH_MARK" "$h/.bashrc" | grep -vxF "$PATH_LINE" | grep -v '^$')
  # Scenario 2: CLAUDE_CODE_REMOTE=true under SHELL=/usr/bin/zsh, no install argument, run twice.
  out3=$(run_path_install "$co" "$h" "$cfg" /usr/bin/zsh "" CLAUDE_CODE_REMOTE=true); rc3=$?
  z3=$(cat "$h/.zshrc")
  out4=$(run_path_install "$co" "$h" "$cfg" /usr/bin/zsh "" CLAUDE_CODE_REMOTE=true); rc4=$?
  b4=$(cat "$h/.bashrc"); z4=$(cat "$h/.zshrc")
  m2=$(grep -cF "$PATH_MARK" "$h/.zshrc"); l2=$(grep -cF "$PATH_LINE" "$h/.zshrc")
  kept_z=$(grep -vxF "$PATH_MARK" "$h/.zshrc" | grep -vxF "$PATH_LINE" | grep -v '^$')
  # Scenario 3: an empty home (no rc file yet), CLAUDE_CODE_REMOTE=true under SHELL=/usr/bin/zsh.
  h3=$(new_home); cfg3="$h3/.claude-cfg"
  if [ -e "$h3/.bashrc" ] || [ -e "$h3/.zshrc" ]; then
    bad "$name" "fixture precondition failed: an empty home already holds an rc file"; rm -rf "$h" "$h3"; return
  fi
  out5=$(run_path_install "$co" "$h3" "$cfg3" /usr/bin/zsh "" CLAUDE_CODE_REMOTE=true); rc5=$?
  m3=$(grep -cF "$PATH_MARK" "$h3/.zshrc" 2>/dev/null); l3=$(grep -cF "$PATH_LINE" "$h3/.zshrc" 2>/dev/null)
  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then bad "$name" "--cloud under bash: install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$z2" != "# my zshrc" ]; then bad "$name" "--cloud under bash changed ~/.zshrc"
  elif [ "$m1" != 1 ] || [ "$l1" != 1 ]; then bad "$name" "--cloud under bash: ~/.bashrc holds $m1 marks and $l1 export lines, expected 1 and 1"
  elif [ "$kept_b" != "# my bashrc" ]; then bad "$name" "--cloud under bash: the original ~/.bashrc lines are not kept in order"
  elif [ "$b2" != "$b1" ]; then bad "$name" "--cloud under bash: a second run changed ~/.bashrc"
  elif [ $rc3 -ne 0 ] || [ $rc4 -ne 0 ]; then bad "$name" "CLAUDE_CODE_REMOTE=true under zsh: install.sh exited rc3=$rc3 rc4=$rc4: $out3 / $out4"
  elif [ "$b4" != "$b2" ]; then bad "$name" "CLAUDE_CODE_REMOTE=true under zsh changed ~/.bashrc"
  elif [ "$m2" != 1 ] || [ "$l2" != 1 ]; then bad "$name" "CLAUDE_CODE_REMOTE=true under zsh: ~/.zshrc holds $m2 marks and $l2 export lines, expected 1 and 1"
  elif [ "$kept_z" != "# my zshrc" ]; then bad "$name" "CLAUDE_CODE_REMOTE=true under zsh: the original ~/.zshrc lines are not kept in order"
  elif [ "$z4" != "$z3" ]; then bad "$name" "CLAUDE_CODE_REMOTE=true under zsh: a second run changed ~/.zshrc"
  elif [ $rc5 -ne 0 ]; then bad "$name" "empty home, CLAUDE_CODE_REMOTE=true under zsh: install.sh exited $rc5: $out5"
  elif [ -e "$h3/.bashrc" ]; then bad "$name" "empty home, CLAUDE_CODE_REMOTE=true under zsh: wrote ~/.bashrc"
  elif [ "$m3" != 1 ] || [ "$l3" != 1 ]; then bad "$name" "empty home, CLAUDE_CODE_REMOTE=true under zsh: ~/.zshrc does not hold one marker and one export line"
  else ok "$name"; fi
  rm -rf "$h" "$h3"
}

path_case5_top() {
  name="path5: cloud mode puts the marked block above a guard that returns early, so sourcing ~/.bashrc puts ~/.claude/bin on PATH; non-cloud still appends at the end"
  guard='[ -z "$PS1" ] && return'
  rest='# rest of bashrc'
  block=$(printf '%s\n%s' "$PATH_MARK" "$PATH_LINE")
  # The Debian default ~/.bashrc opens with the guard: a non-interactive shell returns there, so a block
  # appended below it never runs. The cloud block must sit above the guard.
  # Scenario A: --cloud under SHELL=/bin/bash, on the guard and one more line, run twice. CLAUDE_CONFIG_DIR is
  # $h/.claude so bin lands at $h/.claude/bin, the directory the block puts first on PATH.
  h=$(new_home); cfg="$h/.claude"; co="$work/path5-checkout"
  make_checkout "$co" "# path5 content"
  cp "$INSTALL_SH" "$co/install.sh"
  cp "$REPO_ROOT/bin/wait-pid" "$co/bin/wait-pid"
  printf '%s\n%s\n' "$guard" "$rest" > "$h/.bashrc"
  out1=$(run_path_install "$co" "$h" "$cfg" /bin/bash --cloud); rc1=$?
  b1=$(cat "$h/.bashrc")
  out2=$(run_path_install "$co" "$h" "$cfg" /bin/bash --cloud); rc2=$?
  b2=$(cat "$h/.bashrc")
  marks=$(grep -cF "$PATH_MARK" "$h/.bashrc"); lines=$(grep -cF "$PATH_LINE" "$h/.bashrc")
  g=$(grep -nF "$guard" "$h/.bashrc" | head -n 1 | cut -d: -f1); g=${g:-1}
  above=$(head -n $((g - 1)) "$h/.bashrc" | grep -v '^$')
  kept=$(grep -vxF "$PATH_MARK" "$h/.bashrc" | grep -vxF "$PATH_LINE" | grep -v '^$')
  got=$(env -i "$REG_STUB_ENV" HOME="$h" PATH="$PATH" bash -c 'source "$HOME/.bashrc"; command -v wait-pid' 2>/dev/null)
  # Scenario B: an empty home, --cloud under bash: the block is the whole file, and sourcing it still works.
  h2=$(new_home); cfg2="$h2/.claude"
  if [ -e "$h2/.bashrc" ]; then bad "$name" "fixture precondition failed: an empty home already holds ~/.bashrc"; rm -rf "$h" "$h2"; return; fi
  out3=$(run_path_install "$co" "$h2" "$cfg2" /bin/bash --cloud); rc3=$?
  m3=$(grep -cF "$PATH_MARK" "$h2/.bashrc" 2>/dev/null); l3=$(grep -cF "$PATH_LINE" "$h2/.bashrc" 2>/dev/null)
  got3=$(env -i "$REG_STUB_ENV" HOME="$h2" PATH="$PATH" bash -c 'source "$HOME/.bashrc"; command -v wait-pid' 2>/dev/null)
  # Scenario C: a full-size rc (the guard, then 2000 lines): the block goes above the guard and no line is lost.
  h4=$(new_home); cfg4="$h4/.claude"
  { printf '%s\n' "$guard"; i=0; while [ $i -lt 2000 ]; do printf '# line %s\n' "$i"; i=$((i + 1)); done; } > "$h4/.bashrc"
  orig4=$(cat "$h4/.bashrc")
  out4=$(run_path_install "$co" "$h4" "$cfg4" /bin/bash --cloud); rc4=$?
  g4=$(grep -nF "$guard" "$h4/.bashrc" | head -n 1 | cut -d: -f1); g4=${g4:-1}
  above4=$(head -n $((g4 - 1)) "$h4/.bashrc" | grep -v '^$')
  kept4=$(grep -vxF "$PATH_MARK" "$h4/.bashrc" | grep -vxF "$PATH_LINE" | grep -v '^$')
  # Scenario D: no --cloud and CLAUDE_CODE_REMOTE unset, on the two-line rc: the block still goes at the END.
  h5=$(new_home); cfg5="$h5/.claude"
  printf '%s\n%s\n' "$guard" "$rest" > "$h5/.bashrc"
  out5=$(run_path_install "$co" "$h5" "$cfg5" /bin/bash); rc5=$?
  m5=$(grep -cF "$PATH_MARK" "$h5/.bashrc"); l5=$(grep -cF "$PATH_LINE" "$h5/.bashrc")
  first2=$(head -n 2 "$h5/.bashrc")
  mline=$(grep -nF "$PATH_MARK" "$h5/.bashrc" | head -n 1 | cut -d: -f1)
  rline=$(grep -nF "$rest" "$h5/.bashrc" | head -n 1 | cut -d: -f1)
  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then bad "$name" "--cloud under bash: install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ ! -x "$cfg/bin/wait-pid" ]; then bad "$name" "--cloud under bash: wait-pid did not land at $cfg/bin/wait-pid"
  elif [ "$kept" != "$(printf '%s\n%s' "$guard" "$rest")" ]; then bad "$name" "--cloud under bash: the original ~/.bashrc lines are not kept in order"
  elif [ "$above" != "$block" ]; then bad "$name" "--cloud under bash: the marked block is not above the guard in ~/.bashrc"
  elif [ "$marks" != 1 ] || [ "$lines" != 1 ]; then bad "$name" "--cloud under bash: ~/.bashrc holds $marks marks and $lines export lines, expected 1 and 1"
  elif [ "$b2" != "$b1" ]; then bad "$name" "--cloud under bash: a second run changed ~/.bashrc"
  elif [ "${got%/wait-pid}" != "$h/.claude/bin" ]; then bad "$name" "--cloud under bash: sourcing ~/.bashrc did not put $h/.claude/bin on PATH (command -v wait-pid printed '$got')"
  elif [ $rc3 -ne 0 ]; then bad "$name" "empty home, --cloud under bash: install.sh exited $rc3: $out3"
  elif [ "$m3" != 1 ] || [ "$l3" != 1 ]; then bad "$name" "empty home, --cloud under bash: ~/.bashrc does not hold one marker and one export line"
  elif [ "${got3%/wait-pid}" != "$h2/.claude/bin" ]; then bad "$name" "empty home, --cloud under bash: sourcing ~/.bashrc did not put $h2/.claude/bin on PATH"
  elif [ $rc4 -ne 0 ]; then bad "$name" "full-size rc, --cloud under bash: install.sh exited $rc4: $out4"
  elif [ "$kept4" != "$orig4" ]; then bad "$name" "full-size rc, --cloud under bash: lines were lost or reordered"
  elif [ "$above4" != "$block" ]; then bad "$name" "full-size rc, --cloud under bash: the marked block is not above the guard"
  elif [ $rc5 -ne 0 ]; then bad "$name" "non-cloud under bash: install.sh exited $rc5: $out5"
  elif [ "$m5" != 1 ] || [ "$l5" != 1 ]; then bad "$name" "non-cloud under bash: ~/.bashrc holds $m5 marks and $l5 export lines, expected 1 and 1"
  elif [ "$first2" != "$(printf '%s\n%s' "$guard" "$rest")" ]; then bad "$name" "non-cloud under bash: the original ~/.bashrc lines are not first"
  elif [ "${mline:-0}" -le "${rline:-0}" ]; then bad "$name" "non-cloud under bash: the marked block is not after the original lines"
  else ok "$name"; fi
  rm -rf "$h" "$h2" "$h4" "$h5"
}

caseF5() {
  name="caseF5: outside a git tree with no pointer file, prints only the own-session line, exit 0"
  outside="$work/caseF5-not-a-repo"; cfg="$work/caseF5-cfg"
  mkdir -p "$outside"
  # No CLAUDE_CONFIG_DIR contents at all: the pointer file itself is missing.

  # CLAUDE_CODE_REMOTE and CLAUDE_CODE_REMOTE_SESSION_ID unset: a cloud session prints its session-tier line by design.
  out=$(cd "$outside" && CLAUDE_CONFIG_DIR="$cfg" GIT_CEILING_DIRECTORIES="$outside" \
        env -u CLAUDE_CODE_REMOTE -u CLAUDE_CODE_REMOTE_SESSION_ID sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/cF5err")
  rc=$?
  errsize=$(wc -c < "$work/cF5err" | tr -d '[:space:]'); rm -f "$work/cF5err"

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$(printf '%s\n' "$out" | wc -l | tr -d '[:space:]')" != 1 ] || [ "${out#your own session: }" = "$out" ]; then
    # decision session-self-line: every session gets that line.
    bad "$name" "unexpected output: $out"
  else
    ok "$name"
  fi
}

# caseG*: the session repo (git toplevel of the hook's cwd), not the claude-settings clone.
# gfix <tag> <behind_n> builds bare origin + checkout on main, origin/HEAD set, origin ahead by n.
# Sets g_co g_cfg g_bare g_top g_err (g_err non-empty = FIXTURE failed). cfg has no pointer file,
# so the claude-settings checks stay silent and only the new line can appear.
gfix() {
  g_co="$work/$1-checkout"; g_cfg="$work/$1-cfg"; g_bare="$work/$1-origin.git"; g_err=""
  git init -q --bare "$g_bare" && git -C "$g_bare" symbolic-ref HEAD refs/heads/main
  make_checkout "$g_co" "# $1 content" "$g_bare"
  force_main_branch "$g_co"
  ( cd "$g_co" && git push -q origin main && git fetch -q origin && git remote set-head origin main ) >/dev/null 2>&1 \
    || { g_err="could not push/set origin/HEAD"; return; }
  i=0
  while [ "$i" -lt "$2" ]; do
    i=$((i+1))
    rm -rf "$work/$1-extra"
    ( git clone -q "$g_bare" "$work/$1-extra" && cd "$work/$1-extra" \
      && git config user.email t@example.com && git config user.name t \
      && echo "$i" >> extra.txt && git add extra.txt && git commit -q -m "extra$i" \
      && git push -q origin main ) >/dev/null 2>&1 || { g_err="could not advance origin"; return; }
  done
  mkdir -p "$g_cfg"
  g_top=$(cd "$g_co" && git rev-parse --show-toplevel)
  built=$(cd "$g_bare" && git rev-list --count "$(cd "$g_co" && git rev-parse main)..main" 2>/dev/null)
  [ "$built" = "$2" ] || g_err="FIXTURE behind count is [$built], wanted $2"
}

# grun: runs the hook in g_co; sets g_out g_rc, and g_ref_after (local main sha).
grun() {
  g_out=$(cd "$g_co" && CLAUDE_CONFIG_DIR="$g_cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>/dev/null)
  g_rc=$?
  g_ref_after=$(cd "$g_co" && git rev-parse main 2>/dev/null)
}

caseG1() {
  name="caseG1: session repo on default branch 2 behind prints the pull line, never pulls"
  gfix caseG1 2
  [ -z "$g_err" ] || { bad "$name" "$g_err"; return; }
  ref_before=$(cd "$g_co" && git rev-parse main)
  grun
  want="checkout $g_top: main is 2 commits behind origin/main; pull before you read it"
  n=$(printf '%s\n' "$g_out" | grep -c 'pull before you read it')
  if [ "$g_rc" -ne 0 ]; then bad "$name" "exit $g_rc"
  elif [ "$n" != "1" ] || ! printf '%s\n' "$g_out" | grep -qxF "$want"; then bad "$name" "expected exactly: $want; got: $g_out"
  elif [ "$g_ref_after" != "$ref_before" ]; then bad "$name" "hook moved local main"
  else ok "$name"; fi
}

caseG2() {
  name="caseG2: session repo up to date prints no pull line"
  gfix caseG2 0
  [ -z "$g_err" ] || { bad "$name" "$g_err"; return; }
  grun
  if [ "$g_rc" -ne 0 ]; then bad "$name" "exit $g_rc"
  elif printf '%s\n' "$g_out" | grep -q 'pull before you read it\|freshness unknown'; then bad "$name" "unexpected line: $g_out"
  else ok "$name"; fi
}

caseG3() {
  name="caseG3: session repo on another branch, default branch behind, prints no pull line"
  gfix caseG3 2
  [ -z "$g_err" ] || { bad "$name" "$g_err"; return; }
  ( cd "$g_co" && git checkout -q -b feature-x ) || { bad "$name" "FIXTURE branch switch failed"; return; }
  grun
  if [ "$g_rc" -ne 0 ]; then bad "$name" "exit $g_rc"
  elif printf '%s\n' "$g_out" | grep -q 'pull before you read it\|freshness unknown'; then bad "$name" "unexpected line: $g_out"
  else ok "$name"; fi
}

caseG4() {
  name="caseG4: origin/HEAD unset prints no pull line"
  gfix caseG4 2
  [ -z "$g_err" ] || { bad "$name" "$g_err"; return; }
  ( cd "$g_co" && git remote set-head origin -d ) >/dev/null 2>&1
  if ( cd "$g_co" && git symbolic-ref refs/remotes/origin/HEAD ) >/dev/null 2>&1; then bad "$name" "FIXTURE origin/HEAD still set"; return; fi
  grun
  if [ "$g_rc" -ne 0 ]; then bad "$name" "exit $g_rc"
  elif printf '%s\n' "$g_out" | grep -q 'pull before you read it\|freshness unknown'; then bad "$name" "unexpected line: $g_out"
  else ok "$name"; fi
}

caseG5() {
  name="caseG5: session repo is the claude-settings clone, behind: one behind line, not two"
  gfix caseG5 2
  [ -z "$g_err" ] || { bad "$name" "$g_err"; return; }
  printf '@%s/CLAUDE.md\n' "$g_co" > "$g_cfg/CLAUDE.md"
  grun
  total=$(printf '%s\n' "$g_out" | grep -c 'commits behind origin/main')
  new=$(printf '%s\n' "$g_out" | grep -c 'pull before you read it')
  if [ "$g_rc" -ne 0 ]; then bad "$name" "exit $g_rc"
  elif [ "$total" != "1" ] || [ "$new" != "0" ]; then bad "$name" "want 1 existing line and 0 new, got $total/$new: $g_out"
  else ok "$name"; fi
}

caseG6() {
  name="caseG6: session repo fetch fails reports freshness unknown, one line"
  gfix caseG6 2
  [ -z "$g_err" ] || { bad "$name" "$g_err"; return; }
  git -C "$g_co" config remote.origin.url "$work/caseG6-no-such-remote"
  ref_before=$(cd "$g_co" && git rev-parse main)
  grun
  want="checkout $g_top: the origin fetch did not run, so origin refs may be stale; freshness unknown"
  n=$(printf '%s\n' "$g_out" | grep -c 'freshness unknown')
  if [ "$g_rc" -ne 0 ]; then bad "$name" "exit $g_rc"
  elif [ "$n" != "1" ] || ! printf '%s\n' "$g_out" | grep -qxF "$want"; then bad "$name" "expected exactly: $want; got: $g_out"
  elif printf '%s\n' "$g_out" | grep -q 'pull before you read it'; then bad "$name" "printed a count off a stale ref"
  elif [ "$g_ref_after" != "$ref_before" ]; then bad "$name" "hook moved local main"
  else ok "$name"; fi
}

caseG7() {
  name="caseG7: session repo fetch killed by the timeout reports freshness unknown"
  gfix caseG7 2
  [ -z "$g_err" ] || { bad "$name" "$g_err"; return; }
  slow="$work/caseG7-slow-upload.sh"
  printf '#!/bin/sh\nsleep 5\nexec git-upload-pack "$1"\n' > "$slow"; chmod +x "$slow"
  git config -f "$g_co/.git/config" remote.origin.url "ext::sh $slow $g_bare"
  git config -f "$g_co/.git/config" protocol.ext.allow always
  g_out=$(cd "$g_co" && CLAUDE_CONFIG_DIR="$g_cfg" CLAUDE_SETTINGS_FETCH_TIMEOUT=0 sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>/dev/null)
  g_rc=$?
  want="checkout $g_top: the origin fetch did not run, so origin refs may be stale; freshness unknown"
  if [ "$g_rc" -ne 0 ]; then bad "$name" "exit $g_rc"
  elif ! printf '%s\n' "$g_out" | grep -qxF "$want"; then bad "$name" "expected: $want; got: $g_out"
  else ok "$name"; fi
}

# ---- Refuse-worktree: install.sh run from a linked git worktree stops before it writes ---------
# From a linked worktree install.sh must exit non-zero, print a line that names the main clone, and
# leave CLAUDE_CONFIG_DIR and HOME as they were. Otherwise ~/.claude/CLAUDE.md and the hooks would
# point at that temp checkout.
# keep_wt1 and keep_plain1 guard the other side: the main clone of a repo that has a linked worktree
# still installs, and a plain folder copy with no .git still installs.

# refuse_fixture NAME [WT]: a main clone with one detached linked worktree, a copy of
# install.sh in the worktree, and a config dir seeded with a pointer to the main clone. WT, when
# given, is the worktree's path (a case with a space in it); the default is $work/NAME-wt. Sets rw_h
# (the fake HOME), rw_co, rw_wt, rw_cfg, rw_ptr (the seeded pointer) and rw_snap (the config dir
# listing), rw_main (the main clone's path as git prints it, the form install.sh names it in). Returns 1 when git cannot
# make the worktree.
refuse_fixture() {
  rw_co="$work/$1-main"; rw_wt="${2:-$work/$1-wt}"; rw_cfg="$work/$1-cfg"
  rw_h=$(new_home)
  make_checkout "$rw_co" "# $1 main"
  git -C "$rw_co" worktree add -q --detach "$rw_wt" >/dev/null 2>&1 || return 1
  cp "$INSTALL_SH" "$rw_wt/install.sh"
  for sub in $(landed_dirs); do mkdir -p "$rw_wt/$sub"; done
  seed_pointer "$rw_cfg" "$rw_co"
  rw_ptr=$(cat "$rw_cfg/CLAUDE.md"); rw_snap=$(find "$rw_cfg" | sort)
  rw_main=$(git -C "$rw_co" rev-parse --show-toplevel 2>/dev/null)
}

# refuse_wording: the text that install.sh's linked-worktree refusal prints after the path ("is a linked git worktree;
# run the installer from the main clone"). It is read from the source, so a reword there moves the checks with it.
# Prints nothing when that line is not in install.sh, and the case then fails.
refuse_wording() {
  sed -n 's/^ *refuse "\$SRC \(.*\)\${m:+.*$/\1/p' "$INSTALL_SH" | head -n 1
}

# refuse_untouched: prints each way a refused run wrote anything: a moved pointer, a changed config dir (its install
# log aside), a written fake HOME. Prints nothing when it wrote none. Reads rw_cfg, rw_ptr, rw_snap and rw_h.
refuse_untouched() {
  ru_why=""
  [ "$(cat "$rw_cfg/CLAUDE.md" 2>/dev/null)" = "$rw_ptr" ] || ru_why="$ru_why pointer changed to [$(cat "$rw_cfg/CLAUDE.md" 2>/dev/null)];"
  [ "$(find "$rw_cfg" ! -name claude-settings-install.log | sort)" = "$rw_snap" ] || ru_why="$ru_why config dir changed;"
  [ -z "$(home_entries "$rw_h")" ] || ru_why="$ru_why fake HOME was written;"
  printf '%s' "$ru_why"
}

# refuse_check NAME RC OUT: the run must exit non-zero, print the refusal wording (refuse_wording) on a line that also
# names the main clone's path (rw_main), and write nothing but its install-log line (refuse_untouched). The wording is
# read from the source, so a reword alone passes; the path pins the remedy's meaning, so a remedy that drops the clone
# goes red. The install log holds exactly one line, and that line carries the wording too (decision install-hooks-whole:
# a refusal is logged, so a reader can see why the install did not run). Every reason found goes into the FAIL line,
# so a red run shows what the installer wrote.
refuse_check() {
  why=""
  rw_want=$(refuse_wording)
  [ -n "$rw_want" ] || why="$why install.sh has no linked-worktree refusal line to read its wording from;"
  [ "$2" -ne 0 ] || why="$why exit 0, want non-zero;"
  [ -z "$rw_want" ] || printf '%s\n' "$3" | grep -qF "$rw_want" || why="$why no output line has the refusal wording [$rw_want];"
  [ -n "$rw_main" ] || why="$why the fixture gives no main clone path;"
  [ -z "$rw_want" ] || [ -z "$rw_main" ] || printf '%s\n' "$3" | grep -F "$rw_want" | grep -qF "$rw_main" || why="$why the refusal line does not name the main clone [$rw_main];"
  why="$why$(refuse_untouched)"
  rw_log="$rw_cfg/claude-settings-install.log"
  rw_lines=$(wc -l < "$rw_log" 2>/dev/null | tr -d ' ')
  [ "$rw_lines" = 1 ] || why="$why install log holds [${rw_lines:-no file}] lines, want one;"
  [ -z "$rw_want" ] || grep -qF "$rw_want" "$rw_log" 2>/dev/null || why="$why no install-log line has the refusal wording;"
  if [ -z "$why" ]; then ok "$1"; else bad "$1" "$why"; fi
}

refuse_wt1() {
  name="refuse_wt1: install.sh run from a linked worktree refuses, and writes nothing but one install-log line naming it"
  refuse_fixture refuse_wt1 || { bad "$name" "fixture: git worktree add failed"; return; }
  out=$(cd "$rw_wt" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rw_h" CLAUDE_CONFIG_DIR="$rw_cfg" bash ./install.sh 2>&1)
  rc=$?
  refuse_check "$name" "$rc" "$out"
  rm -rf "$rw_h"
}

refuse_wt2() {
  name="refuse_wt2: install.sh in a linked worktree refuses even when run from the main clone"
  refuse_fixture refuse_wt2 || { bad "$name" "fixture: git worktree add failed"; return; }
  out=$(cd "$rw_co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rw_h" CLAUDE_CONFIG_DIR="$rw_cfg" bash "$rw_wt/install.sh" 2>&1)
  rc=$?
  refuse_check "$name" "$rc" "$out"
  rm -rf "$rw_h"
}

# sub_source_fixture ROOT: a folder ROOT/sub with no .git of its own, holding copies of install.sh, CLAUDE.md,
# settings.json and landed-dirs.txt, and the landed dirs. install.sh takes the folder it sits in as its source only
# when CLAUDE.md and settings.json are there, so this makes sub the source. Returns 1 when a copy fails.
sub_source_fixture() {
  ss_dir="$1/sub"
  mkdir -p "$ss_dir" || return 1
  cp "$INSTALL_SH" "$ss_dir/install.sh" && cp "$1/CLAUDE.md" "$1/settings.json" "$1/landed-dirs.txt" "$ss_dir/" || return 1
  for ss_sub in $(landed_dirs); do mkdir -p "$ss_dir/$ss_sub"; done
}

# refuse_wt3: a no-.git folder inside a linked worktree is refused. git walks up from it to the worktree's own git dir,
# so the folder reads as a linked worktree.
refuse_wt3() {
  name="refuse_wt3: a no-.git subfolder of a linked worktree, run as the source folder, refuses"
  refuse_fixture refuse_wt3 || { bad "$name" "fixture: git worktree add failed"; return; }
  sub_source_fixture "$rw_wt" || { bad "$name" "fixture: the subfolder could not be made"; rm -rf "$rw_h"; return; }
  out=$(cd "$rw_wt/sub" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rw_h" CLAUDE_CONFIG_DIR="$rw_cfg" bash ./install.sh 2>&1)
  rc=$?
  refuse_check "$name" "$rc" "$out"
  rm -rf "$rw_h"
}

# keep_sub1: a no-.git folder inside the main clone is not a linked worktree, so it is not refused. From a subfolder of
# the main clone, git prints the git dir absolute and the common dir relative (../.git), so the two strings differ.
# abs_git_path resolves each to one absolute path, so they compare equal and is_linked_worktree reads the subfolder as not linked.
keep_sub1() {
  name="keep_sub1: a no-.git subfolder of the main clone, run as the source folder, is not refused and still installs"
  co="$work/keep_sub1-main"; cfg="$work/keep_sub1-cfg"
  h=$(new_home)
  make_checkout "$co" "# keep_sub1 main"
  sub_source_fixture "$co" || { bad "$name" "fixture: the subfolder could not be made"; rm -rf "$h"; return; }
  out=$(cd "$co/sub" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  keep_check "$name" "$rc" "$out" "$cfg" "$h" "$co/sub"
  rm -rf "$h"
}

# walk_git_above DIR: prints the first folder above DIR that holds a .git and returns 0. Returns 1 when none is above it.
walk_git_above() {
  wga_d=$1
  while :; do
    # An empty parent (a dirname that failed) or an unchanged one (/, //, .) ends the walk, as under_git_repo does in install.sh.
    wga_up=$(dirname "$wga_d")
    { [ -z "$wga_up" ] || [ "$wga_up" = "$wga_d" ]; } && return 1
    wga_d=$wga_up
    [ -e "$wga_d/.git" ] && { printf '%s\n' "$wga_d"; return 0; }
  done
}

# dirname_walk_shim DIR LOG: a dirname for one run, in DIR, that logs each call to LOG as "IN -> OUT". It runs the real
# dirname, except that a result of / comes out as //, and an input of // gives //. A walk up from a one-level path then
# reaches //, and the real dirname keeps it there. under_git_repo returns at /, so that walk never ends.
dirname_walk_shim() {
  dws_real=$(command -v dirname)
  mkdir -p "$1"
  cat > "$1/dirname" <<EOF
#!/bin/sh
d=\$("$dws_real" "\$1") || exit \$?
case "\$1" in //) d=// ;; esac
case "\$d" in /) d=// ;; esac
printf '%s -> %s\n' "\$1" "\$d" >> "$2"
printf '%s\n' "\$d"
EOF
  chmod +x "$1/dirname"
}

# keep_walk1: a plain folder with git failing still installs when its walk up reaches //, a fixed point of dirname that is
# not /. under_git_repo must stop at the fixed point. A walk that never stops hangs, so the run is bounded by timeout.
keep_walk1() {
  name="keep_walk1: a plain folder with git failing installs, and its walk up to a dirname fixed point ends, not spins"
  if ! command -v timeout >/dev/null 2>&1; then skip "$name" "timeout(1) not found: without a bound, the walk that never ends would hang the run"; return; fi
  if g=$(walk_git_above "$work/keep_walk1-release"); then skip "$name" "a .git sits above the run folder at $g, so the walk stops there and never reaches the fixed point"; return; fi
  dir="$work/keep_walk1-release"; cfg="$work/keep_walk1-cfg"; shim="$work/keep_walk1-bin"
  dlog="$work/keep_walk1-dirname.log"; glog="$work/keep_walk1-git.log"
  h=$(new_home)
  make_checkout "$dir" "# keep_walk1 release"
  rm -rf "$dir/.git"
  cp "$INSTALL_SH" "$dir/install.sh"
  git_shim "$shim" "$glog" "$GIT_BLIND_SNIPPET"
  dirname_walk_shim "$shim" "$dlog"
  out=$(cd "$dir" && env -i "$REG_STUB_ENV" PATH="$shim:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" timeout -k 5 60 bash ./install.sh 2>&1)
  rc=$?
  why=""
  grep -q 'rev-parse.*--git-dir' "$glog" 2>/dev/null || why="$why the git shim saw no rev-parse --git-dir call, so git did not fail;"
  grep -q ' -> //$' "$dlog" 2>/dev/null || why="$why the dirname shim never returned //, so no walk reached the fixed point;"
  if [ "$rc" = 124 ]; then why="$why install.sh did not end within 60 s (rc 124): the walk up from the folder never stopped at the fixed point;"
  elif [ "$rc" -ne 0 ]; then why="$why install.sh exited $rc, want 0: $out;"; fi
  if [ -n "$why" ]; then bad "$name" "$why"; else keep_check "$name" "$rc" "$out" "$cfg" "$h" "$dir"; fi
  rm -rf "$h"
}

# walk_bounded DIR ARG: walk_git_above ARG, run from DIR in its own sh under a hang guard, so a walk that never ends
# reads as rc 124 and hangs nothing. Sets wb_out and wb_rc; wb_fn is empty when the walk's text was not found.
walk_bounded() {
  wb_fn=$(sed -n '/^walk_git_above() {$/,/^}$/p' "$HERE/test_install_src.sh")
  wb_out=$(cd "$1" && timeout -k 5 30 sh -c "$wb_fn
walk_git_above \"\$1\"" sh "$2"); wb_rc=$?
}

# keep_walk2: one dirname that fails, on an absolute path, ends the walk. The empty answer must not become the next folder.
keep_walk2() {
  name="keep_walk2: walk_git_above ends when one dirname fails on an absolute path, not spins"
  if ! command -v timeout >/dev/null 2>&1; then skip "$name" "timeout(1) not found: without a bound, the walk that never ends would hang the run"; return; fi
  d="$work/keep_walk2"; shim="$d/bin"; mkdir -p "$shim" "$d/cwd" "$d/repo/.git" "$d/repo/sub"
  walk_bounded "$d/cwd" "$d/repo/sub"
  [ -n "$wb_fn" ] || { bad "$name" "fixture: walk_git_above was not found in the suite"; return; }
  [ "$wb_rc" = 0 ] && [ "$wb_out" = "$d/repo" ] || { bad "$name" "control: with a real dirname the walk gave rc $wb_rc [$wb_out], want rc 0 and $d/repo"; return; }
  cat > "$shim/dirname" <<EOF
#!/bin/sh
case "\$1" in /*) [ -e "$d/failed" ] || { : > "$d/failed"; exit 1; } ;; esac
exec "$(command -v dirname)" "\$1"
EOF
  chmod +x "$shim/dirname"
  keep_walk2_path=$PATH; PATH="$shim:$PATH"
  walk_bounded "$d/cwd" "$d/repo/sub"
  PATH=$keep_walk2_path
  if [ ! -e "$d/failed" ]; then bad "$name" "the dirname stub never failed, so nothing was tried"
  elif [ "$wb_rc" = 124 ]; then bad "$name" "the walk did not end within 30 s (rc 124) after one dirname failed: an empty parent did not end it"
  elif [ "$wb_rc" != 1 ] || [ -n "$wb_out" ]; then bad "$name" "the walk gave rc $wb_rc [$wb_out] after one dirname failed, want rc 1 and no output"
  else ok "$name"; fi
}

# keep_walk3: a relative path walks up to "." and ends there: dirname keeps "." at ".", which is not /.
keep_walk3() {
  name="keep_walk3: walk_git_above ends on a relative path, not spins"
  if ! command -v timeout >/dev/null 2>&1; then skip "$name" "timeout(1) not found: without a bound, the walk that never ends would hang the run"; return; fi
  d="$work/keep_walk3"; mkdir -p "$d/cwd"
  walk_bounded "$d/cwd" rel/sub
  if [ -z "$wb_fn" ]; then bad "$name" "fixture: walk_git_above was not found in the suite"
  elif [ "$wb_rc" = 124 ]; then bad "$name" "the walk did not end within 30 s (rc 124) on a relative path: an unchanged parent did not end it"
  elif [ "$wb_rc" != 1 ] || [ -n "$wb_out" ]; then bad "$name" "the walk gave rc $wb_rc [$wb_out] on a relative path with no .git, want rc 1 and no output"
  else ok "$name"; fi
}

# refuse_wt4: a linked worktree whose path has a space in it refuses. Every path the check builds from SRC must survive
# the space unsplit.
refuse_wt4() {
  name="refuse_wt4: a linked worktree whose path has a space in it refuses, and writes nothing but one install-log line"
  refuse_fixture refuse_wt4 "$work/refuse_wt4 linked wt" || { bad "$name" "fixture: git worktree add failed"; return; }
  out=$(cd "$rw_wt" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rw_h" CLAUDE_CONFIG_DIR="$rw_cfg" bash ./install.sh 2>&1)
  rc=$?
  refuse_check "$name" "$rc" "$out"
  rm -rf "$rw_h"
}

# refuse_wt5: a linked worktree reached through a symlink refuses. install.sh takes the path it was run through as its
# source, so the check reads the link, and the refusal must hold through it.
refuse_wt5() {
  name="refuse_wt5: a linked worktree reached through a symlink refuses, and writes nothing but one install-log line"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  refuse_fixture refuse_wt5 || { bad "$name" "fixture: git worktree add failed"; return; }
  ln -sfn "$rw_wt" "$work/refuse_wt5-link"
  [ -L "$work/refuse_wt5-link" ] || { bad "$name" "fixture: the symlink was not made"; rm -rf "$rw_h"; return; }
  out=$(cd "$work/refuse_wt5-link" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rw_h" CLAUDE_CONFIG_DIR="$rw_cfg" bash ./install.sh 2>&1)
  rc=$?
  refuse_check "$name" "$rc" "$out"
  rm -rf "$rw_h"
}

# GIT_BLIND_SNIPPET: the git_shim snippet that fails the two rev-parse calls for the git dir (is_linked_worktree's) and
# passes every other git call through. Its stderr is "fatal: simulated". Used by refuse_git_blind_run and keep_walk1.
GIT_BLIND_SNIPPET='case "$*" in *"rev-parse"*"--git-dir"*|*"rev-parse"*"--git-common-dir"*) echo "fatal: simulated" >&2; exit 128;; esac'

# refuse_git_blind_run NAME DIR: runs install.sh in DIR with a git shim that fails the two rev-parse calls for the git dir
# (is_linked_worktree's) and passes every other git call through, so the run reaches that failure. Its stderr is
# "fatal: simulated". Sets rw_out, rw_rc and rw_glog (the shim's call log). Reads rw_h and rw_cfg from refuse_fixture.
refuse_git_blind_run() {
  rw_shim="$work/$1-bin"; rw_glog="$work/$1-git.log"
  git_shim "$rw_shim" "$rw_glog" "$GIT_BLIND_SNIPPET"
  rw_out=$(cd "$2" && env -i "$REG_STUB_ENV" PATH="$rw_shim:$PATH" HOME="$rw_h" CLAUDE_CONFIG_DIR="$rw_cfg" bash ./install.sh 2>&1)
  rw_rc=$?
}

# refuse_blind_why RC OUT: prints each way a run from refuse_git_blind_run went wrong. The shim must have been reached, so
# the git failure was hit and not skipped. The exit must be non-zero, and the run must write nothing (refuse_untouched).
# Prints nothing when none.
refuse_blind_why() {
  rb_why=""
  grep -q 'rev-parse.*--git-dir' "$rw_glog" 2>/dev/null || rb_why="$rb_why the git shim saw no rev-parse --git-dir call, so the failure was not reached;"
  [ "$1" -ne 0 ] || rb_why="$rb_why exit 0, want non-zero;"
  printf '%s' "$rb_why$(refuse_untouched)"
}

# refuse_wt6: when git cannot read the worktree's git dir, the check must not take the worktree for an unlinked folder.
# Its refusal line (the line with ERROR:) must name git's failure, so a reader sees why the install stopped.
refuse_wt6() {
  name="refuse_wt6: a linked worktree is refused when git cannot read its git dir, the refusal names git's failure, and nothing is written"
  refuse_fixture refuse_wt6 || { bad "$name" "fixture: git worktree add failed"; return; }
  refuse_git_blind_run refuse_wt6 "$rw_wt"
  why=$(refuse_blind_why "$rw_rc")
  printf '%s\n' "$rw_out" | grep 'ERROR:' | grep -qF 'fatal: simulated' || why="$why no refusal line names git's failure [fatal: simulated];"
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "$why"; fi
  rm -rf "$rw_h"
}

# refuse_wt7: a no-.git folder inside a linked worktree, with git unable to read the worktree's git dir. The folder has no
# .git of its own, so is_linked_worktree can tell that it is linked only by asking git. When git fails, the install must
# refuse and write nothing, not read the folder as unlinked. refuse_wt3 covers the subfolder with git working; refuse_wt6
# covers git failing at the worktree root.
refuse_wt7() {
  name="refuse_wt7: a no-.git subfolder of a linked worktree is refused when git cannot read the worktree's git dir, and nothing is written"
  refuse_fixture refuse_wt7 || { bad "$name" "fixture: git worktree add failed"; return; }
  sub_source_fixture "$rw_wt" || { bad "$name" "fixture: the subfolder could not be made"; rm -rf "$rw_h"; return; }
  refuse_git_blind_run refuse_wt7 "$rw_wt/sub"
  why=$(refuse_blind_why "$rw_rc")
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "$why"; fi
  rm -rf "$rw_h"
}

# refuse_wt8: a piped install (bash -s, no script file) run from inside a linked worktree takes the worktree as its source
# from the cwd, and must refuse like a file run. No .git ceiling is set, so git sees the worktree's real git dir.
# The temp-roots override names a folder that holds no fixture, so the worktree is not skipped as a temp clone.
refuse_wt8() {
  name="refuse_wt8: a piped install run from a linked worktree refuses, and writes nothing but one install-log line naming it"
  refuse_fixture refuse_wt8 || { bad "$name" "fixture: git worktree add failed"; return; }
  # The seeded pointer is read before PWD and names the main clone, so drop it: the cwd must be the only source candidate.
  rm -f "$rw_cfg/CLAUDE.md"; rw_ptr=""; rw_snap=$(find "$rw_cfg" | sort)
  out=$(cd "$rw_wt" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rw_h" CLAUDE_CONFIG_DIR="$rw_cfg" \
        CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-root" bash -s < "$INSTALL_SH" 2>&1)
  rc=$?
  refuse_check "$name" "$rc" "$out"
  rm -rf "$rw_h"
}

# refuse_wt9: a caller's GIT_DIR and GIT_WORK_TREE point git at the main clone while the cwd is the linked worktree.
# The check must still read the worktree as linked and refuse, not take the env's main clone for the folder it runs from.
refuse_wt9() {
  name="refuse_wt9: a run from a linked worktree refuses when GIT_DIR and GIT_WORK_TREE name the main clone and the worktree"
  refuse_fixture refuse_wt9 || { bad "$name" "fixture: git worktree add failed"; return; }
  out=$(cd "$rw_wt" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rw_h" CLAUDE_CONFIG_DIR="$rw_cfg" \
        GIT_DIR="$rw_co/.git" GIT_WORK_TREE="$rw_wt" bash ./install.sh 2>&1)
  rc=$?
  refuse_check "$name" "$rc" "$out"
  rm -rf "$rw_h"
}

# pin_refuse_fixture NAME PIN [LOCK_ID]: the pinned checkout $work/NAME-main-live for the pin refusals, set as the globals
# pr_co, pr_pin, pr_cfg and pr_h (the caller removes pr_h). PIN is branch (the pin is a new branch at main's commit) or
# behind (the pin is detached, and main has one commit more). With LOCK_ID, the config folder holds an install lock that
# names it, as a live install run leaves it. pr_msg says which fixture step failed, when one does.
pin_refuse_fixture() {
  pr_co="$work/$1-main"; pr_pin="$work/$1-main-live"; pr_cfg="$work/$1-cfg"; pr_h=$(new_home)
  make_checkout "$pr_co" "# $1 main"
  force_main_branch "$pr_co"
  git -C "$pr_co" worktree add -q --detach "$pr_pin" >/dev/null 2>&1 \
    || { pr_msg="git worktree add failed"; return 1; }
  case "$2" in
    branch) git -C "$pr_pin" switch -q -c pin-on-branch >/dev/null 2>&1 \
      || { pr_msg="the pinned checkout cannot take a branch"; return 1; } ;;
    behind) git -C "$pr_co" commit -q --allow-empty -m "$1 main, one commit past the pin" >/dev/null 2>&1 \
      || { pr_msg="main cannot take a commit"; return 1; } ;;
  esac
  cp "$INSTALL_SH" "$pr_pin/install.sh"
  for sub in $(landed_dirs); do mkdir -p "$pr_pin/$sub"; done
  mkdir -p "$pr_cfg"
  if [ -n "${3:-}" ]; then printf '%s\n' "$3" > "$pr_cfg/.claude-settings-install.lock"; fi
}

# pin_refuse_check NAME RC OUT: a run from the pinned checkout must be refused, with a non-zero exit, a line naming the
# pin, and one install-log line naming it (decision install-hooks-whole). Reads pr_cfg.
pin_refuse_check() {
  log="$pr_cfg/claude-settings-install.log"
  lines=$(wc -l < "$log" 2>/dev/null | tr -d ' ')
  if [ "$2" -eq 0 ]; then bad "$1" "exit 0 from a pinned checkout the refusal should stop"
  elif ! printf '%s\n' "$3" | grep -q 'not detached at'; then bad "$1" "no refusal naming the pin: $3"
  elif [ "$lines" != 1 ]; then bad "$1" "install log holds [${lines:-no file}] lines, want one naming the pin"
  elif ! grep -q 'not detached' "$log"; then bad "$1" "the install-log line does not name the pin: $(cat "$log")"
  else ok "$1"
  fi
}

# refuse_pin1: the pinned checkout <clone>-live is allowed only detached at the commit origin's stable names
# (pin_off_main). On a branch it is refused, and the refusal writes one install-log line naming the pin, as the
# linked-worktree refusal does (decision install-hooks-whole).
refuse_pin1() {
  name="refuse_pin1: install.sh run from the pinned checkout on a branch refuses, and writes one install-log line naming the pin"
  if ! pin_refuse_fixture refuse_pin1 branch; then bad "$name" "FIXTURE $pr_msg"; rm -rf "$pr_h"; return; fi
  out=$(cd "$pr_pin" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$pr_h" CLAUDE_CONFIG_DIR="$pr_cfg" $TMO bash ./install.sh 2>&1)
  rc=$?
  pin_refuse_check "$name" "$rc" "$out"
  rm -rf "$pr_h"
}

# refuse_pin2: a CLAUDE_SETTINGS_LOCK_TOKEN that does not match the lock's id is no lock token, so the pin check still
# runs: a pin detached one commit behind main is refused (pin_off_main). Only a token that names the lock lifts it.
refuse_pin2() {
  name="refuse_pin2: a lock token that does not match the lock's id does not lift the pin check: a pin detached behind main is still refused"
  if ! pin_refuse_fixture refuse_pin2 behind 19990101000000777; then bad "$name" "FIXTURE $pr_msg"; rm -rf "$pr_h"; return; fi
  if git -C "$pr_pin" symbolic-ref -q HEAD >/dev/null; then bad "$name" "FIXTURE the pin is on a branch, not detached"
  elif [ "$(git -C "$pr_pin" rev-parse HEAD)" = "$(git -C "$pr_co" rev-parse refs/heads/main)" ]; then bad "$name" "FIXTURE the pin is at main's commit"
  elif [ "$(head -n 1 "$pr_cfg/.claude-settings-install.lock")" = 19990101000000888 ]; then bad "$name" "FIXTURE the lock's id equals the token passed"
  else
    out=$(cd "$pr_pin" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$pr_h" CLAUDE_CONFIG_DIR="$pr_cfg" CLAUDE_SETTINGS_LOCK_TOKEN=19990101000000888 $TMO bash ./install.sh 2>&1)
    rc=$?
    pin_refuse_check "$name" "$rc" "$out"
  fi
  rm -rf "$pr_h"
}

# refuse_pin3: under a lock token that matches the lock's id, a pin checked out on a branch is still refused. The token
# lifts only the commit comparison (pin_off_main); a branch is a pin the helper never leaves (install.sh, under_lock_token).
refuse_pin3() {
  name="refuse_pin3: under a matching lock token a pin checked out on a branch is still refused, and writes one install-log line naming the pin"
  if ! pin_refuse_fixture refuse_pin3 branch 19990101000000777; then bad "$name" "FIXTURE $pr_msg"; rm -rf "$pr_h"; return; fi
  if ! git -C "$pr_pin" symbolic-ref -q HEAD >/dev/null; then bad "$name" "FIXTURE the pin is not on a branch"
  elif [ "$(head -n 1 "$pr_cfg/.claude-settings-install.lock")" != 19990101000000777 ]; then bad "$name" "FIXTURE the lock's id is not the token passed below"
  else
    out=$(cd "$pr_pin" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$pr_h" CLAUDE_CONFIG_DIR="$pr_cfg" CLAUDE_SETTINGS_LOCK_TOKEN=19990101000000777 $TMO bash ./install.sh 2>&1)
    rc=$?
    pin_refuse_check "$name" "$rc" "$out"
  fi
  rm -rf "$pr_h"
}

# keep_check NAME RC OUT CFG HOME TARGET: the run must exit 0 and point CFG/CLAUDE.md at TARGET.
keep_check() {
  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$4/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$5${pointer#\~}";; esac
  if [ "$2" -ne 0 ]; then bad "$1" "install.sh exited $2: $3"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$6")" ]; then bad "$1" "pointer target [$pointer] != [$6]"
  else ok "$1"; fi
}

keep_wt1() {
  name="keep_wt1: main clone of a repo with a linked worktree still installs and points at its pinned checkout"
  co="$work/keep_wt1-main"; wt="$work/keep_wt1-wt"; cfg="$work/keep_wt1-cfg"
  h=$(new_home)
  make_checkout "$co" "# keep_wt1 main"
  git -C "$co" branch -q -M main
  cp "$INSTALL_SH" "$co/install.sh"
  git -C "$co" worktree add -q --detach "$wt" >/dev/null 2>&1 \
    || { bad "$name" "fixture: git worktree add failed"; rm -rf "$h"; return; }
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  keep_check "$name" "$rc" "$out" "$cfg" "$h" "$co-live"
  rm -rf "$h"
}

keep_plain1() {
  name="keep_plain1: a plain folder copy with no .git still installs"
  dir="$work/keep_plain1-release"; cfg="$work/keep_plain1-cfg"
  h=$(new_home)
  make_checkout "$dir" "# keep_plain1 release"
  rm -rf "$dir/.git"
  cp "$INSTALL_SH" "$dir/install.sh"
  out=$(cd "$dir" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  keep_check "$name" "$rc" "$out" "$cfg" "$h" "$dir"
  rm -rf "$h"
}

# ---- pinned_wt1: install.sh run from the pinned checkout is not refused -----------------------
# The linked-worktree refusal allows exactly <clone>-live. The pinned checkout is a linked
# worktree on a detached HEAD at main's commit, at that path. refuse_wt1 keeps the other side: any
# other linked worktree is still refused.
pinned_wt1() {
  name="pinned_wt1: install.sh run from the pinned checkout <clone>-live is not refused"
  co="$work/pinned_wt1-main"; pin="$work/pinned_wt1-main-live"; cfg="$work/pinned_wt1-cfg"
  h=$(new_home)
  make_checkout "$co" "# pinned_wt1 main"
  force_main_branch "$co"
  git -C "$co" worktree add -q --detach "$pin" >/dev/null 2>&1 \
    || { bad "$name" "fixture: git worktree add failed"; rm -rf "$h"; return; }
  if [ "$(git -C "$pin" rev-parse HEAD)" != "$(git -C "$co" rev-parse refs/heads/main)" ]; then
    bad "$name" "fixture: the pinned checkout is not at local main"; rm -rf "$h"; return
  fi
  cp "$INSTALL_SH" "$pin/install.sh"
  for sub in $(landed_dirs); do mkdir -p "$pin/$sub"; done
  out=$(cd "$pin" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  keep_check "$name" "$rc" "$out" "$cfg" "$h" "$pin"
  rm -rf "$h"
}

# ---- pinoff cases: the pinned checkout <clone>-live is off-main only when it is not at main ----
# Decision merge-reinstalls-from-main: the ~/.claude links point at <clone>-live,
# a detached worktree at main's commit. session_start.sh must not print an off-main line for that
# checkout, and must print one for a pin at any other commit. pinoff1: at main's commit with
# origin/main 2 ahead, the freshness line fires once and no off-main line. pinoff2: a pin one
# commit behind main prints exactly one off-main line, and it names the pin. pinoff3: a full clone
# (not a worktree) detached at main's commit prints no off-main line.
# Each case checks its own fixture first, so a broken setup never reads as a hook result.

# pin_fixture TAG BEHIND AT KIND: a bare origin on main, a clone whose main is one commit past its
# first commit, origin/main BEHIND commits past that main, and a pin at main (AT=main) or at the
# commit before it (AT=old). KIND=worktree makes the pin a linked worktree, KIND=clone a full clone.
# INSTALL=install tracks install.sh and merge/install_from_main.sh in the clone's second commit, so the pin
# holds them as a real pin does. Sets pf_pin, pf_cfg, and pf_msg (the reason it failed, when it returns 1).
pin_fixture() {
  pf_tag="$1"; pf_behind="$2"; pf_at="$3"; pf_kind="$4"; pf_install="${5:-}"; pf_msg=""
  pf_co="$work/$pf_tag-clone"; pf_pin="$work/$pf_tag-clone-live"
  pf_cfg="$work/$pf_tag-cfg"; pf_bare="$work/$pf_tag-origin.git"; pf_extra="$work/$pf_tag-extra"
  git init -q --bare "$pf_bare"
  git -C "$pf_bare" symbolic-ref HEAD refs/heads/main
  make_checkout "$pf_co" "# $pf_tag content" "$pf_bare"
  force_main_branch "$pf_co"
  printf '# %s second\n' "$pf_tag" >> "$pf_co/CLAUDE.md"
  if [ "$pf_install" = install ]; then
    # The install files are tracked in the commit, as a real pin has them: an untracked copy makes the pin dirty.
    mkdir -p "$pf_co/merge" "$pf_co/hooks" && cp "$INSTALL_SH" "$pf_co/install.sh" \
      && cp "$REPO_ROOT/merge/install_from_main.sh" "$pf_co/merge/install_from_main.sh" \
      && printf 'main hook\n' > "$pf_co/hooks/probe_hook.sh" \
      || { pf_msg="cannot copy the install files into the clone"; return 1; }
    ( cd "$pf_co" && git add install.sh merge/install_from_main.sh hooks/probe_hook.sh ) || { pf_msg="cannot stage the install files"; return 1; }
  fi
  if ! ( cd "$pf_co" && git add CLAUDE.md && git commit -q -m second && git push -q origin main ); then
    pf_msg="clone setup failed"; return 1
  fi
  pf_main=$(git -C "$pf_co" rev-parse HEAD)
  pf_old=$(git -C "$pf_co" rev-parse HEAD~1)
  if [ "$pf_behind" -gt 0 ]; then
    git clone -q "$pf_bare" "$pf_extra" || { pf_msg="clone to advance origin failed"; return 1; }
    i=1
    while [ "$i" -le "$pf_behind" ]; do
      if ! ( cd "$pf_extra" && git config user.email t@example.com && git config user.name t \
          && echo "e$i" >> extra.txt && git add extra.txt && git commit -q -m "extra$i" ); then
        pf_msg="extra commit $i failed"; return 1
      fi
      i=$((i + 1))
    done
    ( cd "$pf_extra" && git push -q origin main ) || { pf_msg="push to origin failed"; return 1; }
  fi
  behind_built=$(git -C "$pf_bare" rev-list --count "$pf_main..main")
  if [ "$behind_built" != "$pf_behind" ]; then
    pf_msg="origin/main is $behind_built commits past the clone's main, wanted $pf_behind"; return 1
  fi
  if [ "$pf_at" = old ]; then pf_commit="$pf_old"; else pf_commit="$pf_main"; fi
  if [ "$pf_kind" = clone ]; then
    git clone -q "$pf_bare" "$pf_pin" && git -C "$pf_pin" checkout -q --detach "$pf_commit" \
      || { pf_msg="full clone pin failed"; return 1; }
    [ -d "$pf_pin/.git" ] || { pf_msg="pin is not a full clone"; return 1; }
  else
    git -C "$pf_co" worktree add -q --detach "$pf_pin" "$pf_commit" \
      || { pf_msg="git worktree add failed"; return 1; }
    [ -f "$pf_pin/.git" ] || { pf_msg="pin is not a linked worktree"; return 1; }
  fi
  pf_head=$(git -C "$pf_pin" rev-parse HEAD 2>/dev/null)
  if [ "$pf_head" != "$pf_commit" ]; then pf_msg="pin HEAD $pf_head is not $pf_commit"; return 1; fi
  if git -C "$pf_pin" symbolic-ref -q HEAD >/dev/null 2>&1; then
    pf_msg="pin is on a branch, not detached"; return 1
  fi
  mkdir -p "$pf_cfg"
  printf '@%s/CLAUDE.md\n' "$pf_pin" > "$pf_cfg/CLAUDE.md"
  return 0
}

pinoff1() {
  name="pinoff1: pinned worktree at main's commit, origin/main 2 ahead: one freshness line, no off-main line"
  if ! pin_fixture pinoff1 2 main worktree; then bad "$name" "FIXTURE $pf_msg"; return; fi
  out=$(cd "$pf_pin" && CLAUDE_CONFIG_DIR="$pf_cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/pinoff1.err")
  rc=$?
  errsize=$(wc -c < "$work/pinoff1.err" | tr -d '[:space:]')
  off_lines=$(printf '%s\n' "$out" | grep -c 'not main')
  stale_lines=$(printf '%s\n' "$out" | grep -c 'commits behind origin/main')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$off_lines" != "0" ]; then
    bad "$name" "false off-main line for a checkout at main's commit: $out"
  elif [ "$stale_lines" != "1" ]; then
    bad "$name" "expected one freshness line, got $stale_lines: $out"
  else
    ok "$name"
  fi
}

pinoff2() {
  name="pinoff2: pinned worktree one commit behind main: exactly one off-main line, naming the pin"
  if ! pin_fixture pinoff2 0 old worktree; then bad "$name" "FIXTURE $pf_msg"; return; fi
  out=$(cd "$pf_pin" && CLAUDE_CONFIG_DIR="$pf_cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/pinoff2.err")
  rc=$?
  errsize=$(wc -c < "$work/pinoff2.err" | tr -d '[:space:]')
  off_lines=$(printf '%s\n' "$out" | grep -c 'not main')
  named_lines=$(printf '%s\n' "$out" | grep 'not main' | grep -c 'clone-live')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$off_lines" != "1" ]; then
    bad "$name" "expected exactly one off-main line, got $off_lines: $out"
  elif [ "$named_lines" != "1" ]; then
    bad "$name" "the off-main line does not name the pinned checkout: $out"
  else
    ok "$name"
  fi
}

pinoff3() {
  name="pinoff3: full clone detached at main's commit: no off-main line"
  if ! pin_fixture pinoff3 0 main clone; then bad "$name" "FIXTURE $pf_msg"; return; fi
  out=$(cd "$pf_pin" && CLAUDE_CONFIG_DIR="$pf_cfg" sh "$SESSION_START_SH_DEFAULT" < /dev/null 2>"$work/pinoff3.err")
  rc=$?
  errsize=$(wc -c < "$work/pinoff3.err" | tr -d '[:space:]')
  off_lines=$(printf '%s\n' "$out" | grep -c 'not main')

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc"
  elif [ "$errsize" != "0" ]; then
    bad "$name" "wrote to stderr"
  elif [ "$off_lines" != "0" ]; then
    bad "$name" "false off-main line for a detached clone at main's commit: $out"
  else
    ok "$name"
  fi
}

# ---- install-set cases: one install swaps every guard file at once,
# and one install runs at a time. Copy mode is `install.sh --cloud`: only that path stamps each guard
# file with its INSTALL_ID through put_file, so only that path can show a mix. install.sh has no
# seam, so a `mv` shim first on PATH holds an install between two guard landings. That is the stall a
# held file makes on Windows. The shim logs each guard landing
# with its build. The stall outlasts guard.py's own load wait (_LOAD_WAIT_SECONDS, read from guard.py),
# so a guard that still fails after that wait is a crash a user would see.
TMO=""; command -v timeout >/dev/null 2>&1 && TMO="timeout 150"

# The two files the install-set cases share: the probe that prints the INSTALL_IDs the guard loads, and
# the guard payload, a plain `ls`.
install_set_setup() {
  cat > "$work/loaded-ids.py" <<'EOF'
import runpy, sys
ns = runpy.run_path(sys.argv[1], run_name="guard_probe")
ids = {str(getattr(m, "INSTALL_ID", "(none)")) for name, m in list(sys.modules.items()) if name.startswith("guard")}
ids.add(str(ns.get("INSTALL_ID", "(none)")))
print("\n".join(sorted(ids)))
EOF
  printf '%s' '{"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": "/"}' > "$work/guard-payload.json"
}

# A guard fixture at build $2 in clone folder $1: install.sh, the landed-dirs list, the install files, and
# every hook module from this repo (testing/tracked_tree.sh), with a "# build $2" line appended to guard.py
# and each guard_*.py. The rest stay unstamped.
make_guard_clone() {
  mkdir -p "$1/hooks"
  cp "$INSTALL_SH" "$1/install.sh"
  cp "$REPO_ROOT/landed-dirs.txt" "$1/landed-dirs.txt"
  printf '# fixture CLAUDE.md %s\n' "$2" > "$1/CLAUDE.md"
  printf '{}\n' > "$1/settings.json"
  copy_folder hooks "$1/hooks" || return 1
  for f in "$1/hooks/guard.py" "$1"/hooks/guard_*.py; do
    printf '\n# build %s\n' "$2" >> "$f"
  done
}

# The mv and cp shims, in folder $1. Both source swap_common.sh, which holds the one stall, guard_pause.
# A decision-install-hooks-whole install writes the guard set in two places, and the shims see both:
#   - a stage copy into installs/<id>.tmp/hooks/guard.d/ (cp), logged "staged <name>" once it lands;
#   - the landing of a guard file over hooks/guard*.py (mv, the per-file install of the older copy mode),
#     logged "landed <epoch seconds> <build>", with "install.sh: landed id=<id>" to SWAP_INSTALL_LOG when
#     the file is stamped (guard.py, guard_*.py, launch_guard.py); and the switch of .cs-current (mv), logged the same way
#     with the id of the generation it names.
# Before the second such write of one install whose SWAP_PAUSE is set, guard_pause logs "paused", sleeps
# SWAP_PAUSE seconds and logs "resumed". Before put_file's or the switch's rename (its source ends in
# .cs-new) the mv shim logs "premv <dest> <present|absent> <bytes of the new file>" to $SWAP_EVENTS.
# Every other call passes straight through to the real tool.
make_swap_bin() {
  mkdir -p "$1"
  real_mv=$(command -v mv); real_cp=$(command -v cp)
  cat > "$1/swap_common.sh" <<'EOF'
# guard_pause: the one stall of an install. Once per events file, before the second guard write of an install.
guard_pause() {
  if [ -n "${SWAP_PAUSE:-}" ] && [ "$(grep -cE '^(landed|staged) ' "$SWAP_EVENTS")" = 1 ] && ! grep -q '^paused' "$SWAP_EVENTS"; then
    printf 'paused\n' >> "$SWAP_EVENTS"; sleep "$SWAP_PAUSE"; printf 'resumed\n' >> "$SWAP_EVENTS"
  fi
}
# steal_lock: with SWAP_STEAL_LOCK set to a lock path, the first shim call while that lock exists replaces the lock's
# content with a foreign run's id, as a second run that broke a stale lock would. Once per events file.
steal_lock() {
  if [ -n "${SWAP_STEAL_LOCK:-}" ] && [ -e "$SWAP_STEAL_LOCK" ] && ! grep -q '^stole' "$SWAP_EVENTS"; then
    printf '%s\n' "19990101000000777" > "$SWAP_STEAL_LOCK"
    printf 'stole\n' >> "$SWAP_EVENTS"
  fi
}
EOF
  cat > "$1/mv" <<EOF
#!/bin/sh
. "\$(dirname "\$0")/swap_common.sh"
steal_lock
dest=""; src=""
for a in "\$@"; do src="\$dest"; dest="\$a"; done
case "\$src" in
  *.cs-new)
    printf 'premv %s %s %s\n' "\$dest" "\$([ -e "\$dest" ] || [ -L "\$dest" ] && echo present || echo absent)" "\$(wc -c < "\$src" | tr -d ' ')" >> "\$SWAP_EVENTS" ;;
esac
case "\$dest" in
  */hooks/guard*.py) guard_pause ;;
esac
"$real_mv" "\$@" || exit \$?
case "\$dest" in
  */hooks/guard*.py|*/hooks/launch_guard.py)
    printf 'landed %s %s\n' "\$(date +%s)" "\$(sed -n 's/^# build //p' "\$dest" | head -n1)" >> "\$SWAP_EVENTS"
    case "\$(basename "\$dest")" in
      guard.py|guard_*.py|launch_guard.py)
        if [ -n "\${SWAP_INSTALL_LOG:-}" ]; then
          printf '%s install.sh: landed id=%s\n' "\$(date +%Y-%m-%dT%H:%M:%S%z | sed 's/\(..\)\$/:\1/')" "\$(sed -n 's/^INSTALL_ID = "\([^"]*\)".*/\1/p' "\$dest" | head -n1)" >> "\$SWAP_INSTALL_LOG"
        fi ;;
    esac ;;
  */.cs-current)
    printf 'landed %s %s\n' "\$(date +%s)" "\$(sed -n 's/^# build //p' "\$dest/hooks/guard.py" | head -n1)" >> "\$SWAP_EVENTS"
    if [ -n "\${SWAP_INSTALL_LOG:-}" ]; then
      printf '%s install.sh: landed id=%s\n' "\$(date +%Y-%m-%dT%H:%M:%S%z | sed 's/\(..\)\$/:\1/')" "\$(basename "\$(readlink "\$dest")")" >> "\$SWAP_INSTALL_LOG"
    fi ;;
esac
EOF
  cat > "$1/cp" <<EOF
#!/bin/sh
. "\$(dirname "\$0")/swap_common.sh"
steal_lock
dest=""
for a in "\$@"; do dest="\$a"; done
case "\$dest" in
  *.tmp/hooks/guard.d/*) guard_pause ;;
esac
"$real_cp" "\$@" || exit \$?
case "\$dest" in
  *.tmp/hooks/guard.d/*) printf 'staged %s\n' "\$(basename "\$dest")" >> "\$SWAP_EVENTS" ;;
esac
EOF
  chmod +x "$1/mv" "$1/cp"
}

# One copy-mode install of clone $1 into config dir $2, logging guard landings to events file $3. $4,
# when given, is the stall in seconds before the second guard landing. The caller sets $h (home) and
# $swap_bin (the shim folder). Run it in the background to overlap two installs. TMPDIR is unset for the run: a fixture
# under the temp folder would be skipped as a temp clone.
run_cloud() {
  ( cd "$1" && env -u TMPDIR HOME="$h" CLAUDE_CONFIG_DIR="$2" SWAP_EVENTS="$3" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" ${4:+SWAP_PAUSE="$4"} ${5:+SWAP_INSTALL_LOG="$5"} \
      PATH="$swap_bin:$PATH" $TMO bash ./install.sh --cloud )
}

# The distinct INSTALL_ID values the real guard loads from config dir $1, one per line.
loaded_ids() {
  env -u CLAUDE_CODE_SESSION_ID CLAUDE_CONFIG_DIR="$1" HOME="$h" PYTHONPATH= \
    python3 -B "$work/loaded-ids.py" "$1/hooks/guard.py" 2>/dev/null | sort -u
}

# One guard run through the installed hook, the way Claude Code runs it: the payload on stdin. Stdout
# goes to file $2. Empty stdout is an allow. A crash deny names guard-crash.
guard_run() {
  env -u CLAUDE_CODE_SESSION_ID CLAUDE_CONFIG_DIR="$1" HOME="$h" CLAUDE_GUARD_ROOT_PID="$$" PYTHONPATH= \
    python3 -B "$1/hooks/guard.py" < "$work/guard-payload.json" > "$2" 2>/dev/null
}

# ---- swap1sh: a cloud install stalled while it stages never shows a mixed live set, and the guard never crashes ----
# Decision install-hooks-whole: a generation is staged whole, then one rename switches to it. So while install 2 is
# stalled between two staged guard files, every live guard file still carries install 1's build, and a guard run
# that loads the set in that window is an allow. The stall is the shim's guard_pause, the second guard write of
# install 2: a staged copy (new layout) or a landing over hooks/guard*.py (the per-file layout of the older copy).
swap1sh() {
  name="swap1sh: a cloud install stalled while it stages its guard set never shows a mixed live set, and the guard never crashes"
  install_set_setup
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/swap1sh-bin"
  make_swap_bin "$swap_bin"
  make_guard_clone "$work/swap1sh-one" one
  make_guard_clone "$work/swap1sh-two" two
  wait_s=$(sed -n 's/^_LOAD_WAIT_SECONDS = \([0-9][0-9]*\).*/\1/p' "$REPO_ROOT/hooks/guard.py" | head -n1)
  pause=$(( ${wait_s:-5} * 2 + 2 ))
  ev1="$work/swap1sh-ev1"; ev2="$work/swap1sh-ev2"; : > "$ev1"; : > "$ev2"
  run_cloud "$work/swap1sh-one" "$cfg" "$ev1" > "$work/swap1sh-run1" 2>&1; rc1=$?
  id1=$(loaded_ids "$cfg")
  run_cloud "$work/swap1sh-two" "$cfg" "$ev2" "$pause" > "$work/swap1sh-run2" 2>&1 &
  p2=$!
  # Bounded sampler: real guard runs while install 2 is alive, at most 300 of them. While the stall is on
  # (paused, not yet resumed), each pass also reads the build of every live guard file.
  loads=0; crashes=0; others=0; n=0; window=0; mixed=0; mixed_seen=""; gout="$work/swap1sh-guard.out"
  crash_where=""
  while kill -0 "$p2" 2>/dev/null && [ "$n" -lt 300 ]; do
    n=$((n + 1))
    cur_before=$(readlink "$cfg/.cs-current" 2>/dev/null)
    guard_run "$cfg" "$gout"
    cur_after=$(readlink "$cfg/.cs-current" 2>/dev/null)
    loads=$((loads + 1))
    in_window=no
    if grep -q '^paused' "$ev2" && ! grep -q '^resumed' "$ev2"; then in_window=yes; fi
    if grep -q 'guard-crash' "$gout"; then
      crashes=$((crashes + 1))
      [ -n "$crash_where" ] || crash_where="first crash, stall window: $in_window, live generation changed during the run: $([ "$cur_before" = "$cur_after" ] && echo no || echo yes), guard.log: $(tail -n 1 "$cfg/guard.log" 2>/dev/null | cut -c1-240)"
    elif [ -s "$gout" ]; then others=$((others + 1)); fi
    if [ "$in_window" = yes ]; then
      window=$((window + 1))
      live=$(sed -n 's/^# build //p' "$cfg"/hooks/guard*.py 2>/dev/null | sort -u | tr '\n' ' ')
      if [ "$live" != "one " ]; then mixed=$((mixed + 1)); mixed_seen="$live"; fi
    fi
  done
  wait "$p2"; rc2=$?
  stalled=$(grep -c '^paused' "$ev2")
  id2=$(loaded_ids "$cfg")

  if [ "$rc1" -ne 0 ] || [ "$(printf '%s\n' "$id1" | grep -c .)" != 1 ]; then
    bad "$name" "setup: install 1 exit $rc1, loaded ids [$id1]"
  elif [ "$stalled" != 1 ]; then bad "$name" "precondition: the stall never fired, so the case proves nothing"
  elif [ "$window" -lt 1 ]; then bad "$name" "precondition: no live-set sample was taken during the stall, so the case proves nothing"
  elif [ "$mixed" -gt 0 ]; then bad "$name" "$mixed of $window live-set samples during the stall held mixed builds [$mixed_seen], want install 1's build only"
  elif [ "$rc2" -ne 0 ]; then bad "$name" "install 2 exit $rc2: $(cat "$work/swap1sh-run2")"
  elif [ "$crashes" -gt 0 ]; then bad "$name" "$crashes of $loads guard runs during install 2 were guard-crash denies; $crash_where"
  elif [ "$others" -gt 0 ]; then bad "$name" "$others of $loads guard runs during install 2 were a deny, not an allow"
  elif [ "$loads" -lt 3 ]; then bad "$name" "precondition: only $loads guard runs during install 2, so the window is not covered"
  elif [ "$(printf '%s\n' "$id2" | grep -c .)" != 1 ] || [ "$id2" = "$id1" ]; then
    bad "$name" "after install 2 the guard loads [$id2] (install 1: [$id1]), want one new id"
  else ok "$name"
  fi
  rm -rf "$h"
}

# ---- guardsw1: a guard whose file was read before a cloud switch, and that runs after it, judges the call ----
# Decision install-hooks-whole: a process keeps to one generation. A guard started before a switch read the bytes of the
# old guard.py. Its folder is then worked out from its path after the switch (hooks/guard.py: _HERE is the realpath of
# __file__), so its modules come from the new set while its INSTALL_ID stays the old one, and it fails closed. This case
# makes that order certain: the old bytes run at the flat path after install 2 has switched, so no timing window is needed.
guardsw1() {
  name="guardsw1: a guard whose file was read before a cloud switch, and that runs after it, judges the call without a guard-crash"
  install_set_setup
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/guardsw1-bin"
  make_swap_bin "$swap_bin"
  make_guard_clone "$work/guardsw1-one" one
  make_guard_clone "$work/guardsw1-two" two
  ev1="$work/guardsw1-ev1"; ev2="$work/guardsw1-ev2"; : > "$ev1"; : > "$ev2"
  run_cloud "$work/guardsw1-one" "$cfg" "$ev1" > "$work/guardsw1-run1" 2>&1; rc1=$?
  cp "$cfg/hooks/guard.py" "$work/guardsw1-old-guard.py"
  run_cloud "$work/guardsw1-two" "$cfg" "$ev2" > "$work/guardsw1-run2" 2>&1; rc2=$?
  now=$(sed -n 's/^# build //p' "$cfg/hooks/guard.py" | head -n1)
  ( cd "$work" && env -u CLAUDE_CODE_SESSION_ID CLAUDE_CONFIG_DIR="$cfg" HOME="$h" CLAUDE_GUARD_ROOT_PID="$$" PYTHONPATH= \
      python3 -B -c 'import sys; g = {"__file__": sys.argv[2], "__name__": "__main__"}; exec(compile(open(sys.argv[1], encoding="utf-8").read(), sys.argv[2], "exec"), g)' \
      "$work/guardsw1-old-guard.py" "$cfg/hooks/guard.py" < "$work/guard-payload.json" > "$work/guardsw1-out" 2>/dev/null )
  out=$(head -c 200 "$work/guardsw1-out")

  if [ "$rc1" -ne 0 ] || [ "$rc2" -ne 0 ]; then bad "$name" "setup: install exit $rc1 / $rc2: $(tail -n 3 "$work/guardsw1-run2")"
  elif [ "$now" != two ]; then bad "$name" "precondition: after install 2 the flat guard.py is build [$now], not the new set, so the case proves nothing"
  elif grep -q 'guard-crash' "$work/guardsw1-out"; then bad "$name" "the guard read before the switch was denied after it, as a guard-crash: $out"
  elif [ -s "$work/guardsw1-out" ]; then bad "$name" "the guard read before the switch did not allow the call after it: $out"
  else ok "$name"
  fi
  rm -rf "$h"
}

# The install-log span check for lock1sh. A guard landing is logged "install.sh: landed id=<id>", where <id>
# is the INSTALL_ID that put_file stamped into the landed guard file, so it names its install. Prints
# "bad <problem>" for each landing with no id or outside the start and end lines of its own id, then
# "in A <n>" and "in B <n>": the tagged landings inside the first and the second install's span.
landing_span_report() {
  awk '
    /install\.sh: (start|end|landed)/ {
      if ($0 ~ /install\.sh: start/) kind = "start"
      else if ($0 ~ /install\.sh: end/) kind = "end"
      else kind = "landed"
      id = ""
      if (match($0, /id=[^ ]*/)) id = substr($0, RSTART + 3, RLENGTH - 3)
      if (kind == "start") { if (!(id in s)) order[++m] = id; s[id] = NR }
      else if (kind == "end") e[id] = NR
      else lands[NR] = id
    }
    END {
      for (n = 1; n <= NR; n++) {
        if (!(n in lands)) continue
        id = lands[n]
        if (id == "") { print "bad guard landing at install log line " n " carries no install id"; continue }
        if (!(id in s) || !(id in e) || s[id] > n || e[id] < n) {
          print "bad guard landing of install " id " at install log line " n " is outside its own start and end"
          continue
        }
        if (id == order[1]) a++
        else if (id == order[2]) b++
      }
      print "in A " (a + 0)
      print "in B " (b + 0)
    }
  ' "$1"
}

# ---- lock1sh: a second install waits for the first, or refuses with one clear line ----------------
# ---- lock1sh: a second cloud install started while the first is stalled takes the lock after it, or refuses with one line ----
# Decision install-hooks-whole: one install at a time, one lock file. Install A stalls while it stages (swap1sh's
# seam). Install B starts only once A has paused, so B runs while A holds the lock. The lock file is there while A
# is stalled and gone once both have ended. B lands no guard switch before A's end line, or prints one lock line.
lock1sh() {
  name="lock1sh: a second cloud install started while the first is stalled waits for the lock, and the lock is held through the stall and released after both"
  install_set_setup
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/lock1sh-bin"
  make_swap_bin "$swap_bin"
  make_guard_clone "$work/lock1sh-one" A
  make_guard_clone "$work/lock1sh-two" B
  evA="$work/lock1sh-evA"; evB="$work/lock1sh-evB"; : > "$evA"; : > "$evB"
  run_cloud "$work/lock1sh-one" "$cfg" "$evA" 6 "$cfg/claude-settings-install.log" > "$work/lock1sh-runA" 2>&1 &
  pA=$!
  # Bounded poll until A has stalled, so B starts during A's stall. The stall is the shim's event, not a clock.
  n=0
  while ! grep -q '^paused' "$evA" 2>/dev/null && kill -0 "$pA" 2>/dev/null && [ "$n" -lt 3000 ]; do
    n=$((n + 1))
    sleep 0.05
  done
  alive=no; kill -0 "$pA" 2>/dev/null && alive=yes
  held=no; [ -e "$cfg/.claude-settings-install.lock" ] && held=yes
  run_cloud "$work/lock1sh-two" "$cfg" "$evB" "" "$cfg/claude-settings-install.log" > "$work/lock1sh-runB" 2>&1 &
  pB=$!
  # Bounded wait: both installs end, at most 3000 polls. The order comes from the install log, never from a
  # clock. install.sh appends "start" after it takes the lock and "end" before it releases it, both to one log,
  # so the line order is the order of the lock. A clock here would time when this loop saw A exit, not when A let go.
  n=0
  while { kill -0 "$pA" 2>/dev/null || kill -0 "$pB" 2>/dev/null; } && [ "$n" -lt 3000 ]; do
    n=$((n + 1))
    sleep 0.05
  done
  wait "$pA"; rcA=$?
  wait "$pB"; rcB=$?
  order=$(grep -E -o 'install\.sh: (start|end)' "$cfg/claude-settings-install.log" 2>/dev/null | sed 's/install\.sh: //' | tr '\n' ' ')
  bFirst=$(sed -n 's/^landed \([0-9][0-9]*\) .*/\1/p' "$evB" | head -n1)
  lockLines=$(grep -ciE 'lock|another install|already running|waiting' "$work/lock1sh-runB")
  span=$(landing_span_report "$cfg/claude-settings-install.log")
  spanBad=$(printf '%s\n' "$span" | sed -n 's/^bad //p' | head -n1)
  inA=$(printf '%s\n' "$span" | sed -n 's/^in A //p')
  inB=$(printf '%s\n' "$span" | sed -n 's/^in B //p')

  if [ "$alive" != yes ]; then bad "$name" "precondition: install A had already exited when install B started, so the case proves nothing"
  elif [ "$(grep -c '^paused' "$evA")" -lt 1 ]; then
    bad "$name" "precondition: install A never stalled, so the case proves nothing; A events [$(tr '\n' ' ' < "$evA")], A output [$(tail -n 3 "$work/lock1sh-runA" | tr '\n' ' ')]"
  elif [ "$held" != yes ]; then bad "$name" "install A is stalled but its lock file is not there: the lock is not held through the stall"
  elif [ "$order" != "start end " ] && [ "$order" != "start end start end " ]; then
    bad "$name" "install B took the install lock before install A ended, while A was stalled: install log order [$order], want A's start and end before B's start"
  elif [ -n "$bFirst" ] && [ "$order" != "start end start end " ]; then
    bad "$name" "install B landed guard files without taking the install lock: install log order [$order], want A's start and end, then B's start and end"
  elif [ -n "$spanBad" ]; then bad "$name" "$spanBad"
  elif [ "${inA:-0}" -lt 1 ]; then bad "$name" "precondition: no guard landing of install A is logged inside its own start and end, so the case proves nothing"
  elif [ -n "$bFirst" ] && [ "${inB:-0}" -lt 1 ]; then
    bad "$name" "install B landed guard files, but none is logged inside its own start and end"
  elif [ -z "$bFirst" ] && [ "$lockLines" != 1 ]; then
    bad "$name" "install B landed no guard file and printed $lockLines lock line(s), want one clear line"
  elif [ "$rcA" -ne 0 ]; then bad "$name" "install A exit $rcA: $(cat "$work/lock1sh-runA")"
  elif [ -n "$bFirst" ] && [ "$rcB" -ne 0 ]; then bad "$name" "install B landed its guard files but exit $rcB"
  elif [ -e "$cfg/.claude-settings-install.lock" ]; then
    bad "$name" "the lock file is still there after both installs ended: the lock is not released"
  else
    builds=$(sed -n 's/^# build //p' "$cfg"/hooks/guard*.py | sort -u | wc -l | tr -d ' ')
    if [ "$builds" = 1 ]; then ok "$name"
    else bad "$name" "after both installs the guard files carry $builds builds, want one whole set"
    fi
  fi
  rm -rf "$h"
}

# ---- nested files: a file in a subfolder of a landed folder lands under the config folder, and a later install
# removes it when main drops it, and leaves a person's own file or folder in that subfolder alone.

# Local mode: the nested file is a link under the config folder that resolves to its content.
nest_local1() {
  name="nest_local1: a local install lands a file in a subfolder of a landed folder under the config folder"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/nest_local1-checkout"
  retired_checkout "$co" nest_local1
  mkdir -p "$co/hooks/sub"
  printf '#!/bin/sh\necho nested\n' > "$co/hooks/sub/nested_hook.sh"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  content=$(cat "$cfg/hooks/sub/nested_hook.sh" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$content" != "$(printf '#!/bin/sh\necho nested')" ]; then
    bad "$name" "hooks/sub/nested_hook.sh did not land under $cfg/hooks/sub, found [$content]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- installlog2: a run that times out on a live lock writes one install-log line naming the lock ----------
# installlog1 covers a run that takes the lock. A run that waits out CLAUDE_SETTINGS_LOCK_WAIT on a lock another
# run holds exits 1 with a stderr line only, so the install log shows no trace of it (decision install-hooks-whole).
# The one line names the lock, and no start line is written: the run never took the lock.
installlog2() {
  name="installlog2: a run that times out on a live lock writes one install-log line naming the lock, and no start line"
  h=$(new_home); cfg="$h/.claude-cfg"; clone="$work/installlog2-clone"
  make_guard_clone "$clone" one
  mkdir -p "$cfg"; printf '19990101000000777\n' > "$cfg/.claude-settings-install.lock"
  out=$( cd "$clone" && env HOME="$h" CLAUDE_CONFIG_DIR="$cfg" CLAUDE_SETTINGS_LOCK_TOKEN= CLAUDE_SETTINGS_LOCK_WAIT=1 \
      CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" $TMO bash ./install.sh --cloud 2>&1 )
  rc=$?
  log="$cfg/claude-settings-install.log"
  lines=$(wc -l < "$log" 2>/dev/null | tr -d ' ')
  if [ "$rc" -ne 1 ]; then bad "$name" "exit $rc, want 1: $out"
  elif [ "$lines" != 1 ]; then bad "$name" "the install log holds [${lines:-no file}] lines, want one line naming the lock"
  elif ! grep -q 'lock' "$log"; then bad "$name" "the one install-log line does not name the lock: $(cat "$log")"
  elif grep -q 'install.sh: start' "$log"; then bad "$name" "a start line was written for a run that never took the lock: $(cat "$log")"
  else ok "$name"
  fi
  rm -rf "$h"
}

# Cloud mode: the same file lands through the generation, as the other files of a landed folder do.
nest_cloud1() {
  name="nest_cloud1: a cloud install lands a file in a subfolder of a landed folder under the config folder"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/nest_cloud1-checkout"
  retired_checkout "$co" nest_cloud1
  mkdir -p "$co/hooks/sub"
  printf '#!/bin/sh\necho nested cloud\n' > "$co/hooks/sub/nested_hook.sh"

  out=$(retired_run "$co" "$h" "$cfg" cloud); rc=$?
  content=$(cat "$cfg/hooks/sub/nested_hook.sh" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh --cloud exited $rc: $out"
  elif [ "$content" != "$(printf '#!/bin/sh\necho nested cloud')" ]; then
    bad "$name" "hooks/sub/nested_hook.sh did not land under $cfg/hooks/sub, found [$content]"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- lockrm1: a stale install lock that rm and mv both refuse does not hold the wait forever ----------------
# A lock older than ten minutes is a dead run's and is broken. When the removal fails, the wait must still end: its
# tries count down, and the run exits 1 with one line naming the lock. The shims refuse every rm or mv whose argument
# is the lock path, and log each refusal, so no removal or rename can succeed. The fresh-lock run is the control: a
# live run's lock is refused at once, as it is today.
# lockrm1_run AGE: one cloud install against a lock aged AGE (fresh or old). Sets lr_ended (yes, or no when the
# installer was still alive at the cap and was killed), lr_rc. The cap is 20 s: a run that ends takes about a second.
lockrm1_run() {
  printf '19990101000000777\n' > "$lockrm1_lock"
  if [ "$1" = old ]; then touch -t 202001010000 "$lockrm1_lock"; fi
  : > "$lockrm1_ev"
  ( cd "$lockrm1_clone" && exec env HOME="$lockrm1_h" CLAUDE_CONFIG_DIR="$lockrm1_cfg" CLAUDE_SETTINGS_LOCK_TOKEN= CLAUDE_SETTINGS_LOCK_WAIT=1 \
      CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" PATH="$lockrm1_shim:$PATH" bash ./install.sh --cloud ) > "$lockrm1_out" 2>&1 &
  lr_pid=$!
  lr_n=0
  while kill -0 "$lr_pid" 2>/dev/null && [ "$lr_n" -lt 400 ]; do lr_n=$((lr_n + 1)); sleep 0.05; done
  lr_ended=yes
  if kill -0 "$lr_pid" 2>/dev/null; then lr_ended=no; kill "$lr_pid" 2>/dev/null; fi
  wait "$lr_pid" 2>/dev/null; lr_rc=$?
}

lockrm1() {
  name="lockrm1: a stale install lock that rm and mv both refuse ends the wait within 20 s, exits 1, and prints one line naming the lock"
  lockrm1_h=$(new_home); lockrm1_cfg="$lockrm1_h/.claude-cfg"; lockrm1_shim="$work/lockrm1-bin"
  lockrm1_ev="$work/lockrm1-ev"; lockrm1_out="$work/lockrm1-run"
  lockrm1_clone="$work/lockrm1-clone"; lockrm1_lock="$lockrm1_cfg/.claude-settings-install.lock"
  mkdir -p "$lockrm1_shim" "$lockrm1_cfg"; : > "$lockrm1_ev"
  make_guard_clone "$lockrm1_clone" A
  real_rm=$(command -v rm); real_mv=$(command -v mv)
  for tool in rm mv; do
    case "$tool" in rm) real="$real_rm" ;; *) real="$real_mv" ;; esac
    cat > "$lockrm1_shim/$tool" <<EOF
#!/bin/sh
for a in "\$@"; do
  if [ "\$a" = "$lockrm1_lock" ]; then printf 'refused $tool\n' >> "$lockrm1_ev"; echo "$tool: refused for the test" >&2; exit 1; fi
done
exec "$real" "\$@"
EOF
    chmod +x "$lockrm1_shim/$tool"
  done

  lockrm1_run fresh
  fresh_ended=$lr_ended; fresh_rc=$lr_rc; fresh_lines=$(grep -c 'lock' "$lockrm1_out"); fresh_out=$(cat "$lockrm1_out")
  lockrm1_run old
  refusals=$(grep -c '^refused' "$lockrm1_ev")

  if [ "$fresh_ended" != yes ] || [ "$fresh_rc" -ne 1 ] || [ "$fresh_lines" != 1 ]; then
    bad "$name" "precondition: a fresh lock held by another run ends the wait with exit 1 and one line naming the lock (ended $fresh_ended, exit $fresh_rc, $fresh_lines lock lines): $fresh_out"
  elif [ "$lr_ended" = no ]; then
    bad "$name" "the installer spun past 20 s on a stale lock that rm and mv both refused: the wait does not count its tries when the removal fails"
  elif [ "$lr_rc" -eq 0 ]; then bad "$name" "exit 0 on a stale lock that could not be removed: $(cat "$lockrm1_out")"
  elif [ "$refusals" -lt 1 ]; then bad "$name" "precondition: no rm or mv was refused on the lock, so the case proves nothing"
  elif [ "$(grep -c 'lock' "$lockrm1_out")" != 1 ]; then
    bad "$name" "want one line naming the lock, got $(grep -c 'lock' "$lockrm1_out"): $(cat "$lockrm1_out")"
  else ok "$name"
  fi
  rm -rf "$lockrm1_h"
}

# ---- locktrap1: the exit trap of a run leaves a lock that a second run took over -----------------------------
# The lock file is one run's. When a second run breaks a stale lock and takes it, the first run's exit must not remove
# the second run's lock. The swap shims take the lock over on the first guard write (SWAP_STEAL_LOCK, steal_lock),
# with no pause and no second install, so the result does not depend on timing.
locktrap1() {
  name="locktrap1: an install whose lock a second run takes over leaves that lock in place at its exit"
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/locktrap1-bin"
  make_swap_bin "$swap_bin"
  clone="$work/locktrap1-clone"; make_guard_clone "$clone" one
  ev="$work/locktrap1-ev"; : > "$ev"
  lock="$cfg/.claude-settings-install.lock"; log="$cfg/claude-settings-install.log"
  ( cd "$clone" && env HOME="$h" CLAUDE_CONFIG_DIR="$cfg" CLAUDE_SETTINGS_LOCK_TOKEN= SWAP_EVENTS="$ev" SWAP_STEAL_LOCK="$lock" SWAP_INSTALL_LOG="$log" \
      CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" PATH="$swap_bin:$PATH" $TMO bash ./install.sh --cloud ) > "$work/locktrap1-run" 2>&1
  rc=$?
  first=$(head -n 1 "$lock" 2>/dev/null)

  if [ "$rc" -ne 0 ]; then bad "$name" "install exit $rc: $(tail -n 3 "$work/locktrap1-run")"
  elif ! grep -q '^stole' "$ev"; then bad "$name" "precondition: no second run took the lock over, so the case proves nothing"
  elif [ ! -e "$lock" ]; then bad "$name" "the exit trap removed the lock a second run holds"
  elif [ "$first" != "19990101000000777" ]; then bad "$name" "the lock holds [$first] after the exit, want the second run's id 19990101000000777"
  else ok "$name"
  fi
  rm -rf "$h"
}

# Local mode prune. The link in the config folder stands for the one an earlier install made to the file; a build
# that lands subfolders records it in its own run, so the seed does not decide the verdict. A person's own file and
# a person's own folder sit beside it, and both must survive the second install.
nest_prune_local1() {
  name="nest_prune_local1: a local install removes a dropped file of a subfolder of a landed folder, leaves a person's own file and folder there, and does not prune through a person's folder link"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/nest_prune_local1-checkout"
  retired_checkout "$co" nest_prune_local1
  mkdir -p "$co/hooks/sub" "$co/hooks/linked" "$cfg/hooks/sub/mine"
  printf '#!/bin/sh\necho gone\n' > "$co/hooks/sub/gone_hook.sh"
  printf '#!/bin/sh\necho linked gone\n' > "$co/hooks/linked/gone2"
  ln -sfn "$co/hooks/sub/gone_hook.sh" "$cfg/hooks/sub/gone_hook.sh"
  printf 'a person wrote this\n' > "$cfg/hooks/sub/manual.sh"
  printf 'a person wrote this too\n' > "$cfg/hooks/sub/mine/notes.txt"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  # The person moves the folder the first install made for hooks/linked to their own, and links hooks/linked to it.
  mv "$cfg/hooks/linked" "$h/linked_elsewhere"; ln -s "$h/linked_elsewhere" "$cfg/hooks/linked"
  rm -f "$co/hooks/sub/gone_hook.sh" "$co/hooks/linked/gone2"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -e "$cfg/hooks/sub/gone_hook.sh" ] || [ -L "$cfg/hooks/sub/gone_hook.sh" ]; then
    bad "$name" "stale entry $cfg/hooks/sub/gone_hook.sh survived the second install"
  elif [ ! -f "$cfg/hooks/sub/manual.sh" ] || [ -L "$cfg/hooks/sub/manual.sh" ] \
       || [ "$(cat "$cfg/hooks/sub/manual.sh")" != "a person wrote this" ]; then
    bad "$name" "a person's own file in hooks/sub was removed or changed"
  elif [ ! -f "$cfg/hooks/sub/mine/notes.txt" ] || [ "$(cat "$cfg/hooks/sub/mine/notes.txt")" != "a person wrote this too" ]; then
    bad "$name" "a person's own folder in hooks/sub was removed or changed"
  elif ! printf '%s\n' "$out2" | grep -q 'hooks/linked is not a folder the install made; main no longer ships hooks/linked/gone2'; then
    bad "$name" "the prune through a person's folder link printed no refusal line: $out2"
  elif [ ! -e "$h/linked_elsewhere/gone2" ] && [ ! -L "$h/linked_elsewhere/gone2" ]; then
    bad "$name" "the file behind a person's folder link was removed by the prune"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# Cloud mode prune: the same claim through the generation. The seed is the same stand-in as in nest_prune_local1.
nest_prune_cloud1() {
  name="nest_prune_cloud1: a cloud install removes a dropped file of a subfolder of a landed folder, leaves a person's own file and folder there, and does not prune through a person's folder link"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/nest_prune_cloud1-checkout"
  retired_checkout "$co" nest_prune_cloud1
  mkdir -p "$co/hooks/sub" "$co/hooks/linked" "$cfg/hooks/sub/mine"
  printf '#!/bin/sh\necho gone cloud\n' > "$co/hooks/sub/gone_hook.sh"
  printf '#!/bin/sh\necho linked gone\n' > "$co/hooks/linked/gone2"
  ln -sfn "$co/hooks/sub/gone_hook.sh" "$cfg/hooks/sub/gone_hook.sh"
  printf 'a person wrote this\n' > "$cfg/hooks/sub/manual.sh"
  printf 'a person wrote this too\n' > "$cfg/hooks/sub/mine/notes.txt"

  out1=$(retired_run "$co" "$h" "$cfg" cloud); rc1=$?
  # The person moves the folder the first install made for hooks/linked to their own, and links hooks/linked to it.
  mv "$cfg/hooks/linked" "$h/linked_elsewhere"; ln -s "$h/linked_elsewhere" "$cfg/hooks/linked"
  rm -f "$co/hooks/sub/gone_hook.sh" "$co/hooks/linked/gone2"
  out2=$(retired_run "$co" "$h" "$cfg" cloud); rc2=$?

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh --cloud exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -e "$cfg/hooks/sub/gone_hook.sh" ] || [ -L "$cfg/hooks/sub/gone_hook.sh" ]; then
    bad "$name" "stale entry $cfg/hooks/sub/gone_hook.sh survived the second cloud install"
  elif [ ! -f "$cfg/hooks/sub/manual.sh" ] || [ -L "$cfg/hooks/sub/manual.sh" ] \
       || [ "$(cat "$cfg/hooks/sub/manual.sh")" != "a person wrote this" ]; then
    bad "$name" "a person's own file in hooks/sub was removed or changed"
  elif [ ! -f "$cfg/hooks/sub/mine/notes.txt" ] || [ "$(cat "$cfg/hooks/sub/mine/notes.txt")" != "a person wrote this too" ]; then
    bad "$name" "a person's own folder in hooks/sub was removed or changed"
  elif ! printf '%s\n' "$out2" | grep -q 'hooks/linked is not a folder the install made; main no longer ships hooks/linked/gone2'; then
    bad "$name" "the prune through a person's folder link printed no refusal line: $out2"
  elif [ ! -e "$h/linked_elsewhere/gone2" ] && [ ! -L "$h/linked_elsewhere/gone2" ]; then
    bad "$name" "the file behind a person's folder link was removed by the cloud prune"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- refused landings: a person's blocker on the way to a file main ships under a subfolder of a landed folder ----
# install.sh refuses such a landing and prints a line that names the blocker. Each case builds one blocker and runs
# local or cloud ($1 is the mode). The refusal line is asserted with the disk state: a mutant that lands or removes past
# the blocker can leave the disk looking right, and only the missing line shows the refusal did not run.
NEST_REFUSED="a link or a file of yours sits where a folder under hooks lands"

# A person's regular file sits where main's subfolder hooks/sub lands. The landing is refused and the file is kept.
nest_file_way() {
  name="nest_file_way_$1: a $1 install refuses to land a file of main's under a subfolder that is a file of the person's, and keeps that file"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/nest_file_way_$1-checkout"
  retired_checkout "$co" "nest_file_way_$1"
  mkdir -p "$co/hooks/sub"
  printf '#!/bin/sh\necho nested\n' > "$co/hooks/sub/nested_hook.sh"
  mkdir -p "$cfg/hooks"
  printf 'a person wrote this\n' > "$cfg/hooks/sub"

  out=$(retired_run "$co" "$h" "$cfg" "$1"); rc=$?
  if ! printf '%s\n' "$out" | grep -q "hooks/sub: $NEST_REFUSED"; then
    bad "$name" "the refusal line for hooks/sub did not print (rc=$rc): $out"
  elif [ -L "$cfg/hooks/sub" ] || [ ! -f "$cfg/hooks/sub" ] || [ "$(cat "$cfg/hooks/sub")" != "a person wrote this" ]; then
    bad "$name" "the person's file at hooks/sub was removed or changed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}
nest_file_way_local() { nest_file_way local; }
nest_file_way_cloud() { nest_file_way cloud; }

# A person's folder link sits where main's subfolder hooks/sub lands, and main still ships hooks/sub/nested_hook.sh. The
# landing is refused: the link stays as it was, and the folder it points at gets no file.
nest_link_way() {
  name="nest_link_way_$1: a $1 install refuses to land through a person's folder link under a landed folder, and leaves the link and its folder as they were"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/nest_link_way_$1-checkout"
  retired_checkout "$co" "nest_link_way_$1"
  mkdir -p "$co/hooks/sub"
  printf '#!/bin/sh\necho nested\n' > "$co/hooks/sub/nested_hook.sh"
  mkdir -p "$cfg/hooks" "$h/elsewhere"
  printf 'a person wrote this\n' > "$h/elsewhere/manual.sh"
  ln -s "$h/elsewhere" "$cfg/hooks/sub"

  out=$(retired_run "$co" "$h" "$cfg" "$1"); rc=$?
  if ! printf '%s\n' "$out" | grep -q "hooks/sub: $NEST_REFUSED"; then
    bad "$name" "the refusal line for hooks/sub did not print (rc=$rc): $out"
  elif [ ! -L "$cfg/hooks/sub" ] || [ "$(readlink "$cfg/hooks/sub")" != "$h/elsewhere" ]; then
    bad "$name" "the person's link at hooks/sub was removed or re-pointed"
  elif [ -e "$h/elsewhere/nested_hook.sh" ] || [ -L "$h/elsewhere/nested_hook.sh" ]; then
    bad "$name" "a file of main's landed in the folder the person's link points at"
  elif [ "$(cat "$h/elsewhere/manual.sh")" != "a person wrote this" ]; then
    bad "$name" "the person's file in the folder the link points at was changed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}
nest_link_way_local() { nest_link_way local; }
nest_link_way_cloud() { nest_link_way cloud; }

# A person's folder link sits two levels under the landed folder, at hooks/sub/mine, and main ships hooks/sub/mine/nested.sh.
# The walk up the path must stop at that link, not only at the first folder under hooks/.
nest_link_deep() {
  name="nest_link_deep_$1: a $1 install refuses to land through a person's link at a nested folder, and writes nothing into the folder it points at"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/nest_link_deep_$1-checkout"
  retired_checkout "$co" "nest_link_deep_$1"
  mkdir -p "$co/hooks/sub/mine"
  printf '#!/bin/sh\necho deep\n' > "$co/hooks/sub/mine/nested.sh"
  mkdir -p "$cfg/hooks/sub" "$h/elsewhere"
  printf 'a person wrote this\n' > "$h/elsewhere/manual.sh"
  ln -s "$h/elsewhere" "$cfg/hooks/sub/mine"

  out=$(retired_run "$co" "$h" "$cfg" "$1"); rc=$?
  if ! printf '%s\n' "$out" | grep -q "hooks/sub/mine: $NEST_REFUSED"; then
    bad "$name" "the refusal line for hooks/sub/mine did not print (rc=$rc): $out"
  elif [ ! -L "$cfg/hooks/sub/mine" ] || [ "$(readlink "$cfg/hooks/sub/mine")" != "$h/elsewhere" ]; then
    bad "$name" "the person's link at hooks/sub/mine was removed or re-pointed"
  elif [ -e "$h/elsewhere/nested.sh" ] || [ -L "$h/elsewhere/nested.sh" ]; then
    bad "$name" "a file of main's landed in the folder the person's link at hooks/sub/mine points at"
  elif [ "$(cat "$h/elsewhere/manual.sh")" != "a person wrote this" ]; then
    bad "$name" "the person's file in the folder the link points at was changed"
  else
    ok "$name"
  fi
  rm -rf "$h"
}
nest_link_deep_local() { nest_link_deep local; }
nest_link_deep_cloud() { nest_link_deep cloud; }

# main turns hooks/sub from a file into a folder. The first install landed hooks/sub as a link the installer made, and the
# manifest records that link as its own. The next install takes that link out (nest_open accepts a link the manifest
# records) and lands hooks/sub/nested_hook.sh in a real folder. The refusal of a link the manifest does not record is in
# nest_link_way_local.
nest_own_link_local() {
  name="nest_own_link_local: a local install takes out its own recorded link where main turned a file into a folder, and lands the file in that folder"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/nest_own_link_local-checkout"
  retired_checkout "$co" nest_own_link_local
  printf '#!/bin/sh\necho was a file\n' > "$co/hooks/sub"
  retired_commit "$co" "hooks/sub is a file"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  if [ $rc1 -ne 0 ] || [ ! -L "$cfg/hooks/sub" ]; then
    bad "$name" "run 1 did not land hooks/sub as a link (rc=$rc1): $out1"
  else
    rm -f "$co/hooks/sub"; mkdir -p "$co/hooks/sub"
    printf '#!/bin/sh\necho nested\n' > "$co/hooks/sub/nested_hook.sh"
    retired_commit "$co" "hooks/sub is a folder"
    out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?
    content=$(cat "$cfg/hooks/sub/nested_hook.sh" 2>/dev/null)
    if [ $rc2 -ne 0 ]; then
      bad "$name" "install.sh exited $rc2 on run 2: $out2"
    elif printf '%s\n' "$out2" | grep -q "$NEST_REFUSED"; then
      bad "$name" "run 2 refused the landing at the installer's own link: $out2"
    elif [ -L "$cfg/hooks/sub" ] || [ ! -d "$cfg/hooks/sub" ]; then
      bad "$name" "hooks/sub is still a link, or is not a folder, after run 2"
    elif [ "$content" != "$(printf '#!/bin/sh\necho nested')" ]; then
      bad "$name" "hooks/sub/nested_hook.sh did not land in the folder, found [$content]"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h"
}

# ---- stalelock1: a lock older than ten minutes is broken by mv, and the run takes it under its own id ----------
# lockrm1 and installlog2 refuse the break, and locktrap1 has a second run take the lock. This case has no shim on PATH,
# so the break succeeds. The lock is sampled while the run is alive: it must hold the run's id (the id the install log's
# start line names) at some sample, then be gone at exit, with no .stale file left.
stalelock1() {
  name="stalelock1: a lock older than 10 minutes is broken and the run takes it: exit 0, the lock holds the run's id while it runs, no .stale file is left, the lock is gone at exit"
  h=$(new_home); cfg="$h/.claude-cfg"; clone="$work/stalelock1-clone"
  make_guard_clone "$clone" one
  mkdir -p "$cfg"; lock="$cfg/.claude-settings-install.lock"; log="$cfg/claude-settings-install.log"
  samples="$work/stalelock1-samples"; run_out="$work/stalelock1-run"
  printf '19990101000000777\n' > "$lock"; touch -t 202001010000 "$lock"
  if [ -z "$(find "$lock" -mmin +10 2>/dev/null)" ]; then bad "$name" "precondition: the lock is not older than 10 minutes, so the run breaks nothing"; rm -rf "$h"; return; fi
  : > "$samples"
  ( cd "$clone" && exec env HOME="$h" CLAUDE_CONFIG_DIR="$cfg" CLAUDE_SETTINGS_LOCK_TOKEN= CLAUDE_SETTINGS_LOCK_WAIT=1 \
      CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" $TMO bash ./install.sh --cloud ) > "$run_out" 2>&1 &
  pid=$!
  # Samples the lock while the run is alive, one line per change, bounded at 200 s (the run's own cap is 150 s).
  n=0; last=""
  while kill -0 "$pid" 2>/dev/null && [ "$n" -lt 4000 ]; do
    n=$((n + 1))
    if IFS= read -r held < "$lock" 2>/dev/null && [ "$held" != "$last" ]; then
      printf '%s\n' "$held" >> "$samples"; last=$held
    fi
    sleep 0.05
  done
  ended=yes
  if kill -0 "$pid" 2>/dev/null; then ended=no; kill "$pid" 2>/dev/null; fi
  wait "$pid" 2>/dev/null; rc=$?
  run_id=$(sed -n 's/.*install\.sh: start id=\([^ ]*\).*/\1/p' "$log" 2>/dev/null | head -n 1)
  stale=$(find "$cfg" -name '*.stale.*' 2>/dev/null)

  if [ "$ended" = no ]; then bad "$name" "the install was still running at the sampling cap and was killed: $(tail -n 3 "$run_out")"
  elif [ "$rc" -ne 0 ]; then bad "$name" "install exit $rc, want 0: $(tail -n 3 "$run_out")"
  elif [ -z "$run_id" ]; then bad "$name" "no start line names the run's id, so the case proves nothing: $(cat "$log" 2>/dev/null)"
  elif ! grep -qx "$run_id" "$samples"; then bad "$name" "the lock never held the run's id [$run_id] while the run was alive; samples: $(paste -sd' ' "$samples")"
  elif [ -n "$stale" ]; then bad "$name" "a .stale file is left behind: $stale"
  elif [ -e "$lock" ]; then bad "$name" "the lock is still there after the run: $(cat "$lock")"
  else ok "$name"
  fi
  rm -rf "$h"
}

# ---- putfile_nogap1: a refresh keeps every landed hook name present through a stall, and renames none over its old file ----
# Decision install-hooks-whole: a refresh links each landed name through .cs-current and never writes a link for a name
# that already has one, so the only rename over a live name is the switch of .cs-current. Install 2 is stalled while it
# stages (the shim's seam, swap1sh). A landed hook name must exist through the stall, and install 2 must not rename a
# file over any name under hooks/. The mv shim logs "premv <dest>" for every rename over a live name, and the old
# per-file layout logged one per hook.
putfile_nogap1() {
  name="putfile_nogap1: a refresh keeps every landed hook name present through a stall, and renames no hook over its old file: the switch of .cs-current is the one rename"
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/putfile_nogap1-bin"
  make_swap_bin "$swap_bin"
  one="$work/putfile_nogap1-one"; two="$work/putfile_nogap1-two"
  make_guard_clone "$one" one
  make_guard_clone "$two" two
  printf '# plain hook one\n' > "$one/hooks/notify.sh"
  printf '# plain hook two, longer\n' > "$two/hooks/notify.sh"
  ev1="$work/putfile_nogap1-ev1"; ev2="$work/putfile_nogap1-ev2"; : > "$ev1"; : > "$ev2"
  run_cloud "$one" "$cfg" "$ev1" > "$work/putfile_nogap1-run1" 2>&1; rc1=$?
  # A landed hook name is a file directly in hooks/. A subfolder is not a name, so it is left out of the names every check reads.
  all_names=$(ls "$two/hooks"); names=""
  for f in $all_names; do [ -f "$two/hooks/$f" ] && names="$names $f"; done
  missing1=""; for f in $names; do [ -e "$cfg/hooks/$f" ] || missing1="$missing1 $f"; done
  run_cloud "$two" "$cfg" "$ev2" 4 > "$work/putfile_nogap1-run2" 2>&1 &
  p2=$!
  # Bounded poll until install 2 is stalled, then read every landed name while it is held there.
  n=0
  while ! grep -q '^paused' "$ev2" 2>/dev/null && kill -0 "$p2" 2>/dev/null && [ "$n" -lt 3000 ]; do
    n=$((n + 1))
    sleep 0.05
  done
  missing2=""; for f in $names; do [ -e "$cfg/hooks/$f" ] || missing2="$missing2 $f"; done
  wait "$p2"; rc2=$?
  over=$(awk -v p="$cfg/hooks/" '$1 == "premv" && index($2, p) == 1 { print $2 }' "$ev2" | sed "s|^$cfg/hooks/||" | tr '\n' ' ')
  switches=$(awk -v d="$cfg/.cs-current" '$1 == "premv" && $2 == d && $3 == "present"' "$ev2" | wc -l | tr -d ' ')
  left=$(find "$cfg" -name '*.cs-new' | head -n 1)
  new_notify=$(cat "$cfg/hooks/notify.sh" 2>/dev/null)

  if [ "$rc1" -ne 0 ] || [ -n "$missing1" ] || [ -z "$names" ]; then
    bad "$name" "setup: install 1 exit $rc1, not landed:$missing1"
  elif [ "$(grep -c '^paused' "$ev2")" -lt 1 ]; then bad "$name" "precondition: the stall never fired, so the case proves nothing"
  elif [ "$rc2" -ne 0 ]; then bad "$name" "install 2 exit $rc2: $(tail -n 3 "$work/putfile_nogap1-run2")"
  elif [ -n "$missing2" ]; then bad "$name" "landed hook name(s) missing while install 2 was stalled:$missing2"
  elif [ -n "$over" ]; then bad "$name" "install 2 renamed over live hook file(s), one rename per file: $over"
  elif [ "$switches" != 1 ]; then bad "$name" "install 2 renamed over .cs-current $switches time(s) while it was present, want the one switch"
  elif [ -n "$left" ]; then bad "$name" "a temp file is left behind: $left"
  elif [ "$new_notify" != "# plain hook two, longer" ]; then bad "$name" "install 2 did not land the new notify.sh, found [$new_notify]"
  else ok "$name"
  fi
  rm -rf "$h"
}

# ---- putfile_prose1: only the exact placeholder line is stamped; a prose comment is copied unchanged ----
# A comment that starts INSTALL_ID = " but says something else is not the placeholder. put_file must leave
# it as it is, so each landed copy is the source, and still parses as Python. The exact line
# # INSTALL_ID = "uninstalled" is stamped with a real id. A guard file lands twice: in guard.d/<id>/ and flat.
putfile_prose1() {
  name="putfile_prose1: a copy-mode install stamps only the exact INSTALL_ID placeholder line and copies a prose comment unchanged"
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/putfile_prose1-bin"
  clone="$work/putfile_prose1-clone"
  make_guard_clone "$clone" one
  printf '%s\nX = 1\n' '# INSTALL_ID = "<id>", and the cases put that line at the top of every copy, as an install does.' > "$clone/hooks/guard_prose.py"
  printf '# INSTALL_ID = "uninstalled"\nY = 2\n' > "$clone/hooks/guard_stamp.py"
  ev="$work/putfile_prose1-ev"; : > "$ev"
  run_cloud "$clone" "$cfg" "$ev" > "$work/putfile_prose1-run" 2>&1; rc=$?
  why=""
  for p in "$cfg/hooks/guard_prose.py" "$cfg"/hooks/guard.d/*/guard_prose.py; do
    cmp -s "$clone/hooks/guard_prose.py" "$p" 2>/dev/null || why="$why prose comment changed or missing in $p;"
    python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' "$p" 2>/dev/null || why="$why $p does not parse as Python;"
  done
  for p in "$cfg/hooks/guard_stamp.py" "$cfg"/hooks/guard.d/*/guard_stamp.py; do
    grep -q '^INSTALL_ID = "[^"][^"]*"' "$p" 2>/dev/null && ! grep -q uninstalled "$p" || why="$why placeholder not stamped in $p;"
    python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' "$p" 2>/dev/null || why="$why $p does not parse as Python;"
  done

  if [ "$rc" -ne 0 ]; then bad "$name" "install exit $rc: $(tail -n 3 "$work/putfile_prose1-run")"
  elif [ -n "$why" ]; then bad "$name" "$why"
  else ok "$name"
  fi
  rm -rf "$h"
}

# ---- installlog1: one install writes a start line and an end line that name the same id and pid ----
# A reader pairs the end line to its start line by the id and the pid. An end line with another id
# leaves the run looking unfinished and the id looking like a second run.
installlog1() {
  name="installlog1: one install writes one start line and one end line with the same id and pid, and the end line says exit=0"
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/installlog1-bin"
  clone="$work/installlog1-clone"
  make_guard_clone "$clone" one
  ev="$work/installlog1-ev"; : > "$ev"
  run_cloud "$clone" "$cfg" "$ev" > "$work/installlog1-run" 2>&1; rc=$?
  log="$cfg/claude-settings-install.log"
  lines=$(wc -l < "$log" 2>/dev/null | tr -d ' ')
  s=$(sed -n 's/^[^ ]* install\.sh: start id=\([0-9][0-9]*\) pid=\([0-9][0-9]*\)$/\1 \2/p' "$log" 2>/dev/null)
  e=$(sed -n 's/^[^ ]* install\.sh: end exit=0 id=\([0-9][0-9]*\) pid=\([0-9][0-9]*\)$/\1 \2/p' "$log" 2>/dev/null)

  if [ "$rc" -ne 0 ]; then bad "$name" "install exit $rc: $(tail -n 3 "$work/installlog1-run")"
  elif [ "$lines" != 2 ]; then bad "$name" "the log holds [$lines] lines, want 2: $(cat "$log" 2>/dev/null)"
  elif [ -z "$s" ]; then bad "$name" "no start line with a numeric id and pid: $(cat "$log")"
  elif [ -z "$e" ]; then bad "$name" "no end line with exit=0 and a numeric id and pid: $(cat "$log")"
  elif [ "$s" != "$e" ]; then bad "$name" "start names [$s], end names [$e] (id pid)"
  else ok "$name"
  fi
  rm -rf "$h"
}

# Install-log stamps carry the zone offset, so a reader in another zone sees the true time. stamp_problems
# LOG PREFIX OFFSET prints one line per problem: each line of LOG that names PREFIX (e.g. "install.sh:") must
# start with YYYY-MM-DDTHH:MM:SS, a sign, HH:MM and a space, and its offset must be OFFSET. No output means it
# holds. merge/test_install_from_main.sh has the same step: each suite keeps its own copy, since they share no helper file.
STAMP_RE='^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9][+-][0-9][0-9]:[0-9][0-9] '
stamp_problems() {
  lines=$(grep -F "$2" "$1" 2>/dev/null)
  [ -n "$lines" ] || { echo "no line of the install log names $2"; return; }
  n=$(printf '%s\n' "$lines" | grep -v -E "$STAMP_RE" | grep -c .)
  [ "$n" -eq 0 ] || echo "$n line(s) name $2 without an ISO 8601 stamp and offset, first: $(printf '%s\n' "$lines" | grep -v -E "$STAMP_RE" | head -n 1)"
  n=$(printf '%s\n' "$lines" | cut -c20-25 | grep -v -x -F -e "$3" | grep -c .)
  [ "$n" -eq 0 ] || echo "$n line(s) name $2 with an offset other than $3"
}

# ---- logoffset1: under TZ=America/Chicago every install.sh log line carries the zone offset ----
# The offset is the one that zone has now: date +%z under the same TZ, with a colon added, never a fixed value.
# The container runs UTC, where the offset is +00:00, so the precondition refuses that: a run that ignored TZ
# fails here. The landed lines come from the mv shim (SWAP_INSTALL_LOG), so the fixture's own stamp is checked too.
logoffset1() {
  name="logoffset1: under TZ=America/Chicago every install.sh log line starts with ISO 8601 time and the zone offset"
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/logoffset1-bin"
  clone="$work/logoffset1-clone"
  make_guard_clone "$clone" one
  make_swap_bin "$swap_bin"
  ev="$work/logoffset1-ev"; : > "$ev"
  log="$cfg/claude-settings-install.log"
  want=$(TZ=America/Chicago date +%z | sed 's/\(..\)$/:\1/')
  ( cd "$clone" && env TZ=America/Chicago HOME="$h" CLAUDE_CONFIG_DIR="$cfg" SWAP_EVENTS="$ev" SWAP_INSTALL_LOG="$log" \
      PATH="$swap_bin:$PATH" $TMO bash ./install.sh --cloud ) > "$work/logoffset1-run" 2>&1; rc=$?

  if [ -z "$want" ] || [ "$want" = "+00:00" ]; then
    bad "$name" "TZ=America/Chicago gave the offset [$want]; the check would prove nothing"
  elif [ "$rc" -ne 0 ]; then bad "$name" "install exit $rc: $(tail -n 3 "$work/logoffset1-run")"
  else
    why=$(stamp_problems "$log" 'install.sh:' "$want")
    if [ -z "$why" ]; then ok "$name"; else bad "$name" "$why"; fi
  fi
  rm -rf "$h"
}

# ---- pinlive cases: <clone>-live is the one linked worktree allowed, and only at local main ----
# Decision merge-reinstalls-from-main: the path <clone>-live is not enough. A linked
# worktree at that path is allowed only when it is detached at the clone's local main commit.
# pinlive1: a -live worktree on a lane branch is refused. pinlive2: a -live worktree detached at a
# commit that is not main is refused. pinned_wt1 keeps the other side: detached at main passes.

# pinlive_check NAME RC OUT CFG HOME PTR SNAP: a refusal exits non-zero, leaves the pointer and the config dir listing
# unchanged apart from the install log, and writes nothing into the fake HOME. The install log holds exactly one line,
# and that line names the pin (decision install-hooks-whole: a refusal is logged). SNAP is the listing without the log.
pinlive_check() {
  why=""
  [ "$2" -ne 0 ] || why="$why exit 0, want non-zero;"
  [ "$(cat "$4/CLAUDE.md" 2>/dev/null)" = "$6" ] || why="$why pointer changed to [$(cat "$4/CLAUDE.md" 2>/dev/null)];"
  [ "$(find "$4" ! -name claude-settings-install.log | sort)" = "$7" ] || why="$why config dir changed;"
  [ -z "$(home_entries "$5")" ] || why="$why fake HOME was written;"
  pl_lines=$(wc -l < "$4/claude-settings-install.log" 2>/dev/null | tr -d ' ')
  [ "$pl_lines" = 1 ] || why="$why install log holds [${pl_lines:-no file}] lines, want one;"
  grep -q 'not detached' "$4/claude-settings-install.log" 2>/dev/null || why="$why no install-log line names the pin;"
  if [ -z "$why" ]; then ok "$1"; else bad "$1" "$why output: $3"; fi
}

pinlive1() {
  name="pinlive1: install.sh run from <clone>-live on a lane branch is refused and writes nothing but one install-log line naming the pin"
  co="$work/pinlive1-main"; pin="$work/pinlive1-main-live"; cfg="$work/pinlive1-cfg"
  h=$(new_home)
  make_checkout "$co" "# pinlive1 main"
  force_main_branch "$co"
  git -C "$co" worktree add -q -b lane "$pin" >/dev/null 2>&1 \
    || { bad "$name" "fixture: git worktree add failed"; rm -rf "$h"; return; }
  if [ "$(git -C "$pin" symbolic-ref -q --short HEAD)" != lane ]; then
    bad "$name" "fixture: the pinned path is not on branch lane"; rm -rf "$h"; return
  fi
  cp "$INSTALL_SH" "$pin/install.sh"
  for sub in $(landed_dirs); do mkdir -p "$pin/$sub"; done
  seed_pointer "$cfg" "$co"
  ptr=$(cat "$cfg/CLAUDE.md"); snap=$(find "$cfg" ! -name claude-settings-install.log | sort)
  out=$(cd "$pin" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  pinlive_check "$name" "$rc" "$out" "$cfg" "$h" "$ptr" "$snap"
  rm -rf "$h"
}

pinlive2() {
  name="pinlive2: install.sh run from <clone>-live detached at a commit that is not main is refused and writes nothing but one install-log line naming the pin"
  co="$work/pinlive2-main"; pin="$work/pinlive2-main-live"; cfg="$work/pinlive2-cfg"
  h=$(new_home)
  make_checkout "$co" "# pinlive2 main"
  force_main_branch "$co"
  git -C "$co" worktree add -q --detach "$pin" >/dev/null 2>&1 \
    || { bad "$name" "fixture: git worktree add failed"; rm -rf "$h"; return; }
  # The pin stays at the old main; main then moves on, as it does between a merge and the move.
  printf '# pinlive2 second\n' >> "$co/CLAUDE.md"
  if ! git -C "$co" commit -q -am second; then
    bad "$name" "fixture: commit on main failed"; rm -rf "$h"; return
  fi
  if [ "$(git -C "$pin" rev-parse HEAD)" = "$(git -C "$co" rev-parse refs/heads/main)" ]; then
    bad "$name" "fixture: the pinned checkout did not stay behind main"; rm -rf "$h"; return
  fi
  cp "$INSTALL_SH" "$pin/install.sh"
  for sub in $(landed_dirs); do mkdir -p "$pin/$sub"; done
  seed_pointer "$cfg" "$co"
  ptr=$(cat "$cfg/CLAUDE.md"); snap=$(find "$cfg" ! -name claude-settings-install.log | sort)
  out=$(cd "$pin" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  pinlive_check "$name" "$rc" "$out" "$cfg" "$h" "$ptr" "$snap"
  rm -rf "$h"
}

# ---- pinmove cases: a cloud install whose pointer names the live pin takes the clone as its source ----
# Decision merge-reinstalls-from-main, ruling 1: no work runs in the pin. The pin is <clone>-live-<12 hex>, a
# locked worktree detached at main, and <clone>-live is an absolute link to it (merge/install_from_main.sh).
# install.sh's candidate loop takes the pointer dir first, so a pointer at either form makes the pin the source.
# The cloud own-checkout block never moves that pin, and the pointer is never written to it.
# Each case points the pointer at one form (pin, link or the clone). pinmove1, pinmove2 and pinmove5 assert the candidate
# pick, the clone. pinmove4 and pinmove5 assert what the install writes: the pointer is the clone or the mirror, never the
# pin or its link, and the pin keeps its HEAD. The final source may be the clone or a mirror of main: a clone on a branch
# takes the mirror.

# live_pin_fixture TAG: pin_fixture's clone and bare origin, with origin/main 2 commits past the clone's main.
# Its pin at main is renamed to <clone>-live-<12 hex>, locked, and <clone>-live is made a link to it. The clone's
# origin is the GitHub URL, which the case's HOME redirects to the bare repo (write_redirect). checkout_at then
# accepts the clone, and the cloud fetch stays local. Sets lp_co, lp_bare, lp_pin, lp_link and lp_msg (the reason
# it failed, when it returns 1).
live_pin_fixture() {
  lp_msg=""
  if ! pin_fixture "$1" 2 main worktree "${2:-}"; then lp_msg="$pf_msg"; return 1; fi
  lp_co="$pf_co"; lp_bare="$pf_bare"; lp_link="$pf_co-live"
  lp_pin="$lp_co-live-$(git -C "$pf_pin" rev-parse --short=12 HEAD 2>/dev/null)"
  git -C "$lp_co" worktree move "$pf_pin" "$lp_pin" >/dev/null 2>&1 \
    || { lp_msg="cannot rename the pin to $lp_pin"; return 1; }
  git -C "$lp_co" worktree lock --reason "claude-settings live pin" "$lp_pin" >/dev/null 2>&1 \
    || { lp_msg="cannot lock the pin"; return 1; }
  ln -s "$lp_pin" "$lp_link" && [ -L "$lp_link" ] || { lp_msg="cannot make the link"; return 1; }
  git -C "$lp_co" remote set-url origin https://github.com/swlshiv/claude-settings.git \
    || { lp_msg="cannot set origin to the GitHub URL"; return 1; }
  lp_head=$(git -C "$lp_pin" rev-parse HEAD 2>/dev/null)
  lp_main=$(git -C "$lp_co" rev-parse --verify -q refs/heads/main 2>/dev/null)
  lp_origin=$(git -C "$lp_bare" rev-parse --verify -q refs/heads/main 2>/dev/null)
  if [ "$lp_head" != "$lp_main" ]; then lp_msg="the pin is not at the clone's main"; return 1; fi
  if [ "$lp_head" = "$lp_origin" ] || ! git -C "$lp_bare" merge-base --is-ancestor "$lp_head" "$lp_origin"; then
    lp_msg="origin/main does not hold the pin's commit as an ancestor, so the move cannot happen"; return 1
  fi
  if [ -n "$(git -C "$lp_pin" status --porcelain 2>/dev/null)" ]; then lp_msg="the pin has changes"; return 1; fi
  if git -C "$lp_pin" symbolic-ref -q HEAD >/dev/null 2>&1; then lp_msg="the pin is on a branch"; return 1; fi
  return 0
}

# pinmove_run TAG WHERE: one cloud install, piped as the setup script runs it, from a folder that is no checkout,
# with the pointer at WHERE: pin, link or clone. Builds live_pin_fixture TAG first. Sets pm_co, pm_pin, pm_out,
# pm_rc, pm_ptr (the pointer target after the run), and pm_head_before and pm_head_after (the pin's HEAD around the
# run). Returns 1 with pm_msg when the fixture failed.
pinmove_run() {
  pm_msg=""
  if ! live_pin_fixture "$1"; then pm_msg="$lp_msg"; return 1; fi
  pm_co="$lp_co"; pm_pin="$lp_pin"
  case "$2" in
    pin) pm_target="$lp_pin" ;;
    link) pm_target="$lp_link" ;;
    clone) pm_target="$lp_co" ;;
  esac
  pm_head_before=$(git -C "$pm_pin" rev-parse HEAD 2>/dev/null)
  h=$(new_home); write_redirect "$h" "$lp_bare"
  cfg="$work/$1-cfg"; seed_pointer "$cfg" "$pm_target"
  elsewhere="$work/$1-elsewhere"; mkdir -p "$elsewhere"
  stub_bin="$work/$1-bin"; make_curl_stub "$stub_bin"
  pm_out=$(cd "$elsewhere" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$elsewhere" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  pm_rc=$?
  pm_head_after=$(git -C "$pm_pin" rev-parse HEAD 2>/dev/null)
  pm_ptr=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$cfg/CLAUDE.md" 2>/dev/null | head -n1)
  pm_home="$h"; pm_cfg="$cfg"
  rm -rf "$h"
  return 0
}

# pinmove_source OUT: the path the "found existing checkout" line of OUT names as the source, or nothing.
pinmove_source() {
  printf '%s\n' "$1" | sed -n 's|^.*found existing checkout of [^ ]* at \(.*\); using it as source$|\1|p' | head -n1
}

# pinmove1, pinmove2: the pointer at the pin, then at the link. The log must name the clone as the source.
pinmove1() {
  name="pinmove1: pointer at the live pin <clone>-live-<12 hex>: the log names the clone as the source"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  if ! pinmove_run pinmove1 pin; then bad "$name" "fixture: $pm_msg"; return; fi
  src=$(pinmove_source "$pm_out")
  if [ "$pm_rc" -ne 0 ]; then bad "$name" "install.sh exited $pm_rc: $pm_out"
  elif [ -z "$src" ]; then bad "$name" "no found-checkout line: $pm_out"
  elif [ "$(normalize_path "$src")" != "$(normalize_path "$pm_co")" ]; then
    bad "$name" "log names [$src] as the source, want the clone [$pm_co]"
  else ok "$name"; fi
}

pinmove2() {
  name="pinmove2: pointer at the link <clone>-live: the log names the clone as the source"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  if ! pinmove_run pinmove2 link; then bad "$name" "fixture: $pm_msg"; return; fi
  src=$(pinmove_source "$pm_out")
  if [ "$pm_rc" -ne 0 ]; then bad "$name" "install.sh exited $pm_rc: $pm_out"
  elif [ -z "$src" ]; then bad "$name" "no found-checkout line: $pm_out"
  elif [ "$(normalize_path "$src")" != "$(normalize_path "$pm_co")" ]; then
    bad "$name" "log names [$src] as the source, want the clone [$pm_co]"
  else ok "$name"; fi
}

# pinmove3: the pin is not moved, by either pointer form. A run that moves it leaves HEAD at origin/main.
pinmove3() {
  name="pinmove3: pointer at the live pin or its link: the pin keeps its HEAD and its place"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  for form in pin link; do
    if ! pinmove_run "pinmove3-$form" "$form"; then bad "$name" "fixture ($form): $pm_msg"; return; fi
    if [ "$pm_rc" -ne 0 ]; then bad "$name" "install.sh exited $pm_rc ($form): $pm_out"; return; fi
    if [ ! -d "$pm_pin" ]; then bad "$name" "the pin is gone after a $form run"; return; fi
    if [ "$pm_head_after" != "$pm_head_before" ]; then
      bad "$name" "a $form run moved the pin from $pm_head_before to $pm_head_after"; return
    fi
  done
  ok "$name"
}

# pointer_names_pin PTR: true when PTR names the live pin of the last pinmove_run or its link, literally, or by a path
# that resolves to the pin. A "~/" pointer names neither: its HOME is not under the pin.
pointer_names_pin() {
  pnp_n=$(normalize_path "$1")
  pnp_r=$(realpwd "$1" 2>/dev/null)
  if [ "$pnp_n" = "$(normalize_path "$pm_pin")" ] || [ "$pnp_n" = "$(normalize_path "$lp_link")" ]; then return 0; fi
  if [ -n "$pnp_r" ] && [ "$pnp_r" = "$(realpwd "$pm_pin")" ]; then return 0; fi
  return 1
}

# pointer_is_source CFG HOME CLONE: true when the pointer in CFG names exactly the clone CLONE, or exactly the mirror of main
# at HOME/claude-settings-main. installed_src expands a "~/" pointer. The check compares text, never realpath, because
# pinmove_run has removed HOME by the time it runs. It is a separate predicate on purpose: pointer_names_pin is a negative
# test (true when the pointer names the pin), and a positive arm inside it would invert every use of it.
pointer_is_source() {
  pis_p=$(normalize_path "$(installed_src "$1" "$2")")
  [ -n "$pis_p" ] || return 1
  [ "$pis_p" = "$(normalize_path "$3")" ] || [ "$pis_p" = "$(normalize_path "$2/claude-settings-main")" ]
}

# pinmove4: for either pointer form, the pointer install.sh writes never names the live pin or its link, and the pin keeps
# its HEAD. The pointer may name the clone or a mirror of main, so the case does not fix which source is picked; it does
# fix that the pointer is one of those two.
pinmove4() {
  name="pinmove4: pointer at the live pin or its link: the written pointer names neither the pin nor its link, is the clone or the mirror, and the pin keeps its HEAD"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  for form in pin link; do
    if ! pinmove_run "pinmove4-$form" "$form"; then bad "$name" "fixture ($form): $pm_msg"; return; fi
    if [ "$pm_rc" -ne 0 ]; then bad "$name" "install.sh exited $pm_rc ($form): $pm_out"; return; fi
    if pointer_names_pin "$pm_ptr"; then bad "$name" "a $form run wrote the pointer [$pm_ptr], which names the live pin"; return; fi
    if ! pointer_is_source "$pm_cfg" "$pm_home" "$pm_co"; then
      bad "$name" "a $form run wrote the pointer [$pm_ptr], neither the clone [$pm_co] nor [$pm_home/claude-settings-main]"; return
    fi
    if [ "$pm_head_after" != "$pm_head_before" ]; then
      bad "$name" "a $form run moved the pin from $pm_head_before to $pm_head_after"; return
    fi
  done
  ok "$name"
}

# pinmove5: the pointer at the clone itself. The candidate pick is still the clone. The written pointer never names the
# live pin or its link, and the pin keeps its HEAD. The clone is on a branch here, so the source may be a mirror of main.
pinmove5() {
  name="pinmove5: pointer at the clone itself: the log names the clone, the written pointer is the clone or the mirror and names neither the pin nor its link"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  if ! pinmove_run pinmove5 clone; then bad "$name" "fixture: $pm_msg"; return; fi
  src=$(pinmove_source "$pm_out")
  if [ "$pm_rc" -ne 0 ]; then bad "$name" "install.sh exited $pm_rc: $pm_out"
  elif [ "$(normalize_path "$src")" != "$(normalize_path "$pm_co")" ]; then
    bad "$name" "log names [$src] as the source, want the clone [$pm_co]"
  elif pointer_names_pin "$pm_ptr"; then bad "$name" "pointer [$pm_ptr] names the live pin"
  elif ! pointer_is_source "$pm_cfg" "$pm_home" "$pm_co"; then
    bad "$name" "pointer [$pm_ptr] is neither the clone [$pm_co] nor [$pm_home/claude-settings-main]"
  elif [ "$pm_head_after" != "$pm_head_before" ]; then
    bad "$name" "the run moved the pin from $pm_head_before to $pm_head_after"
  else ok "$name"; fi
}

# ---- mergepin cases: a cloud merge run from the clone moves the live pin only to main, after main is origin's ----------
# Decision merge-reinstalls-from-main, ruling 4: only merge/install_from_main.sh moves the pin. That run takes
# the install lock and runs install.sh from the pin. In a cloud run install.sh takes the pin as its source (its
# SCRIPT_DIR branch), so its cloud blocks see the pin, and they must leave it where it is. The one move is the
# rename in merge/install_from_main.sh. That runs after local main fast-forwards to origin's main, and not at all
# when local main holds a commit origin lacks.
# Each case runs the clone's own merge/install_from_main.sh from the clone, as the coordinator's merge does.

s12() { printf '%.12s' "$1"; }

# merge_run TAG SETUP: one cloud run of the clone's merge/install_from_main.sh, from live_pin_fixture TAG built
# with its install files tracked. SETUP is plain; mirror (the clone carries claude-settings.cloudMirror, as a
# clone install.sh made does); or local (main gets one commit that origin/main lacks). Sets mr_co, mr_pin, mr_link,
# mr_origin, mr_want (the clone's local main after SETUP, before the run), mr_head_before and mr_path_before (the
# pin's HEAD and the link's resolved path before the run), mr_out (stdout and stderr together), mr_rc, mr_head_after
# (the pin's HEAD after) and mr_path_after (the link's resolved path after). Returns 1 with mr_msg when the fixture
# or SETUP failed.
merge_run() {
  mr_msg=""; mr_extra_bin=""; mr_remote=true
  if ! live_pin_fixture "$1" install; then mr_msg="$lp_msg"; return 1; fi
  mr_co="$lp_co"; mr_link="$lp_link"; mr_origin="$lp_origin"
  case "$2" in
    plain) ;;
    mirror) git -C "$mr_co" config claude-settings.cloudMirror true || { mr_msg="cannot set the cloudMirror marker"; return 1; } ;;
    local) git -C "$mr_co" commit -q --allow-empty -m "local main commit" || { mr_msg="cannot commit to the clone's main"; return 1; } ;;
    lane)
      # A lane branch whose hook differs from main, and one uncommitted edit. Neither may reach the install.
      git -C "$mr_co" switch -c lane >/dev/null 2>&1 \
        && printf 'lane hook\n' > "$mr_co/hooks/probe_hook.sh" \
        && git -C "$mr_co" commit -q -am "lane edit" \
        && printf 'uncommitted edit\n' >> "$mr_co/CLAUDE.md" \
        || { mr_msg="cannot set up the lane checkout"; return 1; }
      mr_lane_head=$(git -C "$mr_co" rev-parse HEAD 2>/dev/null)
      mr_lane_status=$(git -C "$mr_co" status --porcelain 2>/dev/null)
      ;;
    race)
      # origin's stable at the pin's commit (the clone's main), so the helper pins that commit. c2 is a commit on top
      # of it; the git shim below moves the clone's origin/stable to c2 at the install's first git call under the lock
      # token, which is after the helper's pin move (mergepin6).
      mr_race_c0=$(git -C "$mr_co" rev-parse --verify -q refs/heads/main)
      git -C "$lp_bare" update-ref refs/heads/stable "$mr_race_c0" \
        && mr_race_c2=$(git -C "$mr_co" commit-tree "$mr_race_c0^{tree}" -p "$mr_race_c0" -m "origin's stable moves") \
        && [ -n "$mr_race_c2" ] \
        || { mr_msg="cannot set up origin's stable"; return 1; }
      mr_race_real_git=$(command -v git)
      mr_race_bin="$work/$1-racebin"; mr_race_flag="$work/$1-race-moved"
      mkdir -p "$mr_race_bin"
      cat > "$mr_race_bin/git" <<EOF
#!/bin/sh
if [ -n "\${CLAUDE_SETTINGS_LOCK_TOKEN:-}" ] && [ ! -e "$mr_race_flag" ]; then
  : > "$mr_race_flag"
  "$mr_race_real_git" -C "$mr_co" update-ref refs/remotes/origin/stable "$mr_race_c2"
fi
exec "$mr_race_real_git" "\$@"
EOF
      chmod +x "$mr_race_bin/git"
      mr_extra_bin="$mr_race_bin"
      # A local install: install.sh takes the pin as its source only when it is not cloud or the clone is outside a temp
      # folder, and a cloud run under the temp root (this fixture) takes no pin, so the pin check the race needs never runs.
      mr_remote=
      ;;
    *) mr_msg="unknown setup $2"; return 1 ;;
  esac
  mr_want=$(git -C "$mr_co" rev-parse --verify -q refs/heads/main)
  mr_head_before=$(git -C "$mr_link" rev-parse HEAD 2>/dev/null)
  mr_path_before=$(realpwd "$mr_link")
  h=$(new_home); write_redirect "$h" "$lp_bare"
  cfg="$work/$1-cfg"; mr_cfg="$cfg"; stub_bin="$work/$1-bin"; make_curl_stub "$stub_bin"
  mr_out=$(cd "$mr_co" && env -i "$REG_STUB_ENV" PATH="${mr_extra_bin:+$mr_extra_bin:}$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" CLAUDE_CODE_REMOTE="$mr_remote" \
        GIT_CEILING_DIRECTORIES="$work" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        bash ./merge/install_from_main.sh 2>&1)
  mr_rc=$?
  mr_head_after=$(git -C "$mr_link" rev-parse HEAD 2>/dev/null)
  mr_path_after=$(realpwd "$mr_link")
  rm -rf "$h"
  return 0
}

# merge_pin_check NAME: after mr's run the clone's main is origin's main, the pin's HEAD is origin's main, and the link
# points at the tree that move made for it (<clone>-live-<12 hex of origin's main>). Returns 1 after a bad line.
merge_pin_check() {
  mr_main_after=$(git -C "$mr_co" rev-parse --verify -q refs/heads/main 2>/dev/null)
  if [ "$mr_main_after" != "$mr_origin" ]; then
    bad "$1" "the run left the clone's local main at ${mr_main_after:-nothing}, want origin's main $(s12 "$mr_origin")"; return 1
  fi
  if [ "$mr_head_after" != "$mr_origin" ]; then
    bad "$1" "the live pin HEAD is ${mr_head_after:-unreadable} after the run, want origin's main $(s12 "$mr_origin")"; return 1
  fi
  mr_want_path=$(realpwd "$mr_co-live-$(git -C "$mr_co" rev-parse --short=12 "$mr_origin")")
  if [ -z "$mr_want_path" ] || [ "$mr_path_after" != "$mr_want_path" ]; then
    bad "$1" "the live pin path is ${mr_path_after:-nothing}, want the rename target ${mr_want_path:-not made}"; return 1
  fi
  return 0
}

# merge_run_check NAME: the run reached install.sh and exited 0. A run that stopped earlier leaves the pin where it
# was, so that alone would pass for the wrong reason. Returns 1 after a bad line.
merge_run_check() {
  if [ "$mr_rc" -ne 0 ]; then bad "$1" "merge/install_from_main.sh exited $mr_rc: $mr_out"; return 1; fi
  case "$mr_out" in *"Installing from "*) return 0 ;; esac
  bad "$1" "install.sh did not run (no 'Installing from' line): $mr_out"; return 1
}

# mergepin1: a cloud merge from a plain clone, with local main behind origin/main. The helper fast-forwards main to
# origin's, and the live pin moves to it by the rename. Per the ruling of 11 Nov, 14:19 CST: the installer fetches and
# uses origin's main.
mergepin1() {
  name="mergepin1: cloud merge, plain clone, local main behind origin: main fast-forwards to origin's and the live pin moves to it"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  if ! merge_run mergepin1 plain; then bad "$name" "fixture: $mr_msg"; return; fi
  if merge_run_check "$name" && merge_pin_check "$name"; then ok "$name"; fi
}

# mergepin2: the same with the clone marked cloudMirror. The mirror resume is the other cloud block that can move the pin.
# Per the ruling of 11 Nov, 14:19 CST: the installer fetches and uses origin's main.
mergepin2() {
  name="mergepin2: cloud merge, clone marked cloudMirror, local main behind origin: main fast-forwards to origin's and the live pin moves to it"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  if ! merge_run mergepin2 mirror; then bad "$name" "fixture: $mr_msg"; return; fi
  if merge_run_check "$name" && merge_pin_check "$name"; then ok "$name"; fi
}

# mergepin3: local main is one commit past origin/main, a commit origin/main lacks. The helper refuses: it exits 1
# with one 'install not run' line, runs no install, and moves neither the clone's main nor the pin.
# Per the ruling of 11 Nov, 14:19 CST: the installer fetches and uses origin's main.
mergepin3() {
  name="mergepin3: cloud merge, local main one commit past origin: refused with exit 1 and one 'install not run' line; main and the pin do not move"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  if ! merge_run mergepin3 local; then bad "$name" "fixture: $mr_msg"; return; fi
  if [ "$mr_rc" -ne 1 ]; then bad "$name" "merge/install_from_main.sh exited $mr_rc, want 1 for the refusal: $mr_out"; return; fi
  if [ "$(printf '%s\n' "$mr_out" | grep -c .)" -ne 1 ] || ! printf '%s\n' "$mr_out" | grep -q '^install not run: '; then
    bad "$name" "want one output line, 'install not run: ...': $mr_out"; return
  fi
  if [ "$(git -C "$mr_co" rev-parse --verify -q refs/heads/main)" != "$mr_want" ]; then
    bad "$name" "the refusal moved the clone's local main off $(s12 "$mr_want")"; return
  fi
  if [ "$mr_head_after" != "$mr_head_before" ]; then
    bad "$name" "the refusal moved the live pin HEAD from $(s12 "$mr_head_before") to ${mr_head_after:-unreadable}"; return
  fi
  if [ "$mr_path_after" != "$mr_path_before" ]; then
    bad "$name" "the refusal moved the live pin path from $mr_path_before to ${mr_path_after:-nothing}"; return
  fi
  ok "$name"
}

# mergepin4: a cloud merge takes its files from main, never from the clone's lane branch. The clone keeps its branch,
# head and uncommitted edit. Source pick: a checkout's branch must not be the install's source.
mergepin4() {
  name="mergepin4: cloud merge, clone on a lane branch with an edit: the install takes main's files and the clone keeps its state"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  if ! merge_run mergepin4 lane; then bad "$name" "fixture: $mr_msg"; return; fi
  if ! git -C "$mr_co" show "$mr_want:hooks/probe_hook.sh" > "$work/mergepin4-main-hook" 2>/dev/null; then
    bad "$name" "fixture: main has no probe hook"; return
  fi
  if ! merge_run_check "$name"; then return; fi
  # The clone's working copy holds CRLF under this machine's autocrlf; the blob is LF. The install copies the working copy,
  # so its CRs are dropped before the compare, as winlink_force1 does.
  if ! tr -d '\r' < "$mr_cfg/hooks/probe_hook.sh" 2>/dev/null | cmp -s - "$work/mergepin4-main-hook"; then
    bad "$name" "the installed hook is [$(cat "$mr_cfg/hooks/probe_hook.sh" 2>/dev/null)], want main's copy"; return
  fi
  if [ "$(git -C "$mr_co" symbolic-ref -q --short HEAD 2>/dev/null)" != lane ]; then
    bad "$name" "the run moved the clone off its lane branch"; return
  fi
  if [ "$(git -C "$mr_co" rev-parse HEAD 2>/dev/null)" != "$mr_lane_head" ]; then
    bad "$name" "the run moved the clone's lane head off $(s12 "$mr_lane_head")"; return
  fi
  if [ "$(git -C "$mr_co" status --porcelain 2>/dev/null)" != "$mr_lane_status" ]; then
    bad "$name" "the run changed the clone's uncommitted edit"; return
  fi
  ok "$name"
}

# mergepin5: the pointer names a live pin whose clone is no checkout (its settings.json is gone). The candidate loop
# must fall through to the next candidate, a valid checkout in the cwd. The run takes that checkout as its source and
# exits 0. Without the loop's continue, the run finds no source and clones from GitHub instead, so the found line
# names nothing and this case goes red.
mergepin5() {
  name="mergepin5: pointer at the live pin whose clone is no checkout: the run falls through to the cwd checkout, exits 0"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  if ! live_pin_fixture mergepin5; then bad "$name" "fixture: $lp_msg"; return; fi
  rm -f "$lp_co/settings.json" || { bad "$name" "fixture: cannot remove the clone's settings.json"; return; }
  cwd_co="$work/mergepin5-cwd"
  git clone -q "$lp_bare" "$cwd_co" && git -C "$cwd_co" remote set-url origin https://github.com/swlshiv/claude-settings.git \
    || { bad "$name" "fixture: cannot make the cwd checkout"; return; }
  cfg="$work/mergepin5-cfg"; seed_pointer "$cfg" "$lp_pin"
  h=$(new_home); write_redirect "$h" "$lp_bare"
  stub_bin="$work/mergepin5-bin"; make_curl_stub "$stub_bin"
  out=$(cd "$cwd_co" && env -i "$REG_STUB_ENV" PATH="$stub_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" \
        GIT_CEILING_DIRECTORIES="$work" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?
  src=$(pinmove_source "$out")
  rm -rf "$h"
  if [ "$rc" -ne 0 ]; then bad "$name" "install exited $rc: $out"
  elif [ -z "$src" ]; then bad "$name" "no found-checkout line, so no candidate became the source: $out"
  elif [ "$(normalize_path "$src")" != "$(normalize_path "$cwd_co")" ]; then
    bad "$name" "the source is [$src], want the cwd checkout [$cwd_co]"
  else ok "$name"; fi
}

# mergepin6: origin/stable moves after the helper has pinned it. The helper pins origin's stable, then runs install.sh
# under the lock token; the install reads origin/stable again at its own pin check. A fetch between the two moves that
# commit and refuses a good pin (install-stable-move-race). With the token, the install takes the pin the helper passed:
# it does not refuse, exits 0, and leaves the pin at the commit the helper made. merge_run's race setup moves the stable
# ref from inside the install (the git shim), once, at the install's first git call under the token.
mergepin6() {
  name="mergepin6: origin/stable moves after the helper pins it: the install under the lock token exits 0, does not refuse the pin, and the pin stays put"
  if ! merge_run mergepin6 race; then bad "$name" "fixture: $mr_msg"; return; fi
  if [ ! -e "$mr_race_flag" ]; then bad "$name" "precondition: origin/stable was not moved during the install, so the case proves nothing: $mr_out"; return; fi
  if printf '%s\n' "$mr_out" | grep -q 'is not detached at'; then bad "$name" "install.sh refused the pin after origin/stable moved: $mr_out"; return; fi
  merge_run_check "$name" || return
  if [ "$mr_head_after" != "$mr_want" ]; then
    bad "$name" "the pin is at ${mr_head_after:-nothing} after the run, want the commit the helper pinned, $(s12 "$mr_want")"
  else ok "$name"; fi
}

# ---- guardset1, guardset2: shared_names.py lands inside the atomic guard set -------------------------
# hooks/shared_names.py is the one home of PROJECT_FROZEN_FILES and config_dir (decision config-watch-fast-exit). The guard
# imports it with no fallback copy, so a guard run that loads guard.d/<id>/ must find it there. The flat
# copy is the other way in, and the config watch is a flat hook that must find the set's copy the way
# guard.py finds the set. hooks/git_reads.py is the one home of the git and session reads the guard and
# the janitor share. guard_core.py imports it the same way, so the set holds it too, equal to the flat copy.
guardset_install() {  # $1 the case name; $2, when given, a function run on the clone's hooks folder before the install (the manifest edits of guardset10 to guardset13)
  install_set_setup
  h=$(new_home); cfg="$h/.claude-cfg"; swap_bin="$work/$1-bin"
  make_swap_bin "$swap_bin"
  make_guard_clone "$work/$1-clone" one
  cp "$REPO_ROOT/hooks/config_watch.py" "$work/$1-clone/hooks/config_watch.py"
  [ -z "${2:-}" ] || "$2" "$work/$1-clone/hooks"
  ev="$work/$1-ev"; : > "$ev"
  run_cloud "$work/$1-clone" "$cfg" "$ev" > "$work/$1-run" 2>&1; rc=$?
  set_id=$(sed -n 's/^INSTALL_ID = "\([^"]*\)".*/\1/p' "$cfg/hooks/guard.py" 2>/dev/null | head -n1)
}

guardset1() {
  name="guardset1: the guard set landed by a copy-mode install holds shared_names.py and git_reads.py"
  guardset_install guardset1
  if [ "$rc" -ne 0 ] || [ -z "$set_id" ]; then
    bad "$name" "setup: install exit $rc, stamped id [$set_id]: $(tail -n 3 "$work/guardset1-run")"
  elif [ ! -f "$cfg/hooks/guard.d/$set_id/shared_names.py" ]; then
    bad "$name" "guard.d/$set_id holds [$(ls "$cfg/hooks/guard.d/$set_id" | tr '\n' ' ')], no shared_names.py"
  elif [ ! -f "$cfg/hooks/guard.d/$set_id/git_reads.py" ]; then
    bad "$name" "guard.d/$set_id holds [$(ls "$cfg/hooks/guard.d/$set_id" | tr '\n' ' ')], no git_reads.py"
  elif [ ! -f "$cfg/hooks/git_reads.py" ]; then
    bad "$name" "hooks holds no flat git_reads.py beside the set"
  elif ! cmp -s "$cfg/hooks/guard.d/$set_id/git_reads.py" "$cfg/hooks/git_reads.py"; then
    bad "$name" "the set's git_reads.py differs from the flat copy"
  else ok "$name"
  fi
  rm -rf "$h"
}

guardset3() {
  name="guardset3: the guard set holds question_form.py, swlshiv_precompaction.py, precompact_handoff.py, proc_env.py and reread_check.py, each equal to the flat copy"
  guardset_install guardset3
  missing=""
  for m in question_form.py swlshiv_precompaction.py precompact_handoff.py proc_env.py reread_check.py; do
    if [ ! -f "$cfg/hooks/guard.d/$set_id/$m" ]; then
      missing="$missing $m (not in the set)"
    elif ! cmp -s "$cfg/hooks/guard.d/$set_id/$m" "$cfg/hooks/$m"; then
      missing="$missing $m (differs from the flat copy)"
    fi
  done
  if [ "$rc" -ne 0 ] || [ -z "$set_id" ]; then
    bad "$name" "setup: install exit $rc, stamped id [$set_id]: $(tail -n 3 "$work/guardset3-run")"
  elif [ -n "$missing" ]; then
    bad "$name" "guard.d/$set_id holds [$(ls "$cfg/hooks/guard.d/$set_id" | tr '\n' ' ')];$missing"
  else ok "$name"
  fi
  rm -rf "$h"
}

# guardset4: the guard set's list. A flat module that a guard file imports must be in the one list that
# names the guard set, hooks/guard-set.txt, or the shipped guard cannot import. guard_merge.py imports own_session.py
# at load, guard_stream.py imports merge_options.py. The modules come from the imports of guard.py and of each
# guard_*.py outside a try block, at module level or in a def body (a def body runs on each call), read
# with the Python parser, so a new import needs no edit here. The try-block imports are guardset5's.
# The check reads the manifest's entries only, never its comments. install.sh and ci-scope.sh read the
# manifest and hold no list of their own (lint/check_guardset_lists.py checks that).
guard_set_modules() {  # $1 "try" prints each flat module a guard file imports in a try block; "closure" prints each flat module the guard reaches through any import, at any depth, transitively; else outside one. One per line
  python3 -I - "$REPO_ROOT" "${1:-outside}" <<'PY'
import ast, glob, os, sys
sys.stdout.reconfigure(newline="\n")  # Windows Python writes \r\n; a trailing \r on a name never matches a manifest line
hooks = os.path.join(sys.argv[1], "hooks")
mode = sys.argv[2]
if mode not in ("outside", "try", "closure", "lintclosure"):
    sys.exit("guard_set_modules: mode %r, want outside, try, closure or lintclosure" % mode)
flat = set(os.listdir(hooks))
found = set()
if mode in ("closure", "lintclosure"):
    # A flat module that a reached module imports lazily, in a def body, an except or an else, loads from the
    # set's folder too, so it is walked as well. Only a flat hooks module counts: a lint/ module is no set member.
    # lintclosure also walks each lint/ module a reached module imports, so a flat module that lint/ imports is
    # reached too. closure leaves lint/ unwalked, as guardset7 reads it.
    lint_dir = os.path.join(sys.argv[1], "lint")
    lint = set(os.listdir(lint_dir)) if mode == "lintclosure" else set()
    todo = [("hooks", "guard.py")] + [("hooks", f) for f in sorted(flat) if f.startswith("guard_") and f.endswith(".py")]
    seen = set()
    while todo:
        where, name = todo.pop()
        if (where, name) in seen:
            continue
        seen.add((where, name))
        with open(os.path.join(hooks if where == "hooks" else lint_dir, name), encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                dotted = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                dotted = [node.module]
            else:
                continue
            for item in dotted:
                mod = item.split(".")[0] + ".py"
                if mod in flat:
                    todo.append(("hooks", mod))
                    if mod != "guard.py" and not mod.startswith("guard_"):
                        found.add(mod)
                elif mod in lint:
                    todo.append(("lint", mod))
    print("\n".join(sorted(found)))
    sys.exit(0)
def visit(stmts, out):
    for node in stmts:
        if isinstance(node, ast.Try):
            continue
        if isinstance(node, ast.Import):
            out.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append(node.module)
        for field in ("body", "orelse", "finalbody"):
            sub = getattr(node, field, None)
            if isinstance(sub, list):
                visit(sub, out)
for path in glob.glob(os.path.join(hooks, "guard_*.py")) + [os.path.join(hooks, "guard.py")]:
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), path)
    names = []
    if mode == "try":
        for node in ast.walk(tree):
            if isinstance(node, ast.Try):
                for stmt in node.body:
                    for sub in ast.walk(stmt):
                        if isinstance(sub, ast.Import):
                            names.extend(a.name for a in sub.names)
                        elif isinstance(sub, ast.ImportFrom) and sub.level == 0 and sub.module:
                            names.append(sub.module)
    else:
        visit(tree.body, names)
    for name in names:
        mod = name.split(".")[0] + ".py"
        if mod in flat and mod != "guard.py" and not mod.startswith("guard_"):
            found.add(mod)
print("\n".join(sorted(found)))
PY
}

# A name counts only as a whole entry: grep -Fx matches whole lines, so shared_names.py does not list names.py.
guard_set_lists_hold() {  # $1 the check's name, $2... the modules: each is a whole entry of the manifest. The scope is read first: no manifest, no verdict on a module
  name=$1; shift
  nmiss=0
  if [ ! -r "$GUARD_SET_MANIFEST" ]; then
    bad "$name" "hooks/guard-set.txt is not readable, so no module can be in the guard-set list"
    return
  fi
  for m in "$@"; do
    if ! manifest_lines "$GUARD_SET_MANIFEST" | grep -Fx -- "$m" >/dev/null; then
      bad "$name" "$m is not in the manifest hooks/guard-set.txt"; nmiss=$((nmiss + 1))
    fi
  done
  if [ "$nmiss" -eq 0 ]; then ok "$name"; fi
}

guardset4() {
  name="guardset4: each module a guard file imports at load is in the guard-set manifest, hooks/guard-set.txt"
  mods=$(guard_set_modules); mrc=$?
  if [ "$mrc" -ne 0 ] || [ -z "$mods" ]; then
    bad "$name" "the guard files' load-time imports read to no module list (exit $mrc)"
    return
  fi
  guard_set_lists_hold "$name" $mods
}

# guardset5: a flat module a guard file imports inside a try block is in the guard-set manifest too. The try
# falls back when its import fails, and no guard-crash follows, so a module the set leaves out fails open,
# silently (decision install-hooks-whole: the guard set lands whole). The modules come from the try bodies of
# guard.py and of each guard_*.py, read with the Python parser, so a new try import needs no edit here.
guardset5() {
  name="guardset5: each module a guard file imports in a try block is in the guard-set manifest, hooks/guard-set.txt"
  mods=$(guard_set_modules try); mrc=$?
  if [ "$mrc" -ne 0 ] || [ -z "$mods" ]; then
    bad "$name" "the guard files' try-block imports read to no module list (exit $mrc)"
    return
  fi
  guard_set_lists_hold "$name" $mods
}

# guardset6: a module counts only as a whole manifest entry. names.py is a substring of the entry shared_names.py,
# so it is missing from hooks/guard-set.txt. A substring match would find it there. shared_names.py, an entry, is the control.
guardset6() {
  name="guardset6: a module counts only as a whole manifest entry: names.py, inside the entry shared_names.py, is missing from hooks/guard-set.txt"
  if [ ! -r "$GUARD_SET_MANIFEST" ]; then
    bad "$name" "hooks/guard-set.txt is not readable, so no module can be in the guard-set list"
    return
  fi
  probe=$(guard_set_lists_hold "guardset6 probe" names.py)
  ctl=$(guard_set_lists_hold "guardset6 control" shared_names.py)
  if [ "$(printf '%s\n' "$probe" | grep -c ' names.py is not in ')" -ne 1 ]; then
    bad "$name" "names.py matched inside shared_names.py in the manifest: $(printf '%s' "$probe" | tr '\n' ' ')"
  elif [ "$ctl" != "ok   - guardset6 control" ]; then
    bad "$name" "shared_names.py is not an entry of the manifest: $(printf '%s' "$ctl" | tr '\n' ' ')"
  else
    ok "$name"
  fi
}

# guardset7: the closure. guardset4 and guardset5 read the guard files' own imports, so a module that a listed
# module imports (override.py loads local_time.py in its override lift, swlshiv_precompaction.py loads feedback_guard.py
# in its inbox note) is walked by neither. The walk runs from the guard files through every reached flat module,
# at any depth, so a lazy import needs no edit here. A module outside the set loads from the flat copy, which
# install.sh replaces file by file, so one guard run can judge with a mix of old and new modules.
guardset7() {
  name="guardset7: each flat module the guard reaches through its imports, transitively and at any depth, is in the guard-set manifest, hooks/guard-set.txt"
  mods=$(guard_set_modules closure); mrc=$?
  if [ "$mrc" -ne 0 ] || [ -z "$mods" ]; then
    bad "$name" "the guard's import closure reads to no module list (exit $mrc)"
    return
  fi
  guard_set_lists_hold "$name" $mods
}

# guardset8: the closure through lint/. guardset7 stops at lint/, so a flat module that a lint/ module imports is
# in no list. lint/report_guard.py imports route_match and reply_judge inside functions, and question_form reaches
# report_guard lazily (question_form._option_keys), so the guard's static graph reaches both. The walk here follows
# lint/ modules too, and each module it reaches must be in the guard-set manifest.
guardset8() {
  name="guardset8: each flat module that a lint/ module the guard's static graph reaches imports is in the guard-set manifest, hooks/guard-set.txt"
  mods=$(guard_set_modules lintclosure); mrc=$?
  if [ "$mrc" -ne 0 ] || [ -z "$mods" ]; then
    bad "$name" "the guard's import closure through lint/ reads to no module list (exit $mrc)"
    return
  fi
  guard_set_lists_hold "$name" $mods
}

# guardset9: a guard-set module that reads a file beside itself needs that file in the set too. guard.py puts
# guard.d/<id>/ first on sys.path, so the module loads the set's copy, and the file beside it is the set's copy.
# A file the manifest leaves out is missing there, so the module's read fails (ruling own-896-897-glued-amp-b, the CI-wait
# cap). The pairs are hand-kept: a new sidecar read needs its pair here. A read through `..` is not beside the
# module and is not listed. A pair counts only when its module is in the manifest, so a module the
# set does not ship is not asked of.
GUARDSET_SIDECARS="ci_wait_cap.py:ci_wait_cap.json route_match.py:route_rows.json swlshiv_precompaction.py:precompact_handoff_prompt.md limits.py:limits.json"

in_manifest() {  # $1 a file name: true when it is a whole entry of the manifest
  [ -r "$GUARD_SET_MANIFEST" ] && manifest_lines "$GUARD_SET_MANIFEST" | grep -Fx -- "$1" >/dev/null
}

guardset9() {
  name="guardset9: each guard-set module that reads a file beside itself has that file in the guard-set manifest, hooks/guard-set.txt"
  sidecars=""; bad_scope=""
  for pair in $GUARDSET_SIDECARS; do
    sc_mod=${pair%%:*}; sc_file=${pair#*:}
    in_manifest "$sc_mod" || continue
    if [ ! -f "$REPO_ROOT/hooks/$sc_file" ] || ! grep -Fq -- "$sc_file" "$REPO_ROOT/hooks/$sc_mod"; then
      bad_scope="$bad_scope $sc_mod does not read $sc_file beside itself, or the file is missing;"
    fi
    sidecars="$sidecars $sc_file"
  done
  if [ -n "$bad_scope" ]; then
    bad "$name" "$bad_scope"
    return
  fi
  guard_set_lists_hold "$name" $sidecars
}

# guardset10 to guardset13: the installer reads the guard set from hooks/guard-set.txt and holds no list of its own. Each case
# edits the manifest of a clone whose hooks folder is this repo's, runs the cloud install, and reads the generation's
# guard.d/<id>/ folder (guardset_install). On a clone with no manifest, a prep that edits one makes it from the edit alone,
# so the install that ignores the manifest (and lands its own list) is what each subject case catches.
guardset_probe_prep() {  # a module named only in the manifest: the file, and its entry, last in the sorted list
  printf '# a flat module that only the manifest names\n' > "$1/zz_manifest_probe.py"
  printf 'zz_manifest_probe.py\n' >> "$1/guard-set.txt"
}
guardset_drop_prep() {  # the entry mail.py out of the manifest
  [ -f "$1/guard-set.txt" ] || return 0
  grep -vx 'mail.py' "$1/guard-set.txt" > "$1/guard-set.tmp"; mv "$1/guard-set.tmp" "$1/guard-set.txt"
}
guardset_crlf_prep() {  # the probe prep, then every line end of the manifest a CRLF, as a Windows checkout with autocrlf has it
  guardset_probe_prep "$1"
  awk '{ printf "%s\r\n", $0 }' "$1/guard-set.txt" > "$1/guard-set.tmp"; mv "$1/guard-set.tmp" "$1/guard-set.txt"
}
guardset_empty_prep() {  # a manifest with no entry
  : > "$1/guard-set.txt"
}

guardset_lands() {  # $1 the case id, $2 its name, $3 the prep, $4 a module that must be in the set, $5 what is wrong when it is not. The install is the scope: it lands a stamped set, with git_reads.py in it
  name=$2
  guardset_install "$1" "$3"
  set_dir="$cfg/hooks/guard.d/$set_id"
  if [ "$rc" -ne 0 ] || [ -z "$set_id" ]; then
    bad "$name" "setup: install exit $rc, stamped id [$set_id]: $(tail -n 3 "$work/$1-run")"
  elif [ ! -f "$set_dir/git_reads.py" ]; then
    bad "$name" "guard.d/$set_id holds [$(ls "$set_dir" | tr '\n' ' ')], no git_reads.py"
  elif [ ! -f "$set_dir/$4" ]; then
    bad "$name" "guard.d/$set_id holds [$(ls "$set_dir" | tr '\n' ' ')], no $4: $5"
  else ok "$name"
  fi
  rm -rf "$h"
}

guardset10() {
  guardset_lands guardset10 "guardset10: a module named only in hooks/guard-set.txt lands in the guard set, with git_reads.py beside it" guardset_probe_prep zz_manifest_probe.py "the manifest does not decide what lands"
}

guardset11() {
  name="guardset11: a module the manifest leaves out is not in the guard set, and the rest are"
  guardset_install guardset11 guardset_drop_prep
  set_dir="$cfg/hooks/guard.d/$set_id"
  if [ "$rc" -ne 0 ] || [ -z "$set_id" ]; then
    bad "$name" "setup: install exit $rc, stamped id [$set_id]: $(tail -n 3 "$work/guardset11-run")"
  elif [ ! -f "$set_dir/git_reads.py" ]; then
    bad "$name" "guard.d/$set_id holds [$(ls "$set_dir" | tr '\n' ' ')], no git_reads.py"
  elif [ -f "$set_dir/mail.py" ]; then
    bad "$name" "guard.d/$set_id holds mail.py, which the manifest does not name: the installer lands a list of its own"
  else ok "$name"
  fi
  rm -rf "$h"
}

guardset12() {
  guardset_lands guardset12 "guardset12: a manifest with CRLF line ends lands each entry in the guard set" guardset_crlf_prep zz_manifest_probe.py "a manifest with CRLF line ends is read with the CR in each name"
}

# A manifest with no entry leaves the guard set unwritten and the run failed (decision install-hooks-whole: the set lands whole).
# The set's files are guard.py's imports, so a set built from no entry would land a guard that cannot import. A manifest that is
# missing is not pinned here: fixtures that write a guard.py by hand carry none.
guardset_refused() {  # $1 the case id, $2 its name, $3 the prep, $4 what the manifest is
  name=$2
  guardset_install "$1" "$3"
  if [ "$rc" -eq 0 ]; then
    bad "$name" "the install exited 0 with $4, want a failed run"
  elif [ -n "$set_id" ]; then
    bad "$name" "a guard.py stamped $set_id landed with $4"
  else ok "$name"
  fi
  rm -rf "$h"
}

guardset13() {
  guardset_refused guardset13 "guardset13: an empty hooks/guard-set.txt fails the install and lands no guard set" guardset_empty_prep "an empty guard-set manifest"
}

guardset2() {
  name="guardset2: the installed config watch reverts an unasked cap raise with no flat shared_names.py or git_reads.py beside it"
  guardset_install guardset2
  key="CLAUDE_CODE_""SUBAGENT_MODEL"
  proj="$h/proj"; mkdir -p "$proj/.claude"
  file="$proj/.claude/settings.local.json"
  printf '{"env": {"%s": "sonnet"}}\n' "$key" > "$file"
  rm -f "$cfg/hooks/shared_names.py" "$cfg/hooks/git_reads.py"
  # Claude Code sends a native cwd. On Windows the MSYS form (/c/...) is no folder to native Python.
  wproj=$(cd "$proj" && pwd -W 2>/dev/null || pwd)
  payload=$(printf '{"tool_name": "Bash", "tool_input": {"command": "cp x .claude/settings.local.json"}, "cwd": "%s", "session_id": "c"}' "$wproj")
  watch_run() {
    printf '%s' "$payload" | env -u CLAUDE_CODE_SESSION_ID CLAUDE_CONFIG_DIR="$cfg" HOME="$h" PYTHONPATH= \
      python3 -B "$cfg/hooks/config_watch.py" 2> "$work/guardset2-err"
  }
  watch_run > /dev/null; rc_a=$?
  printf '{"env": {"%s": "opus"}}\n' "$key" > "$file"
  out=$(watch_run); rc_b=$?
  if [ "$rc" -ne 0 ] || [ -z "$set_id" ]; then
    bad "$name" "setup: install exit $rc, stamped id [$set_id]"
  elif [ "$rc_a" -ne 0 ] || [ "$rc_b" -ne 0 ]; then
    bad "$name" "the watch exited $rc_a then $rc_b: $(tail -n 1 "$work/guardset2-err")"
  elif ! printf '%s' "$out" | grep -q 'unasked write' || grep -q opus "$file"; then
    bad "$name" "the raise was not reverted and reported: stdout [$out], file [$(cat "$file")], stderr [$(tail -n 1 "$work/guardset2-err")]"
  else ok "$name"
  fi
  rm -rf "$h"
}

# ---- win_sh1, win_sh2, win_sh3: install.sh runs under a Windows uname, MSYS=winsymlinks:nativestrict on its links ----
# Migration step 2a of decision install-sh-stays-off-windows: install.sh has no MINGW exit, and it sets MSYS before its
# first ln. Without MSYS, Git Bash copies a file where install.sh expects a link. The fixture has one shipped file in a
# landed folder, so there is a link call to read MSYS from.
# $3 (optional) is a preset MSYS value; $4 (default winsymlinks:nativestrict) is what every link must see.
win_sh_case() {
  want=${4:-winsymlinks:nativestrict}
  name="$1: install.sh under uname $2 runs, and every link it makes runs with MSYS=$want"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/$1-checkout"
  make_checkout "$co" "# repo CLAUDE.md $1"
  git -C "$co" branch -q -M main
  cp "$INSTALL_SH" "$co/install.sh"
  # Committed: on main install.sh lands from its pinned checkout, which holds only what main tracks.
  printf '# sample\n' > "$co/agents/sample.md"
  ( cd "$co" && git add -A && git commit -q -m sample )
  make_uname_stub "$work/$1-bin" "$2"
  make_msys_ln_bin "$work/$1-bin" "$work/$1-msys"

  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$work/$1-bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" ${3:+"MSYS=$3"} \
        bash ./install.sh 2>&1)
  rc=$?
  calls=$(cat "$work/$1-msys" 2>/dev/null | wc -l | tr -d ' ')
  other=$(grep -vxF -- "$want" "$work/$1-msys" 2>/dev/null | head -n 1)

  if [ $rc -ne 0 ]; then
    bad "$name" "exit $rc, want 0: $out"
  elif [ ! -f "$cfg/CLAUDE.md" ]; then
    bad "$name" "install.sh did not run: no pointer at $cfg/CLAUDE.md: $out"
  elif [ "${calls:-0}" -eq 0 ]; then
    bad "$name" "install.sh made no link call, so MSYS was never read"
  elif [ -n "$other" ]; then
    bad "$name" "a link ran with MSYS=$other, want $want"
  elif [ ! -e "$cfg/agents/sample.md" ]; then
    bad "$name" "agents/sample.md did not land"
  else
    ok "$name"
  fi
  rm -rf "$h"
}
win_sh1() { win_sh_case win_sh1 MINGW64_NT-10.0-26200; }
win_sh2() { win_sh_case win_sh2 MSYS_NT-10.0-26200; }
win_sh3() { win_sh_case win_sh3 CYGWIN_NT-10.0-26200; }
# A value the person set is kept, and winsymlinks:nativestrict is added after it, not in place of it.
win_msys_keep1() { win_sh_case win_msys_keep1 MINGW64_NT-10.0-26200 foo "foo winsymlinks:nativestrict"; }
# A preset value that already holds winsymlinks:nativestrict is not doubled.
win_msys_once1() { win_sh_case win_msys_once1 MINGW64_NT-10.0-26200 winsymlinks:nativestrict; }

# ---- win_appwarn1 to win_appwarn4: the store-app warning, on a Windows PC that has the store-style Claude app ---------
# Ruling own-windows-warning-where-app: install.sh lands the warning, as a file under CLAUDE_DIR/rules, only where
# `Get-AppxPackage -Name *Claude*` returns a result. The stub PowerShell answers in one of three ways: found prints a
# package line and exits 0, none prints nothing and exits 0, fail prints an error and exits 1. Each call's arguments go
# to ps-calls beside the stub. No real PowerShell is asked: the app check is unproven on a real Windows PC.
# The fixture clone holds every tracked file of this repo, so no case names the source file of the warning.
appwarn_fixture() {
  aw_co="$work/$1-checkout"; aw_h=$(new_home); aw_cfg="$aw_h/.claude-cfg"; aw_bin="$work/$1-bin"
  cp -R "$tarsrc" "$aw_co"
  cp "$INSTALL_SH" "$aw_co/install.sh"
  rm -f "$aw_co/package-lock.json"  # no npm ci, so no run reaches the network
  ( cd "$aw_co" && git init -q -b master && git config user.email t@example.com && git config user.name t \
      && git remote add origin https://github.com/swlshiv/claude-settings.git && git add -A && git commit -q -m fixture )
  make_uname_stub "$aw_bin" "${3:-MINGW64_NT-10.0-26200}"
  printf '%s\n' "$2" > "$aw_bin/ps-mode"
  cat > "$aw_bin/powershell.exe" <<'STUB'
#!/bin/sh
d=${0%/*}
printf '%s\n' "$*" >> "$d/ps-calls"
case "$(cat "$d/ps-mode")" in
  found) printf 'Name    : Claude\r\nVersion : 1.0.0.0\r\n' ;;
  none) ;;
  *) echo 'Get-AppxPackage : the stub fails' >&2; exit 1 ;;
esac
STUB
  chmod +x "$aw_bin/powershell.exe"
  for aw_n in powershell pwsh pwsh.exe; do cp "$aw_bin/powershell.exe" "$aw_bin/$aw_n"; done
}
appwarn_install() {
  aw_out=$(cd "$aw_co" && env -i "$REG_STUB_ENV" PATH="$aw_bin:$PATH" HOME="$aw_h" CLAUDE_CONFIG_DIR="$aw_cfg" SHELL=/usr/bin/bash \
    bash ./install.sh 2>&1 </dev/null); aw_rc=$?
}
# True when the run asked PowerShell for the Claude app package.
appwarn_asked() { grep -i 'Get-AppxPackage' "$aw_bin/ps-calls" 2>/dev/null | grep -qF '*Claude*'; }
# The files under CLAUDE_DIR/rules, one per line.
appwarn_files() { for aw_f in "$aw_cfg"/rules/*; do [ ! -e "$aw_f" ] || printf '%s\n' "$aw_f"; done; }

win_appwarn1() {
  name="win_appwarn1: with the store app, a Windows install lands the warning under rules/, a rerun keeps it, and a Linux install asks nothing and lands none"
  appwarn_fixture win_appwarn1 found
  appwarn_install
  first=$(appwarn_files)
  if [ "$aw_rc" -ne 0 ]; then bad "$name" "install.sh exited $aw_rc: $aw_out"
  elif ! appwarn_asked; then bad "$name" "install.sh never asked PowerShell for Get-AppxPackage -Name *Claude*"
  elif [ -z "$first" ]; then bad "$name" "the app was found and no file landed under rules/"
  elif ! cat $first | grep -qi 'AppData'; then bad "$name" "the landed warning does not name AppData: $first"
  elif cat $first | grep -qiE 'registry|HKCU|HKEY'; then bad "$name" "the landed warning holds a registry line, which the Dec 15 probe showed false"
  elif cat $first | grep -qE '[A-Za-z]:\\|/[a-z]/Users/|\\Users\\'; then bad "$name" "the landed warning holds a drive or user path of one machine"
  else
    appwarn_install
    if [ "$aw_rc" -ne 0 ]; then bad "$name" "the rerun exited $aw_rc: $aw_out"
    elif [ "$(appwarn_files)" != "$first" ]; then bad "$name" "the rerun did not keep the warning, now: $(appwarn_files)"
    else
      rm -rf "$aw_h" "$aw_co"
      appwarn_fixture win_appwarn1-linux found Linux
      appwarn_install
      if [ "$aw_rc" -ne 0 ]; then bad "$name" "control: the Linux install exited $aw_rc: $aw_out"
      elif [ -s "$aw_bin/ps-calls" ]; then bad "$name" "control: a Linux install ran PowerShell"
      elif [ -n "$(appwarn_files)" ]; then bad "$name" "control: a Linux install landed $(appwarn_files)"
      else ok "$name"; fi
    fi
  fi
  rm -rf "$aw_h" "$aw_co"
}

# appwarn_absent_case NAME MODE WHAT: a Windows install whose app check answers MODE lands no warning and exits 0.
appwarn_absent_case() {
  name="$1: when $3, a Windows install asks, exits 0 and lands no warning"
  appwarn_fixture "$1" "$2"
  appwarn_install
  if ! appwarn_asked; then bad "$name" "install.sh never asked PowerShell for Get-AppxPackage -Name *Claude*"
  elif [ "$aw_rc" -ne 0 ]; then bad "$name" "install.sh exited $aw_rc: $aw_out"
  elif [ ! -f "$aw_cfg/CLAUDE.md" ]; then bad "$name" "scope: the install landed no pointer: $aw_out"
  elif [ -n "$(appwarn_files)" ]; then bad "$name" "a warning landed: $(appwarn_files)"
  else ok "$name"; fi
  rm -rf "$aw_h" "$aw_co"
}
win_appwarn2() { appwarn_absent_case win_appwarn2 none "the store app is not installed"; }
win_appwarn3() { appwarn_absent_case win_appwarn3 fail "the app check fails"; }

# The first install only learns the name the warning lands under. The person's own file sits there before the second
# home's first run, the run that would otherwise back up and replace a person's file.
win_appwarn4() {
  name="win_appwarn4: a person's own file at the warning's name is left as it was, on the first run and on a rerun"
  appwarn_fixture win_appwarn4 found
  appwarn_install
  first=$(appwarn_files | head -n 1)
  if [ -z "$first" ]; then bad "$name" "scope: no warning landed, so there is no name to put a file at: $aw_out"
  else
    rm -rf "$aw_h"; aw_h=$(new_home); aw_cfg="$aw_h/.claude-cfg"
    mine="$aw_cfg/rules/${first##*/}"
    mkdir -p "$aw_cfg/rules"
    printf 'my own rule\n' > "$mine"
    appwarn_install; rc1=$aw_rc; appwarn_install
    if [ "$rc1" -ne 0 ] || [ "$aw_rc" -ne 0 ]; then bad "$name" "install.sh exited $rc1 then $aw_rc: $aw_out"
    elif [ -L "$mine" ] || [ "$(cat "$mine" 2>/dev/null)" != "my own rule" ]; then bad "$name" "the person's file was replaced or removed"
    else ok "$name"; fi
  fi
  rm -rf "$aw_h" "$aw_co"
}

# ---- win_bin1: under a Windows uname a local install lands no bin/rm, and lands every other bin file ---------------
# Migration step 2b of decision install-sh-stays-off-windows: install.sh skips bin/rm on Windows (the rm shim).
# The fixture is the repo's whole bin/ folder, so "every other bin file" is the real list. The decoy
# rm-old has an rm name, so a skip that matches a prefix goes red.

# win_bin_run ROOT UNAME: a checkout at ROOT with the repo's bin/ folder, and a local install under a stub uname UNAME into
# ROOT-home. Sets wb_rc, wb_out and wb_cfg (the config folder the run wrote).
win_bin_run() {
  make_checkout "$1" "# win_bin1 content"
  cp "$INSTALL_SH" "$1/install.sh"
  cp -R "$REPO_ROOT/bin/." "$1/bin/"
  printf '# decoy\n' > "$1/bin/rm-old"
  ( cd "$1" && git add -A && git commit -q -m bin )
  wb_h="$1-home"; wb_cfg="$wb_h/.claude-cfg"; wb_stub="$1-uname"
  mkdir -p "$wb_h"
  make_uname_stub "$wb_stub" "$2"
  wb_out=$(cd "$1" && env -i "$REG_STUB_ENV" PATH="$wb_stub:$PATH" HOME="$wb_h" CLAUDE_CONFIG_DIR="$wb_cfg" bash ./install.sh 2>&1)
  wb_rc=$?
}

# bin_landed PATH SRC: PATH holds SRC as install.sh lands it: a link to SRC, or a copy of its bytes (no symlink rights).
bin_landed() {
  if [ -L "$1" ]; then
    [ "$(normalize_path "$(readlink "$1")")" = "$(normalize_path "$2")" ]
  elif [ -f "$1" ]; then
    cmp -s "$2" "$1"
  else
    return 1
  fi
}

win_bin1() {
  name="win_bin1: under uname MINGW64 a local install lands no bin/rm, and lands every other bin file"
  # Control first: under a Linux uname the same fixture lands bin/rm, so a missing bin/rm under Windows is the skip.
  win_bin_run "$work/win_bin1-linux" Linux
  if [ "$wb_rc" -ne 0 ]; then
    bad "$name" "control: the install under uname Linux exited $wb_rc: $wb_out"
  elif [ ! -e "$wb_cfg/bin/rm" ]; then
    bad "$name" "control: bin/rm did not land under uname Linux, so the fixture cannot show the Windows skip"
  else
    win_bin_run "$work/win_bin1-mingw" MINGW64_NT-10.0-26200
    cfg="$wb_cfg"
    missing=""
    for f in "$work/win_bin1-mingw"/bin/*; do
      n=${f##*/}
      [ "$n" = rm ] && continue
      bin_landed "$cfg/bin/$n" "$f" || missing="$missing $n"
    done
    if [ "$wb_rc" -ne 0 ]; then
      bad "$name" "install.sh under uname MINGW64 exited $wb_rc: $wb_out"
    elif [ -e "$cfg/bin/rm" ] || [ -L "$cfg/bin/rm" ]; then
      bad "$name" "bin/rm landed under uname MINGW64"
    elif [ -n "$missing" ]; then
      bad "$name" "bin files that did not land under uname MINGW64:$missing"
    else
      ok "$name"
    fi
  fi
  rm -rf "$work/win_bin1-linux"* "$work/win_bin1-mingw"*
}

# ---- winpath_*: a local install under a Windows uname puts <CLAUDE_DIR>/bin on the user PATH through reg.exe, and
# writes no rc-file PATH line. Migration step 3 of decision install-sh-stays-off-windows, pick 1. The check is the
# stub's own record: the reg.exe argv (tab-separated, one line per call) and the value it holds. The rows are
# the old PowerShell PATH cases, run as installs.

# win_fixture NAME: a local checkout with the repo's bin/ folder, a fresh HOME, and a Windows stub dir (uname MINGW64).
# Sets wr_co, wr_h, wr_cfg, wr_bin, wr_key, wr_envkey (empty: no override), wr_bin_form (the bin dir as cygpath -w
# prints it) and wr_binuc (the same in upper case).
win_fixture() {
  wr_co="$work/$1-checkout"
  make_checkout "$wr_co" "# $1 content"
  cp "$INSTALL_SH" "$wr_co/install.sh"
  cp -R "$REPO_ROOT/bin/." "$wr_co/bin/"
  ( cd "$wr_co" && git add -A && git commit -q -m fixture )
  wr_h=$(new_home); wr_cfg="$wr_h/.claude-cfg"
  wr_bin="$work/$1-uname"
  make_uname_stub "$wr_bin" MINGW64_NT-10.0-26200
  wr_key='HKCU\Environment'; wr_envkey=
  wr_bin_form=$("$wr_bin/cygpath" -w "$wr_cfg/bin")
  wr_binuc=$(printf '%s' "$wr_bin_form" | tr 'a-z' 'A-Z')
}

# win_seed KIND DATA [ERROR]: the user Path value the stub holds under wr_key. An empty KIND holds no value. ERROR, when
# given, is the error the read ends with after it prints the value (the stub's error file).
win_seed() {
  st="$wr_bin/state/$(printf '%s' "$wr_key" | tr '\\:' '__')"
  rm -rf "$st"
  if [ -n "$1" ]; then mkdir -p "$st"; printf '%s' "$1" > "$st/kind"; printf '%s' "$2" > "$st/data"; fi
  if [ -n "$1" ] && [ -n "${3:-}" ]; then printf '%s' "${3:-}" > "$st/error"; fi
}

# win_install [ARG [VAR=value ...]]: one install under the Windows stub, the stub dir first on PATH, no stdin. ARG, when
# given, is the install.sh argument (such as --cloud); with none the install is local. Each VAR=value is set for the run.
win_install() {
  wi_arg=${1:-}
  [ $# -eq 0 ] || shift
  if [ -n "$wr_envkey" ]; then
    wr_out=$(cd "$wr_co" && env -i PATH="$wr_bin:$PATH" HOME="$wr_h" CLAUDE_CONFIG_DIR="$wr_cfg" SHELL=/usr/bin/bash \
      CLAUDE_SETTINGS_USER_ENV_KEY="$wr_envkey" "$@" bash ./install.sh ${wi_arg:+"$wi_arg"} 2>&1 </dev/null); wr_rc=$?
  else
    wr_out=$(cd "$wr_co" && env -i PATH="$wr_bin:$PATH" HOME="$wr_h" CLAUDE_CONFIG_DIR="$wr_cfg" SHELL=/usr/bin/bash \
      "$@" bash ./install.sh ${wi_arg:+"$wi_arg"} 2>&1 </dev/null); wr_rc=$?
  fi
}

# win_replace TEXT TOKEN VALUE: TEXT with each TOKEN replaced by VALUE, in plain sh (no sed escaping).
win_replace() {
  wr_rest=$1; wr_acc=""
  while :; do
    case "$wr_rest" in
      *"$2"*) wr_acc="$wr_acc${wr_rest%%"$2"*}$3"; wr_rest=${wr_rest#*"$2"} ;;
      *) break ;;
    esac
  done
  printf '%s%s' "$wr_acc" "$wr_rest"
}

# win_subst TEXT: TEXT with @BINUC@ (the bin dir in upper case), @BIN@ (the bin dir), @BINFWD@ (the bin dir with / for \)
# and @NONASCII@ (one UTF-8 e-acute, printed by octal so the file itself stays ASCII) filled in.
win_subst() {
  ws=$(win_replace "$1" @BINUC@ "$wr_binuc")
  ws=$(win_replace "$ws" @BINFWD@ "$(printf '%s' "$wr_bin_form" | tr '\\' '/')")
  ws=$(win_replace "$ws" @BIN@ "$wr_bin_form")
  win_replace "$ws" @NONASCII@ "$(printf '\303\251')"
}

# win_adds FILE: each reg.exe add in the stub's record, as KEY, KIND and DATA (tab-separated), one line per call.
win_adds() {
  awk -F'\t' '$2 == "add" { k = ""; d = ""; for (i = 3; i <= NF; i++) { if ($i == "/t") k = $(i + 1); if ($i == "/d") d = $(i + 1) }; printf "%s\t%s\t%s\n", $3, k, d }' "$1" 2>/dev/null
}
win_count() { awk 'NF { n++ } END { print n + 0 }'; }

# win_path_judge NAME WANT WANT_KIND WANT_DATA: judges the last win_install by its exit code, the reg.exe argv it sent
# and the value it wrote. WANT none: no reg.exe add. WANT write: one add to wr_key with WANT_KIND (any skips the kind)
# and WANT_DATA. Each failure names one cause.
win_path_judge() {
  if [ "$wr_rc" -ne 0 ]; then bad "$1" "install.sh exited $wr_rc: $wr_out"; return; fi
  bad_env=$(awk -F'\t' '$1 != "MSYS2_ARG_CONV_EXCL=*"' "$wr_bin/calls" 2>/dev/null | head -n 1)
  if [ -n "$bad_env" ]; then bad "$1" "a reg.exe call ran without MSYS2_ARG_CONV_EXCL=*: $bad_env"; return; fi
  adds=$(win_adds "$wr_bin/calls"); n=$(printf '%s' "$adds" | win_count)
  if [ "$2" = none ]; then
    # A none row proves nothing unless the install read the value: a run that never reached the read adds nothing too.
    queries=$(awk -F'\t' '$2 == "query"' "$wr_bin/calls" 2>/dev/null | win_count)
    if [ "$n" -ne 0 ]; then bad "$1" "reg.exe add ran, want none: $adds"
    elif [ "$queries" -eq 0 ]; then bad "$1" "no reg.exe query ran, so the absence of an add proves nothing"
    else ok "$1"; fi
    return
  fi
  if [ "$n" -ne 1 ]; then bad "$1" "reg.exe add ran $n times, want 1"; return; fi
  k=$(printf '%s' "$adds" | cut -f1); kind=$(printf '%s' "$adds" | cut -f2); data=$(printf '%s' "$adds" | cut -f3)
  if [ "$k" != "$wr_key" ]; then bad "$1" "reg.exe add went to $k, want $wr_key"
  elif [ "$3" != any ] && [ "$kind" != "$3" ]; then bad "$1" "reg.exe add wrote kind $kind, want $3"
  elif [ "$data" != "$4" ]; then bad "$1" "reg.exe add wrote [$data], want [$4]"
  else ok "$1"; fi
}

# win_cloud_path1: a --cloud run under a Windows uname makes no reg.exe call, so a cloud copy writes no user PATH. The
# control is a local run under the same stub, which must query the Path, so an empty record can only mean no call.
# The cloud run needs no network and no checkout of this machine: no search root exists, the dead proxy refuses the clone
# from GitHub, and the curl stub serves the tarball. The curl stub has its own dir, since it and reg each write `calls`.
win_cloud_path1() {
  name="a --cloud run under a Windows uname calls no reg.exe, so cloud writes no user PATH"
  win_fixture cloudpath1
  printf '#!/bin/sh\nexit 0\n' > "$wr_bin/pipx"; chmod +x "$wr_bin/pipx"
  cloud_calls=$wr_bin/calls; cloud_cfg=$wr_cfg
  cloud_curl="$work/cloudpath1-curl"; make_curl_stub "$cloud_curl"
  win_install --cloud PATH="$cloud_curl:$wr_bin:$PATH" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
    https_proxy=http://127.0.0.1:9 http_proxy=http://127.0.0.1:9
  cloud_rc=$wr_rc; cloud_out=$wr_out
  cloud_n=$(cat "$cloud_calls" 2>/dev/null | win_count)
  win_fixture cloudpath1-local
  win_install
  local_q=$(awk -F'\t' '$2 == "query"' "$wr_bin/calls" 2>/dev/null | win_count)
  if [ "$cloud_rc" -ne 0 ]; then bad "$name" "install.sh --cloud exited $cloud_rc: $cloud_out"
  elif [ ! -d "$cloud_cfg/hooks" ]; then bad "$name" "the cloud run landed no hooks folder under $cloud_cfg, so it proves nothing: $cloud_out"
  elif [ "$local_q" -eq 0 ]; then bad "$name" "the local control under the same stub made no reg.exe query, so the record proves nothing"
  elif [ "$cloud_n" -ne 0 ]; then bad "$name" "the cloud run made $cloud_n reg.exe call(s), first: $(head -n 1 "$cloud_calls")"
  else ok "$name"; fi
}

# winpath_table: one install per row, each judged alone. Rows C, D and E pin "already present, no write"; the old
# code writes nothing, so they pass there, and the write rows give the red. Row I asserts only the entries (the
# person's REG_SZ kind is not checked). Row J asserts pick 1: a %VAR% entry is not expanded, so the bin is added.
# Rows K to M pin the three skips before the write: a read that fails after it printed a value, a non-ASCII value and a
# value with a ?. Each writes nothing. The eighth field is the error the read ends with (win_seed's third argument).
# Row N pins a bin dir already on the Path in forward-slash form (C:/...): it is the same folder, so no second copy.
# Row O pins an empty entry: a value ending in ;; keeps both ; and the bin dir follows them with no extra ;.
winpath_table() {
  while IFS='|' read -r id label sk sd want wk wd se <&3; do
    [ -n "$id" ] || continue
    win_fixture "winpath-row$id"
    win_seed "$sk" "$(win_subst "$sd")" "$se"
    win_install
    win_path_judge "winpath_table row $id: $label" "$want" "$wk" "$(win_subst "$wd")"
    rm -rf "$wr_h"
  done 3<<'ROWS'
A|entry with %VAR% kept literal, bin appended as REG_EXPAND_SZ|REG_EXPAND_SZ|%TEMP%\x;C:\a|write|REG_EXPAND_SZ|%TEMP%\x;C:\a;@BIN@
B|missing value: bin alone as REG_EXPAND_SZ|||write|REG_EXPAND_SZ|@BIN@
C|bin already in the middle: no write|REG_EXPAND_SZ|C:\a;@BIN@;C:\b|none||
D|bin already in upper case: no write|REG_EXPAND_SZ|C:\a;@BINUC@|none||
E|bin with a trailing backslash: no write|REG_EXPAND_SZ|C:\a;@BIN@\|none||
F|bin-old is a sibling, not a match: bin appended|REG_EXPAND_SZ|C:\a;@BIN@-old|write|REG_EXPAND_SZ|C:\a;@BIN@-old;@BIN@
G|trailing ; gives no ;;|REG_EXPAND_SZ|C:\a;|write|REG_EXPAND_SZ|C:\a;@BIN@
H|empty value: bin alone, no leading ;|REG_EXPAND_SZ||write|REG_EXPAND_SZ|@BIN@
I|REG_SZ %USERPROFILE% entry is a literal: bin appended, kind not checked|REG_SZ|%USERPROFILE%\.claude\bin|write|any|%USERPROFILE%\.claude\bin;@BIN@
J|REG_EXPAND_SZ %USERPROFILE% entry is not expanded (pick 1): bin appended|REG_EXPAND_SZ|%USERPROFILE%\.claude\bin|write|REG_EXPAND_SZ|%USERPROFILE%\.claude\bin;@BIN@
K|read prints the value, then fails with another error: no write|REG_EXPAND_SZ|C:\a|none|||Access is denied.
L|a value with a non-ASCII character: no write|REG_EXPAND_SZ|C:\caf@NONASCII@|none|||
M|a value with a question mark: no write|REG_EXPAND_SZ|C:\a?|none|||
N|bin already in forward-slash form: no write|REG_EXPAND_SZ|C:\a;@BINFWD@|none|||
O|an empty entry is kept byte for byte: bin appended after it|REG_EXPAND_SZ|C:\a;;|write|REG_EXPAND_SZ|C:\a;;@BIN@
ROWS
  rm -rf "$work"/winpath-row*
}

# winpath_twice1: a run that writes the PATH and a second run over the same value. The first run must write, so the
# second run's silence is not an empty pass.
winpath_twice1() {
  name="winpath_twice1: a second local install under a Windows uname writes the user PATH no second time"
  win_fixture winpath-twice1
  win_seed REG_EXPAND_SZ 'C:\a'
  win_install; rc1=$wr_rc; out1=$wr_out
  n1=$(win_adds "$wr_bin/calls" | win_count)
  rm -f "$wr_bin/calls"
  win_install; rc2=$wr_rc; out2=$wr_out
  n2=$(win_adds "$wr_bin/calls" | win_count)
  if [ "$rc1" -ne 0 ] || [ "$rc2" -ne 0 ]; then bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ "$n1" -ne 1 ]; then bad "$name" "the first run made $n1 reg.exe adds, want 1, so the second run proves nothing"
  elif [ "$n2" -ne 0 ]; then bad "$name" "the second run made $n2 reg.exe adds, want 0"
  else ok "$name"; fi
  rm -rf "$wr_h"
}

# winpath_override1: CLAUDE_SETTINGS_USER_ENV_KEY (PowerShell form HKCU:\...) moves the write to that key, in reg form.
winpath_override1() {
  name="winpath_override1: with CLAUDE_SETTINGS_USER_ENV_KEY set, the PATH write goes to that key and the HKCU Environment key is never touched"
  win_fixture winpath-override1
  wr_key='HKCU\Software\claude-settings-test-override1'
  wr_envkey='HKCU:\Software\claude-settings-test-override1'
  win_seed REG_EXPAND_SZ 'C:\a'
  win_install
  envtouch=$(awk -F'\t' '$3 == "HKCU\\Environment"' "$wr_bin/calls" 2>/dev/null | head -n 1)
  if [ -n "$envtouch" ]; then bad "$name" "install.sh touched HKCU Environment with the override set: $envtouch"
  else win_path_judge "$name" write REG_EXPAND_SZ "C:\\a;$wr_bin_form"; fi
  rm -rf "$wr_h"
}

# winpath_rc1: the control is a Linux uname, whose install writes the PATH line to ~/.bashrc. The MINGW64 run must
# leave the same ~/.bashrc byte for byte.
winpath_rc1() {
  name="winpath_rc1: under uname MINGW64 a local install writes no PATH line to ~/.bashrc, where uname Linux does"
  win_fixture winpath-rc1-linux
  lun="$work/winpath-rc1-linux-uname"; make_uname_stub "$lun" Linux
  printf '# my bashrc\n' > "$wr_h/.bashrc"
  lout=$(cd "$wr_co" && env -i "$REG_STUB_ENV" PATH="$lun:$PATH" HOME="$wr_h" CLAUDE_CONFIG_DIR="$wr_cfg" SHELL=/usr/bin/bash \
    bash ./install.sh 2>&1 </dev/null); lrc=$?
  lmarks=$(grep -cF "$PATH_MARK" "$wr_h/.bashrc")
  rm -rf "$wr_h"
  win_fixture winpath-rc1-mingw
  printf '# my bashrc\n' > "$wr_h/.bashrc"
  cp "$wr_h/.bashrc" "$work/winpath-rc1-before"
  win_install
  if [ "$lrc" -ne 0 ] || [ "${lmarks:-0}" -ne 1 ]; then
    bad "$name" "control: uname Linux exited $lrc with $lmarks PATH marks in ~/.bashrc, want 0 and 1: $lout"
  elif [ "$wr_rc" -ne 0 ]; then bad "$name" "install.sh under uname MINGW64 exited $wr_rc: $wr_out"
  elif ! cmp -s "$wr_h/.bashrc" "$work/winpath-rc1-before"; then bad "$name" "install.sh under uname MINGW64 changed ~/.bashrc"
  else ok "$name"; fi
  rm -rf "$wr_h" "$work/winpath-rc1-before"
}

# winclean1: a successful local run leaves no .land.cs-new folder under CLAUDE_DIR. The precondition is a shipped
# file that landed through a link, so the land_link path ran.
winclean1() {
  name="winclean1: a successful local run leaves no .land.cs-new folder under CLAUDE_DIR"
  co="$work/winclean1-checkout"
  make_checkout "$co" "# winclean1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf 'agent v1\n' > "$co/agents/sample.md"
  ( cd "$co" && git add -A && git commit -q -m agents )
  h=$(new_home); cfg="$h/.claude-cfg"
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc=$?
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif [ ! -L "$cfg/agents/sample.md" ]; then bad "$name" "precondition: agents/sample.md did not land as a link, so land_link did not run"
  elif [ -e "$cfg/.land.cs-new" ]; then bad "$name" "a .land.cs-new folder remains under CLAUDE_DIR after a successful run"
  else ok "$name"; fi
  rm -rf "$h" "$co"
}

# winclean2: every link into .land.cs-new fails, so the run fails, and the folder must still go. The ln stub
# refuses only the links into .land.cs-new; the precondition is that at least one was refused.
winclean2() {
  name="winclean2: a run whose links into .land.cs-new all fail leaves no .land.cs-new folder under CLAUDE_DIR"
  co="$work/winclean2-checkout"
  make_checkout "$co" "# winclean2 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf 'agent v1\n' > "$co/agents/sample.md"
  ( cd "$co" && git add -A && git commit -q -m agents )
  h=$(new_home); cfg="$h/.claude-cfg"
  fake="$work/winclean2-bin"; make_fake_ln_bin "$fake" '*/.land.cs-new/*'
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$fake:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc=$?
  if [ ! -s "$fake/refused" ]; then bad "$name" "the injected ln failure did not happen: no link into .land.cs-new was refused: $out"
  elif [ -e "$cfg/.land.cs-new" ]; then bad "$name" "a .land.cs-new folder remains under CLAUDE_DIR after a run whose links failed"
  else ok "$name"; fi
  rm -rf "$h" "$co" "$fake"
}

# linkover1: a link at a shipped skill name that points at another folder is replaced by the shipped link. The other
# folder must keep its own entry only: a rename onto a link to a folder moves the new link inside that folder.
linkover1() {
  name="linkover1: a link at a shipped skill name that points at another folder is replaced by the shipped link, and that folder gains nothing"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then skip "$name" "$NO_SYMLINK_REASON"; return; fi
  co="$work/linkover1-checkout"
  make_checkout "$co" "# linkover1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$co/skills/sample-skill"; printf '# sample skill\n' > "$co/skills/sample-skill/SKILL.md"
  ( cd "$co" && git add -A && git commit -q -m skills )
  h=$(new_home); cfg="$h/.claude-cfg"
  elsewhere="$work/linkover1-elsewhere"; mkdir -p "$elsewhere" "$cfg/skills"
  printf 'keep\n' > "$elsewhere/keep.txt"
  ln -sfn "$elsewhere" "$cfg/skills/sample-skill"
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc=$?
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $out"
  elif [ ! -L "$cfg/skills/sample-skill" ]; then bad "$name" "skills/sample-skill is not a link after the run"
  elif [ "$(normalize_path "$(readlink "$cfg/skills/sample-skill")")" != "$(normalize_path "$co/skills/sample-skill")" ]; then
    bad "$name" "skills/sample-skill links to $(readlink "$cfg/skills/sample-skill"), want the checkout's skill"
  elif [ "$(ls -A "$elsewhere")" != keep.txt ]; then bad "$name" "the folder the old link pointed at gained an entry: $(ls -A "$elsewhere" | tr '\n' ' ')"
  else ok "$name"; fi
  rm -rf "$h" "$co" "$elsewhere"
}

# linkfail_exit1: a local run whose link into agents/ fails exits non-zero. The control is the same checkout
# with no injected failure, which exits 0 and lands the agent file, so a non-zero exit is the failed link.
linkfail_exit1() {
  name="linkfail1: a local run whose link into agents/ fails exits non-zero and lands no agents/sample.md"
  co="$work/linkfail1-checkout"
  make_checkout "$co" "# linkfail1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf 'agent v1\n' > "$co/agents/sample.md"

  ctl_h=$(new_home); ctl_cfg="$ctl_h/.claude-cfg"
  ctl_out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$ctl_h" CLAUDE_CONFIG_DIR="$ctl_cfg" bash ./install.sh 2>&1); ctl_rc=$?

  h=$(new_home); cfg="$h/.claude-cfg"
  fake="$work/linkfail1-bin"; make_fake_ln_bin "$fake" '*/agents/*'
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$fake:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc=$?

  if [ "$ctl_rc" -ne 0 ]; then
    bad "$name" "control: the install with no injected failure exited $ctl_rc: $ctl_out"
  elif [ ! -e "$ctl_cfg/agents/sample.md" ]; then
    bad "$name" "control: agents/sample.md did not land with no injected failure, so the fixture cannot show the failure"
  elif [ ! -s "$fake/refused" ]; then
    bad "$name" "the injected ln failure did not happen: the stub refused no link into agents/, so the case proves nothing: $out"
  elif [ -e "$cfg/agents/sample.md" ] || [ -L "$cfg/agents/sample.md" ]; then
    bad "$name" "agents/sample.md landed although its link was refused"
  elif [ "$rc" -eq 0 ]; then
    bad "$name" "a local run exited 0 although its link into agents/ failed: $out"
  else
    ok "$name"
  fi
  rm -rf "$h" "$ctl_h" "$fake"
}

# linkfail_marker1: a local first run whose link fails writes no install marker, so the next local run still
# backs up a person's own file at that name. The marker tells a later run that its real files are its own copies.
linkfail_marker1() {
  name="linkfail-marker1: a local run whose link fails writes no install marker, so the next run backs up a person's own agents/sample.md"
  co="$work/linkfail-marker1-checkout"
  make_checkout "$co" "# linkfail-marker1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf 'agent v1\n' > "$co/agents/sample.md"

  h=$(new_home); cfg="$h/.claude-cfg"
  fake="$work/linkfail-marker1-bin"; make_fake_ln_bin "$fake" '*/agents/*'
  out1=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$fake:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc1=$?

  if [ ! -s "$fake/refused" ]; then
    bad "$name" "the injected ln failure did not happen in run 1, so the case proves nothing: $out1"
  elif [ -e "$cfg/agents/sample.md" ] || [ -L "$cfg/agents/sample.md" ]; then
    bad "$name" "run 1: agents/sample.md landed although its link was refused"
  elif [ -e "$cfg/.claude-settings-installed" ]; then
    bad "$name" "run 1, whose link into agents/ failed, wrote the install marker (exit $rc1)"
  else
    # The person's own file appears at the name between the runs. Run 2 has no injected failure.
    mkdir -p "$cfg/agents"
    printf 'my own notes\n' > "$cfg/agents/sample.md"
    out2=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc2=$?
    bak_got=$(cat "$cfg"/agents/sample.md.bak.* 2>/dev/null)
    if [ "$rc2" -ne 0 ]; then
      bad "$name" "run 2 exited $rc2: $out2"
    elif [ "$bak_got" != "my own notes" ]; then
      bad "$name" "run 2 did not back up the person's own agents/sample.md: $out2"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h" "$fake"
}

# localkeep1: a second local run that finds the owner's folder at a shipped agent's name keeps the folder, exits 0 and
# still lands a new agent as a link. The folder is kept by the run that exits 0, not by a failed landing.
localkeep1() {
  name="localkeep1: a local run that keeps the owner's folder at agents/sample.md exits 0 and still lands the new agents/fresh.md link"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  co="$work/localkeep1-checkout"
  make_checkout "$co" "# localkeep1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf 'agent v1\n' > "$co/agents/sample.md"

  # Run 1 is a good local install. Its marker tells run 2 that a real file at a landed name is the owner's own.
  h=$(new_home); cfg="$h/.claude-cfg"
  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  if [ "$rc1" -ne 0 ] || [ ! -e "$cfg/.claude-settings-installed" ] || [ ! -L "$cfg/agents/sample.md" ]; then
    bad "$name" "scope: run 1 was not a good local install with its marker and agents/sample.md link (exit $rc1): $out1"
    rm -rf "$h"; return
  fi

  # The owner's folder replaces the link at agents/sample.md. main adds agents/fresh.md, which run 2 must land.
  rm -f "$cfg/agents/sample.md"
  mkdir -p "$cfg/agents/sample.md"; printf 'my own notes\n' > "$cfg/agents/sample.md/notes.txt"
  printf 'fresh v1\n' > "$co/agents/fresh.md"
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?

  if [ "$rc2" -ne 0 ]; then
    bad "$name" "run 2 exited $rc2 with the owner's folder kept at agents/sample.md; a kept folder is not a failed link: $out2"
  elif [ "$(cat "$cfg/agents/sample.md/notes.txt" 2>/dev/null)" != "my own notes" ]; then
    bad "$name" "the owner's folder at agents/sample.md was not kept by run 2"
  elif [ ! -L "$cfg/agents/fresh.md" ]; then
    bad "$name" "agents/fresh.md did not land as a link in the run that kept the owner's folder: $out2"
  elif [ "$(normalize_path "$(readlink "$cfg/agents/fresh.md")")" != "$(normalize_path "$co/agents/fresh.md")" ]; then
    bad "$name" "agents/fresh.md links to [$(readlink "$cfg/agents/fresh.md")], want $co/agents/fresh.md"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# retirefail1: a failed landing in agents/ removes no link in agents/ and blocks no retire in skills/. Run 2 has
# main drop skills/gone-skill and add agents/fresh.md, whose link is refused by make_fake_ln_bin's fail pattern. The
# skills link must go, and the run must exit non-zero for the refused agents link.
retirefail1() {
  name="retirefail1: a failed agents link does not block retiring skills/gone-skill, and the run exits non-zero"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  co="$work/retirefail1-checkout"
  retired_checkout "$co" retirefail1
  mkdir -p "$co/skills/gone-skill"; printf 'gone\n' > "$co/skills/gone-skill/SKILL.md"
  printf 'agent v1\n' > "$co/agents/sample.md"
  retired_commit "$co" "ship gone-skill and sample agent"

  h=$(new_home); cfg="$h/.claude-cfg"
  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  if [ "$rc1" -ne 0 ] || [ ! -L "$cfg/skills/gone-skill" ] || ! grep -q '^skills/gone-skill' "$cfg/backups/install-manifest.txt" 2>/dev/null; then
    bad "$name" "scope: run 1 did not land skills/gone-skill as a link and record it in the manifest (exit $rc1): $out1"
    rm -rf "$h"; return
  fi

  # main drops skills/gone-skill (its link now dangles) and adds agents/fresh.md.
  git -C "$co" rm -q -r skills/gone-skill
  printf 'fresh v1\n' > "$co/agents/fresh.md"
  retired_commit "$co" "main drops gone-skill, adds fresh agent"
  fake="$work/retirefail1-bin"; make_fake_ln_bin "$fake" '*/agents/*'
  out2=$(run_local_install "$co" "$h" "$cfg" "$fake"); rc2=$?

  if [ ! -s "$fake/refused" ]; then
    bad "$name" "scope: the injected ln failure did not happen in run 2, so the case proves nothing: $out2"
  elif [ "$rc2" -eq 0 ]; then
    bad "$name" "run 2 exited 0 although its link into agents/ failed: $out2"
  elif [ -e "$cfg/agents/fresh.md" ] || [ -L "$cfg/agents/fresh.md" ]; then
    bad "$name" "agents/fresh.md landed although its link was refused"
  elif [ -e "$cfg/skills/gone-skill" ] || [ -L "$cfg/skills/gone-skill" ]; then
    bad "$name" "the link to skills/gone-skill survived: a failed landing in agents/ blocked the retire in skills/ (run 2 exit $rc2)"
  else
    ok "$name"
  fi
  rm -rf "$h" "$fake"
}

# linkfail_copy1: a local run whose link to hooks/guard.py fails keeps the copy an earlier copy install left there. The
# run exits non-zero, and the file keeps its earlier bytes: a copy goes only once its link is in place.
linkfail_copy1() {
  name="linkfail_copy1: a local run whose link to hooks/guard.py fails keeps the earlier copy's bytes and exits non-zero"
  co="$work/linkfail_copy1-checkout"
  make_checkout "$co" "# linkfail_copy1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf '# guard v1\n' > "$co/hooks/guard.py"
  ( cd "$co" && git add -A && git commit -q -m guard1 )

  # Run 1 is a copy install: a stub ln copies each file, and a good run writes the install marker.
  h=$(new_home); cfg="$h/.claude-cfg"
  copy_bin="$work/linkfail_copy1-copy-bin"; make_fake_ln_bin "$copy_bin"
  out1=$(run_local_install "$co" "$h" "$cfg" "$copy_bin"); rc1=$?
  if [ "$rc1" -ne 0 ] || [ ! -e "$cfg/.claude-settings-installed" ] || [ -L "$cfg/hooks/guard.py" ] \
     || [ "$(cat "$cfg/hooks/guard.py" 2>/dev/null)" != "# guard v1" ]; then
    bad "$name" "scope: run 1 was not a copy install with its marker and a copy of hooks/guard.py (exit $rc1): $out1"
    rm -rf "$h" "$copy_bin"; return
  fi

  # Between the runs main ships guard v2, as a git pull would. Run 2's stub ln refuses the link to hooks/guard.py.
  printf '# guard v2\n' > "$co/hooks/guard.py"
  ( cd "$co" && git add -A && git commit -q -m guard2 )
  fail_bin="$work/linkfail_copy1-fail-bin"; make_fake_ln_bin "$fail_bin" '*/hooks/guard.py'
  out2=$(run_local_install "$co" "$h" "$cfg" "$fail_bin"); rc2=$?

  if [ ! -s "$fail_bin/refused" ]; then
    bad "$name" "scope: the injected ln failure did not happen in run 2, so the case proves nothing: $out2"
  elif [ "$rc2" -eq 0 ]; then
    bad "$name" "run 2 exited 0 although its link to hooks/guard.py failed: $out2"
  elif [ ! -f "$cfg/hooks/guard.py" ] || [ -L "$cfg/hooks/guard.py" ]; then
    bad "$name" "hooks/guard.py was removed before a link was in place: the failed link left no file there"
  elif [ "$(cat "$cfg/hooks/guard.py")" != "# guard v1" ]; then
    bad "$name" "hooks/guard.py changed although its link failed: want the earlier copy, got [$(cat "$cfg/hooks/guard.py")]"
  else
    ok "$name"
  fi
  rm -rf "$h" "$copy_bin" "$fail_bin"
}

# ---- cloud fetch: a clone of the repo at main, refreshed on resume, the tarball only when the clone fails ----
# The GitHub repo is a bare repo built here from this repo's own tarball. Every case's HOME gets a
# .gitconfig from default_home (new_home for a mktemp HOME). A case that clones GitHub sets its own
# with write_redirect. The redirect sends the GitHub URLs to a file:// path (git's insteadOf), and
# protocol.allow refuses every transport but file, so no case reaches the network: a URL the redirect
# misses fails, it does not leak.
make_github_fixture() {
  mkdir -p "$1/src"
  tar -xzf "$work/repo.tar.gz" --strip-components=1 -C "$1/src"
  git init -q -b main "$1/src"
  git -C "$1/src" add -A
  git -C "$1/src" -c user.email=t@example.com -c user.name=t commit -q -m "fixture main"
  git clone -q --bare "$1/src" "$1/bare.git"
}
# Commit one change, named $2, to the fixture's main and push it to the bare repo. With $3 = merge, the
# change is a merge of a two-commit branch named $2, so the history under main is merge-based. With $3 = claudemd,
# the change appends a line to CLAUDE.md, the file a pointer reads back, so a copy left at the old main shows.
advance_github_fixture() {
  if [ "${3:-}" = merge ]; then
    git -C "$1/src" checkout -q -b "side-$2"
    printf 'side %s a\n' "$2" > "$1/src/SIDE-$2-a.txt"
    git -C "$1/src" add -A
    git -C "$1/src" -c user.email=t@example.com -c user.name=t commit -q -m "side $2 a"
    printf 'side %s b\n' "$2" > "$1/src/SIDE-$2-b.txt"
    git -C "$1/src" add -A
    git -C "$1/src" -c user.email=t@example.com -c user.name=t commit -q -m "side $2 b"
    git -C "$1/src" checkout -q main
    git -C "$1/src" -c user.email=t@example.com -c user.name=t merge -q --no-ff -m "merge $2" "side-$2"
    git -C "$1/src" push -q "$1/bare.git" HEAD:refs/heads/main
    return
  fi
  if [ "${3:-}" = claudemd ]; then
    printf 'advance %s\n' "$2" >> "$1/src/CLAUDE.md"; adv_file=CLAUDE.md
  else
    printf 'advance %s\n' "$2" > "$1/src/RESUME.txt"; adv_file=RESUME.txt
  fi
  git -C "$1/src" add "$adv_file"
  git -C "$1/src" -c user.email=t@example.com -c user.name=t commit -q -m "advance $2"
  git -C "$1/src" push -q "$1/bare.git" HEAD:refs/heads/main
}
# Commit a branch, named $2, off main that deletes CLAUDE.md, and push it to the bare repo. Main is unchanged.
branch_without_claude_md() {
  git -C "$1/src" checkout -q -b "$2"
  git -C "$1/src" rm -q CLAUDE.md
  git -C "$1/src" -c user.email=t@example.com -c user.name=t commit -q -m "no CLAUDE.md on $2"
  git -C "$1/src" push -q "$1/bare.git" HEAD:refs/heads/$2
  git -C "$1/src" checkout -q main
}
fixture_sha() { git -C "$1/bare.git" rev-parse refs/heads/main; }
# write_redirect HOME BARE: HOME's .gitconfig sends the GitHub repo, with or without ".git", to BARE, and
# allows only the file transport. Caution: `git remote get-url origin` shows the rewritten path, not the
# GitHub URL. install.sh reads the config value, so a clone of this repo passes its origin check here.
# K3 (not K4) catches an install.sh that reads origin through get-url: its resume never refreshes the clone.
write_redirect() {
  {
    printf '[url "file://%s"]\n' "$2"
    printf '\tinsteadOf = https://github.com/swlshiv/claude-settings.git\n'
    printf '\tinsteadOf = https://github.com/swlshiv/claude-settings\n'
    printf '\tinsteadOf = https://github.com/swlshiv/claude-settings.git\n'
    printf '\tinsteadOf = https://github.com/swlshiv/claude-settings\n'
    printf '[url "file://%s/no-network/"]\n' "$work"
    printf '\tinsteadOf = https://github.com/\n'
    printf '[protocol]\n\tallow = never\n[protocol "file"]\n\tallow = always\n'
  } > "$1/.gitconfig"
}
# default_home DIR: the default HOME. Its GitHub URLs go to a file:// path that is never created, so a
# clone or fetch fails at once instead of reaching github.com.
default_home() { mkdir -p "$1"; write_redirect "$1" "$work/no-such-github.git"; }
# new_home: a fresh temp HOME with the default .gitconfig. Prints its physical path.
new_home() { d=$(mktemp -d "$work/home.XXXXXX"); d=$(realpwd "$d"); default_home "$d"; printf '%s\n' "$d"; }
# The entries a run left under a fake HOME, not counting its default .gitconfig.
home_entries() { find "$1" -mindepth 1 ! -path "$1/.gitconfig" 2>/dev/null; }
# One cloud install, piped as the setup script runs it: HOME $1, a cwd $2 that is no checkout, the curl
# stub folder $3, and the ref $4. Not given or empty means main, the recovery ref, so each case that
# checks clone mechanics names the ref it tests. The default ref (no CLAUDE_SETTINGS_REF) is stable: caseK12.
# Arguments past the fourth are VAR=VALUE pairs for this run; they come last, so they win over the
# defaults. The temp-folder skip is off (the fixtures sit under $work, under TMPDIR where set) unless a VAR=VALUE
# argument sets it. env -i drops TMPDIR unless a case passes it, so the TMPDIR check finds nothing here.
# CLAUDE_SETTINGS_TEMP_ROOTS=$work/no-such-temp-root still turns the skip off: it replaces the fixed roots (/tmp and the like). Sets rc and out. CI_INSTALL_FILE, when set, runs that file by path (bash FILE --cloud), so the
# install's SCRIPT_DIR is the file's own folder; piped, SCRIPT_DIR is empty. The path is a mktemp folder under $work,
# with no space in it, so $ci_run is left unquoted.
cloud_install() {
  ci_home="$1"; ci_cwd="$2"; ci_bin="$3"; ci_ref="${4:-main}"
  [ $# -gt 4 ] && shift 4 || shift $#
  ci_run="bash -s -- --cloud"; ci_in="$INSTALL_SH"
  if [ -n "${CI_INSTALL_FILE:-}" ]; then ci_run="bash $CI_INSTALL_FILE --cloud"; ci_in=/dev/null; fi
  out=$(cd "$ci_cwd" && env -i "$REG_STUB_ENV" PATH="$ci_bin:$PATH" HOME="$ci_home" CLAUDE_CONFIG_DIR="$ci_home/.claude-cfg" \
        CLAUDE_SETTINGS_REF="$ci_ref" GIT_CEILING_DIRECTORIES="$ci_cwd" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
        "$@" $ci_run < "$ci_in" 2>&1)
  rc=$?
}
# The WARN, ERROR and fatal lines of the last install: a failure message names the problem, not the whole log.
install_problems() { printf '%s\n' "$out" | grep -E 'WARN|ERROR|fatal' | head -n 3; }
# record_field FILE KEY: the string KEY of the install record FILE, or "" when FILE is absent or not JSON.
record_field() {
  python3 -I -c 'import json, sys
try:
    print(json.load(open(sys.argv[1], encoding="utf-8"))[sys.argv[2]])
except (OSError, ValueError, KeyError, TypeError):
    pass' "$1" "$2"
}

# ---- caseK1: a fresh cloud install clones the repo at main, sets the marker, and never fetches the tarball ----
caseK1() {
  name="caseK1: a fresh cloud install clones the repo at main, sets the cloudMirror marker, and never fetches the tarball"
  fx="$work/k1-fx"; h="$work/k1-home"; scratch="$work/k1-scratch"; bin="$work/k1-bin"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"; want=$(fixture_sha "$fx")
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"
  co="$h/claude-settings"
  pointer=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$h/.claude-cfg/CLAUDE.md" 2>/dev/null | head -n1)
  case "$pointer" in "~"/*) pointer="$h${pointer#\~}";; esac

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif grep -q 'tar\.gz' "$bin/calls" 2>/dev/null; then
    bad "$name" "install.sh fetched the tarball; the clone path did not run"
  elif [ ! -d "$co/.git" ]; then
    bad "$name" "no clone at $co/.git: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "clone HEAD is $(git -C "$co" rev-parse HEAD), want the fixture main $want"
  elif [ "$(git -C "$co" symbolic-ref -q HEAD)" != refs/heads/main ]; then
    bad "$name" "clone is not on branch main: $(git -C "$co" symbolic-ref -q HEAD)"
  elif [ "$(git -C "$co" config --get remote.origin.url)" != "https://github.com/swlshiv/claude-settings.git" ]; then
    bad "$name" "clone origin is $(git -C "$co" config --get remote.origin.url)"
  elif [ "$(git -C "$co" config --get claude-settings.cloudMirror)" != true ]; then
    bad "$name" "clone has no claude-settings.cloudMirror marker"
  elif [ "$(normalize_path "$pointer")" != "$(normalize_path "$co")" ]; then
    bad "$name" "pointer target [$pointer] != clone [$co]"
  else
    ok "$name"
  fi
}

# ---- caseK2: an old tarball copy (no .git) at the clone path is replaced by a clone at main ----
caseK2() {
  name="caseK2: an old tarball copy with no .git at the clone path is replaced by a clone at main"
  fx="$work/k2-fx"; h="$work/k2-home"; scratch="$work/k2-scratch"; bin="$work/k2-bin"
  co="$h/claude-settings"
  mkdir -p "$co" "$scratch"
  tar -xzf "$work/repo.tar.gz" --strip-components=1 -C "$co"
  printf 'only in the old copy\n' > "$co/OLD-TARBALL-ONLY.txt"
  make_github_fixture "$fx"; want=$(fixture_sha "$fx")
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ ! -d "$co/.git" ]; then
    bad "$name" "the old copy at $co still has no .git: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "clone HEAD is $(git -C "$co" rev-parse HEAD), want the fixture main $want"
  elif [ "$(git -C "$co" symbolic-ref -q HEAD)" != refs/heads/main ]; then
    bad "$name" "clone is not on branch main: $(git -C "$co" symbolic-ref -q HEAD)"
  elif [ "$(git -C "$co" config --get claude-settings.cloudMirror)" != true ]; then
    bad "$name" "clone has no claude-settings.cloudMirror marker"
  elif [ -e "$co/OLD-TARBALL-ONLY.txt" ]; then
    bad "$name" "a file only the old copy had survived, so the copy was patched, not replaced"
  else
    ok "$name"
  fi
}

# ---- caseK3: a cloud install on a marked clone refreshes it in place: HEAD moves to the new main commit ----
caseK3() {
  name="caseK3: a cloud install on a marked clone refreshes it in place: HEAD moves to the new main commit"
  fx="$work/k3-fx"; h="$work/k3-home"; scratch="$work/k3-scratch"; bin="$work/k3-bin"
  co="$h/claude-settings"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"; first=$(fixture_sha "$fx")
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"
  if [ $rc -ne 0 ] || [ "$(git -C "$co" rev-parse HEAD 2>/dev/null)" != "$first" ] \
     || [ "$(git -C "$co" config --get claude-settings.cloudMirror 2>/dev/null)" != true ]; then
    bad "$name" "the first install did not leave a marked clone at $first, so there was nothing to resume: $(install_problems)"
    return
  fi

  # A file inside .git that only a refresh in place keeps: a clone that is replaced loses it.
  : > "$co/.git/caseK3-sentinel"
  advance_github_fixture "$fx" second; want=$(fixture_sha "$fx")
  if [ "$want" = "$first" ]; then
    bad "$name" "setup: the fixture main did not move, so the resume has nothing new to fetch"
    return
  fi
  cloud_install "$h" "$scratch" "$bin"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc on the resume: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "after the resume HEAD is $(git -C "$co" rev-parse HEAD), want the new main $want (the first install was $first)"
  elif [ ! -e "$co/.git/caseK3-sentinel" ]; then
    bad "$name" "the clone was replaced by a new one, not refreshed in place"
  elif [ "$(git -C "$co" symbolic-ref -q HEAD)" != refs/heads/main ]; then
    bad "$name" "after the resume the clone is not on branch main: $(git -C "$co" symbolic-ref -q HEAD)"
  elif [ "$(git -C "$co" config --get claude-settings.cloudMirror)" != true ]; then
    bad "$name" "the resume dropped the cloudMirror marker"
  else
    ok "$name"
  fi
}

# ---- caseK4: an unmarked clone at the clone path is never moved, even when main has a new commit ----
caseK4() {
  name="caseK4: an unmarked clone of the repo on a branch at the clone path stays on its commit when main moves"
  fx="$work/k4-fx"; h="$work/k4-home"; scratch="$work/k4-scratch"; bin="$work/k4-bin"
  co="$h/claude-settings"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"; first=$(fixture_sha "$fx")
  write_redirect "$h" "$fx/bare.git"
  setup_err=$(env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" git clone -q --depth 1 --branch main \
    https://github.com/swlshiv/claude-settings.git "$co" 2>&1)
  if [ "$(git -C "$co" rev-parse HEAD 2>/dev/null)" != "$first" ] \
     || [ "$(git -C "$co" config --get remote.origin.url)" != "https://github.com/swlshiv/claude-settings.git" ]; then
    bad "$name" "setup: no unmarked clone at $first with the GitHub origin: $setup_err"
    return
  fi

  advance_github_fixture "$fx" second
  if [ "$(fixture_sha "$fx")" = "$first" ]; then
    bad "$name" "setup: the fixture main did not move, so the case proves nothing about a new commit"
    return
  fi
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$first" ]; then
    bad "$name" "the unmarked clone moved to $(git -C "$co" rev-parse HEAD), want it kept at $first"
  elif [ -n "$(git -C "$co" config --get claude-settings.cloudMirror)" ]; then
    bad "$name" "install.sh set the cloudMirror marker on a clone it did not make"
  else
    ok "$name"
  fi
}

# ---- caseK5: a clone that fails falls back to the tarball, which lands CLAUDE.md, and leaves no clone or stray entry ----
caseK5() {
  name="caseK5: a clone that fails falls back to the tarball, which lands CLAUDE.md, and leaves no clone or stray entry"
  h="$work/k5-home"; scratch="$work/k5-scratch"; bin="$work/k5-bin"
  co="$h/claude-settings"
  mkdir -p "$h" "$scratch"
  write_redirect "$h" "$work/k5-missing.git"   # this path is never created, so the clone fails
  make_curl_stub "$bin"
  cloud_install "$h" "$scratch" "$bin"
  # The cloud install writes the ~/.claude/bin PATH block to the login shell's rc file: that file is not a stray entry.
  left=$(find "$h" -mindepth 1 -maxdepth 1 ! -name .gitconfig ! -name .claude-cfg ! -name claude-settings ! -name .bashrc ! -name .zshrc | head -n 1)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif ! grep -q 'tar\.gz' "$bin/calls" 2>/dev/null; then
    bad "$name" "install.sh did not fall back to the tarball after the clone failed"
  elif ! cmp -s "$co/CLAUDE.md" "$REPO_ROOT/CLAUDE.md"; then
    bad "$name" "CLAUDE.md at $co is not the repo's CLAUDE.md: the fallback did not land"
  elif [ -e "$co/.git" ]; then
    bad "$name" "the fallback copy has a .git: a clone was left behind"
  elif [ -n "$left" ]; then
    bad "$name" "a stray entry is left under HOME after the failed clone: $left"
  else
    ok "$name"
  fi
}

# ---- caseK6: a .git at the clone path that is not this repo is kept, and the tarball path runs ----
# The GitHub repo is served here, so a clone would succeed. Only the guard on the clone step keeps
# install.sh from making one; without it the clone replaces the foreign checkout and its .git and sentinel go.
caseK6() {
  name="caseK6: a .git at the clone path with another origin is kept, and the tarball path runs"
  fx="$work/k6-fx"; h="$work/k6-home"; scratch="$work/k6-scratch"; bin="$work/k6-bin"; co="$h/claude-settings"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"
  write_redirect "$h" "$fx/bare.git"
  make_checkout "$co" "# K6 other checkout" "https://gitlab.com/someone/else.git"
  printf 'keep me\n' > "$co/K6-SENTINEL.txt"
  make_curl_stub "$bin"
  cloud_install "$h" "$scratch" "$bin"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ ! -d "$co/.git" ]; then
    bad "$name" "the .git at $co was removed"
  elif [ "$(git -C "$co" config --get remote.origin.url)" != "https://gitlab.com/someone/else.git" ]; then
    bad "$name" "the origin of the checkout at $co changed to $(git -C "$co" config --get remote.origin.url)"
  elif [ ! -f "$co/K6-SENTINEL.txt" ]; then
    bad "$name" "the sentinel in the checkout at $co was removed"
  elif ! grep -q 'tar\.gz' "$bin/calls" 2>/dev/null; then
    bad "$name" "install.sh did not run the tarball path"
  else
    ok "$name"
  fi
}

# ---- caseK7: a failed clone leaves an old copy with no .git in place, and the tarball path runs ----
caseK7() {
  name="caseK7: a failed clone leaves an old copy with no .git in place, and the tarball path runs"
  h="$work/k7-home"; scratch="$work/k7-scratch"; bin="$work/k7-bin"; co="$h/claude-settings"
  mkdir -p "$co" "$scratch"
  printf 'only in the old copy\n' > "$co/OLD-COPY-ONLY.txt"
  default_home "$h"   # the clone fails: its redirect points at a path that is never created
  make_curl_stub "$bin"
  cloud_install "$h" "$scratch" "$bin"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif ! grep -q 'tar\.gz' "$bin/calls" 2>/dev/null; then
    bad "$name" "install.sh did not run the tarball path after the clone failed"
  elif [ "$(cat "$co/OLD-COPY-ONLY.txt" 2>/dev/null)" != "only in the old copy" ]; then
    bad "$name" "the old copy's file at $co did not survive"
  elif [ -e "$co/.git" ]; then
    bad "$name" "a clone was swapped in over the old copy"
  else
    ok "$name"
  fi
}

# ---- caseK8: a ref whose tree lacks CLAUDE.md is not swapped in, and an old copy with no .git survives ----
caseK8() {
  name="caseK8: a ref whose tree lacks CLAUDE.md is not swapped in; an old copy with no .git survives"
  fx="$work/k8-fx"; h="$work/k8-home"; scratch="$work/k8-scratch"; bin="$work/k8-bin"; co="$h/claude-settings"
  mkdir -p "$co" "$scratch"
  printf 'old copy sentinel\n' > "$co/OLD-COPY-ONLY.txt"
  make_github_fixture "$fx"
  branch_without_claude_md "$fx" no-claude-md
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin"
  cloud_install "$h" "$scratch" "$bin" no-claude-md

  if [ -e "$co/.git" ]; then
    bad "$name" "the clone of the ref without CLAUDE.md was swapped in over the old copy"
  elif [ "$(cat "$co/OLD-COPY-ONLY.txt" 2>/dev/null)" != "old copy sentinel" ]; then
    bad "$name" "the old copy's file at $co did not survive: $(install_problems)"
  else
    ok "$name"
  fi
}

# ---- caseK9: a marked clone whose main has a commit origin lacks keeps that commit on resume ----
caseK9() {
  name="caseK9: a marked clone with a local main commit that origin lacks keeps it on resume, exit 0"
  fx="$work/k9-fx"; h="$work/k9-home"; scratch="$work/k9-scratch"; bin="$work/k9-bin"; co="$h/claude-settings"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"
  if [ $rc -ne 0 ] || [ "$(git -C "$co" config --get claude-settings.cloudMirror 2>/dev/null)" != true ]; then
    bad "$name" "setup: no marked clone after the first install: $(install_problems)"
    return
  fi

  git -C "$co" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local only"
  local_sha=$(git -C "$co" rev-parse HEAD)
  advance_github_fixture "$fx" second
  cloud_install "$h" "$scratch" "$bin"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc on the resume: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$local_sha" ]; then
    bad "$name" "the resume moved main to $(git -C "$co" rev-parse HEAD) and dropped the local commit $local_sha"
  else
    ok "$name"
  fi
}

# ---- caseK10: a stale clone temp folder older than the run is removed; a newer one is kept ----
caseK10() {
  name="caseK10: a stale claude-settings.clone temp folder is removed by a cloud install; a newer one is kept"
  fx="$work/k10-fx"; h="$work/k10-home"; scratch="$work/k10-scratch"; bin="$work/k10-bin"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  stale="$h/claude-settings.clone.4242"; newer="$h/claude-settings.clone.4343"
  mkdir -p "$stale" "$newer"
  : > "$stale/partial"; : > "$newer/partial"
  touch -t 202001010000 "$stale"; touch -t 209901010000 "$newer"
  cloud_install "$h" "$scratch" "$bin"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ -e "$stale" ]; then
    bad "$name" "the stale temp folder $stale is still there"
  elif [ ! -e "$newer" ]; then
    bad "$name" "the newer temp folder $newer was removed"
  else
    ok "$name"
  fi
}

# ---- caseK11: a resume after upstream merges fetches only the new tip, not the history under it ----
# Both installs run on a merge-based main. The first install is a depth-1 clone, so the resume is the
# only fetch that could pull history. A full-history fetch leaves more than the new tip's commits here.
caseK11() {
  name="caseK11: a resume after upstream merges fetches only the new tip, not the merged history"
  fx="$work/k11-fx"; h="$work/k11-home"; scratch="$work/k11-scratch"; bin="$work/k11-bin"; co="$h/claude-settings"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"
  advance_github_fixture "$fx" m1 merge
  advance_github_fixture "$fx" m2 merge
  advance_github_fixture "$fx" m3 merge
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"
  if [ $rc -ne 0 ] || [ "$(git -C "$co" config --get claude-settings.cloudMirror 2>/dev/null)" != true ]; then
    bad "$name" "setup: no marked clone after the first install: $(install_problems)"
    return
  fi
  if [ "$(git -C "$co" rev-parse --is-shallow-repository)" != true ]; then
    bad "$name" "setup: the first install is not a shallow clone, so the resume proves nothing about depth"
    return
  fi
  if [ "$(git -C "$fx/bare.git" rev-list --merges --count main)" -lt 3 ]; then
    bad "$name" "FIXTURE main has fewer than 3 merges, so the history is not merge-based"
    return
  fi

  advance_github_fixture "$fx" m4 merge
  advance_github_fixture "$fx" m5 merge
  want=$(fixture_sha "$fx")
  cloud_install "$h" "$scratch" "$bin"
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc on the resume: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "after the resume HEAD is $(git -C "$co" rev-parse HEAD), want the new main $want"
  else
    n=$(git -C "$co" rev-list --count HEAD)
    if [ "$n" -gt 2 ]; then
      bad "$name" "the clone holds $n commits reachable from main after the resume: the resume fetched history, not the new tip"
    else
      ok "$name"
    fi
  fi
}

# stable_fixture DIR TAG: a GitHub fixture whose stable branch sits at the first commit, while main moves one commit on.
stable_fixture() {
  make_github_fixture "$1"
  git -C "$1/src" push -q "$1/bare.git" HEAD:refs/heads/stable
  advance_github_fixture "$1" "$2"
}

# default_cloud_install HOME SCRATCH BIN: one cloud install with no CLAUDE_SETTINGS_REF in its environment (env -i
# clears it), so install.sh takes its default ref. Sets rc and out.
default_cloud_install() {
  out=$(cd "$2" && env -i "$REG_STUB_ENV" PATH="$3:$PATH" HOME="$1" CLAUDE_CONFIG_DIR="$1/.claude-cfg" \
        GIT_CEILING_DIRECTORIES="$2" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
        CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
        bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?
}

# advance_stable_fixture DIR TAG: moves the fixture's stable one commit on, from its own tip. main does not move.
advance_stable_fixture() {
  s_tip=$(git -C "$1/bare.git" rev-parse refs/heads/stable)
  git -C "$1/src" checkout -q -b "st-$2" "$s_tip"
  printf 'stable %s\n' "$2" > "$1/src/STABLE-$2.txt"
  git -C "$1/src" add -A
  git -C "$1/src" -c user.email=t@example.com -c user.name=t commit -q -m "stable $2"
  git -C "$1/src" push -q "$1/bare.git" HEAD:refs/heads/stable
  git -C "$1/src" checkout -q main
}

# local_stable_clone CLONE FX: a plain clone of the stable_fixture origin FX, its origin set to GitHub's URL, so
# git reaches FX through the redirect in HOME's .gitconfig. Local main is origin's main; origin/stable is stable.
# It also writes $work/npm-stub (npm_stub_bin): a local install in a case must not reach the registry.
local_stable_clone() {
  git clone -q "$2/bare.git" "$1"
  git -C "$1" remote set-url origin https://github.com/swlshiv/claude-settings.git
  npm_stub_bin "$work/npm-stub"
}

# npm_stub_bin DIR: an npm that does nothing, and an npx that appends its arguments to DIR/npx.calls; both exit 0. A local
# install must not reach the registry, or run a real Playwright install (decision playwright-install-once).
npm_stub_bin() {
  mkdir -p "$1"
  printf '#!/bin/sh\nexit 0\n' > "$1/npm"
  printf '#!/bin/sh\necho "$*" >> "%s/npx.calls"\nexit 0\n' "$1" > "$1/npx"
  chmod +x "$1/npm" "$1/npx"
}

# ---- caseK12: with no CLAUDE_SETTINGS_REF, a fresh cloud install clones the stable branch, not main ----
caseK12() {
  name="caseK12: with no CLAUDE_SETTINGS_REF, a fresh cloud install clones the stable branch, not main"
  fx="$work/k12-fx"; h="$work/k12-home"; scratch="$work/k12-scratch"; bin="$work/k12-bin"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k12
  want=$(git -C "$fx/bare.git" rev-parse refs/heads/stable); main_sha=$(fixture_sha "$fx")
  if [ "$want" = "$main_sha" ]; then
    bad "$name" "FIXTURE stable and main are both $want; the case cannot tell them apart"
    return
  fi
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  default_cloud_install "$h" "$scratch" "$bin"
  co="$h/claude-settings"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ ! -d "$co/.git" ]; then
    bad "$name" "no clone at $co/.git: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "clone HEAD is $(git -C "$co" rev-parse HEAD), want the fixture stable $want (main is $main_sha)"
  else
    ok "$name"
  fi
}

# ---- caseK13: CLAUDE_SETTINGS_REF=main still clones main when stable exists: the recovery path (green control) ----
caseK13() {
  name="caseK13: CLAUDE_SETTINGS_REF=main still clones main when stable exists, the recovery path"
  fx="$work/k13-fx"; h="$work/k13-home"; scratch="$work/k13-scratch"; bin="$work/k13-bin"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k13
  want=$(fixture_sha "$fx"); stable_sha=$(git -C "$fx/bare.git" rev-parse refs/heads/stable)
  if [ "$want" = "$stable_sha" ]; then
    bad "$name" "FIXTURE stable and main are both $want; the case cannot tell them apart"
    return
  fi
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin" main
  co="$h/claude-settings"

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ ! -d "$co/.git" ]; then
    bad "$name" "no clone at $co/.git: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "clone HEAD is $(git -C "$co" rev-parse HEAD), want the fixture main $want, not stable $stable_sha"
  else
    ok "$name"
  fi
}

# ---- caseK14: a default cloud start moves a clone at an older stable to the new stable, and logs "refreshed ... to stable" ----
caseK14() {
  name="caseK14: a default cloud start moves a clone at an older stable to the new stable, and logs 'refreshed ... to stable'"
  fx="$work/k14-fx"; h="$work/k14-home"; scratch="$work/k14-scratch"; bin="$work/k14-bin"; co="$h/claude-settings"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k14
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin" stable
  old=$(git -C "$fx/bare.git" rev-parse refs/heads/stable)
  if [ $rc -ne 0 ] || [ "$(git -C "$co" rev-parse HEAD 2>/dev/null)" != "$old" ]; then
    bad "$name" "setup: the install at stable did not clone the old stable $old: $(install_problems)"
    return
  fi
  advance_stable_fixture "$fx" k14s2
  want=$(git -C "$fx/bare.git" rev-parse refs/heads/stable); main_sha=$(fixture_sha "$fx")
  if [ "$want" = "$old" ]; then
    bad "$name" "FIXTURE stable did not move from $old"
    return
  fi
  default_cloud_install "$h" "$scratch" "$bin"
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc on the default start: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "clone HEAD is $(git -C "$co" rev-parse HEAD), want the new stable $want (old stable $old, main $main_sha)"
  elif ! printf '%s\n' "$out" | grep -q 'refreshed the clone .* to stable$'; then
    bad "$name" "no 'refreshed the clone ... to stable' line in the install output: $(install_problems)"
  else
    ok "$name"
  fi
}

# ---- caseP1: a local install with no pin makes the pin at origin's stable commit, not at local main ----
caseP1() {
  name="caseP1: a local install with no pin makes the pin at origin's stable commit, not at local main"
  fx="$work/p1-fx"; h="$work/p1-home"; co="$work/p1-co"; cfg="$work/p1-cfg"
  mkdir -p "$h"
  stable_fixture "$fx" p1
  stable_sha=$(git -C "$fx/bare.git" rev-parse refs/heads/stable); main_sha=$(fixture_sha "$fx")
  if [ "$stable_sha" = "$main_sha" ]; then
    bad "$name" "FIXTURE stable and main are both $stable_sha; the case cannot tell them apart"
    return
  fi
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$co" "$fx"
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$work/npm-stub:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  pin_head=$(git -C "$co-live" rev-parse HEAD 2>/dev/null)
  if [ "$pin_head" != "$stable_sha" ]; then
    bad "$name" "the pinned checkout is at ${pin_head:-nothing}, want origin's stable $stable_sha, not local main $main_sha (install exit $rc: $(install_problems))"
  else
    ok "$name"
  fi
}

# ---- caseP2: CLAUDE_SETTINGS_REF=main still makes the local pin at local main: the recovery path (green control) ----
caseP2() {
  name="caseP2: CLAUDE_SETTINGS_REF=main still makes the local pin at local main, the recovery path"
  fx="$work/p2-fx"; h="$work/p2-home"; co="$work/p2-co"; cfg="$work/p2-cfg"
  mkdir -p "$h"
  stable_fixture "$fx" p2
  stable_sha=$(git -C "$fx/bare.git" rev-parse refs/heads/stable); main_sha=$(fixture_sha "$fx")
  if [ "$stable_sha" = "$main_sha" ]; then
    bad "$name" "FIXTURE stable and main are both $stable_sha; the case cannot tell them apart"
    return
  fi
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$co" "$fx"
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$work/npm-stub:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" CLAUDE_SETTINGS_REF=main bash ./install.sh 2>&1)
  rc=$?
  pin_head=$(git -C "$co-live" rev-parse HEAD 2>/dev/null)
  if [ "$pin_head" != "$main_sha" ]; then
    bad "$name" "the pinned checkout is at ${pin_head:-nothing}, want local main $main_sha with CLAUDE_SETTINGS_REF=main (install exit $rc: $(install_problems))"
  else
    ok "$name"
  fi
}

# ---- caseP3: a local install refuses a pinned checkout detached at local main, not at origin's stable, and names stable ----
caseP3() {
  name="caseP3: a local install refuses a pinned checkout detached at local main, not at origin's stable, and names stable"
  fx="$work/p3-fx"; h="$work/p3-home"; co="$work/p3-co"; cfg="$work/p3-cfg"
  mkdir -p "$h"
  stable_fixture "$fx" p3
  stable_sha=$(git -C "$fx/bare.git" rev-parse refs/heads/stable); main_sha=$(fixture_sha "$fx")
  if [ "$stable_sha" = "$main_sha" ]; then
    bad "$name" "FIXTURE stable and main are both $stable_sha; the case cannot tell them apart"
    return
  fi
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$co" "$fx"
  if ! git -C "$co" worktree add -q --detach --lock --reason "claude-settings live pin" "$co-live" "$main_sha" 2>/dev/null; then
    bad "$name" "FIXTURE git worktree add of the pin at local main failed"
    return
  fi
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$work/npm-stub:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  if [ "$rc" -eq 0 ]; then
    bad "$name" "install exited 0 with the pin at local main $main_sha, not at origin's stable $stable_sha"
  elif ! printf '%s\n' "$out" | grep -q stable; then
    bad "$name" "the refusal does not name stable (install exit $rc): $(install_problems)"
  else
    ok "$name"
  fi
}

# ---- caseP4: with no origin/stable, a local install pins the clone's local main and says so in one WARN line naming stable ----
# install.sh's pin_commit falls back to the clone's local main when origin holds no stable branch. Local main is made one
# commit ahead of origin's main, so a pin at origin/main would differ from the pin at local main. The fallback must not be
# silent: the case checks for one WARN line that names stable.
caseP4() {
  name="caseP4: with no origin/stable, a local install pins the clone's local main and says so in one WARN line naming stable"
  fx="$work/p4-fx"; h="$work/p4-home"; co="$work/p4-co"; cfg="$work/p4-cfg"
  mkdir -p "$h"
  make_github_fixture "$fx"
  main_sha=$(fixture_sha "$fx")
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$co" "$fx"
  if git -C "$co" rev-parse -q --verify refs/remotes/origin/stable >/dev/null; then
    bad "$name" "FIXTURE origin has a stable branch, so the no-stable fallback is not what runs"
    return
  fi
  git -C "$co" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local only"
  local_main=$(git -C "$co" rev-parse refs/heads/main)
  if [ "$local_main" = "$main_sha" ]; then
    bad "$name" "FIXTURE local main and origin's main are both $main_sha; the case cannot tell them apart"
    return
  fi
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$work/npm-stub:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  pin_head=$(git -C "$co-live" rev-parse HEAD 2>/dev/null)
  warns=$(printf '%s\n' "$out" | grep -c 'WARN.*stable')
  if [ "$pin_head" != "$local_main" ]; then
    bad "$name" "the pinned checkout is at ${pin_head:-nothing}, want local main $local_main, not origin/main $main_sha (install exit $rc: $(install_problems))"
  elif [ "$warns" -ne 1 ]; then
    bad "$name" "the fallback to local main is silent or repeated: want one WARN line naming stable, got $warns (install exit $rc: $(install_problems))"
  else
    ok "$name"
  fi
}

# ---- caseP5: a local install whose origin/stable was pruned pins local main and says so in one WARN line naming stable ----
caseP5() {
  name="caseP5: a local install whose origin/stable was pruned pins the clone's local main and says so in one WARN line naming stable"
  fx="$work/p5-fx"; h="$work/p5-home"; co="$work/p5-co"; cfg="$work/p5-cfg"
  mkdir -p "$h"
  stable_fixture "$fx" p5
  main_sha=$(fixture_sha "$fx")
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$co" "$fx"
  if ! git -C "$co" rev-parse -q --verify refs/remotes/origin/stable >/dev/null; then
    bad "$name" "FIXTURE the clone holds no origin/stable before the prune"
    return
  fi
  git -C "$fx/bare.git" update-ref -d refs/heads/stable
  HOME="$h" git -C "$co" fetch -q --prune origin
  if git -C "$co" rev-parse -q --verify refs/remotes/origin/stable >/dev/null; then
    bad "$name" "FIXTURE the prune left origin/stable in the clone"
    return
  fi
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$work/npm-stub:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1)
  rc=$?
  pin_head=$(git -C "$co-live" rev-parse HEAD 2>/dev/null)
  warns=$(printf '%s\n' "$out" | grep -c 'WARN.*stable')
  if [ "$pin_head" != "$main_sha" ]; then
    bad "$name" "the pinned checkout is at ${pin_head:-nothing}, want local main $main_sha after the prune (install exit $rc: $(install_problems))"
  elif [ "$warns" -ne 1 ]; then
    bad "$name" "the fallback after the prune is silent or repeated: want one WARN line naming stable, got $warns (install exit $rc: $(install_problems))"
  else
    ok "$name"
  fi
}

# ---- caseK15: a cloud install with no stable branch on origin clones main and says so in one WARN line naming stable ----
caseK15() {
  name="caseK15: a cloud install with no stable branch on origin clones main and says so in one WARN line naming stable"
  fx="$work/k15-fx"; h="$work/k15-home"; scratch="$work/k15-scratch"; bin="$work/k15-bin"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"; main_sha=$(fixture_sha "$fx")
  if git -C "$fx/bare.git" rev-parse -q --verify refs/heads/stable >/dev/null; then
    bad "$name" "FIXTURE origin has a stable branch, so the no-stable fallback is not what runs"
    return
  fi
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  default_cloud_install "$h" "$scratch" "$bin"
  co="$h/claude-settings"
  warns=$(printf '%s\n' "$out" | grep -c 'WARN.*stable')
  if [ ! -d "$co/.git" ]; then
    bad "$name" "no clone at $co/.git (install exit $rc: $(install_problems))"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$main_sha" ]; then
    bad "$name" "clone HEAD is $(git -C "$co" rev-parse HEAD), want origin's main $main_sha: no fallback to main"
  elif [ "$warns" -ne 1 ]; then
    bad "$name" "the fallback to main is silent or repeated: want one WARN line naming stable, got $warns (install exit $rc: $(install_problems))"
  else
    ok "$name"
  fi

  # The same claim on a clone that already holds stable: origin deletes stable, and the next install must move the clone to
  # main with one WARN naming stable. This is the refresh path, which the first clone above never takes.
  fx2="$work/k15b-fx"; h2="$work/k15b-home"; scratch2="$work/k15b-scratch"; bin2="$work/k15b-bin"; co2="$h2/claude-settings"
  name2="caseK15 (stable deleted): a clone at stable moves to origin's main on the next install, with one WARN line naming stable"
  mkdir -p "$h2" "$scratch2"
  stable_fixture "$fx2" k15b
  write_redirect "$h2" "$fx2/bare.git"
  make_curl_stub "$bin2" fail-tarball
  default_cloud_install "$h2" "$scratch2" "$bin2"
  if [ $rc -ne 0 ] || [ "$(git -C "$co2" rev-parse HEAD 2>/dev/null)" != "$(git -C "$fx2/bare.git" rev-parse refs/heads/stable)" ]; then
    bad "$name2" "FIXTURE the install at stable did not clone stable: $(install_problems)"
    return
  fi
  git -C "$fx2/bare.git" update-ref -d refs/heads/stable
  advance_github_fixture "$fx2" k15b2 claudemd
  main2=$(fixture_sha "$fx2")
  default_cloud_install "$h2" "$scratch2" "$bin2"
  warns2=$(printf '%s\n' "$out" | grep -v 'fetch roadmap' | grep -c 'WARN.*stable')
  if [ $rc -ne 0 ]; then
    bad "$name2" "install.sh exited $rc: $(install_problems)"
  elif [ "$(git -C "$co2" rev-parse HEAD)" != "$main2" ]; then
    bad "$name2" "clone HEAD is $(git -C "$co2" rev-parse HEAD), want origin's main $main2: the clone kept its old stable"
  elif [ "$warns2" -ne 1 ]; then
    bad "$name2" "want one WARN line naming stable, got $warns2 (install exit $rc: $(install_problems))"
  else
    ok "$name2"
  fi

  # A lane checkout, with stable deleted on origin: the install takes main, one WARN names stable, and the lane branch stays where it
  # is. This is the fallback on the branch arm of the own-checkout block, which the parts above do not run.
  fx3="$work/k15c-fx"; h3="$work/k15c-home"; co3="$work/k15c-checkout"; bin3="$work/k15c-bin"; scratch3="$work/k15c-scratch"
  name3="caseK15 (lane checkout): a checkout on a lane branch, with stable deleted on origin, takes main with one WARN naming stable"
  mkdir -p "$h3" "$scratch3"
  stable_fixture "$fx3" k15c
  write_redirect "$h3" "$fx3/bare.git"
  local_stable_clone "$co3" "$fx3"
  git -C "$co3" checkout -q -b lane
  git -C "$co3" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "lane ahead of main"
  lane3=$(git -C "$co3" rev-parse HEAD)
  git -C "$fx3/bare.git" update-ref -d refs/heads/stable
  main3=$(fixture_sha "$fx3")
  make_curl_stub "$bin3" fail-tarball
  stub_npm "$bin3"
  default_cloud_install "$h3" "$co3" "$bin3"
  warns3=$(printf '%s\n' "$out" | grep -c 'WARN.*origin has no stable branch')
  if [ $rc -ne 0 ]; then
    bad "$name3" "install.sh exited $rc: $(install_problems)"
  elif [ "$(git -C "$co3" symbolic-ref -q --short HEAD)" != lane ] || [ "$(git -C "$co3" rev-parse HEAD)" != "$lane3" ]; then
    bad "$name3" "the lane checkout is now at $(git -C "$co3" rev-parse HEAD), want lane at $lane3: the fallback must not move a lane branch"
  elif [ "$(git -C "$h3/claude-settings-main" rev-parse HEAD 2>/dev/null)" != "$main3" ]; then
    bad "$name3" "the main mirror is not at origin's main $main3: no fallback to main"
  elif [ "$warns3" -ne 1 ]; then
    bad "$name3" "the fallback to main is silent or repeated: want one WARN line naming stable, got $warns3 (install exit $rc: $(install_problems))"
  else
    ok "$name3"
  fi
}

# caseK21: the cloud hook fetches the stable install.sh it baked in at install time. Once origin deletes stable, that curl
# fails. The hook must still print one WARN line that says so, not run silently.
caseK21() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseK21" "jq not found"; return; fi
  name="caseK21: a cloud hook whose baked stable install.sh is gone prints one WARN line, not silence"
  fx="$work/k21-fx"; h="$work/k21-home"; scratch="$work/k21-scratch"; bin="$work/k21-bin"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k21
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  stub_npm "$bin"
  default_cloud_install "$h" "$scratch" "$bin"
  if [ $rc -ne 0 ]; then bad "$name" "FIXTURE the first install exited $rc: $(install_problems)"; return; fi
  hook=$(jq -r '.hooks.SessionStart[]?.hooks[]?.command | select(contains("install.sh"))' "$h/.claude-cfg/settings.json" 2>/dev/null)
  case "$hook" in
    *'/stable/install.sh'*) ;;
    *) bad "$name" "FIXTURE the hook does not fetch the stable install.sh: [$hook]; install said: $(install_problems)"; return ;;
  esac
  git -C "$fx/bare.git" update-ref -d refs/heads/stable
  # The curl stub 404s the stable URL, as GitHub does once the branch is gone, and serves this checkout's install.sh for main.
  hook_bin="$work/k21-hookbin"; mkdir -p "$hook_bin"
  printf '#!/bin/sh\ncase "$*" in\n  *.tar.gz*) exit 1 ;;\n  *stable*) echo "curl: (22) The requested URL returned error: 404" >&2; exit 22 ;;\n  *) cat "%s" ;;\nesac\n' "$INSTALL_SH" > "$hook_bin/curl"
  chmod +x "$hook_bin/curl"
  hout=$(cd "$scratch" && env -i "$REG_STUB_ENV" PATH="$hook_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" \
         GIT_CEILING_DIRECTORIES="$scratch" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
         CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" sh -c "$hook" < /dev/null 2>&1)
  n21=$(printf '%s\n' "$hout" | grep -v 'fetch roadmap' | grep -c WARN)
  if [ "$n21" -ne 1 ]; then
    bad "$name" "the hook printed $n21 WARN lines, want one: $(printf '%s\n' "$hout" | grep -E 'WARN|curl' | head -n 3)"; return
  fi
  ok "$name"

  # The same hook with CLAUDE_SETTINGS_REF=main set: it must fetch main's install.sh, not the stable one it baked in. The stub
  # answers main's URL with a one-line script, so no install runs here; the call log names every URL the hook fetched.
  name2="caseK21 (ref set): the hook with CLAUDE_SETTINGS_REF=main fetches main's install.sh, not the baked stable one"
  calls="$hook_bin/calls"; rm -f "$calls"
  printf '#!/bin/sh\necho "$*" >> "%s"\ncase "$*" in\n  *.tar.gz*) exit 1 ;;\n  *stable*) echo "curl: (22) The requested URL returned error: 404" >&2; exit 22 ;;\n  *main/install.sh*) echo "echo K21-MAIN-SERVED" ;;\n  *) cat "%s" ;;\nesac\n' "$calls" "$INSTALL_SH" > "$hook_bin/curl"
  chmod +x "$hook_bin/curl"
  hout2=$(cd "$scratch" && env -i "$REG_STUB_ENV" PATH="$hook_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" \
         GIT_CEILING_DIRECTORIES="$scratch" CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" \
         CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" CLAUDE_SETTINGS_REF=main sh -c "$hook" < /dev/null 2>&1)
  if grep -q '/stable/' "$calls" 2>/dev/null; then
    bad "$name2" "the hook fetched the baked stable install.sh although CLAUDE_SETTINGS_REF=main is set: $(cat "$calls")"; return
  fi
  if ! grep -q '/main/install.sh' "$calls" 2>/dev/null; then
    bad "$name2" "the hook fetched no main install.sh: [$(cat "$calls" 2>/dev/null)]"; return
  fi
  if ! printf '%s\n' "$hout2" | grep -q 'K21-MAIN-SERVED'; then
    bad "$name2" "the main install.sh the hook fetched did not run: $(printf '%s\n' "$hout2" | head -n 3)"; return
  fi
  ok "$name2"
}

# caseK22: one failed clone of a stable branch that origin has, with no checkout to install from. The failure is not a missing
# branch, so no WARN may say origin has no stable branch. The tarball fallback then lands the install, so the case also checks
# that it did: a run that ends with ERROR has landed nothing.
caseK22() {
  name="caseK22: one failed clone of a stable branch that origin has: no WARN says origin has no stable branch"
  fx="$work/k22-fx"; h="$work/k22-home"; scratch="$work/k22-scratch"; bin="$work/k22-bin"
  k22_flag="$work/k22-flag"; k22_log="$work/k22-git.log"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k22
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin"
  stub_npm "$bin"   # the install's npm ci and npx playwright must not reach the network
  git_shim "$bin" "$k22_log" "case \"\$*\" in *'--branch stable'*) if [ ! -e '$k22_flag' ]; then : > '$k22_flag'; exit 128; fi ;; esac"
  default_cloud_install "$h" "$scratch" "$bin"
  if [ ! -e "$k22_flag" ]; then bad "$name" "FIXTURE the stable clone was never tried, so no failure was injected"; return; fi
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if printf '%s\n' "$out" | grep -q 'ERROR'; then bad "$name" "the run ended with an ERROR, so nothing landed: $(install_problems)"; return; fi
  if [ ! -f "$h/claude-settings/CLAUDE.md" ] || [ ! -f "$h/.claude-cfg/settings.json" ]; then
    bad "$name" "the install did not land: no CLAUDE.md in $h/claude-settings or no settings.json in $h/.claude-cfg ($(install_problems))"; return
  fi
  if printf '%s\n' "$out" | grep -q 'no stable branch'; then
    bad "$name" "a WARN says origin has no stable branch after one failed clone: $(printf '%s\n' "$out" | grep 'no stable branch' | head -n 1)"; return
  fi
  ok "$name"
}

# caseK23: a session branch ahead of main, with no origin/stable record in its checkout, makes no fetch of stable before the
# mirror is cloned. A fetch there is the one the branch's record would need, and the install never reads it.
caseK23() {
  name="caseK23: a session branch ahead of main with no origin/stable record makes no fetch of stable before the mirror is cloned"
  fx="$work/k23-fx"; h="$work/k23-home"; clone="$work/k23-checkout"; bin="$work/k23-bin"; k23_log="$work/k23-git.log"
  mkdir -p "$h"
  stable_fixture "$fx" k23
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$clone" "$fx"
  git -C "$clone" checkout -q -b lane
  git -C "$clone" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "lane ahead of main"
  git -C "$clone" update-ref -d refs/remotes/origin/stable
  if git -C "$clone" rev-parse -q --verify refs/remotes/origin/stable >/dev/null; then bad "$name" "FIXTURE the checkout still has origin/stable"; return; fi
  make_curl_stub "$bin" fail-tarball
  git_shim "$bin" "$k23_log"
  default_cloud_install "$h" "$clone" "$bin"
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ ! -s "$k23_log" ]; then bad "$name" "FIXTURE the git shim logged no calls"; return; fi
  clone_line=$(grep -n ' clone ' "$k23_log" | head -n 1 | cut -d: -f1)
  fetch_line=$(grep -n 'fetch.*refs/heads/stable' "$k23_log" | head -n 1 | cut -d: -f1)
  if [ -n "$fetch_line" ] && { [ -z "$clone_line" ] || [ "$fetch_line" -lt "$clone_line" ]; }; then
    bad "$name" "a fetch of stable ran at git call $fetch_line, before the mirror clone at call ${clone_line:-none}"; return
  fi
  ok "$name"
}

# ---- caseK24-K26: an origin read that fails (ls-remote exits neither 0 nor 2) keeps the checkout it has. The one WARN names the
# failed read. Only a missing stable branch takes main; a failed read never does. The git shim fails only ls-remote of stable, so
# the clone, the fetches and the rest of the install run as on a healthy origin.

caseK24() {
  name="caseK24: a cloud install whose origin read fails keeps its stable clone as it is, with one WARN and no fallback to main"
  fx="$work/k24-fx"; h="$work/k24-home"; scratch="$work/k24-scratch"; bin="$work/k24-bin"; k24_log="$work/k24-git.log"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k24
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  stub_npm "$bin"
  default_cloud_install "$h" "$scratch" "$bin"
  co="$h/claude-settings"
  if [ $rc -ne 0 ] || [ ! -d "$co/.git" ]; then bad "$name" "FIXTURE the first install left no clone at $co (exit $rc: $(install_problems))"; return; fi
  old_stable=$(git -C "$fx/bare.git" rev-parse refs/heads/stable)
  if [ "$(git -C "$co" rev-parse HEAD)" != "$old_stable" ]; then bad "$name" "FIXTURE the first install's clone is at $(git -C "$co" rev-parse HEAD), want stable $old_stable: $(install_problems)"; return; fi
  advance_stable_fixture "$fx" k24b
  git_shim "$bin" "$k24_log" 'case "$*" in *ls-remote*refs/heads/stable*) exit 128 ;; esac'
  default_cloud_install "$h" "$scratch" "$bin"
  if ! grep -q 'ls-remote.*refs/heads/stable' "$k24_log" 2>/dev/null; then bad "$name" "FIXTURE the origin read of stable never ran through the git shim"; return; fi
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$old_stable" ]; then
    bad "$name" "clone HEAD is $(git -C "$co" rev-parse HEAD), want its old stable $old_stable: a failed origin read must keep the clone as it is"; return
  fi
  if printf '%s\n' "$out" | grep -q 'origin has no\|takes main'; then
    bad "$name" "a failed origin read took the fallback to main: $(printf '%s\n' "$out" | grep 'origin has no\|takes main' | head -n 1)"; return
  fi
  n24=$(printf '%s\n' "$out" | grep -v 'fetch roadmap' | grep -c 'could not reach origin')
  if [ "$n24" -ne 1 ]; then bad "$name" "want one WARN that says could not reach origin, got $n24 ($(install_problems))"; return; fi
  ok "$name"
}

# caseK25: the same failed read on a detached checkout at stable, the own-checkout arm of the cloud install.
caseK25() {
  name="caseK25: a cloud install whose origin read fails leaves a detached stable checkout as it is, with one WARN and no fallback to main"
  fx="$work/k25-fx"; h="$work/k25-home"; co="$work/k25-checkout"; bin="$work/k25-bin"; k25_log="$work/k25-git.log"
  mkdir -p "$h"
  stable_fixture "$fx" k25
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$co" "$fx"
  git -C "$co" checkout -q --detach refs/remotes/origin/stable
  old_stable=$(git -C "$co" rev-parse HEAD)
  advance_stable_fixture "$fx" k25b
  make_curl_stub "$bin" fail-tarball
  stub_npm "$bin"
  git_shim "$bin" "$k25_log" 'case "$*" in *ls-remote*refs/heads/stable*) exit 128 ;; esac'
  default_cloud_install "$h" "$co" "$bin"
  if ! grep -q 'ls-remote.*refs/heads/stable' "$k25_log" 2>/dev/null; then bad "$name" "FIXTURE the origin read of stable never ran through the git shim"; return; fi
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if git -C "$co" symbolic-ref -q HEAD >/dev/null; then bad "$name" "the checkout is on a branch now: a failed origin read must leave it detached"; return; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$old_stable" ]; then
    bad "$name" "checkout HEAD is $(git -C "$co" rev-parse HEAD), want its old stable $old_stable: a failed origin read must keep the checkout as it is"; return
  fi
  if printf '%s\n' "$out" | grep -q 'origin has no\|takes main'; then
    bad "$name" "a failed origin read took the fallback to main: $(printf '%s\n' "$out" | grep 'origin has no\|takes main' | head -n 1)"; return
  fi
  n25=$(printf '%s\n' "$out" | grep -v 'fetch roadmap' | grep -c 'could not reach origin')
  if [ "$n25" -ne 1 ]; then bad "$name" "want one WARN that says could not reach origin, got $n25 ($(install_problems))"; return; fi
  ok "$name"
}

# caseK26: the same failed read on a lane branch ahead of main, the branch arm of the own-checkout block.
caseK26() {
  name="caseK26: a cloud install whose origin read fails leaves a lane branch at its own head, with one WARN and no fallback to main"
  fx="$work/k26-fx"; h="$work/k26-home"; co="$work/k26-checkout"; bin="$work/k26-bin"; k26_log="$work/k26-git.log"
  mkdir -p "$h"
  stable_fixture "$fx" k26
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$co" "$fx"
  git -C "$co" checkout -q -b lane
  git -C "$co" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "lane ahead of main"
  lane_head=$(git -C "$co" rev-parse HEAD)
  make_curl_stub "$bin" fail-tarball
  stub_npm "$bin"
  git_shim "$bin" "$k26_log" 'case "$*" in *ls-remote*refs/heads/stable*) exit 128 ;; esac'
  default_cloud_install "$h" "$co" "$bin"
  if ! grep -q 'ls-remote.*refs/heads/stable' "$k26_log" 2>/dev/null; then bad "$name" "FIXTURE the origin read of stable never ran through the git shim"; return; fi
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(git -C "$co" symbolic-ref -q --short HEAD)" != lane ]; then bad "$name" "the checkout left branch lane: it is on [$(git -C "$co" symbolic-ref -q --short HEAD)]"; return; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$lane_head" ]; then
    bad "$name" "lane moved to $(git -C "$co" rev-parse HEAD), want its own head $lane_head: a failed origin read must not move it"; return
  fi
  if printf '%s\n' "$out" | grep -q 'origin has no\|takes main'; then
    bad "$name" "a failed origin read took the fallback to main: $(printf '%s\n' "$out" | grep 'origin has no\|takes main' | head -n 1)"; return
  fi
  n26=$(printf '%s\n' "$out" | grep -v 'fetch roadmap' | grep -c 'could not reach origin')
  if [ "$n26" -ne 1 ]; then bad "$name" "want one WARN that says could not reach origin, got $n26 ($(install_problems))"; return; fi
  ok "$name"
}

# roadmap_fixture DIR TAG: commits one change, named TAG, on a branch off the fixture's main and pushes it as the fixture's
# roadmap branch. Main does not move. The install's roadmap fetch brings this branch into refs/remotes/origin/roadmap.
roadmap_fixture() {
  git -C "$1/src" checkout -q -b "rm-$2"
  printf 'roadmap %s\n' "$2" > "$1/src/ROADMAP-$2.txt"
  git -C "$1/src" add -A
  git -C "$1/src" -c user.email=t@example.com -c user.name=t commit -q -m "roadmap $2"
  git -C "$1/src" push -q "$1/bare.git" HEAD:refs/heads/roadmap
  git -C "$1/src" checkout -q main
}
# make_git_log_stub BIN LOG: a git in BIN that appends its arguments to LOG, then runs the real git. Every git call the install
# makes through PATH passes through it, so a case counts the fetches of a run by their arguments.
make_git_log_stub() {
  mkdir -p "$1"
  mgl_git=$(command -v git)
  cat > "$1/git" <<EOF
#!/bin/sh
printf '%s\n' "\$*" >> "$2"
exec "$mgl_git" "\$@"
EOF
  chmod +x "$1/git"
}
# fetches_of LOG REF: the number of fetch calls in LOG whose arguments name REF (0 when LOG is absent).
fetches_of() { fo_n=$(grep -c " fetch .*$2" "$1" 2>/dev/null); printf '%s\n' "${fo_n:-0}"; }

# ---- caseK16: a cloud refresh fetches origin's roadmap branch once, beside the stable fetch, into refs/remotes/origin/roadmap ----
caseK16() {
  name="caseK16: a cloud refresh fetches origin's roadmap branch once, beside the stable fetch, into refs/remotes/origin/roadmap"
  fx="$work/k16-fx"; h="$work/k16-home"; scratch="$work/k16-scratch"; bin="$work/k16-bin"; co="$h/claude-settings"; log="$work/k16-git.log"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k16
  roadmap_fixture "$fx" k16
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  make_git_log_stub "$bin" "$log"
  cloud_install "$h" "$scratch" "$bin" stable
  if [ $rc -ne 0 ] || [ ! -d "$co/.git" ]; then
    bad "$name" "setup: the fresh install failed (exit $rc): $(install_problems)"
    return
  fi
  # The empty state: no roadmap ref before the refresh, whatever the fresh install made.
  git -C "$co" update-ref -d refs/remotes/origin/roadmap 2>/dev/null || :
  advance_stable_fixture "$fx" k16s2
  rf_want=$(git -C "$fx/bare.git" rev-parse refs/heads/roadmap)
  : > "$log"
  cloud_install "$h" "$scratch" "$bin" stable
  rf_stable=$(fetches_of "$log" stable); rf_road=$(fetches_of "$log" roadmap)
  rf_now=$(git -C "$co" rev-parse -q --verify refs/remotes/origin/roadmap 2>/dev/null)
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc on the refresh: $(install_problems)"
  elif [ "$rf_stable" -lt 1 ]; then
    bad "$name" "scope: the refresh made no stable fetch, so the roadmap fetch cannot be judged beside it"
  elif [ "$rf_road" -ne 1 ]; then
    bad "$name" "the refresh made $rf_road roadmap fetch(es), want one"
  elif [ "$rf_now" != "$rf_want" ]; then
    bad "$name" "refs/remotes/origin/roadmap is ${rf_now:-absent}, want origin's roadmap $rf_want"
  else
    ok "$name"
  fi
}

# ---- caseK17: a refresh whose roadmap fetch fails exits 0, keeps the old roadmap ref, and logs one WARN line naming roadmap ----
caseK17() {
  name="caseK17: a refresh whose roadmap fetch fails exits 0, keeps the old roadmap ref, and logs one WARN line naming roadmap"
  fx="$work/k17-fx"; h="$work/k17-home"; scratch="$work/k17-scratch"; bin="$work/k17-bin"; co="$h/claude-settings"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k17
  roadmap_fixture "$fx" k17
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin" stable
  if [ $rc -ne 0 ] || [ ! -d "$co/.git" ]; then
    bad "$name" "setup: the fresh install failed (exit $rc): $(install_problems)"
    return
  fi
  # The old ref is a commit the checkout holds. Origin's roadmap branch is then removed, so the refresh's fetch is refused.
  rf_old=$(git -C "$co" rev-parse HEAD)
  git -C "$co" update-ref refs/remotes/origin/roadmap "$rf_old"
  git -C "$fx/bare.git" update-ref -d refs/heads/roadmap
  cloud_install "$h" "$scratch" "$bin" stable
  rf_warns=$(printf '%s\n' "$out" | grep -c 'WARN.*roadmap')
  rf_now=$(git -C "$co" rev-parse -q --verify refs/remotes/origin/roadmap 2>/dev/null)
  if [ $rc -ne 0 ]; then
    bad "$name" "a failed roadmap fetch failed the install: exit $rc: $(install_problems)"
  elif [ "$rf_warns" -ne 1 ]; then
    bad "$name" "want one WARN line naming roadmap, got $rf_warns: $(install_problems)"
  elif [ "$rf_now" != "$rf_old" ]; then
    bad "$name" "the failed fetch left refs/remotes/origin/roadmap at ${rf_now:-absent}, want the old $rf_old kept"
  else
    ok "$name"
  fi
}

# ---- caseK18: a cloud start in a session's own detached checkout fetches origin's roadmap once, beside the stable fetch ----
caseK18() {
  name="caseK18: a cloud start in a session's own detached checkout fetches origin's roadmap once, beside the stable fetch"
  fx="$work/k18-fx"; h="$work/k18-home"; scratch="$work/k18-scratch"; bin="$work/k18-bin"; co="$work/k18-co"; log="$work/k18-git.log"
  mkdir -p "$h" "$scratch"
  stable_fixture "$fx" k18
  roadmap_fixture "$fx" k18
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  make_git_log_stub "$bin" "$log"
  # A session's own checkout: a clone, origin the GitHub URL, detached at origin's stable, as a cloud session starts it.
  git clone -q "$fx/bare.git" "$co"
  git -C "$co" config remote.origin.url https://github.com/swlshiv/claude-settings.git
  git -C "$co" checkout -q --detach "$(git -C "$fx/bare.git" rev-parse refs/heads/stable)"
  git -C "$co" update-ref -d refs/remotes/origin/roadmap 2>/dev/null || :
  rf_want=$(git -C "$fx/bare.git" rev-parse refs/heads/roadmap)
  cloud_install "$h" "$co" "$bin" stable
  rf_stable=$(fetches_of "$log" stable); rf_road=$(fetches_of "$log" roadmap)
  rf_now=$(git -C "$co" rev-parse -q --verify refs/remotes/origin/roadmap 2>/dev/null)
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc in the checkout: $(install_problems)"
  elif [ "$rf_stable" -lt 1 ]; then
    bad "$name" "scope: the start made no stable fetch, so the roadmap fetch cannot be judged beside it"
  elif [ "$rf_road" -ne 1 ]; then
    bad "$name" "the start made $rf_road roadmap fetch(es) in the checkout, want one"
  elif [ "$rf_now" != "$rf_want" ]; then
    bad "$name" "refs/remotes/origin/roadmap in the checkout is ${rf_now:-absent}, want origin's roadmap $rf_want"
  else
    ok "$name"
  fi
}

# ---- caseK19: a local install never fetches origin's roadmap branch, and makes no refs/remotes/origin/roadmap ----
caseK19() {
  name="caseK19: a local install never fetches origin's roadmap branch, and makes no refs/remotes/origin/roadmap"
  fx="$work/k19-fx"; h="$work/k19-home"; co="$work/k19-co"; cfg="$work/k19-cfg"; bin="$work/k19-bin"; log="$work/k19-git.log"
  mkdir -p "$h" "$bin"
  stable_fixture "$fx" k19
  roadmap_fixture "$fx" k19
  write_redirect "$h" "$fx/bare.git"
  local_stable_clone "$co" "$fx"
  # The clone of origin fetched every branch, roadmap included. Remove that ref, so only the install can make it.
  git -C "$co" update-ref -d refs/remotes/origin/roadmap 2>/dev/null || :
  make_git_log_stub "$bin" "$log"
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$bin:$work/npm-stub:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc=$?
  rf_road=$(fetches_of "$log" roadmap)
  rf_now=$(git -C "$co" rev-parse -q --verify refs/remotes/origin/roadmap 2>/dev/null)
  if [ ! -s "$log" ]; then
    bad "$name" "scope: the local install ran no git call, so the roadmap check proves nothing (exit $rc: $(install_problems))"
  elif [ "$rf_road" -ne 0 ]; then
    bad "$name" "the local install made $rf_road roadmap fetch(es), want none"
  elif [ -n "$rf_now" ]; then
    bad "$name" "the local install made refs/remotes/origin/roadmap at $rf_now"
  else
    ok "$name"
  fi
}

# ---- caseR1: a cloud install writes the install record: ref, sha, source and installer ----
# hooks/stale_install.py reads this record each turn. With CLAUDE_SETTINGS_REF=main it names main. With a
# non-default ref it names that branch, whose tip differs from main's (the fixture moves main on), so a sha
# taken from the wrong ref fails the second leg.
# r1_check NAME LEG HOME FX REF: the install that just ran (rc, out) left a record that names REF, REF's tip in FX,
# a folder for source and a file for installer. Calls bad() and returns 1 at the first miss.
r1_check() {
  r1_rec="$3/.claude-cfg/.claude-settings-install.json"
  if [ "$rc" -ne 0 ]; then bad "$1" "$2: install.sh exited $rc: $(install_problems)"; return 1; fi
  if [ ! -f "$r1_rec" ]; then bad "$1" "$2: no install record at $r1_rec"; return 1; fi
  r1_ref=$(record_field "$r1_rec" ref)
  if [ "$r1_ref" != "$5" ]; then bad "$1" "$2: record ref is [$r1_ref], want [$5]"; return 1; fi
  r1_want=$(git -C "$4/bare.git" rev-parse "refs/heads/$5")
  r1_sha=$(record_field "$r1_rec" sha)
  if [ "$r1_sha" != "$r1_want" ]; then bad "$1" "$2: record sha is [$r1_sha], want the $5 tip [$r1_want]"; return 1; fi
  r1_src=$(record_field "$r1_rec" source)
  if [ ! -d "$r1_src" ]; then bad "$1" "$2: record source [$r1_src] is not a folder"; return 1; fi
  r1_inst=$(record_field "$r1_rec" installer)
  if [ "$r1_inst" != "$r1_src/install.sh" ]; then bad "$1" "$2: record installer [$r1_inst] is not install.sh under [$r1_src]"; return 1; fi
  if [ ! -f "$r1_inst" ]; then bad "$1" "$2: record installer [$r1_inst] is not a file"; return 1; fi
  return 0
}
caseR1() {
  name="caseR1: a cloud install writes the install record (ref, sha, source, installer), with CLAUDE_SETTINGS_REF=main and set to stable"
  fx="$work/r1-fx"; bin="$work/r1-bin"
  make_github_fixture "$fx"
  git -C "$fx/src" checkout -q -b stable
  printf 'stable only\n' > "$fx/src/STABLE-ONLY.txt"
  git -C "$fx/src" add -A
  git -C "$fx/src" -c user.email=t@example.com -c user.name=t commit -q -m "stable only"
  git -C "$fx/src" push -q "$fx/bare.git" HEAD:refs/heads/stable
  git -C "$fx/src" checkout -q main
  advance_github_fixture "$fx" m2
  make_curl_stub "$bin" fail-tarball
  if [ "$(fixture_sha "$fx")" = "$(git -C "$fx/bare.git" rev-parse refs/heads/stable)" ]; then
    bad "$name" "scope: stable and main have the same tip, so a sha from the wrong ref would pass"
    return
  fi
  h="$work/r1-main-home"; scratch="$work/r1-main-scratch"; mkdir -p "$h" "$scratch"
  write_redirect "$h" "$fx/bare.git"
  cloud_install "$h" "$scratch" "$bin" main
  r1_check "$name" main "$h" "$fx" main || return
  h="$work/r1-set-home"; scratch="$work/r1-set-scratch"; mkdir -p "$h" "$scratch"
  write_redirect "$h" "$fx/bare.git"
  cloud_install "$h" "$scratch" "$bin" stable
  r1_check "$name" stable "$h" "$fx" stable || return
  ok "$name"
}

# ---- caseR2: a mirror that keeps its local commit on main: the record names that commit, the one the files came from ----
# The clone holds a commit on main that origin lacks, and origin moves on. The refresh fetches origin's tip but keeps the
# clone at its local commit, so the install's files come from that commit. The record must name the commit the files came
# from, the clone's HEAD, not origin's newer tip. Scope checks run first, so a red names the record and nothing else.
caseR2() {
  name="caseR2: a cloud install whose mirror keeps a local commit on main records the mirror's HEAD, not origin's tip"
  fx="$work/r2-fx"; h="$work/r2-home"; scratch="$work/r2-scratch"; bin="$work/r2-bin"
  co="$h/claude-settings"; r2_rec="$h/.claude-cfg/.claude-settings-install.json"
  mkdir -p "$h" "$scratch"
  make_github_fixture "$fx"
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"
  if [ $rc -ne 0 ] || [ "$(git -C "$co" config --get claude-settings.cloudMirror 2>/dev/null)" != true ]; then
    bad "$name" "setup: the first install did not leave a marked clone at $co: $(install_problems)"
    return
  fi
  git -C "$co" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local commit origin lacks"
  r2_local=$(git -C "$co" rev-parse HEAD)
  advance_github_fixture "$fx" second
  r2_tip=$(fixture_sha "$fx")
  cloud_install "$h" "$scratch" "$bin"

  r2_src=$(record_field "$r2_rec" source)
  r2_sha=$(record_field "$r2_rec" sha)
  r2_head=$(git -C "$co" rev-parse HEAD 2>/dev/null)
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ "$(realpwd "$r2_src")" != "$(realpwd "$co")" ]; then
    bad "$name" "scope: the record's source is [$r2_src], not the mirror [$co]"
  elif [ "$r2_head" != "$r2_local" ]; then
    bad "$name" "scope: the mirror moved to [$r2_head] off its local commit [$r2_local], so the refresh did not keep it"
  elif [ "$r2_tip" = "$r2_local" ]; then
    bad "$name" "scope: origin's tip is the mirror's HEAD, so the record cannot tell them apart"
  elif [ "$r2_sha" != "$r2_head" ]; then
    bad "$name" "record sha is [$r2_sha], want the mirror's HEAD [$r2_head], the commit the installed files came from"
  else
    ok "$name"
  fi
}


# ---- caseR3, caseR4, caseR5: a cloud install whose landing fails writes no install record and does not exit 0 quietly ----
# r345_check NAME REC: the install that just ran (rc, out) left no record at REC, and it either exited non-zero or said it
# will retry. Calls bad() and returns 1 at the first miss. The record gate reads INSTALL_FAILED, and land_failed sets
# INSTALL_FAILED too (cloud and local alike), so a run whose landing failed exits 1 and writes no record.
r345_check() {
  if [ -f "$2" ]; then bad "$1" "a landing failed, yet the install wrote the record at the tip (exit $rc): the record gate reads INSTALL_FAILED, and land_failed sets it too"; return 1; fi
  if [ "$rc" -eq 0 ] && ! printf '%s\n' "$out" | grep -qi 'will retry'; then bad "$1" "a landing failed, yet the install exited 0 with no record and no retry line (install problems: $(install_problems))"; return 1; fi
  return 0
}
# caseR3: a landed folder that cannot be made. Every folder install.sh lands ships files, so a failed mkdir there also fails
# the copy into it, and put_file sets INSTALL_FAILED: that run exits 1 and writes no record, so the real folders cannot go red
# here. This case adds one landed folder with no files, zz-empty, to the fixture's landed-dirs.txt and puts a file where that
# folder must be. The mkdir is then the only failure.
caseR3() {
  name="caseR3: a cloud install whose landed folder cannot be made writes no install record and does not exit 0 quietly"
  fx="$work/r3-fx"; h="$work/r3-home"; scratch="$work/r3-scratch"; bin="$work/r3-bin"
  mkdir -p "$h/.claude-cfg" "$scratch"
  make_github_fixture "$fx"
  printf '\nzz-empty\n' >> "$fx/src/landed-dirs.txt"
  git -C "$fx/src" add -A
  git -C "$fx/src" -c user.email=t@example.com -c user.name=t commit -q -m "landed folder with no files"
  git -C "$fx/src" push -q "$fx/bare.git" HEAD:refs/heads/main
  printf 'a file where the folder must be\n' > "$h/.claude-cfg/zz-empty"
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"
  if [ ! -f "$h/.claude-cfg/agents/builder.md" ]; then
    bad "$name" "scope: the agents folder did not land (install exit $rc: $(install_problems)), so the run did not reach the case"
    return
  fi
  if [ ! -f "$h/.claude-cfg/zz-empty" ]; then
    bad "$name" "scope: the file where zz-empty must be was replaced, so its mkdir did not fail"
    return
  fi
  r345_check "$name" "$h/.claude-cfg/.claude-settings-install.json" || return
  ok "$name"
}
# caseR4: a folder of the owner's sits where a shipped file lands. land_dir does not call land_failed on a keep: it records
# the folder in FAILED_SUBS, so a local run exits 0. The cloud keep is in stage_dir, which calls land_failed, so the record
# gate sees it. No copy fails, so the run lands everything else.
caseR4() {
  name="caseR4: a cloud install that keeps the owner's folder at a shipped file's name writes no install record and does not exit 0 quietly"
  fx="$work/r4-fx"; h="$work/r4-home"; scratch="$work/r4-scratch"; bin="$work/r4-bin"
  mkdir -p "$h/.claude-cfg/agents/builder.md" "$scratch"
  printf 'my notes\n' > "$h/.claude-cfg/agents/builder.md/notes.txt"
  make_github_fixture "$fx"
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  cloud_install "$h" "$scratch" "$bin"
  if ! printf '%s\n' "$out" | grep -q 'a folder of yours sits where the file agents/builder.md lands'; then
    bad "$name" "scope: the install did not keep the owner's folder at agents/builder.md (install exit $rc: $(install_problems))"
    return
  fi
  r345_check "$name" "$h/.claude-cfg/.claude-settings-install.json" || return
  ok "$name"
}
# caseR5: the skills copy fails after rm -rf. The install runs with a stand-in `cp` first on its PATH. It fails the copy of the
# r5-deep skill folder while a flag file exists and runs the real cp otherwise, so the failure does not depend on a path
# length, a file mode or the user, and it is the same on macOS and Linux. The first install copies r5-deep whole and writes its
# record. The fixture then adds a file to r5-deep. The second install's tree hash matches the copy it recorded, so it removes
# the copy (rm -rf) and the stand-in fails the copy. The first run's record is removed, so the second run's record is the only
# one that can exist.
caseR5() {
  name="caseR5: a cloud install whose skills copy fails after rm -rf writes no install record and does not exit 0 quietly"
  fx="$work/r5-fx"; h="$work/r5-home"; scratch="$work/r5-scratch"; bin="$work/r5-bin"
  r5_flag="$work/r5-cp-fails"; r5_log="$work/r5-cp-calls.log"
  mkdir -p "$h" "$scratch"
  r5_cfg="$h/.claude-cfg"
  r5_rec="$r5_cfg/.claude-settings-install.json"
  make_github_fixture "$fx"
  mkdir -p "$fx/src/skills/r5-deep"
  printf 'a skill with one file\n' > "$fx/src/skills/r5-deep/SKILL.md"
  git -C "$fx/src" add -A
  git -C "$fx/src" -c user.email=t@example.com -c user.name=t commit -q -m "skill for the copy case"
  git -C "$fx/src" push -q "$fx/bare.git" HEAD:refs/heads/main
  write_redirect "$h" "$fx/bare.git"
  make_curl_stub "$bin" fail-tarball
  r5_realcp=$(command -v cp)
  printf '#!/bin/sh\nfor a in "$@"; do\n  case "$a" in\n    */skills/r5-deep) if [ -f "%s" ]; then echo "cp $*" >> "%s"; exit 1; fi ;;\n  esac\ndone\nexec "%s" "$@"\n' "$r5_flag" "$r5_log" "$r5_realcp" > "$bin/cp"
  chmod +x "$bin/cp"
  cloud_install "$h" "$scratch" "$bin"
  if [ "$rc" -ne 0 ] || [ ! -f "$r5_cfg/skills/r5-deep/SKILL.md" ] || [ ! -f "$r5_rec" ]; then
    bad "$name" "setup: the first install did not copy r5-deep and write its record (install exit $rc: $(install_problems))"
    return
  fi
  rm -f "$r5_rec"
  printf 'more\n' > "$fx/src/skills/r5-deep/EXTRA.md"
  git -C "$fx/src" add -A
  git -C "$fx/src" -c user.email=t@example.com -c user.name=t commit -q -m "second file in the skill"
  git -C "$fx/src" push -q "$fx/bare.git" HEAD:refs/heads/main
  : > "$r5_flag"
  cloud_install "$h" "$scratch" "$bin"
  if [ ! -f "$r5_cfg/agents/builder.md" ]; then
    bad "$name" "scope: the agents folder did not land on the second run (install exit $rc: $(install_problems)), so the run did not reach the case"
    return
  fi
  if [ ! -s "$r5_log" ]; then
    bad "$name" "scope: the stand-in cp was never asked for the r5-deep copy on the second run, so no copy failed"
    return
  fi
  if [ -n "$(find "$r5_cfg/backups/skills" -name 'r5-deep*' 2>/dev/null)" ]; then
    bad "$name" "scope: the second run backed the old copy up instead of removing it, so the rm -rf did not run"
    return
  fi
  if [ ! -f "$h/claude-settings/skills/r5-deep/EXTRA.md" ]; then
    bad "$name" "scope: the clone has no second file, so an absent copy proves nothing (install problems: $(install_problems))"
    return
  fi
  if [ -e "$r5_cfg/skills/r5-deep/EXTRA.md" ]; then
    bad "$name" "scope: the second file was copied, so the skills copy did not fail"
    return
  fi
  r345_check "$name" "$r5_rec" || return
  ok "$name"
}

# ---- caseL: the merge allow rules come from the source checkout, and the log says what was written ----
# The log names `merge allow rules`, not `merge --confirm allow rules`: the file holds the role rules as well as the confirm rules.
# allow_case NAME HAS [SETTINGS]: a session's own checkout at $work/NAME-co with settings.json `{}`. HAS=1 adds this repo's
# merge/cloud_allow.json; HAS=0 is a checkout on a commit from before the rules landed. SETTINGS=repo puts this repo's
# settings.json in the checkout instead of `{}`, so the install carries the repo's own permissions too. Then one piped
# cloud install from inside it. Sets h, co, rc and out.
allow_case() {
  h=$(new_home); co="$work/$1-co"
  make_checkout "$co" "# $1 content"
  if [ "$2" = 1 ] || [ "${3:-}" = repo ]; then
    if [ "$2" = 1 ]; then mkdir -p "$co/merge"; cp "$REPO_ROOT/merge/cloud_allow.json" "$co/merge/cloud_allow.json"; fi
    if [ "${3:-}" = repo ]; then cp "$REPO_ROOT/settings.json" "$co/settings.json"; fi
    git -C "$co" add -A; git -C "$co" -c user.email=t@example.com -c user.name=t commit -q -m rules
  fi
  allow_install
}
# One piped cloud install from inside $co, with HOME $h. Sets rc and out.
allow_install() {
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" \
        CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
        CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" CLAUDE_SETTINGS_REF=main bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  rc=$?
}
# Every allow rule in the written settings.json, sorted. In caseL1 and caseL2 the source settings.json is `{}`, so all of them were added.
written_allow() { jq -r '.permissions.allow[]?' "$h/.claude-cfg/settings.json" 2>/dev/null | sort; }
want_allow() { jq -r '.permissions.allow[]' "$REPO_ROOT/merge/cloud_allow.json" | sort; }
settings_lines() { printf '%s\n' "$out" | grep settings.json; }

caseL1() {
  name="caseL1: a checkout without merge/cloud_allow.json gets no merge allow rules and a WARNING, never a claim of rules"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  allow_case l1 0
  sha=$(git -C "$co" rev-parse --short HEAD)
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ -n "$(written_allow)" ]; then
    bad "$name" "allow rules were written with no rules file: $(written_allow | tr '\n' ' ')"
  elif printf '%s\n' "$out" | grep -q "allow rules from\|merge/cloud_allow.json rules)"; then
    bad "$name" "the log claims rules that were not written: $(settings_lines)"
  elif ! printf '%s\n' "$out" | grep -q "WARNING: wrote .* with no merge allow rules: $co at $sha has no rules in merge/cloud_allow.json"; then
    bad "$name" "no WARNING names the checkout and its commit: $(settings_lines)"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

caseL2() {
  name="caseL2: a checkout with merge/cloud_allow.json adds exactly its rules, and the log names the count and the commit"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  allow_case l2 1
  sha=$(git -C "$co" rev-parse --short HEAD)
  count=$(want_allow | wc -l | tr -d ' ')
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ "$(written_allow)" != "$(want_allow)" ]; then
    bad "$name" "allow rules [$(written_allow | tr '\n' ' ')] != the file's [$(want_allow | tr '\n' ' ')]"
  elif ! printf '%s\n' "$out" | grep -qF "+ $count merge allow rules from $co at $sha)"; then
    bad "$name" "the log does not name the count, the checkout and its commit: $(settings_lines)"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

caseL3() {
  name="caseL3: when jq cannot build settings.json, the log claims no write"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  h=$(new_home); co="$work/l3-co"
  make_checkout "$co" "# l3 content"
  printf '{ not json\n' > "$co/settings.json"
  git -C "$co" -c user.email=t@example.com -c user.name=t commit -q -am broken
  allow_install
  if printf '%s\n' "$out" | grep -q "^claude-settings: wrote $h/.claude-cfg/settings.json"; then
    bad "$name" "the log claims a write that jq refused: $(settings_lines)"
  elif ! printf '%s\n' "$out" | grep -q "WARNING: could not write $h/.claude-cfg/settings.json"; then
    bad "$name" "no WARNING names the failed write: $(settings_lines)"
  elif [ -e "$h/.claude-cfg/settings.json.tmp" ]; then
    bad "$name" "the partial settings.json.tmp was left behind"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# caseL4: the owner's remote tools go in settings.json by exact name. The cloud install copies that file, so the
# case reads the written copy. The server-level form would allow every remote tool, so it must not appear.
caseL4() {
  name="caseL4: a cloud install of this repo writes the remote add_repo, archive_session and delete_trigger tools and Cloudflare execute as exact allow names, never a server-level form"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  allow_case l4 1 repo
  missing=""
  for tool in mcp__claude-code-remote__add_repo mcp__claude-code-remote__archive_session mcp__claude-code-remote__delete_trigger mcp__Cloudflare__execute; do
    written_allow | grep -qxF "$tool" || missing="$missing $tool"
  done
  server=$(written_allow | grep -E '^mcp__(claude-code-remote|Cloudflare)(__\*)?$')
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ -n "$missing" ]; then
    bad "$name" "allow rules lack these exact names:$missing; written: $(written_allow | tr '\n' ' ')"
  elif [ -n "$server" ]; then
    bad "$name" "the server-level form is allowed: $server"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# ---- caseM: a cloud install moves a clean, detached session checkout to main, and only that one ----------------
# move_fixture NAME [stale]: a GitHub fixture whose main went: the repo, then commit OLD without merge/cloud_allow.json,
# then the file back. A session's own checkout at $work/NAME-co (unmarked, origin the GitHub URL) sits detached at
# OLD, as a cloud session left on its creation commit. HOME $h sends GitHub to the fixture. Sets fx, h, co, old, want.
# stale: OLD also holds a stale CLAUDE.md and a stale hooks/session_start.sh, so a checkout on OLD differs from main in
# its settings, its hook and its CLAUDE.md. Main is the repo's own tree either way: the rules, CLAUDE.md and the hook come
# back from the copy of the repo this run already made.
move_fixture() {
  fx="$work/$1-fx"; h="$work/$1-home"; co="$work/$1-co"
  mkdir -p "$h"
  make_github_fixture "$fx"
  gc() { git -C "$fx/src" -c user.email=t@example.com -c user.name=t "$@"; }
  cp "$fx/src/merge/cloud_allow.json" "$work/$1-rules.json"
  gc rm -q merge/cloud_allow.json
  if [ "${2:-}" = stale ]; then
    printf '# stale CLAUDE.md on an old merged branch\n' > "$fx/src/CLAUDE.md"
    printf '# stale hook on an old merged branch\n' > "$fx/src/hooks/session_start.sh"
  fi
  gc add -A; gc commit -q -m "before the rules"
  old=$(git -C "$fx/src" rev-parse HEAD)
  cp "$work/$1-rules.json" "$fx/src/merge/cloud_allow.json"
  cp "$work/tarsrc/claude-settings-main/CLAUDE.md" "$fx/src/CLAUDE.md"
  cp "$work/tarsrc/claude-settings-main/hooks/session_start.sh" "$fx/src/hooks/session_start.sh"
  gc add -A; gc commit -q -m "the rules"
  git -C "$fx/src" push -q "$fx/bare.git" HEAD:refs/heads/main
  want=$(fixture_sha "$fx")
  git clone -q "$fx/bare.git" "$co"
  git -C "$co" config remote.origin.url https://github.com/swlshiv/claude-settings.git
  git -C "$co" checkout -q --detach "$old"
  write_redirect "$h" "$fx/bare.git"
}
# move_install [file]: one cloud install in $co. With "file", the checkout's own install.sh runs by path, so the install
# takes the checkout as its folder, as test_action.py runs it. Without it, install.sh is piped, as a cloud setup runs it.
# MOVE_REF, when set in the caller's environment, is the ref the install is told to follow; it defaults to main.
move_install() {
  if [ "${1:-}" = file ]; then
    out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" \
          CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
          CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" GIT_CEILING_DIRECTORIES="$work" CLAUDE_SETTINGS_REF=${MOVE_REF:-main} \
          bash "$co/install.sh" --cloud 2>&1)
  else
    out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$h/.claude-cfg" \
          CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" \
          CLAUDE_SETTINGS_SEARCH_ROOTS="$work/no-such-root" GIT_CEILING_DIRECTORIES="$work" \
          CLAUDE_SETTINGS_REF=${MOVE_REF:-main} bash -s -- --cloud < "$INSTALL_SH" 2>&1)
  fi
  rc=$?
}
# move_install_shimmed DIR LOG [SNIPPET]: a git shim in DIR (git_shim, with SNIPPET), then one cloud install with DIR first on PATH.
# Sets out and rc, as move_install does. PATH is put back after the install.
move_install_shimmed() {
  git_shim "$1" "$2" "${3:-}"
  shim_path_was=$PATH
  PATH="$1:$PATH"; export PATH
  move_install
  PATH=$shim_path_was; export PATH
}
# The merge-tool allow rules, counted by their home shim. One filter, so the installed file and main's settings.json count alike.
MERGE_RULE_COUNT_JQ='[.permissions.allow[]? | select(startswith("Bash(~/.claude/bin/merge"))] | length'
merge_rule_count() { jq "$MERGE_RULE_COUNT_JQ" "$h/.claude-cfg/settings.json" 2>/dev/null; }
# The count install must write, read from the fixture's main (move_fixture set fx): main's settings.json carries its read-only merge
# rules, and install adds merge/cloud_allow.json's rules after them. The repo's rules are the ones test_cloud_allow.py's RepoMergeRules pins.
want_repo_merge_count() { git -C "$fx/src" show HEAD:settings.json | jq "$MERGE_RULE_COUNT_JQ"; }
want_cloud_count() { git -C "$fx/src" show HEAD:merge/cloud_allow.json | jq '.permissions.allow | length'; }
want_cloud_merge_count() { git -C "$fx/src" show HEAD:merge/cloud_allow.json | jq "$MERGE_RULE_COUNT_JQ"; }
want_merge_count() { wmc_r=$(want_repo_merge_count); wmc_c=$(want_cloud_merge_count); echo $(( ${wmc_r:-0} + ${wmc_c:-0} )); }

# The count is main's merge-prefixed rules plus the rules file's merge-prefixed rules, so a tier added to the rules file needs no
# edit here. The rules file itself must hold rules: an empty file would otherwise pass as 0 = 0.
caseM1() {
  name="caseM1: a clean, detached checkout on an old main commit moves to main and gets the merge allow rules"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  move_fixture m1
  move_install
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$want" ] || git -C "$co" symbolic-ref -q HEAD >/dev/null; then
    bad "$name" "the checkout is not detached at main [$want]: $(git -C "$co" rev-parse HEAD) $(install_problems)"
  elif ! [ "$(want_cloud_count)" -gt 0 ]; then
    bad "$name" "main's merge/cloud_allow.json in the fixture has no allow rules, so the count proves nothing"
  elif [ "$(merge_rule_count)" != "$(want_merge_count)" ]; then
    bad "$name" "settings.json has $(merge_rule_count) merge allow rules, not $(want_merge_count): main's $(want_repo_merge_count) read-only merge rules plus its $(want_cloud_merge_count) merge-prefixed rules from merge/cloud_allow.json"
  elif [ "$(git -C "$co" rev-parse --is-shallow-repository)" != false ]; then
    bad "$name" "the fetch made the checkout shallow"
  else
    ok "$name"
  fi
}

# caseM2: a detached checkout with an uncommitted change. The install takes main's files, and the checkout stays at its
# commit with its change exactly as it was. The log wording for the dirty checkout is not asserted here.
caseM2() {
  name="caseM2: a detached checkout with uncommitted changes: the install takes main's files, the checkout and its change stay"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  move_fixture m2 stale
  if ! msg=$(stale_fixture_ok); then bad "$name" "FIXTURE $msg"; return; fi
  printf 'local edit\n' >> "$co/README.md"
  m2_status=$(git -C "$co" status --porcelain)
  m2_diff=$(git -C "$co" diff HEAD)
  if [ -z "$m2_status" ]; then bad "$name" "FIXTURE the local edit did not make the checkout dirty"; return; fi
  move_install
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  mm=$(main_mismatch "$want" "$h/.claude-cfg" "$h")
  if [ -n "$mm" ]; then bad "$name" "$mm; the install's source is [$(installed_src "$h/.claude-cfg" "$h")], the checkout is [$co]"; return; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$old" ] || [ "$(git -C "$co" status --porcelain)" != "$m2_status" ] \
     || [ "$(git -C "$co" diff HEAD)" != "$m2_diff" ]; then
    bad "$name" "the dirty checkout was moved or its change changed"; return
  fi
  ok "$name"
}

# caseM2s: a clean detached checkout whose status read fails is not moved. A checkout whose status cannot be read is not known
# to be clean, so the move does not happen. The shim fails only the install's status calls; the fixture's own checks ran before
# it.
caseM2s() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseM2s" "jq not found"; return; fi
  name="caseM2 (status fails): a clean detached checkout whose status read fails is not moved"
  move_fixture m2s stale
  if ! msg=$(stale_fixture_ok); then bad "$name" "FIXTURE $msg"; return; fi
  if [ -n "$(git -C "$co" status --porcelain)" ]; then bad "$name" "FIXTURE the checkout is not clean before the install"; return; fi
  move_install_shimmed "$work/m2s-shim" "$work/m2s-git.log" 'case "$*" in *status*) exit 128 ;; esac'
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$old" ]; then
    bad "$name" "the checkout moved from [$old] to [$(git -C "$co" rev-parse HEAD)] although its status read failed"; return
  fi
  ok "$name"
}

# caseM2i: an ignored file on a path main tracks. git status hides an ignored file and checkout overwrites it, so a move would
# replace its content without a trace. The file keeps its content, and one WARN names it.
caseM2i() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseM2i" "jq not found"; return; fi
  name="caseM2 (ignored file): an ignored file on a path main tracks keeps its content, and a WARN names it"
  move_fixture m2i stale
  if ! msg=$(stale_fixture_ok); then bad "$name" "FIXTURE $msg"; return; fi
  mkdir -p "$co/merge"
  printf 'mine\n' > "$co/merge/cloud_allow.json"
  printf 'merge/cloud_allow.json\n' >> "$(git -C "$co" rev-parse --absolute-git-dir)/info/exclude"
  if [ -n "$(git -C "$co" status --porcelain)" ]; then bad "$name" "FIXTURE the ignored file shows in git status"; return; fi
  move_install
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(cat "$co/merge/cloud_allow.json")" != mine ]; then
    bad "$name" "the ignored file was overwritten: it now holds [$(cat "$co/merge/cloud_allow.json")]"; return
  fi
  if ! printf '%s\n' "$out" | grep -q 'WARN.*merge/cloud_allow.json'; then
    bad "$name" "no WARN names the ignored file: $(install_problems)"; return
  fi
  ok "$name"
}

# caseM21: an ignored file where a move adds a folder of the same name. git would remove the file to make the folder, so the
# path is a clash as an exact one is. The move is refused: the file keeps its content, the checkout stays where it was, and one
# WARN names the file, as caseM2i does for an ignored file on an exact path.
caseM21() {
  name="caseM21: an ignored file where a move adds a folder of the same name: the move is refused, the file keeps its content, a WARN names it"
  move_fixture m21
  mkdir -p "$fx/src/probe"
  printf 'added under probe\n' > "$fx/src/probe/x"
  git -C "$fx/src" add probe/x
  git -C "$fx/src" -c user.email=t@example.com -c user.name=t commit -q -m "add probe/x"
  git -C "$fx/src" push -q "$fx/bare.git" HEAD:refs/heads/main
  printf 'mine\n' > "$co/probe"
  printf 'probe\n' >> "$co/.git/info/exclude"
  if [ -n "$(git -C "$co" status --porcelain)" ]; then bad "$name" "FIXTURE the ignored file shows in git status"; return; fi
  move_install
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ -d "$co/probe" ]; then bad "$name" "removed: probe is now a folder"; return; fi
  if [ ! -e "$co/probe" ]; then bad "$name" "the ignored file probe is gone"; return; fi
  if [ "$(cat "$co/probe")" != mine ]; then bad "$name" "overwritten: probe holds [$(cat "$co/probe")]"; return; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$old" ]; then
    bad "$name" "the checkout moved from [$old] to [$(git -C "$co" rev-parse HEAD)] over an ignored file"; return
  fi
  if ! printf '%s\n' "$out" | grep -q 'WARN.*probe\([^/]\|$\)'; then
    bad "$name" "no WARN names the ignored file probe: $(install_problems)"; return
  fi
  ok "$name"
}

caseM3() {
  name="caseM3: a checkout on a branch stays on it, with a WARN"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  move_fixture m3
  git -C "$co" checkout -q -b lane
  move_install
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ "$(git -C "$co" symbolic-ref --short HEAD 2>/dev/null)" != lane ] || [ "$(git -C "$co" rev-parse HEAD)" != "$old" ]; then
    bad "$name" "the branch checkout was moved"
  elif ! printf '%s\n' "$out" | grep -q "WARN: the checkout $co is on branch lane; left as is"; then
    bad "$name" "no WARN names the branch: $(install_problems)"
  else
    ok "$name"
  fi
}

caseM4() {
  name="caseM4: a clean, detached checkout at a commit main does not hold stays, so the commit is not lost"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  move_fixture m4
  git -C "$co" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local only"
  mine=$(git -C "$co" rev-parse HEAD)
  move_install
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $(install_problems)"
  elif [ "$(git -C "$co" rev-parse HEAD)" != "$mine" ]; then
    bad "$name" "the checkout left a commit main does not hold"
  elif ! printf '%s\n' "$out" | grep -q "WARN: the checkout $co is at .* a commit main does not hold; left as is"; then
    bad "$name" "no WARN names the unheld commit: $(install_problems)"
  else
    ok "$name"
  fi
}

# ---- caseM5-M7: a cloud install takes main's files, whatever branch or change the session checkout holds ----------
# The defect: the own-checkout block leaves a checkout on a branch, or a dirty one, or at a commit main lacks, and the
# install takes settings.json, hooks and CLAUDE.md from that checkout. move_fixture NAME stale makes the checkout's commit
# and main differ in all three, so a red case shows the source the install took. Each case first checks the fixture's
# facts with stale_fixture_ok, so a fixture fault never reads as an install result.

# stale_fixture_ok: prints the first fact of a stale fixture that does not hold, and returns 1. Uses fx, old and want.
stale_fixture_ok() {
  if [ "$(git -C "$fx/bare.git" rev-parse "$old:CLAUDE.md")" = "$(git -C "$fx/bare.git" rev-parse "$want:CLAUDE.md")" ]; then
    printf 'old and main hold the same CLAUDE.md'; return 1
  fi
  if [ "$(git -C "$fx/bare.git" rev-parse "$old:hooks/session_start.sh")" = "$(git -C "$fx/bare.git" rev-parse "$want:hooks/session_start.sh")" ]; then
    printf 'old and main hold the same hooks/session_start.sh'; return 1
  fi
  if git -C "$fx/bare.git" cat-file -e "$old:merge/cloud_allow.json" 2>/dev/null; then
    printf 'old holds merge/cloud_allow.json'; return 1
  fi
  if ! git -C "$fx/bare.git" merge-base --is-ancestor "$old" "$want"; then
    printf 'old is not an ancestor of main'; return 1
  fi
  if [ "$(want_merge_count)" -le 0 ]; then printf 'main has no merge allow rules'; return 1; fi
  return 0
}

# installed_src CFG HOME: the source the CLAUDE.md pointer in CFG names, with ~/ expanded. Empty when there is no pointer.
installed_src() {
  ist_p=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$1/CLAUDE.md" 2>/dev/null | head -n1)
  case "$ist_p" in "~"/*) ist_p="$2${ist_p#\~}";; esac
  printf '%s\n' "$ist_p"
}

# main_allow WANT: the allow rules a cloud install of commit WANT writes, sorted: its settings.json rules, then merge/cloud_allow.json's.
main_allow() {
  { git -C "$fx/bare.git" show "$1:settings.json" | jq -r '.permissions.allow[]?'
    git -C "$fx/bare.git" show "$1:merge/cloud_allow.json" | jq -r '.permissions.allow[]?'; } | sort
}

# main_mismatch WANT CFG HOME: prints the first installed file that differs from origin/main at WANT, or nothing. The
# settings and the hook are read from CFG. CLAUDE.md is read through the pointer, so the check holds for any source the
# install picks (the checkout, a worktree or a mirror). Files are compared by blob sha, never by a copy.
main_mismatch() {
  if [ "$(jq -r '.permissions.allow[]?' "$2/settings.json" 2>/dev/null | sort)" != "$(main_allow "$1")" ]; then
    printf 'settings.json allow rules differ from origin/main (merge rules %s, origin/main %s)' "$(merge_rule_count)" "$(want_merge_count)"; return 0
  fi
  if [ "$(git hash-object "$2/hooks/session_start.sh" 2>/dev/null)" != "$(git -C "$fx/bare.git" rev-parse "$1:hooks/session_start.sh")" ]; then
    printf 'hooks/session_start.sh differs from origin/main'; return 0
  fi
  mm_src=$(installed_src "$2" "$3")
  if [ -z "$mm_src" ] || [ ! -f "$mm_src/CLAUDE.md" ]; then
    printf 'the CLAUDE.md pointer names no file [%s]' "$mm_src"; return 0
  fi
  if [ "$(git hash-object "$mm_src/CLAUDE.md")" != "$(git -C "$fx/bare.git" rev-parse "$1:CLAUDE.md")" ]; then
    printf 'CLAUDE.md differs from origin/main, read through the pointer to [%s]' "$mm_src"; return 0
  fi
}

# caseM5: a checkout on an old merged branch whose head main holds, clean.
caseM5() {
  name="caseM5: a checkout on an old merged branch whose head main holds, clean: the install takes main's files"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  move_fixture m5 stale
  if ! msg=$(stale_fixture_ok); then bad "$name" "FIXTURE $msg"; return; fi
  git -C "$co" checkout -q -b old-merged
  if [ "$(git -C "$co" symbolic-ref --short HEAD)" != old-merged ] || [ -n "$(git -C "$co" status --porcelain)" ]; then
    bad "$name" "FIXTURE the checkout is not a clean branch at old"; return
  fi
  move_install
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  mm=$(main_mismatch "$want" "$h/.claude-cfg" "$h")
  if [ -n "$mm" ]; then bad "$name" "$mm; the install's source is [$(installed_src "$h/.claude-cfg" "$h")], the checkout is [$co]"; return; fi
  ok "$name"
}

# caseM6: a checkout on a branch with an unmerged commit and an uncommitted change. The install takes main's files, and
# the checkout keeps its branch, head and change exactly.
caseM6() {
  name="caseM6: a checkout on a branch with unmerged commits and a change: the install takes main's files, the checkout keeps them"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  move_fixture m6 stale
  if ! msg=$(stale_fixture_ok); then bad "$name" "FIXTURE $msg"; return; fi
  git -C "$co" checkout -q -b lane
  printf 'lane work\n' > "$co/lane.txt"
  git -C "$co" add lane.txt
  git -C "$co" -c user.email=t@example.com -c user.name=t commit -q -m "lane work"
  printf 'local edit\n' >> "$co/README.md"
  lane_head=$(git -C "$co" rev-parse HEAD)
  lane_status=$(git -C "$co" status --porcelain)
  lane_diff=$(git -C "$co" diff HEAD)
  if [ "$(git -C "$co" symbolic-ref --short HEAD)" != lane ] || [ -z "$lane_status" ] \
     || git -C "$co" merge-base --is-ancestor "$lane_head" refs/remotes/origin/main; then
    bad "$name" "FIXTURE the checkout is not a dirty branch with an unmerged commit"; return
  fi
  move_install
  if [ $rc -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  mm=$(main_mismatch "$want" "$h/.claude-cfg" "$h")
  if [ -n "$mm" ]; then bad "$name" "$mm; the install's source is [$(installed_src "$h/.claude-cfg" "$h")], the checkout is [$co]"; return; fi
  if [ "$(git -C "$co" symbolic-ref --short HEAD 2>/dev/null)" != lane ] || [ "$(git -C "$co" rev-parse HEAD)" != "$lane_head" ] \
     || [ "$(git -C "$co" status --porcelain)" != "$lane_status" ] || [ "$(git -C "$co" diff HEAD)" != "$lane_diff" ]; then
    bad "$name" "the checkout's branch, head or change was moved or lost"; return
  fi
  ok "$name"
}

# caseM7: control. A clean, detached checkout at a commit main holds moves to origin/main and installs from it.
# m7_run FORM: a clean, detached checkout at old, the same fixture for both forms. FORM main: the install follows main. FORM
# nostable: the install takes its default ref, stable, and origin has no stable branch, so the move falls back to main.
# Prints the first failure and returns 1. Runs in a subshell, so MOVE_REF stays local to it.
m7_run() {
  move_fixture "m7$1" stale
  if ! msg=$(stale_fixture_ok); then printf 'FIXTURE %s' "$msg"; return 1; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$old" ] || git -C "$co" symbolic-ref -q HEAD >/dev/null \
     || [ -n "$(git -C "$co" status --porcelain)" ]; then
    printf 'FIXTURE the checkout is not a clean detached checkout at old'; return 1
  fi
  if [ "$1" = nostable ]; then
    if git -C "$fx/bare.git" rev-parse -q --verify refs/heads/stable >/dev/null; then printf 'FIXTURE origin has a stable branch'; return 1; fi
    MOVE_REF=stable
  fi
  move_install
  if [ $rc -ne 0 ]; then printf 'install.sh exited %s: %s' "$rc" "$(install_problems)"; return 1; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$want" ] || git -C "$co" symbolic-ref -q HEAD >/dev/null; then
    printf 'the checkout is not detached at origin/main [%s]: %s' "$want" "$(git -C "$co" rev-parse HEAD)"; return 1
  fi
  mm=$(main_mismatch "$want" "$h/.claude-cfg" "$h")
  if [ -n "$mm" ]; then printf '%s' "$mm"; return 1; fi
  return 0
}

caseM7() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseM7" "jq not found"; return; fi
  name="caseM7: control: a clean, detached checkout at a commit main holds moves to origin/main and installs its files"
  if msg=$(m7_run main); then ok "$name"; else bad "$name" "$msg"; fi
  name="caseM7 (no stable): a clean, detached checkout at a commit main holds moves to origin/main when origin has no stable branch, and installs its files"
  if msg=$(m7_run nostable); then ok "$name"; else bad "$name" "$msg"; fi
}

# m8_check LABEL: after the install named LABEL, the mirror is at main ($want), refreshed in place (the sentinel survives),
# the install's source is the mirror, the installed files match main, and the checkout keeps its branch and head. Prints the
# first failure and returns 1. Reads mirror, want, co_head and co_branch from caseM8.
m8_check() {
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$want" ] || [ "$(git -C "$mirror" config --get claude-settings.mirrorSha)" != "$want" ]; then
    printf '%s: the mirror is at %s, want main %s' "$1" "$(git -C "$mirror" rev-parse HEAD)" "$want"; return 1
  fi
  if [ ! -e "$mirror/.git/caseM8-sentinel" ]; then printf '%s: the mirror was cloned again, not refreshed in place' "$1"; return 1; fi
  if [ "$(normalize_path "$(installed_src "$h/.claude-cfg" "$h")")" != "$(normalize_path "$mirror")" ]; then
    printf '%s: the install source is [%s], want the mirror [%s]' "$1" "$(installed_src "$h/.claude-cfg" "$h")" "$mirror"; return 1
  fi
  mm=$(main_mismatch "$want" "$h/.claude-cfg" "$h")
  if [ -n "$mm" ]; then printf '%s: %s' "$1" "$mm"; return 1; fi
  if [ "$(git -C "$co" symbolic-ref -q HEAD)" != "$co_branch" ] || [ "$(git -C "$co" rev-parse HEAD)" != "$co_head" ]; then
    printf '%s: the checkout branch or head was moved' "$1"; return 1
  fi
  return 0
}

# caseM8: later cloud installs in the same HOME, after origin/main gains a commit, take the mirror by two routes, and the mirror
# refreshes in place each time. The second install finds the mirror through the pointer the first one wrote, so its refresh
# runs from the pointer candidate (install.sh, the top mirror_refresh "$SRC"). The third install is pointed back at the
# checkout, so it reaches the mirror through the checkout fallback in use_main_mirror, the refresh the second install never
# runs. The checkout stays on its branch throughout. CLAUDE.md is the file each new commit changes, so a mirror left at an
# old commit fails m8_check.
caseM8() {
  name="caseM8: later cloud installs in the same HOME, after origin/main gains commits: the mirror refreshes in place by the pointer route and by the checkout fallback, and the installed files match it"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_first_install m8; then bad "$name" "FIXTURE $fix_why"; return; fi
  first=$want
  # A file inside the mirror's .git that only an in-place refresh keeps: a mirror that is cloned again loses it.
  : > "$mirror/.git/caseM8-sentinel"

  # The second install: main gains a commit, and the pointer the first install wrote names the mirror.
  advance_github_fixture "$fx" second claudemd; want=$(fixture_sha "$fx")
  if [ "$want" = "$first" ]; then bad "$name" "FIXTURE main did not move, so the second install has nothing new to take"; return; fi
  move_install
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc on the second install: $(install_problems)"; return; fi
  if ! msg=$(m8_check "the second install (pointer route)"); then bad "$name" "$msg"; return; fi

  # The third install: main gains another commit, and the pointer is set back to the checkout, so the install
  # takes the checkout as its candidate, leaves it on its branch, and refreshes the mirror through use_main_mirror.
  advance_github_fixture "$fx" third claudemd; want=$(fixture_sha "$fx")
  seed_pointer "$h/.claude-cfg" "$co"
  move_install
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc on the third install: $(install_problems)"; return; fi
  if ! msg=$(m8_check "the third install (checkout fallback route)"); then bad "$name" "$msg"; return; fi
  ok "$name"
}

# caseM9: no mirror can be made on a first start, because the origin redirect names a repo that is not there. The install
# falls back to the checkout, with exactly one WARN that names the fallback, and the checkout is left as it was.
caseM9() {
  name="caseM9: no mirror on a first start: the install falls back to the checkout with one WARN naming it, and the checkout is untouched"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  move_fixture m9 stale
  if ! msg=$(stale_fixture_ok); then bad "$name" "FIXTURE $msg"; return; fi
  git -C "$co" checkout -q -b lane
  printf 'lane work\n' > "$co/lane.txt"
  git -C "$co" add lane.txt
  git -C "$co" -c user.email=t@example.com -c user.name=t commit -q -m "lane work"
  printf 'local edit\n' >> "$co/README.md"
  lane_head=$(git -C "$co" rev-parse HEAD)
  lane_status=$(git -C "$co" status --porcelain)
  lane_diff=$(git -C "$co" diff HEAD)
  if [ "$(git -C "$co" symbolic-ref --short HEAD)" != lane ] || [ -z "$lane_status" ]; then
    bad "$name" "FIXTURE the checkout is not a dirty branch"; return
  fi
  write_redirect "$h" "$work/m9-no-such-repo.git"
  move_install
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  n_fallback=$(printf '%s\n' "$out" | grep -c 'WARN: no mirror of')
  fallback=$(printf '%s\n' "$out" | grep 'WARN: no mirror of')
  if [ "$n_fallback" -ne 1 ]; then bad "$name" "want one WARN naming the fallback, got $n_fallback: $(install_problems)"; return; fi
  case "$fallback" in *"$co"*) ;; *) bad "$name" "the fallback WARN does not name the checkout [$co]: $fallback"; return ;; esac
  if [ "$(normalize_path "$(installed_src "$h/.claude-cfg" "$h")")" != "$(normalize_path "$co")" ]; then
    bad "$name" "the install's source is [$(installed_src "$h/.claude-cfg" "$h")], want the checkout [$co]"; return
  fi
  if [ -e "$h/claude-settings-main" ] || [ -n "$(find "$h" -maxdepth 1 -name 'claude-settings.clone.*' 2>/dev/null)" ]; then
    bad "$name" "a mirror or a temp clone was left in the HOME after the failed clone"; return
  fi
  if [ "$(git hash-object "$h/.claude-cfg/hooks/session_start.sh" 2>/dev/null)" != "$(git -C "$co" rev-parse "$lane_head:hooks/session_start.sh")" ]; then
    bad "$name" "the installed hooks/session_start.sh is not the checkout's committed copy"; return
  fi
  if [ "$(git -C "$co" symbolic-ref --short HEAD 2>/dev/null)" != lane ] || [ "$(git -C "$co" rev-parse HEAD)" != "$lane_head" ] \
     || [ "$(git -C "$co" status --porcelain)" != "$lane_status" ] || [ "$(git -C "$co" diff HEAD)" != "$lane_diff" ]; then
    bad "$name" "the checkout's branch, head or change was moved or lost"; return
  fi
  ok "$name"
}

# caseM10: a clean checkout on branch main, at its origin/main tip, already holds main's files, so it is the install's
# source and no mirror is cloned. The defect: the own-checkout block sends any checkout on a branch to the mirror before it
# checks the head. Four forms. fetch: the checkout's record of origin/main is stale, at $old, while HEAD is at $want and
# the redirected origin's main is $want, so only a fetch that lands makes HEAD the tip. noremote: the clone has no origin
# remote and refs/remotes/origin/main is HEAD, as test_action.py sets up its scratch clone; no WARN may name the fetch.
# stalefetch: the fetch form's local state with the origin unreachable, so one WARN must name the failed fetch and no tip is
# claimed. stalekeep: HEAD equals the local origin/main record and the origin is unreachable, so the checkout is kept against
# the last fetched main: one fetch WARN, the log says last fetched main, and no main tip is claimed. m10_run FORM prints the
# first failure and returns 1. Reads co, want, old, h and fx from move_fixture.
m10_run() {
  tag=$1; [ "$1" = stalefetch ] && tag=stale  # the folder names must not contain "fetch": the WARN count reads them
  move_fixture "m10$tag" stale
  if ! msg=$(stale_fixture_ok); then printf 'FIXTURE %s' "$msg"; return 1; fi
  git -C "$co" checkout -q main
  tip_before=$old; tip_after=$want
  case "$1" in
    fetch) git -C "$co" update-ref refs/remotes/origin/main "$old" ;;
    stalefetch)
      git -C "$co" update-ref refs/remotes/origin/main "$old"
      tip_after=$old
      write_redirect "$h" "$work/no-such-$tag.git"
      ;;
    stalekeep)
      tip_before=$want
      git -C "$co" update-ref refs/remotes/origin/main "$want"
      write_redirect "$h" "$work/no-such-$tag.git"
      ;;
    noremote)
      tip_before=$want
      git -C "$co" remote remove origin
      git -C "$co" update-ref refs/remotes/origin/main HEAD
      # Without an origin remote, install.sh finds the checkout only by its own folder, so the install runs from the file.
      if ! cmp -s "$INSTALL_SH" "$co/install.sh"; then printf 'FIXTURE the checkout holds another install.sh than the one under test'; return 1; fi
      ;;
  esac
  if [ "$(git -C "$co" symbolic-ref --short HEAD)" != main ] || [ -n "$(git -C "$co" status --porcelain)" ] \
     || [ "$(git -C "$co" rev-parse HEAD)" != "$want" ] || [ "$(git -C "$co" rev-parse refs/remotes/origin/main)" != "$tip_before" ]; then
    printf 'FIXTURE the checkout is not a clean main at [%s] with origin/main at [%s]' "$want" "$tip_before"; return 1
  fi
  if [ "$1" = noremote ]; then move_install file; else move_install; fi
  if [ $rc -ne 0 ]; then printf 'install.sh exited %s: %s' "$rc" "$(install_problems)"; return 1; fi
  if [ -e "$h/claude-settings-main" ]; then printf 'a mirror was cloned at %s' "$h/claude-settings-main"; return 1; fi
  if [ "$(normalize_path "$(installed_src "$h/.claude-cfg" "$h")")" != "$(normalize_path "$co")" ]; then
    printf 'the install source is [%s], want the checkout [%s]' "$(installed_src "$h/.claude-cfg" "$h")" "$co"; return 1
  fi
  mm=$(main_mismatch "$want" "$h/.claude-cfg" "$h")
  if [ -n "$mm" ]; then printf '%s' "$mm"; return 1; fi
  if [ "$(git -C "$co" symbolic-ref --short HEAD 2>/dev/null)" != main ] || [ "$(git -C "$co" rev-parse HEAD)" != "$want" ] \
     || [ -n "$(git -C "$co" status --porcelain)" ]; then
    printf 'the checkout was moved or changed'; return 1
  fi
  if [ "$(git -C "$co" rev-parse refs/remotes/origin/main)" != "$tip_after" ]; then
    printf 'the checkout origin/main is [%s], want [%s]: the fetch did not land or moved it' "$(git -C "$co" rev-parse refs/remotes/origin/main)" "$tip_after"; return 1
  fi
  if [ "$1" = stalefetch ] || [ "$1" = stalekeep ]; then
    n_fetch=$(printf '%s\n' "$out" | grep WARN | grep -v 'fetch roadmap' | grep -c fetch)
    if [ "$n_fetch" -ne 1 ]; then printf 'want one WARN line naming the fetch, got %s: %s' "$n_fetch" "$(install_problems)"; return 1; fi
    if printf '%s\n' "$out" | grep -q 'main tip'; then printf 'the install claims the checkout is at the main tip: %s' "$(printf '%s\n' "$out" | grep 'main tip' | head -n 1)"; return 1; fi
  fi
  if [ "$1" = stalekeep ] && ! printf '%s\n' "$out" | grep -q 'last fetched main'; then
    printf 'the log does not say the checkout is kept at the last fetched main: %s' "$(install_problems)"; return 1
  fi
  if [ "$1" = noremote ]; then
    n_fetch=$(printf '%s\n' "$out" | grep WARN | grep -c fetch)
    if [ "$n_fetch" -ne 0 ]; then printf 'want zero WARN lines naming the fetch, got %s: %s' "$n_fetch" "$(install_problems)"; return 1; fi
  fi
  return 0
}

caseM10() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseM10" "jq not found"; return; fi
  name="caseM10 (fetch): a clean checkout on main at its origin/main tip is the source, the fetch lands, and no mirror is cloned"
  if msg=$(m10_run fetch); then ok "$name"; else bad "$name" "$msg"; fi
  name="caseM10 (noremote): a clean checkout on main at refs/remotes/origin/main, with no origin remote, is the source, no mirror is cloned, and no WARN names the fetch"
  if msg=$(m10_run noremote); then ok "$name"; else bad "$name" "$msg"; fi
  name="caseM10 (stalefetch): origin unreachable with a stale origin/main record: one WARN names the failed fetch, the checkout is untouched, and no tip is claimed"
  if msg=$(m10_run stalefetch); then ok "$name"; else bad "$name" "$msg"; fi
  name="caseM10 (stalekeep): origin unreachable with HEAD at the origin/main record: one WARN names the failed fetch, the log says last fetched main, no tip is claimed, and the checkout is the source"
  if msg=$(m10_run stalekeep); then ok "$name"; else bad "$name" "$msg"; fi
}

# ---- caseM20: a checkout in an unfinished git operation is not moved. Each row plants one operation's state under the
# checkout's git dir. A move resets HEAD and so drops what the operation holds. The rows are the operations git records as a
# file or a folder under the git dir; the three that name a commit hold the old commit, so git reads them as valid.
# m20_row OP KIND: prints the first failure and returns 1. Runs in a subshell, so the fixture globals stay local to it.
m20_row() {
  move_fixture "m20-$1" stale
  if ! msg=$(stale_fixture_ok); then printf 'FIXTURE %s' "$msg"; return 1; fi
  m20_gd=$(git -C "$co" rev-parse --absolute-git-dir)
  case "$1" in
    MERGE_HEAD|CHERRY_PICK_HEAD|REVERT_HEAD) printf '%s\n' "$old" > "$m20_gd/$1" ;;
    *) case "$2" in
         dir) mkdir -p "$m20_gd/$1" ;;
         *) printf 'x\n' > "$m20_gd/$1" ;;
       esac ;;
  esac
  if [ -n "$(git -C "$co" status --porcelain)" ]; then printf 'FIXTURE the planted %s made the checkout dirty' "$1"; return 1; fi
  move_install
  if [ "$rc" -ne 0 ]; then printf 'install.sh exited %s: %s' "$rc" "$(install_problems)"; return 1; fi
  if [ "$(git -C "$co" rev-parse HEAD)" != "$old" ]; then
    printf 'the checkout moved from [%s] to [%s] during an unfinished %s' "$old" "$(git -C "$co" rev-parse HEAD)" "$1"; return 1
  fi
  return 0
}

caseM20() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseM20" "jq not found"; return; fi
  for row in MERGE_HEAD:file rebase-merge:dir rebase-apply:dir BISECT_LOG:file CHERRY_PICK_HEAD:file REVERT_HEAD:file; do
    op=${row%%:*}; kind=${row#*:}
    name="caseM20 ($op): a checkout in an unfinished $op operation is not moved by a cloud install"
    if msg=$(m20_row "$op" "$kind"); then ok "$name"; else bad "$name" "$msg"; fi
  done
}

# ---- caseM11-M14: the mirror refresh (install.sh mirror_refresh). A mirror whose main moved off mirrorSha without a local commit
# holds nothing to keep, so the refresh must go ahead. A mirror with real local commits on main is kept, and its WARN counts
# them. The mirror is a depth-1 clone, as install.sh makes it, so a depth-1 FETCH_HEAD holds no history under it:
# m11_trap_check shows that a naive ancestor check against FETCH_HEAD reads the fast-forwarded main as not behind origin.
# A setup returns 1 with fix_why set on a fixture fault. It runs without a subshell, so it sets the globals the cases read.

# advance_dated FX NAME DATE: advance_github_fixture, with the new commit's committer date set to DATE (git's ISO 8601 form). The
# variable is set for that one call, so every later commit keeps its own date. The refresh never reads these dates; a case sets
# one to a skewed value to show that.
advance_dated() {
  GIT_COMMITTER_DATE="$3"; export GIT_COMMITTER_DATE
  advance_github_fixture "$1" "$2" claudemd
  unset GIT_COMMITTER_DATE
}

# mirror_first_install NAME: move_fixture NAME, a session checkout on branch lane (so the first install makes the mirror, as
# caseM8 does), and that first cloud install. Sets mirror, want, co_branch and co_head. The mirror must be a shallow clone at
# origin's main, with mirrorSha set to it.
mirror_first_install() {
  move_fixture "$1"
  git -C "$co" checkout -q -b lane
  co_branch=$(git -C "$co" symbolic-ref -q HEAD); co_head=$(git -C "$co" rev-parse HEAD)
  move_install
  mirror="$h/claude-settings-main"
  if [ "$rc" -ne 0 ]; then fix_why="the first install exited $rc: $(install_problems)"; return 1; fi
  if [ "$(git -C "$mirror" config --get claude-settings.cloudMirror 2>/dev/null)" != true ]; then
    fix_why="the first install left no marked mirror at [$mirror]"; return 1
  fi
  if [ "$(git -C "$mirror" rev-parse --is-shallow-repository)" != true ]; then
    fix_why="the mirror [$mirror] is not shallow, so the fixture is not as in production"; return 1
  fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$want" ] || [ "$(git -C "$mirror" config --get claude-settings.mirrorSha)" != "$want" ]; then
    fix_why="the first install left the mirror at [$(git -C "$mirror" rev-parse HEAD)], not origin's main [$want]"; return 1
  fi
  return 0
}

# mirror_ff_to_origin NEW: fetch origin's main into the mirror, then fast-forward the mirror's main to NEW with no local commit. That
# moves main off mirrorSha without a local commit, and mirrorSha must stay where it was. Reads mirror and h. Returns 1 with
# fix_why set on a fixture fault.
mirror_ff_to_origin() {
  ff_before=$(git -C "$mirror" config --get claude-settings.mirrorSha)
  if ! HOME="$h" git -C "$mirror" fetch -q origin main; then fix_why="the full fetch of origin's main into the mirror failed"; return 1; fi
  if ! HOME="$h" git -C "$mirror" merge -q --ff-only origin/main; then fix_why="the --ff-only merge into the mirror's main failed"; return 1; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$1" ]; then
    fix_why="the mirror main is [$(git -C "$mirror" rev-parse HEAD)], not [$1]"; return 1
  fi
  if [ "$(git -C "$mirror" config --get claude-settings.mirrorSha)" != "$ff_before" ]; then fix_why="the fast-forward moved mirrorSha"; return 1; fi
  return 0
}

# mirror_ff_setup NAME: mirror_first_install, then origin's main moves to a1, and the mirror's main moves to a1 with no local
# commit. Then origin moves three more commits, one a merge, to want. The mirror's main is a1 and mirrorSha stays at the first
# install's commit.
mirror_ff_setup() {
  mirror_first_install "$1" || return 1
  advance_github_fixture "$fx" a1 claudemd
  a1=$(fixture_sha "$fx")
  mirror_ff_to_origin "$a1" || return 1
  advance_github_fixture "$fx" a2 claudemd
  advance_github_fixture "$fx" a3 merge
  advance_github_fixture "$fx" a4 claudemd
  want=$(fixture_sha "$fx")
  m11_trap_check || return 1
  return 0
}

# m11_trap_check: on this fixture the mirror's main is behind origin's main, yet a depth-1 FETCH_HEAD cannot show it. Origin's
# own history says main is an ancestor of want, and the naive check against the depth-1 FETCH_HEAD says it is not. Reads mirror
# and want. Returns 1 with fix_why set when the fixture does not show the trap.
m11_trap_check() {
  ff=$(git -C "$mirror" rev-parse HEAD)
  if ! git -C "$fx/bare.git" merge-base --is-ancestor "$ff" "$want"; then
    fix_why="main [$ff] is not an ancestor of origin's main [$want] in origin's own history"; return 1
  fi
  if ! git -C "$mirror" fetch -q --depth 1 "$fx/bare.git" main; then fix_why="the depth-1 fetch into the mirror failed"; return 1; fi
  if git -C "$mirror" merge-base --is-ancestor "$ff" FETCH_HEAD 2>/dev/null; then
    fix_why="a depth-1 FETCH_HEAD reads main as an ancestor, so the fixture does not show the trap"; return 1
  fi
  return 0
}

# caseM11 (a): a mirror whose main fast-forwarded past mirrorSha, with no local commit, is refreshed to origin's main.
caseM11() {
  name="caseM11: a mirror whose main fast-forwarded past mirrorSha, with no local commit, is refreshed to origin's main, mirrorSha moves with it, and no WARN names the mirror"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_ff_setup m11; then bad "$name" "FIXTURE $fix_why"; return; fi
  move_install
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  wl=$(printf '%s\n' "$out" | grep WARN | grep -F "$mirror" | grep -v 'fetch roadmap')
  if [ -n "$wl" ]; then bad "$name" "a WARN names the mirror, though it holds no local commit: $wl"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "the mirror is at $(git -C "$mirror" rev-parse HEAD), not origin's main [$want]"; return
  fi
  if [ "$(git -C "$mirror" config --get claude-settings.mirrorSha)" != "$want" ]; then
    bad "$name" "mirrorSha is [$(git -C "$mirror" config --get claude-settings.mirrorSha)], not origin's main [$want]"; return
  fi
  mm=$(main_mismatch "$want" "$h/.claude-cfg" "$h")
  if [ -n "$mm" ]; then bad "$name" "$mm"; return; fi
  ok "$name"
}

# caseM12 (b): a mirror holding two local commits on main that origin lacks is kept, and its WARN names the two commits.
caseM12() {
  name="caseM12: a mirror holding two local commits on main that origin lacks is kept, and its WARN names the two commits"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_first_install m12; then bad "$name" "FIXTURE $fix_why"; return; fi
  kept=$(git -C "$mirror" rev-parse HEAD)
  git -C "$mirror" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local one"
  git -C "$mirror" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local two"
  local_head=$(git -C "$mirror" rev-parse HEAD)
  if [ "$(git -C "$mirror" rev-list --count "$kept..HEAD")" != 2 ]; then bad "$name" "FIXTURE the mirror main does not hold two commits past [$kept]"; return; fi
  advance_github_fixture "$fx" b1 claudemd; want=$(fixture_sha "$fx")
  move_install
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$local_head" ]; then
    bad "$name" "the mirror's main moved off its two local commits: now [$(git -C "$mirror" rev-parse HEAD)]"; return
  fi
  if [ "$(git -C "$mirror" config --get claude-settings.mirrorSha)" != "$kept" ]; then
    bad "$name" "mirrorSha moved to [$(git -C "$mirror" config --get claude-settings.mirrorSha)], want [$kept]"; return
  fi
  wl=$(printf '%s\n' "$out" | grep WARN | sed "s|$mirror|MIRROR|g")
  if ! printf '%s\n' "$wl" | grep -Eq '(^|[^0-9A-Za-z])2 ([a-z]+ )?commits?'; then
    bad "$name" "no WARN names the 2 local commits: $(printf '%s\n' "$wl" | head -n 2)"; return
  fi
  ok "$name"
}

# caseM13 (b, after a fast-forward): the mirror fast-forwards past mirrorSha, then gains two local commits on main. Those two are
# what origin lacks, so the WARN counts two. A count of the commits past mirrorSha would read three.
caseM13() {
  name="caseM13: a mirror fast-forwarded past mirrorSha, then holding two local commits, is kept, and its WARN counts the two commits origin lacks"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_ff_setup m13; then bad "$name" "FIXTURE $fix_why"; return; fi
  git -C "$mirror" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local one"
  git -C "$mirror" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local two"
  local_head=$(git -C "$mirror" rev-parse HEAD)
  if [ "$(git -C "$mirror" rev-list --count "$a1..HEAD")" != 2 ]; then bad "$name" "FIXTURE the mirror main does not hold two commits past a1 [$a1]"; return; fi
  move_install
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$local_head" ]; then
    bad "$name" "the mirror's main moved off its local commits: now [$(git -C "$mirror" rev-parse HEAD)]"; return
  fi
  wl=$(printf '%s\n' "$out" | grep WARN | sed "s|$mirror|MIRROR|g")
  if ! printf '%s\n' "$wl" | grep -Eq '(^|[^0-9A-Za-z])2 ([a-z]+ )?commits?'; then
    bad "$name" "no WARN counts the 2 local commits origin lacks: $(printf '%s\n' "$wl" | head -n 2)"; return
  fi
  ok "$name"
}

# caseM14 (control, d for install.sh): a cloud install that refreshes the mirror prints the short sha of the commit it installed.
# The settings line names "from <source> at <sha>" when jq is present. It guards that line against a fix that drops it.
caseM14() {
  name="caseM14 (control): a cloud install that refreshes the mirror prints the short sha of the commit it installed"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_first_install m14; then bad "$name" "FIXTURE $fix_why"; return; fi
  advance_github_fixture "$fx" d1 claudemd; want=$(fixture_sha "$fx")
  move_install
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "FIXTURE the mirror did not refresh to [$want]: it is at [$(git -C "$mirror" rev-parse HEAD)]"; return
  fi
  short=$(printf '%s' "$want" | cut -c1-7)
  if ! printf '%s\n' "$out" | grep -q "$short"; then
    bad "$name" "the output names no installed commit (want $short): $(printf '%s\n' "$out" | tail -n 2)"; return
  fi
  ok "$name"
}

# caseM15 and caseM16: the full-history check never reads commit dates. Origin's history is F, L, C, T in parent order. The mirror's
# main is F, moved off mirrorSha without a local commit, so the refresh must run the full-history check. F is dated 20 Oct and
# L 1 Nov. caseM15 has C, clock-skewed, dated 1 Oct, before F: the check must still find F on origin's history. caseM16 is the
# control: C is dated 25 Oct, after F.

# mirror_skew_setup NAME C_DATE: mirror_first_install NAME, then origin's main gains F (dated 20 Oct), and the mirror's main moves
# to F with no local commit. Origin's main then gains L (dated 1 Nov), C (dated C_DATE) and the tip T (dated 2 Nov). Sets mirror,
# want (T), mw_f and mw_c (the shas of F and C), and the committer dates mw_fd and mw_cd. Returns 1 with fix_why set on a fixture
# fault.
mirror_skew_setup() {
  mirror_first_install "$1" || return 1
  advance_dated "$fx" "$1-f" 2026-10-20T12:00:00Z
  mw_f=$(fixture_sha "$fx")
  mirror_ff_to_origin "$mw_f" || return 1
  advance_dated "$fx" "$1-late" 2026-11-01T12:00:00Z
  advance_dated "$fx" "$1-skew" "$2"
  advance_dated "$fx" "$1-tip" 2026-11-02T12:00:00Z
  want=$(fixture_sha "$fx")
  mw_c=$(git -C "$fx/bare.git" rev-parse "$want~1")
  if [ "$(git -C "$fx/bare.git" rev-parse "$want~3")" != "$mw_f" ]; then
    fix_why="origin's history is not F, L, C, T in parent order"; return 1
  fi
  mw_fd=$(git -C "$fx/bare.git" log -1 --format=%ct "$mw_f")
  mw_cd=$(git -C "$fx/bare.git" log -1 --format=%ct "$mw_c")
  return 0
}

# refresh_problem: prints why the last install did not refresh the mirror to want, or nothing when it did. Reads rc, out,
# mirror and want. The first failing check is the one printed.
refresh_problem() {
  if [ "$rc" -ne 0 ]; then printf 'install.sh exited %s: %s' "$rc" "$(install_problems)"; return; fi
  wl=$(printf '%s\n' "$out" | grep -F "$mirror" | grep 'local commits')
  if [ -n "$wl" ]; then printf 'a WARN says the mirror holds local commits, though it holds none that origin lacks: %s' "$wl"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$want" ]; then
    printf 'the mirror is at [%s], not the origin main [%s]' "$(git -C "$mirror" rev-parse HEAD)" "$want"; return
  fi
  if [ "$(git -C "$mirror" config --get claude-settings.mirrorSha)" != "$want" ]; then
    printf 'mirrorSha is [%s], not the origin main [%s]' "$(git -C "$mirror" config --get claude-settings.mirrorSha)" "$want"; return
  fi
  mm=$(main_mismatch "$want" "$h/.claude-cfg" "$h")
  if [ -n "$mm" ]; then printf '%s' "$mm"; fi
}

# caseM15: the commit between main and the tip is clock-skewed, dated before main. The full-history check finds main on origin's
# history, so the mirror is refreshed to the tip with no WARN.
caseM15() {
  name="caseM15: a mirror whose main is behind origin's tip by a clock-skewed commit dated before main is refreshed to the tip by the full-history check, with no WARN"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_skew_setup m15 2026-10-01T12:00:00Z; then bad "$name" "FIXTURE $fix_why"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" = "$(git -C "$mirror" config --get claude-settings.mirrorSha)" ]; then
    bad "$name" "FIXTURE the mirror's main is at mirrorSha, so the full-history check is not reached"; return
  fi
  if [ "$mw_cd" -ge "$mw_fd" ]; then
    bad "$name" "FIXTURE the skewed commit [$mw_c] is not dated before main [$mw_f]"; return
  fi
  move_install
  why=$(refresh_problem)
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "$why"; fi
}

# caseM16 (control): the same mirror with the commit between main and the tip dated after main. The refresh goes ahead, so
# caseM15 fails on the skewed date and not on the fixture's shape.
caseM16() {
  name="caseM16 (control): the same mirror with the commit between main and the tip dated after main is refreshed to the tip by the full-history check, with no WARN"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_skew_setup m16 2026-10-25T12:00:00Z; then bad "$name" "FIXTURE $fix_why"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" = "$(git -C "$mirror" config --get claude-settings.mirrorSha)" ]; then
    bad "$name" "FIXTURE the mirror's main is at mirrorSha, so the full-history check is not reached"; return
  fi
  if [ "$mw_cd" -le "$mw_fd" ]; then
    bad "$name" "FIXTURE the commit between main and the tip [$mw_c] is not dated after main, so this control is the trap"; return
  fi
  move_install
  why=$(refresh_problem)
  if [ -z "$why" ]; then ok "$name"; else bad "$name" "$why"; fi
}

# caseM17: a mirror whose main is still at mirrorSha, with origin three commits ahead, is refreshed to the tip by depth-1 fetches
# alone. Its main holds no local commit, so the refresh asks origin for no history.
caseM17() {
  name="caseM17: a mirror at mirrorSha with origin three commits ahead is refreshed to the tip by depth-1 fetches only, with no full-history fetch"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_first_install m17; then bad "$name" "FIXTURE $fix_why"; return; fi
  advance_github_fixture "$fx" e1 claudemd
  advance_github_fixture "$fx" e2 claudemd
  advance_github_fixture "$fx" e3 claudemd
  want=$(fixture_sha "$fx")
  log="$work/m17-git.log"; : > "$log"
  move_install_shimmed "$work/m17-bin" "$log"
  why=$(refresh_problem)
  if [ -n "$why" ]; then bad "$name" "$why"; return; fi
  fetches=$(grep -F claude-settings-main "$log" | grep -F ' fetch ')
  if [ -z "$fetches" ]; then bad "$name" "FIXTURE the shim logged no fetch of the mirror, so the depth check proves nothing"; return; fi
  deep=$(printf '%s\n' "$fetches" | grep -v -e '--depth 1 ' -e '--depth=1 ')
  if [ -n "$deep" ]; then bad "$name" "the refresh made a full-history fetch of the mirror: $deep"; return; fi
  ok "$name"
}

# caseM18: a mirror whose main moved off mirrorSha takes the full-history check, and that fetch fails. The refresh keeps the mirror
# at its main, with one WARN on the mirror that says could not tell. A deleted early return adds a second WARN on the mirror, so
# the count of WARNs names it.
caseM18() {
  name="caseM18: a mirror whose main moved off mirrorSha keeps its main when the full-history fetch fails, with one WARN that says could not tell"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_ff_setup m18; then bad "$name" "FIXTURE $fix_why"; return; fi
  kept=$(git -C "$mirror" rev-parse HEAD)
  kept_sha=$(git -C "$mirror" config --get claude-settings.mirrorSha)
  fail_deep='case "$*" in *claude-settings-main*" fetch "*) case "$*" in *"--depth 1 "*|*"--depth=1 "*) ;; *) exit 1 ;; esac ;; esac'
  log="$work/m18-git.log"; : > "$log"
  move_install_shimmed "$work/m18-bin" "$log" "$fail_deep"
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  attempts=$(grep -F claude-settings-main "$log" | grep -F ' fetch ' | grep -v -e '--depth 1 ' -e '--depth=1 ')
  if [ -z "$attempts" ]; then bad "$name" "FIXTURE no full-history fetch of the mirror was attempted, so the failed fetch proves nothing"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$kept" ]; then
    bad "$name" "the mirror's main moved to [$(git -C "$mirror" rev-parse HEAD)] though the full-history fetch failed"; return
  fi
  if [ "$(git -C "$mirror" config --get claude-settings.mirrorSha)" != "$kept_sha" ]; then
    bad "$name" "mirrorSha moved though the full-history fetch failed"; return
  fi
  wl=$(printf '%s\n' "$out" | grep WARN | grep -F "$mirror" | grep -v 'fetch roadmap')
  n_wl=$(printf '%s\n' "$wl" | grep -c .)
  if [ "$n_wl" -ne 1 ]; then bad "$name" "want one WARN that names the mirror, got $n_wl: $wl"; return; fi
  case "$wl" in *"could not tell"*) ;; *) bad "$name" "the WARN does not say could not tell: $wl"; return ;; esac
  ok "$name"
}

# caseM19: the mirror's main moves to origin's tip, then the mirrorSha write fails. The WARN says main moved and could not be
# recorded, and no line on the mirror says it is kept, because main did move.
caseM19() {
  name="caseM19: a mirror whose main moves to origin's tip, when the mirrorSha write fails, is warned that the move could not be recorded, and is not called kept"
  if ! command -v jq >/dev/null 2>&1; then skip "$name" "jq not found"; return; fi
  if ! mirror_first_install m19; then bad "$name" "FIXTURE $fix_why"; return; fi
  first_sha=$(git -C "$mirror" config --get claude-settings.mirrorSha)
  advance_github_fixture "$fx" g1 claudemd
  want=$(fixture_sha "$fx")
  fail_write='case "$*" in *"config claude-settings.mirrorSha "*) exit 1 ;; esac'
  log="$work/m19-git.log"; : > "$log"
  move_install_shimmed "$work/m19-bin" "$log" "$fail_write"
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ -z "$(grep -F 'config claude-settings.mirrorSha ' "$log")" ]; then bad "$name" "FIXTURE the shim logged no mirrorSha write, so the failed write proves nothing"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "the mirror is at [$(git -C "$mirror" rev-parse HEAD)], not origin's main [$want]"; return
  fi
  if [ "$(git -C "$mirror" config --get claude-settings.mirrorSha)" != "$first_sha" ]; then
    bad "$name" "mirrorSha moved though its write failed"; return
  fi
  wl=$(printf '%s\n' "$out" | grep WARN | grep -F "$mirror")
  case "$wl" in *"moved main in the clone"*"could not record it in claude-settings.mirrorSha"*) ;; *) bad "$name" "the WARN does not say main moved but could not be recorded: $wl"; return ;; esac
  kept=$(printf '%s\n' "$out" | grep -F "$mirror" | grep 'keeping it')
  if [ -n "$kept" ]; then bad "$name" "a line on the mirror says it is kept, though main moved: $kept"; return; fi
  ok "$name"
}

# ---- cloud_stale: a stale-install reinstall's input, and the source a run-by-path install records ----
# fixture_clone FX CO: a fixture of the repo (make_github_fixture), and a clone of its bare repo at CO, on main at
# origin's tip with a clean tree. The clone holds install.sh, CLAUDE.md and settings.json, so it is a SCRIPT_DIR.
fixture_clone() {
  make_github_fixture "$1"
  git clone -q "$1/bare.git" "$2"
}

# ---- caseMR1-MR3: pins of mirror_refresh's three decisions: a mirror with no mirrorSha, a mirror with no local main, and an
# is-ancestor check that errors. A change to any of them goes red here.

# caseMR1: with no mirrorSha, a main that holds a local commit is not reset: the refresh reads the full history, keeps the
# commit, and one WARN counts it.
caseMR1() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseMR1" "jq not found"; return; fi
  name="caseMR1: a mirror with no mirrorSha, whose main holds a local commit, keeps the commit, with one WARN that counts it"
  if ! mirror_first_install mr1; then bad "$name" "FIXTURE $fix_why"; return; fi
  git -C "$mirror" config --unset claude-settings.mirrorSha
  git -C "$mirror" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m "local commit on main"
  mine=$(git -C "$mirror" rev-parse HEAD)
  advance_github_fixture "$fx" mr1b claudemd
  move_install
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$mine" ]; then
    bad "$name" "the mirror main is [$(git -C "$mirror" rev-parse HEAD)], not the local commit [$mine]: the local commit was reset"; return
  fi
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if ! printf '%s\n' "$out" | grep -q 'WARN: the clone .* has 1 local commits on main that main lacks'; then
    bad "$name" "no WARN counts the local commit: $(install_problems)"; return
  fi
  ok "$name"
}

# caseMR2: a mirror with no local main (detached at its old tip) takes origin's main on the next install, with no WARN that
# says it could not tell.
caseMR2() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseMR2" "jq not found"; return; fi
  name="caseMR2: a mirror with no local main, detached at its old tip, takes origin's main on the next install, with no could-not-tell WARN"
  if ! mirror_first_install mr2; then bad "$name" "FIXTURE $fix_why"; return; fi
  git -C "$mirror" checkout -q --detach
  git -C "$mirror" update-ref -d refs/heads/main
  if git -C "$mirror" rev-parse -q --verify refs/heads/main >/dev/null; then bad "$name" "FIXTURE the mirror still has a local main"; return; fi
  advance_github_fixture "$fx" mr2b claudemd; want=$(fixture_sha "$fx")
  move_install
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$want" ]; then
    bad "$name" "the mirror is at [$(git -C "$mirror" rev-parse HEAD)], want origin's main [$want]"; return
  fi
  if printf '%s\n' "$out" | grep -q 'could not tell'; then bad "$name" "a WARN says it could not tell: $(install_problems)"; return; fi
  ok "$name"
}

# caseMR3: when the is-ancestor check errors, the mirror is kept at its older main, with one WARN that says it could not tell.
# The shim fails only merge-base calls, so the refresh's check is the one that errors.
caseMR3() {
  if ! command -v jq >/dev/null 2>&1; then skip "caseMR3" "jq not found"; return; fi
  name="caseMR3: when the is-ancestor check errors, the mirror is kept at its older main, with one WARN that says it could not tell"
  if ! mirror_ff_setup mr3; then bad "$name" "FIXTURE $fix_why"; return; fi
  mr3_older=$(git -C "$mirror" rev-parse HEAD)
  move_install_shimmed "$work/mr3-shim" "$work/mr3-git.log" 'case "$*" in *merge-base*) exit 128 ;; esac'
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ "$(git -C "$mirror" rev-parse HEAD)" != "$mr3_older" ]; then
    bad "$name" "the mirror moved to [$(git -C "$mirror" rev-parse HEAD)] though its check errored, want it kept at [$mr3_older]"; return
  fi
  if ! printf '%s\n' "$out" | grep -q 'WARN: could not tell whether the clone'; then
    bad "$name" "no WARN says it could not tell: $(install_problems)"; return
  fi
  ok "$name"
}

# cloud_stale1 (green control): the hook input the reinstall passes names a source that no startup entry fires on.
# Scope first: with no hook input both startup entries run, so a silent run with the input proves the input is the
# cause, not a broken fixture.
cloud_stale1() {
  name="cloud_stale1 (green control): a cloud install given hook input with source stale-install runs no startup entry, and with none both run"
  co="$work/cloud_stale1-checkout"
  hookfix_checkout "$co"
  h=$(new_home)
  hookfix_install "$h" "$co"
  if [ "$rc" -ne 0 ]; then bad "$name" "scope: install.sh exited $rc with no hook input: $err"; rm -rf "$h"; return; fi
  if ! in_order "$out" FRESH_A FRESH_B; then bad "$name" "scope: with no hook input the startup entries did not run, so a silent run proves nothing"; rm -rf "$h"; return; fi
  rm -rf "$h"
  h=$(new_home)
  hookfix_install "$h" "$co" '{"source":"stale-install"}'
  if [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc with source stale-install: $err"
  elif contains "$out" FRESH_; then
    bad "$name" "a startup entry ran for source stale-install: $out"
  elif contains "$out" COMPACT_KEPT || contains "$out" CLEAR_KEPT; then
    bad "$name" "a compact or clear|fork entry ran for source stale-install"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

# cloud_stale2: a run-by-path install whose folder is a clone under a temp folder records the clone the search makes
# in HOME, never the scratch clone. The search goes on past SCRIPT_DIR as if it were absent, so the install clones the
# repo into $HOME/claude-settings (the mirror path) and records that as the source and the installer.
cloud_stale2() {
  name="cloud_stale2: a run-by-path install from a clone under a temp folder records the clone it makes in HOME as the source, never the scratch clone"
  fx="$work/cs2-fx"; tr="$work/cs2-tr"; co="$tr/scratch"; bin="$work/cs2-bin"; cwd="$work/cs2-cwd"; h="$work/cs2-home"
  mkdir -p "$tr" "$cwd" "$h"
  h=$(realpwd "$h")
  write_redirect "$h" "$fx/bare.git"
  fixture_clone "$fx" "$co"
  make_curl_stub "$bin" fail-tarball
  # Scope: the clone is what the old code takes as the source: clean, on main, at origin's tip, under the temp folder.
  if [ "$(git -C "$co" rev-parse HEAD)" != "$(fixture_sha "$fx")" ] || [ "$(git -C "$co" symbolic-ref --short HEAD)" != main ] \
     || [ -n "$(git -C "$co" status --porcelain)" ]; then
    bad "$name" "scope: the clone is not a clean main at origin's tip"; return
  fi
  under_root "$co" "$tr" || { bad "$name" "scope: the clone $co is not under the temp folder $tr"; return; }
  CI_INSTALL_FILE="$co/install.sh"
  cloud_install "$h" "$cwd" "$bin" "" CLAUDE_SETTINGS_TEMP_ROOTS="$tr"
  unset CI_INSTALL_FILE
  rec="$h/.claude-cfg/.claude-settings-install.json"
  if [ "$rc" -ne 0 ]; then bad "$name" "install.sh exited $rc: $(install_problems)"; return; fi
  if [ ! -f "$rec" ]; then bad "$name" "no install record was written: $(install_problems)"; return; fi
  src=$(record_field "$rec" source); inst=$(record_field "$rec" installer)
  if [ "$src" = "$co" ]; then bad "$name" "the record's source is the scratch clone [$src]"; return; fi
  if [ "$src" != "$h/claude-settings" ]; then bad "$name" "the record's source is [$src], want the clone in HOME [$h/claude-settings]"; return; fi
  if [ "$inst" != "$h/claude-settings/install.sh" ]; then bad "$name" "the record's installer is [$inst], not install.sh in HOME's clone"; return; fi
  ok "$name"
}

# cloud_stale3 (green control): a TERM that reaches install.sh while it waits on a fetch releases its install lock.
# The git shim stands in for a fetch that hangs. On its first fetch or clone it notes whether the lock is held, sends
# TERM to the pid the lock names (install.sh's own $$), and fails. The lock holds the run's id: 14 digits of time, then
# the pid (INSTALL_ID_VALUE in install.sh), so the shim cuts the first 14 characters to get the pid. Bash runs its EXIT trap on an untrapped TERM, so
# finish_install removes the lock. A TERM that did not end the install would give an exit other than 143.
cloud_stale3() {
  name="cloud_stale3 (green control): a TERM to install.sh while it waits on a fetch releases its install lock"
  fx="$work/cs3-fx"; tr="$work/cs3-tr"; co="$tr/scratch"; bin="$work/cs3-bin"; cwd="$work/cs3-cwd"; h="$work/cs3-home"
  st="$work/cs3-state"
  mkdir -p "$tr" "$cwd" "$h" "$bin"
  h=$(realpwd "$h")
  write_redirect "$h" "$fx/bare.git"
  fixture_clone "$fx" "$co"
  if [ "$(git -C "$co" rev-parse HEAD)" != "$(fixture_sha "$fx")" ] || [ "$(git -C "$co" symbolic-ref --short HEAD)" != main ] \
     || [ -n "$(git -C "$co" status --porcelain)" ]; then
    bad "$name" "scope: the clone is not a clean main at origin's tip"; return
  fi
  real_git=$(command -v git)
  cat > "$bin/git" <<'SH'
#!/bin/sh
case " $* " in
  *" fetch "*|*" clone "*)
    [ -e "$CLAUDE_CONFIG_DIR/.claude-settings-install.lock" ] && printf 'held\n' >> "$CS3_STATE"
    kill -TERM "$(head -n 1 "$CLAUDE_CONFIG_DIR/.claude-settings-install.lock" 2>/dev/null | cut -c15-)" 2>/dev/null
    printf 'termed\n' >> "$CS3_STATE"
    exit 1 ;;
esac
exec "$CS3_REAL_GIT" "$@"
SH
  chmod +x "$bin/git"
  : > "$st"
  CI_INSTALL_FILE="$co/install.sh"
  cloud_install "$h" "$cwd" "$bin" "" CS3_STATE="$st" CS3_REAL_GIT="$real_git"
  unset CI_INSTALL_FILE
  if [ "$(cat "$st")" != "$(printf 'held\ntermed')" ]; then
    bad "$name" "scope: the fetch did not see the lock held before it sent TERM: [$(cat "$st")]"; return
  fi
  if [ "$rc" -ne 143 ]; then bad "$name" "scope: install.sh was not ended by TERM (exit $rc): $(install_problems)"; return; fi
  if [ -e "$h/.claude-cfg/.claude-settings-install.lock" ]; then
    bad "$name" "the install lock stayed after a TERM to install.sh: its EXIT trap did not run"; return
  fi
  ok "$name"
}

# ---- routecopy: a guard.d/<id>/ copy of route_match finds the install's route rows ----
# The probe loads route_match from the copy's folder and reads the rows, with only a temp HOME in its
# environment. The copy is judged on what read_rows() returns, so the fixture install's rows are the
# expected answer, whatever the install lands beside the copy.
ROUTE_PROBE="$work/route-rows-probe.py"
ROUTE_PROBE_ROW="routecopy-probe-row"

# routecopy_install CASE: a fixture install of this repo's hooks, run as install.sh --cloud into a temp config
# dir. Its route_rows.json holds one probe row. Sets rc_h (temp HOME), rc_cfg (config dir) and rc_set (the
# guard.d folder the install stamps). Returns 1, after a bad line, when the install does not land.
routecopy_install() {
  rc_h=$(new_home); rc_cfg="$rc_h/.claude-cfg"; rc_co="$work/$1-checkout"
  mkdir -p "$rc_co/hooks"
  cp "$INSTALL_SH" "$rc_co/install.sh"
  cp "$REPO_ROOT/landed-dirs.txt" "$rc_co/landed-dirs.txt"
  printf '# %s fixture CLAUDE.md\n' "$1" > "$rc_co/CLAUDE.md"
  printf '{}\n' > "$rc_co/settings.json"
  copy_folder hooks "$rc_co/hooks" || { bad "$1" "could not copy the hooks folder into the fixture"; return 1; }
  printf '{"rows": [{"id": "%s", "act": "probe", "route": "probe", "surface": "local", "outcome": "works", "measured": "fixture", "cc_version": "fixture", "evidence": "fixture", "by": "test", "pattern": "^probe$"}]}\n' "$ROUTE_PROBE_ROW" > "$rc_co/hooks/route_rows.json"
  cat > "$ROUTE_PROBE" <<'PY'
import json, sys
sys.path.insert(0, sys.argv[1])
import route_match
rows = route_match.read_rows()
print("module " + route_match.__file__)
print("rows " + ("none" if rows is None else json.dumps(sorted(str(row.get("id")) for row in rows))))
PY
  rc_out=$( cd "$rc_co" && env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rc_h" CLAUDE_CONFIG_DIR="$rc_cfg" CLAUDE_SETTINGS_TEMP_ROOTS="$work/no-such-temp-root" bash ./install.sh --cloud 2>&1 ); rc_rc=$?
  if [ "$rc_rc" -ne 0 ]; then bad "$1" "install.sh --cloud exited $rc_rc: $(printf '%s' "$rc_out" | tail -n 3)"; return 1; fi
  if ! grep -q "$ROUTE_PROBE_ROW" "$rc_cfg/hooks/route_rows.json" 2>/dev/null; then
    bad "$1" "the install did not land hooks/route_rows.json with the probe row"; return 1
  fi
  rc_id=$(sed -n 's/^INSTALL_ID = "\([^"]*\)".*/\1/p' "$rc_cfg/hooks/guard.py" 2>/dev/null | head -n1)
  rc_set="$rc_cfg/hooks/guard.d/$rc_id"
  if [ -z "$rc_id" ] || [ ! -f "$rc_set/route_match.py" ]; then
    bad "$1" "the install landed no route_match.py in guard.d/<id>/ (id=$rc_id)"; return 1
  fi
  return 0
}

# routecopy_verdict CASE OUTPUT: the probe's output, read in scope order. Scope first: route_match must load
# from the copy's folder. Then the subject: read_rows() must hold the probe row.
routecopy_verdict() {
  rc_mod=$(printf '%s\n' "$2" | sed -n 's/^module //p' | head -n1)
  rc_rows=$(printf '%s\n' "$2" | sed -n 's/^rows //p' | head -n1)
  case $rc_mod in
    "$rc_set/route_match.py") ;;
    *) bad "$1" "route_match did not load from guard.d/<id>/: $(printf '%s' "$2" | tail -n 1)"; return ;;
  esac
  case $rc_rows in
    none) bad "$1" "route_match, loaded from guard.d/<id>/, reads no route rows: read_rows() returns None" ;;
    *"\"$ROUTE_PROBE_ROW\""*) ok "$1" ;;
    *) bad "$1" "route_match, loaded from guard.d/<id>/, reads route rows that are not the install's: $rc_rows" ;;
  esac
}

routecopy1() {
  name="routecopy1: a guard.d/<id>/ copy of route_match finds the install's route rows"
  routecopy_install routecopy1 || return
  got=$(env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rc_h" python3 -I -B "$ROUTE_PROBE" "$rc_set" 2>&1)
  routecopy_verdict "$name" "$got"
  rm -rf "$rc_h"
}

# The control: the same probe, with the seam that names the install's rows. It is green on the code as it is,
# so a red row comes from the lookup and not from the probe or the rows file.
routecopy1c() {
  name="routecopy1c (control): with GUARD_ROUTE_ROWS naming the install's rows, the guard.d/<id>/ copy reads them"
  routecopy_install routecopy1c || return
  got=$(env -i "$REG_STUB_ENV" PATH="$PATH" HOME="$rc_h" GUARD_ROUTE_ROWS="$rc_cfg/hooks/route_rows.json" python3 -I -B "$ROUTE_PROBE" "$rc_set" 2>&1)
  routecopy_verdict "$name" "$got"
  rm -rf "$rc_h"
}

# ---- xcdd: install.sh's Xcode DerivedData step, macOS local --------------------------------------------
# Stubs only. Each run's PATH starts at its stub dir, and xcdd_stub_first refuses a run whose `defaults` does not
# resolve to that stub, so the real defaults never runs and no real preference is read or written.

# xcdd_stubs DIR OS ACCT_HOME: writes the stubs into DIR. uname answers OS, dscl the account home, id the account
# name. defaults logs each call to defaults-calls. A read answers from `current` when that exists. With no `current`,
# a read exits with `read-rc` (1 when absent) and prints `read-msg` when that exists (see xcdd_read_as); with neither,
# it prints the missing-key text macOS prints for a key absent from an existing domain. `read-other-fail` makes a
# read exit 2 with another text.
xcdd_stubs() {
  mkdir -p "$1"
  make_uname_stub "$1" "$2"
  printf '%s\n' "$3" > "$1/acct-home"
  printf '%s\n' '#!/bin/sh' 'echo "NFSHomeDirectory: $(cat "$(dirname "$0")/acct-home")"' > "$1/dscl"
  printf '%s\n' '#!/bin/sh' 'echo tester' > "$1/id"
  cat > "$1/defaults" <<'STUB'
#!/bin/sh
d=$(dirname "$0")
printf '%s\n' "$*" >> "$d/defaults-calls"
case "$1" in
  read)
    if [ -e "$d/read-other-fail" ]; then echo "defaults: could not read $2" >&2; exit 2; fi
    if [ -e "$d/current" ]; then cat "$d/current"; exit 0; fi
    if [ -e "$d/read-msg" ]; then cat "$d/read-msg" >&2; exit "$(cat "$d/read-rc")"; fi
    echo "Error: Could not find key '$3' in domain '$2'." >&2; exit 1 ;;
  write) exit 0 ;;
  *) exit 2 ;;
esac
STUB
  chmod +x "$1/dscl" "$1/id" "$1/defaults"
}

# xcdd_stub_first DIR: true when `defaults` resolves to DIR's stub under the PATH a run gets.
xcdd_stub_first() { [ "$(env -i "$REG_STUB_ENV" PATH="$1:$PATH" sh -c 'command -v defaults')" = "$1/defaults" ]; }

# xcdd_checkout DIR: a checkout holding the install.sh under test.
xcdd_checkout() { make_checkout "$1" "# xcdd checkout"; cp "$INSTALL_SH" "$1/install.sh"; }

# xcdd_run CO HOME BIN: one local install with BIN's stubs first on PATH. Sets xd_out and xd_rc.
xcdd_run() { xd_out=$(run_local_install "$1" "$2" "$2/.claude-cfg" "$3"); xd_rc=$?; }

# xcdd_writes BIN: how many `defaults write` calls BIN's stub logged.
xcdd_writes() { n=$(grep -c '^write ' "$1/defaults-calls" 2>/dev/null); printf '%s' "${n:-0}"; }

# xcdd_read_as BIN RC MSG: the next `defaults read` that finds no `current` file exits RC and prints MSG on stderr.
xcdd_read_as() { printf '%s\n' "$2" > "$1/read-rc"; printf '%s\n' "$3" > "$1/read-msg"; }

# xcdd_once_why CO HOME BIN: one install with BIN's stubs first on PATH. It must write the key once, as the step
# names it. Prints why not, or nothing when it did. The caller sets the read state first.
xcdd_once_why() {
  if ! xcdd_stub_first "$3"; then echo "defaults does not resolve to the stub, so no run"; return; fi
  xcdd_run "$1" "$2" "$3"
  if [ "$xd_rc" -ne 0 ]; then echo "install exit $xd_rc, want 0"
  elif [ "$(xcdd_writes "$3")" -ne 1 ]; then echo "defaults wrote $(xcdd_writes "$3") times, want 1"
  elif ! grep -qxF 'write com.apple.dt.Xcode IDECustomDerivedDataLocation -string DerivedData' "$3/defaults-calls"; then
    echo "the write is not the one the step names: $(grep '^write ' "$3/defaults-calls")"
  fi
}

# xcdd_nowrite_why CO HOME BIN: one install with BIN's stubs first on PATH. It must read the key, finish, and not
# write it. Prints why not, or nothing when it passed. The caller sets the read state first. The read check stops a
# step that never reached defaults from passing as "no write".
xcdd_nowrite_why() {
  if ! xcdd_stub_first "$3"; then echo "defaults does not resolve to the stub, so no run"; return; fi
  xcdd_run "$1" "$2" "$3"
  if [ "$xd_rc" -ne 0 ]; then echo "install exit $xd_rc, want 0"
  elif ! grep -qxF 'read com.apple.dt.Xcode IDECustomDerivedDataLocation' "$3/defaults-calls"; then
    echo "the step did not read the key, so no write proves nothing"
  elif [ "$(xcdd_writes "$3")" -ne 0 ]; then echo "defaults wrote $(xcdd_writes "$3") times after the read, want 0"
  fi
}

# xcdd_control TAG: the control every no-write case runs first. Darwin, the account's own home, and the domain
# missing: the step must write the key once, or a no-write result would prove nothing. The control reads the
# missing-domain text, which install.sh matches, so it fails only when the run itself fails to reach the write.
# (xcdd_absent covers the missing-key text.) Prints the failure, or nothing.
xcdd_control() {
  xc_h=$(new_home); xc_co="$work/$1-control"; xc_bin="$work/$1-control-bin"
  xcdd_checkout "$xc_co"; xcdd_stubs "$xc_bin" Darwin "$xc_h"; xcdd_read_as "$xc_bin" 1 "Domain com.apple.dt.Xcode does not exist"
  if ! xcdd_stub_first "$xc_bin"; then echo "control: defaults does not resolve to the stub, so no run"
  else
    xcdd_run "$xc_co" "$xc_h" "$xc_bin"
    if [ "$(xcdd_writes "$xc_bin")" -ne 1 ]; then echo "control: a Darwin run with the key absent wrote $(xcdd_writes "$xc_bin") times, want 1"; fi
  fi
  rm -rf "$xc_h"
}

# xcdd_verdict NAME WHY: ok when WHY is empty, else one bad line naming WHY.
xcdd_verdict() { if [ -n "$2" ]; then bad "$1" "$2"; else ok "$1"; fi; }

# The first case: a Darwin run with the key absent writes it once, as the step names it.
xcdd_absent() {
  name="xcdd_absent: Darwin, key absent, own home: one write of IDECustomDerivedDataLocation to DerivedData"
  h=$(new_home); co="$work/xcdd_absent-co"; bin="$work/xcdd_absent-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Darwin "$h"
  why=$(xcdd_once_why "$co" "$h" "$bin")
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# The domain is missing: macOS exits 1 with "Domain ... does not exist", and the step writes the key once.
xcdd_nodomain() {
  name="xcdd_nodomain: Darwin, domain missing, own home: one write of IDECustomDerivedDataLocation to DerivedData"
  h=$(new_home); co="$work/xcdd_nodomain-co"; bin="$work/xcdd_nodomain-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Darwin "$h"; xcdd_read_as "$bin" 1 "Domain com.apple.dt.Xcode does not exist"
  why=$(xcdd_once_why "$co" "$h" "$bin")
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# The key already holds DerivedData: no write, and the step says so.
xcdd_same() {
  name="xcdd_same: Darwin, key already DerivedData: no write, and the step logs that it is already set"
  why=$(xcdd_control xcdd_same)
  h=$(new_home); co="$work/xcdd_same-co"; bin="$work/xcdd_same-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Darwin "$h"; printf '%s\n' DerivedData > "$bin/current"
  xcdd_stub_first "$bin" || why=${why:-"defaults does not resolve to the stub, so no run"}
  if [ -z "$why" ]; then
    xcdd_run "$co" "$h" "$bin"
    if [ "$xd_rc" -ne 0 ]; then why="install exit $xd_rc, want 0"
    elif [ "$(xcdd_writes "$bin")" -ne 0 ]; then why="defaults wrote $(xcdd_writes "$bin") times over the value, want 0"
    elif ! printf '%s\n' "$xd_out" | grep -qF 'Xcode IDECustomDerivedDataLocation is already DerivedData'; then
      why="the step did not log that the key is already DerivedData"
    fi
  fi
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# The key holds another path, a value a person set: no write, and the step logs that it is left as it is.
xcdd_other() {
  name="xcdd_other: Darwin, key set to another path: no write, and the step logs that it is left as it is"
  why=$(xcdd_control xcdd_other)
  h=$(new_home); co="$work/xcdd_other-co"; bin="$work/xcdd_other-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Darwin "$h"; printf '%s\n' /Volumes/Build/DerivedData > "$bin/current"
  xcdd_stub_first "$bin" || why=${why:-"defaults does not resolve to the stub, so no run"}
  if [ -z "$why" ]; then
    xcdd_run "$co" "$h" "$bin"
    if [ "$xd_rc" -ne 0 ]; then why="install exit $xd_rc, want 0"
    elif [ "$(xcdd_writes "$bin")" -ne 0 ]; then why="defaults wrote $(xcdd_writes "$bin") times over another value, want 0"
    elif ! printf '%s\n' "$xd_out" | grep -qF 'is already set to /Volumes/Build/DerivedData, so it is left as it is'; then
      why="the step did not log that the other value is left as it is"
    fi
  fi
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# A Linux uname: the step does not run, so no write.
xcdd_linux() {
  name="xcdd_linux: Linux, key absent: no write"
  why=$(xcdd_control xcdd_linux)
  h=$(new_home); co="$work/xcdd_linux-co"; bin="$work/xcdd_linux-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Linux "$h"
  xcdd_stub_first "$bin" || why=${why:-"defaults does not resolve to the stub, so no run"}
  if [ -z "$why" ]; then
    xcdd_run "$co" "$h" "$bin"
    if [ "$xd_rc" -ne 0 ]; then why="install exit $xd_rc, want 0"
    elif [ "$(xcdd_writes "$bin")" -ne 0 ]; then why="defaults wrote $(xcdd_writes "$bin") times under Linux, want 0"
    fi
  fi
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# A cloud session (--cloud), Darwin, key absent: the step does not run, so no write.
xcdd_cloud() {
  name="xcdd_cloud: Darwin cloud session, key absent: no write"
  why=$(xcdd_control xcdd_cloud)
  h=$(new_home); bin="$work/xcdd_cloud-bin"; cwd="$work/xcdd_cloud-cwd"; mkdir -p "$cwd" "$work/xcdd_cloud-tr"
  xcdd_stubs "$bin" Darwin "$h"; make_curl_stub "$bin"
  xcdd_stub_first "$bin" || why=${why:-"defaults does not resolve to the stub, so no run"}
  if [ -z "$why" ]; then
    cloud_install "$h" "$cwd" "$bin" "" CLAUDE_SETTINGS_TEMP_ROOTS="$work/xcdd_cloud-tr"
    if [ "$rc" -ne 0 ]; then why="cloud install exit $rc, want 0"
    elif [ "$(xcdd_writes "$bin")" -ne 0 ]; then why="defaults wrote $(xcdd_writes "$bin") times in a cloud session, want 0"
    fi
  fi
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# HOME is not the account's home (dscl names another): no write, and the step says it left the key alone.
xcdd_foreign() {
  name="xcdd_foreign: Darwin, key absent, HOME not the account's home: no write, and the step logs it"
  why=$(xcdd_control xcdd_foreign)
  h=$(new_home); co="$work/xcdd_foreign-co"; bin="$work/xcdd_foreign-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Darwin "$h/elsewhere"
  xcdd_stub_first "$bin" || why=${why:-"defaults does not resolve to the stub, so no run"}
  if [ -z "$why" ]; then
    xcdd_run "$co" "$h" "$bin"
    if [ "$xd_rc" -ne 0 ]; then why="install exit $xd_rc, want 0"
    elif [ "$(xcdd_writes "$bin")" -ne 0 ]; then why="defaults wrote $(xcdd_writes "$bin") times with a foreign HOME, want 0"
    elif ! printf '%s\n' "$xd_out" | grep -qF "HOME is not this account's home"; then
      why="the step did not log that HOME is not the account's home"
    fi
  fi
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# defaults read fails another way (exit 2, not the missing-key exit 1): no write, and the install still finishes.
xcdd_readfail() {
  name="xcdd_readfail: Darwin, defaults read fails another way: no write, and the install does not abort"
  why=$(xcdd_control xcdd_readfail)
  h=$(new_home); co="$work/xcdd_readfail-co"; bin="$work/xcdd_readfail-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Darwin "$h"; : > "$bin/read-other-fail"
  [ -n "$why" ] || why=$(xcdd_nowrite_why "$co" "$h" "$bin")
  if [ -z "$why" ] && [ ! -e "$h/.claude-cfg/.claude-settings-installed" ]; then why="the install stopped before its last step"; fi
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# defaults read exits 1 with a text that is neither the missing-key nor the missing-domain text: no write.
xcdd_exit1_other() {
  name="xcdd_exit1_other: Darwin, defaults read exits 1 with other text: no write"
  why=$(xcdd_control xcdd_exit1_other)
  h=$(new_home); co="$work/xcdd_exit1_other-co"; bin="$work/xcdd_exit1_other-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Darwin "$h"; xcdd_read_as "$bin" 1 "Error: the preferences file could not be parsed."
  [ -n "$why" ] || why=$(xcdd_nowrite_why "$co" "$h" "$bin")
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# defaults read exits 2 with the missing-domain text. install.sh matches that text, so only the exit code keeps the
# step from writing: a case with the missing-key text would pass on either half of the guard.
xcdd_exit2_missing() {
  name="xcdd_exit2_missing: Darwin, defaults read exits 2 with the missing-domain text: no write"
  why=$(xcdd_control xcdd_exit2_missing)
  h=$(new_home); co="$work/xcdd_exit2_missing-co"; bin="$work/xcdd_exit2_missing-bin"
  xcdd_checkout "$co"; xcdd_stubs "$bin" Darwin "$h"; xcdd_read_as "$bin" 2 "Domain com.apple.dt.Xcode does not exist"
  [ -n "$why" ] || why=$(xcdd_nowrite_why "$co" "$h" "$bin")
  xcdd_verdict "$name" "$why"; rm -rf "$h"
}

# The runner's own HOME is a default home too, so a case that runs git without its own HOME (the
# session_start.sh cases) gets the same redirect as every other case.
default_home "$work/runner-home"; HOME="$work/runner-home"; export HOME

# reg_check1 is not an install case. It fails when a run here could reach the real user Environment key: either the
# suite stub is not first on PATH, so reg.exe would be the real tool, or a run wrote the default key through the stub,
# so that run had no CLAUDE_SETTINGS_USER_ENV_KEY override. It reads what the runs before it left, so it runs last.
reg_check1() {
  name="reg_check1: no run here reaches the real user PATH: the reg.exe stub is first, and no run wrote the default key"
  first=$(env -i PATH="${PATH:-}" sh -c 'command -v reg.exe' 2>/dev/null)
  if [ "$first" != "$work/reg-stub/reg.exe" ]; then
    bad "$name" "reg.exe resolves to [$first], not the suite stub [$work/reg-stub/reg.exe]: a run here would reach the real tool"
    return
  fi
  leaked=$(reg_stub_default_key_calls "$work/reg-stub")
  if [ -n "$leaked" ]; then
    bad "$name" "$(printf '%s\n' "$leaked" | grep -c .) stub call(s) named the default key HKCU\\Environment: a run had no CLAUDE_SETTINGS_USER_ENV_KEY override"
  else
    ok "$name"
  fi
}

# ---- mvretry1, mvretry2, mvretry3: a landing rename that fails is retried (mv_retry in install.sh) -----------------------
# mv_retry makes 8 tries with waits of 0.1, 0.2, 0.4, 0.8, 1.6, 3.2 and 3.2 s (about 9.5 s), because Windows refuses a
# rename over a file a reader holds open, and a scanner or editor lets go within seconds. These cases check that a
# refused rename is retried until it lands, and that a rename refused on every try fails. A first
# local landing renames a new link over a name that does not exist yet, so mv_retry is the only retry on that path.
# make_mv_flaky_bin DIR DEST_GLOB FAILS: a mv stub. Its first FAILS calls whose destination (the last argument) matches
# DEST_GLOB are refused, one line each in DIR/refused. Every other call, and every call after the count, runs the real
# mv, so FAILS 0 is a plain mv that a rerun can use.
make_mv_flaky_bin() {
  mkdir -p "$1"
  cat > "$1/mv" <<EOF
#!/bin/sh
for a in "\$@"; do d="\$a"; done
case "\$d" in
  $2)
    n=0; [ -f "$1/refused" ] && n=\$(wc -l < "$1/refused" | tr -d ' ')
    if [ "\$n" -lt $3 ]; then echo "\$d" >> "$1/refused"; echo "mv: injected transient failure" >&2; exit 1; fi ;;
esac
exec "$REAL_MV" "\$@"
EOF
  chmod +x "$1/mv"
}

# mvretry_case NAME SHIPPED_REL DEST_GLOB: a first local run whose landing rename of SHIPPED_REL is refused twice, then
# allowed, lands the file and exits 0. The refusals are counted, and the content is read back through the landed name.
mvretry_case() {
  name="$1: a landing rename of $2 refused twice, then allowed, lands it and exits 0"
  co="$work/$1-checkout"
  make_checkout "$co" "# $1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$(dirname "$co/$2")"
  printf 'v1\n' > "$co/$2"
  ( cd "$co" && git add -A && git commit -q -m "$1" )
  h=$(new_home); cfg="$h/.claude-cfg"
  flaky="$work/$1-bin"; make_mv_flaky_bin "$flaky" "$3" 2
  out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$flaky:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc=$?
  refused=0; [ -f "$flaky/refused" ] && refused=$(wc -l < "$flaky/refused" | tr -d ' ')
  got=$(cat "$cfg/$2" 2>/dev/null)
  if [ "$refused" -lt 1 ]; then
    bad "$name" "scope: the injected rename failure never happened, so the case proves nothing: $out"
  elif [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc, want 0: $out"
  elif [ "$refused" -ne 2 ]; then
    bad "$name" "the rename was refused $refused time(s), want exactly 2"
  elif [ "$got" != v1 ]; then
    bad "$name" "$cfg/$2 reads [$got] after the retry, want [v1]"
  else
    ok "$name"
  fi
  rm -rf "$h" "$co" "$flaky"
}
mvretry1() { mvretry_case mvretry1 agents/sample.md '*/agents/sample.md'; }
# The skill row: a skill folder is landed by one rename of the folder, so the same retry covers it.
mvretry2() { mvretry_case mvretry2 skills/sample-skill/SKILL.md '*/skills/sample-skill'; }

# mvretry3: the rerun twin of the retired skill-recover cases. A skill folder whose landing rename is refused on every
# try fails run 1 with a non-zero exit. A rerun with the rename allowed lands the skill and exits 0.
mvretry3() {
  name="mvretry3: a skill folder whose landing rename is refused on every try fails run 1, and a rerun with the rename allowed lands it"
  co="$work/mvretry3-checkout"
  make_checkout "$co" "# mvretry3 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$co/skills/sample-skill"
  printf 'v1\n' > "$co/skills/sample-skill/SKILL.md"
  ( cd "$co" && git add -A && git commit -q -m skill1 )
  h=$(new_home); cfg="$h/.claude-cfg"
  stuck="$work/mvretry3-stuck-bin"; make_mv_flaky_bin "$stuck" '*/skills/sample-skill' 100
  out1=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$stuck:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc1=$?
  refused1=0; [ -f "$stuck/refused" ] && refused1=$(wc -l < "$stuck/refused" | tr -d ' ')
  if [ "$refused1" -lt 1 ]; then
    bad "$name" "scope: run 1 never refused the skill rename, so the case proves nothing: $out1"
  elif [ "$refused1" -ne 8 ]; then
    bad "$name" "run 1 tried the refused skill rename $refused1 times, want exactly 8 (mv_retry backoff budget)"
  elif [ "$rc1" -eq 0 ]; then
    bad "$name" "run 1 exited 0 although the skill rename was refused on every try: $out1"
  else
    free="$work/mvretry3-free-bin"; make_mv_flaky_bin "$free" '*/skills/sample-skill' 0
    out2=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$free:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc2=$?
    got=$(cat "$cfg/skills/sample-skill/SKILL.md" 2>/dev/null)
    if [ "$rc2" -ne 0 ]; then bad "$name" "run 2 exited $rc2 after the rename was allowed: $out2"
    elif [ "$got" != v1 ]; then bad "$name" "run 2 left the skill reading [$got], want [v1]"
    else ok "$name"; fi
  fi
  rm -rf "$h" "$co" "$work/mvretry3-stuck-bin" "$work/mvretry3-free-bin"
}

# ---- copyfallback1: under a Windows uname with every symlink refused, a local run lands copies -----------------------
# install.sh falls back to a copy when a link cannot be made, under a Windows uname (probe_links). A refused link must not
# fail the run there. The claim is Windows only: a refused link on Linux still fails the run.
# copy_of REL SRC_DIR CFG: CFG/REL is a regular file, not a link, with the bytes of SRC_DIR/REL.
copy_of() { [ -f "$3/$1" ] && [ ! -L "$3/$1" ] && cmp -s "$2/$1" "$3/$1"; }
copyfallback1() {
  name="copyfallback1: under a Windows uname with every symlink refused, a local run lands each shipped file as a copy with its bytes, exits 0 and probes for a link once; a rerun after a source change updates the copies, drops a file the source dropped, and never renames the skill folder away"
  co="$work/copyfallback1-checkout"
  make_checkout "$co" "# copyfallback1 content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$co/skills/sample-skill"
  printf 'agent v1\n' > "$co/agents/sample.md"
  printf 'skill v1\n' > "$co/skills/sample-skill/SKILL.md"
  printf 'old v1\n' > "$co/skills/sample-skill/old.md"
  ( cd "$co" && git add -A && git commit -q -m copyfallback1 )
  h=$(new_home); cfg="$h/.claude-cfg"
  uname_bin="$work/copyfallback1-uname"; make_uname_stub "$uname_bin" MINGW64_NT-10.0-26200
  ln_bin="$work/copyfallback1-ln"; make_fake_ln_bin "$ln_bin" '*'
  mv_bin="$work/copyfallback1-mv"

  # Control: the same checkout under the same faked uname, with a working ln, exits 0. So a red below is the refused link.
  ctl_h=$(new_home)
  ctl_out=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$uname_bin:$PATH" HOME="$ctl_h" CLAUDE_CONFIG_DIR="$ctl_h/.claude-cfg" bash ./install.sh 2>&1); ctl_rc=$?
  rm -rf "$ctl_h"

  out1=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$ln_bin:$uname_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc1=$?
  refused1=0; [ -f "$ln_bin/refused" ] && refused1=$(wc -l < "$ln_bin/refused" | tr -d ' ')
  probes1=$(grep -c cs-linkprobe "$ln_bin/refused" 2>/dev/null); probes1=${probes1:-0}
  if [ "$ctl_rc" -ne 0 ]; then
    bad "$name" "control: with a working ln, the faked Windows uname run exited $ctl_rc, want 0: $ctl_out"
  elif [ "$refused1" -lt 1 ]; then
    bad "$name" "scope: ln refused no link in run 1, so the case proves nothing: $out1"
  elif [ "$probes1" -ne 1 ]; then
    bad "$name" "run 1 probed for a link $probes1 times, want 1: the probe runs once per run"
  elif [ "$rc1" -ne 0 ]; then
    bad "$name" "run 1 exited $rc1, want 0: $out1"
  elif ! copy_of agents/sample.md "$co" "$cfg"; then
    bad "$name" "run 1: agents/sample.md is not a regular file with its bytes under $cfg"
  elif ! copy_of skills/sample-skill/SKILL.md "$co" "$cfg"; then
    bad "$name" "run 1: skills/sample-skill/SKILL.md is not a regular file with its bytes under $cfg"
  elif [ -L "$cfg/skills/sample-skill" ]; then
    bad "$name" "run 1: skills/sample-skill is a link, want a copy of the folder"
  else
    printf 'agent v2\n' > "$co/agents/sample.md"
    printf 'skill v2\n' > "$co/skills/sample-skill/SKILL.md"
    ( cd "$co" && git rm -q skills/sample-skill/old.md && git add -A && git commit -q -m copyfallback2 )
    # The rename stub refuses every rename onto the skill name. A refresh in place makes none, so the name never goes absent.
    make_mv_flaky_bin "$mv_bin" '*/skills/sample-skill' 100
    out2=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$mv_bin:$ln_bin:$uname_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc2=$?
    if [ -s "$mv_bin/refused" ]; then
      bad "$name" "run 2 renamed onto skills/sample-skill, which the stub refused: the folder was swapped, not refreshed in place, so its name went absent during the run"
    elif [ "$rc2" -ne 0 ]; then
      bad "$name" "run 2 exited $rc2, want 0: $out2"
    elif ! copy_of agents/sample.md "$co" "$cfg"; then
      bad "$name" "run 2: agents/sample.md is not a regular file with the v2 bytes under $cfg"
    elif ! copy_of skills/sample-skill/SKILL.md "$co" "$cfg"; then
      bad "$name" "run 2: skills/sample-skill/SKILL.md is not a regular file with the v2 bytes under $cfg"
    elif [ -e "$cfg/skills/sample-skill/old.md" ]; then
      bad "$name" "run 2 left skills/sample-skill/old.md, which the source dropped"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h" "$co" "$uname_bin" "$ln_bin" "$mv_bin"
}

# ---- copystall1, linkstall1: a copy-mode rerun under a Windows uname with every link refused keeps each hooks name present through a stalled rename ----
# Run 1 lands the set as copies. Run 2 refreshes it from changed sources, held before its second guard rename by the make_swap_bin
# mv stall. Every hooks name is read in a loop while the hold lasts. A landing that removes its destination first (the mutant
# rm -rf "$ll_dest" in land_link's copy-mode branch) leaves that name absent for the whole hold. The shipped rename never does.
# linkstall1 first makes guard_core.py at DEST a link to a file, so the rename replaces a file link. The mutant that drops the
# [ -d ] test removes that link before the rename, so the name goes absent during the hold. copystall1 has no link, so it does
# not catch that mutant. A machine that cannot make a real link skips linkstall1 (NO_SYMLINK_REASON).
stall_rerun_case() {
  sr_name="$1"; sr_link="$2"
  co="$work/$sr_name-checkout"
  make_checkout "$co" "# $sr_name content"
  cp "$INSTALL_SH" "$co/install.sh"
  printf '# guard one v1\n' > "$co/hooks/guard.py"
  printf '# guard two v1\n' > "$co/hooks/guard_core.py"
  printf '# plain hook v1\n' > "$co/hooks/notify.sh"
  ( cd "$co" && git add -A && git commit -q -m "$sr_name" )
  h=$(new_home); cfg="$h/.claude-cfg"
  uname_bin="$work/$sr_name-uname"; make_uname_stub "$uname_bin" MINGW64_NT-10.0-26200
  ln_bin="$work/$sr_name-ln"; make_fake_ln_bin "$ln_bin" '*'
  swap_bin="$work/$sr_name-swap"; make_swap_bin "$swap_bin"
  ev="$work/$sr_name-events"; : > "$ev"
  target="$work/$sr_name-target"
  names=""; for f in "$co"/hooks/*; do names="$names ${f##*/}"; done

  out1=$(cd "$co" && env -i "$REG_STUB_ENV" PATH="$ln_bin:$uname_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" bash ./install.sh 2>&1); rc1=$?
  refused1=0; [ -f "$ln_bin/refused" ] && refused1=$(wc -l < "$ln_bin/refused" | tr -d ' ')
  stale1=""; for f in $names; do copy_of "hooks/$f" "$co" "$cfg" || stale1="$stale1 $f"; done

  printf '# guard one v2\n' > "$co/hooks/guard.py"
  printf '# guard two v2\n' > "$co/hooks/guard_core.py"
  printf '# plain hook v2, longer\n' > "$co/hooks/notify.sh"
  ( cd "$co" && git add -A && git commit -q -m "$sr_name-2" )
  # The suite's probe runs without MSYS, so it reads a copy as no link. MSYS=winsymlinks:nativestrict makes a real link on a
  # Developer Mode account; install.sh sets the same value before its own first ln.
  if [ "$sr_link" = 1 ]; then
    printf '# guard two linked\n' > "$target"
    rm -f "$cfg/hooks/guard_core.py"
    MSYS=winsymlinks:nativestrict ln -sfn "$target" "$cfg/hooks/guard_core.py" 2>/dev/null
    if [ ! -L "$cfg/hooks/guard_core.py" ]; then
      skip "$name" "$NO_SYMLINK_REASON"
      rm -rf "$h" "$co" "$uname_bin" "$ln_bin" "$swap_bin" "$ev" "$target"
      return
    fi
  fi

  ( cd "$co" && env -i "$REG_STUB_ENV" PATH="$swap_bin:$ln_bin:$uname_bin:$PATH" HOME="$h" CLAUDE_CONFIG_DIR="$cfg" SWAP_EVENTS="$ev" SWAP_PAUSE=6 bash ./install.sh ) > "$work/$sr_name-run2" 2>&1 &
  p2=$!
  # Bounded poll until run 2 is held. Then read every hooks name in a loop until the hold ends: reads counts the passes made
  # while paused and not yet resumed, and absent collects each name missing in one of them.
  n=0
  while ! grep -q '^paused' "$ev" && kill -0 "$p2" 2>/dev/null && [ "$n" -lt 3000 ]; do
    n=$((n + 1))
    sleep 0.05
  done
  reads=0; absent=""; n=0
  while grep -q '^paused' "$ev" && ! grep -q '^resumed' "$ev" && kill -0 "$p2" 2>/dev/null && [ "$n" -lt 3000 ]; do
    n=$((n + 1)); reads=$((reads + 1))
    for f in $names; do
      [ -e "$cfg/hooks/$f" ] || case " $absent " in *" $f "*) ;; *) absent="$absent $f" ;; esac
    done
    sleep 0.05
  done
  wait "$p2"; rc2=$?
  stale2=""; for f in $names; do copy_of "hooks/$f" "$co" "$cfg" || stale2="$stale2 $f"; done

  if [ "$rc1" -ne 0 ] || [ -n "$stale1" ]; then
    bad "$name" "setup: run 1 exit $rc1, or a hooks name did not land as a copy of its source:$stale1: $out1"
  elif [ "$refused1" -lt 1 ]; then
    bad "$name" "scope: ln refused no link in run 1, so the run took no copy path and the case proves nothing"
  elif [ "$reads" -lt 1 ]; then
    bad "$name" "precondition: the stall never held a read, so the case proves nothing; run 2 exit $rc2: $(tail -n 3 "$work/$sr_name-run2")"
  elif [ -n "$absent" ]; then
    bad "$name" "hooks name(s) absent while the guard rename was held:$absent"
  elif [ "$rc2" -ne 0 ]; then
    bad "$name" "run 2 exit $rc2: $(tail -n 3 "$work/$sr_name-run2")"
  elif [ -n "$stale2" ]; then
    bad "$name" "run 2 did not land the new copies of:$stale2"
  else
    ok "$name"
  fi
  rm -rf "$h" "$co" "$uname_bin" "$ln_bin" "$swap_bin" "$ev" "$target" "$work/$sr_name-run2"
}

copystall1() {
  name="copystall1: a copy-mode rerun under a Windows uname with every link refused holds every hooks name present while a guard rename is stalled, and lands the new copies"
  stall_rerun_case copystall1 0
}

linkstall1() {
  name="linkstall1: a copy-mode rerun under a Windows uname with every link refused replaces a file link at a hooks name without that name going absent: the link stays present through the stalled rename"
  stall_rerun_case linkstall1 1
}

# ---- winlink_set1..3: a copy-mode run under a Windows uname, with every link refused, lands the guard set whole and stamped ----
# The stub dir holds the uname (with the reg and cygpath stubs) and a refuse-all ln, so the run reaches no real link. Copy
# mode stages the guard set (land_guard_set_open, stage_guard_set), and every flat file it lands is a stamped or plain copy.
# winlink_stubs DIR: the Windows stubs in DIR, and an ln that refuses every call (each one is logged to DIR/refused).
winlink_stubs() { make_uname_stub "$1" MINGW64_NT-10.0-26200; make_fake_ln_bin "$1" '*'; }
# winlink_run CO HOME CFG STUBS: one install.sh run in checkout CO, with the stub dir STUBS first on PATH.
winlink_run() {
  ( cd "$1" && env -i "$REG_STUB_ENV" PATH="$4:$PATH" HOME="$2" CLAUDE_CONFIG_DIR="$3" bash ./install.sh 2>&1 )
}
# winlink_checkout NAME PREP: a checkout at $work/NAME-checkout whose hooks/ holds guard.py and guard_x.py, each with the
# placeholder line a stamp replaces, then PREP's edit of hooks/ (the manifest), committed. Sets wlc_co to the checkout.
winlink_checkout() {
  wlc_co="$work/$1-checkout"
  make_checkout "$wlc_co" "# $1 content"
  cp "$INSTALL_SH" "$wlc_co/install.sh"
  printf '# INSTALL_ID = "uninstalled"\n# guard one\n' > "$wlc_co/hooks/guard.py"
  printf '# INSTALL_ID = "uninstalled"\n# guard x\n' > "$wlc_co/hooks/guard_x.py"
  "$2" "$wlc_co/hooks"
  ( cd "$wlc_co" && git add -A && git commit -q -m "$1" )
}
# winlink_want SRC ID OUT: OUT is SRC with its placeholder line replaced by INSTALL_ID = "ID", the bytes a stamp must give.
winlink_want() { sed "s/^# INSTALL_ID = \"uninstalled\"\$/INSTALL_ID = \"$2\"/" "$1" > "$3"; }
# winlink_id CFG: the INSTALL_ID the flat hooks/guard.py of config folder CFG carries, or nothing.
winlink_id() { sed -n 's/^INSTALL_ID = "\([^"]*\)".*/\1/p' "$1/hooks/guard.py" 2>/dev/null | head -n1; }

# winlink_set1: the flat guard files and the guard.d/<id> set are stamped copies of the source, and the set holds the manifest module.
winlink_set1() {
  name="winlink_set1: a copy-mode run under a Windows uname with every link refused lands hooks/guard.py and guard_x.py stamped with its id, and hooks/guard.d/<id> holds the same stamped files and the manifest module"
  winlink_checkout winlink_set1 guardset_probe_prep
  h=$(new_home); cfg="$h/.claude-cfg"; stubs="$work/winlink_set1-stubs"; winlink_stubs "$stubs"
  out=$(winlink_run "$wlc_co" "$h" "$cfg" "$stubs"); rc=$?
  refused=0; [ -f "$stubs/refused" ] && refused=$(wc -l < "$stubs/refused" | tr -d ' ')
  id=$(winlink_id "$cfg")
  want="$work/winlink_set1-want"; bad_file=""
  if [ "$refused" -lt 1 ]; then
    bad "$name" "scope: no link was refused, so the copy mode never ran: $out"
  elif [ "$rc" -ne 0 ]; then
    bad "$name" "install.sh exited $rc, want 0: $out"
  elif [ -z "$id" ]; then
    bad "$name" "hooks/guard.py has no INSTALL_ID line after the run"
  elif [ -L "$cfg/hooks/guard.py" ]; then
    bad "$name" "hooks/guard.py is a link, want a stamped copy"
  elif [ ! -d "$cfg/hooks/guard.d/$id" ]; then
    bad "$name" "hooks/guard.d/$id is missing: the guard set was not staged under this run's id"
  else
    for m in guard.py guard_x.py zz_manifest_probe.py; do
      winlink_want "$wlc_co/hooks/$m" "$id" "$want"
      cmp -s "$want" "$cfg/hooks/$m" || { bad_file="hooks/$m"; break; }
      cmp -s "$want" "$cfg/hooks/guard.d/$id/$m" || { bad_file="hooks/guard.d/$id/$m"; break; }
    done
    if [ -n "$bad_file" ]; then
      bad "$name" "$bad_file is not the source with its placeholder stamped as INSTALL_ID = \"$id\""
    else
      ok "$name"
    fi
  fi
  rm -rf "$h" "$stubs" "$want"
}

# winlink_set2: a second run keeps the set of the run before it and removes the older sets in hooks/guard.d.
winlink_set2() {
  name="winlink_set2: a second copy-mode run keeps the guard set of the run before it, removes the older sets it finds in hooks/guard.d, and stamps a new id"
  winlink_checkout winlink_set2 guardset_probe_prep
  h=$(new_home); cfg="$h/.claude-cfg"; stubs="$work/winlink_set2-stubs"; winlink_stubs "$stubs"
  out1=$(winlink_run "$wlc_co" "$h" "$cfg" "$stubs"); rc1=$?
  id1=$(winlink_id "$cfg")
  if [ "$rc1" -ne 0 ] || [ -z "$id1" ] || [ ! -d "$cfg/hooks/guard.d/$id1" ]; then
    bad "$name" "scope: run 1 did not land a guard set (exit $rc1): $out1"
  else
    mkdir -p "$cfg/hooks/guard.d/20000101000000999" "$cfg/hooks/guard.d/20000101000000998"
    out2=$(winlink_run "$wlc_co" "$h" "$cfg" "$stubs"); rc2=$?
    id2=$(winlink_id "$cfg")
    kept=$(ls -A "$cfg/hooks/guard.d" | sort | tr '\n' ' ')
    want=$(printf '%s\n%s\n' "$id1" "$id2" | sort | tr '\n' ' ')
    if [ "$rc2" -ne 0 ]; then
      bad "$name" "run 2 exited $rc2, want 0: $out2"
    elif [ -z "$id2" ] || [ "$id2" = "$id1" ]; then
      bad "$name" "run 2 did not stamp a new id: [$id2] after [$id1]"
    elif [ "$kept" != "$want" ]; then
      bad "$name" "hooks/guard.d holds [$kept], want [$want]: the previous set stays one run and the older sets go"
    else
      ok "$name"
    fi
  fi
  rm -rf "$h" "$stubs"
}

# winlink_set3: a guard set that cannot be staged lands no guard file and fails the run. The control is the same checkout with
# one manifest entry, which stages and exits 0, so the failure is the empty manifest and nothing else.
winlink_set3() {
  name="winlink_set3: a copy-mode run whose guard set cannot be staged lands no hooks/guard.py or guard_*.py, leaves no guard.d set, and exits 1"
  h_ok=$(new_home); ok_cfg="$h_ok/.claude-cfg"; ok_stubs="$work/winlink_set3-ok-stubs"; winlink_stubs "$ok_stubs"
  winlink_checkout winlink_set3-ok guardset_probe_prep; ok_co="$wlc_co"
  ok_out=$(winlink_run "$ok_co" "$h_ok" "$ok_cfg" "$ok_stubs"); ok_rc=$?

  h=$(new_home); cfg="$h/.claude-cfg"; stubs="$work/winlink_set3-stubs"; winlink_stubs "$stubs"
  winlink_checkout winlink_set3 guardset_empty_prep
  out=$(winlink_run "$wlc_co" "$h" "$cfg" "$stubs"); rc=$?
  refused=0; [ -f "$stubs/refused" ] && refused=$(wc -l < "$stubs/refused" | tr -d ' ')
  landed=""
  for gf in "$cfg/hooks/guard.py" "$cfg/hooks/guard_"*.py; do
    if [ -e "$gf" ] || [ -L "$gf" ]; then landed="$landed${gf##*/} "; fi
  done
  guardd=$(ls -A "$cfg/hooks/guard.d" 2>/dev/null | tr '\n' ' ')
  if [ "$ok_rc" -ne 0 ]; then
    bad "$name" "control: the same checkout with one manifest entry exited $ok_rc, want 0: $ok_out"
  elif [ "$refused" -lt 1 ]; then
    bad "$name" "scope: no link was refused in the failing run, so the copy mode never ran: $out"
  elif [ "$rc" -ne 1 ]; then
    bad "$name" "the run with an empty guard-set manifest exited $rc, want 1: $out"
  elif [ -n "$landed" ]; then
    bad "$name" "guard files landed although the guard set was not staged: $landed"
  elif [ -n "$guardd" ]; then
    bad "$name" "hooks/guard.d holds [$guardd] after a failed stage, want none"
  else
    ok "$name"
  fi
  rm -rf "$h" "$h_ok" "$stubs" "$ok_stubs"
}

# winlink_force1: CLAUDE_SETTINGS_FORCE_COPY=1 forces copy mode even when links work, as install.sh honours it. The control is
# the same checkout and stubs with no variable, which links the agents folder on a PC whose symlinks work.
# winlink_force_prep HOOKS: the agents folder beside HOOKS gets one file, committed with the checkout.
winlink_force_prep() { mkdir -p "$(dirname "$1")/agents"; printf 'agent v1\n' > "$(dirname "$1")/agents/sample.md"; }
# lf_text_same A B: A and B hold the same text once every CR is dropped. Its one use is the pin's tie to the LF fixture below.
lf_text_same() {
  tr -d '\r' < "$1" > "$work/lf_text_same.a" && tr -d '\r' < "$2" > "$work/lf_text_same.b" && cmp -s "$work/lf_text_same.a" "$work/lf_text_same.b"
  lt_rc=$?
  rm -f "$work/lf_text_same.a" "$work/lf_text_same.b"
  return "$lt_rc"
}
# The forced run lands from the pinned checkout $wlc_co-live, which force_main_branch makes possible: git checks that worktree
# out with the autocrlf of this machine (CRLF here), while the fixture stays LF. So the copy is compared with the pin byte for
# byte, and the pin is tied to the fixture with CRs dropped.
winlink_force1() {
  name="winlink_force1: CLAUDE_SETTINGS_FORCE_COPY=1 makes a run under a Windows uname copy agents/sample.md even when links work"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"
    return
  fi
  winlink_checkout winlink_force1 winlink_force_prep
  force_main_branch "$wlc_co"
  wf_pin="$wlc_co-live"
  h_c=$(new_home); cfg_c="$h_c/.claude-cfg"; stubs_c="$work/winlink_force1-ctl-stubs"
  make_uname_stub "$stubs_c" MINGW64_NT-10.0-26200
  out_c=$(winlink_run "$wlc_co" "$h_c" "$cfg_c" "$stubs_c"); rc_c=$?
  h_f=$(new_home); cfg_f="$h_f/.claude-cfg"; stubs_f="$work/winlink_force1-stubs"
  make_uname_stub "$stubs_f" MINGW64_NT-10.0-26200
  out_f=$(cd "$wlc_co" && env -i "$REG_STUB_ENV" CLAUDE_SETTINGS_FORCE_COPY=1 PATH="$stubs_f:$PATH" HOME="$h_f" \
    CLAUDE_CONFIG_DIR="$cfg_f" bash ./install.sh 2>&1); rc_f=$?
  if [ "$rc_c" -ne 0 ]; then
    bad "$name" "scope: the control run exited $rc_c, want 0: $out_c"
  elif [ ! -L "$cfg_c/agents/sample.md" ]; then
    bad "$name" "scope: the control run with links working and no force variable did not link agents/sample.md: $out_c"
  elif [ "$rc_f" -ne 0 ]; then
    bad "$name" "the forced run exited $rc_f, want 0: $out_f"
  elif [ -L "$cfg_f/agents/sample.md" ]; then
    bad "$name" "agents/sample.md is a link after CLAUDE_SETTINGS_FORCE_COPY=1, want a copy: the variable is not honoured"
  elif [ ! -f "$wf_pin/agents/sample.md" ]; then
    bad "$name" "scope: the installer did not land from the pinned checkout $wf_pin, which holds no agents/sample.md"
  elif ! lf_text_same "$wlc_co/agents/sample.md" "$wf_pin/agents/sample.md"; then
    bad "$name" "scope: the pinned checkout's agents/sample.md has other text than the source, so the pin is not the fixture"
  elif ! cmp -s "$wf_pin/agents/sample.md" "$cfg_f/agents/sample.md"; then
    bad "$name" "agents/sample.md in the forced run is not the bytes of the pinned checkout it lands from"
  else
    ok "$name"
  fi
  rm -rf "$h_c" "$h_f" "$stubs_c" "$stubs_f"
}

# ---- Pointer write cases: a local run rewrites ~/.claude/CLAUDE.md only when its content must change ----
# ptr_mtime: a file's modification time in epoch seconds, empty when unreadable. GNU stat (Linux, Git Bash) is tried first,
# since GNU reads -f as file system status; BSD stat (macOS) has no -c.
ptr_mtime() { stat -c %Y "$1" 2>/dev/null || stat -f %m "$1" 2>/dev/null; }

ptr_case_keep() {
  name="ptr_keep: a second local install leaves an unchanged pointer file untouched"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/ptr-keep-checkout"
  make_checkout "$co" "# ptr_keep content"
  cp "$INSTALL_SH" "$co/install.sh"

  out1=$(run_local_install "$co" "$h" "$cfg"); rc1=$?
  before=$(cat "$cfg/CLAUDE.md" 2>/dev/null)
  touch -t 200101010000 "$cfg/CLAUDE.md"; rct=$?
  old=$(ptr_mtime "$cfg/CLAUDE.md")
  out2=$(run_local_install "$co" "$h" "$cfg"); rc2=$?
  after=$(cat "$cfg/CLAUDE.md" 2>/dev/null)
  new=$(ptr_mtime "$cfg/CLAUDE.md")

  if [ $rc1 -ne 0 ] || [ $rc2 -ne 0 ]; then
    bad "$name" "install.sh exited rc1=$rc1 rc2=$rc2: $out1 / $out2"
  elif [ -z "$before" ] || [ "$before" != "$after" ]; then
    bad "$name" "pointer content changed between runs: [$before] -> [$after]"
  elif [ $rct -ne 0 ]; then
    bad "$name" "scope: touch could not set an old time on the pointer file (exit $rct)"
  elif [ -z "$old" ] || [ -z "$new" ]; then
    bad "$name" "scope: could not read the pointer file's modification time: before [$old], after [$new]"
  elif [ "$old" != "$new" ]; then
    bad "$name" "unchanged pointer file was rewritten: mtime $old -> $new"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

ptr_case_differs() {
  name="ptr_differs: a CLAUDE.md holding another line is rewritten to the pointer"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/ptr-differs-checkout"
  make_checkout "$co" "# ptr_differs content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg"
  printf 'something else\n' > "$cfg/CLAUDE.md"

  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  got=$(cat "$cfg/CLAUDE.md" 2>/dev/null)

  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$got" = "something else" ] || [ -z "$got" ]; then
    bad "$name" "file was not rewritten to the pointer: [$got]"
  else
    case "$got" in
      @*/CLAUDE.md) ok "$name" ;;
      *) bad "$name" "file does not hold a pointer line: [$got]" ;;
    esac
  fi
  rm -rf "$h"
}

# ptr_line_of: the pointer line a local install writes, read back from a first run in a scratch config.
ptr_line_of() {
  # $1 = checkout, $2 = scratch home: runs a first install and prints the pointer line it wrote
  run_local_install "$1" "$2" "$2/.claude-cfg" >/dev/null; head -n 1 "$2/.claude-cfg/CLAUDE.md"
}

ptr_case_nonl() {
  name="ptr_nonl: a CLAUDE.md holding the pointer with no trailing newline is rewritten to pointer plus newline"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/ptr-nonl-checkout"
  make_checkout "$co" "# ptr_nonl content"
  cp "$INSTALL_SH" "$co/install.sh"
  ptr=$(ptr_line_of "$co" "$h")
  printf '%s' "$ptr" > "$cfg/CLAUDE.md"
  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  want=$(printf '%s\nx' "$ptr")
  got=$(cat "$cfg/CLAUDE.md"; printf x)
  if [ -z "$ptr" ]; then
    bad "$name" "scope: the first install wrote no pointer line: $out"
  elif [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$got" != "$want" ]; then
    bad "$name" "file is not the pointer line plus one newline: [$got]"
  elif [ -e "$cfg/CLAUDE.md.new" ]; then
    bad "$name" "CLAUDE.md.new was left behind"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

ptr_case_crlf() {
  name="ptr_crlf: a CLAUDE.md holding the pointer with a CRLF ending is rewritten to the LF pointer"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/ptr-crlf-checkout"
  make_checkout "$co" "# ptr_crlf content"
  cp "$INSTALL_SH" "$co/install.sh"
  ptr=$(ptr_line_of "$co" "$h")
  printf '%s\r\n' "$ptr" > "$cfg/CLAUDE.md"
  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  want=$(printf '%s\nx' "$ptr")
  got=$(cat "$cfg/CLAUDE.md"; printf x)
  if [ -z "$ptr" ]; then
    bad "$name" "scope: the first install wrote no pointer line: $out"
  elif [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ "$got" != "$want" ]; then
    bad "$name" "CRLF file was not rewritten to the LF pointer: [$got]"
  elif [ -e "$cfg/CLAUDE.md.new" ]; then
    bad "$name" "CLAUDE.md.new was left behind"
  else
    ok "$name"
  fi
  rm -rf "$h"
}

ptr_case_busy() {
  name="ptr_busy: a pointer rename refused twice, then allowed, lands the pointer and exits 0"
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/ptr-busy-checkout"
  make_checkout "$co" "# ptr_busy content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg"
  printf 'something else\n' > "$cfg/CLAUDE.md"
  flaky="$work/ptr-busy-bin"; make_mv_flaky_bin "$flaky" '*/CLAUDE.md' 2
  out=$(run_local_install "$co" "$h" "$cfg" "$flaky"); rc=$?
  refused=0; [ -f "$flaky/refused" ] && refused=$(wc -l < "$flaky/refused" | tr -d ' ')
  got=$(cat "$cfg/CLAUDE.md" 2>/dev/null)
  if [ "$refused" -lt 1 ]; then
    bad "$name" "scope: the injected rename failure never happened, so the case proves nothing: $out"
  elif [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc, want 0 (rename refused $refused time(s)): $out"
  else
    case "$got" in
      @*/CLAUDE.md) ok "$name" ;;
      *) bad "$name" "file does not hold the pointer after the retry: [$got]" ;;
    esac
  fi
  rm -rf "$h" "$flaky"
}

ptr_case_link() {
  name="ptr_link: a CLAUDE.md symlink gets the pointer through the link and stays a link"
  if [ "$SYMLINK_CAPABLE" != 1 ]; then
    skip "$name" "$NO_SYMLINK_REASON"; return
  fi
  h=$(new_home); cfg="$h/.claude-cfg"; co="$work/ptr-link-checkout"
  make_checkout "$co" "# ptr_link content"
  cp "$INSTALL_SH" "$co/install.sh"
  mkdir -p "$cfg" "$h/elsewhere"
  printf 'something else\n' > "$h/elsewhere/real.md"
  ln -s "$h/elsewhere/real.md" "$cfg/CLAUDE.md"
  out=$(run_local_install "$co" "$h" "$cfg"); rc=$?
  got=$(cat "$h/elsewhere/real.md" 2>/dev/null)
  if [ $rc -ne 0 ]; then
    bad "$name" "install.sh exited $rc: $out"
  elif [ ! -L "$cfg/CLAUDE.md" ]; then
    bad "$name" "CLAUDE.md is no longer a symlink"
  else
    case "$got" in
      @*/CLAUDE.md) ok "$name" ;;
      *) bad "$name" "the link target does not hold the pointer: [$got]" ;;
    esac
  fi
  rm -rf "$h"
}

# Optional case filter: `sh hooks/test_install_src.sh caseF4 caseF6` runs only those cases.
# ---- cloudgcm1: a cloud install's git fetches carry GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never ----
# install.sh's cloud_git sets both on every fetch it makes. cloud_install runs under env -i, so neither reaches the run from the
# caller. The checkout keeps the GitHub origin that install.sh accepts (checkout_at reads the raw config value first), and an
# insteadOf rewrite sends its fetches to a local bare repo holding main and stable: no fetch reaches the network. The checkout
# is detached, so the install fetches $REF into it (the cloud_git fetch that moves a detached checkout).
cloudgcm1() {
  name="cloudgcm1: a cloud install's git fetches carry GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never"
  h=$(new_home); cfg="$h/.claude-cfg"
  origin="$work/cloudgcm1-origin.git"; co="$work/cloudgcm1-clone"
  git init -q --bare "$origin"
  make_checkout "$co" "# cloudgcm1 content"
  git -C "$co" config "url.$origin.insteadOf" https://github.com/swlshiv/claude-settings.git
  git -C "$co" push -q origin HEAD:refs/heads/main HEAD:refs/heads/stable
  git -C "$co" checkout -q --detach
  seed_pointer "$cfg" "$co"
  cwd="$work/cloudgcm1-cwd"; mkdir -p "$cwd"
  bin="$work/cloudgcm1-bin"; make_curl_stub "$bin"
  # The snippet logs each fetch's prompt settings to git-env.txt beside the shim, then the git call runs as before.
  git_shim "$bin" "$work/cloudgcm1-args.txt" 'case " $* " in *" fetch "*) printf "GIT_TERMINAL_PROMPT=%s GCM_INTERACTIVE=%s %s\n" "${GIT_TERMINAL_PROMPT-unset}" "${GCM_INTERACTIVE-unset}" "$*" >> "$(dirname "$0")/git-env.txt" ;; esac'
  # A proxy that refuses connections: a stray GitHub call then fails at once instead of hanging the run.
  cloud_install "$h" "$cwd" "$bin" main https_proxy=http://127.0.0.1:9 http_proxy=http://127.0.0.1:9
  fetches=$(grep ' fetch ' "$bin/git-env.txt" 2>/dev/null)
  if [ -z "$(printf '%s\n' "$fetches" | grep 'refs/heads/main:')" ]; then
    bad "$name" "scope: the install made no fetch of main, so the case proves nothing: $(install_problems)"
  elif [ -n "$(printf '%s\n' "$fetches" | grep -v '^GIT_TERMINAL_PROMPT=0 ')" ]; then
    bad "$name" "scope: a fetch ran without GIT_TERMINAL_PROMPT=0: $(printf '%s\n' "$fetches" | grep -v '^GIT_TERMINAL_PROMPT=0 ' | head -n 1)"
  elif [ -n "$(printf '%s\n' "$fetches" | grep -v ' GCM_INTERACTIVE=never ')" ]; then
    bad "$name" "a fetch ran without GCM_INTERACTIVE=never: $(printf '%s\n' "$fetches" | grep -v ' GCM_INTERACTIVE=never ' | head -n 1)"
  else ok "$name"
  fi
  rm -rf "$h"
}

# No arguments runs every case. lint/check_unknown_reads_contract.py uses it.
ONLY=" $* "
# POS numbers each run call, so a shard holds the same cases whatever the name filter says.
POS=0
SEEN=" "
run() {
  POS=$((POS + 1))
  SEEN="$SEEN$1 "
  shard_has "$POS" && name_wanted "$1" || return 0
  "$1"
}

run case1
run case2
run case3
run case_origins
run origin_alias1
run case7
run case8
run pointer_case1
run pointer_case2
run pointer_case3
run pointer_case4
run pointer_case5
run pointer_case6
run tempskip_a
run tempskip_b
run tempskip_c
run tempskip_d1
run tempskip_d2
run tempskip_p3
run tempskip_p3c
run tempskip_local1
run tempskip_space1
run tempskip_space_ctl1
run swapkill1
run cloud_tarball_cap1
run cloud_tarball_floor1
run tarball_prune1
run case4
run case5
run case6
run case9
run case10
run prune_case1
run ptr_case_keep
run ptr_case_differs
run ptr_case_nonl
run ptr_case_crlf
run ptr_case_busy
run ptr_case_link
run prune_case2
run prune_case3
run prune_case4
run prune_case5
run prune_case6
run retired_case1
run retired_case2
run retired_case3
run retired_case4
run retired_case5
run retired_case6
run retired_case7
run retired_case7b
run retired_case8
run retired_case9
run retired_case10
run retired_case11
run retired_case12
run retired_case13
run retired_case14
run retired_case15
run retired_case16
run retired_case17
run retired_case18
run skills_case1
run skills_case2
run cloud_settings1
run cloud_settings2
run cloud_startup1
run cloud_startup2
run cloud_startup3
run cloud_startup4
run cloud_startup5
run cloud_startup_local1
run cloud_startup6
run cloud_startup7
run cloud_startup8
run cloud_startup9
run cloud_startup10
run tools_playwright1
run tools_playwright2
run tools_playwright3
run tools_playwright4
run tools_playwright5
run tools_playwright6
run npmskip1
run npmskip2
run npmskip3
run npmskip4
run npmskip5
run npmskip6
run npmskip7
run npmskip8
run npmskip9
run npmskip10
run npmskip11
run readlink1
run relink1
run skills_bak1
run skills_bak2
run skills_bak3
run skills_bak4
run skills_bak5
run skills_bak6
run skills_bak7
run skills_bak8
run skills_bak9
run skills_bak10
run copymode_case1
run backup_case1
run backup_case2
run settings_repeat_case1
run settings_repeat_case2
run settings_repeat_case3
run settings_repeat_case4
run orig_case1
run orig_case2
run bakname_case1
run bakfail_case1
run legacy_case1
run orig_case3
run bin_case1
run bin_case2
run path_case1
run path_case2
run path_case3
run path_case4_cloud
run path_case5_top
run caseF1
run caseF2
run caseF3
run caseF4
run caseF5
run caseF6
run caseF7
run caseF8
run caseF9
run caseF10
run caseF11
run caseF12
run caseG1
run caseG2
run caseG3
run caseG4
run caseG5
run caseG6
run caseG7
run refuse_wt1
run refuse_wt2
run refuse_wt3
run keep_sub1
run refuse_wt4
run refuse_wt5
run refuse_wt6
run refuse_wt7
run refuse_wt8
run refuse_wt9
run refuse_pin1
run refuse_pin2
run refuse_pin3
run keep_wt1
run keep_plain1
run keep_walk1
run keep_walk2
run keep_walk3
run pinned_wt1
run pinoff1
run pinoff2
run pinoff3
run swap1sh
run lock1sh
run lockrm1
run locktrap1
run putfile_nogap1
run guardsw1
run putfile_prose1
run installlog1
run installlog2
run logoffset1
run pinlive1
run pinlive2
run guardset1
run guardset2
run guardset3
run guardset4
run guardset5
run guardset6
run guardset7
run guardset8
run guardset9
run guardset10
run guardset11
run guardset12
run guardset13
run win_sh1
run win_sh2
run win_sh3
run caseK1
run caseK2
run caseK3
run caseK4
run caseK5
run caseK6
run caseK7
run caseK8
run caseK9
run caseK10
run caseK11
run caseK12
run caseK13
run caseK14
run caseK15
run caseK16
run caseK17
run caseK18
run caseK21
run caseK22
run caseK23
run caseK24
run caseK25
run caseK26
run caseK19
run caseP1
run caseP2
run caseP3
run caseP4
run caseP5
run caseR1
run caseR2
run caseR3
run caseR4
run caseR5
run caseL1
run caseL2
run caseL3
run caseL4
run caseM1
run caseM2
run caseM2s
run caseM2i
run caseM3
run caseM4
run caseM5
run caseM6
run caseM7
run caseM8
run caseM9
run caseM10
run caseM11
run caseM12
run caseM13
run caseM14
run caseM15
run caseM16
run caseM17
run caseM18
run caseM19
run caseM20
run caseM21
run caseMR1
run caseMR2
run caseMR3
run pinmove1
run pinmove2
run pinmove3
run pinmove4
run pinmove5
run mergepin1
run mergepin2
run mergepin3
run mergepin4
run mergepin5
run mergepin6
run cloud_stale1
run cloud_stale2
run cloud_stale3
run routecopy1
run routecopy1c
run xcdd_absent
run xcdd_same
run xcdd_other
run xcdd_linux
run xcdd_cloud
run xcdd_foreign
run xcdd_readfail
run xcdd_nodomain
run xcdd_exit1_other
run xcdd_exit2_missing
run win_bin1
run win_appwarn1
run win_appwarn2
run win_appwarn3
run win_appwarn4
run linkfail_exit1
run linkfail_marker1
run localkeep1
run retirefail1
run linkfail_copy1
run win_msys_keep1
run win_msys_once1
run winpath_table
run winpath_twice1
run winpath_override1
run winpath_rc1
run win_cloud_path1
run winclean1
run winclean2
run linkover1
run mvretry1
run mvretry2
run mvretry3
run copyfallback1
run copystall1
run linkstall1
run winlink_set1
run winlink_set2
run winlink_set3
run winlink_force1
run reg_check1
run nest_local1
run nest_cloud1
run nest_prune_local1
run nest_prune_cloud1
run nest_file_way_local
run nest_file_way_cloud
run nest_link_way_local
run nest_link_way_cloud
run nest_link_deep_local
run nest_link_deep_cloud
run nest_own_link_local
run stalelock1
run cloudgcm1

printf '%s passed, %s failed, %s skipped\n' "$PASS" "$FAIL" "$SKIP"
check_names "$SEEN" "$@"
[ "$FAIL" -eq 0 ]
