#!/bin/sh
# Prints "checkout <toplevel> on <branch>, <n> dirty files" on each start, after one origin refresh per git store. A startup or resume fast-forwards a clean checkout. Grant lines print first, so a killed hook delivers them. On resume says if the recorded worktree is gone, and to retake a held hat. Names the clone to cd to from the live pin. Warns on: core.worktree in the shared git config; global rules that differ from this checkout; the claude-settings clone off main or behind origin; the default branch or local main off origin; over 50 agent worktrees; a check or fetch that did not run; a page or grant file not as on main; a disarmed or unknown SessionEnd sweep. Prints the caution level, or unknown.
# In a git tree it patches the platform's Stop-hook script once so its unpushed nudge skips a merged branch, or says it could not.
# With no git tree, prints only role and self lines. In cloud, also writes PATH to CLAUDE_ENV_FILE, or says it could not. Always exits 0, nothing on stderr.

# A cloud install links this script through .cs-current. Run its real file, so each sibling read below belongs to the
# generation this process started in (decision install-hooks-whole). The re-run sees its own real path, so it runs once.
ss_self=$0
while [ -L "$ss_self" ]; do
  ss_to=$(readlink "$ss_self") || break
  case "$ss_to" in /*) ss_self=$ss_to ;; *) ss_self="$(dirname "$ss_self")/$ss_to" ;; esac
done
if [ "$ss_self" != "$0" ] && ss_real=$(cd "$(dirname "$ss_self")" 2>/dev/null && pwd -P) && [ -f "$ss_real/$(basename "$ss_self")" ] && command -v sh >/dev/null 2>&1; then
  exec sh "$ss_real/$(basename "$ss_self")" "$@"
fi
# Plain stdout has one cap for the whole start (the stdout row of hooks/limits.json). This printf runs the builtin and keeps
# the text it was given, format and arguments, in ss_seen. That is a count of what printed only while no print pads: a
# width or a padding spec (%10s, %-10s) prints more than its text, and so does any output that is not this printf (a
# command that writes to stdout itself). A precision (%.12s) prints less, so ss_seen then runs over. No print in this
# script pads. A print in a pipe or a $( ) runs in a subshell and keeps nothing, which is right, since that text never
# reaches stdout. The parts that grow, the roster rows, the caution facts and the ruled-store entries, each print where
# they always did and are cut to a share of the room ss_seen leaves (hooks/hook_text.py fit, share=). ss_parts counts the
# parts still to print; each takes one share and one more stays for the fixed lines after it, so the sum stays under the cap.
# Cost: one string append per print; no process, no file.
ss_parts=3
ss_seen=""
printf() {
  command printf "$@"
  ss_rc=$?
  ss_seen="$ss_seen$*"
  return "$ss_rc"
}
input=$(cat 2>/dev/null)
# An agent's compact SessionStart carries its agent_id and its parent's session_id. The orders and the records below
# are the parent's, so an agent gets none: the exit needs a non-empty agent_id and source compact, and an agent's startup still
# prints. Case tests on the text: no process.
case $input in *'"agent_id":"'[!\"]* | *'"agent_id": "'[!\"]*)
  case $input in *'"source":"compact"'* | *'"source": "compact"'*) exit 0 ;; esac ;;
esac
cwd=$(printf '%s' "$input" | sed -n 's/.*"cwd"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n1)
[ -n "$cwd" ] || cwd=$(pwd)
session_id=$(printf '%s' "$input" | sed -n 's/.*"session_id"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n1)
source=$(printf '%s' "$input" | sed -n 's/.*"source"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n1)

# tier_line: a cloud session (the CLAUDE_CODE_REMOTE read install.sh makes) or a session with a
# CLAUDE_CODE_REMOTE_SESSION_ID tells the session how to find its session role (decision session-tiers) and what proves that
# role: a lane's branch (_lane_branch_proves in guard_merge.py) or a hat lease, never a tag. One call
# runs per run: at the no-git or no-toplevel exit, or right after the checkout line, so a cloud session gets it in any folder. The hook cannot read the
# session role itself: get_session is an MCP tool only, and a hook never calls the sessions API
# with a token. Cost: at most two env reads, no network, no new process, no timer, no file written.
tier_line() {
  if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || [ -n "${CLAUDE_CODE_REMOTE_SESSION_ID:-}" ]; then
    printf '%s\n' 'session tier: no tag proves a role: the branch `lane/<slug>` in a claude-settings checkout, or in a checkout of another listed repo of the owner, proves a lane, and a held hat lease proves a standing session (triage, coordinator or consultant). Read your own record with get_session (no session_id). A parent_session_id means you are a child of that session, and your first message, the brief, names the role it gave you. No parent: pick coordinator for a standing build, else lane. Before you act as coordinator, run `~/.claude/bin/lease show coordinator`; if another session holds it, coordinate with that session; if it says UNKNOWN, read it again; else proceed. Hat lease: a standing session takes the lease of its hat with `~/.claude/bin/lease take <hat>` at session start and again after each resume. A landed merge prints no lane list. A session that merges or closes a pull request of a lane runs get_session on that lane in one message and archives it in the next message, never its own session (`~/.claude/bin/merge --idle-lanes --live FILE` lists more finished lanes when a fresh live file is built by the steps in roadmap/livework/README.md on the record branch), but skips any lane that shows a HOLD marker or needs judgment (unpushed work, records on another head, a lane waiting on the owner, a lane that keepSessions names in roadmap/live/live.json on the record branch) and names each skipped lane in its report. The coordinator merges its own PR under the standing merge grant (decision standing-merge-grant, ruling own-tiny-fixes-b). A session the owner started, with no parent_session_id, is a coordinator for a standing build, else a lane. A lane the owner started merges its own PR, in claude-settings or another listed repo of the owner, under the repo merge grant, by the lane role in the next sentence and no other way. A lane session first stands on its branch `lane/<slug>`, in a worktree of its own, then runs `~/.claude/bin/merge --role lane --step <slug>`, at session start and after each resume, and may merge a ready PR in the claude-settings repo, whichever session opened it, with `~/.claude/bin/merge <pr> --confirm --head <sha>`; it marks its own draft PR ready once, after its review passes, with `~/.claude/bin/merge --role lane --step <slug> <pr> --ready`. In another listed repo of the owner, a lane session merges and marks ready only the PR whose head branch is its step branch, from a checkout of that repo on that branch. A lane session with a parent_session_id that may not merge its own reviewed pull request leaves the merge to the session that started it, or to a local session.'
  fi
}

# A cloud Bash call does not get the PATH line install.sh writes to an rc file. Claude Code runs CLAUDE_ENV_FILE before
# each Bash command, so the line goes there, before any exit below. First on PATH, as in a local session: the shims
# bin/rm, bin/mail and bin/gh then run ahead of any system rm, mail and gh. The leading newline covers a file with no final one. Cost per cloud start: one grep, and
# one append the first time. command printf: the write goes to a file, so the stdout count must not take it.
if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ] && [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  path_line='export PATH="$HOME/.claude/bin:$PATH"'
  grep -qxF "$path_line" "$CLAUDE_ENV_FILE" 2>/dev/null || { command printf '\n%s\n' "$path_line" >>"$CLAUDE_ENV_FILE"; } 2>/dev/null \
    || printf '%s\n' 'cloud PATH: could not write CLAUDE_ENV_FILE, so call an installed tool as ~/.claude/bin/<tool>'
fi

# listed_origin: true when the origin of the checkout at $1 is a repo where a lane merges its own work (lint/children.py merge_repos). It is
# asked once per start and the answer is kept in lo_rc, so a later line reuses it with no second read; lo_elsewhere is 1 for a listed repo
# that is not lane_merge_repo. One start has one checkout, so call it from this shell, never in a subshell.
# lane_merge_repo is a copy of LANE_MERGE_REPO in guard_merge.py, since a shell hook cannot import it: a case in test_session_start.py keeps them equal.
# It is matched with no python. Any other origin is asked of the guard's own _lane_merge_repos, so the child list and the search for its clone
# keep one home. The URL goes to python as an argument. Any failure is false.
# Cost, first call only: one origin read and one `tr`; for an origin other than lane_merge_repo, also one python start, which reads the global
# rules file and the child list. No network, no file written.
lane_merge_repo='swlshiv/claude-settings'
lo_rc=''
lo_elsewhere=0
lo_read=''
# read_origin: sets lo_url to the origin of the checkout at $1, lowercased, with no end slash or `.git`, or to nothing. Read once per start.
read_origin() {
  [ -z "$lo_read" ] || return 0
  lo_read=1
  lo_url=$(cd "$1" 2>/dev/null && git remote get-url origin 2>/dev/null | tr '[:upper:]' '[:lower:]')
  while [ "${lo_url%/}" != "$lo_url" ]; do lo_url=${lo_url%/}; done
  lo_url=${lo_url%.git}
  while [ "${lo_url%/}" != "$lo_url" ]; do lo_url=${lo_url%/}; done
}

listed_origin() {
  [ -z "$lo_rc" ] || return "$lo_rc"
  lo_rc=1
  read_origin "$1"
  [ -n "$lo_url" ] || return 1
  case "$lo_url" in
    */"$lane_merge_repo" | *:"$lane_merge_repo") lo_rc=0 ;;
    *)
      command -v python3 >/dev/null 2>&1 || return 1
      python3 -I -B -c 'import sys
sys.path.insert(0, sys.argv[1])
import git_reads, guard_merge
sys.exit(0 if (git_reads.origin_slug(sys.argv[2]) or "").casefold() in guard_merge._lane_merge_repos() else 1)' \
        "$(dirname "$0")" "$lo_url" >/dev/null 2>&1 || return 1
      lo_rc=0
      lo_elsewhere=1 ;;
  esac
  return "$lo_rc"
}

# lane_route_line: a cloud session in a listed_origin repo, on no `lane/` branch, learns how to become a lane that merges its own work
# (decision session-tiers, "Lane role"). A session the owner opens starts on another branch, and no word of the role line tells it the way.
# $1: the checkout's top folder. $2: its branch, or `detached`. Printed only inside a git tree, after the self line.
# Cost: that of listed_origin, per cloud start off a lane branch. None for any other start.
lane_route_line() {
  [ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || return 0
  case "$2" in lane/*) return 0 ;; esac
  listed_origin "$1" || return 0
  lr_limit=""
  [ "$lo_elsewhere" = 0 ] || lr_limit=' In this repo a lane merges only the pull request whose head is its own step branch, from a checkout on that branch.'
  printf 'how to merge from here: this cloud session is on %s, and the merge tool takes a cloud lane only on its lane branch. Any cloud session here, one the owner opened too, becomes a lane that merges its own work, with no tag and no parent: 1) in a worktree of its own, `git switch -c lane/<slug>` (no `-c` when the branch exists), then commit and push that branch. When your start rules name another branch, ask the owner to allow this one. 2) Open a draft pull request from it with `gh api` and `-F draft=true`, with a `Session: <url>` line in the body. 3) When the change needs a review, start one fresh reviewer agent and post each verdict, with one `--round` for each round so far: `~/.claude/bin/merge <pr> --review-record --head <sha> --round <round number>:reviewer:<model>:<PASS or FAIL> --post`. 4) On green CI, and a PASS when a review was needed, `~/.claude/bin/merge --role lane --step <slug> <pr> --ready`. 5) On the green ready run, `~/.claude/bin/merge <pr> --confirm --head <sha>`, and again after it reads MERGED.%s\n' "$2" "$lr_limit"
}

# owner_origin: true when the origin of the checkout at $1 is a repo of the owner of lane_merge_repo, on github.com (https, scp form,
# ssh://) or behind the cloud session's git proxy. The whole host and owner are compared, so a look-alike of either is false.
# Cost: that of read_origin. No python, so it holds with no python3 or an unreadable child list.
owner_origin() {
  read_origin "$1"
  case "$lo_url" in
    https://* | ssh://*)
      oo_rest=${lo_url#*://}
      oo_host=${oo_rest%%/*}
      oo_host=${oo_host##*@}
      oo_path=${oo_rest#*/} ;;
    http://local_proxy@127.0.0.1:*/git/*)
      oo_rest=${lo_url#http://local_proxy@127.0.0.1:}
      case "${oo_rest%%/*}" in '' | *[!0-9]*) return 1 ;; esac
      oo_host=github.com
      oo_path=${oo_rest#*/git/} ;;
    *://*) return 1 ;;
    *:*)
      oo_host=${lo_url%%:*}
      case "$oo_host" in */*) return 1 ;; esac
      oo_host=${oo_host##*@}
      oo_path=${lo_url#*:} ;;
    *) return 1 ;;
  esac
  [ "$oo_host" = github.com ] || return 1
  case "$oo_path" in
    "${lane_merge_repo%/*}"/*/*) return 1 ;;
    "${lane_merge_repo%/*}"/?*) return 0 ;;
    *) return 1 ;;
  esac
}

# mail_line: a cloud session in an owner_origin or listed_origin repo, on any branch, learns what it needs to get mail (decision
# session-messages, "The doorbell: mail wait"). $1: the checkout's top folder. Printed only inside a git tree. Every such start pays for
# its words, so keep it short.
# Cost: one origin read, shared with lane_route_line; for an origin that is not owner_origin, that of listed_origin, at most one python
# start for both lines. None for a local start.
mail_line() {
  [ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || return 0
  owner_origin "$1" || listed_origin "$1" || return 0
  printf '%s\n' 'cloud mail: this session needs the repository `swlshiv/session-mailbox` with write access (add it with `add_repo` where that tool is there, else ask the owner). At the end of every turn, busy or not, keep `~/.claude/bin/mail wait` running in the background. Take a message (`~/.claude/bin/mail take <id>`) before you act on it. A question for the owner goes to your parent session, or with no parent to the triage of this repo, by `mail send` to `repo/<owner>-<repo>/triage` (its lease holder reads it); when `~/.claude/bin/lease show triage` says free, ask the owner in your chat.'
}

# self_line: every session, how to address itself (decision session-self-line). Its own function, so no change to
# the session role line's condition can drop it. No raw id: the payload's session_id is not shown to be the desktop's id.
# Cost: one builtin printf per start; no process, no file.
self_line() {
  printf '%s\n' 'your own session: in the desktop app, get_session, set_session_title and archive_session take session_id "self"; in a cloud session, pass get_session no session_id for your own record. send_message never takes "self". Copy your own id from get_session, never from memory.'
}

# read_pointer: sets d to the pointer checkout, the folder the global rules file names, else to nothing.
config_dir="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
global_md="$config_dir/CLAUDE.md"
read_pointer() {
  d=""
  [ -f "$global_md" ] || return 0
  d=$(sed -n 's|^@\(.*\)/CLAUDE\.md$|\1|p' "$global_md" 2>/dev/null | head -n1)
  # SC2088: the pattern is the literal two characters "~/" that the pointer line holds, never an expansion.
  # shellcheck disable=SC2088
  case "$d" in
    "~"/*) d="$HOME${d#\~}" ;;
  esac
}

command -v git >/dev/null 2>&1 || self_line
command -v git >/dev/null 2>&1 || { tier_line; exit 0; }

# bounded_run <dir> <outfile> <errfile> <command and args...>: runs the command in <dir>, stdout to <outfile>, stderr to
# <errfile>, killed after CLAUDE_SETTINGS_FETCH_TIMEOUT seconds (default 2). When the bound hits, the watchdog kills the
# command and every descendant of it, found by pid from one `ps -A -o pid= -o ppid=` read, so a hung child cannot hold
# session start or outlive it. That works in every sh without job control: `set -m` prints to stderr under dash with no
# tty, and dash's `kill` rejects `--` for a group kill. Where ps has no such columns (Git Bash), only the command's own
# pid is killed. Returns the command's status, or a kill's (above 128) when the bound hit. The ps start happens only on
# a timeout. The one home for every bounded call below.
bounded_run() {
  fetch_timeout="${CLAUDE_SETTINGS_FETCH_TIMEOUT:-2}"
  git_dir_arg="$1"
  git_out_arg="$2"
  git_err_arg="$3"
  shift 3
  ( cd "$git_dir_arg" 2>/dev/null && "$@" >"$git_out_arg" 2>"$git_err_arg" ) &
  fetch_pid=$!
  # The watchdog's TERM handler kills its own sleep, so a call that returns first leaves no sleep behind for
  # the full bound. (jobs -p is empty inside a dash subshell, so the pid is kept in a variable.)
  ( wd_sleep=""
    trap 'kill "$wd_sleep" >/dev/null 2>&1; exit 0' TERM
    sleep "$fetch_timeout" &
    wd_sleep=$!
    wait "$wd_sleep"
    wd_ps=$(ps -A -o pid= -o ppid= 2>/dev/null)
    wd_tree="$fetch_pid"
    wd_grew=1
    while [ "$wd_grew" = 1 ]; do
      wd_grew=0
      while read -r wd_p wd_pp; do
        case " $wd_tree " in *" $wd_p "*) continue ;; esac
        case " $wd_tree " in *" $wd_pp "*) wd_tree="$wd_tree $wd_p"; wd_grew=1 ;; esac
      done <<WD_PS
$wd_ps
WD_PS
    done
    kill $wd_tree >/dev/null 2>&1 ) >/dev/null 2>&1 &
  killer_pid=$!
  wait "$fetch_pid" 2>/dev/null
  fetch_rc=$?
  kill "$killer_pid" >/dev/null 2>&1
  wait "$killer_pid" 2>/dev/null
  return "$fetch_rc"
}

# bounded_git <dir> <outfile> <git args...>: bounded_run for git. The two variables stop a credential prompt from
# waiting with no window: GIT_TERMINAL_PROMPT=0 covers git's own prompt, GCM_INTERACTIVE=never Git Credential Manager's
# (probe 15:19 CST Dec 17, GCM 2.9.0: the first alone waited until a 25 s kill, both failed in 1 s). `env` sets them for
# the git child only, so the hook's own environment stays as it was, and a caller's values are overridden.
bounded_git() {
  git_dir_arg="$1"
  git_out_arg="$2"
  shift 2
  bounded_run "$git_dir_arg" "$git_out_arg" /dev/null env GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never git "$@"
}

# bounded_fetch <dir> [<store>]: one quiet, bounded `git fetch` in <dir> that names refs and never prunes or fetches all of
# origin, so its cost does not grow with the remote's branch count (a prune fetch of a 429-branch remote did not finish
# in 20 s; one ref takes well under a second). Returns 0 when the refresh ran, else not. The one home for every
# freshness check below. The first call per git store runs it; a later call for the same store returns that status again,
# so a session start refreshes each store once, however many checks ask and however many worktrees share it. <store> is
# the absolute git common dir that the start's own rev-parse calls read (top_store, ptr_store); a call with no store, or an
# empty one, keys the memo by the folder (resolved with pwd -P), so a failed read never matches another checkout. The caller must
# not run it in $( ), or the memo and fetch_target are lost with the subshell.
# The refs come from the remote, not from local refs: one `git ls-remote --symref origin HEAD refs/heads/main refs/heads/stable`
# and the hat lease refs (refs/heads/lease/<hat> for each hat in fetch_hats) names the remote HEAD's target and says
# whether main, stable and each hat lease exist. Git fails a whole fetch on a refspec the remote lacks, and a
# local origin/HEAD goes stale when the remote's default is renamed, so a refspec read locally can fail every start.
# The one fetch then names main when the remote lists it, the target when that is another branch, and stable when the
# remote lists it, and each hat lease the remote lists into refs/remotes/origin/lease/<hat>; an ls-remote that succeeded and
# does not list a hat deletes that hat's tracking ref (a lease ref deleted by hand drops its roster row). A remote that
# lists none of these is not fetched, since a fetch with no refspec reads the configured wildcard. Only after a good
# ls-remote and a good (or skipped) fetch, a remote with no main has its stale origin/main deleted, a remote-tracking
# ref only. An ls-remote that fails or is killed deletes nothing. After a good ls-remote, a fetch that fails or is
# killed counts as not run, but the hat refs that the remote no longer lists are deleted all the same. The one retry: a fetch
# that named the record branch beside another refspec and failed or was killed runs once more without it, so the record
# branch never stops the refresh of main and stable, and only a retry that also fails counts as not run.
# For the session repo (<dir> is $toplevel, never the pointer clone), the same two calls also carry its record branch,
# which lint/layout.py beside the hook names (record_branch). The fetch names it only when the ls-remote lists it, and
# once when it is also main, stable or the HEAD target. No name (no python3, or an extras file that cannot be read or
# names no branch) means no record branch, with no line printed. A branch origin lacks keeps its local tracking ref.
# That name costs one python3 start and its one dirname per session start in a git tree with an origin remote, and none
# elsewhere; it starts no git process and writes no file. The step added about 66 ms (median of 60 runs less an empty
# sh, Apple silicon Mac at load average 29, Dec 19, 2026). It reads local files only and runs under no watchdog.
# The retry starts one more git, and only after a failed fetch.
# Bound: each git call has its own CLAUDE_SETTINGS_FETCH_TIMEOUT watchdog, and a failed ls-remote returns before any
# fetch starts, so the worst case is three bounds for the session checkout (ls-remote, fetch, retry) and two more when
# the pointer clone is another checkout, whose fetch names no record branch: five in all.
# fetch_target is the remote HEAD's target from this call's ls-remote, and fetch_remote_read is 1 when that read ran;
# a memo hit leaves both as the last run set them.
fetch_memo=""
# The one typed copy of HATS in hooks/lease.py (the shell cannot import it). The test
# test_the_hook_lists_the_lease_ref_of_every_hat_in_lease_HATS keeps it equal. A lease/* glob is not used: compile cells
# hold flat leases (lease/compile-...) that a glob would fetch.
fetch_hats="coordinator triage consultant"
fetch_reported=""
fetch_target=""
fetch_remote_read=""
bounded_fetch() {
  bf_dir="$1"
  bf_key="$2"
  if [ -z "$bf_key" ]; then
    bf_key=$(cd "$bf_dir" 2>/dev/null && pwd -P)
    bf_key="${bf_key:-$bf_dir}"
  fi
  bf_hit=""
  while read -r bf_r bf_k; do
    [ "$bf_k" = "$bf_key" ] && bf_hit="$bf_r"
  done <<EOF
$fetch_memo
EOF
  [ -n "$bf_hit" ] && return "$bf_hit"
  fetch_target=""
  fetch_remote_read=""
  bf_rc=1
  bf_ls="${ss_tmp:+$ss_tmp/ls}"
  bf_record=""
  if [ -n "$bf_ls" ] && [ "$bf_dir" = "$toplevel" ] && command -v python3 >/dev/null 2>&1; then
    bf_record=$(python3 "$(dirname "$0")/../lint/layout.py" record-branch "$toplevel" 2>/dev/null) || bf_record=""
  fi
  bf_hat_refs=""
  for bf_h in $fetch_hats; do
    bf_hat_refs="$bf_hat_refs refs/heads/lease/$bf_h"
  done
  # $bf_hat_refs is unquoted on purpose: it must split into one ref argument per hat.
  if [ -n "$bf_ls" ] && bounded_git "$bf_dir" "$bf_ls" ls-remote --symref origin HEAD refs/heads/main refs/heads/stable $bf_hat_refs ${bf_record:+"refs/heads/$bf_record"}; then
    fetch_remote_read=1
    # Lines read: "ref: refs/heads/<t> HEAD" for the target, "<sha> refs/heads/main" when main exists and
    # "<sha> refs/heads/stable" when stable exists. The pattern HEAD also matches refs that end in /HEAD, so only the
    # exact HEAD field counts.
    bf_has_main=""
    bf_has_stable=""
    bf_leases=""
    bf_has_record=""
    while read -r bf_f1 bf_f2 bf_f3; do
      if [ "$bf_f1" = "ref:" ] && [ "$bf_f3" = HEAD ]; then
        case "$bf_f2" in
          refs/heads/?*) fetch_target="${bf_f2#refs/heads/}" ;;
        esac
      elif [ "$bf_f1" != "ref:" ] && [ "$bf_f2" = refs/heads/main ] && [ -z "$bf_f3" ]; then
        bf_has_main=1
      elif [ "$bf_f1" != "ref:" ] && [ "$bf_f2" = refs/heads/stable ] && [ -z "$bf_f3" ]; then
        bf_has_stable=1
      elif [ "$bf_f1" != "ref:" ] && [ -z "$bf_f3" ]; then
        case "$bf_f2" in
          refs/heads/lease/?*/*) ;;
          refs/heads/lease/?*) bf_leases="$bf_leases ${bf_f2#refs/heads/lease/}" ;;
        esac
      fi
      # Its own test: the record branch may also be main, stable or a lease, which the arms above take.
      if [ -n "$bf_record" ] && [ "$bf_f1" != "ref:" ] && [ "$bf_f2" = "refs/heads/$bf_record" ] && [ -z "$bf_f3" ]; then
        bf_has_record=1
      fi
    done <"$bf_ls"
    set --
    [ -n "$bf_has_main" ] && set -- "+refs/heads/main:refs/remotes/origin/main"
    if [ -n "$fetch_target" ] && [ "$fetch_target" != main ]; then
      set -- "$@" "+refs/heads/$fetch_target:refs/remotes/origin/$fetch_target"
    fi
    # stable is the ref the pin follows (decision merge-reinstalls-from-main). Named only when ls-remote listed it, so a
    # remote with no stable never fails the fetch, and it rides in the same fetch, not a second one.
    if [ -n "$bf_has_stable" ] && [ "$fetch_target" != stable ]; then
      set -- "$@" "+refs/heads/stable:refs/remotes/origin/stable"
    fi
    # The hat leases (decision lease) ride in the same fetch, only the ones ls-remote listed, so a hat with no lease never
    # fails it. Each lands in refs/remotes/origin/lease/<hat>, where hooks/own_session.py reads the roster.
    for bf_hat in $bf_leases; do
      set -- "$@" "+refs/heads/lease/$bf_hat:refs/remotes/origin/lease/$bf_hat"
    done
    # Last, so one test drops a record branch that a refspec above already names. Kept out of "$@", so the retry can
    # leave it out.
    bf_spec=""
    if [ -n "$bf_has_record" ]; then
      bf_spec="+refs/heads/$bf_record:refs/remotes/origin/$bf_record"
      case " $* " in
        *" $bf_spec "*) bf_spec="" ;;
      esac
    fi
    bf_rc=0
    if [ "$#" -gt 0 ] || [ -n "$bf_spec" ]; then
      bounded_git "$bf_dir" /dev/null fetch --quiet --no-tags origin "$@" ${bf_spec:+"$bf_spec"}
      bf_rc=$?
      # Never retried with no refspec left, since that fetch reads the configured wildcard.
      if [ "$bf_rc" -ne 0 ] && [ -n "$bf_spec" ] && [ "$#" -gt 0 ]; then
        bounded_git "$bf_dir" /dev/null fetch --quiet --no-tags origin "$@"
        bf_rc=$?
      fi
    fi
    if [ "$bf_rc" -eq 0 ] && [ -z "$bf_has_main" ]; then
      (cd "$bf_dir" 2>/dev/null && git update-ref -d refs/remotes/origin/main >/dev/null 2>&1)
    fi
    # A hat lease ref the listing no longer holds was deleted on the remote (by hand): its tracking ref goes, so its row
    # drops. The listing succeeded, so a hat missing from it is gone; a failed ls-remote never reaches here and keeps the refs.
    bf_tracked=$(cd "$bf_dir" 2>/dev/null && git for-each-ref --format='%(refname)' refs/remotes/origin/lease/ 2>/dev/null)
    for bf_ref in $bf_tracked; do
      # Only a hat's ref goes (the names in fetch_hats, the same as the ls-remote above): another lease's tracking ref,
      # such as a compile cell's, is not this block's to delete.
      bf_name="${bf_ref#refs/remotes/origin/lease/}"
      case " $fetch_hats " in
        *" $bf_name "*)
          case " $bf_leases " in
            *" $bf_name "*) ;;
            *) (cd "$bf_dir" 2>/dev/null && git update-ref -d "$bf_ref" >/dev/null 2>&1) ;;
          esac ;;
      esac
    done
  fi
  fetch_memo="$fetch_memo
$bf_rc $bf_key"
  return "$bf_rc"
}

# fetch_mark_reported <dir>, fetch_was_reported <dir>: a check that prints its own "the fetch did not run" line
# marks the checkout, so the session start prints one such line per checkout, not two.
fetch_mark_reported() {
  fr_key=$(cd "$1" 2>/dev/null && pwd -P)
  fetch_reported="$fetch_reported
${fr_key:-$1}"
}
fetch_was_reported() {
  fr_key=$(cd "$1" 2>/dev/null && pwd -P)
  case "
$fetch_reported
" in
    *"
${fr_key:-$1}
"*) return 0 ;;
  esac
  return 1
}

# One rev-parse reads the toplevel and the git store, the common dir that a clone and its linked worktrees share. The memo of
# bounded_fetch is keyed by that store. git prints the common dir relative to $cwd or absolute, so a cd (no git process) makes it
# one absolute, symlink-free path: cd -P walks a relative common dir (../../.git) from the physical cwd, so a symlinked cwd cannot land it on another store. An empty read leaves top_store empty and bounded_fetch keys by folder.
nl='
'
ss_rp=$(cd "$cwd" 2>/dev/null && git rev-parse --show-toplevel --git-common-dir 2>/dev/null)
toplevel=${ss_rp%%"$nl"*}
top_store=""
case "$ss_rp" in
  *"$nl"?*)
    ss_common=${ss_rp#*"$nl"}
    top_store=$(cd "$cwd" 2>/dev/null && cd -P "$ss_common" 2>/dev/null && pwd -P)
    ;;
esac
ptr_store=""
[ -n "$toplevel" ] || self_line
# A folder with no checkout loads no repo grants file, so it gets the grant names too (hooks/child_start.py).
if [ -z "$toplevel" ]; then
  read_pointer
  if [ -n "$d" ] && command -v python3 >/dev/null 2>&1; then
    python3 "$(dirname "$0")/child_start.py" "$d" 2>/dev/null
  fi
fi
[ -n "$toplevel" ] || { tier_line; exit 0; }

# One temp folder for the run, made only inside a git tree and removed on a normal end and on TERM (what the harness and the
# watchdog send). Each step below names its file inside it; the first is bf_ls, in bounded_fetch, called after this point. A
# subshell does not run these traps, so the watchdog and each $( ) leave the folder alone. An empty ss_tmp (mktemp failed)
# leaves each step's file name empty, and each step skips its read then. The Stop-hook patch near the end makes its own file
# beside the script it replaces, so it stays outside this folder.
ss_tmp=$(mktemp -d 2>/dev/null)
ss_clean() {
  [ -n "$ss_tmp" ] && rm -rf "$ss_tmp" 2>/dev/null
  return 0
}
trap ss_clean EXIT
trap 'ss_clean; exit 0' TERM

branch=$(cd "$cwd" 2>/dev/null && git rev-parse --abbrev-ref HEAD 2>/dev/null)
[ "$branch" = "HEAD" ] && branch="detached"

n=$(cd "$cwd" 2>/dev/null && git status --porcelain 2>/dev/null | wc -l | tr -d '[:space:]')

printf 'checkout %s on %s, %s dirty files\n' "$toplevel" "$branch" "$n"
tier_line
self_line
lane_route_line "$toplevel" "$branch"
mail_line "$toplevel"

# main_ref_line: one line when the main-ref hook copy is missing or behind main, taken from the installer's own --check
# (githooks/main-ref/install.sh). It installs nothing and sets no core.hooksPath. Only an installer that carries the
# marker text is run: an older one has no --check, and its install mode would write files. The match is the pre-commit
# hook's (its twin: MAIN_REF_MARKER in githooks/pre-commit/pre-commit): the text as a substring of the file. Exit 0
# (healthy) prints nothing. Any other exit prints one line: the installer's stderr folded to one line, or, when it said
# nothing, a line that names the exit. The run is bounded by CLAUDE_SETTINGS_FETCH_TIMEOUT and its children die with
# it. The list part of the text is capped at 400 characters; the Remedy line is never cut. Cost: once per SessionStart event.
# Process starts on the healthy path: grep (the marker test), the installer's sh (its own git reads, counted in the
# installer's cost line) and the watchdog's sleep. Only when the installer prints list text before the Remedy line: one
# more start, cut. Only on a timeout: one more start, ps (the watchdog's process-tree read). The installer's stderr goes to
# a file in the run's temp folder; no network.
main_ref_installer="$toplevel/githooks/main-ref/install.sh"
if [ -f "$main_ref_installer" ] && grep -qF 'main-ref-check: 1' "$main_ref_installer" 2>/dev/null; then
  mr_err="${ss_tmp:+$ss_tmp/mr}"
  bounded_run "$toplevel" /dev/null "${mr_err:-/dev/null}" sh githooks/main-ref/install.sh --check
  mr_rc=$?
  if [ "$mr_rc" -ne 0 ]; then
    mr_text=""
    mr_body=""
    mr_fix=""
    if [ -n "$mr_err" ]; then
      while IFS= read -r mr_line || [ -n "$mr_line" ]; do
        mr_lead="${mr_line#"${mr_line%%[![:space:]]*}"}"
        case "$mr_lead" in
          Remedy:*) mr_lead="${mr_lead#Remedy:}"; mr_fix="${mr_fix:+$mr_fix }Remedy: ${mr_lead#"${mr_lead%%[![:space:]]*}"}" ;;
          *) mr_body="${mr_body:+$mr_body }$mr_line" ;;
        esac
      done <"$mr_err"
      # The Remedy line opens the message so a reader sees the fix first; only the list part is capped, so the Remedy prints whole.
      [ -n "$mr_body" ] && mr_body=$(printf '%s' "$mr_body" | cut -c1-400)
      mr_body="${mr_body%"${mr_body##*[![:space:]]}"}"
      mr_text="${mr_fix:+$mr_fix }$mr_body"
      mr_text="${mr_text%"${mr_text##*[![:space:]]}"}"
    fi
    if [ -z "$mr_text" ]; then
      if [ "$mr_rc" -gt 128 ]; then
        mr_text="main-ref check: unknown: the check did not finish within ${CLAUDE_SETTINGS_FETCH_TIMEOUT:-2} s (exit $mr_rc)."
      else
        mr_text="main-ref check: unknown: the check exited $mr_rc."
      fi
    fi
    printf '%s\n' "$mr_text"
  fi
fi

# roster_lines: the standing sessions of this repo with their ids, so a session never types an id by hand (decision
# brief-ids-in-roster). The rows are the live hat leases on origin (decision lease), read by hooks/own_session.py from the
# refs/remotes/origin/lease/<hat> refs that bounded_fetch fetched; no row prints one line that says so. Status is the
# record's, not live: a hook cannot call list_sessions (see tier_line). The roster rows are cut to a share of the stdout
# cap (hooks/own_session.py roster-lines).
# Cost: once per SessionStart event, one python start and one local git read (for-each-ref of the hat refs; a resume reads them
# once more, for the held-hat lines) plus the origin url
# read; no network of its own beyond the fetch that ran before it (the hat refs ride the existing ls-remote and fetch), no file written, no process kept.
# The hat lease refs the roster reads arrive with bounded_fetch's one ls-remote and fetch, so that refresh runs here, before the
# roster. Its memo makes the later calls (the grants step and the freshness checks) cost nothing more. Not in $( ): the memo
# and fetch_target would be lost with the subshell.
ro_fresh=""
if (cd "$toplevel" 2>/dev/null && git remote 2>/dev/null | grep -qx origin); then
  bounded_fetch "$toplevel" "$top_store" && ro_fresh=1
fi
# Step fast-forward-clean-start: a startup or resume start moves a clean checkout to the origin/main just fetched
# (hooks/clean_forward.py, which holds the rules and the cost). Before the grant compare, so it reads the new HEAD.
if [ -n "$ro_fresh" ] && { [ "$source" = startup ] || [ "$source" = resume ]; } && command -v python3 >/dev/null 2>&1; then
  ff_script="$(cd "$(dirname "$0")" 2>/dev/null && pwd)/clean_forward.py"
  if [ -f "$ff_script" ]; then
    ff_line=$(printf '%s' "$input" | python3 "$ff_script" 2>/dev/null)
    [ -n "$ff_line" ] && printf '%s\n' "$ff_line"
  fi
fi
if command -v python3 >/dev/null 2>&1; then
  ro_script="$(cd "$(dirname "$0")" 2>/dev/null && pwd)/own_session.py"
  if [ -f "$ro_script" ]; then
    # A resume also passes the session id, so the same start prints the "you hold" lines, only when the refresh above
    # succeeded: stale refs can name a hat since given back. A compaction's lines are swlshiv_precompaction.py
    # --reorient's, so this hook passes none then.
    set -- roster-lines "$toplevel" $((ss_parts + 1))
    [ "$source" = "resume" ] && [ -n "$ro_fresh" ] && set -- "$@" "$session_id"
    ro_lines=$(printf '%s' "$ss_seen" | python3 "$ro_script" "$@" 2>/dev/null)
    [ -n "$ro_lines" ] && printf '%s\n' "$ro_lines"
    ss_parts=$((ss_parts - 1))
  fi
fi

# Local origin/HEAD's target, empty when unset. The default-branch check below tests the checkout against it. The
# grants compare reads gm_default instead: the remote HEAD's target when the refresh read the remote, since that is
# the branch the fetch refreshed and a local origin/HEAD goes stale when the remote's default is renamed; else this.
default_branch=$(cd "$toplevel" 2>/dev/null && git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null)
default_branch="${default_branch#origin/}"

# Step grants-read-from-main: a session cites the standing grants from origin/main, never from its own checkout,
# because a stale checkout once led a coordinator to cite acts the owner never gave. A checkout with an origin
# remote is refreshed first with bounded_fetch (one fetch of main, stable and the remote HEAD's target, no prune, on any
# branch or a detached HEAD), so the compare reads a current origin/main, not a stale one. The block runs right after
# the tier line, before every slow step (the worktree listing, the caution call): a hook the platform kills at its
# timeout loses all later output, and these lines are the ones a session must not lose. A refresh that fails or times out prints one
# "did not run" line (the later freshness checks then print none of their own for this checkout) and marks each grant
# line as read from an unrefreshed ref. No origin remote: no fetch and no refresh line; the compare below still
# runs, so a remote-less repo with a grant file at HEAD prints the unknown-grant line. The compare is the HEAD blob of each
# grant file (CLAUDE.md, .claude/CLAUDE.md) in the session's toplevel against the blob at origin/main, or at
# the default branch ($gm_default) when origin/main is absent. A file that differs, or sits on one
# side only, prints one line with the ref tip's short sha and the git show command that reads the ref's copy. When
# neither ref reads and a grant file exists at HEAD, one unknown line prints. Only committed blobs are compared,
# so an uncommitted edit prints nothing. Local main is counted against origin/main with one rev-list and never
# moved; the line prints only when they differ, and not when the default-branch check above already said behind.
# Cost: once per SessionStart event (start, resume or compaction), never per prompt (the hook is wired to SessionStart only): one git ls-remote and
# at most one git fetch of this checkout's git store (shared with the later freshness checks and with the pointer clone when
# both name one store, so at most one each per store), whose own writes are refs, objects and FETCH_HEAD, plus one git update-ref
# when the remote has no main; the one python3 start and dirname for the record branch name (above bounded_fetch); one temp
# file for the ls-remote answer, removed in the same call; one git remote read, one git
# cat-file --batch-check and one git rev-list, plus, only when local main differs, one git config read, all local. The store
# key adds no read: `--git-common-dir` rides in the toplevel rev-parse and the pointer branch rev-parse the start already
# makes, and a cd (no git process) makes each one absolute. It drops the two rev-parse reads the local-main check made. It names
# no `--path-format`, which needs git 2.31, so it runs on any git that has `--git-common-dir`. The ls-remote and the fetch
# are each bounded by a watchdog (bounded_git): a short-lived subshell and
# a sleep of at most CLAUDE_SETTINGS_FETCH_TIMEOUT seconds; the sleep is killed when git returns first. When the bound
# hits, the kill reaches only the subshell that runs git, so on bash the git child may finish after the hook
# exits. It is bounded by git's own run (an ls-remote, or a fetch of up to eight refs) and is never a daemon. No other
# timer. The hook itself keeps no file; that late git writes only its own refs, objects and FETCH_HEAD.
gm_unref=""
gm_remote_read=""
gm_default="$default_branch"
if (cd "$toplevel" 2>/dev/null && git remote 2>/dev/null | grep -qx origin); then
  bounded_fetch "$toplevel" "$top_store"
  gm_fetch_rc=$?
  if [ -n "$fetch_remote_read" ]; then
    gm_remote_read=1
    gm_default="$fetch_target"
  fi
  if [ "$gm_fetch_rc" -ne 0 ]; then
    gm_unref=1
    if ! fetch_was_reported "$toplevel"; then
      printf 'checkout %s: the origin fetch did not run, so origin refs may be stale; freshness unknown\n' "$toplevel"
      fetch_mark_reported "$toplevel"
    fi
  fi
fi
gm_out=$( {
  printf '%s\n' 'HEAD:CLAUDE.md' 'HEAD:.claude/CLAUDE.md' 'origin/main' 'origin/main:CLAUDE.md' 'origin/main:.claude/CLAUDE.md'
  if [ -n "$gm_default" ] && [ "$gm_default" != "main" ]; then
    printf '%s\n' "origin/$gm_default" "origin/$gm_default:CLAUDE.md" "origin/$gm_default:.claude/CLAUDE.md"
  fi
} | { cd "$toplevel" 2>/dev/null && git cat-file --batch-check='%(objectname) %(objecttype)' 2>/dev/null; } )
# gm_pick <n> <type>: the object name on line n of the answer when that line names an object of <type>, else nothing.
gm_pick() {
  printf '%s\n' "$gm_out" | sed -n "${1}p" | awk -v t="$2" 'NF == 2 && $2 == t { print $1 }'
}
if [ -n "$gm_out" ]; then
  gm_head1=$(gm_pick 1 blob)
  gm_head2=$(gm_pick 2 blob)
  gm_ref=""
  gm_tip=$(gm_pick 3 commit)
  if [ -n "$gm_tip" ]; then
    gm_ref="origin/main"
    gm_ref1=$(gm_pick 4 blob)
    gm_ref2=$(gm_pick 5 blob)
  elif [ -n "$gm_default" ] && [ "$gm_default" != "main" ]; then
    gm_tip=$(gm_pick 6 commit)
    if [ -n "$gm_tip" ]; then
      gm_ref="origin/$gm_default"
      gm_ref1=$(gm_pick 7 blob)
      gm_ref2=$(gm_pick 8 blob)
    fi
  fi
  if [ -n "$gm_ref" ]; then
    gm_note=""
    [ -n "$gm_unref" ] && gm_note="; $gm_ref is unrefreshed"
    if [ "$gm_head1" != "$gm_ref1" ]; then
      printf 'checkout %s: CLAUDE.md differs from %s at %.12s; read the standing grants with git show %s:CLAUDE.md%s\n' \
        "$toplevel" "$gm_ref" "$gm_tip" "$gm_ref" "$gm_note"
    fi
    if [ "$gm_head2" != "$gm_ref2" ]; then
      printf 'checkout %s: .claude/CLAUDE.md differs from %s at %.12s; read the standing grants with git show %s:.claude/CLAUDE.md%s\n' \
        "$toplevel" "$gm_ref" "$gm_tip" "$gm_ref" "$gm_note"
    fi
  elif [ -n "$gm_head1" ] || [ -n "$gm_head2" ]; then
    printf 'checkout %s: standing grant check unknown, neither origin/main nor origin/HEAD could be read\n' "$toplevel"
  fi
fi


# A child repo of the owner: the names of claude-settings' standing grants, and what its setup lacks
# (hooks/child_start.py, which prints nothing in any other repo; roadmap step c-lag). One python start per start in a git
# tree, run under the watchdog of the other reads (bounded_run); a run that does not finish is said to be unknown. No
# network and no kept file: its output goes to the run's temp folder. Added time, five runs on a 4-core Linux cloud
# machine in banchi, Dec 25, 2026, load 2.0: median 0.46 s (0.37 to 0.49). It grows with load: about 1 s at load 10 to 15.
read_pointer
cl_out="${ss_tmp:+$ss_tmp/cl}"
if [ -n "$cl_out" ] && command -v python3 >/dev/null 2>&1; then
  bounded_run "$toplevel" "$cl_out" /dev/null python3 "$(cd "$(dirname "$0")" 2>/dev/null && pwd)/child_start.py" "$d" "$toplevel"
  cl_rc=$?
  while IFS= read -r cl_line; do
    printf '%s\n' "$cl_line"
  done <"$cl_out"
  # A run that stopped may not have read whose repo this is, so the line calls it no child.
  [ "$cl_rc" -eq 0 ] || printf 'repo setup check: unknown, it did not finish (exit %s)\n' "$cl_rc"
fi


# Decision merge-reinstalls-from-main, ruling 1: no work runs in the live pin. A cwd whose toplevel is the
# pin says so, and names the clone to cd to. Same test as live_pin_clone in install.sh, repeated here
# because sh cannot source install.sh. The pin is <clone>-live, or <clone>-live-<12 hex>, as a linked worktree
# of a claude-settings clone: the clone holds merge/install_from_main.sh, as in hooks/guard_frozen.py.
# The line prints git's own path forms ($toplevel, the listing's first entry), as the checkout line does; pwd -P forms are for the comparisons only.
# This one bounded worktree listing (wl_out) also feeds the agent worktree count below.
wl_out="${ss_tmp:+$ss_tmp/wl}"
wl_ok=0
if [ -n "$wl_out" ]; then
  bounded_git "$toplevel" "$wl_out" worktree list --porcelain && wl_ok=1
  if [ "$wl_ok" = 1 ]; then
    lp_clone=$(sed -n '1s/^worktree //p' "$wl_out" 2>/dev/null)
    lp_top=$(cd "$toplevel" 2>/dev/null && pwd -P)
    lp_base=$(cd "$lp_clone" 2>/dev/null && pwd -P)
    if [ -n "$lp_top" ] && [ -n "$lp_base" ] && [ "$lp_top" != "$lp_base" ] \
       && [ -f "$lp_base/merge/install_from_main.sh" ]; then
      lp_is_pin=0
      case "$lp_top" in
        "$lp_base"-live-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]) lp_is_pin=1 ;;
        *) [ "$lp_top" = "$(cd "$lp_base-live" 2>/dev/null && pwd -P)" ] && lp_is_pin=1 ;;
      esac
      if [ "$lp_is_pin" = 1 ]; then
        printf 'checkout %s is the live pin: no work runs in it (decision merge-reinstalls-from-main). cd to the clone %s before you change anything.\n' "$toplevel" "$lp_clone"
      fi
    fi
  fi
fi

# Rule session-home: a resumed session whose recorded worktree folder is gone says so once, before it
# writes. The record is `<primary>/.git/session-homes/<session_id>` (hooks/guard.py writes it). The
# primary comes from the toplevel's path shape, so this adds no git call. The line never names the path.
if [ "$source" = "resume" ]; then
  case "$session_id" in
    ""|*[!A-Za-z0-9._-]*) ;;
    *)
      sh_primary="$toplevel"
      case "$toplevel" in
        */.claude/worktrees/*) sh_primary="${toplevel%%/.claude/worktrees/*}" ;;
      esac
      sh_record="$sh_primary/.git/session-homes/$session_id"
      if [ -d "$sh_primary/.git" ] && [ -f "$sh_record" ]; then
        sh_home=$(cat "$sh_record" 2>/dev/null)
        if [ -n "$sh_home" ] && [ ! -d "$sh_home" ]; then
          printf '%s\n' "session-home: this session's worktree is gone. Call the EnterWorktree tool before you change any file; the guard refuses a write into the primary checkout until then."
        fi
      fi
      ;;
  esac
fi

# core.worktree in the SHARED config re-points every checkout of the clone at one tree. A child
# `git init` that inherits GIT_DIR and GIT_WORK_TREE writes it.
# Warns only, never fixes: the value may be someone's live work. Both git calls are bounded, so a
# slow git never stalls session start. `git config` exits 0 when the key is set, 1 when it is
# absent, and above 1 when the read failed or was killed, which is reported as unknown, never as
# clear. A submodule sets this key on purpose, so it is skipped.
cw_out="${ss_tmp:+$ss_tmp/cw}"
if [ -n "$cw_out" ]; then
  if bounded_git "$cwd" "$cw_out" rev-parse --show-superproject-working-tree; then
    if [ -z "$(cat "$cw_out" 2>/dev/null)" ]; then
      bounded_git "$cwd" "$cw_out" config --local --get core.worktree
      core_worktree_rc=$?
      if [ "$core_worktree_rc" -eq 0 ]; then
        printf 'checkout %s: core.worktree is set to %s in the shared git config; every checkout of this clone reads that tree. Unset it with git config --local --unset core.worktree\n' \
          "$cwd" "$(cat "$cw_out" 2>/dev/null)"
      elif [ "$core_worktree_rc" -gt 1 ]; then
        printf 'checkout %s: cannot read core.worktree from the git config; its state is unknown\n' "$cwd"
      fi
    fi
  else
    printf 'checkout %s: cannot read core.worktree from the git config; its state is unknown\n' "$cwd"
  fi
fi

# Divergence check: does ~/.claude/CLAUDE.md's pointer target match this checkout's CLAUDE.md?
# Same parsing as settings.json's refresh hook. Silent on any missing/unreadable piece.
#
# This only means something when $toplevel is itself a second clone of the same repo the
# pointer names, for example an agent's worktree. In any other repo, the pointer's CLAUDE.md and
# the checkout's CLAUDE.md differ by design, so the raw file compare below runs only on both
# trees sharing one origin. Read the origin fails closed: either remote missing or unreadable
# means silence, never a printed line.
if [ -f "$global_md" ]; then
  if [ -n "$d" ] && [ -f "$d/CLAUDE.md" ] && [ -f "$toplevel/CLAUDE.md" ]; then
    pointer_target="$d/CLAUDE.md"
    checkout_md="$toplevel/CLAUDE.md"
    same_path=0
    rp="$(cd "$(dirname "$pointer_target")" 2>/dev/null && pwd)/CLAUDE.md"
    rc="$(cd "$(dirname "$checkout_md")" 2>/dev/null && pwd)/CLAUDE.md"
    [ -n "$rp" ] && [ -n "$rc" ] && [ "$rp" = "$rc" ] && same_path=1
    if [ "$same_path" != 1 ]; then
      pointer_origin=$(cd "$d" 2>/dev/null && git remote get-url origin 2>/dev/null)
      checkout_origin=$(cd "$toplevel" 2>/dev/null && git remote get-url origin 2>/dev/null)
      if [ -n "$pointer_origin" ] && [ -n "$checkout_origin" ] \
         && [ "$pointer_origin" = "$checkout_origin" ] \
         && ! cmp -s "$pointer_target" "$checkout_md" 2>/dev/null; then
        printf 'claude-settings: global rules at %s differ from this checkout at %s\n' "$pointer_target" "$checkout_md"
      fi
    fi
  fi
fi

# The pointer checkout's HEAD must be `main`. `~/.claude/lint/*`, `~/.claude/hooks/*` and
# `~/.claude/agents/*` are symlinks into that one checkout, so its branch decides which copy
# of the rules and the guards every session on this machine runs. A branch left checked out
# there makes unreviewed work live everywhere, silently. Reported here, never fixed here: a
# branch switch is a whole-tree act and another session may be working in it.
# `.git` is a directory in a full clone and a file in a linked worktree (the pinned `<clone>-live`).
# A checkout detached at local main's commit or at origin/main's tip counts as on main (the pointer lags local
# main when a fetch moved origin/main first); detached anywhere else is off main.
if [ -n "$d" ] && [ -e "$d/.git" ]; then
  pointer_rp=$(cd "$d" 2>/dev/null && git rev-parse --abbrev-ref HEAD --git-common-dir 2>/dev/null)
  pointer_branch=${pointer_rp%%"$nl"*}
  case "$pointer_rp" in
    *"$nl"?*)
      ss_common=${pointer_rp#*"$nl"}
      ptr_store=$(cd "$d" 2>/dev/null && cd -P "$ss_common" 2>/dev/null && pwd -P)
      ;;
  esac
  if [ "$pointer_branch" = "HEAD" ]; then
    pin_head=$(cd "$d" 2>/dev/null && git rev-parse HEAD 2>/dev/null)
    main_head=$(cd "$d" 2>/dev/null && git rev-parse --verify -q refs/heads/main 2>/dev/null)
    origin_head=$(cd "$d" 2>/dev/null && git rev-parse --verify -q refs/remotes/origin/main 2>/dev/null)
    stable_head=$(cd "$d" 2>/dev/null && git rev-parse --verify -q refs/remotes/origin/stable 2>/dev/null)
    if [ -n "$pin_head" ] && { [ "$pin_head" = "$main_head" ] || [ "$pin_head" = "$origin_head" ] || [ "$pin_head" = "$stable_head" ]; }; then
      pointer_branch=main
    elif [ "${CLAUDE_SETTINGS_REF:-stable}" != main ] && [ -n "$stable_head" ] && [ -n "$pin_head" ] \
         && (cd "$d" 2>/dev/null && git merge-base --is-ancestor "$pin_head" "$stable_head" 2>/dev/null); then
      # The designed pin state is origin/stable's tip, so an older commit is a stalled pin, not an off-main checkout. A
      # settings.json the app rewrote through an older install's link is the usual cause, so the line names it.
      stable_behind=$(cd "$d" 2>/dev/null && git rev-list --count "$pin_head..$stable_head" 2>/dev/null)
      pin_dirty=""
      pin_status=$(cd "$d" 2>/dev/null && git status --porcelain --untracked-files=no 2>/dev/null)
      if printf '%s\n' "$pin_status" | grep -q ' settings.json$'; then
        # A save that only reordered keys is restored by merge/install_from_main.sh, so it is no change to name.
        pin_reorder=""
        if [ "$pin_status" = " M settings.json" ] && command -v python3 >/dev/null 2>&1 \
           && (cd "$d" 2>/dev/null && git show HEAD:settings.json 2>/dev/null | python3 -c '
import json, sys
sys.exit(0 if json.load(sys.stdin) == json.load(open(sys.argv[1])) else 1)' settings.json 2>/dev/null); then
          pin_reorder=1
        fi
        [ -n "$pin_reorder" ] \
          || pin_dirty="; its settings.json is modified (merge/install_from_main.sh saves it as settings.json.bak and moves the pin when it is the only change)"
      fi
      printf 'claude-settings: %s is behind stable by %s commits%s; global rules and hooks are stale\n' \
        "$d" "$stable_behind" "$pin_dirty"
      pointer_branch=""
    else
      pointer_branch="a detached HEAD"
    fi
  fi
  if [ -n "$pointer_branch" ] && [ "$pointer_branch" != "main" ]; then
    printf 'claude-settings: %s is on %s, not main; global rules and hooks are that branch\n' \
      "$d" "$pointer_branch"
  fi

  # Freshness check, only when the pointer clone is on main.
  #
  # main..origin/main reads the local remote-tracking ref, which is only as
  # fresh as the last fetch. A stale ref would report "0 behind" on a machine
  # that is actually behind, so we fetch first, refs only, with a short
  # background timeout. This adds a small network read at every session
  # start, and up to about 2 seconds of latency when the network is slow.
  #
  # The fetch can fail or be killed by the timeout. Either way is a read
  # that did not run, never a clean "0 behind". We capture the fetch's own
  # exit status and branch on it: 0 means it ran, anything else (a git
  # failure or the timeout's kill) means we do not know, and we say so
  # instead of staying silent, which would read as "up to date".
  #
  # CLAUDE_SETTINGS_FETCH_TIMEOUT overrides the 2 second bound, for tests.
  #
  # A clone install.sh made (claude-settings.cloudMirror) is depth 1, so a behind count across its shallow edge is
  # false, and at startup and resume install.sh refreshes it anyway. The check skips it.
  cloud_mirror=$(cd "$d" 2>/dev/null && git config --get claude-settings.cloudMirror 2>/dev/null)
  # No refresh hook runs on compact, clear or fork, and hooks/stale_install.py reinstalls on the next prompt only
  # once the mirror's followed ref has moved. So fetch that one ref at --depth 1. bounded_fetch names no depth, and
  # would pull the history into this shallow clone. A mirror with no origin/stable follows main.
  if [ "$pointer_branch" = "main" ] && [ "$cloud_mirror" = "true" ]; then
    case $source in
      compact|clear|fork)
        mirror_ref=main
        if [ "${CLAUDE_SETTINGS_REF:-stable}" != main ] && (cd "$d" 2>/dev/null && git rev-parse --verify -q refs/remotes/origin/stable >/dev/null 2>&1); then
          mirror_ref=stable
        fi
        if ! bounded_git "$d" /dev/null fetch --quiet --no-tags --depth 1 origin "+refs/heads/$mirror_ref:refs/remotes/origin/$mirror_ref" \
           && ! fetch_was_reported "$d"; then
          printf 'claude-settings: cannot check %s against origin/%s, the fetch did not run; freshness unknown\n' \
            "$d" "$mirror_ref"
          fetch_mark_reported "$d"
        fi
        ;;
    esac
  fi
  if [ "$pointer_branch" = "main" ] && [ "$cloud_mirror" != "true" ]; then
    if bounded_fetch "$d" "$ptr_store"; then
      # The pin follows origin/stable (decision merge-reinstalls-from-main); a clone with no origin/stable is
      # counted against origin/main as before. CLAUDE_SETTINGS_REF=main (the recovery) makes main the ref the pin
      # follows, so the count is against origin/main even when origin/stable exists.
      if [ "${CLAUDE_SETTINGS_REF:-stable}" != main ] && (cd "$d" 2>/dev/null && git rev-parse --verify -q refs/remotes/origin/stable >/dev/null 2>&1); then
        behind_ref=origin/stable
        behind=$(cd "$d" 2>/dev/null && git rev-list --count HEAD..origin/stable 2>/dev/null)
      else
        behind_ref=origin/main
        behind=$(cd "$d" 2>/dev/null && git rev-list --count main..origin/main 2>/dev/null)
      fi
      if [ -n "$behind" ] && [ "$behind" -gt 0 ] 2>/dev/null; then
        printf 'claude-settings: %s is %s commits behind %s; global rules and hooks are stale\n' \
          "$d" "$behind" "$behind_ref"
        ptr_behind_printed=1
      fi
    else
      if ! fetch_was_reported "$d"; then
        printf 'claude-settings: cannot check %s against origin/main, the fetch did not run; freshness unknown\n' \
          "$d"
        fetch_mark_reported "$d"
      fi
    fi
  fi
fi

# The repo's caution level, once per session: its facts and expected acts, so the session reads them and
# never infers them. lint/layout.py caution is the one home (decision repo-kind-and-caution). A read that
# cannot run is reported as unknown, never as a level. The facts are cut to a share of the stdout cap, with ss_seen on
# stdin. One python start, no file written.
if [ -n "$d" ] && [ -f "$d/lint/layout.py" ]; then
  if command -v python3 >/dev/null 2>&1; then
    caution_text=$(printf '%s' "$ss_seen" | python3 "$d/lint/layout.py" caution "$toplevel" $((ss_parts + 1)) "repo " 2>/dev/null) || caution_text=""
  else
    caution_text=""
  fi
  if [ -n "$caution_text" ]; then
    printf '%s\n' "$caution_text"
  else
    printf 'repo caution: unknown, the level could not be read\n'
  fi
fi
ss_parts=$((ss_parts - 1))

# The session's own repo: when its default branch is checked out and behind origin, say so.
# Skipped for the claude-settings clone, whose line above already covers it. Never pulls;
# the fetch never moves a local branch (it may write FETCH_HEAD and remote-tracking refs). An unknown default branch means no line.
# When the refresh read the remote and its HEAD names another branch, the local default is stale and was not fetched,
# so a count against it could read 0 behind on a stale ref: no line then.
# The pin clone (`$d`) has its own pointer line above, so this block and the base-behind block below skip it.
not_pin_clone=0
if [ -z "$d" ] || [ "$(cd "$toplevel" 2>/dev/null && pwd -P)" != "$(cd "$d" 2>/dev/null && pwd -P)" ]; then
  not_pin_clone=1
fi
if [ -n "$default_branch" ] && [ "$branch" = "$default_branch" ] \
   && { [ -z "$gm_remote_read" ] || [ "$gm_default" = "$default_branch" ]; } \
   && [ "$not_pin_clone" = 1 ]; then
  if bounded_fetch "$toplevel" "$top_store"; then
    behind=$(cd "$toplevel" 2>/dev/null && git rev-list --count "$default_branch..origin/$default_branch" 2>/dev/null)
    if [ -n "$behind" ] && [ "$behind" -gt 0 ] 2>/dev/null; then
      printf 'checkout %s: %s is %s commits behind origin/%s; pull before you read it\n' \
        "$toplevel" "$default_branch" "$behind" "$default_branch"
      dflt_behind_printed=1
    fi
  else
    if ! fetch_was_reported "$toplevel"; then
      printf 'checkout %s: cannot check %s against origin, the fetch did not run; freshness unknown\n' \
        "$toplevel" "$default_branch"
      fetch_mark_reported "$toplevel"
    fi
  fi
fi

# A checkout on any other branch, or a detached one (a lane worktree, an agent worktree): say how far its base is behind
# origin's default branch (gm_default, the remote HEAD's target the refresh read), so a read of code outside its own diff
# goes to that ref and not to this older tree. One rev-list against the refs the refresh above left; no fetch of its own. A refresh that failed or never ran prints no count, since
# a stale ref would read as fresh. The line is neutral: a lane is behind by design, and it never says pull. Advice only.
if [ -n "$gm_default" ] && [ -n "$branch" ] && [ "$branch" != "$gm_default" ] && [ "${gm_fetch_rc:-1}" -eq 0 ] 2>/dev/null \
   && [ -z "$gm_unref" ] && [ "$not_pin_clone" = 1 ]; then
  base_behind=$(cd "$toplevel" 2>/dev/null && git rev-list --count "HEAD..origin/$gm_default" 2>/dev/null)
  if [ -n "$base_behind" ] && [ "$base_behind" -gt 0 ] 2>/dev/null; then
    base_noun=commits
    [ "$base_behind" = 1 ] && base_noun=commit
    printf 'checkout %s: %s is %s %s behind origin/%s; read code outside your own diff from origin/%s (git show origin/%s:<path>)\n' \
      "$toplevel" "$branch" "$base_behind" "$base_noun" "$gm_default" "$gm_default" "$gm_default"
  fi
fi

# More than AGENT_WORKTREE_LIMIT agent worktrees (`.claude/worktrees/agent-*`, and a workflow agent's
# `wf_<run>-<n>`): one notice with the count.
# The name pattern below is a named copy (decision `copied-lists-fail`) of the names that janitor/sweep.py
# `_is_agent_worktree` and `WF_TREE_NAME_RE` take. A pointer cannot work: a shell script cannot import the
# Python pattern. `SessionStartAgentTreeNameTests.test_the_hook_counts_the_names_the_janitor_takes_as_agent_trees`
# in hooks/test_session_start.py keeps the two equal.
# Agent end and the janitor remove finished ones; this says when they
# pile up anyway. Counted with grep from the one worktree listing read above (wl_out). A failed read is
# reported as unknown, never as a count of zero.
AGENT_WORKTREE_LIMIT=50
if [ -n "$wl_out" ]; then
  if [ "$wl_ok" = 1 ]; then
    aw_count=$(grep -E -c '^worktree .*/\.claude/worktrees/(agent-[^/]*|wf_[0-9a-f]+-[0-9a-f]+-[0-9]+)$' "$wl_out" 2>/dev/null)
    if [ -n "$aw_count" ] && [ "$aw_count" -gt "$AGENT_WORKTREE_LIMIT" ] 2>/dev/null; then
      printf 'checkout %s: %s agent worktrees exist, more than %s; remove the finished ones\n' \
        "$toplevel" "$aw_count" "$AGENT_WORKTREE_LIMIT"
    fi
  else
    printf 'checkout %s: cannot list the worktrees; the agent worktree count is unknown\n' "$toplevel"
  fi
fi

# Rule page-stale: a repo whose extras name a waiting page prints one line when the page was last published
# from a version other than main's page.html. Two stamps hold main's blob sha at the publish: the
# page-built stamp roadmap/data/meta/page-built.json on origin's record branch, and the local one an allowed publish wrote
# (<git common dir>/waiting-page-built). skills/waiting-page/stale_pages.py --session-line compares them with origin/main
# of the claude-settings clone ($d): nothing when either equals main's blob, the behind line when one exists and none
# does, the freshness-unknown line when neither exists (an unread state is named, never silent), nothing when a stamp exists and
# main is unreadable. The grep is only a cheap filter on the extras file that
# lint/layout.json names; layout.waiting_page, inside the python start, decides. A hosted repo (layout.hosted_page)
# prints nothing. Cost: in a repo with a page, one python start and at most two read-only git processes, plus one `git show`
# of the page mark with a swlshiv origin only when a line is about to print; in any other repo, one grep. No fetch, no file
# written, no timer.
wp_extras="$toplevel/.claude/layout-extras.json"
if [ -f "$wp_extras" ] && grep -q '"waiting-page"' "$wp_extras" 2>/dev/null && command -v python3 >/dev/null 2>&1; then
  wp_script="$(cd "$(dirname "$0")" 2>/dev/null && pwd)/../skills/waiting-page/stale_pages.py"
  [ -f "$wp_script" ] || wp_script="$config_dir/skills/waiting-page/stale_pages.py"
  if [ -f "$wp_script" ]; then
    if [ -n "$d" ]; then
      wp_line=$(python3 "$wp_script" --session-line "$toplevel" --main-checkout "$d" 2>/dev/null)
    else
      wp_line=$(python3 "$wp_script" --session-line "$toplevel" 2>/dev/null)
    fi
    [ -n "$wp_line" ] && printf '%s\n' "$wp_line"
  fi
fi

# The owner's rulings that main has not yet taken in (the ruled store, decision ruled-store-one-home): lint/ruled_store.py
# --session-line prints one header, up to five entry lines and a command line, or nothing. It reads origin/roadmap and
# origin/main of the claude-settings clone ($d), else of this checkout, as the fetches above left them: no fetch of its
# own. Any failure is silent and never changes the exit. Cost: once per SessionStart event, one python start and two
# read-only git processes (ls-tree, cat-file --batch), plus a third cat-file when an open entry names the text it lands
# in; no file written, no timer, no process kept. The entry lines are cut to a share of the stdout cap, with ss_seen on stdin.
if command -v python3 >/dev/null 2>&1; then
  rs_script="$(cd "$(dirname "$0")" 2>/dev/null && pwd)/../lint/ruled_store.py"
  [ -f "$rs_script" ] || rs_script="$config_dir/lint/ruled_store.py"
  if [ -f "$rs_script" ]; then
    rs_repo="$toplevel"
    [ -n "$d" ] && [ -e "$d/.git" ] && rs_repo="$d"
    rs_lines=$(printf '%s' "$ss_seen" | python3 "$rs_script" --session-line "$rs_repo" $((ss_parts + 1)) 2>/dev/null)
    [ -n "$rs_lines" ] && printf '%s\n' "$rs_lines"
  fi
fi

# Local main against origin/main: `main...origin/main` counts local-only commits (ahead) on the left and
# origin-only commits (behind) on the right. Silent when either ref is absent or the two are equal. Also silent
# when a behind line for this repo's main already printed (the default-branch check, or the pointer check when
# the pointer clone and this checkout share a git common dir, which a live pin does), and on a clone install.sh
# made (claude-settings.cloudMirror), which the cloud resume refreshes.
lm_skip=""
[ -n "$dflt_behind_printed" ] && lm_skip=1
if [ -z "$lm_skip" ] && [ -n "$ptr_behind_printed" ]; then
  [ -n "$ptr_store" ] && [ "$ptr_store" = "$top_store" ] && lm_skip=1
fi
if [ -z "$lm_skip" ]; then
  lm_counts=$(cd "$toplevel" 2>/dev/null && git rev-list --left-right --count refs/heads/main...refs/remotes/origin/main 2>/dev/null)
  lm_ahead=${lm_counts%%[[:space:]]*}
  lm_behind=${lm_counts##*[[:space:]]}
  lm_mirror=""
  if [ -n "$lm_counts" ] && { [ "${lm_ahead:-0}" -gt 0 ] || [ "${lm_behind:-0}" -gt 0 ]; } 2>/dev/null; then
    lm_mirror=$(cd "$toplevel" 2>/dev/null && git config --get claude-settings.cloudMirror 2>/dev/null)
  fi
  if [ -n "$lm_counts" ] && [ "$lm_mirror" != "true" ] \
     && { [ "${lm_ahead:-0}" -gt 0 ] || [ "${lm_behind:-0}" -gt 0 ]; } 2>/dev/null; then
    lm_line="checkout $toplevel: local main is $lm_behind commit"
    [ "$lm_behind" = 1 ] || lm_line="${lm_line}s"
    lm_line="$lm_line behind origin/main"
    if [ "$lm_ahead" -gt 0 ]; then
      lm_line="$lm_line and $lm_ahead commit"
      [ "$lm_ahead" = 1 ] || lm_line="${lm_line}s"
      lm_line="$lm_line ahead"
    fi
    printf '%s\n' "$lm_line"
  fi
fi

# The SessionEnd sweep is armed. The record is
# docs/decisions/session-end-sweep-is-disarmed-until-liveness-is-proven.md. If the hook goes
# missing from the config, this notice says so. It reads the installed config, never a date
# and never a flag a person must clear, so it stops on its own the day the hook returns.
#
# Three answers, never two, the contract lint/check_unknown_reads_contract.py states. grep
# exits 0 when the hook is present, 1 when the file is readable and the hook is absent, and
# above 1 when the read itself failed. An unreadable config is reported as unknown. It is
# never folded into the armed answer, which would hide the disarm, and never into the
# disarmed answer, which would cry wolf on a machine whose config was simply unreadable.
settings_json="$config_dir/settings.json"
if [ -r "$settings_json" ]; then
  grep -q '"SessionEnd"' "$settings_json" 2>/dev/null
  sessionend_rc=$?
  if [ "$sessionend_rc" -eq 1 ]; then
    printf 'claude-settings: SessionEnd sweep is DISARMED. See docs/decisions/session-end-sweep-is-disarmed-until-liveness-is-proven.md\n'
  elif [ "$sessionend_rc" -gt 1 ]; then
    printf 'claude-settings: cannot read %s. SessionEnd sweep state unknown\n' "$settings_json"
  fi
else
  printf 'claude-settings: cannot read %s. SessionEnd sweep state unknown\n' "$settings_json"
fi

# Patch the platform's Stop-hook script ($config_dir/stop-hook-git-check.sh, written by the platform before this
# hook runs) so its unpushed-commits nudge skips a branch whose head origin/main already holds. Granted by the
# owner, page item 464 b, for this one patch (decision lanes-start-in-tool-worktrees).
# The nudge recreated a deleted branch as a copy of main. A squash-merged branch is not an ancestor of origin/main,
# so it is not skipped; this repo merges with merge commits.
# Cost: one file read per session start, one write only when patching (a temp file in the same folder, then mv),
# no process kept, no timer. A missing file is silent. A file whose anchor line is missing or doubled stays
# byte-identical, and one line says so.
stop_hook="$config_dir/stop-hook-git-check.sh"
if [ -f "$stop_hook" ] && [ -w "$stop_hook" ] && [ -w "$config_dir" ] \
  && ! grep -qF '# claude-settings: skip-merged' "$stop_hook" 2>/dev/null; then
  # SC2016: the anchor holds literal dollar signs from the platform's text.
  # shellcheck disable=SC2016
  stop_anchor='  unpushed=$(git rev-list "$upstream..HEAD" --count 2>/dev/null) || unpushed=0'
  stop_anchor_count=$(grep -cxF -- "$stop_anchor" "$stop_hook" 2>/dev/null)
  if [ "$stop_anchor_count" = 1 ]; then
    stop_block='  # claude-settings: skip-merged
  # Skip a branch whose head origin/main already holds (owner, page item 464 b, 2026-11-09 13:09 CST):
  # the nudge recreated a deleted branch as a copy of main.
  git merge-base --is-ancestor HEAD origin/main 2>/dev/null && unpushed=0'
    stop_tmp=$(mktemp "$config_dir/.stop-hook-git-check.XXXXXX" 2>/dev/null)
    if [ -n "$stop_tmp" ]; then
      # cp -p carries the mode; the redirect keeps it while the contents are replaced.
      if cp -p "$stop_hook" "$stop_tmp" 2>/dev/null \
        && STOP_ANCHOR="$stop_anchor" STOP_BLOCK="$stop_block" \
          awk '$0 == ENVIRON["STOP_ANCHOR"] { print; print ENVIRON["STOP_BLOCK"]; next } { print }' "$stop_hook" >"$stop_tmp" 2>/dev/null \
        && mv -f "$stop_tmp" "$stop_hook" 2>/dev/null; then
        :
      else
        rm -f "$stop_tmp" 2>/dev/null
      fi
    fi
  else
    printf 'claude-settings: Stop-hook patch not applied, the platform script text changed (%s)\n' "$stop_hook"
  fi
fi

exit 0
