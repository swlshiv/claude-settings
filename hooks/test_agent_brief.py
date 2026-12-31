#!/usr/bin/env python3
"""Cases for hooks/agent_brief.py, a SubagentStart hook. Standard library only, plus hooks/guard.py,
which reads the agent frontmatter.

Run it from the repository root:

    python hooks/test_agent_brief.py

A name prefix after the file runs only the cases whose name starts with it:

    python hooks/test_agent_brief.py cut

Contract (the hook's own docstring). On each agent start
the hook prints one JSON object on stdout and exits 0:
    {"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": "<text>"}}
- additionalContext holds the standing rules: a scope line that follows `agent_type` from the hook
  input (builder, test-author, reviewer, Explore, record-writer, designer, design-reviewer, refuter), the general scope
  line for any other or missing type, fewer than LINE_LIMIT lines in all, and under the enforced additionalContext cap
  (hooks/limits.json, read by limits.field_cap). Each scope line is pinned in full.
  The two standing git lines are pinned in full, and they are the same for every type. One bans git stash, with no
  worktree condition. The other bans git reset with one of the discard flags in RESET_DISCARD_FLAGS (guard_shared_tree),
  git checkout of a path and git restore, only outside the agent's own worktree: a folder under .claude/worktrees
  (guard.agent_owned_worktree). The guard allows those discarding acts in such a worktree. In a hand-made worktree it
  refuses a whole-tree discard and allows a checkout or restore of named files. The main checkout refuses them all
  (decision agent-worktree-discard-is-noted). A plain, soft or mixed reset is not named.
- The push line, the commit-trailer line and the record-path line appear for builder,
  test-author, record-writer, designer and any other type; never for reviewer, Explore, Plan,
  claude-code-guide, design-reviewer or refuter, which only read.
- The staged-diff line holds `git diff --cached --stat`. It appears once for each type that
  commits (builder, test-author, record-writer, designer and any other type) and never for a
  read-only type. Decision lanes-start-in-tool-worktrees.
- The commit-evidence line (`Commit the test evidence ...`) appears once, word for word, in the brief of each writer
  role: builder, test-author, record-writer and designer, and of a general or missing type, which the hook treats
  as a writer. No read-only type gets it.
- Three habit lines, each naming the guard rule that refuses its act: pipe-hides-git-failure, two-worktrees-one-branch
  and readonly-shell-write. Every type's brief holds exactly one line naming pipe-hides-git-failure. A writing type's
  brief holds exactly one line naming two-worktrees-one-branch, and a read-only type's brief holds none. A read-only
  type's brief holds exactly one line naming readonly-shell-write, and a writing type's brief holds none. The line-set
  cases check them, and leave them out of the exact line sets.
- A read-only type's brief holds exactly one line with `gh pr checkout`, the branch switch line, and a writing type's
  brief holds none. One sentence of it says never to run git switch, a git checkout of a branch or gh pr checkout in a
  shared checkout. The line says to read another branch with git show or git diff by its ref, and names the rule
  readonly-shell-write or the decision readonly-agent-moves-no-checkout. The line-set cases check it.
- Every type's brief holds one principle line: "- Principle (rule:outcomes-decision-is-argument): " and then the
  sentences lint/rule_audit.py anchor_sentences reads for that anchor, whole (no word limit), without the list bullet.
  The hook reads them at each start and holds no copy. The home is the CLAUDE.md beside its own lint/ folder, or, when
  that file is only an `@<repo>/CLAUDE.md` pointer (a copy install) or is not there (a cloud generation,
  installs/<id>/), the repo CLAUDE.md that the config dir's pointer names. When no home has the anchor, the line ends
  with PRINCIPLE_GLOSS instead.
- The code-reading line appears once in the brief of each read-only role that reads code to decide: Plan, Explore and the
  refuter. It holds how code is read (a fetch of origin, `git show`, `git grep`, origin/stable, the head's diff against
  origin/main, the SHA read, and that the cwd may be behind). No other type gets it, and the hook starts no git to print it.
- A plugin-namespaced type (`my-plugin:builder`) gets the scope of its bare name. The match ignores
  case: `Builder` and `explore` get the scope and the line set of their role.
- When the payload's cwd holds a .github/stamp.json whose cite.form is set, one brief line
  carries the form of every kind, in kind order. A cite.pattern with no cite.form adds no line.
- Each note rule that check_record_slugs.AGENT_FORM_RULES holds reaches every type's context, rendered
  with the note folder and the old notes file from lint/layout.py. The note form sits on one line, and the
  old notes file line says it takes deletes only. A changed or added rule in that list reaches the brief
  with no edit to the hook.
- A notes list past the enforced cap of additionalContext (hooks/limits.json, cut by hooks/hook_text.py fit) keeps the
  standing rules whole and first and the first notes in order, and ends with a "showing K of N" line and a pointer. A brief
  under the cap is not cut.
- The brief holds one `Local time: ...` line, the line `local_time.py --agent` prints for the same clock, so the
  SubagentStart event starts this hook alone. The clock is pinned by LOCAL_TIME_NOW (TIME_ENV). A local_time that fails
  on import drops that line only: the brief still prints, exit 0.
- Junk or empty stdin, or a guard_core that fails on import: the time line alone on stdout (the line
  `local_time.py --agent` prints for the same clock), exit 0, and at most one stderr line that starts
  `agent_brief:`. An internal error that also fails the time line: no stdout, exit 0, one stderr line.
  The hook fails open.

Interface (Claude Code hooks reference, SubagentStart): stdin is one JSON object with
`hook_event_name` "SubagentStart", `agent_id`, and `agent_type`.

Override the module under test with the env var AGENT_BRIEF_UNDER_TEST.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.environ.get("AGENT_BRIEF_UNDER_TEST") or os.path.join(HERE, "agent_brief.py")
sys.path.insert(0, HERE)
import guard  # noqa: E402  the one reader of agent frontmatter keys (guard.frontmatter_keys), not a copy of it here
import guard_core  # noqa: E402  the one home of the refuter role's name (REFUTER_ROLE), read below and never typed here
import guard_shared_tree  # noqa: E402  the one home of the discard flags (RESET_DISCARD_FLAGS), read below and never typed here
from tool_lists_test import tokens, unread_list  # noqa: E402  the one reader of tool lists (hooks/tool_lists_test.py)
import hook_text  # noqa: E402  the one cutter of hook text (hooks/hook_text.py): the brief's size and more line are checked against it
import limits  # noqa: E402  the one reader of the caps (hooks/limits.py field_cap), so the cap is never a literal here
sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))  # appended: a module already in sys.modules wins
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import case_runner_test  # noqa: E402  the one zero-case check for a hand runner (hooks/case_runner_test.py)
import agent_brief  # noqa: E402  the one home of the split line (COMMON in hooks/agent_brief.py), read here and never typed here
# The split line is one constant, SPLIT_RULE, holding the whole brief line with its "- " bullet. A missing constant is None,
# and the set and copy cases below then fail by name instead of crashing.
SPLIT_RULE = getattr(agent_brief, "SPLIT_RULE", None)
SPLIT_LINE = SPLIT_RULE if SPLIT_RULE is not None else "- (agent_brief has no SPLIT_RULE constant)"  # no brief holds it
SPLIT_COPY_KEY = "When worktree isolation refuses a"  # the opening both wordings of the split sentence share, so either copy fails
# The measured shapes the constant must carry, each a stable fragment: the avoid list, literal absolute paths, hiding git, and
# the two phrases that say a shell call holding git avoids a loop and that each git command runs in its own shell call.
SPLIT_SHAPES = ("loop", "heredoc", "$(", "backtick", "subshell", "$VAR", "absolute path", "hide git",
                "In a shell call whose text holds git, avoid a loop", "each git command in its own shell call")

CWD = "/tmp/agent-brief-test"
MISSING = object()  # payload() leaves agent_type out of the JSON when this is passed
# A guard_core with no REFUTER_ROLE reads as REFUTER_MISSING: each case that names the role then fails on the missing
# name, and refuter_name_check says so in words, never by a crash at import.
REFUTER_MISSING = "<no REFUTER_ROLE in guard_core>"
REFUTER = getattr(guard_core, "REFUTER_ROLE", REFUTER_MISSING)
TYPES = ["builder", "test-author", "reviewer", "Explore", "record-writer", "designer", "design-reviewer", REFUTER]

# Full scope line per type, pinned verbatim. Edit here only when the hook's text changes on purpose.
SCOPE_LINE = {
    "builder": "- Scope: builder. Never edit tests or test config. A mutant goes to a test-author. Report a test change you need.",
    "test-author": "- Scope: test-author. Edit tests and test config only. Never edit product code.",
    "reviewer": "- Scope: reviewer. Never edit, write, stage, commit, or push. Read and run checks only.",
    "Explore": "- Scope: Explore. Never edit. Read and search only.",
    "record-writer": "- Scope: record-writer. Edit Markdown (*.md) files only. Report any other change needed.",
    "designer": "- Scope: designer. Edit files in the repo's design folder only. Report any other change needed. "
                "Your brief names your designer kind: blind, informed or directed. In a blind designer, never read "
                "the current screen, its code, its screenshots, its mockups, or the repo's design spec and tokens.",
    "design-reviewer": "- Scope: design-reviewer. Never edit, write, stage, commit, or push. Read and render only.",
    REFUTER: "- Scope: %s. Never edit, write, stage, commit, or push. Read only." % REFUTER,
}
GENERAL_LINE = ("- Scope: do only what your brief names. A builder never edits tests; "
                "a test-author never edits product code; a reviewer and Explore never edit; "
                "a record-writer edits Markdown only.")


def standing_git_lines(flags):
    """The two standing git lines for the discard flags `flags`. The stash ban holds for every type. The reset ban,
    with a checkout of a path and a restore, holds only outside the agent's own worktree, a folder under .claude/worktrees."""
    return [
        "- Never run git stash.",
        "- Outside your own agent worktree (a folder under .claude/worktrees), never run git reset with one of the flags %s, git checkout of a path, or git restore." % "/".join(flags),
    ]


STASH_LINE, RESET_LINE = standing_git_lines(guard_shared_tree.RESET_DISCARD_FLAGS)  # the flags come from the constant, never typed here
STAGED_KEY = "git diff --cached --stat"  # the stable fragment of the staged-diff line; the wording may change
# Non-scope lines in hook order, after the scope line. Builder, test-author, record-writer, designer and any
# unknown type commit and push; reviewer, Explore, Plan, claude-code-guide and design-reviewer do not, so they
# get the shorter set. The staged-diff line is not in this list: line_set_check(staged=True) leaves it out.
# The report line, pinned in full: a report is succinct and kept to the big rocks, and the brief may name a size.
REPORT_LINE = ("- Keep the report succinct and to the big rocks; the brief may name a size for it. "
               "Order: Done, Deviations, Input Needed, Next.")
WRITER_RULES = [
    "Standing rules for this agent:",
    STASH_LINE,
    RESET_LINE,
    SPLIT_LINE,
    "- Push only with: git push origin HEAD:<branch>.",
    "- Make no gh call unless your brief names it.",
    REPORT_LINE,
    "- End each commit message with: Co-Authored-By: <model> <noreply@anthropic.com>",
    "- Name no record path in a commit message. The only exception is the Drops-lines: trailer.",
    "- Before you end, stop each server you started, by the $! from the same call or through the harness.",
]
READER_RULES = [
    "Standing rules for this agent:",
    STASH_LINE,
    RESET_LINE,
    SPLIT_LINE,
    "- Make no gh call unless your brief names it.",
    REPORT_LINE,
]
# The commit-evidence line goes to every writer: the four writer roles, and a general or missing type, which the hook
# treats as a writer. Its place in the brief is not pinned here: line_set_check leaves it out, and the commit-evidence
# cases below pin its text and its readers.
COMMIT_EVIDENCE_LINE = ("- Commit the test evidence your work made this round (a test-result bundle) in your worktree. "
                        "Never leave it untracked there. If your scope does not cover the file, report its path instead.")
EVIDENCE_KEYS = ("Commit the test evidence", "Never leave it untracked")  # stable fragments: a line of any wording that holds one counts
# (label, agent type) for each writer. A missing type is MISSING: payload() then leaves agent_type out of the JSON.
EVIDENCE_WRITERS = [
    ("builder", "builder"),
    ("test-author", "test-author"),
    ("record-writer", "record-writer"),
    ("designer", "designer"),
    ("a general (unknown) type", "some-new-agent"),
    ("a missing agent type", MISSING),
]
EVIDENCE_NONWRITERS = ["reviewer", "Explore", "Plan", "claude-code-guide", "design-reviewer", REFUTER]
# HABIT LINES: one-line habits, each naming the guard rule that refuses its act, and the branch switch line below. Each rule id is the string the guard
# passes to refuse (hooks/guard.py, hooks/guard_readonly.py, hooks/guard_stream.py). None is a constant to read, so the ids
# are typed here. A habit line is found by its id, whatever its wording.
HABIT_EVERY = "pipe-hides-git-failure"  # every type: never pipe a git write
HABIT_WRITERS = "two-worktrees-one-branch"  # writing types only: never check out a branch another worktree holds
HABIT_READERS = "readonly-shell-write"  # read-only types only: no shell write
# The branch switch line, read-only types only: the guard refuses a read-only agent's switch in a checkout it does not own.
# It is found by the one command no other line names. switch_problem pins what it must say.
HABIT_SWITCH = "gh pr checkout"
SWITCH_BAN_PARTS = ("never", "git switch", "git checkout", HABIT_SWITCH, "shared checkout")  # one sentence holds them all
SWITCH_READ_PARTS = ("git show", "git diff")  # how to read another branch, by its ref
SWITCH_SLUGS = (HABIT_READERS, "readonly-agent-moves-no-checkout")  # the line names the rule or the decision
HABIT_KEYS = (HABIT_EVERY, HABIT_WRITERS, HABIT_READERS, HABIT_SWITCH)
# What a writing type's brief holds, then what a read-only type's brief holds.
WRITER_HABITS = {HABIT_EVERY: True, HABIT_WRITERS: True, HABIT_READERS: False, HABIT_SWITCH: False}
READER_HABITS = {HABIT_EVERY: True, HABIT_WRITERS: False, HABIT_READERS: True, HABIT_SWITCH: True}
PUSH_KEY = "Push only with"
TRAILER_KEY = "End each commit message with"
RECORD_KEY = "Name no record path"
LINE_LIMIT = 23  # a brief stays under this many lines; one of them shows the writing rule
FOLDER_KEY = "mkdir -p"  # the stable fragment of the scratchpad folder line; its own cases pin it
PRINCIPLE_ID = "outcomes-decision-is-argument"  # the anchor whose sentences every brief reiterates
PRINCIPLE_LEAD = "- Principle (rule:%s): " % PRINCIPLE_ID
PRINCIPLE_GLOSS = "a decision is an argument, not law"  # the fallback text when the home cannot be read
WRITING_KEY = "rule:output-write-in-ste"  # the writing rule line; its own case is writing_line_check
TIME_KEY = "Local time: "  # the start of the time line local_time prints; the line-set and cut cases skip it, its own cases pin it
INJECT_ERROR = (  # runs the hook with json.loads and json.dumps raising, to force an internal error
    "import json, runpy, sys\n"
    "def boom(*args, **kwargs):\n"
    "    raise RuntimeError('injected by test_agent_brief')\n"
    "json.loads = boom\n"
    "json.dumps = boom\n"
    "sys.argv = sys.argv[1:]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)

CASES = []


def payload(agent_type=MISSING, cwd=CWD):
    """One SubagentStart payload, shaped as the docs: session_id, transcript_path, cwd,
    permission_mode, hook_event_name, agent_id, agent_type. `agent_type` MISSING drops the key."""
    body = {
        "session_id": "abc123",
        "transcript_path": cwd + "/transcript.jsonl",
        "cwd": cwd,
        "permission_mode": "default",
        "hook_event_name": "SubagentStart",
        "agent_id": "a1b2c3",
    }
    if agent_type is not MISSING:
        body["agent_type"] = agent_type
    return json.dumps(body)


def child_env(extra_env):
    """The environment for a child run: the caller's, plus `extra_env` (None keeps the caller's as it is)."""
    return None if extra_env is None else dict(os.environ, **extra_env)


def run(stdin_text, extra_env=None):
    """Return (rc, stdout, stderr) for one run of the hook, or None when the hook file is absent."""
    if not os.path.exists(HOOK):
        return None
    result = subprocess.run([sys.executable, HOOK], input=stdin_text, capture_output=True,
                            encoding="utf-8", timeout=30, env=child_env(extra_env))
    return result.returncode, result.stdout, result.stderr


def context_of(out):
    """Return (additionalContext, None) when stdout is the documented one-line object, else
    (None, problem)."""
    if len(out.strip().splitlines()) != 1:
        return None, "expected one line of JSON, got %d lines" % len(out.strip().splitlines())
    try:
        parsed = json.loads(out)
    except ValueError:
        return None, "expected one JSON object, got %r" % out[:120]
    if not isinstance(parsed, dict) or set(parsed) != {"hookSpecificOutput"}:
        return None, "top-level keys are %r, want only hookSpecificOutput" % (
            sorted(parsed) if isinstance(parsed, dict) else type(parsed).__name__)
    block = parsed["hookSpecificOutput"]
    if not isinstance(block, dict) or set(block) != {"hookEventName", "additionalContext"}:
        return None, "hookSpecificOutput keys are %r" % (
            sorted(block) if isinstance(block, dict) else type(block).__name__)
    if block["hookEventName"] != "SubagentStart":
        return None, "hookEventName is %r" % block["hookEventName"]
    text = block["additionalContext"]
    if not isinstance(text, str) or not text.strip():
        return None, "additionalContext is empty or not a string"
    return text, None


def context_for(stdin_text, extra_env=None):
    """Run the hook and return (additionalContext, None), or (None, problem)."""
    got = run(stdin_text, extra_env)
    if got is None:
        return None, "the hook file is missing: %s" % HOOK
    rc, out, err = got
    if rc != 0:
        return None, "exit %d: %s" % (rc, err.strip()[:120])
    return context_of(out)


RUN_FOLDER = None  # made on the first request of the run, so an import leaks no folder (test-temp-standard)


def repo_tree(extras=None, config=None):
    """A repo-shaped folder in this run's folder: its layout extras file when `extras` is text, its .github/stamp.json
    when `config` is a dict. The hook reads both through the payload's cwd. main() removes the run folder."""
    global RUN_FOLDER
    if RUN_FOLDER is None:
        RUN_FOLDER = _test_temp.run_folder()
    root = tempfile.mkdtemp(prefix="brief-tree-", dir=RUN_FOLDER)
    if extras is not None:
        write_under(root, ".claude/layout-extras.json", extras)
    if config is not None:
        write_under(root, ".github/stamp.json", json.dumps(config))
    return root


def write_under(root, rel, text):
    """Write `text` to `rel` under `root`, making its folders."""
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def brief_in(root, agent_type="builder"):
    """Run the hook with `root` as the payload's cwd. Return (additionalContext, None), or (None, problem)."""
    return context_for(payload(agent_type, cwd=root))


def has_line(text, *parts):
    """True when one line of text holds every part, in the order given."""
    for line in text.split("\n"):
        pos = 0
        for part in parts:
            pos = line.find(part, pos)
            if pos < 0:
                break
            pos += len(part)
        else:
            return True
    return False


def scope_lines(text):
    return [line for line in text.split("\n") if line.startswith("- Scope")]


def scope_check(expected):
    """Build a check: exactly one scope line, and it equals the pinned line for `expected`.
    Any key not in SCOPE_LINE (such as "general") pins GENERAL_LINE."""
    want = SCOPE_LINE.get(expected, GENERAL_LINE)

    def check(text):
        scopes = scope_lines(text)
        if len(scopes) != 1:
            return "want one scope line, got %d" % len(scopes)
        if scopes[0] != want:
            return "scope line is %r, want %r" % (scopes[0][:120], want[:120])
        return None
    return check


def builder_scope_check(*parts, lacks=()):
    """Build a check: exactly one scope line, and it holds every part and none of `lacks`, case-insensitively."""
    def check(text):
        scopes = scope_lines(text)
        if len(scopes) != 1:
            return "want one scope line, got %d" % len(scopes)
        low = scopes[0].lower()
        for part in parts:
            if part not in low:
                return "scope line lacks %r: %r" % (part, scopes[0][:120])
        for part in lacks:
            if part in low:
                return "scope line holds %r: %r" % (part, scopes[0][:120])
        return None
    return check


def brief_lines_check(present):
    """Build a check: the push, trailer and record-path lines are all there (present=True), or
    none of them is (present=False)."""
    def check(text):
        for key in (PUSH_KEY, TRAILER_KEY, RECORD_KEY):
            found = [line for line in text.split("\n") if key in line]
            if present and not found:
                return "no line holds %r" % key
            if not present and found:
                return "a line holds %r: %r" % (key, found[0][:90])
        return None
    return check


def rule_check(parts):
    def check(text):
        if has_line(text, *parts):
            return None
        return "no line of the context holds %r in order" % (parts,)
    return check


def add(name, kind, stdin=None, check=None, fn=None):
    CASES.append({"name": name, "kind": kind, "stdin": stdin, "check": check, "fn": fn})


def dispatch(case):
    """Return None when the case passes, else a note saying why not."""
    if case["kind"] == "custom":
        return case["fn"]()
    if case["kind"] == "bad":
        got = run(case["stdin"], TIME_ENV)  # pinned: the fail-open path reads the clock for its time line
        if got is None:
            return "the hook file is missing: %s" % HOOK
        rc, out, err = got
        if rc != 0:
            return "exit %d: %s" % (rc, err.strip()[:120])
        problem = time_alone_problem(out)
        if problem:
            return problem
        err_lines = err.strip().splitlines() if err.strip() else []
        if len(err_lines) > 1:
            return "want at most one stderr line, got %d" % len(err_lines)
        if err_lines and not err_lines[0].startswith("agent_brief:"):
            return "stderr line is %r, want it to start 'agent_brief:'" % err_lines[0][:120]
        return None
    text, problem = context_for(case["stdin"])
    if problem:
        return problem
    return case["check"](text)


# SHAPE: no case of its own. context_for() checks the one-line JSON shape on every "context"
# case. The scope rows (one per type) and the general row for a missing type cover the same inputs.

# RULES: each standing rule is in the context. The rule lines are the same for every type.
RULES = [
    ("rule: never git stash, with no worktree condition",
     ("Never run git stash.",)),
    ("rule: outside the agent's own worktree (a folder under .claude/worktrees), never git reset with a discard flag, git checkout of a path, or git restore",
     ("Outside your own agent worktree (a folder under .claude/worktrees), never run git reset with one of the flags",
      "/".join(guard_shared_tree.RESET_DISCARD_FLAGS), "git checkout of a path", "git restore")),
    ("rule: push only with git push origin HEAD:<branch>",
     ("Push only with", "git push origin HEAD:<branch>")),
    ("rule: no gh call unless the brief names it",
     ("Make no gh call", "unless your brief names it")),
    ("rule: report is succinct and kept to the big rocks, a brief may name a size, then the label order Done, Deviations, Input Needed, Next",
     ("Keep the report succinct and to the big rocks", "the brief may name a size", "Done,", "Deviations,", "Input Needed,", "Next.")),
    ("rule: each commit message ends with the Co-Authored-By trailer",
     ("End each commit message with", "Co-Authored-By: <model> <noreply@anthropic.com>")),
    ("rule: no record path in a commit message, except the Drops-lines trailer",
     ("Name no record path in a commit message", "Drops-lines:")),
]
for _label, _parts in RULES:
    add(_label, "context", payload("builder"), rule_check(_parts))


# The code-reading line: one line for the read-only roles that read code to decide (Plan, Explore, refuter). Its wording
# and place are the hook's. A test pins the parts it must hold, in any order, and that it is the one line with
# CODE_READ_KEY. The reviewer, design-reviewer and claude-code-guide get none (their own rules name the ref they read),
# and neither does any writer.
CODE_READ_KEY = "git grep"  # a stable fragment: a line of any wording that holds it is the code-reading line
CODE_READ_PARTS = ("git fetch origin", "origin/main", "git show", "git grep", "origin/stable",
                   "git diff origin/main...", "sha", "behind")  # lower case: the line is lower-cased before the test
CODE_READ_ROLES = ["Explore", "Plan", REFUTER]
# Every other read-only role, from the hook's own READ_ONLY set, so a role added there gets the read-only line-set case.
CODE_READ_NONROLES = sorted(agent_brief.READ_ONLY - set(CODE_READ_ROLES))


def code_read_lines(text):
    """The lines of the brief that hold the code-reading key, whatever their wording."""
    return [line for line in text.split("\n") if CODE_READ_KEY in line]


def code_read_problem(text, want):
    """None when the brief holds the code-reading line as `want` says: exactly one line that holds every part of
    CODE_READ_PARTS when `want` is True, and no such line when it is False."""
    lines = code_read_lines(text)
    if not want:
        return ("a role that reads no code for a decision gets a code-reading line: %r" % lines[0][:90]) if lines else None
    if len(lines) != 1:
        return "want one code-reading line, got %d" % len(lines)
    low = lines[0].lower()
    missing = [part for part in CODE_READ_PARTS if part not in low]
    if missing:
        return "the code-reading line lacks %r: %r" % (missing[0], lines[0][:120])
    return None


def code_read_without_git_check():
    """Scope first: the PATH the case sets holds no git. Then the Explore brief still holds the code-reading line, so the
    hook makes no git call at agent start, and it stays fail-open and cheap."""
    kept = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p and not shutil.which("git", path=p)]
    path = os.pathsep.join(kept)
    if shutil.which("git", path=path):
        return "scope: git is still on the PATH the case sets, so the case tests nothing"
    text, problem = context_for(payload("Explore"), extra_env={"PATH": path})
    if problem:
        return problem
    return code_read_problem(text, True)


def habit_problem(text, habit):
    """None when, for each rule id in `habit`, the brief holds exactly one line naming it (True) or none (False)."""
    for rule_id, want in habit.items():
        hits = [line for line in text.split("\n") if rule_id in line]
        if rule_id == HABIT_READERS:  # a switch line of its own may name the rule too: count the file-write line
            hits = [line for line in hits if HABIT_SWITCH not in line] or hits
        if want and len(hits) != 1:
            return "want one line that names %s, got %d" % (rule_id, len(hits))
        if not want and hits:
            return "a line names %s, want none: %r" % (rule_id, hits[0][:90])
        if want and rule_id == HABIT_SWITCH:
            problem = switch_problem(hits[0])
            if problem:
                return problem
    return None


def switch_problem(line):
    """None when the branch switch line says what it must, in any wording."""
    low = line.lower()
    sentences = re.split(r"(?<=\.)\s+", low)
    if not any(all(part in sentence for part in SWITCH_BAN_PARTS) for sentence in sentences):
        return "no one sentence of the branch switch line holds all of %s: %r" % (", ".join(SWITCH_BAN_PARTS), line[:200])
    missing = [part for part in SWITCH_READ_PARTS if part not in low]
    if missing or not re.search(r"\bref\b", low):
        return "the branch switch line does not say to read another branch with git show or git diff by its ref: %r" % line[:200]
    if not any(slug in low for slug in SWITCH_SLUGS):
        return "the branch switch line names neither %s: %r" % (" nor ".join(SWITCH_SLUGS), line[:200])
    return None


def line_set_check(expected, staged=False, code_read=None, role=None, habit=None):
    """Build a check: the non-scope lines equal `expected`, in order. With `staged`, the staged-diff line is
    left out first: its place in the brief is not pinned here, and staged_check pins that it appears once.
    With `code_read` (True or False), the code-reading line is checked by code_read_problem and left out of the set.
    With `habit` (WRITER_HABITS or READER_HABITS), the scope line must be `role`'s first (scope before the subject), then
    habit_problem checks the habit lines; the habit lines are left out of the set."""
    def check(text):
        if habit is not None:
            problem = scope_check(role)(text)
            if problem:
                return problem
            problem = habit_problem(text, habit)
            if problem:
                return problem
        if code_read is not None:
            problem = code_read_problem(text, code_read)
            if problem:
                return problem
        rules = [line for line in text.split("\n") if not line.startswith("- Scope")]
        if staged:
            rules = [line for line in rules if STAGED_KEY not in line]
        rules = [line for line in rules if not any(key in line for key in EVIDENCE_KEYS)]  # its own cases: commit evidence
        rules = [line for line in rules if not any(key in line for key in HABIT_KEYS)]  # its own check: habit_problem
        rules = [line for line in rules if TIME_KEY not in line]  # its own cases: the local time line
        rules = [line for line in rules if FOLDER_KEY not in line]  # its own cases: the scratchpad folder line
        rules = [line for line in rules if PRINCIPLE_ID not in line]  # its own cases: the principle line
        rules = [line for line in rules if WRITING_KEY not in line]  # its own case: the writing rule line
        rules = [line for line in rules if CODE_READ_KEY not in line]  # its own check: code_read_problem
        noted = rendered_rules()  # the note rules have their own cases below, so a line that holds one is left out here
        rules = [line for line in rules if not any(rule in line for rule in noted)]
        if rules == expected:
            return None
        if len(rules) != len(expected):
            missing = [want for want in expected if want not in rules]  # names the first pinned line the context lacks
            named = "; no line is %r" % missing[0][:90] if missing else ""
            return "%d non-scope lines, want %d%s" % (len(rules), len(expected), named)
        for got, want in zip(rules, expected):
            if got != want:
                return "line is %r, want %r" % (got[:90], want[:90])
        return None
    return check


for _t in ["builder", "test-author", "record-writer", "designer"]:
    add("line set: %s gets the writer set, and no code-reading line" % _t, "context", payload(_t),
        line_set_check(WRITER_RULES, staged=True, code_read=False, role=_t, habit=WRITER_HABITS))
# The two general types the brief names: a short list, so no copy of another list (lint/check_copied_lists.py FLOOR is 5).
for _t in ["general-purpose", "claude"]:
    add("line set: %s gets the writer set, and no code-reading line" % _t, "context", payload(_t),
        line_set_check(WRITER_RULES, staged=True, code_read=False, role=_t, habit=WRITER_HABITS))
add("line set: a general (unknown) type gets the writer set, and no code-reading line", "context",
    payload("some-new-agent"),
    line_set_check(WRITER_RULES, staged=True, code_read=False, role="some-new-agent", habit=WRITER_HABITS))
add("line set: a missing agent type gets the writer set, and no code-reading line", "context", payload(),
    line_set_check(WRITER_RULES, staged=True, code_read=False, role=MISSING, habit=WRITER_HABITS))
for _t in CODE_READ_NONROLES:
    add("line set: %s gets the six-line set, and no code-reading line" % _t, "context", payload(_t),
        line_set_check(READER_RULES, code_read=False, role=_t, habit=READER_HABITS))
# The read-only roles that read code to decide get the six-line set and the one code-reading line (decision plan-refuter
# names the refuter). Failure class: a read-only role given the writer set, or a role that reads code with no line about it.
for _t in CODE_READ_ROLES:
    add("line set: %s gets the six-line set and the one code-reading line" % _t, "context", payload(_t),
        line_set_check(READER_RULES, code_read=True, role=_t, habit=READER_HABITS))
# Plugin-prefixed read-only types take the reader set too (the prefix split must reach them).
add("line set: plugin-prefixed my-plugin:reviewer gets the six-line set, and no code-reading line", "context",
    payload("my-plugin:reviewer"), line_set_check(READER_RULES, code_read=False, role="reviewer", habit=READER_HABITS))
add("line set: plugin-prefixed ns:Explore gets the six-line set and the one code-reading line", "context",
    payload("ns:Explore"), line_set_check(READER_RULES, code_read=True, role="Explore", habit=READER_HABITS))
# The code-reading line prints with no git on PATH: the hook makes no git call at agent start.
add("code-reading line: an Explore brief holds it with no git on PATH, so the hook starts no git", "custom",
    fn=code_read_without_git_check)


# COMMIT EVIDENCE: a writer commits the test evidence its work made in its own worktree and never leaves it untracked
# there. The line goes to every writer once per brief. A read-only role never commits, so it never gets the line.
def evidence_lines(text):
    """The lines of the brief that hold a commit-evidence fragment, whatever their wording."""
    return [line for line in text.split("\n") if any(key in line for key in EVIDENCE_KEYS)]


def evidence_word_check(agent_type):
    """Build a check: the brief for `agent_type` holds COMMIT_EVIDENCE_LINE word for word, as one whole line."""
    def check():
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        if COMMIT_EVIDENCE_LINE not in text.split("\n"):
            return "no line is the commit-evidence line %r" % COMMIT_EVIDENCE_LINE[:90]
        return None
    return check


def evidence_once_check(agent_type):
    """Build a check: exactly one line of the brief holds a commit-evidence fragment, so the line is not repeated."""
    def check():
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        hits = evidence_lines(text)
        if len(hits) != 1:
            return "want one line that holds a commit-evidence fragment, got %d" % len(hits)
        return None
    return check


def evidence_absent_check(agent_type):
    """Build a check: no line of the brief holds a commit-evidence fragment. Used for each role that never commits."""
    def check():
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        hits = evidence_lines(text)
        if hits:
            return "a role that never commits gets a commit-evidence line: %r" % hits[0][:90]
        return None
    return check


def standing_rules_check():
    """Every role still gets the standing rules line, whether or not it gets the commit-evidence line."""
    for agent_type in TYPES + ["Plan", "claude-code-guide", "some-new-agent", MISSING]:
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        if WRITER_RULES[0] not in text.split("\n"):
            return "agent type %r holds no %r line" % (agent_type, WRITER_RULES[0])
    return None


for _name, _t in EVIDENCE_WRITERS:
    add("commit evidence: %s gets the line word for word" % _name, "custom", fn=evidence_word_check(_t))
for _name, _t in EVIDENCE_WRITERS:
    add("commit evidence: %s gets the line once per brief" % _name, "custom", fn=evidence_once_check(_t))
for _t in EVIDENCE_NONWRITERS:
    add("commit evidence control: %s gets no commit-evidence line" % _t, "custom", fn=evidence_absent_check(_t))
add("commit evidence control: every role still gets the standing rules line", "custom", fn=standing_rules_check)


def git_line_check(want):
    """Build a check: the standing git line `want` is in the context exactly, for every agent type."""
    def check():
        for agent_type in TYPES + ["Plan", MISSING]:
            text, problem = context_for(payload(agent_type))
            if problem:
                return problem
            lines = text.split("\n")
            if want not in lines:
                held = [line[:90] for line in lines if "Never run" in line or "Outside your own agent worktree" in line]
                return "agent type %r holds %r, want %r" % (agent_type, held, want)
        return None
    return check


add("rules: the standing stash line is exactly %r for every agent type" % STASH_LINE, "custom",
    fn=git_line_check(STASH_LINE))
add("rules: the standing reset line is exactly %r for every agent type" % RESET_LINE, "custom",
    fn=git_line_check(RESET_LINE))


def stash_check():
    """No line of any agent type's context names git stash except the pinned stash line, so the stash ban has no
    worktree condition."""
    for agent_type in TYPES + ["Plan", MISSING]:
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        for line in text.split("\n"):
            if "git stash" in line and line != STASH_LINE:
                return "agent type %r holds a git stash line other than %r: %r" % (agent_type, STASH_LINE, line[:90])
    return None


add("rules: the stash ban has no worktree condition: no other line names git stash", "custom", fn=stash_check)


RESET_VERB = re.compile(r"\breset\b", re.IGNORECASE)  # every use of the verb, bare or with a flag
RESET_SENTENCE = "- Outside your own agent worktree (a folder under .claude/worktrees),"  # the one sentence that may hold the reset verb


def discard_flag_after(line, pos):
    """The discard flag that appears in `line` after position `pos`, or None when none does."""
    for flag in guard_shared_tree.RESET_DISCARD_FLAGS:
        if re.search(re.escape(flag) + r"(?![\w-])", line[pos:]):
            return flag
    return None


def reset_check():
    """Every agent type's context holds the reset verb only in the sentence that starts with RESET_SENTENCE, and a
    discard flag follows it in that sentence. No line bans a bare reset."""
    for agent_type in TYPES + ["Plan", MISSING]:
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        hits = [(line, hit) for line in text.split("\n") for hit in RESET_VERB.finditer(line)]
        if not hits:
            return "agent type %r holds no reset verb: the standing line %r is missing" % (agent_type, RESET_LINE)
        for line, hit in hits:
            if not line.startswith(RESET_SENTENCE):
                return "agent type %r holds the reset verb outside the sentence %r: %r" % (
                    agent_type, RESET_SENTENCE, line[:90])
            if discard_flag_after(line, hit.end()) is None:
                return "agent type %r holds a reset verb with no discard flag after it: %r" % (agent_type, line[:90])
    return None


add("rules: the reset verb holds only in the outside-worktree sentence, with a discard flag after it",
    "custom", fn=reset_check)

# A stand-in flag set. A context rebuilt with it must name it, which only holds when the hook reads the constant.
PATCHED_FLAGS = ("--patched-flag",)


def load_hook_fresh():
    """The hook module, loaded again from HOOK, so it reads RESET_DISCARD_FLAGS as it is now. Returns
    (module, None), or (None, problem) when the hook does not load."""
    try:
        spec = importlib.util.spec_from_file_location("agent_brief_fresh", HOOK)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, None
    except (Exception, SystemExit) as e:
        return None, "the hook does not load: %s" % (e,)


def patched_flags_check():
    """With RESET_DISCARD_FLAGS patched, a context rebuilt for every agent type names the patched reset line, not the real one."""
    want = standing_git_lines(PATCHED_FLAGS)[1]
    saved = guard_shared_tree.RESET_DISCARD_FLAGS
    guard_shared_tree.RESET_DISCARD_FLAGS = PATCHED_FLAGS
    try:
        hook, problem = load_hook_fresh()
        if problem:
            return problem
        for agent_type in TYPES + ["Plan", None]:
            try:
                got = hook.build(agent_type)
            except Exception as e:
                return "building the context for agent type %r raised: %s" % (agent_type, e)
            lines = got.split("\n")
            if want not in lines:
                return "with the constant patched, agent type %r lacks the line %r" % (agent_type, want)
            if RESET_LINE in lines:
                return "with the constant patched, agent type %r still names the real line %r" % (agent_type, RESET_LINE)
        return None
    finally:
        guard_shared_tree.RESET_DISCARD_FLAGS = saved


add("rules: with RESET_DISCARD_FLAGS patched, a rebuilt context names the patched flags for every type",
    "custom", fn=patched_flags_check)


def length_check():
    cap = limits.field_cap("additionalContext")
    if cap is None:
        return "limits.field_cap('additionalContext') is None: no enforced row caps the brief"
    for agent_type in TYPES + ["Plan", MISSING]:
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        lines = len(text.split("\n"))
        if lines >= LINE_LIMIT:
            return "agent type %r context is %d lines, want fewer than %d" % (agent_type, lines, LINE_LIMIT)
        size = hook_text._size(text)
        if size > cap:
            return "agent type %r context is %d characters, over the cap of %d" % (agent_type, size, cap)
    return None


add("length: the context stays under the line limit and the additionalContext cap for every agent type", "custom", fn=length_check)

# SCOPE: each type gets its own full scope line, and only that one.
for _t in TYPES:
    add("scope: %s gets its own full scope line" % _t, "context", payload(_t), scope_check(_t))

# GENERAL: an unknown, odd, or missing type gets the full general scope line.
GENERAL_CASES = [
    ("an unknown agent type gets the general line", payload("Plan")),
    ("an empty agent type gets the general line", payload("")),
    ("an agent type with a trailing space gets the general line", payload("builder ")),
    ("a null agent type gets the general line", payload(None)),
    ("a number agent type gets the general line", payload(7)),
    ("a list agent type gets the general line", payload(["builder"])),
    ("a missing agent type gets the general line", payload()),
    ("a JSON array on stdin gets the general line", "[1, 2]"),
    ("a JSON string on stdin gets the general line", '"builder"'),
]
def general_rows_check():
    """One case for the general-line rows. A failing row names itself in the note."""
    check = scope_check("general")
    for name, stdin in GENERAL_CASES:
        note = dispatch({"kind": "context", "stdin": stdin, "check": check})
        if note is not None:
            return "general: %s: %s" % (name, note)
    return None


add("general: %d odd-input rows each get the general scope line" % len(GENERAL_CASES),
    "custom", fn=general_rows_check)

# CASE FOLD: an agent type in other case takes the scope and the line set of its role (decision
# agents-get-standing-rules, the scope line varies by agent type). `Builder` gets the builder scope. `explore` is a reader with the
# Explore scope, so it gets none of the push, trailer and record-path lines.
add("case: Builder gets the builder scope line", "context", payload("Builder"), scope_check("builder"))
add("case: explore gets the Explore scope line", "context", payload("explore"), scope_check("Explore"))
add("case: explore gets the six-line set", "context", payload("explore"),
    line_set_check(READER_RULES, role="Explore", habit=READER_HABITS))

# The push, trailer and record-path lines are for the write-capable types and the general
# case, and never for reviewer or Explore.
for _t in ["builder", "test-author", "record-writer", "designer"]:
    add("brief lines: %s gets the push, trailer and record-path lines" % _t, "context",
        payload(_t), brief_lines_check(True))
add("brief lines: a missing agent type (general case) gets the push, trailer and record-path lines",
    "context", payload(), brief_lines_check(True))
for _t in ["reviewer", "Explore"]:
    add("brief lines: %s gets none of the push, trailer and record-path lines" % _t, "context",
        payload(_t), brief_lines_check(False))

# The builder never edits tests. A mutant is test content, so a builder never adds one, even when its brief
# asks: the scope line sends a mutant to a test-author.
add("builder scope: says never edit tests", "context", payload("builder"),
    builder_scope_check("never edit tests"))
add("builder scope: a mutant goes to a test-author", "context", payload("builder"),
    builder_scope_check("mutant", "test-author"))
add("builder scope: does not invite adding mutants when the brief asks", "context", payload("builder"),
    builder_scope_check("never edit tests", lacks=("add mutants", "brief asks")))

# PLUGIN NAMESPACE: `plugin:type` takes the scope of its bare type name.
add("namespace: my-plugin:builder gets the builder scope line", "context",
    payload("my-plugin:builder"), scope_check("builder"))


def internal_error_check():
    """An internal error prints nothing on stdout, one stderr line that starts `agent_brief:`,
    and exits 0."""
    if not os.path.exists(HOOK):
        return "the hook file is missing: %s" % HOOK
    result = subprocess.run([sys.executable, "-c", INJECT_ERROR, HOOK], input=payload("builder"),
                            capture_output=True, encoding="utf-8", timeout=30)
    if result.returncode != 0:
        return "exit %d: %s" % (result.returncode, result.stderr.strip()[:120])
    if result.stdout.strip():
        return "expected no stdout, got %s" % result.stdout.strip()[:120]
    err = result.stderr.strip().split("\n") if result.stderr.strip() else []
    if len(err) != 1:
        return "want one stderr line, got %d" % len(err)
    if not err[0].startswith("agent_brief:"):
        return "stderr line is %r, want it to start 'agent_brief:'" % err[0][:120]
    return None


add("error: an internal error gives no stdout, one agent_brief: stderr line, exit 0", "custom",
    fn=internal_error_check)

# GUARD_CORE FAILS ON IMPORT: the hook imports guard_core at module top, so this case runs the hook in a child whose
# guard_core raises on every attribute read, as a guard_core that fails at import does. `prelude` runs before the hook
# file, so the same child runner serves the red case (a broken guard_core) and its control (no prelude).
BROKEN_GUARD_CORE = (
    "import sys, types\n"
    "class _Broken(types.ModuleType):\n"
    "    def __getattr__(self, name):\n"
    "        raise RuntimeError('guard_core is broken')\n"
    "sys.modules['guard_core'] = _Broken('guard_core')\n"
)
HOOK_RUNNER = (
    "import runpy, sys\n"
    "sys.argv = sys.argv[1:]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)


def run_hook_after(prelude, stdin_text, extra_env=None):
    """Run the hook in a child that runs `prelude` first, then the hook file as __main__."""
    return subprocess.run([sys.executable, "-c", prelude + HOOK_RUNNER, HOOK], input=stdin_text,
                          capture_output=True, encoding="utf-8", timeout=30, env=child_env(extra_env))


def last_stderr_line(result):
    lines = result.stderr.strip().splitlines()
    return lines[-1][:120] if lines else "no stderr"


def guard_core_fails_check():
    """A guard_core that fails on import: the hook fails open, as its docstring says. Exit 0, no traceback,
    the time line alone on stdout (TIME_ENV pins its clock), and one stderr line that starts `agent_brief:`."""
    if not os.path.exists(HOOK):
        return "the hook file is missing: %s" % HOOK
    result = run_hook_after(BROKEN_GUARD_CORE, payload("builder"), TIME_ENV)
    if result.returncode != 0:
        return "exit %d when guard_core fails on import, want 0: %s" % (result.returncode, last_stderr_line(result))
    if "Traceback" in result.stderr:
        return "stderr holds a traceback when guard_core fails on import, want one agent_brief: line"
    problem = time_alone_problem(result.stdout)
    if problem:
        return problem
    err = result.stderr.strip().split("\n") if result.stderr.strip() else []
    if len(err) != 1:
        return "want one stderr line, got %d" % len(err)
    if not err[0].startswith("agent_brief:"):
        return "stderr line is %r, want it to start 'agent_brief:'" % err[0][:120]
    return None


add("error: a guard_core that fails on import gives the time line alone, one agent_brief: stderr line, exit 0", "custom",
    fn=guard_core_fails_check)


def guard_core_control_check():
    """The control for the case above: with guard_core working, the same child runner gives the refuter the
    six-line read-only set. Green here and red above means the broken import is the cause, not the runner."""
    if not os.path.exists(HOOK):
        return "the hook file is missing: %s" % HOOK
    result = run_hook_after("", payload(REFUTER))
    if result.returncode != 0:
        return "exit %d with guard_core working, want 0: %s" % (result.returncode, last_stderr_line(result))
    text, problem = context_of(result.stdout)
    if problem:
        return problem
    return line_set_check(READER_RULES)(text)


add("control: with guard_core working, the refuter gets the reader set through the same runner", "custom",
    fn=guard_core_control_check)

# SHARED-TREE FAILS ON IMPORT: the hook imports guard_shared_tree in its own try block, so a failed import drops only
# the reset line. A None entry in sys.modules makes the import raise ImportError, as a module that fails to load does.
BROKEN_SHARED_TREE = "import sys\nsys.modules['guard_shared_tree'] = None\n"


def shared_tree_fails_check():
    """A guard_shared_tree that fails on import: the hook still prints the scope line and every other standing line,
    the stash line included, and prints no reset line. Exit 0, one JSON object on stdout."""
    if not os.path.exists(HOOK):
        return "the hook file is missing: %s" % HOOK
    result = run_hook_after(BROKEN_SHARED_TREE, payload("builder"))
    if result.returncode != 0:
        return "exit %d when guard_shared_tree fails on import, want 0: %s" % (result.returncode, last_stderr_line(result))
    if not result.stdout.strip():
        return "with guard_shared_tree failing on import, the hook prints no context: every standing line is dropped"
    text, problem = context_of(result.stdout)
    if problem:
        return problem
    scope = scope_check("builder")(text)
    if scope:
        return "with guard_shared_tree failing on import, %s" % scope
    lines = text.split("\n")
    for want in WRITER_RULES:
        if want != RESET_LINE and want not in lines:
            return "with guard_shared_tree failing on import, no line is %r" % want[:90]
    for line in lines:
        if RESET_VERB.search(line):
            return "with guard_shared_tree failing on import, a line still names the reset verb: %r" % line[:90]
    return None


add("error: a guard_shared_tree that fails on import keeps the stash line and every other standing line, and no reset line",
    "custom", fn=shared_tree_fails_check)


def shared_tree_control_check():
    """The control for the case above: with guard_shared_tree working, the same child runner gives the builder the
    stash line and a reset line. Green here and red above means the broken import is the cause, not the runner.
    The reset line is found by its verb: its wording is pinned by the rules cases, not here."""
    if not os.path.exists(HOOK):
        return "the hook file is missing: %s" % HOOK
    result = run_hook_after("", payload("builder"))
    if result.returncode != 0:
        return "exit %d with guard_shared_tree working, want 0: %s" % (result.returncode, last_stderr_line(result))
    text, problem = context_of(result.stdout)
    if problem:
        return problem
    lines = text.split("\n")
    if STASH_LINE not in lines:
        return "with guard_shared_tree working, no line is %r" % STASH_LINE[:90]
    if not any(RESET_VERB.search(line) for line in lines):
        return "with guard_shared_tree working, no line names the reset verb"
    return None


add("control: with guard_shared_tree working, the builder gets the stash line and a reset line through the same runner",
    "custom", fn=shared_tree_control_check)

# SCRATCHPAD FOLDER: every agent of a session shares one scratchpad, so each is told to keep its files in a folder of
# its own there, named by the payload's agent_id (decision scratchpad-owner). The id is checked by the constant AGENT_ID
# of guard_checkout, never a copy; no valid id, no line.
def folder_payload(agent_type, agent_id=MISSING):
    body = json.loads(payload(agent_type))
    del body["agent_id"]
    if agent_id is not MISSING:
        body["agent_id"] = agent_id
    return json.dumps(body)


def folder_line_problem(text, agent_id):
    """None when exactly one line of the brief tells the agent to make its own folder, named `agent_id`, and says why."""
    lines = [line for line in text.split("\n") if FOLDER_KEY in line]
    if len(lines) != 1:
        return "want one scratchpad folder line (it holds %r), got %d" % (FOLDER_KEY, len(lines))
    missing = [part for part in (agent_id, "scratchpad", "share", "own") if part not in lines[0]]
    if missing:
        return "the scratchpad folder line lacks %r: %r" % (missing[0], lines[0][:200])
    return None


def folder_every_type_check():
    for number, agent_type in enumerate(TYPES + ["Plan", "some-new-agent", MISSING]):
        agent_id = "agent-%02d-9f3c" % number
        text, problem = context_for(folder_payload(agent_type, agent_id))
        problem = problem or folder_line_problem(text, agent_id)
        if problem:
            return "agent type %r: %s" % (agent_type, problem)
    return None


def folder_bad_id_check():
    """The longest valid id gets the line first (scope before the subject); no id and each bad id get none, and the
    rest of the brief still prints."""
    longest = "b" * 64
    text, problem = context_for(folder_payload("builder", longest))
    problem = problem or folder_line_problem(text, longest)
    if problem:
        return "the control, a 64-character id: %s" % problem
    for agent_id in (MISSING, "", "../x", "a b", "b" * 65, 7, ["a1b2c3"], None):
        text, problem = context_for(folder_payload("builder", agent_id))
        if problem:
            return "agent_id %r: %s" % (agent_id, problem)
        if FOLDER_KEY in text:
            return "agent_id %r still gets a scratchpad folder line" % (agent_id,)
        problem = line_set_check(WRITER_RULES, staged=True)(text)
        if problem:
            return "agent_id %r: the rest of the brief changed: %s" % (agent_id, problem)
    return None


# A stand-in AGENT_ID that refuses the usual id and takes one other: only a hook that reads the constant follows it.
PATCHED_AGENT_ID = ("import re, sys\nsys.path.insert(0, %r)\nimport guard_checkout\n"
                    "guard_checkout.AGENT_ID = re.compile(r'^only-this-id$')\n" % HERE)
BROKEN_CHECKOUT = "import sys\nsys.modules['guard_checkout'] = None\n"


def folder_run(prelude, agent_id):
    """(context, None) of a builder run after `prelude`, or (None, problem)."""
    result = run_hook_after(prelude, folder_payload("builder", agent_id))
    if result.returncode != 0:
        return None, "exit %d: %s" % (result.returncode, last_stderr_line(result))
    if not result.stdout.strip():
        return None, "the hook prints no context"
    return context_of(result.stdout)


def folder_constant_check():
    text, problem = folder_run(PATCHED_AGENT_ID, "only-this-id")
    problem = problem or folder_line_problem(text, "only-this-id")
    if problem:
        return "with AGENT_ID patched, the id it takes: %s" % problem
    text, problem = folder_run(PATCHED_AGENT_ID, "a1b2c3")
    if problem:
        return problem
    if FOLDER_KEY in text:
        return "with AGENT_ID patched to refuse a1b2c3, the line still prints: the hook does not read the constant"
    return None


def folder_load_failure_check():
    """A guard_checkout that fails to load drops the folder line only."""
    text, problem = folder_run("", "a1b2c3")
    problem = problem or folder_line_problem(text, "a1b2c3")
    if problem:
        return "the control, guard_checkout working: %s" % problem
    broken, problem = folder_run(BROKEN_CHECKOUT, "a1b2c3")
    if problem:
        return "with guard_checkout failing on import: %s" % problem
    want = [line for line in text.split("\n") if FOLDER_KEY not in line and TIME_KEY not in line]
    got = [line for line in broken.split("\n") if TIME_KEY not in line]
    if got != want:
        return "with guard_checkout failing on import, more than the folder line changed: %d lines, want %d" % (
            len(got), len(want))
    return None


add("scratchpad folder: every agent type gets one line that names a folder of its own by its agent id", "custom",
    fn=folder_every_type_check)
add("scratchpad folder: the longest valid id gets the line, and no id or a bad id gets none", "custom",
    fn=folder_bad_id_check)
add("scratchpad folder: the id is checked by guard_checkout.AGENT_ID, never a copy", "custom", fn=folder_constant_check)
add("scratchpad folder: a guard_checkout that fails on import drops that line only", "custom",
    fn=folder_load_failure_check)

# TIME ALONE ON BAD INPUT: junk or empty stdin makes the brief fail open. It prints the time line alone, exit 0, and at
# most one stderr line that starts `agent_brief:`. The clock is pinned by TIME_ENV (see dispatch).
BAD_CASES = [
    ("empty stdin", ""),
    ("whitespace-only stdin", "  \n"),
    ("junk stdin", "not json"),
    ("truncated JSON", '{"agent_type": "builder"'),
    ("non-text bytes on stdin", "\x00\x01 junk {"),
]
for _name, _stdin in BAD_CASES:
    add("bad input: %s gives the time line alone, exit 0, at most one agent_brief: stderr line" % _name,
        "bad", _stdin)

# CITE FORM: the brief names the repo's record cite form. The hook reads `.github/stamp.json`
# under the payload's `cwd`, so the form comes from the repo, not from the hook's text. The
# fixture has three kinds (D, F, Q). The form is per kind: one brief line gives every kind's form,
# in kind order, because a single {prefix} filled from kinds[0] would name only D.
CITE_CONFIG = {
    "kinds": [
        {"id": "decision", "folder": "decisions", "prefix": "D", "idTemplate": "{prefix}{n}"},
        {"id": "finding", "folder": "findings", "prefix": "F", "idTemplate": "{prefix}{n}"},
        {"id": "question", "folder": "questions", "prefix": "Q", "idTemplate": "{prefix}{n}"},
    ],
    "cite": {"pattern": "([DFQ])‹([a-z0-9-]+)›", "prefixGroup": 1, "slugGroup": 2, "template": "{id}",
             "form": "{prefix}‹{slug}›"},  # cite.form is the one source for the brief line
}


def brief_for_config(config):
    """Run the hook in a repo whose .github/stamp.json holds `config`. Return (text, problem)."""
    return brief_in(repo_tree(config=config))


def cite_form_check():
    """A repo whose stamp.json carries cite.form gets one brief line that carries every kind's form."""
    text, problem = brief_for_config(CITE_CONFIG)
    if problem:
        return problem
    forms =["%s‹slug›" % letter for letter in ("D", "F", "Q")]  # spelled as escapes
    if not has_line(text, *forms):
        return "no one brief line carries the form of each kind (D, F, Q) from the repo's stamp.json"
    if len(text.split("\n")) >= LINE_LIMIT:
        return "the context is %d lines, want fewer than %d" % (len(text.split("\n")), LINE_LIMIT)
    return None


def cite_form_absent_check():
    """A stamp.json with cite.pattern and no cite.form adds no cite line: no form is derived."""
    config = json.loads(json.dumps(CITE_CONFIG))
    del config["cite"]["form"]
    text, problem = brief_for_config(config)
    if problem:
        return problem
    if "‹slug›" in text or "Cite a record in this repo" in text:
        return "a cite line was derived from cite.pattern; want none without cite.form"
    return None


add("cite form: a repo stamp.json with cite.form adds a brief line that carries it",
    "custom", fn=cite_form_check)
add("cite form: a repo stamp.json with cite.pattern and no cite.form adds no cite line",
    "custom", fn=cite_form_absent_check)


# STAGED: the staged-diff step has one home, agent_brief's COMMON (decision lanes-start-in-tool-worktrees). A
# committing type's brief holds it once, a read-only type's brief holds none, and no agent file keeps a copy.
AGENTS_DIR = os.path.join(os.path.dirname(HERE), "agents")
REPO_ROOT = os.path.dirname(HERE)


def load_read_only():
    """(lowercased READ_ONLY names, None) from the hook under test, or (None, problem) when it does not load.
    A missing or broken hook is a red case, never a crash at import."""
    try:
        spec = importlib.util.spec_from_file_location("agent_brief_under_test", HOOK)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return {name.lower() for name in module.READ_ONLY}, None
    except Exception as exc:  # the cases report it
        return None, "agent_brief's READ_ONLY set does not load: %s" % exc


WRITE_TOOLS = {"Edit", "Write"}


def write_names(raw):
    """The tool names in a frontmatter list value, comment stripped, each scope dropped: `Edit(src/**)` reads as Edit."""
    return {item.split("(", 1)[0] for item in tokens(raw.split("#", 1)[0])}


def can_write(keys):
    """True when an agent may write, read from its frontmatter keys alone: its `tools` allowlist, when it has one,
    lists Edit or Write, and its `disallowedTools` lists neither. Raises ValueError when a list sits below its key,
    which the shared reader does not read, so the answer is never a guess."""
    field = unread_list(keys)
    if field:
        raise ValueError("the %s list sits below its key, which the reader does not read" % field)
    if "tools" in keys and not WRITE_TOOLS & write_names(keys["tools"]):
        return False
    return not WRITE_TOOLS & write_names(keys.get("disallowedTools", ""))


# The write verdict of an agent's frontmatter, one case per form the lint reader reads: a comma list, a bracket list,
# quoted names, a scoped entry such as Edit(src/**), a comment, and an absent key. A list below its key fails loudly.
WRITE_FORMS = (
    ("a comma tools list that names Edit", {"tools": "Read, Edit"}, True),
    ("a comma tools list that names no write tool", {"tools": "Read, Grep"}, False),
    ("a comma disallowedTools list that names Edit", {"disallowedTools": "Edit, Bash"}, False),
    ("a bracket tools list that names Edit", {"tools": "[Read, Edit]"}, True),
    ("a bracket disallowedTools list that names Edit and Write", {"disallowedTools": "[Edit, Write]"}, False),
    ("a quoted tools list that names Edit", {"tools": "\"Read\", 'Edit'"}, True),
    ("a quoted disallowedTools list that names Write", {"disallowedTools": "\"Write\""}, False),
    ("a scoped tools entry Edit(src/**)", {"tools": "Read, Edit(src/**)"}, True),
    ("a scoped disallowedTools entry Write(**)", {"disallowedTools": "Write(**)"}, False),
    ("a tools list with a comment after it that names Edit", {"tools": "Read, Edit  # writes"}, True),
    ("no tools or disallowedTools key", {"name": "x"}, True),
)


def write_form_check(keys, want):
    """A case: can_write answers `want` for the frontmatter `keys`."""
    def check():
        got = can_write(keys)
        if got != want:
            return "can_write answers %s for %s; want %s" % (got, keys, want)
        return None
    return check


def unread_list_check(keys, field):
    """A case: can_write raises ValueError naming `field` when its list sits below the key, never a misjudged answer."""
    def check():
        try:
            got = can_write(keys)
        except ValueError as exc:
            if field in str(exc):
                return None
            return "can_write raised, but its message does not name %s: %s" % (field, exc)
        return "can_write answers %s for an empty %s key; want a loud failure" % (got, field)
    return check


for form_name, form_keys, form_want in WRITE_FORMS:
    add("can_write: %s" % form_name, "custom", fn=write_form_check(form_keys, form_want))
add("can_write: an empty tools key with its list on the lines below fails loudly, naming tools",
    "custom", fn=unread_list_check({"tools": ""}, "tools"))
add("can_write: an empty disallowedTools key with its list on the lines below fails loudly, naming disallowedTools",
    "custom", fn=unread_list_check({"disallowedTools": ""}, "disallowedTools"))


def agent_entries():
    """(entries, problem): one (name, can_write) pair per agents/*.md file, from guard.role_agent_keys, the one
    reader of agent frontmatter. The problem counts the files, so an agent file the reader skips cannot pass unseen."""
    try:
        files = [name for name in os.listdir(AGENTS_DIR) if name.endswith(".md")]
        keys = list(guard.role_agent_keys(REPO_ROOT))
    except OSError as exc:
        return [], "agents/ cannot be read: %s" % exc
    entries, unread = [], []
    for key in keys:
        name = key.get("name", "").split("#", 1)[0].strip().strip("'\"")
        try:
            entries.append((name, can_write(key)))
        except ValueError as exc:
            unread.append(str(exc))
    named = [(name, writes) for name, writes in entries if name]
    if unread:
        return named, "; ".join(unread)
    if not files or len(keys) != len(files) or len(named) != len(files):
        return named, ("want a name from each of the %d agent files; %d have frontmatter, %d have a name"
                       % (len(files), len(keys), len(named)))
    return named, None


READ_ONLY, READ_ONLY_PROBLEM = load_read_only()
AGENT_ENTRIES, NAMES_PROBLEM = agent_entries()
AGENT_NAMES = [name for name, _writes in AGENT_ENTRIES]


def staged_check(name, writes):
    """Build a check for one agent. A committing agent's brief holds exactly one staged-diff line; a read-only
    agent's brief holds none. `writes` is the agent's frontmatter verdict (can_write), not the hook's READ_ONLY set,
    so a writer filed into READ_ONLY still has to show its line."""
    def check():
        text, problem = context_for(payload(name))
        if problem:
            return problem
        hits = [line for line in text.split("\n") if STAGED_KEY in line]
        if not writes:
            if hits:
                return "a read-only type gets the staged-diff line: %r" % hits[0][:90]
            return None
        if len(hits) != 1:
            return "want one line that holds %r, got %d" % (STAGED_KEY, len(hits))
        return None
    return check


def agent_list_check():
    """The agent list is whole: every agent file names itself, and committing and read-only types are both present,
    so the per-agent cases cannot pass on an empty or partial list."""
    if NAMES_PROBLEM:
        return NAMES_PROBLEM
    if READ_ONLY_PROBLEM:
        return READ_ONLY_PROBLEM
    writers = [name for name in AGENT_NAMES if name.lower() not in READ_ONLY]
    readers = [name for name in AGENT_NAMES if name.lower() in READ_ONLY]
    if not writers or not readers:
        return "want committing and read-only agents, got %d and %d" % (len(writers), len(readers))
    return None


def copies_check(key=STAGED_KEY):
    """No agent file carries its own copy of the line that holds `key`: the staged-diff step by default."""
    copies = []
    try:
        for name in sorted(os.listdir(AGENTS_DIR)):
            if name.endswith(".md"):
                with open(os.path.join(AGENTS_DIR, name), encoding="utf-8") as handle:
                    if key in handle.read():
                        copies.append("agents/" + name)
    except OSError as exc:
        return "agents/ cannot be read: %s" % exc
    if copies:
        return "own copy of %r in %s; the one home is agent_brief's COMMON" % (key, ", ".join(copies))
    return None


def split_shapes_check():
    """The split constant exists and carries each measured shape, so a brief that drops one fails by name."""
    if SPLIT_RULE is None:
        return "agent_brief has no SPLIT_RULE constant"
    for shape in SPLIT_SHAPES:
        if shape not in SPLIT_RULE:
            return "the split constant lacks the measured shape %r" % shape
    return None


add("staged-diff step: agents/ names every agent, with committing and read-only types both present",
    "custom", fn=agent_list_check)
for _name, _writes in AGENT_ENTRIES:
    add("staged-diff step, agent %s: one line if it commits, none if it is read-only" % _name,
        "custom", fn=staged_check(_name, _writes))
add("staged-diff step: no agents/*.md file carries its own copy of it", "custom", fn=copies_check)
add("split line: no agents/*.md file carries its own copy of the split sentence", "custom",
    fn=lambda: copies_check(SPLIT_COPY_KEY))
add("split line: the split constant holds each measured shape", "custom", fn=split_shapes_check)


def staged_once_check(agent_type):
    """Build a check: the brief for `agent_type` holds the staged-diff line exactly once. A general type and a
    missing type take the general scope line and the writer set, so each holds the line too."""
    def check():
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        hits = [line for line in text.split("\n") if STAGED_KEY in line]
        if len(hits) != 1:
            return "want one line that holds %r, got %d" % (STAGED_KEY, len(hits))
        return None
    return check


add("staged-diff step: a general type (general-purpose) holds the staged-diff line exactly once", "custom",
    fn=staged_once_check("general-purpose"))
add("staged-diff step: a missing agent type holds the staged-diff line exactly once", "custom",
    fn=staged_once_check(MISSING))


def read_only_set_check():
    """agent_brief's READ_ONLY set names exactly the agents whose frontmatter says they cannot write. A failure names
    one agent and the way it disagrees."""
    if NAMES_PROBLEM:
        return NAMES_PROBLEM
    if READ_ONLY_PROBLEM:
        return READ_ONLY_PROBLEM
    for name, writes in AGENT_ENTRIES:
        listed = name.lower() in READ_ONLY
        if writes and listed:
            return "%s can write by its frontmatter, but agent_brief's READ_ONLY lists it" % name
        if not writes and not listed:
            return "%s cannot write by its frontmatter, but agent_brief's READ_ONLY does not list it" % name
    return None


add("staged-diff step: agent_brief's READ_ONLY set names exactly the agents whose frontmatter cannot write",
    "custom", fn=read_only_set_check)


# The agent files that keep `isolation: worktree`: each writes files, or, for design-reviewer, renders a served branch.
ISOLATED = ("builder", "design-reviewer", "designer", "record-writer", "test-author")


def isolation_check():
    """A read-only agent shares its caller's checkout, so its file has no isolation key (design-reviewer is the one
    exception). Each ISOLATED file keeps `isolation: worktree`."""
    if READ_ONLY_PROBLEM:
        return READ_ONLY_PROBLEM
    found = {}
    for keys in guard.role_agent_keys(REPO_ROOT):
        name = keys.get("name", "").split("#", 1)[0].strip().strip("'\"").lower()
        found[name] = keys.get("isolation")
    missing = [name for name in ISOLATED + ("reviewer",) if name not in found]
    if missing:
        return "agents/ has no file named %s" % ", ".join(missing)
    for name in ISOLATED:
        if found[name] != "worktree":
            return "%s lost isolation: worktree, its value is %r" % (name, found[name])
    shared = [name for name in sorted(found)
              if name in READ_ONLY and name not in ISOLATED and found[name] is not None]
    if shared:
        return "a read-only agent file has an isolation key: %s" % ", ".join(shared)
    return None


add("isolation: no read-only agent file but design-reviewer has an isolation key, and the writers keep theirs",
    "custom", fn=isolation_check)


def reviewer_read_routes_check():
    """agents/reviewer.md has no worktree and no branch checkout of its own, and names the reads that need neither."""
    try:
        with open(os.path.join(AGENTS_DIR, "reviewer.md"), encoding="utf-8") as handle:
            text = " ".join(handle.read().split()).lower()
    except OSError as exc:
        return "agents/reviewer.md cannot be read: %s" % exc
    for stale in ("check out the branch", "switch your own worktree", "your own worktree", "your worktree"):
        if stale in text:
            return "reviewer.md still holds %r" % stale
    for route, shape in (("git show <ref>:<path>", r"git show <[^>]+>:<path>"),
                         ("git diff origin/a...origin/b", r"git diff origin/[^ `]+\.\.\.origin/"),
                         ("red-run <ref> -- <command>", r"red-run <[^>]+> -- ")):
        if not re.search(shape, text):
            return "reviewer.md does not name the read route %r" % route
    if not re.search(r"one `?(~/\.claude/bin/)?red-run`? call per batch", text):
        return "reviewer.md does not say one red-run call per batch of checks"
    add_sentences = [s for s in re.split(r"(?<=[.!?]) ", text) if "--add" in s]
    if not any(re.search(r"\b(not|never|no)\b", s) for s in add_sentences):
        return "reviewer.md does not say that red-run --add is not for a reviewer"
    return None


add("isolation: reviewer.md checks out no branch and names the reads that need no switch", "custom",
    fn=reviewer_read_routes_check)


def refuter_name_check():
    """guard_core names the refuter role in REFUTER_ROLE, a non-empty string. Every refuter case here reads that
    name from guard_core, so a guard_core without it fails this case and says so."""
    if REFUTER == REFUTER_MISSING:
        return "guard_core has no REFUTER_ROLE, the one home of the refuter role's name"
    if not isinstance(REFUTER, str) or not REFUTER.strip():
        return "guard_core.REFUTER_ROLE is %r, want a non-empty name" % (REFUTER,)
    return None


def refuter_read_only_check():
    """agent_brief's READ_ONLY set holds the refuter role, so the hook treats it as a read-only type."""
    if READ_ONLY_PROBLEM:
        return READ_ONLY_PROBLEM
    if REFUTER == REFUTER_MISSING:
        return "guard_core has no REFUTER_ROLE, so agent_brief's READ_ONLY set cannot name the refuter"
    if REFUTER.lower() not in READ_ONLY:
        return "agent_brief's READ_ONLY set does not hold %s, so the hook gives it the writer set" % REFUTER
    return None


add("refuter: guard_core.REFUTER_ROLE names the role, the one home the refuter cases read",
    "custom", fn=refuter_name_check)
add("refuter: agent_brief's READ_ONLY set holds the refuter role", "custom", fn=refuter_read_only_check)


# NOTE RULES: the brief gives every agent the rules that check_record_slugs.AGENT_FORM_RULES holds, one list that the
# check prints and the brief reads. An entry holds {folder} (the note folder, with its slash) and {old} (the old notes
# file). Both come from the layout of the payload's cwd, read as the hook reads it. NOTE_FORM and NOTE_FILE are the spec's own
# words, pinned here. The stand-in cases run the hook with a changed and an added list, so a rule that the list changes
# must reach the brief, and the note form that the list dropped must leave it.
LINT_DIR = os.path.join(REPO_ROOT, "lint")
NOTE_RULES_NAME = "AGENT_FORM_RULES"  # the list's name in check_record_slugs.py
NOTE_FORM = "- <slug>: <text>"  # the form a note line takes (decision notes-merge-union)
NOTE_FILE = "<slug>.md"  # a note file, named by its slug
CHANGED_RULE = "SENTINEL rule changed in the list: the note folder is {folder}"  # a stand-in value, not a note rule
EXTRA_RULE = "SENTINEL rule added to the list: the old notes file {old} takes deletes only"  # added, with no edit


def layout_paths(cwd):
    """(note folder with its slash, old notes file, None) from the layout of `cwd`, the repo the payload names, or
    (None, None, problem). The hook fills its rules from that same layout."""
    sys.path.append(LINT_DIR)
    try:
        import layout  # noqa: E402  the one home of where records live (lint/layout.py)
        return layout.path(cwd, "notes") + "/", layout.path(cwd, "debt-notes"), None
    except Exception as exc:  # a layout that does not read is a red case, never a crash at import
        return None, None, "lint/layout.py does not read: %s" % exc


def load_note_rules():
    """(the list's entries, None) from check_record_slugs, or (None, problem). A missing list is a red case."""
    sys.path.append(LINT_DIR)
    try:
        module = importlib.import_module("check_record_slugs")
    except Exception as exc:
        return None, "check_record_slugs does not load: %s" % exc
    rules = getattr(module, NOTE_RULES_NAME, None)
    if rules is None:
        return None, "check_record_slugs has no %s list, the one home of the note rules" % NOTE_RULES_NAME
    if not isinstance(rules, (tuple, list)) or not all(isinstance(r, str) and r.strip() for r in rules):
        return None, "%s is not a list of text entries" % NOTE_RULES_NAME
    return list(rules), None


FOLDER, OLD_NOTES, LAYOUT_PROBLEM = layout_paths(CWD)
NOTE_RULES, RULES_PROBLEM = load_note_rules()


def render(template):
    """A rule as the brief shows it: the note folder and the old notes file of the payload's cwd, filled in."""
    return template.replace("{folder}", FOLDER).replace("{old}", OLD_NOTES)


def rendered_rules():
    """The list's rules as the brief renders them, or none while the list or the layout does not read."""
    if LAYOUT_PROBLEM or RULES_PROBLEM:
        return []
    return [render(rule) for rule in NOTE_RULES]


def same_line(text, *parts):
    """True when one line of text holds every part, in any order."""
    return any(all(part in line for part in parts) for line in text.split("\n"))


def stand_in_prelude(rules):
    """Source that puts a stand-in check_record_slugs, whose list holds `rules`, in sys.modules before the hook runs."""
    return ("import sys, types\n"
            "_stand_in = types.ModuleType('check_record_slugs')\n"
            "_stand_in.%s = %r\n"
            "sys.modules['check_record_slugs'] = _stand_in\n" % (NOTE_RULES_NAME, tuple(rules)))


def stand_in_context(rules, agent_type="builder", extra_env=None):
    """(additionalContext, None) from the hook run with a stand-in check_record_slugs, or (None, problem)."""
    if not os.path.exists(HOOK):
        return None, "the hook file is missing: %s" % HOOK
    result = run_hook_after(stand_in_prelude(rules), payload(agent_type), extra_env)
    if result.returncode != 0:
        return None, "exit %d with a stand-in check_record_slugs: %s" % (result.returncode, last_stderr_line(result))
    return context_of(result.stdout)


def note_form_check(agent_type):
    """Build a check: the brief for `agent_type` has its scope line, and one line holds the note file in the note
    folder and the note form."""
    def check():
        if LAYOUT_PROBLEM:
            return LAYOUT_PROBLEM
        text, problem = context_for(payload(agent_type))
        if problem:
            return problem
        scope = scope_check(agent_type if isinstance(agent_type, str) else "general")(text)  # scope before the subject
        if scope:
            return scope
        if not same_line(text, FOLDER + NOTE_FILE, NOTE_FORM):
            return "no line of the brief holds both %r and %r" % (FOLDER + NOTE_FILE, NOTE_FORM)
        return None
    return check


def old_notes_check():
    """The brief's old notes file line names the old notes file and says it takes deletes only, on one line."""
    if LAYOUT_PROBLEM:
        return LAYOUT_PROBLEM
    text, problem = context_for(payload("builder"))
    if problem:
        return problem
    if not same_line(text, OLD_NOTES, "deletes only"):
        return "no line of the brief holds both %r and 'deletes only'" % OLD_NOTES
    return None


def list_reaches_brief_check():
    """The builder's brief carries every rule that the list holds, rendered: the list is the source of the text."""
    if LAYOUT_PROBLEM:
        return LAYOUT_PROBLEM
    if RULES_PROBLEM:
        return RULES_PROBLEM
    text, problem = context_for(payload("builder"))
    if problem:
        return problem
    for rule in rendered_rules():
        if rule not in text:
            return "the brief lacks a rule the list holds: %r" % rule[:90]
    return None


def changed_rule_check():
    """A changed rule in the list reaches the brief, and the note form that the list dropped leaves it: the brief
    reads the list, and holds no copy of the text."""
    if LAYOUT_PROBLEM:
        return LAYOUT_PROBLEM
    text, problem = stand_in_context([CHANGED_RULE])
    if problem:
        return problem
    if render(CHANGED_RULE) not in text:
        return "the changed rule is not in the brief: the brief does not read check_record_slugs.%s" % NOTE_RULES_NAME
    if same_line(text, FOLDER + NOTE_FILE, NOTE_FORM):
        return "the brief still holds the note form after the list dropped it: the line is copied, not read"
    return None


def new_rule_check():
    """A rule added to the list reaches the brief with no edit to the hook."""
    if LAYOUT_PROBLEM:
        return LAYOUT_PROBLEM
    text, problem = stand_in_context([CHANGED_RULE, EXTRA_RULE])
    if problem:
        return problem
    for template in (CHANGED_RULE, EXTRA_RULE):
        if render(template) not in text:
            return "a rule of the list is not in the brief: %r" % render(template)[:90]
    return None


def empty_list_check():
    """Control, green on the old code: an empty list still gives the builder its scope line through the same runner."""
    text, problem = stand_in_context([])
    if problem:
        return problem
    return scope_check("builder")(text)


for _t in TYPES + ["Plan", MISSING]:
    add("note form: %s gets the note form on one line" % (_t if isinstance(_t, str) else "a missing type"),
        "custom", fn=note_form_check(_t))
add("note form: the old notes file line names its path and says it takes deletes only", "custom",
    fn=old_notes_check)
add("source: the builder's brief carries every rule that check_record_slugs.%s holds" % NOTE_RULES_NAME,
    "custom", fn=list_reaches_brief_check)
add("source: a changed rule in the list reaches the brief, and the note form it replaces is gone", "custom",
    fn=changed_rule_check)
add("source: a rule added to the list reaches the brief with no edit", "custom", fn=new_rule_check)
add("source control: an empty list keeps the builder's scope line through the same runner", "custom",
    fn=empty_list_check)


# CWD LAYOUT: the hook fills the note rules from the layout of the payload's cwd, not from this checkout. A cwd with
# no extras file gets the legacy old-notes path. A cwd whose layout does not read gets no note line at all.
NO_EXTRAS_OLD_NOTES = "debts/notes.md"  # the old notes file of a repo with no extras file (the legacy path)
CHECKOUT_OLD_NOTES = "docs/debts/notes.md"  # this checkout's old notes file: a cwd's brief never names it
UNREADABLE_EXTRAS = '{"rolled-out": true, "kinds": {"notes": {"path": "docs/elsewhere"}}}\n'  # moves a layout kind


def note_lines(text):
    """The lines of the brief that carry a note rule: the note form, the note file name, or the old-file rule."""
    return [line for line in text.split("\n") if NOTE_FORM in line or NOTE_FILE in line or "deletes only" in line]


def no_extras_old_file_check():
    """A cwd with no extras file: the brief names the old notes file at debts/notes.md, and never this checkout's
    docs/debts/notes.md."""
    text, problem = brief_in(repo_tree())
    if problem:
        return problem
    scope = scope_check("builder")(text)  # scope before the subject
    if scope:
        return scope
    if not same_line(text, "file " + NO_EXTRAS_OLD_NOTES + " takes", "deletes only"):
        return "no line of the brief holds 'file %s takes' and 'deletes only'" % NO_EXTRAS_OLD_NOTES
    if CHECKOUT_OLD_NOTES in text:
        return "the brief names %s, this checkout's old notes file, not the cwd's" % CHECKOUT_OLD_NOTES
    return None


def unreadable_layout_check():
    """A cwd whose extras file makes layout.kinds() raise: the brief gets no note line. The fixture is shown to make
    layout.kinds() raise first, so the case cannot pass on a fixture that reads fine."""
    root = repo_tree(extras=UNREADABLE_EXTRAS)
    sys.path.append(LINT_DIR)
    import layout  # noqa: E402  the one home of where records live (lint/layout.py)
    try:
        layout.kinds(root)
    except layout.LayoutError:
        pass
    else:
        return "the fixture does not make layout.kinds raise, so the case would prove nothing"
    text, problem = brief_in(root)
    if problem:
        return problem
    scope = scope_check("builder")(text)  # scope before the subject
    if scope:
        return scope
    lines = note_lines(text)
    if lines:
        return "a cwd whose layout does not read gets %d note line(s), want none: %r" % (len(lines), lines[0][:90])
    return None


add("cwd layout: a cwd with no extras file gets the legacy old notes path, not this checkout's", "custom",
    fn=no_extras_old_file_check)
add("cwd layout: a cwd whose layout does not read gets no note line", "custom", fn=unreadable_layout_check)


# NOTE RULES UNREAD: a check_record_slugs that will not import. The hook fails open for the note rules alone: the brief
# still goes out with its scope and no note line, and one stderr line says the rules were not read.
BROKEN_NOTE_LIST = "import sys\nsys.modules['check_record_slugs'] = None\n"  # an import of the name raises ImportError


def note_rules_unread_check():
    """A check_record_slugs that will not import: the hook exits 0, prints the brief with its scope and no note line,
    and its one stderr line starts `agent_brief: note rules not read`."""
    if not os.path.exists(HOOK):
        return "the hook file is missing: %s" % HOOK
    result = run_hook_after(BROKEN_NOTE_LIST, payload("builder"))
    if result.returncode != 0:
        return "exit %d when check_record_slugs will not import, want 0: %s" % (result.returncode,
                                                                                 last_stderr_line(result))
    text, problem = context_of(result.stdout)
    if problem:
        return "the brief did not go out when check_record_slugs will not import: %s" % problem
    scope = scope_check("builder")(text)  # scope before the subject
    if scope:
        return scope
    lines = note_lines(text)
    if lines:
        return "a brief whose note rules did not read holds %d note line(s), want none: %r" % (len(lines), lines[0][:90])
    err = result.stderr.strip().splitlines() if result.stderr.strip() else []
    if len(err) != 1:
        return "want one stderr line, got %d" % len(err)
    if not err[0].startswith("agent_brief: note rules not read"):
        return "stderr line is %r, want it to start 'agent_brief: note rules not read'" % err[0][:120]
    return None


add("note rules unread: a check_record_slugs that will not import leaves the brief out with no note line",
    "custom", fn=note_rules_unread_check)


# HOOK TEXT CAP: additionalContext goes through hook_text.fit, so a notes list past the enforced cap is cut. The standing
# rules stay whole and first, the first notes stay in order, and the brief ends with a "showing K of N" line and a pointer.
CUT_RULES = ["SENTINEL cut rule %04d, a note line that the cut may drop" % i for i in range(220)]  # past the cap
SHORT_RULES = ["SENTINEL short rule %d, kept whole" % i for i in range(3)]  # under the cap
SHOWING_LINE = re.compile(r"^showing (\d+) of (\d+)\b.*?: (.*?)\]?$")  # the shown count, the total and the pointer, when a line is one


def cut_check():
    """A notes list past the cap: the brief is no larger than the cap, its first line is the standing rules, its
    standing lines are whole, its last line is hook_text's showing line with a pointer, the notes it keeps are the first,
    and the time line survives the cut once, word for word."""
    text, problem = stand_in_context(CUT_RULES, extra_env=TIME_ENV)
    if problem:
        return problem
    scope = scope_check("builder")(text)  # scope before the subject
    if scope:
        return scope
    lines = without_time(text.split("\n"))  # the time line has its own check at the end
    if lines[0] != WRITER_RULES[0]:
        return "the first line is %r, want %r" % (lines[0][:90], WRITER_RULES[0])
    cap = limits.field_cap("additionalContext")
    if cap is None:
        return "limits.field_cap('additionalContext') is None: no enforced row caps the brief"
    size = hook_text._size(text)
    if size > cap:
        return "the brief is %d characters, over the cap of %d, and is not cut" % (size, cap)
    have = set(lines)
    for rule in WRITER_RULES:
        if rule not in have:
            return "the cut drops a standing line: %r" % rule[:90]
    found = SHOWING_LINE.search(lines[-1])
    if not found:
        return "the last line is not a 'showing K of N' line: %r" % lines[-1][:90]
    shown, total, pointer = int(found.group(1)), int(found.group(2)), found.group(3)
    if not pointer.strip():
        return "the showing line names no pointer: %r" % lines[-1][:90]
    if lines[-1] != hook_text._total(shown, total, pointer):
        return "the showing line is not hook_text's form: %r" % lines[-1][:90]
    kept = [rule for rule in CUT_RULES if "- " + rule in have]
    if not kept:
        return "the cut keeps no note"
    if kept != CUT_RULES[:len(kept)]:
        return "the notes kept are not the first ones, in order"
    if len(kept) != shown or total != len(CUT_RULES):
        return "the brief keeps %d notes and says showing %d of %d, want showing %d of %d" % (
            len(kept), shown, total, len(kept), len(CUT_RULES))
    want, problem = reference_line()
    if problem:
        return problem
    got = time_lines(text)
    if len(got) != 1:
        return "the cut brief holds %d time lines, want 1" % len(got)
    if got[0] != want:
        return "the cut brief's time line is %r, want %r" % (got[0][:120], want[:120])
    return None


def short_check():
    """Control, green on the old code: a short notes list stays whole, every rule in order, the last line the last rule,
    and no showing line."""
    text, problem = stand_in_context(SHORT_RULES)
    if problem:
        return problem
    scope = scope_check("builder")(text)  # scope before the subject
    if scope:
        return scope
    lines = without_time(text.split("\n"))  # the time line has its own cases
    if any(SHOWING_LINE.search(line) for line in lines):
        return "a short notes list holds a showing line"
    for rule in SHORT_RULES:
        if "- " + rule not in lines:
            return "a short notes list lacks its rule %r" % rule[:90]
    if lines[-1] != "- " + SHORT_RULES[-1]:
        return "a short brief does not end with its last rule: %r" % lines[-1][:90]
    return None


add("cut: a notes list past the enforced cap keeps the standing rules first, the first notes, and a showing K of N line with a pointer",
    "custom", fn=cut_check)
add("cut control: a short notes list stays whole, with every rule and no showing line", "custom", fn=short_check)


# LOCAL TIME: the brief carries the line that `local_time.py --agent` prints, so the SubagentStart event runs this hook
# alone. TIME_ENV pins the clock to a July instant, so the line reads CDT: a build that reads the real clock (December)
# cannot match the reference. The reference comes from local_time.py itself, never from a copy of its text here.
TIME_ENV = {"LOCAL_TIME_NOW": "2026-07-15T18:23:00+00:00"}
TIME_START = "Local time: 2026-07-15 13:23 CDT (UTC-05:00)"  # the reference must open with the pinned Central time
LOCAL_TIME = os.path.join(HERE, "local_time.py")


def local_time_line(agent_type=MISSING):
    """The additionalContext that `local_time.py --agent` prints under TIME_ENV, as (text, None) or (None, problem)."""
    if not os.path.exists(LOCAL_TIME):
        return None, "the local_time file is missing: %s" % LOCAL_TIME
    done = subprocess.run([sys.executable, LOCAL_TIME, "--agent"], input=payload(agent_type), capture_output=True,
                          encoding="utf-8", timeout=30, env=child_env(TIME_ENV))
    if done.returncode != 0:
        return None, "local_time.py --agent exit %d: %s" % (done.returncode, done.stderr.strip()[:120])
    return context_of(done.stdout)


def reference_line():
    """The line `local_time.py --agent` prints under TIME_ENV, as (text, None) or (None, problem). It is one line that
    opens with the pinned time, so an empty or wrong reference cannot pass for the line."""
    ref, problem = local_time_line()
    if problem:
        return None, problem
    if "\n" in ref or not ref.startswith(TIME_KEY):
        return None, "local_time.py --agent is not one %r line: %r" % (TIME_KEY, ref[:90])
    if not ref.startswith(TIME_START):
        return None, "local_time.py --agent reads %r for the pinned clock, want it to open %r" % (ref[:90], TIME_START)
    return ref, None


def time_alone_problem(stdout):
    """None when stdout is the one documented JSON line that holds the time line alone: the text `local_time.py --agent`
    prints for the pinned clock, word for word. The brief's fail-open path prints that line alone."""
    ref, problem = reference_line()
    if problem:
        return problem
    text, problem = context_of(stdout)
    if problem:
        return problem
    if text != ref:
        return "stdout holds %r, want the time line alone: %r" % (text[:120], ref[:120])
    return None


def time_lines(text):
    """The lines of the brief that hold the time-line start."""
    return [line for line in text.split("\n") if TIME_KEY in line]


def without_time(lines):
    return [line for line in lines if TIME_KEY not in line]


def time_line_check(agent_type):
    """Build a check: the brief for `agent_type`, run under TIME_ENV, holds the reference line once, word for word."""
    def check():
        want, problem = reference_line()
        if problem:
            return problem
        text, problem = context_for(payload(agent_type), TIME_ENV)
        if problem:
            return problem
        got = time_lines(text)
        if len(got) != 1:
            return "want one time line, got %d" % len(got)
        if got[0] != want:
            return "time line is %r, want %r" % (got[0][:120], want[:120])
        return None
    return check


for _label, _t in [("a builder", "builder"), ("a reviewer", "reviewer"), ("a missing agent type", MISSING)]:
    add("local time: %s holds the line local_time.py --agent prints for the same clock, once" % _label,
        "custom", fn=time_line_check(_t))


# LOCAL TIME FAILS ON IMPORT: the time line comes from local_time, so its failure drops that line and nothing else. The
# stand-in check_record_slugs stops the note rules from importing local_time too (lint/check_record_slugs.py imports it),
# so the one stderr line the case allows is the time part's own.
BROKEN_LOCAL_TIME = "import sys\nsys.modules['local_time'] = None\n"


def local_time_fails_check():
    """A local_time that fails on import: exit 0, one JSON object on stdout that holds the scope line and every standing
    line, no time line, and at most one stderr line that starts `agent_brief:`."""
    if not os.path.exists(HOOK):
        return "the hook file is missing: %s" % HOOK
    result = run_hook_after(BROKEN_LOCAL_TIME + stand_in_prelude(()), payload("builder"))
    if result.returncode != 0:
        return "exit %d when local_time fails on import, want 0: %s" % (result.returncode, last_stderr_line(result))
    if "Traceback" in result.stderr:
        return "stderr holds a traceback when local_time fails on import, want one agent_brief: line"
    text, problem = context_of(result.stdout)
    if problem:
        return "with local_time failing on import, %s" % problem
    scope = scope_check("builder")(text)
    if scope:
        return "with local_time failing on import, %s" % scope
    lines = text.split("\n")
    for want in WRITER_RULES:
        if want not in lines:
            return "with local_time failing on import, no line is %r" % want[:90]
    if time_lines(text):
        return "with local_time failing on import, the brief still holds a time line: %r" % time_lines(text)[0][:90]
    err = result.stderr.strip().split("\n") if result.stderr.strip() else []
    if len(err) > 1:
        return "want at most one stderr line, got %d" % len(err)
    if err and not err[0].startswith("agent_brief:"):
        return "stderr line is %r, want it to start 'agent_brief:'" % err[0][:120]
    return None


add("local time error: a local_time that fails on import leaves the brief, its standing lines and exit 0, with no time line",
    "custom", fn=local_time_fails_check)


# PRINCIPLES: every brief reiterates one principle, read from its home at each start. The home cases run a copy of hooks/
# and lint/ with its own CLAUDE.md, so the hook under test resolves a home the case controls.
def principle_problem(text, want):
    """None when exactly one line of the brief names PRINCIPLE_ID and it is `want`."""
    hits = [line for line in text.split("\n") if PRINCIPLE_ID in line]
    if len(hits) != 1:
        return "want one line that names rule:%s, got %d" % (PRINCIPLE_ID, len(hits))
    if hits[0] != want:
        return "principle line is %r (%d characters), want %r (%d)" % (hits[0][:160], len(hits[0]), want[:160], len(want))
    return None


def principle_real_home_check():
    """Every type gets the line, with the sentences this checkout's CLAUDE.md holds now."""
    sys.path.append(LINT_DIR)
    import rule_audit  # noqa: E402  the one reader of anchored sentences (lint/rule_audit.py)
    with open(os.path.join(os.path.dirname(LINT_DIR), "CLAUDE.md"), encoding="utf-8") as fh:
        prose = rule_audit.anchor_sentences(fh.read(), None)[PRINCIPLE_ID]
    want = PRINCIPLE_LEAD + prose.removeprefix("- ")
    no_pointer = {"CLAUDE_CONFIG_DIR": repo_tree()}  # this machine's installed pointer must not answer for the checkout
    for agent_type in TYPES + ["Plan", MISSING]:
        text, problem = context_for(payload(agent_type), no_pointer)
        if problem:
            return problem
        problem = principle_problem(text, want)
        if problem:
            return "agent type %r: %s" % (agent_type, problem)
    return None


def brief_with_home(home_text, stage=""):
    """(additionalContext, None) for a builder from a copy of the hook whose config dir holds `home_text` as CLAUDE.md
    (None: no such file), or (None, problem). CLAUDE_CONFIG_DIR names the copy, so no installed home can answer for it.
    With no `stage`, hooks/ and lint/ sit in the config dir, beside that CLAUDE.md. With one, they sit in that folder
    under it, which holds no CLAUDE.md, as a cloud generation does (install.sh GEN_ROOT)."""
    config = repo_tree()
    root = os.path.join(config, *stage.split("/")) if stage else config
    skip = shutil.ignore_patterns("__pycache__", "test_*", "mutants")
    shutil.copytree(HERE, os.path.join(root, "hooks"), ignore=skip)
    shutil.copytree(LINT_DIR, os.path.join(root, "lint"), ignore=skip)
    hook = os.path.join(root, "hooks", "agent_brief.py")
    shutil.copyfile(HOOK, hook)
    write_under(root, "output-styles/shiv-stylisms.md", "# style\n")  # rule_audit.RULE_FILES names it beside CLAUDE.md
    if home_text is not None:
        write_under(config, "CLAUDE.md", home_text)
    result = subprocess.run([sys.executable, hook], input=payload("builder"), capture_output=True, encoding="utf-8",
                            timeout=30, env=child_env({"CLAUDE_CONFIG_DIR": config}))
    if result.returncode != 0:
        return None, "exit %d from the copied hook: %s" % (result.returncode, last_stderr_line(result))
    return context_of(result.stdout)


def principle_home(sentence):
    """A CLAUDE.md text whose principle anchor closes `sentence`, after one other anchored rule."""
    return "%s- %s<!-- rule:%s -->\n" % (OTHER_ANCHOR, sentence, PRINCIPLE_ID)


def pointer_home_check(stage=""):
    """Build a check: the config dir's CLAUDE.md is only the installer's `@<repo>/CLAUDE.md` line, and the brief carries
    that repo's sentence."""
    def check():
        repo = repo_tree()
        write_under(repo, "CLAUDE.md", principle_home(CHANGED_PRINCIPLE))
        pointer = "@%s/CLAUDE.md\n" % repo.replace(os.sep, "/")
        return principle_home_check(pointer, CHANGED_PRINCIPLE, stage)()
    return check


def principle_home_check(home_text, ending, stage=""):
    """Build a check: with `home_text` as the config dir's CLAUDE.md, the builder keeps its scope line and the principle
    line ends `ending`."""
    def check():
        text, problem = brief_with_home(home_text, stage)
        if problem:
            return problem
        return scope_check("builder")(text) or principle_problem(text, PRINCIPLE_LEAD + ending)
    return check


OTHER_ANCHOR = "- An earlier rule.<!-- rule:outcomes-judge-by-outcome -->\n"
CHANGED_PRINCIPLE = "A changed sentence with {braces} in it."  # braces: home text must stay out of format()
add("principles: every type gets the one principle line, as CLAUDE.md holds it", "custom", fn=principle_real_home_check)
def writing_line_check():
    """Every type gets the writing rule line, with the sentence this checkout's CLAUDE.md holds now (decision
    restated-text-follows-home)."""
    sys.path.append(LINT_DIR)
    import rule_audit  # noqa: E402  the one reader of anchored sentences (lint/rule_audit.py)
    with open(os.path.join(os.path.dirname(LINT_DIR), "CLAUDE.md"), encoding="utf-8") as fh:
        prose = rule_audit.anchor_sentences(fh.read(), None)["output-write-in-ste"]
    want = "- Writing rule (%s): %s" % (WRITING_KEY, prose.removeprefix("- "))
    for agent_type in TYPES + ["Plan", MISSING]:
        text, problem = context_for(payload(agent_type), {"CLAUDE_CONFIG_DIR": repo_tree()})
        if problem:
            return problem
        if text.split("\n").count(want) != 1:
            return "agent type %r: no one line is %r" % (agent_type, want[:120])
    return None


add("writing rule: every type gets the rule's live sentence", "custom", fn=writing_line_check)


def writing_cost_check():
    """The writing line reads CLAUDE.md once, starts no process and writes no file (decision restated-text-follows-home)."""
    code = ("import subprocess, sys; sys.path[:0] = [%r, %r]; import guard_pointer, rule_audit\n"
            "seen, real = [], rule_audit.read\n"
            "def read(path): seen.append(path); return real(path)\n"
            "def no(*a, **k): raise AssertionError('a process started')\n"
            "rule_audit.read, subprocess.Popen = read, no\n"
            "guard_pointer.writing_line('test')\n"
            "print(len(seen), seen[0].endswith('CLAUDE.md'))") % (os.path.dirname(os.path.abspath(__file__)), LINT_DIR)
    done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True)
    return None if done.stdout.strip() == "1 True" else "want one CLAUDE.md read: %r %r" % (done.stdout, done.stderr[-300:])


add("writing rule: its line costs one CLAUDE.md read and no process", "custom", fn=writing_cost_check)
LONG_PRINCIPLE = CHANGED_PRINCIPLE + " word" * 60  # past anchor_sentences' default word limit
add("principles: a changed home text changes the printed line, however long", "custom", fn=principle_home_check(
    principle_home(LONG_PRINCIPLE), LONG_PRINCIPLE))
add("principles: a CLAUDE.md beside lint/ that is only an @ pointer gives the repo's sentences", "custom",
    fn=pointer_home_check())
add("principles: a cloud generation, no CLAUDE.md beside lint/, follows the config dir's pointer", "custom",
    fn=pointer_home_check("installs/g1"))
add("principles fallback: a home file that is not there gives the rule id and the gloss", "custom",
    fn=principle_home_check(None, PRINCIPLE_GLOSS))
add("principles fallback: a home with no such anchor gives the rule id and the gloss", "custom",
    fn=principle_home_check(OTHER_ANCHOR, PRINCIPLE_GLOSS))


# STEP LINE: a Workflow agent's prompt is not in the hook's payload, so an agent whose role the printer serves is told to
# fetch its brief's parts itself. The served types are read from the printer (ROLE_AGENT), never listed here.
PRINTER = os.path.join(REPO_ROOT, "skills", "project-ops", "scripts", "brief_from_step.py")
# Runs the hook with every way to start a child or a timer counted on stderr, one marker line each.
COUNT_STARTS = (
    "import os, runpy, subprocess, sys, threading\n"
    "def noted(real):\n"
    "    def call(*a, **k):\n"
    "        sys.stderr.write('STARTED\\n')\n"
    "        return real(*a, **k)\n"
    "    return call\n"
    "subprocess.Popen.__init__ = noted(subprocess.Popen.__init__)\n"
    "threading.Thread.start = noted(threading.Thread.start)\n"
    "for name in ('system', 'fork', 'posix_spawn', 'posix_spawnp'):\n"
    "    if hasattr(os, name):\n"
    "        setattr(os, name, noted(getattr(os, name)))\n"
    "sys.argv = sys.argv[1:]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)


def printed_types():
    """{agent type: the printer's role names for it}, from the printer's own ROLE_AGENT."""
    spec = importlib.util.spec_from_file_location("brief_printer_for_agent_brief", PRINTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    types = {}
    for role, agent_type in module.ROLE_AGENT.items():
        types.setdefault(agent_type, []).append(role)
    return types


def git_in(root, *args):
    """One git command in a fixture repo, with no GIT_* variable of the caller."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull, *args],
                   check=True, capture_output=True, env=env, timeout=60)


def step_repo(record="roadmap", extras=None):
    """A git repo from repo_tree with origin/main, and origin/<record> when `record` names a branch."""
    root = repo_tree(extras=extras)
    git_in(root, "init", "-q")
    git_in(root, "commit", "-q", "--allow-empty", "-m", "first")
    for branch in ["main"] + ([record] if record else []):
        git_in(root, "update-ref", "refs/remotes/origin/" + branch, "HEAD")
    return root


def step_lines(text):
    return [line for line in text.split("\n") if "bin/brief" in line]


def steady_lines(text):
    return [line for line in text.split("\n") if TIME_KEY not in line]


def step_line_problem(root, agent_type, roles):
    """None when the brief for `agent_type` in `root` holds one line that tells it to fetch its brief's parts."""
    text, problem = brief_in(root, agent_type)
    if problem:
        return problem
    lines = step_lines(text)
    if len(lines) != 1:
        return "%s: %d lines name bin/brief, want 1" % (agent_type, len(lines))
    line = lines[0]
    if not any("~/.claude/bin/brief <slug> --role %s" % role in line for role in roles):
        return "%s: no command with its own role %s in %r" % (agent_type, roles, line)
    for part in ("Step: <slug>", "## Rulings", "follow", "report", "fail"):
        if part.lower() not in line.lower():
            return "%s: the line lacks %r: %r" % (agent_type, part, line)
    return None


def step_line_served_check():
    root = step_repo()
    for agent_type, roles in printed_types().items():
        problem = step_line_problem(root, agent_type, roles)
        if problem:
            return problem
    return None


def step_line_own_branch_check():
    root = step_repo(record="fork-record", extras=json.dumps({"record-branch": "fork-record", "kinds": {}}))
    return step_line_problem(root, "builder", ["builder"])


def step_line_worktree_check():
    """The agent's cwd is a linked worktree, and the refs are packed."""
    root = step_repo()
    tree = os.path.join(repo_tree(), "linked")
    git_in(root, "worktree", "add", "-q", "--detach", tree)
    git_in(root, "pack-refs", "--all")
    return step_line_problem(tree, "builder", ["builder"])


def step_line_added_only_check():
    """The record branch adds one line and removes none, within the cap."""
    bare, root = step_repo(record=None), step_repo()
    cap = limits.field_cap("additionalContext")
    for agent_type in printed_types():
        before, problem = brief_in(bare, agent_type)
        if problem:
            return problem
        after, problem = brief_in(root, agent_type)
        if problem:
            return problem
        kept = steady_lines(after)
        added = [line for line in kept if line not in steady_lines(before)]
        if len(added) != 1:
            return "%s: the record branch adds %d lines, want 1" % (agent_type, len(added))
        kept.remove(added[0])
        if kept != steady_lines(before):
            return "%s: a line of the brief was dropped or moved to fit the new one" % agent_type
        if hook_text._size(after) > cap:
            return "%s: the brief is %d characters, over the cap of %d" % (agent_type, hook_text._size(after), cap)
    return None


def no_step_line(root, types):
    for agent_type in types:
        text, problem = brief_in(root, agent_type)
        if problem:
            return problem
        if step_lines(text):
            return "agent type %r got a line that names bin/brief: %r" % (agent_type, step_lines(text)[0])
    return None


WORKFLOW_TYPE = "workflow-sub" + "agent"  # the harness's own type name, split: the retired-name check reads source text


def step_line_unserved_check():
    served = printed_types()
    others = [t for t in (REFUTER, "general-purpose", "claude", "claude-code-guide", WORKFLOW_TYPE, MISSING)
              if t not in served]
    return no_step_line(step_repo(), others)


def step_line_no_branch_check():
    return no_step_line(step_repo(record=None), printed_types()) or no_step_line(repo_tree(), ["builder"])


def step_line_blind_reader_check():
    """A blind brief holds nothing extra, so the line tells a blind agent of these types not to run the command."""
    root = step_repo()
    for agent_type in ("reviewer", "design-reviewer"):
        text, problem = brief_in(root, agent_type)
        if problem:
            return problem
        lines = step_lines(text)
        if len(lines) != 1:
            return "%s: %d lines name bin/brief, want 1" % (agent_type, len(lines))
        if not has_line(lines[0], "A blind", "does not run it"):
            return "%s: the line does not tell a blind one to skip the command: %r" % (agent_type, lines[0])
    return None


def tree_files(root):
    found = {}
    for folder, _dirs, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            found[path] = os.stat(path).st_mtime_ns
    return found


def step_line_cost_check():
    root = step_repo()
    before = tree_files(root)
    result = run_hook_after(COUNT_STARTS, payload("builder", cwd=root))
    if result.returncode != 0:
        return "exit %d: %s" % (result.returncode, last_stderr_line(result))
    _text, problem = context_of(result.stdout)
    if problem:
        return problem
    starts = result.stderr.count("STARTED")
    if starts:
        return "the hook started %d processes or threads in a record repo, want 0" % starts
    if tree_files(root) != before:
        return "the hook wrote or touched a file in the repo"
    return None


add("step line: every type the printer serves is told to fetch its brief's parts", "custom", fn=step_line_served_check)
add("step line: a repo that names its own record branch gets the line", "custom", fn=step_line_own_branch_check)
add("step line: a linked worktree with packed refs gets the line", "custom", fn=step_line_worktree_check)
add("step line: the line is the only change to the brief, within the cap", "custom", fn=step_line_added_only_check)
add("step line: a blind reviewer or design reviewer is told not to run it", "custom", fn=step_line_blind_reader_check)
add("step line control: a type the printer does not serve gets no line", "custom", fn=step_line_unserved_check)
add("step line control: a repo with no record branch gets no line", "custom", fn=step_line_no_branch_check)
add("step line control: the hook starts no process and writes no file", "custom", fn=step_line_cost_check)


def main():
    try:
        return run_cases(sys.argv[1] if len(sys.argv) > 1 else "")  # a name prefix runs its cases; none runs all
    finally:
        if RUN_FOLDER is not None:
            shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


def run_cases(prefix=""):
    cases = [case for case in CASES if case["name"].startswith(prefix)]
    if case_runner_test.no_cases_exit(cases, "test_agent_brief"):
        return 1
    failed = 0
    for case in cases:
        note = dispatch(case)
        failed += 0 if note is None else 1
        print("%s  %s  %s" % ("PASS" if note is None else "FAIL", case["name"],
                              "" if note is None else "(%s)" % note))
    print()
    if failed:
        print("test_agent_brief FAIL: %d of %d cases wrong" % (failed, len(cases)))
        return 1
    print("test_agent_brief PASS: %d of %d cases right" % (len(cases), len(cases)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
