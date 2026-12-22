#!/usr/bin/env python3
"""Fixture suite for lint/check_agent_models.py. Run: python3 lint/test_check_agent_models.py

Haiku is allowed only in the agent files for Explore and record-writer.
Every other agent or skill file keeps the Sonnet floor.
Failure classes: false deny (a listed role fails), false allow (another file passes, by name
collision, case or alias), unreadable frontmatter.
One case reads the real agents/plan.md: its "Premises first" paragraph cites the premise record.
The lane session row of docs/decisions/agent-model-cap.md must start its effort cell with medium.
A drift between the guard's role lists and the role table fails the check (the guard's role_list_drift).
An agent file's `model:` pin must equal its role's row in the role table. The role is the frontmatter `name:`,
as the guard keys it. A name with no row is not flagged by that rule. Every agents/*.md file must carry a pin: a file with
none inherits the session model (the agent-model-cap decision, incident two).
Every agent file that can run Bash names TaskStop in its body, and its tools: allowlist lists it (debt
agent-reports-with-live-watcher). The test reads each agents/*.md file, not a list of names.
An agent body must not state the agent's own model in fixed text: a sentence with `your ... model` and a model name
in it, or a backticked PASS/FAIL/PARTIAL header that names a model. A body whose report header has a model slot
(`the model` or `<model>`) must also name the line that gives the model: `powered by the model named`. Each failure
names its file and line as file:line.
Every agent file withholds the claude-code-remote server: disallowedTools: names the whole server (`mcp__claude-code-remote__*`
or bare `mcp__claude-code-remote`), or tools: is an allow-list with no entry for it. Only the frontmatter counts, never the
body or a description. The glob `mcp__*` counts as withholding the server. The seven roles builder, test-author,
record-writer, reviewer, Explore, Plan and refuter withhold every MCP tool: `mcp__*` in disallowedTools, or a tools:
allow-list with no MCP name. designer and design-reviewer keep the server withheld and nothing more.
An agent file's `effort:` must equal the first word of its role's Effort cell in the same record. A cell may hold a word
and a note after it, as the lane row does. A role with no row is not compared. A file with no effort value fails where its
row names one, and so does a file whose effort is only a comment, a decoy line or a null. The failure names the file, the
row's effort and the file's effort. The cases go through main(), so a red case fails on its exit-code assert.
A Python call to invoke_model names its row with a literal `row=` key (the row's first cell without its note) and types no
model or effort. A typed model that reaches the call is red. The reader's fallback, JUDGE_FALLBACK_MODEL in
hooks/guard_agent_spawn.py, is the one exception. Calls are found by ast, bin/ scripts with no .py extension included. A
non-literal row or model is unknown (exit 2). A red wins the exit code over an unknown. A mod's model, an agent file and
settings.json env are compared with the row that names them. Test files, testing/, and text in a comment, a docstring
or a template literal are no call.
"""
import contextlib, io, os, re, shutil, subprocess, sys, tempfile, time, unittest, uuid
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import check_agent_models as C  # noqa: E402
import hook_catalog as H  # noqa: E402  the generator's one list of the pages it writes (is_generated_page reads it)
import layout as L  # noqa: E402  the one home of where each kind of file lives
sys.path.insert(0, os.path.join(ROOT, "hooks"))
from tool_lists_test import tokens, unread_list  # noqa: E402  the one reader of tool lists (hooks/tool_lists_test.py)
from guard_rule9 import HAIKU_ROLES as GUARD_HAIKU_ROLES  # noqa: E402  the one list of roles that may run Haiku (hooks/guard_rule9.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
RUN_FOLDER = _test_temp.run_folder()

ROLES = ("explore", "claude-code-guide", "test-author", "reviewer")
# The roles that may run Haiku (decision agent-model-cap: Haiku runs only in Explore and record-writer): the guard's list,
# lowercased as the check reads it.
HAIKU_ROLES = tuple(role.lower() for role in GUARD_HAIKU_ROLES)
# The roles that run Sonnet, not Haiku: a Haiku pin on any of them is refused.
MOVED_OFF_HAIKU = ("claude-code-guide", "test-author", "reviewer")
MODELS = ("haiku", "claude-haiku-5-5", "Haiku")
# The real agent roles by the table's spelling: (model, effort), each the first word of the row's cell. PinEffort ties this to the
# record two ways: the check prints the row's effort for a wrong one (test_every_real_row_names_the_effort_the_fixtures_assume), and
# each real agent file carries it (test_every_real_agent_file_carries_its_rows_effort). The design reviewer runs Sonnet at high
# effort, so its pin is Sonnet and not Opus.
ROW_PINS = {"Explore": ("haiku", "xhigh"), "claude-code-guide": ("sonnet", "low"), "test-author": ("sonnet", "low"),
            "reviewer": ("sonnet", "medium"), "record-writer": ("haiku", "high"), "builder": ("sonnet", "medium"),
            "Plan": ("opus", "medium"), "designer": ("opus", "high"), "design-reviewer": ("sonnet", "high"),
            "refuter": ("opus", "high")}
# The model table of docs/decisions/agent-model-cap.md, reduced to its lane session row. Only the effort cell varies.
RECORD_RELPATH = os.path.join("docs", "decisions", "agent-model-cap.md")
LANE_RECORD = ("| Point | Model | Effort |\n|---|---|---|\n"
               "| lane session (decision `session-tiers`) | sonnet (temporary), the owner's ruling of 2026-11-08 12:21 CST, waiting-page item 439 (lane-model-sonnet), pick none; debt `lane-model-recheck` rechecks it | %s |\n")


def verdict(relpath, model=None, closed=True, text=None, relative=False, name="x", pinned=True, effort=None):
    """Write one fixture under this run's folder and return the check's (code, stdout).

    An agent file with frontmatter, unless `text` gives the whole file (a record). `relative` runs
    the check from the fixture's folder with the path as given, as a run from a repository root does.
    `name` is the frontmatter name, the role key. `pinned=False` writes no model line. `effort` is the
    file's `effort:` value, and none writes no effort line.
    """
    with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as tmp:
        path = os.path.join(tmp, relpath)
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as handle:
            if text is None:
                head = "---\nname: %s\ndisallowedTools: mcp__*\n%s%s" % (
                    name, "model: %s\n" % model if pinned else "", "effort: %s\n" % effort if effort else "")
                handle.write("%s%sbody\n" % (head, "---\n" if closed else ""))
            else:
                handle.write(text)
        out = io.StringIO()
        before = os.getcwd()
        if relative:
            os.chdir(tmp)
        try:
            with contextlib.redirect_stdout(out):
                code = C.main([relpath if relative else path])
        finally:
            os.chdir(before)
        return code, out.getvalue()


def agent_file(role, *lines, body="body\n"):
    """A fixture agents/<role>.md: closed frontmatter with the name, every MCP tool withheld and the given lines, no pin."""
    return "---\nname: %s\ndisallowedTools: mcp__*\n%s---\n%s" % (
        role, "".join(line + "\n" for line in lines), body)


def effort_lines(role):
    """The `effort:` frontmatter line of a role with a row, as a tuple for agent_file; () for a role with no row.
    A fixture that is not about effort carries its row's effort, so only the fault the case names can fail it."""
    return ("effort: %s" % ROW_PINS[role][1],) if role in ROW_PINS else ()


# The two sizes a pin fixture runs at (test-fixtures reach the empty and the full-size state): no filler line, and a
# file of 200 filler lines.
SIZES = (("short", ()), ("full-size", tuple("note%03d: filler" % n for n in range(200))))


class Haiku(unittest.TestCase):
    def test_listed_roles_may_set_haiku(self):
        for role in HAIKU_ROLES:
            for model in MODELS:
                with self.subTest(role=role, model=model):
                    self.assertEqual(verdict("agents/%s.md" % role, model), (0, ""))

    def test_other_agents_still_fail(self):
        for name in ("builder", "plan", "general-purpose", "claude", "reviewer-lite", "explorer"):
            with self.subTest(name=name):
                self.assertEqual(verdict("agents/%s.md" % name, "haiku")[0], 1)
        # The roles the owner moved to Sonnet also fail on Haiku, and each refusal names the Sonnet floor.
        for role in MOVED_OFF_HAIKU:
            for model in MODELS:
                with self.subTest(role=role, model=model):
                    code, out = verdict("agents/%s.md" % role, model)
                    self.assertEqual(code, 1, "%s may still run %s: %r" % (role, model, out))
                    self.assertTrue(names(out, "%s.md" % role, "Sonnet"),
                                    "no line names %s.md and the Sonnet floor: %r" % (role, out))

    def test_skill_files_still_fail(self):
        # A skill named like a role is still a skill.
        for name in ("deploy", "explore", "reviewer", "test-author"):
            with self.subTest(name=name):
                self.assertEqual(verdict("skills/%s/SKILL.md" % name, "haiku")[0], 1)

    def test_listed_roles_may_set_sonnet(self):
        for role in ROLES:
            self.assertEqual(verdict("agents/%s.md" % role, "sonnet"), (0, ""))

    def test_unclosed_frontmatter_still_fails_for_a_listed_role(self):
        self.assertEqual(verdict("agents/record-writer.md", "haiku", closed=False)[0], 1)


def names(out, filename, *words):
    """True when one line of the check's output names the file and each word."""
    return any(filename in line and all(word in line for word in words) for line in out.splitlines())


def names_words(out, filename, *words):
    """True when one line of the check's output names the file and each word as a whole word, case aside. `names` matches
    substrings, and `high` sits inside `xhigh`, so an effort needs this one."""
    return any(filename in line and all(re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(word), line, re.I) for word in words)
               for line in out.splitlines())


class PinEqualsRow(unittest.TestCase):
    # The role is the frontmatter `name:`, as the guard keys it (role_agent_keys). Table keys are case-exact (Explore,
    # Plan). The rows come from the real record through the guard's one reader. A case that names a row first asserts
    # that row, so a moved row reads as a stale case, not as a false pass.
    def assertRow(self, role, row):
        table = C._guard.role_model_table(C.ROOT) or {}
        self.assertEqual(table.get(role), row, "the record's row for %r moved; re-point the cases that name it" % role)

    def assertNoRow(self, role):
        # The unlisted role must stay unlisted: a row for it would let the pin-equals-row rule flag it instead.
        table = C._guard.role_model_table(C.ROOT) or {}
        self.assertNotIn(role, table, "the record has a row for %r; re-point the cases that name it as unlisted" % role)

    def agent(self, role, model):
        return verdict("agents/%s.md" % role.lower(), model, name=role, effort=ROW_PINS[role][1] if role in ROW_PINS else None)

    def test_pin_that_differs_from_its_row_is_flagged(self):
        # Sonnet and opus pins clear the Haiku floor, so these fail only on the pin-equals-row rule.
        cases = (("record-writer", "sonnet", "haiku"), ("record-writer", "claude-sonnet-5-5", "haiku"),
                 ("reviewer", "opus", "sonnet"), ("builder", "opus", "sonnet"), ("Explore", "sonnet", "haiku"),
                 ("Plan", "sonnet", "opus"), ("designer", "sonnet", "opus"), ("design-reviewer", "opus", "sonnet"))
        for role, pin, row in cases:
            with self.subTest(role=role, pin=pin):
                self.assertRow(role, row)
                code, out = self.agent(role, pin)
                self.assertEqual(code, 1, "pin %s on the %s row passes: %r" % (pin, row, out))
                self.assertTrue(names(out, "%s.md" % role.lower(), pin, row),
                                "no line names the file, the pin and the row: %r" % out)

    def test_pin_equal_to_its_row_passes(self):
        cases = [("Plan", "opus", "opus"), ("Plan", "claude-opus-5-5", "opus"), ("designer", "opus", "opus"),
                 ("design-reviewer", "sonnet", "sonnet"), ("builder", "sonnet", "sonnet")]
        cases += [(role, model, "haiku") for role in ("Explore", "record-writer") for model in MODELS]
        cases += [(role, "sonnet", "sonnet") for role in MOVED_OFF_HAIKU]
        for role, model, row in cases:
            with self.subTest(role=role, model=model):
                self.assertRow(role, row)
                self.assertEqual(self.agent(role, model), (0, ""))

    def pin_missing(self, role, text, what, pin_line=None):
        """The fixture has no pin value (scope), and the check flags its file with a line that names the file and `model`.
        `pin_line` is the fixture's own pin line. The scope then reads that line from the text, never from the reader under
        test: a comment-only or null pin is what the reader must get right, so its value cannot be the scope."""
        if pin_line is None:
            keys, _, problem = agent_parts(text)
            self.assertIsNone(problem, "fixture error: %s" % problem)
            self.assertEqual(C.scalar(keys.get("model", "")), "", "fixture error: %s has a model: value" % what)
        else:
            self.assertIn(pin_line, C.frontmatter(text), "fixture error: the frontmatter has no %r line" % pin_line)
        code, out = verdict("agents/%s.md" % role, text=text)
        self.assertEqual(code, 1, "%s passes the check: %r" % (what, out))
        self.assertTrue(names(out, "%s.md" % role, "model"), "no line names %s.md and its model pin: %r" % (role, out))

    def test_agent_file_with_no_model_pin_is_flagged(self):
        # Case 1. An agent file with no `model:` key inherits the session model, so every agent file must pin one.
        for role in ("builder", "plan"):
            for size, lines in SIZES:
                with self.subTest(role=role, size=size):
                    self.pin_missing(role, agent_file(role, *lines), "an agent file with no model: pin")

    def test_empty_model_pin_is_flagged(self):
        # An empty pin names no model, so the file inherits the session model as one with no pin does.
        for line in ("model:", 'model: ""'):
            with self.subTest(line=line):
                self.pin_missing("builder", agent_file("builder", line), "an empty pin, %s" % line)

    def test_decoy_model_lines_are_not_a_pin(self):
        # Source-text cases (building-scanner-respects-strings): a comment line, an indented block-scalar line, a body line,
        # a description with a lone quote and a comment opener, and a capitalised `Model:` key each name sonnet. None of
        # them is the frontmatter pin, which is the lowercase `model:` key alone.
        decoys = (("comment line", agent_file("builder", "# model: sonnet")),
                  ("indented block-scalar line", agent_file("builder", "description: |", "  model: sonnet")),
                  ("body line", agent_file("builder", body="model: sonnet\n")),
                  ("description with a lone quote", agent_file("builder", "description: Don't pin # model: sonnet")),
                  ("capitalised Model: key", agent_file("builder", "Model: sonnet")))
        for label, text in decoys:
            with self.subTest(label=label):
                self.pin_missing("builder", text, "a decoy %s" % label)

    def test_sonnet_pin_on_builder_passes(self):
        # Case 2, the green control beside case 1: the same file with `model: sonnet` on the builder row passes.
        self.assertRow("builder", "sonnet")
        for size, lines in SIZES:
            with self.subTest(size=size):
                self.assertEqual(verdict("agents/builder.md", text=agent_file("builder", "model: sonnet", *effort_lines("builder"), *lines)),
                                 (0, ""))

    def test_role_with_no_table_row_is_not_flagged(self):
        self.assertNotIn("some-role", C._guard.role_model_table(C.ROOT) or {})
        self.assertEqual(verdict("agents/some-role.md", "sonnet", name="some-role"), (0, ""))
        self.assertEqual(verdict("agents/some-role.md", "opus", name="some-role"), (0, ""))

    def test_pin_is_read_past_comments_quotes_and_indented_text(self):
        # Source-text cases (building-scanner-respects-strings): a comment that names the other model, a lone quote in
        # another key's text, and an indented `model:` line inside a block scalar. Only the top-level pin counts.
        self.assertRow("record-writer", "haiku")
        flagged = (("comment names the row word", "model: sonnet  # not haiku\n"),
                   ("lone quote in another key", "description: Don't pin it\nmodel: sonnet\n"),
                   ("indented model line in a block scalar",
                    "description: |\n  model: haiku\n  it's a note\nmodel: sonnet\n"))
        for label, lines in flagged:
            with self.subTest(label):
                code, out = verdict("agents/record-writer.md",
                                    text="---\nname: record-writer\n%s---\nbody\n" % lines)
                self.assertEqual(code, 1, "%s: a sonnet pin on the haiku row passes: %r" % (label, out))
                self.assertTrue(names(out, "record-writer.md", "sonnet", "haiku"),
                                "%s: no line names the pin and the row: %r" % (label, out))
        # A comment after a haiku pin that names sonnet leaves the pin haiku, so the file passes.
        self.assertEqual(verdict("agents/record-writer.md",
                                 text="---\nname: record-writer\ndisallowedTools: mcp__*\n"
                                      "model: haiku  # sonnet is above the row\n%s---\nbody\n"
                                      % "".join(line + "\n" for line in effort_lines("record-writer"))),
                         (0, ""))

    def test_pin_that_is_only_a_comment_is_no_pin(self):
        # Case 1. `model: # sonnet` holds a comment and no value. It names no model, so the file inherits the session model,
        # as one with no pin does. The builder row is sonnet, so a sonnet pin would pass the pin-equals-row rule there. The
        # unlisted role has no row, so that rule never runs on it. Only the missing-pin rule can flag either file.
        self.assertRow("builder", "sonnet")
        self.assertNoRow("some-role")
        for role in ("builder", "some-role"):
            for size, lines in SIZES:
                with self.subTest(role=role, size=size):
                    self.pin_missing(role, agent_file(role, "model: # sonnet", *lines), "a comment-only pin",
                                     pin_line="model: # sonnet")

    def test_tilde_or_null_pin_on_unlisted_role_is_no_pin(self):
        # Case 2. `~` and `null` are YAML's null: no value, so no pin. The unlisted role has no row, so only the missing-pin
        # rule can flag the file.
        self.assertNoRow("some-role")
        for line in ("model: ~", "model: null"):
            for size, lines in SIZES:
                with self.subTest(line=line, size=size):
                    self.pin_missing("some-role", agent_file("some-role", line, *lines), "a null pin, %s" % line,
                                     pin_line=line)

    def test_tilde_or_null_pin_on_a_row_role_is_flagged(self):
        # Control: a role-table file with `~` or `null` already fails, as a pin that does not equal its row.
        self.assertRow("builder", "sonnet")
        for line in ("model: ~", "model: null"):
            with self.subTest(line=line):
                code, out = verdict("agents/builder.md", text=agent_file("builder", line))
                self.assertEqual(code, 1, "%s on the builder row passes the check: %r" % (line, out))
                self.assertTrue(names(out, "builder.md"), "no line names builder.md: %r" % out)

    def test_sonnet_pin_with_a_trailing_comment_or_bare_passes(self):
        # Case 3, the green controls beside case 1: a quoted pin with a trailing comment and a bare pin both name sonnet.
        self.assertRow("builder", "sonnet")
        self.assertNoRow("some-role")
        for role in ("builder", "some-role"):
            for line in ('model: "sonnet" # note', "model: sonnet"):
                for size, lines in SIZES:
                    with self.subTest(role=role, line=line, size=size):
                        self.assertEqual(verdict("agents/%s.md" % role, text=agent_file(role, line, *effort_lines(role), *lines)),
                                         (0, ""))


class PinEffort(unittest.TestCase):
    # An agent file's `effort:` must equal the first word of its role's Effort cell. The rows come from the real record, as in
    # PinEqualsRow, and every fixture pins its row's model, so only the effort rule can fail it. Each case goes through main(),
    # so a red case fails on its exit-code assert. A cell's word is compared as a word: `high` is not `xhigh`, in either direction.
    OTHER = {"high": "xhigh", "xhigh": "high", "medium": "high", "low": "medium"}

    def file(self, role, *lines):
        """A fixture agent file for `role`: its row's model pin, then `lines`."""
        return agent_file(role, "model: %s" % ROW_PINS[role][0], *lines)

    def flagged(self, role, text, what, *words):
        """The check fails the fixture, and one line of its output names the file and each of `words` (whole words)."""
        code, out = verdict("agents/%s.md" % role.lower(), text=text)
        self.assertEqual(code, 1, "%s passes the check: %r" % (what, out))
        self.assertTrue(names_words(out, "%s.md" % role.lower(), *words),
                        "no line names %s.md and %s for %s: %r" % (role.lower(), " and ".join(words), what, out))

    def clean(self, role, text, what):
        code, out = verdict("agents/%s.md" % role.lower(), text=text)
        self.assertEqual((code, out), (0, ""), "%s is flagged: %r" % (what, out))

    def test_effort_that_differs_from_its_row_is_flagged(self):
        # The row is xhigh and the file says high, then the other way round. A compare that asks whether one word holds the
        # other passes one of the two directions.
        for role in ("reviewer", "builder"):
            row = ROW_PINS[role][1]
            wrong = self.OTHER[row]
            for size, lines in SIZES:
                with self.subTest(role=role, size=size):
                    self.flagged(role, self.file(role, "effort: %s" % wrong, *lines), "effort %s on the %s row" % (wrong, row),
                                 "effort", row, wrong)

    def test_effort_equal_to_its_row_passes(self):
        # The green control beside the cases above and below: the same files at their row's effort pass.
        for role, (_, effort) in ROW_PINS.items():
            for size, lines in SIZES:
                with self.subTest(role=role, size=size):
                    self.clean(role, self.file(role, "effort: %s" % effort, *lines), "effort %s on its own row" % effort)

    def test_effort_is_read_past_quotes_and_comments(self):
        # Source-text cases (building-scanner-respects-strings): the value is read without its quotes or a trailing comment, so a
        # comment that names the row's word does not make the effort that word, and a comment that names the other does not
        # change it.
        for line in ('effort: "medium"', "effort: medium  # high is above the row", "effort: 'medium' # note"):
            with self.subTest(line=line):
                self.clean("builder", self.file("builder", line), "the builder row's effort as %s" % line)
        for line in ("effort: high  # not medium", 'effort: "high" # medium', "effort: high # it's medium"):
            with self.subTest(line=line):
                self.flagged("builder", self.file("builder", line), "high on the medium row as %s" % line, "effort", "medium", "high")

    def test_agent_file_with_no_effort_line_is_flagged(self):
        for role in ("reviewer", "builder"):
            for size, lines in SIZES:
                with self.subTest(role=role, size=size):
                    text = self.file(role, *lines)
                    keys, _, problem = agent_parts(text)
                    self.assertIsNone(problem, "fixture error: %s" % problem)
                    self.assertNotIn("effort", keys, "fixture error: the frontmatter has an effort: key")
                    self.flagged(role, text, "an agent file with no effort: line", "effort")

    def test_decoy_effort_lines_are_not_an_effort(self):
        # Source-text cases (building-scanner-respects-strings): a comment line, an indented block-scalar line, a body line, a
        # description with a lone quote and a comment opener, and a capitalised `Effort:` key each name the builder row's effort.
        # None of them is the frontmatter effort, which is the lowercase `effort:` key alone.
        decoys = (("comment line", self.file("builder", "# effort: high")),
                  ("indented block-scalar line", self.file("builder", "description: |", "  effort: high")),
                  ("body line", agent_file("builder", "model: sonnet", body="effort: high\n")),
                  ("description with a lone quote", self.file("builder", "description: Don't pin # effort: high")),
                  ("capitalised Effort: key", self.file("builder", "Effort: high")))
        for label, text in decoys:
            with self.subTest(label=label):
                keys, _, problem = agent_parts(text)
                self.assertIsNone(problem, "fixture error: %s" % problem)
                self.assertEqual(C.scalar(keys.get("effort", "")), "", "fixture error: the %s fixture has an effort: value" % label)
                self.flagged("builder", text, "a decoy %s" % label, "effort")

    def test_empty_or_null_effort_is_no_effort(self):
        # `effort:` with nothing, a comment only, or a YAML null names no effort, so the file is flagged as one with no line is.
        # The scope is the fixture's own line, never the reader under test.
        for line in ("effort:", 'effort: ""', "effort: # high", "effort: ~", "effort: null"):
            with self.subTest(line=line):
                text = self.file("builder", line)
                self.assertIn(line, C.frontmatter(text), "fixture error: the frontmatter has no %r line" % line)
                self.flagged("builder", text, "an effort line with no value, %s" % line, "effort")

    def test_effort_cell_with_a_note_compares_on_its_first_word(self):
        # The real lane row's effort cell is a word and a note: `high, ...; set by the start's effort field, below`. The note
        # holds a lone quote, a comma and a semicolon. A file at `high` matches it, and one at `medium` does not. The scope reads
        # the cell through the check's own lane-row reader (LANE_ROW), never through the effort rule under test.
        table = C._guard.role_model_table(C.ROOT) or {}
        self.assertEqual(table.get("lane"), "sonnet", "the record's lane row moved; re-point this case")
        with open(os.path.join(C.ROOT, C.LANE_RECORD), encoding="utf-8") as handle:
            cells = C.LANE_ROW.findall(handle.read())
        self.assertEqual(len(cells), 1, "the record holds %d lane rows; this case reads one" % len(cells))
        self.assertTrue(cells[0].startswith("medium") and len(cells[0].split()) > 1,
                        "the lane row's effort cell is no longer `medium` and a note: %r" % cells[0])
        for size, lines in SIZES:
            with self.subTest(size=size):
                self.clean("lane", agent_file("lane", "model: sonnet", "effort: medium", *lines), "effort medium on the lane row")
                self.flagged("lane", agent_file("lane", "model: sonnet", "effort: high", *lines), "effort high on the lane row",
                             "effort", "medium", "high")

    def test_role_with_no_row_is_not_compared(self):
        # Control: a role the table lacks has no effort to equal, so it passes with any effort and with none.
        self.assertNotIn("some-role", C._guard.role_model_table(C.ROOT) or {}, "the record has a row for 'some-role'; re-point this case")
        for effort in (None, "high", "xhigh", "medium"):
            with self.subTest(effort=effort):
                self.assertEqual(verdict("agents/some-role.md", "sonnet", name="some-role", effort=effort), (0, ""))

    def test_every_real_row_names_the_effort_the_fixtures_assume(self):
        # Ties ROW_PINS to the record. A wrong effort on each real role fails and the failure names the row's effort, so a row
        # that moved reads as a stale constant, not as a false pass. It covers a row shared by two names (claude-code-guide), a
        # row with a parenthetical (Plan) and a role with a second, round row below its first (reviewer, first row wins).
        for role, (_, row) in ROW_PINS.items():
            wrong = self.OTHER[row]
            with self.subTest(role=role):
                self.flagged(role, self.file(role, "effort: %s" % wrong), "effort %s on the real %s row" % (wrong, role),
                             "effort", row, wrong)

    def test_every_real_agent_file_carries_its_rows_effort(self):
        # The real repo passes: each real agent file's effort equals its row's, and the check finds nothing in it. The scope reads
        # the file's own text, never the check.
        folder = os.path.join(C.ROOT, "agents")
        seen = set()
        for name in sorted(name for name in os.listdir(folder) if name.endswith(".md")):
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8-sig") as handle:
                keys, _, problem = agent_parts(handle.read())
            self.assertIsNone(problem, "agents/%s: %s" % (name, problem))
            role = C.scalar(keys.get("name", ""))
            if role not in ROW_PINS:
                continue
            seen.add(role)
            with self.subTest(agent=name):
                self.assertEqual(C.scalar(keys.get("effort", "")), ROW_PINS[role][1],
                                 "agents/%s names another effort than its row's; re-point ROW_PINS or the file" % name)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = C.main([path])
                self.assertEqual((code, out.getvalue()), (0, ""), "agents/%s fails the check: %r" % (name, out.getvalue()))
        self.assertEqual(seen, set(ROW_PINS), "ROW_PINS names a role no agent file carries; re-point it")


# The kind is the backticked first cell of a table row, as hooks/test_precompact_handoff.py reads it.
KIND_ROW = re.compile(r"^\|\s*`([a-z]+)`\s*\|", re.M)


class PlanPremises(unittest.TestCase):
    def test_premises_first_cites_the_record_and_copies_no_kind(self):
        with open(os.path.join(ROOT, "agents", "plan.md"), encoding="utf-8") as handle:
            paragraphs = re.split(r"\n\s*\n", handle.read())
        found = [p for p in paragraphs if p.startswith("Premises first")]
        self.assertEqual(len(found), 1, "agents/plan.md needs one 'Premises first' paragraph")
        self.assertIn("`premise-format`", found[0])
        # One home for the kinds: docs/decisions/premise-format.md. The plan agent points at it.
        with open(os.path.join(ROOT, "docs", "decisions", "premise-format.md"), encoding="utf-8") as handle:
            kinds = KIND_ROW.findall(handle.read())
        self.assertTrue(kinds, "no kind rows in docs/decisions/premise-format.md")
        for kind in kinds:
            with self.subTest(kind=kind):
                self.assertIsNone(re.search(r"\b%s\b" % kind, found[0], re.I),
                                  "the paragraph copies the kind %r; cite the record" % kind)


class LaneEffort(unittest.TestCase):
    # The check reads the record it is given as a path. A record at docs/decisions/agent-model-cap.md fails
    # unless the lane row's effort cell starts with the lane effort, medium.
    def record(self, effort):
        return verdict(RECORD_RELPATH, text=LANE_RECORD % effort)

    def test_lane_row_effort_default_fails(self):
        code, out = self.record("default")
        self.assertEqual(code, 1, "a lane row at effort default passes: %r" % out)

    def test_lane_row_effort_starting_medium_passes(self):
        self.assertEqual(self.record("medium, the owner's ruling of 2026-12-21 20:00 CST"), (0, ""))

    def test_lane_row_effort_must_start_with_medium(self):
        # A medium later in the cell is not the lane effort: the cell must start with it.
        for cell in ("default, medium", "high, medium"):
            with self.subTest(cell=cell):
                code, out = self.record(cell)
                self.assertEqual(code, 1, "a lane row whose cell only mentions medium passes: %r" % out)

    def test_relative_record_path_with_default_row_fails(self):
        # The check must read the record when the path is relative, as a run from the repository root gives it.
        code, out = verdict(RECORD_RELPATH, text=LANE_RECORD % "default", relative=True)
        self.assertEqual(code, 1, "a relative record path with a default lane row passes: %r" % out)


class RoleListDrift(unittest.TestCase):
    # The check fails when the guard's role_list_drift names drift, and passes when it names none. The check looks
    # the function up at run time, so the patch takes effect (decision agent-model-cap, the three role lists).
    def run_main(self, lines):
        """Run the check on this repository with role_list_drift patched to `lines`: (code, stdout, pointers)."""
        pointers = []

        def fake(pointer_root):
            pointers.append(pointer_root)
            return list(lines)

        out = io.StringIO()
        with mock.patch.object(C._guard, "role_list_drift", fake, create=True), contextlib.redirect_stdout(out):
            code = C.main([])
        return code, out.getvalue(), pointers

    def test_drift_fails_the_check_and_prints_the_line(self):
        line = "test-author is on a sonnet row but in HAIKU_ROLES (hooks/guard.py)"
        code, out, pointers = self.run_main([line])
        self.assertEqual(code, 1, "a drift line from role_list_drift passes the check: %r" % out)
        self.assertIn(line, out)
        self.assertEqual(pointers, [C.ROOT], "the check does not call role_list_drift on this repository")

    def test_no_drift_passes_the_check(self):
        code, out, _ = self.run_main([])
        self.assertEqual((code, out), (0, ""), "no drift from role_list_drift still fails the check: %r" % out)


class RoundRowDrift(unittest.TestCase):
    """The record's round rows and review rows are read by the guard and the merge tool (one home, decision agent-model-cap). A row
    the guard cannot read is drift: the check fails and names that row. A readable row passes, and so does the real record
    (test_main_with_no_args_passes_on_the_real_repo)."""
    ROLE_ROWS = "| Point | Model | Effort |\n|---|---|---|\n| reviewer | haiku | xhigh |\n| builder | sonnet | high |\n"
    ROUND_HEAD = "| Role | Round | Model | Effort |\n|---|---|---|---|\n"
    POLICY_HEAD = ("| Rounds owed after a pass | Last round | Net value owed after a failed last round |\n"
                   "|---|---|---|\n")
    POLICY_ROW_OK = "| 1 | 3 | yes |"  # the one well-formed review row, the shipped one

    def write_fixture(self, round_row, round_table=True, policy_row=POLICY_ROW_OK, policy_head=None):
        """A pointer folder whose record holds the role rows, the round table with `round_row` (or no round table when
        `round_table` is false), the lane row, and the review rows table with `policy_row` under `policy_head` (the shipped header
        when None; none when `policy_row` is None). Returns the folder's root."""
        root = tempfile.mkdtemp(dir=RUN_FOLDER)
        os.makedirs(os.path.join(root, "agents"))
        record = os.path.join(root, RECORD_RELPATH)
        os.makedirs(os.path.dirname(record))
        rounds = self.ROUND_HEAD + round_row + "\n" if round_table else ""
        head = self.POLICY_HEAD if policy_head is None else policy_head
        policy = "\n" + head + policy_row + "\n" if policy_row else ""
        with open(record, "w", encoding="utf-8") as handle:
            handle.write(self.ROLE_ROWS + "\n" + rounds + LANE_RECORD % "medium" + policy)
        return root

    def check_fixture(self, round_row, round_table=True, policy_row=POLICY_ROW_OK, policy_head=None):
        """The check run over write_fixture's folder: (code, stdout). The role lists are patched out, so only the round rows
        and the review rows can fail the check."""
        root = self.write_fixture(round_row, round_table, policy_row, policy_head)
        out = io.StringIO()
        with mock.patch.object(C, "ROOT", root), contextlib.redirect_stdout(out), \
                mock.patch.object(C._guard, "role_list_drift", lambda pointer_root: [], create=True):
            code = C.main([])
        return code, out.getvalue()

    def assert_scope(self, root, rounds):
        """Scope before verdict: the fixture holds the role table, and the guard reads its round table exactly when `rounds`."""
        self.assertIsNotNone(C._guard.role_model_table(root), "the fixture holds no role table, so this case proves nothing")
        self.assertEqual(C._guard.role_round_table(root) is not None, rounds,
                         "the guard's round table read for this fixture is not %s, so this case proves nothing" % rounds)

    def test_a_round_row_naming_a_model_the_guard_cannot_read_fails_the_check(self):
        # fable is a family now (hooks/shared_names.py MODEL_FAMILIES), so the guard reads it. gemini is no family: the scope.
        self.assertIsNone(C._guard.role_model_rank("gemini"), "gemini is a model family the guard reads, so this case proves nothing")
        code, out = self.check_fixture("| reviewer | 2 | gemini | high |")
        self.assertEqual(code, 1, "a round row naming a model the guard cannot read passes the check: %r" % out)
        self.assertTrue(names(out, "agent-model-cap.md", "gemini"), "the check does not name the round row it flags: %r" % out)

    def test_a_round_row_the_guard_reads_passes_the_check(self):
        code, out = self.check_fixture("| reviewer | 2 | sonnet | high |")
        self.assertEqual((code, out), (0, ""), "a readable round row fails the check: %r" % out)

    def test_a_record_with_no_round_rows_table_fails_the_check(self):
        # The record keeps its role table and lane row, and has no round table. The guard reads no round row from it, so the
        # check must fail it, not pass it silently.
        self.assert_scope(self.write_fixture("", round_table=False), rounds=False)
        code, out = self.check_fixture("", round_table=False)
        self.assertEqual(code, 1, "a record with no round rows table passes the check: %r" % out)
        self.assertIn("agent-model-cap.md", out, "the check does not name the record it flags: %r" % out)

    def test_a_round_table_with_no_rows_fails_the_check(self):
        # The empty state of the round table: its header and separator, and no row. The guard reads no round row from it.
        self.assert_scope(self.write_fixture(""), rounds=False)
        code, out = self.check_fixture("")
        self.assertEqual(code, 1, "a round table with no rows passes the check: %r" % out)
        self.assertIn("agent-model-cap.md", out, "the check does not name the record it flags: %r" % out)

    def test_the_real_record_round_table_holds_the_round_one_row(self):
        # Control: the guard reads the real record's round table, and its one reviewer row for the first round is the record's row.
        self.assertIsNotNone(C._guard.role_round_table(C.ROOT), "the real record holds no round table, so this case proves nothing")
        with open(os.path.join(C.ROOT, RECORD_RELPATH), encoding="utf-8") as handle:
            lines = handle.read().split("\n")
        self.assertIn("| reviewer | 1 | sonnet | medium |", lines,
                      "the real record holds no reviewer row for round 1 at sonnet, medium")

    def assert_policy_row_fails(self, policy_row, cause):
        """The check fails the record whose review rows table holds `policy_row`, and names that row."""
        code, out = self.check_fixture("| reviewer | 2 | sonnet | high |", policy_row=policy_row)
        self.assertEqual(code, 1, "a review row with %s passes the check: %r" % (cause, out))
        self.assertTrue(names(out, "agent-model-cap.md", policy_row), "the check does not name the review row it flags: %r" % out)

    def test_a_review_row_with_a_round_cell_that_is_not_a_number_fails_the_check(self):
        self.assert_policy_row_fails("| two | 3 | yes |", "a round cell that is not a number")

    def test_a_review_row_with_a_last_round_above_the_cap_fails_the_check(self):
        self.assert_policy_row_fails("| 1 | 4 | yes |", "a last round above three")

    def test_a_well_formed_review_row_passes_and_the_round_and_role_readers_read_the_record_as_before(self):
        # Control: the review rows table changes neither reader, so the readers agree with and without it.
        with_table = self.write_fixture("| reviewer | 2 | sonnet | high |")
        without = self.write_fixture("| reviewer | 2 | sonnet | high |", policy_row=None)
        self.assertEqual(C._guard.role_round_table(with_table), C._guard.role_round_table(without), "the review rows table changes the round rows")
        self.assertEqual(C._guard.role_model_table(with_table), C._guard.role_model_table(without), "the review rows table changes the role rows")
        self.assertEqual(self.check_fixture("| reviewer | 2 | sonnet | high |"), (0, ""), "a well-formed review row fails the check")

    def test_a_renamed_review_rows_header_fails_the_check(self):
        # The header names the three columns the guard reads. With it renamed, the guard reads no review row, so the check must fail the record.
        renamed = self.POLICY_HEAD.replace("Rounds owed after a pass", "Rounds owed")
        self.assertIn("| Rounds owed |", renamed, "fixture: the header was not renamed")
        self.assertEqual(self.check_fixture("| reviewer | 2 | sonnet | high |"), (0, ""), "control: the shipped header fails the check")
        code, out = self.check_fixture("| reviewer | 2 | sonnet | high |", policy_head=renamed)
        self.assertEqual(code, 1, "a renamed review rows header passes the check: %r" % out)
        self.assertIn("agent-model-cap.md", out, "the check does not name the record it flags: %r" % out)

    def test_a_record_with_no_review_rows_table_fails_the_check(self):
        # Control: the same record with its review rows table passes the check. With no table, the guard reads no review row.
        self.assertEqual(self.check_fixture("| reviewer | 2 | sonnet | high |"), (0, ""), "control: a record with its review rows table fails the check")
        code, out = self.check_fixture("| reviewer | 2 | sonnet | high |", policy_row=None)
        self.assertEqual(code, 1, "a record with no review rows table passes the check: %r" % out)
        self.assertIn("agent-model-cap.md", out, "the check does not name the record it flags: %r" % out)



class RunFolder(unittest.TestCase):
    def test_first_request_sweeps_old_siblings_and_keeps_new_ones(self):
        # test-temp-standard: the first request of a run removes a sibling over a day old and keeps a newer one.
        root = os.path.join(RUN_FOLDER, "sweep")
        old = os.path.join(root, "1-%s" % uuid.uuid4().hex)
        new = os.path.join(root, "2-%s" % uuid.uuid4().hex)
        for path in (old, new):
            os.makedirs(path)
        two_days_ago = time.time() - 2 * 24 * 60 * 60
        os.utime(old, (two_days_ago, two_days_ago))
        own = _test_temp.run_folder(temp_root=root)
        self.assertFalse(os.path.exists(old), "an old sibling run folder survived the sweep")
        self.assertTrue(os.path.isdir(new), "a new sibling run folder was swept")
        self.assertTrue(os.path.isdir(own))


def agent_parts(text):
    """(keys, body, problem) of one agent file: the frontmatter keys, the text after the frontmatter, and the problem
    when no closed frontmatter block opens the file. Keys come from the guard's one reader of agent frontmatter."""
    head = C.frontmatter(text)
    if head is None:
        return None, None, "frontmatter never closes"
    if not head:
        return None, None, "no frontmatter block"
    return C._guard.frontmatter_keys(head), "\n".join(text.splitlines()[len(head) + 2:]), None


def runs_bash(keys):
    """True when the frontmatter lets the agent run Bash: `tools:` is absent or lists Bash (`Bash` or `Bash(...)`),
    and `disallowedTools:` does not name Bash."""
    allowed = tokens(keys["tools"]) if "tools" in keys else None
    denied = tokens(keys.get("disallowedTools", ""))
    listed = allowed is None or any(item == "Bash" or item.startswith("Bash(") for item in allowed)
    return listed and "Bash" not in denied


class TaskStopLine(unittest.TestCase):
    # Debt agent-reports-with-live-watcher. An agent that can run Bash can start a background task, so its file tells it
    # to stop its tasks with TaskStop first. A tools: allowlist without TaskStop would leave the agent unable to follow that.
    def agent_texts(self):
        folder = os.path.join(ROOT, "agents")
        names = sorted(name for name in os.listdir(folder) if name.endswith(".md"))
        self.assertTrue(names, "agents/ holds no agent file to read")
        texts = []
        for name in names:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                texts.append((name, handle.read()))
        return texts

    def test_bash_capable_agent_names_taskstop_in_its_body(self):
        for name, text in self.agent_texts():
            with self.subTest(agent=name):
                keys, body, problem = agent_parts(text)
                self.assertIsNone(problem, "%s: %s" % (name, problem))
                field = unread_list(keys)
                self.assertIsNone(field, "%s: the %s list sits below its key, which this check does not read" % (name, field))
                if runs_bash(keys):
                    self.assertTrue("TaskStop" in body, "%s can run Bash, but its body never names TaskStop" % name)

    def test_bash_capable_agent_with_a_tools_allowlist_lists_taskstop(self):
        for name, text in self.agent_texts():
            with self.subTest(agent=name):
                keys, _, problem = agent_parts(text)
                self.assertIsNone(problem, "%s: %s" % (name, problem))
                field = unread_list(keys)
                self.assertIsNone(field, "%s: the %s list sits below its key, which this check does not read" % (name, field))
                if "tools" in keys and runs_bash(keys):
                    self.assertTrue("TaskStop" in tokens(keys["tools"]),
                                    "%s can run Bash and has a tools: allowlist with no TaskStop, so it cannot follow the stop line" % name)


# The self-model rules read an agent file's body. The fixtures are agents/fixture.md with a name and a sonnet pin, so
# the pin and floor rules stay quiet and only the body rules can fail.
PHRASE_LINE = "You are powered by the model named in your system prompt."
SLOT = "Under Done, the first line is `PASS, round 1 of 3, <model>`."
BARE_SLOT = "Under Done, the first line is PASS, FAIL, or PARTIAL, then the round and the model."


def agent_text(body, description=None):
    """A fixture agent file: a frontmatter block with a name, a sonnet pin, an optional description, then the body."""
    keys = ["name: fixture", "model: sonnet", "disallowedTools: mcp__*"] + (
        ["description: %s" % description] if description else [])
    return "---\n%s\n---\n%s" % ("\n".join(keys), body)


def line_of(text, needle):
    """The 1-based numbers of the file lines that hold `needle`."""
    return [number for number, line in enumerate(text.splitlines(), 1) if needle in line]


def names_line(out, basename, numbers):
    """True when one line of the check's output names the file and one of the numbers as file:line."""
    wanted = ["%s:%d" % (basename, number) for number in numbers]
    return any(re.search(re.escape(name) + r"(?!\d)", line) for line in out.splitlines() for name in wanted)


class OwnModelInBody(unittest.TestCase):
    def check(self, body):
        return verdict("agents/fixture.md", text=agent_text(body))

    def assertFlagged(self, body, needle):
        """The body fails, and the failure names the file and the one line that holds `needle`."""
        text = agent_text(body)
        numbers = line_of(text, needle)
        self.assertEqual(len(numbers), 1, "fixture error: %r is not on exactly one line" % needle)
        code, out = verdict("agents/fixture.md", text=text)
        self.assertEqual(code, 1, "a body that states the agent's own model passes the check: %r" % needle)
        self.assertTrue(names_line(out, "fixture.md", numbers),
                        "the failure does not name fixture.md:%d: %r" % (numbers[0], out))

    def test_sentence_naming_the_agents_own_model_is_flagged(self):
        for sentence in ("Round 1 runs on your frontmatter model, haiku.", "Your model is sonnet for this round.",
                         "You run on your model: opus."):
            with self.subTest(sentence=sentence):
                self.assertFlagged("Intro.\n\n%s\n" % sentence, sentence)

    def test_own_model_sentence_wrapped_over_two_lines_is_flagged(self):
        text = agent_text("Round 1 runs on your frontmatter\nmodel, haiku.\n")
        first = line_of(text, "your frontmatter")
        self.assertEqual(len(first), 1, "fixture error: the wrap moved off one line")
        code, out = verdict("agents/fixture.md", text=text)
        self.assertEqual(code, 1, "a wrapped sentence that states the agent's own model passes the check")
        self.assertTrue(names_line(out, "fixture.md", [first[0], first[0] + 1]),
                        "the failure does not name the sentence's lines as fixture.md:N: %r" % out)

    def test_report_header_naming_a_model_is_flagged(self):
        for header in ("`PASS, fix check, haiku`", "`FAIL, round 2 of 3, sonnet`", "`PARTIAL, round 1 of 3, Opus`"):
            with self.subTest(header=header):
                self.assertFlagged("Under Done, the first line is %s.\n" % header, header)

    def test_report_header_wrapped_onto_its_model_is_flagged(self):
        # The header span crosses a line break before its model word, so a match on one line misses it.
        for header, start in (("`FAIL, round 2 of 3,\nhaiku`", "FAIL, round 2 of 3,"),
                              ("`PASS, fix check,\nsonnet`", "PASS, fix check,")):
            with self.subTest(header=header):
                text = agent_text("Under Done, the first line is %s.\n" % header)
                first = line_of(text, start)
                self.assertEqual(len(first), 1, "fixture error: the header start is not on one line")
                code, out = verdict("agents/fixture.md", text=text)
                self.assertEqual(code, 1, "a header wrapped onto its model passes the check: %r" % header)
                self.assertTrue(names_line(out, "fixture.md", [first[0], first[0] + 1]),
                                "the failure does not name fixture.md:%d for the header: %r" % (first[0], out))

    def test_defect_after_a_comment_opener_or_a_stray_quote_is_flagged(self):
        cases = (("It's the first round. Round 1 runs on your frontmatter model, haiku.\n", "your frontmatter model"),
                 ("Use `//` and `#` in prose. Round 1 runs on your frontmatter model, haiku.\n",
                  "your frontmatter model"),
                 ("A stray ` mark opens no code span. Under Done, the first line is `PASS, fix check, haiku`.\n",
                  "`PASS, fix check, haiku`"),
                 ("# Notes // the lone \" quote stays. Your model is sonnet.\n", "Your model is sonnet"))
        for body, needle in cases:
            with self.subTest(needle=needle):
                self.assertFlagged(body, needle)

    def test_defect_on_the_last_line_of_a_long_body_is_flagged(self):
        filler = "".join("Filler line %d.\n" % number for number in range(2000))
        self.assertFlagged(filler + "Round 1 runs on your frontmatter model, haiku.\n", "your frontmatter model")

    def test_other_roles_model_prose_is_not_flagged(self):
        body = ("The orchestrator spawns rounds 2 and 3 on Sonnet, the ceiling.\n"
                "Set `model: haiku` in the frontmatter.\n")
        self.assertEqual(self.check(body), (0, ""), "prose about another role's model is flagged")

    def test_own_model_and_a_model_name_in_separate_sentences_are_not_flagged(self):
        body = "Your report names the model it used. Sonnet is the ceiling for the orchestrator.\n"
        self.assertEqual(self.check(body), (0, ""), "a model name in the next sentence is flagged with the one before")

    def test_empty_body_is_not_flagged(self):
        self.assertEqual(self.check(""), (0, ""), "an agent file with no body is flagged")


class ModelSlot(unittest.TestCase):
    def check(self, body, description=None):
        return verdict("agents/fixture.md", text=agent_text(body, description))

    def test_model_slot_header_without_the_phrase_is_flagged(self):
        for line in (SLOT, BARE_SLOT):
            with self.subTest(line=line):
                text = agent_text(line + "\n")
                numbers = line_of(text, line)
                self.assertEqual(len(numbers), 1, "fixture error: the header is not on one line")
                code, out = verdict("agents/fixture.md", text=text)
                self.assertEqual(code, 1, "a model-slot header passes with no `powered by the model named` line")
                self.assertTrue(names_line(out, "fixture.md", numbers),
                                "the failure does not name fixture.md:%d: %r" % (numbers[0], out))

    def test_phrase_in_the_frontmatter_does_not_count(self):
        text = agent_text(SLOT + "\n", description=PHRASE_LINE)
        numbers = line_of(text, SLOT)
        self.assertEqual(len(numbers), 1, "fixture error: the header is not on one line")
        code, out = verdict("agents/fixture.md", text=text)
        self.assertEqual(code, 1, "the phrase in the frontmatter satisfies the body rule")
        self.assertTrue(names_line(out, "fixture.md", numbers),
                        "the failure does not name fixture.md:%d: %r" % (numbers[0], out))

    def test_model_slot_header_with_the_phrase_in_the_body_passes(self):
        self.assertEqual(self.check(PHRASE_LINE + "\n\n" + SLOT + "\n"), (0, ""),
                         "a <model> placeholder header with the phrase in the body is flagged")
        self.assertEqual(self.check(PHRASE_LINE + "\n\n" + BARE_SLOT + "\n"), (0, ""),
                         "a `the model` header with the phrase in the body is flagged")

    def test_header_without_a_model_slot_needs_no_phrase(self):
        self.assertEqual(self.check("Under Done, the first line is `PASS, fix check`.\n"), (0, ""),
                         "a header with no model slot is flagged for the missing phrase")

    def test_phrase_wrapped_over_a_line_break_still_counts(self):
        # A line break inside the phrase is a space in the prose, so the wrapped phrase is in the body.
        for wrapped in ("You are powered by the model\nnamed in your system prompt.",
                        "You are powered by\nthe model named in your system prompt."):
            with self.subTest(wrapped=wrapped):
                self.assertEqual(self.check(wrapped + "\n\n" + SLOT + "\n"), (0, ""),
                                 "a model-slot header is flagged for a phrase that wraps across a line break")


class RealAgentFiles(unittest.TestCase):
    # Each real agent file is checked alone, so a finding fails only that file's subtest, and the subtest names it.
    def test_every_real_agent_file_passes_the_check(self):
        folder = os.path.join(ROOT, "agents")
        names = sorted(name for name in os.listdir(folder) if name.endswith(".md"))
        self.assertTrue(names, "agents/ holds no agent file to check")
        for name in names:
            with self.subTest(agent=name):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = C.main([os.path.join(folder, name)])
                self.assertEqual(code, 0, "agents/%s fails the check: %r" % (name, out.getvalue()))
                self.assertEqual(out.getvalue(), "", "agents/%s exits 0 but prints a finding" % name)


class BuilderPinReal(unittest.TestCase):
    # Case 3. The repo's own builder file must pin sonnet. A builder spawn with no model reads the file's pin, and with no
    # pin it served the session model (the agent-model-cap decision, incident two).
    def test_real_builder_file_pins_sonnet(self):
        with open(os.path.join(ROOT, "agents", "builder.md"), encoding="utf-8-sig") as handle:
            keys, _, problem = agent_parts(handle.read())
        self.assertIsNone(problem, "agents/builder.md: %s" % problem)
        self.assertIn("model", keys, "agents/builder.md has no model: pin, so a builder spawn with no model serves the session model")
        self.assertEqual(C.scalar(keys["model"]), "sonnet", "agents/builder.md pins %r, not sonnet" % keys["model"])


class PinControls(unittest.TestCase):
    # Case 4. Skills carry no pin, so a skill with none still passes, and a skill named like a role is still a skill. Every
    # other agent file pins already, so the full real-tree run is green once builder pins.
    def test_skill_file_with_no_model_pin_passes(self):
        for skill in ("deploy", "builder"):
            with self.subTest(skill=skill):
                text = "---\nname: %s\ndescription: A skill.\n---\nbody\n" % skill
                keys, _, problem = agent_parts(text)
                self.assertIsNone(problem, "fixture error: %s" % problem)
                self.assertEqual(C.scalar(keys.get("model", "")), "", "fixture error: the skill fixture has a model: value")
                self.assertEqual(verdict("skills/%s/SKILL.md" % skill, text=text), (0, ""))

    def test_every_other_real_agent_file_pins_a_model(self):
        folder = os.path.join(ROOT, "agents")
        files = sorted(name for name in os.listdir(folder) if name.endswith(".md") and name != "builder.md")
        self.assertTrue(files, "agents/ holds no agent file other than builder.md")
        for name in files:
            with self.subTest(agent=name):
                with open(os.path.join(folder, name), encoding="utf-8-sig") as handle:
                    keys, _, problem = agent_parts(handle.read())
                self.assertIsNone(problem, "%s: %s" % (name, problem))
                self.assertTrue(C.scalar(keys.get("model", "")), "agents/%s has no model: pin" % name)


REMOTE = "mcp__claude-code-remote"


def agent_with(*lines, body="body\n"):
    """A fixture agents/designer.md: the design pair's real pins and effort, the given lines, then the body. Only the
    design pair keeps the remote server withheld alone, so every case here is about that withhold."""
    return role_with("designer", *lines, body=body)


def server_withheld(keys):
    """True when the agent cannot reach the claude-code-remote server: disallowedTools: names the whole server or every MCP
    tool (the glob covers the server too), or tools: is an allow-list with no entry for it. It reads the files, not the
    check, so the real-folder case is red before the check is built."""
    denied = tokens(keys.get("disallowedTools", ""))
    if REMOTE in denied or REMOTE + "__*" in denied or MCP_GLOB in denied:
        return True
    if "tools" in keys:
        return not any(item == REMOTE or item.startswith(REMOTE + "__") for item in tokens(keys["tools"]))
    return False


class SessionTools(unittest.TestCase):
    # Every agent file withholds the claude-code-remote server, since an agent that reaches it can create or message
    # sessions it was not briefed on. Only the frontmatter counts. The cases go through main(), so a red case fails on
    # its exit-code assert, not on a missing name.
    def scope(self, text, absent=(), present=()):
        """The fixture's frontmatter has the keys the case means, so the verdict reads the key it tests."""
        keys, _, problem = agent_parts(text)
        self.assertIsNone(problem, "fixture error: %s" % problem)
        for key in absent:
            self.assertNotIn(key, keys, "fixture error: the frontmatter has a %s: key" % key)
        for key in present:
            self.assertIn(key, keys, "fixture error: the frontmatter has no %s: key" % key)

    def red(self, text, what):
        code, out = verdict("agents/fixture.md", text=text)
        self.assertEqual(code, 1, "%s passes the check: %r" % (what, out))
        self.assertTrue(names(out, "fixture.md"), "no line names fixture.md for %s: %r" % (what, out))

    def clean(self, text, what):
        code, out = verdict("agents/fixture.md", text=text)
        self.assertEqual((code, out), (0, ""), "%s is flagged: %r" % (what, out))

    def test_agent_with_no_tools_or_refuse_key_is_flagged(self):
        text = agent_with()
        self.scope(text, absent=("tools", "disallowedTools"))
        self.red(text, "an agent with no tools: and no disallowedTools: key")

    def test_refuse_list_without_the_server_is_flagged(self):
        self.red(agent_with("disallowedTools: Edit, Write, NotebookEdit"), "a deny list with no remote entry")

    def test_empty_refuse_list_is_flagged(self):
        self.red(agent_with("disallowedTools:"), "an empty disallowedTools: that withholds nothing")

    def test_refuse_of_one_remote_tool_is_flagged(self):
        # The server is withheld whole. A deny of one remote tool leaves the other remote tools reachable.
        self.red(agent_with("disallowedTools: Edit, Write, mcp__claude-code-remote__create_session"),
                 "a deny of one remote tool, not the server")

    def test_refuse_of_another_server_is_flagged(self):
        self.red(agent_with("disallowedTools: Edit, Write, mcp__claude-code-remoteX__*"),
                 "a deny of another server, named by a prefix")

    def test_allow_list_naming_a_remote_tool_is_flagged(self):
        self.red(agent_with("tools: Bash, Read, mcp__claude-code-remote__create_session"),
                 "a tools: allow-list that names a remote tool")

    def test_allow_list_in_yaml_form_naming_a_remote_tool_is_flagged(self):
        self.red(agent_with("tools: [Bash, Read, mcp__claude-code-remote__create_session]"),
                 "a YAML-list tools: that names a remote tool")

    def test_allow_list_naming_the_whole_server_is_flagged(self):
        self.red(agent_with("tools: mcp__claude-code-remote__*"), "a tools: allow-list that names the whole server")

    def test_allow_list_naming_the_bare_server_is_flagged(self):
        self.red(agent_with("tools: Bash, mcp__claude-code-remote"), "a tools: allow-list that names the bare server")

    def test_refuse_only_in_the_body_is_flagged(self):
        text = agent_with(body="disallowedTools: mcp__claude-code-remote__*\n")
        self.scope(text, absent=("tools", "disallowedTools"))
        self.red(text, "a deny written in the body, not the frontmatter")

    def test_refuse_only_in_the_description_is_flagged(self):
        text = agent_with('description: "Withheld with disallowedTools: mcp__claude-code-remote__* in its file."')
        self.scope(text, absent=("tools", "disallowedTools"), present=("description",))
        self.red(text, "a deny written in the description, not as a frontmatter key")

    def test_refuse_written_as_an_indented_block_line_is_flagged(self):
        text = agent_with("description: |", "  disallowedTools: mcp__claude-code-remote__*")
        self.scope(text, absent=("tools", "disallowedTools"))
        self.red(text, "a deny indented under a block scalar, so it is not a key")

    def test_lone_quote_in_another_key_does_not_hide_a_remote_tool(self):
        text = agent_with("description: Don't use // or # here.",
                          "tools: Bash, mcp__claude-code-remote__create_session")
        self.scope(text, absent=("disallowedTools",), present=("tools",))
        self.red(text, "a remote tool after a description with a lone quote and comment openers")

    def test_refuse_of_the_whole_server_passes(self):
        self.clean(agent_with("disallowedTools: Edit, Write, NotebookEdit, mcp__claude-code-remote__*"),
                   "a deny that names the whole server")

    def test_refuse_of_the_bare_server_passes(self):
        self.clean(agent_with("disallowedTools: Edit, Write, mcp__claude-code-remote"),
                   "a deny that names the bare server")

    def test_yaml_list_refuse_passes(self):
        self.clean(agent_with("disallowedTools: [Edit, mcp__claude-code-remote__*]"), "a YAML-list deny of the server")

    def test_refuse_with_a_trailing_comment_passes(self):
        self.clean(agent_with("disallowedTools: Edit, Write, mcp__claude-code-remote__*  # the server is never needed"),
                   "a deny of the server with a trailing comment")

    def test_full_size_refuse_list_passes(self):
        refuse = ", ".join(["Edit", "Write", "NotebookEdit", "Bash", "Read", "Glob", "Grep", "WebFetch", "WebSearch",
                         "Task", "TodoWrite", "mcp__claude-code-remote__*"])
        self.clean(agent_with("disallowedTools: %s" % refuse), "a full-size deny list that ends in the server")

    def test_allow_list_without_a_remote_entry_passes(self):
        self.clean(agent_with("tools: Bash, Read, WebFetch, WebSearch, TaskStop"),
                   "a tools: allow-list with no remote entry")

    def test_allow_list_naming_another_server_passes(self):
        self.clean(agent_with("tools: Bash, Read, mcp__claude-code-remoteX__ping"),
                   "a tools: allow-list that names another server")

    def test_lone_quote_in_another_key_does_not_hide_a_refuse(self):
        self.clean(agent_with("description: Don't use // or # here.", "disallowedTools: Edit, mcp__claude-code-remote__*"),
                   "a deny after a description with a lone quote and comment openers")


class SessionToolsRepo(unittest.TestCase):
    def test_main_with_no_args_passes_on_the_real_repo(self):
        # A control: it passes on the old code, where the check is not built yet. It guards the real agent files once it is.
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = C.main([])
        self.assertEqual((code, out.getvalue()), (0, ""), "main() with no args flags the real repo: %r" % out.getvalue())

    def test_every_real_agent_file_withholds_the_remote_server(self):
        folder = os.path.join(ROOT, "agents")
        files = sorted(name for name in os.listdir(folder) if name.endswith(".md"))
        self.assertTrue(files, "agents/ holds no agent file to read")
        for name in files:
            with self.subTest(agent=name):
                with open(os.path.join(folder, name), encoding="utf-8-sig") as handle:
                    keys, _, problem = agent_parts(handle.read())
                self.assertIsNone(problem, "%s: %s" % (name, problem))
                field = unread_list(keys)
                self.assertIsNone(field, "%s: the %s list sits below its key, which this check does not read" % (name, field))
                self.assertTrue(server_withheld(keys),
                                "agents/%s can reach the claude-code-remote server: disallowedTools: names no remote "
                                "entry, and it has no tools: allow-list" % name)


# Every role but the design pair withholds every MCP tool, so an agent never answers a permission prompt for an MCP call
# (rule agent-no-mcp-tools in hooks/guard.py). The MCP glob also withholds the remote server. Each fixture is written as
# its real file is (the row's model pin and effort, the name as the file names it), so only the MCP fault can fail it.
MCP_ROLES = ("builder", "test-author", "record-writer", "reviewer", "Explore", "Plan", "refuter")
DESIGN_ROLES = ("designer", "design-reviewer")
MCP_GLOB = "mcp__*"


def role_with(role, *lines, body="body\n"):
    """A fixture agents/<role>.md for a role with a row: its name, the row's model pin and effort, then the given lines."""
    model, effort = ROW_PINS[role]
    return "---\n%s\n---\n%s" % ("\n".join(("name: %s" % role, "model: %s" % model, "effort: %s" % effort) + lines), body)


def role_verdict(role, *lines):
    return verdict("agents/%s.md" % role.lower(), text=role_with(role, *lines))


def withholds_every_mcp(keys):
    """True when the agent reaches no MCP tool: disallowedTools holds the MCP glob, or tools: is an allow-list with no MCP
    name. It reads the files, not the check, so the real-folder case is red before the check is built."""
    if MCP_GLOB in tokens(keys.get("disallowedTools", "")):
        return True
    if "tools" in keys:
        return not any(item.startswith("mcp__") for item in tokens(keys["tools"]))
    return False


class McpTools(unittest.TestCase):
    def test_every_mcp_glob_withholds_the_remote_server_too(self):
        # Today's check reads the server's own name, so it refuses the glob form. The glob names every MCP tool, the server too.
        for role in MCP_ROLES:
            with self.subTest(role=role):
                code, out = role_verdict(role, "disallowedTools: Edit, Write, NotebookEdit, %s" % MCP_GLOB)
                self.assertEqual((code, out), (0, ""), "%s with the MCP glob is flagged: %r" % (role, out))

    def test_a_role_that_withholds_only_the_remote_server_is_flagged(self):
        for role in MCP_ROLES:
            with self.subTest(role=role):
                code, out = role_verdict(role, "disallowedTools: Edit, Write, NotebookEdit, %s__*" % REMOTE)
                self.assertEqual(code, 1, "%s withholds only the remote server and passes the check: %r" % (role, out))
                self.assertTrue(names(out, "%s.md" % role.lower()), "no line names %s.md: %r" % (role.lower(), out))

    def test_designer_and_design_reviewer_with_only_the_remote_withheld_pass(self):
        for role in DESIGN_ROLES:
            with self.subTest(role=role):
                self.assertEqual(role_verdict(role, "disallowedTools: %s__*" % REMOTE), (0, ""),
                                 "%s with only the remote server withheld is flagged" % role)

    def test_allow_list_with_no_mcp_name_passes(self):
        self.assertEqual(role_verdict("reviewer", "tools: Read, Grep, Glob"), (0, ""),
                         "a tools: allow-list with no MCP name is flagged")

    def test_allow_list_naming_an_mcp_tool_is_flagged(self):
        code, out = role_verdict("reviewer", "tools: Read, Grep, mcp__Claude_Browser__navigate")
        self.assertEqual(code, 1, "a tools: allow-list that names an MCP tool passes the check: %r" % out)
        self.assertTrue(names(out, "reviewer.md"), "no line names reviewer.md: %r" % out)

    def test_full_size_refuse_list_ending_in_the_mcp_glob_passes(self):
        refuse = ", ".join(["Edit", "Write", "NotebookEdit", "Bash", "Read", "Glob", "Grep", "WebFetch", "WebSearch",
                            "Task", "TodoWrite", MCP_GLOB])
        self.assertEqual(role_verdict("builder", "disallowedTools: %s" % refuse), (0, ""),
                         "a full-size deny list that ends in the MCP glob is flagged")

    def test_every_real_agent_file_except_the_keep_roles_withholds_every_mcp_tool(self):
        # The keep roles come from the lint's MCP_KEEPING_ROLES, never a copy. Scope first: each keep role has an agent file,
        # so a misspelt role cannot exempt nothing and pass.
        folder = os.path.join(ROOT, "agents")
        files = sorted(name for name in os.listdir(folder) if name.endswith(".md"))
        self.assertTrue(files, "agents/ holds no agent file to read")
        kept = sorted(name[:-len(".md")] for name in files if name[:-len(".md")] in C.MCP_KEEPING_ROLES)
        self.assertEqual(kept, sorted(C.MCP_KEEPING_ROLES), "a keep role in MCP_KEEPING_ROLES has no agent file in agents/")
        for name in files:
            if name[:-len(".md")] in C.MCP_KEEPING_ROLES:
                continue
            with self.subTest(agent=name):
                with open(os.path.join(folder, name), encoding="utf-8-sig") as handle:
                    keys, _, problem = agent_parts(handle.read())
                self.assertIsNone(problem, "%s: %s" % (name, problem))
                self.assertTrue(withholds_every_mcp(keys),
                                "agents/%s reaches an MCP tool: disallowedTools has no %s and it has no tools: allow-list "
                                "with no MCP name" % (name, MCP_GLOB))

    def test_each_keep_role_real_file_passes_the_lint_and_is_flagged_without_the_remote_server(self):
        # The keep roles keep the browser pane, so the lint asks each one for the remote server withheld, and no more. Each
        # real file passes main(). The same file with that one entry taken out is flagged, so a lint that passed every keep
        # role would fail here.
        folder = os.path.join(ROOT, "agents")
        entry = "%s__*, " % REMOTE
        for role in sorted(C.MCP_KEEPING_ROLES):
            with self.subTest(role=role):
                path = os.path.join(folder, "%s.md" % role)
                with open(path, encoding="utf-8-sig") as handle:
                    text = handle.read()
                self.assertIn(entry, text, "fixture error: agents/%s.md does not list %s first" % (role, entry))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = C.main([path])
                self.assertEqual((code, out.getvalue()), (0, ""), "agents/%s.md is flagged by the lint: %r" % (role, out.getvalue()))
                code, out = verdict("agents/%s.md" % role, text=text.replace(entry, "", 1))
                self.assertEqual(code, 1, "agents/%s.md with no remote server withheld passes the lint: %r" % (role, out))
                self.assertTrue(names(out, "%s.md" % role), "no line names %s.md: %r" % (role, out))


# THE JUDGE CALLS (decision agent-model-cap): one table holds each judge's model and effort, and no call types them.
# A Python call to invoke_model names its row with a literal `row=` key: the row's first cell, lowercased, without its note.
# It types no model and no effort; the reader takes both from the row at run time. A typed model that reaches a call, in the
# call or in a constant the call uses, is red. The one exception is the reader's fallback, JUDGE_FALLBACK_MODEL in
# hooks/guard_agent_spawn.py, read only when the table cannot be read. A mod, an agent file and settings.json env cannot read the
# table, so the check compares their copy with the row that names them. A row names its file in backticks in its first cell.
JUDGE_ROW = "| %s (`%s`, judge) | %s, through `decision_watch.invoke_model` | %s |"
JUDGE_FALLBACK_HOME = os.path.join("hooks", "guard_agent_spawn.py")
# The four calls with no row, in the three files that make them: merge/merge_prose_judge.py holds the prose and where-else judges.
FOUR_UNROWED = ("merge/merge_prose_judge.py", "lint/prove_route_judge.py", "bin/hook-cap-test")
CALL = "import decision_watch\n\n\ndef judge(prompt):\n    return decision_watch.invoke_model(prompt, shape={'ok': (True, False)}%s)\n"
PROSE_FILE = "hooks/prose_judge.py"


def judge_row(key, path, model="haiku", effort="xhigh"):
    return JUDGE_ROW % (key, path, model, effort)


def write_files(root, files):
    for rel, text in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)


def judge_root(files, rows=()):
    """A repository folder: the record with `rows` in its lane table, an agents folder, and `files` (path: text). The role
    lists are the guard's, patched out by run_root, so only the call and row rules can fail the check."""
    root = tempfile.mkdtemp(dir=RUN_FOLDER)
    os.makedirs(os.path.join(root, "agents"))
    record = os.path.join(root, RECORD_RELPATH)
    os.makedirs(os.path.dirname(record))
    with open(record, "w", encoding="utf-8") as handle:
        handle.write(RoundRowDrift.ROLE_ROWS + "\n" + RoundRowDrift.ROUND_HEAD + "| reviewer | 2 | sonnet | high |\n\n"
                     + LANE_RECORD % "medium" + "".join(row + "\n" for row in rows)
                     + "\n" + RoundRowDrift.POLICY_HEAD + RoundRowDrift.POLICY_ROW_OK + "\n")
    write_files(root, files)
    return root


def run_root(root):
    """main() over a folder from judge_root, with the guard's role_list_drift patched to nothing: (code, stdout)."""
    out = io.StringIO()
    with mock.patch.object(C, "ROOT", root), contextlib.redirect_stdout(out), \
            mock.patch.object(C._guard, "role_list_drift", lambda pointer_root: [], create=True):
        code = C.main([])
    return code, out.getvalue()


class JudgeCalls(unittest.TestCase):
    """A Python call to invoke_model names a row, types no model or effort, and is found by ast (so a model word in a comment,
    a docstring or a test file is no call). Every case here names its file:line through main()'s output."""
    PROSE_ROW = judge_row("prose judge", PROSE_FILE)

    def root(self, text, path="hooks/judge.py", rows=(PROSE_ROW,), extra=None):
        files = {PROSE_FILE: "x = 1\n", path: text}
        files.update(extra or {})
        return judge_root(files, rows)

    def assert_red_at(self, code, out, path, text, needle):
        self.assertEqual(code, 1, "the check passes a call it should flag: %r" % out)
        self.assertTrue(names_line(out, path, line_of(text, needle)), "the check does not name %s:%s: %r" % (path, needle, out))

    def test_call_naming_no_row_is_red(self):
        text = CALL % ""
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "invoke_model(")

    def test_call_naming_an_absent_row_is_red(self):
        text = CALL % ", row='no such judge'"
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "invoke_model(")

    def test_call_naming_its_row_passes(self):
        # A control: the row exists, its file exists, and the call types nothing.
        code, out = run_root(self.root(CALL % ", row='prose judge'"))
        self.assertEqual((code, out), (0, ""), "a call that names its row fails the check: %r" % out)

    def test_typed_model_keyword_is_red(self):
        text = CALL % ", model='haiku', row='prose judge'"
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "invoke_model(")

    def test_model_held_in_a_module_constant_is_red(self):
        text = ("import decision_watch\n\nSPAWN = 'claude-sonnet-5-5'\n\n\ndef judge(prompt):\n"
                "    return decision_watch.invoke_model(prompt, model=SPAWN, row='prose judge')\n")
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "invoke_model(")

    def test_model_held_in_another_modules_constant_is_resolved_and_red(self):
        text = CALL % ", model=decision_watch.MODEL, row='prose judge'"
        code, out = run_root(self.root(text, extra={"hooks/decision_watch.py": "MODEL = 'haiku'\n"}))
        self.assert_red_at(code, out, "hooks/judge.py", text, "invoke_model(")

    def test_typed_effort_keyword_is_red(self):
        # The effort comes from the row too: a typed effort is a copy of it, as a typed model is.
        text = CALL % ", effort='low', row='prose judge'"
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "invoke_model(")

    def test_typed_default_in_the_model_caller_is_red(self):
        text = "MODEL = 'haiku'\n\n\ndef invoke_model(prompt, model='haiku', effort='xhigh'):\n    return None\n"
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/decision_watch.py": text}, (self.PROSE_ROW,)))
        self.assert_red_at(code, out, "hooks/decision_watch.py", text, "def invoke_model(")

    def test_fallback_constant_in_the_reader_home_passes(self):
        # A control: the one exception. The reader's fallback sits in its home and no call uses it.
        code, out = run_root(judge_root({JUDGE_FALLBACK_HOME: "JUDGE_FALLBACK_MODEL = 'haiku'\n"}))
        self.assertEqual((code, out), (0, ""), "the reader's fallback is flagged: %r" % out)

    def test_fallback_constant_used_by_a_call_is_red(self):
        # The fallback is for a table that cannot be read. A call that uses it directly is a copy.
        text = CALL % ", model=JUDGE_FALLBACK_MODEL, row='prose judge'"
        code, out = run_root(self.root(text, extra={JUDGE_FALLBACK_HOME: "JUDGE_FALLBACK_MODEL = 'haiku'\n"}))
        self.assert_red_at(code, out, "hooks/judge.py", text, "invoke_model(")

    def test_non_literal_row_key_is_unknown(self):
        text = ("import decision_watch\n\n\ndef judge(prompt, key):\n"
                "    return decision_watch.invoke_model(prompt, row=key)\n")
        code, out = run_root(self.root(text))
        self.assertEqual(code, 2, "a call whose row cannot be worked out is not unknown: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "invoke_model(")), "the unknown call is not named file:line: %r" % out)

    def test_non_literal_model_is_unknown(self):
        text = ("import decision_watch\n\n\ndef judge(prompt, model):\n"
                "    return decision_watch.invoke_model(prompt, model=model, row='prose judge')\n")
        code, out = run_root(self.root(text))
        self.assertEqual(code, 2, "a call whose model cannot be worked out is not unknown: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "invoke_model(")), "the unknown call is not named file:line: %r" % out)

    def test_red_and_unknown_in_one_run_exit_1_and_name_both(self):
        # Precedence: a red wins the exit code, and both lines print.
        red = CALL % ""
        unknown = ("import decision_watch\n\n\ndef judge(prompt, key):\n"
                   "    return decision_watch.invoke_model(prompt, row=key)\n")
        code, out = run_root(self.root(red, extra={"hooks/other.py": unknown}))
        self.assertEqual(code, 1, "a red with an unknown does not exit 1: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(red, "invoke_model(")), "the red call is not named: %r" % out)
        self.assertTrue(names_line(out, "hooks/other.py", line_of(unknown, "invoke_model(")), "the unknown call is not named: %r" % out)

    def test_typed_model_on_a_call_through_an_import_alias_is_red(self):
        # `home` is invoke_model under another name. Its *args is the wrapper's own, so the typed model is the one finding.
        text = ("from decision_watch import invoke_model as home\n\n\ndef invoke_model(*args, **kwargs):\n"
                "    return home(*args, model='x')\n")
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "home(")

    def test_pool_submit_that_types_a_model_is_red(self):
        # A reference handed to another call is a model call: the carrying call's keywords are the model call's.
        text = ("import decision_watch\n\n\ndef judge(pool, prompt):\n"
                "    return pool.submit(decision_watch.invoke_model, prompt, model='haiku', row='prose judge')\n")
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "submit(")

    def test_pool_submit_that_names_its_row_and_no_model_is_clean(self):
        # A control: the same submit with the row and no model passes.
        code, out = run_root(self.root("import decision_watch\n\n\ndef judge(pool, prompt):\n"
                                       "    return pool.submit(decision_watch.invoke_model, prompt, row='prose judge')\n"))
        self.assertEqual((code, out), (0, ""), "a pool submit that names its row fails the check: %r" % out)

    def test_thread_target_that_types_a_model_in_its_kwargs_is_red(self):
        # A thread's target is a hand-off of invoke_model: the kwargs dict is the model call's keywords, so a typed model is red.
        text = ("import threading\n\nimport decision_watch\n\n\ndef judge(prompt):\n"
                "    threading.Thread(target=decision_watch.invoke_model, kwargs={'model': 'haiku', 'row': 'prose judge'}).start()\n")
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "Thread(")

    def test_thread_target_with_no_row_in_its_kwargs_is_red(self):
        text = ("import threading\n\nimport decision_watch\n\n\ndef judge(prompt):\n"
                "    threading.Thread(target=decision_watch.invoke_model, kwargs={'shape': {'ok': (True, False)}}).start()\n")
        code, out = run_root(self.root(text))
        self.assert_red_at(code, out, "hooks/judge.py", text, "Thread(")

    def test_thread_target_that_names_its_row_in_its_kwargs_is_clean(self):
        # A control: the thread's target names its row through its kwargs and types no model.
        code, out = run_root(self.root("import threading\n\nimport decision_watch\n\n\ndef judge(prompt):\n"
                                       "    threading.Thread(target=decision_watch.invoke_model, kwargs={'row': 'prose judge'}).start()\n"))
        self.assertEqual((code, out), (0, ""), "a thread target that names its row fails the check: %r" % out)

    def test_thread_kwargs_that_is_no_literal_dict_is_unknown(self):
        # The kwargs of a thread's target are read only from a literal dict. A name holds a dict the scan cannot see: unknown, never a pass.
        text = ("import threading\n\nimport decision_watch\n\n\ndef judge(prompt, options):\n"
                "    threading.Thread(target=decision_watch.invoke_model, kwargs=options).start()\n")
        code, out = run_root(self.root(text))
        self.assertEqual(code, 2, "a thread's kwargs that is no literal dict is not unknown: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "Thread(")), "the unknown thread call is not named file:line: %r" % out)

    def test_argv_model_meets_only_the_row_its_function_names(self):
        # Two rows name one file with two models. The function spells `alpha judge`, so its `sonnet` differs from that row's haiku.
        rows = (judge_row("alpha judge", "hooks/judge.py", model="haiku"), judge_row("beta judge", "hooks/judge.py", model="sonnet"))
        text = ("def alpha(prompt):\n    return ['claude', '-p', '--model', 'sonnet', '--name', 'alpha judge']\n\n\n"
                "def beta(prompt):\n    return ['claude', '-p', '--model', 'sonnet', '--name', 'beta judge']\n")
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": text}, rows))
        self.assertEqual(code, 1, "an argv model that differs from the row its function names passes: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "'--model'")), "the argv model is not named: %r" % out)

    def test_argv_model_that_its_function_names_row_states_passes(self):
        # A control: the function that spells `alpha judge` carries that row's model and effort, so its own values are clean.
        rows = (judge_row("alpha judge", "hooks/judge.py", model="haiku", effort="xhigh"),
                judge_row("beta judge", "hooks/judge.py", model="sonnet"))
        text = "def alpha(prompt):\n    return ['claude', '-p', '--model', 'haiku', '--effort', 'xhigh', '--name', 'alpha judge']\n"
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": text}, rows))
        self.assertEqual((code, out), (0, ""), "an argv model and effort that match the row its function names fail: %r" % out)

    def test_argv_effort_typed_where_its_row_sets_none_is_red(self):
        # The row's effort cell names no effort level, so its call passes none. A typed `--effort` is then red.
        rows = (judge_row("alpha judge", "hooks/judge.py", model="haiku", effort="model default: the call passes no effort"),)
        text = "def alpha(prompt):\n    return ['claude', '-p', '--model', 'haiku', '--effort', 'max', '--name', 'alpha judge']\n"
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": text}, rows))
        self.assertEqual(code, 1, "an argv effort on a row that sets none passes: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "'--effort'")), "the argv effort is not named: %r" % out)

    def test_argv_effort_that_differs_from_its_row_or_is_missing_is_red(self):
        rows = (judge_row("alpha judge", "hooks/judge.py", model="haiku", effort="xhigh"),)
        text = "def alpha(prompt):\n    return ['claude', '-p', '--model', 'haiku', '--effort', 'max', '--name', 'alpha judge']\n"
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": text}, rows))
        self.assertEqual(code, 1, "an argv effort that differs from its row passes: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "'--effort'")), "the argv effort is not named: %r" % out)
        # A command line that types `--model` and no `--effort` is red under the row's words. Its control is the same list on a row
        # that sets none, which passes.
        with self.subTest(flag="no --effort"):
            missing = "def alpha(prompt):\n    return ['claude', '-p', '--model', 'haiku', '--name', 'alpha judge']\n"
            code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": missing}, rows))
            self.assertEqual(code, 1, "an argv model with no effort flag on a row that sets xhigh passes: %r" % out)
            self.assertTrue(names_line(out, "hooks/judge.py", line_of(missing, "'--model'")), "the argv model is not named: %r" % out)
            none_rows = (judge_row("alpha judge", "hooks/judge.py", model="haiku", effort="model default: the call passes no effort"),)
            code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": missing}, none_rows))
            self.assertEqual((code, out), (0, ""), "an argv model with no effort flag on a row that sets none fails: %r" % out)

    def test_argv_model_in_one_word_that_differs_from_its_row_is_red(self):
        # `--model=opus` is one argument. Its model is read like the two-word form, so it differs from the row's haiku.
        rows = (judge_row("alpha judge", "hooks/judge.py", model="haiku"),)
        text = "def alpha(prompt):\n    return ['claude', '-p', '--model=opus', '--name', 'alpha judge']\n"
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": text}, rows))
        self.assertEqual(code, 1, "an argv model in one word that differs from its row passes: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "'--model=opus'")), "the one-word argv model is not named: %r" % out)

    def test_argv_effort_that_is_no_literal_is_unknown_and_exits_2(self):
        # The `--effort` value is a parameter, so the scan cannot read it. It cannot be compared with the row, so it is unknown, not a pass.
        rows = (judge_row("alpha judge", "hooks/judge.py", model="haiku", effort="xhigh"),)
        text = "def alpha(prompt, level):\n    return ['claude', '-p', '--model', 'haiku', '--effort', level, '--name', 'alpha judge']\n"
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": text}, rows))
        self.assertEqual(code, 2, "an argv effort that is no literal is not unknown: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "'--effort'")), "the unknown argv effort is not named: %r" % out)

    def test_spread_that_is_not_the_wrappers_own_is_unknown(self):
        # A spread of a value the function does not own cannot be read, so the call is unknown, never a pass.
        text = ("import decision_watch\n\n\ndef judge(prompt, rows):\n"
                "    return decision_watch.invoke_model(*rows, row='prose judge')\n")
        code, out = run_root(self.root(text))
        self.assertEqual(code, 2, "a spread that is not the wrapper's own is not unknown: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "invoke_model(")), "the unknown call is not named: %r" % out)

    def test_model_word_in_a_comment_docstring_test_file_or_testing_folder_or_flag_tuple_is_no_call(self):
        # A control: text that looks like a call is no call. Only the ast call counts, and test files are not scanned. A tuple of flag
        # names is no command line either: the word after `--model` is another flag, so it is no model.
        text = ('"""Docstring: decision_watch.invoke_model(prompt, model="haiku")."""\n'
                "import decision_watch\n\n"
                "# decision_watch.invoke_model(prompt, model='sonnet')\n")
        flags = 'FLAGS = ("--model", "--effort")\n'
        real = CALL % ", model='haiku'"
        code, out = run_root(judge_root({"hooks/notes.py": text, "hooks/flags.py": flags,
                                         "lint/test_judge.py": real, "testing/probe.py": real}))
        self.assertEqual((code, out), (0, ""), "a model word that is no call fails the check: %r" % out)

    def test_a_definition_of_invoke_model_is_not_a_call(self):
        # A control: a forwarding wrapper defines invoke_model; the calls that reach it are judged where they are made. The direct
        # forward, decision_watch.invoke_model(prompt, **kw) in a function named invoke_model, is the same kind of definition.
        text = "from decision_watch import invoke_model as home\n\n\ndef invoke_model(*args, **kwargs):\n    return home(*args, **kwargs)\n"
        direct = "import decision_watch\n\n\ndef invoke_model(prompt, **kw):\n    return decision_watch.invoke_model(prompt, **kw)\n"
        code, out = run_root(judge_root({"hooks/wrap.py": text, "hooks/direct.py": direct}))
        self.assertEqual((code, out), (0, ""), "a wrapper's definition is counted as a call: %r" % out)

    def test_wrapper_named_other_than_invoke_model_that_forwards_kwargs_is_unknown(self):
        # `ask` forwards its **kw to invoke_model, so the model its caller types reaches the call through no literal the scan can read.
        text = ("import decision_watch\n\n\ndef ask(prompt, **kw):\n    return decision_watch.invoke_model(prompt, **kw)\n\n\n"
                "def judge(prompt):\n    return ask(prompt, model='haiku', row='prose judge')\n")
        code, out = run_root(self.root(text))
        self.assertEqual(code, 2, "a forwarding wrapper of invoke_model is not unknown: %r" % out)
        self.assertTrue(names_line(out, "hooks/judge.py", line_of(text, "invoke_model(prompt, **kw)")),
                        "the forwarding call is not named file:line: %r" % out)

    def test_callable_of_invoke_model_is_no_call(self):
        # callable() tests a function and calls nothing, so its argument is no hand-off of invoke_model.
        code, out = run_root(self.root("import decision_watch\n\n\nLIVE = callable(decision_watch.invoke_model)\n"))
        self.assertEqual((code, out), (0, ""), "callable(invoke_model) is read as a call: %r" % out)

    def test_functools_wraps_of_invoke_model_is_no_call(self):
        # functools.wraps() copies a function's name and calls nothing, so its argument is no hand-off of invoke_model.
        text = ("import functools\n\nimport decision_watch\n\n\ndef tag(fn):\n    @functools.wraps(decision_watch.invoke_model)\n"
                "    def inner(*args, **kwargs):\n        return fn(*args, **kwargs)\n    return inner\n")
        code, out = run_root(self.root(text))
        self.assertEqual((code, out), (0, ""), "functools.wraps(invoke_model) is read as a call: %r" % out)

    def test_model_caller_passing_its_argv_model_is_no_call(self):
        # A control: the one model caller hands its own `model` argument to the subprocess; callers are judged, not it.
        text_home = "def invoke_model(prompt, model=None, effort=None):\n    return None\n\n\n"
        text = text_home + "def _run(prompt, model):\n    return ['claude', '-p', '--model', model]\n"
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/decision_watch.py": text}, (self.PROSE_ROW,)))
        self.assertEqual((code, out), (0, ""), "the model caller's own argv is flagged: %r" % out)
        # The same argv in a file that defines no invoke_model is no model caller. Its `model` is no literal, so it is unknown (exit 2).
        plain = "def _run(prompt, model):\n    return ['claude', '-p', '--model', model]\n"
        with self.subTest(file="defines no invoke_model"):
            self.assertNotIn("def invoke_model", plain)
            code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/other.py": plain}, (self.PROSE_ROW,)))
            self.assertEqual(code, 2, "an argv model parameter in a file with no invoke_model is not unknown: %r" % out)
            self.assertTrue(names_line(out, "hooks/other.py", line_of(plain, "'--model'")), "the unknown argv model is not named: %r" % out)
        # A helper of that file skips its `effort` parameter only while the parameter is untouched. One that assigns it or gives it a
        # typed default is not passed in silence. The untouched helper beside them stays clean.
        call = "    return ['claude', '-p', '--model', model, '--effort', effort]\n"
        for label, helper in (("assigns its effort parameter", "def _run(prompt, model, effort):\n    effort = effort or 'max'\n" + call),
                              ("gives its effort parameter a typed default", "def _run(prompt, model, effort='max'):\n" + call)):
            with self.subTest(helper=label):
                text = text_home + helper
                self.assertIn("def invoke_model", text)
                code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/decision_watch.py": text}, (self.PROSE_ROW,)))
                self.assertNotEqual(code, 0, "a helper that %s passes in silence: %r" % (label, out))
                self.assertTrue(names_line(out, "hooks/decision_watch.py", line_of(text, "'--effort'")), "the helper's effort is not named: %r" % out)
        untouched = text_home + "def _run(prompt, model, effort):\n" + call
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/decision_watch.py": untouched}, (self.PROSE_ROW,)))
        self.assertEqual((code, out), (0, ""), "a helper's untouched effort parameter is flagged: %r" % out)

    def test_bin_script_without_an_extension_is_scanned_for_its_argv_model(self):
        # bin/hook-cap-test runs `claude -p --model MODEL` with no invoke_model. It has no .py extension, so it is found by shebang.
        text = "#!/usr/bin/env python3\nMODEL = 'haiku'\ncmd = ['claude', '-p', '--model', MODEL]\n"
        code, out = run_root(self.root(text="x = 1\n", path="lint/other.py", extra={"bin/hook-cap-test": text}))
        self.assert_red_at(code, out, "bin/hook-cap-test", text, "--model")


class ModCopies(unittest.TestCase):
    """A mod cannot read the table, so the check compares its copy of the model with the row that names its file. The scanner
    reads the mod's source text, so it must respect strings, template literals and comments (building-scanner-respects-strings)."""
    MOD = "mods/plain-diff/hooks/register.mjs"
    ROW = "| plain-diff mod note (`%s`, one call per file) | haiku, set in the call | none set: the call passes no effort field |" % MOD

    def mod(self, model="'haiku'", lines=(), call="$.model.complete", extra=""):
        """A mod source whose one call is `call` (its spelling), with `extra` (`key: value, `) before its prompt."""
        return ("export default function register($) {\n" + "".join(line + "\n" for line in lines)
                + "  return %s({ model: %s, %sprompt: 'p', maxTokens: 20 });\n}\n" % (call, model, extra))

    def run_mod(self, text, rows=(ROW,)):
        return run_root(judge_root({self.MOD: text}, rows))

    def test_mod_copy_that_differs_from_its_row_is_red(self):
        # Both spellings of the call: `?.` is optional chaining on the same `model` property, so a copy typed through it is read too.
        for call, model in (("$.model.complete", "'sonnet'"), ("$.model?.complete", "'opus'")):
            with self.subTest(call=call):
                text = self.mod(model, call=call)
                code, out = self.run_mod(text)
                self.assertEqual(code, 1, "a mod copy that differs from its row passes, spelled %s: %r" % (call, out))
                self.assertTrue(names_line(out, self.MOD, line_of(text, call + "(")), "the mod call %s is not named: %r" % (call, out))

    def test_mod_copy_equal_to_its_row_passes(self):
        # A control: the copy matches the row. A value that holds `effort` and "none" types no effort: `effort` there is one branch
        # of a ternary, not an entry of the call, so the call passes.
        self.assertEqual(self.run_mod(self.mod("'haiku'")), (0, ""))
        out = self.run_mod(self.mod("'haiku'", extra='why: ok ? effort : "none", '))
        self.assertEqual(out, (0, ""), "a ternary that names effort and none is read as a typed effort: %r" % (out,))

    def test_mod_call_whose_effort_differs_from_its_row_is_red(self):
        # ROW's effort cell says none set, so its call passes no effort field. A call that types `effort` is red under each spelling
        # of its key: bare, quoted and computed. The control beside it is test_mod_copy_equal_to_its_row_passes: the same call with no
        # effort field passes. Shorthand `effort,` holds no literal, so the call is unknown (exit 2), never read as none typed.
        for spelling in ("effort: 'max', ", '"effort": "max", ', '["effort"]: "max", '):
            with self.subTest(spelling=spelling):
                text = self.mod("'haiku'", extra=spelling)
                code, out = self.run_mod(text)
                self.assertEqual(code, 1, "a mod call that types an effort as %r on a row that sets none passes: %r" % (spelling, out))
                self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)
        with self.subTest(spelling="shorthand"):
            text = self.mod("'haiku'", extra="effort, ")
            code, out = self.run_mod(text)
            self.assertNotEqual(code, 0, "a mod call whose effort is shorthand is read as none typed and passes: %r" % out)
            self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)
        # The converse: a row that sets xhigh holds the call to type it, so a call with no effort field is red. Its control is
        # test_mod_copy_equal_to_its_row_passes: the same call against ROW, whose cell says none set, passes.
        with self.subTest(spelling="no effort field, on a row that sets xhigh"):
            xhigh_row = "| plain-diff mod note (`%s`, one call per file) | haiku, set in the call | xhigh |" % self.MOD
            text = self.mod("'haiku'")
            code, out = self.run_mod(text, rows=(xhigh_row,))
            self.assertEqual(code, 1, "a mod call with no effort field on a row that sets xhigh passes: %r" % (out,))
            self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)

    def test_mod_call_naming_no_row_is_red(self):
        text = self.mod("'haiku'")
        code, out = self.run_mod(text, rows=())
        self.assertEqual(code, 1, "a mod call with no row passes: %r" % out)
        self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)

    def test_comment_opener_inside_a_string_does_not_hide_the_mod_call(self):
        # `//` and `/*` inside a string are text: an opener there must open no comment that hides the call after it.
        for line, opener in (('  const url = "http://example.test";', "//"), ('  const glob = "src/*.js";', "/*")):
            with self.subTest(opener=opener):
                text = self.mod("'sonnet'", lines=(line,))
                code, out = self.run_mod(text)
                self.assertEqual(code, 1, "a `%s` inside a string hides the mod call: %r" % (opener, out))
                self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)

    def test_lone_quote_in_a_comment_does_not_hide_the_mod_call(self):
        text = self.mod("'sonnet'", lines=("  // don't send this text",))
        code, out = self.run_mod(text)
        self.assertEqual(code, 1, "a lone quote in a comment hides the mod call: %r" % out)
        self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)

    def test_lone_quote_in_template_text_does_not_hide_the_mod_call(self):
        # The apostrophe is text of a template literal, so it opens no string: the call after it on the same line is read.
        text = ("export default function register($) {\n"
                "  const doc = `don't`; const r = $.model.complete({ model: 'sonnet', prompt: 'p', maxTokens: 20 });\n"
                "  return r;\n}\n")
        code, out = self.run_mod(text)
        self.assertEqual(code, 1, "a lone quote in a template's text hides the mod call on its line: %r" % out)
        self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)

    def test_model_call_text_in_a_multi_line_template_literal_is_no_call(self):
        # A control: the call's text inside a template literal is data, not a call.
        text = ("export default function register($) {\n  const doc = `\n  $.model.complete({ model: 'sonnet' })\n`;\n"
                "  return doc;\n}\n")
        self.assertEqual(self.run_mod(text, rows=()), (0, ""))

    def test_slash_after_an_operand_divides_and_the_call_on_its_line_is_read(self):
        # `n / 2`, `(m) / 3`, `10 / 5` and `{} / 2` are divisions, not regexes: the call that follows each on its line is read.
        # A `/` after `}` divides: a scan that reads it as a regex hides the call after it.
        for divide in ("const ratio = n / 2;", "const half = (m) / 3;", "const tenth = 10 / 5;", "const ratio = {} / 2;",
                       "const ratio = {} / 2 / 3;"):
            with self.subTest(divide=divide):
                text = ("export default function register($) {\n"
                        "  %s const r = $.model.complete({ model: 'sonnet', prompt: 'p', maxTokens: 20 });\n"
                        "  return r;\n}\n" % divide)
                code, out = self.run_mod(text)
                self.assertEqual(code, 1, "a division hides the mod call on its line (%s): %r" % (divide, out))
                self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")),
                                "the mod call is not named (%s): %r" % (divide, out))

    def test_regex_after_an_arrow_does_not_hide_the_mod_call(self):
        # `=> /re/` opens a regex literal, so its backticks are text. Read as a division, they open a template that hides the call.
        text = ("export default function register($) {\n  const isFence = line => /^```/.test(line);\n"
                "  return $.model.complete({ model: 'sonnet', prompt: 'p', maxTokens: 20 });\n}\n")
        code, out = self.run_mod(text)
        self.assertEqual(code, 1, "a regex after an arrow hides the mod call: %r" % out)
        self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)

    def test_call_inside_a_template_substitution_is_read(self):
        # The code of a template's ${} is code, so a call in it is read and compared with its row.
        text = ("export default function register($) {\n"
                "  const doc = `ask ${ $.model.complete({ model: 'sonnet', prompt: 'p', maxTokens: 20 }) } now`;\n"
                "  return doc;\n}\n")
        code, out = self.run_mod(text)
        self.assertEqual(code, 1, "a call in a template's ${} is not read: %r" % out)
        self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the mod call is not named: %r" % out)

    def test_mod_model_from_a_variable_is_unknown(self):
        text = self.mod("out.model")
        code, out = self.run_mod(text)
        self.assertEqual(code, 2, "a mod model that is a variable is not unknown: %r" % out)
        self.assertTrue(names_line(out, self.MOD, line_of(text, "$.model.complete(")), "the unknown mod call is not named: %r" % out)


class SettingsCopies(unittest.TestCase):
    """settings.json env cannot be read by a judge; its copy of the agent model is compared with its row."""
    ROW = "| `CLAUDE_CODE_SUBAGENT_MODEL` | sonnet | n/a |"

    def run_env(self, model):
        return run_root(judge_root({"settings.json": '{"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "%s"}}\n' % model}, (self.ROW,)))

    def test_settings_env_that_differs_from_its_row_is_red(self):
        code, out = self.run_env("haiku")
        self.assertEqual(code, 1, "a settings env that differs from its row passes: %r" % out)
        self.assertTrue(names(out, "settings.json"), "the settings env is not named: %r" % out)

    def test_settings_env_equal_to_its_row_passes(self):
        # A control: the copy matches the row.
        self.assertEqual(self.run_env("sonnet"), (0, ""))


class JudgeRowFiles(unittest.TestCase):
    def test_judge_row_whose_file_is_gone_is_red(self):
        root = judge_root({PROSE_FILE: "x = 1\n"}, (judge_row("gone judge", "hooks/gone_judge.py"),))
        code, out = run_root(root)
        self.assertEqual(code, 1, "a judge row whose file is gone passes: %r" % out)
        self.assertTrue(names(out, "agent-model-cap.md", "hooks/gone_judge.py"), "the gone row is not named: %r" % out)

    def test_judge_row_whose_effort_cell_is_a_typo_is_red(self):
        # `xhgih` is neither an effort level nor a no-effort cell. The guard would read it as no effort, so the typo would change the call
        # in silence. The row's file exists and its call names the row and types nothing, so the cell is the one thing that can fail.
        text = CALL % ", row='typo judge'"
        rows = (judge_row("typo judge", "hooks/typo_judge.py", model="haiku", effort="xhgih"),)
        code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/typo_judge.py": text}, rows))
        self.assertEqual(code, 1, "a judge row whose effort cell is a typo passes: %r" % out)
        self.assertIn("xhgih", out, "the typo cell is not named: %r" % out)
        # The control: each cell that the guard reads passes the same call.
        for cell in ("xhigh", "model default: the call passes no effort", "none set: the call passes no effort"):
            with self.subTest(cell=cell):
                rows = (judge_row("typo judge", "hooks/typo_judge.py", model="haiku", effort=cell),)
                code, out = run_root(judge_root({PROSE_FILE: "x = 1\n", "hooks/typo_judge.py": text}, rows))
                self.assertEqual((code, out), (0, ""), "a judge row whose effort cell is %r fails: %r" % (cell, out))


class UnreadableInputs(unittest.TestCase):
    """A source file or settings.json that is present and cannot be read is unknown (exit 2) and named. Each case takes its
    readable control first: the same folder with the file readable, or with no settings.json, passes."""
    ROW = judge_row("prose judge", PROSE_FILE)

    def test_source_file_that_cannot_be_read_is_unknown_and_exits_2(self):
        root = judge_root({PROSE_FILE: "x = 1\n", "hooks/judge.py": "x = 1\n"}, (self.ROW,))
        self.assertEqual(run_root(root), (0, ""), "the readable control folder fails the check")
        path = os.path.join(root, "hooks", "garbled.py")
        with open(path, "wb") as handle:
            handle.write(b"x = '\xff'\n")
        with self.assertRaises(UnicodeDecodeError):  # the fixture: the file is not UTF-8, so it cannot be read as text
            with open(path, encoding="utf-8-sig") as handle:
                handle.read()
        code, out = run_root(root)
        self.assertEqual(code, 2, "a source file that cannot be read passes the check: %r" % out)
        self.assertIn("hooks/garbled.py", out, "the unreadable source file is not named: %r" % out)

    def test_markdown_file_that_cannot_be_read_is_unknown_and_exits_2(self):
        # A Markdown file whose text is not UTF-8 cannot be read, so its sentences cannot be read: unknown, named, exit 2. The prose
        # reader runs only under run_names, which patches the repository too, as this check's own run does; run_root does not reach it.
        # The control is the same folder with the file readable.
        root = names_root({"docs/guide.md": "Nothing here.\n"})
        self.assertEqual(run_names(root, entries=()), (0, ""), "the readable control folder fails the check")
        with open(os.path.join(root, "docs", "garbled.md"), "wb") as handle:
            handle.write(b"Notes \xff\xfe\x80 not text.\n")
        code, out = run_names(root, entries=())
        self.assertEqual(code, 2, "a Markdown file that cannot be read passes the check: %r" % out)
        self.assertTrue(names(out, "docs/garbled.md", "cannot be read"), "the unreadable Markdown file is not named: %r" % out)

    def test_unreadable_settings_json_is_unknown_and_exits_2(self):
        root = judge_root({PROSE_FILE: "x = 1\n"}, (self.ROW,))
        settings = os.path.join(root, "settings.json")
        with open(settings, "w", encoding="utf-8") as handle:
            handle.write("{}\n")
        self.assertEqual(run_root(root), (0, ""), "a readable settings.json with no env fails the check")
        for label, data in (("malformed JSON", b'{"env": {'), ("not UTF-8", b'{"env": "\xff"}')):
            with self.subTest(label=label):
                with open(settings, "wb") as handle:
                    handle.write(data)
                code, out = run_root(root)
                self.assertEqual(code, 2, "an unreadable settings.json passes the check, %s: %r" % (label, out))
                self.assertIn("settings.json", out, "the unreadable settings.json is not named, %s: %r" % (label, out))


class NamedExceptions(unittest.TestCase):
    """exception_problems: each entry of NO_POINTER_EXCEPTIONS is a copy that no pointer can keep equal to its row. The check
    fails an entry whose file, name or row is gone, and a constant whose value differs from its row, each as file:line.
    A fixture folder holds one file. The constant sits on line 201, after 200 filler lines, so the file:line the check
    prints is checked, not just its text. The entries and rows are passed in, so each case fixes one thing. A copy that
    cannot be a pointer is a named exception, kept in line by this check."""
    KEY = "judge fallback"
    FILE = "hooks/guard_agent_spawn.py"  # the entries' own spelling: a forward slash, as the check's messages print it
    MODEL = (FILE, "JUDGE_FALLBACK_MODEL", "no pointer can work there", KEY, "model")
    EFFORT = (FILE, "JUDGE_FALLBACK_EFFORT", "no pointer can work there", KEY, "effort")
    ROWS = {KEY: ("haiku", "xhigh")}

    @staticmethod
    def source(model="'haiku'", effort="'xhigh'", names=("model", "effort")):
        lines = ["# filler %03d" % number for number in range(200)]
        if "model" in names:
            lines.append("JUDGE_FALLBACK_MODEL = %s" % model)
        if "effort" in names:
            lines.append("JUDGE_FALLBACK_EFFORT = %s" % effort)
        return "\n".join(lines) + "\n"

    def problems(self, text, entries, rows=None, rel=FILE):
        root = tempfile.mkdtemp(dir=RUN_FOLDER)
        if text is not None:
            write_files(root, {rel: text})
        with mock.patch.object(C, "ROOT", root):
            return C.exception_problems(self.ROWS if rows is None else rows, entries)

    def test_equal_model_and_effort_pass(self):
        # A control: both constants equal their row, so no line is said.
        self.assertEqual(self.problems(self.source(), (self.MODEL, self.EFFORT)), [])

    def test_model_that_differs_from_its_row_is_red_with_file_and_line(self):
        text = self.source(model="'sonnet'")
        problems = self.problems(text, (self.MODEL,))
        line = line_of(text, "JUDGE_FALLBACK_MODEL =")[0]
        self.assertEqual(len(problems), 1, "a model that differs from its row gives %r" % problems)
        self.assertTrue(problems[0].startswith("%s:%d: " % (self.FILE, line)),
                        "the differing model is not named file:line %s:%d: %r" % (self.FILE, line, problems))

    def test_effort_that_differs_from_its_row_is_red_with_file_and_line(self):
        text = self.source(effort="'low'")
        problems = self.problems(text, (self.EFFORT,))
        line = line_of(text, "JUDGE_FALLBACK_EFFORT =")[0]
        self.assertEqual(len(problems), 1, "an effort that differs from its row gives %r" % problems)
        self.assertTrue(problems[0].startswith("%s:%d: " % (self.FILE, line)),
                        "the differing effort is not named file:line %s:%d: %r" % (self.FILE, line, problems))

    def test_gone_name_is_red_and_names_the_constant(self):
        text = self.source(names=("effort",))
        problems = self.problems(text, (self.MODEL,))
        self.assertEqual(len(problems), 1, "a gone name gives %r" % problems)
        self.assertTrue("JUDGE_FALLBACK_MODEL" in problems[0] and "is gone from" in problems[0] and self.FILE in problems[0],
                        "the gone name is not said: %r" % problems)

    def test_gone_file_is_red_and_names_the_file(self):
        problems = self.problems(None, (self.MODEL,))
        self.assertEqual(len(problems), 1, "a gone file gives %r" % problems)
        self.assertTrue("cannot be read" in problems[0] and self.FILE in problems[0],
                        "the gone file is not said: %r" % problems)

    def test_gone_row_is_red_and_names_the_row(self):
        problems = self.problems(self.source(), (self.MODEL,), rows={})
        self.assertEqual(len(problems), 1, "a gone row gives %r" % problems)
        self.assertTrue("does not hold" in problems[0] and self.KEY in problems[0],
                        "the gone row is not said: %r" % problems)


def overlay_without_rows(paths):
    """This repository with its model record's rows for `paths` taken out. Every other folder and file is a symlink to the real
    one, so the check reads the real tree. The scanner must follow symlinked folders. A row for one of `paths` is what a
    builder adds, so the case stays red-capable after the builder lands the rows."""
    root = tempfile.mkdtemp(dir=RUN_FOLDER)
    real_docs = os.path.join(ROOT, "docs")
    for entry in os.listdir(ROOT):
        if not entry.startswith(".") and entry != "docs":
            os.symlink(os.path.join(ROOT, entry), os.path.join(root, entry))
    os.makedirs(os.path.join(root, "docs"))
    for entry in os.listdir(real_docs):
        if entry != "decisions":
            os.symlink(os.path.join(real_docs, entry), os.path.join(root, "docs", entry))
    decisions = os.path.join(root, "docs", "decisions")
    os.makedirs(decisions)
    real_decisions = os.path.join(real_docs, "decisions")
    for entry in os.listdir(real_decisions):
        if entry != "agent-model-cap.md":
            os.symlink(os.path.join(real_decisions, entry), os.path.join(decisions, entry))
    with open(os.path.join(ROOT, RECORD_RELPATH), encoding="utf-8") as handle:
        kept = [line for line in handle.read().splitlines(keepends=True)
                if not any("`%s`" % path in line for path in paths)]
    with open(os.path.join(decisions, "agent-model-cap.md"), "w", encoding="utf-8") as handle:
        handle.write("".join(kept))
    return root


class FourWithNoRow(unittest.TestCase):
    """The four calls with no row are red today, by name, on the real tree (the coordinator's ruling: they stay red until their
    rows exist). Only the record is changed, so the case reads the real code."""

    def test_real_tree_names_each_call_that_has_no_row(self):
        code, out = run_root(overlay_without_rows(FOUR_UNROWED))
        self.assertEqual(code, 1, "the real tree with no rows for the four passes or is unknown: %r" % out)
        for path in FOUR_UNROWED:
            with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
                text = handle.read()
            needle = "--model" if path.startswith("bin/") else "invoke_model("
            numbers = line_of(text, needle)
            self.assertTrue(numbers, "%s holds no %s, so this case has no call to name: the judge moved, or its call changed" % (path, needle))
            self.assertTrue(names_line(out, path, numbers), "the real call in %s is not named: %r" % (path, out))


# ---- THE MODEL NAMES OUTSIDE THE TABLE. Decision agent-model-cap. Each
# case runs main() on a throwaway folder, as this repository, because judge_call_problems runs the name and prose readers only in
# this repository. `entries` replaces the exception list the readers default to; None keeps the real NO_POINTER_EXCEPTIONS. A
# control names a sentinel red line in the same run, so it proves the readers ran before it reads a pass.
SENTINEL_MODEL = ("hooks/sentinel_probe.py", "SENTINEL_MODEL = 'sonnet'\n")
LIST_READERS = ("exception_problems", "model_name_problems", "prose_model_problems")
MOD_JUDGE = "mods/judge-probe/hooks/register.mjs"
MOD_ROW = "| judge probe mod note (`%s`, one call per file) | haiku, set in the call | none set: the call passes no effort field |" % MOD_JUDGE
MOD_CALL = "  return $.model.complete({ model: 'haiku', prompt: 'p', maxTokens: 20 });\n"
PROSE_ROW = judge_row("prose judge", PROSE_FILE)


def run_names(root, entries=None):
    """main() over a fixture folder as this repository: (code, stdout). A reader the check lacks is skipped, so an older check
    fails by its exit code and not by AttributeError."""
    out = io.StringIO()
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(C, "ROOT", root))
        stack.enter_context(mock.patch.object(C, "THIS_REPO", os.path.realpath(root)))
        stack.enter_context(mock.patch.object(C._guard, "role_list_drift", lambda pointer_root: [], create=True))
        for name in LIST_READERS:
            reader = getattr(C, name, None)
            if reader is not None and entries is not None and reader.__defaults__:
                stack.enter_context(mock.patch.object(reader, "__defaults__", (entries,)))
        stack.enter_context(contextlib.redirect_stdout(out))
        code = C.main([])
    return code, out.getvalue()


def names_root(files, rows=(), record_extra=""):
    """A throwaway repository folder: judge_root with the PROSE_FILE every judge row names, the layout extras that mark it rolled out (so
    layout.path reads docs/plans and the other docs paths), and `record_extra` appended to the model record."""
    root = judge_root({PROSE_FILE: "x = 1\n", **files}, rows)
    if record_extra:
        with open(os.path.join(root, RECORD_RELPATH), "a", encoding="utf-8") as handle:
            handle.write(record_extra)
    write_files(root, {os.path.join(".claude", "layout-extras.json"): '{"rolled-out": true, "kinds": {}}\n'})
    return root


def py_sized(body, filler):
    """`body` after `filler` comment lines, so a red sits on the last line of a full-size file."""
    return "".join("# %s\n" % line for line in filler) + body


def prose_sized(body, filler):
    """`body` after `filler` lines of a paragraph and a blank line, so its sentence is a chunk of its own on its own line."""
    return ("\n".join(filler) + "\n\n" if filler else "") + body


class ModelNameRed(unittest.TestCase):
    """Each red names its file and line. A Python name, a mod's name, a JSON, YAML or settings value, a stale list entry and a live
    sentence are each red, at the short and the full-size state."""

    def red_at(self, path, text, needle, entries=None, rows=(), extra=None, words=()):
        code, out = run_names(names_root({path: text, **(extra or {})}, rows), entries=entries)
        self.assertEqual(code, 1, "the check passes a model name outside the table: %r" % out)
        self.assertTrue(names_line(out, path, line_of(text, needle)), "the name is not named as file:line: %r" % out)
        for word in words:
            self.assertTrue(any(path in line and word in line for line in out.splitlines()),
                            "the red of %s does not name %r: %r" % (path, word, out))

    def test_whole_model_name_in_python_is_red(self):
        # A bare family word under a name that hints a model (JUDGE_MODEL) is a model name. A bare word under a name with no hint is
        # text, and its control is in test_opus_off_slug_is_no_name. Each row runs at the short and the full-size state. Its red names
        # the `_words(...)` list, the one place a word that only ranks a model is exempted (WORD_FIX).
        for size, filler in SIZES:
            for text, needle in (("DEFAULT_JUDGE = 'sonnet'\n", "DEFAULT_JUDGE"), ("JUDGE_MODEL = 'haiku'\n", "JUDGE_MODEL")):
                with self.subTest(size=size, text=text):
                    self.red_at("hooks/default_probe.py", py_sized(text, filler), needle, entries=(), words=("_words",))

    def test_claude_model_id_in_python_is_red(self):
        # The hyphenated id is one whole name, and a claude- id is a model under any name. Red on the commit before the reader read
        # it whole. Each row runs at the short and the full-size state.
        for size, filler in SIZES:
            for text, needle in (("JUDGE_MODEL = 'claude-haiku-5-5'\n", "JUDGE_MODEL"), ("POEM = 'claude-haiku-5-5'\n", "POEM")):
                with self.subTest(size=size, text=text):
                    self.red_at("hooks/id_probe.py", py_sized(text, filler), needle, entries=())

    def test_model_name_in_a_mod_outside_its_call_is_red(self):
        # The scanner respects strings and comments: a `//` inside a string and a lone quote in a comment hide nothing.
        text = ("export default function register($) {\n  const url = \"http://example.test\";\n  // don't send this text\n"
                "  const JUDGE = 'sonnet';\n" + MOD_CALL + "}\n")
        self.red_at(MOD_JUDGE, text, "const JUDGE", entries=(), rows=(MOD_ROW,))

    def test_quoted_model_in_json_is_red_at_its_line(self):
        self.red_at("cfg/probe.json", '{\n  "model": "haiku"\n}\n', '"haiku"', entries=())

    def test_quoted_model_in_yaml_is_red_at_its_line(self):
        # A `#` inside a quoted string, and `a#b`, open no comment, so the model name after either is a value and is red at its
        # line. A typed name with no quote (`model: opus`) is a value too, and so is the word after `--model` in a shell file, and
        # a `#` inside a quoted string does not hide it. Each row runs at the short and the full-size state.
        rows = ('model: "sonnet"', 'note: "a # b", model: "sonnet"', 'note: a#b, model: "sonnet"', "model: opus")
        for size, filler in SIZES:
            for row in rows:
                with self.subTest(size=size, row=row):
                    self.red_at(".github/workflows/probe.yml", py_sized("name: probe\n%s\n" % row, filler), row, entries=())
            for body in ('claude -p --model haiku "$PROMPT"', 'note="a # --model haiku"'):
                with self.subTest(size=size, row=body):
                    self.red_at("scripts/probe.sh", py_sized(body + "\n", filler), body, entries=())

    def test_settings_key_outside_the_table_is_red(self):
        code, out = run_names(names_root({"settings.json": '{"env": {"NEW_JUDGE_MODEL": "haiku"}}\n'}), entries=())
        self.assertEqual(code, 1, "a settings key that names a model outside the table passes: %r" % out)
        self.assertTrue(names(out, "settings.json", "NEW_JUDGE_MODEL"), "the settings key is not named: %r" % out)

    def test_top_level_settings_key_outside_the_table_is_red(self):
        code, out = run_names(names_root({"settings.json": '{"newJudgeModel": "haiku"}\n'}), entries=())
        self.assertEqual(code, 1, "a top-level settings key that names a model outside the table passes: %r" % out)
        self.assertTrue(names(out, "settings.json", "newJudgeModel"), "the settings key is not named: %r" % out)

    def test_listed_top_level_settings_key_with_another_value_is_red(self):
        # Each listed key is compared with its row, and a copy that differs is red with its value and its row. Two kinds of entry:
        # an own-name entry (the key is its own row: fallbackModel), and an upper-case env key whose row is another key
        # (CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL reads CLAUDE_CODE_SUBAGENT_MODEL's row). The own-name marker is spelled here as a
        # literal: the check's constant is new, and a read of it fails the case as a crash on the old code that lacks it.
        own_name = "its own name"
        cases = (("fallbackModel", own_name, '{"fallbackModel": "haiku"}\n', "| `fallbackModel` | sonnet | n/a |"),
                 ("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL",
                  '{"env": {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": "haiku"}}\n', "| `CLAUDE_CODE_SUBAGENT_MODEL` | sonnet | n/a |"))
        for name, key, text, row in cases:
            with self.subTest(name=name):
                entries = (("settings.json", name, "the app reads the key before any code runs", key, "call scan"),)
                code, out = run_names(names_root({"settings.json": text}, rows=(row,)), entries=entries)
                self.assertEqual(code, 1, "a listed settings key with another value passes: %r" % out)
                self.assertTrue(names(out, "settings.json", name, "haiku", "sonnet"),
                                "the listed key is not named with its value and its row: %r" % out)

    def test_stale_word_entry_is_red(self):
        code, out = run_names(names_root({"hooks/ok_probe.py": "NAME = 'haiku'\n"}),
                              entries=(("hooks/ok_probe.py", "NAME:sonnet", "why", "-", "word"),))
        self.assertEqual(code, 1, "a word entry whose word is gone passes: %r" % out)
        self.assertTrue(names(out, "hooks/ok_probe.py", "stale"), "the stale word entry is not named: %r" % out)

    def test_new_constant_or_function_holding_a_model_in_a_word_entry_file_is_red(self):
        # A word entry names one scope of its file (FLOOR_WORD in hooks/guard_rule9.py). A new constant or a new function in that
        # same file that holds a model word is outside the entry, so it is red at its line. The entry's own family is no exemption
        # for another scope: haiku under a new name is red too, so the lookup keys on the scope as well as the family. Each shape
        # runs at the short and the full-size state.
        entries = (("hooks/guard_rule9.py", "FLOOR_WORD:haiku", "why", "-", "word"),)
        for size, filler in SIZES:
            for body, needle in (("FLOOR_WORD = 'haiku'\nNEW_DEFAULT_MODEL = 'sonnet'\n", "NEW_DEFAULT_MODEL"),
                                 ("FLOOR_WORD = 'haiku'\n\n\ndef new_fallback():\n    return 'sonnet'\n", "return 'sonnet'"),
                                 ("FLOOR_WORD = 'haiku'\nNEW_FLOOR_MODEL = 'haiku'\n", "NEW_FLOOR_MODEL"),
                                 ("FLOOR_WORD = 'haiku'\n\n\ndef new_floor():\n    return 'haiku'\n", "return 'haiku'")):
                with self.subTest(size=size, needle=needle):
                    self.red_at("hooks/guard_rule9.py", py_sized(body, filler), needle, entries=entries)

    def test_stale_file_entry_is_red(self):
        entries = (("hooks/gone_probe.py", "JUDGE_MODEL", "why", "prose judge", "model"),)
        code, out = run_names(names_root({}, rows=(PROSE_ROW,)), entries=entries)
        self.assertEqual(code, 1, "an entry whose file is gone passes: %r" % out)
        self.assertTrue(names(out, "hooks/gone_probe.py", "cannot be read"), "the stale file entry is not named: %r" % out)

    def test_stale_row_entry_is_red(self):
        entries = (("hooks/judge_probe.py", "JUDGE_MODEL", "why", "no such row", "model"),)
        code, out = run_names(names_root({"hooks/judge_probe.py": "JUDGE_MODEL = 'haiku'\n"}, rows=(PROSE_ROW,)), entries=entries)
        self.assertEqual(code, 1, "an entry whose row is gone passes: %r" % out)
        self.assertTrue(names(out, "no such row"), "the stale row entry is not named: %r" % out)

    def test_stale_constant_entry_is_red(self):
        entries = (("hooks/judge_probe.py", "JUDGE_MODEL", "why", "prose judge", "model"),)
        code, out = run_names(names_root({"hooks/judge_probe.py": "OTHER = 'haiku'\n"}, rows=(PROSE_ROW,)), entries=entries)
        self.assertEqual(code, 1, "an entry whose constant is gone passes: %r" % out)
        self.assertTrue(names(out, "hooks/judge_probe.py", "JUDGE_MODEL", "gone"), "the stale constant entry is not named: %r" % out)

    def test_stale_sentence_entry_is_red(self):
        code, out = run_names(names_root({"README.md": "Nothing here.\n"}),
                              entries=(("README.md", "The builder runs haiku", "why", "-", "prose"),))
        self.assertEqual(code, 1, "a prose entry whose sentence is gone passes: %r" % out)
        self.assertTrue(names(out, "README.md", "stale"), "the stale sentence entry is not named: %r" % out)

    def test_live_sentence_saying_a_design_reviewer_runs_a_model_is_red(self):
        # A live sentence that says which model a role or judge runs is red, in the forms the prose reader reads: a role that
        # runs a model, alone or in a list of roles that lift Opus; `the refuter model is Opus`; `reviewers move to Sonnet`;
        # `Opus runs only for Plan`; a cited sentence whose cite comes after the statement; and a model word outside quotes
        # beside a quoted one, which a quote does not excuse.
        rows = (("The design reviewer runs Opus.\n", "The design reviewer"),
                ("Plan, the designer, the design reviewer, the refuter lift Opus only.\n", "lift Opus only"),
                ("The refuter model is Opus.\n", "The refuter model"),
                ("Reviewers move to Sonnet at high effort.\n", "Reviewers move"),
                ("Reviewers run Opus (item 127).\n", "Reviewers run Opus"),
                ("Opus runs only for Plan and the designer.\n", "Opus runs only"),
                ("Each lane runs Sonnet at high effort (owner, 2026-12-05).\n", "Each lane runs"),
                ('The reviewer runs Sonnet, not "opus".\n', "The reviewer runs Sonnet"),
                ('Reviewers run Opus; the row says "sonnet".\n', "Reviewers run Opus"),
                # The control beside the benchmark sentence: a named role that runs Opus stays red, so the fix that reads
                # `Claude` as no role does not read every subject as no role.
                ("The refuter runs Opus.\n", "The refuter runs Opus"))
        for size, filler in SIZES:
            for sentence, needle in rows:
                with self.subTest(size=size, sentence=sentence):
                    self.red_at("docs/guide.md", prose_sized(sentence, filler), needle, entries=())

    def test_live_sentence_saying_a_judge_runs_a_model_is_red(self):
        self.red_at("docs/guide.md", "The judge runs haiku through the call.\n", "The judge runs", entries=())

    def test_pronoun_after_a_role_that_runs_a_model_is_red(self):
        # "It" takes the role that stands before it in the same paragraph as its subject. The second sentence has no subject of its
        # own, so only the pronoun reader makes it a statement: a pass here means that reader did not run.
        for size, filler in SIZES:
            with self.subTest(size=size):
                self.red_at("docs/guide.md", prose_sized("The builder starts first. It runs Haiku.", filler), "It runs Haiku", entries=())

    def test_live_sentence_under_the_ruling_heading_is_red(self):
        # `## The ruling` is a live section, not history, so the statement under it is read. Only a history heading exempts a
        # sentence (test_history_heading_is_no_prose, whose `## History` is clean).
        for size, filler in SIZES:
            with self.subTest(size=size):
                self.red_at("docs/guide.md", prose_sized("## The ruling\n\nThe builder runs haiku.\n", filler), "The builder runs haiku",
                            entries=())

    def test_undated_sentence_after_a_rule_comment_is_red(self):
        # A rule's `<!-- rule:x -->` ends the sentence before it. The dated sentence ahead of it names no model, so the statement after
        # the comment is read on its own. It has no date of its own, so it is live and red.
        text = "On 2026-12-12 the owner ruled it.<!-- rule:x --> The reviewer runs haiku.\n"
        for size, filler in SIZES:
            with self.subTest(size=size):
                self.red_at("docs/guide.md", prose_sized(text, filler), "The reviewer runs haiku", entries=())


class ModelNameControls(unittest.TestCase):
    """Each control passes: a name that is no model name, or a sentence that is history or a held item. Each run also names the
    sentinel, so a pass is a pass of the readers and not a reader that never ran."""

    def clean(self, files, entries=(), rows=(), extra_absent=(), record_extra=""):
        files = {SENTINEL_MODEL[0]: SENTINEL_MODEL[1], **files}
        code, out = run_names(names_root(files, rows, record_extra=record_extra), entries=entries)
        self.assertEqual(code, 1, "the sentinel is not named, so the readers did not run: %r" % out)
        self.assertTrue(names(out, SENTINEL_MODEL[0], "sonnet"), "the sentinel line is not named: %r" % out)
        for path in (*files, *extra_absent):
            if path != SENTINEL_MODEL[0]:
                self.assertFalse(any(path in line for line in out.splitlines()), "%s is named, and it is a control: %r" % (path, out))

    def test_docstring_comment_and_message_naming_a_model_are_no_name(self):
        self.clean({"hooks/notes_probe.py": '"""Judges run sonnet, see claude-haiku-5-5."""\n# MODEL = "sonnet"\n'
                                            'print("use claude-haiku-5-5 or sonnet")\n'})

    def test_opus_off_slug_is_no_name(self):
        # A bare family word under a name with no model hint is text: POEM = "haiku" is a poem, not a model.
        self.clean({"hooks/slug_probe.py": "SLUG = 'opus-off'\n", "hooks/poem_probe.py": 'POEM = "haiku"\n',
                    "docs/guide.md": "The reviewer runs opus-off mode.\n"})

    def test_dated_ruling_sentence_is_no_prose(self):
        # A sentence that a date opens, and a model word that is no live statement: a past tense (`ran on Haiku`), a model
        # word that names where a result was measured (`pass on Opus 4.6`, `Claude runs Opus 4.6 on the benchmark`), or a
        # comparison (`shorter than on Opus`). Each runs at its own subtest, so a red names its sentence.
        for sentence in ("On 2026-12-12 the reviewer runs sonnet.\n", "On 2026-12-12 the reviewer runs Sonnet.\n",
                         "Its tests pass on Opus 4.6 and on Sonnet 4.6.\n", "Output on Haiku is shorter than on Opus.\n",
                         "The reviewer ran on Haiku and missed the bug.\n", "Claude runs Opus 4.6 on the benchmark.\n"):
            with self.subTest(sentence=sentence):
                self.clean({"docs/guide.md": sentence})

    def test_quoted_model_word_is_no_prose(self):
        # A model word in quotes names a model and states none: `The reviewer runs "opus" only.` is clean. A word outside the quotes
        # states one even beside a quoted word, as in `Reviewers run Sonnet, not "opus".`, which ModelNameRed reads as red.
        self.clean({"docs/guide.md": 'The reviewer runs "opus" only.\n'})

    def test_typed_phrase_naming_a_model_is_no_prose(self):
        # A backticked phrase of two or more words is typed wording, so a model word inside it is no statement. Without the strip
        # of such a phrase, the phrase's own `runs haiku at high` reads as a live rule.
        self.clean({"docs/guide.md": "Write the phrase `builder runs haiku at high` as typed text.\n"})

    def test_history_heading_is_no_prose(self):
        self.clean({"docs/guide.md": "## History\n\nThe builder runs haiku.\n"})

    def test_fenced_block_is_no_prose(self):
        self.clean({"docs/guide.md": "```\nThe builder runs haiku.\n```\n"})

    def test_table_row_of_the_model_record_is_no_prose(self):
        # The model record's table rows are the one spot a model word may sit in a table: prose_sentences skips them for that
        # record only, so the same row in another Markdown file is read.
        self.clean({}, record_extra="\n| Note | Text |\n|---|---|\n| The builder runs sonnet | the record keeps it |\n", extra_absent=(RECORD_RELPATH,))

    def test_symlink_to_a_held_sentence_is_no_prose(self):
        # The held entry names the sentence in CLAUDE.md. AGENTS.md is a symlink to it: the link itself is not read, so it is no second line.
        root = names_root({SENTINEL_MODEL[0]: SENTINEL_MODEL[1], "CLAUDE.md": "The builder runs haiku.\n"})
        os.symlink(os.path.join(root, "CLAUDE.md"), os.path.join(root, "AGENTS.md"))
        code, out = run_names(root, entries=(("CLAUDE.md", "The builder runs haiku", "held text", "-", "held"),))
        self.assertEqual(code, 1, "the sentinel is not named, so the readers did not run: %r" % out)
        self.assertTrue(names(out, SENTINEL_MODEL[0], "sonnet"), "the sentinel line is not named: %r" % out)
        self.assertFalse(any("AGENTS.md" in line or "CLAUDE.md" in line for line in out.splitlines()),
                         "the symlink or its held target is named: %r" % out)

    def test_generated_page_is_no_prose(self):
        for page in (H.PAGE, H.RECORDS_PAGE):
            with self.subTest(page=page):
                self.clean({page: "The builder runs haiku.\n"})

    def test_plans_debts_and_notes_are_no_prose(self):
        root = names_root({SENTINEL_MODEL[0]: SENTINEL_MODEL[1]})
        paths = []
        for kind in ("plans", "debts", "notes"):
            path = os.path.join(L.path(root, kind), "item.md")
            write_files(root, {path: "The builder runs haiku.\n"})
            paths.append(path)
        write_files(root, {L.path(root, "debt-notes"): "The builder runs haiku.\n"})
        paths.append(L.path(root, "debt-notes"))
        code, out = run_names(root, entries=())
        self.assertEqual(code, 1, "the sentinel is not named, so the readers did not run: %r" % out)
        self.assertTrue(names(out, SENTINEL_MODEL[0], "sonnet"), "the sentinel line is not named: %r" % out)
        for path in paths:
            self.assertFalse(any(path in line for line in out.splitlines()), "%s is named, and it is a work record: %r" % (path, out))

    def test_model_name_in_a_mod_template_literal_or_a_call_with_its_row_is_no_name(self):
        mod = ("export default function register($) {\n  const doc = `\n  $.model.complete({ model: 'sonnet' })\n`;\n"
               + MOD_CALL + "  return doc;\n}\n")
        self.clean({MOD_JUDGE: mod}, rows=(MOD_ROW,))

    def test_yaml_comment_naming_a_model_is_no_name(self):
        # A comment is text, not a value. Red on the built check: its config reader reads a comment's quoted name. The apostrophe
        # of `don't` opens no string, so the `#` after it still opens a comment and the `"haiku"` behind it is text. A shell
        # file's `#` comment is text too, and so is an unrelated word that holds a model's name inside it.
        for path, row in ((".github/workflows/comment_probe.yml", "# model: \"haiku\"\nname: probe\n"),
                          (".github/workflows/comment_probe.yml", "note: don't # \"haiku\"\nname: probe\n"),
                          ("scripts/comment_probe.sh", "# claude -p --model haiku\necho probe\n"),
                          ("scripts/comment_probe.sh", "echo \"don't\" # --model haiku\necho probe\n"),
                          ("scripts/comment_probe.sh", "echo unrelated haiku word\n")):
            with self.subTest(path=path, row=row):
                self.clean({path: row})


class NewJudgeOnTheRealTree(unittest.TestCase):
    """The owner's words, end to end: a new judge file with a typed model and no edit of any list is red with its file and line.
    The copy is this repository's tree, so the real NO_POINTER_EXCEPTIONS and the real model record are in force."""
    JUDGE = "hooks/new_judge_probe.py"
    TEXT = ('"""A judge that calls the model directly. It names no row of the model table."""\n\n\n'
            "def judge(client, prompt):\n"
            "    return client.messages.create(model=\"claude-haiku-5-5\", max_tokens=8,\n"
            "                                  messages=[{\"role\": \"user\", \"content\": prompt}])\n")

    @classmethod
    def setUpClass(cls):
        cls.copy = os.path.join(tempfile.mkdtemp(dir=RUN_FOLDER), "tree")
        shutil.copytree(ROOT, cls.copy, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", "node_modules", "worktrees", "__pycache__"))

    def test_real_tree_without_the_new_judge_passes(self):
        # The control: the copy is green, so a red below is the new file's and no other.
        code, out = run_names(self.copy, entries=None)
        self.assertEqual((code, out), (0, ""), "the real tree is red before the new judge: %r" % out)

    def test_new_judge_with_a_typed_model_is_red_with_its_file_and_line(self):
        path = os.path.join(self.copy, self.JUDGE)
        write_files(self.copy, {self.JUDGE: self.TEXT})
        try:
            code, out = run_names(self.copy, entries=None)
        finally:
            os.remove(path)
        self.assertEqual(code, 1, "a new judge with a typed model passes the check: %r" % out)
        self.assertTrue(names_line(out, self.JUDGE, line_of(self.TEXT, "claude-haiku-5-5")),
                        "the new judge's typed model is not named as file:line: %r" % out)

    def test_role_that_only_a_new_agent_file_names_is_red_and_clean_without_it(self):
        # The role `ledger-scout` is named by agents/ledger-scout.md alone, so a sentence that makes it run a model is red on the real
        # tree with the file, and clean without it. The check reads its role words once, at import, so each run is a subprocess of the
        # copy, which reads its own agents/ folder.
        agent = os.path.join(self.copy, "agents", "ledger-scout.md")
        doc = "docs/ledger-probe.md"

        def run_copy():
            done = subprocess.run([sys.executable, os.path.join(self.copy, "lint", "check_agent_models.py")], cwd=self.copy,
                                  capture_output=True, text=True)
            return done.returncode, done.stdout + done.stderr

        write_files(self.copy, {doc: "The ledger-scout runs haiku.\n"})
        try:
            code, out = run_copy()
            self.assertEqual(code, 0, "the sentence is red before its agent file exists: %r" % out)
            with open(agent, "w", encoding="utf-8") as handle:
                handle.write(agent_file("ledger-scout", "model: sonnet"))
            code, out = run_copy()
        finally:
            os.remove(os.path.join(self.copy, doc))
            if os.path.exists(agent):
                os.remove(agent)
        self.assertEqual(code, 1, "a role that only agents/ledger-scout.md names passes the check: %r" % out)
        self.assertTrue(names_line(out, doc, [1]), "the sentence that runs a model for that role is not named as file:line: %r" % out)


class RestatedModelRow(unittest.TestCase):
    """`check_agent_models.py --base REF` (decision agent-model-cap): a line the range adds or edits that pairs a model word with a role or
    round word is red outside the table. Each case runs the check by its CLI in a fixture git repo with a base commit and a head commit, so
    no case depends on a function name. Every case also seeds CANARY, a red line in a path nothing exempts, and asserts the check names it
    first: a check that never read the range cannot pass an exemption case by silence (P7)."""
    CANARY = "docs/canary.md"
    HIT = "- reviewer on sonnet\n"
    # The CLI of the check on a fixture folder as this repository: ROOT is the module constant the other cases here patch too.
    LAUNCH = ("import os, sys; sys.path.insert(0, sys.argv[1]); import check_agent_models as C; "
              "C.ROOT = sys.argv[2]; C.THIS_REPO = os.path.realpath(sys.argv[2]); sys.exit(C.main(sys.argv[3:]))")

    @staticmethod
    def git(root, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, env=env,
                              capture_output=True, text=True, timeout=120)
        if done.returncode:
            raise AssertionError("fixture git %s failed: %s" % (args, done.stderr))
        return done.stdout.strip()

    @staticmethod
    def put(root, files):
        for rel, text in files.items():
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)

    def repo(self, base, head, gone=()):
        """(root, base sha): `base` committed, then `head` written over it (and `gone` removed) and committed, with the canary in head."""
        root = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.git(root, "init", "-q", "-b", "main")
        self.put(root, {os.path.join(".claude", "layout-extras.json"): '{"rolled-out": true, "kinds": {}}\n', "README.md": "x\n", **base})
        self.git(root, "add", "-A")
        self.git(root, "commit", "-q", "-m", "base")
        sha = self.git(root, "rev-parse", "HEAD")
        self.put(root, {**head, self.CANARY: self.HIT})
        for rel in gone:
            os.remove(os.path.join(root, rel))
        self.git(root, "add", "-A")
        self.git(root, "commit", "-q", "-m", "head")
        return root, sha

    def run_check(self, root, *args):
        cmd = [sys.executable, "-c", self.LAUNCH, HERE, root, *args]
        done = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=120)
        return done.returncode, done.stdout + done.stderr

    def judge(self, head, base=None, gone=()):
        """(code, output) of the range check over base..head; the canary must be named, or the check never read the range."""
        root, sha = self.repo(base or {}, head, gone)
        code, out = self.run_check(root, "--base", sha)
        self.assertTrue(self.named(out, self.CANARY, 1), "the seeded red line of %s is not named as path:1: restated model row: %r" % (self.CANARY, out))
        self.assertEqual(code, 1, "a range with a red line exits %r, not 1: %r" % (code, out))
        return out

    @staticmethod
    def named(out, path, line):
        return re.search(r"(?:^|[\s/])%s:%d: restated model row: " % (re.escape(path), line), out, re.MULTILINE) is not None

    def assert_red(self, head, path, line, base=None):
        out = self.judge(head, base)
        self.assertTrue(self.named(out, path, line), "%s:%d is not named as a restated model row: %r" % (path, line, out))
        return out

    def assert_green(self, head, path, base=None, gone=()):
        out = self.judge(head, base, gone)
        self.assertNotIn(path + ":", out, "%s is named though it is exempt: %r" % (path, out))

    def test_a_range_with_no_hit_exits_0(self):
        # Four words between the role and the model word are one past the window.
        root, sha = self.repo({}, {"docs/a.md": "- the reviewer reads the diff\n- the reviewer is never run on sonnet\n"}, ())
        os.remove(os.path.join(root, self.CANARY))
        self.git(root, "add", "-A")
        self.git(root, "commit", "-q", "-m", "drop the canary")
        code, out = self.run_check(root, "--base", sha)
        self.assertEqual((code, out.strip()), (0, ""), "a range that adds no model row is not clean: %r" % out)

    def test_each_restated_row_is_red(self):
        cases = (("a round line in a plan", "docs/plans/x.md", "- haiku round 1 reviews the draft\n"),
                 ("a role on a model", "docs/guide.md", "- reviewer on sonnet\n"),
                 ("a role, model and effort", "docs/guide.md", "- test-author sonnet low\n"),
                 ("a table row", "docs/guide.md", "| reviewer | sonnet | medium |\n"))
        for label, path, text in cases:
            with self.subTest(label):
                out = self.assert_red({path: "intro\n" + text}, path, 2)
                self.assertIn("agent-model-cap", out, "the fix does not point at the record: %r" % out)
                self.assertIn("model-row-ok", out, "the fix does not name the marker: %r" % out)

    def test_the_home_agents_tests_notes_and_debts_are_exempt(self):
        for path in ("docs/decisions/agent-model-cap.md", "agents/x.md", "lint/test_y.py", "docs/notes/y.md", "docs/debts/y.md",
                     "docs/debts/notes.md", "skills/x/SKILL.md", "settings.json"):
            with self.subTest(path):
                self.assert_green({path: "intro\n" + self.HIT}, path)
        # A phrase on the exception list excuses its own file only.
        line = "on the owner's own login with model Haiku round 1\n"
        self.assert_green({".claude/CLAUDE.md": line}, ".claude/CLAUDE.md")
        self.assert_red({"docs/a.md": "intro\n" + line}, "docs/a.md", 2)

    def test_a_marker_with_a_reason_excuses_the_line(self):
        self.assert_green({"docs/a.md": "- reviewer on sonnet model-row-ok: a snapshot of the row\n"
                                        "- reviewer on sonnet <!-- model-row-ok: a snapshot -->\n"
                                        "- reviewer on sonnet model-row-ok: \"a quoted snapshot\"\n"}, "docs/a.md")

    def test_a_marker_with_no_reason_does_not(self):
        self.assert_red({"docs/a.md": "intro\n- reviewer on sonnet model-row-ok:\n"}, "docs/a.md", 2)
        self.assert_red({"docs/b.md": "intro\n- reviewer on sonnet model-row-ok:   \n"}, "docs/b.md", 2)
        # A comment closer or a table pipe after the marker is no reason, and neither are empty quotes with words after them.
        for label, text in (("html closer", "- reviewer on sonnet <!-- model-row-ok: -->\n"),
                            ("last table cell", "| reviewer | sonnet | model-row-ok: |\n"),
                            ("middle table cell", "| reviewer | sonnet | model-row-ok: | medium |\n"),
                            ("block comment closer", "/* reviewer sonnet model-row-ok: */\n"),
                            ("empty double quotes", "- reviewer on sonnet model-row-ok: \"\" a snapshot\n"),
                            ("empty single quotes", "- reviewer on sonnet model-row-ok: '' a snapshot\n"),
                            ("empty curly quotes", "- reviewer on sonnet model-row-ok: \u201c\u201d a snapshot\n")):
            with self.subTest(label):
                self.assert_red({"docs/c.md": "intro\n" + text}, "docs/c.md", 2)

    def test_a_moved_line_is_not_added(self):
        base = {"docs/a.md": "x\n" + self.HIT + "y\n"}
        self.assert_green({"docs/a.md": "x\ny\n", "docs/b.md": "z\n" + self.HIT}, "docs/b.md", base=base)

    def test_a_dated_owner_quote_is_history(self):
        self.assert_green({"docs/a.md": 'On 2026-12-01 he said "reviewer runs opus"\n'}, "docs/a.md")

    def test_a_refuter_line_excuses_only_at_its_start(self):
        plan = "docs/plans/x.md"
        self.assert_green({plan: "Refuter: Plan opus, 2026-12-21, holds\n"}, plan)
        out = self.assert_red({plan: "intro\nNote: Refuter: Plan opus, 2026-12-21, holds\n"}, plan, 2)
        self.assertNotIn(plan + ":1:", out)

    def test_an_edited_old_line_is_red_and_an_untouched_one_is_not(self):
        base = {"docs/a.md": "intro\n- reviewer on sonnet medium\n- test-author sonnet low\n"}
        out = self.assert_red({"docs/a.md": "intro\n- reviewer on sonnet high\n- test-author sonnet low\n"}, "docs/a.md", 2, base=base)
        self.assertFalse(self.named(out, "docs/a.md", 3), "a line the range left alone is named: %r" % out)

    def test_a_history_heading_excuses_its_section_only(self):
        text = "# Doc\n## History\n- reviewer on sonnet\n## Rules\n- reviewer on sonnet\n"
        out = self.assert_red({"docs/a.md": text}, "docs/a.md", 5)
        self.assertFalse(self.named(out, "docs/a.md", 3), "a line under a history heading is named: %r" % out)

    def test_comment_openers_in_a_string_hide_nothing(self):
        for label, path, text in (("markdown", "docs/a.md", 'a "/*" and "//" and "#" then reviewer on sonnet\n'),
                                  ("python", "lint/helper.py", 'NOTE = "/* // #"  # reviewer on sonnet\n')):
            with self.subTest(label):
                self.assert_red({path: "intro\n" + text}, path, 2)

    def test_a_hit_on_the_second_line_of_a_multi_line_string_is_named_at_its_line(self):
        path = "lint/helper.py"
        out = self.assert_red({path: 'NOTE = """first line\nreviewer on sonnet\nlast line\n"""\n'}, path, 2)
        self.assertFalse(self.named(out, path, 1) or self.named(out, path, 3), "a neighbour line is named: %r" % out)

    def test_a_lone_quote_hides_nothing(self):
        self.assert_red({"docs/a.md": "intro\n<p>Don't</p> reviewer sonnet\n"}, "docs/a.md", 2)

    def test_an_unreadable_base_is_unknown(self):
        root, _ = self.repo({}, {})
        code, out = self.run_check(root, "--base", "no-such-ref")
        self.assertEqual(code, 2, "an unreadable base exits %r, not 2: %r" % (code, out))
        self.assertIn("unknown", out)
        # An added file with no readable lines is unknown too. No canary here: a red line would win over exit 2.
        for label, data, tracked in (("not utf-8", b"reviewer on sonnet \xff\n", True), ("binary", b"reviewer on sonnet\0\n", True),
                                     ("untracked", b"reviewer on sonnet\n", False)):
            with self.subTest(label):
                root, sha = self.repo({}, {})
                os.remove(os.path.join(root, self.CANARY))
                with open(os.path.join(root, "docs", "u.md"), "wb") as handle:
                    handle.write(data)
                self.git(root, "add", "-A", *([] if tracked else [":!docs/u.md"]))
                self.git(root, "commit", "-q", "-m", "unreadable")
                code, out = self.run_check(root, "--base", sha)
                self.assertEqual(code, 2, "a file that cannot be read exits %r, not 2: %r" % (code, out))
                self.assertIn("unknown: docs/u.md: ", out)


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
