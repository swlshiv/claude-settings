#!/usr/bin/env python3
"""Cases for skills/project-ops/scripts/brief_from_step.py and templates/brief.md. Standard library only.

    python3 skills/project-ops/tests/test_brief_from_step.py

The tool fills the one brief template from a roadmap step file (roadmap/data/steps/<slug>.json on the `roadmap`
branch) and the rulings that name the step (roadmap/rulings/*.json, read through lint/ruled_store.py). Each case builds
a real git repo under this run's folder (lint/_test_temp.py) with the store helpers of lint/test_ruled_store.py, which
this file imports as `fixture`. BRIEF_FROM_STEP_UNDER_TEST overrides the module path, as a stub or mutant run needs.

The module loads inside each case, after the case asserts that the file exists. A checkout without the module fails
each case on that assert, never on an import error. The template cases read templates/brief.md and BRIEF_FIELDS
(hooks/shared_names.py, the one home of a brief's header fields), and need no brief module.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(1, os.path.join(SKILL, "..", "..", "lint"))
sys.path.append(os.path.join(SKILL, "..", "..", "hooks"))  # appended: a hook module never shadows a lint module
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import test_ruled_store as fixture  # noqa: E402  the store helpers, the one home (lint/test_ruled_store.py)
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import shared_names  # noqa: E402  the one home of a brief's header fields, BRIEF_FIELDS (hooks/shared_names.py)
import guard_agent_spawn  # noqa: E402  the one reader of agent frontmatter keys (hooks/guard_agent_spawn.py)
from test_scaffold import NEGATION, has_sentence, sentences  # noqa: E402  the one home of sentence splitting

MODULE = os.path.abspath(os.environ.get("BRIEF_FROM_STEP_UNDER_TEST")
                         or os.path.join(SKILL, "scripts", "brief_from_step.py"))
TEMPLATE = os.path.join(SKILL, "templates", "brief.md")  # the one template
PATH = re.compile(r"[\w./~-]+\.(?:py|md|json|sh|mjs|js|yml|yaml|html|txt|tmpl)\b")  # a file name in the text
RUN_FOLDER = None  # made in setUpModule

REF = "roadmap"
SLUG = "write-brief-tool"
TITLE = "Fill the lane brief from a step file"
WHY = "Hand-written briefs drop the owner's rulings, so lanes rebuild decided work."
SOURCE = "page item 412, Nov 13"
GRANT = 'Grant: "<exact words>" (owner, <time>) covers <act>'
GRANT_WHY = "Grant: opus for the lane, owner, 10:05 CST."  # a grant line a step's Why holds: a lane's brief prints it
FILES_MARKER = "<coordinator names the files>"
CHECK_MARKER = "<coordinator names the check that proves done>"
PARAPHRASE = "(paraphrase, no owner quote)"
FULL = 30  # the full-size store: one step with this many rulings
PASTED_LINES = 40  # a pasted file body in a step note: the brief never carries it
PATH_IN_NOTE = "skills/project-ops/scripts/brief_from_step.py"  # a path in a note: Files keeps it
# What a spawn already gets from hooks/agent_brief.py. The brief never restates these.
# Co-Authored-By comes only to the types that commit.
RESTATED = ["Standing rules for this agent", "Co-Authored-By", "git stash", "Never run git"]

Q_OPEN = "Coordinator ruling, 2026-11-08 07:16 CST: the brief is built from the step, never hand-written."
Q_CLOSED = "Owner: one brief template, filled by the tool and never a second copy."
Q_OTHER = "Owner: unrelated work waits for the drain."
Q_ID = "Owner: hold new work until tracking lands."
Q_ALIAS = "Owner: the restart plan governs the drain."
Q_UNNAMED = "Owner: a ruling that no step names."
PARA_TEXT = "Owner: keep the brief to one template."
Q_LONG = ('Yeah approved A, and the brief is "built from the step", its rulings quoted word for word, never retyped, '
          'so each quote stays exactly as the owner typed it.')
Q_DASH = 'Keep "one template" — the tool fills it, and nothing else writes a brief.'
AT_OPEN = "2026-11-08T07:16:00-06:00"
AT_CLOSED = "2026-11-09T09:30:00-06:00"
AT_OTHER = "2026-11-10T10:10:00-06:00"
AT_ID = "2026-11-11T11:11:00-06:00"
AT_ALIAS = "2026-11-12T12:12:00-06:00"
AT_UNNAMED = "2026-11-12T13:13:00-06:00"
AT_PARA = "2026-11-12T14:14:00-06:00"
AT_LONG = "2026-11-12T15:15:00-06:00"
AT_DASH = "2026-11-12T16:16:00-06:00"
SRC_OPEN = "owner chat, 07:16 CST Nov 8"
SRC_CLOSED = "PR 2015 body, Nov 9"
SRC_OTHER = "page item 9"
SRC_ID = "page item 10"
SRC_ALIAS = "page item 11"
SRC_UNNAMED = "page item 12"
SRC_PARA = "page item 13"
SRC_LONG = "page item 14"
SRC_DASH = "page item 15"
Q_R9 = "Owner: rule nine holds for every lane."
Q_R55 = "Owner: rule fifty-five holds for every lane."
Q_EXACT_ALIAS = "Owner: the exact alias governs the drain."
Q_ALIAS_CAP = "Owner: the capital alias governs the drain."
Q_ALIAS_LOW = "Owner: the lowercase alias governs the drain."
Q_RELAYED = "Owner words relayed by the coordinator: keep the drain small."
AT_RELAYED = "2026-11-12T17:17:00-06:00"
RELAYED = "relayed by lane bg-tail-loses-verdict, 11:51 CST Nov 13; not a direct owner quote"
UNREADABLE = "roadmap/rulings/unreadable-one.json"  # a ruling file that is not JSON
FORK = "roadmap-fork"  # a fork's record branch: the layout extras key names it, and its remote-tracking ref holds the steps
FORK_TRACKING = "refs/remotes/origin/" + FORK
DEFAULT_TRACKING = fixture.STORE_REF  # the remote-tracking ref of the default record branch, the store fixture's one home
STEP_PATH = "roadmap/data/steps/%s.json" % SLUG  # the step file of SLUG on a record branch
DECOY = "Decoy step on the default record branch"  # the title a brief for a fork never prints
DECOY_FORK = "Decoy step on the fork record branch"  # the title a brief with --ref never prints
MODEL_NAME = re.compile(r"sonnet|haiku|opus", re.I)
# The R9 ruling's own words and time, copied from roadmap/rulings/r9.json on origin/roadmap,
# so no test reads that branch.
R9_WORDS = ("passes round 1 is done", "fixed under a fix verifier waits for round 3", "15:44")
SPAWN_HEAD = "Agent spawn brief head"  # the heading of the block a lane copies into a spawn brief
PROVED = "proved at batch CI"  # the Done-check form for a check only batch CI can prove
DONE_TEXT = "run the brief suite and its lint"  # a step's done_check text
CI_ONLY_TEXT = "the full checks job on the batch branch"  # a step's done_check text when ci_only is true
MARKER_FORMS = ("Fix check", "Round 2 of 3", "Round 3 of 3", "Audit:")
GUARD = os.environ.get("GUARD_UNDER_TEST") or os.path.abspath(os.path.join(HERE, "..", "..", "..", "hooks", "guard.py"))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))  # the checkout; its agents/ folder holds one file per agent
AGENTS = os.path.join(REPO, "agents")
# The real decision record the guard reads for the role table and the round rows.
DECISION_RECORD = os.path.abspath(os.path.join(HERE, "..", "..", "..", "docs", "decisions", "agent-model-cap.md"))
# A task with no roadmap step: the typed words, and one distinct value for each flag that fills a part of the brief.
TASK_WORDS = "Make the toast stay until it is dismissed."
DONE_WORDS = "the toast case is green on the pull request run"
PUSH_BRANCH = "lane/toast-stays"
FINDING_WORDS = "the toast closes after one second"
PR_NUMBER = "4912"
HEAD_SHA = "0a1b2c3d4e5f"
FENCE_WORDS = "leave the toast colours as they are"
OLD_SHA = "f6e5d4c3b2a1"
CHECKOUT = "/srv/checkouts/toast-review"
NEVER_WRITE_ROLES = ("reviewer", "fix-verifier", "plan", "explore", "design-reviewer")
NOT_GIVEN = "brief: not given: "  # the one stderr line that names each part nobody gave
UNFILLED = ("<coordinator", "<topic-slug>")  # the markers a brief made with --task never prints
NO_FAILURE_ROLES = ("designer", "design-reviewer", "record-writer")  # they use no failure classes or test lines
TEST_LINES = "For test or merge changes"
# The --role flag (plan R2). Each role below prints a brief that the real guard passes on the model the printer names.
# The refuter is left out: its brief takes two files, so the role loops below cannot run it bare.
def printer_roles():
    """The roles the printer prints a brief for: its ROLE_AGENT keys, read each time a loop asks, so a role added there
    reaches every loop. A missing printer fails the case on this assert, never on an import error."""
    if not os.path.exists(MODULE):
        raise AssertionError("the brief module is missing: %s" % MODULE)
    return tuple(load_module().ROLE_AGENT)
# The refuter's two inputs, printed word for word (decision plan-refuter). Each carries a line the printer would change
# in a brief of its own: a Grant line, a placeholder, role tags, a heading, a Prior work line, a fence and an indent.
TASK_BRIEF = ("Grant: owner words, 10:00 CST\n"
              "Lane brief: {{slug}}. Topic: {{topic}}.\n"
              "[lane] tagged line of the task text\n"
              "[agent] second tagged line of the task text\n"
              "## Heading that is task text\n"
              "Prior work: #4378 (merged)\n"
              "```python\n"
              "print('fenced task text')\n"
              "```\n"
              "    indented task line\n"
              "\n"
              "last task line with `code`, \"quotes\" and an em dash — here\n")
PLAN_BRIEF = ("P1 [premise] the printer has no refuter path. Source: brief_from_step.py, the refuter branch. "
              "Checked 2026-12-11.\n"
              "Step: fill the refuter brief from two files.\n"
              "{{title}} stays as typed.\n")
# The blind designer form's sections (skills/design-explore/blind-brief.md). The printed designer brief has none of them.
BLIND_SECTIONS = ("Job", "Device", "House rules", "Deliver")
PRIOR = "#4373 (open)"  # the --prior-work text a build role's brief needs
PLAIN_FILE = "skills/project-ops/scripts/brief_from_step.py"
SUITE = "skills/project-ops/tests/test_brief_from_step.py"  # the suite `mutate_guard.py --tests-for` names for PLAIN_FILE


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


def load_module():
    spec = importlib.util.spec_from_file_location("brief_from_step", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cli(*args, cwd=None):
    return _nowindow.run([sys.executable, MODULE, *args], capture_output=True, text=True, env=fixture.ENV,
                         timeout=60, cwd=cwd)


def cli_under(config, *args):
    """The printer run with its pointer at `config`, so it reads the decision record that config holds, as the guard does."""
    env = dict(fixture.ENV, CLAUDE_CONFIG_DIR=config)
    return _nowindow.run([sys.executable, MODULE, *args], capture_output=True, text=True, env=env, timeout=60)


def role_args(repo, role, *extra):
    """The printer's arguments for one role's brief on step SLUG, with any extra flags."""
    return [SLUG, "--repo", repo, "--ref", REF, "--role", role] + list(extra)


def refuter_args(*extra):
    """The refuter's arguments on step SLUG, with any extra flags. No --repo or --ref: the refuter reads no step, and
    the printer refuses both (decision plan-refuter)."""
    return [SLUG, "--role", "refuter"] + list(extra)


def role_json(out, case):
    """The object a --json run printed. Anything else fails the case with its cause."""
    try:
        data = json.loads(out)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        case.fail("--json did not print a JSON object: %r" % out[:200])
    return data


def step_doc(**over):
    """A step file with the fields the tool reads. It has no files, done-check or failure-class field."""
    body = {"title": TITLE, "why": WHY, "source": SOURCE, "status": "ready", "phase": "next", "order": 1,
            "note": "Coordinator note: started from the roadmap page."}
    body.update(over)
    return body


def read_template():
    with open(TEMPLATE, encoding="utf-8") as f:
        return f.read()


def brief_fields(case):
    """The brief's header fields, BRIEF_FIELDS from hooks/shared_names.py: the one home, read and never copied here.
    A missing or non-tuple name fails the case with its cause."""
    fields = getattr(shared_names, "BRIEF_FIELDS", None)
    if not isinstance(fields, tuple):
        case.fail("hooks/shared_names.py has no BRIEF_FIELDS tuple, so the brief's header fields have no one home")
    return list(fields)


def section(text, heading):
    """The body of the `## <heading>` section of a brief, or None."""
    m = re.search(r"^## %s\n(.*?)(?=^## |\Z)" % re.escape(heading), text, re.M | re.S)
    return m.group(1) if m else None


def headings(text):
    """The `## ` headings of a brief or a template, in order."""
    return re.findall(r"^## (.+?)\s*$", text, re.M)


def has_premise_line(text):
    """True when a line of a brief is the premise form of decision premise-format: it names its Source: and its Checked."""
    return any("Source:" in line and "Checked" in line for line in text.splitlines())


def two_rulings():
    return {
        "open-one": fixture.entry("open-one", step=SLUG, quote=Q_OPEN, at=AT_OPEN, source=SRC_OPEN),
        "closed-one": fixture.entry("closed-one", step=SLUG, quote=Q_CLOSED, at=AT_CLOSED, source=SRC_CLOSED,
                                    status="closed"),
    }


def note_with_block():
    """A step note that names one path and pastes a 40-line file body in a code fence."""
    body = "\n".join("    value_%02d = compute(%d)" % (n, n) for n in range(PASTED_LINES))
    return "Coordinator note: edit %s only.\n\n```python\n%s\n```\n" % (PATH_IN_NOTE, body)


def unreadable_count(repo):
    """The ruling files in the store's folder that read_store does not return: the folder's list less the entries."""
    listed = fixture.git(repo, "ls-tree", "--name-only", "refs/heads/" + REF, "roadmap/rulings/")
    files = [name for name in listed.split("\n") if name.endswith(".json")]
    return len(files) - len(fixture.ruled_store.read_store(repo, REF)[0])


def spawn_block(out):
    """The lines after the `Agent spawn brief head` heading (plain, or with # marks), or None when there is none."""
    lines = out.splitlines()
    for index, line in enumerate(lines):
        if line.strip().lstrip("#").strip() == SPAWN_HEAD:
            return lines[index + 1:]
    return None


def is_marker_line(line):
    return any(line.startswith(form) for form in MARKER_FORMS)


def at_line_start(line, form):
    """True when a line opens with the marker form after any blanks, in any case: the text a line-start row reads."""
    return line.lstrip(" \t").lower().startswith(form.lower())


def spawn_brief(block, marker=None):
    """The text a lane copies into a spawn brief: `marker` on the first line, then the block's own lines without its
    marker-form listing. The listing is left out so the guard reads only the marker the lane chose."""
    kept = [line for line in block if line.strip() and line.strip() != "none" and not is_marker_line(line)]
    return "\n".join(([marker] if marker else []) + kept)


def guard_reason(config, prompt, model="sonnet", role="reviewer"):
    """The real guard's answer to one Agent spawn, as Claude Code reads it: "" for an allow, else the deny reason.
    An allow is empty stdout, or a reply with updatedInput and no permissionDecision: the spawn hook's fill of the
    call's model and effort (decision agent-model-cap). A deny or an ask carries permissionDecision and reads as its reason."""
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Agent", "cwd": config,
               "tool_input": {"subagent_type": role, "model": model, "prompt": prompt}}
    env = dict(fixture.ENV, CLAUDE_CONFIG_DIR=config)
    env.pop("CLAUDE_CODE_SUBAGENT_MODEL", None)  # the env pin lifts the refusal; the cases must not inherit it
    done = _nowindow.run([sys.executable, GUARD], input=json.dumps(payload), capture_output=True, text=True,
                         env=env, timeout=60)
    text = done.stdout.strip()
    if not text:
        return ""
    try:
        body = json.loads(text)["hookSpecificOutput"]
    except (ValueError, KeyError, TypeError):
        return "unreadable guard output: %s" % text[:200]
    if "updatedInput" in body and "permissionDecision" not in body:
        return ""
    return body.get("permissionDecisionReason") or body.get("permissionDecision") or "unreadable guard output"


def template_tail():
    """The template from its Failure classes heading to the end: the lines that name the process."""
    m = re.search(r"^## Failure classes", read_template(), re.M)
    return read_template()[m.start():] if m else ""


def tail_has(*patterns):
    """True when one sentence of the template's tail matches every pattern."""
    return has_sentence(sentences(template_tail()), *patterns)


class BriefCase(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="brief_from_step_", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.root, True)

    def make_repo(self, step=None, rulings=None, extra=None):
        """A repo whose `roadmap` branch holds the step file, the rulings and any extra {path: text} files."""
        repo = fixture.init_repo(os.path.join(self.root, "repo"))
        files = dict(extra or {})
        if step is not None:
            files["roadmap/data/steps/%s.json" % SLUG] = json.dumps(step, indent=2)
        files.update(fixture.ruling_files(rulings or {}))
        fixture.point_ref(repo, "refs/heads/" + REF, files, self.root)
        return repo

    def record_repo(self, record_branch, titles):
        """A repo whose layout extras name `record_branch` (None writes no key), with a step file titled titles[ref] on each
        full ref in `titles`: a remote-tracking ref a default read uses, or a local branch that a --ref names."""
        repo = fixture.RepoCase.make_repo(self, "record", record_branch=record_branch)  # the one writer of the extras key
        for ref, title in titles.items():
            fixture.point_ref(repo, ref, {STEP_PATH: json.dumps(step_doc(title=title), indent=2)}, self.root)
        return repo

    def store_state(self, repo):
        return fixture.ruled_store.read_store(repo, REF)[1]

    def build(self, repo, slug=SLUG):
        self.assertTrue(os.path.exists(MODULE), "the brief module is missing: %s" % MODULE)
        return load_module().build(slug, repo, REF)

    def role_run(self, repo, role, *extra):
        """The printer's run for one role on step SLUG. A role the printer does not take fails the case by name."""
        done = cli(*role_args(repo, role, *extra))
        self.assertNotIn("invalid choice", done.stderr, "the printer has no --role %s on this checkout" % role)
        return done

    def refuter_files(self):
        """The task brief and the plan as two files under this case's root: (task path, plan path)."""
        task = os.path.join(self.root, "task-brief.md")
        plan = os.path.join(self.root, "plan.md")
        with open(task, "w", encoding="utf-8") as handle:
            handle.write(TASK_BRIEF)
        with open(plan, "w", encoding="utf-8") as handle:
            handle.write(PLAN_BRIEF)
        return task, plan

    def assert_unknown(self, repo, state):
        """The brief still prints, and carries the unknown line for the store state."""
        self.assertEqual(self.store_state(repo), state, "control: the store does not read as %s" % state)
        out = self.build(repo)
        self.assertIn("Rulings: unknown (store %s)" % state, [line.strip() for line in out.splitlines()],
                      "a store that reads as %s is not reported as unknown" % state)
        self.assertIn(TITLE, out, "the brief did not print with the store %s" % state)
        self.assertNotIn("no rulings", out.lower(), "a store that reads as %s reads as no rulings" % state)


class RulingLines(BriefCase):

    def test_open_and_closed_rulings_for_the_step_show_quote_time_and_source(self):
        repo = self.make_repo(step=step_doc(), rulings={
            "open-one": fixture.entry("open-one", step=SLUG, quote=Q_OPEN, at=AT_OPEN, source=SRC_OPEN),
            "closed-one": fixture.entry("closed-one", step=SLUG, quote=Q_CLOSED, at=AT_CLOSED, source=SRC_CLOSED,
                                        status="closed"),
        })
        self.assertEqual(self.store_state(repo), "ok", "control: the store does not read as ok")
        out = self.build(repo)
        self.assertIn(Q_OPEN, out, "the open ruling's quote is missing or not verbatim")
        self.assertIn(AT_OPEN, out, "the open ruling's at time is missing")
        self.assertIn(SRC_OPEN, out, "the open ruling's source is missing")
        self.assertIn(Q_CLOSED, out, "the closed ruling for the step is dropped; a landed ruling still governs")
        self.assertIn(AT_CLOSED, out, "the closed ruling's at time is missing")
        self.assertIn(SRC_CLOSED, out, "the closed ruling's source is missing")

    def test_ruling_without_quote_is_marked_paraphrase(self):
        repo = self.make_repo(step=step_doc(), rulings={
            "paraphrase-one": fixture.entry("paraphrase-one", step=SLUG, quote=None, ruling=PARA_TEXT,
                                            at=AT_PARA, source=SRC_PARA),
        })
        out = self.build(repo)
        shown = [line for line in out.splitlines() if PARA_TEXT in line]
        self.assertTrue(shown, "the ruling without a quote is missing its text")
        self.assertTrue(any(PARAPHRASE in line for line in shown),
                        "the ruling without a quote is not marked %s on its line" % PARAPHRASE)
        self.assertNotIn('"%s"' % PARA_TEXT, out, "the paraphrase is in quotes, as if it were the owner's words")

    def test_ruling_for_another_step_is_left_out(self):
        repo = self.make_repo(step=step_doc(), rulings={
            "own-one": fixture.entry("own-one", step=SLUG, quote=Q_OPEN, at=AT_OPEN, source=SRC_OPEN),
            "other-one": fixture.entry("other-one", step="some-other-step", quote=Q_OTHER, at=AT_OTHER,
                                       source=SRC_OTHER),
        })
        out = self.build(repo)
        self.assertIn(Q_OPEN, out, "the step's own ruling is missing")
        self.assertNotIn(Q_OTHER, out, "a ruling for another step is shown")
        self.assertNotIn(AT_OTHER, out, "a ruling for another step is shown, by its at time")

    def test_ruling_named_in_note_by_id_or_alias_is_shown(self):
        repo = self.make_repo(step=step_doc(note="Governed by drain-first-hold and by R66."), rulings={
            "drain-first-hold": fixture.entry("drain-first-hold", step="other-step", quote=Q_ID, at=AT_ID,
                                              source=SRC_ID),
            "backlog-drain-plan": fixture.entry("backlog-drain-plan", step="other-step", aliases=["R66"],
                                                quote=Q_ALIAS, at=AT_ALIAS, source=SRC_ALIAS),
            "unnamed-one": fixture.entry("unnamed-one", step="other-step", quote=Q_UNNAMED, at=AT_UNNAMED,
                                         source=SRC_UNNAMED),
        })
        out = self.build(repo)
        self.assertIn(Q_ID, out, "the ruling the note names by id is missing")
        self.assertIn(Q_ALIAS, out, "the ruling the note names by alias R66 is missing")
        self.assertNotIn(Q_UNNAMED, out, "a ruling the note does not name is shown")

    def test_capital_ruling_id_in_note_prints_the_lowercase_entry(self):
        note = "Express under R55; see R9 here. Governed by drain-first-hold."
        repo = self.make_repo(step=step_doc(note=note), rulings={
            "drain-first-hold": fixture.entry("drain-first-hold", step="other-step", quote=Q_ID, at=AT_ID,
                                              source=SRC_ID),
            "r55": fixture.entry("r55", step="other-step", quote=Q_R55),
            "r9": fixture.entry("r9", step="other-step", quote=Q_R9),
        })
        self.assertEqual(self.store_state(repo), "ok", "control: the store does not read as ok")
        out = self.build(repo)
        self.assertIn(Q_ID, out, "control: an exact-case id named in the note does not print its ruling")
        missing = [quote for quote in (Q_R55, Q_R9) if quote not in out]
        self.assertEqual(missing, [], "a ruling id written in capitals in a note does not print its lowercase entry")

    def test_alias_written_in_another_case_than_the_stored_alias_matches(self):
        repo = self.make_repo(step=step_doc(note="Governed by R88, r66 and R77."), rulings={
            "exact-alias-plan": fixture.entry("exact-alias-plan", step="other-step", aliases=["R88"],
                                              quote=Q_EXACT_ALIAS),
            "backlog-drain-plan": fixture.entry("backlog-drain-plan", step="other-step", aliases=["R66"],
                                                quote=Q_ALIAS_CAP),
            "lower-alias-plan": fixture.entry("lower-alias-plan", step="other-step", aliases=["r77"],
                                              quote=Q_ALIAS_LOW),
        })
        self.assertEqual(self.store_state(repo), "ok", "control: the store does not read as ok")
        out = self.build(repo)
        self.assertIn(Q_EXACT_ALIAS, out, "control: an alias named in the note as stored does not print its ruling")
        missing = [quote for quote in (Q_ALIAS_CAP, Q_ALIAS_LOW) if quote not in out]
        self.assertEqual(missing, [], "an alias written in another case than its stored value is not matched")

    def test_id_inside_a_longer_id_or_word_is_not_shown(self):
        repo = self.make_repo(step=step_doc(note="Governed by R99, r9x and drain-first-hold."), rulings={
            "drain-first-hold": fixture.entry("drain-first-hold", step="other-step", quote=Q_ID, at=AT_ID,
                                              source=SRC_ID),
            "r9": fixture.entry("r9", step="other-step", quote=Q_R9),
        })
        self.assertEqual(self.store_state(repo), "ok", "control: the store does not read as ok")
        out = self.build(repo)
        self.assertIn(Q_ID, out, "control: an exact-case id named in the note does not print its ruling")
        self.assertNotIn(Q_R9, out, "the ruling r9 prints for a note that names only R99 and r9x, longer ids or words")

    def test_clean_pass_every_quote_is_a_verbatim_substring(self):
        repo = self.make_repo(step=step_doc(), rulings={
            "long-one": fixture.entry("long-one", step=SLUG, quote=Q_LONG, at=AT_LONG, source=SRC_LONG),
            "dash-one": fixture.entry("dash-one", step=SLUG, quote=Q_DASH, at=AT_DASH, source=SRC_DASH),
        })
        out = self.build(repo)
        for quote in (Q_LONG, Q_DASH):
            self.assertIn(quote, out, "a quote is not verbatim in the brief: %r" % quote[:40])

    def test_full_size_store_shows_every_ruling_for_the_step(self):
        quotes = {"ruling-%02d" % n: "Owner: rule %02d holds." % n for n in range(1, FULL + 1)}
        repo = self.make_repo(step=step_doc(), rulings={
            rid: fixture.entry(rid, step=SLUG, quote=quote, at=AT_OPEN, source=SRC_OPEN)
            for rid, quote in quotes.items()})
        out = self.build(repo)
        missing = [quote for quote in quotes.values() if quote not in out]
        self.assertEqual(missing, [], "%d of %d rulings for the step are missing" % (len(missing), FULL))


class StepFields(BriefCase):

    def test_step_fields_and_grant_line_fill_the_brief(self):
        repo = self.make_repo(step=step_doc(title=TITLE, why=WHY, source=SOURCE))
        out = self.build(repo)
        lines = out.splitlines()
        self.assertTrue(lines, "the brief is empty")
        self.assertEqual(lines[0], GRANT, "the first line is not the Grant line left for the coordinator")
        self.assertTrue(any(line.startswith("Lane brief: %s." % SLUG) for line in lines),
                        "no line reads 'Lane brief: %s.'" % SLUG)
        task = section(out, "Task")
        self.assertIsNotNone(task, "the brief has no ## Task section")
        self.assertIn(TITLE, task, "the step title is not in Task")
        self.assertIn(WHY, task, "the step's why is not in Task")
        self.assertIn(SOURCE, out, "the step's source is not in the brief")
        # the exact body line the lane writes, with this step's id (decision stalled-steps)
        for form in ("Step: %s done:" % SLUG, "Step: %s left" % SLUG):
            self.assertIn(form, out, "the lane brief does not print the line form %r" % form)

    def test_files_and_done_check_are_markers_the_tool_does_not_invent(self):
        step = step_doc()
        repo = self.make_repo(step=step)
        out = self.build(repo)
        self.assertIn(FILES_MARKER, out, "the files marker is missing")
        self.assertIn(CHECK_MARKER, out, "the done-check marker is missing")
        allowed = set(PATH.findall(read_template() + json.dumps(step)))
        invented = sorted(set(PATH.findall(out)) - allowed)
        self.assertEqual(invented, [], "the brief names a file that no input holds")

    def test_prior_work_placeholder_prints_and_the_tool_fills_no_search(self):
        out = self.build(self.make_repo(step=step_doc()))
        prior = [line.strip() for line in out.splitlines() if line.strip().startswith("Prior work:")]
        self.assertEqual(len(prior), 1, "the brief has %d Prior work lines, want one placeholder for the coordinator"
                         % len(prior))
        self.assertRegex(prior[0], r"^Prior work:\s*<[^>]+>$",
                         "the Prior work line is not a placeholder the coordinator fills: %r" % prior[0])

    def test_the_give_back_line_names_the_step_lease_as_step_lease_name_gives_it(self):
        """The helper is patched to a name the template cannot spell, so a template that keeps its own step-<slug>
        copy of the lease name fails here, by the assert, and a template that takes the helper's name passes."""
        marker = "lease-marker-" + SLUG
        with mock.patch.object(shared_names, "step_lease_name", lambda slug: "lease-marker-" + slug):
            out = self.build(self.make_repo(step=step_doc()))
        give_back = [line for line in out.splitlines() if "lease give back" in line]
        self.assertEqual(len(give_back), 1, "the lane brief has %d give-back lines, want one" % len(give_back))
        self.assertIn("lease give back " + marker, give_back[0],
                      "the give-back line does not name the step lease as step_lease_name gives it: %r" % give_back[0])


    def test_the_take_line_names_the_step_lease_and_topic_as_lane_lease_line_gives_it(self):
        """The helper is patched to a line the template cannot spell, so a template that writes its own take line, or none,
        fails here by the assert. A lane brief holds one take line, filled from the helper with the step's lease name and
        the brief's topic (decision lease: a lane takes its step lease with its topic)."""
        def marked(lease_name, topic):
            return "TAKE-MARKER " + lease_name + " topic " + topic
        with mock.patch.object(shared_names, "lane_lease_line", marked):
            out = self.build(self.make_repo(step=step_doc()))
        takes = [line for line in out.splitlines() if "TAKE-MARKER" in line]
        self.assertEqual(len(takes), 1, "the lane brief has %d take lines from lane_lease_line, want one" % len(takes))
        self.assertIn("TAKE-MARKER step-" + SLUG + " topic ", takes[0],
                      "the take line does not name the step lease and the brief's topic: %r" % takes[0])

    def test_a_lane_started_by_lane_start_takes_its_lease_once_across_its_prompt_and_its_brief(self):
        """bin/lane-start puts a take line in the start's prompt and puts the brief body in that same prompt, so the prompt
        alone holds every take line the lane reads. Counting the brief file again would count its body twice (decision lease)."""
        brief = self.build(self.make_repo(step=step_doc()))
        brief_path = os.path.join(self.root, "lane-brief.md")
        with open(brief_path, "w", encoding="utf-8") as handle:
            handle.write(brief)
        lane_start = os.path.join(REPO, "bin", "lane-start")
        done = subprocess.run([sys.executable, lane_start, SLUG, "brief-topic", "Grant: owner, 13:19 CST Nov 10, covers the lane",
                               brief_path, "--repo", "o/r"], capture_output=True, text=True, cwd=self.root)
        self.assertEqual(done.returncode, 0, "bin/lane-start refused the start: %s" % done.stderr.strip())
        prompt = json.loads(done.stdout)["prompt"]
        takes = prompt.count("lease take")
        self.assertEqual(takes, 1, "a lane started by bin/lane-start gets %d take lines in its prompt, want one" % takes)


class StoreStates(BriefCase):

    def test_absent_store_still_prints_and_says_unknown(self):
        self.assert_unknown(self.make_repo(step=step_doc()), "absent")

    def test_unreadable_store_still_prints_and_says_unknown(self):
        # git lists a folder named like a ruling file, but it is a tree, not a blob, so no ruling reads.
        repo = self.make_repo(step=step_doc(), extra={"roadmap/rulings/broken.json/inner.txt": "not a ruling"})
        self.assert_unknown(repo, "unreadable")

    def test_store_with_no_ruling_for_the_step_is_not_unknown(self):
        repo = self.make_repo(step=step_doc(), rulings={
            "elsewhere": fixture.entry("elsewhere", step="other-step", quote=Q_OTHER, at=AT_OTHER, source=SRC_OTHER),
        })
        self.assertEqual(self.store_state(repo), "ok", "control: the store does not read as ok")
        out = self.build(repo)
        self.assertIn(TITLE, out, "the brief did not print for a step with no rulings")
        self.assertNotIn("Rulings: unknown", out, "a readable store with no ruling for the step reads as unknown")


class Cli(BriefCase):

    def test_cli_prints_the_brief_for_a_known_slug(self):
        repo = self.make_repo(step=step_doc())
        self.assertTrue(os.path.exists(MODULE), "the brief module is missing: %s" % MODULE)
        done = cli(SLUG, "--repo", repo, "--ref", REF)
        self.assertEqual(done.returncode, 0, "a known slug did not exit 0: %s" % done.stderr.strip())
        self.assertIn(TITLE, done.stdout, "the CLI did not print the step's title")

    def test_unknown_slug_exits_1_and_names_the_slug(self):
        repo = self.make_repo(step=step_doc())
        self.assertTrue(os.path.exists(MODULE), "the brief module is missing: %s" % MODULE)
        done = cli("no-such-step", "--repo", repo, "--ref", REF)
        self.assertEqual(done.returncode, 1, "an unknown slug did not exit 1 (exit %d)" % done.returncode)
        self.assertIn("no-such-step", done.stdout + done.stderr, "the message does not name the unknown slug")

    def test_default_brief_names_no_line_count(self):
        # No --cap given: the Report cap section lists the labels and names no size.
        repo = self.make_repo(step=step_doc())
        self.assertTrue(os.path.exists(MODULE), "the brief module is missing: %s" % MODULE)
        done = cli(SLUG, "--repo", repo, "--ref", REF)
        self.assertEqual(done.returncode, 0, "a known slug did not exit 0: %s" % done.stderr.strip())
        report = section(done.stdout, "Report cap")
        self.assertTrue(report and "Done," in report, "the brief has no Report cap section with the label order")
        self.assertIsNone(re.search(r"\b\d+\s+lines?\b", report),
                          "the default brief names a line count in its Report cap: %s" % report.strip())

    def test_cap_names_its_line_count(self):
        repo = self.make_repo(step=step_doc())
        self.assertTrue(os.path.exists(MODULE), "the brief module is missing: %s" % MODULE)
        done = cli(SLUG, "--repo", repo, "--ref", REF, "--cap", "7")
        self.assertEqual(done.returncode, 0, "a known slug with --cap 7 did not exit 0: %s" % done.stderr.strip())
        report = section(done.stdout, "Report cap") or ""
        self.assertIn("7 lines", report, "--cap 7 does not name 7 lines in the Report cap section")

    def test_lane_role_prints_the_same_brief_as_no_role_flag(self):
        repo = self.make_repo(step=step_doc())
        default = cli(SLUG, "--repo", repo, "--ref", REF)
        self.assertEqual(default.returncode, 0,
                         "control: the brief with no --role did not exit 0: %s" % default.stderr.strip())
        lane = cli(*role_args(repo, "lane"))
        self.assertEqual(lane.returncode, 0,
                         "--role lane did not exit 0 (exit %d): %s" % (lane.returncode, lane.stderr.strip()))
        self.assertEqual(lane.stdout, default.stdout, "--role lane does not print the default brief, byte for byte")

    def test_refuter_role_prints_the_task_and_plan_word_for_word_and_nothing_else(self):
        # The refuter's brief is the task brief and the plan word for word, under two headings, one report-cap line and
        # the verdict instruction (decision plan-refuter). Nothing else from the step: no rulings, files or failure classes.
        repo = self.make_repo(step=step_doc(note=note_with_block()), rulings=two_rulings())
        fixture.git(repo, "update-ref", "refs/remotes/origin/roadmap", "refs/heads/roadmap")  # the printer's default ref
        task, plan = self.refuter_files()
        # The refuter reads no step, so the absence claims below need a step it could reach. From this repo the printer's
        # defaults print the step (control); the refuter run takes the same folder and no step flag.
        step = cli(SLUG, cwd=repo)
        self.assertIn(TITLE, step.stdout, "control: the printer's defaults from the repo do not print the step")
        done = cli(*refuter_args("--task-file", task, "--plan-file", plan), cwd=repo)
        self.assertNotIn("unrecognized", done.stderr, "the printer takes no --task-file flag on this checkout")
        self.assertEqual(done.returncode, 0, "--role refuter with both files did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        out, task_text, plan_text = done.stdout, TASK_BRIEF.strip("\n"), PLAN_BRIEF.strip("\n")
        # Control: each input prints word for word, the task first. Only then the absence claims below.
        self.assertIn(task_text, out, "the task brief is not printed word for word")
        self.assertIn(plan_text, out, "the plan is not printed word for word")
        self.assertLess(out.index(task_text), out.index(plan_text), "the plan prints before the task brief")
        for label, text in (("title", TITLE), ("why", WHY), ("ruling", Q_OPEN), ("note path", PATH_IN_NOTE),
                            ("pasted block", "value_00")):
            self.assertNotIn(text, out, "the refuter brief prints the step's %s" % label)
        step_headings = re.findall(r"(?im)^\W*(Files|Rulings|Failure classes|Done-check)\W*$", out)
        self.assertEqual(step_headings, [], "the refuter brief has a step section heading: %s" % step_headings)
        # Beside the two inputs: two headings, one report-cap line and the verdict instruction, four lines at most.
        rest = out.replace(task_text, "").replace(plan_text, "")
        lines = [line for line in rest.splitlines() if line.strip()]
        self.assertLessEqual(len(lines), 4, "the refuter brief has %d lines beside the two inputs, want at most 4: %r"
                             % (len(lines), lines))
        for verdict in ("holds", "revise", "refuted"):
            self.assertIn(verdict, rest.lower(), "the verdict instruction does not name %r" % verdict)
        self.assertIn("succinct", rest.lower(), "the refuter brief has no report-cap line")

    def test_refuter_with_a_missing_or_empty_file_fails_with_a_message_and_prints_no_partial_brief(self):
        # A file the brief cannot print, missing or with no text, exits 1 with its name on stderr and prints nothing
        # (the printer's module doc).
        task, plan = self.refuter_files()
        missing = os.path.join(self.root, "no-such-file.md")
        empty = os.path.join(self.root, "empty.md")
        with open(empty, "w", encoding="utf-8") as handle:
            handle.write("")
        control = cli(*refuter_args("--task-file", task, "--plan-file", plan))
        self.assertNotIn("unrecognized", control.stderr, "the printer takes no --task-file flag on this checkout")
        self.assertEqual(control.returncode, 0, "control: --role refuter with both files did not exit 0 (exit %d)"
                         % control.returncode)
        for label, args, bad in (("missing task", ("--task-file", missing, "--plan-file", plan), missing),
                                 ("empty task", ("--task-file", empty, "--plan-file", plan), empty),
                                 ("missing plan", ("--task-file", task, "--plan-file", missing), missing),
                                 ("empty plan", ("--task-file", task, "--plan-file", empty), empty)):
            with self.subTest(bad=label):
                done = cli(*refuter_args(*args))
                self.assertEqual(done.returncode, 1, "a refuter with a %s file did not exit 1 (exit %d): %s"
                                 % (label, done.returncode, done.stderr.strip()))
                self.assertEqual(done.stdout, "", "a refuter with a %s file printed a partial brief: %r"
                                 % (label, done.stdout[:200]))
                self.assertIn(os.path.basename(bad), done.stderr, "the message does not name the %s file" % label)

    def test_refuter_role_needs_no_slug_and_prints_the_same_brief_as_with_one(self):
        # The refuter reads no step, so the slug is not required. A slug given changes nothing (control).
        task, plan = self.refuter_files()
        control = cli(*refuter_args("--task-file", task, "--plan-file", plan))
        self.assertEqual(control.returncode, 0, "control: --role refuter with a slug did not exit 0 (exit %d): %s"
                         % (control.returncode, control.stderr.strip()))
        done = cli("--role", "refuter", "--task-file", task, "--plan-file", plan)
        self.assertEqual(done.returncode, 0, "--role refuter with no slug did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        self.assertIn(TASK_BRIEF.strip("\n"), done.stdout, "--role refuter with no slug does not print the task brief")
        self.assertEqual(done.stdout, control.stdout, "--role refuter with no slug prints a different brief from the slug run")

    def test_refuter_refuses_each_step_flag_with_exit_2_and_names_it(self):
        # The step flags fit no refuter run. The five the printer refused before are the control; --repo, --ref and
        # --topic are the new refusals. Each flag is given alone, so the message names that one flag.
        repo = self.make_repo(step=step_doc())
        task, plan = self.refuter_files()
        base = refuter_args("--task-file", task, "--plan-file", plan)
        for flag, *value in (("--files", PLAIN_FILE), ("--round", "2"), ("--prior-work", PRIOR),
                             ("--json",), ("--repo", repo), ("--ref", REF),
                             ("--topic", "brief printer")):
            with self.subTest(flag=flag):
                done = cli(*base, flag, *value)
                self.assertEqual(done.returncode, 2, "--role refuter with %s did not exit 2 (exit %d): %s"
                                 % (flag, done.returncode, done.stderr.strip()))
                self.assertIn(flag, done.stderr, "the refusal of --role refuter with %s does not name the flag: %s"
                              % (flag, done.stderr.strip()))
                self.assertEqual(done.stdout, "", "--role refuter with %s printed a brief: %r" % (flag, done.stdout[:200]))

    def test_designer_brief_is_the_non_blind_form_with_no_kind_line_or_blind_section(self):
        # A designer brief from the printer is the non-blind form. A blind designer brief is built from its own template
        # (decision blind-briefs-use-a-template), with a kind line and the Job, Device, House rules and Deliver sections.
        repo = self.make_repo(step=step_doc())
        done = self.role_run(repo, "designer", "--prior-work", PRIOR)
        self.assertEqual(done.returncode, 0, "control: --role designer with --prior-work did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        self.assertIsNotNone(section(done.stdout, "Task"), "control: the designer brief has no ## Task section")
        self.assertNotRegex(done.stdout, r"(?im)^\W*Designer kind:\s*blind\b",
                            "the designer brief carries the blind kind line")
        for name in BLIND_SECTIONS:
            self.assertIsNone(section(done.stdout, name), "the designer brief has the blind form's ## %s section" % name)

    def test_role_without_prior_work_exits_0_and_prints_no_prior_work_line(self):
        # An Agent call needs no Prior work line (owner, 15:02 CST Dec 21, 2026: own words first, then retire), so no
        # role's bare brief is refused, and none prints an unfilled line.
        repo = self.make_repo(step=step_doc())
        for role in printer_roles():
            with self.subTest(role=role):
                bare = self.role_run(repo, role)
                self.assertEqual(bare.returncode, 0, "the %s brief did not exit 0 with no --prior-work (exit %d): %s"
                                 % (role, bare.returncode, bare.stderr.strip()))
                prior = [line for line in bare.stdout.splitlines() if line.strip().startswith("Prior work:")]
                self.assertEqual(prior, [], "the %s brief prints a Prior work line" % role)

    def test_role_brief_that_orders_a_tree_discard_exits_3(self):
        # The printer still refuses what the guard's brief checks refuse: here a step whose Why orders a tree discard.
        repo = self.make_repo(step=step_doc(why="Then run `git reset --hard`."))
        done = self.role_run(repo, "builder")
        self.assertEqual(done.returncode, 3, "a discard order did not exit 3 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        self.assertIn("brief-destructive-git", done.stderr, "the refusal does not name its rule")
        self.assertEqual(done.stdout, "", "a refused brief was printed")
        # A typed task is judged the same way, with no step to read.
        typed = cli("--role", "builder", "--task", "Then run `git reset --hard`.", cwd=repo)
        self.assertEqual(typed.returncode, 3, "a typed discard order did not exit 3 (exit %d): %s"
                         % (typed.returncode, typed.stderr.strip()))
        self.assertIn("brief-destructive-git", typed.stderr, "the refusal of the typed task does not name its rule")
        self.assertEqual(typed.stdout, "", "a refused typed brief was printed")

    def test_build_role_with_prior_work_fills_the_prior_work_line(self):
        repo = self.make_repo(step=step_doc())
        done = cli(*role_args(repo, "builder", "--prior-work", PRIOR))
        self.assertEqual(done.returncode, 0, "a builder brief with --prior-work did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        lines = [line.strip() for line in done.stdout.splitlines()]
        self.assertIn("Prior work: %s" % PRIOR, lines, "--prior-work does not fill the Prior work line")

    def test_round_two_builder_brief_opens_with_its_round_marker(self):
        repo = self.make_repo(step=step_doc())
        done = cli(*role_args(repo, "builder", "--prior-work", PRIOR, "--round", "2"))
        self.assertEqual(done.returncode, 0, "--round 2 did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        first = done.stdout.splitlines()[0] if done.stdout.strip() else ""
        self.assertEqual(first, "Round 2 of 3", "the try 2 builder brief does not open with its round marker")

    def test_lane_refusal_of_round_names_the_round_flag_once(self):
        # The lane takes no --round. The refusal is exit 2 (control), and it names --round one time, not two.
        repo = self.make_repo(step=step_doc())
        done = cli(*role_args(repo, "lane", "--round", "2"))
        self.assertEqual(done.returncode, 2, "--role lane --round 2 did not exit 2 (exit %d)" % done.returncode)
        named = done.stderr.count("--round")
        self.assertEqual(named, 1, "the refusal names --round %d times, not once: %s" % (named, done.stderr.strip()))
        step = (SLUG, "--repo", repo, "--ref", REF)
        typed = ("--task", TASK_WORDS)
        cases = [("no --task", flag, (*step, "--role", role, flag, value)) for flag, value, role in (
            ("--done", DONE_WORDS, "builder"), ("--push", PUSH_BRANCH, "builder"),
            ("--finding", FINDING_WORDS, "fix-verifier"), ("--fences", FENCE_WORDS, "builder"),
            ("--pr", PR_NUMBER, "reviewer"), ("--head", HEAD_SHA, "reviewer"), ("--old-sha", OLD_SHA, "test-author"),
            ("--checkout", CHECKOUT, "reviewer"))]
        cases += [("wrong role", flag, (*typed, "--role", role, flag, value)) for flag, value, role in (
            ("--done", DONE_WORDS, "explore"), ("--finding", FINDING_WORDS, "builder"),
            ("--fences", FENCE_WORDS, "reviewer"), ("--old-sha", OLD_SHA, "builder"), ("--pr", PR_NUMBER, "builder"),
            ("--head", HEAD_SHA, "builder"), ("--screens", "home", "builder"),
            ("--checkout", CHECKOUT, "builder"))]
        cases += [("blank value", flag, (*typed, "--role", "builder", flag, "  ")) for flag in ("--done", "--push")]
        cases += [("blank value", "--checkout", (*typed, "--role", "reviewer", "--checkout", "  "))]
        cases += [("blank value", "--task", ("--task", " ", "--role", "builder")),
                  ("--repo with no slug", "--repo", (*typed, "--role", "builder", "--repo", repo))]
        for why, flag, args in cases:
            with self.subTest(why=why, flag=flag):
                refusal = cli(*args, cwd=repo)
                self.assertEqual(refusal.returncode, 2, "%s %s did not exit 2 (exit %d): %s"
                                 % (why, flag, refusal.returncode, refusal.stderr.strip()))
                self.assertNotIn("unrecognized", refusal.stderr, "the printer does not take %s" % flag)
                self.assertIn(flag, refusal.stderr, "the refusal (%s) does not name %s" % (why, flag))
                self.assertEqual(refusal.stdout, "", "%s %s printed a brief" % (why, flag))

    def test_plan_role_prints_the_premise_form_and_exits_0(self):
        # A plan's brief prints the premise form of decision premise-format: a line with its Source: and its Checked.
        repo = self.make_repo(step=step_doc())
        done = cli(*role_args(repo, "plan", "--prior-work", PRIOR))
        self.assertEqual(done.returncode, 0, "--role plan did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        self.assertTrue(has_premise_line(done.stdout), "the plan brief prints no premise-form line with Source: and Checked")

    def test_json_names_the_agent_type_model_and_effort_of_the_role(self):
        repo = self.make_repo(step=step_doc())
        done = cli(*role_args(repo, "builder", "--prior-work", PRIOR, "--json"))
        self.assertEqual(done.returncode, 0, "--json did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        data = role_json(done.stdout, self)
        self.assertEqual(data.get("subagent_type"), "builder", "--json does not name the agent type")
        self.assertRegex(str(data.get("model")), MODEL_NAME, "--json names no model from the round table")
        self.assertTrue(data.get("effort"), "--json names no effort from the round table")
        # The form a Workflow agent() call passes, for a task with no step.
        typed = cli("--role", "builder", "--task", TASK_WORDS, "--json", cwd=repo)
        self.assertEqual(typed.returncode, 0, "--task --json with no step did not exit 0 (exit %d): %s"
                         % (typed.returncode, typed.stderr.strip()))
        data = role_json(typed.stdout, self)
        self.assertIn(TASK_WORDS, str(data.get("prompt")), "--json prompt does not hold the typed task")
        self.assertEqual(data.get("subagent_type"), "builder", "--json for a typed task does not name the agent type")
        self.assertRegex(str(data.get("model")), MODEL_NAME, "--json for a typed task names no model")
        self.assertTrue(data.get("effort"), "--json for a typed task names no effort")


class TaskBriefs(BriefCase):
    """A brief for a task with no roadmap step (--task), and the parts its flags fill."""

    def typed(self, role, *extra, task=TASK_WORDS):
        """The printer's run for one role on a typed task, with no SLUG, from a repo that holds no step."""
        done = cli("--role", role, "--task", task, *extra, cwd=self.repo)
        self.assertEqual(done.returncode, 0, "--role %s --task with no step printed no brief (exit %d): %s"
                         % (role, done.returncode, done.stderr.strip()))
        return done

    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()

    def not_given(self, done):
        """The parts the one `brief: not given:` stderr line names, or "" with no such line."""
        lines = [line for line in done.stderr.splitlines() if line.startswith(NOT_GIVEN)]
        self.assertLessEqual(len(lines), 1, "the parts not given are named on %d lines, not one" % len(lines))
        return lines[0][len(NOT_GIVEN):] if lines else ""

    def test_each_role_takes_a_typed_task_with_no_step(self):
        for role in printer_roles():
            with self.subTest(role=role):
                done = self.typed(role)
                self.assertIn(TASK_WORDS, section(done.stdout, "Task") or "",
                              "the %s brief's Task does not hold the typed task" % role)
                rulings = section(done.stdout, "Rulings") or ""
                self.assertRegex(rulings, r"(?i)\bno step\b",
                                 "the %s brief's Rulings does not say that no step was named" % role)
                self.assertNotIn("no rulings", rulings.lower(), "a task with no step reads as no rulings")
                self.assertNotIn("in the store", rulings, "a task with no step reads as a store that was searched")
                lines = [line.strip() for line in (section(done.stdout, "Task") or "").splitlines()]
                named = [part.strip() for part in self.not_given(done).split(",")]
                writes = role not in NEVER_WRITE_ROLES
                self.assertEqual("Push to: none" in lines, not writes,
                                 "the %s brief's `Push to: none` line is wrong for a role that %s"
                                 % (role, "writes" if writes else "never writes"))
                self.assertEqual("push" in named, writes, "the %s brief is wrong on whether push is not given" % role)
                for marker in UNFILLED:
                    self.assertNotIn(marker, done.stdout, "the %s brief prints the unfilled marker %s" % (role, marker))

    def test_parts_nobody_gave_are_named_on_one_stderr_line(self):
        needed = {"builder": (r"files", r"done", r"push", r"fences"),
                  "test-author": (r"files", r"done", r"push", r"fences", r"old.?sha|base commit"),
                  "reviewer": (r"\bPR\b|pull request|head",), "fix-verifier": (r"finding",)}
        for role, parts in needed.items():
            with self.subTest(role=role):
                named = self.not_given(self.typed(role))
                for part in parts:
                    self.assertRegex(named, "(?i)%s" % part, "the %s brief does not name a part nobody gave" % role)

        lists = {"designer": {"files", "done-check", "push", "fences"},
                 "record-writer": {"files", "done-check", "push", "fences"},
                 "design-reviewer": {"files", "done-check", "screens", "mockup", "blind list"},
                 "plan": {"files", "done-check"}, "explore": {"files"}}
        for role, parts in lists.items():
            with self.subTest(listed=role):
                named = {part.strip() for part in self.not_given(self.typed(role)).split(",")}
                self.assertEqual(named, parts, "the %s brief's not-given list is wrong" % role)
        # A Workflow agent() call passes --json, and it needs the Prior work line that no hook adds.
        self.assertIn("prior work", self.not_given(self.typed("builder", "--json")),
                      "a --json brief with no --prior-work does not name prior work")
        self.assertNotIn("prior work", self.not_given(self.typed("builder", "--json", "--prior-work", PRIOR)),
                         "a given prior work is named as not given")

    def test_each_given_part_lands_in_its_place(self):
        done = self.typed("builder", "--files", PLAIN_FILE, "--done", DONE_WORDS, "--push", PUSH_BRANCH,
                          "--prior-work", PRIOR, "--round", "2")
        self.assertEqual(done.stdout.splitlines()[0], "Round 2 of 3", "--round does not open the typed brief")
        self.assertIn(PLAIN_FILE, section(done.stdout, "Files") or "", "--files is not under Files")
        self.assertIn(DONE_WORDS, section(done.stdout, "Done-check") or "", "--done is not under Done-check")
        lines = [line.strip() for line in (section(done.stdout, "Task") or "").splitlines()]
        self.assertIn("Push to: %s" % PUSH_BRANCH, lines, "--push does not fill the Push to line")
        self.assertIn("Prior work: %s" % PRIOR, lines, "--prior-work does not fill the Prior work line")
        named = self.not_given(done)
        self.assertNotRegex(named, r"(?i)\bfiles\b|\bpush\b|done.?check", "a part that was given is named as not given")
        none = self.typed("builder", "--push", "none")
        self.assertIn("Push to: none", section(none.stdout, "Task") or "", "--push none does not say none")
        self.assertNotRegex(self.not_given(none), r"(?i)\bpush\b", "--push none is named as not given")

        for role, extra in (("builder", ()), ("test-author", ("--old-sha", OLD_SHA))):
            with self.subTest(fenced=role):
                fenced = self.typed(role, "--fences", FENCE_WORDS, *extra)
                task = section(fenced.stdout, "Task") or ""
                self.assertRegex(task, r"(?m)^Fences:.*%s" % re.escape(FENCE_WORDS),
                                 "--fences does not fill the %s brief's Fences line" % role)
                self.assertNotRegex(self.not_given(fenced), r"(?i)fences", "given fences are named as not given")
                if extra:
                    self.assertIn(OLD_SHA, task, "--old-sha is not in the %s brief's Task" % role)
                    self.assertNotRegex(self.not_given(fenced), r"(?i)old.?sha|base commit",
                                        "a given old sha is named as not given")

    def test_pr_head_and_finding_reach_the_review_briefs(self):
        for role, extra in (("reviewer", ()), ("fix-verifier", ("--finding", FINDING_WORDS))):
            with self.subTest(role=role):
                done = self.typed(role, "--pr", PR_NUMBER, "--head", HEAD_SHA, *extra)
                task = section(done.stdout, "Task") or ""
                self.assertIn(PR_NUMBER, task, "--pr is not in the %s brief's Task" % role)
                self.assertIn(HEAD_SHA, task, "--head is not in the %s brief's Task" % role)
                if extra:
                    self.assertIn("Finding: %s" % FINDING_WORDS, done.stdout.splitlines(),
                                  "--finding does not fill the finding line")
                self.assertRegex(self.not_given(done), r"(?i)checkout",
                                 "the %s brief does not name the checkout nobody gave" % role)
                placed = self.typed(role, "--checkout", CHECKOUT, *extra)
                self.assertIn(CHECKOUT, section(placed.stdout, "Task") or "",
                              "--checkout is not in the %s brief's Task" % role)
                self.assertNotRegex(self.not_given(placed), r"(?i)checkout", "a given checkout is named as not given")
        for flag, value, other in (("--pr", PR_NUMBER, "head"), ("--head", HEAD_SHA, "pr")):
            with self.subTest(only=flag):
                named = [part.strip() for part in self.not_given(self.typed("reviewer", flag, value)).split(",")]
                self.assertIn(other, named, "a reviewer brief with only %s does not name %s" % (flag, other))
                self.assertNotIn(flag[2:], named, "the given %s is named as not given" % flag)

    def test_the_pull_requests_step_lines_reach_its_reviewer_brief(self):
        """The reviewer compares each `Step:` line of the body with the step (decision stalled-steps), so the brief of a `PR:` line holds them."""
        module = load_module()
        import ci_wake  # the one home of a gh read, on the path once the module is loaded
        lines = ["Step: toast-stays done: the toast case is green", "Step: toast-colour left session: the dark theme"]
        body = "Why this change.\r\n\r\n%s\r\n\r\n```\r\nStep: fenced done: an example\r\n```\r\n%s" % tuple(lines)
        for case, pr_body, want in (("two lines", body, lines), ("no body", None, [])):
            pull = {"head": {"ref": "lane/toast-stays"}, "body": pr_body}
            with self.subTest(case=case), mock.patch.object(ci_wake, "gh_json", lambda args, *a, **k: [] if any(x.endswith("/files") for x in args) else pull):
                added, errors = module.start_fill("PR: %s" % PR_NUMBER, "reviewer", None, "o/r")
                self.assertEqual(errors, [], "control: the pull request was not read: %s" % errors)
                self.assertIn("Head branch: lane/toast-stays", added, "control: the brief holds no pull request part: %s" % added)
                got = [line[line.index("Step: "):] for line in added.splitlines() if "Step: " in line and ("fenced" in line or any(x in line for x in lines))]
                self.assertEqual(got, want, "the reviewer brief does not hold the body's `Step:` lines: %s" % added)

    def test_design_reviewer_has_a_labelled_slot_for_each_screen_input(self):
        values = {"screens": "settings-and-home", "mockup": "docs/design/step-9/toast.html",
                  "blind": "notes/round1-list.txt"}
        done = self.typed("design-reviewer", *[a for flag, value in values.items() for a in ("--" + flag, value)])
        for label, value in values.items():
            self.assertRegex(done.stdout, r"(?i)\b%s[^\n:]*:\s*(?:[-*]\s*)?%s" % (label, re.escape(value)),
                             "the design-reviewer brief has no slot labelled %s that holds its value" % label)
        repo = fixture.init_repo(os.path.join(self.root, "stepped"))
        fixture.point_ref(repo, "refs/heads/" + REF, {STEP_PATH: json.dumps(step_doc())}, self.root)
        stepped = cli(*role_args(repo, "design-reviewer", *[a for flag, value in values.items()
                                                            for a in ("--" + flag, value)]))
        self.assertEqual(stepped.returncode, 0, "a step's design-reviewer brief with its slots did not exit 0: %s"
                         % stepped.stderr.strip())
        for label, value in values.items():
            self.assertRegex(stepped.stdout, r"(?i)\b%s[^\n:]*:\s*(?:[-*]\s*)?%s" % (label, re.escape(value)),
                             "the step's design-reviewer brief has no slot labelled %s that holds its value" % label)

    def test_typed_task_replaces_the_step_title_and_why_and_keeps_its_rulings(self):
        repo = self.make_repo(step=step_doc(), rulings=two_rulings())
        for role in ("builder", "reviewer"):
            with self.subTest(role=role):
                done = cli(*role_args(repo, role, "--task", TASK_WORDS))
                self.assertEqual(done.returncode, 0, "--role %s SLUG --task printed no brief (exit %d): %s"
                                 % (role, done.returncode, done.stderr.strip()))
                task = section(done.stdout, "Task") or ""
                self.assertIn(TASK_WORDS, task, "the typed task is not the %s brief's task" % role)
                self.assertNotIn(TITLE, task, "the step's title stays beside the typed task")
                self.assertNotIn(WHY, task, "the step's why stays beside the typed task")
                self.assertIn(Q_OPEN, section(done.stdout, "Rulings") or "",
                              "the step's ruling is lost when the task is typed")

    def test_step_briefs_without_task_keep_their_markers_and_name_nothing(self):
        repo = self.make_repo(step=step_doc())
        for role in printer_roles():
            with self.subTest(role=role):
                done = self.role_run(repo, role)
                self.assertEqual(done.returncode, 0, "--role %s did not exit 0: %s" % (role, done.stderr.strip()))
                self.assertIn(FILES_MARKER, done.stdout, "the %s step brief lost its files marker" % role)
                self.assertIn("Push to: <coordinator", done.stdout, "the %s step brief lost its Push to marker" % role)
                if role != "explore":
                    self.assertIn("Fences: <coordinator", done.stdout, "the %s step brief lost its Fences line" % role)
                    self.assertIn(CHECK_MARKER, done.stdout, "the %s step brief lost its check marker" % role)
                self.assertNotIn(NOT_GIVEN, done.stderr, "a step brief with no --task names parts not given")


class RecordBranch(BriefCase):
    """The default record branch: a brief with no --ref reads the branch the record-branch key names (lint/layout.py), and a
    key that names no branch exits 1 with the reason. --ref still names the ref it is given."""

    def test_default_read_follows_a_fork_record_branch_key(self):
        import layout  # noqa: E402  lint/layout.py, the one reader of the record-branch key
        repo = self.record_repo(FORK, {DEFAULT_TRACKING: DECOY, FORK_TRACKING: TITLE})
        self.assertEqual(layout.record_branch(repo), FORK, "scope: the extras file does not name the fork")
        self.assertEqual(fixture.git(repo, "cat-file", "-t", FORK_TRACKING + ":" + STEP_PATH), "blob",
                         "scope: the fork's ref holds no step file")
        done = cli(SLUG, "--repo", repo)
        self.assertEqual(done.returncode, 0, "a brief with no --ref on a fork record branch did not exit 0: %s"
                         % done.stderr.strip())
        self.assertIn(TITLE, done.stdout, "a brief with no --ref read the default record branch, not the fork's")

    def test_default_read_follows_the_fork_key_with_repo_in_a_subfolder(self):
        repo = self.record_repo(FORK, {DEFAULT_TRACKING: DECOY, FORK_TRACKING: TITLE})
        sub = os.path.join(repo, "sub")
        os.makedirs(sub)
        self.assertFalse(os.path.exists(os.path.join(sub, ".git")), "scope: the subfolder holds a .git entry")
        done = cli(SLUG, "--repo", sub)
        self.assertEqual(done.returncode, 0, "a brief with --repo in a subfolder of a fork did not exit 0: %s"
                         % done.stderr.strip())
        self.assertIn(TITLE, done.stdout, "a brief with --repo in a subfolder read the default record branch, not the fork's")

    def test_a_record_branch_key_that_is_no_branch_name_exits_1_with_the_reason(self):
        repo = self.record_repo("roadmap fork", {DEFAULT_TRACKING: TITLE})
        self.assertEqual(fixture.git(repo, "cat-file", "-t", DEFAULT_TRACKING + ":" + STEP_PATH), "blob",
                         "control: the default ref holds the step, so a read that ignores the key succeeds")
        done = cli(SLUG, "--repo", repo)
        self.assertEqual(done.returncode, 1, "a record-branch key that is no branch name did not exit 1 (exit %d)"
                         % done.returncode)
        self.assertIn("the record branch cannot be read", done.stderr,
                      "the message does not name the unreadable record branch: %s" % done.stderr.strip())

    def test_ref_flag_still_wins_over_a_fork_record_branch_key(self):
        repo = self.record_repo(FORK, {"refs/heads/" + REF: TITLE, DEFAULT_TRACKING: DECOY, FORK_TRACKING: DECOY_FORK})
        done = cli(SLUG, "--repo", repo, "--ref", REF)
        self.assertEqual(done.returncode, 0, "a brief with --ref %s did not exit 0: %s" % (REF, done.stderr.strip()))
        self.assertIn(TITLE, done.stdout, "--ref %s did not name its own ref" % REF)


class FixedLayout(BriefCase):

    def test_section_headings_are_the_fixed_list_in_order_for_any_step(self):
        fields = brief_fields(self)
        cases = [
            ("bare", step_doc(), None),
            ("pasted-note", step_doc(note=note_with_block()), None),
            ("with-rulings", step_doc(title="A longer title, " * 3, why=WHY * 2), two_rulings()),
        ]
        for label, step, rulings in cases:
            out = self.build(self.make_repo(step=step, rulings=rulings))
            self.assertEqual(headings(out), fields,
                             "the brief's headings are not BRIEF_FIELDS in order, for step %s" % label)

    def test_files_holds_the_path_and_no_pasted_block_reaches_the_output(self):
        out = self.build(self.make_repo(step=step_doc(note=note_with_block())))
        files = section(out, "Files")
        self.assertIsNotNone(files, "the brief has no ## Files section")
        self.assertIn(PATH_IN_NOTE, files, "the path the note names is not in Files")
        self.assertNotIn("```", out, "a code fence from the step note reaches the output")
        leaked = [n for n in range(PASTED_LINES) if "value_%02d" % n in out]
        self.assertEqual(leaked, [], "%d of %d lines of the pasted block reach the output"
                         % (len(leaked), PASTED_LINES))

    def test_output_restates_nothing_the_agent_already_loads(self):
        out = self.build(self.make_repo(step=step_doc(), rulings=two_rulings()))
        for phrase in RESTATED:
            self.assertNotIn(phrase, out, "the brief restates %r, which the agent already loads" % phrase)

    def test_each_role_brief_has_its_headings_in_brief_fields_order(self):
        fields = brief_fields(self)
        repo = self.make_repo(step=step_doc())
        for role in printer_roles():
            if role == "explore":
                continue  # explore's brief has no Done-check: its headings are checked below the loop
            with self.subTest(role=role):
                done = self.role_run(repo, role, "--prior-work", PRIOR)
                self.assertEqual(done.returncode, 0, "--role %s did not exit 0 (exit %d): %s"
                                 % (role, done.returncode, done.stderr.strip()))
                got = headings(done.stdout)
                self.assertEqual([name for name in fields if name in got], got,
                                 "the %s brief's headings are not BRIEF_FIELDS in order: %s" % (role, got))
                self.assertIn("Done-check", got, "the %s brief has no ## Done-check section" % role)
                unused = role in NO_FAILURE_ROLES  # the other roles are the control: they keep both
                self.assertEqual("Failure classes" not in got, unused,
                                 "the %s brief's ## Failure classes section is wrongly %s"
                                 % (role, "printed" if unused else "dropped"))
                self.assertEqual(TEST_LINES not in done.stdout, unused,
                                 "the %s brief's test lines are wrongly %s" % (role, "printed" if unused else "dropped"))
        # Explore's brief has no Done-check section, so its headings are checked here, apart from the loop above.
        explore = cli(*role_args(repo, "explore"))
        self.assertEqual(explore.returncode, 0, "--role explore did not exit 0 (exit %d): %s"
                         % (explore.returncode, explore.stderr.strip()))
        got = headings(explore.stdout)
        for name in ("Task", "Files", "Rulings", "Report cap"):
            self.assertIn(name, got, "the explore brief has no ## %s section" % name)
        self.assertEqual(got, ["Task", "Files", "Rulings", "Report cap"],
                         "the explore brief's headings are not exactly Task, Files, Rulings and Report cap: %s" % got)

    def test_files_flag_puts_the_path_under_the_files_heading(self):
        repo = self.make_repo(step=step_doc())
        done = cli(*role_args(repo, "builder", "--prior-work", PRIOR, "--files", PLAIN_FILE))
        self.assertEqual(done.returncode, 0, "--files did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        files = section(done.stdout, "Files")
        self.assertIsNotNone(files, "the brief has no ## Files section")
        self.assertIn(PLAIN_FILE, files, "--files %s is not under the Files heading" % PLAIN_FILE)

    def test_role_brief_drops_the_lane_grant_line_that_the_step_why_holds(self):
        # The lane's brief prints the grant line from the step's Why (control). No other role's brief prints it.
        repo = self.make_repo(step=step_doc(why=WHY + "\n" + GRANT_WHY))
        lane = cli(*role_args(repo, "lane"))
        self.assertEqual(lane.returncode, 0, "control: the lane brief did not exit 0 (exit %d)" % lane.returncode)
        self.assertIn(GRANT_WHY, lane.stdout, "control: the lane brief does not print the grant line from Why")
        for role in printer_roles():
            with self.subTest(role=role):
                done = self.role_run(repo, role, "--prior-work", PRIOR)
                self.assertEqual(done.returncode, 0, "--role %s did not exit 0 (exit %d): %s"
                                 % (role, done.returncode, done.stderr.strip()))
                self.assertNotIn(GRANT_WHY, done.stdout,
                                 "the %s brief prints the lane's grant line from the step's Why" % role)

    def test_agent_report_cap_names_no_triage_coordinator_or_port_line(self):
        # The lane's Report cap names triage, the coordinator and the port line (control). No agent role's Report cap does.
        repo = self.make_repo(step=step_doc())
        lane = cli(*role_args(repo, "lane"))
        self.assertEqual(lane.returncode, 0, "control: the lane brief did not exit 0 (exit %d)" % lane.returncode)
        lane_report = section(lane.stdout, "Report cap") or ""
        self.assertIn("Port to other repos", lane_report, "control: the lane's Report cap does not name the port line")
        for role in printer_roles():
            with self.subTest(role=role):
                done = self.role_run(repo, role, "--prior-work", PRIOR)
                self.assertEqual(done.returncode, 0, "--role %s did not exit 0 (exit %d): %s"
                                 % (role, done.returncode, done.stderr.strip()))
                report = section(done.stdout, "Report cap")
                self.assertIsNotNone(report, "the %s brief has no ## Report cap section" % role)
                for lane_text in ("triage", "coordinator", "Port to other repos"):
                    self.assertNotIn(lane_text, report,
                                     "the %s brief's Report cap names %r, a lane line" % (role, lane_text))

    def test_plan_premise_line_prints_only_in_the_plan_brief(self):
        # The plan's premise line is the control: the plan brief prints it. No other role's brief does.
        repo = self.make_repo(step=step_doc())
        plan = cli(*role_args(repo, "plan", "--prior-work", PRIOR))
        self.assertEqual(plan.returncode, 0, "control: the plan brief did not exit 0 (exit %d)" % plan.returncode)
        self.assertTrue(has_premise_line(plan.stdout), "control: the plan brief prints no premise-form line")
        for role in printer_roles():
            if role == "plan":
                continue
            with self.subTest(role=role):
                done = self.role_run(repo, role, "--prior-work", PRIOR)
                self.assertEqual(done.returncode, 0, "--role %s did not exit 0 (exit %d): %s"
                                 % (role, done.returncode, done.stderr.strip()))
                self.assertFalse(has_premise_line(done.stdout),
                                 "the %s brief prints the plan's premise-form line" % role)

    def test_explore_brief_says_it_writes_no_file(self):
        # OFCI row 54: an Explore agent tries a write and reports it late. agents/explore.md says it never writes a
        # file (control). The explore brief's Task must say so up front; the builder and test-author Tasks must not,
        # since they write files. Each check reads the ## Task section, where the rule lives, not the whole brief.
        with open(os.path.join(AGENTS, "explore.md"), encoding="utf-8") as handle:
            agent_file = handle.read()
        self.assertTrue(has_sentence(sentences(agent_file), r"\bwrit", r"\bfiles?\b", NEGATION),
                        "control: agents/explore.md does not say it never writes a file")
        repo = self.make_repo(step=step_doc())
        explore = self.role_run(repo, "explore")
        self.assertEqual(explore.returncode, 0, "control: the explore brief did not exit 0 (exit %d): %s"
                         % (explore.returncode, explore.stderr.strip()))
        explore_task = section(explore.stdout, "Task")
        self.assertIsNotNone(explore_task, "control: the explore brief has no ## Task section")
        for role in ("builder", "test-author"):
            with self.subTest(role=role):
                done = self.role_run(repo, role, "--prior-work", PRIOR)
                self.assertEqual(done.returncode, 0, "--role %s did not exit 0 (exit %d): %s"
                                 % (role, done.returncode, done.stderr.strip()))
                task = section(done.stdout, "Task")
                self.assertIsNotNone(task, "control: the %s brief has no ## Task section" % role)
                self.assertFalse(has_sentence(sentences(task), r"\bwrit", r"\bfiles?\b", NEGATION),
                                 "control: the %s brief's Task says it writes no file, but a %s writes files"
                                 % (role, role))
        self.assertTrue(has_sentence(sentences(explore_task), r"\bwrit", r"\bfiles?\b", NEGATION),
                        "the explore brief's Task does not say it writes no file")


class TemplateTail(unittest.TestCase):
    """The template's tail, read as text. These cases need no brief module: the template is the old code's."""

    def test_template_keeps_the_section_headings_in_order(self):
        self.assertEqual(headings(read_template()), brief_fields(self),
                         "the template's section headings are not BRIEF_FIELDS in order")
        lines = read_template().splitlines()
        self.assertTrue(lines and lines[0].startswith("Grant:"), "the template does not open with the Grant line")
        self.assertTrue(any(line.startswith("Lane brief:") for line in lines), "the template has no Lane brief line")

    def test_red_first_line_is_in_the_template(self):
        self.assertTrue(tail_has(r"\bred first\b"), "the template's tail has no sentence that says red first")

    def test_round_one_review_follows_the_ruling_in_the_store(self):
        self.assertTrue(tail_has(r"\bround[- ]1\b", r"\bruling\b", r"\bstore\b"),
                        "the template's tail has no round-1 review sentence that follows the ruling in the store")

    def test_round_one_review_has_no_round_three(self):
        self.assertTrue(tail_has(r"\bround 3\b", NEGATION), "the template does not say there is no round 3")

    def test_a_coordinator_started_lane_merges_its_own_pr(self):
        self.assertTrue(tail_has(r"\bcoordinator-started lane merges its own PR\b"),
                        "the template has no sentence that a coordinator-started lane merges its own PR")

    def test_questions_go_to_triage(self):
        self.assertTrue(tail_has(r"\bquestions?\b", r"\btriage\b"),
                        "the template does not send questions to triage")


class TemplateRules(unittest.TestCase):
    """The template's own lines: the fix-round line, no ruling words, the Fences line,
    the practice decisions, models."""

    def test_template_says_each_fix_round_is_a_fresh_isolated_spawn(self):
        self.assertIn("fresh isolated spawn", read_template(),
                      "the template does not say each fix round is a fresh isolated spawn")

    def test_template_names_no_ruling_id_and_restates_no_ruling_words(self):
        text = read_template()
        found = re.search(r"\br\d+\b", text, re.I)
        self.assertIsNone(found, "the template names a ruling by id: %s" % (found and found.group(0)))
        for phrase in R9_WORDS:
            self.assertNotIn(phrase, text, "the template restates a ruling's words or time: %r" % phrase)

    def test_task_part_holds_a_fences_line(self):
        task = section(read_template(), "Task")
        self.assertIsNotNone(task, "the template has no ## Task section")
        self.assertTrue(re.search(r"^Fences\b", task, re.M), "the Task part has no Fences line")

    def test_template_names_test_practices_and_merge_practices_on_one_line(self):
        self.assertTrue(any("test-practices" in line and "merge-practices" in line
                            for line in read_template().splitlines()),
                        "no line names the decisions test-practices and merge-practices")

    def test_template_names_no_model_but_the_roadmap_fetch_line(self):
        offenders = [line for line in read_template().splitlines()
                     if MODEL_NAME.search(line) and "refs/heads/roadmap" not in line]
        self.assertEqual(offenders, [], "the template names a model outside the roadmap fetch line")

    def test_template_says_each_agent_runs_its_role_row_in_agent_model_cap(self):
        self.assertTrue(any("agent-model-cap" in line and re.search(r"\brole\b", line, re.I)
                            for line in read_template().splitlines()),
                        "no line says each agent runs its role row in agent-model-cap")

    def test_done_check_says_the_lane_can_run_its_check(self):
        done = section(read_template(), "Done-check")
        self.assertIsNotNone(done, "the template has no ## Done-check section")
        self.assertTrue(has_sentence(sentences(done), r"\bcan run\b", r"\bcheck\b"),
                        "the Done-check part does not say a done check is one the lane can run")

    def test_done_check_names_the_batch_ci_form_and_does_not_fail_the_lane_on_it(self):
        done = section(read_template(), "Done-check")
        self.assertIsNotNone(done, "the template has no ## Done-check section")
        self.assertTrue(has_sentence(sentences(done), r"\bproved at batch CI\b", r"\bfail", NEGATION),
                        "the Done-check part does not say a check only batch CI proves is written 'proved at batch CI' "
                        "and the lane is not failed on it")

    def test_template_holds_no_ruling_id_or_measured_figure(self):
        text = read_template()
        found = re.search(r"\br\d+\b", text, re.I)
        self.assertIsNone(found, "the template names a ruling by id: %s" % (found and found.group(0)))
        self.assertNotIn("%", text, "the template holds a measured figure written as a percent")


class RulingsAndSource(BriefCase):

    def test_unparseable_ruling_file_is_counted_and_not_read_as_none(self):
        repo = self.make_repo(step=step_doc(), extra={UNREADABLE: "{ not json"})
        self.assertEqual(unreadable_count(repo), 1, "control: the store does not hold one unreadable ruling file")
        out = self.build(repo)
        lines = [line.strip() for line in out.splitlines()]
        self.assertIn("Rulings: unknown (1 unreadable ruling file)", lines,
                      "the unreadable ruling file is not counted in the Rulings line")
        self.assertNotIn("None names this step", out, "an unreadable ruling file reads as no ruling")

    def test_unparseable_ruling_file_beside_a_ruling_still_says_unknown(self):
        repo = self.make_repo(step=step_doc(), extra={UNREADABLE: "{ not json"}, rulings={
            "open-one": fixture.entry("open-one", step=SLUG, quote=Q_OPEN, at=AT_OPEN, source=SRC_OPEN)})
        self.assertEqual(unreadable_count(repo), 1, "control: the store does not hold one unreadable ruling file")
        out = self.build(repo)
        self.assertIn(Q_OPEN, out, "the readable ruling for the step is missing")
        self.assertIn("Rulings: unknown (1 unreadable ruling file)", [line.strip() for line in out.splitlines()],
                      "the unreadable ruling file beside a ruling is not counted in the Rulings line")

    def test_step_without_a_source_says_source_unknown(self):
        step = step_doc()
        del step["source"]
        lines = [line.strip() for line in self.build(self.make_repo(step=step)).splitlines()]
        self.assertNotIn("Source:", lines, "the Source line is blank for a step with no source")
        self.assertIn("Source: unknown", lines, "a step with no source does not print Source: unknown")

    def test_relayed_source_prints_on_the_ruling_line_next_to_the_quote(self):
        repo = self.make_repo(step=step_doc(), rulings={
            "relayed-one": fixture.entry("relayed-one", step=SLUG, quote=Q_RELAYED, at=AT_RELAYED, source=RELAYED)})
        out = self.build(repo)
        self.assertIn(Q_RELAYED, out, "the relayed ruling's quote is missing")
        quote_lines = [line for line in out.splitlines() if Q_RELAYED in line]
        self.assertTrue(any(RELAYED in line for line in quote_lines),
                        "the relayed source is not printed on the quote's line")


class SpawnBriefHead(BriefCase):
    """The block a lane copies into a spawn brief, and the real guard's answer to that brief."""

    def setUp(self):
        super().setUp()
        self.config = os.path.join(self.root, "config")
        pointer = os.path.join(self.config, "pointer")
        os.makedirs(os.path.join(pointer, "docs", "decisions"))
        # A copy of the real record in a temp pointer checkout: the guard reads the same file the repo holds.
        shutil.copy(DECISION_RECORD, os.path.join(pointer, "docs", "decisions", "agent-model-cap.md"))
        open(os.path.join(pointer, "CLAUDE.md"), "w", encoding="utf-8").close()
        with open(os.path.join(self.config, "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write("@%s/CLAUDE.md\n" % pointer.replace(os.sep, "/"))

    def block(self):
        out = self.build(self.make_repo(step=step_doc()))
        block = spawn_block(out)
        self.assertIsNotNone(block, "the output has no Agent spawn brief head block")
        return block

    def test_block_names_each_marker_form_inline_and_at_no_line_start(self):
        block = self.block()
        text = "\n".join(block)
        for form in MARKER_FORMS:
            self.assertIn(form, text, "the block does not name the marker form %r" % form)
            self.assertFalse(any(at_line_start(line, form) for line in block),
                             "the block has the marker form %r at a line start, where a pasted block lifts a round row"
                             % form)
        self.assertTrue(any("first line" in line for line in block),
                        "the block does not say the marker goes on the spawn brief's first line")

    def test_spawn_brief_from_the_block_passes_the_real_guard_with_each_marker(self):
        block = self.block()
        # A first-round reviewer runs the first-round row's model, per decision `agent-model-cap`; the marker a spawn carries sets the row it runs on.
        for marker, model in (("Fix check", "sonnet"), ("Round 2 of 3", "sonnet")):
            with self.subTest(marker=marker, model=model):
                reason = guard_reason(self.config, spawn_brief(block, marker), model=model)
                self.assertEqual(reason, "", "the real guard refused a %s reviewer whose first line is %r: %s"
                                 % (model, marker, reason[:200]))

    def test_the_real_guard_allows_a_sonnet_reviewer_whose_first_line_is_the_guard_marker(self):
        reason = guard_reason(self.config, spawn_brief(self.block(), "Guard or check: yes"), model="sonnet")
        self.assertEqual(reason, "", "the real guard refused a sonnet reviewer on its sonnet guard row: %r" % reason[:200])

    def test_the_real_guard_refuses_a_haiku_reviewer_under_the_floor_with_no_marker(self):
        reason = guard_reason(self.config, spawn_brief(self.block()), model="haiku")
        self.assertTrue(reason.startswith("agent-model-floor:"),
                        "the haiku reviewer with no marker was not refused by the model floor: %r" % reason[:200])

    def test_the_real_guard_allows_the_same_spawn_without_a_marker_on_its_sonnet_row(self):
        # A sonnet reviewer with no round line sits on its own sonnet row, so the guard allows it.
        reason = guard_reason(self.config, spawn_brief(self.block()), model="sonnet", role="reviewer")
        self.assertEqual(reason, "", "the real guard refused a sonnet reviewer with no marker on its row: %r" % reason[:200])

    def test_block_pasted_whole_into_a_builder_spawn_on_opus_is_refused_with_no_first_line_marker(self):
        pasted = "\n".join(self.block())  # the block verbatim, its marker listing included, and no marker of its own
        reason = guard_reason(self.config, pasted, model="opus", role="builder")
        self.assertTrue(reason.startswith("agent-model-cap:"),
                        "the marker listing in the pasted block lifted a builder spawn with no first-line marker: %r"
                        % reason[:200])

    def test_block_pasted_whole_into_a_sonnet_reviewer_spawn_is_allowed(self):
        pasted = "\n".join(self.block())  # the block verbatim: its marker forms sit inline, none opens a line
        reason = guard_reason(self.config, pasted, model="sonnet", role="reviewer")
        self.assertEqual(reason, "",
                         "the real guard refused a sonnet reviewer for the pasted block, its marker forms inline: %r"
                         % reason[:200])

    def test_each_role_brief_passes_the_real_guard_on_its_printed_model(self):
        repo = self.make_repo(step=step_doc())
        for role in printer_roles():
            with self.subTest(role=role):
                # cli_under reads the record this config holds, as the guard does; role_run reads the live pointer.
                as_json = cli_under(self.config, *role_args(repo, role, "--prior-work", PRIOR, "--json"))
                self.assertEqual(as_json.returncode, 0, "--role %s --json did not exit 0 (exit %d)"
                                 % (role, as_json.returncode))
                meta = role_json(as_json.stdout, self)
                printed = cli_under(self.config, *role_args(repo, role, "--prior-work", PRIOR))
                self.assertEqual(printed.returncode, 0, "--role %s did not exit 0 (exit %d)"
                                 % (role, printed.returncode))
                reason = guard_reason(self.config, printed.stdout, model=meta.get("model"),
                                      role=meta.get("subagent_type"))
                self.assertEqual(reason, "", "the real guard refused the printed %s brief on %s: %s"
                                 % (role, meta.get("model"), reason[:200]))


class DoneCheckFields(BriefCase):
    """The optional step fields done_check and ci_only fill the Done-check line; the note's prose never does."""

    def done_check_body(self, out):
        body = section(out, "Done-check")
        self.assertIsNotNone(body, "the brief has no ## Done-check section")
        return body

    def test_done_check_field_prints_on_the_done_check_line(self):
        out = self.build(self.make_repo(step=step_doc(done_check=DONE_TEXT)))
        self.assertIn(DONE_TEXT, self.done_check_body(out), "the Done-check part does not print the step's done_check")
        self.assertNotIn(PROVED, out, "a done_check without ci_only is written as proved at batch CI")
        self.assertNotIn(CHECK_MARKER, out, "the marker stays though the step names its done check")

    def test_ci_only_field_reads_proved_at_batch_ci_with_the_text(self):
        out = self.build(self.make_repo(step=step_doc(done_check=CI_ONLY_TEXT, ci_only=True)))
        lines = self.done_check_body(out).splitlines()
        self.assertTrue(any(PROVED in line and CI_ONLY_TEXT in line for line in lines),
                        "no Done-check line reads 'proved at batch CI' with the step's done_check text")

    def test_no_field_keeps_the_done_check_marker(self):
        out = self.build(self.make_repo(step=step_doc()))
        self.assertIn(CHECK_MARKER, self.done_check_body(out), "the Done-check part lost the coordinator marker")
        self.assertNotIn(PROVED, out, "a step with no field reads as proved at batch CI")

    def test_note_prose_never_sets_the_done_check(self):
        note = "Batch CI proves the rest of this step; see the CI run on the batch branch."
        out = self.build(self.make_repo(step=step_doc(note=note)))
        self.assertIn(CHECK_MARKER, self.done_check_body(out), "the note's prose replaced the Done-check marker")
        self.assertNotIn(PROVED, out, "the note's prose set the proved at batch CI form")

    def test_build_role_done_check_names_the_suite_tests_for_gives_the_file(self):
        repo = self.make_repo(step=step_doc())
        done = cli(*role_args(repo, "builder", "--prior-work", PRIOR, "--files", PLAIN_FILE))
        self.assertEqual(done.returncode, 0, "--files did not exit 0 (exit %d): %s"
                         % (done.returncode, done.stderr.strip()))
        self.assertIn(SUITE, self.done_check_body(done.stdout),
                      "the Done-check does not name %s, the suite mutate_guard --tests-for gives for %s"
                      % (SUITE, PLAIN_FILE))

    def fix_verifier_lines(self, path=PLAIN_FILE):
        """The lines of a fix-verifier brief for `path`, after its control: the brief opens with Fix check."""
        repo = self.make_repo(step=step_doc())
        done = cli(*role_args(repo, "fix-verifier", "--files", path))
        self.assertEqual(done.returncode, 0, "--role fix-verifier --files %s did not exit 0 (exit %d): %s"
                         % (path, done.returncode, done.stderr.strip()))
        lines = done.stdout.splitlines()
        self.assertEqual(lines[0].strip() if lines else "", "Fix check",
                         "control: the fix-verifier brief for %s does not open with its Fix check marker" % path)
        return lines[1:]

    def test_fix_verifier_brief_names_a_finding_below_its_marker(self):
        # A placeholder line that names the finding follows Fix check, so the verifier's brief names what it checks.
        after = "\n".join(self.fix_verifier_lines())
        self.assertIsNotNone(re.search(r"^\s*\W*finding\b.*<[^<>]+>", after, re.I | re.M),
                             "the fix-verifier brief has no named-finding placeholder line after Fix check")


class BinBrief(unittest.TestCase):

    def test_exit_one_summary_names_the_refuter_files(self):
        with open(os.path.join(REPO, "bin", "brief"), encoding="utf-8") as handle:
            comments = " ".join(line.lstrip("# ").strip() for line in handle if line.startswith("#"))
        summary = re.search(r"\bExit 0\b.*?\b1\b(.*?)\b2\b", comments)
        self.assertIsNotNone(summary, "scope: bin/brief has no exit-code summary")
        self.assertRegex(summary.group(1), r"(?i)refuter|(?:task|plan).file",
                         "bin/brief's exit-1 summary does not name a missing or empty refuter file")


class AgentBriefs(unittest.TestCase):
    """Each agents/*.md file has a printed brief or an UNPRINTED_AGENTS entry in the printer. The agents come from the
    agents folder by their `name:` key; the printed names and the skips come from the printer's own constants."""

    def agent_names(self):
        """The `name:` value of each agent file. The folder's file count is the scope, so a file with no frontmatter
        cannot drop out of the claim."""
        files = [f for f in os.listdir(AGENTS) if f.endswith(".md")]
        self.assertTrue(files, "agents/ holds no .md file: %s" % AGENTS)
        keys = list(guard_agent_spawn.role_agent_keys(REPO))
        self.assertEqual(len(keys), len(files), "%d agent file(s) but %d read with frontmatter: a file with no frontmatter "
                         "is not read" % (len(files), len(keys)))
        names = {guard_agent_spawn.frontmatter_scalar(k.get("name", "")) for k in keys}
        self.assertNotIn("", names, "an agent file has no name: key")
        return names

    def script_names(self):
        """(printed, skipped): the names ROLE_AGENT's values and the refuter path print, and UNPRINTED_AGENTS, empty
        when the printer has none."""
        self.assertTrue(os.path.exists(MODULE), "the brief module is missing: %s" % MODULE)
        module = load_module()
        self.assertIn("refuter", module.ROLES, "the printer's ROLES holds no refuter path")
        printed = set(module.ROLE_AGENT.values()) | {"refuter"}
        skipped = set(getattr(module, "UNPRINTED_AGENTS", ()))
        return printed, skipped

    def test_every_agent_file_has_a_printed_brief_or_an_unprinted_skip(self):
        names = self.agent_names()
        printed, skipped = self.script_names()
        unlisted = sorted(names - printed - skipped)
        self.assertFalse(unlisted, "agent(s) with no printed brief and no UNPRINTED_AGENTS entry in the brief printer: %s"
                         % ", ".join(unlisted))

    def test_unprinted_agents_names_only_agent_files_that_exist(self):
        names = self.agent_names()
        _, skipped = self.script_names()
        stale = sorted(skipped - names)
        self.assertFalse(stale, "UNPRINTED_AGENTS names an agent with no agents/ file, so the skip is stale: %s"
                         % ", ".join(stale))


if __name__ == "__main__":
    unittest.main(verbosity=2)
