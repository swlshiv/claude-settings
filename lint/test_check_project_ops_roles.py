#!/usr/bin/env python3
"""Cases for lint/check_project_ops_roles.py. Run: python3 lint/test_check_project_ops_roles.py

Each session role that the session-roles sentence of the session-tiers record names needs a role text in
skills/project-ops/templates/operating-model.md and a brief template in skills/project-ops/templates/.
These cases pin the check that enforces it.

Interface the check must meet (the builder builds to it):
- A standalone script. It finds the repo from its own path, as lint/check_skill_model_rows.py does. It reads
  the record in the folder layout.path(ROOT, "decisions") gives (lint/layout.py), and the templates folder
  skills/project-ops/templates/ with its operating-model.md.
- Roles: the sentence that starts `The session roles are the same on local and cloud:` in the record, read
  outside fenced blocks and multi-line HTML comments, up to its closing period. The anchor may wrap at any line
  break or bullet indent between its words. Drop any parenthetical first: a period inside one does not end the
  sentence. Split on commas and a final `and`. "batch runner" is one role, and a hyphen stands for a space, so
  "batch-runner" is the same role. A list with commas and no final `and` ends at a stray period: it exits 1 and
  names the record, and never drops roles silently. The record was read, so this is a finding, not unreadable input.
  A role the sentence does not name needs no role text and no
  template. A missing sentence, or one that gives no roles, exits 1 and names the record: the record was read, so it is a
  finding. Exit 2 stays for a read that cannot run.
- Case: a capitalised role in the sentence reads as its lowercase name. `Lane` is the role `lane`, so its template is
  brief.md, and a problem line names `lane`.
- Role text: a line that starts `- **<Role>.**` in operating-model.md, outside fenced blocks and multi-line HTML
  comments. The marker needs words after it: a bare `- **Arbiter.**` is no role text. The role's first letter is
  capitalised in the text; match case-insensitively, and a hyphen matches a space in either direction. A role named
  in prose is not role text.
- Brief template: lane -> templates/brief.md; every other role -> templates/brief-<role, spaces as hyphens>.md
  (e.g. brief-batch-runner.md). It must exist and hold text: whitespace alone is empty. A template for a role the
  sentence does not name is fine.
- Exit 0 and print nothing when clean. Exit 1, one line per problem, naming the role and the missing thing:
  "role `consultant`: no role text", "role `arbiter`: no brief template templates/brief-arbiter.md".
- Exit 2, naming the path, on unreadable input: the record, operating-model.md, or the templates folder. A missing
  brief template exits 1. A missing folder exits 2, as a missing skills/ folder does in
  lint/check_skill_model_rows.py.
- Fences and comments: lint/check_skill_model_rows.py live_lines is the one home for them. A fence left open before
  a role line exits 1, and the output names the fence and its line.

PROJECT_OPS_ROLES_CHECK is a red-run seam: it names a stand-in to run in place of the real check. The red run on the
base uses a stand-in that enforces nothing, so each case fails on its own assert ("expected exit N, got 0"), not on a
missing script. CI leaves it unset.

Each case names the defect it pins in its docstring. Red cases are marked "Red".
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHECK = os.environ.get("PROJECT_OPS_ROLES_CHECK") or os.path.join(HERE, "check_project_ops_roles.py")
CHECKS = os.path.join(ROOT, ".github", "workflows", "checks.yml")
CHECK_STEP = "Project-ops roles check"
FIXTURE_STEP = "Project-ops roles fixture suite"

sys.path.insert(0, HERE)
from test_windows_split import all_jobs, only_keep_running_if  # noqa: E402  one home for the checks.yml step parser and its if: pin
from check_skill_model_rows import live_lines  # noqa: E402  one home for fences and multi-line HTML comments
import layout  # noqa: E402  one home of where records live (lint/layout.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  copies what git lists, so no fixture lists files (testing/tracked_tree.py)

RUN_FOLDER = _test_temp.run_folder()
ROLES = ("coordinator", "triage", "batch runner", "lane", "arbiter", "consultant")
RECORD_NAME = "session-tiers.md"
RECORD = "decisions/" + RECORD_NAME  # the folder layout.path gives a fixture tree with no extras file (run() checks it)
TEMPLATES = "skills/project-ops/templates"
MODEL_NAME = "operating-model.md"
MODEL = TEMPLATES + "/" + MODEL_NAME
SENTENCE_START = "The session roles are the same on local and cloud: "
SENTENCE = SENTENCE_START + ("coordinator, triage, batch runner, lane, arbiter and consultant "
                             "(see the consultant sub-bullet below).")
SENTENCE_RE = re.compile(r"The session roles are the same on local and cloud: ([^.]*)\.")


def brief_name(role):
    """The template a role needs: lane has brief.md, every other role brief-<role>.md with hyphens."""
    return "brief.md" if role == "lane" else "brief-%s.md" % role.replace(" ", "-")


def brief_path(role):
    return TEMPLATES + "/" + brief_name(role)


def model_text(with_text=ROLES, before="", after=""):
    """operating-model.md with one role text line for each role in `with_text`, after `before` and before `after`."""
    lines = ["- **%s.** The %s session works its one line.\n" % (role.capitalize(), role) for role in with_text]
    return "# Operating model\n\n" + before + "".join(lines) + after


def record_text(sentence=SENTENCE, extra=""):
    """The record: some prose, the sentence when one is given, then `extra`."""
    head = "# Session tiers\n\nOwner rulings, one line each.\n\n"
    return head + ("%s\n" % sentence if sentence is not None else "") + extra


def clean():
    """The full tree: every role of SENTENCE has a role text and a non-empty brief template."""
    files = {RECORD: record_text(), MODEL: model_text(ROLES)}
    for role in ROLES:
        files[brief_path(role)] = "# Brief: %s\n\nThe brief body.\n" % role
    return files


def need_check():
    if not os.path.exists(CHECK):
        raise AssertionError("%s does not exist: no check reads the project-ops roles" % CHECK)


def run(files):
    """Build a fixture tree from {relpath: text} in this run's folder, run the check in it. -> (exit code, output lines)."""
    need_check()
    tree = tempfile.mkdtemp(prefix="ops_roles_", dir=RUN_FOLDER)
    try:
        tracked_tree.copy_tracked(tree, "lint")  # the check's imports and layout.json
        os.makedirs(os.path.join(tree, "hooks"), exist_ok=True)
        shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks", "utf8_streams.py"), os.path.join(tree, "hooks"))  # the check switches its streams through it in its main block
        where = layout.path(tree, "decisions")
        if where != "decisions":
            raise AssertionError("fixture bug: layout puts the record in %r, not 'decisions'" % where)
        script = os.path.join(tree, "lint", "check_project_ops_roles.py")
        shutil.copy(CHECK, script)
        for rel, text in files.items():
            path = os.path.join(tree, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
        proc = subprocess.run([sys.executable, script], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120)
        return proc.returncode, (proc.stdout + proc.stderr).splitlines()
    finally:
        tracked_tree.rm_tree(tree)


def read_live(path):
    """The text of a repo file, outside fenced blocks and multi-line HTML comments."""
    with open(path, encoding="utf-8") as handle:
        return "\n".join(live_lines(handle.read()))


def session_roles(record):
    """The roles the sentence names, read as the check reads them. `record` is the live text of the record."""
    found = SENTENCE_RE.search(record)
    if not found:
        return []
    body = re.sub(r"\([^)]*\)", "", found.group(1))
    return [part.strip() for part in re.split(r",|\band\b", body) if part.strip()]


def role_bullet_start(model, role):
    """The index of the live line that starts `- **<Role>.**`, any case, or None."""
    for index, line in enumerate(model.splitlines()):
        if re.match(r"- \*\*%s\.\*\*" % re.escape(role), line, re.IGNORECASE):
            return index
    return None


def role_text(model, role):
    """True when a live line of the model starts `- **<Role>.**`, any case."""
    return role_bullet_start(model, role) is not None


def one_line(text):
    """The text with each run of white space made one space, so a sentence wrapped across lines matches as one."""
    return re.sub(r"\s+", " ", text).strip()


def role_bullet(model, role):
    """The text of that role's bullet, from its start line to the next bullet or heading, as one line. Empty when the
    model has no such bullet."""
    lines = model.splitlines()
    start = role_bullet_start(model, role)
    if start is None:
        return ""
    end = start + 1
    while end < len(lines) and not re.match(r"- |#", lines[end]):
        end += 1
    return one_line(" ".join(lines[start:end]))


class Fixture(unittest.TestCase):
    def check(self, files, code, lines=None, why=""):
        """Run `files`. Assert the exit code first (the scope), then the output lines when `lines` is given. -> output lines."""
        got, out = run(files)
        self.assertEqual(got, code, "%s: expected exit %d, got %d; output %r" % (why, code, got, out))
        if lines is not None:
            self.assertEqual(out, lines, "%s: output differs" % why)
        return out


class Clean(Fixture):
    def test_full_tree_exits_0_and_prints_nothing(self):
        # Green control: every role has its text and template, so the check passes and prints nothing.
        self.check(clean(), 0, [], "a complete tree must pass with no output")


class RoleText(Fixture):
    """Role text: one `- **Role.**` line per role, outside fences and comments, matched in any case."""

    def test_a_role_without_text_fails_alone(self):
        # Red: a role with no role text line fails, and no other role is named.
        for role in ROLES:
            with self.subTest(role=role):
                files = clean()
                files[MODEL] = model_text([r for r in ROLES if r != role])
                self.check(files, 1, ["role `%s`: no role text" % role],
                           "a role with no role text must fail, and only that role")

    def test_role_text_only_in_a_fence_does_not_count(self):
        # Red: arbiter's line sits in a fenced block only, so it is no role text.
        files = clean()
        files[MODEL] = model_text([r for r in ROLES if r != "arbiter"],
                                  after="```text\n- **Arbiter.** The arbiter session works its one line.\n```\n")
        self.check(files, 1, ["role `arbiter`: no role text"], "role text inside a fence must not count")

    def test_role_text_only_in_a_multi_line_comment_does_not_count(self):
        # Red: arbiter's line sits inside a multi-line HTML comment only, so it is no role text.
        files = clean()
        files[MODEL] = model_text([r for r in ROLES if r != "arbiter"],
                                  after="<!--\n- **Arbiter.** The arbiter session works its one line.\n-->\n")
        self.check(files, 1, ["role `arbiter`: no role text"], "role text inside a multi-line comment must not count")

    def test_a_role_named_in_prose_is_not_role_text(self):
        # Red: "The arbiter ..." in prose is not a `- **Arbiter.**` line.
        files = clean()
        files[MODEL] = model_text([r for r in ROLES if r != "arbiter"],
                                  after="The arbiter is a separate role that holds the ruling.\n")
        self.check(files, 1, ["role `arbiter`: no role text"], "a role named in prose must not count as role text")

    def test_role_text_matches_in_any_case(self):
        # Red: a lowercase `- **arbiter.**` line counts, so arbiter is not named. Partner: consultant has no
        # text at all, so consultant is named alone.
        files = clean()
        files[MODEL] = model_text([r for r in ROLES if r not in ("arbiter", "consultant")],
                                  after="- **arbiter.** The arbiter session works its one line.\n")
        self.check(files, 1, ["role `consultant`: no role text"],
                   "lowercase role text must count, and the missing consultant text must still fail")

    def test_scanner_markers_before_a_role_line_do_not_hide_it(self):
        # Red: "<!--" in a code span is plain text, and "Don't" is prose. The arbiter line after them still counts,
        # so only its missing template is named (rule building-scanner-respects-strings).
        files = clean()
        files[MODEL] = model_text(ROLES, before="Write `<!--` to open a comment, and say Don't.\n")
        del files[brief_path("arbiter")]
        self.check(files, 1, ["role `arbiter`: no brief template templates/brief-arbiter.md"],
                   "a code-span comment marker or an apostrophe in prose must not hide the role line after it")

    def test_a_bare_role_marker_is_not_role_text(self):
        # Control: a marker with words after it is role text, so the tree passes.
        # Red: a marker with nothing after it is no role text, so arbiter fails alone. The current pattern matches the
        # bare marker and exits 0.
        others = [r for r in ROLES if r != "arbiter"]
        files = clean()
        files[MODEL] = model_text(others, after="- **Arbiter.** Holds the ruling.\n")
        self.check(files, 0, [], "control: role text after the marker must count")
        for tail in ("", "   "):
            with self.subTest(tail=tail):
                files[MODEL] = model_text(others, after="- **Arbiter.**%s\n" % tail)
                self.check(files, 1, ["role `arbiter`: no role text"],
                           "a bare role marker must not count as role text")

    def test_an_unclosed_fence_before_a_role_line_is_named(self):
        # Control: a fence that closes before the role lines hides nothing, so the tree passes.
        # Red: the fence opened on line 3 never closes, so the role lines after it are hidden. The output must name
        # the fence, not only "no role text".
        files = clean()
        files[MODEL] = model_text(ROLES, before="```text\ncode\n```\n")
        self.check(files, 0, [], "control: a closed fence must hide nothing")
        files[MODEL] = model_text(ROLES, before="```text\n")
        out = self.check(files, 1, None, "an unclosed fence hides the role lines after it, so the run must exit 1")
        self.assertTrue(any("unclosed fence" in line and "line 3" in line for line in out),
                        "the output must name the unclosed fence on line 3: %r" % out)


class Templates(Fixture):
    """Brief templates: lane has brief.md, every other role brief-<role>.md, each non-empty."""

    def test_a_role_without_its_template_fails_alone(self):
        # Red: a role with no template fails, and only that role is named.
        for role in ROLES:
            with self.subTest(role=role):
                files = clean()
                del files[brief_path(role)]
                self.check(files, 1, ["role `%s`: no brief template templates/%s" % (role, brief_name(role))],
                           "a role with no brief template must fail, and only that role")

    def test_lane_reads_brief_md_and_not_brief_lane_md(self):
        # Red: lane's template is templates/brief.md. A brief-lane.md alone does not satisfy it.
        files = clean()
        del files[brief_path("lane")]
        files[TEMPLATES + "/brief-lane.md"] = "# Brief: lane\n"
        self.check(files, 1, ["role `lane`: no brief template templates/brief.md"],
                   "lane's brief template is brief.md, so brief-lane.md must not satisfy it")

    def test_an_empty_template_fails_its_role(self):
        # Red: an empty file is no brief. The brief gives no wording for it, so the case names the role and the path.
        for role in ("triage", "lane"):
            with self.subTest(role=role):
                files = clean()
                files[brief_path(role)] = ""
                out = self.check(files, 1, None, "an empty brief template must fail its role")
                self.assertEqual(len(out), 1, "an empty template must give one problem line: %r" % out)
                self.assertIn("`%s`" % role, out[0])
                self.assertIn("templates/%s" % brief_name(role), out[0])

    def test_a_one_word_template_is_not_empty(self):
        # Control: a template with one word has text, so it passes.
        files = clean()
        files[brief_path("triage")] = "Triage"
        self.check(files, 0, [], "a one-word template is fine")

    def test_a_blank_template_is_empty(self):
        # Red: a template of spaces, newlines or tabs has no text, so it fails as empty. The current check reads the
        # file size only, so it exits 0.
        for role in ("triage", "lane"):
            for blank in ("   ", "\n\n", " \t\r\n"):
                with self.subTest(role=role, blank=repr(blank)):
                    files = clean()
                    files[brief_path(role)] = blank
                    out = self.check(files, 1, None, "a blank brief template must fail as empty")
                    self.assertEqual(len(out), 1, "a blank template must give one problem line: %r" % out)
                    self.assertIn("`%s`" % role, out[0])
                    self.assertIn("templates/%s" % brief_name(role), out[0])
                    self.assertIn("empty", out[0])

    def test_a_template_for_a_role_the_sentence_does_not_name_is_fine(self):
        # Control: an unlisted builder template changes nothing. Red partner: it does not hide a missing triage template.
        files = clean()
        files[TEMPLATES + "/brief-builder.md"] = "# Brief: builder\n"
        self.check(files, 0, [], "a template for a role the sentence does not name must not fail the run")
        del files[brief_path("triage")]
        self.check(files, 1, ["role `triage`: no brief template templates/brief-triage.md"],
                   "an unlisted template must not hide a missing listed template")

    def test_a_batch_runner_template_is_named_with_hyphens(self):
        # Control: brief-batch-runner.md is the template. Red: a file named "brief-batch runner.md" (a space) is not.
        files = clean()
        self.check(files, 0, [], "brief-batch-runner.md must satisfy the batch runner role")
        del files[brief_path("batch runner")]
        files[TEMPLATES + "/brief-batch runner.md"] = "# Brief: batch runner\n"
        self.check(files, 1, ["role `batch runner`: no brief template templates/brief-batch-runner.md"],
                   "a space in a template name must not stand for a hyphen")

    def test_a_missing_templates_folder_exits_2_naming_it(self):
        # Red: no folder means no operating model and no templates: unreadable input, so exit 2.
        files = {name: text for name, text in clean().items() if not name.startswith(TEMPLATES + "/")}
        out = self.check(files, 2, None, "a missing templates folder is unreadable input")
        self.assertIn("templates", "\n".join(out), "the exit 2 output must name the templates folder: %r" % out)

    def test_a_missing_operating_model_exits_2_naming_it(self):
        # Red: role text cannot be read at all, so the run is unreadable input, exit 2.
        files = clean()
        del files[MODEL]
        out = self.check(files, 2, None, "a missing operating-model.md is unreadable input")
        self.assertIn(MODEL_NAME, "\n".join(out), "the exit 2 output must name operating-model.md: %r" % out)

    def test_an_empty_templates_folder_names_every_role(self):
        # Red: the empty state. Every role has text and none has a template, so there is one line per role.
        files = {RECORD: record_text(), MODEL: model_text(ROLES)}
        out = self.check(files, 1, None, "an empty templates folder must name every role")
        want = sorted("role `%s`: no brief template templates/%s" % (role, brief_name(role)) for role in ROLES)
        self.assertEqual(sorted(out), want, "one line per role with no template")


class Record(Fixture):
    """The session-roles sentence: read outside fences and comments, split as the check splits it."""

    def test_a_missing_record_exits_2_naming_it(self):
        # Red: no record means no roles. Exit 2 names the record.
        files = clean()
        del files[RECORD]
        out = self.check(files, 2, None, "a missing record is unreadable input")
        self.assertIn(RECORD_NAME, "\n".join(out), "the exit 2 output must name the record: %r" % out)

    def test_a_sentence_that_is_missing_or_hidden_exits_1(self):
        # Red: no sentence, a sentence only in a fence, and one only in a multi-line comment. The record is read, so
        # this is a record typo, a finding: exit 1 and name the record. Exit 2 stays for a read that cannot run.
        cases = {
            "no sentence": record_text(sentence=None),
            "sentence only in a fence": record_text(sentence=None, extra="```text\n%s\n```\n" % SENTENCE),
            "sentence only in a comment": record_text(sentence=None, extra="<!--\n%s\n-->\n" % SENTENCE),
        }
        for label, text in cases.items():
            with self.subTest(case=label):
                files = clean()
                files[RECORD] = text
                out = self.check(files, 1, None, "a sentence that is %s is a record typo, so the check must exit 1" % label)
                self.assertIn(RECORD_NAME, "\n".join(out), "the exit 1 output must name the record: %r" % out)

    def test_a_sentence_that_gives_no_roles_exits_1(self):
        # Red: a sentence with only a parenthetical, or an empty list, gives no roles. The record is read, so this is a
        # finding: exit 1, never clean.
        cases = {
            "only a parenthetical": SENTENCE_START + "(see below).",
            "an empty list": SENTENCE_START + ".",
        }
        for label, sentence in cases.items():
            with self.subTest(case=label):
                files = clean()
                files[RECORD] = record_text(sentence)
                out = self.check(files, 1, None, "a sentence with %s gives no roles, a record typo, so the check must exit 1" % label)
                self.assertIn(RECORD_NAME, "\n".join(out), "the exit 1 output must name the record: %r" % out)

    def test_a_parenthetical_adds_no_roles(self):
        # Red: the parenthetical names triage, arbiter and batch runner, but they are not roles. Only consultant
        # lacks its template, so only consultant is named. A parse that keeps the parenthetical names more.
        files = clean()
        files[RECORD] = record_text(SENTENCE_START + "coordinator, lane (see triage, arbiter and batch runner) and consultant.")
        del files[brief_path("consultant")]
        self.check(files, 1, ["role `consultant`: no brief template templates/brief-consultant.md"],
                   "words in a parenthetical must not become roles")

    def test_a_final_and_splits_the_last_two_roles(self):
        # Control: "coordinator and consultant" passes with both templates. Red: a missing consultant template names
        # consultant alone, not "and consultant".
        files = clean()
        files[RECORD] = record_text(SENTENCE_START + "coordinator and consultant.")
        self.check(files, 0, [], "a final and must split two roles, and both are present")
        del files[brief_path("consultant")]
        self.check(files, 1, ["role `consultant`: no brief template templates/brief-consultant.md"],
                   "a final and must split off the last role, so the name is consultant alone")

    def test_a_role_the_sentence_does_not_name_needs_no_text_or_template(self):
        # Control: the sentence names coordinator and lane only, so arbiter and consultant need nothing. Red partner:
        # lane's brief.md is missing, so lane is named alone.
        files = clean()
        files[RECORD] = record_text(SENTENCE_START + "coordinator and lane.")
        files[MODEL] = model_text(["coordinator", "lane"])
        del files[brief_path("arbiter")]
        del files[brief_path("consultant")]
        self.check(files, 0, [], "roles the sentence does not name must need no text or template")
        del files[brief_path("lane")]
        self.check(files, 1, ["role `lane`: no brief template templates/brief.md"],
                   "a named role with no template must still fail")


    def test_a_period_inside_a_parenthetical_does_not_end_the_sentence(self):
        # Control: a parenthetical with no period passes. Red: the period in "2.1" must not end the sentence, so the
        # list is read whole. Mid-list, the role after the parenthetical must stay its own role.
        tail = "coordinator, triage, batch runner, lane, arbiter and consultant "
        with self.subTest(case="control: no period in the parenthetical"):
            files = clean()
            files[RECORD] = record_text(SENTENCE_START + tail + "(see section 2).")
            self.check(files, 0, [], "control: a parenthetical with no period must pass")
        with self.subTest(case="a period in the parenthetical"):
            files = clean()
            files[RECORD] = record_text(SENTENCE_START + tail + "(see section 2.1).")
            self.check(files, 0, [], "a period inside a parenthetical must not end the sentence")
        with self.subTest(case="a period in a mid-list parenthetical"):
            files = clean()
            files[RECORD] = record_text(SENTENCE_START + "coordinator, lane (see section 2.1) and consultant.")
            del files[brief_path("consultant")]
            self.check(files, 1, ["role `consultant`: no brief template templates/brief-consultant.md"],
                       "a period inside a mid-list parenthetical must keep consultant as its own role")

    def test_a_stray_period_in_the_role_list_exits_1(self):
        # Control: prose after the list's closing period, as the record has it, is not read as roles.
        # Red: "lane. Arbiter and consultant." ends a list that has commas and no final "and". The record is read, so
        # this is a record typo, a finding: the check must exit 1 and name the record, never drop roles silently.
        files = clean()
        files[RECORD] = record_text(SENTENCE + " Solo, one lane and lane session collapse into one role, lane.")
        self.check(files, 0, [], "control: prose after the closing period must not be read as roles")
        files[RECORD] = record_text(SENTENCE_START + "coordinator, triage, batch runner, lane. Arbiter and consultant.")
        out = self.check(files, 1, None, "a stray period that cuts the role list is a record typo, so the check must exit 1")
        self.assertIn(RECORD_NAME, "\n".join(out), "the exit 1 output must name the record: %r" % out)

    def test_a_hard_wrapped_anchor_is_found(self):
        # Control: the anchor on one line passes. Red: a line break between words of the anchor, plain or at a
        # bullet's continuation indent, must still find the sentence.
        files = clean()
        self.check(files, 0, [], "control: the anchor on one line must pass")
        body = "coordinator, triage, batch runner, lane, arbiter and consultant (see the consultant sub-bullet below)."
        wraps = (
            ("plain wrap", "The session roles are the same on\nlocal and cloud: "),
            ("bullet continuation", "The session roles are the same on\n  local and cloud: "),
        )
        for label, anchor in wraps:
            with self.subTest(wrap=label):
                files[RECORD] = record_text(anchor + body)
                self.check(files, 0, [], "a hard-wrapped anchor (%s) must still be found" % label)

    def test_a_hyphen_in_the_sentence_names_the_spaced_role(self):
        # Control: "batch runner" in the sentence passes. Red: "batch-runner" must match the same text, "Batch runner",
        # and the same template, brief-batch-runner.md.
        files = clean()
        self.check(files, 0, [], "control: the spaced name must pass")
        files[RECORD] = record_text(SENTENCE_START + "coordinator, triage, batch-runner, lane, arbiter and consultant "
                                    "(see the consultant sub-bullet below).")
        self.check(files, 0, [], "a hyphen in the sentence must match role text Batch runner and brief-batch-runner.md")

    def test_a_space_in_the_sentence_names_the_hyphenated_role_text(self):
        # Control: "Batch runner" role text passes. Red: "batch runner" in the sentence must match hyphenated role
        # text, "- **Batch-runner.**".
        files = clean()
        self.check(files, 0, [], "control: spaced role text must pass")
        files[MODEL] = model_text([r for r in ROLES if r != "batch runner"],
                                  after="- **Batch-runner.** The batch runner session works its one line.\n")
        self.check(files, 0, [], "a space in the sentence must match hyphenated role text")


def sentence_with_capital(role):
    """The session-roles sentence with `role` capitalised, as a reader writes the list at its start."""
    names = [r.capitalize() if r == role else r for r in ROLES]
    return SENTENCE_START + ", ".join(names[:-1]) + " and %s (see the consultant sub-bullet below)." % names[-1]


class SentenceCase(Fixture):
    """A capitalised role in the sentence reads as its lowercase name: its template and its problem line use that name."""

    def test_a_capitalised_role_resolves_to_its_lowercase_template(self):
        # Control: the lowercase sentence passes on the full tree, so a failure below comes from the capital alone.
        # `Lane` is the role `lane`, and its template is brief.md, not brief-Lane.md.
        self.check(clean(), 0, [], "control: the lowercase sentence must pass on the full tree")
        for role in ROLES:
            with self.subTest(role=role):
                files = clean()
                files[RECORD] = record_text(sentence_with_capital(role))
                self.check(files, 0, [], "a capitalised %s must resolve to templates/%s, so the tree passes"
                           % (role, brief_name(role)))

    def test_a_missing_template_for_a_capitalised_role_is_named_in_lowercase(self):
        # Control: with the lowercase sentence, the problem line names the role and its template in lowercase.
        # The capitalised sentence must print the same line. Otherwise the reader is pointed at a file name that
        # the templates folder does not use.
        for role in ROLES:
            expected = ["role `%s`: no brief template templates/%s" % (role, brief_name(role))]
            files = clean()
            del files[brief_path(role)]
            with self.subTest(role=role, sentence="lowercase"):
                self.check(files, 1, expected, "control: the lowercase sentence must name the missing template in lowercase")
            files[RECORD] = record_text(sentence_with_capital(role))
            with self.subTest(role=role, sentence="capitalised"):
                self.check(files, 1, expected, "the problem line for a capitalised %s must name it in lowercase" % role)


class CiWiring(unittest.TestCase):
    def step(self, name):
        with open(CHECKS, encoding="utf-8") as handle:
            jobs = all_jobs(handle.read())
        self.assertIn("checks-9", jobs, "checks.yml has no checks-9 job")
        found = [s for s in jobs["checks-9"]["steps"] if s.get("name") == name]
        self.assertEqual(len(found), 1, "checks-9 job needs exactly one step named %r" % name)
        return found[0]

    def test_checks_job_runs_the_check(self):
        # Pins one checks-job step that runs the check. An if: condition could skip it and read as passing.
        step = self.step(CHECK_STEP)
        self.assertEqual(step.get("run"), "python3 lint/check_project_ops_roles.py")
        self.assertTrue(only_keep_running_if(step), "an if: condition lets a skipped check read as passing")

    def test_checks_job_runs_the_fixture_suite(self):
        # Pins one checks-job step that runs this suite. An if: condition could skip it and read as passing.
        step = self.step(FIXTURE_STEP)
        self.assertEqual(step.get("run"), "python3 lint/test_check_project_ops_roles.py")
        self.assertTrue(only_keep_running_if(step), "an if: condition lets a skipped suite read as passing")

    def test_checks_job_refuses_another_if_on_the_suite(self):
        # Control: the real suite step passes above. A different condition can skip the suite, so the pin must refuse it.
        step = dict(self.step(FIXTURE_STEP), **{"if": "${{ github.event_name == 'push' }}"})
        self.assertFalse(only_keep_running_if(step), "a checks-job suite with another if: passed the pin")


def real_record():
    """The live text of the repo's session-tiers record, the one the check reads."""
    return read_live(os.path.join(ROOT, *layout.path(ROOT, "decisions").split("/"), RECORD_NAME))


class RealRepo(Fixture):
    def test_real_repo_has_text_and_a_template_for_each_role_and_passes_the_check(self):
        # Pins that each role the session roles sentence names has role text and a brief template. A gap is its own
        # subtest, so it names its role and cause. The check runs last.
        roles = session_roles(real_record())
        self.assertTrue(roles, "the session roles sentence names no roles in %s" % RECORD_NAME)
        model = read_live(os.path.join(ROOT, *MODEL.split("/")))
        for role in roles:
            with self.subTest(role=role):
                self.assertTrue(role_text(model, role), "role `%s`: no role text in %s" % (role, MODEL))
        for role in roles:
            with self.subTest(role=role):
                path = os.path.join(ROOT, *TEMPLATES.split("/"), brief_name(role))
                self.assertTrue(os.path.isfile(path),
                                "role `%s`: no brief template templates/%s" % (role, brief_name(role)))
                self.assertGreater(os.path.getsize(path), 0,
                                   "role `%s`: brief template templates/%s is empty" % (role, brief_name(role)))
        need_check()
        proc = subprocess.run([sys.executable, CHECK], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual(proc.returncode, 0, "the check on this repo exits non-zero: %s" % (proc.stdout + proc.stderr))
        self.assertEqual(proc.stdout + proc.stderr, "", "the check on this repo prints a problem line")


class Reachable(unittest.TestCase):
    """Each hat that `lease take` prints role lines for is a session role the sentence names, with a role text bullet in
    operating-model.md and a brief template, and `lease._role_lines` prints the paths of those two files. A name that is no
    hat prints no role lines. Reads the real repo; no fixture. lease is read through getattr, so a missing name fails its
    own assert and names the cause."""

    def lease(self):
        hooks = os.path.join(ROOT, "hooks")
        if hooks not in sys.path:
            sys.path.insert(0, hooks)
        import lease  # the one lease home (hooks/lease.py); it imports on the old tree too
        return lease

    def test_each_hat_is_a_session_role_with_role_text_and_a_brief_and_lease_prints_their_paths(self):
        lease = self.lease()
        hats = getattr(lease, "HATS", ())
        self.assertTrue(hats, "lease names no hat, so no take of a hat prints its role text and brief paths")
        role_lines = getattr(lease, "_role_lines", None)
        self.assertIsNotNone(role_lines, "lease has no _role_lines, so no take prints the role text and brief paths")
        roles = [role.lower() for role in session_roles(real_record())]
        model = read_live(os.path.join(ROOT, *MODEL.split("/")))
        templates = os.path.join(ROOT, *TEMPLATES.split("/"))
        for hat in hats:
            role = hat.replace("-", " ")
            with self.subTest(hat=hat):
                self.assertIn(role, roles, "hat `%s`: its role `%s` is not in the session roles sentence" % (hat, role))
                self.assertTrue(role_text(model, role), "hat `%s`: no role text bullet for `%s` in %s" % (hat, role, MODEL))
                lines = role_lines(hat)
                self.assertEqual(len(lines), 2, "hat `%s`: want two role lines, got %r" % (hat, lines))
                want_text = os.path.join(templates, "operating-model.md")
                self.assertTrue(lines[0].startswith("role text: " + want_text),
                                "hat `%s`: the role text line does not name %s: %r" % (hat, want_text, lines[0]))
                want_brief = os.path.join(templates, brief_name(role))
                self.assertEqual(lines[1], "brief: " + want_brief,
                                 "hat `%s`: the brief line does not name the brief template %s" % (hat, want_brief))
                self.assertTrue(os.path.isfile(want_brief), "hat `%s`: the brief template %s is missing" % (hat, want_brief))

    def test_a_name_that_is_no_hat_prints_no_role_lines(self):
        role_lines = getattr(self.lease(), "_role_lines", None)
        self.assertIsNotNone(role_lines, "lease has no _role_lines, so the name `merge` cannot be checked for role lines")
        self.assertEqual(role_lines("merge"), [], "a name that is no hat got role lines")


LEASE_RULE = re.compile(r"a lane (?:may take|takes) `lease/triage` only when no triage runs", re.IGNORECASE)
LANE_QUESTION = re.compile(r"triage files (?:a lane's question|it) on the page", re.IGNORECASE)


LOOK_PHRASES = (r"look: true", r"designs", r"docs/design/page-item-", r"drawn width", r"\bmix\b")
NO_PICTURE_PHRASES = (r"no-picture card", r"missing\b[^.]*\bfiles")
SHAPE_PHRASES = (r"keeps only", r"hands the rest", r"one agent per[^.;]*\bread", r"one agent per[^.;]*\bscan",
                 r"one agent per[^.;]*\bcheck")
FORM_PHRASES = (r"record-writer", r"Audit:", r"item-search --prior-work")
LANE_LOOK_PHRASES = (r"\blook\b[^.]*\bdesigns\b|\bdesigns\b[^.]*\blook\b",)
STRATEGIC_PHRASES = (r"(?i)\bstrategic\b", r"(?i)\bmundane\b")
JUDGMENT_RE = r"(?i)\bjudgment\b[^.;]*\bTriage\b|\bTriage\b[^.;]*\bjudgment\b"
ARTIFACTDATA_AGENT_PHRASES = (r"(?i)\bArtifactData\b[^.;]*\bagents?\b|\bagents?\b[^.;]*\bArtifactData\b",)
MUNDANE_PHRASES = (
    r"(?i)\bexports?\b",
    r"(?i)\b(?:PRs?|pull requests?)\b[^.;]*(?<![\w-])states?\b|(?<![\w-])states?\b[^.;]*\b(?:PRs?|pull requests?)\b",
    r"(?i)\brecord[- ]files?\b",
    r"(?i)\bhandoffs?\b[^.;]*\b(?:upkeep|keep\w*|updat\w*)\b|\b(?:upkeep|keep\w*|updat\w*)\b[^.;]*\bhandoffs?\b",
)
CAN_DO_PHRASES = (
    r"(?i)\bagents?\b[^.;]*\bcan\b[^.;]*\brun\b",
    r"(?i)\brun\b[^.;]*\bexports?\b",
    r"(?i)\bcommit\b[^.;]*\bpush\b",
    r"(?i)\bread\b[^.;]*\b(?:PRs?|pull requests?)\b",
)
# Each pair binds a word the live text already holds (count, routing, audit, measured) to its partner in one clause,
# so the pin stays red until the new claim is written.
UNFILED_PHRASES = (
    r"(?i)\bfiled\b[^.;]*\breceipts?\b|\breceipts?\b[^.;]*\bfiled\b",
    r"(?i)\bcount\w*\b[^.;]*\bfirst line\b|\bfirst line\b[^.;]*\bcount\w*\b",
    r"(?i)\bsplits the filing across agents\b",
    # The sentence that splits the filing names no fixed count: no digit, no spelled-out count, no time unit.
    r"(?i)(?:^|[.;])(?![^.;]*(?:\d|\b(?:two|three|four|five|six|seven|eight|nine|ten|minutes?|hours?|seconds?|days?)\b))"
    r"[^.;]*\bsplits the filing\b",
    r"(?i)\bparsed\b",
)
ROUTING_PHRASES = (
    r"(?i)\brouting\b[^.;]*\baudit\b|\baudit\b[^.;]*\brouting\b",
    r"(?i)\btranscript lines?\b",
)
MEASURE_PHRASES = (
    r"(?i)\bunmeasured\b",
    r"(?i)\bmeasure\w*\b[^.;]*\b(?:once|claims?)\b|\b(?:once|claims?)\b[^.;]*\bmeasure\w*\b",
)


def repo_live(case, rel):
    """The live text of a repo file. The case fails first when the file is missing."""
    path = os.path.join(ROOT, *rel.split("/"))
    case.assertTrue(os.path.isfile(path), "%s is missing" % rel)
    return read_live(path)


def role_bullet_live(case, role):
    """The live text of the role's bullet in operating-model.md, as one line.
    The case fails first when there is no bullet."""
    bullet = role_bullet(repo_live(case, MODEL), role)
    case.assertTrue(bullet, "%s has no %s bullet (a `- **%s.**` line)" % (MODEL, role.capitalize(), role.capitalize()))
    return bullet


def assert_each(case, text, phrases, where):
    """Each regex in `phrases` matches `text`. One subtest per phrase, so a miss names the phrase and its place."""
    for phrase in phrases:
        with case.subTest(phrase=phrase):
            case.assertRegex(text, phrase, "%s lacks %r" % (where, phrase))


class TriageHat(unittest.TestCase):
    """The Triage bullet in operating-model.md, read from the real repo; no fixture. The bullet holds the lease rule, the
    receive side of a lane question and Triage's duties. HatBriefs pins that brief-triage.md repeats none of them. Each
    pin reads the live text, so a fenced or commented-out line does not count."""

    def bullet(self):
        return role_bullet_live(self, "triage")

    def test_triage_bullet_says_a_lane_takes_the_lease_only_when_no_triage_runs(self):
        self.assertRegex(self.bullet(), LEASE_RULE, "the Triage bullet lacks the lease rule: a lane takes `lease/triage` only "
                                                    "when no Triage runs")

    def test_triage_bullet_says_triage_files_a_lane_question_on_the_page(self):
        self.assertRegex(self.bullet(), LANE_QUESTION, "the Triage bullet lacks the receive side: Triage files a lane's "
                                                       "question on the page")

    def test_triage_bullet_says_the_repo_is_never_marked_rolled_out(self):
        self.assertRegex(self.bullet(), r"rolled out", "the Triage bullet does not say never to mark the repo rolled out")

    def test_triage_bullet_says_the_record_branch_is_never_merged_into_main(self):
        self.assertRegex(self.bullet(), r"record branch[^.]*never merge\w* into main",
                         "the Triage bullet does not say the record branch is never merged into main")

    def test_triage_bullet_says_triage_finds_parallel_work_for_the_coordinator(self):
        self.assertRegex(self.bullet(), r"parallel work for the coordinator",
                         "the Triage bullet does not say Triage finds parallel work for the coordinator")

    def test_triage_bullet_says_triage_writes_a_role_handoff_note(self):
        self.assertRegex(self.bullet(), r"role handoff note", "the Triage bullet does not name the role handoff note")

    def test_triage_bullet_holds_a_look_question_until_each_option_has_a_design_entry(self):
        # Pins the look rule: a question about how something looks waits on a designs entry for each option.
        assert_each(self, self.bullet(), LOOK_PHRASES, "the Triage bullet")

    def test_triage_bullet_asks_for_missing_design_files_not_a_no_picture_card(self):
        # Pins the ask: Triage asks the asking session for the missing files rather than writing a card with no picture.
        assert_each(self, self.bullet(), NO_PICTURE_PHRASES, "the Triage bullet")

    def test_triage_bullet_keeps_only_its_work_and_hands_the_rest_to_agents(self):
        # Pins the delegation shape the Batch runner bullet has: one agent per read, scan and check.
        assert_each(self, self.bullet(), SHAPE_PHRASES, "the Triage bullet")

    def test_triage_bullet_names_its_brief_forms_and_the_prior_work_pre_step(self):
        # Pins each delegation's brief form (record-writer, Explore audit) and its item-search --prior-work step.
        assert_each(self, self.bullet(), FORM_PHRASES, "the Triage bullet")

    def test_triage_bullet_splits_strategic_work_from_mundane_process_work(self):
        # Pins the split: Triage keeps the strategic work, and the mundane process work goes to agents.
        assert_each(self, self.bullet(), STRATEGIC_PHRASES, "the Triage bullet")

    def test_triage_bullet_keeps_the_judgment_with_triage(self):
        # Pins that Triage keeps the judgment: what the owner meant, rulings, routing, lane messages, the question text.
        assert_each(self, self.bullet(), (JUDGMENT_RE,), "the Triage bullet")

    def test_triage_bullet_sends_artifactdata_page_reads_to_agents(self):
        # Pins that page reads through ArtifactData go to agents. Page writes stay with Triage until tested.
        assert_each(self, self.bullet(), ARTIFACTDATA_AGENT_PHRASES, "the Triage bullet")

    def test_triage_bullet_names_each_mundane_task_an_agent_takes(self):
        # Pins the four mundane tasks by name: the export, the PR states, the record file edits, the handoff upkeep.
        assert_each(self, self.bullet(), MUNDANE_PHRASES, "the Triage bullet")

    def test_triage_bullet_says_what_a_triage_agent_can_do(self):
        # Pins what a triage agent can do: run the export, commit and push, and read PRs.
        assert_each(self, self.bullet(), CAN_DO_PHRASES, "the Triage bullet")

    def test_triage_bullet_counts_unfiled_answers_at_each_wake(self):
        # Pins the unfiled count in the first line, and the filing split across agents. The sentence that splits
        # the filing holds no fixed count or time limit, since either would change a run.
        assert_each(self, self.bullet(), UNFILED_PHRASES, "the Triage bullet")

    def test_triage_bullet_audits_routing_after_each_filing_batch(self):
        # Pins the routing audit: after each filing batch one agent lists each saved answer, its owner and its transcript line.
        assert_each(self, self.bullet(), ROUTING_PHRASES, "the Triage bullet")

    def test_triage_bullet_measures_a_tool_or_agent_claim_once_or_marks_it_unmeasured(self):
        # Pins the untested-claim rule: a claim about what a tool or agent can do is measured once, or marked unmeasured.
        assert_each(self, self.bullet(), MEASURE_PHRASES, "the Triage bullet")

class CoordinatorHat(unittest.TestCase):
    """The Coordinator bullet in operating-model.md, read from the real repo; no fixture. It carries the same
    delegation shape and brief forms as the Triage bullet."""

    def test_coordinator_bullet_keeps_only_its_work_and_hands_the_rest_to_agents(self):
        assert_each(self, role_bullet_live(self, "coordinator"), SHAPE_PHRASES, "the Coordinator bullet")

    def test_coordinator_bullet_names_its_brief_forms_and_the_prior_work_pre_step(self):
        assert_each(self, role_bullet_live(self, "coordinator"), FORM_PHRASES, "the Coordinator bullet")

# The duties a hat brief held alone, or that sit below the bullets and bind one role. A take prints the role's bullet
# only, so the bullet holds each one, or names the section that does. Each row: (label, a regex on the printed bullet).
BULLET_DUTIES = {
    "coordinator": (
        ("says its role pick before it starts", r"(?i)\bpick\w*\b[^.]*\bbefore\b|\bbefore\b[^.]*\bpick\b"),
        ("merges a draft only its own", r"(?i)\bdraft\b[^.;]*\bits own\b"),
        ("runs no batch merge", r"(?i)\bno batch merge\b"),
        ("runs no merge --role call", r"merge --role"),
        ("an owner grant lands in CLAUDE.md or the merge config", r"(?i)\bmerge tool's config\b"),
        ("starts an arbiter only on the owner's grant", r"(?i)\barbiter\b[^.;]*\bonly on the owner's grant\b"),
        ("starts no consultant",
         r"(?i)\b(?:not|never)\b[^.;]*\bstart\w*\b[^.;]*\bconsultant\b|\bowner\b[^.;]*\bstarts\b[^.;]*\bconsultant\b"
         r"|\bconsultant\b[^.;]*\bowner does\b"),
        ("shares a scarce machine with another coordinator", r"(?i)\bscarce machine\b"),
        ("compliance only in another repo", r"(?i)\banother repo\b"),
        ("when it rotates a standing session", r"Rotation of standing sessions|(?i:goes stale)"),
        ("where its lane briefs go", r'briefs/<step>-<slug>\.md|"Briefs"|## Briefs'),
    ),
    "triage": (
        ("reads the outbox at each wake", r"roadmap/outbox/|Messages between sessions"),
        ("the filing rules", r"\bFiling\b"),
    ),
    "batch runner": (
        ("holds no grant of its own", r"(?i)\bno grant of its own\b"),
        ("the combine train", r"(?i)\bcombine train\b"),
        ("builds the combined branch", r"combine_train(?:\.py)?`? --build"),
        ("runs the revert PR", r"(?i)\brevert PR\b"),
        ("confirms again once a queued PR is merged", r"\bMERGED\b[^.;]*--confirm[^.;]*\bagain\b"),
        ("a lane-lint PASS does not count at a merge queue", r"(?i)\blane-lint PASS\b[^.;)]*\bnot count\b"),
        ("refuses a red lane", r"(?i)\bred lane\b"),
        ("archives a lane whose PR a replacement closed", r"(?i)\barchiv\w+[^.;]*\breplac"),
        ("reads a listed idle lane first", r"get_session"),
        ("skips unpushed work", r"(?i)\bunpushed work\b"),
        ("skips records on another head", r"(?i)\brecords on another head\b"),
        ("skips a lane waiting on the owner", r"(?i)\bwaiting on the owner\b"),
        ("archiving stays its own act", r"(?i)\barchiv\w+[^.;]*\bown act\b|\bkeeps\b[^.;]*\barchiv"),
        ("merges no PR whose own run is red", r"(?i)\bown run is red\b"),
        ("reruns a red main first", r"(?i)\brerun\b"),
        ("merges nothing while main is unknown", r"\bUNKNOWN\b"),
        ("the grant covers the merge act only", r"(?i)\bmerge act only\b"),
        ("net value still applies", r"(?i)\bnet[- ]value\b"),
        ("writes a role handoff note", r"(?i)\brole handoff note\b"),
    ),
}


class BulletDuties(unittest.TestCase):
    """Each duty in BULLET_DUTIES is in the bullet that `lease take` prints (hooks/lease.py _bullet). Real repo."""

    def test_each_hat_bullet_holds_the_duties_its_brief_held(self):
        lease = Reachable().lease()
        for role, duties in BULLET_DUTIES.items():
            lines = lease._bullet(os.path.join(ROOT, *MODEL.split("/")), "- **%s.**" % role.capitalize())
            self.assertTrue(lines, "a take prints no %s bullet" % role)
            bullet = one_line(" ".join(lines))
            for label, phrase in duties:
                with self.subTest(role=role, duty=label):
                    self.assertTrue(re.search(phrase, bullet), "the printed %s bullet lacks the duty: %s (%r)"
                                    % (role, label, phrase))


HAT_SECTIONS = ["Files", "Rulings", "Done-check", "Report cap"]


class HatBriefs(unittest.TestCase):
    """The brief of each hat holds only the grant, the fill-ins, the start step, the done-check and the report cap
    (decision session-tiers, Role text in a brief). A take prints the bullet, so the brief repeats none of it."""

    def briefs(self):
        hats = Reachable().lease().HATS
        self.assertTrue(hats, "lease names no hat")
        for hat in hats:
            yield hat, repo_live(self, brief_path(hat.replace("-", " ")))

    def test_no_hat_brief_has_a_task_section_or_any_extra_section(self):
        for hat, brief in self.briefs():
            with self.subTest(hat=hat):
                self.assertEqual(re.findall(r"(?m)^## (.*?)[ \t]*$", brief), HAT_SECTIONS,
                                 "the %s brief has other sections than %s" % (hat, HAT_SECTIONS))

    def test_no_hat_brief_holds_role_text_above_its_sections(self):
        # The first paragraph is the grant and the fill-ins. After it, only the start step and the cs- tag sentences stay.
        for hat, brief in self.briefs():
            name = hat.replace("-", " ").capitalize()
            paragraphs = [p for p in re.split(r"\n[ \t]*\n", brief.split("\n## ")[0]) if p.strip()]
            with self.subTest(hat=hat):
                self.assertTrue(paragraphs, "the %s brief has nothing above its sections" % hat)
                extra = [line[:60] for line in paragraphs[0].splitlines()
                         if not line.startswith(("Grant:", name + " brief:"))]
                for paragraph in paragraphs[1:]:
                    if paragraph.startswith(("Start step", "If `lease take`")):
                        continue
                    extra += [sentence[:60] for sentence in re.split(r"(?<=\.)\s+", one_line(paragraph))
                              if not re.search(r"cs-|\btag", sentence)]
                self.assertEqual(extra, [], "the %s brief has text that is no grant, fill-in, start step or tag" % hat)
                self.assertIsNone(LEASE_RULE.search(one_line(" ".join(paragraphs))),
                                  "the %s start step repeats the bullet's lease rule" % hat)

    def test_each_hat_brief_still_names_its_build_tag(self):
        for hat, brief in self.briefs():
            with self.subTest(hat=hat):
                self.assertIn("cs-build:%s" % hat, brief, "the %s brief lost its cs-build tag line" % hat)

    def test_each_hat_brief_keeps_its_fill_ins_done_check_and_report_cap(self):
        for hat, brief in self.briefs():
            with self.subTest(hat=hat):
                parts = re.split(r"(?m)^## (.*?)[ \t]*$", brief)
                bodies = {name: body.strip() for name, body in zip(parts[1::2], parts[2::2])}
                self.assertEqual(bodies.get("Files"), "{{files}}", "the %s brief's Files is not the fill-in" % hat)
                self.assertEqual(bodies.get("Rulings"), "{{rulings}}", "the %s brief's Rulings is not the fill-in" % hat)
                self.assertTrue(bodies.get("Done-check"), "the %s brief has no done-check" % hat)
                self.assertTrue(bodies.get("Report cap"), "the %s brief has no report cap" % hat)


class LaneBrief(unittest.TestCase):
    def test_lane_brief_sends_the_designs_entries_with_a_look_question(self):
        # Pins that a lane asking a look question sends its designs entries with it, so Triage can check them.
        path = brief_path("lane")
        assert_each(self, one_line(repo_live(self, path)), LANE_LOOK_PHRASES, path)


class BatchRunnerShape(unittest.TestCase):
    """Green control: the Batch runner bullet already has the delegation shape the Triage and Coordinator pins name."""

    def test_batch_runner_bullet_keeps_only_its_work_and_hands_the_rest_to_agents(self):
        assert_each(self, role_bullet_live(self, "batch runner"), (r"keeps only", r"hands the rest"),
                    "the Batch runner bullet")


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


if __name__ == "__main__":
    unittest.main()
