#!/usr/bin/env bash
# afterMerge helper (decision merge-reinstalls-from-main): move the pinned checkout <clone>-live,
# a worktree of the clone on a detached HEAD, to origin's stable commit (the branch sessions install from;
# it moves only to a main commit whose run is green), then run the install from it,
# so the ~/.claude links, and the settings.json the install writes there, come from stable and never from the caller's tree. Local main still
# fast-forwards to origin/main. With no origin/stable (missing, pruned or not fetchable), the pin goes to local
# main and the run prints one WARN line naming stable; with CLAUDE_SETTINGS_REF=main (the recovery), to local main with no WARN. Makes the pinned checkout
# when it is missing. install.sh makes it too, because it also runs on its own.
# Every platform runs install.sh, Windows included (decision install-sh-stays-off-windows).
# A step that cannot move or install prints one stderr line naming the fix and exits 1.
#
# The move never exposes a mix (merge-reinstalls-from-main). The new pin commit is checked out
# in a fresh worktree <clone>-live-<commit>, and <clone>-live becomes a link to it by one rename of
# the link. A reader that loads through the ~/.claude links sees the old tree or the new one. A tool
# fixes its folder when it starts and can wait for hours, so an old worktree stays while a process that
# started from it is alive (record_holds, prune_trees). The first move from a plain <clone>-live directory (as
# install.sh makes it) renames that directory to <clone>-live-<its commit> first; between the two
# renames the path is absent for a moment, and a guard load retries through that.
# Without symlink rights the pinned checkout is switched in place (git switch --detach), which
# writes the files one at a time (a live reader can see a mix there).
# A settings.json that only reordered keys is restored from HEAD first and does not count as a change. One the app saved
# with a changed key, as the pin's only tracked change, is saved as a new settings.json.bak copy (never over an earlier
# one; settings.json.bak.2, .3 follow) and restored, and the run names each key (save_app_settings). Every copy moves
# into each new pin tree before the old one is pruned. The app rewrites that linked file, and no session may write in the pin.
# A pin with tracked changes is never moved, switched or removed, nor is an old tree with them: the
# run prints one stderr line naming the pin and exits 1; the SessionStart hook writes that line to
# the install log. A <clone>-live-<commit> tree whose only changes are missing tracked files (a git
# worktree add killed part way) has them restored before it is reused.
# The run tests for link rights before it moves anything, so a host without them never loses the
# pin path.
# The run takes the install lock the installers take (install-hooks-whole): one
# install at a time. It reads main's commit only once it holds the lock, so a run that waited never
# moves the pin back to an older main. It holds the lock through the installer, and hands the
# installer its id as CLAUDE_SETTINGS_LOCK_TOKEN; the lock file holds that id, so the installer
# runs under this lock and does not wait on it. The run logs a start line once it holds the lock
# and an end line with its real exit code when it ends, each with a unique id and its pid, in the
# install log install.sh writes. The installer logs its own pair inside this one.
# ponytail: this lock code copies install.sh's (take_install_lock), because install.sh runs on load and cannot be
# sourced; one shared lock file is the one home. A shared lock script is the upgrade. Each try counts toward the
# wait, a lock older than 10 minutes is broken by a rename (the age check and the rename are not atomic: two waiters that saw the
# same stale lock can both rename, and the second can take the lock the first just made, so two installs may run at
# once; the window is narrow and only after a dead run), and the exit trap removes
# the lock only when it holds this run's id.
# Every pinned worktree is locked, so the janitor sweep never removes it.
# A run from a clone other than the one the live settings.json link names is refused before the lock; a dangling or
# missing link does not refuse.
fail() { [ -z "$saved_keys" ] || report_saved_settings; echo "install not run: $1" >&2; exit 1; }

clone=$(git worktree list --porcelain 2>/dev/null | sed -n '1s/^worktree //p')
[ -n "$clone" ] || fail "no git clone found here; run merge/install_from_main.sh from inside the clone"
pin="$clone-live"
no_main="no branch named main, so $pin cannot move; create it with git branch main origin/main, then run merge/install_from_main.sh"
git rev-parse --verify -q refs/heads/main >/dev/null || fail "$no_main"   # fail fast, before any lock wait
REASON="claude-settings live pin"

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
INSTALL_LOG="$CLAUDE_DIR/claude-settings-install.log"
INSTALL_LOCK="$CLAUDE_DIR/.claude-settings-install.lock"
INSTALL_ID="$(date +%Y%m%d%H%M%S)$$"
# log_stamp: ISO 8601 time with the UTC offset (date +%z gives +HHMM; the colon is added). install.sh has its
# own copy: the two scripts share no sourced file.
log_stamp() { stamp_t=$(date +%Y-%m-%dT%H:%M:%S%z); printf '%s:%s' "${stamp_t%??}" "${stamp_t#"${stamp_t%??}"}"; }
log_line() { printf '%s install_from_main.sh: %s id=%s pid=%s\n' "$(log_stamp)" "$1" "$INSTALL_ID" "$$" >> "$INSTALL_LOG"; }
release_lock() {   # the EXIT trap: the end line with the run's real exit, then the lock if it is still this run's
  rc=$?
  trap - EXIT
  log_line "end exit=$rc"
  [ "$(head -n 1 "$INSTALL_LOCK" 2>/dev/null)" = "$INSTALL_ID" ] && rm -f "$INSTALL_LOCK"
  return "$rc"
}
take_lock() {
  mkdir -p "$CLAUDE_DIR"
  tries=$(( ${CLAUDE_SETTINGS_LOCK_WAIT:-60} * 5 ))
  while ! ( set -C; printf '%s\n' "$INSTALL_ID" > "$INSTALL_LOCK" ) 2>/dev/null; do
    tries=$((tries - 1))
    if [ -n "$(find "$INSTALL_LOCK" -mmin +10 2>/dev/null)" ] && mv "$INSTALL_LOCK" "$INSTALL_LOCK.stale.$$" 2>/dev/null; then
      rm -f "$INSTALL_LOCK.stale.$$"
      continue
    fi
    if [ "$tries" -le 0 ]; then
      fail "another install holds the lock $INSTALL_LOCK; nothing was moved. Run merge/install_from_main.sh again when it ends, or delete that file if no install is running."
    fi
    sleep 0.2
  done
  trap 'release_lock' EXIT
  log_line start
}

# Canonical path, so C:/x and /c/x compare equal. Prints nothing when DIR is empty or missing.
canon() { [ -n "$1" ] && ( cd "$1" 2>/dev/null && pwd -P ); }
common() { git -C "$1" rev-parse --path-format=absolute --git-common-dir 2>/dev/null; }
# True when DIR is detached at the pin commit.
at_commit() { ! git -C "$1" symbolic-ref -q HEAD >/dev/null 2>&1 && [ "$(git -C "$1" rev-parse HEAD 2>/dev/null)" = "$commit" ]; }
# A tracked file missing is the mark of a git worktree add killed part way: the tree lacks files,
# it holds no one's edits. not_deletions prints DIR's other tracked changes.
missing_files() { git -C "$1" status --porcelain --untracked-files=no 2>/dev/null | grep -qE '^(D.|.D)'; }
not_deletions() { git -C "$1" status --porcelain --untracked-files=no 2>/dev/null | grep -vE '^(D.|.D)'; }
# True when DIR is detached at the pin commit with no tracked file missing.
at_main() { at_commit "$1" && ! missing_files "$1"; }

# Frees DIR of a settings.json save that only reordered keys (the app and CLI rewrite the linked file).
# Only when settings.json is DIR's one tracked change and parses to the same JSON as HEAD's: it is then
# restored from HEAD. Any other change, an unparsable file or no python3 leaves DIR as it is (fail safe).
restore_reordered_settings() {
  [ "$(git -C "$1" status --porcelain --untracked-files=no 2>/dev/null)" = " M settings.json" ] || return 0
  command -v python3 >/dev/null 2>&1 || return 0
  git -C "$1" show HEAD:settings.json 2>/dev/null | python3 -c '
import json, sys
sys.exit(0 if json.load(sys.stdin) == json.load(open(sys.argv[1])) else 1)' "$1/settings.json" 2>/dev/null \
    && git -C "$1" checkout -q -- settings.json >/dev/null 2>&1
  return 0
}

# Frees DIR of a settings.json the app saved with a changed top-level key (a first-time prompt, /config). Only when
# settings.json is DIR's one tracked change and parses as a JSON object (and so does the target commit's copy): the file
# is copied to a new settings.json.bak copy beside it (the first free of settings.json.bak, .bak.2, .bak.3; no copy is
# overwritten) and restored from HEAD. The keys that are added, changed or removed against the target commit are kept in
# saved_keys, and report_saved_settings prints one line per key once the move has put the copy in the new pin. Key
# order is ignored. Any other change, bad JSON, a failed copy or no python3 leaves DIR as it is, so the caller refuses.
saved_keys=""; saved_name=""; saved_src=""
save_app_settings() {
  [ "$(git -C "$1" status --porcelain --untracked-files=no 2>/dev/null)" = " M settings.json" ] || return 0
  command -v python3 >/dev/null 2>&1 || return 0
  keys=$(git -C "$1" show "$commit:settings.json" 2>/dev/null | python3 -c '
import json, sys
want, have = json.load(sys.stdin), json.load(open(sys.argv[1]))
if not isinstance(want, dict) or not isinstance(have, dict):
    sys.exit(1)
for k in sorted(set(want) | set(have)):
    if k not in want: print("added\t" + k)
    elif k not in have: print("removed\t" + k)
    elif want[k] != have[k]: print("changed\t" + k)' "$1/settings.json" 2>/dev/null) || return 0
  name=settings.json.bak; n=1
  while [ -e "$1/$name" ]; do n=$((n + 1)); name="settings.json.bak.$n"; done
  cp "$1/settings.json" "$1/$name" 2>/dev/null \
    || { echo "install_from_main.sh: WARN: could not save a copy of the app's settings.json as $1/$name, so the file was left as it is" >&2; return 0; }
  git -C "$1" checkout -q -- settings.json >/dev/null 2>&1 || return 0
  saved_keys="$keys"; saved_name="$name"; saved_src=$(canon "$1")
  return 0
}

# Copies every settings.json.bak* copy from the pin tree $1 into the new tree $2, keeping any copy that is already there.
# It runs before the old tree can be pruned. A copy that cannot be carried stays in $1, and the run says where.
carry_saved_settings() {
  [ -n "$1" ] && [ "$(canon "$1")" != "$(canon "$2")" ] || return 0
  for f in "$1"/settings.json.bak*; do
    [ -f "$f" ] || continue
    [ -e "$2/${f##*/}" ] || cp "$f" "$2/${f##*/}" 2>/dev/null \
      || echo "install_from_main.sh: WARN: could not copy $f into $2; it stays in $1" >&2
  done
}

# Prints one line per key save_app_settings found, once. The line names the copy's path only where the copy exists.
report_saved_settings() {
  [ -n "$saved_keys" ] || return 0
  where="$pin/$saved_name"; [ -f "$where" ] || where="$saved_src/$saved_name"
  short=$(git rev-parse --short "$commit" 2>/dev/null)
  printf '%s\n' "$saved_keys" | while IFS="$(printf '\t')" read -r how key; do
    [ -n "$key" ] || continue
    if [ "$how" = removed ]; then
      echo "install_from_main.sh: WARN: settings.json key \"$key\" is missing from the app's file but is in $short; the file was restored from $short and the app's copy is $where" >&2
    else
      echo "install_from_main.sh: WARN: settings.json key \"$key\" is $how against $short; the file was restored and the app's copy is $where; land the key on main by PR to keep it" >&2
    fi
  done
  saved_keys=""
}

# Makes $pin a link to worktree $1 by one rename of the link. Returns 1 when no real link can be made.
# The temp name is per run, so a run that died never leaves a name another run shares.
point_at() {
  export MSYS=winsymlinks:nativestrict
  tmp="$pin.tmp.$$"
  rm -f "$tmp"
  { ln -s "$1" "$tmp" 2>/dev/null && [ -L "$tmp" ]; } || { rm -f "$tmp"; return 1; }
  if [ -L "$pin" ]; then
    mv -fT "$tmp" "$pin" 2>/dev/null || mv -fh "$tmp" "$pin" || { rm -f "$tmp"; return 1; }
  else
    mv "$tmp" "$pin" || { rm -f "$tmp"; return 1; }
  fi
}

# True when this host can make a real link. Tested before any move, so a refusal moves nothing.
can_link() {
  export MSYS=winsymlinks:nativestrict
  probe="$pin.probe.$$"
  rm -f "$probe"
  ln -s "$clone" "$probe" 2>/dev/null && [ -L "$probe" ]; r=$?
  rm -f "$probe"
  return $r
}

# Switches the pinned checkout $pin to main's commit in place.
switch_in_place() {
  err=$(git -C "$pin" switch -q --detach "$commit" 2>&1) \
    || fail "cannot move the pinned checkout $pin to main: $err; fix that (git -C \"$pin\" status), then run merge/install_from_main.sh"
}

# The running processes, one line each: pid, start time (five words), command. Returns 1 when ps cannot say. The text
# holds other processes' arguments, so it is matched and never printed or stored.
list_processes() {
  case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) echo windows ;;   # Git Bash ps lists no native process and takes no -o: nothing is held there
    *) TZ=UTC0 LC_ALL=C ps -axww -o pid=,lstart=,command= 2>/dev/null ;;
  esac
}

# Reads list_processes lines and prints "pid start" for each tool started through a link: the pin link, or a tool
# folder of the config dir. Such a command does not name the sha folder it runs from.
link_starts() {
  while read -r pid d1 d2 d3 d4 d5 cmd; do
    case "$cmd" in
      *"$pin/"*|*"$CLAUDE_DIR/bin/"*|*"$CLAUDE_DIR/hooks/"*|*"$CLAUDE_DIR/janitor/"*|*"$CLAUDE_DIR/lint/"*|*"$CLAUDE_DIR/skills/"*)
        printf '%s %s %s %s %s %s\n' "$pid" "$d1" "$d2" "$d3" "$d4" "$d5" ;;
    esac
  done
}

# Records in $HOLDS/<12 hex> the processes that can run from the worktree $1, which the link has just left: the tools
# running now ($AFTER), less those that ran before the switch that made $1 live ($HOLDS/before), which started from an
# older tree. $HOLDS/before then takes this switch's list ($BEFORE). Sets TOOLS. Returns 1 when it cannot be written.
HOLDS="$CLAUDE_DIR/state/pin-holds"
record_holds() {
  mkdir -p "$HOLDS" 2>/dev/null || return 1
  TOOLS=$(link_starts <<<"$AFTER")
  new="$TOOLS"
  [ ! -f "$HOLDS/before" ] || new=$(grep -vxF -f "$HOLDS/before" <<<"$TOOLS")
  # Real lines only: an empty line would match an empty $TOOLS in prune_trees and keep the tree for good.
  [ -z "$new" ] || printf '%s\n' "$new" >> "$HOLDS/${1##*-}" || return 1
  [ -z "$BEFORE" ] || link_starts <<<"$BEFORE" > "$HOLDS/before"
}

# Removes the <clone>-live-<12 hex> worktrees except $1 (the new one), $2 (the one before it), one a running command
# names ($AFTER) and one whose recorded process is still running ($HOLDS, $TOOLS).
# One that cannot be removed stays; the next move tries again.
prune_trees() {
  git worktree list --porcelain | sed -n 's/^worktree //p' | while IFS= read -r w; do
    s="${w##*-}"
    case "$w" in "$pin"-*) ;; *) continue ;; esac
    [ "${#s}" = 12 ] && [ -z "${s//[0-9a-f]/}" ] || continue
    [ "$(canon "$w")" = "$(canon "$1")" ] && continue
    [ -n "$2" ] && [ "$(canon "$w")" = "$(canon "$2")" ] && continue
    case "$AFTER" in *"$w/"*) continue ;; esac
    ! grep -qxF -f "$HOLDS/$s" <<<"$TOOLS" 2>/dev/null || continue
    restore_reordered_settings "$w"
    [ -z "$(git -C "$w" status --porcelain --untracked-files=no 2>/dev/null)" ] || continue   # never drop a tree with tracked changes
    git worktree remove -f -f "$w" >/dev/null 2>&1 && rm -f "$HOLDS/$s"
  done
}

# Moves the pinned checkout to main's commit.
move_pin() {
  restore_reordered_settings "$pin"
  save_app_settings "$pin"
  if [ -n "$(git -C "$pin" status --porcelain --untracked-files=no 2>/dev/null)" ]; then
    # Tracked changes in the pin are someone's work: move, switch and remove nothing.
    fail "the pinned checkout $pin has tracked changes, so it was not moved; commit or discard them there (git -C \"$pin\" status), then run merge/install_from_main.sh"
  fi
  if ! can_link; then switch_in_place; return; fi   # no link rights: leave the pin path as it is
  short=$(git rev-parse --short=12 "$commit")
  tree="$pin-$short"
  prev=""; [ -e "$pin" ] && prev=$(canon "$pin")
  # A tree at main's commit whose only changes are missing files: restore them from that commit.
  if [ -d "$tree" ] && at_commit "$tree" && missing_files "$tree" && [ -z "$(not_deletions "$tree")" ]; then
    git -C "$tree" checkout -q HEAD -- . >/dev/null 2>&1
  fi
  if [ -d "$tree" ] && at_main "$tree"; then :   # a tree from an earlier move is already at main
  else
    [ ! -e "$tree" ] || fail "$tree is in the way; move it aside, then run merge/install_from_main.sh"
    err=$(git worktree add -q --detach --lock --reason "$REASON" "$tree" "$commit" 2>&1) \
      || fail "cannot make the pinned checkout $tree: $err; fix that, then run merge/install_from_main.sh"
  fi
  carry_saved_settings "$prev" "$tree"   # before the rename and the prune, so no copy is lost with the old tree
  if [ ! -L "$pin" ]; then
    # A plain directory (made by install.sh): rename it to <clone>-live-<its commit>, retrying while a reader holds a file.
    old=$(git -C "$pin" rev-parse --short=12 HEAD 2>/dev/null)
    if [ -n "$old" ] && [ ! -e "$pin-$old" ]; then
      git worktree unlock "$pin" >/dev/null 2>&1
      i=0
      until git worktree move "$pin" "$pin-$old" >/dev/null 2>&1; do
        i=$((i + 1)); [ "$i" -lt 30 ] || break
        sleep 0.2
      done
      if [ -d "$pin-$old" ]; then
        git worktree lock --reason "$REASON" "$pin-$old" >/dev/null 2>&1
        prev=$(canon "$pin-$old")
      fi
    fi
  fi
  BEFORE=$(list_processes) || BEFORE=""   # before the rename
  if [ -e "$pin" ] && [ ! -L "$pin" ]; then
    switch_in_place   # could not rename it
  elif ! point_at "$tree"; then
    [ -e "$pin" ] || fail "cannot link $pin to $tree; make $pin by hand (git worktree add --detach $pin main), then run merge/install_from_main.sh"
    switch_in_place
  elif AFTER=$(list_processes) && record_holds "$prev"; then   # with no process list, no tree is removed
    prune_trees "$tree" "$prev"
  fi
}

REF="${CLAUDE_SETTINGS_REF:-stable}"
ref_gone=0   # sync_main sets 1 when origin answered for main but $REF could not be fetched: a stale origin/$REF must not pin it
# The commit the pin belongs at: origin's $REF (stable) as last fetched, else local main (origin has no $REF, or REF=main).
pin_commit() {
  if [ "$REF" != main ] && [ "$ref_gone" != 1 ]; then
    c=$(git rev-parse --verify -q "refs/remotes/origin/$REF^{commit}") && { printf '%s\n' "$c"; return 0; }
  fi
  git rev-parse --verify -q refs/heads/main
}

# A fetch never moves local main, so the pin would install a main that a merge on GitHub left behind. This brings local main
# to origin's: a main that is an ancestor of it fast-forwards; a main that holds a commit origin lacks is refused, because the
# install would put unpushed work live. When origin cannot be reached, local main is the source as before, with one WARN line.
# A branch checked out on main moves with merge --ff-only, so its files and index follow; update-ref would leave them behind.
sync_main() {
  git remote get-url origin >/dev/null 2>&1 || return 0
  tmo=""; command -v timeout >/dev/null 2>&1 && tmo="timeout 30"
  if ! GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never $tmo git fetch -q origin "+refs/heads/main:refs/remotes/origin/main" >/dev/null 2>&1; then
    echo "install_from_main.sh: WARN: could not fetch origin main; installing local main as it is" >&2
    return 0
  fi
  # A $REF that cannot be fetched counts as missing, even when an earlier fetch left origin/$REF behind: that copy would
  # pin a branch origin no longer has. The pin then follows local main, and the run says so once.
  if [ "$REF" != main ] && ! GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never $tmo git fetch -q origin "+refs/heads/$REF:refs/remotes/origin/$REF" >/dev/null 2>&1; then
    ref_gone=1
  fi
  have=$(git rev-parse --verify -q refs/heads/main) || fail "$no_main"
  want=$(git rev-parse --verify -q refs/remotes/origin/main) || return 0
  [ "$have" != "$want" ] || return 0
  if ! git merge-base --is-ancestor "$have" "$want" 2>/dev/null; then
    n=$(git rev-list --count "$want..$have" 2>/dev/null)
    fail "local main has ${n:-some} commit(s) origin/main lacks, so nothing was installed; push them or move main back to origin/main (git log origin/main..main), then run merge/install_from_main.sh"
  fi
  held=$(git worktree list --porcelain | awk '/^worktree /{w=substr($0,10)} /^branch refs\/heads\/main$/{print w; exit}')
  if [ -n "$held" ]; then
    # Try the fast-forward: a tracked change blocks it only when origin's commits touch the same file.
    if ! git -C "$held" merge -q --ff-only "$want" >/dev/null 2>&1; then
      if [ -n "$(git -C "$held" status --porcelain --untracked-files=no 2>/dev/null)" ]; then
        # The tracked change is someone's work: main stays where it is. A pin that follows local main (no origin/stable,
        # or REF=main) then installs the older main; a pin that follows stable is not affected.
        echo "install_from_main.sh: WARN: $held holds main with tracked changes that block the fast-forward, so main was not moved" >&2
      else
        fail "cannot fast-forward main in $held to origin/main; fix that (git -C \"$held\" status), then run merge/install_from_main.sh"
      fi
    fi
  else
    git update-ref refs/heads/main "$want" "$have" \
      || fail "cannot fast-forward local main to origin/main; fix that, then run merge/install_from_main.sh"
  fi
}

# Refuses a run from a clone the live install does not name (a scratchpad clone must not repoint ~/.claude). Runs before
# take_lock, so nothing moves. The live settings.json is a regular file now (the install writes it in place), and
# a file cannot name a clone, so a successful run records its clone's git common dir in CLONE_RECORD (below, after the
# install). A regular file is refused only when that record names a git dir that is not this clone's. An older
# install's link is still read: it refuses only when the link's target folder is the root of a working git checkout
# whose common dir is not this clone's. No record and no link (first install, a person's own file), a dangling link,
# a non-git target (the cloud's installs/<id>), a broken worktree and a record whose clone is gone (a moved
# clone's old pin) all proceed, so a reinstall recovers.
CLONE_RECORD="$CLAUDE_DIR/state/settings-clone"
refuse_other_clone() {
  live="$CLAUDE_DIR/settings.json"
  if [ -f "$live" ] && [ ! -L "$live" ]; then
    r=$(cat "$CLONE_RECORD" 2>/dev/null); [ -n "$r" ] && [ -d "$r" ] || return 0
    [ "$(canon "$r")" != "$(canon "$(common "$clone")")" ] || return 0
    fail "the live install ($live) was written from another clone ($r), so this run would overwrite it; nothing was moved. Run merge/install_from_main.sh from that clone"
  fi
  [ -L "$live" ] || return 0
  t=$(readlink "$live") && [ -n "$t" ] || return 0
  case "$t" in /*) ;; *) t="$CLAUDE_DIR/$t" ;; esac
  n=$(canon "${t%/*}"); [ -n "$n" ] || return 0
  top=$(git -C "$n" rev-parse --show-toplevel 2>/dev/null) && [ "$(canon "$top")" = "$n" ] || return 0
  a=$(canon "$(common "$n")"); [ -n "$a" ] || return 0
  [ "$a" != "$(canon "$(common "$clone")")" ] || return 0
  fail "the live install ($live) names another clone's pin, so this run would repoint it; nothing was moved. Run merge/install_from_main.sh from the clone that install names"
}

refuse_other_clone
take_lock
sync_main
# Said after sync_main, so a refusal (which exits inside it) stays the one line it prints.
[ "$ref_gone" != 1 ] || echo "install_from_main.sh: WARN: origin has no $REF branch (or its fetch failed), so the pin follows local main" >&2
commit=$(pin_commit) || fail "$no_main"   # read under the lock
if [ -L "$pin" ] && [ ! -e "$pin" ]; then rm -f "$pin"; fi   # a link whose tree is gone
if [ ! -e "$pin" ]; then
  err=$(git worktree add -q --detach --lock --reason "$REASON" "$pin" "$commit" 2>&1) \
    || fail "cannot make the pinned checkout $pin: $err; fix that, then run merge/install_from_main.sh"
else
  a=$(canon "$(common "$pin")"); b=$(canon "$(common "$clone")")
  { [ -n "$a" ] && [ "$a" = "$b" ]; } \
    || fail "$pin is not a worktree of this clone; move it aside, then run merge/install_from_main.sh"
  at_main "$pin" || move_pin
  report_saved_settings
  git worktree lock --reason "$REASON" "$pin" >/dev/null 2>&1   # lock an unlocked pin; fails harmlessly when locked
fi

# origin/$REF is gone, so the pin sits at local main. install.sh compares the pin with origin/$REF as last fetched, and that
# copy is stale, so it would refuse the pin. Hand it REF=main (the recovery, the ref the pin follows) in this case;
# install.sh reads CLAUDE_SETTINGS_REF.
[ "$ref_gone" != 1 ] || export CLAUDE_SETTINGS_REF=main
# The installer runs under this run's lock; the EXIT trap logs the end line with its exit code.
[ -f "$pin/install.sh" ] || fail "$pin has no install.sh"
echo "Installing from $pin at $(git -C "$pin" rev-parse --short HEAD)"
CLAUDE_SETTINGS_LOCK_TOKEN="$INSTALL_ID" bash "$pin/install.sh"
install_rc=$?
# Only a run that installed names its clone; a failed one leaves the record as it was.
if [ "$install_rc" -eq 0 ]; then
  { mkdir -p "$CLAUDE_DIR/state" && canon "$(common "$clone")" > "$CLONE_RECORD"; } 2>/dev/null \
    || echo "install_from_main.sh: WARN: could not write $CLONE_RECORD, so a run from another clone will not be refused" >&2
fi
exit "$install_rc"
