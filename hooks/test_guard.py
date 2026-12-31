#!/usr/bin/env python3
"""Cases for hooks/guard.py. Standard library only, and no test runner.

Run it from the repository root:

    python hooks/test_guard.py

GUARD_TESTS=windows-slice runs only the cases tagged for Windows (see WINDOWS_SHAPE below);
GUARD_TESTS=macos-slice runs only the cases that reach a darwin arm (see MACOS_REACH); unset
runs every case. Any other value stops the run before a case runs.

GUARD_FAMILY=<name> runs only one family of cases (FAMILIES, at the top of this file). An unknown
name, or a filter that matches no case, fails the run. GUARD_TIMING=1 prints what each fixture
block cost.

GUARD_HOLDER_RECORD=<path> names the file the run writes the pid of each holder the kill cases start to, as its
reap starts and before it signals any holder (test_guard_beat.py reads it). The holders are stopped on a normal
return, sys.exit, an uncaught exception, KeyboardInterrupt, SIGTERM (which exits 143) and SIGHUP (which exits 129, unless the run started with HUP ignored). SIGKILL, os._exit and any other fatal signal
run no code, so they leave the holders running. A holder that cannot be stopped is named on stderr.

Rule matching is exact. A deny or ask case passes only when the rule its reason prints (the text before the reason's
first ": ") is the case's rule, and a deny or ask case that names no rule fails. GUARD_RULE_EXACT=report is the
non-failing read: it fails no rule check, so a case whose rule does not match still passes or fails on its verdict
alone. Both modes print a rule-mismatch line for each case whose printed rule is not its rule, a rule-unset line for each
deny or ask case that names no rule, and a rule-total line. GUARD_RULE_EXACT=exact is the default; any other value
stops the run before a case runs.

GUARD_HEARTBEAT=<seconds> sets the quiet time after which the run prints a progress line to stderr,
and appends it to STALL_WATCH_BEAT when that is set (default 60; a number above 0). A run that prints
nothing for minutes is cut by the stall watch. A malformed value stops the run before a case runs.

GUARD_SHARD=<i>/<n> or GUARD_SHARD=<i>-<n> runs every n-th selected case, starting at the i-th
(1-based), after the other filters. The n shards of one selection are disjoint and together hold
every case, so CI can split the suite across jobs and drop none. A malformed value stops the run
before a case runs.

GUARD_JOBS=<k> runs this run's cases as k processes at once: shard i/n over k is the shards (i + j*n)/(n*k) for j = 0
to k-1, each this file started again with GUARD_JOBS=1. A part keeps that GUARD_SHARD value as its label. On Windows
the parts divide the shard's cases so that one alone, the first, holds every log check that builds all fixtures
(split_over in testing/shards.py), so there the label alone does not rerun a part. Elsewhere each part takes the
plain cut of its label (FULL_BUILD_COST). A red part's line prints the variables that rerun it. Unset, k is the CPU count when GITHUB_ACTIONS is true,
GUARD_SHARD is set and none of MUTATE_ONLY, GUARD_SECTION_DIR, GUARD_SECTIONS, GUARD_FAMILY and GUARD_TESTS is; else 1.
The parts' stdout lines print unchanged as they come, one opt-in SKIP row once, and the parent's summary comes last with
the sums. The parent exits 1 when a part exits non-zero or ends with no summary, when the parts select different case
counts, or when their shares do not add up to the shard's. A malformed value, or k above 1 with MUTATE_ONLY or
GUARD_SECTIONS, stops the run before a case runs.

MUTATE_ONLY=<case text> runs only the cases whose name holds the text: a substring, with commas part of the
name and no list syntax. It combines with GUARD_FAMILY and GUARD_SHARD in that order: family, then shard, then
name. It builds the lazy fixtures only for the cases it runs. The eager fixtures (build_fixtures() and
_start_ghdev_check(), run at import) are built on every run. A name that matches a log check's label builds
every lazy fixture except the diff and conflict-markers repos, unless that check is in FIXTURELESS_CHECKS. It
fails with `ran 0 cases` when nothing matches, and prints the selected names, one `selected: <name>` line each.
The "cases selected to run" count and the "case N of M" beat count the cases left after the name filter. With
GUARD_SHARD, that count is the shard's share of the named cases, and a shard that holds none of them fails with
`ran 0 cases`.

A named GUARD_FAMILY whose every check skips on this system (a POSIX-only family on Windows) exits 77, the code
of a test that could not run here, and not 1.

GUARD_SECTION_DIR=<folder> reads the section files from that folder instead of tests/guard/. A folder with no
section file, or with a set that lint/_guard_sections.py faults (two files that share a `# section <n>` number,
or a name whose number disagrees with its header), stops the run before any case.

Each case drives the guard as Claude Code drives it: one JSON object on stdin, and the decision read
back off stdout. An empty stdout is an allow. Anything else is parsed for permissionDecision.

BOTH DIRECTIONS ARE PINNED. A guard is exactly the wrong thing to change untested. Too loose and a
protected file is lost. Too tight and every session routes around it, which is the failure that
actually happened in both of the repositories this guard is ported from. So each GREEN case here is
as load-bearing as each RED one.

The cases come from two working guards and their own test suites:

  job-cost-reporting  harness/test_guard.py        the shared-tree cases
  q_max               harness/tests/guard.test.mjs the environment and frozen-path cases

Two literals are assembled from parts, so that this file cannot trip the guard it tests.
"""

import ast  # noqa: F401  the section files use it
import atexit
import contextlib  # noqa: F401  the section files use it
import hashlib  # noqa: F401  the section files use it
import io  # noqa: F401  the section files use it
import json  # noqa: F401  the section files use it
import math
import os
import re
import shutil
import signal
import stat  # noqa: F401  the section files use it
import subprocess  # noqa: F401  the section files use it
import sys
import tempfile  # noqa: F401  the section files use it
import threading  # noqa: F401  the section files use it
import time
import uuid  # noqa: F401  the section files use it
from collections import namedtuple  # noqa: F401  the section files use it
from datetime import datetime, timedelta, timezone  # noqa: F401  the section files use it
from html.parser import HTMLParser  # noqa: F401  the section files use it
from unittest import mock  # noqa: F401  the section files use it

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
# GUARD_UNDER_TEST points the suite at another copy of the guard, such as a `.bak` copy carrying
# one mutation. A mutation test then needs no copy of this file, so the cases cannot drift from the
# cases that pass.
GUARD = os.environ.get("GUARD_UNDER_TEST") or os.path.join(HERE, "guard.py")


def guard_start(guard=None):
    """The argv that starts a guard the way settings.json does: hooks/launch_guard.py beside it when that file is
    there, else the guard itself. Every case that starts a guard calls this, so the suite and the live hook cannot
    drift (test_guard_beat.py pins the command string to the launcher)."""
    guard = guard or GUARD
    launcher = os.path.join(os.path.dirname(guard), "launch_guard.py")
    return [sys.executable, launcher if os.path.isfile(launcher) else guard]


sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: this runner's own run folder (lint/_test_temp.py)
# The runner's imports of the guard and its modules take a cache root of this run's own. The loader cases of
# hooks/test_guard_beat.py count the guard starts' compiles in the cache root they name, so the runner must neither
# write that cache nor read it: a corrupt cache there would stop this import before any case.
RUNNER_RUN = _test_temp.run_folder()
sys.pycache_prefix = os.path.join(RUNNER_RUN, "pyc")
atexit.register(shutil.rmtree, RUNNER_RUN, True)
from precompact_handoff import PREMISE_KINDS  # noqa: E402,F401  the one home of the premise kinds
import precompact_handoff as ph  # noqa: E402,F401  the one home of the handoff and flag paths
import local_time  # noqa: E402,F401  the one home of the inbox paths
import _nowindow  # noqa: E402  the one home of a child start with no console window
import mutate_shared  # noqa: E402,F401  module_files: every module a copied guard may import
import _guard_sections  # noqa: E402  the one home of the section folder, header read and faults
sys.path.insert(0, os.path.join(HERE, "..", "testing", "case_times"))
import case_times  # noqa: E402  the one home of per-case times (testing/case_times/, decision per-case-times)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))  # the lease record fixtures the roster sections import (testing/lease_fixture.py)
from shards import split_over  # noqa: E402  how a shard's parts divide it (testing/shards.py)

# Assembled, so this file never holds the token whole.
ENV = "." + "env"
VCS = "g" + "it"
# The settings file sets the agent model to sonnet (decision agent-model-cap), and every guard run in
# this suite inherits that. A case that tests the unset or empty default names its own `env`.
os.environ["CLAUDE_CODE_SUBAGENT_MODEL"] = "sonnet"
CI_RUN = os.environ.get("GITHUB_ACTIONS") == "true"  # read before the line below sets it
# A local Mac requires the compile queue for a build or test shell (rule load-brake), so a case of another family that expects such a
# command to pass would read the host. The suite runs with the queue off, as in CI; the load-brake cases clear this in lb_run.
os.environ["GITHUB_ACTIONS"] = "true"


def _guard_constant(name, path=GUARD):
    """The string value of the module-level constant `name` in `path`, read with the ast: the guard is not imported
    here, so this runs before any section loads. A constant that is not there stops the run, so a rename cannot
    leave the harness clearing nothing."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=path)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                return node.value.value
    sys.exit("fixture setup failed: %s has no string constant %s, the name the harness clears" % (path, name))


# The Workflow default is the model a no-model Workflow agent() call is served. The shell may export it (settings.json
# does), so the harness clears it here, under the name the guard reads. The name lives in the agent-spawn family module
# beside GUARD, not in GUARD. A case that needs it sets it through its own `env`, so no verdict depends on the shell that
# starts the run.
AGENT_SPAWN = os.path.join(os.path.dirname(GUARD), "guard_agent_spawn.py")
os.environ.pop(_guard_constant("ROLE_WORKFLOW_MODEL_ENV", AGENT_SPAWN), None)
# A cloud session's own id would bind cases to a lane; a case that needs one sets it through its own `env`.
os.environ.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)

# An `added` before the placement cutoff, so a section's item is not judged as a new set (rule item-placed). The sections run
# in this module's globals, and test_guard does not import test_call_judge (an import there makes and sweeps a run folder).
FIXTURE_ADDED = "2026-11-01T09:00:00-06:00"
CASES = []

# GUARD_TESTS=windows-slice keeps only the cases tagged "windows": the ones that reach Windows-only
# guard code. GUARD_TESTS=macos-slice keeps only the cases tagged "macos": the ones that reach a darwin
# arm (MACOS_REACH). Unset or empty keeps every case. Any other value stops the run before a case runs.
GUARD_TESTS_MODES = ("", "windows-slice", "macos-slice")
# The tag each slice keeps. The windows slice also keeps the log checks in WINDOWS_CHECKERS. The macOS
# slice also keeps each log check whose family reaches a darwin arm. A log check has no session, so only
# a case reaches the session row.
SLICE_TAG = {"windows-slice": "windows", "macos-slice": "macos"}

# GUARD_FAMILY=<name> keeps only the cases of one family, so a change to one rule runs in that
# family's time. A case takes the family of the nearest FAMILY line above it (one per section),
# except a case named "rm-var", which is its own family wherever it sits. An unknown name stops the
# run before any fixture is built, and the message lists these names.
FAMILIES = {
    "shared-tree": "stash, reset, restore, checkout and the subject read",
    "branch-worktree": "branch delete and worktree remove/prune",
    "two-worktrees-one-branch": "a checkout, switch or worktree add that would take a branch another worktree of the clone holds is refused; the forms that take no such branch, and the holder's own checkout, pass",
    "worktree-home": "rule 0: an agent's shell call outside its recorded home, and the path forms it reads",
    "common-dir-by-file": "the git common directory read from files: it equals git's answer, a fallback to git is counted, and no repo gives None",
    "pointer-edit": "the pointer checkout's own files: a Write, Edit, MultiEdit or NotebookEdit into them is refused, naming EnterWorktree; its .git, a linked worktree, a target outside it, a stood-down pointer and the read tools pass",
    "session-home": "rule session-home: a session whose worktree is gone is refused a write into the primary checkout; its record and its cost",
    "scratchpad-owner": "rule scratchpad-owner: an agent that runs a script another agent of its session wrote into the shared scratchpad is refused; the write-time record, the run forms, the passes, the reads and the cost",
    "pointer": "the pointer HEAD checkout",
    "hand-made-worktree": "a worktree made by hand outside the agent home folder",
    "kill": "machine-wide kills and detached launches",
    "stream": "live streams, narrating commands, ln -s, waiter loops and background end conditions",
    "write": "the silent write",
    "readonly-shell-write": "a read-only agent's shell write: a redirect, tee, touch or mktemp, in the shell or inside an ssh command, is refused; its own scratchpad, the null devices, the reads, a writing role and a call with no agent pass",
    "push-delete": "push and delete",
    "force-push-main": "the default-branch forms: a non-forced push that writes the default branch is refused under force-push, its reason names the default branch and the lane-branch remedy and carries no lease retry; the forced pushes to other branches, a delete of the default branch, the agent and all-branch refusals, and the passes keep their own rules",
    "linked-node-modules": "a dependency install or a recursive delete through a node_modules that is a link",
    "env": "environment files",
    "gh-token-print": "a session tool call that prints GH_TOKEN or lists the environment is refused",
    "argv": "process arguments: a ps, pgrep or /proc form that prints other processes' full arguments is refused; pid-and-name forms, quoted or heredoc text and the guard's own readers pass",
    "git-env": "a command that sets GIT_DIR, GIT_WORK_TREE or GIT_INDEX_FILE",
    "hook-bypass": "a git commit, merge or push that skips the git hooks: core.hooksPath on the command or in the environment, --no-verify, and -n on commit; the mutation tool's own exemption",
    "merge": "merge into main, draft pull requests and the merge guard",
    "merge-bare-call": "a bare script call of merge/merge.py is refused; run the merge tool `merge <pr> ...`",
    "lane-may-mark-ready": "a lane marks its own lane PR ready with --role lane --step <its step> <pr> --ready: allowed when the head is the step's branch, refused for another branch or an unreadable pull request; the --confirm rules pass or refuse as before",
    "lane-closes-after-records": "archive_session on the remote tool and the desktop tool (mcp__ccd_session_mgmt__archive_session), of any cloud session and of a desktop session with a parent session or a live step lease: refused while its repo has an open pull request on its step slug or on a branch its record names, while such a branch is ahead of its repo's default branch with no pull request, or when its record cannot be read or a cloud record names no branch or no repo; on the desktop tool any other desktop session passes, unless its step lease cannot be read; session_id self is the calling session, and refused when it cannot be resolved",
    "lane-one-topic": "one lane, one topic: a cloud send_message brief is judged by the work of its target (its live step lease, else this transcript's create_session call of it, no record's tags): a brief whose Topic differs from the one that work names, or names none, is refused; work with no topic is judged by its step; a target with neither a lease nor a start call here is refused; a message without the marker passes unread; the desktop send (mcp__ccd_session_mgmt__send_message) is judged too, refused only on a readable live step lease that shows other work; an unread or missing source passes with a stderr line; its Grant line is judged as on the cloud send",
    "lane-step-dup":"one live session per step (part one): a create_session whose brief line names a step, or a send_message brief naming it, is refused while a session this transcript started on that step in the same repo is not archived, and names that session; no list row's tags are read and no whole list is asked for; an archived start, a near-miss step and a start in another repo pass; a brief to a target that works on the step passes unless the step lease refuses it, as it does while another session holds the lease; an unreadable transcript, a target with no readable work and a subject with no repo are refused; the desktop send (mcp__ccd_session_mgmt__send_message) is judged too, refused only on a readable live step lease, or an open pull request, that shows other work; an unread or missing source passes with a stderr line; its Grant line is judged as on the cloud send",
    "lane-step-dup-pr": "one open lane pull request per step (part two): a create_session whose brief line names a step, or a brief naming it, is refused while an open pull request in the step's repo has the slug as its head (lane/<slug> counts), and names that pull request; `continues #N` or `replaces #N` in the brief passes when #N is that open pull request; a closed or merged pull request, or one on another slug, passes; a pull request read that cannot run is refused; a lane start or lane brief with no `Prior work:` line is refused (rule spawn-searches-existing-builds); the desktop send (mcp__ccd_session_mgmt__send_message) is judged too, refused only on a readable live step lease, or an open pull request, that shows other work; an unread or missing source passes with a stderr line; its Grant line is judged as on the cloud send",
    "brief-ids-in-roster": "a lane start (a create_session with a brief line in its prompt) or a cloud or desktop send_message with a Grant or Lane brief line anywhere in it (after a markdown lead), or with a Brief or Triage brief line (the standing sessions), or a SendMessage whose first non-blank line after any Grant line is the Lane brief line, is refused when it names a bare session id, roster id or not, since a brief names a slug or a role and the lane looks the id up; an id with a backtick or a double quote on both sides passes. The check reads no roster, so a repo with none is judged the same",
    "target-id-in-roster": "a send_message whose target session_id is not in the sender's roster is refused: the roster is the live hat leases on origin (one ref per hat, each holding its lease record), plus the ids the sender's own transcript shows from list_sessions, get_session and create_session results, plus the parent id of its own record, plus the sender id of a message it received; no tag of a record or a row is read; the refusal prints the lease rows. A target that a live lease names, a listed, got or created id, the sender's parent, or a received message's sender, passes. An override lifts it. With neither source readable it allows and prints one stderr line that says the roster is unknown",
    "message-time-matches-clock": "a send_message, or another tool in SEND_TOOLS, whose first non-blank line opens with a header stamp (a label of 1 to 4 words, then an optional comma, colon or spaced dash or a plain space, an optional [ or (, then H:MM or HH:MM with optional seconds, then CST or CDT in any case) is refused when the stamp is wrong for the clock: a CST or CDT label that is not the clock's zone, a dated stamp from 1 minute behind on, or an undated stamp from 1 minute behind through 60 minutes ahead; an undated stamp more than 60 minutes ahead, or 2 or more minutes behind, passes; a label whose first word is Owner or Owner's passes at or behind the clock and 1 minute ahead; a line that opens with a date is no header; a stamp later in the message, mid-line, on a status line, or on another tool passes. A Bash or PowerShell command that runs `mail send` is judged on the first non-blank line of its body (a heredoc, here-string, piped echo or --body-file), the same way; a command that only quotes the words sends nothing and passes. A dated ISO instant with an offset more than 1 minute ahead is refused too in `added` of an ArtifactData write to collection items (a whole instant, or a time fragment such as T20:24:00Z), `updatedAt` of a Write to a roadmap step file, each instant an Edit or MultiEdit writes to a roadmap step file (with or without a key), and the last literal `updatedAt` key in a Bash command (bare, quoted, or followed by `]`; then `:`, `=` or jq's `|=`; then a single- or double-quoted value); a time in prose, another field or collection, or a value with no offset passes",
    "sendmessage-session-id": "SendMessage whose to starts session_: refused, since a session_ id is not an agent name and delivery to one is unmeasured; mcp__claude-code-remote__send_message takes the session_id. A lane's built-in SendMessage whose to is the bare agentId of a spawn (a trailing ` [ref]` stripped): refused when that spawn had a name; a spawn with no name or a blank one passes, since the raw id is the only route to it; a name, main, an id no spawn holds, the older of two spawns that took one name, a send from an agent, a missing transcript and a session that is not a lane pass. Any other to, and that tool, pass this rule",
    "relay-grant-words": "a send_message or SendMessage with a line that opens Grant: (any case, after an optional list or quote lead) is refused unless the line is the owner's form, Grant: \"<exact words>\" (owner, <time>) covers <act>, its time reads as the receiver reads a grant line, and its words are a whole owner message, or one whole line of one, in the sender's own feedback log; the refusal names that form; a message with no such line passes unread",
    "records-page": "a lane commit that edits or deletes the generated records page is allowed: no rule of its own judges it",
    "pinned-string-unknown": "a stamp's merge.requiredChecks string that the loaded merge tool does not pin is refused unknown, and the refusal names the string; the protection string and a pinned list keep their verdicts",
    "ready-mcp-mark-guard": "a ready mark by the MCP update tool (draft false) or by the shell gh pr ready (Bash or PowerShell; a number, branch or URL selector) is refused unless the merge tool's ready checks passed on the pull request's current head, read from the session transcript; a shell mark chained after the ready run in one call is refused; a draft true call, a body-only update, gh pr ready --undo, the ready run itself and a gh pr ready in a comment, quoted string or heredoc are allowed",
    "ready-pr-push": "a git push whose branch has an open pull request that is ready (not a draft) is refused while that run is running, green or not yet reported, naming why a push cancels it and the way out; a red job, a draft, no pull request for the branch, another branch, an archive name, the merge tool's own call and a push written in a string or heredoc are allowed; a pull request read that cannot run is allowed, with one stderr line that names the read; a push reads GitHub once when no ready pull request holds its branch and twice when one does, and a call that is no push reads it not at all",
    "dispatch-pr-head": "a gh workflow run whose ref, or a local branch at its commit, is the head of an open pull request that already shows a completed run is refused, naming the empty-commit route and why a new branch at the same commit does not help, and never the branch; a dispatch with no ref, the default branch, a ref with no open pull request, a head with no completed run, a fork's pull request on the same branch name, an echo, a quoted string, a view or a repo with no merge tool is allowed; a pull request read that cannot run is allowed, with one stderr line that names the read; a matched dispatch makes at most two gh calls",
    "pr-create-session-link": "an MCP create_pull_request call, in any repo, from a session with a known id (cloud or desktop) is refused unless its body holds this session's Session line; a draft false create still gets the draft-pr refusal first; a session with no id and the update tool pass; an override lifts the refusal once",
    "conflict-markers": "a git commit or --continue judged on the index and the files its adds or paths name, and a git push judged on the net change it sends: all three markers in one file's added lines are refused; a blind step before a commit, with a push after it, is refused only when the commit covers a triplet already in the tree; a chain that makes a conflict is refused, and a clean, whitespace-only, unstaged or half-marked file is allowed",
    "octopus-push": "a git push whose range adds a merge commit of more than two parents is refused, with a two-parent remedy; a push that writes main is denied by force-push; a push whose unsent range, or a message from the same call, holds a Drops-lines: line that git does not read as a trailer is refused (drops-lines-trailer), with the empty-commit remedy",
    "red-run": "a git push judged on the test commits it sends: a test commit with no valid Red-run trailer (missing, malformed, or a none trailer with no colon) is refused; a valid red-run or none trailer, a push of docs only, a merge or rebase onto main, an empty push and an unreadable range pass; the refusal names only commit and push, and the check runs one git log and no diff per push",
    "cite": "cite by id",
    "scratchpad-message": "a git commit whose -F message file sits in a session scratchpad: an agent's call is refused in every flag form, through a link into the scratchpad, and when the file feeds stdin of -F - by a redirect, a cat pipe or a substitution, and an orchestrator's call, a heredoc, -m and a gh body file pass",
    "agent-tree-scratch": "an agent's write of a scratch file inside a git checkout: pr-body*.md at any depth, anything under .tmp/, tmp/*.sh at the worktree root, and anything under .claude/tmp/, by Write, Edit, a shell redirect, an append or a heredoc, is refused and names the session scratchpad; the same writes in the scratchpad, a top-level session's writes, a file whose name only holds tmp, a pr-body file that is not .md, a read, and a write outside every checkout pass",
    "frozen": "frozen paths",
    "model-cap": "the agent model cap",
    "ask-alone": "an ask command chained with other commands denies, except a leading cd, export or an output tail; a lone ask command still asks",
    "paths": "path rules, builders and the test-author",
    "diff": "the diff judged at commit, push and stop",
    "builder-refuse": "a builder's diff refused at commit and push and blocked at the first stop, the deny names no path, and a test-author's diff still allowed",
    "impeccable": "impeccable is review-only",
    "port-question": "the page writer: a port question carries a Departs from line and holds nothing",
    "page-stale": "the waiting page: a publish of a page behind main's page.html is refused, a republish of main's page with empty designData and roadmap blocks is refused, a page with its own title and empty blocks is allowed, and an allowed publish of a page with live data writes the stamp",
    "uniform-pick": "the page writer: a pick never names an option that widens a shared tool",
    "press-link": "the page writer: a press in a web app carries a link to the exact page",
    "command-in-item": "the page writer: a task step never sends the owner to a file for a command",
    "gh-login-switch": "the page writer: a gh command in a task takes its login through GH_TOKEN from gh auth token, scoped to the block, shivinate7 by default and ssemwal-cdc only for a repo shivinate7 cannot reach",
    "task-names-check": "the page writer: a task carries a Why yours line naming the check that showed only the owner can do it",
    "owner-judge": "the page writer: a decision states the question form (Goal, Problem with its stake, one to three Based on lines, gain and lose in each option), or is a closed decision or a task",
    "question-departs": "the page writer: a decision says how it departs from main in a Departs from line, not a restatement of main",
    "option-letter-keys": "the page writer: an open decision's option keys are the lowercase letter of their position, unique, never none, its text names no option by a letter-and-digit key, and an option label that opens with a letter tag (B: x, Option B x) names the key's letter; a closed item is not judged; the page's letters are read from its own source",
    "rework-off-page": "the page writer: an item whose text says being reworked is not written unless its status is closed, and a str_replace that adds the phrase is refused",
    "item-field-rendered": "the page writer: a write names only item fields the page renders (the itemFields block of page.html)",
    "page-item-design": "the page writer: a design picture that misses its focus, its state or its height is refused at write, and an allowed publish of the waiting page records the published file",
    "page-call-unread": "a page database call with a method or an input shape the checks cannot read is refused; any server's call reaches the page rules; reads and unrelated tools pass",
    "page-writer-only": "the page writer: an item write of the waiting page is refused unless the session holds lease/triage, an agent of the holder passes, and a lease that cannot be read refuses",
    "rule9": "rule 9, the agent model floor",
    "role-model": "agent-role-model: a spawn's model against its role's row in the decision table, the missing-model default, and the fail-open read; a builder, test-author or designer spawn with no `Prior work:` line is refused (rule spawn-searches-existing-builds), and a reviewer, Explore, refuter, design-reviewer or record-writer spawn passes",
    "mask-script": "mask_script lexemes",
    "simulator": "the simulator boot and hold rules",
    "rm-var": "every case named rm-var, wherever it sits",
    "edit-lease": "the record of edited files on a step lease and the notice the next editor gets; it refuses nothing, and most of its cases are in hooks/test_guard_edit_lease.py",
    "session-log": "the session id column of guard.log",
    "fail-closed": "a missing sibling module refuses the call, and never allows it",
    "reload-stamp": "a hook file broken, missing or mis-stamped: the guard waits and reloads, then refuses, never allows",
    "override": "the owner override: one act or a timed override, one session, the exclusions it never lifts",
    "handoff-unread": "after compaction, the guard refuses each call it judges until the session reads its handoff: the refusals, the allows, the cost, the copies without reread_check.py or swlshiv_precompaction.py (refused, never allowed), and the override",
    "handoff-plan-unread": "after compaction, a main-session Agent or Task spawn that names a plan the handoff points at is refused until the session reads the plan's text on the record branch: the refusal, the allows (agent_id, no plan named, a plan the branch does not give)",
    "handoff-ruling-home": "a write to a session handoff that adds or changes a [ruling] premise whose Source holds no token that resolves to a record some branch holds is refused; NO HOME YET with a branch, an unchanged ruling and a cwd that is no git work tree pass",
    "handoff-item-desc": "a write to a session handoff whose line holds a step: or lane: token with fewer than 4 words beside its tokens and no pointer (a tracked path, #N, page:N, or a step blob) is refused, naming the rule and a remedy of a 4-word description or a pointer; a line with 4 words or a pointer passes, and so does a line of several step: ids that share one description; a write to a file that is not a session handoff is not judged",
    "handoff-state-copied": "a write to a session handoff that adds a line copying a changing state beside a PR or card number goes through with one context line naming the line numbers; final states, quotes, code, a dated premise and a number with no state word are silent (decision precompact-handoff, rule 6)",
    "handoff-sections": "a write that leaves a session's handoff without a section the prompt's marker names is refused, naming the sections; the marker is the one list; the fail-open copies; and the cost",
    "handoff-lost-ask": "a write that removes a line from a session handoff is refused when the model reads that line as a lost ask: the refusal names the line by its number and the override line from override.offer, and carries no model words; a line the model marks kept or done passes; the stub model's verdicts for each write shape, the prompt it is sent, and a model failure (decision precompact-handoff, rule handoff-lost-ask)",
    "handoff-checked-stamp": "a write to a session handoff that restamps a premise's Checked value is refused without evidence in the session's transcript after its last compact boundary: the incident, the evidence forms, the boundary, the agent and handoff reads, the fail-open copies, the non-handoff files, and the cost",
    "handoff-too-big": "a write that leaves a session handoff over HANDOFF_MAX_TOKENS (10000 estimated tokens, ceil(bytes / 3.5)) is refused, naming the estimate and the limit: a Write one byte over, a Write of an over-limit handoff's size, and a Write, Edit or MultiEdit that grows an over-limit handoff on disk; a Write at the limit, and a Write or Edit that shrinks an over-limit handoff on disk, pass",
    "compaction-audit": "after compaction, an Audit: spawn that the guard allows marks the audit flag sent, also when a later rule crashes and fails open; while the agent runs the hold passes read-only calls, the helper, a disk cleanup and a second spawn and refuses each other call, and a reply, a terminal notice, an old or unreadable spawn opens it; a denied spawn owes the audit again; a refused spawn and a spawn with no Audit: first line mark nothing",
    "audit-reads-pages": "a shell call of an Audit: agent whose brief has a Window files: line is refused when python, node, perl, ruby or jq takes the session's transcript as input; a sed -n or grep pipe, awk, tail, head, cat, wc, the Read tool, another session's transcript, another brief, the main session and an unreadable brief pass",
    "agent-handoff-brief": "an agent's Write or Edit of its parent session's handoff is refused unless the agent's own brief names that handoff file; the brief is read from the parent transcript's Agent spawn, tied by agentId, and from the agent's own transcript; the main session's write, a brief that names the handoff, and a write to another file pass; an agent's Bash write of that handoff meets the same brief rule as its Write",
    "layout-reach": "lint/layout.py is reached from the install's guard.d set (the installed guard's own path to guard_core), from the hooks folder, and from agent_brief; an installed guard's Audit: spawn clears the flag through that path",
    "wsl": "the WSL launch allow list, the refused WSL forms, and quoted or commented text",
    "browser-keychain": "a Chromium launched with no mock keychain: a shell command, a script a command runs or writes, the Playwright CLI and a Chromium binary are refused without both switches; a Write, Edit or MultiEdit of a script is judged on the launches it adds; the flagged, other-browser, --version, commented and quoted forms pass",
    "load-brake": "the machine-load brake: busy and full on start calls, full on an agent's shell or file write and, of a main session's own calls, on a background lint start only, whatever its tags, the reader seam, no child process, no per-call read, the CPU at busy (4.0 per CPU: a heavy shell and an agent start) and at full (8.0 per CPU: an agent's shell or write), the memory points (busy over 80%, full over 90%, read from the limits rows memory-busy and memory-full), the brake modes from the mode file (light and turbo: each mode's CPU limit, the until expiry, a corrupt file, the cloud session, one mode read per brake read), the cloud full-disk refusal of a start (CLAUDE_CODE_REMOTE=true reads the disk once at a start, and nothing on a running agent), the neutral load every other family's lane call meets",
    "agent-remote-tools": "an agent's call to an outward claude-code-remote tool is refused; the session's own call, an agent_type with no agent_id, and the read tools keep their verdict",
    "agent-mcp-kind": "an agent's MCP call that is neither a read nor an act on the allowed list is refused by agent-mcp-kind; the session's own call is never refused by it, and its newly matched calls meet no handoff or audit hold",
    "one-driver": "a simulator, Chrome tab or screen that one holder drives is refused by one-driver to every other holder until that holder is gone (an event, never time), a parent's hold passes to its own agent, reads are never refused, and a corrupt state file allows",
    "agent-browser-file-open": "an agent's call (a non-empty agent_id) that opens a file: URL through mcp__Claude_Browser__ or mcp__remote-devices__Claude_Browser__ navigate, preview_start, or a browser_batch item of navigate or preview_start is refused, naming `shoot --file <path>`; the main session's call, an empty agent_id, a localhost, https or back URL, and a batch of https items keep their verdict",
    "agent-no-mcp-tools": "no PreToolUse rule refuses an agent's MCP call for being off the settings.json allow list, and no settings.json is read for it; agent-mcp-kind and agent-no-remote-tools keep their refusals",
    "agent-answer-write": "an agent's write (set, update, str_replace, delete, alone or in a batch) of the waiting page's answers collection is refused by agent-answer-write; the session's own writes, an agent's reads of answers and its writes elsewhere pass",
    "agent-full-lint": "a call that runs a full local check is refused by agent-full-lint, from the session and from an agent alike: bin/cheap-lints with no --diff in any spelling (plain, relative, python, .cmd, chained, in the background, inside verdict), merge <N> --fast-checks, a whole bin/ci-job job (no --step, --plan or --help) and a whole hooks/mutate_guard.py (MUTATE_ONLY narrows it); its remedy names --diff and never a refused flag, and tells the caller to add no check of its own. A whole-file run of a HEAVY suite (any path the HEAVY dict of .github/scripts/touched-tests.py names) or of a LONG suite (a file the table lists in .github/scripts/suite-seconds.json, such as lint/test_ci_job.py) is refused unless its command segment names the narrowing (GUARD_FAMILY or MUTATE_ONLY, a class or test, a case or --list); a shard alone is no narrowing. The diff-scoped cheap-lints run, a test file run directly, one bin/ci-job checks --step check with --scoped and --base, and text that only names a command pass. A suite run behind a wrapper script is read at its interpreter word, an env word before a runner or wrapper still narrows, and the owner's `override agent-full-lint` lifts one run",
    "start-session-audit": "the one PostToolUse command for start_session: a start with an unread handoff prints the stop line (interrupt_session or archive_session), a lane start that names Opus or Fable with no owner grant is flagged (a start with proposal_id by the prompt and model its proposal named), a start that names no model is not, nor is a model name on a plain start (a Haiku start included), a lane start with no backed Prior work line gets a note of its own, once per start, that is no reason to stop it, and any other start prints nothing",
    "ci-wait-cap": "the CI-wait cap: a send_later whose message says it waits on CI (the word CI or checks, PR run or PR runs, workflow run or workflow runs, check run, pipeline, or GitHub Actions) is refused past the cap in cap_minutes(), by delay_minutes (a number or a digit string) or an at time (with or without an offset); a call that is not about CI, a CI call at the cap, and a copy whose data file moves the limit are judged against that cap",
    "workflow-args": "a Workflow call whose args is, or holds as an array or object value, a placeholder (an all-caps word with an underscore, or __X__) is refused, naming it and the fix; an absent, empty or real args passes, and so does a short all-caps word or a sentence with an env var name",
    "sections": "the section files: a set the loader refuses (no section file, two files with one number, a name whose number disagrees with its header, a log check appended after the LOG_CHECKS_EXTRA join) stops a run before any case",
    "triage-bg-job": "a background shell call of the lease/triage holder's main loop is refused; a lone mail wait, an agent's call, a foreground call, the terminal tool, a session with no lease and a lease that cannot be read pass",
    "fg-bash-while-bg": "a foreground Bash call that can run long (a test, lint, merge, build or install, or a time limit over 60000 ms) is refused while this session's background command or agent runs; the run_in_background form, a quick read and a call with no background work pass",
    "review-log": "a PR comment whose first line is the review marker: refused when merge/merge.py parse_review refuses its body (review-log-form), and when a 40-hex sha on its Head or Fix check line does not resolve in the call's checkout (review-log-sha); the add and update comment tools, a body with no marker, and a check that cannot run pass",
    "family-hit": "a rule family module's hit(call) and shell_hit(call), in _FAMILY_MODULES order: judge calls hit after its own rules and before each tool's own tail rules, and judge_shell calls shell_hit after its own rules and before settle_ask; a Read, a Grep or a SubagentStop calls neither; a module with neither passes; an earlier refusal stands; a refusal by hit is the hook's deny; a raise in hit fails open with one guard-crash line",
    "fixtureless": "the fixtureless set, checked fresh: each member gives the result it gives with every lazy fixture built, in a fresh process with only its named fixtures built",
    "pipe-hides-git-failure": "a git write (switch, checkout, merge, rebase, cherry-pick, revert, tag, branch, stash and the other write verbs) whose output is piped, with a later command after that pipeline in the same call (;, &&, a newline, || ): refused, since the pipeline's status is the filter's, unless covered; covered is pipefail set earlier with every join to the end of the call &&, or -e and pipefail both set earlier with no || right after the pipeline (set -euo pipefail, set -e -o pipefail, set -o errexit -o pipefail); pipefail or -e alone joined by ; is refused; a bare stash is a write, while stash list and show are reads; a piped git read, a piped write that is last in the call, a write that is not piped, and the form only mentioned in quoted, heredoc or multi-line text pass",
    "search-claim-matches-search": "a Sheet check line in an outgoing message (SendMessage, mcp__ccd_session_mgmt__send_message, mcp__claude-code-remote__send_message) is refused at send time unless a search of the open sheet ran earlier in the session; a quoted, blockquoted or template line is no claim; a send with no Sheet check line opens no transcript",
    "pick-cites-ruling": "a coordinator's send that states a pick or hold (SendMessage, both send_message tools, the desktop send tool and bin/mail send) is refused with no model call unless it cites a ruling (a plan R-number, a decision, debt or step id, a page item) or says `no ruling found:` with its search; the sender is a coordinator when its own id, the cse_ env id or the desktop host id, is the id of the live coordinator lease in its checkout; an unreadable lease ref, a cwd with no git, and an own id that cannot be read pass; a model judge of a cited pick is not revived",
    "check-before-add": "an Edit that adds a top-level gripe under the open sheet's Open gripes heading states Check: new, Check: fits <id> or Check: changes <id>, after an item-search whose stores line names the sheet; the guard never judges whether the gripe is new",
    "case-new-searched": "a git commit whose -m, or heredoc body given as -F - or inside $(cat), holds `Case: new: none covers <behaviour>` is refused unless the session's transcript, or an agent it spawned, holds an item-search whose words share a root with <behaviour> and whose printed stores line names a test folder, or whose printed hit lines name a test file (when the tool capped its hit lines, the store's tree is read for a test file); a Case: extended commit passes with no search, and the transcript is read at most once",
    "refuter-line-unread": "rule refuter-line-unread: a git commit that adds a `Refuter: <role> <model>, <date>, <verdict>` line to a plan in the plans home is refused unless one finished refuter run of the session gives that line's US Central date and verdict word; a plan moved with its line, a run from before a compaction, and an unreadable transcript pass",
    "hook-timeout": "the PreToolUse guard.py hook's timeout, and each judge hook's (the command hooks the model table names, except local_time on UserPromptSubmit), equal the command-hook-timeout row in hooks/limits.json (rulings 58b, 86e); the SubagentStop entry is not judged",
    "run-cancel": "a cancel of a CI run (gh run cancel, gh api POST to .../cancel or .../force-cancel, or the MCP cancel_workflow_run call) is refused while the run's jobs show it moving: a job in progress whose step finished within the last few minutes, a run on the default branch, or a run whose jobs are all completed; a job in progress whose last step finished 2 h before passes; a failed jobs read passes (rests on owner question 95); quoted or heredoc text passes; a cancel makes exactly one gh call",
    "pr-close-needs-reason": "a call that closes a pull request unmerged (gh pr close, gh issue close, a gh api PATCH or graphql close, or the connector's update_pull_request or issue_write) is refused unless its own literal --comment, or the newest status line in the pull request's comments, names why; a failed read and an unloadable merge tool refuse; a real issue, a reopen, a body edit and quoted text pass; a delete of a branch that is the head or base of an open pull request with no reason line is refused",
    "waiting-raw-commit": "a hand-made change to the record branch's waiting/ store: a Write or Edit whose path is under waiting/, and a Bash git add, git rm, git commit -a or git mv that names a path under it, is refused in a checkout that holds the store; a script run, a path outside waiting/, a read, a string or comment, and a checkout with no store pass",
    "shape-variants": "each rule's one canonical deny row, re-run as a mistake shape: a command wrapper, eval, a shell's -c or -Command, an env prefix, a chain; the shape words are read from guard_core's lists, and each variant must print the canonical's rule; ANSI-C and nested bash -c are pinned open (allowed) where the guard lets them through, and denied where its own rule refuses them; the real gaps stay failing for the builder",
    "verdict-claim-needs-run": "a send that forecasts a check's verdict (SendMessage, the two send_message tools, a Bash or PowerShell mail send) is refused unless this turn ran the file it names or the send carries a test or read cite that backs it; questions, past tense, quoted and fenced text, other subjects, a bare verb followed by a word, a read or cat that is no run, an earlier turn's run and a send with no forecast word pass; an unreadable transcript allows with one stderr line",
    "misc": "anything outside a tagged section",
}
GUARD_FAMILY = os.environ.get("GUARD_FAMILY", "")
if GUARD_FAMILY and GUARD_FAMILY not in FAMILIES:
    sys.exit("GUARD_FAMILY=%r is not a family. Want one of: %s"
             % (GUARD_FAMILY, ", ".join(sorted(FAMILIES))))
# An opt-in family runs only when GUARD_FAMILY names it. An unfiltered run and every shard skip it, with one SKIP row
# that gives the command which runs it, so its minutes of checks are never paid by a run that did not ask for them.
CANNOT_RUN = 77  # the exit code of a test that could not run on this machine (lint/check_debt_retire.py reads it as unknown)
OPT_IN = {"fixtureless": "GUARD_FAMILY=fixtureless python3 hooks/test_guard.py"}
# Unset or exact: a deny or ask case passes only when its printed rule (the text before the reason's first ": ") is its
# rule, and a case with no rule fails. report: the same report lines print, and no rule check fails a case.
RULE_EXACT_MODES = ("", "report", "exact")
RULE_EXACT = os.environ.get("GUARD_RULE_EXACT", "")
RULE_FAILS = RULE_EXACT != "report"


# The progress beat (decision stall-watch: a quiet tool owes a line at least every 120 s). The quiet clock
# restarts at each line that `say` prints and at each beat. `beat` costs one clock read when the output is
# not quiet, and needs no thread or timer.
def parse_heartbeat(value):
    if not value:
        return 60.0
    try:
        secs = float(value)
    except ValueError:
        secs = math.nan
    if not (math.isfinite(secs) and secs > 0):
        sys.exit("GUARD_HEARTBEAT=%r is not a number of seconds above 0. Want a float, or unset for 60."
                 % value)
    return secs


GUARD_HEARTBEAT = parse_heartbeat(os.environ.get("GUARD_HEARTBEAT", ""))
BEAT_FILE = os.environ.get("STALL_WATCH_BEAT", "")  # the stall watch reads this file (hooks/stall_watch.py)
QUIET_SINCE = [time.monotonic()]  # the import counts as quiet time, so a slow import is a stretch too


def say(line):
    """Print one line, flushed, and restart the quiet clock. Piped output is block-buffered: without the
    flush a case line reaches a `| tail` or a file only at exit."""
    print(line, flush=True)
    QUIET_SINCE[0] = time.monotonic()


def beat(where):
    """Print a progress line to stderr, and append it to STALL_WATCH_BEAT, when the output has been quiet
    for GUARD_HEARTBEAT seconds. A caller marks a point where the run may spend that long. The line never
    starts with PASS, FAIL or ok: mutate_guard.py and test_wrappers.py read those as case lines."""
    now = time.monotonic()
    quiet = now - QUIET_SINCE[0]
    if quiet < GUARD_HEARTBEAT:
        return
    QUIET_SINCE[0] = now
    line = "test_guard: still running, %.0fs quiet, %s" % (quiet, where)
    print(line, file=sys.stderr, flush=True)
    if BEAT_FILE:
        try:
            with open(BEAT_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def parse_shard(value):
    """(i, n) from GUARD_SHARD's "<i>-<n>" or "<i>/<n>", 1 <= i <= n; (1, 1) when unset.
    Anything else stops the run. Builders use "<i>-<n>" because the harness refuses `VAR=i/n cmd`
    in a worktree (bandaid); CI keeps "<i>/<n>"."""
    if not value:
        return 1, 1
    m = re.fullmatch(r"([1-9][0-9]*)[/-]([1-9][0-9]*)", value)
    if not m or int(m.group(1)) > int(m.group(2)):
        sys.exit("GUARD_SHARD=%r: want <i>-<n> (builders; the harness refuses VAR=i/n cmd in a worktree) "
                 "or <i>/<n> (CI), with 1 <= i <= n. Nothing ran." % value)
    return int(m.group(1)), int(m.group(2))


def shard_of(items, shard):
    """The items of one shard: every n-th item, starting at index i-1."""
    i, n = shard
    return items[i - 1::n]


GUARD_SHARD = parse_shard(os.environ.get("GUARD_SHARD", ""))
# "<j>/<k>/<i>/<n>" in a part: it is part j (from 0) of the k that run shard i/n. Taken out of the environment, so a
# runner that a check of this part starts is no part.
GUARD_PART = os.environ.pop("GUARD_PART", "")
# What building all fixtures costs, in cases, where one part of a shard does it for all; None where the parts take the
# plain cut and each builds its own. A build and a case on CI (16 green guard shards of runs 51541447150 and
# 51531221546): Windows 313 to 435 s and 1.5 to 2.2 s, so about 188 cases, and a log check costs about one case, as
# split_over counts it. Linux 8 to 16 s and 0.4 to 0.5 s, so about 23 cases: the parts build side by side, one build
# saves too little there, and a log check costs about two cases. macOS is unmeasured.
FULL_BUILD_COST = 188 if os.name == "nt" else None


def parse_jobs(value):
    """The process count from GUARD_JOBS, or its default when unset. Anything else stops the run."""
    if not value:
        narrowed = "GUARD_SECTIONS" in os.environ or any(os.environ.get(name) for name in (
            "MUTATE_ONLY", "GUARD_SECTION_DIR", "GUARD_FAMILY", "GUARD_TESTS"))
        return (os.cpu_count() or 1) if CI_RUN and os.environ.get("GUARD_SHARD") and not narrowed else 1
    if not re.fullmatch(r"[1-9][0-9]*", value):
        sys.exit("GUARD_JOBS=%r: want a whole number of 1 or more, or unset. Nothing ran." % value)
    # A name filter makes each part count its own picks, and a section listing prints no summary.
    if int(value) > 1 and (os.environ.get("MUTATE_ONLY") or "GUARD_SECTIONS" in os.environ):
        sys.exit("GUARD_JOBS=%r does not combine with MUTATE_ONLY or GUARD_SECTIONS. Nothing ran." % value)
    return int(value)


PART_SELECTED = re.compile(r"GUARD_TESTS=\S+ GUARD_FAMILY=\S+: (\d+) cases selected to run")
PART_SHARE = re.compile(r"GUARD_SHARD=\d+/\d+: (\d+) of those cases run in this shard")
PART_PASS = re.compile(r"test_guard PASS: (?P<ran>\d+) of \d+ cases right, (?P<skipped>\d+) skipped")
PART_WRONG = re.compile(r"test_guard FAIL: (?P<failed>\d+) of (?P<ran>\d+) cases wrong, (?P<skipped>\d+) skipped")
PART_NONE = re.compile(r"test_guard FAIL: ran 0 cases .* (?P<skipped>\d+) skipped\)")
PART_CANNOT = re.compile(r"test_guard: every check of .* \((?P<skipped>\d+) skipped, none ran\)")
OPT_IN_LINE = "(opt-in family, not run unless named:"


class Part:
    """One process of a run in parts: the file its stdout goes to, and what has been read from it."""

    def __init__(self, shard, part, path):
        self.shard = shard
        own = {"GUARD_SHARD": shard, "GUARD_JOBS": "1", "GUARD_PART": part}
        self.rerun = "rerun it with " + " ".join("%s=%s" % knob for knob in own.items())
        env = dict(os.environ, **own)
        with open(path, "wb") as out:
            self.proc = _nowindow.Popen([sys.executable, os.path.abspath(__file__)], stdout=out, env=env)
        self.out = open(path, "rb")
        self.held = b""  # the start of a line whose end is not written yet
        self.selected = self.share = self.summary = None

    def lines(self, last=False):
        """The whole lines written since the last call, as bytes; with `last`, an unended line too."""
        lines = (self.held + self.out.read()).split(b"\n")
        self.held = lines.pop()
        if last and self.held:
            lines.append(self.held)
            self.held = b""
        return lines

    def read(self, line):
        """Keep what a line says about this part."""
        text = line.decode("utf-8", "replace").rstrip("\r")
        found = PART_SELECTED.fullmatch(text)
        if found and self.selected is None:
            self.selected = int(found.group(1))
        found = PART_SHARE.fullmatch(text)
        if found and self.share is None:
            self.share = int(found.group(1))
        for pattern in (PART_PASS, PART_WRONG, PART_NONE, PART_CANNOT):
            found = pattern.match(text)
            if found:
                self.summary = (pattern, {key: int(value) for key, value in found.groupdict().items()})


def run_parts(jobs):
    """Run this shard as `jobs` processes, print their lines, then the summary of them all. -> the exit code."""
    index, count = GUARD_SHARD
    parts, signalled = [], []

    def send(part, signum):
        if part.proc.poll() is None:
            if os.name == "nt":  # Windows sends no INT to a child; terminate is what it has
                part.proc.terminate()
            else:
                part.proc.send_signal(signum)

    def forward(signum, frame):
        signalled.append(signum)
        for part in parts:
            send(part, signum)

    signal.signal(signal.SIGTERM, forward)
    signal.signal(signal.SIGINT, forward)
    if os.name != "nt":
        if signal.getsignal(signal.SIGHUP) is signal.SIG_DFL:
            signal.signal(signal.SIGHUP, forward)
    for j in range(jobs):
        if signalled:
            break
        shard = "%d/%d" % (index + j * count, count * jobs)
        part = "%d/%d/%d/%d" % (j, jobs, index, count)
        parts.append(Part(shard, part, os.path.join(RUNNER_RUN, "part-%d.out" % j)))
        if signalled:  # a signal that landed while this part started missed it
            send(parts[-1], signalled[0])
    opt_in_rows, repeats = set(), 0
    running = list(parts)
    while running:
        for part in list(running):
            ended = part.proc.poll() is not None  # read before the file, so the last read holds every line
            for line in part.lines(last=ended):
                part.read(line)
                if OPT_IN_LINE.encode() in line:  # every part prints the same rows: one of each is kept
                    if line in opt_in_rows:
                        repeats += 1
                        continue
                    opt_in_rows.add(line)
                sys.stdout.buffer.write(line + b"\n")
                sys.stdout.flush()
            if ended:
                part.out.close()
                running.remove(part)
        if running:
            time.sleep(0.1)  # time-pinned-ok: how often the parts' output is read; it stops no run
    if signalled:
        return 128 + signalled[0]
    return parts_summary(parts, repeats)


def parts_summary(parts, repeats):
    """Print the faults of the parts and the summed summary line. -> the exit code."""
    index, count = GUARD_SHARD
    faults = []
    ran = failed = skipped = 0
    for part in parts:
        pattern, numbers = part.summary or (None, {})
        rc = part.proc.returncode
        ran += numbers.get("ran", 0)
        failed += numbers.get("failed", 0)
        skipped += numbers.get("skipped", 0)
        none_ran = pattern is PART_NONE  # an empty share, or one of skips only: the sums below judge the whole run
        if pattern is None:
            faults.append("part GUARD_SHARD=%s ended with no summary line, exit %d; %s" % (part.shard, rc, part.rerun))
        elif rc and not none_ran and not (pattern is PART_CANNOT and rc == CANNOT_RUN):
            faults.append("part GUARD_SHARD=%s exited %d; %s" % (part.shard, rc, part.rerun))
    skipped -= repeats
    selected = sorted({part.selected for part in parts if part.selected is not None})
    if len(selected) > 1:
        faults.append("the parts selected different case counts: %s" % ", ".join(
            "GUARD_SHARD=%s selected %s" % (part.shard, part.selected) for part in parts))
    elif selected:
        want = len(range(index - 1, selected[0], count))
        have = sum(part.share or 0 for part in parts)
        if have != want:
            faults.append("the parts ran %d cases of this shard's %d" % (have, want))
    for fault in faults:
        say("test_guard FAIL: " + fault)
    kinds = {part.summary[0] for part in parts if part.summary}
    if not faults and PART_CANNOT in kinds and kinds <= {PART_CANNOT, PART_NONE}:
        say("test_guard: every check of GUARD_FAMILY=%s skips on this system (%d skipped, none ran): exit %d, could "
            "not run here" % (os.environ.get("GUARD_FAMILY"), skipped, CANNOT_RUN))
        return CANNOT_RUN
    if not faults and not ran:
        say("test_guard FAIL: ran 0 cases (GUARD_SHARD=%d/%d over %d processes: %d skipped)"
            % (index, count, len(parts), skipped))
        return 1
    if faults or failed:
        say("test_guard FAIL: %d of %d cases wrong, %d skipped" % (failed, ran, skipped))
        return 1
    say("test_guard PASS: %d of %d cases right, %d skipped" % (ran, ran, skipped))
    return 0


GUARD_JOBS = parse_jobs(os.environ.get("GUARD_JOBS", ""))
# The parent of a run in parts stops here: it builds no fixture and loads no section.
if __name__ == "__main__" and GUARD_JOBS > 1:
    sys.exit(run_parts(GUARD_JOBS))
FAMILY = "misc"  # set at each section header below
# TEMP_DIR is the temp folder the guard reads for the cases added while it is set, or None for the
# system temp. add() records it, and decide() puts it in TMPDIR, TEMP and TMP for that guard run.
# The silent-write section sets it to ROOT/tmp, so its throwaway cases sit under it while every
# other fixture (ROOT/nogit, ROOT/repo) stays outside it. Left None, a case keeps the system temp,
# which holds ROOT, so a case that sets nothing is judged as it always was.
TEMP_DIR = None


def _family(name):
    """The family a case or a log check takes: session-log and argv by prefix, rm-var by name, else FAMILY."""
    if name.startswith("session-log:"):
        return "session-log"
    if name.startswith("argv:"):
        return "argv"
    return "rm-var" if "rm-var" in name else FAMILY


LOG_FAMILY = {}  # log check label -> family, filled as each log check is registered


class _TaggedLogs(list):
    """LOG_CHECKS_EXTRA: each (label, check) appended takes the family in force at that line."""

    def append(self, item):
        LOG_FAMILY[item[0]] = _family(item[0])
        list.append(self, item)


# A case this platform does not run is a SKIP row with its reason: never a PASS, never a silent drop.
# skip_case records it here, and the rows join LOG_CHECKS with the other log checks, further down.
SKIP_ROWS = []
# A log check in this set builds its own folders and reads none of the lazy fixtures, so a run that
# selects only such checks (GUARD_FAMILY=load-brake) skips the fixture build, which takes minutes.
class _OrderedSet(dict):
    """A set that keeps insertion order. A fresh child process names a member by its position, which is the
    same in every process that loads the same sections."""

    def add(self, item):
        self[item] = None

    def update(self, items):
        for item in items:
            self[item] = None


FIXTURELESS_CHECKS = _OrderedSet()
NO_PS = "Windows has no ps, so ownership reads unknown and this case does not run here"
NO_STAND_IN = "a POSIX stand-in git does not reach CreateProcess, so this case does not run here"
NO_ORPHAN = "needs a PPID-1 orphan from ps, which this host does not give"
NO_SIMULATOR = "the simulator fakes are POSIX shell scripts, and Windows has no xcrun or ps to fake"
NO_EXEC_BIT = "Windows git ignores the exec bit (core.filemode is false), so a chmod makes no mode change here"


def skip_case(label, reason):
    """Register a case that cannot run on this platform. It prints as SKIP with its reason, and
    run_cases counts it. The family is the one in force at this line, as for a log check."""
    LOG_FAMILY[label] = _family(label)
    SKIP_ROWS.append((label, lambda: (SKIP, reason)))


# GUARD_TIMING=1 prints, once at the end, the seconds each fixture block took: the eager blocks at
# import, and each lazy block the first time a case needs it. Unset, a run prints nothing extra.
GUARD_TIMING = os.environ.get("GUARD_TIMING") == "1"
TIMINGS = []
_FIXTURE_S = [0.0]  # the net seconds of every _timed block, kept whether or not GUARD_TIMING is set: run_cases nets them out
_TIMED_LAST = [time.perf_counter()]


def _mark(label):
    """GUARD_TIMING only: the seconds since the previous mark, recorded under `label`."""
    if GUARD_TIMING:
        now = time.perf_counter()
        TIMINGS.append((label, now - _TIMED_LAST[0]))
        _TIMED_LAST[0] = now


_TIMED_INNER = []  # one running total per nested _timed call: the seconds its inner builders took


def _timed(label, build):
    """GUARD_TIMING only: run `build`, recording its own seconds under `label`, not the seconds of a
    builder it runs inside (a push destination builds the branch repos first)."""
    start = time.perf_counter()
    _TIMED_INNER.append(0.0)
    build()
    took = time.perf_counter() - start
    inner = _TIMED_INNER.pop()
    if _TIMED_INNER:
        _TIMED_INNER[-1] += took
    _FIXTURE_S[0] += took - inner
    if GUARD_TIMING:
        TIMINGS.append((label, took - inner))


def _timing_report():
    if GUARD_TIMING:
        totals = {}  # a label can repeat (every diff repo is one `build`): sum them
        for label, secs in TIMINGS:
            totals[label] = totals.get(label, 0.0) + secs
        print("fixture timing, seconds (net of any builder a block runs):")
        for label, secs in totals.items():
            print("  %8.2f  %s" % (secs, label))
        print("  %8.2f  total" % sum(totals.values()))

# A case's input carries a Windows-only shape: a backslash, a drive letter, .exe/.cmd/.ps1 names, NUL or
# $null, cmd /c, or PowerShell with its verbs and taskkill.
WINDOWS_SHAPE = re.compile(
    r"\\|(?<![A-Za-z])[A-Za-z]:[\\/]|\.(?:exe|cmd|ps1)\b|\bnul\b|\$null\b|\bcmd(?:\.exe)?\s+/c\b"
    r"|(?<![\w./-])/[A-Za-z](?=/|[\s;\"']|$)"
    r"|\b(?:Start-Job|Start-Process|Stop-Process|Remove-Item|taskkill|powershell|pwsh)\b|PowerShell",
    re.I)


def windows_shaped(*parts):
    """True when a case's literal input, or a path under the fixture root, carries a Windows shape.

    A fixture path is built with os.path.join, so on Windows it carries backslashes and a drive
    letter that Linux never sees. Both spellings of ROOT, and the path that follows it, read as
    forward slashes first, so the tag does not depend on the platform the suite runs on.
    """
    text = " ".join(str(p) for p in parts if p is not None)
    for root in {ROOT, slash(ROOT)}:
        text = re.sub(re.escape(root) + r"[^\s\"'`;|&]*",
                      lambda m: "<fixture>" + m.group(0)[len(root):].replace("\\", "/"), text)
    return WINDOWS_SHAPE.search(text) is not None


# GUARD_TESTS=macos-slice keeps only the cases tagged "macos": the ones that reach a darwin arm. Each row
# names an arm by file and function, with the cases that reach it. macos_arm_problems() holds the rows to
# the arms the ast scan finds in hooks/, so an arm with no row fails the run before any case runs.
# The macOS-only arms, by kind: a sys.platform test that holds on darwin, the else of one that does not,
# and a ps, lsof or launchctl argument list. Each arm is read in a hooks module the guard suite reaches.
MACOS_COMMANDS = ("ps", "lsof", "launchctl")
MACOS_REACH = {
    ("hooks/guard_load_brake.py", "_read_memory"): lambda family, session: family == "load-brake",
    ("hooks/guard_rm_var.py", "_rm_real"): lambda family, session: family == "rm-var",
    ("hooks/proc_env.py", "_entries"): lambda family, session: session is not None,
    ("hooks/git_reads.py", "_process_start_ms"): lambda family, session: family in ("kill", "branch-worktree"),
    # No guard case calls these three readers of a live git (the dead-ref-lock clear); hooks/test_git_reads.py proves them, and
    # janitor/test_sweep.py runs the cwd read on macOS. The rows name the kill family, already in the slice, so they add no case.
    ("hooks/git_reads.py", "_git_pids"): lambda family, session: family == "kill",
    ("hooks/git_reads.py", "_named_git_dirs"): lambda family, session: family == "kill",
    ("hooks/git_reads.py", "_process_cwd_lsof"): lambda family, session: family == "kill",
    # Only the main follower calls it, and no guard case does: the row adds no case.
    ("hooks/shared_names.py", "user_cache_folder"): lambda family, session: family == "kill",
    ("hooks/guard_kill.py", "_process_parents"): lambda family, session: family == "kill",
    ("hooks/guard_kill.py", "_pid_cwd"): lambda family, session: family == "kill",
    ("hooks/guard_kill.py", "_ps_ppid"): lambda family, session: family == "kill",
    ("hooks/guard_kill.py", "session_root_pid"): lambda family, session: family == "kill",
    # Reached by the descendants check in section 21305: kill_tree walks a kill's tree through this reader.
    ("hooks/_nowindow.py", "descendants"): lambda family, session: family == "kill",
    # No guard case reaches this arm. The Stop hook's goal-order line calls it (run_nudge), and
    # hooks/test_precompact_handoff.py proves that line. The row names the handoff family, the nearest
    # reach in the same module, so the arm check passes.
    ("hooks/swlshiv_precompaction.py", "_lint_targets"): lambda family, session: family == "handoff-sections",
    # No guard case reaches this arm. A fork start calls it, and hooks/test_handoff_wave2.py proves it.
    ("hooks/swlshiv_precompaction.py", "_ps"): lambda family, session: family == "handoff-sections",
    # No guard case reaches this arm. bin/verdict's hang stop and the stall watch's wrappers call it, and
    # lint/test_verdict.py and hooks/test_stall_watch.py prove them. The row names the kill family, the nearest
    # reach in the same module (descendants above), so the arm check passes.
    ("hooks/_nowindow.py", "proc_table"): lambda family, session: family == "kill",
    # No guard case calls these three ps readers. stall_watch is in the suite only through ci_wake's merge recogniser
    # (ci_events, reached from guard_merge, the merge family), so the arm check reads them there. The rows name the merge
    # family, the nearest reach, so the arm check passes; no guard case proves the arms.
    ("hooks/stall_watch.py", "busy_outputs"): lambda family, session: family == "merge",
    ("hooks/stall_watch.py", "job_tree"): lambda family, session: family == "merge",
    ("hooks/stall_watch.py", "report"): lambda family, session: family == "merge",
}


def macos_reached(family, session):
    return any(reach(family, session) for reach in MACOS_REACH.values())


def _mentions_sys_platform(node):
    return any(isinstance(n, ast.Attribute) and n.attr == "platform"
               and isinstance(n.value, ast.Name) and n.value.id == "sys" for n in ast.walk(node))


def _platform_truth(test):
    """What a sys.platform test says when sys.platform is darwin: True or False, or None when the test reads
    a name other than sys, which this scan does not evaluate."""
    if {n.id for n in ast.walk(test) if isinstance(n, ast.Name)} - {"sys"}:
        return None

    class DarwinSys:
        platform = "darwin"

    expr = ast.fix_missing_locations(ast.Expression(body=test))
    try:
        return bool(eval(compile(expr, "<platform test>", "eval"), {"sys": DarwinSys}, {}))
    except Exception:
        return None


def _product_reach():
    """The hooks modules the guard suite reaches: guard.py and every hooks module it imports, read with the ast.
    Test files are not product code, so they are left out."""
    hooks = os.path.dirname(os.path.abspath(__file__))
    modules = {n[:-3] for n in os.listdir(hooks) if n.endswith(".py") and not n.startswith("test_")}
    reach, todo = set(), ["guard"]
    while todo:
        module = todo.pop()
        if module in reach:
            continue
        reach.add(module)
        with open(os.path.join(hooks, module + ".py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = {node.module.split(".")[0]}
            else:
                continue
            todo.extend((names & modules) - reach)
    return reach


def darwin_arms():
    """(file, function) of each macOS-only arm in a hooks module the guard reaches. The ast reads the code, so a
    string or a comment that names darwin, ps or lsof is not an arm."""
    found = set()
    hooks = os.path.dirname(os.path.abspath(__file__))
    for module in sorted(_product_reach()):
        name = module + ".py"
        path = os.path.join(hooks, name)
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=path)
        parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

        def owner(node):
            while node in parents and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                node = parents[node]
            return getattr(node, "name", "<module>")

        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.IfExp)) and _mentions_sys_platform(node.test):
                truth = _platform_truth(node.test)
                if truth or (truth is False and node.orelse):
                    found.add(("hooks/" + name, owner(node)))
            if isinstance(node, (ast.List, ast.Tuple)) and node.elts \
                    and isinstance(node.elts[0], ast.Constant) and node.elts[0].value in MACOS_COMMANDS:
                found.add(("hooks/" + name, owner(node)))
    return found


def macos_arm_problems():
    """What is wrong with MACOS_REACH against the darwin arms in hooks/: an arm with no row, a row that names
    no arm, and a row that reaches no case."""
    arms = darwin_arms()
    rows = set(MACOS_REACH)
    problems = ["untagged darwin arm %s::%s: add a row to MACOS_REACH" % arm for arm in sorted(arms - rows)]
    problems += ["MACOS_REACH row %s::%s names no darwin arm in hooks/" % row for row in sorted(rows - arms)]
    units = [(c["family"], c["session"]) for c in CASES] + [(LOG_FAMILY.get(label), None) for label, _ in LOG_CHECKS]
    problems += ["MACOS_REACH row %s::%s reaches no case or log check" % row for row in sorted(rows)
                 if not any(MACOS_REACH[row](family, session) for family, session in units)]
    return problems


# Where each case was registered, by its name: `file:line` of the section line that called add. A name
# registered twice is refused at load, since MUTATE_ONLY and a mutant's required name each pick a case by its name,
# so a twin would answer for the first.
CASE_SITES = {}
_THIS_FILE = os.path.abspath(__file__)


def _registration_site():
    """`file:line` of the section line that called add (directly, or through sh or chained_ask): the first frame outside this file."""
    frame = sys._getframe(1)
    while frame is not None and os.path.abspath(frame.f_code.co_filename) == _THIS_FILE:
        frame = frame.f_back
    return "%s:%d" % (os.path.basename(frame.f_code.co_filename), frame.f_lineno) if frame else "(unknown)"


def add(name, expected, rule=None, raw=None, tool="Bash", cwd=None, env_path=None,
        session=None, carries=(), lacks=(), stderr_carries=(), config=None, agent_id=None, no_root=False, silent=False,
        agent_type=None, event=None, stop_active=False, windows=False, transcript=None,
        max_seconds=None, env=None, guard=None, crash=False, scratchpad_dir=None, **tool_input):
    """Register one case.

    `crash` declares that this case's guard run may log a `crash` row (a fail-open or fail-closed crash, see decide).
    Any other case that logs one fails, because an allow that a crash let through is not a verdict.

    `guard` is the path of a copy of hooks/guard.py to run in place of this repository's, for the
    cases that need a checkout whose origin/main they control (see the page-stale section). None runs
    this repository's guard.

    `env` is the environment the guard run gets on top of the runner's own, for the cases that name a
    session id (see decide, which drops the runner's id first).

    `carries` names fragments the printed reason MUST hold, which is how a case pins what an
    approver reads, not only the decision. A tuple inside `carries` is any-of: the reason holds
    one of its fragments. `lacks` names fragments the printed reason MUST NOT hold.

    A case NEVER opts out of the generic-reason check. Which fragments a reason may name is read
    from the case's RULE, through `REASON_MAY_NAME` below, so the exemption belongs to one rule and
    no case can widen it by itself.

    `agent_id`, when given, rides on the payload the same way the harness sends it for a
    agent's own tool call: alongside `tool_name` and `tool_input`, never inside either.
    """
    site = _registration_site()
    if name in CASE_SITES:
        sys.exit("fixture setup failed: case name %r is registered at %s and again at %s; a second case under one name "
                 "answers for the first in MUTATE_ONLY and in a mutant's required name" % (name, CASE_SITES[name], site))
    CASE_SITES[name] = site
    CASES.append({
        "name": name,
        "where": site,
        "crash": bool(crash),
        "expected": expected,
        "rule": rule,
        "raw": raw,
        "tool": tool,
        "cwd": cwd,
        "env_path": env_path,
        "session": session,
        "carries": (carries,) if isinstance(carries, str) else tuple(carries),
        "lacks": (lacks,) if isinstance(lacks, str) else tuple(lacks),
        # Fragments the guard run's stderr MUST hold. An allow prints no reason on stdout, so its note (a fail-open read) is on stderr.
        "stderr_carries": (stderr_carries,) if isinstance(stderr_carries, str) else tuple(stderr_carries),
        # The config directory the case runs against. It decides where the global rules file is
        # read from, so a pointer case names its own and every other case keeps the default.
        "config": config,
        # The payload's `transcript_path`, when a case names one: the agents of the session
        # are the folder beside it, `<session>/subagents/agent-<id>.jsonl`.
        "transcript": transcript,
        "agent_id": agent_id,
        "agent_type": agent_type,
        # The payload's `scratchpad_dir`: the harness sends the session's real scratchpad folder, which in the
        # `s\<number>\scratchpad` layout holds no session id.
        "scratchpad_dir": scratchpad_dir,
        "event": event,
        "stop_active": stop_active,
        "no_root": no_root,
        # A case that must be judged within this many seconds. A slower verdict fails the case.
        "max_seconds": max_seconds,
        # Variables this case sets on the guard's environment. A None value unsets one (see decide).
        "env": env,
        # The guard copy this case runs (see add), or None for this repository's guard.
        "guard": guard,
        # An allow that must print NOTHING, not even context. Only a case that says so is held to it.
        "silent": silent,
        # The temp folder this case's guard run reads as its own (see TEMP_DIR above).
        "temp": TEMP_DIR,
        "tool_input": tool_input,
        # Tagged for GUARD_TESTS=windows-slice. A session case reads a live process's start time,
        # which on Windows is the ctypes arm of _process_start_ms (guard.py L1837-1905).
        "family": _family(name),
        "windows": bool(windows or session is not None or windows_shaped(
            tool, raw, cwd, env_path, config, *tool_input.values())),
        # Tagged for GUARD_TESTS=macos-slice: the case reaches a darwin arm (MACOS_REACH).
        "macos": macos_reached(_family(name), session),
    })


def sh(name, command, expected, rule=None, tool="Bash", cwd=None, env_path=None, session=None,
       carries=(), lacks=(), config=None, agent_id=None, no_root=False, silent=False,
       agent_type=None, transcript=None, env=None, scratchpad_dir=None):
    add(name, expected, rule=rule, tool=tool, cwd=cwd, env_path=env_path, session=session,
        agent_id=agent_id, agent_type=agent_type, no_root=no_root, silent=silent,
        carries=carries, lacks=lacks, config=config, transcript=transcript, env=env, command=command,
        scratchpad_dir=scratchpad_dir)


# ASK ALONE. A shell call that holds a command
# the guard would ASK on, chained with other commands by `&&`, `||`, `;`, `|` or a newline, is DENIED to
# the agent, and the remedy says to run that command alone or drop it. A lone ask command still asks, and a
# deny anywhere in the call still wins. Decision ask-commands-run-alone: a
# leading `cd X &&`, `Set-Location X;` or `export NAME=value &&`, and an output tail (`| tail -N`,
# `| head -N`, `| Out-Null`, `&& echo done`, `; Write-Host done`), are no second command, so that call
# asks once. Any other chained command still denies. CHAIN_ASK is the rule id the deny prints (the lane slug;
# the cases below pin it, so one edit re-points them all). ALONE is the one word the remedy must
# carry. Each ask rule's own id is NOT in REASON_MAY_NAME for this rule, so a reason that names an
# ask command must still avoid every FORBIDDEN_IN_A_REASON fragment.
CHAIN_ASK = "ask-alone"
ALONE = "alone"


def chained_ask(name, command, **kw):
    """One case: `command` holds an ask command chained with other commands, so it denies, never asks."""
    more = kw.pop("carries", ())
    carries = (ALONE,) + ((more,) if isinstance(more, str) else tuple(more))
    sh(name, command, "deny", CHAIN_ASK, carries=carries, **kw)


# The first lines of a create_session that is no lane and no standing role (rule lane-start-no-brief-line): the not-a-lane
# line and the `Push to: none` line it needs.
NOT_A_LANE = "Not a lane: a side session.\nPush to: none"

# The cases after the helpers above are section files in tests/guard/. A section file's first line is
# `# section <n>`, where n orders them. n need not be a FAMILY line: a section with no FAMILY statement, such as s00442, keeps the module's default family, misc.
# They run here, in this module's globals, in n order: the case and log-check order is the one-file order.
SECTION_DIR = os.path.join(HERE, "..", "tests", "guard")
# Each function a section registers here runs in main's finally, before ROOT is removed: a section that holds a file
# under ROOT lets it go here, since Windows cannot delete an open file and the removal ignores the error.
RELEASE_BEFORE_CLEANUP = []


def load_sections(section_dir):
    """Run each section file of section_dir here, in n order. No file, or a set the shared loader faults, stops the run."""
    sections = _guard_sections.read(section_dir)
    if not sections:
        sys.exit("fixture setup failed: no section file in %s, so the run would hold no case" % section_dir)
    faults = _guard_sections.faults(sections)
    if faults:
        sys.exit("\n".join("fixture setup failed: %s %s" % (os.path.join(section_dir, name), message)
                           for name, message in faults))
    _loading["folder"] = os.path.abspath(section_dir)
    LOADED_SECTIONS.update(name for name, _, _ in sections)
    for name, _, text in sorted(sections, key=lambda section: section[1]):
        before = len(globals().get("LOG_CHECKS", ()))  # the first section to define LOG_CHECKS starts from none
        exec(compile(text, os.path.join(section_dir, name), "exec"), globals())
        SECTION_LOGS[name] = [label for label, _check in globals().get("LOG_CHECKS", ())[before:]]
        if SECTION_NAMES is not None:  # a log check a section adds to LOG_CHECKS directly is that section's
            for label in SECTION_LOGS[name]:
                SECTION_OWNERS.setdefault(("log", label), set()).add(name)


# The holders the kill section starts outlive a run unless the run stops them. The sections load at import, so the
# reap is set up before the first section runs: a sys.exit or an exception in a later section ends the run through the
# interpreter's exit, which runs atexit. SIGTERM or SIGHUP runs _on_term, which reaps and exits with 128 + the
# signal number.
HOLDER_RECORD = os.environ.get("GUARD_HOLDER_RECORD", "")  # the pids the run started, read by test_guard_beat.py
HOLDER_WAIT = 10.0  # seconds, in all, for the holders to end once signalled: a hang cap, never a pause
ORPHAN_PIDS = []  # the holders' pids, in the order they started (note_holder)
HOLDER_STARTS = {}  # pid -> its start time as ps reads it at its start: the reap signals only a pid that still has it
HOLDERS_STOPPED = []  # one entry once the reap has run, so the atexit call after main's finally does nothing


def note_holder(pid):
    """Record a holder the kill cases start, with its start time now."""
    HOLDER_STARTS[pid] = holder_start(pid)  # read first: a pid is recorded only once its start time is known
    ORPHAN_PIDS.append(pid)


def proc_fields(pid):
    """The fields of /proc/<pid>/stat after its command name: [] once no process has the pid, None when this system has
    no /proc. The command name is in parentheses and may hold spaces, so the split starts after the last ')'."""
    if not os.path.isdir("/proc/self"):
        return None
    try:
        with open("/proc/%d/stat" % pid, encoding="utf-8") as stat:
            text = stat.read()
    except OSError:
        return []
    return text[text.rfind(")") + 2:].split()


def holder_start(pid):
    """The start time of `pid` as ps prints it: "" when no process has the pid, None when ps cannot tell. With ps missing
    from PATH the start time is read from /proc where that exists, so a holder is recorded and reaped in the same form."""
    try:
        done = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=10)
    except FileNotFoundError:  # ps missing from PATH
        fields = proc_fields(pid)
        if fields is None:
            return None
        return fields[19] if fields else ""  # field 22 of /proc/<pid>/stat: the start time, in clock ticks since boot
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else ""


def holder_ended(pid):
    """True once `pid` has ended: no process has it, or it is a zombie, whose exit waits only to be collected. It is
    never called ended when ps cannot tell, so the wait on it runs to its cap."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        return False  # alive, but not ours to signal
    try:
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True,
                               timeout=10).stdout.strip()
    except FileNotFoundError:  # ps missing from PATH: the state is read from /proc where that exists
        fields = proc_fields(pid)
        if fields is None:
            return False
        return not fields or fields[0].startswith("Z")  # field 3 of /proc/<pid>/stat: the state
    except (OSError, subprocess.SubprocessError):
        return False
    return not state or state.startswith("Z")


def ps_on_path():
    """True when an executable ps is on PATH. The reap names it when a holder's start time cannot be read."""
    folders = os.environ.get("PATH", "").split(os.pathsep)
    return any(os.access(os.path.join(folder, "ps"), os.X_OK) for folder in folders if folder)


def stop_holders():
    """Stop every holder the kill cases started, and wait up to HOLDER_WAIT for each to end. A holder is signalled only
    while ps still gives the start time it had when note_holder recorded it, so a pid that a later process took is left
    alone. A holder that called setsid leads its own group, and its group goes with it. It runs once. It never raises:
    a step that fails is reported on stderr and the rest still runs, so the run's exit code does not change."""
    if HOLDERS_STOPPED:
        return
    try:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)  # a second TERM or INT must not cut this reap short
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        if os.name != "nt":  # a HUP during the reap must not cut it short either; Windows has no SIGHUP
            signal.signal(signal.SIGHUP, signal.SIG_IGN)
    except (OSError, ValueError, KeyboardInterrupt):
        pass  # an interrupt that lands here ends the ignores early; the reap below still runs
    # Set after the ignores: a flag set first lets an INT in the gap leave atexit nothing to reap.
    HOLDERS_STOPPED.append(True)
    try:
        reap_holders()
    except Exception as err:  # last guard: the reap is never the reason a run fails
        print("stop_holders: the reap failed: %s" % err, file=sys.stderr, flush=True)


def reap_holders():
    if HOLDER_RECORD:
        try:
            with open(HOLDER_RECORD, "w", encoding="utf-8") as record:
                record.write("".join("%d\n" % pid for pid in ORPHAN_PIDS))
        except OSError as err:
            print("stop_holders: cannot write the holder record %s: %s" % (HOLDER_RECORD, err),
                  file=sys.stderr, flush=True)
    owned = globals().get("OWNED")  # the sleep the kill section holds, a child of this run
    if owned is not None:
        try:
            owned.kill()
            owned.wait(timeout=HOLDER_WAIT)
        except (OSError, subprocess.SubprocessError):
            pass
    signalled = []
    for pid in list(ORPHAN_PIDS):
        if os.name != "nt":  # no ps on Windows: each holder is ended by its own pid there
            now = holder_start(pid)
            if now == "":
                continue  # it has ended
            if now is None:
                reason = "ps missing from PATH" if not ps_on_path() else "ps gave no start time"
                print("stop_holders: holder pid %d not signalled: %s, so its start time is unconfirmed"
                      % (pid, reason), file=sys.stderr, flush=True)
                continue
            if now != HOLDER_STARTS.get(pid):
                print("stop_holders: holder pid %d not signalled: ps does not confirm the start time it had "
                      "when it started" % pid, file=sys.stderr, flush=True)
                continue
        try:
            if os.name == "nt":
                os.kill(pid, signal.SIGTERM)
            elif os.getpgid(pid) == pid and pid != os.getpgrp():
                os.killpg(pid, signal.SIGTERM)
            else:
                os.kill(pid, signal.SIGTERM)
        except OSError:
            pass  # it has ended already
        signalled.append(pid)
    if os.name == "nt":  # no waiting here: holder_ended would send Ctrl+C (os.kill with 0 is CTRL_C_EVENT on Windows)
        return
    deadline = time.monotonic() + HOLDER_WAIT
    for pid in signalled:
        while not holder_ended(pid) and time.monotonic() < deadline:
            time.sleep(0.02)
    for pid in signalled:
        if not holder_ended(pid):
            print("stop_holders: holder pid %d is still alive %.0f s after its signal" % (pid, HOLDER_WAIT),
                  file=sys.stderr, flush=True)


def _on_term(signum, frame):
    """SIGTERM or SIGHUP stops the holders, then the run exits with the conventional code for the signal
    (128 + its number)."""
    stop_holders()
    sys.exit(128 + signum)


atexit.register(stop_holders)  # every exit that runs the interpreter's exit code
signal.signal(signal.SIGTERM, _on_term)
if os.name != "nt":  # Windows has no SIGHUP
    if signal.getsignal(signal.SIGHUP) is signal.SIG_DFL:  # a closed terminal sends HUP; a run that starts with HUP ignored (nohup) keeps the ignore
        signal.signal(signal.SIGHUP, _on_term)
# GUARD_SECTIONS=<tests/guard file>[,<file>...]: run only the checks the named section files registered. The whole suite
# still loads, so the filter sees who registers what. A registration is credited to every section file on the stack
# when it is made, so a helper one file defines and another calls belongs to both. A section that adds to LOG_CHECKS
# directly is credited to that section. A run without GUARD_SECTIONS keeps the plain list and dict.
SECTION_NAMES = [p for p in os.environ["GUARD_SECTIONS"].split(",") if p] if "GUARD_SECTIONS" in os.environ else None
SECTION_OWNERS = {}  # ("case", name) or ("log", label) -> the section file names that registered it
LOADED_SECTIONS = set()  # the section file names load_sections ran
SECTION_LOGS = {}  # section file name -> the labels it added to LOG_CHECKS directly on this system
_loading = {"folder": None}  # the section folder load_sections is running


def _credit(key):
    """Credit a registration to each section file on the stack: the one that made it and every caller above it."""
    frame = sys._getframe(1)
    while frame is not None:
        if _loading["folder"] and os.path.dirname(os.path.abspath(frame.f_code.co_filename)) == _loading["folder"]:
            SECTION_OWNERS.setdefault(key, set()).add(os.path.basename(frame.f_code.co_filename))
        frame = frame.f_back


class _CreditedCases(list):
    def append(self, case):
        _credit(("case", case["name"]))
        list.append(self, case)


class _CreditedFamilies(dict):
    def __setitem__(self, label, family):
        _credit(("log", label))
        dict.__setitem__(self, label, family)

    def setdefault(self, label, family=None):
        _credit(("log", label))  # credited even when the label is already set: a second registration is still one
        return dict.setdefault(self, label, family)

    def update(self, *args, **kwargs):
        for label, family in dict(*args, **kwargs).items():
            self[label] = family


if SECTION_NAMES is not None:
    CASES = _CreditedCases(CASES)
    LOG_FAMILY = _CreditedFamilies(LOG_FAMILY)
# The filter's stdout holds only its own lines: a section's load chatter (a print, a warning) goes to stderr.
with contextlib.redirect_stdout(sys.stderr) if SECTION_NAMES is not None else contextlib.nullcontext():
    load_sections(os.environ.get("GUARD_SECTION_DIR") or SECTION_DIR)
# A log check appended to LOG_CHECKS_EXTRA after its join is in no run. Refuse that, rather than drop it.
UNJOINED = [label for label, check in LOG_CHECKS_EXTRA if (label, check) not in LOG_CHECKS]
if UNJOINED:
    sys.exit("fixture setup failed: %d log check(s) were appended to LOG_CHECKS_EXTRA after its join and "
             "never run, first: %s" % (len(UNJOINED), UNJOINED[0]))

# A section set the loader refuses must stop a run before any case. A refusal that reads as a pass would hide
# every case the set holds, so each check below runs a child run of this runner on such a set and reads the stop.
# The child runs the family that builds no fixture, so each check costs one import. The checks join LOG_CHECKS
# directly: LOG_CHECKS_EXTRA has joined already, and an append to it here would be the loss this check refuses.
NO_SYMLINK = "a symlink needs a privilege this Windows run does not hold, so this check does not run here"
EMPTY_SECTIONS_LABEL = "sections: a run with no section file stops before any case"
DUPLICATE_SECTIONS_LABEL = "sections: two section files with one number stop the run before any case"
NAME_NUMBER_LABEL = "sections: a section file named for another number than its header stops the run before any case"
LATE_APPEND_LABEL = "sections: a log check appended after the join stops the run before any case"


def section_child_run(folder, family="load-brake", extra_env=None):
    """This runner, in a child process, on the section files of `folder`, under `family` (the family that builds no
    fixture, unless a check names another) and with `extra_env` set on top of the runner's own environment.
    -> (rc, output), rc None when it does not end in 300 s. The child leads its own process group: a sleep that
    its import starts (OWNED) would hold a pipe open, so the output goes to a file, and the group ends with the child."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GUARD_", "MUTATE_ONLY"))}
    env.update(GUARD_SECTION_DIR=folder)
    if family:
        env["GUARD_FAMILY"] = family
    env.update(extra_env or {})
    posix = os.name != "nt"
    log = os.path.join(folder, "child-output.txt")
    with open(log, "w", encoding="utf-8") as out:
        child = subprocess.Popen([sys.executable, os.path.join(HERE, "test_guard.py")], env=env, stdout=out,
                                 stderr=subprocess.STDOUT, **({"start_new_session": True} if posix else {}))
        try:
            rc = child.wait(timeout=300)
        except subprocess.TimeoutExpired:
            rc = None
            child.kill()
        finally:
            if posix:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except OSError:
                    pass  # the group has already ended
    with open(log, encoding="utf-8", errors="replace") as f:
        return rc, f.read()


def section_refusal_check(build, want):
    """A check: the child run on the folder that `build` fills must stop nonzero, and its output must hold `want`."""
    def check():
        folder = tempfile.mkdtemp(dir=ROOT)
        build(folder)
        rc, out = section_child_run(folder)
        if rc is None:
            return False, "the run did not end within 300 s on a section set it must refuse"
        if rc == 0:
            return False, "the run passed with rc 0 on a section set it must refuse"
        if want not in out:
            return False, "the run stopped, but not on the refusal: %s" % ((out.strip().splitlines() or [""])[-1][:100])
        return True, "the run stops before any case, rc %d" % rc
    return check


def build_empty(folder):
    """A folder with no section file in it."""


def build_with_extra(extra_name, extra_text):
    """A builder: every real section file, copied in, and one more file, `extra_name`, holding `extra_text`."""
    def build(folder):
        # A copy, not a link: a symlink needs a privilege the Windows run does not hold.
        for name in os.listdir(SECTION_DIR):
            if name.endswith(".py"):
                shutil.copyfile(os.path.join(SECTION_DIR, name), os.path.join(folder, name))
        with open(os.path.join(folder, extra_name), "w", encoding="utf-8") as f:
            f.write(extra_text)
    return build


def build_late_append(folder):
    """Every real section file, linked in, and one more that appends to LOG_CHECKS_EXTRA after the join."""
    for name in os.listdir(SECTION_DIR):
        if name.endswith(".py"):
            os.symlink(os.path.join(SECTION_DIR, name), os.path.join(folder, name))
    with open(os.path.join(folder, "s99999-late.py"), "w", encoding="utf-8") as f:
        f.write('# section 99999\nLOG_CHECKS_EXTRA.append(("sections: a late append", lambda: (True, "")))\n')


for _label, _check in (
        (EMPTY_SECTIONS_LABEL, section_refusal_check(build_empty, "no section file in")),
        (DUPLICATE_SECTIONS_LABEL, section_refusal_check(build_with_extra("s00442-second.py", "# section 442\n"),
                                                         "section number 442 is on 2 section files")),
        (NAME_NUMBER_LABEL, section_refusal_check(build_with_extra("s99997-wrong.py", "# section 99998\n"),
                                                  "name number 99997 disagrees with its header, section 99998")),
):
    LOG_FAMILY[_label] = "sections"
    LOG_CHECKS = LOG_CHECKS + ((_label, _check),)
    FIXTURELESS_CHECKS.add(_check)
if os.name != "nt":
    _late_check = section_refusal_check(build_late_append, "were appended to LOG_CHECKS_EXTRA after its join")
    LOG_FAMILY[LATE_APPEND_LABEL] = "sections"
    LOG_CHECKS = LOG_CHECKS + ((LATE_APPEND_LABEL, _late_check),)
    FIXTURELESS_CHECKS.add(_late_check)
else:
    skip_case(LATE_APPEND_LABEL, NO_SYMLINK)
    LOG_FAMILY[LATE_APPEND_LABEL] = "sections"  # its family is sections, not the last section file's

# The SKIP rows join last, so a skip_case anywhere above, the simulator one too, prints its row.
LOG_CHECKS = LOG_CHECKS + tuple(SKIP_ROWS)

# Log checks in the literal and the appended extras are tagged by section above. These prefixes give
# each one its rule's family instead, so GUARD_FAMILY=<rule> runs its log checks too. A prefix that
# matches no label, or more than one, stops the run: a typo must not leave a log check untagged.
LOG_RULE_FAMILY = (
    ("log: one line per refusal", "frozen"),
    ("log: the refused file is named", "frozen"),
    ("log: a project config edit", "frozen"),
    ("log: a cap lift is asked", "model-cap"),
    ("log: a cap lift under a deep path", "model-cap"),
    ("cap: the printed reason is bounded", "model-cap"),
    ("trim: a guard crash fails open", "paths"),
    ("merge-checks: a merge tool that cannot load", "merge"),
    ("merge-checks: a merge tool that exits at import", "merge"),
    ("merge-checks: a gh that never answers", "merge"),
    ("powershell: a backslash path survives", "paths"),
    ("drive-path: off Windows", "paths"),
    ("drive-path: on Windows", "paths"),
    ("wsl: a PowerShell script tag keeps its backslashes", "wsl"),
    ("wsl: a split segment keeps the PowerShell tag", "wsl"),
    ("log: an unreadable subject", "shared-tree"),
    ("log: a hard reset in an agent-owned", "shared-tree"),
    ("log: checkout -- in an agent-owned", "shared-tree"),
    ("log: an unforced worktree remove", "branch-worktree"),
    ("log: a forced worktree remove", "branch-worktree"),
    ("log: a quoted or abbreviated force", "branch-worktree"),
    ("per-file kill: log: a quoted or abbreviated force", "branch-worktree"),
    ("log: a branch delete with no resolvable base", "branch-worktree"),
    ("stack: the refusal never names", "shared-tree"),
    ("playwright: the refusal names the stale", "env"),
    ("split_segments: a comment starting a word", "paths"),
    ("liveness: process_start_ms splits", "kill"),
    ("liveness: windows arm splits", "kill"),
    ("liveness: session_is_live carries", "branch-worktree"),
    ("liveness: worktree_live_session answers None on an unreadable", "branch-worktree"),
    ("liveness: worktree_live_session matches two", "branch-worktree"),
    ("liveness: worktree_live_session answers None when", "branch-worktree"),
    ("liveness: worktree_live_session answers False for a live record whose folder was removed",
     "branch-worktree"),
    ("liveness: worktree_live_session answers None for a record whose cwd sits under a removed folder",
     "branch-worktree"),
    ("liveness: worktree_live_session answers None for permission denied", "branch-worktree"),
    ("liveness: worktree_live_session answers None for an absent target", "branch-worktree"),
    ("liveness: worktree_live_session answers None for a removed record folder without",
     "branch-worktree"),
    ("liveness: worktree_live_session answers None for a record whose parent folder is also absent",
     "branch-worktree"),
    ("liveness: worktree_live_session answers False for a record whose parent folder exists",
     "branch-worktree"),
    ("liveness: session_is_live reads an implied", "branch-worktree"),
    ("liveness: process_start_ms reads a repeated-hour start (01:30 CDT)", "kill"),
    ("liveness: process_start_ms reads a repeated-hour start (01:30 CST)", "kill"),
    ("liveness: session_is_live says True for a repeated-hour start (01:30 CDT)", "branch-worktree"),
    ("liveness: session_is_live says True for a repeated-hour start (01:30 CST)", "branch-worktree"),
    ("worktree-home: orchestrator", "worktree-home"),
    ("worktree-home: any session's write into another checkout of its clone", "worktree-home"),
    ("worktree-home: any session's write into another checkout is refused after a cd", "worktree-home"),
    ("worktree-home: an absolute cd into another checkout is refused after an untracked move", "worktree-home"),
    ("worktree-home: pushd into another checkout", "worktree-home"),
    ("worktree-home: a write into a worktree in the session's own scratchpad", "worktree-home"),
    ("worktree-home: an owner override lifts the cross-checkout", "worktree-home"),
    ("worktree-home: the cross-checkout read costs", "worktree-home"),
    ("worktree-home: a cd into another checkout of the clone is refused", "worktree-home"),
    ("worktree-home: the other-checkout refusal names the EnterWorktree call", "worktree-home"),
    ("worktree-home: a cd into another checkout is refused when it is a relative climb", "worktree-home"),
    ("worktree-home: an agent's cd into a sibling agent tree", "worktree-home"),
    ("worktree-home: a cd to a checkout's own root", "worktree-home"),
    ("worktree-home: the cd exemptions pass", "worktree-home"),
    ("worktree-home: an agent's write into its own red-run folder", "worktree-home"),
    ("worktree-home: the own red-run folder's root", "worktree-home"),
    ("worktree-home: a red-run folder nested under another linked worktree", "worktree-home"),
    ("worktree-home: a write into the own red-run folder spelled", "worktree-home"),
    ("worktree-home: a cd in a comment, in quotes", "worktree-home"),
    ("worktree-home: an owner override lifts a bare cd", "worktree-home"),
    ("worktree-home: a later path field", "worktree-home"),
    ("worktree-home: a lone cd or Set-Location", "worktree-home"),
    ("worktree-home: a cd or Set-Location into the home chained", "worktree-home"),
    ("worktree-home: a /c/ cwd inside", "worktree-home"),
    ("worktree-home: a cd or Set-Location outside the home", "worktree-home"),
    ("worktree-home: a lone move with a separator", "worktree-home"),
    ("worktree-home: sl, chdir and set-location", "worktree-home"),
    ("worktree-home: the merge rule reads", "worktree-home"),
    ("worktree-home: the shared-tree rule reads", "worktree-home"),
    ("worktree-home: the builder test-edit rule reads", "worktree-home"),
    ("worktree-home: the frozen-path rule reads", "worktree-home"),
    ("worktree-home: the config-edit rule reads", "worktree-home"),
    ("worktree-home: the agent cap rule reads", "worktree-home"),
    ("worktree-home: a builder write to a test file from a /c/ cwd", "worktree-home"),
    ("worktree-home: a builder write to product code from a /c/ cwd", "worktree-home"),
    ("worktree-home: a builder write to a path in no repository from a /c/ cwd", "worktree-home"),
    ("cite-by-id: a -F file that cannot be read", "cite"),
    ("env: heredoc-allow-strip", "env"),
    ("roadmap-one-writer: a push starts one rev-parse", "push-delete"),
)
# The prefixes name the repo's own sections' checks. Another section folder (GUARD_SECTION_DIR) holds none of them.
for _prefix, _family_name in (() if os.environ.get("GUARD_SECTION_DIR") else LOG_RULE_FAMILY):
    _hits = [label for label in LOG_FAMILY if label.startswith(_prefix)]
    if len(_hits) != 1:
        sys.exit("fixture setup failed: log family prefix %r matches %d log checks, want 1"
                 % (_prefix, len(_hits)))
    LOG_FAMILY[_hits[0]] = _family_name


# B4, ruling 59a: the clock the ready budget counts from is the guard's load start. guard.py sets guard_merge's HOOK_START to its own
# _load_start after its load loop. Both names are read with getattr, so a name that is absent is an assert, not a crash.
RB_B4_LABEL = "ready-budget: guard_merge counts its budget from the guard's load start, _load_start (ruling 59a)"


def rb_case_guard_hands_its_load_start_to_guard_merge():
    guard = _load_guard_module()  # the guard under test, loaded in this process; its load loop runs at import
    merge = sys.modules.get("guard_merge")
    if merge is None:
        return False, "scope: guard.py loaded no guard_merge module, so no clock is handed over"
    hook_start = getattr(merge, "HOOK_START", None)
    load_start = getattr(guard, "_load_start", None)
    if not isinstance(hook_start, (int, float)) or isinstance(hook_start, bool):
        return False, "guard_merge.HOOK_START is %r, want guard's load start: the ready budget counts from the first read" % (hook_start,)
    if not isinstance(load_start, (int, float)) or isinstance(load_start, bool):
        return False, "guard.py holds no load start (_load_start) to hand guard_merge"
    if hook_start != load_start:
        return False, "guard_merge.HOOK_START is %r, want guard's _load_start %r" % (hook_start, load_start)
    return True, "guard_merge counts its budget from guard's load start, %r" % (load_start,)


LOG_FAMILY[RB_B4_LABEL] = "ready-mcp-mark-guard"
LOG_CHECKS = LOG_CHECKS + ((RB_B4_LABEL, rb_case_guard_hands_its_load_start_to_guard_merge),)

# A case or log check with a family that FAMILIES does not name would hide from GUARD_FAMILY.
_UNNAMED = sorted({c["family"] for c in CASES} - set(FAMILIES))
_BAD_LOG = [(label, LOG_FAMILY.get(label)) for label, _ in LOG_CHECKS
            if LOG_FAMILY.get(label) not in FAMILIES]
if _UNNAMED or _BAD_LOG:
    sys.exit("fixture setup failed: families not in FAMILIES: cases %s, log checks %s"
             % (_UNNAMED, _BAD_LOG))


# Debt: build-disk-guard (decision build-dirs-reaped-at-agent-end, Part 2), until a threshold is measured.


# A log check returns (SKIP, note) when it cannot run on this platform. run_cases prints a SKIP line for
# it and counts it in the summary. It is never printed as PASS, and it is never a failure.
SKIP = "skip"


GUARD_SUITE = "hooks/test_guard.py"  # the suite name every guard row carries; its group is the case's family


def _record_case(name, family, took, fixture, ok):
    """Hands one case or log check to the case-times home: its own seconds, its fixture seconds apart.
    `ok` is True, False or SKIP (a skip is shown and counted, never a pass)."""
    outcome = "skip" if ok == SKIP else "pass" if ok else "fail"
    case_times.record(GUARD_SUITE, family, name, took - fixture, fixture, outcome)


def printed_rule(reason):
    """The rule a printed reason leads with: the text before its first ": ", or "(none)" when it has no ": "."""
    head, sep, _ = reason.partition(": ")
    return " ".join(head.split()) if sep else "(none)"


def case_input(case):
    """The input a case judges, on one line: its raw payload, else its command, else its tool input as JSON."""
    if case["raw"] is not None:
        text = str(case["raw"])
    elif "command" in case["tool_input"]:
        text = str(case["tool_input"]["command"])
    else:
        text = json.dumps(case["tool_input"], sort_keys=True, default=str)
    return " ".join(text.split())[:160]


def fail_note(note, case):
    """The trailing note of a FAIL line: its cause, then the case's section line and its input, in one pair of
    parentheses. merge.py's GUARD_NOTE reads that pair as the note, so the case text it reads stays the name alone."""
    cause = note.strip()[1:-1] if note.strip() else ""
    where = "at %s, input: %s" % (case["where"], case_input(case))
    return "  (%s; %s)" % (cause, where) if cause else "  (%s)" % where


RULE_EXACT_SEEN = {"rule": 0, "mismatch": 0, "mismatch_right": 0, "unset": 0}


def rule_exact_report(case, got, reason):
    """GUARD_RULE_EXACT=report: one line for a case whose printed rule is not its wanted rule, and one for a deny or ask
    case that names no rule. The verdict was decided before this runs, and it is not changed here."""
    if case["rule"]:
        RULE_EXACT_SEEN["rule"] += 1
        printed = printed_rule(reason)
        if printed != case["rule"]:
            right = got == case["expected"]
            RULE_EXACT_SEEN["mismatch"] += 1
            RULE_EXACT_SEEN["mismatch_right"] += int(right)
            say("rule-mismatch\t%s\t%s\t%s\t%s\t%s\t%s" % (
                case["family"], case["name"], case["rule"], printed, got, case["expected"]))
    elif case["expected"] in ("deny", "ask"):
        RULE_EXACT_SEEN["unset"] += 1
        say("rule-unset\t%s\t%s\t%s" % (case["family"], case["name"], case["expected"]))


def builds_all(item):
    """True for a log check, a (label, check) pair, that makes its process build every fixture. A case is a dict, and a
    skip row reads no fixture."""
    return not isinstance(item, dict) and item not in SKIP_ROWS and item[1] not in FIXTURELESS_CHECKS


def own_items(items):
    """The items this process runs, before the name filter: its shard of them, or a part's share of the whole shard."""
    if GUARD_PART and FULL_BUILD_COST:
        j, k, i, n = map(int, GUARD_PART.split("/"))
        if GUARD_SHARD == (i + j * n, n * k):  # a part given any other shard takes the plain cut of it
            return split_over(shard_of(items, (i, n)), k, builds_all, FULL_BUILD_COST)[j]
    return shard_of(items, GUARD_SHARD)


def run_cases():
    mode = os.environ.get("GUARD_TESTS", "")
    if mode not in GUARD_TESTS_MODES:
        say("GUARD_TESTS=%r: want unset, 'windows-slice' or 'macos-slice'. Nothing ran." % mode)
        return 2
    if RULE_EXACT not in RULE_EXACT_MODES:
        say("GUARD_RULE_EXACT=%r: want unset, 'report' or 'exact'. Nothing ran." % RULE_EXACT)
        return 2
    # its rows name the repo's own sections. A run of one named case (MUTATE_ONLY) does not need it.
    checks_arms = not (os.environ.get("GUARD_SECTION_DIR") or os.environ.get("MUTATE_ONLY"))
    problems = macos_arm_problems() if checks_arms else []
    if problems:
        for problem in problems:
            say("macos arm check FAIL: " + problem)
        return 1
    tag = SLICE_TAG.get(mode)
    fam = GUARD_FAMILY
    cases = [c for c in CASES if (not tag or c[tag]) and (not fam or c["family"] == fam)]
    logs = [(label, check) for label, check in LOG_CHECKS
            if (not mode or (tag == "windows" and check in WINDOWS_CHECKERS)
                or (tag == "macos" and check not in WINDOWS_CHECKERS
                    and macos_reached(LOG_FAMILY.get(label), None)))
            and (LOG_FAMILY.get(label) == fam if fam
                 else SECTION_NAMES is not None or LOG_FAMILY.get(label) not in OPT_IN)]  # a named file runs its opt-in checks
    names = None
    if SECTION_NAMES is not None:  # GUARD_SECTIONS: only the checks the named section files registered
        names = section_names()
        if names is None:
            return 2
        if not names:
            say("GUARD_SECTIONS: no named file registers a check. PASS, nothing ran.")
            return 0
        wanted = set(names)
        cases = [c for c in cases if SECTION_OWNERS.get(("case", c["name"]), set()) & wanted]
        logs = [(label, check) for label, check in logs if SECTION_OWNERS.get(("log", label), set()) & wanted]
    total = len(cases) + len(logs)
    if mode and not total:
        say("GUARD_TESTS=%s: no case is tagged. Nothing ran." % mode)
        return 2
    # MUTATE_ONLY: set by hooks/mutate_shared.py's first stage, run only the named cases.
    only = os.environ.get("MUTATE_ONLY")

    def named(item):  # a case is named by its name, a log check by its label
        return not only or only in (item["name"] if isinstance(item, dict) else item[0])
    # One list, so a shard takes its share of the log checks too, and the shards stay disjoint. The name filter
    # comes after the shard, so a shard's share does not move when a name is given.
    picked = [c for c in own_items(cases + logs) if named(c)]
    cases = [c for c in picked if isinstance(c, dict)]
    logs = [c for c in picked if not isinstance(c, dict)]
    say("guard cases, %d in all" % (len(CASES) + len(LOG_CHECKS)))
    say("GUARD_TESTS=%s GUARD_FAMILY=%s: %d cases selected to run"
        % (mode or "(unset)", fam or "(unset)", len(picked) if only else total))
    say("GUARD_SHARD=%d/%d: %d of those cases run in this shard" % (GUARD_SHARD + (len(picked),)))
    skip_checks = {check for _, check in SKIP_ROWS}  # a skip row returns SKIP without any fixture
    if only or names is not None:  # a prefix that is no PASS, FAIL or SKIP, so the case-line count does not read these as results
        for item in picked:
            label = item["name"] if isinstance(item, dict) else "log: " + item[0]
            if names is None:
                say("selected: " + label)
            else:  # the filter's view: the section files that registered it, then run or skip on this system
                key = ("case", item["name"]) if isinstance(item, dict) else ("log", item[0])
                kind = "skip" if not isinstance(item, dict) and item[1] in skip_checks else "run"
                say("selected: %s\t%s\t%s" % (label, ",".join(sorted(SECTION_OWNERS.get(key, ()))), kind))
    if names is not None and os.environ.get("GUARD_SECTIONS_LIST") == "1":  # the listing only: no check runs
        return 0
    if names is not None and logs and not cases and all(check in skip_checks for _, check in logs):
        for label, check in logs:
            say("SKIP  %s  (%s)" % (label, check()[1]))
        say("GUARD_SECTIONS: every check of %s skips on this system (%d skipped, none ran), so this passes"
            % (", ".join(names), len(logs)))
        return 0
    say("fixtures under " + ROOT)
    say("")
    failed = 0
    ran = 0
    skipped = 0
    if not fam and names is None:  # one row per opt-in family that has checks here, shard or not, so no run drops it silently
        for name in sorted(OPT_IN):
            if any(LOG_FAMILY.get(label) == name for label, _ in LOG_CHECKS):
                skipped += 1
                say("SKIP  %s  (opt-in family, not run unless named: %s)" % (name, OPT_IN[name]))
    for case in cases:
        ran += 1
        beat("case %d of %d, before it runs" % (ran, len(cases)))
        fixture0, clock0 = _FIXTURE_S[0], time.perf_counter()
        got, reason = decide(case)
        took = time.perf_counter() - clock0
        beat("case %d of %d, after it ran" % (ran, len(cases)))
        rule_exact_report(case, got, reason)
        ok = got == case["expected"]
        note = ""
        if ok and case.get("silent") and reason:
            ok = False
            note = "  (an allow that must be silent printed: %s)" % reason[:90]
        elif ok and RULE_FAILS and got != "allow" and not case["rule"]:
            ok = False
            note = "  (no rule is named for this %s: add rule= to the case)" % got
        elif ok and RULE_FAILS and case["rule"] and printed_rule(reason) != case["rule"]:
            ok = False
            note = "  (the reason prints rule %r, not %r: %s)" % (printed_rule(reason), case["rule"], reason[:90])
        elif ok and case["carries"] and [f for f in case["carries"] if not carried(f, reason)]:
            ok = False
            note = "  (the reason does not carry %r: %s)" % (
                [f for f in case["carries"] if not carried(f, reason)][0], reason[:90])
        elif ok and case.get("stderr_carries") and [f for f in case["stderr_carries"] if not carried(f, case.get("stderr", ""))]:
            ok = False
            note = "  (the stderr does not carry %r)" % (
                [f for f in case["stderr_carries"] if not carried(f, case.get("stderr", ""))][0],)
        elif ok and case["lacks"] and [f for f in case["lacks"] if f in reason]:
            ok = False
            note = "  (the reason carries %r, which it must not: %s)" % (
                [f for f in case["lacks"] if f in reason][0], reason[:90])
        elif ok and got != "allow" and names_the_target(reason, case["rule"]):
            ok = False
            note = "  (the reason names the forbidden target %r)" % names_the_target(
                reason, case["rule"])
        elif not ok:
            note = "  (%s)" % reason[:110] if reason else ""
        _record_case(case["name"], case["family"], took, _FIXTURE_S[0] - fixture0, ok)
        failed += 0 if ok else 1
        if not ok:
            note = fail_note(note, case)
        say("%s  %-6s(want %-6s)  [%-11s] %s%s" % (
            "PASS" if ok else "FAIL", got, case["expected"], case["tool"], case["name"], note))
    say("rule-total\t%d mismatches in %d cases with a rule, %d of them on a verdict that was right; "
        "%d deny or ask cases name no rule" % (RULE_EXACT_SEEN["mismatch"], RULE_EXACT_SEEN["rule"],
                                              RULE_EXACT_SEEN["mismatch_right"], RULE_EXACT_SEEN["unset"]))
    if any(builds_all(item) for item in logs):
        materialize_all()  # a log check names its fixtures in its own code, not in a case's fields
    for label, checker in logs:
        beat("log check, before it runs")
        if "guard_merge" in sys.modules:  # a check that calls the guard here stands for a hook that starts now
            sys.modules["guard_merge"].HOOK_START = time.monotonic()
        fixture0, clock0 = _FIXTURE_S[0], time.perf_counter()
        ok, note = checker()
        took = time.perf_counter() - clock0
        beat("log check, after it ran")
        _record_case("log: " + label, _family(label), took, _FIXTURE_S[0] - fixture0, ok)
        if ok == SKIP:  # cannot run on this platform: shown and counted, never a PASS, never a failure
            skipped += 1
            say("SKIP  %s  (%s)" % (label, note))
            continue
        ran += 1
        failed += 0 if ok else 1
        say("%s  %-6s(want %-6s)  [%-11s] %s  (%s)" % (
            "PASS" if ok else "FAIL", "logged" if ok else "wrong", "logged", "Bash", label, note))
    say("")
    if names is not None and not ran and not failed and skipped:  # every named check skips here: nothing to fail
        say("GUARD_SECTIONS: every check of %s skips on this system (%d skipped, none ran), so this passes"
            % (", ".join(names), skipped))
        return 0
    if fam and not ran and not failed and skipped:  # a named family whose every check skips here could not run here
        say("test_guard: every check of GUARD_FAMILY=%s skips on this system (%d skipped, none ran): exit %d, could not run here"
            % (fam, skipped, CANNOT_RUN))
        return CANNOT_RUN
    if (mode or fam or only or GUARD_SHARD != (1, 1) or names is not None) and not ran:
        say("test_guard FAIL: ran 0 cases (GUARD_TESTS=%s, GUARD_FAMILY=%s, MUTATE_ONLY=%s, "
            "GUARD_SHARD=%d/%d matched none, or matched only skips: %d skipped)" % (
                mode or "(unset)", fam or "(unset)", only or "(unset)", GUARD_SHARD[0], GUARD_SHARD[1],
                skipped))
        return 1
    if failed:
        say("test_guard FAIL: %d of %d cases wrong, %d skipped" % (failed, ran, skipped))
        return 1
    say("test_guard PASS: %d of %d cases right, %d skipped" % (ran, ran, skipped))
    return 0


# A section file whose text names one of these registers a check, so a file with no credited check that has one is refused.
REGISTRATION_TEXT = re.compile(r"(?<![\w.])(?:add|sh|chained_ask|skip_case)\(|\bLOG_CHECKS|\bLOG_FAMILY|(?<![\w.])CASES\b")


def section_names():
    """The file names in GUARD_SECTIONS. A name that cannot be read, or is not a section file of the loaded folder, gives
    None (nothing runs). A file that no check is credited to is said so and dropped, unless its text names a registration,
    which is refused as None: the record missed a check, and a pass would hide it."""
    folder = os.path.realpath(_loading["folder"])
    names = []
    for path in SECTION_NAMES:
        try:
            with open(path, "rb"):
                pass
        except OSError as err:
            say("GUARD_SECTIONS: %s cannot be read: %s. Nothing ran." % (path, err.strerror))
            return None
        name = os.path.basename(path)
        if os.path.dirname(os.path.realpath(path)) != folder or name not in LOADED_SECTIONS:
            say("GUARD_SECTIONS: %s is not a section file of %s. Nothing ran." % (path, _loading["folder"]))
            return None
        names.append(name)
    if not names:
        say("GUARD_SECTIONS names no file. Nothing ran.")
        return None
    kept = []
    for name in names:
        if any(name in files for files in SECTION_OWNERS.values()):
            kept.append(name)
            continue
        with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as section:
            if REGISTRATION_TEXT.search(section.read()):
                say("GUARD_SECTIONS: %s names a registration that no check is credited to. Nothing ran." % name)
                return None
        say("%s: registers no check, so it runs none" % name)
    return kept


def main():
    _mark("case registration (module code after the fixtures)")
    try:
        rc = run_cases()
    finally:
        stop_holders()  # atexit runs it again, which does nothing
        for release in RELEASE_BEFORE_CLEANUP:
            release()
        shutil.rmtree(ROOT, ignore_errors=True)
    _timing_report()
    return rc


if __name__ == "__main__":
    sys.exit(main())
