#!/usr/bin/env python3
"""Cases for the lane start in one pass (branch lane-start-one-pass): bin/lane-start (Change 2), the constants that the
helper and the guard share (Change 2), and the handoff and project-ops templates that name the helper (Change 3).
Stdlib and unittest.

    python3 lint/test_lane_start.py

The guard's cases, the combined refusal and the archive read messages, are in tests/guard/s43500-lane-start-pass.py, which
hooks/test_guard.py runs. The helper cases run bin/lane-start as a child process, from a fixture checkout whose origin is
set here, so no case reads the real repo. Each case writes only in this run's folder (test-temp-standard, lint/_test_temp.py).
Source checks read the code with the ast module, so a comment or a docstring never counts as a literal.
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.append(os.path.join(REPO, "testing"))
import slow_git  # noqa: E402  the short read window and the slow git (testing/slow_git.py)
import lease_fixture  # noqa: E402  the lease record texts, one home (testing/lease_fixture.py)
sys.path.insert(0, os.path.join(REPO, "hooks"))
import shared_names  # noqa: E402  stdlib only
from shared_names import LANE_BRIEF_LINE, lane_brief_first_line, step_lease_name  # noqa: E402  their one home; stdlib only

RUN_FOLDER = _test_temp.run_folder()
HELPER = os.path.join(REPO, "bin", "lane-start")
WRAPPER = os.path.join(REPO, "bin", "lane-start.cmd")
GUARD_SOURCE = os.path.join(REPO, "hooks", "guard.py")
GUARD_MERGE_SOURCE = os.path.join(REPO, "hooks", "guard_merge.py")
SHARED_NAMES = os.path.join(REPO, "hooks", "shared_names.py")
HANDOFF_PROMPT = os.path.join(REPO, "hooks", "precompact_handoff_prompt.md")
TEMPLATES = os.path.join(REPO, "skills", "project-ops", "templates")

OWNER_REPO = "swlshiv/claude-settings"
ORIGIN_URL = "https://github.com/" + OWNER_REPO
GRANT = "Grant: B is good, 13:19 CST Nov 10"
SLUG = "fan-settings"
TOPIC = "thermostat"
LANE_BRIEF = "Lane brief: %s. Topic: %s." % (SLUG, TOPIC)
FULL_SLUG = "abcdefghijklmnopqrstuvwxyz012345"  # 32 characters, the longest slug the Git rule allows
# The literal copies a helper or a check must not hold: the values of shared_names' constants, read by prefix or whole.
LANE_EFFORT_VALUE = "medium"
LANE_MODEL_VALUE = "sonnet"
TAG_PREFIXES = ("cs-build:", "cs-repo:", "cs-topic:", "cs-step:")
LANE_BRIEF_VALUE = "Lane brief:"
# Ruling own-998-b-lane-branch-proof: the prompt's line after the Lane brief line tells the lane to switch to its lane branch first.
# The text is the command with the slug left to fill: the switch creates lane/<slug>, the branch the guard proves the lane by.
LANE_SWITCH_TEXT = "git switch -c lane/%s"
# The prompt's fourth line tells the lane to take its step lease with its topic (decision lease). The lease name is
# step_lease_name's, read from hooks/shared_names.py, never a format copied here. The topic is `--topic=<topic>`: the lease
# tool's parser reads `--topic -x` as a flag with no value, so a topic that starts with a dash needs the `=` form.
LEASE_TAKE_TEXT = "lease take %s --topic=%s"
TITLE_FORM = re.compile(r"Lane <(?:branch )?slug>:")
CREATE_TOOL = "mcp__claude-code-remote__create_session"
CARRIER_ID = "session_LANECARRIER01"  # a lane this session started on the step
# A helper run reads the open pull requests of its repo through `gh` (lane-step-dup, part two). That read is live, and a
# read that fails is a refusal, so every run puts a stand-in `gh` first on PATH. It answers the pull request list with none.
GH_STAND_IN = os.path.join(RUN_FOLDER, "gh-stand-in")
GH_STAND_IN_SH = """#!/bin/sh
case "$*" in
  */pulls*) printf 'HTTP/2.0 200 OK\\nContent-Type: application/json\\n\\n[]\\n' ;;
  *) echo "stand-in gh: no answer for: $*" >&2; exit 1 ;;
esac
"""
GH_STAND_IN_CMD = """@echo off
echo %* | findstr /C:"/pulls" >nul
if errorlevel 1 (
  echo stand-in gh: no answer for: %* 1>&2
  exit /b 1
)
echo HTTP/2.0 200 OK
echo Content-Type: application/json
echo.
echo []
"""
# The caller's variables the helper's code reads (hooks/, merge/, hooks/git_reads.py) and the ones gh reads, removed so
# each run reads the same environment whatever shell runs the suite.
CALLER_ENV_READS = ("CLAUDE_CODE_REMOTE", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CONFIG_DIR",
                    "CLAUDE_PROJECT_DIR", "GIT_DIR", "GIT_ALLOW_PROTOCOL", "GH_REPO", "GH_HOST", "GH_TOKEN", "GITHUB_TOKEN")


def write_start_transcript(path, step, repo):
    """A transcript of one create_session call for `step` in `repo`, by its brief line and source_url, whose result names CARRIER_ID, one JSON line per message, as the
    session writes it. The guard reads it for a session this one started on the step (lane-step-dup)."""
    lines = [
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "start1", "name": CREATE_TOOL, "input": {"title": "a lane session", "prompt": "Lane brief: %s. Topic: %s." % (step, TOPIC),
                                                                  "source_url": "https://github.com/" + repo}}]}},
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "start1",
             "content": [{"type": "text", "text": json.dumps({"id": CARRIER_ID})}]}]}},
    ]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(json.dumps(line) for line in lines) + "\n")


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


def gh_stand_in():
    """The folder of the stand-in `gh`, written once per run. The .cmd file takes CRLF, as cmd.exe reads it."""
    if not os.path.isfile(os.path.join(GH_STAND_IN, "gh")):
        os.makedirs(GH_STAND_IN, exist_ok=True)
        for name, text in (("gh", GH_STAND_IN_SH), ("gh.cmd", GH_STAND_IN_CMD)):
            newline = "\r\n" if name.endswith(".cmd") else "\n"
            with open(os.path.join(GH_STAND_IN, name), "w", encoding="utf-8", newline=newline) as handle:
                handle.write(text)
        os.chmod(os.path.join(GH_STAND_IN, "gh"), 0o755)
    return GH_STAND_IN


def helper_env():
    """The environment of one helper run: this process's, minus the caller's variables the helper reads, with the stand-in
    `gh` first on PATH. The PATH key is found in whatever case the platform gives it."""
    env = {k: v for k, v in os.environ.items() if k not in CALLER_ENV_READS}
    path_key = next((k for k in env if k.upper() == "PATH"), "PATH")
    env[path_key] = gh_stand_in() + os.pathsep + env.get(path_key, "")
    return env


def tree_listing(folder):
    """Every path under `folder`, relative, so a run that writes a file shows as a change."""
    listed = set()
    for here, dirs, files in os.walk(folder):
        for name in dirs + files:
            listed.add(os.path.relpath(os.path.join(here, name), folder))
    return listed


def module_assigns(path):
    """(name, value node) for each module-level assignment of a Python file, read with ast. A tuple target pairs each
    name with its value's element. A file that does not parse raises, so a broken source fails the case."""
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename=path)
    pairs = []
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name):
                pairs.append((target.id, node.value))
            elif isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple) \
                    and len(target.elts) == len(node.value.elts):
                pairs.extend((elt.id, value) for elt, value in zip(target.elts, node.value.elts)
                             if isinstance(elt, ast.Name))
    return pairs


def str_value(node):
    """The text of a string literal node, or None for any other node."""
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def guard_case_tuple(name):
    """The tuple of strings that the guard's lane prompt cases hold under `name`, read with ast: the one home of those
    sentences."""
    path = os.path.join(REPO, "tests", "guard", "s44501-lane-prompt-gaps.py")
    found = [value for target, value in module_assigns(path) if target == name]
    assert len(found) == 1, "%s holds %d assignments of %s" % (path, len(found), name)
    return ast.literal_eval(found[0])


def operating_model_fallback():
    """The operating model's sentence on who merges when the merge tool refuses, wrapped over two lines as it stands there."""
    path = os.path.join(REPO, "skills", "project-ops", "templates", "operating-model.md")
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    found = [at for at, line in enumerate(lines) if line.endswith("refuses its confirm, a local")]
    assert len(found) == 1, "%s holds %d wrapped fallback sentences" % (path, len(found))
    return "\n".join(lines[found[0]:found[0] + 2])


def parsed_tree(path):
    """The ast of a source file."""
    with open(path, encoding="utf-8") as handle:
        return ast.parse(handle.read(), filename=path)


def called_name(node):
    """The name a call names: f for f(...), attr for x.attr(...), or None for any other callee."""
    func = node.func
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None


def imported_from_shared_names(path):
    """The names a module imports from shared_names, read with ast."""
    names = set()
    for node in ast.walk(parsed_tree(path)):
        if isinstance(node, ast.ImportFrom) and node.module == "shared_names":
            names.update(alias.asname or alias.name for alias in node.names)
    return names


def units_of(text):
    """The units of a markdown template: a bullet with its continuation lines, or a line that is not in a bullet, each
    joined to one line. A blank line ends a unit."""
    units, current = [], []
    for line in text.splitlines():
        if not line.strip():
            if current:
                units.append(" ".join(current))
            current = []
        elif line.startswith("- ") and current:
            units.append(" ".join(current))
            current = [line.strip()]
        else:
            current.append(line.strip())
    if current:
        units.append(" ".join(current))
    return units


def recipe_markers(unit):
    """The markers of a lane-start recipe in one unit: the lane title form, or `source_url` with `effort` (the field list of
    a start), or `create_session` with `cs-repo:` (a tag list beside the tool). Each is in a recipe and in no pointer."""
    found = []
    if TITLE_FORM.search(unit):
        found.append("the lane title form")
    if "source_url" in unit and "effort" in unit:
        found.append("the source_url and effort field list")
    if "create_session" in unit and "cs-repo:" in unit:
        found.append("cs-repo: beside create_session")
    return found


class RecipeDetector(unittest.TestCase):
    """The detector is a check of its own: it must flag a recipe and pass a pointer, or the template cases prove nothing."""

    def test_the_detector_flags_the_title_form_and_passes_a_pointer(self):
        recipe = "It starts each lane with `model` and `source_url` (the repo), effort `high` and `title` `Lane <branch slug>: <task>`."
        pointer = "It starts each lane with `bin/lane-start`, which prints the start's fields."
        self.assertTrue(recipe_markers(recipe), "the detector passes a lane start that names its title form and effort")
        self.assertEqual(recipe_markers(pointer), [], "the detector flags a pointer to the helper as a recipe")

    def test_units_split_a_bullet_from_the_next_and_keep_its_continuation_lines(self):
        text = "- **One.** first\n  continued here\n- **Two.** second\n\nplain paragraph\n"
        self.assertEqual(units_of(text), ["- **One.** first continued here", "- **Two.** second", "plain paragraph"])


class LaneStartHelper(unittest.TestCase):
    """bin/lane-start: the one JSON object of a create_session's fields, or a refusal on stderr with exit 2."""

    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="lane_start_cases_", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.work, True)

    def brief(self, text, name="brief.md"):
        path = os.path.join(self.work, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def checkout(self, origin=ORIGIN_URL, name="checkout"):
        """A git checkout of the fixture folder whose origin is `origin`. Only this run's folder holds it. It refuses the
        https transport, so the helper's lease read of a GitHub origin fails at once and never reaches GitHub."""
        where = os.path.join(self.work, name)
        os.makedirs(where)
        for args in (["init", "-q"], ["remote", "add", "origin", origin], ["config", "protocol.https.allow", "never"]):
            done = subprocess.run(["git"] + args, cwd=where, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, "fixture git %s failed: %s" % (args[0], done.stderr))
        return where

    def run_helper(self, *args, cwd=None):
        self.assertTrue(os.path.isfile(HELPER), "bin/lane-start is missing, so no lane start can be printed")
        return subprocess.run([sys.executable, HELPER] + list(args), cwd=cwd or self.work,
                              capture_output=True, text=True, timeout=60, env=helper_env())

    def start(self, *extra, brief_text="Do the task.\n", grant=GRANT, slug=SLUG, topic=TOPIC):
        """A successful start, with its JSON decoded. Fails the case, with the helper's stderr, when the helper refuses."""
        run = self.run_helper(slug, topic, grant, self.brief(brief_text), *extra)
        self.assertEqual(run.returncode, 0, "bin/lane-start exits %d, want 0: %s" % (run.returncode, run.stderr))
        try:
            fields = json.loads(run.stdout)
        except ValueError as err:
            self.fail("bin/lane-start printed no JSON object (%s): %r" % (err, run.stdout[:120]))
        self.assertIsInstance(fields, dict, "bin/lane-start's JSON is not one object")
        return fields

    def assert_refused(self, run, rule=None):
        """A refusal: exit 2, no JSON on stdout, and the stderr that names the rule (when given)."""
        self.assertEqual(run.returncode, 2, "bin/lane-start exits %d, want 2: %s" % (run.returncode, run.stderr))
        self.assertEqual(run.stdout, "", "a refused lane start printed on stdout: %r" % run.stdout[:120])
        if rule:
            self.assertIn(rule, run.stderr, "the refusal names no %s: %s" % (rule, run.stderr))

    @unittest.skipIf(os.name == "nt", "the slow git stand-in is a POSIX script")
    def test_the_helpers_git_reads_outlast_a_hooks_silence_window(self):
        # bin/lane-start is no hook: its own read of the repo, and the guard's read of the checkout for the step lease,
        # take the long hang stop. The second run needs a transcript, which is what makes the guard read git, and names
        # another repo than the checkout's, so no lease is read. The first run's lease `ls-remote` is left out: a lease
        # read keeps the hook's window (docs/decisions/lease.md).
        slow = slow_git.slow(os.path.join(self.work, "slow"))
        where = self.checkout()
        free = os.path.join(self.work, "free.jsonl")
        open(free, "w", encoding="utf-8").close()
        for who, more in (("the helper's own read", ()),
                          ("the guard's reads", ("--repo", "other/repo", "--transcript", free))):
            with self.subTest(who):
                log = os.path.join(self.work, "slow-%d.log" % len(more))
                env = helper_env()
                env.pop("VERDICT_HANG_SECONDS", None)
                env.update(PATH=slow.bin + os.pathsep + env["PATH"], SLOW_GIT_LOG=log)
                run = subprocess.run(slow.python(HELPER, SLUG, TOPIC, GRANT, self.brief("Do the task.\n"), *more),
                                     cwd=where, capture_output=True, text=True, timeout=300, env=env)
                self.assertEqual(run.returncode, 0, "bin/lane-start exits %d: %s" % (run.returncode, run.stderr))
                started, stopped = slow_git.reads(log)
                self.assertTrue(started, "scope: %s runs no git" % who)
                stopped = [call for call in stopped if not call.startswith("ls-remote origin refs/heads/lease/")]
                self.assertEqual(stopped, [], "a read outside a hook was stopped on the hook's silence window")

    def assert_title(self, title, words):
        """A cloud start's title (decision session-title-status): the repo with `-c`, words of the lane, 35 at most (owner, 03:40 CST Dec 25, 2026)."""
        found = re.match(r"(?:(?:bz|W8) )?\[cs-c\]: (\S.*)$", title)
        self.assertIsNotNone(found, "the title is not the cloud form: %r" % title)
        self.assertLessEqual(len(title), 35, "the title is over the cap: %r" % title)
        self.assertFalse(found.group(1).startswith("Lane "), title)
        self.assertTrue(any(w.lower() in found.group(1).lower() for w in words), "the title names nothing of the lane: %r" % title)

    def test_a_start_prints_one_json_object_with_the_create_session_fields(self):
        fields = self.start("--repo", OWNER_REPO)
        self.assert_title(fields["title"], ("fan", TOPIC))
        # Ruling own-1163-tags-removed-everywhere (owner, 16:04 CST Dec 12 2026): a start writes no session tags.
        self.assertNotIn("tags", fields, "bin/lane-start prints session tags, which are retired everywhere")
        self.assertEqual(fields["model"], LANE_MODEL_VALUE)
        self.assertEqual(fields["effort"], LANE_EFFORT_VALUE)
        self.assertEqual(fields["source_url"], ORIGIN_URL)

    def test_the_prompt_is_the_grant_then_the_lane_brief_line_then_the_switch_line_then_the_lease_line_then_the_brief(self):
        fields = self.start("--repo", OWNER_REPO, brief_text="Do the task.\nTouch only lib/fan.py.\n")
        lines = fields["prompt"].splitlines()
        self.assertEqual(lines[0], GRANT)
        self.assertEqual(lines[1], LANE_BRIEF)
        switch = LANE_SWITCH_TEXT % SLUG
        self.assertIn(switch, lines[2], "the prompt's third line does not tell the lane to switch to its lane branch first")
        self.assertIn("EnterWorktree", lines[2], "the prompt's third line does not have the lane call EnterWorktree first")
        self.assertLess(lines[2].index("EnterWorktree"), lines[2].index(switch), "the prompt's third line runs the switch before EnterWorktree")
        already ="If it prints `lane/%s`" % SLUG
        stay = "call no EnterWorktree and run no switch"
        self.assertIn(already, lines[2], "the prompt's third line has no case for a checkout already on its lane branch")
        self.assertIn(stay, lines[2], "the prompt's third line does not tell a lane already in a worktree on its branch to skip the worktree and the switch")
        self.assertLess(lines[2].index(stay), lines[2].index(switch), "the prompt's third line gives the switch before the case that skips it")
        # A main checkout on the lane branch goes back to main, which frees the branch for the worktree.
        self.assertIn(".claude/worktrees/", lines[2], "the prompt's third line does not tell a worktree from the main checkout by its path")
        back_to_main = ("git fetch origin main:main", "git switch main")
        for command in back_to_main:
            self.assertIn(command, lines[2], "the prompt's third line does not have a main checkout on the lane branch run %r" % command)
        enter = "EnterWorktree tool with `name`"
        self.assertIn(enter, lines[2], "the prompt's third line does not have the lane call EnterWorktree with a name")
        order = [lines[2].index(part) for part in back_to_main + (enter, switch)]
        self.assertEqual(order, sorted(order), "the prompt's third line does not order: fetch main, switch to main, EnterWorktree, switch to the lane branch")
        self.assertRegex(lines[2], r"(?i)\bassigned\b[^.]*\bbranch\b|\bbranch\b[^.]*\bassigned\b",
                         "the switch line does not say that it wins over the branch the session was assigned")
        lease = LEASE_TAKE_TEXT % (step_lease_name(SLUG), TOPIC)
        self.assertGreater(len(lines), 3, "the prompt ends at the switch line: it has no lease line")
        self.assertIn(lease, lines[3], "the prompt's fourth line does not tell the lane to run %r" % lease)
        back = "lease give back %s" % step_lease_name(SLUG)
        self.assertIn(back, lines[3], "the prompt's fourth line does not tell the lane to give its step lease back with %r" % back)
        self.assertRegex(lines[3], r"(?i)\bdone\b", "the lease line does not say to give the lease back when the step is done")
        self.assertIn("Do the task.", lines[4:])
        self.assertIn("Touch only lib/fan.py.", lines[4:])

    def test_a_brief_that_opens_with_the_grant_and_the_lane_brief_line_keeps_each_once(self):
        fields = self.start("--repo", OWNER_REPO, brief_text=GRANT + "\n" + LANE_BRIEF + "\nDo the task.\n")
        prompt = fields["prompt"]
        self.assertEqual(prompt.count("Grant:"), 1, "the prompt holds the Grant line %d times" % prompt.count("Grant:"))
        self.assertEqual(prompt.count("Lane brief:"), 1, "the prompt holds the Lane brief line %d times" % prompt.count("Lane brief:"))
        self.assertIn("Do the task.", prompt)

    def test_an_empty_brief_file_still_prints_the_grant_the_lane_brief_line_the_switch_line_and_the_lease_line(self):
        fields = self.start("--repo", OWNER_REPO, brief_text="")
        lines = fields["prompt"].splitlines()
        self.assertEqual(lines[:2], [GRANT, LANE_BRIEF])
        self.assertGreater(len(lines), 2, "the prompt ends at the Lane brief line: it has no switch line")
        self.assertIn(LANE_SWITCH_TEXT % SLUG, lines[2], "an empty brief drops the switch line the prompt's third line holds")
        lease = LEASE_TAKE_TEXT % (step_lease_name(SLUG), TOPIC)
        self.assertGreater(len(lines), 3, "an empty brief leaves the prompt at the switch line: it has no lease line")
        self.assertIn(lease, lines[3], "an empty brief drops the lease line the prompt's fourth line holds")

    def test_the_lease_line_stops_the_lane_unless_the_take_prints_taken_or_own(self):
        fields = self.start("--repo", OWNER_REPO)
        lines = fields["prompt"].splitlines()
        self.assertGreater(len(lines), 3, "the prompt ends at the switch line: it has no lease line")
        line = lines[3]
        self.assertIn("anything but `taken` or `own`", line,
                      "the lease line does not say that a take which prints anything but taken or own is a failed take")
        self.assertIn("start no step work", line, "the lease line does not tell the lane to start no step work after a failed take")
        self.assertIn("Input Needed", line, "the lease line does not tell the lane to put the failed take's line under Input Needed")
        self.assertIn("and stop", line, "the lease line does not tell the lane to stop after a failed take")

    def test_the_line_before_the_brief_tells_the_session_to_attach_the_mailbox_and_wait_for_mail(self):
        # A session that create_session starts holds only its source_url's repository, so its mail reads "unknown" until it attaches
        # the mailbox itself (owner, 03:01 and 03:02 CST Dec 25, 2026: "session mailbox", in each session a session starts).
        for repo, brief in ((OWNER_REPO, "Do the task.\n"), ("compassdc/q_max", "Do the task.\n"), (OWNER_REPO, "")):
            with self.subTest(repo=repo, brief=brief):
                lines = self.start("--repo", repo, brief_text=brief)["prompt"].splitlines()
                self.assertGreater(len(lines), 4, "the prompt ends at the lease line: nothing tells the session to attach the mailbox")
                line = lines[4]
                for part in ("`add_repo`", "owner `swlshiv`", "repo `session-mailbox`", "access `push`"):
                    self.assertIn(part, line, "the prompt's fifth line does not name %s" % part)
                self.assertLess(line.index("`add_repo`"), line.index("mail wait"), "the wait for mail comes before the attach")
                self.assertEqual(lines[5:], brief.splitlines(), "the brief does not follow the mailbox line")

    def test_a_brief_that_gives_the_merge_away_is_refused(self):
        for sentence in ("When your PR is ready, mail triage to merge it.",
                         "Mail repo/swlshiv-claude-settings/triage when it is ready to merge.",
                         "Send the PR to triage to merge.",
                         "Report to the coordinator, who merges it.",
                         "Triage merges PRs.",
                         "Triage will merge.",
                         "Your coordinator merges.",
                         "Hand the pull request to triage for merging.",
                         # Neither gives a merge away. The false refusal is accepted, at one retype, so no hand-off passes.
                         "Add a rule so triage merges the roadmap record.",
                         "Fix the bug where the watcher forgets to report merge requests to the session.") + guard_case_tuple("LPG_HANDOFF_SENTENCES"):
            with self.subTest(sentence):
                run = self.run_helper(SLUG, TOPIC, GRANT, self.brief(sentence + "\n"), "--repo", OWNER_REPO)
                self.assert_refused(run, "lane-start-merge-away")

    def test_a_brief_that_only_speaks_of_a_merge_is_printed(self):
        for sentence in ("Mail triage once it merges.",
                         "Tell the session to merge main first.",
                         operating_model_fallback()):
            with self.subTest(sentence):
                self.assertIn(sentence, self.start("--repo", OWNER_REPO, brief_text=sentence + "\n")["prompt"])

    def test_a_topic_that_starts_with_a_dash_is_passed_as_topic_equals_so_the_lease_tool_reads_it_as_the_value(self):
        fields = self.start("--repo", OWNER_REPO, topic="-x")
        lines = fields["prompt"].splitlines()
        lease = LEASE_TAKE_TEXT % (step_lease_name(SLUG), "-x")
        self.assertGreater(len(lines), 3, "the prompt ends at the switch line: it has no lease line")
        self.assertIn(lease, lines[3], "the lease line does not pass a dash topic as --topic=<topic>, so the lease tool reads it as a flag: want %r" % lease)

    def test_a_full_size_32_character_slug_prints_its_title(self):
        self.assertEqual(len(FULL_SLUG), 32, "fixture setup failed: FULL_SLUG is %d characters" % len(FULL_SLUG))
        fields = self.start("--repo", OWNER_REPO, slug=FULL_SLUG)
        self.assert_title(fields["title"], (FULL_SLUG[:10], TOPIC))
        self.assertEqual(lane_brief_first_line(fields), "Lane brief: %s. Topic: %s." % (FULL_SLUG, TOPIC))

    def test_the_repo_defaults_to_the_origin_of_the_checkout(self):
        where = self.checkout()
        run = self.run_helper(SLUG, TOPIC, GRANT, self.brief("Do the task.\n"), cwd=where)
        self.assertEqual(run.returncode, 0, "bin/lane-start with no --repo exits %d: %s" % (run.returncode, run.stderr))
        fields = json.loads(run.stdout)
        self.assertEqual(fields["source_url"], ORIGIN_URL)

    def test_a_repo_flag_that_is_not_owner_name_is_refused_with_no_transcript(self):
        # With no transcript the guard judges no step, so only the helper can stop a source_url the real call refuses.
        for repo in ("claude-settings", ORIGIN_URL, "o/r/x"):
            with self.subTest(repo=repo):
                run = self.run_helper(SLUG, TOPIC, GRANT, self.brief("Do the task.\n"), "--repo", repo)
                self.assert_refused(run)
                self.assertIn("owner/name", run.stderr, "the refusal does not name the owner/name form: %s" % run.stderr)

    def test_the_repo_flag_wins_over_the_origin(self):
        where = self.checkout()
        run = self.run_helper(SLUG, TOPIC, GRANT, self.brief("Do the task.\n"), "--repo", "shivinate7/other-repo", cwd=where)
        self.assertEqual(run.returncode, 0, "bin/lane-start with --repo exits %d: %s" % (run.returncode, run.stderr))
        fields = json.loads(run.stdout)
        self.assertEqual(fields["source_url"], "https://github.com/shivinate7/other-repo")

    def lease_checkout(self, origin, name):
        """A checkout of OWNER_REPO, named by its layout extras, whose origin is the local path `origin`."""
        where = self.checkout(origin=origin, name=name)
        os.makedirs(os.path.join(where, ".claude"))
        with open(os.path.join(where, ".claude", "layout-extras.json"), "w", encoding="utf-8") as handle:
            json.dump({"roadmap": {"github": OWNER_REPO}}, handle)
        return where

    def test_a_start_names_the_live_step_leases_on_stderr_and_stdout_stays_one_json_object(self):
        bare = os.path.join(self.work, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", bare], check=True, capture_output=True, timeout=60)
        where = self.lease_checkout(bare, "leased")
        lease_fixture.plant(bare, "step-given-back", lease_fixture.released_text("step-given-back"))
        args = (SLUG, TOPIC, GRANT, self.brief("Do the task.\n"))
        with self.subTest("control: no live step lease prints no list"):
            run = self.run_helper(*args, cwd=where)
            self.assertEqual(run.returncode, 0, "bin/lane-start exits %d: %s" % (run.returncode, run.stderr))
            self.assertEqual(run.stderr, "", "a start with no live step lease printed on stderr")
        lease_fixture.plant(bare, "step-fan-motor",
                            lease_fixture.step_text("step-fan-motor", "session_beta", "thermal-cutout", 3 * 86400 + 3600))
        run = self.run_helper(*args, cwd=where)
        self.assertEqual(run.returncode, 0, "bin/lane-start exits %d: %s" % (run.returncode, run.stderr))
        rows = [line for line in run.stderr.splitlines() if "fan-motor" in line]
        self.assertEqual(len(rows), 1, "stderr does not name the live step lease on one line: %r" % run.stderr)
        for part in ("thermal-cutout", "session_beta"):
            self.assertIn(part, rows[0], "the listed lease does not name %s" % part)
        self.assertRegex(rows[0], r"\b3 ?d", "the listed lease does not give its age")
        self.assertNotIn("given-back", run.stderr, "a given-back lease is listed")
        self.assertEqual(json.loads(run.stdout)["source_url"], ORIGIN_URL, "stdout is not the one JSON object of the start")
        with self.subTest("the started step's own lease is left out"):
            own = step_lease_name(SLUG)
            lease_fixture.plant(bare, own, lease_fixture.step_text(own, "session_gamma", TOPIC, 3600))
            run = self.run_helper(*args, cwd=where)
            self.assertIn("fan-motor", run.stderr, "scope: the other step's lease is not listed")
            self.assertNotIn("session_gamma", run.stderr, "the started step's own lease is listed")
        with self.subTest("a checkout of another repo than the start's lists nothing"):
            run = self.run_helper(*args, "--repo", "other/repo", cwd=where)
            self.assertEqual(run.returncode, 0, "bin/lane-start exits %d: %s" % (run.returncode, run.stderr))
            self.assertNotIn("fan-motor", run.stderr, "a start of another repo lists this checkout's step leases")
            self.assertIn("unknown", run.stderr.lower(), "a start of another repo printed no unknown line: %r" % run.stderr)

    def test_a_failed_lease_read_says_unknown_on_stderr_and_still_prints_the_start(self):
        where = self.lease_checkout(os.path.join(self.work, "no-such-remote.git"), "unreadable")
        run = self.run_helper(SLUG, TOPIC, GRANT, self.brief("Do the task.\n"), cwd=where)
        self.assertEqual(run.returncode, 0, "a failed lease read changed the exit code: %s" % run.stderr)
        self.assertEqual(json.loads(run.stdout)["source_url"], ORIGIN_URL, "stdout is not the one JSON object of the start")
        self.assertIn("unknown", run.stderr.lower(), "a failed lease read printed no unknown line on stderr: %r" % run.stderr)

    def test_the_helper_writes_no_file(self):
        bare = os.path.join(self.work, "remote.git")  # holds no step lease, so the lease read fetches no object
        subprocess.run(["git", "init", "-q", "--bare", bare], check=True, capture_output=True, timeout=60)
        where = self.lease_checkout(bare, "checkout")
        brief = self.brief("Do the task.\n")
        before = (tree_listing(self.work), tree_listing(where))
        run = self.run_helper(SLUG, TOPIC, GRANT, brief, cwd=where)
        self.assertEqual(run.returncode, 0, "bin/lane-start exits %d: %s" % (run.returncode, run.stderr))
        after = (tree_listing(self.work), tree_listing(where))
        self.assertEqual(before, after, "bin/lane-start wrote a file")

    def test_a_wrong_argument_count_exits_2_with_usage(self):
        run = self.run_helper(SLUG)
        self.assert_refused(run)
        self.assertIn("usage", run.stderr.lower(), "the refusal names no usage: %s" % run.stderr)

    def test_a_missing_brief_file_exits_2_with_usage(self):
        run = self.run_helper(SLUG, TOPIC, GRANT, os.path.join(self.work, "no-such-brief.md"))
        self.assert_refused(run)
        self.assertIn("usage", run.stderr.lower(), "the refusal names no usage: %s" % run.stderr)

    def test_an_empty_grant_line_is_refused_under_lane_effort_pin(self):
        run = self.run_helper(SLUG, TOPIC, "", self.brief("Do the task.\n"), "--repo", OWNER_REPO)
        self.assert_refused(run, "lane-effort-pin")

    def test_a_slug_with_an_underscore_or_a_capital_still_prints_since_titles_are_free(self):
        for slug in ("fan_settings", "Fan-Settings"):
            with self.subTest(slug=slug):
                run = self.run_helper(slug, TOPIC, GRANT, self.brief("Do the task.\n"), "--repo", OWNER_REPO)
                self.assertEqual(run.returncode, 0, "the helper refuses the slug: %s" % run.stderr)
                self.assert_title(json.loads(run.stdout)["title"], ("fan", TOPIC))

    def test_a_step_or_topic_the_brief_line_does_not_read_back_is_refused(self):
        # The brief line and source_url are a start's only carriers, so the helper prints no start whose line reads as
        # another step or topic than its input.
        rows = (("a topic with a space", SLUG, "t u", "topic"), ("a topic with a closing dot", SLUG, "guard.", "topic"),
                ("a topic with a star", SLUG, "guard*", "topic"), ("a slug with a dot", "fan.settings", TOPIC, "slug|step"),
                ("a slug with a trailing space", SLUG + " ", TOPIC, "slug"), ("a slug that starts with _", "_" + SLUG, TOPIC, "slug|step"))
        for name, slug, topic, wrong in rows:
            with self.subTest(name):
                run = self.run_helper(slug, topic, GRANT, self.brief("Do the task.\n"), "--repo", OWNER_REPO)
                self.assert_refused(run)
                self.assertRegex(run.stderr, r"\b(%s)\b" % wrong, "the refusal does not name the wrong input")
                for allowed in ("letters", "digits"):
                    self.assertIn(allowed, run.stderr, "the refusal does not say which characters are allowed")
                if slug.startswith("_"):
                    self.assertIn("start no slug with `_`", run.stderr, "the refusal does not say that no slug starts with _")
        with self.subTest("control: every allowed character"):
            found = LANE_BRIEF_LINE.match(lane_brief_first_line(self.start("--repo", OWNER_REPO, topic="guard_a-1")))
            self.assertIsNotNone(found, "the printed prompt has no brief line that reads")
            self.assertEqual((found.group("step"), found.group("topic")), (SLUG, "guard_a-1"))

    def test_a_brief_that_names_a_bare_session_id_is_refused_under_brief_ids_in_roster(self):
        run = self.run_helper(SLUG, TOPIC, GRANT, self.brief("Report to session_4711 when done.\n"), "--repo", OWNER_REPO)
        self.assert_refused(run, "brief-ids-in-roster")

    def carrier_transcript(self, step, repo=OWNER_REPO):
        """A transcript by which this session started one lane, CARRIER_ID, on `step` in `repo`."""
        path = os.path.join(self.work, "carrier-%s.jsonl" % step)
        write_start_transcript(path, step, repo)
        return path

    def test_a_transcript_with_a_live_lane_on_the_step_refuses_the_start_under_lane_step_dup(self):
        for step in (SLUG, FULL_SLUG):
            with self.subTest(step=step):
                transcript = self.carrier_transcript(step)
                run = self.run_helper(step, TOPIC, GRANT, self.brief("Do the task.\n"), "--repo", OWNER_REPO,
                                      "--transcript", transcript)
                self.assert_refused(run, "lane-step-dup")
                self.assertIn(CARRIER_ID, run.stderr, "the refusal names no live lane that carries the step: %s" % run.stderr)

    def test_a_transcript_whose_live_lane_holds_another_step_or_repo_lets_the_start_print(self):
        for step, repo in (("other-step", OWNER_REPO), (SLUG, "other/repo")):
            with self.subTest(step=step, repo=repo):
                fields = self.start("--repo", OWNER_REPO, "--transcript", self.carrier_transcript(step, repo))
                self.assertEqual(lane_brief_first_line(fields), LANE_BRIEF, "the printed start does not carry its own step")

    def test_an_unreadable_transcript_refuses_the_start_as_unknown(self):
        missing = os.path.join(self.work, "no-such-transcript.jsonl")
        run = self.run_helper(SLUG, TOPIC, GRANT, self.brief("Do the task.\n"), "--repo", OWNER_REPO,
                              "--transcript", missing)
        self.assert_refused(run, "lane-step-dup")
        self.assertIn("does not prove", run.stderr, "the refusal does not say the step is unproven: %s" % run.stderr)

    def test_a_readable_transcript_with_no_list_read_lets_a_free_steps_start_print(self):
        no_read = os.path.join(self.work, "no-read.jsonl")
        open(no_read, "w", encoding="utf-8").close()
        fields = self.start("--repo", OWNER_REPO, "--transcript", no_read)
        self.assertEqual(lane_brief_first_line(fields), LANE_BRIEF, "the printed start does not carry its own step")

    def test_the_repo_defaults_to_the_checkout_when_a_transcript_is_given(self):
        where = self.checkout()
        run = self.run_helper(SLUG, TOPIC, GRANT, self.brief("Do the task.\n"), "--transcript",
                              self.carrier_transcript(SLUG), cwd=where)
        self.assert_refused(run, "lane-step-dup")
        self.assertIn(CARRIER_ID, run.stderr, "the refusal names no started lane, so the repo was not read: %s" % run.stderr)

    def test_the_helper_source_holds_no_literal_copy_of_a_lane_constant(self):
        self.assertTrue(os.path.isfile(HELPER), "bin/lane-start is missing, so its source cannot be checked")
        with open(HELPER, encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=HELPER)
        copies = []
        for node in ast.walk(tree):
            text = str_value(node)
            if text is None:
                continue
            if text in (LANE_EFFORT_VALUE, LANE_MODEL_VALUE, LANE_BRIEF_VALUE) or text.startswith(TAG_PREFIXES):
                copies.append(text)
        self.assertEqual(copies, [], "bin/lane-start holds literal copies of lane constants: %r" % copies)

    def test_a_windows_wrapper_sits_beside_the_helper(self):
        self.assertTrue(os.path.isfile(WRAPPER), "bin/lane-start.cmd is missing")


class SharedConstants(unittest.TestCase):
    """The constants the helper and the guard read live in hooks/shared_names.py, once. Each case names one cause."""

    def shared_value(self, name):
        for bound, value in module_assigns(SHARED_NAMES):
            if bound == name:
                return str_value(value)
        return None

    def test_shared_names_defines_lane_effort_as_medium(self):
        self.assertEqual(self.shared_value("LANE_EFFORT"), LANE_EFFORT_VALUE,
                         "hooks/shared_names.py defines no LANE_EFFORT of medium, so the helper and the guard share none")

    def test_shared_names_defines_lane_model_as_sonnet(self):
        self.assertEqual(self.shared_value("LANE_MODEL"), LANE_MODEL_VALUE,
                         "hooks/shared_names.py defines no LANE_MODEL of sonnet, so the helper and the guard share none")

    def test_shared_names_defines_the_lane_brief_marker(self):
        self.assertEqual(self.shared_value("LANE_BRIEF_MARKER"), LANE_BRIEF_VALUE,
                         "hooks/shared_names.py defines no LANE_BRIEF_MARKER of Lane brief:")

    def test_shared_names_holds_the_lane_switch_text(self):
        with open(SHARED_NAMES, encoding="utf-8") as handle:
            source = handle.read()
        self.assertIn(LANE_SWITCH_TEXT.split("%")[0], source,
                      "hooks/shared_names.py holds no 'git switch -c lane/' text, so the prompt's switch line has no shared home")

    def test_the_mailbox_name_is_the_one_that_settings_give_every_session(self):
        with open(os.path.join(REPO, "settings.json"), encoding="utf-8") as handle:
            address = json.load(handle)["env"]["MAILBOX_REPO"]
        self.assertEqual("https://github.com/%s.git" % getattr(shared_names, "MAILBOX_SLUG", None), address,
                         "a lane start names another mailbox than the one the mail tool reads")
        with open(os.path.join(REPO, "hooks", "session_start.sh"), encoding="utf-8") as handle:
            self.assertIn("`%s`" % shared_names.MAILBOX_SLUG, handle.read(), "the start line for mail names another mailbox")

    def test_the_helper_takes_the_step_lease_name_from_shared_names(self):
        self.assertIn("step_lease_name", imported_from_shared_names(HELPER),
                      "bin/lane-start does not import step_lease_name from hooks/shared_names.py, so its lease line has no one home")

    def test_the_helper_passes_a_call_of_step_lease_name_to_the_lease_line(self):
        calls = [node for node in ast.walk(parsed_tree(HELPER))
                 if isinstance(node, ast.Call) and called_name(node) == "lane_lease_line"]
        self.assertEqual(len(calls), 1, "bin/lane-start has %d calls of lane_lease_line, want one" % len(calls))
        first = calls[0].args[0] if calls[0].args else None
        self.assertTrue(isinstance(first, ast.Call) and called_name(first) == "step_lease_name",
                        "the first argument of the lane_lease_line call in bin/lane-start is not a call of step_lease_name, "
                        "so the lease name is built a second way")

    def test_the_guard_holds_no_literal_lane_effort(self):
        literal = [name for name, value in module_assigns(GUARD_SOURCE)
                   if name == "LANE_EFFORT" and str_value(value) is not None]
        self.assertEqual(literal, [], "hooks/guard.py assigns its own literal LANE_EFFORT, not the one in shared_names")

    def test_the_guard_takes_lane_effort_from_shared_names(self):
        self.assertIn("LANE_EFFORT", imported_from_shared_names(GUARD_SOURCE),
                      "hooks/guard.py does not import LANE_EFFORT from shared_names, so lint/check_agent_models.py reads a copy")

    def test_the_guard_merge_holds_no_literal_brief_marker(self):
        literal = [name for name, value in module_assigns(GUARD_MERGE_SOURCE)
                   if name == "LANE_BRIEF_MARKER" and str_value(value) is not None]
        self.assertEqual(literal, [], "hooks/guard_merge.py assigns its own literal LANE_BRIEF_MARKER")

    def test_the_guard_merge_holds_no_literal_tag_prefix(self):
        literal = [name for name, value in module_assigns(GUARD_MERGE_SOURCE)
                   if str_value(value) in ("cs-step:", "cs-repo:")]
        self.assertEqual(literal, [], "hooks/guard_merge.py holds literal tag prefixes in %s, not the ones in shared_names"
                         % ", ".join(literal))


class HandoffPremise(unittest.TestCase):
    """Change 3: the handoff template tells a session that a lane-start premise names the helper, and carries no recipe."""

    def read(self, path):
        self.assertTrue(os.path.isfile(path), "%s is missing" % os.path.relpath(path, REPO))
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def test_the_handoff_premise_names_the_helper(self):
        lines = [line for line in self.read(HANDOFF_PROMPT).splitlines() if "bin/lane-start" in line]
        self.assertTrue(lines, "hooks/precompact_handoff_prompt.md names no bin/lane-start: a lane-start premise has no pointer")

    def test_the_handoff_prompt_carries_no_lane_start_recipe(self):
        recipes = [(unit, recipe_markers(unit)) for unit in units_of(self.read(HANDOFF_PROMPT)) if recipe_markers(unit)]
        self.assertEqual(recipes, [], "hooks/precompact_handoff_prompt.md carries a lane-start recipe: %r" % recipes[:1])


class ProjectOpsTemplates(unittest.TestCase):
    """Change 3: the project-ops templates carry no lane-start recipe. Each file is first read and checked for its anchor, so
    a template that moves cannot pass by reading nothing."""

    ANCHORS = {"operating-model.md": "Coordinator", "brief.md": "Lane brief:", "role-handoff.md": "handoff"}

    def test_each_template_is_read_and_holds_its_anchor(self):
        for name, anchor in sorted(self.ANCHORS.items()):
            path = os.path.join(TEMPLATES, name)
            self.assertTrue(os.path.isfile(path), "%s is missing" % os.path.relpath(path, REPO))
            with open(path, encoding="utf-8") as handle:
                self.assertIn(anchor, handle.read(), "%s no longer holds its anchor %r" % (name, anchor))

    def test_no_template_carries_a_lane_start_recipe(self):
        found = []
        for name in sorted(self.ANCHORS):
            with open(os.path.join(TEMPLATES, name), encoding="utf-8") as handle:
                for unit in units_of(handle.read()):
                    markers = recipe_markers(unit)
                    if markers:
                        found.append("%s: %s" % (name, "; ".join(markers)))
        self.assertEqual(found, [], "a project-ops template carries a lane-start recipe, to be a pointer to bin/lane-start: %r"
                         % found)


if __name__ == "__main__":
    unittest.main(verbosity=2)
