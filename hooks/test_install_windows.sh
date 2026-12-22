#!/bin/sh
# install.sh under the real Git Bash uname, no uname stub. It runs its local install into a temp HOME, so the default
# target (HOME/.claude) is temp too. Migration step 2a of decision install-sh-stays-off-windows: install.sh runs on
# Windows, and every link it makes runs with MSYS=winsymlinks:nativestrict. Without MSYS, Git Bash copies a file where
# install.sh expects a link, so the shipped file must land as a link. A stub ln records the MSYS each call sees, then
# runs the real ln.
#
#   sh hooks/test_install_windows.sh
#
# Windows only (a MINGW, MSYS or CYGWIN uname); elsewhere it prints SKIP and exits 0. A Windows account that cannot make
# a native symlink prints SKIP and exits 0 too.
# INSTALL_SH_UNDER_TEST runs another copy of install.sh, as in hooks/test_install_src.sh. That suite covers the same
# under a stub uname (win_sh1 to win_sh3), on the Linux checks job and the macOS job in CI.

set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/../lint/_test_git.sh"  # test-run signing opt-out
REPO_ROOT="$(cd "$HERE/.." && pwd)"
INSTALL_SH="${INSTALL_SH_UNDER_TEST:-$REPO_ROOT/install.sh}"
NAME="install.sh under the real Windows uname runs its install, and every link it makes runs with MSYS=winsymlinks:nativestrict"

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) ;;
  *) printf 'SKIP - %s: uname is %s\n' "$NAME" "$(uname -s)"; exit 0 ;;
esac

# One run folder per test run (test-temp-standard): every temp path sits under it.
work=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import _test_temp; print(_test_temp.run_folder())' "$REPO_ROOT/lint") || work=""
[ -n "$work" ] || { printf 'FAIL - %s: lint/_test_temp.py made no run folder\n' "$NAME"; exit 1; }
mkdir -p "$work" || { printf 'FAIL - %s: the run folder could not be made\n' "$NAME"; exit 1; }
# install.sh writes the user PATH to the key CLAUDE_SETTINGS_USER_ENV_KEY names. This run names a throwaway key under
# HKCU\Software, so the real HKCU\Environment Path is never written. Exit deletes that key, and nothing else.
envkey=
cleanup() {
  [ -z "$envkey" ] || MSYS2_ARG_CONV_EXCL='*' reg.exe delete "HKCU\\Software\\claude-settings-test-${work##*/}" /f >/dev/null 2>&1
  rm -rf "$work"
}
trap cleanup EXIT

# A runner that cannot make a native symlink skips. This is the probe of SYMLINK_CAPABLE in hooks/test_install_src.sh, copied
# because that file runs every case and cannot be sourced here. MSYS=winsymlinks:nativestrict makes ln -s fail rather than copy.
probe_t="$work/probe-target"; probe_l="$work/probe-link"
printf 'probe\n' > "$probe_t"
MSYS=winsymlinks:nativestrict ln -sfn "$probe_t" "$probe_l" 2>/dev/null
if [ ! -L "$probe_l" ]; then
  printf 'SKIP - %s: this account cannot create a native symlink (turn on Developer Mode or run elevated on Windows)\n' "$NAME"
  exit 0
fi

# A small clone, so a run that does install finds its checkout and never reaches for the network.
h="$work/home"; co="$work/clone"; bin="$work/bin"
mkdir -p "$h" "$co" "$bin"
tr -d '\r' < "$INSTALL_SH" > "$co/install.sh"   # a CRLF checkout (autocrlf) would stop bash at the first line end
cp "$REPO_ROOT/landed-dirs.txt" "$co/landed-dirs.txt"
sed 's/#.*//; s/[[:space:]]//g' "$co/landed-dirs.txt" | grep -v '^$' | while read -r sub; do mkdir -p "$co/$sub"; done
printf '# fixture\n' > "$co/CLAUDE.md"
printf '{}\n' > "$co/settings.json"
printf '# sample\n' > "$co/agents/sample.md"
( cd "$co" && git init -q -b main && git config user.email t@example.com && git config user.name t \
    && git remote add origin https://github.com/swlshiv/claude-settings.git \
    && git add -A && git commit -q -m init ) || { printf 'FAIL - %s: could not build the fixture clone\n' "$NAME"; exit 1; }

# The log sits outside every folder install.sh lands in.
real_ln=$(command -v ln)
log="$work/msys.log"
printf '#!/bin/sh\necho "${MSYS-unset}" >> "%s"\nexec "%s" "$@"\n' "$log" "$real_ln" > "$bin/ln"
chmod +x "$bin/ln"

envkey='HKCU:\Software\claude-settings-test-'"${work##*/}"
out=$(cd "$co" && env -i PATH="$bin:$PATH" HOME="$h" CLAUDE_SETTINGS_USER_ENV_KEY="$envkey" timeout 60 bash ./install.sh 2>&1)
rc=$?
calls=$(cat "$log" 2>/dev/null | wc -l | tr -d ' ')
other=$(grep -v '^winsymlinks:nativestrict$' "$log" 2>/dev/null | head -n 1)

if [ "$rc" -eq 124 ]; then
  why="did not exit within 60 s"
elif [ "$rc" -ne 0 ]; then
  why="exit $rc, want 0: $out"
elif [ ! -f "$h/.claude/CLAUDE.md" ]; then
  why="no pointer at $h/.claude/CLAUDE.md: the install did not run: $out"
elif [ "${calls:-0}" -eq 0 ]; then
  why="install.sh made no link call, so MSYS was never read"
elif [ -n "$other" ]; then
  why="a link ran with MSYS=$other, want winsymlinks:nativestrict"
elif [ ! -L "$h/.claude/agents/sample.md" ]; then
  why="agents/sample.md is not a link: Git Bash copied it"
else
  printf 'ok   - %s\n' "$NAME"
  exit 0
fi
printf 'FAIL - %s: %s\n' "$NAME" "$why"
exit 1
