#!/usr/bin/env python3
"""Stall watch for background Bash commands. Standard library only.

Modes:
- --hook: Before a background Bash command, wraps it so a watcher reports a stall after
  300 seconds with no new output. The job keeps running. For a background call with an agent_id
  in the payload (17 lowercase hex), it puts the agent marker ahead of the wrapper. A call from a
  worktree agent (in_agent_worktree) gets `export CLAUDE_AGENT_ID=<id>; <command>` only: no wrapper, no stall report.
- --stop: At Stop, lists each open background job whose output file did not change for
  the quiet age, and blocks a Stop while a CI wait has no check-in, or a cloud session has no live mail waiter. It
  also blocks once while the title still reads `bz` and no own agent or workflow is open, and when a title the session set breaks the form (title_status.stop_line).

Planned pause (pause_seconds, one parse for --hook and --stop): the one `sleep` that has a command after it,
  anywhere in a background command, is a known silent wait, so the quiet time starts after it. The length is
  the sum of the operands (`sleep 5m 30s` is 330 s); an operand that expands (`sleep $X`) gives 600 s. The
  hook adds the length to --quiet, and --stop adds it to the quiet age of that job. No allowance for: a
  `sleep` with nothing after it or piped into the next command; a `sleep` in a loop; `sleep` as text (quotes,
  `#` comments, heredoc bodies); two or more `sleep` commands (the guard refuses them); a fractional length;
  a `sleep` that is not first and is under 25 s (the guard's SLEEP_LIMIT; the base quiet time covers it).
  The command is read with the guard's tokenizer. This matches the one background pause that the `waiter`
  guard allows (guard_stream.waiter_verdict). Cost: one parse per background call and per open job at Stop,
  no new process, no file.

Hook: stall_watch.py --hook
  PreToolUse hook. For a Bash call with run_in_background true, it returns updatedInput only
  (no permissionDecision), with this command, run by the harness shell:

    : > LOG; : > BEAT; {
    (
    trap 'rm -f LOG BEAT' EXIT; export STALL_WATCH_BEAT=BEAT
    { <original>

    }
    ) >| LOG 2>&1 9<&- 8<&- & pid=$!; python3 stall_watch.py --watch-pid $pid --log LOG --quiet N --beat BEAT
      --log-fd 9 --beat-fd 8;
    rc=$?; [ $rc -eq 3 ] && exit 3; wait $pid; rc=$?; rm -f LOG BEAT; exit $rc
    } 9< LOG 8< BEAT

  The wrapper creates LOG and BEAT and opens both (fds 9 and 8) before the job starts; the watcher
  streams from those handles, so a job that ends at once, and removes its files, loses no output. The
  job's EXIT trap removes both files when the job ends, also after a stall (the job keeps running and
  writing until then) and for the original's `exit N`, whose code the wrapper keeps. The STALL report
  says the log is usually removed when the job ends. Limit: an original that execs or sets its own EXIT trap
  drops the trap; the wrapper's `rm -f` after `wait` still cleans up a job that never stalled.

  BEAT is stall-watch-<id>.beat next to LOG. A tool that is quiet by
  design (bin/verdict) appends its heartbeat there too, and the watcher relays it to its stdout (the
  harness output file), so a redirect in the command cannot hide it from the watcher or the Stop check.
  Each log the original names (named_logs: `> F`, `>> F`, `&> F`, `>& F`, `tee F`, `--log F`)
  is passed as `--also F`. A relative F after a `cd` or `pushd` that surely runs in the main shell is
  joined to its target. The directory can be unknown: `cd $X`, `cd -`, a cd behind `||`, `&` or `then`, a cd that ends in `&`, `|` or `||`,
  or inside `{ }`. Then the hook leaves F out of `--also` and passes `--unwatched F`. The STALL report names it.
  A list that ends in `&` runs in a background subshell, so its cd does not move the main shell.
  Cost: one append per heartbeat by the tool, and one read of BEAT on each 0.2 s loop pass in the watcher.

  Agent marker: for a background Bash call whose payload has a valid agent_id (a worktree agent's call gets
  the marker alone, as `export CLAUDE_AGENT_ID=<id>; <command>`, with no wrapper), the wrapper above gets
  `export CLAUDE_AGENT_ID=<id>` and a newline in front, so each process the job execs holds the marker
  (name: proc_env.AGENT_TAG_NAME; read by proc_env.entry_value). That export line is the one addition.
  The job's `( )` subshell is a fork, so it holds no marker; its exec'd children do. A foreground call is
  never rewritten, with or without agent_id: Claude Code checks permission rules on a hook's rewritten
  input, so a rewrite would change what the rules see. A foreground agent call is unmarked. With no or
  a malformed agent_id the output is as before. Windows is unmarked (reads as unmarked, which keeps a
  tree): a background call outside an agent worktree gets the shell-job keeper rewrite (decision windows-shell-job-keeper),
  a worktree agent's call is unchanged. Cost: no new process start, no file written; one string prepend per background
  agent Bash call, inside the hook process that already runs per Bash call.

  The original stays unquoted, as top-level shell code, so a settings deny rule still sees it.
  STALL_WATCH_QUIET overrides the default quiet time (for tests and proofs only).

Watcher: stall_watch.py --watch-pid PID --log LOG [--quiet SECS] [--beat BEAT] [--also F]...
         [--log-fd N] [--beat-fd N]
  Streams LOG to stdout (from fd N when given: the handle the wrapper opened, else by path). Any new byte, also a bare \\r, resets the timer. It streams each new byte
  of BEAT (a file that need not exist yet) to stdout too, and it resets the timer the same way. After SECS (default
  300) without new bytes, with no change to any --also log and with no CPU time advanced in any process
  under the job's shell, it prints a STALL report and exits 3. The job keeps running.
  The CPU time comes from the once-a-second `ps` that also reads the job's state, plus the CPU time of the
  children each process has already waited for, read from /proc/PID/stat (Linux; N + 1 reads for N processes
  under the job). It adds no process, timer or file. The job shell's own time does not count.
  On Linux ps gives whole seconds, so a live child under 1/SECS of a core (0.33% at 300 s) may still stall.
  --unwatched F (repeatable) names a log whose directory is unknown; the report lists it. The
  STALL line lists the job's shell and every process under it, parent first. Stopping them in that
  order ends the job, with two limits: an orphan (`(sleep N &); sleep N`) is adopted by init and
  not listed, and a TERM trap that returns respawns a loop body (SIGKILL ends it). When the job
  ends first, it exits 0.

Stop: stall_watch.py --stop
  Stop hook. Reads the Stop JSON on stdin, scans the session transcript for background shells
  (also a foreground call that its timeout moved to the background, which --hook never sees),
  and prints one {"systemMessage": ...} line that lists each open job whose output file, and each
  log its command names, has not changed for the quiet age, and whose stall crossed after the previous
  Stop (the newest stop_hook_summary record, skipping the run after a blocked Stop). A job with no
  output file is listed once, at the first Stop after its call. With no summary, all are listed. A job closes on a <task-notification> with status completed, failed,
  killed or stopped (a user message, or a queued_command attachment record), or on the result of
  a TaskStop call, 'Successfully stopped task: <id>'. A job with no output file is listed as
  unknown. A background agent (toolUseResult isAsync, status async_launched, agentId) is a job too: its
  transcript is <session dir>/<session stem>/subagents/agent-<id>.jsonl (else the launch's outputFile),
  and it closes as a shell does. It is not listed while a tool_use in the read window has no tool_result, read from
  the last 64 KB of a quiet agent's transcript, widened to hold a whole last record. Cost: one stat per
  running agent, one tail read per quiet agent. Any error prints nothing and exits 0. No posix check. With stop_hook_active
  true only the green, unqueued check speaks.
  Every Stop, a blocked one's too, first drops the main loop's one-driver holds (guard_holder.release_main,
  decision one-driver). Cost: one stat with no hold file, else the hold lock and one read. It prints nothing.
  A Stop that this hook does not block saves the session's state (hooks/session_state.py, which starts detached;
  decision session-state-ref, "Cost").
  Green, unqueued check (rule green-unqueued): a PR this session marked ready, whose watcher line reads green and names
  `merge N --confirm` (Unqueued), blocks the Stop until the session makes that call, at most twice for a PR in one
  turn, counted afresh after a new verdict. It asks only where the merge grant and the repo's merge.standingGrant allow a merge (merge_granted), and not under the owner's `override green-unqueued 2h`.
  It asks for no PR whose queue a background confirm's output file proves (Unqueued.in_queue), and for none during the
  compaction audit hold (audit_holds), which also defers the mail waiter and title asks.
  Cost: with something owed, one read of a confirm's output file (its last 64 KB) or more for each owed PR, then one git
  read of its folder and one gh read, newest first, up to the first askable one; with nothing owed, none of these.
  CI-wait check: the same Stop run reads the transcript once more, one record at a time. The newest
  ready call (`gh pr ready <N>` in Bash or PowerShell, outside quotes, heredoc bodies and `#` comments, not
  --undo; or MCP update_pull_request with draft false) opens a wait. An --undo, or draft true, closes the wait on its PR. A ready call whose tool_result is a PreToolUse hook refusal (an error that starts `PreToolUse:<tool> hook error`) opens no wait; a ready call that ran and then exited non-zero still does. A `gh` global flag before `pr`
  (`gh -R o/r pr ready 5`) is skipped. A later user or queued message with a
  `CI green|cancelled|none on <sha>` line closes it (ci_wake writes `CI none` for a head no run can start for,
  so the Stop starts no gh process); a `CI unknown` line leaves it open. A merge or close that
  names the waited PR number closes it (bin/merge N, merge N, gh pr merge N, gh pr close N in Bash or
  PowerShell, same scanner rules; MCP merge_pull_request with that pullNumber, or update_pull_request with that
  pullNumber and state closed). A merge, close or return to draft that names another repo than the wait's closes
  nothing. The ready call's PR and a
  merge's are read alike (pr_ref): the first all-digit word or the N of a /pull/N URL, with each flag and its
  value (CI_VALUE_FLAGS: -R o/r, -C /repo, --body "x", --body-file f, --subject "Fix", --comment x,
  --session lane) skipped; with no number, the first non-dash word (a branch) is the PR named. A gh pr merge or close with no
  PR word, only flags and their values, closes any open wait; so does one whose PR word is a $var, an unknown
  number. A bin/merge with no PR word, or a $var one, gives no event. A gh pr merge with --auto or
  --disable-auto closes nothing, and an MCP merge with no pullNumber closes none. A wait
  whose ready call named no number (bare gh pr ready, or a $var) closes on a merge or close of any PR. A
  `CI red` line keeps it open and voids the check-ins before it. A later send_later, create_trigger,
  CronCreate or ScheduleWakeup call covers it, unless its tool_result has is_error true. For a long-running agent, a
  CronCreate fires at the nextFireAt its result gives (checked_in). An open wait with no check-in prints
  {"decision": "block", "reason": ...} naming the PR (the systemMessage of any stale job rides in the same
  line). Rule git-ci-wait-checks-in. The block names every tool in CI_CHECKIN_TOOLS (CI_REMEDY is built from it),
  except a desktop session's: CI_REMEDY_DESKTOP names Auto-fix first, then CronCreate (recurring false), or ScheduleWakeup where
  CronCreate is not there, as the green check-in (DESKTOP_CHECKIN_TOOLS). A check-in is a bare tool name or one on the
  claude-code-remote server (checkin_tool); another MCP server's create_trigger is none.
  A covered wait needs no check-in in a local or desktop session (owner, 15:06 CST Dec 19, 2026, changing the Dec 8 ruling):
  hooks/ci_wake.py wakes the session on every verdict of a run that it watches, that of a ready call or a draft create or
  push (the wait's kind 'ready' or 'draft', or 'coveredread': a running read that replaced its own PR's draft wait). A wait is
  covered only when ci_wake really watches that head, so these are not covered: a ready, create or push call whose result is an
  error (a PostToolUse hook does not run on it), a push to a PR this session marked ready, by gh, MCP or `merge N --ready` (no
  watch starts), a ready call after such a push while the first ready watch (a background `merge N --ready`'s too) has given no verdict (it holds the PR's lock), a `merge N --ready` that failed after its mark or ran in the background, and a ready or create call that
  settings.json starts no watch for (CI_WAKE_READY, CI_WAKE_DRAFT, mcp_watched), a ready call that names its PR by a shell variable
  (variable_ready). A `merge N --ready` run in the background is read as
  not covered even so: ci_wake watches it once the PR reads ready, and the launch result cannot show that it will. A verdict that
  names a commit the transcript shows as another head is ignored; one that names a commit it never shows counts (with another
  opened PR, its green closes nothing), as does one that names a PR or no commit. The Stop prints nothing for a covered wait, and in a desktop session with no Auto-fix on it
  asks for Auto-fix instead (CI_REMEDY_DESKTOP_AUTOFIX), with no check-in needed first. The block above stays for a cloud
  session (guard_core.is_cloud), for a wait that wait[5] marks uncovered, and for a wait that a running
  read opened with no draft wait of its PR open before it (kind 'read'). A desktop session (records with "entrypoint": "claude-desktop") whose app has Auto-fix on for the
  waited PR gets the block in those cases too, for the green check-in: Auto-fix wakes on failures, conflicts and comments, and
  green comes from that check-in (CI_REMEDY_DESKTOP_WATCHED). A Stop reads the transcript, and GitHub (pr_state, one gh
  call a PR) for each wait with a PR number that it would block on, that holds an unfired check-in, or that a desktop Auto-fix
  ask would name (a wait with a check-in, a parked ready wait included, or ask_now: a covered wait with Auto-fix off). A wait is
  read in the repo the transcript shows for its PR (the call, gh's `is marked` line, or the create), else in the folder of its
  ready call (moved_to), else in the Stop's folder. With a folder that cannot be told and no repo, nothing is read and the block
  says so. A PR merged or closed by hand drops its ask, which may leave the Stop printing nothing. A block on such a PR scans
  the transcript again without it, so the next open wait is asked for. A read that fails keeps the ask and says the state is
  unknown. open_ci_wait reads as a cloud session.
  Auto-fix is on by a non-error mcp__ccd_pr__set_monitor whose input turns auto_fix on for that PR, or a non-error
  mcp__ccd_pr__get_status that reports it bound with monitor.auto_fix on, the last such call of the PR winning
  (a get_status that reports nothing bound clears them all). The PR is its repo and its number. bind_pr alone,
  auto_fix off, an errored call and another PR (or the same number in another repo) change nothing; a wait that
  names no repo matches the number in any repo.
  A desktop ready wait that holds a check-in but whose PR has no Auto-fix on blocks too, asking for Auto-fix
  (CI_REMEDY_DESKTOP_AUTOFIX; owner, 19:37 CST Dec 16, 2026): a timer does not turn Auto-fix on. So does a desktop draft
  wait that holds its own check-in (owner, 19:17 CST Dec 13, 2026), and a desktop read wait that holds one, on a ready PR too
  (a session pick, 04:12 CST Dec 20, 2026). The ask of a ready wait that a draft wait replaced comes first, unless its PR is
  merged or closed by hand: the open wait's own ask then stands. The ask stays silent when the app
  refused set_monitor for that PR as one whose repository does not match the session's folders (AUTO_FIX_REFUSAL), since the
  block could never clear. A get_status error is read as no call: the block stays. A desktop wait with no check-in that names
  a PR number whose PR got that refusal prints nothing too (owner, 10:13 CST Dec 17, 2026: "Print nothing in that case").
  A wait with no number that is not covered keeps the block.
  Second anchor: a read that shows a run of a PR this session opened still going also opens a wait (anchored at the read; a
  check-in set between its call and its result covers it), but only when no wait is open: a running read never closes or
  replaces an open wait. A read of the PR it names keeps it and its check-ins, and a read of another PR changes nothing. A
  ready wait that names no number takes the number of the PR a read ties to it: by branch for a branch wait, and for a bare
  call by the branch checked out in the folder the call and the read share (names_wait). A PR is opened by a Bash `gh pr create` whose result names a
  /pull/N URL, or an MCP create_pull_request whose result is the PR object; a failed create opens none. A `gh api` create
  goes to OpenedPRs.made alone and opens no wait. Reads (track_events,
  OpenedPRs): `gh pr checks` with a pending line, `gh api .../commits/<ref>/check-runs` and `gh run view --json` with an
  in_progress, queued or waiting status. A read ties by the PR's branch: its number (with no -R it ties only when its folder is in
  the PR's repo: a create with no -R in that folder shows that, and a folder no create showed ties nothing); its branch (--head, the MCP head, else the
  branch a `git switch` or `git checkout` result shows checked out in that folder); a bare create or checks takes the branch
  checked out in its own folder; a run view's headBranch or headSha. A sha ties only when the transcript shows it as that PR's or
  branch's head (a `gh pr view N --json headRefOid` result, a `git rev-parse origin/<branch>` result, a push result
  `old..new <branch>`), by a prefix of at least 7 characters. Lose: a sha never seen as the branch head stays untied. Closers: a
  later read of the same PR showing completed (it closes a wait a read opened, not a ready wait); a ready call (it opens its own
  wait); a merge, a close, an undo; any check-in. A push tied to no PR is a guess: it may be on a ready PR only in that
  PR's repo, or where either repo is unknown, and a check-in that names the PR and fires after the push covers it.
  Cancel line: a merge of the waited PR (bin/merge N --confirm, gh pr merge N without --auto, MCP merge_pull_request)
  in the current turn, or a PR that one `gh api` read at Stop shows merged by hand, with an unfired check-in left whose
  result gave an id or a fire time (CronCreate, ScheduleWakeup), prints one {"hookSpecificOutput": {"hookEventName":
  "Stop", "additionalContext": ...}} line that names the PR, the tool and the id, and tells the session to delete it. It
  does not block. It lists no check-in that names a PR not known merged, and none that names an open agent and no PR. A gh
  pr close, a return to draft, a bin/merge with no --confirm, a merge call that enqueued or ran in the background, and a PR
  closed by hand print none (a later merge of an enqueued or backgrounded PR prints it);
  a CronDelete of the id ends it. Cost: one more read of the transcript at Stop, zero timers, zero files kept. A
  wait left open with a PR number and a check-in not yet fired, or with a desktop Auto-fix ask, costs one `gh api` read of the
  PR's state (for an ask, a bare or branch ready wait has the number of the PR this session opened on that branch), and a ready wait that a draft wait replaced and that holds a check-in or owes its ask costs one more. A block on a PR
  with a number costs one such read, and each PR it finds merged or closed costs one more scan of the transcript and the next
  read, at each later Stop too, since nothing keeps the answer. A read has no
  total time: it stops only on a hang (decision hang-stop). It writes its answer to one unnamed temp file, and while it is
  quiet it reads the process table (bin/verdict QUIET_TICK says how often). The CI-wait check of any other Stop starts no
  process and makes no network call. Any error prints nothing.
  A shell job about to be listed is dropped when a process under it burns CPU, the watcher's rule (posix with
  lsof only). The job has no pid at Stop, so its processes are the ones that hold its output file as stdout or
  stderr. Two ps reads 1.5 s apart, only when a quiet shell job has such a process. The job shell's own time
  does not count. A listed job whose named log has an unknown directory says so: that log is not watched.
  Seams: STALL_WATCH_NOW (epoch seconds), STALL_WATCH_OUTPUT_BASE (replaces the folder of each
  output path, keeps the file name), STALL_WATCH_QUIET (the age in seconds), STALL_WATCH_LONG (the age in
  seconds, AGENT_LONG by default, at which a background agent blocks the Stop until a one-time check-in
  that names its id is set after that age; a waiting notice (AGENT_WAITING_TEXT) leaves the agent open).
  A listed job shows the `until:` note from the description of the call that started it (Bash or
  PowerShell), read by guard_stream.until_note. The guard refuses a background server with no note.

See docs/decisions/stall-watch.md.
"""
import calendar
import io
import json
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import types
import uuid

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import own_session  # the one home of the agent transcript folder
try:
    from shared_names import SHELL_TOOLS  # the one home of the shell tool names
except ImportError:  # the Stop check is a recovery control: it runs, never dies
    SHELL_TOOLS = ("Bash", "PowerShell")
try:
    import merge_options  # the one home of the merge tool's option names and no-merge modes; tiny, standard library only (merge.py is 9000 lines and is never imported here)
except ImportError:  # without it only --ready and --lane-lint read as no-merge and no flag reads as unknown: a wait may close on a check call, never stay open on a merge
    merge_options = types.SimpleNamespace(MERGE_OPTIONS=None, MERGE_CHECK_MODES=("--ready", "--lane-lint"))
try:
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:  # a hook never dies for a missing helper (it lands a moment after the hook in an install)
    _nowindow = types.SimpleNamespace(run=subprocess.run, run_text=lambda args, timeout=5: "(%s did not answer: ImportError)\n" % args[0],
                                      cpu_seconds=lambda text: 0.0, reaped_seconds=lambda pid: 0.0, cpu_advanced=lambda seen, cpu: False,
                                      proc_table=lambda timeout=5, runner=None: ({}, {}, "(ps did not answer: ImportError)"),
                                      tree_cpu=lambda table, pid, own=False, reaped=None: {}, PS_DOWN="(ps did not answer",
                                      resolve_program=lambda name, env=None: name)
try:
    from proc_env import AGENT_TAG_NAME  # the one home of the agent marker's name
except ImportError:  # without it the hook cannot mark an agent call: it leaves the call unmarked
    AGENT_TAG_NAME = None
try:
    from guard_stream import until_note  # the one parser of the `until:` note
except ImportError:  # the Stop check is a recovery control: it runs without notes, never dies
    def until_note(description) -> str:
        return ""
try:
    from guard_core import strip_heredoc_bodies  # the one heredoc walk: a body is text, not a redirect
except ImportError:  # without it a heredoc body may name a log: at worst a stall is missed there
    def strip_heredoc_bodies(cmd, shells_only=False) -> str:
        return cmd
try:
    from guard_core import REDIRECT_JOINT, redirect_width  # the one home of the redirect rule
except ImportError:  # without it a redirect reads as words: at worst a ready, merge, close or read call takes a redirect word as its PR, or `2>&1` splits it
    REDIRECT_JOINT = re.compile(r"(?!)")

    def redirect_width(tokens, at):
        return 0
try:
    from guard_core import is_cloud  # the one home of the cloud check
except ImportError:  # without it every session reads as cloud: the Stop demands the check-in as it did before the CI watcher covered a wait
    def is_cloud() -> bool:
        return True
try:
    from guard_core import resolve_command  # the one unwrapper: env, verdict, sudo and the rest carry a command, they are not it
except ImportError:  # without it a wrapped merge reads as the wrapper and closes nothing: the wait stays open, and Stop asks for a check-in the merge made needless (a false block, never a missed one)
    def resolve_command(tokens):
        return 0 if tokens else None
try:
    from shared_names import CI_CHECKIN_TOOLS, TASK_NOTIFICATION_TAG  # the one home of the notice tag and the check-in tools
    from shared_names import DESKTOP_CHECKIN_TOOLS, CHECKIN_DELETE_TOOL, CHECKIN_MOVE_TOOL, checkin_tool, sets_wake  # the one home of the desktop remedy's tool names, and of reading a call as a check-in
except ImportError:  # without the tag no notice can close a job, so Stop prints nothing; without the tools no check-in can be seen, so no CI wait or long-running agent reads as open and Stop never refuses on its own failure
    CI_CHECKIN_TOOLS = ()
    TASK_NOTIFICATION_TAG = None
    DESKTOP_CHECKIN_TOOLS = ("", "")
    CHECKIN_DELETE_TOOL = ""
    CHECKIN_MOVE_TOOL = ""

    def checkin_tool(name):
        return None

    def sets_wake(short, inp):
        return False
try:
    from shared_names import AGENT_WAITING_TEXT  # the one home of the waiting notice's text
except ImportError:  # without the text no notice says waiting: an agent's notice closes it, as before
    AGENT_WAITING_TEXT = None
try:
    from shared_names import MERGE_ENQUEUED_LINE  # the one home of the enqueue line's first sentence (merge/merge_queue.py builds QUEUED_LINE from it)
except ImportError:  # without it an enqueue reads as a merge, as before: a cancel line may list a check-in of a PR still open
    MERGE_ENQUEUED_LINE = None
try:
    from shared_names import MERGE_CLAIM_PUSHED_READ  # the claim line of a confirm that merged nothing
    CLAIM_STEP = re.compile(MERGE_CLAIM_PUSHED_READ, re.M)
except ImportError:  # without it a claim step reads as a merge, as before
    CLAIM_STEP = None
try:
    from shared_names import (GH_DEFAULT_LOGIN, GREEN_UNQUEUED_RULE, MERGE_ENQUEUED_AT_LINE, MERGED_AS_LINE,  # the green, unqueued check's names
                              MERGED_BY_QUEUE_LINE, NEXT_STEP_HEAD, NEXT_STEP_SUFFIX,
                              OWN_OUTSIDE_ORG, SETTINGS_ORG)
except ImportError:  # without them no green line reads as owing a merge, so that check says nothing
    NEXT_STEP_SUFFIX = None
# The pre-filter's bytes key: the tag's bare name, so a line with the name in any form passes.
NOTICE_KEY = (TASK_NOTIFICATION_TAG.strip("<>").encode(),) if TASK_NOTIFICATION_TAG else ()

DEFAULT_QUIET = 300
AGENT_LONG = 1800  # seconds a background agent may run before Stop demands a check-in; STALL_WATCH_LONG overrides
STALL_EXIT = 3
TAIL_LINES = 20
TOOL_TIMEOUT = 5  # seconds for each ps or lsof call, so the report cannot hang


REDIRECT_OPS = (">", ">>", ">|", "&>", "&>>", ">&")
LOG_FLAGS = ("--log",)


# Words after which a command starts. A cd after one of them may not run, so it leaves the directory unknown.
COMMAND_STARTERS = ("then", "do", "else", "elif", "if", "while", "until", "{", "!", "time")
UNREADABLE_PATH = re.compile(r"[$`*?\[]")
# Reserved words that open and close a compound command. Its body is a list of its own.
BLOCK_OPENERS = ("{", "if", "while", "until", "for", "case", "select")
BLOCK_CLOSERS = ("}", "fi", "done", "esac")


def expand_home(path):
    """path with a leading `~`, `$HOME` or `${HOME}` replaced by HOME from the environment."""
    if os.name == "nt" and os.environ.get("HOME") and (path == "~" or path.startswith("~/")):
        return os.environ["HOME"] + path[1:]  # expanduser reads USERPROFILE on Windows, but the shell's `~` is HOME
    path = os.path.expanduser(path)
    home = os.environ.get("HOME") or os.path.expanduser("~")
    for form in ("${HOME}", "$HOME"):
        if path == form or path.startswith(form + "/"):
            return home + path[len(form):]
    return path


def _shell_isabs(path):
    """True for an absolute path as the shell reads it: a leading `/` (on Windows, Python 3.13 and later call that rooted, not absolute)
    or a drive path. The paths read_named_logs places are shell text, so they join with `/` on every platform."""
    return path.startswith("/") or os.path.isabs(path)


def _cd_target(args, cwd):
    """The directory a `cd` or `pushd` leaves the shell in: `args` are the tokens after it, cwd the
    directory before it. cwd and the result are None (unknown), "" (where the shell started) or a
    path that is relative to the start. `cd -`, `pushd +N`, a target with `$` (but `$HOME`), a
    backtick or a glob, and any cd from an unknown directory leave the directory unknown."""
    rest = list(args)
    while rest and rest[0].startswith("-") and rest[0] != "-":  # options such as -P; `--` ends them
        if rest.pop(0) == "--":
            break
    target = expand_home(rest[0] if rest else "~")
    if cwd is None or target == "-" or target.startswith(("+", "~")) or UNREADABLE_PATH.search(target):
        return None
    return target if _shell_isabs(target) else posixpath.join(cwd, target) if cwd else target


class _KeepNewline(io.StringIO):
    """A command as a stream for shlex. readline stops before the newline: shlex skips a comment with
    readline, and the newline that ends the comment must stay a token that ends the command."""

    def readline(self, size=-1):
        line = super().readline()
        if line.endswith("\n"):
            self.seek(self.tell() - 1)
            line = line[:-1]
        return line


def _background_amp(tok, k):
    """True when tok[k], an `&` in a punctuation token, ends a list. `&&`, `&>`, `>&` and `|&` do not."""
    prev, nxt = tok[k - 1] if k else "", tok[k + 1] if k + 1 < len(tok) else ""
    return prev not in ("&", "|", "<", ">") and nxt not in ("&", ">")


def _continues_list(prior, before, punct):
    """True when a newline follows `&&`, `||` or `|`, so the list goes on to the next line. prior is
    the text before the newline in its token; with none, the token before it is read."""
    prior = prior.rstrip("\n")
    if not prior:
        prior = before if before and set(before) <= punct else ""
    return prior.endswith(("&&", "||", "|"))


def read_named_logs(command):
    """Return (paths, unresolved): the files a command names as its own log, and the relative ones
    whose directory the hook cannot read. See named_logs for the forms read.

    A relative path after a `cd` or `pushd` the tokenizer reads is joined to its target. An absolute
    target gives an absolute path. A relative target gives a path relative to where the shell started,
    where the watcher stands. The tokenizer reads cd, so a cd in quotes or after `#` is
    text. Only a cd that surely runs in the main shell moves the directory. That is the first command
    of a list item (after the start, `;`, a newline or `(`), or one after only cds joined by `&&`.
    These leave the directory unknown: a cd after `||`, `&`, `|`, `then`, `do`, `{` or `)`, and a cd
    after a command joined by `&&`. So do a cd that ends in `&`, `|` or `||` (also before a newline),
    a cd inside `{ }`, and `popd`.
    A `(` saves the directory and a `)` restores it. A list that ends in a lone `&` runs in a
    background subshell. Its logs resolve against its own directory, and after the `&` the directory
    is the one where that list started. A compound command (`{ }`, `if`, `while`, `for`, `case`) has
    lists of its own. Newlines are tokens. A comment stops before its newline, so that newline is a
    token too."""
    try:
        lex = shlex.shlex(_KeepNewline(strip_heredoc_bodies(command, shells_only=True)), posix=True,
                          punctuation_chars="();<>|&\n")
        lex.whitespace_split = True
        lex.whitespace = " \t\r"
        tokens = []
        while True:
            tok = lex.get_token()
            if tok is None:
                break
            tokens.append(tok)
    except Exception:
        return [], []
    punct = set(lex.punctuation_chars)
    found, cwd, saved, braces, only_cds, i = [], "", [], 0, True, 0
    list_dir, blocks = "", []  # where the current list started; the start of each enclosing list
    while i < len(tokens):
        tok, nxt = tokens[i], tokens[i + 1] if i + 1 < len(tokens) else None
        before = tokens[i - 1] if i else None
        start = i == 0 or set(before) <= punct or before in COMMAND_STARTERS
        if set(tok) <= punct:
            for k, ch in enumerate(tok):
                if ch == "(":
                    saved.append((cwd, list_dir))
                    list_dir = cwd
                elif ch == ")":
                    if saved:
                        cwd, list_dir = saved.pop()
                    else:
                        list_dir = cwd  # a case pattern ends, and its list starts
                elif ch == ";" or (ch == "\n" and not _continues_list(tok[:k], before, punct)):
                    list_dir = cwd
                elif ch == "&" and _background_amp(tok, k):
                    # The list before a lone `&` runs in a background subshell: the main shell stays.
                    if cwd is not None:
                        cwd = list_dir
                    list_dir = cwd
            if tok.endswith(REDIRECT_OPS) and nxt is not None:
                if not (tok.endswith(">&") and (nxt.isdigit() or nxt == "-")):
                    found.append((nxt, cwd))
                i += 2
                continue
            i += 1
            continue
        if start:
            if i == 0 or (set(before) <= punct and (set(";\n(") & set(before))):
                only_cds = True  # the first command of a list item
            elif before != "&&":
                only_cds = False  # after `||`, `&`, `|`, `)`, or a reserved word: it may not run
            if tok == "{":
                braces += 1
            elif tok == "}":
                braces = max(0, braces - 1)
            if tok in BLOCK_OPENERS:  # a compound command opens a list inside the current one
                blocks.append(list_dir)
                list_dir = cwd
            elif tok in BLOCK_CLOSERS and blocks:
                list_dir = blocks.pop()
            elif tok in ("then", "do", "else", "elif"):
                list_dir = cwd
        if start and tok in ("cd", "pushd", "popd"):
            j = i + 1
            while j < len(tokens) and not set(tokens[j]) <= punct:
                j += 1
            ends = tokens[j] if j < len(tokens) else ""
            if tok == "popd" or not only_cds or braces or ends == "&" or ends.startswith("|"):
                cwd = None
            else:
                cwd = _cd_target(tokens[i + 1:j], cwd)
            i = j
            continue
        if start and tok not in COMMAND_STARTERS and tok != "}":
            only_cds = False  # a command other than cd: a later cd after `&&` may not run
        if os.path.basename(tok) == "tee" and start:
            j = i + 1
            while j < len(tokens) and not set(tokens[j]) <= punct:
                if not tokens[j].startswith("-"):
                    found.append((tokens[j], cwd))
                j += 1
            i = j
            continue
        if tok in LOG_FLAGS and nxt is not None:
            found.append((nxt, cwd))
        elif tok.startswith(tuple(f + "=" for f in LOG_FLAGS)):
            found.append((tok.split("=", 1)[1], cwd))
        i += 1
    keep, unresolved = [], []
    for path, where in found:
        path = expand_home(path)
        if not path or UNREADABLE_PATH.search(path) or path.startswith("/dev/"):
            continue
        if not _shell_isabs(path):
            if where is None:
                if path not in unresolved:
                    unresolved.append(path)
                continue
            path = posixpath.join(where, path) if where else path
        if path not in keep:
            keep.append(path)
    return keep, unresolved


def named_logs(command):
    """The files a command names as its own log: the target of `> F`, `>> F`, `&> F` or `>& F` (any
    descriptor), each file argument of `tee`, and the value of `--log F` or `--log=F`. shlex reads
    the command, so a path inside quotes or after `#` is text. A heredoc body is dropped first. A
    target with `$`, a backtick or a glob, a descriptor (`>&2`) and a /dev/ path are left out. A
    command shlex cannot read names none. A relative path stays as written unless a `cd` comes
    before it (read_named_logs), which resolves it; one whose directory is unknown is left out."""
    return read_named_logs(command)[0]


def log_marks(paths, base=None):
    """{path: (size, mtime) or None} for each named log; a relative path joins base when given."""
    marks = {}
    for path in paths:
        real = os.path.join(base, path) if base else path
        try:
            st = os.stat(real)
            marks[path] = (st.st_size, st.st_mtime)
        except (OSError, ValueError):
            marks[path] = None
    return marks


def _run(args, timeout=TOOL_TIMEOUT):
    return _nowindow.run_text(args, timeout)


_REAL_RUN = _run


class JobState(str):
    """The ps state of the job. `cpu` is {pid: CPU seconds} for every process under the job's shell,
    or None when ps gave no table (a read that could not run)."""
    cpu = None


# The CPU read lives in hooks/_nowindow.py (bin/verdict reads it too); the names stay here, so a patch of this module's _run or reaped_seconds still lands.
PS_DOWN = _nowindow.PS_DOWN
cpu_seconds = _nowindow.cpu_seconds
reaped_seconds = _nowindow.reaped_seconds
cpu_advanced = _nowindow.cpu_advanced


def proc_table(timeout=TOOL_TIMEOUT):
    """(rows, kids, note) from one ps call, read through this module's _run. A patched _run is a test's seam and keeps the ps path.
    With the real _run on Windows no runner is passed, so _nowindow.proc_table reads the native table: the ps on a Windows PATH
    (Git's) lists only its own shell's processes, so a native job is never in its table and reads as ended."""
    return _nowindow.proc_table(timeout, None if _run is _REAL_RUN else _run)


def tree_cpu(table, pid):
    """{pid: CPU seconds} for every process under pid in a proc_table, pid's own time left out (see _nowindow.tree_cpu):
    at Stop the root is the job's shell; in a hook-wrapped job its subshell is under it and counts, so a builtin spin reads busy and Stop
    does not list the job; the watcher reports it. Reads reaped time through this module's reaped_seconds."""
    return _nowindow.tree_cpu(table, pid, reaped=lambda p: reaped_seconds(p))


def job_state(pid):
    """Return the ps state of pid, or '' when it is gone. A Z state is an ended job whose
    parent shell has not yet waited for it. The answer's `cpu` holds the CPU seconds of each process
    under it, from the same one ps call (the watcher reads CPU time as a sign of life)."""
    table = proc_table()
    if table[2]:  # unreadable is not ended
        return JobState(table[2])
    if str(pid) not in table[0]:
        return JobState("")
    state = JobState(table[0][str(pid)][2])
    state.cpu = tree_cpu(table, pid)
    return state


CPU_SAMPLE = 1.5  # seconds between the two ps reads at Stop: whole-second CPU time must tick in between


def busy_outputs(paths):
    """The output files in paths whose job has CPU time advancing in a process under it, the Stop-side
    form of the watcher's CPU-time-as-life rule. posix with lsof only: else none. A job's processes are
    found by the output file they hold as stdout or stderr (the job has no pid at Stop); the files are
    the ones about to be listed. Two ps reads CPU_SAMPLE apart, and only when some process holds a file.
    The check has no total time (decision hang-stop). lsof stops on the hook's silence window. Each ps keeps
    TOOL_TIMEOUT, because the hang stop itself reads ps, and the first ps with no answer ends the check. A check
    that ends early returns none, so every job is listed."""
    if os.name != "posix" or not paths or not shutil.which("lsof"):
        return set()
    names = {os.path.realpath(p): p for p in paths}
    holders, pid, fd = {}, None, None
    try:
        import git_reads  # the one home of the silence window
        listed = _nowindow.run(["lsof", "-nP", "-F", "pfn", "--"] + list(names), capture_output=True, text=True,
                               errors="replace", hang=git_reads.silence_window()).stdout
    except Exception:
        return set()
    for line in listed.splitlines():
        if line.startswith("p"):
            pid, fd = line[1:], None
        elif line.startswith("f"):
            fd = line[1:]
        elif line.startswith("n") and fd in ("1", "2") and line[1:] in names:
            holders.setdefault(line[1:], set()).add(pid)
    if not holders:
        return set()
    before = proc_table()
    if before[2]:
        return set()
    time.sleep(CPU_SAMPLE)
    after = proc_table()
    if after[2]:
        return set()
    busy = set()
    for name, pids in holders.items():
        for root in (p for p in pids if p in after[0] and after[0][p][1] not in pids):
            if cpu_advanced(tree_cpu(before, root), tree_cpu(after, root)):
                busy.add(names[name])
    return busy


def ended_state(state):
    return state == "" or state.startswith("Z")


def job_tree(pid):
    """Return rows [pid, state, elapsed, command] for the job's shell and every process under it,
    parent first. The job's pid is the one `&` gave the shell. Stopping the rows in order ends the
    job: a parent dies before it can start another child."""
    rows, kids = {}, {}
    for line in _run(["ps", "-axo", "pid=,ppid=,stat=,etime=,command="]).splitlines():
        p = line.split(None, 4)
        if len(p) >= 4:
            rows[p[0]] = p
            kids.setdefault(p[1], []).append(p[0])
    found, stack = [], [str(pid)]
    while stack:
        cur = stack.pop()
        if cur in rows:
            p = rows[cur]
            found.append([p[0], p[2], p[3], p[4] if len(p) > 4 else ""])
            stack.extend(kids.get(cur, [])[::-1])
    return found


# A GitHub token in any form gh issues. The report quotes process command lines and output, which can hold one.
TOKEN_SHAPE = re.compile(r"(gh[pousr]_|github_pat_)[A-Za-z0-9_.-]+")


def mask_tokens(text):
    """`text` with each GitHub token cut to its prefix and `***`."""
    return TOKEN_SHAPE.sub(r"\1***", text)


def report(pid, quiet, log, also=(), beat=None, logf=None, beatf=None, unwatched=()):
    """Print the STALL report. logf and beatf are the handles the watcher holds (the job removes the
    files by path when it ends, so the tail reads the handle, never the path)."""
    rows = job_tree(pid)
    pids = ",".join(r[0] for r in rows) or str(pid)
    lines = ["STALL: no output for %ss; pid=%s is still running" % (quiet, pids),
             "The job was not stopped, and the session cannot stop it: the job is not its child.",
             "Diagnose it from this report. To stop the job, ask the owner to stop pid=%s, in order."
             % pids,
             "To wait on the job without a loop, run `~/.claude/bin/wait-pid %s` (it never stops the job)."
             % pid,
             "A long wait runs with run_in_background: Bash's default foreground timeout is 120 s.",
             "Processes (pid state elapsed command):"]
    lines += ["  " + " ".join(r) for r in rows] or ["  (none found)"]
    if shutil.which("lsof"):
        locks = [l for l in _run(["lsof", "-nP", "-p", pids]).splitlines() if "lock" in l.lower()]
        lines += ["Open files with 'lock' in the path:"] + ["  " + l for l in locks or ["(none)"]]
        net = _run(["lsof", "-nP", "-i", "-a", "-p", pids]).splitlines()
        lines += ["Network connections:"] + ["  " + l for l in net or ["(none)"]]
    else:
        lines.append("lsof is not installed: open files and connections not listed.")
    try:
        if logf is not None:
            logf.seek(0)
            raw = logf.read()
        else:
            with open(log, "rb") as f:
                raw = f.read()
        tail = raw.decode("utf-8", "replace").replace("\r", "\n").splitlines()[-TAIL_LINES:]
    except (OSError, ValueError):
        tail = []
    lines += ["Last %d output lines:" % TAIL_LINES] + ["  " + l for l in tail or ["(no output)"]]
    lines.append("Log: %s (usually removed when the job ends)" % log)
    lines += ["Named log, no growth either: " + os.path.abspath(p) for p in also]
    lines += ["Named log not watched (a `cd` makes its directory unknown, so it may have grown): " + p
              for p in unwatched]
    try:  # the wrapper creates the beat file empty: a heartbeat is a non-empty one
        beat_used = os.fstat(beatf.fileno()).st_size > 0 if beatf is not None else bool(beat and os.path.exists(beat))
    except (OSError, ValueError):
        beat_used = False
    if beat_used:
        lines.append("Beat file (verdict heartbeat), no growth: " + os.path.abspath(beat))
    sys.stdout.write(mask_tokens("\n".join(lines)) + "\n")
    sys.stdout.flush()


def held(fd):
    """A read handle on an fd the wrapper opened before the job started, or None when fd is not
    given or not open (the watcher then opens the path, as a direct run does)."""
    try:
        return os.fdopen(int(fd), "rb") if fd is not None else None
    except (OSError, ValueError):
        return None


def watch(pid, log, quiet, also=(), beat=None, log_fd=None, beat_fd=None, unwatched=()):
    """Stream LOG and BEAT; report a stall after quiet seconds with no new byte on either and no
    change to any named log (named_logs). The named logs cost one stat each a second, in this loop.
    BEAT is where a quiet-by-design tool (bin/verdict) appends its heartbeat; it may not exist at
    start, so it is opened at the first check that finds it. The wrapper creates both files and opens
    both before the job starts, and the job removes them when it ends; log_fd and beat_fd are those
    handles, so a job that ends at once loses no output."""
    last = time.monotonic()
    marks = log_marks(also)
    next_check = 0.0
    recheck = False
    seen_cpu = {}
    waited = 0
    lf, bf = held(log_fd), held(beat_fd)
    while lf is None and not os.path.exists(log):  # the shell creates it a moment before this runs
        waited += 1
        if waited % 10 == 0 and ended_state(job_state(pid)):  # a dead job with no log: stop
            return 0
        time.sleep(0.05)
    with (lf if lf is not None else open(log, "rb")) as f:
        while True:
            now = time.monotonic()
            ended = checked = False
            if now >= next_check or recheck:  # one ps a second, not one per read
                checked, recheck = True, False
                state = job_state(pid)
                ended = ended_state(state)
                next_check = now + 1.0
                cpu = getattr(state, "cpu", None)
                if cpu is not None:  # CPU time that advanced in the job or a process under it is life
                    if cpu_advanced(seen_cpu, cpu):
                        last = time.monotonic()
                    seen_cpu = cpu
                if also:
                    seen = log_marks(also)
                    if seen != marks:  # the job still writes to a log it named
                        marks, last = seen, time.monotonic()
                if beat and bf is None:
                    try:
                        bf = open(beat, "rb")
                    except OSError:
                        pass
            data = f.read()  # read after the state check, so the last output is not lost
            if bf is not None:
                data += bf.read()
            if data:
                sys.stdout.buffer.write(data)
                sys.stdout.buffer.flush()
                last = time.monotonic()
            if ended:
                if bf is not None:
                    bf.close()
                return 0
            if time.monotonic() - last >= quiet:
                if not checked:  # the last sample may be a second old: sample again, then decide
                    recheck = True
                    continue
                report(pid, quiet, log, also, beat, f, bf, unwatched)
                if bf is not None:
                    bf.close()
                return STALL_EXIT
            time.sleep(0.2)


def eof_backslash_literal():
    """True when /bin/sh keeps a backslash at end of input (dash, bash 5). Bash 3.2 drops it. Windows is always True: its shell is
    Git Bash, bash 5, and the answer needs no child."""
    if os.name != "posix":
        return True
    try:
        return _nowindow.run(["/bin/sh", "-c", "printf %s \\"], capture_output=True, text=True,
                              timeout=TOOL_TIMEOUT).stdout == "\\"
    except Exception:
        return False


AGENT_ID = re.compile(r"[0-9a-f]{17}")  # an agent_id as the payload carries it


def agent_export(call):
    """The agent marker line, `export CLAUDE_AGENT_ID=<id>` and a newline, for a call whose payload has a valid
    agent_id, else ""."""
    agent_id = call.get("agent_id")
    if AGENT_TAG_NAME and isinstance(agent_id, str) and AGENT_ID.fullmatch(agent_id):
        return "export %s=%s\n" % (AGENT_TAG_NAME, agent_id)
    return ""


def in_agent_worktree(call):
    """True for a call from an isolated worktree agent: the payload has an agent_id and its cwd is the folder
    `.claude/worktrees/agent-<agent_id>` or below it. A path check only, no file read or written: this runs on
    every background Bash call. The harness refuses a wrapped background call there, so it gets the marker only
    (decision `stall-watch`)."""
    agent_id, cwd = call.get("agent_id"), call.get("cwd")
    if not (isinstance(agent_id, str) and agent_id and isinstance(cwd, str) and cwd):
        return False
    parts = os.path.normpath(cwd).split(os.sep)
    wanted = [".claude", "worktrees", "agent-" + agent_id]
    return any(parts[i:i + 3] == wanted for i in range(len(parts) - 2))


UNREADABLE_PAUSE = 600  # seconds given to a pause whose length the text does not give (`sleep $X`)
PAUSE_UNIT = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}
PAUSE_OPERAND = re.compile(r"\d+[smhd]?")  # a whole number: a planned wait is one, `sleep 0.5; cmd` is a short gap


def pause_seconds(command):
    """Seconds of the planned wait in a background command: the one place the hook and `--stop` read it from.
    The pause is the one `sleep` that has a command after it (not a pipe, which runs beside it), anywhere in
    the command: the guard allows one such pause (guard_stream.waiter_verdict). It is silent by design, so the
    quiet time starts after it. The length is the sum of the operands (`sleep 5m 30s` is 330 s); an operand
    that expands (`sleep $X`) makes it UNREADABLE_PAUSE. Returns 0 for no pause:
    - a `sleep` with nothing after it, in a loop (a poll, not a wait), or written as text (quotes, `#`
      comments, heredoc bodies: the guard's tokenizer reads them as text);
    - two or more `sleep` commands, which the guard refuses;
    - a fractional length, a short gap that the base quiet time covers;
    - a `sleep` that is not first and is under SLEEP_LIMIT, the guard's short-sleep bound: the base quiet
      time covers it too. A first `sleep` of any length is a pause.
    A command the tokenizer cannot read gives 0, the base quiet time."""
    try:
        from guard_core import basename, resolve_command, segment_tokens, split_segments, strip_heredoc_bodies
        from guard_stream import LOOP_WORDS, SLEEP_LIMIT
        ends = []
        rows = [segment_tokens(seg) for seg in split_segments(strip_heredoc_bodies(command), ends)]
    except Exception:  # a failed read leaves the base quiet time, the safe side
        return 0
    live = [(row, end) for row, end in zip(rows, ends) if row]
    if any(re.match(r"[\w%-]*", row[0]).group().lower() in LOOP_WORDS for row, _ in live):
        return 0
    found = []  # (position in live, index of the command word) of each `sleep`
    for at, (row, _) in enumerate(live):
        index = resolve_command(row)
        if index is not None and basename(row[index]).lower() == "sleep":
            found.append((at, index))
    if len(found) != 1:
        return 0
    at, index = found[0]
    row, end = live[at]
    if at == len(live) - 1 or end == "|":
        return 0  # nothing runs after it, or the pipe's next command runs beside it
    seconds, unreadable = 0.0, False
    for word in row[index + 1:]:
        if "$" in word or "`" in word:
            unreadable = True
        elif PAUSE_OPERAND.fullmatch(word):
            seconds += float(word.rstrip("smhd")) * PAUSE_UNIT[word[-1] if word[-1] in "smhd" else ""]
        elif re.fullmatch(r"\d+(\.\d+)?[smhd]?", word):
            return 0
        else:
            break  # a redirect, `&` or a flag: the operands end here
    if unreadable:
        return UNREADABLE_PAUSE
    return seconds if at == 0 or seconds >= SLEEP_LIMIT else 0


SHELL_JOB_READY_WAIT = 10  # time-pinned-ok: a start handshake, not a limit on the command (decision hang-stop R2); a miss falls through to the original unchanged


def shell_job_command(original):
    """The Windows rewrite of a background call (decision windows-shell-job-keeper). The shell starts the keeper (_nowindow --shell-job) as a coprocess:
    the keeper puts this shell in a job, then answers `ready` on its stdout. The original runs after that, in a subshell, as top-level
    shell code, so a settings deny rule still sees it. When it ends on its own the shell writes `release` to the keeper's stdin, so the
    keeper kills nothing; a shell ended from outside never writes it, and the keeper ends the job with the shell's children. If the
    keeper cannot start or does not answer, the original runs unchanged and keeps its return code. The start handshake is a
    bounded read, the one wait: a hang guard, and a miss leaves that call without the kill guarantee. Stderr of the handshake and the
    release is dropped: a keeper failure must not show in the output.
    The keeper runs under the hook's own interpreter (sys.executable), as the posix wrapper does: a bare `python` can be the Store alias
    that exits at once, which leaves the call unkept with no sign. The original's subshell keeps the coproc's two fds open. Closing them
    there would need an `eval` of the fd numbers behind a guard (a failed coproc leaves COPROC unset, and an unguarded `exec <&-` would
    close the call's own stdin), run ahead of every original. Nothing reads them: the keeper waits on the shell, not on end of its
    stdin, so an open copy in a child delays nothing and ends nothing. The close would cost a risk on each call for no outcome."""
    if (len(original) - len(original.rstrip("\\"))) % 2 and eof_backslash_literal():
        original += "\\"
    keeper = os.path.join(os.path.dirname(os.path.realpath(__file__)), "_nowindow.py").replace("\\", "/")
    return (
        "{ coproc " + shlex.quote(sys.executable) + " " + shlex.quote(keeper) + ' --shell-job "$(cat /proc/$$/winpid)"; IFS= read -r -t %d -u "${COPROC[0]}" _; } 2>/dev/null\n'
        % SHELL_JOB_READY_WAIT
        + "(\n" + original + "\n\n)\nrc=$?; { trap '' PIPE; echo release >&\"${COPROC[1]}\"; } 2>/dev/null; exit $rc"
    )


def hook():
    # A background call on Windows gets the shell-job keeper (shell_job_command); the stall watch below is posix only, as it
    # needs `&`, `$!`, `wait` and `ps`. A Windows call from a worktree agent is left unchanged and unmarked, because the harness
    # refuses a wrapped call there on posix; on Windows that refusal is unmeasured (decision windows-shell-job-keeper).
    # A process that reads unmarked keeps its tree (fail-safe).
    try:
        call = json.load(sys.stdin)
        inp = call["tool_input"]
        if call.get("tool_name") != "Bash":   # bash-only: the wrapper is bash syntax
            return 0
        original = inp["command"]
        if inp.get("run_in_background") is not True:
            return 0  # a foreground call is never rewritten: permission rules would see the rewrite
        if os.name != "posix":
            if not in_agent_worktree(call):
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": dict(
                    inp, command=shell_job_command(original))}}))
            return 0
        if in_agent_worktree(call):
            # The harness refuses a wrapped background call from a worktree agent, so it gets the marker only: no
            # wrapper, log, beat file or watcher. The id is checked by the same pattern as the full wrapper.
            line = agent_export(call)
            if line:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": dict(
                    inp, command=line.rstrip("\n") + "; " + original)}}))
            return 0
        prefix = agent_export(call)
    except Exception:
        return 0
    quiet = os.environ.get("STALL_WATCH_QUIET") or str(DEFAULT_QUIET)
    pause = pause_seconds(original)
    if pause:
        quiet = "%g" % (pause + float(quiet))
    logs, unresolved = read_named_logs(original)  # a relative log in an unknown directory is not watched
    base = os.path.join(os.path.realpath(tempfile.gettempdir()), "stall-watch-%s" % uuid.uuid4().hex)
    log, beat = base + ".log", base + ".beat"  # the job makes the beat file, if a tool writes to it
    q = shlex.quote
    # An odd run of trailing backslashes ends in a line continuation. Bare, a shell that keeps the
    # backslash at end of input runs it as a literal; the rewrite's `}` line would swallow it. So
    # there, double the last one. The blank line before `}` stops the join in shells that drop it.
    if (len(original) - len(original.rstrip("\\"))) % 2 and eof_backslash_literal():
        original += "\\"
    # The wrapper creates LOG and BEAT and opens both (fds 9 and 8) before the job starts. The watcher
    # inherits the handles, so the job may remove the files by path the moment it ends and no output
    # is lost. The job closes both fds, so the original may use them. An EXIT trap in the job removes
    # the files when it ends, also after the watcher gave up on a stall, and for the original's `exit N`.
    # Limit: an original that execs, or sets its own EXIT trap, drops that trap; the wrapper's own
    # `rm -f` after `wait` still cleans up a job that never stalled.
    # The job group is `( )`: bash 3.2 (macOS /bin/sh) runs an EXIT trap only in a `( )` subshell.
    cleanup = "rm -f " + q(log) + " " + q(beat)
    wrapped = (
        ": > " + q(log) + "; : > " + q(beat) + "; {\n(\ntrap " + q(cleanup) + " EXIT; export STALL_WATCH_BEAT=" + q(beat)
        + "\n{ " + original + "\n\n}\n) >| " + q(log) + " 2>&1 9<&- 8<&- & pid=$!; "
        + " ".join(q(a) for a in [sys.executable, os.path.abspath(__file__)])
        + " --watch-pid $pid --log " + q(log) + " --quiet " + q(quiet) + " --beat " + q(beat)
        + " --log-fd 9 --beat-fd 8"
        + "".join(" --also " + q(p) for p in logs)
        + "".join(" --unwatched " + q(p) for p in unresolved)
        + "; rc=$?; "
        + "[ $rc -eq 3 ] && exit 3; wait $pid; rc=$?; " + cleanup + "; exit $rc\n} 9< "
        + q(log) + " 8< " + q(beat)
    )
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "updatedInput": dict(inp, command=prefix + wrapped)}}))
    return 0


TASK_ID = re.compile(r"<task-id>(.*?)</task-id>", re.S)
TASK_STATUS = re.compile(r"<status>(.*?)</status>", re.S)
NOTICE_CALL = re.compile(r"<tool-use-id>(.*?)</tool-use-id>", re.S)  # the tool call that started the job a notice ends
RESULT_PATH = re.compile(r"Output is being written to: (.*?\.output)", re.S)
NOTICE_OUTPUT = re.compile(r"<output-file>(.*?)</output-file>", re.S)  # the output file a notice names; the merge guard matches it to RESULT_PATH's path
STOPPED = re.compile(r"\s*Successfully stopped task: (\S+)")
RESTART_TASK = re.compile(r"\(task (\w+)\)")  # how a restart notice names each task it stopped
RESTART_REMINDER = "are now stopped"  # the text before the list of tasks a container restart stopped
# The bytes of a line that may end a background job: a TaskStop result, a restart's list and a job notice.
STOP_KEYS = (b"Successfully stopped", RESTART_REMINDER.encode(), b"<status>")
TERMINAL = ("completed", "failed", "killed", "stopped")
SUMMARY_OPEN, SUMMARY_CLOSE = "<summary>", "</summary>"
# What follows a notice's own closing summary tag: the note, the result, or the end of the notice.
SUMMARY_FOLLOWERS = ("<note>", "<result>") + (("</" + TASK_NOTIFICATION_TAG[1:],) if TASK_NOTIFICATION_TAG else ())


def text_of(content):
    """The text of a message content: a string, or the text and tool_result strings of a list."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts = [b.get("text") or b.get("content") for b in content if isinstance(b, dict)]
    return "\n".join(p for p in parts if isinstance(p, str))


ISO_Z = re.compile(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.(\d+))?Z$")


def parse_time(text):
    """Epoch seconds of an ISO timestamp ending in Z, or None. Not fromisoformat: before Python 3.11
    it rejects the Z."""
    m = ISO_Z.match(text) if isinstance(text, str) else None
    if not m:
        return None
    try:
        whole = calendar.timegm(tuple(int(g) for g in m.groups()[:6]) + (0, 0, 0))
    except (ValueError, OverflowError):
        return None
    return whole + (float("0." + m.group(7)) if m.group(7) else 0.0)


def scan_jobs(transcript, keep_waiting=False, extra=None, prs=None, tasks=False, flows=None):
    """Return ({job id: (output path or None, until note or '', (named logs, cwd, unresolved logs),
    start time or None, is an agent, seconds of its planned pause)}, previous Stop time or None) for every job with no terminal task notice and no TaskStop
    result, unless an agent was resumed after that close (a user record whose toolUseResult.resumedAgentId names it):
    a resume reopens it, and its start time is then its latest resume. A job is a shell (toolUseResult backgroundTaskId) or a background agent (toolUseResult
    isAsync true, status async_launched, agentId; its path is the launch's outputFile). The
    note and the named logs come from the call that started the job, matched by tool_use_id. The
    previous Stop is the timestamp of the newest stop_hook_summary record the harness wrote after a
    Stop run that this check ran in (see below); None when there is none or its timestamp is unreadable.
    A Stop that a hook blocked is followed by a run with stop_hook_active true, where stop() prints
    nothing: the summary of that run lists nothing, so it is not a Stop.
    keep_waiting (the Stop check and clean_forward) changes two things. A completed notice whose summary ends with the waiting text
    (AGENT_WAITING_TEXT) does not close its agent. Each job's tuple then ends with three more items: the
    agent's description, the check-in calls of the session as (time, input text, fire time) triples (read by
    ci_events, the one reader of check-ins; a check-in whose result was an error is not in it; the fire time is the
    epoch seconds a CronCreate's result gave, else None), and whether the agent
    is waiting. A resume newer than the agent's latest waiting notice clears that flag: the agent is awake again. The default call reads none of this, so a long call's scan costs what it did.
    extra (a dict, filled in place) is what job_running reads: extra["commands"] maps each returned job id to the
    command of its starting call (None for an agent, or when the call is not found), and extra["newest"] is the
    newest timestamp of any record in the file (None when none reads), so an age is measured against the transcript,
    never the wall clock. It adds one pattern search per line, only for a caller that passes it.
    extra["closed"] is the ids that a notice or a TaskStop closed and no later resume reopened, launched here or not.
    prs (an OpenedPRs, filled in place) takes the PRs the session opened from the same pass (OpenedPRs.take). It is no
    part of extra, so its caller pays no timestamp search.
    tasks (True for clean_forward only) also counts a Monitor (toolUseResult taskId, timeoutMs and persistent) and an
    open local workflow as jobs. Neither has an output path. It also counts a resumed agent whose launch is no job
    here, such as one that first ran in the foreground, from its latest resume and with no output path.
    flows (a set, filled in place) takes the ids of the open local workflows (toolUseResult taskType local_workflow,
    taskId), which are no jobs of this dict unless tasks is True."""
    workflows = set()
    jobs, done, stops, notes, job_call, logs, began, agents = {}, {}, set(), {}, {}, {}, {}, set()
    cmds, newest = {}, None
    pauses, descs, waits, checkins = {}, {}, {}, {}  # waits: id -> record number of its latest waiting notice
    crons = set()  # the call ids of the CronCreate check-ins: only their result's fire time is read
    resumed, order = {}, 0  # resumed: id -> (record number, time) of its latest resume; done: id -> record number of its latest close

    def close(text):
        for tid in closed_by_notice(text, keep_waiting):
            done[tid] = order
        if keep_waiting:
            for tid in waiting_ids(text):
                waits[tid] = order
    prev_stop, blocked = None, False
    with open(transcript, "rb") as f:
        for line in f:
            if extra is not None:
                found = TIME_KEY.search(line)
                seen = parse_time(found.group(1).decode("ascii", "replace")) if found else None
                if seen is not None and (newest is None or seen > newest):
                    newest = seen
            if not any(k in line for k in (b"backgroundTaskId", b"TaskStop", b"Successfully stopped", b"until:", b"tool_use", b"stop_hook_summary", b"async_launched", b"resumedAgentId", RESTART_REMINDER.encode()) + NOTICE_KEY) and not (tasks and b"taskId" in line):
                continue
            order += 1
            try:
                rec = json.loads(line)
                kind = rec.get("type")
                when = parse_time(rec.get("timestamp"))
                if kind == "system":
                    if rec.get("subtype") == "stop_hook_summary":
                        if not blocked:  # the run after a blocked Stop had stop_hook_active: it listed nothing
                            prev_stop = when
                        blocked = bool(rec.get("hookErrors")) or rec.get("preventedContinuation") is True
                    continue
                if kind == "queue-operation":  # a queued notice that the transcript holds only as an enqueue record
                    queued = rec.get("content")
                    if rec.get("operation") == "enqueue" and isinstance(queued, str):
                        close(queued)
                    continue
                if kind == "attachment":  # a completion notice that arrives as a queued command
                    att = rec.get("attachment")
                    notice = att.get("prompt") if isinstance(att, dict) else None
                    if isinstance(notice, str):
                        close(notice)
                    continue
                content = rec["message"]["content"]
                text = text_of(content)
            except Exception:  # a bad or half-written line is skipped
                continue
            if prs is not None:
                try:
                    prs.take(rec, line)
                except Exception:  # a record ci_events cannot read holds no create
                    pass
            tur = rec.get("toolUseResult")
            jid = None
            if kind == "user" and isinstance(tur, dict) and isinstance(tur.get("resumedAgentId"), str):
                resumed[tur["resumedAgentId"]] = (order, when)  # a resume reopens an agent that a notice or a TaskStop closed
            if (isinstance(tur, dict) and tur.get("taskType") == "local_workflow" and tur.get("status") == "async_launched"
                    and isinstance(tur.get("taskId"), str)):
                workflows.add(tur["taskId"])
            if isinstance(tur, dict) and isinstance(tur.get("backgroundTaskId"), str):
                jid = tur["backgroundTaskId"]
                m = RESULT_PATH.search(text)
                jobs.setdefault(jid, m.group(1) if m else None)
            elif (isinstance(tur, dict) and tur.get("isAsync") is True and tur.get("status") == "async_launched"
                  and isinstance(tur.get("agentId"), str)):
                jid = tur["agentId"]
                out = tur.get("outputFile")
                jobs.setdefault(jid, out if isinstance(out, str) else None)
                agents.add(jid)
                if keep_waiting and isinstance(tur.get("description"), str):
                    descs.setdefault(jid, tur["description"])
            elif (tasks and isinstance(tur, dict) and isinstance(tur.get("taskId"), str)
                  and (tur["taskId"] in workflows or ("timeoutMs" in tur and "persistent" in tur))):
                jid = tur["taskId"]
                jobs.setdefault(jid, None)
            if jid is not None:
                began.setdefault(jid, when)
                if isinstance(content, list):
                    job_call.setdefault(jid, next(
                        (b.get("tool_use_id") for b in content if isinstance(b, dict)
                         and b.get("type") == "tool_result"), None))
            elif kind == "assistant" and isinstance(content, list):
                for b in content:  # a Bash or PowerShell call: its description may hold the note
                    if isinstance(b, dict) and b.get("type") == "tool_use" and isinstance(b.get("input"), dict):
                        notes[b.get("id")] = until_note(b["input"].get("description"))
                        cmd = b["input"].get("command")
                        if isinstance(cmd, str):
                            cwd = rec.get("cwd")
                            named, unresolved = read_named_logs(cmd)
                            pauses[b.get("id")] = pause_seconds(cmd)
                            cmds[b.get("id")] = cmd
                            logs[b.get("id")] = (named, cwd if isinstance(cwd, str) else None, unresolved)
                stops.update(b["id"] for b in content if isinstance(b, dict)
                             and b.get("type") == "tool_use" and b.get("name") == "TaskStop"
                             and isinstance(b.get("id"), str))
            elif kind == "user":
                close(text)
                if isinstance(content, list):  # only the result of a TaskStop call of this session
                    for b in content:
                        if isinstance(b, dict) and b.get("type") == "tool_result" and isinstance(b.get("tool_use_id"), str) and b["tool_use_id"] in stops:
                            for tid in stopped_ids(b.get("content")):
                                done[tid] = order
            if keep_waiting and any(k in line for k in CHECKIN_KEYS):
                try:
                    for ev in ci_events(rec):
                        if ev[0] == "checkin":
                            checkins[ev[1]] = (when, ev[2], None)
                            if ev[3] == DESKTOP_CHECKIN_TOOLS[0]:
                                crons.add(ev[1])
                        elif ev[0] == "placed":
                            if ev[1] in crons and ev[1] in checkins and isinstance(ev[3], (int, float)):
                                checkins[ev[1]] = checkins[ev[1]][:2] + (ev[3] / 1000,)  # ev[3] is epoch ms
                        elif ev[0] == "failed":
                            checkins.pop(ev[1], None)  # an error result voids the check-in it answers
                except Exception:  # a record ci_events cannot read holds no check-in
                    pass
    sent = sorted(checkins.values(), key=lambda c: c[0] or 0)
    if tasks:  # a resume runs in the background, whether or not the agent's launch did
        for k in resumed:
            jobs.setdefault(k, None)
            agents.add(k)
    # A job is closed only by a notice or a TaskStop newer than its latest resume. An agent's age counts from that resume.
    open_ids = {k for k in jobs if k not in done or (k in resumed and done[k] < resumed[k][0])}
    if flows is not None:
        flows.update(w for w in workflows if w not in done)
    if extra is not None:
        extra["commands"] = {k: cmds.get(job_call.get(k)) for k in open_ids}
        extra["newest"] = newest
        extra["closed"] = set(done) - open_ids
    return ({k: (v, notes.get(job_call.get(k)) or "", logs.get(job_call.get(k)) or ((), None, ()),
                 resumed[k][1] if k in agents and k in resumed else began.get(k),
                 k in agents, pauses.get(job_call.get(k), 0))
             + ((descs.get(k, ""), sent, k in waits and not (k in resumed and resumed[k][0] > waits[k])) if keep_waiting else ())
             for k, v in jobs.items() if k in open_ids}, prev_stop)


TIME_KEY = re.compile(rb'"timestamp":\s*"([^"]+)"')  # the record's own time: a quoted key, so escaped text in a result never matches
# The end lines the harness writes last in a finished job's output file, 0 to 0.36 s after its notice (1,486 of 1,488
# jobs measured). job_running reads them, so a job whose notice was lost no longer counts.
JOB_END_LINE = re.compile(rb"\[(?:exited with code -?\d+|killed)\]\s*\Z")
JOB_END_TAIL_BYTES = 64
JOB_AGE_CAP_SECONDS = 24 * 3600


def job_running(path, started, newest):
    """True when an open background job (one scan_jobs returned) still runs: its output file exists, holds no end
    line (`[exited with code N]` or `[killed]`) in its last JOB_END_TAIL_BYTES bytes, and it started less than
    JOB_AGE_CAP_SECONDS before newest. A job whose notice was lost stays open in the transcript for good, so the
    missing file and the age cap are what end it. started and newest are scan_jobs's epoch seconds. An unknown one,
    or a job with no output path, is not shown to be running. A file that exists but cannot be read counts as
    running. One stat and one small read, no process start."""
    if not isinstance(path, str) or not path or started is None or newest is None:
        return False
    if newest - started >= JOB_AGE_CAP_SECONDS:
        return False
    try:
        size = os.stat(path).st_size
        with open(path, "rb") as handle:
            handle.seek(max(0, size - JOB_END_TAIL_BYTES))
            tail = handle.read(JOB_END_TAIL_BYTES)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return JOB_END_LINE.search(tail) is None


def notice_summary(note):
    """The notice's summary text, or None. It runs from the first <summary> to the first </summary> that is followed,
    after white space, by a note, a result or the end of the notice, so a description that holds a literal summary or
    result tag not followed so stays inside it, and a tag quoted later in the result cannot move the end. A description
    that holds a closing tag followed by a note tag, a result tag or the notice end ends the summary early (known miss).
    One find pass: a pattern that backtracks is quadratic on many unclosed openers."""
    start = note.find(SUMMARY_OPEN)
    if start < 0:
        return None
    start += len(SUMMARY_OPEN)
    at = note.find(SUMMARY_CLOSE, start)
    while at >= 0:
        after = at + len(SUMMARY_CLOSE)
        while after < len(note) and note[after].isspace():
            after += 1
        if after == len(note) or note.startswith(SUMMARY_FOLLOWERS, after):
            return note[start:at]
        at = note.find(SUMMARY_CLOSE, at + len(SUMMARY_CLOSE))
    return None


def says_waiting(note):
    """True when the notice's own summary ends with the waiting text (AGENT_WAITING_TEXT). The result body after it
    may quote the phrase or hold a <summary> string of its own, so only the summary (see notice_summary) counts; the
    phrase must end it, since a description the summary carries may hold the phrase mid-line. The substring test
    comes first because the scan runs on every tool call."""
    if not AGENT_WAITING_TEXT or AGENT_WAITING_TEXT not in note:
        return False
    summary = notice_summary(note)
    return summary is not None and summary.rstrip().endswith(AGENT_WAITING_TEXT)


def closed_by_notice(text, keep_waiting=False, ends=TERMINAL):
    """The ids that text closes. A <task-notification> block with a terminal status closes its <task-id>.
    A terminal block with no <task-id> is a restart notice: it closes each '(task <id>)' it names. A
    reminder that says the background tasks 'are now stopped' closes each '(task <id>)' after that text.
    A non-terminal status closes nothing. With keep_waiting, a terminal notice whose summary ends with the waiting text
    (AGENT_WAITING_TEXT) closes nothing: the agent ended its turn but its own background work runs. Each test is a substring check before any regex, because the
    scan runs on every tool call. ends names the statuses that count: a restart's stop is `stopped`."""
    ids = []
    if "stopped" in ends and RESTART_REMINDER in text:
        ids += RESTART_TASK.findall(text[text.index(RESTART_REMINDER):])
    if not TASK_NOTIFICATION_TAG:
        return ids
    for note in text.split(TASK_NOTIFICATION_TAG)[1:]:
        tid, st = TASK_ID.search(note), TASK_STATUS.search(note)
        if st and st.group(1).strip().lower() in ends:
            if keep_waiting and says_waiting(note):
                continue
            if tid:
                ids.append(tid.group(1).strip())
            elif "stopped" in ends:
                ids += RESTART_TASK.findall(note)
    return ids


def waiting_ids(text):
    """The ids of the agents whose terminal notice in text has a summary that ends with the waiting text (see says_waiting)."""
    if not (TASK_NOTIFICATION_TAG and AGENT_WAITING_TEXT) or AGENT_WAITING_TEXT not in text:
        return []
    ids = []
    for note in text.split(TASK_NOTIFICATION_TAG)[1:]:
        tid, st = TASK_ID.search(note), TASK_STATUS.search(note)
        if tid and st and st.group(1).strip().lower() in TERMINAL and says_waiting(note):
            ids.append(tid.group(1).strip())
    return ids


def stopped_ids(content):
    """The id a TaskStop result closes: its message starts 'Successfully stopped task: <id>'. The
    result is a JSON string with a message field; the whole id is matched, never a prefix."""
    content = text_of(content)
    try:
        body = json.loads(content)
        msg = body["message"] if isinstance(body, dict) else content
    except Exception:
        msg = content
    m = STOPPED.match(msg) if isinstance(msg, str) else None
    return [m.group(1)] if m else []

# "finished" is the word actions/ci-done-comment/comment.sh puts in its red line; test CI94 runs that script, so the pattern follows it.
# A watcher line starts its line, bare or after the prefix a wake shows a PostToolUse hook's text behind. Nothing else
# may stand before it: a sentence that quotes the line mid-text is no verdict.
WAKE_PREFIX = r'^(?:Stop hook blocking error from command "PostToolUse:[^"\n]*": )?'
CI_VERDICT = re.compile(WAKE_PREFIX + r"CI (?:finished )?(green|red|cancelled|unknown|none) on ([^\s:]+)", re.M)
VERDICT_SHA = re.compile(r"[0-9a-f]{7,40}")  # a verdict that names a commit; `?` and a PR number name none
CI_KEYS = ((b"ready", b"pull_request", b"merge") + tuple(t.encode() for t in CI_CHECKIN_TOOLS)
           + (b"CI ", b"close", b'"is_error":true', b'"is_error": true')
           + (b"CronDelete", b"nextFireAt", b"scheduledFor", b"ccd_pr")  # these four mark the cancel line's and the app watcher's reads
           + (b"create", b"checks", b"check-runs", b"run view", b"headRefOid", b"switch", b"checkout", b"rev-parse", b"push"))  # these mark a PR's opener, its status reads and the calls that show its branch and head
# The bytes that mark a line as a possible check-in call, an error result or a cron's fire time, for scan_jobs's keep_waiting read.
CHECKIN_KEYS = tuple(t.encode() for t in CI_CHECKIN_TOOLS) + (b'"is_error":true', b'"is_error": true', b"nextFireAt")
# The watcher's green line for a ready PR, with the next step it names: (sha, PR number). The head after it is optional:
# a transcript may hold the line without one.
NEXT_STEP_LINE = None if NEXT_STEP_SUFFIX is None else re.compile(
    WAKE_PREFIX + r"CI (?:finished )?green on ([0-9a-f]{7,40}):[^\n]*" + re.escape(NEXT_STEP_SUFFIX).replace("%s", r"([0-9]+)")
    + "(?:%s)?" % re.escape(NEXT_STEP_HEAD).replace("%s", "[0-9a-f]{40}") + r"[ \t\r]*$", re.M)
# The start of each line the merge tool prints for a PR that is merged, its number optional.
MERGED_LINE = None if NEXT_STEP_SUFFIX is None else re.compile("|".join(
    re.escape(line.split("{commit}")[0]).replace(re.escape("#{n} "), r"(?:#[0-9]+ )?")
    for line in (MERGED_AS_LINE, MERGED_BY_QUEUE_LINE)))
# The merge tool's lines that name a pull request it enqueued or found merged: (PR number). Each starts its line, bare or
# after what a read-back puts first: a line number and a tab (the Read tool), a path, a line number, or both (grep).
LANDED_LINE = None if NEXT_STEP_SUFFIX is None else re.compile(
    r"^(?:[ ]*[0-9]+(?:\t|\u2192)|(?:(?:[A-Za-z]:)?[^\s:]+:)?(?:[0-9]+:)?)(?:%s)([0-9]+)(?:%s)" % tuple(
        "|".join(sorted({re.escape(line.split("{n}")[part].split("{")[0]) for line in
                         (MERGE_ENQUEUED_AT_LINE, MERGED_AS_LINE, MERGED_BY_QUEUE_LINE)})) for part in (0, 1)), re.M)
# The opening of the green, unqueued block, up to the PR number. The scan counts the rule's own blocks by it.
UNQUEUED_HEAD = None if NEXT_STEP_SUFFIX is None else "Green, unqueued check (rule %s): PR " % GREEN_UNQUEUED_RULE
UNQUEUED_BLOCKS = 2  # the most blocks of the rule for one PR in one turn
# The merge tool's line that says it queued a PR, as a job's output file holds it: (PR number, the head's first characters).
QUEUED_AT_LINE = None if NEXT_STEP_SUFFIX is None else re.compile(
    "^" + re.escape(MERGE_ENQUEUED_AT_LINE).replace(re.escape("{n}"), "([0-9]+)").replace(re.escape("{sha}"), "([0-9a-f]+)"), re.M)
# A merge call with --confirm that the shell readers may not reach: in a loop, a subshell or `bash -c`, or with "$PR".
UNNAMED_CONFIRM = re.compile(r"\bmerge\b[^\n;|&]*\s--confirm\b")
CI_SEGMENT = re.compile(r"[;&|\n]+")
CI_SEPARATOR = re.compile("(%s)" % CI_SEGMENT.pattern)  # the same split, the operators kept
# Which calls hooks/ci_wake.py is started for; a call that settings.json rejects has no watch. The two patterns are the
# shell prefilters of its PostToolUse rows, copied because the Stop reads only the transcript. mcp_watched reads its MCP
# matchers.
CI_WAKE_READY = re.compile(r"[gG][hH].{0,16}pr.{0,16}ready|--confirm|--ready")
CI_WAKE_DRAFT = re.compile(r"git.{0,200} push|[gG][hH].{0,16}pr.{0,16}create")
# What `merge N --ready` prints (merge/merge_ready_pass.py draft_step): the mark it made or found, the mark it did not make, and the
# PR's head and branch (READY_HEAD_FMT).
TOOL_READY_HEAD = re.compile(r"the head of #[0-9]+ is ([0-9a-f]{7,40}) on (\S+)\.\r?$", re.M)
TOOL_MARKED_READY = re.compile(r"#[0-9]+ is ready (?:now|already)")
TOOL_KEPT_DRAFT = "stays a draft"
PR_NUMBER = re.compile(r"[0-9]+\Z")
REPO_SLUG = re.compile(r"[\w.-]+/[\w.-]+\Z")
PR_URL = re.compile(r"/pull/([0-9]+)")
CI_VALUE_FLAGS = frozenset(("-R", "--repo", "--hostname", "-C", "--session", "-b", "--body", "-F", "--body-file",
                            "-t", "--subject", "-A", "--author-email", "--match-head-commit", "-c", "--comment"))
CI_REMEDY = ("This run has no measured CI watcher to wake on. Set one one-time check-in "
             "(%s) at the run's expected end (rule git-ci-wait-checks-in), then stop. Set the next one after each red CI "
             "verdict, never past 55 minutes." % ", ".join(CI_CHECKIN_TOOLS))
# The remedy for a desktop session. A CronCreate or ScheduleWakeup timer makes the app refuse start_session, so Auto-fix is named
# first and asks for no timer; the timer is only the green fallback (decision ci-wait-reads-run-status). The desktop app has
# no send_later, and no create_trigger on macOS, so the timer is DESKTOP_CHECKIN_TOOLS: CronCreate with recurring false (a
# CHECKIN_DELETE_TOOL clears it before start_session), or ScheduleWakeup where CronCreate is not there. Only the CronCreate
# clause names the delete: a ScheduleWakeup returns no id to delete.
DESKTOP_TIMER = "%s with recurring false (a live timer makes the app refuse start_session: delete it with %s before you start a session), or %s where %s is not there" % (
    DESKTOP_CHECKIN_TOOLS[0], CHECKIN_DELETE_TOOL, DESKTOP_CHECKIN_TOOLS[1], DESKTOP_CHECKIN_TOOLS[0])
DESKTOP_TIMER_CAUTION = ("The app's own advice not to schedule CI checks assumes a watcher that wakes on green. Auto-fix "
                         "does not, and the CI watcher's wake is not counted on for this wait, so the timer is the green "
                         "fallback.")
CI_REMEDY_DESKTOP = ("This session runs in the desktop app. First turn on Auto-fix for this PR: call mcp__ccd_pr__set_monitor "
                     "with auto_fix true. It arms no timer, so the app still takes start_session, and it wakes this session on "
                     "a red check, a merge conflict or a review comment. It did not wake on green in a draft run (probe, "
                     "2026-12-07), so also set one one-time check-in for green at the run's expected end "
                     "(rule git-ci-wait-checks-in): %s. Then stop. %s A push that Auto-fix makes is a new head: it needs a "
                     "fix verifier and counts toward the three-round review cap. Set the next check-in after each red CI "
                     "verdict, never past 55 minutes." % (DESKTOP_TIMER, DESKTOP_TIMER_CAUTION))
# The same, for a desktop session whose app has Auto-fix on for the waited PR. Auto-fix covers red, so the one thing left
# to ask is the green check-in, for a wait the CI watcher does not cover (owner, 00:36 CST Dec 8, 2026, option a, narrowed by owner,
# 15:06 CST Dec 19, 2026; decision ci-wait-reads-run-status).
CI_REMEDY_DESKTOP_WATCHED = ("Auto-fix is on for this PR: it covers red CI, merge conflicts and review comments, with no "
                             "timer. It did not wake on green in a draft run (probe, 2026-12-07), so set one one-time "
                             "check-in for green at the run's expected end (rule git-ci-wait-checks-in): %s. Then stop. %s "
                             "A push that Auto-fix makes is a new head: it needs a fix verifier and counts toward the "
                             "three-round review cap. Set the next check-in after each red CI verdict, never past 55 "
                             "minutes." % (DESKTOP_TIMER, DESKTOP_TIMER_CAUTION))


# A desktop session's ready or draft wait that holds a check-in, or a covered wait, whose PR has no Auto-fix on: a timer does not
# turn Auto-fix on, so the Stop asks for it (owner: ready waits, 19:37 CST Dec 16, 2026; draft waits, 19:17 CST Dec 13, 2026). The
# app's own refusal (AUTO_FIX_REFUSAL) means it cannot be set: the block is not printed then, and neither is the block of a desktop
# wait with no check-in that names a PR number.
CI_REMEDY_DESKTOP_AUTOFIX = ("Turn on Auto-fix for PR %s: call mcp__ccd_pr__set_monitor with auto_fix true. It arms no timer, so "
                             "the app still takes start_session, and it wakes this session on a red check, a merge conflict "
                             "or a review comment, which no check-in covers. Then stop. If set_monitor "
                             "refuses because the repository could not be matched to this session's folders, Auto-fix cannot "
                             "be set for this PR: the Stop then passes.")
AUTO_FIX_REFUSAL = re.compile(r"could not be matched to this session's folders")


def unquoted(command, keep_quoted=False, powershell=False, blank="_"):
    """The command with quoted text, `#` comments and heredoc bodies dropped, so only shell words remain.
    A quote with no closer is a plain character (an apostrophe in a word), so it hides nothing after it.
    keep_quoted keeps a quoted run as part of its word, its spaces and `;&|` turned to `_` so it splits no word and
    no segment: a URL in quotes stays one word, and `echo "gh pr checks 5"` is still one word after echo. A `>` or `<`
    at an edge of the run turns to `_` too: beside a `&` or `|` outside the quotes it would read as a redirect.
    A POSIX backslash-newline is dropped, so a continued line is one call (guard_core split_segments does the same); in
    PowerShell a trailing backslash ends a path, so the newline stays.
    A space goes before an unquoted `<` or `>` glued to a word, as bash ends the word there (`--ready>log` is `--ready`,
    then `>log`). An all-digit word stays glued: it is the redirect's file descriptor."""
    text = strip_heredoc_bodies(command)
    out, i, n = [], 0, len(text)
    word = ""  # the word `out` ends in: "" none, "digits" bare digits only (a file descriptor before a redirect), "text"
    while i < n:
        c = text[i]
        if c in "'\"":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if (c == '"' and text[j] == "\\") else 1
            if j < n:
                out.append(re.sub(r"\s", blank, re.sub(r"[;&|]|^>|[<>]$", "_", text[i + 1:j])) if keep_quoted and j > i + 1 else c + c)
                i, word = j + 1, "text"
                continue
        elif c == "\\":
            if powershell or text[i + 1:i + 2] != "\n":
                out.append(text[i:i + 2])
                word = "text"
            i += 2
            continue
        elif c == "#" and (not out or out[-1][-1] in " \t\n;&|("):
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c in "<>" and word == "text" and not (powershell and out[-1] == "`"):  # `` `> `` is PowerShell's escape
            out.append(" ")
        if c in " \t\r\n;&|()<>":
            word = ""
        else:
            word = "digits" if c.isdigit() and word != "text" else "text"
        out.append(c)
        i += 1
    return "".join(out)


def joined_redirects(command, keep_quoted=False, powershell=False, blank="_"):
    """unquoted() with the separator character of each redirect operator taken out (guard_core REDIRECT_JOINT), so
    CI_SEGMENT splits at none: `2>&1` reads `2>1`, still a redirect word. The `&` of `&>` becomes a space, not
    nothing: bash ends a word glued before it (`5&>log` is the word `5`, then `>log`)."""
    text = unquoted(command, keep_quoted, powershell, blank)
    return REDIRECT_JOINT.sub(lambda m: " " if text.startswith("&>", m.start()) else "", text)


def shell_calls(command, keep_quoted=False, powershell=False, blank="_"):
    """The word lists of each simple command in a shell command line, quoted text and comments gone (kept inside its
    word with keep_quoted, see unquoted). powershell names the tool that ran the line."""
    return [seg.split() for seg in CI_SEGMENT.split(joined_redirects(command, keep_quoted, powershell, blank)) if seg.strip()]


def pr_ref(words, extra_flags=()):
    """The PR a ready, merge or close call names: its first all-digit word, or the number in a /pull/<N> URL.
    A flag and the value it takes (CI_VALUE_FLAGS: -R o/r, -C /repo, --body "x", --session lane) are skipped.
    With no number, its first non-dash word (a branch name), which matches no numbered wait. '' when the
    call names no PR: only flags, or a PR word that is a shell variable or empty quotes, whose number is
    unknown. A call with no PR word is bare. extra_flags are more flags that take a value (READ_VALUE_FLAGS)."""
    words = list(flag_free(words, extra_flags))
    for w in words:
        if PR_NUMBER.match(w):
            return w
        m = PR_URL.search(w)
        if m:
            return m.group(1)
    return next((w for w in words if not w.startswith(("$", "'", '"'))), "")


def merge_can_merge(args):
    """True when a merge-tool call with these words after `merge` can merge a pull request. A check mode
    (merge_options.MERGE_CHECK_MODES) merges nothing, and an unknown flag makes the tool error: merge.py builds its
    parser with allow_abbrev off, so a prefix such as `--read` is unknown too. Flags are read from the tool's own
    option names, merge_options.MERGE_OPTIONS (a test ties that list to build_parser()); -C and -h are its short ones."""
    for w in args:
        if not w.startswith("-") or w == "-":
            continue
        if w.startswith("--"):
            name = w.partition("=")[0]
            if name in merge_options.MERGE_CHECK_MODES or (merge_options.MERGE_OPTIONS is not None and name not in merge_options.MERGE_OPTIONS):
                return False
        elif merge_options.MERGE_OPTIONS is not None and (w == "-h" or not w.startswith("-C")):
            return False
    return True


def merge_word(word):
    """True when a command word runs the merge tool: the shim `merge`, by name or by path."""
    return word == "merge" or word.replace("\\", "/").endswith("bin/merge")


def lookup_prefix(prefix):
    """True when the words before the merge word make the call a lookup that runs nothing: `command -v merge 5` or
    `command -V ...` (a flag cluster holding v or V)."""
    for i, w in enumerate(prefix):
        if w.replace("\\", "/").rsplit("/", 1)[-1] == "command":
            return any(f.startswith("-") and not f.startswith("--") and ("v" in f or "V" in f) for f in prefix[i + 1:])
    return False


def flag_free(words, extra_flags=()):
    """The words with each flag and the value it takes dropped, and each redirect with its target (guard_core
    redirect_width). A flag in --name=value form is one word."""
    skip = False
    for w in words:
        if skip:
            skip = False
        elif redirect_width([w], 0):
            skip = redirect_width([w], 0) == 2  # a bare operator takes the next word as its target
        elif w.startswith("-"):
            skip = w in CI_VALUE_FLAGS or w in extra_flags
        else:
            yield w


def gh_sub(words, group, subs=None):
    """(sub, the words after it) for a `gh <group> <sub>` call, global flags such as `-R o/r` before the group skipped;
    None for any other call, or when sub is not one of subs. With subs None the call has no sub (`gh api`): ('', the
    words after the group)."""
    if not words or words[0] != "gh":
        return None
    rest = list(words[1:])
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        i += 2 if rest[i] in CI_VALUE_FLAGS else 1
    if rest[i:i + 1] != [group]:
        return None
    if subs is None:
        return "", rest[i + 1:]
    if rest[i + 1:i + 2] and rest[i + 1] in subs:
        return rest[i + 1], rest[i + 2:]
    return None


def gh_pr_call(words):
    """('ready'|'merge'|'close', the words after it) for a `gh pr <sub>` call; None for any other call."""
    return gh_sub(words, "pr", ("ready", "merge", "close"))


# A PreToolUse hook refusal reaches the transcript as an error result whose text starts with this
# (measured on this machine's transcripts: Bash, Agent, Monitor, Write, Edit and MCP tools alike).
# A command that ran and exited non-zero starts with "Exit code N" instead.
HOOK_REFUSAL = re.compile(r"\s*PreToolUse:\S+ hook error")


def refused_result(block):
    """True when a tool_result block is a PreToolUse hook refusal: the call never ran."""
    content = block.get("content")
    if isinstance(content, list):
        content = "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and isinstance(c.get("text"), str))
    return isinstance(content, str) and HOOK_REFUSAL.match(content) is not None


def flag_value(words, names, accept=None):
    """The first value a flag in names carries in words, as `-X v` or `--name=v`, that accept (a regex) matches, else None."""
    for i, w in enumerate(words):
        value = words[i + 1] if w in names and i + 1 < len(words) else w.split("=", 1)[1] if "=" in w and w.split("=", 1)[0] in names else None
        if value and (accept is None or accept.match(value)):
            return value
    return None


def repo_flag(words):
    """The repo a gh call names with -R or --repo (owner/name), else None."""
    return flag_value(words, ("-R", "--repo"), REPO_SLUG)


# Flags that take a value in the status reads and the PR opener, on top of CI_VALUE_FLAGS.
READ_VALUE_FLAGS = ("--json", "--jq", "-q", "--head", "-H", "--base", "-B", "--title", "--template")
SHA_WORD = re.compile(r"\b[0-9a-f]{40}\b")
CHECK_RUNS_REF = re.compile(r"repos/([^/\s]+)/([^/\s]+)/commits/([^\s?]+?)/check-runs")
PUSHED_REF = re.compile(r"^\s*[+ ]?\s*(?P<old>[0-9a-f]{7,40})\.{2,3}(?P<new>[0-9a-f]{7,40})\s+\S+\s+->\s+(?P<branch>\S+)")
# The remote of a push's `To <url>` line that names a github.com repo.
GITHUB_REMOTE = re.compile(r"(?:(?:https|ssh)://)?(?:[^@/\s]+@)?github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$")
SWITCHED_TO = re.compile(r"(?:Switched to (?:a new )?branch|Already on) '([^']+)'")
RUNNING_WORDS = frozenset(("in_progress", "queued", "waiting", "requested", "pending"))
CHECKS_LINE = re.compile(r"^[^\t\n]*\t(pass|fail|pending|skipping|cancel)\t", re.M)
STATUS_WORD = re.compile(r"\b(in_progress|queued|waiting|requested|pending|completed)\b")
MIN_SHA = 7  # the shortest sha prefix that ties a read to a head


def pushed_refs(text):
    """-> [(repo, new sha, branch)] for each ref git's push output shows moved, `old..new branch -> branch`. repo is the
    owner/name of the `To` line above when it is a github.com url, else None. A rejected or a new ref has no range, and the
    lines under a fetch's `From` line are no push. The one reading of that output: ci_wake's draft watch calls it too."""
    found, repo, fetched = [], None, False
    for line in text.splitlines():
        if line.startswith("From "):
            fetched = True
        elif line.startswith("To "):
            url = GITHUB_REMOTE.match(line[3:].strip())
            repo, fetched = url.group(1) if url else None, False
        else:
            ref = PUSHED_REF.match(line)
            if ref and not fetched:
                found.append((repo, ref.group("new"), ref.group("branch")))
    return found


def draft_flag(args):
    """True when the words after `gh pr create` ask for a draft: --draft, or -d alone or in a cluster of flags that take no
    value."""
    return any(a in ("--draft", "--draft=true") or re.fullmatch(r"-[defw]*d[defw]*", a) for a in args)


def head_flag(words):
    """The branch a `gh pr create` names with --head or -H (an `owner:branch` fork form gives the branch), else None."""
    value = flag_value(words, ("--head", "-H"))
    return value.split(":", 1)[-1] if value else None


def git_sub(words):
    """(sub, the words after it) for a `git <sub>` call. None for any other call, and for one with -C or --git-dir, whose
    folder the transcript's record does not name."""
    if not words or words[0] != "git":
        return None
    i = 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] in ("-C", "--git-dir") or words[i].startswith("--git-dir="):
            return None
        i += 2 if words[i] in ("-c", "--namespace", "--work-tree") else 1
    return (words[i], words[i + 1:]) if i < len(words) else None


def variable_ready(command, powershell=False):
    """'gh' for each `gh pr ready` and 'merge' for each `merge --ready` that names its PR by a shell variable or
    substitution: hooks/ci_wake.py starts no watch for one. keep_quoted keeps "$n" a word, and a quoted number a number. A
    redirect's target names no PR, so a variable there does not count."""
    for shell_words in shell_calls(command, keep_quoted=True, powershell=powershell):
        start = resolve_command(shell_words)
        if start is None:
            continue
        words = shell_words[start:]
        gh = gh_pr_call(words)
        if gh and gh[0] == "ready" and "--undo" not in gh[1]:
            how, args = "gh", gh[1]
        elif words and merge_word(words[0]) and "--ready" in words and not lookup_prefix(shell_words[:start]):
            how, args = "merge", words[1:]
        else:
            continue
        if not PR_NUMBER.match(pr_ref(args)) and any("$" in w or "`" in w for w in flag_free(args)):
            yield how


READY_URL = re.compile(r"github\.com/([\w.-]+/[\w.-]+)/pull/[0-9]")  # the repo a PR's URL names
OTHER_MOVES = frozenset(("popd", "chdir", "sl", "set-location", "push-location", "pop-location"))  # moves _cd_target does not read
ENV_CHDIR = re.compile(r"-[A-Za-z0-9]*C|--chdir")  # the `env` flag that changes folder
QUOTED_BLANK = "\x01"  # stands for a blank inside a quoted path, so the word splits keep the path whole


def moves_folder(words):
    """True when a segment's words hold a folder move anywhere (behind `command`, an assignment, `{` or a reserved word
    too), or an `env` told to change folder."""
    if any(w.lstrip("({\\").lower() in OTHER_MOVES | {"cd", "pushd"} for w in words):
        return True
    env = next((i for i, w in enumerate(words) if w.rsplit("/", 1)[-1] == "env"), None)
    return env is not None and any(ENV_CHDIR.match(w) for w in words[env + 1:])


def moved_to(command, cwd, stop, powershell=False):
    """The folder the `gh pr ready` in the command's segment number `stop` (from 0, as shell_calls splits it) runs in: None
    when no folder move comes before it or in it, so the record's cwd is that folder, else the folder the cds leave, ''
    when that is in doubt. Trusted: a plain `cd <literal>` or `pushd <literal>` that surely ran (first of a list item, or
    after `&&` with only `&&` from it to the ready call), with segments joined by `;`, a newline, `&&` or `|| exit`. All
    else in a command that moves is doubt: `(`, a reserved word, `|`, `&`, any other `||`, a move in another form."""
    calls, op = [], ""  # (the operator before the segment, its words), numbered as shell_calls numbers them
    for n, part in enumerate(CI_SEPARATOR.split(joined_redirects(command, keep_quoted=True, powershell=powershell, blank=QUOTED_BLANK))):
        if n % 2:
            op += part
        elif part.strip():
            calls.append((op.replace("\n", "") or ";", part.split()))
            op = ""
    calls = calls[:stop + 1]
    if not any(moves_folder(words) for _, words in calls):
        return None
    if "(" in unquoted(command, powershell=powershell):  # a `(` in quotes or in a comment opens no subshell
        return ""
    where = cwd or ""
    for i, (op, words) in enumerate(calls):
        if op not in (";", "&&") and not (op == "||" and words[0] == "exit"):
            return ""
        if i == stop:
            if moves_folder(words):
                return ""
        elif words[0] in ("cd", "pushd"):
            if words == ["pushd"] or (op == "&&" and any(o != "&&" for o, _ in calls[i + 1:])):
                return ""
            where = _cd_target([word.replace(QUOTED_BLANK, " ") for word in words[1:]], where)
        elif moves_folder(words) or words[0] in COMMAND_STARTERS + BLOCK_OPENERS + BLOCK_CLOSERS:
            return ""
    return where if where and _shell_isabs(where) else ""


def ready_place(command, cwd, index, words, args, powershell=False):
    """(the repo the PR URL names or None, moved_to's answer) for a `gh pr ready` that names its PR by number or URL, else
    None: a bare or branch call. words is the call, args the words after `ready`. A repo flag that does not read gives the
    folder '': no folder's repo stands in for it."""
    if not pr_ref(args).isdigit():
        return None
    named = repo_flag(words)
    url = next(filter(None, map(READY_URL.search, args)), None)
    moved = moved_to(command, cwd, index, powershell)
    if named is None and any(w.startswith(("-R", "--repo")) for w in words):
        moved = ""
    return None if named or not url else url.group(1), moved


def branch_ready(command, cwd, index, words, args, powershell=False):
    """(the branch it names or '', the repo its -R names or None, the folder it runs in) for a `gh pr ready` that names no
    PR number, else None, also when that cannot be told: a PR word the text hides (`"$n"`, a quoted name), a repo flag that
    does not read, a folder move in doubt, or a `gh pr checkout` in the same command."""
    ref, named = pr_ref(args), repo_flag(words)
    if ref.isdigit() or list(flag_free(args)) != ([ref] if ref else []):
        return None
    if named is None and any(w.startswith(("-R", "--repo")) for w in words):
        return None
    if any(gh_sub(call, "pr", ("checkout",)) for call in shell_calls(command, powershell=powershell)):
        return None
    moved = moved_to(command, cwd, index, powershell)
    return None if moved == "" else (ref, named, cwd if moved is None else moved)


def ready_folder(command, cwd, index, powershell=False):
    """moved_to's answer for the `merge N --ready` in the command's segment number index, with its -C (--repo-dir) folder
    applied: None for the record's cwd, else the folder, '' when it cannot be told."""
    moved = moved_to(command, cwd, index, powershell)
    words = shell_calls(command, keep_quoted=True, powershell=powershell, blank=QUOTED_BLANK)[index]
    if not any(w.startswith(("-C", "--repo-dir")) for w in words):
        return moved
    target, base = (flag_value(words, ("-C", "--repo-dir")) or "").replace(QUOTED_BLANK, " "), cwd if moved is None else moved
    return (_cd_target([target], base) or "") if target and base else ""


def track_events(command, call_id, cwd, powershell=False):
    """The ('track', call id, kind, data, cwd) events of a shell command: the calls whose result shows an opened PR, a
    status read, or the branch and head sha that tie a read to a PR. The kinds and their data: 'create' (head branch,
    repo, draft),'checks' (the PR number, branch or '' it names, repo), 'check_runs' (repo, ref), 'run_view' (repo), 'headview'
    (the PR number, branch or '' of a `gh pr view --json headRefOid`, repo), 'revparse' (the branch of `origin/<branch>`),
    'push' (true for a dry run), 'switch' (None) and 'create_api' (one event for all the `gh api` creates of the command:
    the repo of each, in call order: None for the folder's own, `?` for one that is not plain text or is the own repo of
    another folder, which the command moved to). Quoted text, heredoc bodies and `#` comments are no call (shell_calls); a quoted URL is
    read (keep_quoted)."""
    events, api_repos = [], []
    for index, shell_words in enumerate(shell_calls(command, keep_quoted=True, powershell=powershell)):
        start = resolve_command(shell_words)
        if start is None:
            continue
        words = shell_words[start:]
        repo = repo_flag(words)
        pr_call = gh_sub(words, "pr", ("create", "checks", "view"))
        git = git_sub(words)
        if pr_call and pr_call[0] == "create":
            events.append(("track", call_id, "create", (head_flag(pr_call[1]), repo, draft_flag(pr_call[1])), cwd))
        elif pr_call and pr_call[0] == "checks":
            events.append(("track", call_id, "checks", (pr_ref(pr_call[1], READ_VALUE_FLAGS), repo), cwd))
        elif pr_call and pr_call[0] == "view" and any("headRefOid" in w for w in pr_call[1]):
            events.append(("track", call_id, "headview", (pr_ref(pr_call[1], READ_VALUE_FLAGS), repo), cwd))
        elif gh_sub(words, "run", ("view",)):
            events.append(("track", call_id, "run_view", repo, cwd))
        elif gh_sub(words, "api") is not None:
            made = api_create_repo(gh_sub(words, "api")[1])
            if made is not None:
                folder = None if made else moved_to(command, cwd, index, powershell)
                api_repos.append(made or (None if folder in (None, cwd or None) else "?"))
            for w in gh_sub(words, "api")[1]:
                m = CHECK_RUNS_REF.search(w)
                if m:
                    named = m.group(1)[0] not in ":{" and m.group(2)[0] not in ":{"  # `:owner/:repo` names no repo
                    events.append(("track", call_id, "check_runs",
                                   (m.group(1) + "/" + m.group(2) if named else None, m.group(3).replace("%2F", "/").replace("%2f", "/")), cwd))
                    break
        elif git and git[0] in ("switch", "checkout", "push"):
            dry = bool({"-n", "--dry-run"} & set(git[1])) if git[0] == "push" else None
            events.append(("track", call_id, "push" if git[0] == "push" else "switch", dry, cwd))
        elif git and git[0] == "rev-parse":
            refs = [w[7:] for w in git[1] if w.startswith("origin/") and len(w) > 7]
            if refs:
                events.append(("track", call_id, "revparse", refs[0], cwd))
    if api_repos:
        events.append(("track", call_id, "create_api", tuple(api_repos), cwd))
    return events


def api_create_repo(args):
    """The OWNER/NAME a `gh api` create names, "" for `{owner}/{repo}` or `:owner/:repo`, the folder's own, `?` when its route is not plain
    text, or None when the tokens after `api` are no create. guard_merge is the one reader of a create. It loads here only
    for a call that may be one."""
    if not any("pulls" in w or "$" in w for w in args):
        return None
    import guard_merge
    if not guard_merge._gh_is_create(args):
        return None
    path = re.sub(r"^https?://api\.github\.com", "", guard_merge.gh_api_parts(args)[2] or "")
    path = path.partition("?")[0].rstrip("/").replace("/:owner/:repo/", "/{owner}/{repo}/")
    route = guard_merge.GH_PULLS_PLAIN.fullmatch(path)
    if route is None or ("{" in route.group(1)) != ("{" in route.group(2)):
        return "?"
    return "" if "{" in route.group(1) else "/".join(route.groups())


def api_created(text):
    """[(number, repo or None)] of the PRs a `gh api` create's output names, in order. Each line gives at most one: a JSON
    object its html_url or its one whole number of at most 7 digits (an id is longer), any other line its PR URL or a number API_NUMBER_LINE takes. The whole
    answer may span lines or be cut, so its html_url is read last, from the text. When a call in the output failed, only
    a URL counts: a bare number may be another command's."""
    failed = API_FAILED.search(text)

    def of_object(obj):
        url = PR_FULL_URL.fullmatch(str(obj.get("html_url")))
        if url:
            return url.group(4), "%s/%s" % url.group(2, 3)
        whole = [] if failed else [v for v in obj.values() if type(v) is int and 0 < v < 10 ** 7]
        return (str(whole[0]), None) if len(whole) == 1 else None

    def of_line(line):
        try:
            obj = json.loads(line)
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            return of_object(obj)
        url = PR_FULL_URL.search(line)
        if url:
            return url.group(4), "%s/%s" % url.group(2, 3)
        number = None if failed else API_NUMBER_LINE.match(line)
        return (number.group(1) or number.group(2), None) if number else None

    found = {}
    for number, repo in filter(None, map(of_line, text.splitlines())):
        found[number] = found.get(number) or repo
    if not found:
        url = API_HTML_URL.search(text)
        if url:
            found[url.group(4)] = "%s/%s" % url.group(2, 3)
    return list(found.items())


def same_repo(a, b):
    """False only when both repos are named and differ; a read that names no repo may be of any."""
    a, b = repo_key(a), repo_key(b)
    return a is None or b is None or a == b


def sha_ties(a, b):
    """True when two shas are the same commit: one is a prefix of the other, each at least MIN_SHA characters."""
    a, b = a.lower(), b.lower()
    return len(a) >= MIN_SHA and len(b) >= MIN_SHA and (a.startswith(b) or b.startswith(a))


def read_state(kind, text):
    """'running' when a status read shows a run going, 'completed' when it shows runs and none going, else None. A
    `gh pr checks` read is its tab-separated lines (pending is running); the other reads hold the status word."""
    if kind == "checks":
        words = set(CHECKS_LINE.findall(text))
        return "running" if "pending" in words else "completed" if words else None
    words = set(STATUS_WORD.findall(text))
    return "running" if words & RUNNING_WORDS else "completed" if words else None


class OpenedPRs:
    """What the transcript shows of the PRs this session opened, and of the branches and head shas that tie a status read
    to one (decision ci-wait-reads-run-status). opened is {PR number: (head branch or None, repo or None)}, oldest
    first. heads is [(kind, key, sha)]: kind 'pr' with a PR number, or kind 'branch' with a branch name, or kind 'guess'
    with the ready call that an untied push was taken to be on (head_of alone reads it, since it ties nothing). checked is
    {folder: the branch the transcript shows checked out there}. folders is {folder: repo} for each folder where a
    PR-create call with no -R ran: its PR is in that folder's own repo. drafts is the numbers of the PRs that are
    still drafts, and readied the numbers that a ready call marked ready (ci_wake starts no watch for a push to one).
    branches is {PR number: head branch} for a PR this session did not open, where merge --ready's output or a push showed it.
    ready_refs is {what a ready call named (a number, a branch or ''): the branch it can only be on, or None}, oldest first.
    place is {PR number: (repo or None, folder or None)} of the newest ready call or claim step that named it, since its
    create; folder '' cannot be told.
    gone is the targets (see target) GitHub read as merged or closed: no push is taken to be on one.
    Built from the transcript's records alone."""

    def __init__(self):
        self.opened, self.heads, self.checked, self.folders, self.drafts = {}, [], {}, {}, set()
        self.left_heads = []  # the old sha of each pushed range: a head its branch has left
        self.readied, self.branches, self.ready_refs = set(), {}, {}
        self.place, self.gone = {}, frozenset()
        # made is {(PR number, repo key): repo}, every PR opened: opened keeps one repo per number for the ties, made
        # keeps the same number in two repos apart. pending is {call id: its create events} until take reads the result.
        self.made, self.pending = {}, {}

    def take(self, rec, line):
        """The creates of one transcript record, for a pass that reads no status (scan_jobs). ci_events, the one reader
        of a create, parses only an assistant line that holds `create`, or `pulls` and `api`, and a line that answers a
        create call. A failed create opens nothing (apply)."""
        kind = rec.get("type")
        if not (kind == "assistant" and (b"create" in line or b"pulls" in line and b"api" in line)
                or kind == "user" and any(call.encode() in line for call in self.pending)):
            return
        for ev in ci_events(rec):
            if ev[0] == "track" and ev[2] in ("create", "create_mcp", "create_api") and isinstance(ev[1], str):
                self.pending.setdefault(ev[1], []).append(ev[2:])
            elif ev[0] == "result" and isinstance(ev[1], str):
                for how, data, folder in self.pending.pop(ev[1], ()):
                    self.apply(how, data, folder, ev[2], ev[3])

    def add_head(self, kind, key, sha):
        self.heads.append((kind, key, sha))
        del self.heads[:-500]

    def seen(self, sha):
        """True when the transcript shows that sha as a head of any PR or branch, a head a push replaced included."""
        return any(sha_ties(sha, found) for found in [h[2] for h in self.heads] + self.left_heads)

    def mark(self, number, draft):
        (self.drafts.add if draft else self.drafts.discard)(number)
        (self.readied.discard if draft else self.readied.add)(number)
        self.ready_refs.pop(number, None)
        if not draft:
            self.ready_refs[number] = None

    def repo_for(self, number, repo=None):
        """The repo of the PR a wait or a ready call names: repo, else the ready call's, else the one it was opened
        in. None when unknown."""
        if repo:
            return repo
        return self.place.get(number, (None, None))[0] or self.own(number)[1]

    def own(self, number):
        """opened's (branch, repo) for number, or (None, None) when the newest call that placed number is not known to be
        on that PR: it names another repo, or names none and ran in a folder no create showed to be of that repo."""
        branch, made = self.opened.get(number, (None, None))
        repo, folder = self.place.get(number, (None, None))
        where = repo or (None if folder is None else self.folders.get(folder))
        other = (repo or folder is not None) and not (where and same_repo(where, made))
        return (None, None) if other else (branch, made)

    def target(self, number, repo=None):
        """The PR to read for number, as (repo or None, number, folder or None for the Stop's folder), else None: the
        transcript shows neither its repo nor the folder of its ready call."""
        repo = self.repo_for(number, repo)
        if repo:
            return repo, number, None
        folder = self.place.get(number, (None, None))[1]
        return None if folder == "" else (None, number, folder)

    def is_gone(self, number, repo=None):
        """True when a push would be taken to be on a PR read as merged or closed."""
        return any(self.target(number, r) in self.gone for r in (repo, self.own(number)[1]))

    def tied_push(self, repo, branch, old):
        """True when a pushed ref is of a PR the transcript names, in any state: by its head branch, or by the head the
        push left."""
        return (any(b == branch and same_repo(repo, r) for b, r in self.opened.values())
                or any(b == branch and same_repo(repo, self.repo_for(n)) for n, b in self.branches.items())
                or any(kind == "pr" and sha_ties(old, head) and same_repo(repo, self.repo_for(key))
                       for kind, key, head in self.heads))

    def unnamed_ready(self, branch, repo):
        """What the newest ready call named, of those whose PR's branch the transcript does not show and that may be on
        this branch of this repo, else None."""
        for ref, named in reversed(list(self.ready_refs.items())):
            if PR_NUMBER.match(ref):
                if (ref in self.readied and self.branch_of(ref) is None and same_repo(repo, self.repo_for(ref))
                        and not self.is_gone(ref)):
                    return ref
            elif named in (None, branch):
                return ref
        return None

    def merged(self, number, repo=None):
        """A merge or close took effect on number ('' or None when it names none) of repo (None when it names none). A
        ready call that named no number ends at any of them, as its wait does. One in another repo leaves the PR."""
        if not same_repo(repo, self.repo_for(number)):
            return
        self.drafts.discard(number)
        self.readied.discard(number)
        self.ready_refs = {ref: named for ref, named in self.ready_refs.items() if PR_NUMBER.match(ref) and ref != number}

    def opens(self, number, branch, repo, draft):
        """Take in a PR this session opened. A draft gives the ('anchor', PR, repo, False) its CI wait opens on, else None."""
        self.opened.pop(number, None)
        self.opened[number] = (branch, repo)
        self.made[(number, repo_key(repo))] = repo
        (self.drafts.add if draft else self.drafts.discard)(number)
        self.readied.discard(number)
        self.ready_refs.pop(number, None)
        self.place.pop(number, None)
        return ("anchor", number, repo, False) if draft else None

    def newest(self, match):
        """The newest opened PR number for which match(number, branch, repo) holds, else None."""
        return next((n for n in reversed(list(self.opened)) if match(n, *self.opened[n])), None)

    def ties_sha(self, number, sha):
        """True when a head the transcript shows for this PR, or for its branch, is that sha."""
        branch = self.branch_of(number)
        return any(sha_ties(sha, found) for kind, key, found in self.heads
                   if (kind == "pr" and key == number) or (kind == "branch" and branch is not None and key == branch))

    def branch_of(self, number):
        return self.own(number)[0] or self.branches.get(number)

    def head_of(self, ref, folder):
        """The newest head sha the transcript shows for the PR a wait names (ref: a number, a branch, or '' for the branch
        checked out in folder), else None."""
        branch = self.branch_of(ref) if ref in self.opened or ref.isdigit() else ref or self.checked.get(folder)
        return next((sha for kind, key, sha in reversed(self.heads)
                     if (kind in ("pr", "guess") and key == ref)
                     or (kind == "branch" and branch is not None and key == branch)), None)

    def names_wait(self, number, wait, folder):
        """True when a ready wait that names no number (a bare call, or a branch) is on this PR: a branch names the PR whose
        head branch it is; a bare call is on the PR of the branch checked out in its own folder, which the read's folder
        must be too."""
        branch = self.opened.get(number, (None, None))[0]  # a `merge N --ready` may name a PR this session did not open
        if branch is None:
            return False
        return self.checked.get(folder) == branch and wait[4] == folder if wait[0] == "" else wait[0] == branch

    def tied(self, kind, data, cwd, text):
        """The PR number a status read names, or None. A number ties by itself, a branch by the PR's head branch, a bare
        `gh pr checks` by the branch checked out in its folder, and a sha only when the transcript shows it as the head
        of that PR or its branch. A run view ties by the headBranch or headSha its output names."""
        if kind == "checks":
            target, repo = data
            if target.isdigit():
                # a number alone is a PR of the folder's own repo: a folder no create showed has none, so it ties nothing
                where = repo if repo_key(repo) else self.folders.get(cwd)
                known = target in self.opened and repo_key(where)
                return target if known and same_repo(where, self.opened[target][1]) else None
            branch = target or self.checked.get(cwd)
            return self.newest(lambda n, b, r: branch is not None and b == branch and same_repo(repo, r))
        if kind == "check_runs":
            repo, ref = data
            return self.newest(lambda n, b, r: same_repo(repo, r) and (b == ref or self.ties_sha(n, ref)))
        try:
            body = json.loads(text)
            branch, sha = body.get("headBranch"), body.get("headSha")
        except Exception:
            return None
        return self.newest(lambda n, b, r: same_repo(data, r) and ((isinstance(branch, str) and b == branch)
                                                                    or (isinstance(sha, str) and self.ties_sha(n, sha))))

    def apply(self, kind, data, cwd, text, is_error):
        """Take in one tracked call's result. Returns ('open', PR, repo) for a status read that shows a PR of this session
        running, ('done', PR) for one that shows it completed, ('anchor', PR, repo, uncovered) for a draft PR's create or a push
        to its branch, and for a push to a PR this session marked ready (uncovered true: no watch starts), else None. Only a status read may be an error result: gh pr
        checks exits 8 while checks run. A failed create opens nothing, though its error text may hold the URL of a PR that
        already exists. A failed call that ran shows what it did: a create prints the new PR's URL on a line of its own, a push
        its moved ref, a ready call gh's `is marked as "ready for review"` line. That is taken in, and an anchor it gives is
        uncovered: a PostToolUse hook does not run on a failed call, so no watch started."""
        if kind == "markready":  # a success that does not say the PR stays a draft may have marked it
            head = TOOL_READY_HEAD.search(text)
            if head:  # names the PR's head and branch, which ties a later push to a PR this session did not open
                self.branches[data] = head.group(2)
                self.add_head("pr", data, head.group(1))
            if TOOL_MARKED_READY.search(text) if is_error else TOOL_KEPT_DRAFT not in text:
                self.mark(data, False)
                return ("marked", data)
            return None
        if kind not in ("checks", "check_runs", "run_view"):
            if not is_error:
                return self.learn(kind, data, cwd, text)
            if kind == "create":  # gh's "already exists" URL names a PR this call did not make
                text = "\n".join(created_urls(text))
            ran = (kind == "push" or (kind == "draft" and not data[1] and READY_MARKED.search(text))
                   or (kind == "create" and bool(text)))
            act = self.learn(kind, data, cwd, text) if ran else None
            return act[:3] + (True,) + act[4:] if act else None
        state = read_state(kind, text)
        number = self.tied(kind, data, cwd, text) if state else None
        if number is None:
            return None
        return ("open", number, self.opened[number][1]) if state == "running" else ("done", number)

    def learn(self, kind, data, cwd, text):
        """Take in the result of a call that opened a PR, changed its draft state, or showed a branch or a head. Returns
        the ('anchor', PR, repo, uncovered) of a draft's create or push, or of a push to a PR marked ready, else None. A
        push's anchor adds the head the push left and whether the push is a guess: tied to no PR, it is taken to be on a
        ready call whose branch is unknown (unnamed_ready), and it lends that PR no repo. When unsure, the Stop blocks."""
        if kind == "switch":
            m = SWITCHED_TO.search(text)
            if m:
                self.checked[cwd] = m.group(1)
        elif kind == "push":
            anchor = None
            moved = [m for m in map(PUSHED_REF.match, text.splitlines()) if m]
            olds = {m.group("branch"): m.group("old") for m in moved}
            self.left_heads += [m.group("old") for m in moved]
            del self.left_heads[:-500]
            for repo, sha, branch in pushed_refs(text):
                self.add_head("branch", branch, sha)
                number = self.newest(lambda n, b, r: b == branch and (n in self.drafts or n in self.readied) and same_repo(repo, r))
                guessed = False
                if number is None:  # a readied PR tied by the branch a call showed for it, or the head it left
                    number = next((n for n in self.readied if (
                        same_repo(repo, self.repo_for(n)) and (
                            self.branches.get(n) == branch or any(kind == "pr" and key == n and sha_ties(olds.get(branch, ""), head)
                                                                  for kind, key, head in self.heads)))), None)
                    if number is not None and not data:
                        self.branches[number] = branch
                    elif number is None and anchor is None and not self.tied_push(repo, branch, olds.get(branch, "")):
                        number = self.unnamed_ready(branch, repo)
                        guessed = number is not None
                        if guessed and not data:  # never self.branches: a guess ties nothing
                            self.add_head("guess", number, sha)
                if number is not None and not data:  # a dry run moved nothing
                    known = self.repo_for(number)
                    anchor = ("anchor", number, known or (None if guessed else repo), guessed or number in self.readied,
                              olds.get(branch), guessed)
            return anchor
        elif kind == "draft":  # gh pr ready (and --undo), or MCP update_pull_request with a draft field
            ref, draft = data
            branch = ref or self.checked.get(cwd)
            for line in () if draft else GH_MARKED_REPO.finditer(text):  # gh's line names the repo the call did not
                self.place[line.group(2)] = (line.group(1), self.place.get(line.group(2), (None, cwd))[1])
            number = ref if ref.isdigit() else self.newest(lambda n, b, r: branch is not None and b == branch)
            if number is not None and number.isdigit():
                self.mark(number, draft)
            else:  # a bare or branch call that names no PR the session opened
                self.ready_refs.pop(ref, None)
                if not draft:
                    self.ready_refs[ref] = branch
        elif kind == "revparse":
            m = SHA_WORD.search(text)
            if m:
                self.add_head("branch", data, m.group(0))
        elif kind == "headview":
            target = data[0]
            branch = target or self.checked.get(cwd)
            m = SHA_WORD.search(text)
            if m and branch:
                self.add_head("pr" if target.isdigit() else "branch", target if target.isdigit() else branch, m.group(0))
        elif kind == "create":  # gh pr create prints the PR's URL; its head is --head, else the branch checked out here
            found = list(PR_FULL_URL.finditer(text))
            if found:
                # A call with two creates prints each PR's URL on its own line. opened takes the last one, for the ties.
                for url in filter(None, (PR_FULL_URL.fullmatch(each.strip()) for each in text.splitlines())):
                    self.made[(url.group(4), repo_key("%s/%s" % url.group(2, 3)))] = "%s/%s" % url.group(2, 3)
                made = "%s/%s" % found[-1].group(2, 3)
                if repo_key(data[1]) is None:  # with -R the call's folder says nothing of the repo
                    self.folders[cwd] = made
                return self.opens(found[-1].group(4), data[0] or self.checked.get(cwd), made, data[2])
        elif kind == "create_api":  # made alone: opened feeds the CI wait, and a gh api create starts no watch to wait on
            found = api_created(text)
            if len(found) == len(data):  # any other count leaves a number in doubt, and a wrong one would hold each Stop
                for (number, repo), named in zip(found, data):
                    if repo or named != "?":  # a number in an unread repo names no PR
                        self.made[(number, repo_key(repo or named))] = repo or named
        elif kind == "create_mcp":  # the result is the PR object: its number and head.ref
            try:
                body = json.loads(text)
                ref = (body.get("head") or {}).get("ref")
                if body.get("number"):
                    return self.opens(str(body["number"]), data[0] or (ref if isinstance(ref, str) else None), data[1],
                                      data[2])
            except Exception:
                pass


class Unqueued:
    """The PRs this session marked ready that read green and that it has not queued (rule green-unqueued). owed is
    {PR number: {'sha', 'repo' or None, 'folder' or None, 'quiet'}}, oldest green first. A PR leaves it for good on the
    merge tool's enqueued or merged line that names it in any tool result that is no error (LANDED_LINE), the enqueued or
    merged line of a `merge N --confirm`, a gh or MCP merge, close or return to draft, a push to its branch, or a red or unknown
    verdict on that head. A `merge N --confirm` with any other outcome, or none yet, makes it quiet until the next user
    turn or the next CI verdict. One in the background keeps it quiet until the job ends: a `completed` notice ends the
    debt of that head when the merge call was the last of its line, and any other end makes it loud (a failed notice, a
    TaskStop, a restart). The output file of a confirm also proves the queue (in_queue). A background confirm that names
    its PR by no readable number covers the PRs its command holds while it runs (unnamed_covers). A call that a hook
    refused changes nothing. blocks counts this rule's own block feedback for each PR
    since the turn began or the last CI verdict: at UNQUEUED_BLOCKS the PR is asked for no more."""

    def __init__(self):
        self.owed = {}
        self.ready = {}  # PR number, or '' for a ready call that names none -> [call id, repo, folder, len(outputs) then]
        self.outputs = []  # one (output file or None, the PRs it confirms) for each background confirm, in launch order
        self.commands = {}  # call id -> the command line of a confirm that names no readable PR
        self.unnamed = {}  # call id of such a background job -> (the ready PRs its command holds, its index in outputs)
        self.queued = set()  # PRs the merge tool enqueued or merged: a green line owes nothing until a new ready call
        self.calls = {}  # call id -> (what the call was, what it changed), until its result is read
        self.running = {}  # call id of a background `merge N --confirm` -> (N, the merge call is the last of its line, task id), until it ends
        self.done = {}  # PR number -> the head such a call ended well on, None until a green line names it
        self.blocks = {}  # PR number -> [hook_blocking_error attachments, feedback messages] of this rule's blocks

    def blocked(self, rec):
        """Count rec when it is the record of a Stop block of this rule. A blocked Stop leaves an attachment and a meta
        user message, so the two kinds are counted apart and the larger count is the number of blocks."""
        if UNQUEUED_HEAD is None:
            return
        att = rec.get("attachment")
        if rec.get("type") == "attachment" and isinstance(att, dict):
            if att.get("type") != "hook_blocking_error" or att.get("hookEvent") != "Stop":
                return
            kind, error = 0, att.get("blockingError")
            text = error.get("blockingError") if isinstance(error, dict) else None
        elif rec.get("type") == "user" and rec.get("isMeta") is True:
            kind, text = 1, rec.get("message", {}).get("content")
            if not (isinstance(text, str) and text.startswith("Stop hook feedback:")):
                return
        else:
            return
        if isinstance(text, str):
            for number in set(re.findall(re.escape(UNQUEUED_HEAD) + "([0-9]+) ", text)):
                self.blocks.setdefault(number, [0, 0])[kind] += 1

    def turn(self):
        self.blocks = {}
        for entry in self.owed.values():
            entry["quiet"] = False

    def before(self, number):
        entry = self.owed.get(number)
        return number, self.ready.get(number), entry and dict(entry), number in self.queued, dict(self.done), dict(self.running)

    def restore(self, saved):
        number, ready, entry, queued, done, running = saved
        for table, value in ((self.ready, ready), (self.owed, entry)):
            table.pop(number, None)
            if value is not None:
                table[number] = value
        (self.queued.add if queued else self.queued.discard)(number)
        if number in done:
            self.done[number] = done[number]
        for call_id, job in running.items():
            if job[0] == number:
                self.running.setdefault(call_id, job)

    def marked_ready(self, number, call_id, repo, folder):
        key = number if PR_NUMBER.match(number) else ""
        self.calls[call_id] = ("ready", self.before(key))
        self.ready[key] = [call_id, repo, folder, len(self.outputs)]
        self.queued.discard(key)
        self.done.pop(key, None)
        self.running = {call: job for call, job in self.running.items() if job[0] != key}

    def see(self, ev, prs):
        """Take in one event of ci_events. prs is the scan's OpenedPRs, which ties a PR number to its branch."""
        kind = ev[0]
        if kind == "ready":
            self.marked_ready(ev[1], ev[2], ev[3], ev[4])
        elif kind == "track" and ev[2] == "markready":
            self.marked_ready(ev[3], ev[1], None, ev[4])
        elif kind == "markfolder":  # the folder a `merge N --ready` ran in (ready_folder)
            for entry in self.ready.values():
                if entry[0] == ev[1] and ev[2] is not None:
                    entry[2] = ev[2] or None
        elif kind == "track" and ev[2] == "push" and not ev[3]:
            self.calls[ev[1]] = ("push", None)
        elif kind == "at" and ev[2]:  # ready_place: the repo the URL names, and the folder a cd leaves
            url_repo, moved = ev[2]
            for entry in self.ready.values():
                if entry[0] == ev[1]:
                    entry[1] = entry[1] or url_repo
                    if moved is not None:
                        entry[2] = moved or None
        elif kind == "unowe" and PR_NUMBER.match(ev[1]):
            self.calls[ev[2]] = ("unowe", self.before(ev[1]))
            self.owed.pop(ev[1], None)
            self.ready.pop(ev[1], None)
        elif kind == "unnamed":
            self.commands[ev[1]] = ev[2]
        elif kind == "tried":
            entry = self.owed.get(ev[1])
            if ev[1] or ev[2] not in self.calls:  # an unnamed confirm keeps what the same call's ready or close saved
                self.calls[ev[2]] = ("tried", (ev[1], entry["quiet"] if entry else None, ev[3]))
            if entry:
                entry["quiet"] = True
        elif kind == "launched" and (ev[1] in self.commands or self.calls.get(ev[1], ("",))[0] == "tried"):
            how, data = self.calls.get(ev[1], (None, None))
            number, last = (data[0], data[2]) if how == "tried" else ("", False)
            self.running[ev[1]] = (number, last, ev[2])
            if not number:
                command = self.commands.get(ev[1], "")
                self.unnamed[ev[1]] = ({n for n in self.ready if n and names_pr(command, n)}, len(self.outputs))
        elif kind == "ended":
            for call_id, (number, last, task) in list(self.running.items()):
                if ev[1] not in (call_id, task):
                    continue
                del self.running[call_id]
                if ev[2] == "completed" and last:
                    self.done[number] = self.owed.pop(number, {}).get("sha")
                elif number in self.owed:
                    self.owed[number]["quiet"] = False
        elif kind == "green":
            ready = self.ready.get(ev[1]) or self.ready.get("")
            if ev[1] in self.done and (self.done[ev[1]] is None or sha_ties(ev[2], self.done[ev[1]])):
                self.done[ev[1]] = ev[2]
            elif ready and ev[1] not in self.queued:
                self.owed.pop(ev[1], None)
                self.owed[ev[1]] = {"sha": ev[2], "repo": ready[1], "folder": ready[2], "quiet": False, "since": ready[3]}
        elif kind == "verdict":
            self.turn()
            if ev[1] in ("red", "unknown"):
                for number in [n for n, entry in self.owed.items() if sha_ties(ev[2], entry["sha"])]:
                    del self.owed[number]
        elif kind == "result":
            self.answered(ev[1], ev[2], ev[3], ev[4], prs)
            if ev[1] in self.running:  # the launch result of a background confirm names its output file
                number = self.running[ev[1]][0]
                path = RESULT_PATH.search(ev[2])
                named = {number} if number else self.unnamed[ev[1]][0]
                self.outputs.append((path and path.group(1), named))
            if not ev[3] and LANDED_LINE is not None:  # whichever call printed the line
                for number in LANDED_LINE.findall(ev[2]):
                    self.owed.pop(number, None)
                    self.queued.add(number)

    def unnamed_covers(self, number, entry):
        """True while a background confirm that names no readable PR may be confirming number: it started after the last
        ready call of number, and its command holds number or holds no ready PR at all."""
        for call_id, job in self.running.items():
            if job[0] or call_id not in self.unnamed:
                continue
            named, at = self.unnamed[call_id]
            if named and number not in named:
                continue
            if at < entry["since"]:
                continue
            return True
        return False

    def in_queue(self, number, entry):
        """True when the output of a confirm started since the last ready call of number says the merge tool queued it at
        the owed head. The newest output decides: one with no such line from a job that confirms number voids an older
        one. A file that does not read proves nothing. STALL_WATCH_OUTPUT_BASE replaces the folder of each path."""
        base = os.environ.get("STALL_WATCH_OUTPUT_BASE")
        for path, named in reversed(self.outputs[entry["since"]:]):
            if not path:
                continue
            if base:
                path = os.path.join(base, re.split(r"[\\/]", path)[-1])
            try:
                with open(path, "rb") as handle:
                    handle.seek(max(0, os.fstat(handle.fileno()).st_size - TAIL_BYTES))
                    text = handle.read(TAIL_BYTES).decode("utf-8", "replace")
            except (OSError, ValueError):  # ValueError: NUL in path
                continue
            heads = [sha for found, sha in QUEUED_AT_LINE.findall(text) if found == number]
            if heads:
                return sha_ties(heads[-1], entry["sha"])
            if number in named:
                return False
        return False

    def answered(self, call_id, text, is_error, refused, prs):
        how, data = self.calls.pop(call_id, (None, None))
        if how is None:
            return
        if refused or (how == "unowe" and is_error):  # the call never ran, or merged and closed nothing
            if how == "tried":
                number, quiet, _ = data
                if quiet is not None and number in self.owed:
                    self.owed[number]["quiet"] = quiet
            elif data is not None:
                self.restore(data)
        elif how == "tried" and ((MERGE_ENQUEUED_LINE and MERGE_ENQUEUED_LINE in text)
                                 or (MERGED_LINE and MERGED_LINE.search(text))):
            self.owed.pop(data[0], None)
            self.queued.add(data[0])
        elif how == "push":
            for moved in filter(None, map(PUSHED_REF.match, text.splitlines())):
                for number, entry in list(self.owed.items()):
                    # Never by the old sha: a branch stacked on the PR starts at the PR's own head.
                    if prs.branch_of(number) == moved.group("branch"):
                        del self.owed[number]


def merge_granted(repo, folder):
    """The `owner/name` of an owed PR when the merge grant covers its repo and that repo's merge.standingGrant is on, else
    None. repo is the one the ready call named, or None for the repo of the checkout at folder."""
    import git_reads  # the one reader of a checkout's GitHub repo
    own = git_reads.github_repo(folder) if folder and os.path.isdir(folder) else None
    slug = repo or own
    if not slug:
        return None
    if slug.split("/")[0].casefold() not in (SETTINGS_ORG.casefold(), GH_DEFAULT_LOGIN.casefold()) \
            and slug.casefold() not in OWN_OUTSIDE_ORG:
        return None
    if own and own.casefold() == slug.casefold():  # only the repo's own checkout holds its switch
        top = folder
        while not os.path.exists(os.path.join(top, ".git")) and os.path.dirname(top) != top:
            top = os.path.dirname(top)
        try:
            with open(os.path.join(top, ".github", "stamp.json"), encoding="utf-8") as handle:  # glossary-ok: the file's own name
                if json.load(handle).get("merge", {}).get("standingGrant", True) is False:
                    return None
        except FileNotFoundError:  # no switch: on
            pass
    return slug


def audit_holds(call):
    """True while the compaction audit holds the session (flag `sent` or `paused`, by reread_check.audit_held): the guard
    then refuses the call an ask names, so the ask waits for the first Stop after the hold. Read only when an ask is due,
    since that read can clear or pause the flag. False on any error."""
    try:
        import reread_check
        return reread_check.audit_held(call)[0] in ("held", "paused")
    except Exception:
        return False


def unqueued_pr(queue, call, now):
    """The number of the PR to ask `merge N --confirm` for, or None. The owed PRs are read newest first, one gh read each,
    until one is askable: open, no draft, based on the default branch, and still at the head that read green. A PR whose read fails is skipped. With the
    newest askable that is one read, and with nothing to ask for it is none. A PR that a job's output proves queued is not
    read, and nothing is asked during the audit hold."""
    waiting = [(number, entry) for number, entry in reversed(list(queue.owed.items()))
               if not entry["quiet"] and number not in {job[0] for job in queue.running.values()}
               and not queue.unnamed_covers(number, entry)
               and max(queue.blocks.get(number, (0,))) < UNQUEUED_BLOCKS]
    if not waiting:
        return None
    import datetime
    import override  # the owner's hold: `override green-unqueued 2h`
    session = call.get("session_id")
    if override.timed_live(session, datetime.datetime.fromtimestamp(now, datetime.timezone.utc), GREEN_UNQUEUED_RULE):
        return None
    held = None  # the audit hold, read once, for the first PR that no output proves queued
    for number, entry in waiting:
        if queue.in_queue(number, entry):
            continue
        if held is None:
            held = audit_holds(call)
        if held:
            return None
        try:
            slug = merge_granted(entry["repo"], entry["folder"])
            words = pr_read(slug, number) if slug else []
        except Exception:  # an unread repo, switch or PR asks nothing for this PR
            continue
        fields = dict(word.split("=", 1) for word in words if "=" in word)
        if words[:1] == ["open"] and fields.get("draft") != "true" and fields.get("base") == fields.get("default") \
                and sha_ties(fields.get("head", ""), entry["sha"]):
            return number
    return None


def unqueued_reason(call, queue, now):
    """The block of the green, unqueued check, or None."""
    try:
        number = unqueued_pr(queue, call, now)
    except Exception:  # guard-hooks-fail-closed: a failed check does not block
        return None
    if number is None:
        return None
    return ("%s%s is ready and green, and this session has not queued it. If the owner told you to hold it, return it to "
            "draft: that ends this ask. Otherwise run `merge %s --confirm` now. If review is still owed, finish it first. Run "
            "no check of your own before it, and never hold it on your own judgment. The owner can also pause this check by "
            "typing `override %s 2h`. (decision lanes-run-no-full-ci-job)" % (UNQUEUED_HEAD, number, number, GREEN_UNQUEUED_RULE))


APP_PREFIX = "mcp__ccd_pr__"  # the desktop app's PR watcher tools
APP_TOOLS = ("set_monitor", "get_status")


def mcp_watched(name, create):
    """True when settings.json starts hooks/ci_wake.py for this MCP ready or create call: its matchers are the two names the
    watcher takes. They are loaded here, not at the top, since this file also runs on every background shell call."""
    try:
        if create:
            from guard_merge import CREATE_PR_MCP_TOOL as watched
        else:
            from ci_wake import MCP_READY_TOOL as watched
    except ImportError:  # unsure, so not watched
        return False
    return name == watched


def verdict_events(text):
    """The 'verdict' events of a message's text, then its 'green' events, then the 'ended' events of its job notices and
    of a restart's list."""
    greens = [] if NEXT_STEP_LINE is None else [("green", m.group(2), m.group(1)) for m in NEXT_STEP_LINE.finditer(text)]
    ended = []
    for note in text.split(TASK_NOTIFICATION_TAG)[1:] if TASK_NOTIFICATION_TAG else ():
        call, status = NOTICE_CALL.search(note), TASK_STATUS.search(note)
        if call and status:
            ended.append(("ended", call.group(1).strip(), status.group(1).strip().lower()))
    ended += [("ended", task, "stopped") for task in closed_by_notice(text, ends=("stopped",))]
    return [("verdict", *m.groups()) for m in CI_VERDICT.finditer(text)] + greens + ended


def mcp_repo(inp):
    """owner/name of an MCP call's input, else None."""
    return "%s/%s" % (inp["owner"], inp["repo"]) if inp.get("owner") and inp.get("repo") else None


def ci_events(rec):
    """The CI-wait events one transcript record holds, in order: ('ready', pr, call id, repo), ('checkin', call id, input
    text, tool), ('failed', call id, refused), ('merge', pr, call id, how, merged, repo), ('mergeany', None, call id, how,
    merged, repo), ('undo', pr, call id, 'now', repo), ('placed', check-in call id, returned id, fire time in epoch ms), ('delete',
    call id, the id it cancels), ('app', call id, tool, input text, desktop), ('appresult', call id, text),
    ('at', call id, ready_place's answer, branch_ready's answer) for each `gh pr ready` that is not an --undo,
    ('verdict', word, what it names: a sha7, a PR or `?`), ('track', call id, kind, data, folder) for a call that opens a PR or reads one's status or head (see
    track_events; an MCP create_pull_request is kind 'create_mcp', and a `merge N --ready` is kind 'markready' with data
    N), ('markfolder', call id, ready_folder's answer) for each such call, ('green', PR, sha) for the watcher's green line that names the next step (NEXT_STEP_LINE), after that line's
    'verdict', ('launched', call id, task id) for a call that runs in the background, ('ended', call id or task id,
    status) for a background job's notice, a TaskStop or a restart, ('tried', PR, call id, last) for a
    `merge N --confirm`, where last is true when the line's exit status is that merge call's own; a command that holds a
    confirm with no readable PR gives ('unnamed', call id, command line) and then 'tried' with PR '', ('unowe', PR, call id) for a call that merges, closes or
    returns to draft a PR by gh or MCP, ('blind', call id, 'ready' or 'draft') for a call that hooks/ci_wake.py is not started for on that route
    (CI_WAKE_READY, CI_WAKE_DRAFT, mcp_watched), ('result', call id, text, is_error, refused) for every
    tool result. A user or queued message holds a verdict line; only an assistant call holds the rest. A tool result
    is no message, so a verdict it prints is not one, but its error flag voids the check-in it answers. refused is true
    when the error text is a PreToolUse hook refusal (HOOK_REFUSAL): the call never ran. ('merge', pr) is a merge or close
    that names pr (pr_ref); ('mergeany', ...) is a gh pr merge or close that names no PR at all, only flags, which aims at
    the current branch's PR. how is 'now' for a call that took effect, 'dry' for a bin/merge call with no --confirm (it
    merged nothing). merged is true for a merge and false for a close (a gh pr close, or an MCP update_pull_request with state
    closed), which ends the wait but leaves its check-ins
    to the session: the cancel line is for a merge only. repo is the repo the call names (-R, a PR URL, or an MCP call's
    owner and repo), else None. A check-in's result carries its returned id and fire time only in the record's toolUseResult
    (CronCreate: id and nextFireAt; ScheduleWakeup: scheduledFor, no id). An app call is a set_monitor or get_status of
    the desktop app's watcher; desktop is true when its record says the session is the desktop app's; its non-error
    result comes as an 'appresult' with the result's text."""
    kind = rec.get("type")
    if kind == "attachment":
        att = rec.get("attachment")
        text = att.get("prompt") if isinstance(att, dict) and att.get("type") == "queued_command" else None
        return verdict_events(text) if isinstance(text, str) else []
    content = rec["message"]["content"]
    if kind == "user":
        blocks = [b for b in (content if isinstance(content, list) else ()) if isinstance(b, dict)]
        failed = [("failed", b.get("tool_use_id"), refused_result(b)) for b in blocks
                  if b.get("type") == "tool_result" and b.get("is_error") is True]
        answers = [("appresult", b.get("tool_use_id"), text_of(b.get("content"))) for b in blocks
                   if b.get("type") == "tool_result" and b.get("is_error") is not True]
        results = [("result", b.get("tool_use_id"), text_of(b.get("content")), b.get("is_error") is True, refused_result(b))
                   for b in blocks if b.get("type") == "tool_result"]
        results += [("ended", task, "stopped") for b in blocks if b.get("type") == "tool_result" and b.get("is_error") is not True
                    for task in stopped_ids(b.get("content"))]
        if failed or "toolUseResult" in rec:
            res = rec.get("toolUseResult")
            if isinstance(res, dict) and isinstance(res.get("backgroundTaskId"), str):  # before its result, which closes the call
                results = [("launched", b.get("tool_use_id"), res["backgroundTaskId"]) for b in blocks
                           if b.get("type") == "tool_result"] + results
            placed = []
            if not failed and isinstance(res, dict) and ("nextFireAt" in res or "scheduledFor" in res):
                placed = [("placed", b.get("tool_use_id"), res.get("id"), res.get("nextFireAt") or res.get("scheduledFor"))
                          for b in blocks if b.get("type") == "tool_result"][:1]
            return failed + placed + answers + results
        if isinstance(content, list):
            content = "\n".join(b["text"] for b in blocks if b.get("type") == "text" and isinstance(b.get("text"), str))
        return answers + results + (verdict_events(content) if isinstance(content, str) else [])
    events = []
    repos = {}  # call id -> the repo a connector call's input names
    for b in content if kind == "assistant" and isinstance(content, list) else ():
        if not (isinstance(b, dict) and b.get("type") == "tool_use" and isinstance(b.get("input"), dict)):
            continue
        name, inp = str(b.get("name")), b["input"]
        tool = name.rsplit("__", 1)[-1]
        repos[b.get("id")] = mcp_repo(inp)
        short = checkin_tool(name)
        if short is not None:
            text = json.dumps(inp, ensure_ascii=False)
            # A moved check-in counts only when its new time is after this call.
            if short != CHECKIN_MOVE_TOOL or (sets_wake(short, inp) and (checkin_minutes_ahead(parse_time(rec.get("timestamp")), text) or 0) > 0):
                events.append(("checkin", b.get("id"), text, short))
        elif tool == "CronDelete":
            if inp.get("id"):
                events.append(("delete", b.get("id"), str(inp["id"])))
        elif name.startswith(APP_PREFIX) and tool in APP_TOOLS:
            events.append(("app", b.get("id"), tool, json.dumps(inp, ensure_ascii=False), rec.get("entrypoint") == "claude-desktop"))
        elif tool == "merge_pull_request":
            if inp.get("pullNumber"):
                events.append(("merge", str(inp["pullNumber"]), b.get("id"), "now", True))
                events.append(("unowe", str(inp["pullNumber"]), b.get("id")))
        elif tool == "update_pull_request" and inp.get("state") == "closed":  # as `gh pr close`, whatever draft says
            if inp.get("pullNumber"):
                events.append(("merge", str(inp["pullNumber"]), b.get("id"), "now", False))
                events.append(("unowe", str(inp["pullNumber"]), b.get("id")))
        elif tool == "update_pull_request" and inp.get("draft") is False:
            if not mcp_watched(name, create=False):
                events.append(("blind", b.get("id"), "ready"))
            events.append(("ready", str(inp.get("pullNumber") or ""), b.get("id"), mcp_repo(inp), rec.get("cwd")))
            events.append(("track", b.get("id"), "draft", (str(inp.get("pullNumber") or ""), False), rec.get("cwd")))
        elif tool == "update_pull_request" and inp.get("draft") is True:
            events.append(("undo", str(inp.get("pullNumber") or ""), b.get("id"), "now"))
            events.append(("unowe", str(inp.get("pullNumber") or ""), b.get("id")))
            events.append(("track", b.get("id"), "draft", (str(inp.get("pullNumber") or ""), True), rec.get("cwd")))
        elif tool == "create_pull_request":
            if not mcp_watched(name, create=True):
                events.append(("blind", b.get("id"), "draft"))
            events.append(("track", b.get("id"), "create_mcp",
                           (inp.get("head"), mcp_repo(inp), inp.get("draft") is True),
                           rec.get("cwd")))
        elif isinstance(inp.get("command"), str) and name in SHELL_TOOLS:
            powershell = name == "PowerShell"
            shown = json.dumps(inp, ensure_ascii=False)  # the text the settings.json prefilter matches
            events += [("blind", b.get("id"), route) for route, watched_call in (("ready", CI_WAKE_READY), ("draft", CI_WAKE_DRAFT))
                       if not watched_call.search(shown)]
            events += track_events(inp["command"], b.get("id"), rec.get("cwd"), powershell)
            for how in variable_ready(inp["command"], powershell):
                events.append(("blind", b.get("id"), "ready"))
                if how == "merge":  # it opens a wait as `gh pr ready "$n"` does, since no watch covers it
                    events.append(("track", b.get("id"), "draft", ("", False), rec.get("cwd")))
                    events.append(("ready", "", b.get("id"), None, rec.get("cwd")))
            calls = shell_calls(inp["command"], powershell=powershell)
            before_calls = len(events)
            for index, shell_words in enumerate(calls):
                start = resolve_command(shell_words)  # `env -u A verdict merge 5 --confirm` runs merge
                if start is None:
                    continue
                words = shell_words[start:]
                gh = gh_pr_call(words)
                url = next(filter(None, map(READY_URL.search, gh[1] if gh else words[1:])), None)
                named = repo_flag(words) or (url.group(1) if url else None)
                if gh and gh[0] == "ready":
                    events.append(("track", b.get("id"), "draft", (pr_ref(gh[1]), "--undo" in gh[1]), rec.get("cwd")))
                    if "--undo" in gh[1]:
                        events.append(("unowe", pr_ref(gh[1]), b.get("id")))
                    events.append(("undo", pr_ref(gh[1]), b.get("id"), "now", named) if "--undo" in gh[1]
                                  else ("ready", pr_ref(gh[1]), b.get("id"), repo_flag(words), rec.get("cwd")))
                    if "--undo" not in gh[1]:  # every ready call: the last one's answer is the open wait's
                        call_args = (inp["command"], rec.get("cwd"), index, words, gh[1], powershell)
                        events.append(("at", b.get("id"), ready_place(*call_args), branch_ready(*call_args)))
                elif gh:
                    # --auto only queues the merge and --disable-auto drops it: neither has merged anything
                    if not {"--auto", "--disable-auto"} & set(gh[1]):
                        pr = pr_ref(gh[1])
                        merged = gh[0] == "merge"  # a close ends the wait but leaves its check-ins alone
                        events.append(("unowe", pr, b.get("id")))
                        events.append(("merge", pr, b.get("id"), "now", merged, named) if pr
                                      else ("mergeany", None, b.get("id"), "now", merged, named))
                elif merge_word(words[0]):
                    if "--ready" in words and not lookup_prefix(shell_words[:start]) and pr_ref(words[1:]).isdigit():
                        events.append(("track", b.get("id"), "markready", pr_ref(words[1:]), rec.get("cwd")))
                        events.append(("markfolder", b.get("id"),
                                       ready_folder(inp["command"], rec.get("cwd"), index, powershell)))
                    if not merge_can_merge(words[1:]) or lookup_prefix(shell_words[:start]):  # a check mode, an unknown flag or a lookup merges nothing
                        continue
                    pr = pr_ref(words[1:])
                    if pr:
                        events.append(("merge", pr, b.get("id"), "now" if "--confirm" in words else "dry", True, named))
                        if "--confirm" in words:
                            events.append(("tried", pr, b.get("id"), index == len(calls) - 1, named,
                                           ready_folder(inp["command"], rec.get("cwd"), index, powershell)))
            if UNNAMED_CONFIRM.search(inp["command"]) and not any(e[0] == "tried" for e in events[before_calls:]):
                events.append(("unnamed", b.get("id"), inp["command"]))
                events.append(("tried", "", b.get("id"), False))
    # A shell call's merge and undo carry their repo already; a connector call's takes it here.
    short_of = {"merge": 5, "undo": 4}
    return [e + (repos.get(e[2]),) if len(e) == short_of.get(e[0]) else e for e in events]


def starts_turn(rec):
    """True when a transcript record opens a turn: a user message that is no tool result and no meta message."""
    if rec.get("type") != "user" or rec.get("isMeta") is True:
        return False
    content = rec.get("message", {}).get("content")
    if isinstance(content, list):
        return not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content)
    return isinstance(content, str)


# The bytes that mark a transcript line as a tool result: the block's own type, as a JSON key. A prompt that quotes
# the word holds it with escaped quotes, so these never match its text.
TOOL_RESULT_MARKS = (b'"type":"tool_result"', b'"type": "tool_result"')


def has_fired(fire, now):
    """True when a check-in's fire time (epoch ms, as its tool returned it) is at or before now (epoch seconds)."""
    return isinstance(fire, (int, float)) and fire / 1000 <= now


def names_pr(text, pr):
    """True when text holds pr as a whole number: no letter or digit before it (a hyphen or underscore may be, as in
    "CI-4217"), and no word character or hyphen after it."""
    return re.search(r"(?<![^\W_])%s(?![\w-])" % re.escape(pr), text or "") is not None


# How a check-in's input text names a PR: "PR 12", "PR: 12", "PR #12", "pull request 12", "/pull/12", "#12", "repo#12" or
# "owner/repo#12" (no longer path, so a URL fragment names none), the letters
# glued to the number ("PR12") or joined to it by a hyphen or underscore ("PR-12", "PR_12"). Only a plural word ("PRs 12, 34",
# "PRs 12 and 34") opens a list, so the minutes in "PR 12, 14 minutes" name no PR. Each number is whole: "4525" is no mention
# of PR 45. Group 1 holds a plural word's numbers, group 2 one number.
CHECKIN_PR_REF = re.compile(r"(?<![\w-])(?:prs|pull requests)(?::\s*|\s*|[-_])#?"
                            r"(\d+(?![\w-])(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s*&\s*)#?\d+(?![\w-]))*)"
                            r"|(?:(?<![\w-])(?:pr|pull request|pull)(?::\s*|\s*|[-_])#?|/pull/|(?<![\w&])#|(?<![\w./:&-])(?:[\w.-]+/)?[\w.-]+#)(\d+)(?![\w-])", re.I)


def checkin_prs(text):
    """(the check-in's input JSON with each escaped newline or tab as a space, so none glues a letter to the next word;
    the set of PR numbers CHECKIN_PR_REF reads in it)."""
    plain = re.sub(r"\\[nrt]", " ", text or "")
    return plain, {n for m in CHECKIN_PR_REF.finditer(plain) for g in m.groups() if g for n in re.findall(r"\d+", g)}


def names_elsewhere(text, pr, repo):
    """True when a check-in whose input is text names pr as owner/name#N or by its URL, and only in repos other than repo
    (None when unknown)."""
    plain, number = checkin_prs(text)[0], re.escape(pr)
    repos = re.findall(r"(?<![\w./-])([\w.-]+/[\w.-]+)#%s(?![\w-])" % number, plain)
    repos += re.findall(r"github\.com/([\w.-]+/[\w.-]+)/pull/%s(?![\w-])" % number, plain)
    return bool(repos) and not any(same_repo(named, repo) for named in repos)


def names_agent(text, agent):
    """True when text holds the agent id as a whole token."""
    return re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(agent), text or "") is not None


def checkin_waits_on(text, pr, strict=False):
    """True when a check-in whose input is text may wait on pr: it names pr, or the regex reads no PR in it. A check-in
    that names only other PRs waits on them, so a merge of pr must not list it. A bare "12" with no PR word reads as no PR,
    so it is listed on any merge, as it is on a numbered wait.
    strict (a wait that names no number) takes only a check-in that names pr. names_pr reads a bare number, and a number
    after a hyphen or underscore, so "CI-12 and PR 34" is a mention of 12. The caller also drops a check-in that names a
    PR not known merged."""
    text, refs = checkin_prs(text)
    return pr in refs or names_pr(text, pr) or (not strict and not refs)


READY_MARKED = re.compile(r'is marked as "ready for review"')  # gh pr ready's own line
GH_MARKED_REPO = re.compile(r"Pull request ([\w.-]+/[\w.-]+)#([0-9]+) is marked as \"ready")
PR_FULL_URL = re.compile(r"https?://([^/\s]+)/([^/\s]+)/([^/\s]+)/pull/([0-9]+)")
API_HTML_URL = re.compile(r'"html_url":\s*"' + PR_FULL_URL.pattern + '"')
# A jq filter that prints .number alone or with a sha, or `#N` and more. A bare number with words after it is another
# command's line (`1 file changed`, `12 body.md`).
API_NUMBER_LINE = re.compile(r"(?:([0-9]{1,7})(?:\s+[0-9a-f]{7,40})?\s*$|#([0-9]{1,7})\b)")
# gh's own words for a call that failed. GitHub's answer stands right before them on the same line, with no newline
# (merge_net.GH_API_TAIL holds the measured forms).
API_FAILED = re.compile(r"gh: (?:[^\n]*\()?HTTP [0-9]{3}\b|error connecting to ")
ALREADY_EXISTS = re.compile(r"already exists")  # gh pr create's line before the URL of the PR that was there first


def created_urls(text):
    """The lines of text that are a PR's URL alone, less one that follows gh's `already exists` line: that PR was not made
    by this call."""
    found, prev = [], ""
    for line in text.splitlines():
        if PR_FULL_URL.fullmatch(line.strip()) and not ALREADY_EXISTS.search(prev):
            found.append(line)
        if line.strip():
            prev = line
    return found


def repo_key(repo):
    """The comparable form of a repo name, [HOST/]OWNER/REPO in lower case. A github.com host is dropped, as gh's -R
    form does. None when it names no repo."""
    if not isinstance(repo, str) or not repo.strip():
        return None
    parts = repo.strip().lower().split("/")
    return "/".join(parts[1:] if parts[0] == "github.com" and len(parts) == 3 else parts)


def app_watch(watch, tool, inp_text, result):
    """Record in watch ({(repo key, PR number): true when the app watches it}) what one non-error app result says. A
    set_monitor carries its PR (the repo and /pull/N of its url) and whether auto_fix is on in its input, never in its
    result's wording. A get_status result is JSON: bound, pr.number, pr.repo and monitor.auto_fix; one that reports
    nothing bound clears every PR. The last call of a PR is the newest key of the dict. A result that does not read
    changes nothing."""
    def put(repo, number, on):
        watch.pop((repo, number), None)
        watch[(repo, number)] = on
    try:
        if tool == "set_monitor":
            inp = json.loads(inp_text)
            for m in PR_FULL_URL.finditer(str(inp.get("url") or "")):
                put(repo_key("%s/%s/%s" % m.group(1, 2, 3)), m.group(4), inp.get("auto_fix") is True)
        elif tool == "get_status":
            body = json.loads(result)
            if body.get("bound") is not True:
                watch.clear()
            else:
                pr = body["pr"]
                host = pr.get("host") if isinstance(pr.get("host"), str) else "github.com"
                repo = repo_key("%s/%s" % (host, pr["repo"])) if pr.get("repo") else None
                put(repo, str(pr["number"]), body["monitor"]["auto_fix"] is True)
    except Exception:
        pass


def app_watches(watch, number, repo):
    """True when the app's newest call for this PR turned its watch on. A wait that names its repo (repo) reads only that
    repo's PR. A wait that names none (a bare `gh pr ready N`) cannot tell the session's repo from another, so it
    reads the newest call for that number in any repo (known gap, decision ci-wait-reads-run-status). A bare ready
    wait has number '' and no PR to compare, so it reads the newest call for any PR; the caller passes only the calls
    made since that ready call."""
    want = repo_key(repo)
    on = None
    for (r, n), v in watch.items():
        if (n == number or number == "") and (want is None or r == want):
            on = v
    return on is True


def app_refusal(refused, inp_text, result):
    """Record in refused (a set of (repo key, PR number)) the PR a set_monitor call named when the app refused it as one whose
    repository its session folders do not match: Auto-fix cannot be set for that PR (AUTO_FIX_REFUSAL). Any other error
    changes nothing. A result or input that does not read changes nothing."""
    try:
        if AUTO_FIX_REFUSAL.search(result):
            for m in PR_FULL_URL.finditer(str(json.loads(inp_text).get("url") or "")):
                refused.add((repo_key("%s/%s/%s" % m.group(1, 2, 3)), m.group(4)))
    except Exception:
        pass


def app_refused(refused, number, repo):
    """True when the app refused Auto-fix for this PR (app_refusal). Same repo and bare-wait rules as app_watches."""
    want = repo_key(repo)
    return any((n == number or number == "") and (want is None or r == want) for r, n in refused)


def scan_ci_wait(transcript, cloud=True, agents=(), unqueued=None, gone=frozenset()):
    """(open_ci_wait's answer, cancels, live, desktop, autofix, asks, ask_now, open_target). open_target is the PR to read
    for open_ci_wait's answer, as asks' target is, or None for a wait that names no number. gone is the targets GitHub read
    as merged or closed: no wait opens on one, and no push is taken to be on one. asks lists (PR, target) for each desktop wait
    (ready, draft, read or coveredread) that holds a check-in and has no Auto-fix on, unless the app refused Auto-fix for it
    (app_refusal); PR is what the wait names, '' for a bare ready call. target is the PR to read for it, as (repo or None,
    number, folder or None for the Stop's folder), or None when the transcript shows no number or no place to read it. For a
    `gh pr ready` that names no number, the number is that of the newest PR this session opened, in the folder's repo or the
    -R one, on the branch named or checked out there at the call (branch_ready); only the Auto-fix ask reads it. A ready
    wait that a draft wait replaced is listed first, then the open
    draft or read wait with its own check-in. The caller asks for the first whose PR is not merged or closed by hand.
    ask_now is the same ask
    for a wait the CI watcher covers (see covered below) that holds no check-in. desktop is true when a record read says the session
    is the desktop app's (its remedy then names Auto-fix first, CI_REMEDY_DESKTOP). autofix is true when the app has Auto-fix on
    for the open wait's PR (app_watches): the block then says Auto-fix covers red (CI_REMEDY_DESKTOP_WATCHED).
    unqueued, when given, is an Unqueued that takes each event in the same pass.
    cancels is the check-ins to delete, as (PR, tool, returned id, fire
    time in epoch ms) tuples. live lists (target, check-ins) for the wait still open at the end and for a parked ready wait,
    each with a target: the caller reads that PR's state, for a PR merged by hand. check-ins maps a check-in's call id to its
    cancels tuple. A parked wait's check-ins leave out one that the open wait, or a draft wait replaced since, also holds
    for another PR, and both waits' check-ins pass the same filter as a merge's (below): a PR not known merged, or an open
    agent and no PR, is left out. ask_now is one (PR, target) or None.
    The first is the PR of a CI wait that is open with no check-in, as a string ('' when the call named none), or
    None, which it also is in a desktop session when the wait names a PR number and the app refused Auto-fix for that PR.
    The newest ready call opens
    a wait. A draft PR this session opened opens one too, on its create and on each push
    that moves its branch ('draft'), unless the open wait has no check-in and is a ready wait or another PR's. A running
    read of its PR turns a draft wait into a read wait, which the watcher covers when it replaced that PR's own draft wait
    (kind 'coveredread') and does not cover otherwise (kind 'read'). A green, cancelled or none verdict closes it; an unknown verdict
    leaves it open. When the transcript shows a head for the wait's PR (OpenedPRs.head_of), a verdict that names another commit it
    shows is ignored. One that names a commit it never shows counts as a newer head's; when the transcript names another PR too, only its
    red or unknown counts. A ready call whose result is an error, a push that moves a PR marked ready, and a ready call after such a push while the first ready watch has given no
    verdict, leave the wait with no watch (wait[5]). A merge or close closes a numbered wait only when it names that PR, or is a gh pr merge
    or close that names no PR at all; it closes a wait whose ready call named no number (bare, a branch or
    a $var) when it names any PR or none. A merge, close or undo that names a repo other than the wait's closes nothing.
    A push tied to no PR is a guess (OpenedPRs.learn): on the wait's own PR it keeps that wait, and it is covered by each
    check-in that names the PR and fires after the push (checkin_waits_on, names_elsewhere). An undo (gh pr ready --undo, or MCP draft true) closes the wait on
    its PR the same way. A bin/merge call with no --confirm closes the wait for the ask too, though it merged nothing.
    A red verdict keeps it open and voids the check-ins before it. A check-in after the anchor
    covers it, unless its result was an error. A ready call that a PreToolUse hook refused
    never marked anything: it opens no wait and leaves the wait it found. One streamed read, records in file order.
    A wait whose PR the desktop app has on Auto-fix (app_watches) is a wait with no check-in: Auto-fix wakes the
    session on red, conflicts and comments, not on green. For a covered wait (a local or desktop session, kind 'ready',
    'draft' or 'coveredread', and no wait[5] mark) the CI watcher wakes it on green, so it is no open wait (cloud False only).

    A merge that took effect in the current turn (since the last user prompt) hands the check-ins its wait held to
    cancels, when their result gave a fire time, minus those a CronDelete cancelled. A close or a return to draft
    hands over nothing. The wait may be closed already by a verdict or a dry run: it is kept until the next ready
    call, so the real merge still finds it. A call that failed (an error or a refused call) hands over nothing. A wait
    that names no number takes only the check-ins whose own text names the merged PR, since another PR's merge says
    nothing about the PR a check-in waits on. A check-in that names a PR no merge in the session shows merged is not
    listed until a later merge of that PR, in any turn. A merge call that enqueued, failed or ran in the background counts
    as no merge (a background call's outcome is unseen): the wait it closed stays closed, takes each later check-in that
    names its PR, and a later merge that names that PR still takes its check-ins. A check-in that names an id in agents (the open agents) and
    no PR waits on that agent, so no merge lists it. The caller drops the fired ones: it holds the clock."""
    wait = None  # [pr, ids of the check-ins since the anchor, repo, what opened it: 'ready', 'read', 'coveredread' (a read that replaced its own PR's draft wait) or 'draft', folder, true when no watch covers it (a CI unknown or red line was read, its call failed, a push moved a ready PR's head, or a ready call followed such a push while the first watch still held the lock), the id of the ready call that opened it]
    last = None  # the wait a verdict or a dry run closed: a real merge after it still finds it
    marks = []  # [call id, the wait before that ready call] for each ready call not yet answered
    kinds = {}  # check-in call id -> its tool
    texts = {}  # check-in call id -> its input text
    placed = {}  # check-in call id -> (id its tool returned, fire time in epoch ms), from its result
    deleted = {}  # CronDelete call id -> the id it cancels
    pending = []  # [merge call id, PR, check-in call id] for each merge of a wait in this turn
    merged = []  # [merge call id, PR] for each merge of the session that names its PR: the PRs known merged
    closing = {}  # merge call id -> (PR, the waits it takes)
    confirms = {}  # `merge N --confirm` call id -> its folder
    queued = {}  # PR -> the waits of merge calls that count as no merge, kept for a later merge of that PR
    owing = set()  # check-in ids a merge took: one that names a PR not yet merged is listed when that PR merges
    stale = {}  # PR -> check-in ids a replaced draft wait held: its merge still cancels them
    watch = {}  # (repo key, PR number) -> true when the desktop app watches it
    refused = set()  # (repo key, PR number) the app refused Auto-fix for: it cannot be set
    bare_watch, bare_refused = {}, set()  # the same two, kept only since the newest ready call: a bare ready wait reads these
    apps = {}  # call id of a desktop app call -> (tool, input text), until its result is read
    id_marks = set()  # the ids of those calls, and of each tracked call, as bytes: a result line holds no CI word, only the id of its call
    blind = {"ready": set(), "draft": set()}  # call ids hooks/ci_wake.py is not started for, per route
    prs = OpenedPRs()  # the PRs this session opened, and the branches and heads that tie a status read to one
    prs.gone = gone
    sent_at = {}  # check-in call id -> the time of its record
    unset = set()  # ids of the calls that failed: a check-in among them set nothing
    tracked = {}  # call id -> [its track events (kind, data, folder), the check-ins set since the call], until its result is read
    desktop = False  # true once a record says the session is the desktop app's
    parked = None  # a ready wait that holds a check-in, replaced by a draft wait: it still owes its Auto-fix ask
    # [ready wait, its PR number once a push moved the head, else None, the head the first such push left] for each ready
    # watch with no verdict yet. It holds its PR's lock (hooks/ci_wake.py, lock_pr), so after such a push a second ready
    # call starts no watch. The head left is the one that watch reads.
    watching = []
    asked = set()  # what each ready call named: a number, a branch or ''. Its watch can print a verdict, opened PR or not
    on_branch = {}  # ready call id -> target's answer for a call that names no number, as the transcript stood at the call

    def hits(w, ev):  # does this merge, close or return to draft close the wait w?
        if ev[0] not in ("merge", "mergeany", "undo") or not same_repo(ev[-1], prs.repo_for(w[0], w[2])):
            return False
        return ev[0] == "mergeany" or not w[0].isdigit() or w[0] == ev[1]

    def fires_after(c, moment):  # does the check-in c fire at or after moment, epoch seconds?
        fire, when = placed.get(c, (None, None))[1], sent_at.get(c)
        if isinstance(fire, (int, float)):
            fire = fire / 1000
        elif when is not None:
            fire = when + (checkin_minutes_ahead(when, texts.get(c)) or 0) * 60
        else:
            return False
        return moment is not None and fire >= moment

    def on_pr(w, number, folder):  # is the wait w on this PR? A wait that names no number is, when its branch is the PR's
        return w is not None and (w[0] == number or (not w[0].isdigit() and prs.names_wait(number, w, folder)))

    def replaced(w):  # a newer anchor takes this wait's place
        if w is not None and w[3] == "draft":
            stale.setdefault(w[0], set()).update(w[1])

    def watched(w):  # does the CI watcher cover the wait w? See the comment on covered below.
        return not cloud and w[3] != "read" and not w[5]

    def held(w):  # the check-ins set for the wait w, the replaced draft waits of its PR included
        return w[1] | stale.get(w[0], set())

    def owed(ev, w):  # the pending rows that merge ev leaves behind on the wait w
        strict = not w[0].isdigit()  # a wait that names no number takes only the check-ins that name the merged PR
        rows = [[ev[2], ev[1] or w[0], c] for c in placed
                if c in held(w) and ((not ev[1] and strict) or checkin_waits_on(texts.get(c), ev[1] or w[0], strict))]
        owing.update(row[2] for row in rows)
        return rows

    with open(transcript, "rb") as f:
        for line in f:
            ci = any(k in line for k in CI_KEYS) or any(m in line for m in id_marks) \
                or (unqueued is not None and bool(unqueued.running) and any(k in line for k in STOP_KEYS))
            # A prompt line holds no CI word. A tool result is never a prompt, so its bytes rule it out before any parse.
            if not ci and not (b'"user"' in line and not any(m in line for m in TOOL_RESULT_MARKS)):
                continue
            try:
                rec = json.loads(line)
                if starts_turn(rec):
                    pending = []
                    if unqueued is not None:
                        unqueued.turn()
                if unqueued is not None:
                    unqueued.blocked(rec)
                events = ci_events(rec) if ci else []
                desktop = desktop or rec.get("entrypoint") == "claude-desktop"
            except Exception:  # a bad or half-written line is skipped
                continue
            for ev in events:
                if unqueued is not None:
                    unqueued.see(ev, prs)
                if ev[0] == "tried" and not ev[1]:  # its launch result may hold no CI word
                    id_marks.add(str(ev[2]).encode())
                elif ev[0] == "tried":
                    confirms[ev[2]] = (ev[4], rec.get("cwd") if ev[5] is None else ev[5])  # where the merge ran
                if ev[0] == "markfolder":  # the folder a `merge N --ready` ran in
                    for kind, data, folder in tracked.get(ev[1], [[]])[0]:
                        if kind == "markready":
                            prs.place[data] = (None, folder if ev[2] is None else ev[2])
                if ev[0] in ("green", "unnamed", "tried", "launched", "ended", "unowe", "markfolder"):  # no wait changes on these
                    continue
                if ev[0] == "placed":
                    placed[ev[1]] = (ev[2], ev[3])
                    continue
                if ev[0] == "blind":
                    blind[ev[2]].add(ev[1])
                    continue
                if ev[0] == "at":
                    for number in [mark[3] for mark in marks[-1:] if mark[0] == ev[1] and ev[2]]:
                        repo, folder = prs.place.get(number, (None, None))
                        prs.place[number] = (repo or ev[2][0], folder if ev[2][1] is None else ev[2][1])
                    # A switch or create with no result yet, this call's own included, may change the branch or add its PR.
                    moving = any(kind in ("switch", "create", "create_mcp")
                                 for entry in tracked.values() for kind, _, _ in entry[0])
                    if ev[3] and not moving:
                        ref, named, folder = ev[3]
                        branch, repo = ref or prs.checked.get(folder), repo_key(named or prs.folders.get(folder))
                        number = prs.newest(lambda n, b, r: b == branch and repo_key(r) == repo) if branch and repo else None
                        if number is not None and number not in {pr for _, pr in merged}:
                            on_branch[ev[1]] = (prs.opened[number][1], number, None)
                    continue
                if ev[0] == "delete":
                    deleted[ev[1]] = ev[2]
                    continue
                if ev[0] == "app":
                    if ev[4] and isinstance(ev[1], str):
                        apps[ev[1]] = (ev[2], ev[3])
                        id_marks.add(ev[1].encode())
                    continue
                if ev[0] == "track":
                    if isinstance(ev[1], str):
                        tracked.setdefault(ev[1], [[], []])[0].append(ev[2:])
                        id_marks.add(ev[1].encode())
                    continue
                if ev[0] == "result":
                    if ev[3] and ev[1] in apps:  # an errored app call: the app's refusal of set_monitor means Auto-fix cannot be set
                        tool, inp_text = apps.pop(ev[1])
                        if tool == "set_monitor":
                            app_refusal(refused, inp_text, ev[2])
                            app_refusal(bare_refused, inp_text, ev[2])
                    res = rec.get("toolUseResult")
                    # An enqueue or a claim step merged nothing, and a call moved to the background shows no outcome.
                    claim = CLAIM_STEP.search(ev[2]) if CLAIM_STEP and not ev[3] and ev[1] in confirms else None
                    unlanded = not ev[3] and (claim or (MERGE_ENQUEUED_LINE and MERGE_ENQUEUED_LINE in ev[2])
                                              or (isinstance(res, dict) and res.get("backgroundTaskId")))
                    if ev[3]:  # an errored or refused ready call started no watch
                        watching = [hold for hold in watching if hold[0][6] != ev[1]]
                    elif unlanded:
                        pending = [row for row in pending if row[0] != ev[1]]
                        merged = [row for row in merged if row[0] != ev[1]]
                    if (ev[3] or unlanded) and ev[1] in closing:
                        number, waits = closing.pop(ev[1])
                        queued[number] = queued.get(number, []) + waits
                    # A claim step pushed a new head. A cloud session has no watch, so it opens an uncovered wait.
                    if claim and cloud:
                        number, prior = claim.group(1), prs.place.get(claim.group(1))
                        prs.place[number] = confirms[ev[1]]
                        if prs.target(number) not in gone:
                            replaced(wait or last)
                            marks = []
                            wait, last = [number, set(), None, "ready", confirms[ev[1]][1], True, None], None
                        elif prior is None:  # a merged or closed PR opens no wait and moves no older one
                            del prs.place[number]
                        else:
                            prs.place[number] = prior
                    entry = tracked.pop(ev[1], None) if isinstance(ev[1], str) else None
                    if entry is None or ev[4]:  # not tracked, or a refused call that never ran
                        continue
                    id_marks.discard(ev[1].encode())
                    for kind, data, folder in entry[0]:
                        if ev[3] and kind == "draft" and not data[1] and wait is not None and wait[6] == ev[1]:
                            wait[5] = True  # an errored ready call runs no PostToolUse hook, so no watch starts
                        if kind == "markready":
                            asked.add(data)
                        act = prs.apply(kind, data, folder, ev[2], ev[3])
                        if act and act[0] == "marked":
                            # No watch starts for a `merge N --ready` that errored. One that runs in the background is uncovered:
                            # its launch result shows no mark. hooks/ci_wake.py still watches it once the PR reads ready, and takes the PR's lock
                            # then, so it holds the PR as a foreground call does.
                            res = rec.get("toolUseResult")
                            if not ev[3]:  # `merge N --ready` starts the same ready watch, with the same lock
                                watching.append([[act[1], set(), None, "ready", folder, False, None], None, None])
                            if ev[3] or (isinstance(res, dict) and res.get("backgroundTaskId")):
                                if on_pr(wait, act[1], folder):
                                    wait[5] = True
                                elif not prs.is_gone(act[1]):
                                    replaced(wait or last)
                                    marks = []
                                    wait, last = [act[1], set(entry[1]), None, "ready", folder, True, None], None
                        elif act and act[0] == "anchor" and not prs.is_gone(act[1], act[2]):
                            for hold in watching:
                                if act[3] and on_pr(hold[0], act[1], folder):
                                    if hold[1] is None and len(act) > 4:
                                        hold[2] = act[4]
                                    hold[1] = act[1]
                            # A push to a PR that a ready call marked ready moves a head no watch covers, even when that call has no result yet.
                            unwatched = (act[3] or ev[1] in blind["draft"]
                                         or (on_pr(wait or last, act[1], folder) and (wait or last)[3] == "ready"))
                            checkins = set(entry[1])
                            if len(act) > 5 and act[5]:  # a guess
                                moment, repo = parse_time(rec.get("timestamp")), prs.repo_for(act[1], act[2])
                                deletes = set(deleted.values())
                                named = {c for c in kinds if c not in unset and placed.get(c, (None,))[0] not in deletes
                                         and fires_after(c, moment) and checkin_waits_on(texts[c], act[1], strict=True)
                                         and not names_elsewhere(texts[c], act[1], repo)}
                                if on_pr(wait, act[1], folder):
                                    wait[1] = {c for c in wait[1] if (c in checkins or fires_after(c, moment))
                                               and not names_elsewhere(texts.get(c), act[1], repo)} | named
                                    wait[5] = True
                                    continue
                                checkins |= named
                            # An unwatched head also takes the place of another PR's covered wait, which keeps the Stop silent.
                            if (wait is None or wait[1] or (wait[0] == act[1] and wait[3] != "ready")
                                    or (unwatched and watched(wait) and not on_pr(wait, act[1], folder))):
                                if wait is not None and wait[3] == "ready" and wait[1]:
                                    parked = wait
                                replaced(wait or last)
                                marks = []
                                wait, last = [act[1], checkins, act[2], "draft", folder, unwatched, None], None
                            elif unwatched and on_pr(wait, act[1], folder):
                                wait[5] = True
                        elif act and act[0] == "open" and not prs.is_gone(act[1], act[2]):
                            # A running read is a draft wait's newer anchor: a check-in before it does not cover it.
                            if wait is None or (wait[3] == "draft" and (wait[1] or wait[0] == act[1])):
                                # A read of the PR whose draft wait the watcher covers keeps that cover, and a CI unknown or red line it read.
                                kept = wait is not None and wait[3] == "draft" and wait[0] == act[1]
                                kind, ended = ("coveredread", wait[5]) if kept else ("read", False)
                                replaced(wait or last)
                                marks = []
                                wait, last = [act[1], set(entry[1]), act[2], kind, folder, ended, None], None
                            elif not wait[0].isdigit() and wait[3] == "ready" and prs.names_wait(act[1], wait, folder):
                                wait[0], wait[2] = act[1], wait[2] or act[2]  # the read shows which PR the wait is on
                            # An open wait is kept: a read of its PR keeps its anchor and check-ins, and a read of another
                            # PR neither closes nor replaces it, since a wait ends only at its own closer.
                        elif act and wait is not None and wait[0] == act[1] and wait[3] in ("read", "coveredread"):
                            wait, last = None, wait  # the run the read opened ended: a completed read closes it as a green verdict does
                    continue
                if ev[0] == "appresult":
                    if ev[1] in apps:
                        app_call = apps.pop(ev[1])
                        app_watch(watch, *app_call, ev[2])
                        app_watch(bare_watch, *app_call, ev[2])
                    continue
                if ev[0] == "checkin":
                    kinds[ev[1]], texts[ev[1]] = ev[3], ev[2]
                    sent_at[ev[1]] = parse_time(rec.get("timestamp"))
                    for entry in tracked.values():
                        entry[1].append(ev[1])
                    # An enqueued PR has no open wait, so its own check-in joins the wait kept for its merge.
                    for number in checkin_prs(ev[2])[1] & set(queued):
                        for held_wait in queued[number]:
                            held_wait[1].add(ev[1])
                if ev[0] == "failed":  # the call did nothing: no merge happened and no cancel took effect
                    unset.add(ev[1])
                    deleted.pop(ev[1], None)
                    for entry in tracked.values():
                        entry[1] = [c for c in entry[1] if c != ev[1]]
                    pending = [c for c in pending if c[0] != ev[1]]
                    merged = [c for c in merged if c[0] != ev[1]]
                if ev[0] == "ready":
                    asked.add(ev[1])
                    marks.append([ev[2], wait and [wait[0], set(wait[1]), *wait[2:]], parked, ev[1]])
                    prs.place[ev[1]] = (ev[3], ev[4])
                    replaced(wait or last)
                    wait, last, parked = [ev[1], set(), ev[3], "ready", ev[4], ev[2] in blind["ready"], ev[2]], None, None
                    if any(number is not None and on_pr(wait, number, ev[4]) for _, number, _ in watching):
                        wait[5] = True  # the running watch holds the lock and reads the head the push left
                    elif not wait[5]:
                        watching.append([wait, None, None])
                    bare_watch.clear()
                    bare_refused.clear()
                    continue
                if ev[0] == "failed" and ev[2]:
                    ids = [m[0] for m in marks]
                    if ev[1] is not None and ev[1] in ids:  # a refused ready call marked nothing
                        i = ids.index(ev[1])
                        if i == len(marks) - 1:
                            wait = marks[i][1]  # its mark is the newest: the wait it found comes back
                        else:
                            marks[i + 1][1] = marks[i][1]  # a later ready call now found what this one found
                        del marks[i]
                if ev[0] in ("merge", "mergeany") and ev[3] == "now" and isinstance(ev[2], str):
                    id_marks.add(ev[2].encode())  # its result line may hold no CI word
                    if ev[0] == "merge" and ev[4]:
                        merged.append([ev[2], ev[1]])
                if ev[0] == "merge" and ev[3] == "now":
                    prs.merged(ev[1], ev[5])  # a merged or closed PR takes no more draft runs, and a push to it no wait
                if ev[0] == "mergeany" and ev[3] == "now":
                    prs.merged(None, ev[5])
                if ev[0] == "verdict" and watching and VERDICT_SHA.fullmatch(ev[2]):
                    # The watch that spoke has ended. It ends the hold of the PR its sha ties to, and the hold whose first
                    # push left that sha. A sha never seen ties to a hold only when the transcript names no other PR.
                    named = set(prs.opened) | asked
                    owners = [n for n in named if prs.ties_sha(n, ev[2])]
                    new = not prs.seen(ev[2])
                    watching = [hold for hold in watching if not (
                        (hold[2] is not None and sha_ties(ev[2], hold[2]))
                        or (any(on_pr(hold[0], n, hold[0][4]) for n in owners) if owners
                            else new and all(n == hold[0][0] or on_pr(hold[0], n, hold[0][4]) for n in named)))]
                if ev[0] == "verdict" and wait is not None and VERDICT_SHA.fullmatch(ev[2]):
                    head = prs.head_of(wait[0], wait[4])
                    if head is not None and not sha_ties(ev[2], head):
                        if prs.seen(ev[2]):
                            continue  # an older head, or another branch's: the verdict says nothing of this wait
                        # A sha never seen may be a newer head (a `git -C` push). With another PR
                        # opened or readied in the transcript it may be that PR's, so it then ends the cover but closes nothing.
                        if any(n != wait[0] for n in set(prs.opened) | asked):
                            if ev[1] not in ("red", "unknown"):
                                continue
                        else:
                            prs.add_head("pr", wait[0], ev[2])
                if ev[0] in ("merge", "mergeany", "undo", "verdict"):
                    marks = []  # the wait changed for another reason; a late refusal restores nothing
                if parked is not None and ev[0] in ("merge", "mergeany", "undo") and hits(parked, ev):
                    parked = None
                landing = ev[0] in ("merge", "mergeany") and ev[3] == "now" and ev[4]
                if landing and ev[1] in queued:
                    waits = queued.pop(ev[1])
                    for held_wait in waits:
                        pending += owed(ev, held_wait)
                    closing[ev[2]] = (ev[1], waits)
                if landing and ev[0] == "merge":
                    rowed = {row[2] for row in pending}  # a row of this turn keeps the PR it names
                    pending += [[ev[2], ev[1], c] for c in placed
                                if c in owing - rowed and ev[1] in checkin_prs(texts.get(c))[1]]
                target = wait if wait is not None else last
                if target is None:
                    continue
                elif ev[0] in ("merge", "mergeany", "undo") and hits(target, ev):
                    if ev[0] == "mergeany" and target[0].isdigit():
                        prs.readied.discard(target[0])  # a bare merge or close ends the PR that wait names
                    if ev[0] != "undo" and ev[4] and ev[3] == "now":
                        pending += owed(ev, target)
                    if landing:
                        number, waits = closing.get(ev[2], (ev[1] or target[0], []))
                        closing[ev[2]] = (number, waits + [target])
                    wait, last = None, (target if ev[3] == "dry" else None)  # a wait that names no number closes on any PR
                elif wait is None:
                    continue
                elif ev[0] == "checkin":
                    wait[1].add(ev[1])
                elif ev[0] == "failed":
                    wait[1].discard(ev[1])
                elif ev[0] == "verdict":
                    if ev[1] in ("red", "unknown"):
                        wait[5] = True  # ci_wake spoke and the run is not settled: the watcher's cover of this wait ended
                    if ev[1] == "red":
                        wait[1].clear()
                    elif ev[1] != "unknown":
                        wait, last = None, wait
            # A ready call on a PR read as merged or closed opened no wait: the wait it found comes back, as for a refused
            # call. Here, after the record's events, its folder or gh's repo line is read.
            while wait is not None and wait[6] is not None and prs.target(wait[0], wait[2]) in gone:
                i = next((i for i, mark in enumerate(marks) if mark[0] == wait[6]), None)
                if i is None:
                    wait = None
                else:
                    wait, parked = marks[i][1], marks[i][2]
                    del marks[i]
    gone = set(deleted.values())
    known = {pr for _, pr in merged}

    def done(c, pr):  # may a merge of pr list check-in c: it waits on no open agent, and each PR it names is known merged
        text, refs = checkin_prs(texts.get(c))
        if not refs and not (pr.isdigit() and names_pr(text, pr)) and any(names_agent(text, a) for a in agents):
            return False
        return refs <= known | {pr}

    once = {c: pr for _, pr, c in pending}  # two waits of one PR can hold the same check-in
    cancels = [(pr or "(this branch)", kinds.get(c), placed[c][0], placed[c][1]) for c, pr in once.items()
               if placed[c][0] not in gone and done(c, pr)]

    def target(w):  # the PR to read for the wait w, else None
        return prs.target(w[0], w[2]) if w[0].isdigit() else on_branch.get(w[6])

    # A check-in that another PR's wait also holds, open or a replaced draft, is still needed there: a parked wait's rows
    # leave it out, whatever PR its text names.
    needed = set()
    if parked:
        others = [*stale.items(), *([(wait[0], held(wait))] if wait else [])]
        needed = {c for pr, ids in others if pr != parked[0] for c in ids}
    live = []
    for w in (wait, parked):
        found = w and w[0].isdigit() and target(w)  # a wait with no number lists no cancel line
        if found:
            live.append((found, {c: (w[0], kinds.get(c), placed[c][0], placed[c][1]) for c in placed
                                 if c in held(w) and placed[c][0] not in gone and (w is wait or c not in needed)
                                 and checkin_waits_on(texts.get(c), w[0]) and done(c, w[0])}))
    open_pr = wait[0] if wait and not wait[1] else None
    # The CI watcher (hooks/ci_wake.py) wakes a local or desktop session on every verdict of a run that it watches: that of a
    # ready call (kind 'ready') or a draft create or push (kind 'draft'). That wait is covered and needs no check-in. A running read that replaced its
    # own PR's draft wait keeps that cover (kind 'coveredread'). Any other running read (kind 'read') is covered by no watch: no call that ci_wake watches
    # came before it for its PR, or a green verdict closed that wait first, and a rerun starts no watch. Wait[5] ends the cover: a CI unknown or
    # red line, an errored ready call, a push to a ready PR, or a ready call after such a push while the first watch holds the lock. A cloud session keeps the demand. Nothing here
    # reads more than the transcript: other_checks makes the PR reads.
    covered = bool(wait) and watched(wait)
    if covered:
        open_pr = None
    autofix = bool(wait) and wait[0] != "" and app_watches(watch, wait[0], wait[2])
    # A desktop wait of any kind that holds a check-in still needs Auto-fix, unless the app refused it for that PR. A draft or
    # read wait that holds its own check-in lists the ready wait a draft wait replaced (parked), then itself.
    # A bare ready call names no PR number, so its ask names '' and the caller prints "(this branch)": any
    # set_monitor or refusal since that ready call clears it.
    def owes(w):  # does the wait w still owe its Auto-fix ask?
        if not (desktop and w and w[1]):
            return False
        seen_watch, seen_refused = (bare_watch, bare_refused) if w[0] == "" else (watch, refused)
        return not app_watches(seen_watch, w[0], w[2]) and not app_refused(seen_refused, w[0], w[2])

    asking = ()
    if wait and wait[3] == "ready":
        asking = (wait,)
    elif wait and wait[1]:  # 'draft', 'read' or 'coveredread'
        asking = (parked, wait)
    asks = [(w[0], target(w)) for w in asking if owes(w)]
    # A desktop wait with no check-in whose PR the app refused Auto-fix for prints nothing. Only a wait that names a PR number
    # can show the refusal is its own. A later set_monitor that turned Auto-fix on keeps the block.
    if desktop and open_pr is not None and open_pr.isdigit():
        if not app_watches(watch, open_pr, wait[2]) and app_refused(refused, open_pr, wait[2]):
            open_pr = None
    # A covered desktop wait with no check-in asks for Auto-fix first: the watcher wakes on green, Auto-fix wakes on red. A wait
    # that holds a check-in is listed in asks, above.
    now_watch, now_refused = (bare_watch, bare_refused) if covered and wait[0] == "" else (watch, refused)
    ask_now = (wait[0], target(wait)) if (covered and not wait[1] and desktop
                                          and not app_watches(now_watch, wait[0], wait[2])
                                          and not app_refused(now_refused, wait[0], wait[2])) else None
    open_target = target(wait) if open_pr and open_pr.isdigit() else None
    return open_pr, cancels, live, desktop, autofix, asks, ask_now, open_target


def open_ci_wait(transcript):
    """The PR of a CI wait that is open with no check-in (see scan_ci_wait, read as a cloud session), or None. With no check-in tool names (the
    shared_names import failed) no check-in can be seen, so it returns None and Stop does not block every ready PR."""
    if not CI_CHECKIN_TOOLS:
        return None
    return scan_ci_wait(transcript)[0]


def cancel_line(cancels, now):
    """The one line that tells the session to delete the check-ins a merge left behind, or '' when each has fired
    (see has_fired). A ScheduleWakeup returns no id, so its line says so."""
    parts = []
    for pr, tool, rid, fire in cancels:
        if has_fired(fire, now):
            continue
        if rid:
            by = " with %sDelete" % tool[:-len("Create")] if str(tool).endswith("Create") else ""  # CronCreate is deleted by CronDelete
            parts.append("PR %s: delete the %s check-in %s%s" % (pr, tool, rid, by))
        else:
            parts.append("PR %s: the %s check-in cannot be deleted by id; when it wakes this session, say the PR is done and stop"
                         % (pr, tool))
    return ("The CI wait of this turn is closed. " + "; ".join(parts) + ".") if parts else ""


MAIL_WAIT_REMEDY = ("This cloud session has no live mail waiter, so no new mail wakes it (decision session-messages). "
                    "Run `~/.claude/bin/mail wait` with run_in_background true and timeout 7200000, then stop. If it ended "
                    "with exit 2, or ended twice with exit 3, do not start it again: stop.")
# settings.json gives the Stop entry no timeout, so the app's command-hook limit applies, not a short cut. The busy
# check's lsof read and each gh read stop only on a hang (decision hang-stop).
SESSION_CWD = None  # the Stop payload's cwd: where pr_state runs gh for a PR with no named repo and no call folder


def pr_read(repo, number, folder=None):
    """The words of one `gh api` read of a PR: its state, the merge time when merged, then draft=, base=, default= and head=.
    repo and folder as pr_state takes them. A read that fails raises."""
    if not PR_NUMBER.match(str(number)) or (repo is not None and not REPO_SLUG.match(repo)):
        raise ValueError("PR or repo name unreadable")
    if folder and not os.path.isdir(folder):
        raise OSError("the folder of the call is gone")  # another folder's repo may hold another PR of that number
    cwd = folder or (SESSION_CWD if SESSION_CWD and os.path.isdir(SESSION_CWD) else None)
    import git_reads  # the one home of the silence window
    code, out, stopped = _nowindow.run_until_hang(
        [_nowindow.resolve_program("gh"), "api", "repos/%s/pulls/%s" % (repo or "{owner}/{repo}", number), "--jq",
         '[.state, (.merged_at // ""), "draft=\\(.draft)", "base=\\(.base.ref)", "default=\\(.base.repo.default_branch)", "head=\\(.head.sha)"] | join(" ")'],
        hang=git_reads.silence_window(), cwd=cwd, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if stopped:
        raise OSError("gh api stopped on a hang")
    if code != 0:
        raise OSError("gh api exited %d" % code)
    return out.split()


def pr_state(repo, number, folder=None):
    """'open', 'merged' or 'closed' for a PR, read from GitHub REST with one `gh api` call (a read by number, never a
    search). repo is owner/name, or None for the repo of folder, the folder a ready call ran in, else of the session's cwd.
    Raises when the read fails: no gh, a folder that is gone, a hang, a non-zero exit or an answer that is none of the
    three. stop() calls it only for a CI wait with a PR number: one it would block on, one with an unfired check-in to
    cancel, or one a desktop Auto-fix ask would name. It reads each PR once per Stop."""
    words = pr_read(repo, number, folder)
    if words[:1] == ["open"]:
        return "open"
    if words[:1] == ["closed"]:
        return "merged" if any("=" not in word for word in words[1:]) else "closed"
    raise ValueError("gh api answered neither open nor closed")


TRANSCRIPT_AGENT_ID = re.compile(r"[\w-]+\Z")  # an id safe to put in a transcript file name
TAIL_BYTES = 64 * 1024  # the first read of an agent transcript's end; it doubles to hold the last record
TAIL_MAX = 32 * 1024 * 1024
AGENT_REMEDY = "Stop it, then resume it by name, or send a fresh reviewer the prior report."
AGENT_CHECKIN_AHEAD = 30  # minutes: the longest delay a check-in may be set with and still count
AGENT_CHECKIN_REMEDY = ("A background agent that runs this long needs one check-in (decision stall-watch). For each, set one "
                        "one-time send_later check-in, at most %d minutes ahead, whose text names its agent id, then stop. "
                        "At the check-in, read the last records of its transcript, then stop it or tell the owner."
                        % AGENT_CHECKIN_AHEAD)
# The same for a desktop session, which has no send_later: the timer is DESKTOP_TIMER.
AGENT_CHECKIN_REMEDY_DESKTOP = ("A background agent that runs this long needs one check-in (decision stall-watch). For each, "
                                "set one one-time check-in, at most %d minutes ahead, whose text names its agent id: %s. "
                                "Then stop. At the check-in, read the last records of its transcript, then stop it or tell "
                                "the owner." % (AGENT_CHECKIN_AHEAD, DESKTOP_TIMER))


def checkin_minutes_ahead(when, text):
    """How many minutes ahead a check-in set at epoch seconds when asks to wake, read by
    lint/_transcript.py checkin_wait_minutes, the one home of the reader (delay_minutes, delaySeconds, `run_once_at` and `at`; an
    offset-less `at` reads in the local_time clock's offset). text is the check-in's input as JSON. None when it holds none that reads: a
    check-in of another tool, or an unreadable value, is not judged here."""
    try:
        lint = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lint")
        if lint not in sys.path:
            sys.path.append(lint)  # appended: a lint module never shadows a hooks module
        import _transcript
        import local_time  # the one home of the clock, as in the guard's ci_wait_minutes
        return _transcript.checkin_wait_minutes(json.loads(text), when, local_time.clock().tzinfo)
    except Exception:  # an input that does not read is not judged
        return None


def checked_in(agent, crossed, sent):
    """True when a check-in names the agent id as a whole token, was set at most AGENT_CHECKIN_AHEAD minutes ahead,
    and fires at or after crossed (epoch seconds). Its fire time is the one its result gave (a CronCreate), its minutes
    ahead then rounded, since a cron fires on a whole minute; else its call time plus its minutes ahead (its
    delay_minutes, delaySeconds, `at` or `run_once_at` time). So a check-in made before the crossing that fires after it
    counts, and one that fired before it does not. sent is the (time, input text, fire time) triples of scan_jobs's
    keep_waiting read. A check-in with no readable time never counts: it may be older than the crossing."""
    for when, text, placed in sent:
        if when is None or not names_agent(text, agent):
            continue
        if placed is None:
            ahead = checkin_minutes_ahead(when, text) or 0  # a check-in with no reading fires at its call time
            fire = when + ahead * 60
        else:
            fire, ahead = placed, round((placed - when) / 60)
        if ahead <= AGENT_CHECKIN_AHEAD and fire >= crossed:  # a delay over the limit never counts, however late the Stop
            return True
    return False


def audit_hold_agent(call):
    """The audit agent's id while the compaction-audit hold (flag `sent` or `paused`) holds the session, else None. The hold
    is the only block while it holds, so a long-agent block does not ask for a second check-in on the audit agent
    (decision precompact-handoff, item 21). Loaded by name and read only for an agent that has run past
    AGENT_LONG, so an ordinary Stop starts no read. Never raises."""
    try:
        import reread_check
        sid = call.get("session_id")
        if reread_check.audit_flag_state(sid) in (reread_check.AUDIT_SENT, reread_check.ph.AUDIT_PAUSED):
            return reread_check.audit_agent(call)
    except Exception:
        pass
    return None


def agent_transcripts(session, agent, output):
    """The paths of a background agent's transcript, in the order to try: beside the session file
    (<dir>/<stem>/subagents/agent-<id>.jsonl), then the launch's outputFile. An id with a separator
    has no path beside the session."""
    paths = []
    if TRANSCRIPT_AGENT_ID.match(agent):
        paths.append(own_session.agent_transcript_path(session, agent))
    if output and output not in paths:
        paths.append(output)
    return paths


def open_call(path, size):
    """True when any tool_use in the read window has no tool_result yet: the agent is in
    one long call, not stalled. Reads only the end of the file: TAIL_BYTES, doubled until the window
    holds a whole last record (the first line of a window that starts mid-file is cut and dropped).
    An empty file, or one with every tool_use answered, is not an open call."""
    window = TAIL_BYTES
    with open(path, "rb") as f:
        while True:
            start = max(0, size - window)
            f.seek(start)
            lines = f.read(size - start).split(b"\n")
            if start > 0:
                lines = lines[1:]
            lines = [l for l in lines if l.strip()]
            if lines or start == 0 or window >= TAIL_MAX:
                break
            window *= 2
    pending = set()
    for line in lines:
        try:
            rec = json.loads(line)
            content = rec["message"]["content"]
            if not isinstance(content, list):
                continue
            for b in content:
                if not isinstance(b, dict):
                    continue
                if rec.get("type") == "assistant" and b.get("type") == "tool_use":
                    pending.add(b.get("id"))
                elif rec.get("type") == "user" and b.get("type") == "tool_result":
                    pending.discard(b.get("tool_use_id"))
        except Exception:  # a bad or half-written line is skipped
            continue
    return bool(pending)


def stop():
    try:
        call = json.load(sys.stdin)
        active = call.get("stop_hook_active") is True
    except Exception:  # guard-hooks-fail-closed: a failed check prints nothing and does not block
        return 0
    try:  # decision one-driver: the main loop's turn ended, so its own holds end, after a blocked Stop too
        import guard_holder
        guard_holder.release_main(call)
    except Exception:  # a fault here never changes what this hook prints
        pass
    global SESSION_CWD
    SESSION_CWD = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    queue = Unqueued()
    out = {}
    if active:  # the run after a block: only the green, unqueued check speaks again, so one nag does not end the turn
        try:
            scan_ci_wait(call["transcript_path"], is_cloud(), unqueued=queue)
        except Exception:  # guard-hooks-fail-closed: a failed check prints nothing and does not block
            return 0
    else:
        out = other_checks(call, queue)
    try:
        unqueued = unqueued_reason(call, queue, float(os.environ.get("STALL_WATCH_NOW") or time.time()))
    except Exception:  # guard-hooks-fail-closed: a failed check does not block
        unqueued = None
    if unqueued:
        out["decision"] = "block"
        out["reason"] = (out["reason"] + " " + unqueued) if "reason" in out else unqueued
    if out:
        # Imported here: the --hook path runs on every tool call and needs none of report_guard.
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lint"))
        try:
            import report_guard  # the one home of the Stop output and its correction line
        except Exception:  # no lint folder beside this hook, or a broken report_guard: the block still prints, without the correction tail
            print(json.dumps(out))
        else:
            report_guard.emit_stop(out, refused=(unqueued,) if unqueued else (), session=call.get("session_id"))
    if out.get("decision") != "block":  # a blocked Stop saves no state; the Stop after it does
        try:
            import session_state  # imported here: only a Stop needs it
            session_state.save(call, session_state.STOP, busy=lambda: runs_jobs(call["transcript_path"]))
        except Exception as e:  # a state save never fails a Stop
            print("stall_watch: state: %s" % e, file=sys.stderr)
    return 0


def runs_jobs(transcript):
    """True while an agent or a workflow of the session is open. False when no finished one can be told apart."""
    if not TASK_NOTIFICATION_TAG:
        return False
    flows = set()
    jobs = scan_jobs(transcript, keep_waiting=True, flows=flows)
    return bool(flows) or any(spec[4] for spec in jobs[0].values())


def open_wait_reason(pr, target, state, remedy):
    """The block of an open wait with no check-in. pr is '' for a wait that names no number, which is not read. target is
    the PR read, or None when there is no place to read it; state is None when that read failed."""
    name, unknown = pr or "(this branch)", ""
    if target:
        repo, folder = target[0], target[2]
        name += " of %s" % repo if repo else " of the repository in %s" % folder if folder else ""
        if state is None:
            unknown = "GitHub could not be read for this PR, so whether it is still open is unknown. "
    elif pr:
        unknown = "The transcript does not show which repository it is in, so whether it is still open is unknown. "
    return ("PR %s has a CI run to wait on (it is marked ready, it is a draft this session opened or pushed to, or its "
            "checks read as still running) and no check-in is set (decision ci-wait-reads-run-status). %s%s"
            % (name, unknown, remedy))


def other_checks(call, queue):
    """The Stop output of every check but the green, unqueued one. It fills queue from the transcript in the same pass."""
    out = {}
    jobs = None  # scan_jobs's answer: one read serves the cancel line (the open agents) and the job rows
    flows = set()
    try:
        if TASK_NOTIFICATION_TAG:
            jobs = scan_jobs(call["transcript_path"], keep_waiting=True, flows=flows)
    except Exception:  # the job rows read it again, and print nothing if that fails too
        pass
    desktop = False  # scan_ci_wait returns the flag and this assigns it; a failed scan leaves it False, so the plain remedy prints
    try:
        now = float(os.environ.get("STALL_WATCH_NOW") or time.time())
        if CI_CHECKIN_TOOLS:  # with no tool names no check-in can be seen, so no wait is read
            agents = [job for job, spec in jobs[0].items() if spec[4]] if jobs else ()
            pr, cancels, live, desktop, autofix, asks, ask_now, open_target = scan_ci_wait(
                call["transcript_path"], is_cloud(), agents, queue)
            states = {}  # (repo, PR, folder) -> pr_state's answer, None when the read failed

            # The GitHub reads of a Stop. A wait the transcript left open or parked may have been merged by hand.
            def state_of(repo, number, folder):
                folder = None if repo else folder  # a named repo reads the same from any folder
                key = (repo, number, folder)
                if key not in states:
                    try:
                        states[key] = pr_state(repo, number, folder) if folder else pr_state(repo, number)
                    except Exception:  # a read that failed is unknown: the wait stays as the transcript left it
                        states[key] = None
                return states[key]

            def gone(target):  # merged or closed by hand: no run to wait on. A wait with no target is not read.
                return target is not None and state_of(*target) in ("merged", "closed")

            # The PR to ask for may be merged: scan again without it, until the wait left is open or unread, or none is.
            # The cancel lines stay the first scan's. A rescan takes no queue, which would count its blocks twice.
            merged_targets = set()
            while pr is not None and gone(open_target):
                if open_target in merged_targets:
                    pr = None
                    break
                merged_targets.add(open_target)
                pr, _, _, desktop, autofix, asks, ask_now, open_target = scan_ci_wait(
                    call["transcript_path"], is_cloud(), agents, gone=frozenset(merged_targets))

            # Read only when a check-in not yet fired could need deleting, or a desktop Auto-fix ask could name the PR.
            # A merged PR with an unfired check-in prints its cancel line, once for each check-in.
            listed = set()
            for target, kept in live:
                if any(not has_fired(c[3], now) for c in kept.values()) and state_of(*target) == "merged":
                    cancels = cancels + [row for c, row in kept.items() if c not in listed]
                    listed.update(kept)
            if ask_now is not None:
                ask_now = None if gone(ask_now[1]) else ask_now[0]
            ask_autofix = next((name for name, target in asks if not gone(target)), None)
            if pr is not None:
                out["decision"] = "block"
                out["reason"] = open_wait_reason(pr, open_target, state_of(*open_target) if open_target else None,
                                                 (CI_REMEDY_DESKTOP_WATCHED if autofix else CI_REMEDY_DESKTOP) if desktop else CI_REMEDY)
            elif ask_autofix is not None or ask_now is not None:
                ask = ask_autofix if ask_autofix is not None else ask_now
                out["decision"] = "block"
                out["reason"] = "PR %s has a CI run to wait on, and this desktop session has no Auto-fix confirmed on for it (decision ci-wait-reads-run-status). %s" % (
                    ask or "(this branch)", CI_REMEDY_DESKTOP_AUTOFIX % (ask or "(this branch)"))
            # additionalContext reaches the model; a top-level systemMessage is shown to the owner only
            line = cancel_line(cancels, now)
            if line:
                out["hookSpecificOutput"] = {"hookEventName": "Stop", "additionalContext": line}
    except Exception:
        pass
    try:
        if not TASK_NOTIFICATION_TAG:  # every finished job would look open: list none
            raise ValueError("no task-notification tag")
        now = float(os.environ.get("STALL_WATCH_NOW") or time.time())
        quiet = float(os.environ.get("STALL_WATCH_QUIET") or DEFAULT_QUIET)
        base = os.environ.get("STALL_WATCH_OUTPUT_BASE")
        long_age = float(os.environ.get("STALL_WATCH_LONG") or AGENT_LONG)
        rows, quiet_shells, long_rows = [], {}, []  # quiet_shells: row index -> the output file of that shell job
        open_jobs, prev_stop = jobs or scan_jobs(call["transcript_path"], keep_waiting=True)

        def read_job(job, spec):  # one job's rows; a raise here costs that job's rows only
            path, note, (named, cwd, unresolved), began, agent, pause, desc, sent, waiting = spec
            until = " | until: " + note if note else ""
            unread = " (launch time unread: the agent's age is not known, so the long-run check could not run)" if agent and began is None else ""
            real = path
            if path and base:
                real = os.path.join(base, re.split(r"[\\/]", path)[-1])
            if CI_CHECKIN_TOOLS and agent and began is not None and now - began >= long_age and not checked_in(job, began + long_age, sent) \
                    and job != audit_hold_agent(call):
                long_rows.append('Agent "%s" (%s) has run %d min and has not finished%s.' % (
                    desc or "no description", job, (now - began) // 60,
                    "; it " + AGENT_WAITING_TEXT if waiting and AGENT_WAITING_TEXT else ""))
            st = None
            for real in (agent_transcripts(call["transcript_path"], job, real) if agent else [real]):
                try:
                    st = os.stat(real)
                    break
                except (OSError, TypeError, ValueError):  # TypeError: no path recorded; ValueError: NUL in path
                    continue
            if st is None:
                if prev_stop is not None and began is not None and began <= prev_stop:
                    return  # started before the previous Stop, which listed it
                what = "transcript" if agent else "output file"
                rows.append("%s: unknown, %s not found: %s%s%s" % (
                    job, what, path or "(path not recorded)", until, (" " + AGENT_REMEDY if agent else "") + unread))
                return
            idle = now - st.st_mtime
            if agent:  # a transcript has no named logs; one long tool call is not a stall
                if not waiting and idle >= quiet and not (prev_stop is not None and now - idle + quiet <= prev_stop):
                    try:
                        busy = open_call(real, st.st_size)
                    except OSError:
                        busy = False
                    if not busy:
                        # an unread launch time leads the row, so the long-run check's gap is named, not buried
                        rows.append("%s: background agent, %sno activity for %ds: %s%s %s" % (
                            job, "launch time unread, " if unread else "", idle, real, until, AGENT_REMEDY + unread))
                        return
                if unread:  # its age is unknown, so the long-run test could not run: say so, once
                    rows.append("%s: background agent, %s" % (job, unread.strip(" ")[1:-1]))
                return
            watched = [p for p in named if os.path.isabs(p) or cwd]
            unwatched = list(unresolved) + [p for p in named if p not in watched]
            for mark in log_marks(watched, cwd).values():
                if mark:  # a named log the job still writes keeps it off the list
                    idle = min(idle, now - mark[1])
            job_quiet = quiet + pause  # a planned pause is silent by design, as in the hook's watcher
            if idle >= job_quiet:
                if prev_stop is not None and now - idle + job_quiet <= prev_stop:
                    return  # its stall crossed before the previous Stop, which listed it
                miss = " (named log not watched, its directory is unknown: %s)" % ", ".join(unwatched) if unwatched else ""
                quiet_shells[len(rows)] = real
                rows.append("%s: no output for %ds: %s%s%s" % (job, idle, path, until, miss))
        for job, spec in open_jobs.items():
            try:
                read_job(job, spec)
            except Exception as exc:  # one job that does not read never hides the rows of the others
                rows.append("%s: unread, the check could not read this job (%s); stop it or tell the owner" % (job, type(exc).__name__))
        if long_rows:
            reason = " ".join(long_rows) + " " + (AGENT_CHECKIN_REMEDY_DESKTOP if desktop else AGENT_CHECKIN_REMEDY)
            out["decision"] = "block"
            out["reason"] = (out["reason"] + " " + reason) if "reason" in out else reason
        busy = busy_outputs(list(quiet_shells.values()))  # a job whose process tree burns CPU is not quiet
        rows = [r for i, r in enumerate(rows) if quiet_shells.get(i) not in busy]
        if rows:
            head = "Background jobs still running and quiet: stop it or tell the owner."
            if "| until: " in "".join(rows):
                head += " Say whether each until condition is met."
            out["systemMessage"] = "\n".join([head] + rows)
    except Exception:  # guard-hooks-fail-closed: a failed check prints nothing and does not block
        pass
    try:
        if is_cloud() and not call.get("agent_id") and os.environ.get("MAILBOX_REPO"):
            import mail  # only this check needs it, and the --hook path runs on every tool call
            if mail.lacks_waiter(os.environ, call.get("session_id"), call.get("cwd"), time.time()) \
                    and not audit_holds(call):
                out["decision"] = "block"
                out["reason"] = (out["reason"] + " " + MAIL_WAIT_REMEDY) if "reason" in out else MAIL_WAIT_REMEDY
    except Exception:  # guard-hooks-fail-closed: a failed check prints nothing and does not block
        pass
    try:  # the title backstop: a stale `bz`, or a title out of form (decision session-title-status)
        import title_status  # imported here: only a Stop needs it
        idle = jobs is not None and not flows and not any(spec[4] for spec in jobs[0].values())
        line = title_status.stop_line(call["transcript_path"], idle)
        if line and not audit_holds(call):
            out["decision"] = "block"
            out["reason"] = (out["reason"] + " " + line) if "reason" in out else line
    except Exception:  # advisory: a title is never worth a failed Stop
        pass
    return out


def main(argv):
    if argv[:1] == ["--hook"]:
        return hook()
    if argv[:1] == ["--stop"]:
        return stop()
    opts = {"--quiet": DEFAULT_QUIET, "--watch-pid": None, "--log": None, "--beat": None,
            "--log-fd": None, "--beat-fd": None}
    also, unwatched = [], []
    for i in range(0, len(argv) - 1, 2):
        if argv[i] == "--also":
            also.append(argv[i + 1])
        elif argv[i] == "--unwatched":
            unwatched.append(argv[i + 1])
        elif argv[i] in opts:
            opts[argv[i]] = argv[i + 1]
    if not opts["--watch-pid"] or not opts["--log"]:
        print(__doc__)
        return 2
    return watch(int(opts["--watch-pid"]), opts["--log"], float(opts["--quiet"]), also, opts["--beat"],
                 opts["--log-fd"], opts["--beat-fd"], unwatched)


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
