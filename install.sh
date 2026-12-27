#!/usr/bin/env bash
# Wire ~/.claude to the files in this repo. Linux/macOS local, and Claude Code cloud sessions.
#
#   Local (from a clone):   bash install.sh
#   Cloud setup script:     fetch cloud-setup.sh (it fetches this file and runs it with --cloud)
#
# What it does:
#   ~/.claude/CLAUDE.md      -> one-line pointer: @<repo>/CLAUDE.md
#   ~/.claude/agents/*.md    -> role definitions (builder, reviewer): local symlinks into the repo
#   ~/.claude/lint/*         -> STE linter and report guard: local symlinks into the repo
#   ~/.claude/hooks/*        -> PreToolUse guard + session-start line: local symlinks into the repo
#   ~/.claude/skills/<name>  -> one whole-directory symlink per shipped skill, local
#   ~/.claude/settings.json  -> local: regular file, written in place from <repo>/settings.json
#                               cloud: generated copy of settings.json plus a SessionStart hook
#                                      that re-runs this script, so every new cloud session pulls
#                                      the latest files from GitHub.
#   Cloud: every name above is a link through ~/.claude/.cs-current to the whole copied set of this run,
#   ~/.claude/installs/<id> (see "cloud: one generation per run" below).
#   Xcode DerivedData        -> macOS local only: one `defaults write` makes it Relative, a build folder
#                               beside its workspace, so it goes with its checkout (see "Xcode DerivedData").
set -u

# Under Git Bash, `ln -s` copies a file unless MSYS says to make a real link. `nativestrict` makes a link that cannot be
# made fail where a plain setting would copy: expected from the Cygwin MSYS docs, unmeasured here. A value of the person's
# own stays, with this setting added after it. Set before any link is made (decision install-sh-stays-off-windows).
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    IS_WINDOWS=1
    case " ${MSYS:-} " in
      *" winsymlinks:nativestrict "*) ;;
      *) MSYS="${MSYS:+$MSYS }winsymlinks:nativestrict" ;;
    esac
    export MSYS ;;
  *) IS_WINDOWS=0 ;;
esac

# Every git call below reads the source checkout, a mirror or a fresh clone, never the caller's repo. A caller's
# GIT_DIR or GIT_WORK_TREE would override `git -C`, so --git-dir and --git-common-dir would both name the caller's
# repo and a linked worktree would read as unlinked (decision install-refuses-linked-tree).
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR

REPO="swlshiv/claude-settings"
REF="${CLAUDE_SETTINGS_REF:-stable}"   # stable: the branch sessions install from. CLAUDE_SETTINGS_REF=main is the recovery.
RAW_BASE="https://raw.githubusercontent.com/${REPO}"
RAW="${RAW_BASE}/${REF}"
TARBALL="https://github.com/${REPO}/archive/refs/heads/${REF}.tar.gz"
CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"

SCRIPT_T0=$(date +%s)
CLOUD=0
[ "${1:-}" = "--cloud" ] && CLOUD=1
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] && CLOUD=1

log() { printf 'claude-settings: %s\n' "$*"; }

# Exact match for a git origin URL against $REPO on github.com, not a substring test and
# not host-agnostic. Trims trailing whitespace/newline and a trailing slash, drops a
# trailing ".git", then requires the host to be exactly "github.com" and the remaining
# path to be exactly "$REPO" (not merely to end with it). Matches:
#   https://github.com/swlshiv/claude-settings.git      (and without .git)
#   git@github.com:swlshiv/claude-settings.git          (and without .git)
#   ssh://git@github.com:22/swlshiv/claude-settings.git
# and rejects the old owner's name (shivinate7), a different host (gitlab.com),
# extra leading path segments
# (github.com/mirror/swlshiv/claude-settings), and anything with no recognizable
# host at all (a bare relative path, a file:// URL). Case is not folded: an origin
# spelled "GITHUB.COM" is rejected too, the safe direction for a mismatch.
origin_matches_repo() {
  o=$(printf '%s' "$1" | tr -d '\r\n')
  o=$(printf '%s' "$o" | sed -e 's/[[:space:]]*$//')
  o="${o%/}"
  o="${o%.git}"
  o="${o%/}"

  case "$o" in
    *://*)
      rest="${o#*://}"
      rest="${rest#*@}"
      host="${rest%%/*}"
      host="${host%%:*}"
      path="${rest#*/}"
      ;;
    *@*:*)
      rest="${o#*@}"
      host="${rest%%:*}"
      path="${rest#*:}"
      ;;
    *)
      return 1
      ;;
  esac

  [ "$host" = "github.com" ] || return 1
  [ "$path" = "$REPO" ]
}

# A candidate directory is this repo's checkout only if: it is inside a git worktree,
# that worktree's origin matches $REPO exactly, and it carries the two files install.sh
# always needs. Prints the toplevel and returns 0 on match, prints nothing and returns
# 1 otherwise.
checkout_at() {
  cand="$1"
  [ -n "$cand" ] || return 1
  top=$(git -C "$cand" rev-parse --show-toplevel 2>/dev/null) || return 1
  [ -n "$top" ] || return 1
  # The config value first, as written. An alias such as gh:owner/repo names the repo only through insteadOf, which
  # `remote get-url` applies, so a raw value that does not match is read again that way.
  origin=$(git -C "$top" config --get remote.origin.url 2>/dev/null) || return 1
  if ! origin_matches_repo "$origin"; then
    origin=$(git -C "$top" remote get-url origin 2>/dev/null) || return 1
    origin_matches_repo "$origin" || return 1
  fi
  [ -f "$top/CLAUDE.md" ] || return 1
  [ -f "$top/settings.json" ] || return 1
  printf '%s' "$top"
}

# True when DIR sits under a temp folder, or has a "scratchpad" component, by its physical path. A clone
# there is a session's scratch copy: taking it as the source would point ~/.claude at a folder that is
# swept away. $TMPDIR is always tested, as one whole path: it may hold a space, so it stays out of the split
# list. CLAUDE_SETTINGS_TEMP_ROOTS (space-separated) replaces only the fixed roots when set, never TMPDIR; the
# scratchpad rule holds either way. Each root is tried as written and by its physical path (macOS /tmp is
# a link to /private/tmp).
under_temp() {
  UT_SCRATCH=0
  ut_p=$(cd "$1" 2>/dev/null && pwd -P) || return 1
  case "/$ut_p/" in */scratchpad/*) UT_SCRATCH=1; return 0 ;; esac
  under_root_of "$ut_p" "${TMPDIR:-}" && return 0
  if [ -n "${CLAUDE_SETTINGS_TEMP_ROOTS:-}" ]; then
    ut_roots="$CLAUDE_SETTINGS_TEMP_ROOTS"
  else
    ut_roots="/tmp /var/tmp /private/tmp /private/var/folders"
  fi
  for ut_r in $ut_roots; do
    under_root_of "$ut_p" "$ut_r" && return 0
  done
  return 1
}

# under_root_of PHYS ROOT: true when the physical path PHYS sits under ROOT, as written or by ROOT's physical path.
under_root_of() {
  ur_r="${2%/}"
  [ -n "$ur_r" ] || return 1
  case "$1" in "$ur_r"/*) return 0 ;; esac
  ur_c=$(cd "$ur_r" 2>/dev/null && pwd -P) || return 1
  case "$1" in "$ur_c"/*) return 0 ;; esac
  return 1
}

# skip_temp DIR: under_temp, for the source search. A scratchpad folder that holds a checkout of this repo is
# skipped without a word otherwise, so the skip logs one line naming it, once per folder. A temp-root skip stays
# silent: the search passes many folders there that are no checkout.
SKIP_LOGGED=
skip_temp() {
  under_temp "$1" || return 1
  if [ "$UT_SCRATCH" = 1 ]; then
    case "$SKIP_LOGGED" in *"|$ut_p|"*) ;; *)
      SKIP_LOGGED="$SKIP_LOGGED|$ut_p|"
      checkout_at "$1" >/dev/null && log "skipped the checkout $1: it sits under a scratchpad folder, so it is a session's scratch copy and never the source"
    ;; esac
  fi
  return 0
}

# The directory an existing ~/.claude/CLAUDE.md already points at, if any: parsed the
# same way settings.json's refresh hook and hooks/session_start.sh's divergence check
# read it (the "@<path>/CLAUDE.md" line, "~/" expanded against $HOME). A person's clone
# can sit any number of levels under $HOME (e.g. ~/Developer/claude-settings), which the
# bounded root scan below cannot reach; a pointer already installed by a previous run
# names it exactly, with no assumption about depth. Prints nothing on a missing file, an
# unparseable line, or a path that no longer exists. It is a hint about where to look,
# not a reason to trust what is found there: checkout_at() still applies the same origin
# check to it as to every other candidate.
pointer_dir() {
  md="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/CLAUDE.md"
  [ -f "$md" ] || return 1
  d=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$md" 2>/dev/null | head -n1)
  # SC2088: the pattern is the literal two characters "~/" that the pointer line holds, never an expansion.
  # shellcheck disable=SC2088
  case "$d" in
    "~"/*) d="$HOME${d#\~}" ;;
  esac
  [ -n "$d" ] && [ -d "$d" ] || return 1
  printf '%s' "$d"
}

# abs_git_path DIR OPT: the git path OPT (--git-dir or --git-common-dir) names for DIR, as one resolved absolute path.
# Git prints it relative to DIR, and from a subfolder of a clone the two paths come out in different forms (absolute
# against ../.git), so each is resolved here the same way. It avoids `--path-format=absolute`, which needs git 2.31.
# Fails when git fails.
abs_git_path() {
  agp=$(git -C "$1" rev-parse "$2" 2>/dev/null) || return 1
  [ -n "$agp" ] || return 1
  ( cd "$1" 2>/dev/null && cd "$agp" 2>/dev/null && pwd -P )
}

# under_git_repo DIR: returns 0 when DIR or a folder above it holds a .git (file or folder), the places git looks.
under_git_repo() {
  ugr=$(cd "$1" 2>/dev/null && pwd -P) || return 1
  while :; do
    [ -e "$ugr/.git" ] && return 0
    # dirname returns its input at the top (/, C:/, //), so stop on a fixed point, whatever the platform's root looks like.
    ugr_up=$(dirname "$ugr")
    [ "$ugr_up" = "$ugr" ] && return 1
    ugr=$ugr_up
  done
}

# is_linked_worktree DIR: returns 0 when DIR is a linked git worktree (--git-dir and --git-common-dir differ only
# there), 1 when it is not, and 2 when git fails on DIR although a repo sits at or above it. A caller that must
# refuse a linked worktree treats 2 as a refusal, so a failing git never lets the install pass for an unlinked folder.
# A folder with no .git is checked through the repo git finds above it, so a plain subfolder of a linked worktree
# is linked too. Only a folder with no repo at or above it (a plain copy of the files) returns 1 when git fails.
# On 2, wt_git_err holds the first line git printed, for the refusal to show.
is_linked_worktree() {
  wt_git_err=""
  if ! gd=$(abs_git_path "$1" --git-dir) || ! gc=$(abs_git_path "$1" --git-common-dir); then
    under_git_repo "$1" || return 1
    wt_git_err=$(git -C "$1" rev-parse --git-dir --git-common-dir 2>&1 >/dev/null | sed -n 1p)
    return 2
  fi
  [ "$gd" != "$gc" ]
}

# Canonical path, so C:/x and /c/x compare equal. Prints nothing when DIR is empty or missing.
canon() { [ -n "$1" ] && ( cd "$1" 2>/dev/null && pwd -P ); }
# Absolute common git dir of DIR: the same for a clone and every worktree of it.
common_dir() { git -C "$1" rev-parse --path-format=absolute --git-common-dir 2>/dev/null; }
# The main working tree of the repo DIR belongs to: the first entry of the worktree list.
clone_of() { git -C "$1" worktree list --porcelain 2>/dev/null | sed -n '1s/^worktree //p'; }

# Prints the clone when DIR is its live pin (decision merge-reinstalls-from-main): a linked worktree whose
# resolved path is the resolved <clone>-live, or is <clone>-live-<12 hex>. Returns 1 for anything else.
# The pin name has four copies; change all together: this file, hooks/session_start.sh (sh cannot source
# this file), hooks/guard_frozen.py (LIVE_PIN_SUFFIX) and merge/install_from_main.sh (builds the name).
live_pin_clone() {
  # Returns is_linked_worktree's own code when it is not 0, so a 2 (unreadable) stays distinct from a 1 (not linked).
  # A caller reads any non-zero as "not the pin"; the install gate below refuses a 2 on the source.
  is_linked_worktree "$1"; lp_rc=$?
  [ "$lp_rc" = 0 ] || return "$lp_rc"
  lp_clone=$(clone_of "$1")
  [ -n "$lp_clone" ] || return 1
  lp_dir=$(canon "$1")
  [ -n "$lp_dir" ] || return 1
  case "$lp_dir" in
    "$(canon "$lp_clone")"-live-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]) ;;
    *) [ "$lp_dir" = "$(canon "$lp_clone-live")" ] || return 1 ;;
  esac
  printf '%s' "$lp_clone"
}

# Locate the source files: the clone this script lives in, else fetch from GitHub.
SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

# Cloud: a clone under a temp folder is a scratch copy, so it is not the source; the search below goes on.
if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/CLAUDE.md" ] && [ -f "$SCRIPT_DIR/settings.json" ] \
   && { [ "$CLOUD" != 1 ] || ! skip_temp "$SCRIPT_DIR"; }; then
  SRC="$SCRIPT_DIR"
else
  # No file to locate ourselves by (e.g. piped: curl | bash). Look for an existing git
  # checkout of this repo before falling back to fetching a mirror from GitHub: the
  # shell's own cwd is usually this repo already in a cloud session, and using it keeps
  # the checkout's own branch in force instead of overwriting it with a frozen copy of main.
  #
  # A "cwd" from hook JSON on stdin is deliberately NOT read here: in the documented
  # cloud call (`curl ... | bash -s -- --cloud`), bash reads this very script off that
  # same stdin, and a `cat`/`read` on fd 0 mid-script races bash's own buffered read of
  # the remaining script text and can truncate it (reproduced while testing this change).
  # It would also never fire in that pipeline anyway: in `cmd1 | cmd2`, only cmd1 (curl)
  # inherits the outer stdin, so hook JSON piped to the whole pipeline never reaches bash.
  SRC=""
  PTR_DIR=$(pointer_dir) || PTR_DIR=""
  for cand in "$PTR_DIR" "${CLAUDE_PROJECT_DIR:-}" "$PWD"; do
    [ -n "$cand" ] || continue
    skip_temp "$cand" && continue
    t=$(checkout_at "$cand") || continue
    # Cloud: the live pin is never the source and never moved; its clone is the source instead.
    if [ "$CLOUD" = 1 ] && pin_clone=$(live_pin_clone "$t"); then
      skip_temp "$pin_clone" && continue
      t=$(checkout_at "$pin_clone") || continue
    fi
    SRC="$t"; break
  done

  # cwd is not documented to be the checkout for every caller (setup script, SessionStart
  # hook), so don't rest detection on $PWD alone: fall back to a bounded, one-level-deep
  # look under the container's usual home directories. Cheap on purpose, since this runs
  # at every session start: no recursive find, stop at the first exact origin match.
  if [ -z "$SRC" ]; then
    # Search roots are fixed in production; a test harness may override them (via
    # CLAUDE_SETTINGS_SEARCH_ROOTS, space-separated) to avoid scanning this container's
    # own real checkouts under /home/user or /root.
    for root in ${CLAUDE_SETTINGS_SEARCH_ROOTS:-/home/user /root "$HOME"}; do
      [ -d "$root" ] || continue
      for child in "$root"/*; do
        [ -d "$child/.git" ] || continue
        skip_temp "$child" && continue
        t=$(checkout_at "$child") && { SRC="$t"; break 2; }
      done
    done
  fi
  if [ -z "$SRC" ]; then
    skip_temp "$HOME/claude-settings" || { t=$(checkout_at "$HOME/claude-settings") && SRC="$t"; }
  fi

  [ -n "$SRC" ] && log "found existing checkout of $REPO at $SRC; using it as source"
fi

# Cloud, a run of the pin's own install.sh (merge/install_from_main.sh runs it there): the pin stays the source,
# at the commit the merge set. Only that script moves the pin, so both cloud blocks below skip this source.
# The linked-worktree refusal below still runs on it: under a matching lock token it checks only that the pin is
# detached, with no commit comparison; with no token it runs pin_off_main.
FROM_LIVE_PIN=0
if [ "$CLOUD" = 1 ] && [ -n "$SRC" ] && [ "$SRC" = "$SCRIPT_DIR" ] && live_pin_clone "$SRC" >/dev/null; then
  FROM_LIVE_PIN=1
  log "the source $SRC is the live pin; the cloud steps leave it as it is"
fi

# The commit the pinned checkout of the clone $1 belongs at: origin's $REF (stable) as last fetched, which
# merge/install_from_main.sh keeps current. A clone that holds no origin/$REF, and CLAUDE_SETTINGS_REF=main (the
# recovery), pin the clone's local main as before. Prints nothing when there is no such commit.
pin_commit() {
  pc=""
  [ "$REF" = main ] || pc=$(git -C "$1" rev-parse --verify -q "refs/remotes/origin/$REF^{commit}")
  [ -n "$pc" ] || pc=$(git -C "$1" rev-parse --verify -q refs/heads/main)
  printf '%s' "$pc"
}
# The words for pin_commit's answer in a message.
pin_what() {
  if [ "$REF" != main ] && git -C "$1" rev-parse --verify -q "refs/remotes/origin/$REF^{commit}" >/dev/null; then
    printf 'origin/%s' "$REF"
  else
    printf 'local main'
  fi
}
# True when the pinned checkout $1 is not detached at the commit pin_commit names.
pin_off_main() {
  main_commit=$(pin_commit "$1")
  git -C "$1" symbolic-ref -q HEAD >/dev/null || [ -z "$main_commit" ] \
    || [ "$(git -C "$1" rev-parse HEAD)" != "$main_commit" ]
}

# The id of this run: the time plus the process id, unique per run. It names the run in the install log and in the lock
# file, and it is the stamp the run puts in the guard files (see STAMP_PLACEHOLDER below). It ends in the pid.
INSTALL_ID_VALUE="$(date +%Y%m%d%H%M%S)$$"
# The install log and the lock (decision install-hooks-whole). They sit above the refusals so a refusal can write its log line.
INSTALL_LOG="$CLAUDE_DIR/claude-settings-install.log"
INSTALL_LOCK="$CLAUDE_DIR/.claude-settings-install.lock"
OWN_INSTALL_LOCK=1
# log_stamp: ISO 8601 time with the UTC offset (date +%z gives +HHMM; the colon is added). One form for GNU,
# BSD/macOS and Git Bash. merge/install_from_main.sh has its own copy: the two scripts share no sourced file.
log_stamp() { stamp_t=$(date +%Y-%m-%dT%H:%M:%S%z); printf '%s:%s' "${stamp_t%??}" "${stamp_t#"${stamp_t%??}"}"; }
install_log_line() { mkdir -p "$CLAUDE_DIR"; printf '%s install.sh: %s id=%s pid=%s\n' "$(log_stamp)" "$1" "$INSTALL_ID_VALUE" "$$" >> "$INSTALL_LOG"; }
# refuse MESSAGE: print the refusal, write the one install-log line that names its cause, and exit 1.
refuse() { log "ERROR: $1"; install_log_line "refused: $1"; exit 1; }
# True when merge/install_from_main.sh holds the lock and runs this install under it: it writes its id into the lock
# file and hands the same id over as CLAUDE_SETTINGS_LOCK_TOKEN.
under_lock_token() {
  [ -n "${CLAUDE_SETTINGS_LOCK_TOKEN:-}" ] && [ "$(head -n 1 "$INSTALL_LOCK" 2>/dev/null)" = "$CLAUDE_SETTINGS_LOCK_TOKEN" ]
}

# An install from a linked worktree would point the global config at a temp
# checkout. Refuse before any change to the config, whether the source came from the script or from the cwd.
# Decision merge-reinstalls-from-main: the pinned checkout <clone>-live is the one linked
# worktree allowed, and only on a detached HEAD at the commit pin_commit names (origin's stable). <clone>-live
# may be a link to such a worktree (merge/install_from_main.sh moves it), so paths compare resolved.
# Under the lock token the helper has just moved the pin, and origin's stable may have moved again since
# (a fetch between the two): that run takes the pin as the helper made it and skips the commit comparison only.
# A pin on a branch is refused under the token too: the helper never leaves one.
wt_rc=1
[ -n "$SRC" ] && { is_linked_worktree "$SRC"; wt_rc=$?; }
if [ "$wt_rc" = 2 ]; then
  refuse "git cannot read the repo at or above $SRC, so it cannot be told from a linked git worktree${wt_git_err:+ (git said: $wt_git_err)}; fix that, or move the copy out of that repo, and run the installer again."
fi
if [ "$wt_rc" = 0 ]; then
  m=$(clone_of "$SRC")
  if [ -z "$m" ] || [ "$(canon "$SRC")" != "$(canon "$m-live")" ]; then
    refuse "$SRC is a linked git worktree; run the installer from the main clone${m:+ $m}."
  fi
  pin_bad=0
  if under_lock_token; then
    git -C "$SRC" symbolic-ref -q HEAD >/dev/null && pin_bad=1
  elif pin_off_main "$SRC"; then
    pin_bad=1
  fi
  if [ "$pin_bad" = 1 ]; then
    refuse "the pinned checkout $SRC is not detached at $(pin_what "$SRC"); run merge/install_from_main.sh from the clone $m to move it."
  fi
fi

# The stamp this run puts in the guard files: stage_file (cloud) replaces the whole placeholder
# line in guard.py and guard_*.py with it, so hooks/guard.py can tell a half-installed set from a whole one.
# An optional CR before the line end is kept.
STAMP_PLACEHOLDER='# INSTALL_ID = "uninstalled"'
# The launcher settings.json runs in place of guard.py. It is no guard module (no guard_ name), yet it carries the
# stamp, so its landing logs the id.
LAUNCHER_NAME='launch_guard.py'
CR_CHAR="$(printf '\r')"   # one CR: the stage_file stamp line keeps one before its end, list_line_clean removes them
INSTALL_FAILED=0
# mv_retry SRC DEST: mv -f, retried because Windows refuses a rename over a file a running reader holds open.
# It backs off: a quick blocker clears in a fraction of a second, a slow one gets real time. Eight tries, with
# waits of 0.1, 0.2, 0.4, 0.8, 1.6, 3.2 and 3.2 s between them (about 9.5 s), and none after the last.
# The last try's stderr is printed.
mv_retry() {
  n=1; wait_s=0.1
  until mv_err=$(mv -f "$1" "$2" 2>&1); do
    if [ "$n" -ge 8 ]; then printf '%s\n' "$mv_err" >&2; return 1; fi
    n=$((n + 1)); sleep "$wait_s"
    case "$wait_s" in 0.1) wait_s=0.2 ;; 0.2) wait_s=0.4 ;; 0.4) wait_s=0.8 ;; 0.8) wait_s=1.6 ;; *) wait_s=3.2 ;; esac
  done
}

# ---- one install at a time, one start line and one end line in the install log --------------------
# Decision install-hooks-whole. The lock is a file made with noclobber, so only one run makes it. The file
# holds the run's id (INSTALL_ID_VALUE: the time plus the pid), so a reader can tell whose lock it is. Two scripts
# take it: this one and merge/install_from_main.sh. install.ps1 is a thin start that runs this script and takes
# no lock itself; no post-merge hook takes it. The session-start refresh runs the helper and only reads the file.
# A run waits CLAUDE_SETTINGS_LOCK_WAIT seconds (default 60): each try, a failed noclobber write or a stale break,
# counts toward that bound. Then it prints one line, writes one install-log line naming the lock, and exits 1 with
# nothing else written. A lock file older than 10 minutes is a dead run's: it is broken by renaming it to a name
# of this run's, then the run tries the noclobber write again. The age check and the rename are not one atomic step:
# two waiters that both saw the same stale lock can both rename. The second rename can then take the lock the first
# waiter has just made, and two installs run at once. The window is one find-and-rename wide, and only after a dead run.
# ponytail: age is the only stale test, because the lock holders live in different pid spaces
# (Windows pids and MSYS pids); an owner-alive test is the upgrade if a dead run ever needs sooner. A live run
# that outlasts 10 minutes can lose its lock to this break.
# The exit trap removes the lock only when it holds this run's id: a run whose stale lock another run broke and
# took must leave that run's lock.
# merge/install_from_main.sh holds the lock through its install.sh call. It writes its id into the
# lock file and passes that id as CLAUDE_SETTINGS_LOCK_TOKEN; when the two match (under_lock_token), this run
# works under that lock: it does not wait, and it leaves the lock for its parent to remove.
finish_install() {
  rc=$?
  install_log_line "end exit=$rc"
  if [ "$OWN_INSTALL_LOCK" = 1 ] && [ "$(head -n 1 "$INSTALL_LOCK" 2>/dev/null)" = "$INSTALL_ID_VALUE" ]; then rm -f "$INSTALL_LOCK"; fi
}
take_install_lock() {
  mkdir -p "$CLAUDE_DIR"
  if under_lock_token; then
    OWN_INSTALL_LOCK=0
    trap finish_install EXIT
    install_log_line start
    return
  fi
  tries=$(( ${CLAUDE_SETTINGS_LOCK_WAIT:-60} * 5 ))
  while ! ( set -C; printf '%s\n' "$INSTALL_ID_VALUE" > "$INSTALL_LOCK" ) 2>/dev/null; do
    tries=$((tries - 1))
    if [ -n "$(find "$INSTALL_LOCK" -mmin +10 2>/dev/null)" ] && mv "$INSTALL_LOCK" "$INSTALL_LOCK.stale.$$" 2>/dev/null; then
      rm -f "$INSTALL_LOCK.stale.$$"
      continue
    fi
    if [ "$tries" -le 0 ]; then
      refuse "another install holds the lock $INSTALL_LOCK; nothing was changed. Run the installer again when it ends, or delete that file if no install is running."
    fi
    sleep 0.2
  done
  trap finish_install EXIT
  install_log_line start
}

# Cloud: sweep what a killed run left behind: its temp clone, or its old copy when the kill came between the swap moves of
# clone_mirror. Older than 5 minutes is past the hook's 60 s cap, so no run still owns it; a newer one may belong to a
# run in parallel. A rename keeps a folder's mtime, so clone_mirror touches its old copy at the move, and the old copy's
# age counts from the swap, not from the clone it held. The sweep runs before the lock, because a killed run also leaves
# its lock, and a run that waits on that lock would otherwise never sweep.
if [ "$CLOUD" = 1 ]; then
  find "$HOME" -maxdepth 1 \( -name 'claude-settings.clone.*' -o -name 'claude-settings.old.*' -o -name 'claude-settings-main.old.*' \) \
    -mmin +5 -exec rm -rf {} + 2>/dev/null
fi
take_install_lock

# Local install from a clone that has a branch named main: the links point at the pinned
# checkout <clone>-live, a worktree on a detached HEAD at origin's stable commit (local main when the clone
# holds no origin/stable), never at the clone, whose branch changes. Made here when missing; only merge/install_from_main.sh moves it. Cloud
# mode and a clone with no main branch stay unpinned.
if [ "$CLOUD" != 1 ] && [ -n "$SRC" ] && [ -e "$SRC/.git" ] && { is_linked_worktree "$SRC"; [ "$?" = 1 ]; }; then
  if main_commit=$(pin_commit "$SRC") && [ -n "$main_commit" ]; then
    # The one WARN for the fallback: pin_commit runs inside $(...) several times, so it cannot say this itself.
    if [ "$(pin_what "$SRC")" = "local main" ] && [ "$REF" != main ]; then
      log "WARN: $SRC holds no origin/$REF, so the pinned checkout follows local main"
    fi
    PIN="$SRC-live"
    if [ ! -e "$PIN" ]; then
      err=$(git -C "$SRC" worktree add -q --detach --lock --reason "claude-settings live pin" "$PIN" "$main_commit" 2>&1) \
        || refuse "cannot make the pinned checkout $PIN: $err; fix that and run the installer again."
      log "made the pinned checkout $PIN at $(pin_what "$SRC")"
    else
      pin_common=$(canon "$(common_dir "$PIN")")
      if [ -z "$pin_common" ] || [ "$pin_common" != "$(canon "$(common_dir "$SRC")")" ]; then
        refuse "$PIN is not a worktree of $SRC; move it aside and run the installer again."
      fi
      if pin_off_main "$PIN"; then
        refuse "the pinned checkout $PIN is not detached at $(pin_what "$SRC"); run merge/install_from_main.sh from the clone $SRC to move it."
      fi
      # Lock an unlocked pin, so the janitor sweep never removes it; a locked one stays as it is.
      git -C "$SRC" worktree lock --reason "claude-settings live pin" "$PIN" >/dev/null 2>&1
    fi
    CLONE_DIR="$SRC"
    SRC="$PIN"
  else
    log "WARN: $SRC has no branch named main; the links follow the clone's checked-out branch"
  fi
fi

# Cloud only: git over the cloud proxy reaches repos that are out of the session's scope; the tarball
# URL gets a 403 there, and a tarball copy has no .git. cloud_git bounds a stalled transfer at 10 s
# and a slow one at 40 s, because the hook that runs this script is killed at 60 s. All calls of a run share
# one budget of 50 s from the script's start: a call gets the time left, up to 40 s, and fails at once when under 5 s
# are left, so two slow calls in series (a fetch, then a mirror clone) never pass the cap.
# cloud_left: sets CL_LEFT to the seconds left of the cloud run's 50 s budget (the hook that runs this script is killed at 60 s).
cloud_left() { CL_LEFT=$((50 - ($(date +%s) - SCRIPT_T0))); }

cloud_git() {
  cloud_left
  cg_left=$CL_LEFT
  [ "$cg_left" -ge 5 ] || return 1
  cg_cap=40
  [ "$cg_left" -ge "$cg_cap" ] || cg_cap="$cg_left"
  if command -v timeout >/dev/null 2>&1; then
    GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never timeout "$cg_cap" git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=10 "$@"
  else
    GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=10 "$@"
  fi
}

# fetch_roadmap DIR [FETCH ARGS]: cloud only. Brings origin's roadmap branch into refs/remotes/origin/roadmap of the checkout DIR,
# the ref the roadmap record is read from (lint/ruled_store.py record_refs); the start hook never fetches it, so this refresh does,
# beside the stable fetch. The session roster is not read from it: it comes from the hat lease records on origin
# (refs/remotes/origin/lease/<hat>, fetched by hooks/session_start.sh and read by hooks/own_session.py lease_roster_rows).
# One bounded fetch through cloud_git. A failed fetch keeps the old ref, logs one WARN and never fails the install.
# A checkout with no origin url has nothing to fetch and logs nothing.
fetch_roadmap() {
  fr_dir="$1"; shift
  [ -n "$(git -C "$fr_dir" config --get remote.origin.url 2>/dev/null)" ] || return 0
  if ! cloud_git -C "$fr_dir" fetch -q "$@" origin "+refs/heads/roadmap:refs/remotes/origin/roadmap" 2>/dev/null; then
    log "WARN: could not fetch roadmap into $fr_dir; its old refs/remotes/origin/roadmap stays, so a read of the record branch sees its old copy"
  fi
}

# Origin has no $REF branch (stable): the rest of the run installs from main, with one WARN line naming $REF.
# CLAUDE_SETTINGS_REF=main never reaches this, so the recovery path stays silent. A cloud run reaches it only through
# read_origin_ref, so a failed fetch or clone of a branch origin never makes it fall back. The tarball path of a local
# install has no git read to ask, so a missing tarball is its only sign.
fall_back_to_main() {
  log "WARN: origin has no $REF branch, so this install takes main"
  REF=main
  RAW="${RAW_BASE}/main"
  TARBALL="https://github.com/${REPO}/archive/refs/heads/main.tar.gz"
}

# read_origin_ref: cloud only, and only when $REF is not main. One bounded `git ls-remote` of origin's $REF per run (the
# pattern settings.json's refresh hook uses) tells a branch origin lacks from a read that failed. A fetch or clone that fails
# says only that it failed. OR_TIP is the branch's tip, kept for the checks below, so none of them needs its own fetch. It
# asks the origin of the checkout $SRC when that has one, the remote the fetches below would use; with no such checkout it
# asks the GitHub URL, as clone_mirror does. A checkout with no origin remote counts as missing, as its fetch of $REF failed
# before.
# Missing: fall_back_to_main, once, so the rest of the run follows main. Failed: OR_STATE=failed, and each caller keeps what
# it has and warns that origin could not be reached; no caller falls back on a failure.
OR_STATE=
OR_TIP=
read_origin_ref() {
  ro_out=
  if [ -n "$SRC" ] && [ -e "$SRC/.git" ]; then
    if [ -n "$(git -C "$SRC" config --get remote.origin.url 2>/dev/null)" ]; then
      ro_out=$(cloud_git -C "$SRC" ls-remote --exit-code -q origin "refs/heads/$REF" 2>/dev/null)
      ro_rc=$?
    else
      ro_rc=2   # a checkout with no origin remote has no $REF to read, as it had none to fetch
    fi
  else
    ro_out=$(cloud_git ls-remote --exit-code -q "https://github.com/$REPO.git" "refs/heads/$REF" 2>/dev/null)
    ro_rc=$?
  fi
  case $ro_rc in
    0)
      OR_STATE=present
      OR_TIP=$(printf '%s\n' "$ro_out" | while read -r ro_sha ro_name; do
        [ "$ro_name" = "refs/heads/$REF" ] && { printf '%s' "$ro_sha"; break; }
      done)
      [ -n "$OR_TIP" ] || OR_STATE=failed ;;
    2) fall_back_to_main ;;
    *) OR_STATE=failed ;;
  esac
}
if [ "$CLOUD" = 1 ] && [ "$FROM_LIVE_PIN" != 1 ] && [ "$REF" != main ]; then
  read_origin_ref
fi

# Resume: a clone this script made (marker set) follows the ref. A clone without the marker is a
# person's own: this block never moves it, and the block below moves it only when clean and detached. The clone keeps its
# main only when main holds a commit the fetched ref lacks, because moving main would drop that commit. Only this script
# writes mirrorSha, so a main still at mirrorSha holds no local commit and needs no check; a check there would fetch full
# history on nearly every refresh, since a depth-1 tip never holds the old main. A main that moved off mirrorSha without a
# local commit can be told from one with a local commit only on the ref's full history, so that check fetches it. The
# depth-1 fetch after it only shortens the clone; main moves to the tip the check ran on, since origin may have moved
# since. A clone the check cannot decide is kept with a WARN. The live pin skips it.
# mirror_refresh DIR does the refresh; use_main_mirror below also calls it. A failed refresh keeps the clone at
# its older main, with a WARN: older reviewed files are safer than a checkout's branch. A $REF that origin lacks was
# replaced by main before this runs (read_origin_ref), so the clone moves to main with that one WARN. A $REF whose read
# failed keeps the clone without a fetch: a fetch would meet the same failure.
mirror_refresh() {
  mr_dir="$1"
  if [ "$OR_STATE" = failed ]; then
    log "WARN: could not reach origin to read $REF, so the clone $mr_dir is kept as it is"
    return
  fi
  if ! cloud_git -C "$mr_dir" fetch -q --depth 1 origin "$REF"; then
    log "WARN: could not refresh the clone $mr_dir to $REF; keeping it as it is"
    return
  fi
  mr_tip=$(git -C "$mr_dir" rev-parse -q --verify FETCH_HEAD 2>/dev/null)
  mr_main=$(git -C "$mr_dir" rev-parse -q --verify refs/heads/main 2>/dev/null)
  if [ -z "$mr_tip" ]; then
    log "WARN: could not refresh the clone $mr_dir to $REF; keeping it as it is"
    return
  fi
  mr_sha=$(git -C "$mr_dir" config --get claude-settings.mirrorSha 2>/dev/null)
  if [ -n "$mr_main" ] && [ "$mr_main" != "$mr_tip" ] && [ "$mr_main" != "$mr_sha" ] \
     && ! git -C "$mr_dir" merge-base --is-ancestor "$mr_main" "$mr_tip" 2>/dev/null; then
    if ! cloud_git -C "$mr_dir" fetch -q --depth=2147483647 origin "$REF"; then
      log "WARN: could not tell whether the clone $mr_dir holds local commits on main that $REF lacks; keeping it as it is"
      return
    fi
    mr_tip=$(git -C "$mr_dir" rev-parse -q --verify FETCH_HEAD 2>/dev/null)
    git -C "$mr_dir" merge-base --is-ancestor "$mr_main" "$mr_tip" 2>/dev/null
    case $? in
      0)
        # Shorten the history again; a failed fetch leaves the deeper history, which is harmless.
        cloud_git -C "$mr_dir" fetch -q --depth 1 origin "$REF" || : ;;
      1)
        mr_n=$(git -C "$mr_dir" rev-list --count "$mr_tip..$mr_main" 2>/dev/null)
        log "WARN: the clone $mr_dir has ${mr_n:-some} local commits on main that $REF lacks; keeping it as it is"
        return ;;
      *)
        log "WARN: could not tell whether the clone $mr_dir holds local commits on main that $REF lacks; keeping it as it is"
        return ;;
    esac
  fi
  if ! git -C "$mr_dir" checkout -q -B main "$mr_tip"; then
    log "WARN: could not refresh the clone $mr_dir to $REF; keeping it as it is"
  elif git -C "$mr_dir" config claude-settings.mirrorSha "$(git -C "$mr_dir" rev-parse main)"; then
    log "refreshed the clone $mr_dir to $REF"
  else
    log "WARN: moved main in the clone $mr_dir to $REF, but could not record it in claude-settings.mirrorSha"
  fi
}
if [ "$CLOUD" = 1 ] && [ -n "$SRC" ] && [ "$FROM_LIVE_PIN" != 1 ] && [ "$(git -C "$SRC" config --get claude-settings.cloudMirror 2>/dev/null)" = true ]; then
  mirror_refresh "$SRC"
  fetch_roadmap "$SRC" --depth 1   # the clone is shallow already; the roadmap branch shares no history with main
fi

# clone_mirror DEST: clone $REF depth 1 into a sibling folder, then swap it in at DEST, so a failed clone leaves the old
# copy. Marks DEST as a mirror this script made. Returns 1 and leaves DEST as it was on any failure, with the reason in
# CLONE_MIRROR_WHY. The temp name is the same for every DEST, so one find (before the install lock, above) sweeps a
# killed run's leftovers: the temp clone, and the old copy a run killed between the two swap moves leaves (<DEST>.old.<pid>,
# for each DEST of this script).
clone_mirror() {
  cm_dest="$1"
  clone_tmp="$HOME/claude-settings.clone.$$"
  rm -rf "$clone_tmp"
  # An origin with no stable branch is cloned at main: read_origin_ref already moved the run to main. A failed clone of a
  # branch that origin has is only a failed clone, so it never falls back.
  if cloud_git clone -q --depth 1 --branch "$REF" "https://github.com/$REPO.git" "$clone_tmp" \
     && git -C "$clone_tmp" checkout -q -B main \
     && git -C "$clone_tmp" config claude-settings.cloudMirror true \
     && clone_sha=$(git -C "$clone_tmp" rev-parse main) \
     && git -C "$clone_tmp" config claude-settings.mirrorSha "$clone_sha" \
     && [ -f "$clone_tmp/CLAUDE.md" ] && [ -f "$clone_tmp/settings.json" ]; then
    old_copy="$cm_dest.old.$$"
    rm -rf "$old_copy"
    if { [ ! -e "$cm_dest" ] || { mv "$cm_dest" "$old_copy" && { touch "$old_copy" 2>/dev/null || :; }; }; } && mv "$clone_tmp" "$cm_dest"; then
      rm -rf "$old_copy"
      return 0
    fi
    [ ! -e "$old_copy" ] || [ -e "$cm_dest" ] || mv "$old_copy" "$cm_dest"
    rm -rf "$clone_tmp"
    CLONE_MIRROR_WHY="could not swap in the clone"
    return 1
  fi
  rm -rf "$clone_tmp"
  CLONE_MIRROR_WHY="could not clone $REPO at $REF"
  return 1
}

# use_main_mirror: the session's own checkout $SRC must not be the source (see below). The files come from a mirror of
# $REF at $HOME/claude-settings-main: made here, or refreshed when this script made it earlier. The checkout's branch,
# head and changes are never touched. A mirror is a stable path the links can follow; a detached worktree inside the
# person's checkout would add state to it. When no mirror can be made, the source stays the checkout, as before. A mirror
# that exists but cannot be refreshed stays the source at its older main (mirror_refresh logs the WARN).
# The mirror name has two copies; change both together: this file and hooks/guard_frozen.py (MAIN_MIRROR_NAME), which
# freezes the folder, because the CLAUDE.md pointer names it.
MAIN_MIRROR="$HOME/claude-settings-main"
use_main_mirror() {
  if [ "$(git -C "$MAIN_MIRROR" config --get claude-settings.cloudMirror 2>/dev/null)" = true ] && checkout_at "$MAIN_MIRROR" >/dev/null; then
    mirror_refresh "$MAIN_MIRROR"
    log "the install takes its files from the mirror $MAIN_MIRROR, not the checkout $SRC; the mirror is at the $REF it last had, older than $REF now if a WARN above says the refresh failed"
    OWN_CHECKOUT="$SRC"
    SRC="$MAIN_MIRROR"
  elif [ ! -e "$MAIN_MIRROR" ] && clone_mirror "$MAIN_MIRROR"; then
    log "cloned $REPO at $REF into $MAIN_MIRROR; the install takes its files from it, not the checkout $SRC"
    OWN_CHECKOUT="$SRC"
    SRC="$MAIN_MIRROR"
  else
    log "WARN: no mirror of $REF at $MAIN_MIRROR (${CLONE_MIRROR_WHY:-the path is taken}); the install takes its files from the checkout $SRC as before, which may not be $REF"
  fi
}

# Why a checkout is not left alone or moved: the three reads below set CHECKOUT_WHY and return 0 when they find a reason.
# A read that fails counts as a reason, since a checkout whose state cannot be read is not known to be safe.
# checkout_dirty DIR: a changed tracked file, an untracked file, or a status that fails. git status hides ignored files;
# checkout_ignored_clash finds those.
checkout_dirty() {
  cd_out=$(git -C "$1" status --porcelain 2>/dev/null) || { CHECKOUT_WHY="its status could not be read"; return 0; }
  [ -n "$cd_out" ] || return 1
  CHECKOUT_WHY="it has uncommitted changes"
}
# checkout_in_operation DIR: a merge, rebase, bisect, cherry-pick or revert is unfinished. sequencer is the folder a multi-commit
# cherry-pick or revert keeps between picks; git status reads it as that operation (wt_status_get_state calls
# sequencer_get_last_command). git notes merge state (NOTES_MERGE_*) is not read by status and moves no checkout file, so it is not listed. A move resets HEAD and drops
# what the operation holds. Each name is a file or folder under the git dir, read by `git rev-parse --git-path`, so a linked
# worktree's own git dir is the one checked. The path is relative to DIR, as git prints it for -C.
checkout_in_operation() {
  for co_n in MERGE_HEAD rebase-merge rebase-apply BISECT_LOG CHERRY_PICK_HEAD REVERT_HEAD sequencer; do
    if ! co_p=$(git -C "$1" rev-parse --git-path "$co_n" 2>/dev/null); then
      CHECKOUT_WHY="its git state could not be read"; return 0
    fi
    case $co_p in /* | [A-Za-z]:*) ;; *) co_p="$1/$co_p" ;; esac
    if [ -e "$co_p" ]; then CHECKOUT_WHY="it is in an unfinished git operation ($co_n)"; return 0; fi
  done
  return 1
}
# checkout_ignored_clash DIR TARGET: moving DIR from its HEAD to TARGET would overwrite an ignored file. git status hides an
# ignored file and a checkout overwrites it, so a path TARGET adds (HEAD has none) where a file already sits is a clash. So is
# a parent folder of such a path that sits there as a file or symlink HEAD does not track: git removes it to make the folder.
# DIR is known clean before this runs, so such a file is an ignored one. The list is NUL-separated (-z), so a name with a
# non-ASCII byte, a quote or a newline reads as it is. The list goes through a file, because bash holds no NUL in a variable.
checkout_ignored_clash() {
  if ! ic_f=$(mktemp 2>/dev/null) || ! git -C "$1" diff -z --name-only --no-renames --diff-filter=A HEAD "$2" >"$ic_f" 2>/dev/null; then
    [ -z "${ic_f:-}" ] || rm -f "$ic_f"
    CHECKOUT_WHY="the files $REF changes could not be listed"; return 0
  fi
  ic_n=0; ic_first=
  while IFS= read -r -d '' ic_p; do
    ic_hit=
    # Each parent folder of the path, outermost first, then the path itself.
    ic_walk=
    ic_rest=$ic_p
    while [ -z "$ic_hit" ]; do
      case $ic_rest in
        */*) ic_walk="$ic_walk${ic_rest%%/*}"; ic_rest=${ic_rest#*/}
             if { [ -f "$1/$ic_walk" ] || [ -L "$1/$ic_walk" ]; } && ! git --literal-pathspecs -C "$1" ls-files --error-unmatch -- "$ic_walk" >/dev/null 2>&1; then
               ic_hit=$ic_walk
             fi
             ic_walk="$ic_walk/" ;;
        *) { [ -e "$1/$ic_p" ] || [ -L "$1/$ic_p" ]; } && ic_hit=$ic_p; break ;;
      esac
    done
    if [ -n "$ic_hit" ]; then
      ic_n=$((ic_n + 1))
      [ -n "$ic_first" ] || ic_first=$ic_hit
    fi
  done <"$ic_f"
  rm -f "$ic_f"
  [ "$ic_n" -gt 0 ] || return 1
  CHECKOUT_WHY="it holds the ignored file $ic_first"
  [ "$ic_n" -eq 1 ] || CHECKOUT_WHY="$CHECKOUT_WHY and $((ic_n - 1)) more"
  CHECKOUT_WHY="$CHECKOUT_WHY on a path $REF changes"
}

# Cloud, a session's own checkout (no marker): a cloud session starts it detached at its creation commit, so its
# hooks, lint and merge allow rules would never follow main. A clean, detached checkout whose commit main already
# holds moves to origin/$REF, so nothing is lost. A clean branch checkout at the tip of origin/$REF stays the source as it is.
# Another branch, a dirty tree or a commit main lacks stays as it is and is
# not the source: use_main_mirror takes the install's files from $REF, so no old branch's hooks go live.
# The move waits for a checkout it can show is safe to move: a status that fails, an unfinished git operation and an
# ignored file on a path the move changes each keep the checkout where it is. Those are WARNs, and the install takes
# its files from the mirror.
# When origin cannot be reached (OR_STATE=failed), the checkout stays the source as before, with a WARN.
# A branch checkout is compared with the tip read_origin_ref kept, so it makes no fetch: a branch ahead of $REF goes
# to the mirror at once. $REF=main has no such read, so a branch there still fetches, as the older record needs.
# The detached move's fetch is launch.py's refspec form, never --depth: a shallow fetch would make the session's full
# clone shallow.
# The live pin skips it.
if [ "$CLOUD" = 1 ] && [ -n "$SRC" ] && [ "$FROM_LIVE_PIN" != 1 ] && [ -e "$SRC/.git" ] \
   && [ "$(git -C "$SRC" config --get claude-settings.cloudMirror 2>/dev/null)" != true ]; then
  own_not_source=0
  # The session roster's ref lives in this checkout, the one the session works in, whatever happens to it below (a branch,
  # a dirty tree and a detached head all stay as they are; a fetch moves no file). A full clone, so no --depth.
  fetch_roadmap "$SRC"
  if git -C "$SRC" symbolic-ref -q HEAD >/dev/null 2>&1; then
    # A clean branch checkout at the tip of origin/$REF already holds $REF's files: it stays the source, untouched.
    own_how=
    own_head=$(git -C "$SRC" rev-parse -q --verify HEAD 2>/dev/null)
    own_ref=$(git -C "$SRC" rev-parse -q --verify "refs/remotes/origin/$REF" 2>/dev/null)
    if [ "$REF" != main ]; then
      if [ -n "$OR_TIP" ]; then
        if [ "$own_head" = "$OR_TIP" ] && ! checkout_dirty "$SRC"; then own_how="the $REF tip"; fi
      else
        log "WARN: could not reach origin to read $REF, so the checkout $SRC is not compared with its tip"
        if [ -n "$own_ref" ] && [ "$own_head" = "$own_ref" ] && ! checkout_dirty "$SRC"; then own_how="the last fetched $REF"; fi
      fi
    # $REF=main: the fetch runs only when the origin/main ref the checkout has is HEAD or an ancestor of it (a stale record
    # still allows a checkout at the tip). A failed fetch keeps the checkout only when HEAD equals the older ref, with a
    # WARN; no origin remote, no WARN.
    elif [ -n "$own_ref" ] && ! checkout_dirty "$SRC" \
         && git -C "$SRC" merge-base --is-ancestor "$own_ref" "$own_head" 2>/dev/null; then
      if [ -z "$(git -C "$SRC" config --get remote.origin.url 2>/dev/null)" ]; then
        [ "$own_head" != "$own_ref" ] || own_how="the last fetched $REF"
      elif cloud_git -C "$SRC" fetch -q origin "+refs/heads/$REF:refs/remotes/origin/$REF" 2>/dev/null; then
        [ "$own_head" != "$(git -C "$SRC" rev-parse -q --verify "refs/remotes/origin/$REF" 2>/dev/null)" ] || own_how="the $REF tip"
      else
        log "WARN: could not fetch $REF into $SRC"
        [ "$own_head" != "$own_ref" ] || own_how="the last fetched $REF"
      fi
    fi
    if [ -n "$own_how" ]; then
      log "the checkout $SRC is on branch $(git -C "$SRC" symbolic-ref --short HEAD) at $own_how; it stays the source"
    else
      log "WARN: the checkout $SRC is on branch $(git -C "$SRC" symbolic-ref --short HEAD); left as is, not moved to $REF"
      own_not_source=1
    fi
  elif checkout_dirty "$SRC"; then
    log "WARN: the checkout $SRC is left as is at $(git -C "$SRC" rev-parse --short HEAD), not moved to $REF: $CHECKOUT_WHY"
    own_not_source=1
  elif checkout_in_operation "$SRC"; then
    log "WARN: the checkout $SRC is left as is at $(git -C "$SRC" rev-parse --short HEAD), not moved to $REF: $CHECKOUT_WHY"
    own_not_source=1
  elif [ "$OR_STATE" = failed ]; then
    log "WARN: could not reach origin to read $REF; $SRC is left as is at $(git -C "$SRC" rev-parse --short HEAD); the install takes its files from it, which may not be $REF"
  elif ! cloud_git -C "$SRC" fetch -q origin "+refs/heads/$REF:refs/remotes/origin/$REF"; then
    log "WARN: could not fetch $REF into $SRC; left as is at $(git -C "$SRC" rev-parse --short HEAD); the install takes its files from it, which may not be $REF"
  elif ! git -C "$SRC" merge-base --is-ancestor HEAD "refs/remotes/origin/$REF"; then
    log "WARN: the checkout $SRC is at $(git -C "$SRC" rev-parse --short HEAD), a commit $REF does not hold; left as is"
    own_not_source=1
  elif checkout_ignored_clash "$SRC" "refs/remotes/origin/$REF"; then
    log "WARN: the checkout $SRC is left as is at $(git -C "$SRC" rev-parse --short HEAD), not moved to $REF: $CHECKOUT_WHY"
    own_not_source=1
  elif git -C "$SRC" checkout -q --detach "refs/remotes/origin/$REF"; then
    log "moved the checkout $SRC to $REF at $(git -C "$SRC" rev-parse --short HEAD)"
  else
    log "WARN: could not move the checkout $SRC to $REF; left as is at $(git -C "$SRC" rev-parse --short HEAD)"
    own_not_source=1
  fi
  if [ "$own_not_source" = 1 ]; then
    use_main_mirror
  fi
fi

# No checkout found: clone into a sibling folder, then swap it in, so a failed clone leaves the old
# copy. A .git at the clone path that checkout_at refused is not ours: it is never removed.
if [ "$CLOUD" = 1 ] && [ -z "$SRC" ] && [ ! -e "$HOME/claude-settings/.git" ]; then
  if clone_mirror "$HOME/claude-settings"; then
    SRC="$HOME/claude-settings"
    log "cloned $REPO at $REF into $SRC"
  else
    log "WARN: $CLONE_MIRROR_WHY; falling back to the tarball"
  fi
fi

# tarball_get FILE: fetch $TARBALL into FILE. A cloud run gives curl the time left of its budget, so a fetch that never
# answers ends before the hook's cap; under 5 s left, it fails at once, as cloud_git does. That refusal fails with
# its own WARN and sets TARBALL_NO_BUDGET: no other ref would fit the budget either, so the caller keeps $REF and does
# not fall back to main. (A flag, because curl's own exit codes use the small numbers.)
tarball_get() {
  if [ "$CLOUD" = 1 ]; then
    cloud_left
    [ "$CL_LEFT" -ge 5 ] || { log "WARN: under 5 s of the install budget left, so the tarball is not fetched"; TARBALL_NO_BUDGET=1; return 1; }
    curl -fsSL --max-time "$CL_LEFT" "$TARBALL" -o "$1"
  else
    curl -fsSL "$TARBALL" -o "$1"
  fi
}

# TARBALL_LIST: the files (one path per line, first folder stripped) of the tarball this run extracted; empty when the
# run extracted none. The record of what the last tarball put in $SRC is read and rewritten below.
TARBALL_LIST=
TARBALL_NO_BUDGET=
if [ -z "$SRC" ]; then
  SRC="$HOME/claude-settings"
  mkdir -p "$SRC"
  tmp="$SRC/.tarball.tmp.tar.gz"
  if { tarball_get "$tmp" \
       || { [ "$CLOUD" != 1 ] && [ -z "$TARBALL_NO_BUDGET" ] && [ "$REF" != main ] && fall_back_to_main && tarball_get "$tmp"; }; } \
     && tar_names=$(tar -tzf "$tmp") \
     && tar -xzf "$tmp" --strip-components=1 -C "$SRC"; then
    rm -f "$tmp"
    TARBALL_LIST=$(printf '%s\n' "$tar_names" | sed -n 's|^[^/]*/\(.*[^/]\)$|\1|p')
  else
    rm -f "$tmp"
    log "WARN: could not fetch $TARBALL; keeping existing $SRC if present"
  fi
  for f in CLAUDE.md settings.json; do
    [ -f "$SRC/$f" ] || { log "ERROR: $SRC/$f missing, aborting"; exit 0; }
  done
fi

mkdir -p "$CLAUDE_DIR"

# ---- tarball copy: a file the last tarball install put in $SRC and this tarball no longer ships is removed --------
# Extracting over $SRC adds and replaces files and never removes one, so a file main dropped would stay in $SRC, count as
# shipped, and keep its landed copy. $CLAUDE_DIR/backups/tarball-files.txt lists what the last tarball install extracted.
# Only a file on that list and not on this tarball's list is removed, so a file that was in $SRC before the first tarball
# install (an old copy's own) is never touched. No list yet (the first run of this version) removes nothing.
TARBALL_RECORD="$CLAUDE_DIR/backups/tarball-files.txt"
if [ -n "$TARBALL_LIST" ]; then
  if mkdir -p "$CLAUDE_DIR/backups" && printf '%s\n' "$TARBALL_LIST" > "$TARBALL_RECORD.cs-new"; then
    if [ -f "$TARBALL_RECORD" ]; then
      grep -vxF -f "$TARBALL_RECORD.cs-new" "$TARBALL_RECORD" | while IFS= read -r gone_f; do
        case "$gone_f" in ""|/*|../*|*/../*|*/..) continue ;; esac
        if [ -f "$SRC/$gone_f" ] && [ ! -L "$SRC/$gone_f" ]; then
          if rm -f "$SRC/$gone_f"; then
            log "removed $SRC/$gone_f (the tarball no longer ships it)"
          else
            log "WARN: could not remove $SRC/$gone_f (the tarball no longer ships it); it stays on the record"
            printf '%s\n' "$gone_f" >> "$TARBALL_RECORD.cs-new"
          fi
        fi
      done
    fi
    mv -f "$TARBALL_RECORD.cs-new" "$TARBALL_RECORD" || { rm -f "$TARBALL_RECORD.cs-new"; log "WARN: could not write $TARBALL_RECORD"; }
  else
    rm -f "$TARBALL_RECORD.cs-new"
    log "WARN: could not write $TARBALL_RECORD, so a file the tarball drops later stays in $SRC"
  fi
fi

# ---- install manifest: what an install landed, so a later one removes what main stopped shipping ------
# $CLAUDE_DIR/backups/install-manifest.txt holds one line per landed entry, outside every landed folder
# so a copy cannot corrupt the record that proves it: <sub>/<name>, a tab, what it was (l for a link, f
# for a file, d for a folder), a tab, its value (the link target, the file hash, the folder tree hash).
# After landing, a recorded entry that main no longer ships is removed, only when it still matches its
# record; a mismatch is the person's own, kept and logged. A folder whose landing failed, or a run that
# failed, removes nothing. With no manifest yet (the first run of this version), only the names in
# retired-files.txt are acted on.
# "Shipped": git lists the path under $SRC (tracked, or untracked and not ignored). A $SRC that is not a
# git checkout (a tarball) ships what exists. A git read that fails counts as shipped: never remove on doubt.
# Cost per install: one `git ls-files` process per landed folder, its list kept for every later question
# about that folder; one manifest file written (temp file, then rename); no timer, no other process.
MANIFEST="$CLAUDE_DIR/backups/install-manifest.txt"
RETIRED_DIR="$CLAUDE_DIR/backups/retired"
TAB=$(printf '\t')
NL='
'
HAVE_MANIFEST=0; OLD_RECORD=""
if [ -f "$MANIFEST" ]; then HAVE_MANIFEST=1; OLD_RECORD=$(cat "$MANIFEST"); fi
NEW_RECORD=""
FAILED_SUBS=""
LANDED_DIRS=""   # each landed-dirs.txt folder, one per line, filled by the loop that lands them
GIT_SRC=0; [ ! -e "$SRC/.git" ] || GIT_SRC=1

# ship_load SUB: one git read of everything git lists under SUB, kept in ship_*_<SUB> variables. Sets
# SHIP_RC (git's exit status) and SHIP_LIST (one path per line).
ship_load() {
  sl_k=${1//[^A-Za-z0-9]/_}
  eval "sl_have=\${ship_have_$sl_k:-}"
  if [ -z "$sl_have" ]; then
    sl_out=$( { git -C "$SRC" ls-files --cached --others --exclude-standard -z -- ":(literal)$1" 2>/dev/null; echo "rc=$?"; } | tr '\0' '\n')
    # shellcheck disable=SC2034  # read through the eval below
    sl_rc=${sl_out##*rc=}
    # shellcheck disable=SC2034  # read through the eval below
    sl_list=${sl_out%rc=*}
    eval "ship_have_$sl_k=1; ship_rc_$sl_k=\$sl_rc; ship_list_$sl_k=\$sl_list"
  fi
  eval "SHIP_RC=\$ship_rc_$sl_k; SHIP_LIST=\$ship_list_$sl_k"
}

# shipped PATH [SUB]: PATH is a file, or a folder with a file git lists under it. SUB is the folder whose
# list answers (default: PATH without its last name).
shipped() {
  [ "$GIT_SRC" = 1 ] || { [ -e "$SRC/$1" ]; return; }
  ship_load "${2:-${1%/*}}"
  [ "$SHIP_RC" = 0 ] || return 0
  case "$NL$SHIP_LIST" in *"$NL$1$NL"*|*"$NL$1/"*) return 0 ;; esac
  return 1
}

# A folder whose landing failed removes nothing this run. The run exits 1. A cloud run also writes no install
# record, so the stale-copy check retries the landing; a local run writes no copy marker.
land_failed() { FAILED_SUBS="$FAILED_SUBS $1 "; INSTALL_FAILED=1; return 0; }

# note_landed SUB NAME SRC [LINKED]: record what this run landed at the destination: a link to SRC, a regular file,
# or (skills only) a folder copy. Anything else there, such as a person's own folder at a file name, is not ours.
# A fourth argument says the caller has just read the link and it holds SRC: the link is not read a second time.
note_landed() {
  nl_p="$1/$2"; nl_d="$CLAUDE_DIR/$nl_p"
  if [ -L "$nl_d" ]; then [ -n "${4:-}" ] || [ "$(readlink "$nl_d")" = "$3" ] || return 0; nl_v="l$TAB$3"
  elif [ -d "$nl_d" ]; then [ "$1" = skills ] || return 0; nl_v="d$TAB$(tree_hash "$nl_d")"
  elif [ -f "$nl_d" ]; then nl_v="f$TAB$(sha256_of < "$nl_d")"
  else return 0; fi
  NEW_RECORD="$NEW_RECORD$nl_p$TAB$nl_v$NL"
}

# Names the retire pass never touches, whatever a list or a record says.
protected_name() {
  case "${1##*/}" in guard.d|*.bak.*|*.cs-old|*.cs-new) return 0 ;; esac
  return 1
}

# landed_root PATH: LROOT is the landed folder that PATH is under. With none, LROOT is PATH's own folder and the
# status is false.
landed_root() {
  LROOT=$1
  while case "$LROOT" in */*) true ;; *) false ;; esac; do
    LROOT=${LROOT%/*}
    case "$NL$LANDED_DIRS" in *"$NL$LROOT$NL"*) return 0 ;; esac
  done
  LROOT=${1%/*}; return 1
}

# blocked_parent PATH ROOT: BLOCKED is the first folder between ROOT and PATH, both under $CLAUDE_DIR, that is a link
# or a file, else empty. A landing or a removal through it would act in a folder the install did not make.
blocked_parent() {
  BLOCKED=""; bp_at=$2; bp_left=${1#"$2"/}
  while case "$bp_left" in */*) true ;; *) false ;; esac; do
    bp_at=$bp_at/${bp_left%%/*}; bp_left=${bp_left#*/}
    if [ -L "$CLAUDE_DIR/$bp_at" ] || { [ -e "$CLAUDE_DIR/$bp_at" ] && [ ! -d "$CLAUDE_DIR/$bp_at" ]; }; then
      BLOCKED=$bp_at; return 0
    fi
  done
}

# nest_open PATH ROOT: true when a file may land at PATH: no folder on the way is blocked, or the blocker is a link the
# last install recorded as its own (main turned that file into a folder). The caller removes that link, $BLOCKED.
nest_open() {
  blocked_parent "$1" "$2"
  [ -n "$BLOCKED" ] || return 0
  [ -L "$CLAUDE_DIR/$BLOCKED" ] || return 1
  case "$NL$OLD_RECORD$NL" in *"$NL$BLOCKED${TAB}l$TAB$(readlink "$CLAUDE_DIR/$BLOCKED")$NL"*) return 0 ;; esac
  return 1
}

# land_files SUB: each file under "$SRC/SUB" at any depth, one path per line, relative to it. A file whose name starts
# with a dot is not one. A subfolder whose name does is walked like any other; a link to a folder is not followed.
land_files() {
  for lf_f in "$SRC/$1"/*; do [ -f "$lf_f" ] && printf '%s\n' "${lf_f##*/}"; done
  ( cd "$SRC/$1" 2>/dev/null &&
    find . \( -name __pycache__ -o -name .git \) -prune -o -path './*/*' ! -name '.*' \( -type f -o -type l \) -print |
      LC_ALL=C sort | while IFS= read -r lf_f; do printf '%s\n' "${lf_f#./}"; done )
}

# remove_recorded PATH KIND VALUE: remove the destination only when it still is what the record says.
remove_recorded() {
  rr_d="$CLAUDE_DIR/$1"
  [ -e "$rr_d" ] || [ -L "$rr_d" ] || return 0
  landed_root "$1" || LROOT=${1%%/*}
  blocked_parent "$1" "$LROOT"
  if [ -n "$BLOCKED" ]; then
    log "kept $rr_d: $CLAUDE_DIR/$BLOCKED is not a folder the install made; main no longer ships $1"
    return 0
  fi
  rr_match=0
  case "$2" in
    l) [ -L "$rr_d" ] && [ "$(readlink "$rr_d")" = "$3" ] && rr_match=1 ;;
    f) [ -f "$rr_d" ] && [ ! -L "$rr_d" ] && [ "$(sha256_of < "$rr_d")" = "$3" ] && rr_match=1 ;;
    d) case "$1" in skills/*) [ -d "$rr_d" ] && [ ! -L "$rr_d" ] && [ "$(tree_hash "$rr_d")" = "$3" ] && rr_match=1 ;; esac ;;
  esac
  if [ "$rr_match" = 1 ]; then
    # A folder is removed whole only under skills/. Every other folder holds files and links: rm -f, never -rf.
    case "$2" in
      d) rm_cmd="rm -rf" ;;
      *) rm_cmd="rm -f" ;;
    esac
    if $rm_cmd "$rr_d"; then
      log "removed $rr_d (main no longer ships $1)"
      [ "$2" != d ] || rm -f "$SKILL_COPY_DIR/${1#skills/}"
    else
      log "could not remove $rr_d; the next install tries again"
      return 1
    fi
  else
    log "kept $rr_d: it is not what the last install put there, so it is yours; main no longer ships $1"
  fi
}

# retire_blocked SUB: true when nothing may be removed under SUB this run. A cloud run with any failure removes
# nothing. A local run is blocked only by a landing that failed in SUB (decision install-manifest-prunes).
retire_blocked() {
  [ "$CLOUD" = 1 ] && [ "$INSTALL_FAILED" != 0 ] && return 0
  case "$FAILED_SUBS" in *" $1 "*) return 0 ;; esac
  shipped "$1" "$1" || return 0
  return 1
}

# retire_recorded: remove recorded entries main stopped shipping. Prints the old lines that stay recorded.
retire_recorded() {
  printf '%s\n' "$OLD_RECORD" | while IFS="$TAB" read -r rp rk rv; do
    [ -n "$rp" ] || continue
    case "$NEW_RECORD" in "$rp$TAB"*|*"$NL$rp$TAB"*) continue ;; esac
    protected_name "$rp" && continue
    landed_root "$rp"
    if shipped "$rp" "$LROOT"; then printf '%s\n' "$rp$TAB$rk$TAB$rv"; continue; fi
    if retire_blocked "$LROOT"; then printf '%s\n' "$rp$TAB$rk$TAB$rv"; continue; fi
    remove_recorded "$rp" "$rk" "$rv" >&2 || printf '%s\n' "$rp$TAB$rk$TAB$rv"
  done
}

# list_line_clean LINE: sets LL_OUT to LINE with every CR removed, any # comment cut off and the outer blanks
# trimmed. The result of `tr -d '\r' | sed 's/#.*//; s/^[[:space:]]*//; s/[[:space:]]*$//'`, with no process start.
list_line_clean() {
  LL_OUT=${1//"$CR_CHAR"/}
  LL_OUT=${LL_OUT%%\#*}
  LL_OUT=${LL_OUT#"${LL_OUT%%[![:space:]]*}"}
  LL_OUT=${LL_OUT%"${LL_OUT##*[![:space:]]}"}
}

# retire_listed: first run, no manifest. Act only on names in retired-files.txt (the format of
# landed-dirs.txt) that main does not ship. A link into $SRC or into the clone it is pinned from is removed; anything else (a real file or folder,
# a link that points elsewhere or dangles) is moved to backups/retired, never deleted.
# Prints PENDING when a name was held back, so the manifest is not written yet.
retire_listed() {
  [ -f "$SRC/retired-files.txt" ] || return 0
  while IFS= read -r lp || [ -n "$lp" ]; do
    list_line_clean "$lp"; lp=$LL_OUT
    [ -n "$lp" ] || continue
    case "$lp" in */*) ;; *) continue ;; esac
    protected_name "$lp" && continue
    shipped "$lp" && continue
    ld="$CLAUDE_DIR/$lp"
    # A blocked folder holds the first manifest back only for a name that sits on disk now.
    landed_root "$lp"
    if retire_blocked "$LROOT"; then { [ -e "$ld" ] || [ -L "$ld" ]; } && echo PENDING; continue; fi
    landed_root "$lp" || LROOT=${lp%%/*}
    blocked_parent "$lp" "$LROOT"
    if [ -n "$BLOCKED" ]; then
      { [ -e "$ld" ] || [ -L "$ld" ]; } && log "kept $ld: $CLAUDE_DIR/$BLOCKED is not a folder the install made" >&2
      continue
    fi
    if [ -L "$ld" ] && case "$(readlink "$ld")" in "$SRC"/*|"${CLONE_DIR:-$SRC}"/*) true ;; *) false ;; esac; then
      rm -f "$ld" && log "removed $ld (main no longer ships $lp)" >&2
    elif [ -e "$ld" ] || [ -L "$ld" ]; then
      mkdir -p "$RETIRED_DIR" || { echo PENDING; continue; }
      lto="$RETIRED_DIR/${lp//\//-}.$(date +%Y%m%d%H%M%S)"
      [ ! -e "$lto" ] || lto="$lto.$$"
      if mv "$ld" "$lto"; then log "moved $ld to $lto (main no longer ships $lp)" >&2; else echo PENDING; fi
    fi
  done < "$SRC/retired-files.txt"
}

# retire_and_record: after every folder landed. Writes the manifest atomically (temp file, then rename).
retire_and_record() {
  if [ "$HAVE_MANIFEST" = 1 ]; then
    kept=$(retire_recorded)
    [ -z "$kept" ] || NEW_RECORD="$NEW_RECORD$kept$NL"
  else
    pending=$(retire_listed)
    [ -z "$pending" ] || return 0
  fi
  mkdir -p "$CLAUDE_DIR/backups" || { log "WARN: could not make $CLAUDE_DIR/backups, so $MANIFEST is not written"; return 0; }
  printf '%s' "$NEW_RECORD" | LC_ALL=C sort > "$MANIFEST.cs-new" && mv -f "$MANIFEST.cs-new" "$MANIFEST" \
    || { rm -f "$MANIFEST.cs-new"; log "WARN: could not write $MANIFEST"; }
}

# A real file where land_dir()/land_skills_dir() expect a symlink is
# either a person's own pre-existing file (first local install ever: back it up) or this same
# installer's own earlier copy, left by a no-symlink-rights `ln -sfn` fallback on a prior local
# run (repeat install: no backup, per D: copy-mode-overwrites-no-backup). Content can't tell
# these apart (the source file legitimately changes between runs, e.g. a skill's SKILL.md), so
# this marker does: its absence means no local install has landed here before, so any real file
# now is a person's own and gets backed up; once it exists, every local run after the first
# treats a real file at a landed name as its own prior copy. Written once, at the end of a
# successful local run, below. (The settings.json block also reads it, only to pick the
# first-ever backup name settings.json.orig.)
COPY_MARKER="$CLAUDE_DIR/.claude-settings-installed"
FIRST_LOCAL_RUN=1
[ "$CLOUD" = 1 ] || [ ! -e "$COPY_MARKER" ] || FIRST_LOCAL_RUN=0

# ---- ~/.claude/CLAUDE.md : pointer -------------------------------------------------------------
# Use ~/ when the repo sits in $HOME so the same line works on any machine.
case "$SRC" in
  "$HOME"/*) POINTER="@~/${SRC#"$HOME"/}/CLAUDE.md" ;;
  *)         POINTER="@$SRC/CLAUDE.md" ;;
esac

TARGET_MD="$CLAUDE_DIR/CLAUDE.md"
if [ -f "$TARGET_MD" ] && ! grep -qx -- "$POINTER" "$TARGET_MD"; then
  BAK="$TARGET_MD.bak.$(date +%Y%m%d%H%M%S)"
  cp "$TARGET_MD" "$BAK"
  log "existing $TARGET_MD backed up to $BAK; fold anything you want to keep into ${OWN_CHECKOUT:-$SRC}/CLAUDE.md"
fi
# Exact match, trailing newline included (the appended x keeps $(...) from trimming it). A match is left
# alone: a rewrite truncates the file, and a session that starts in that window reads it empty.
if [ -f "$TARGET_MD" ] && [ "$(cat "$TARGET_MD"; printf x)" = "$POINTER
x" ]; then
  log "$TARGET_MD already holds $POINTER"
else
  if [ -L "$TARGET_MD" ]; then
    # A link keeps its place: the write goes through it to its target, as it always did. A rename would replace the link.
    printf '%s\n' "$POINTER" > "$TARGET_MD" || refuse "could not write $TARGET_MD"
  else
    # temp file then rename: no reader sees the file empty. mv_retry: a session holds CLAUDE.md open, and Windows
    # refuses a rename over an open file.
    printf '%s\n' "$POINTER" > "$TARGET_MD.new" && mv_retry "$TARGET_MD.new" "$TARGET_MD" \
      || { rm -f "$TARGET_MD.new"; refuse "could not write $TARGET_MD"; }
  fi
  log "wrote $TARGET_MD -> $POINTER"
fi

# land_bak_file PATH: a copy of a person's own file or folder, beside it, as PATH.bak.<time>. A copy, never a move:
# the name keeps its content until land_link renames the new link over it.
land_bak_file() {
  BAK="$1.bak.$(date +%Y%m%d%H%M%S)"
  cp -pR "$1" "$BAK" || { log "could not back up $1 to $BAK"; return 1; }
  log "existing $1 copied to $BAK"
}
land_bak_skill() { backup_skill "$1" "${1##*/}" copy; }

# land_tmp_open SUB / land_tmp_close: the temp folder $CLAUDE_DIR/.land.cs-new/SUB that land_link makes its links in.
# land_dir and land_skills_dir open it once and close it once, so a run starts no program per file for it.
land_tmp_open() {
  rm -rf "$CLAUDE_DIR/.land.cs-new"
  mkdir -p "$CLAUDE_DIR/.land.cs-new/$1" || return 1
}
land_tmp_close() { rm -rf "$CLAUDE_DIR/.land.cs-new"; }

# probe_links: once per run, on a Windows uname only, tries one link in a scratch folder under $CLAUDE_DIR. A refused link
# sets LINKS_OK=0, and the whole run lands copies (land_link), when no symlink right exists.
# CLAUDE_SETTINGS_FORCE_COPY=1 (exactly 1) does the same, with no probe.
# The probe reads the exit of `ln -s`, which is expected to fail under nativestrict when no link can be made
# (unmeasured, see decision install-sh-stays-off-windows). A run that passes the probe links every path, and one refused
# link stays a failure. Never one probe per file. The probe link and its target are absolute paths in the probe folder,
# so its arguments name no shipped path and a test stub that copies its target finds it.
LINKS_OK=1
LINKS_PROBED=0
probe_links() {
  [ "$LINKS_PROBED" = 1 ] && return 0
  LINKS_PROBED=1
  [ "$IS_WINDOWS" = 1 ] || return 0
  if [ "${CLAUDE_SETTINGS_FORCE_COPY:-}" = 1 ]; then
    LINKS_OK=0
    log "CLAUDE_SETTINGS_FORCE_COPY=1, so this run lands copies"
    return 0
  fi
  pl_dir="$CLAUDE_DIR/.cs-linkprobe.$$"
  rm -rf "$pl_dir"
  if mkdir -p "$pl_dir" && : > "$pl_dir/t" && ln -s "$pl_dir/t" "$pl_dir/l" 2>/dev/null; then :
  else
    LINKS_OK=0
    log "no symlink right here (Developer Mode or an administrator is needed), so this run lands copies"
  fi
  rm -rf "$pl_dir"
}

# land_refresh SRC DEST: DEST is a real folder from an earlier copy run. SRC's files are copied over it, then each path
# under DEST that SRC lacks is removed (deepest first), so the name is never renamed away.
# A failed copy returns 1 and leaves DEST partly refreshed; the next run finishes it.
land_refresh() {
  cp -R "$1/." "$2/" || { log "could not refresh $2; it may be partly refreshed, and the next run finishes it"; return 1; }
  ( cd "$2" && find . -mindepth 1 -depth ) | while IFS= read -r lr_p; do
    [ -e "$1/$lr_p" ] || rm -rf "${2:?}/$lr_p"
  done
  return 0
}

# land_link SRC DEST SUB BACKUP_FN: make DEST a link to SRC (a copy of SRC when probe_links found no symlink right; a
# guard file is copied through stage_file, so it carries this run's stamp). The link is made under a temp name in
# $CLAUDE_DIR/.land.cs-new/SUB (land_tmp_open made it), then renamed over DEST, so a failed link leaves DEST as it was
# (a guard file on a machine with no link rights). The temp folder sits on the same disk as DEST and keeps DEST's last
# two path parts. A temp link a failed step leaves is removed with the folder, by land_tmp_close.
# A real file or link at DEST is replaced by the rename (mv_retry: Windows refuses a rename over a file a reader
# holds open). On a first local run, BACKUP_FN copies a real DEST first, once the link exists. After that, a real
# file here is this installer's own earlier copy (D: copy-mode-overwrites-no-backup). Returns 1 on any failure.
# Named exception: a rename cannot replace a folder, so a real folder at DEST is removed after its link exists and
# its backup is taken; that name has a short gap, once. A copy run does the same on its first run (the backup is a
# copy, so the old folder goes aside and is removed with the temp folder), and a rerun refreshes the folder in place
# (land_refresh). A link to a folder at DEST that a copy run replaces is removed first: it cannot be renamed over
# without a link flag. A link to a file is not removed; the rename replaces it in one step, so the file is never absent.
land_link() {
  ll_src="$1"; ll_dest="$2"; ll_tmp="$CLAUDE_DIR/.land.cs-new/$3/${2##*/}"; ll_aside=""
  if [ "$LINKS_OK" != 1 ] && [ -d "$ll_src" ] && [ -d "$ll_dest" ] && [ ! -L "$ll_dest" ] && [ -z "$4" ]; then
    land_refresh "$ll_src" "$ll_dest"; return
  fi
  if [ "$LINKS_OK" = 1 ]; then ln -sfn "$ll_src" "$ll_tmp" || return 1
  elif [ -d "$ll_src" ]; then cp -R "$ll_src" "$ll_tmp" || return 1
  else stage_file "$ll_src" "$ll_tmp" || return 1; fi
  if [ -e "$ll_dest" ] && [ ! -L "$ll_dest" ]; then
    if [ -n "$4" ] && ! "$4" "$ll_dest"; then return 1; fi
    if [ ! -d "$ll_dest" ]; then :
    elif [ "$LINKS_OK" = 1 ]; then rm -rf "$ll_dest"
    else ll_aside="$ll_tmp.old"; mv_retry "$ll_dest" "$ll_aside" || return 1; fi
  fi
  if [ "$LINKS_OK" != 1 ]; then
    [ ! -L "$ll_dest" ] || [ ! -d "$ll_dest" ] || rm -f "$ll_dest"
    mv_retry "$ll_tmp" "$ll_dest" || { [ -z "$ll_aside" ] || mv_retry "$ll_aside" "$ll_dest"; return 1; }
  elif [ -L "$ll_dest" ]; then link_over "$ll_tmp" "$ll_dest"
  else mv_retry "$ll_tmp" "$ll_dest"; fi
}

# links_scan: reads, with one readlink call, which links LS_DEST[i] hold exactly LS_WANT[i], and lists each such
# LS_KEY[i] in LINKS_RIGHT, between newlines. A readlink process per file is the cost this avoids. A string match, not
# -ef: a link that reaches the right file by another path is rewritten, since the install record holds $SRC's path.
# The output is read by position only when readlink exits 0 with one line per link. Anything else (a target that holds
# a newline, a link gone meanwhile) reads each link by itself. links_add takes no key that holds a newline.
links_scan() {
  LINKS_RIGHT=$NL
  ls_n=${#LS_DEST[@]}
  [ "$ls_n" -gt 0 ] || return 0
  if ls_out=$(readlink "${LS_DEST[@]}" 2>/dev/null && echo .); then
    ls_i=0
    while IFS= read -r ls_line; do
      [ "$ls_i" -ge "$ls_n" ] || [ "$ls_line" != "${LS_WANT[$ls_i]}" ] || LINKS_RIGHT=$LINKS_RIGHT${LS_KEY[$ls_i]}$NL
      ls_i=$((ls_i + 1))
    done <<EOF
$ls_out
EOF
    [ "$ls_i" != $((ls_n + 1)) ] || return 0
    LINKS_RIGHT=$NL
  fi
  ls_i=0
  while [ "$ls_i" -lt "$ls_n" ]; do
    [ "$(readlink "${LS_DEST[$ls_i]}")" != "${LS_WANT[$ls_i]}" ] || LINKS_RIGHT=$LINKS_RIGHT${LS_KEY[$ls_i]}$NL
    ls_i=$((ls_i + 1))
  done
}
# links_add KEY DEST WANT: queues DEST for links_scan when it is a link now.
links_add() {
  case "$1" in *"$NL"*) return 0 ;; esac
  [ -L "$2" ] || return 0
  LS_KEY[${#LS_KEY[@]}]=$1; LS_DEST[${#LS_DEST[@]}]=$2; LS_WANT[${#LS_WANT[@]}]=$3
}

# land_guard_set_open: a copy run stages the guard set before it lands any hooks/ file, so a guard run sees the old set or the
# new one, never a mix (decision install-hooks-whole). stage_guard_set, the home the cloud
# stage uses, writes every stamped guard file and each file hooks/guard-set.txt names into hooks/guard.d/<id>/. Then
# guard.py lands first: a stamped guard.py loads the set of its own id, so that one landing switches. GUARD_SET=1 says the
# stage is made. A failed stage removes the folder, lands no guard file (GUARD_STAGE_FAILED), and fails the run.
# GUARD_PREV_ID is the id the guard.py there carried: its set stays one more run, for a guard that read it before the switch.
GUARD_SET=0
GUARD_STAGE_FAILED=0
GUARD_PREV_ID=""
land_guard_set_open() {
  GUARD_PREV_ID=$(sed -n 's/^INSTALL_ID = "\([^"]*\)".*/\1/p' "$DEST_DIR/guard.py" 2>/dev/null)
  GUARD_PREV_ID=${GUARD_PREV_ID%%"$NL"*}
  [ -f "$SRC/hooks/guard.py" ] || [ -f "$SRC/hooks/guard-set.txt" ] || return 0
  if stage_guard_set "$SRC/hooks" "$DEST_DIR"; then GUARD_SET=1
  else
    rm -rf "$DEST_DIR/guard.d/$INSTALL_ID_VALUE"
    GUARD_STAGE_FAILED=1; land_failed hooks
    log "could not stage the guard files in $DEST_DIR/guard.d; the guard files there stay as they were"
  fi
}

# land_guard_set_close: removes every hooks/guard.d/<id> but this run's and the previous one's.
land_guard_set_close() {
  [ "$GUARD_SET" = 1 ] || return 0
  for gs_d in "$DEST_DIR/guard.d"/*; do
    [ -d "$gs_d" ] || continue
    gs_n=${gs_d##*/}
    [ "$gs_n" != "$INSTALL_ID_VALUE" ] && [ "$gs_n" != "$GUARD_PREV_ID" ] || continue
    rm -rf "$gs_d" || log "could not remove $gs_d; left behind"
  done
}

# ---- ~/.claude/agents and ~/.claude/lint --------------------------------------------------------
# agents/: one file per role (builder, reviewer). lint/: the STE linter and the report guard.
# Local: per-file symlink. Cloud: stage_dir copies into the generation and gen_link links.
#
# Both modes land only files git lists under "$SRC/$sub" (shipped, see above), and record each one in
# the install manifest. A later run removes a recorded entry main no longer ships (retire_and_record,
# after every folder landed), so "$DEST_DIR" does not keep the union of every file that has ever
# existed. Nothing here prunes by looking at a dangling link: a link or copy is removed only when the
# manifest recorded it and it still matches its record, so a person's own file or link is never touched.
# A failed link or copy marks the folder, and nothing under it is removed this run.
#
# A file in a subfolder lands too, linked by itself in a real folder under "$DEST_DIR". A link or a file of the
# person's on the way there is a failed landing. No subfolder is ever removed.
land_dir() {
  sub="$1"
  DEST_DIR="$CLAUDE_DIR/$sub"
  probe_links
  mkdir -p "$DEST_DIR" || land_failed "$sub"
  land_tmp_open "$sub" || log "could not make $CLAUDE_DIR/.land.cs-new/$sub; a link into $sub fails"
  GUARD_SET=0; GUARD_STAGE_FAILED=0
  [ "$sub" = hooks ] && [ "$LINKS_OK" != 1 ] && land_guard_set_open
  LANDED=""
  ld_files=$(land_files "$sub")
  LS_KEY=(); LS_DEST=(); LS_WANT=()
  while IFS= read -r rel; do
    links_add "$rel" "$DEST_DIR/$rel" "$SRC/$sub/$rel"
  done <<EOF
$ld_files
EOF
  links_scan
  # A copy run with a guard set lands guard.py in pass 1 and every other file in pass 2. Every other run has pass 2 only.
  # Only a file at the top of the folder is a guard file: a file in a subfolder is never guard.py or guard_*.py.
  for ld_pass in 1 2; do
  [ "$ld_pass$GUARD_SET" != 10 ] || continue
  while IFS= read -r rel; do
    f="$SRC/$sub/$rel"
    [ -f "$f" ] || continue
    case "$ld_pass$rel" in 1guard.py) ;; 1*) continue ;; 2guard.py) [ "$GUARD_SET" != 1 ] || continue ;; esac
    if [ "$GUARD_STAGE_FAILED" = 1 ]; then
      case "$rel" in */*) ;; *) case "$sub/$rel" in hooks/guard.py|hooks/guard_*.py) continue ;; esac ;; esac
    fi
    # A file git does not list (retired, or ignored) is not landed.
    shipped "$sub/$rel" "$sub" || continue
    # The rm shim is not landed on Windows (decision rm-path-wrapper): the destructive-delete guard holds the line there.
    [ "$IS_WINDOWS" = 1 ] && [ "$sub/$rel" = bin/rm ] && continue
    DEST="$DEST_DIR/$rel"
    if ! nest_open "$sub/$rel" "$sub"; then
      log "kept $CLAUDE_DIR/$BLOCKED: a link or a file of yours sits where a folder under $sub lands; nothing under $sub is removed this run"
      land_failed "$sub"; continue
    fi
    [ -z "$BLOCKED" ] || rm -f "$CLAUDE_DIR/$BLOCKED"
    # The test first: mkdir is a process, and nearly every file's folder is there already.
    [ -d "${DEST%/*}" ] || mkdir -p "${DEST%/*}" || { land_failed "$sub"; continue; }
    # A person's own folder at a file name is never replaced or removed. Nothing under this folder is removed this run,
    # but a kept folder is the person's choice, not a failure: the run does not exit 1 for it.
    # (A first local run backs it up below, as it does any file of the person's.)
    if [ -d "$DEST" ] && [ ! -L "$DEST" ] && [ "$FIRST_LOCAL_RUN" != 1 ]; then
      log "kept $DEST: a folder of yours sits where the file $sub/$rel lands; nothing under $sub is removed this run"
      FAILED_SUBS="$FAILED_SUBS $sub "; continue
    fi
    # -L again: the removal of a blocking link above can take away a link that links_scan read through it.
    if [ -L "$DEST" ] && case "$LINKS_RIGHT" in *"$NL$rel$NL"*) true ;; *) false ;; esac; then
      LANDED="$LANDED $rel"; note_landed "$sub" "$rel" "$f" linked; continue
    fi
    # A real file at DEST (not a symlink): on the first local install ever, it is a
    # person's own file, backed up. After that, a real file here is this same
    # installer's own earlier copy (`ln -sfn` fell back to copying it on a
    # no-symlink-rights machine): replace it, no backup (D: copy-mode-overwrites-no-backup).
    ll_bak=""
    [ "$FIRST_LOCAL_RUN" != 1 ] || ll_bak=land_bak_file
    land_link "$f" "$DEST" "$sub" "$ll_bak" || { land_failed "$sub"; continue; }
    LANDED="$LANDED $rel"
    note_landed "$sub" "$rel" "$f"
  done <<EOF
$ld_files
EOF
  done
  land_guard_set_close
  land_tmp_close
  [ -n "$LANDED" ] && log "$sub in $DEST_DIR:$LANDED"
}

# Skill backups never land inside skills/ or any folder Claude Code scans: a backup there loads as
# one more skill, and cloud runs install at every resume and merge. They go to
# "$CLAUDE_DIR/backups/skills/<name>.<time>". A backup is moved there, never deleted.
SKILL_BAK_DIR="$CLAUDE_DIR/backups/skills"
# What an older cloud run last copied into skills/<name>, as a tree hash, kept outside skills/: gen_skill_copy reads it.
SKILL_COPY_DIR="$CLAUDE_DIR/backups/skill-copies"

# Print a hash of a directory tree: every file path and every file content.
# It covers file names and contents only, so a mode, empty-folder or symlink-only change is replaced with no backup.
# __pycache__ folders and *.pyc files are runtime files a script writes when it runs through the live link, not
# part of the skill, so they stay out of the hash.
tree_hash() {
  [ -d "$1" ] || return 1
  ( cd "$1" && find . -name __pycache__ -type d -prune -o -type f ! -name '*.pyc' -print | LC_ALL=C sort | while IFS= read -r f; do
      printf '%s ' "$f"; sha256_of < "$f"
    done ) | sha256_of
}
sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum; else shasum -a 256; fi | { read -r sh_hash _ && printf '%s\n' "$sh_hash" || :; }
}

# Move $1 to the skill backup folder as $2.<time>. A name that is taken gets the pid added.
# With a third argument "copy" the folder is copied, not moved: it is the live generation's own skill, which a
# running session still reads, so it must stay whole until the switch.
backup_skill() {
  mkdir -p "$SKILL_BAK_DIR"
  BAK="$SKILL_BAK_DIR/$2.$(date +%Y%m%d%H%M%S)"
  [ ! -e "$BAK" ] || BAK="$BAK.$$"
  if [ "${3:-}" = copy ]; then
    cp -r "$1" "$BAK" || { log "could not back up $1 to $BAK"; return 1; }
    log "existing $1 copied to $BAK"
  else
    mv "$1" "$BAK"
    log "existing $1 moved to $BAK"
  fi
}

# An older installer left skills/<name>.bak.<time> folders. Move each out of skills/.
move_old_skill_baks() {
  for old in "$DEST_DIR"/*.bak.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]; do
    [ -d "$old" ] && [ ! -L "$old" ] || continue
    bn=${old##*/}
    mkdir -p "$SKILL_BAK_DIR"
    to="$SKILL_BAK_DIR/$bn"
    [ ! -e "$to" ] || to="$to.$$"
    mv "$old" "$to"
    log "old backup $old moved to $to"
  done
}

# skills/ lands differently from land_dir(): each skills/<name>/ is ONE whole-directory
# symlink, ~/.claude/skills/<name> -> <clone>/skills/<name>, not a per-file symlink. The
# skills docs allow a skill entry to be "a symlink to a directory elsewhere on disk". A
# per-file loop like land_dir()'s `for f in "$SRC/$sub"/*; do [ -f "$f" ] || continue` would
# skip every skill subdirectory outright, so a landed skill never appeared under
# ~/.claude/skills at all; that is the defect this function exists to not have.
#
# A pre-existing entry this repo does NOT ship (a person's own skill) is never touched: the
# loop only ever looks at names under "$SRC/skills", so a name absent there is never a
# candidate, never backed up, never pruned.
land_skills_dir() {
  DEST_DIR="$CLAUDE_DIR/skills"
  probe_links
  mkdir -p "$DEST_DIR" || land_failed skills
  land_tmp_open skills || log "could not make $CLAUDE_DIR/.land.cs-new/skills; a link into skills fails"
  move_old_skill_baks
  LANDED=""
  LS_KEY=(); LS_DEST=(); LS_WANT=()
  for d in "$SRC/skills"/*; do
    links_add "${d##*/}" "$DEST_DIR/${d##*/}" "$d"
  done
  links_scan
  for d in "$SRC/skills"/*; do
    [ -d "$d" ] || continue
    name=${d##*/}
    # A folder with no file git lists (retired, or only ignored files) is not landed.
    shipped "skills/$name" || continue
    DEST="$DEST_DIR/$name"
    if [ -L "$DEST" ] && case "$LINKS_RIGHT" in *"$NL$name$NL"*) true ;; *) false ;; esac; then
      LANDED="$LANDED $name"; note_landed skills "$name" "$d" linked; continue
    fi
    # A real directory at DEST (not a symlink): on the first local install ever, it is a
    # person's own hand-made skill, backed up. After that, a real directory here is this
    # same installer's own earlier copy, from a no-symlink-rights machine where `ln -sfn`
    # fell back to copying it: replace it, no backup (D: copy-mode-overwrites-no-backup).
    ll_bak=""
    [ "$FIRST_LOCAL_RUN" != 1 ] || ll_bak=land_bak_skill
    land_link "$d" "$DEST" skills "$ll_bak" || { land_failed skills; continue; }
    LANDED="$LANDED $name"
    note_landed skills "$name" "$d"
  done
  land_tmp_close
  [ -n "$LANDED" ] && log "skills in $DEST_DIR:$LANDED"
}
# ---- ~/.claude/rules/windows-store-app.md : only where the store-style Claude app is installed --------------------
# A local Windows run asks PowerShell for the app's package (decision install-sh-stays-off-windows). A result lands the
# file, as land_dir lands one. No result, or a check that fails, lands nothing and removes nothing: an earlier copy
# stays recorded in the manifest while main ships the file. A file or link of the person's at that name is left as it is.
# Cost: one PowerShell start per Windows install run.
land_app_warning() {
  [ "$IS_WINDOWS" = 1 ] || return 0
  aw=rules/windows-store-app.md
  shipped "$aw" rules || return 0
  aw_ps=""
  for aw_c in powershell.exe powershell pwsh.exe pwsh; do
    command -v "$aw_c" >/dev/null 2>&1 && { aw_ps=$aw_c; break; }
  done
  if [ -z "$aw_ps" ] || ! aw_out=$("$aw_ps" -NoProfile -NonInteractive -Command 'Get-AppxPackage -Name *Claude*' 2>/dev/null </dev/null); then
    log "could not check for the store-style Claude app, so its warning is not added"
    return 0
  fi
  [ -n "${aw_out//[[:space:]]/}" ] || return 0
  aw_src="$SRC/$aw"; aw_dest="$CLAUDE_DIR/$aw"
  # Ours: it holds or links to the source, or it still is what the last install recorded.
  if [ -L "$aw_dest" ]; then
    aw_to=$(readlink "$aw_dest")
    case "$aw_to$NL$OLD_RECORD$NL" in "$aw_src$NL"*|*"$NL$aw${TAB}l$TAB$aw_to$NL"*) ;; *) aw_to="" ;; esac
  elif [ -f "$aw_dest" ]; then
    aw_to=$(sha256_of < "$aw_dest")
    case "$(sha256_of < "$aw_src")$NL$OLD_RECORD$NL" in "$aw_to$NL"*|*"$NL$aw${TAB}f$TAB$aw_to$NL"*) ;; *) aw_to="" ;; esac
  elif [ -e "$aw_dest" ]; then aw_to=""
  else aw_to=absent; fi
  if [ -z "$aw_to" ]; then
    log "kept $aw_dest: it is yours, so the store-app warning is not added"
    return 0
  fi
  probe_links
  mkdir -p "${aw_dest%/*}" || { land_failed rules; return 0; }
  land_tmp_open rules || log "could not make $CLAUDE_DIR/.land.cs-new/rules; a link into rules fails"
  if land_link "$aw_src" "$aw_dest" rules ""; then
    note_landed rules "${aw##*/}" "$aw_src"
    log "rules in ${aw_dest%/*}: ${aw##*/}"
  else
    land_failed rules
  fi
  land_tmp_close
}

# ---- cloud: one generation per run (decision install-hooks-whole) ------------------------------------
# A cloud run stages the whole shipped set, plus the generated settings.json, in one folder:
# $CLAUDE_DIR/installs/<id>.tmp, renamed to installs/<id> when it is whole. Each landed file, each skill folder
# and settings.json is then a link through $CLAUDE_DIR/.cs-current, and one rename of that link switches the
# install to the new folder. The link targets name no generation, so a refresh makes links only for new names.
# A copy that fails removes the stage and leaves the old generation whole: the run exits 1 and writes no record.
# A generation retired more than an hour ago (its mtime, touched at the switch) is removed after a good switch,
# never the current one.
GEN_ROOT="$CLAUDE_DIR/installs"
GEN_CUR="$CLAUDE_DIR/.cs-current"
GEN_STAGE="$GEN_ROOT/$INSTALL_ID_VALUE.tmp"
GEN_DIR="$GEN_ROOT/$INSTALL_ID_VALUE"
GEN_LINKS=""     # one landed path per line, relative to $CLAUDE_DIR: what the links cover
GEN_NEW=""       # the links this run made where nothing was: removed again when the switch fails
GEN_ABORTED=0

# gen_abort: the old generation stays live. Removes the stage and the folder this run named, then fails the run.
gen_abort() {
  rm -rf "$GEN_STAGE" "$GEN_DIR"
  GEN_ABORTED=1
  INSTALL_FAILED=1
}

# stage_file SRC DEST: DEST is in the stage, which no reader sees yet, so it is written in place. In guard.py and
# guard_*.py and the launcher only, the whole placeholder line gets this run's id, so hooks/guard.py can tell a half-installed
# set from a whole one. No other line is touched.
# An optional CR before the line end is kept.
stage_file() {
  case "$1" in
    */guard.py|*/guard_*.py|*/"$LAUNCHER_NAME")
      sed "s/^$STAMP_PLACEHOLDER\($CR_CHAR\{0,1\}\)\$/INSTALL_ID = \"$INSTALL_ID_VALUE\"\1/" "$1" > "$2" ;;
    *) cp "$1" "$2" ;;
  esac
}

# stage_guard_set SRC_HOOKS STAGE_HOOKS: the guard set goes in the generation's hooks/guard.d/<id>/: every guard
# file (guard.py and guard_*.py), stamped, and each file hooks/guard-set.txt names (the one list of the guard set: the
# modules which the guard imports or reads beside itself, and the tools a launcher in bin runs). hooks/guard.py finds
# it by its own real path, so it is the set of its generation. A manifest with no entry fails the stage when a
# guard.py is in the source: a set built from the globs alone would land a guard that cannot import. A source with
# no manifest at all stages the guard files alone.
stage_guard_set() {
  sg_dir="$2/guard.d/$INSTALL_ID_VALUE"
  sg_names=""
  if [ -f "$1/guard-set.txt" ]; then
    sg_names=$(tr -d '\r' < "$1/guard-set.txt" | sed 's/#.*//; s/^[[:space:]]*//; s/[[:space:]]*$//' | grep -v '^$')
    if [ -z "$sg_names" ] && [ -f "$1/guard.py" ]; then
      log "hooks/guard-set.txt names no file, so the guard set would be empty"
      return 1
    fi
  fi
  mkdir -p "$sg_dir" || return 1
  for gf in "$1"/guard.py "$1"/guard_*.py; do
    [ -f "$gf" ] || continue
    stage_file "$gf" "$sg_dir/${gf##*/}" || return 1
  done
  for sg_name in $sg_names; do
    [ -f "$1/$sg_name" ] || continue
    stage_file "$1/$sg_name" "$sg_dir/$sg_name" || return 1
  done
}

# stage_dir SUB: copy the files git lists under "$SRC/$SUB", at any depth, into the stage and name each for a link.
# A person's own folder at a file name, or link or file at a subfolder name, is never replaced: the run exits 1.
stage_dir() {
  sd_sub="$1"
  # The live folder must be makeable too: the links go in it.
  mkdir -p "$CLAUDE_DIR/$sd_sub" || land_failed "$sd_sub"
  mkdir -p "$GEN_STAGE/$sd_sub" || { log "could not make $GEN_STAGE/$sd_sub; the old install stays as it was"; gen_abort; return 1; }
  if [ "$sd_sub" = hooks ] && ! stage_guard_set "$SRC/hooks" "$GEN_STAGE/hooks"; then
    log "could not stage the guard files; the old install stays as it was"; gen_abort; return 1
  fi
  while IFS= read -r rel; do
    f="$SRC/$sd_sub/$rel"
    [ -f "$f" ] || continue
    # A file git does not list (retired, or ignored) is not landed.
    shipped "$sd_sub/$rel" "$sd_sub" || continue
    if ! nest_open "$sd_sub/$rel" "$sd_sub"; then
      log "kept $CLAUDE_DIR/$BLOCKED: a link or a file of yours sits where a folder under $sd_sub lands; nothing under $sd_sub is removed this run"
      land_failed "$sd_sub"; continue
    fi
    if [ -d "$CLAUDE_DIR/$sd_sub/$rel" ] && [ ! -L "$CLAUDE_DIR/$sd_sub/$rel" ]; then
      log "kept $CLAUDE_DIR/$sd_sub/$rel: a folder of yours sits where the file $sd_sub/$rel lands; nothing under $sd_sub is removed this run"
      land_failed "$sd_sub"; continue
    fi
    sd_to="$GEN_STAGE/$sd_sub/$rel"
    if ! { { [ -d "${sd_to%/*}" ] || mkdir -p "${sd_to%/*}"; } && stage_file "$f" "$sd_to"; }; then
      log "could not copy $f into $GEN_STAGE; the old install stays as it was"; gen_abort; return 1
    fi
    GEN_LINKS="$GEN_LINKS$sd_sub/$rel$NL"
  done <<EOF
$(land_files "$sd_sub")
EOF
}

# stage_skills_dir: each shipped skill is copied whole into the stage.
stage_skills_dir() {
  mkdir -p "$CLAUDE_DIR/skills" || land_failed skills
  mkdir -p "$GEN_STAGE/skills" || { log "could not make $GEN_STAGE/skills; the old install stays as it was"; gen_abort; return 1; }
  for d in "$SRC/skills"/*; do
    [ -d "$d" ] || continue
    name=${d##*/}
    # A folder with no file git lists (retired, or only ignored files) is not landed.
    shipped "skills/$name" || continue
    if ! cp -r "$d" "$GEN_STAGE/skills/$name"; then
      log "could not copy $d into $GEN_STAGE; the old install stays as it was"; gen_abort; return 1
    fi
    GEN_LINKS="$GEN_LINKS""skills/$name$NL"
  done
}

# link_over_flag: the mv flag that renames a link over a link to a folder (the no-target-directory form): -T on
# GNU, -h on BSD and macOS. It is found once by trying each flag on scratch links. Trying a flag on the real rename
# would make a failed mv and then a second one, two renames over the live name where the switch must be one.
# Prints nothing when neither flag works.
LINK_OVER_FLAG=""
link_over_flag() {
  [ -z "$LINK_OVER_FLAG" ] || { printf '%s' "$LINK_OVER_FLAG"; return 0; }
  lf_dir="$CLAUDE_DIR/.cs-mvprobe.$$"
  rm -rf "$lf_dir"
  if mkdir -p "$lf_dir/d" && ln -s d "$lf_dir/a"; then
    for lf in -fT -fh; do
      rm -f "$lf_dir/b" "$lf_dir/d/b"
      ln -s d "$lf_dir/b" || break
      if mv "$lf" "$lf_dir/b" "$lf_dir/a" 2>/dev/null && [ ! -e "$lf_dir/d/b" ] && [ ! -L "$lf_dir/b" ]; then
        LINK_OVER_FLAG=$lf; break
      fi
    done
  fi
  rm -rf "$lf_dir"
  printf '%s' "$LINK_OVER_FLAG"
}

# link_over TMP DEST: rename the link TMP over DEST in one step. DEST that is a link to a folder needs mv's
# no-target-directory form (link_over_flag), or mv puts TMP inside that folder. The idiom of
# point_at in merge/install_from_main.sh. Never ln -sfn: GNU ln -f removes DEST before it makes the link.
link_over() {
  if [ -L "$2" ]; then
    lo_flag=$(link_over_flag)
    [ -n "$lo_flag" ] || { log "could not replace the link $2: mv has no no-target-directory flag"; return 1; }
    LINK_OVER_FLAG=$lo_flag
    mv "$lo_flag" "$1" "$2" || { log "could not replace the link $2"; return 1; }
  else
    mv -f "$1" "$2" || { log "could not replace $2"; return 1; }
  fi
}

# gen_skill_copy DEST NAME: a skill that is a real folder or an outside link here cannot take a link by rename. Our
# own copy (its tree hash is the recorded one, or the source's) is removed, a hand edit or a person's skill is
# backed up first. That skill has a short gap, once, and no other name has one.
gen_skill_copy() {
  have=$(tree_hash "$1"); rec=$(cat "$SKILL_COPY_DIR/$2" 2>/dev/null)
  if [ -n "$have" ] && { [ "$have" = "$rec" ] || [ "$have" = "$(tree_hash "$SRC/skills/$2")" ]; }; then
    rm -rf "$1"
  else
    backup_skill "$1" "$2"
  fi
  rm -f "$SKILL_COPY_DIR/$2"
}

# gen_link REL: make "$CLAUDE_DIR/REL" a link to "$GEN_CUR/REL", through a link at a temp name that a rename puts
# in place. A link that already has that target stays as it is.
gen_link() {
  gl_dest="$CLAUDE_DIR/$1"; gl_to="$GEN_CUR/$1"
  # An own link on the way goes first: mkdir -p would follow it into the generation.
  if landed_root "$1"; then
    nest_open "$1" "$LROOT" || return 1
    [ -z "$BLOCKED" ] || rm -f "$CLAUDE_DIR/$BLOCKED" || return 1
  fi
  if [ -L "$gl_dest" ] && [ "$(readlink "$gl_dest")" = "$gl_to" ]; then return 0; fi
  [ -d "${gl_dest%/*}" ] || mkdir -p "${gl_dest%/*}" || return 1
  gl_had=0
  if [ -e "$gl_dest" ] || [ -L "$gl_dest" ]; then gl_had=1; fi
  case "$1" in
    skills/*) if [ -d "$gl_dest" ]; then gen_skill_copy "$gl_dest" "${1#skills/}"; gl_had=0; fi ;;
  esac
  gl_tmp="$gl_dest.cs-new"
  rm -f "$gl_tmp"
  ln -s "$gl_to" "$gl_tmp" || return 1
  link_over "$gl_tmp" "$gl_dest" || { rm -f "$gl_tmp"; return 1; }
  [ "$gl_had" = 1 ] || GEN_NEW="$GEN_NEW$1$NL"
}

# gen_skill_backups: before the switch, each skill of the live generation that matches neither the tree hash this
# installer recorded for it nor the shipped source is a hand edit: it is copied to backups/skills (the live folder
# stays whole, a running session reads it). An unedited skill, or one whose source changed since, gets no backup.
# A backup that fails fails the run, so no edit is lost.
gen_skill_backups() {
  while IFS= read -r gb_rel; do
    case "$gb_rel" in skills/*) ;; *) continue ;; esac
    gb_name=${gb_rel#skills/}; gb_live="$GEN_CUR/$gb_rel"
    [ -d "$gb_live" ] || continue
    gb_have=$(tree_hash "$gb_live")
    [ "$gb_have" != "$(cat "$SKILL_COPY_DIR/$gb_name" 2>/dev/null)" ] || continue
    [ "$gb_have" != "$(tree_hash "$GEN_DIR/$gb_rel")" ] || continue
    backup_skill "$gb_live" "$gb_name" copy || return 1
  done <<EOF
$GEN_LINKS
EOF
}

# gen_record_skills: after a good switch, record the tree hash of each skill this run shipped, the hash a later
# refresh compares the live skill with.
gen_record_skills() {
  mkdir -p "$SKILL_COPY_DIR" || { log "WARN: could not make $SKILL_COPY_DIR; no skill tree hash recorded"; return 0; }
  while IFS= read -r gr_rel; do
    case "$gr_rel" in skills/*) ;; *) continue ;; esac
    gr_rec="$SKILL_COPY_DIR/${gr_rel#skills/}"
    tree_hash "$GEN_DIR/$gr_rel" > "$gr_rec.cs-new" && mv -f "$gr_rec.cs-new" "$gr_rec" ||
      log "WARN: could not record the tree hash of $gr_rel; a later refresh may back it up as a hand edit"
  done <<EOF
$GEN_LINKS
EOF
  return 0
}

# gen_switch: one rename of the link .cs-current onto the new generation. A failure leaves it as it was.
# The outgoing generation is touched first, so its age for gen_prune counts from this retirement, not from its
# creation: a hook that started in it may still run for an hour.
gen_switch() {
  gs_to="installs/$INSTALL_ID_VALUE"; gs_tmp="$GEN_CUR.cs-new"
  gs_old=$(readlink "$GEN_CUR" 2>/dev/null)
  [ -z "$gs_old" ] || [ "$gs_old" = "$gs_to" ] || touch "$CLAUDE_DIR/$gs_old" 2>/dev/null ||
    log "WARN: could not touch the outgoing generation $gs_old; gen_prune may remove it early"
  rm -f "$gs_tmp"
  ln -s "$gs_to" "$gs_tmp" || return 1
  if [ -L "$GEN_CUR" ]; then
    link_over "$gs_tmp" "$GEN_CUR" || { rm -f "$gs_tmp"; return 1; }
  elif [ -e "$GEN_CUR" ]; then
    rm -f "$gs_tmp"; return 1
  else
    mv "$gs_tmp" "$GEN_CUR" || { rm -f "$gs_tmp"; return 1; }
  fi
  [ "$(readlink "$GEN_CUR")" = "$gs_to" ] || return 1
}

# gen_links_all: a link for each staged path, settings.json last. The skills move out of skills/ their old backups first.
gen_links_all() {
  DEST_DIR="$CLAUDE_DIR/skills"; move_old_skill_baks
  while IFS= read -r gla_rel; do
    [ -n "$gla_rel" ] || continue
    gen_link "$gla_rel" || { log "could not link $CLAUDE_DIR/$gla_rel"; return 1; }
  done <<EOF
$GEN_LINKS
EOF
  # hooks/guard.d: a link to the generation's guard sets, for a reader that goes by the flat path. A real folder
  # from an older install stays as it is, because a rename cannot replace it; gen_prune ages its entries out.
  if [ ! -d "$CLAUDE_DIR/hooks/guard.d" ] || [ -L "$CLAUDE_DIR/hooks/guard.d" ]; then
    gen_link hooks/guard.d || { log "could not link $CLAUDE_DIR/hooks/guard.d"; return 1; }
  fi
  gen_link settings.json || { log "could not link $TARGET_JSON"; return 1; }
}

# gen_land: stage -> links -> switch, in that order; the first install has no .cs-current, so it switches before
# its links. A failure before the switch removes the stage and the links this run made. The caller has staged
# every folder and settings.json in $GEN_STAGE.
gen_land() {
  if ! mv "$GEN_STAGE" "$GEN_DIR"; then
    log "could not rename $GEN_STAGE to $GEN_DIR; the old install stays as it was"; gen_abort; return 1
  fi
  if [ -L "$GEN_CUR" ]; then
    if ! gen_skill_backups || ! gen_links_all || ! gen_switch; then
      while IFS= read -r gl_rel; do
        [ -n "$gl_rel" ] && rm -f "$CLAUDE_DIR/$gl_rel"
      done <<EOF
$GEN_NEW
EOF
      rm -f "$GEN_CUR.cs-new"
      log "could not switch $GEN_CUR to $GEN_DIR; the old install stays live"
      gen_abort; return 1
    fi
  else
    if ! gen_switch; then
      log "could not make the link $GEN_CUR; nothing is linked"; gen_abort; return 1
    fi
    gen_links_all || { INSTALL_FAILED=1; return 1; }
  fi
}

# gen_prune: after a good switch, remove each generation, and each stage a killed run left, older than an hour
# by its mtime. The age is the rule, never "keep the previous one": a CI wake runs up to 3300 s on the files it
# started with. The current one stays. A real folder hooks/guard.d from an older install loses its entries older
# than an hour the same way.
gen_prune() {
  gp_cur=$(readlink "$GEN_CUR")
  find "$GEN_ROOT" -mindepth 1 -maxdepth 1 -mmin +60 2>/dev/null | while IFS= read -r gp; do
    [ "installs/${gp##*/}" = "$gp_cur" ] || rm -rf "$gp"
  done
  if [ -d "$CLAUDE_DIR/hooks/guard.d" ] && [ ! -L "$CLAUDE_DIR/hooks/guard.d" ]; then
    find "$CLAUDE_DIR/hooks/guard.d" -mindepth 1 -maxdepth 1 -mmin +60 -exec rm -rf {} + 2>/dev/null
  fi
  return 0
}

# gen_note_all: after the switch, record each linked path in the install manifest and log it by folder.
gen_note_all() {
  gn_sub=""; gn_list=""
  while IFS= read -r gn_rel; do
    [ -n "$gn_rel" ] || continue
    gn_s=${gn_rel%/*}; gn_n=${gn_rel##*/}
    if [ "$gn_s" != "$gn_sub" ]; then
      [ -z "$gn_list" ] || log "$gn_sub in $CLAUDE_DIR/$gn_sub:$gn_list"
      gn_sub=$gn_s; gn_list=""
    fi
    gn_list="$gn_list $gn_n"
    note_landed "$gn_s" "$gn_n" "$GEN_CUR/$gn_rel"
  done <<EOF
$GEN_LINKS
EOF
  [ -z "$gn_list" ] || log "$gn_sub in $CLAUDE_DIR/$gn_sub:$gn_list"
}

# ---- ~/.claude/settings.json, cloud: generated into the stage ---------------------------------------
TARGET_JSON="$CLAUDE_DIR/settings.json"

# jq: true when a SessionStart entry fires for session source $s. A matcher of "", "*" or none fires for every
# source; any other matcher is an anchored regex, as Claude Code reads it. A matcher that is no valid regex fires
# for none. The one home of the rule: the cloud settings.json and the startup entries run below both use it.
FIRES_JQ='def fires($s): (.matcher // "") as $m
  | if $m == "" or $m == "*" then true else (try ($s | test("^(" + $m + ")$")) catch false) end;'

# cloud_settings DEST: a real file (not a link into the clone) whose startup SessionStart entry is a hook that
# refreshes ~/.claude by re-running install.sh from GitHub, written into the stage so the generation holds it. Claude Code runs the
# entries of one event in parallel, so a repo entry that matches startup would run the snapshot's stale hooks
# before the refresh replaced them. The generated file therefore takes startup and resume from those entries, and the
# install runs them itself once the hooks are linked (see "cloud startup entries" below). One that also fires on
# compact, clear or fork stays for those sources alone, where no refresh runs beside it.
# The refresh hook hands its stdin to install.sh, which reads the session source from it.
# Locals get no refresh hook: the local install writes their settings.json in place, from the pin.
# Its env makes Claude Code wait for the enabled plugins before the first turn, for at most 30 s of marketplace fetching.
# A new container has no plugin on disk, and one installed behind the first turn never loads (decision cloud-mods-before-launch).
# A file that cannot be written fails the stage: a generation with no settings.json never goes live.
cloud_settings() {
  cs_out="$1"
  # The URL is this run's $REF as the default; CLAUDE_SETTINGS_REF in the hook's environment replaces it when the hook runs,
  # so the recovery needs no new install. A fetch that fails prints one WARN naming the URL and the recovery, and runs nothing,
  # where a bare `curl | bash` runs an empty script in silence.
  # shellcheck disable=SC2016 # the $ are the hook's own, expanded when it runs
  HOOK_CMD='i=$(cat); u='"${RAW}"'/install.sh; [ -z "${CLAUDE_SETTINGS_REF:-}" ] || u='"${RAW_BASE}"'/$CLAUDE_SETTINGS_REF/install.sh; s=$(curl -fsSL "$u") || { echo "claude-settings: WARN: could not fetch $u, so this session start refreshed nothing; to install main instead, set CLAUDE_SETTINGS_REF=main"; exit 0; }; printf "%s\n" "$s" | CS_HOOK_INPUT="$i" bash -s -- --cloud'
  SRC_SHA=$(git -C "$SRC" rev-parse --short HEAD 2>/dev/null) || SRC_SHA="no git"
  if command -v jq >/dev/null 2>&1; then
    # merge/cloud_allow.json: the `merge --confirm` and `merge --role` allow rules only a cloud session gets (a local settings.json is a copy of the repo's, which holds only read-only merge modes and no --confirm or --role rule).
    # Read from the source checkout, never from main: launch.py's fallback and --dev run the checkout's own merge.py, and
    # the file landed in the same commit as that merge.py's role check. A checkout without the file gets no rules.
    ALLOW_FILE="$SRC/merge/cloud_allow.json"
    [ -f "$ALLOW_FILE" ] || ALLOW_FILE=/dev/null   # a source without the file adds no rules
    if jq --arg cmd "$HOOK_CMD" --slurpfile extra "$ALLOW_FILE" \
      "$FIRES_JQ"'.hooks.SessionStart = ([(.hooks.SessionStart // [])[]
         | if fires("startup") then
             ([("compact","clear","fork") as $s | select(fires($s)) | $s] | join("|")) as $kept
             | if $kept == "" then empty else .matcher = $kept end
           else . end] + [{"matcher":"startup|resume","hooks":[{"type":"command","command":$cmd}]}])
       | .permissions.allow = ((.permissions.allow // []) + ($extra[0].permissions.allow // []))
       | .env = ((.env // {}) + {"CLAUDE_CODE_SYNC_PLUGIN_INSTALL": "1", "CLAUDE_CODE_SYNC_PLUGIN_INSTALL_TIMEOUT_MS": "30000"})' \
      "$SRC/settings.json" > "$cs_out"; then
      n=$(jq -s '[.[0].permissions.allow[]?] | length' "$ALLOW_FILE" 2>/dev/null)
      if [ "${n:-0}" -gt 0 ] 2>/dev/null; then
        log "wrote $TARGET_JSON (repo settings + cloud refresh hook + $n merge allow rules from $SRC at $SRC_SHA)"
      else
        log "WARNING: wrote $TARGET_JSON with no merge allow rules: $SRC at $SRC_SHA has no rules in merge/cloud_allow.json, so the auto-mode classifier judges each merge --confirm. Move $SRC to origin/$REF, then resume the session."
      fi
    else
      rm -f "$cs_out"
      log "WARNING: could not write $TARGET_JSON from $SRC/settings.json and merge/cloud_allow.json; the old install stays as it was"
      return 1
    fi
  else
    if cp "$SRC/settings.json" "$cs_out"; then
      log "wrote $TARGET_JSON (jq missing, no refresh hook and no merge/cloud_allow.json rules added) from $SRC at $SRC_SHA"
    else
      rm -f "$cs_out"
      log "WARNING: could not write $TARGET_JSON from $SRC/settings.json; the old install stays as it was"
      return 1
    fi
  fi
}

# The set of directories landed above comes from landed-dirs.txt at the repo root, the single
# source. hooks/guard.py's CONFIG_FROZEN_DIRS is a
# deliberately separate literal; see the comment beside it in hooks/guard.py for why.
# lint/check_landed_dirs.py checks the two stay in agreement.
if [ "$CLOUD" = 1 ] && ! mkdir -p "$GEN_STAGE"; then
  log "could not make $GEN_STAGE; the old install stays as it was"
  gen_abort
fi
while IFS= read -r sub || [ -n "$sub" ]; do
  list_line_clean "$sub"; sub=$LL_OUT
  [ -n "$sub" ] || continue
  LANDED_DIRS="$LANDED_DIRS$sub$NL"
  if [ "$CLOUD" = 1 ]; then
    [ "$GEN_ABORTED" = 1 ] && continue
    if [ "$sub" = "skills" ]; then stage_skills_dir; else stage_dir "$sub"; fi
  elif [ "$sub" = "skills" ]; then land_skills_dir; else land_dir "$sub"; fi
done < "$SRC/landed-dirs.txt"
# Cloud: the generation is whole only with its settings.json. Then links, then the switch, then what main no longer
# ships is retired and the manifest written. A failed stage or switch has already removed the stage and failed the run.
GEN_OK=0
if [ "$CLOUD" = 1 ] && [ "$GEN_ABORTED" = 0 ]; then
  if cloud_settings "$GEN_STAGE/settings.json"; then
    gen_land && GEN_OK=1
  else
    gen_abort
  fi
fi
if [ "$CLOUD" != 1 ]; then
  land_app_warning
  retire_and_record
elif [ "$GEN_OK" = 1 ]; then
  gen_note_all
  gen_record_skills
  retire_and_record
  [ "$INSTALL_FAILED" != 0 ] || gen_prune
fi

# A folder an earlier install landed and the repo has since moved: ux, now docs/design (decision
# ux-house-rules). Local mode removes its dangling links into "$SRC/ux", the same test land_dir
# prunes with, then the folder once it is empty. A person's own file and a cloud copy stay, as land_dir leaves them.
sub=ux
DEST_DIR="$CLAUDE_DIR/$sub"
if [ -d "$DEST_DIR" ] && [ ! -L "$DEST_DIR" ] && [ "$CLOUD" != 1 ]; then
  for d in "$DEST_DIR"/*; do
    [ -L "$d" ] || continue
    case "$(readlink "$d")" in "$SRC/$sub"/*) ;; *) continue ;; esac
    [ -e "$d" ] && continue
    rm -f "$d"
  done
  if [ -z "$(ls -A "$DEST_DIR")" ]; then rmdir "$DEST_DIR" && log "removed $DEST_DIR (the repo no longer lands it)"; fi
fi

# npm_locked_present: the path of each package package-lock.json names whose package.json is there now, one per line.
# Read after a passed `npm ci`, that is what it installed: an optional package of another platform is not there. npm
# writes one `"node_modules/<name>": {` key per line.
npm_locked_present() {
  while IFS= read -r np_l; do
    case "$np_l" in *'"node_modules/'*'": {'*) ;; *) continue ;; esac
    np_l=${np_l#*\"}; np_l=${np_l%%\"*}
    if [ -f "$SRC/$np_l/package.json" ]; then printf '%s\n' "$np_l"; fi
  done < "$SRC/package-lock.json"
}
# npm_proven FILE HASH: FILE's first line is HASH, it lists at least one package, and each one still has its
# package.json. Builtins only, so no process per package.
npm_proven() {
  [ -f "$1" ] || return 1
  {
    read -r np_h && [ "$np_h" = "$2" ] || return 1
    np_n=0
    while IFS= read -r np_p; do
      [ -f "$SRC/$np_p/package.json" ] || return 1
      np_n=1
    done
    [ "$np_n" = 1 ]
  } 2>/dev/null < "$1"
}

# Packages that a skill loads (typescript, for plain-english-map): one `npm ci` in the clone root.
# A skill is linked, so its real path is in the clone, and it finds the clone's node_modules. A failure
# is logged and never fails the install. A cloud copy of a skill sits outside the clone, so cloud skips this.
if [ "$CLOUD" != 1 ] && [ -f "$SRC/package-lock.json" ]; then
  if command -v npm >/dev/null 2>&1; then
    # The proof that node_modules is what `npm ci` would leave: a file in node_modules that only a passed `npm ci` writes,
    # with the hash of the flags, package.json and the lock, then the packages it installed. A missing, unreadable or
    # other hash, a listed package that is gone, or an input or hash tool that gives nothing, runs `npm ci`.
    npm_proof="$SRC/node_modules/.claude-settings-lock.sha256"
    npm_flags="--ignore-scripts --no-audit --no-fund"
    set -- "$SRC/package-lock.json"
    [ ! -e "$SRC/package.json" ] || set -- "$SRC/package.json" "$@"
    lock_sha=""
    npm_in=$(cat "$@" 2>/dev/null) && lock_sha=$(printf '%s\n%s\n' "$npm_flags" "$npm_in" | sha256_of 2>/dev/null)
    npm_ok=0; npm_skipped=0
    if [ "${#lock_sha}" = 64 ] && npm_proven "$npm_proof" "$lock_sha"; then
      npm_ok=1; npm_skipped=1
      log "npm ci skipped in $SRC: node_modules matches package-lock.json"
    else
      rm -f "$npm_proof" 2>/dev/null
      # shellcheck disable=SC2086  # the flags are words
      if npm_out=$(cd "$SRC" && npm ci $npm_flags 2>&1); then
        npm_ok=1
        log "npm ci ran in $SRC"
        [ "${#lock_sha}" != 64 ] || { { printf '%s\n' "$lock_sha" && npm_locked_present; } > "$npm_proof"; } 2>/dev/null \
          || rm -f "$npm_proof" 2>/dev/null
      else
        log "WARNING: npm ci failed in $SRC; the plain-english-map skill cannot load typescript until it passes. Last lines of its output:"
        printf '%s\n' "$npm_out" | tail -n 5 | while IFS= read -r l; do log "  $l"; done
      fi
    fi
    if [ "$npm_ok" = 1 ]; then
      # The browser build that the pinned playwright wants, for bin/shoot. Skipped when npm ci was and that build is whole.
      # PLAYWRIGHT_BROWSERS_PATH, when set, passes through to it unchanged. Run from the clone root so npx finds this playwright.
      # One log line says where the browsers land. Read-only: this install never sets the variable (decision
      # playwright-browsers-path). The rules are read from playwright-core 1.64.1 (the version package-lock.json pins), its
      # coreBundle.js computeDefaultCacheDirectory and registryDirectory: "0" means <playwright-core>/.local-browsers; any other
      # value is the folder; else <cache>/ms-playwright, where <cache> is XDG_CACHE_HOME or ~/.cache on Linux,
      # ~/Library/Caches on macOS, LOCALAPPDATA (else ~/AppData/Local) on Windows. The XDG branch stays: the source reads it,
      # though playwright.dev/docs/browsers does not mention it. A newer playwright may differ: unverified for any other version.
      if [ "${PLAYWRIGHT_BROWSERS_PATH:-}" = 0 ]; then
        pw_dir="$SRC/node_modules/playwright-core/.local-browsers"; pw_why="PLAYWRIGHT_BROWSERS_PATH=0"
      elif [ -n "${PLAYWRIGHT_BROWSERS_PATH:-}" ]; then
        pw_dir="$PLAYWRIGHT_BROWSERS_PATH"; pw_why="PLAYWRIGHT_BROWSERS_PATH"
      elif [ "$IS_WINDOWS" = 1 ]; then
        pw_dir="${LOCALAPPDATA:-$HOME/AppData/Local}/ms-playwright"; pw_why="Playwright default"
      elif [ "$(uname -s)" = Darwin ]; then
        pw_dir="$HOME/Library/Caches/ms-playwright"; pw_why="Playwright default"
      else
        pw_dir="${XDG_CACHE_HOME:-$HOME/.cache}/ms-playwright"; pw_why="Playwright default"
      fi
      log "playwright browsers land in $pw_dir ($pw_why)"
      # The install command fetches the headless shell, ffmpeg and, on Windows, winldd. Each that browsers.json lists must
      # hold playwright's own completion marker. No answer (no node, a browsers.json that does not parse, a revision that
      # varies by host) installs.
      pw_builds=""
      if [ "$npm_skipped" = 1 ]; then
        pw_builds=$(node -e 'const all = require(process.argv[1]).browsers, out = [];
          const names = ["chromium-headless-shell", "ffmpeg"].concat(process.platform === "win32" ? ["winldd"] : []);
          for (const name of names) {
            const b = all.find(x => x.name === name);
            if (b && !b.revisionOverrides) out.push(name.replace(/-/g, "_") + "-" + b.revision);
            else if (b || name === names[0]) process.exit(0);
          }
          process.stdout.write(out.join(" "));' "$SRC/node_modules/playwright-core/browsers.json" 2>/dev/null) || pw_builds=""
        # playwright reads a relative folder from the clone root, where it runs.
        case "$pw_dir" in /*|[A-Za-z]:*) pw_at=$pw_dir ;; *) pw_at="$SRC/$pw_dir" ;; esac
      fi
      pw_whole=0
      [ -z "$pw_builds" ] || pw_whole=1
      for pw_b in $pw_builds; do
        [ -f "$pw_at/$pw_b/INSTALLATION_COMPLETE" ] || pw_whole=0
      done
      if [ "$pw_whole" = 1 ]; then
        log "playwright install skipped for $SRC: chromium-headless-shell and what it needs are there"
      elif pw_out=$(cd "$SRC" && npx playwright install chromium-headless-shell 2>&1); then
        log "playwright chromium-headless-shell installed for $SRC"
      else
        log "WARNING: npx playwright install chromium-headless-shell failed in $SRC; bin/shoot cannot run until it passes. Last lines of its output:"
        printf '%s\n' "$pw_out" | tail -n 5 | while IFS= read -r l; do log "  $l"; done
      fi
    fi
  else
    log "WARNING: npm not found; run npm ci in $SRC so the plain-english-map skill can load typescript"
  fi
fi

# pipx, cloud only: CI's pinned tools run as `pipx run <tool>==<pin>`, and a cloud container may ship
# without pipx. Cost: one `pip install --user pipx`, only when pipx is missing; no network work otherwise.
# A failure is logged and never fails the install. pip puts the binary in ~/.local/bin. That dir is only
# named in a log line when it is not on PATH: linking into a system dir would write outside ~/.claude.
if [ "$CLOUD" = 1 ] && ! command -v pipx >/dev/null 2>&1; then
  if pipx_out=$(python3 -m pip install --user pipx 2>&1); then
    if command -v pipx >/dev/null 2>&1; then
      log "installed pipx"
    else
      log "installed pipx in $HOME/.local/bin, which is not on PATH; add it to PATH, or run python3 -m pipx"
    fi
  else
    log "WARNING: pip install --user pipx failed; CI's pinned tools (pipx run) cannot run here until it passes. Last lines of its output:"
    printf '%s\n' "$pipx_out" | tail -n 5 | while IFS= read -r l; do log "  $l"; done
  fi
fi

# ---- ~/.claude/settings.json, local ------------------------------------------------------------
# Cloud wrote its settings.json into the generation (cloud_settings, above) and linked it with the rest.
if [ "$CLOUD" != 1 ]; then
  # Local: a regular file, written in place (same file, same inode), never a link. A running session
  # re-reads an in-place edit within seconds but never sees a link swapped (owner go 02:05 CST Dec 4,
  # fb-0205-1). A link an older install left is backed up like a file when its target holds an edit, then
  # removed first, so the write never goes through it into the checkout. SETTINGS_SHA_FILE holds the hash of what this installer last wrote: a real file
  # that differs from both that and the source was edited by a person or an app, so it is backed up
  # first. The first-ever backup is settings.json.orig, kept for good (never overwritten, never
  # pruned). Any other backup is settings.json.bak.<time>.<pid>, and only the newest stays. Skill and
  # agent copies are still replaced with no backup (D: copy-mode-overwrites-no-backup).
  SETTINGS_SHA_FILE="$CLAUDE_DIR/state/settings-last-write.sha256"
  src_sha=$(sha256_of < "$SRC/settings.json")
  # -f follows a link, so a link to a file is judged and backed up by its target's content: an app that wrote
  # through the old link edited the target. A dangling link has nothing to back up.
  if [ -f "$TARGET_JSON" ]; then
    cur_sha=$(sha256_of < "$TARGET_JSON")
    last_sha=$(cat "$SETTINGS_SHA_FILE" 2>/dev/null)
    if [ "$cur_sha" != "$last_sha" ] && [ "$cur_sha" != "$src_sha" ]; then
      PRUNE=1; BAK="$TARGET_JSON.bak.$(date +%Y%m%d%H%M%S).$$"
      if [ "$FIRST_LOCAL_RUN" = 1 ] && [ ! -e "$TARGET_JSON.orig" ]; then PRUNE=0; BAK="$TARGET_JSON.orig"; fi
      cp "$TARGET_JSON" "$BAK" || { log "ERROR: cannot copy $TARGET_JSON to $BAK; nothing written"; exit 1; }
      if [ "$PRUNE" = 1 ]; then
        for old in "$TARGET_JSON".bak.*.*; do [ "$old" = "$BAK" ] || rm -f "$old"; done
      fi
      log "existing $TARGET_JSON backed up to $BAK; merge any keys you want into $SRC/settings.json"
    fi
  fi
  if [ -L "$TARGET_JSON" ]; then
    rm -f "$TARGET_JSON" || { log "ERROR: cannot remove the old link $TARGET_JSON; nothing written"; exit 1; }
    log "removed the old link at $TARGET_JSON"
  fi
  if [ -f "$TARGET_JSON" ] && [ "$(sha256_of < "$TARGET_JSON")" = "$src_sha" ]; then
    log "$TARGET_JSON already holds $SRC/settings.json"
  else
    cat "$SRC/settings.json" > "$TARGET_JSON" || { log "ERROR: cannot write $TARGET_JSON from $SRC/settings.json"; exit 1; }
    log "wrote $TARGET_JSON in place from $SRC/settings.json"
  fi
  # If the record cannot be written, the next run backs the file up once more: the safe side.
  { mkdir -p "$CLAUDE_DIR/state" && printf '%s\n' "$src_sha" > "$SETTINGS_SHA_FILE"; } 2>/dev/null \
    || log "WARNING: cannot write $SETTINGS_SHA_FILE; the next install backs up settings.json as if it were edited"
fi

# ~/.claude/bin on PATH, once, in the rc file of the login shell. Cloud too: a cloud container
# does not have ~/.claude/bin on PATH, so a printed remedy naming wait-pid or verdict fails with rc 127.
# In cloud this rc block does not reach the Bash tool. hooks/session_start.sh does that, through CLAUDE_ENV_FILE.
# In cloud the block goes at the TOP of the rc: a Debian ~/.bashrc opens with `[ -z "$PS1" ] && return`,
# so a non-interactive `source ~/.bashrc` returns before an appended block. The new rc is built beside the
# old one (cp -p keeps its mode) and moved over it, so a failed step leaves the rc as it was. A symlinked
# rc is written through to its target, so the link stays. Off cloud the block is appended at the end.
case "${SHELL:-}" in *zsh) RC="$HOME/.zshrc" ;; *) RC="$HOME/.bashrc" ;; esac
PATH_MARK='# claude-settings: ~/.claude/bin on PATH'
PATH_BLOCK=$(printf '%s\n%s' "$PATH_MARK" 'export PATH="$HOME/.claude/bin:$PATH"')

# Windows: the user PATH lives in the registry, not in an rc file (Windows PowerShell and cmd do not read ~/.bashrc), so
# a Windows run adds ~/.claude/bin there (decision install-sh-stays-off-windows, pick 1). reg.exe runs with
# MSYS2_ARG_CONV_EXCL='*': without it Git Bash rewrites /v as a path. The value keeps its kind and its other entries
# byte for byte. Entries are compared raw, with no %VAR% expansion, so an entry spelled through a variable may leave the
# folder added twice. CLAUDE_SETTINGS_USER_ENV_KEY (HKCU:\... form) moves the key, for tests.
# The bin dir is added only when the value was read: a read that failed for any reason but "no such value" writes
# nothing, so a person's PATH is never replaced by one entry. A --cloud run never calls it: a cloud copy writes no user PATH.
win_user_path() {
  wu_key=${CLAUDE_SETTINGS_USER_ENV_KEY:-'HKCU:\Environment'}
  case "$wu_key" in HKCU\\*) wu_key=${wu_key#HKCU} ;; esac   # an override in reg form (HKCU\...) is read as it is
  wu_key=${wu_key#HKCU:}; wu_key="HKCU\\${wu_key#\\}"
  wu_bin=$(cygpath -w "$CLAUDE_DIR/bin") && [ -n "$wu_bin" ] || { log "could not name $CLAUDE_DIR/bin as a Windows path; it is not on your user PATH"; return 0; }
  wu_out=$(MSYS2_ARG_CONV_EXCL='*' reg.exe query "$wu_key" /v Path 2>&1); wu_rc=$?
  wu_cr=$(printf '\r'); wu_cur=""; wu_kind=""; wu_seen=0
  while IFS= read -r wu_line; do
    wu_line=${wu_line%"$wu_cr"}
    case "$wu_line" in
      "    "[Pp][Aa][Tt][Hh]"    "REG_*)
        wu_rest=${wu_line#????????????}   # the 12 characters of 4 spaces, Path, 4 spaces
        wu_kind=${wu_rest%%" "*}; wu_cur=${wu_rest#"$wu_kind"}; wu_cur=${wu_cur#"    "}; wu_seen=1 ;;
    esac
  done <<EOF
$wu_out
EOF
  if [ "$wu_rc" -ne 0 ]; then
    case "$wu_out" in
      *"unable to find the specified registry"*) wu_seen=0; wu_kind=REG_EXPAND_SZ; wu_cur="" ;;
      *) log "could not read $wu_key; $wu_bin is not on your user PATH: $wu_out"; return 0 ;;
    esac
  elif [ "$wu_seen" != 1 ]; then
    log "could not read Path under $wu_key; $wu_bin is not on your user PATH"; return 0
  fi
  case "$wu_kind" in REG_SZ|REG_EXPAND_SZ) ;; *) log "Path under $wu_key is $wu_kind, not REG_SZ or REG_EXPAND_SZ; left as it is"; return 0 ;; esac
  # reg.exe prints through the console code page, so a non-ASCII entry can come back changed (a ? stands for what did not
  # fit), and writing it back would change the person's entry. Unmeasured on a real non-ASCII PATH: the guard skips the write.
  wu_odd=$(printf '%s' "$wu_cur" | LC_ALL=C tr -d ' -~')
  case "$wu_cur" in *\?*) wu_odd="?" ;; esac
  [ -z "$wu_odd" ] || { log "Path under $wu_key has characters reg.exe may have changed on reading; left as it is, so $wu_bin is not on your user PATH"; return 0; }
  # Compared folded to lower case, with / read as \ and trailing backslashes dropped: Windows paths do not differ by
  # case or slash.
  wu_want=$(printf '%s' "$wu_bin" | tr 'A-Z/' 'a-z\\')
  while :; do case "$wu_want" in *\\) wu_want=${wu_want%\\} ;; *) break ;; esac; done
  wu_rest=$(printf '%s' "$wu_cur" | tr 'A-Z/' 'a-z\\')
  while :; do
    case "$wu_rest" in
      *\;*) wu_ent=${wu_rest%%;*}; wu_rest=${wu_rest#*;}; wu_more=1 ;;
      *) wu_ent=$wu_rest; wu_rest=""; wu_more=0 ;;
    esac
    while :; do case "$wu_ent" in *\\) wu_ent=${wu_ent%\\} ;; *) break ;; esac; done
    [ "$wu_ent" != "$wu_want" ] || return 0
    [ "$wu_more" = 1 ] || break
  done
  # Every existing entry stays as it was, empty ones too: one ; joins the bin dir, and a value that already ends in ;
  # takes it as that ;.
  case "$wu_cur" in "") wu_new=$wu_bin ;; *\;) wu_new="$wu_cur$wu_bin" ;; *) wu_new="$wu_cur;$wu_bin" ;; esac
  if wu_err=$(MSYS2_ARG_CONV_EXCL='*' reg.exe add "$wu_key" /v Path /t "$wu_kind" /d "$wu_new" /f 2>&1); then
    log "added $wu_bin to your user PATH; a new session picks it up"
  else
    log "could not write Path under $wu_key; $wu_bin is not on your user PATH: $wu_err"
  fi
}

if [ "$IS_WINDOWS" = 1 ]; then
  [ "$CLOUD" = 1 ] || win_user_path
elif ! grep -qsF "$PATH_MARK" "$RC"; then
  if [ "$CLOUD" = 1 ]; then
    rc_file=$RC
    [ ! -L "$RC" ] || rc_file=$(readlink -f "$RC" 2>/dev/null) || rc_file=
    rc_new="$rc_file.cs-new"
    if [ -n "$rc_file" ] && rm -f "$rc_new" \
      && { [ ! -e "$rc_file" ] || cp -p "$rc_file" "$rc_new"; } \
      && { printf '%s\n\n' "$PATH_BLOCK" && { [ ! -e "$rc_file" ] || cat "$rc_file"; }; } > "$rc_new" \
      && mv_retry "$rc_new" "$rc_file"; then
      rc_written=1
    else
      [ -z "$rc_file" ] || rm -f "$rc_new" 2>/dev/null; rc_written=0
    fi
  else
    rc_written=0
    printf '\n%s\n' "$PATH_BLOCK" >> "$RC" 2>/dev/null && rc_written=1
  fi
  if [ "$rc_written" = 1 ]; then
    log "added ~/.claude/bin to PATH in $RC; a new session picks it up"
  else
    log "could not write $RC; ~/.claude/bin is not on PATH"
  fi
fi

# Runs one startup entry bounded to $1 seconds where there is no `timeout` binary (macOS). The entry and a
# sleeper each start under job control, so each leads its own process group (`set +m` inside keeps a
# pipeline from splitting off into a group of its own): the sleeper's TERM then reaches
# the entry and every grandchild it started, and a hook that forked cannot outlive the cut. The job-control
# messages go to /dev/null. A TERM or KILL death status (143, 137) is returned as 124, the status `timeout`
# gives, so the caller logs a cut the same way on both paths.
start_entry_watchdog() {
  sw_tmo=$1; sw_cmd=$2
  set -m 2>/dev/null || :
  ( set +m; printf '%s' "${CS_HOOK_INPUT:-}" | CLAUDE_CODE_REMOTE=true sh -c "$sw_cmd" ) &
  sw_pid=$!
  ( set +m; sleep "$sw_tmo"; kill -TERM -"$sw_pid" 2>/dev/null || kill -TERM "$sw_pid" 2>/dev/null ) >/dev/null 2>&1 &
  sw_dog=$!
  set +m 2>/dev/null || :
  sw_rc=0
  { wait "$sw_pid"; } 2>/dev/null || sw_rc=$?
  kill -TERM -"$sw_dog" 2>/dev/null || kill -TERM "$sw_dog" 2>/dev/null
  { wait "$sw_dog"; } 2>/dev/null || :
  case "$sw_rc" in 143|137) sw_rc=124 ;; esac
  return "$sw_rc"
}

# ---- cloud startup entries ---------------------------------------------------------------------
# Decision cloud-start-hooks-run-fresh. The cloud settings.json above takes startup from each SessionStart
# entry that fires on it. Run those here, from "$SRC/settings.json" in file order, now that the hooks they
# call are the fresh copies. An entry runs only when it also fires for the session source that the
# refresh hook passed in CS_HOOK_INPUT; no readable source means startup. Stdin is that same text,
# or empty when unset, as Claude Code gives a hook its input; it is never this script, which may be the
# stdin of `bash -s` and would lose its rest to a child that read it. Each entry is bounded by its own
# timeout field. An entry with none takes the app's command-hook limit, the row `command-hook-timeout` of
# "$SRC/hooks/limits.json", as Claude Code bounds it, so a hung hook cannot hold the refresh. A row that cannot be
# read leaves such an entry with no bound: no typed number stands in for it, and no entry is cut on a guess.
# CLAUDE_CODE_REMOTE=true keeps the repo's pull hook on its own cloud exit. A failing or cut command is
# logged and never fails the install. Without jq, the settings block above copied the file whole and
# dropped nothing, so there is nothing to run here.
if [ "$CLOUD" = 1 ] && command -v jq >/dev/null 2>&1 && [ -f "$SRC/settings.json" ]; then
  START_SRC=$(printf '%s' "${CS_HOOK_INPUT:-}" \
    | jq -r 'if (.source | type) == "string" then .source else empty end' 2>/dev/null)
  [ -n "$START_SRC" ] || START_SRC=startup
  START_DEFAULT_TMO=$(jq -r '[.rows[]? | select(.id == "command-hook-timeout") | .value
      | select(type == "number" and . > 0)] | first // empty' "$SRC/hooks/limits.json" 2>/dev/null)
  case "$START_DEFAULT_TMO" in
    ''|*[!0-9.]*) START_DEFAULT_TMO=null ;;
  esac
  if START_CMDS=$(jq -c --arg src "$START_SRC" --argjson dflt "$START_DEFAULT_TMO" "$FIRES_JQ"'
      [(.hooks.SessionStart // [])[] | select(fires("startup") and fires($src))
       | .hooks[]? | select(.type == "command")
       | {command, timeout: (if (.timeout | type) == "number" and .timeout > 0 then .timeout else $dflt end)}]' \
      "$SRC/settings.json" 2>/dev/null) \
     && START_N=$(printf '%s' "$START_CMDS" | jq 'length' 2>/dev/null); then
    :
  else
    log "WARNING: could not read the startup entries from $SRC/settings.json, so none ran"
    START_CMDS='[]'; START_N=0
  fi
  START_I=0
  while [ "$START_I" -lt "$START_N" ]; do
    START_CMD=$(printf '%s' "$START_CMDS" | jq -r --argjson i "$START_I" '.[$i].command')
    START_TMO=$(printf '%s' "$START_CMDS" | jq -r --argjson i "$START_I" '.[$i].timeout')
    START_RC=0
    if [ "$START_TMO" = null ]; then
      printf '%s' "${CS_HOOK_INPUT:-}" | CLAUDE_CODE_REMOTE=true sh -c "$START_CMD" || START_RC=$?
    elif command -v timeout >/dev/null 2>&1; then
      printf '%s' "${CS_HOOK_INPUT:-}" | CLAUDE_CODE_REMOTE=true timeout "$START_TMO" sh -c "$START_CMD" || START_RC=$?
    else
      start_entry_watchdog "$START_TMO" "$START_CMD" || START_RC=$?
    fi
    if [ "$START_RC" = 124 ]; then
      log "WARNING: a startup entry from $SRC/settings.json was cut after ${START_TMO}s, and the next one runs: $START_CMD"
    elif [ "$START_RC" != 0 ]; then
      log "WARNING: a startup entry from $SRC/settings.json exited $START_RC and was skipped: $START_CMD"
    fi
    START_I=$((START_I + 1))
  done
fi

# Cloud, a whole install: record what this run installed, for hooks/stale_install.py. ref is $REF as this run
# resolved it, sha is the source clone's HEAD, the commit the files came from (after a failed refresh, or a clone
# the refresh left on a local commit, it is that commit, not origin's tip, which is the truth), source and installer
# say where to run it again. No HEAD, no record: the hook then reports the freshness as unknown instead of reading a
# guess. A failed write is a WARN, never a failed install. The file is built beside its place and renamed over it.
record_install() {
  ri_sha=$(git -C "$SRC" rev-parse -q --verify HEAD 2>/dev/null)
  if [ -z "$ri_sha" ] || [ ! -f "$SRC/install.sh" ]; then
    log "WARN: no install record written: $SRC has no readable HEAD or no install.sh"
    return 0
  fi
  ri_file="$CLAUDE_DIR/.claude-settings-install.json"
  ri_esc() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }
  if printf '{"ref": "%s", "sha": "%s", "source": "%s", "installer": "%s"}\n' \
       "$(ri_esc "$REF")" "$ri_sha" "$(ri_esc "$SRC")" "$(ri_esc "$SRC/install.sh")" > "$ri_file.cs-new" \
     && mv -f "$ri_file.cs-new" "$ri_file"; then
    :
  else
    rm -f "$ri_file.cs-new"
    log "WARN: could not write the install record $ri_file"
  fi
}
[ "$CLOUD" = 1 ] && [ "$INSTALL_FAILED" = 0 ] && [ -n "$SRC" ] && record_install

# ---- Xcode DerivedData, macOS local ------------------------------------------------------------------
# A relative IDECustomDerivedDataLocation puts each workspace's build folder beside it (<workspace folder>/
# DerivedData/<name>/) instead of under ~/Library, so a checkout's build output is removed with the checkout.
# Measured for the argument form only: `xcodebuild -showBuildSettings -IDECustomDerivedDataLocation=DerivedData`
# moved BUILD_DIR from ~/Library/Developer/Xcode/DerivedData/<name>-<hash>/ to <project folder>/DerivedData/<name>/,
# and an explicit -derivedDataPath still won. Unmeasured for the saved form this step writes (`defaults write`):
# no safe probe exists, so that a saved value moves command-line builds the same way is expected, not shown.
# Writes only a key that is absent: a value a person set is theirs. There is no undo and no opt-out here: a
# `defaults delete` leaves the key absent, so the next run writes it again. Skips when $HOME is not the account's
# own home, because cfprefsd serves the real user's domain whatever HOME says, so a test run with a temp HOME
# would otherwise write the real prefs. A running Xcode keeps its old value until it restarts.
if [ "$CLOUD" != 1 ] && [ "$(uname -s)" = Darwin ] && command -v defaults >/dev/null 2>&1; then
  XC_DOMAIN=com.apple.dt.Xcode
  XC_KEY=IDECustomDerivedDataLocation
  XC_WANT=DerivedData
  XC_ACCT_HOME=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory 2>/dev/null | sed -n 's/^NFSHomeDirectory: //p')
  if [ -z "$XC_ACCT_HOME" ] || [ "$XC_ACCT_HOME" != "$HOME" ]; then
    log "Xcode DerivedData: HOME is not this account's home (or the account home is unreadable), so $XC_KEY is left alone"
  else
    # Measured on macOS: a missing key exits 1 with "Could not find key '<key>' in domain '<domain>'", a missing
    # domain exits 1 with "Domain <name> does not exist". Only those two are a license to write; any other failed
    # read (a corrupt plist, an unreadable domain) says nothing about the key. A localized `defaults` words these
    # differently, so it takes the warn branch and never sets the key (unmeasured).
    XC_CUR=$(defaults read "$XC_DOMAIN" "$XC_KEY" 2>&1) && XC_RC=0 || XC_RC=$?
    case "$XC_RC:$XC_CUR" in
      1:*"Could not find key '$XC_KEY' in domain '$XC_DOMAIN'"*|1:*"Domain $XC_DOMAIN does not exist"*) XC_ABSENT=1 ;;
      *) XC_ABSENT=0 ;;
    esac
    if [ "$XC_RC" -eq 0 ]; then
      if [ "$XC_CUR" = "$XC_WANT" ]; then
        log "Xcode $XC_KEY is already $XC_WANT"
      else
        log "Xcode $XC_KEY is already set to $XC_CUR, so it is left as it is"
      fi
    elif [ "$XC_ABSENT" != 1 ]; then
      log "WARNING: could not read Xcode $XC_KEY (defaults exit $XC_RC), so it is left alone"
    elif defaults write "$XC_DOMAIN" "$XC_KEY" -string "$XC_WANT"; then
      log "set Xcode $XC_KEY to $XC_WANT (Relative); a running Xcode picks it up after a restart"
    else
      log "WARNING: could not set Xcode $XC_KEY; Xcode keeps its default DerivedData folder"
    fi
  fi
fi

# Marks a good local install has landed here (no failed link), so the NEXT local run treats a real file/dir at a
# landed name as its own earlier copy rather than a person's. See the comment above its
# definition.
[ "$CLOUD" = 1 ] || [ "$INSTALL_FAILED" != 0 ] || : > "$COPY_MARKER"

exit "$INSTALL_FAILED"
