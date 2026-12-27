#!/usr/bin/env python3
"""Cases for skills/project-ops/scripts/scaffold.py and protect.py. Standard library only.

    python3 skills/project-ops/tests/test_scaffold.py

Each case runs the scaffold into an empty temp folder, the dry run of the skill. The cases prove
the file list, the filled placeholders, the refusal over an existing file, and that nothing the
skill writes or ships names this project's threads, sessions or people. The HandoffCheck cases
judge scripts/check_handoff.py, and the Scaffold cases name the template lines that feed it.
Temp files: the run folder of lint/_test_temp.py (decision test-temp-standard).
"""
import base64
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, "scripts"))
sys.path.insert(1, os.path.join(SKILL, "..", "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import protect  # noqa: E402
import scaffold  # noqa: E402

try:
    import check_handoff  # noqa: E402
except ModuleNotFoundError as e:  # Only a missing check_handoff.py: a broken one must fail loud.
    if e.name != "check_handoff":
        raise
    check_handoff = None
CLI = os.path.join(SKILL, "scripts", "check_handoff.py")
RUN_FOLDER = None  # made in setUpModule

EXPECTED = [
    "CLAUDE.md",
    "roadmap/README.md",
    "roadmap/outbox/README.md",
    "roadmap/data/steps/.gitkeep",
    "roadmap/data/topics/.gitkeep",
    "roadmap/data/meta/.gitkeep",
    "briefs/.gitkeep",
    "handoffs/.gitkeep",
]
# A claude.ai thread or session id, the owner's names, and the live page of this project.
PRIVATE = re.compile(r"cmsg_|session_[0-9A-Za-z]{8}|shiv|R3iCpK91QRjC5he8bwfY7m", re.IGNORECASE)


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = scaffold.main(list(args))
    return code, out.getvalue(), err.getvalue()


def tree(root):
    found = {}
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            path = os.path.join(base, name)
            with open(path, encoding="utf-8") as f:
                found[os.path.relpath(path, root).replace(os.sep, "/")] = f.read()
    return found


def pages_section(text):
    """The body of the `## Pages` section of a hand-off, or None."""
    m = re.search(r"## Pages\n(.*?)(?=\n## |\Z)", text, re.S)
    return m.group(1) if m else None


def rotation_rule(text):
    """The `## Rotation of standing sessions` section of the operating model."""
    return re.search(r"## Rotation of standing sessions.*?(?=\n## )", text, re.S).group(0)


def rotation_steps(rule):
    """The numbered steps of the rotation rule, number -> text on one line."""
    return dict(zip(map(int, re.findall(r"(?m)^\s+(\d+)\.\s", rule)),
                    [" ".join(t.split()) for t in re.split(r"(?m)^\s+\d+\.\s", rule)[1:]]))


# The lane brief's claims are judged one sentence at a time, so a neighbour's words cannot supply one.
NEGATION = r"\b(?:never|not|no|neither|nor|cannot|can't|won't)\b"
SHARING = r"\b(?:shar(?:e|es|ed|ing)|same (?:checkout|worktree)|one (?:checkout|worktree))\b"
# A sentence with no negation at all: the affirmative form of a claim, so its inverse cannot pass.
NO_NEGATION = r"^(?!.*" + NEGATION + r")"
# The builder may do the act: a permission word sits right before the verb, with no negation between.
PERMITS = (r"\bbuilders?\s+(?:may|can|could|might|(?:is|are)\s+(?:allowed|free)\s+to)\s+(?:also\s+)?"
           r"(?:cherry|amend|rewrit|rebas|squash|reword)")
# The builder never does it: the negation sits right before the verb, so a clause after the verb cannot supply it.
NEVER_REWRITES = (r"(?:\bbuilders?\s+(?:(?:must|do|does|shall|will)\s+)?(?:never|not|neither|cannot|can't|won't)\s+"
                  r"|\bno builders?\s+(?:(?:may|can|should)\s+)?)(?:cherry|amend|rewrit|rebas|squash|reword)")


def sentences(text):
    """The text, whitespace flattened and split after each sentence end."""
    return re.split(r"(?<=[.!?])\s+", " ".join(text.split()))


def has_sentence(sents, *patterns):
    """True when one sentence matches every pattern. No sentence at all is False, never an error."""
    return any(all(re.search(p, s, re.I) for p in patterns) for s in sents)


def denies_sharing(sentence):
    """True when the sentence says the agents never share a checkout: a negation, then `share` within a few words, or `share no`."""
    return (re.search(NEGATION + r"\W+(?:\w+\W+){0,3}?" + SHARING, sentence, re.I) is not None
            or re.search(SHARING + r"\s+(?:no|none)\b", sentence, re.I) is not None)


class TempDest(unittest.TestCase):
    def setUp(self):
        self.dest = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.dest)


class Scaffold(TempDest):

    def test_writes_the_skeleton(self):
        code, out, err = run("--dest", self.dest, "--repo", "acme/widgets")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.split(), EXPECTED)
        self.assertEqual(sorted(tree(self.dest)), sorted(EXPECTED))

    def test_fills_the_placeholders(self):
        run("--dest", self.dest, "--repo", "acme/widgets", "--branch", "record")
        files = tree(self.dest)
        self.assertIn("acme/widgets, branch `record`", files["CLAUDE.md"])
        for rel, text in files.items():
            self.assertNotIn("{{", text, rel)

    def test_readme_points_at_the_roadmap_skill(self):
        run("--dest", self.dest, "--repo", "acme/widgets")
        readme = tree(self.dest)["roadmap/README.md"]
        self.assertIn("skills/roadmap", readme)
        self.assertIn("--live", readme)
        self.assertNotIn("build.py` on the", readme)
        self.assertNotIn("has no page", readme)

    def test_skill_files_name_no_stale_builder(self):
        for rel, text in tree(SKILL).items():
            if rel.startswith("tests/"):
                continue
            self.assertNotRegex(text, r"(?<!skills/)roadmap/build\.py", rel)
            self.assertNotIn("has no page", text, rel)

    def test_triage_passes_live_at_each_publish(self):
        text = tree(SKILL)["templates/operating-model.md"]
        bullet = re.search(r"- \*\*Triage\.\*\*.*?(?=\n- \*\*)", text, re.S).group(0)
        flat = " ".join(bullet.split())  # a line wrap must not split a phrase
        # The roadmap is a block of the repo's one page, which the page writer publishes (skill roadmap).
        self.assertRegex(flat, r"builds? the roadmap block", "triage must build the roadmap block")
        self.assertIn("--block", flat)
        self.assertIn("--live", flat)
        self.assertNotRegex(flat, r"(?i)roadmap page", "the roadmap is no page of its own: triage builds a block, the page writer publishes it")

    def assertInOrder(self, flat, clauses):
        at = [flat.find(x) for x in clauses]
        for clause, pos in zip(clauses, at):
            self.assertNotEqual(pos, -1, clause)
        self.assertEqual(at, sorted(at), clauses)

    def test_handoff_template_lists_pages_to_watch(self):
        text = tree(SKILL)["templates/role-handoff.md"]
        section = pages_section(text)
        self.assertIsNotNone(section, "no Pages section")
        self.assertRegex(section, r"(?m)^Watches stopped at <time>$")
        flat = " ".join(section.split())
        self.assertIn("The URL of each page this role owns", flat)
        self.assertInOrder(flat, (
            "old session stopped watching each one at that time",
            "answered each comment still open at that time",
            "wrote this file",
            "successor watches each one at once",
            "reads its comments since that time"))

    def test_handoff_rule_moves_page_watches(self):
        text = tree(SKILL)["templates/operating-model.md"]
        flat = " ".join(rotation_rule(text).split())
        self.assertInOrder(flat, (
            "old session stops watching each page its role owns",
            "It notes the time",
            "answers each comment still open at that time",
            "It drains its work in flight",
            "writes the hand-off file",
            "with that time",
            "each wait it handed over",
            "coordinator archives the old session",
            "coordinator starts the successor from the hand-off file",
            "successor watches each page at once",
            "reads each page's comments since the time in the hand-off file"))
        self.assertIn("The coordinator sends no broadcast. Sessions read the roster.", flat)
        self.assertEqual(flat.count("coordinator starts the successor from"), 1,
                         "one hand-off, one bullet")
        self.assertIn("external_metadata.context_usage", flat)
        # session-tiers (owner): no usage limit. A standing session runs until autocompact.
        self.assertNotIn("<triage limit>", flat, "the rotation section still names the triage limit")
        self.assertNotIn("<batch runner limit>", flat, "the rotation section still names the batch runner limit")
        self.assertIn("The coordinator never hands its own sessions to a successor", flat)

    def rotation_flat(self):
        """The rotation section, flattened. The scope comes first: a missing section fails here, once."""
        text = tree(SKILL)["templates/operating-model.md"]
        self.assertIn("## Rotation of standing sessions", text, "the operating model has no rotation section")
        return " ".join(rotation_rule(text).split())

    def test_rotation_follows_the_no_limit_ruling(self):
        # session-tiers (owner): no usage limit. A standing session runs until
        # autocompact, and the coordinator rotates it only when it goes stale or breaks.
        flat = self.rotation_flat()
        for clause in ("session-tiers", "goes stale or breaks", "runs until autocompact"):
            with self.subTest(clause=clause):
                self.assertIn(clause, flat, f"the rotation section does not say {clause!r}")
        with self.subTest(clause="arbiter"):
            self.assertRegex(flat, r"\barbiter\b", "the rotation section does not name the arbiter")

    def test_rotation_names_no_limit_or_exemption(self):
        # session-tiers (owner): no usage limit, so no limit to be at or to exempt from.
        flat = self.rotation_flat()
        self.assertIn("The coordinator never hands its own sessions to a successor", flat,
                      "the rotation section lost its coordinator rule, so a cut-off section would pass")
        for stale in ("<triage limit>", "<batch runner limit>", "at its limit", "phase change", "exempt"):
            with self.subTest(stale=stale):
                self.assertNotIn(stale, flat.lower(), f"the rotation section still names {stale!r}")

    def test_roster_has_no_exemptions_line_and_no_hand_rows(self):
        # session-tiers (owner): no usage limit, so the roster has no exemption line. decision lease: a standing session
        # appears by taking its hat lease, so the roster template names no hand row. A hatless role keeps none.
        text = tree(SKILL)["templates/roster.md"]
        self.assertIn("## Standing sessions", text, "the roster has no standing sessions section")
        self.assertNotRegex(text, r"(?m)^Exemptions:", "the roster still has an Exemptions line")
        self.assertRegex(text, r"(?i)takes? (its|a) hat lease", "the roster does not say a standing session takes its hat lease to appear")
        self.assertNotRegex(text, r"(?m)^- (Coordinator|Triage|Batch runner|Arbiter|Consultant)\b",
                            "the roster template still holds a hand row for a standing role")

    def test_skill_names_no_usage_tally(self):
        # session-tiers (owner): rotation runs until autocompact, not by a usage tally.
        flat = " ".join(tree(SKILL)["SKILL.md"].split())
        self.assertIn("name: project-ops", flat, "SKILL.md has no project-ops name")
        self.assertNotRegex(flat, r"(?i)usage tally", "SKILL.md still names a usage tally")

    def test_handoff_template_has_the_open_items_and_watch_lines(self):
        # The two fixed forms that scripts/check_handoff.py reads. A placeholder stands in for the values.
        section = pages_section(tree(SKILL)["templates/role-handoff.md"])
        self.assertIsNotNone(section, "no Pages section")
        line = re.search(r"(?m)^Open items: .*$", section)
        self.assertIsNotNone(line, "no `Open items:` line")
        # The home of the items is a URL, or `none`. A hand-off never carries item ids (the triage incident).
        self.assertRegex(line.group(0), r"(?i)\burl\b", "the `Open items:` line must offer the items collection by URL")
        self.assertRegex(line.group(0), r"\bnone\b", "the `Open items:` line must offer `none`")
        self.assertNotRegex(line.group(0), r"<n\b|\.\.\.", "the `Open items:` line must not offer a list of ids")
        self.assertNotRegex(section, r"(?i)number of each", "the Pages section must not tell the role to copy item numbers")
        self.assertRegex(section, r"(?m)^Watch: \S", "no `Watch: <page URL>` line")

    def test_rotation_runs_the_handoff_check_before_the_successor_starts(self):
        rule = rotation_rule(tree(SKILL)["templates/operating-model.md"])
        steps = rotation_steps(rule)
        holders = [n for n, text in sorted(steps.items()) if "check_handoff.py" in text]
        self.assertTrue(holders, "no rotation step names check_handoff.py")
        self.assertIn(holders[0], (3, 4), "the check belongs to the hand-off file step")
        self.assertInOrder(" ".join(rule.split()), (
            "writes the hand-off file",
            "check_handoff.py",
            "coordinator starts the successor from the hand-off file"))

    def test_rotation_hand_off_names_the_home_of_the_open_items_not_each_item(self):
        rule = rotation_rule(tree(SKILL)["templates/operating-model.md"])
        step = rotation_steps(rule)[3]
        self.assertIn("writes the hand-off file", step, "step 3 is the hand-off file step")
        self.assertIn("items collection", step, "step 3 must name the home of the open items")
        self.assertRegex(step, r"\bURL\b")
        self.assertNotRegex(step, r"(?i)\beach open\b[\w\s-]*\bitem\b", "step 3 must not copy each open item into the file")

    def test_tiers_start_as_a_trio(self):
        text = tree(SKILL)["templates/operating-model.md"]
        tiers = re.search(r"## Session tiers.*?(?=\n## )", text, re.S).group(0)
        flat = " ".join(tiers.split())
        self.assertIn("starts triage before any lane", flat)
        self.assertIn("checks whether that repo has an active coordinator", flat)
        self.assertIn("It does not wait for a reply.", flat)
        self.assertIn("`~/.claude/bin/lease show coordinator --repo-dir <a checkout of that repo>`", flat)
        coordinator = re.search(r"- \*\*Coordinator\.\*\*.*?(?=\n- \*\*)", tiers, re.S).group(0)
        self.assertIn("A lane takes the lease `step-<step id>`", " ".join(coordinator.split()))

    def test_no_template_names_a_session_tag(self):
        templates = {name: text for name, text in tree(SKILL).items() if name.startswith("templates/")}
        self.assertIn("templates/brief.md", templates, "scope: the walk missed the templates")
        tagged = sorted(name for name, text in templates.items() if re.search(r"\bcs-", text))
        self.assertEqual(tagged, [], "these templates name a session tag")
        whom = r"(?:itself|themselves|yourself|(?:its|your|another|the|that|each|a) (?:own |new |other )?(?:session|lane)\b(?!['\u2019]))"
        told = re.compile(r"\btag(?:s|ging)?\s+" + whom + r"|\b(?:sets?|adds?|puts?)\b[^.]{0,40}\btags?\s+(?:on|to)\s+" + whom, re.I)
        for sentence, refused in (("It stops and tags itself archive-ready.", True), ("Set a tag on the new session.", True),
                                  ("Tag the lane's line `[lane]`.", False), ("Push the git tag to origin.", False),
                                  ("No session sets a tag.", False)):
            self.assertEqual(bool(told.search(sentence)), refused, "the instruction pattern misjudges: " + sentence)
        telling = sorted("%s: %s" % (name, s) for name, text in templates.items() for s in sentences(text) if told.search(s))
        self.assertEqual(telling, [], "these template sentences tell a session to tag a session")

    def brief_sentences(self):
        """The lane brief as sentences. The scope comes first: a wrong file fails here, once."""
        text = tree(SKILL)["templates/brief.md"]
        self.assertIn("Lane brief:", text, "scope: templates/brief.md is not the lane brief")
        return sentences(text)

    def test_brief_isolates_test_author_and_builder(self):
        sents = self.brief_sentences()
        with self.subTest(claim="own isolated worktree"):
            self.assertTrue(
                has_sentence(sents, r"test[- ]author", r"\bbuilders?\b", r"\b(?:each|both|separately)\b",
                             r"\b(?:own|separate|dedicated)\b", r"\b(?:isolated|separate|dedicated)\b",
                             r"\b(?:worktrees?|checkouts?)\b"),
                "no sentence says the test-author and the builder each get their own isolated worktree")
        with self.subTest(claim="never share"):
            self.assertTrue(
                any(re.search(SHARING, s, re.I) and denies_sharing(s) for s in sents),
                "no sentence says the test-author and the builder never share a worktree")

    def test_brief_lands_test_commits_before_builder_starts(self):
        sents = self.brief_sentences()
        with self.subTest(claim="test commit lands first"):
            self.assertTrue(
                has_sentence(sents, r"\btest[- ]commits?\b", r"\b(?:lands?|landed|pushed|committed)\b",
                             r"\b(?:on|onto|to) the (?:lane )?branch\b",
                             r"\b(?:before|ahead of|prior to)\b.*\bbuilders?\b.*\bstart", NO_NEGATION),
                "no sentence says a test commit lands on the lane branch before the builder starts")
        with self.subTest(claim="builder starts from the branch head"):
            self.assertTrue(
                has_sentence(sents, r"\bbuilders?\b", r"\bworktrees?\b", r"\bstart\w*", r"\bfrom\b",
                             r"\b(?:head|tip)\b", NO_NEGATION),
                "no sentence says the builder's worktree starts from the branch head")

    def test_brief_forbids_builder_rewriting_test_commits(self):
        sents = self.brief_sentences()
        self.assertTrue(
            has_sentence(sents, NEVER_REWRITES, r"\bamend\w*", r"\b(?:rewrit|rebas|reword|squash)\w*",
                         r"\btest[- ]commits?\b"),
            "no sentence says the builder never cherry-picks, amends or rewrites a test commit")

    def test_brief_grants_no_shared_checkout_and_no_builder_rewrite(self):
        sents = self.brief_sentences()
        shared = [s for s in sents if re.search(SHARING, s, re.I) and not denies_sharing(s)]
        grants = [s for s in sents if re.search(PERMITS, s, re.I)]
        with self.subTest(claim="shared checkout"):
            self.assertEqual(shared, [], "a sentence says the test-author and the builder share a checkout")
        with self.subTest(claim="builder rewrite"):
            self.assertEqual(grants, [], "a sentence lets the builder cherry-pick, amend or rewrite a test commit")

    def test_brief_says_where_lane_lint_runs(self):
        files = tree(SKILL)
        self.assertIn("templates/brief.md", files)  # the scope first: a missing brief fails here, once
        flat = " ".join(files["templates/brief.md"].split())
        self.assertIn("Run `merge --lane-lint` from the main checkout, never from a session or agent "
                      "isolated in a worktree: Claude Code's worktree check can refuse it there.", flat,
                      "templates/brief.md does not say where lane lint runs")

    def test_brief_has_a_prior_work_placeholder_line(self):
        files = tree(SKILL)
        self.assertIn("templates/brief.md", files)  # the scope first: a missing brief fails here, once
        prior = [line.strip() for line in files["templates/brief.md"].splitlines()
                 if line.strip().startswith("Prior work:")]
        self.assertEqual(len(prior), 1, "templates/brief.md has %d Prior work lines, want one placeholder" % len(prior))
        self.assertRegex(prior[0], r"^Prior work:\s*<[^>]+>$",
                         "the Prior work line of templates/brief.md is not a placeholder the coordinator fills")

    def test_writes_nothing_private(self):
        run("--dest", self.dest, "--repo", "acme/widgets")
        for rel, text in tree(self.dest).items():
            self.assertIsNone(PRIVATE.search(text), rel)

    def test_ships_nothing_private(self):
        for rel, text in tree(SKILL).items():
            if rel.startswith("tests/"):
                continue
            self.assertIsNone(PRIVATE.search(text), rel)

    def test_refuses_over_an_existing_file(self):
        with open(os.path.join(self.dest, "CLAUDE.md"), "w", encoding="utf-8") as f:
            f.write("mine\n")
        code, out, err = run("--dest", self.dest, "--repo", "acme/widgets")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("CLAUDE.md", err)
        self.assertEqual(tree(self.dest), {"CLAUDE.md": "mine\n"})

    def test_failed_write_leaves_no_files(self):
        # A file named like a folder the scaffold makes fails the write after earlier files land.
        with open(os.path.join(self.dest, "briefs"), "w", encoding="utf-8") as f:
            f.write("x")
        code, out, err = run("--dest", self.dest, "--repo", "acme/widgets")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("write failed", err)
        self.assertEqual(tree(self.dest), {"briefs": "x"})

    def test_second_run_changes_nothing(self):
        run("--dest", self.dest, "--repo", "acme/widgets")
        before = tree(self.dest)
        code, _, _ = run("--dest", self.dest, "--repo", "acme/widgets")
        self.assertEqual(code, 1)
        self.assertEqual(tree(self.dest), before)

    def test_bad_arguments(self):
        self.assertEqual(run("--dest", self.dest, "--repo", "widgets")[0], 2)
        self.assertEqual(run("--dest", self.dest, "--repo", "a/b", "--branch", "x y")[0], 2)
        self.assertEqual(run("--dest", os.path.join(self.dest, "none"), "--repo", "a/b")[0], 2)
        self.assertEqual(tree(self.dest), {})


PAGE = "https://claude.ai/code/artifact/example"
PAGE_TWO = "https://claude.ai/code/artifact/example-two"
ITEMS = "https://claude.ai/code/artifact/example/items"  # the waiting page's items collection
# Each is a list of ids or numbers, which a hand-off must not carry. `05` and `0, 4` start with a zero.
IDS = ("12", "7", "10", "12, 14", "05", "0, 4", "A12, B14")
# A URL beside an id list is still a copied id list: the ids go stale, the URL does not.
IDS_BESIDE_URL = (f"12, 14, 15 ({PAGE})", f"{PAGE} 12, 14", f"#12 {PAGE}")
# A placeholder, or a URL that holds `<` or `>`, is no page and no items home.
BAD_WATCHES = ("https://<page-url>", "<page URL>", "https://claude.ai/code/artifact/<id>",
               "https://claude.ai/code/artifact/example>")
# The words of a missing Watch line. A Watch line that is there but wrong names its fault instead.
NO_WATCH_LINE = re.compile(r"(?i)\bno\s+`?watch\b")
# A message that still offers item numbers as the way to fill the `Open items:` line.
OFFERS_IDS = re.compile(r"(?i)\bitem numbers?\b")


def handoff_text(open_items="none", watches=()):
    """A full role hand-off. open_items=None leaves the `Open items:` line out. Each watch is the
    text after `Watch: `, one line each. The one fixture of the HandoffCheck cases: a case adds an option, never a copy."""
    pages = ["Watches stopped at 10:00", ""]
    if open_items is not None:
        pages.append(f"Open items: {open_items}")
    pages.extend(f"Watch: {w}" for w in watches)
    return "\n".join([
        "# Triage handoff, 2026-01-02", "",
        'From "old triage" at the limit. Checked: main abc1234, record branch def5678.', "",
        "## Standing instructions", "", "Don't skip the check.", "",
        "## State", "", "Item 12 is in flight.", "",
        "## Pages", "", *pages, "",
        "## Sessions", "", "The batch runner.", ""])


def problems(text):
    """handoff_problems(text), or a failure of the one case when check_handoff.py does not exist yet."""
    if check_handoff is None:
        raise AssertionError("skills/project-ops/scripts/check_handoff.py does not exist")
    return check_handoff.handoff_problems(text)


class HandoffCheck(TempDest):
    """A save of the waiting page wakes only a session that watches it. A successor that inherits open items
    and gets no Watch line hears nothing (the owner's two test saves). The check judges the hand-off file."""

    def test_open_items_without_a_watch_line_is_one_problem(self):
        found = problems(handoff_text(ITEMS))
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], r"(?i)watch")

    def test_a_watch_line_without_a_url_is_no_watch(self):
        for watch in ("", "<page URL>", "none"):
            with self.subTest(watch=watch):
                found = problems(handoff_text(ITEMS, [watch]))
                self.assertEqual(len(found), 1, found)
                self.assertRegex(found[0], r"(?i)watch")

    def test_open_items_with_a_watch_line_is_ok(self):
        for items in (ITEMS, "http://example.test/items"):
            with self.subTest(items=items):
                self.assertEqual(problems(handoff_text(items, [PAGE])), [])
                self.assertEqual(problems(handoff_text(items, [PAGE, PAGE_TWO])), [])

    def test_a_list_of_ids_is_a_problem_that_names_the_url_home(self):
        # A copied id list goes stale after a compaction and keeps closed items (the triage incident).
        for items in IDS + IDS_BESIDE_URL:
            with self.subTest(items=items):
                found = problems(handoff_text(items, [PAGE]))
                self.assertEqual(len(found), 1, found)
                self.assertRegex(found[0], r"(?i)items collection")
                self.assertRegex(found[0], r"(?i)\burl\b")
                self.assertRegex(found[0], r"(?i)\bids?\b")
                self.assertNotRegex(found[0], OFFERS_IDS)

    def test_a_url_alone_or_with_words_or_digits_in_its_path_is_ok(self):
        # The fix for ids beside a URL must not flag the URL itself: its path may hold digits.
        for items in (ITEMS, PAGE, f"see {ITEMS}", "https://claude.ai/code/artifact/abc123/items",
                      f"none, see {PAGE}"):
            with self.subTest(items=items):
                self.assertEqual(problems(handoff_text(items, [PAGE])), [])

    def test_a_count_in_parentheses_beside_the_url_is_no_id(self):
        # "(3 open)" counts the open items; it copies no id. A real id beside the URL is still caught.
        self.assertEqual(problems(handoff_text(ITEMS, [PAGE])), [])
        found = problems(handoff_text(f"{ITEMS} #123", [PAGE]))
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], r"(?i)\bids?\b")
        self.assertEqual(problems(handoff_text(f"{ITEMS} (3 open)", [PAGE])), [])

    def test_ids_written_inside_a_count_in_parentheses_are_still_caught(self):
        # The count is no id, but an id written inside the parentheses is: each one still gives the one problem.
        for items in (f"{ITEMS} (3 open: 12, 13)", f"{ITEMS} (2 open: #34)", f"{ITEMS} (3 open, ids 12 14)"):
            with self.subTest(items=items):
                found = problems(handoff_text(items, [PAGE]))
                self.assertEqual(len(found), 1, found)
                self.assertRegex(found[0], r"ids?")

    def test_a_placeholder_url_is_no_items_home(self):
        for items in BAD_WATCHES:
            with self.subTest(items=items):
                found = problems(handoff_text(items, [PAGE]))
                self.assertEqual(len(found), 1, found)
                self.assertIn("Open items", found[0])
                self.assertNotRegex(found[0], OFFERS_IDS)

    def test_no_open_items_still_needs_a_watch_url_or_watch_none(self):
        # Every role that rotates owns a page, so each hand-off names a real Watch URL.
        # The one exception is `Watch: none` together with `Open items: none`.
        self.assertEqual(problems(handoff_text("none", [PAGE])), [])
        self.assertEqual(problems(handoff_text("none", ["none"])), [])
        for watches in ((), ("<page URL>",)):
            with self.subTest(watches=watches):
                found = problems(handoff_text("none", watches))
                self.assertEqual(len(found), 1, found)
                self.assertRegex(found[0], r"(?i)watch")

    def test_open_items_with_watch_none_is_a_problem(self):
        found = problems(handoff_text(ITEMS, ["none"]))
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], r"(?i)watch")

    def test_a_none_line_with_extra_text_is_none(self):
        for items in ("none (all answered)", "None.", "0"):
            with self.subTest(items=items):
                self.assertEqual(problems(handoff_text(items, [PAGE])), [])
                self.assertEqual(problems(handoff_text(items, ["none"])), [])

    def test_a_number_that_starts_with_a_zero_is_not_none(self):
        # `0` is none. `05` and `0, 4` are ids: the zero needs a word boundary after it.
        for items in ("10", "05", "0, 4", "007"):
            with self.subTest(items=items):
                self.assertTrue(problems(handoff_text(items, ["none"])), "read as `none`")

    def test_a_placeholder_url_is_no_watch(self):
        for items in (ITEMS, "none"):
            for watch in BAD_WATCHES + ("https://<page-url> (waiting page)",):
                with self.subTest(items=items, watch=watch):
                    found = problems(handoff_text(items, [watch]))
                    self.assertEqual(len(found), 1, found)

    def test_a_watch_line_with_trailing_text_counts(self):
        for items in (ITEMS, "none"):
            with self.subTest(items=items):
                self.assertEqual(problems(handoff_text(items, [PAGE + " (waiting page)"])), [])

    def test_a_watch_line_that_is_wrong_says_what_is_wrong(self):
        # A Watch line that is there must not draw the message of a missing one.
        for watch in BAD_WATCHES + ("", "none"):
            with self.subTest(watch=watch):
                found = problems(handoff_text(ITEMS, [watch]))
                self.assertEqual(len(found), 1, found)
                self.assertNotRegex(found[0], NO_WATCH_LINE)
                if watch not in ("", "none"):
                    self.assertIn(watch, found[0])

    def test_a_missing_open_items_line_is_a_problem(self):
        for watches in ((), (PAGE,)):
            with self.subTest(watches=watches):
                found = problems(handoff_text(None, watches))
                self.assertTrue(found, "the hand-off must say whether items are open")
                self.assertTrue(any("Open items" in p for p in found), found)
                self.assertFalse(any(OFFERS_IDS.search(p) for p in found), found)
                self.assertTrue(any(re.search(r"(?i)\burl\b", p) for p in found), "the message must offer the URL home")

    def cli(self, *args):
        self.assertTrue(os.path.isfile(CLI), "skills/project-ops/scripts/check_handoff.py does not exist")
        r = subprocess.run([sys.executable, CLI, *args], capture_output=True, text=True)
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode, r.stdout, r.stderr

    def write(self, text, name="handoff.md"):
        path = os.path.join(self.dest, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    def test_cli_exits_0_and_says_so_when_ok(self):
        code, out, err = self.cli(self.write(handoff_text(ITEMS, [PAGE])))
        self.assertEqual(code, 0, out + err)
        self.assertTrue(out.strip(), "an ok hand-off prints its verdict")

    def test_cli_exits_1_and_prints_each_problem(self):
        text = handoff_text(ITEMS)
        expected = problems(text)
        self.assertTrue(expected)
        code, out, err = self.cli(self.write(text))
        self.assertEqual(code, 1, out + err)
        for p in expected:
            self.assertIn(p, out + err)

    def test_cli_exits_2_on_bad_arguments_or_an_unreadable_file(self):
        good = self.write(handoff_text("none", ["none"]))
        for args in ((), (good, good), (os.path.join(self.dest, "none.md"),), (self.dest,)):
            with self.subTest(args=args):
                self.assertEqual(self.cli(*args)[0], 2)


REPO_RULESETS = "repos/acme/widgets/rulesets"  # the rulesets route of the fake repo
ADMIN_ROLE = 5  # 5 is the id the ruling's form assumes and is unconfirmed against a live ruleset
ACTIONS_APP = 15368  # GitHub Actions' app id: the queue's required check is pinned to it
# copy-of: skills/project-ops/scripts/protect.py: a pin that must not read its subject; test_queue_confirm_creates_the_queue_ruleset keeps the two equal
QUEUE = {"merge_method": "MERGE", "max_entries_to_build": 6, "min_entries_to_merge": 1, "max_entries_to_merge": 100,
         "min_entries_to_merge_wait_minutes": 0, "grouping_strategy": "ALLGREEN", "check_response_timeout_minutes": 360}
WORKFLOWS = ".github/workflows"


def ruled_ruleset(ruleset_id, branch="main"):
    """A ruleset in the form decision `main-branch-protection` sets: the rollup as its one required check, deletion and force-push blocked,
    the Admin role bypassing on pull requests only. The cases copy it from here."""
    rollup = {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": protect.REQUIRED_CHECK}]}}
    return {"id": ruleset_id, "name": "ruleset-%d" % ruleset_id, "target": "branch", "enforcement": "active",
            "conditions": {"ref_name": {"include": ["refs/heads/" + branch], "exclude": []}},
            "rules": [rollup, {"type": "deletion"}, {"type": "non_fast_forward"}],
            "bypass_actors": [{"actor_type": "RepositoryRole", "actor_id": ADMIN_ROLE, "bypass_mode": "pull_request"}]}


def queued_ruleset(ruleset_id):
    """ruled_ruleset with the merge queue on: the queue rule, and the rollup pinned to GitHub Actions."""
    ruleset = ruled_ruleset(ruleset_id)
    ruleset["rules"][0]["parameters"]["required_status_checks"][0]["integration_id"] = ACTIONS_APP
    ruleset["rules"].append({"type": "merge_queue", "parameters": dict(QUEUE)})
    return ruleset


def queue_only_ruleset(ruleset_id):
    """queued_ruleset with the queue rule and the rollup alone, no bypass actor: the form of claude-settings' live ruleset."""
    ruleset = queued_ruleset(ruleset_id)
    ruleset["rules"] = [r for r in ruleset["rules"] if r["type"] in ("required_status_checks", "merge_queue")]
    ruleset["bypass_actors"] = []
    return ruleset


def workflow(on="on:\n  pull_request:\n  merge_group:\n", job="all-jobs-passed", keys=""):
    """A workflow text: the `on:` block, then one job `job` with the lines `keys` ahead of its steps."""
    return "name: ci\n%sjobs:\n  %s:\n    runs-on: ubuntu-latest\n%s    steps:\n      - run: echo ok\n" % (on, job, keys)


def summary(ruleset_id):
    """A ruleset as the list read gives it: no conditions, no rules, which only its own read gives."""
    return {"id": ruleset_id, "name": "ruleset-%d" % ruleset_id, "target": "branch"}


def list_page(args, items):
    """The items a list read gives for `args`, as gh api gives them: page `page` (1 when not given) of `per_page` items (30 when not given,
    100 at most), or every item under --paginate."""
    if "--paginate" in args:
        return list(items)
    fields = dict(args[i + 1].split("=", 1) for i, a in enumerate(args[:-1]) if a == "-f")
    size = max(1, min(int(fields.get("per_page", 30)), 100))
    n = int(fields.get("page", 1))
    return list(items)[(n - 1) * size:n * size]


class Protect(unittest.TestCase):
    """Adopting a repo sets a ruleset on its default branch that requires its one required check (the rollup), so no repo starts with none
    (decision `main-branch-protection`). A fake `gh` records each call."""

    def required(self):
        return protect.REQUIRED_CHECK  # the one home of the name (protect.py): no case copies it

    def run_protect(self, *argv, existing=None, other_rules=False, rulesets=(), details=None, write_error=None,
                    files=None, default="main", broken=None, repo="acme/widgets"):
        """`existing` is the classic required checks (None: no classic protection), `other_rules` a classic protection with no check rule. `rulesets`
        are the repo's ruleset summaries, `details` each one's full object by id, and `write_error` the (code, output) every ruleset write answers.
        A list read gives the page it asks for (list_page). `files` is {name: text} of the default branch's workflow folder, `default` that
        branch's name, and `broken` the one read that fails: "repo", "list", or a file name ("name:raw" answers it with no base64 content).
        `repo` is the one repo the fake serves. A route the fake does not serve under `files` lands in self.unserved."""
        calls = []
        details = details or {}
        self.unserved = []

        def gh(args, body=None):
            calls.append((list(args), body))
            method, route = args[args.index("-X") + 1], args[-1]
            if method == "GET" and route.endswith("/required_status_checks"):
                if existing is not None:
                    return 0, '{"contexts": %s}' % json.dumps(existing)
                return 1, "HTTP 404: Required status checks not enabled" if other_rules else "HTTP 404: Branch not protected"
            if method == "GET" and route.endswith("/protection"):
                return (0, '{"required_pull_request_reviews": {"required_approving_review_count": 1},"enforce_admins": {"enabled": true}}') if other_rules else (1, "HTTP 404: Branch not protected")
            if method == "GET" and files is not None:
                if route == f"repos/{repo}":
                    return (1, "HTTP 500: repo") if broken == "repo" else (0, json.dumps({"default_branch": default}))
                folder = f"repos/{repo}/contents/" + WORKFLOWS
                if (route == folder or route.startswith(folder + "/")) and "ref=" + default not in args:
                    return 1, "HTTP 404: the workflows were not asked for on the default branch"
                if route == folder:
                    if broken == "list":
                        return 1, "HTTP 500: list"
                    return 0, json.dumps([{"path": WORKFLOWS + "/" + n} for n in files])
                name = route[len(folder) + 1:]
                if route.startswith(folder + "/") and name in files:
                    if broken == name:
                        return 1, "HTTP 500: " + name
                    if broken == name + ":raw":
                        return 0, json.dumps({"encoding": "none", "content": ""})
                    return 0, json.dumps({"encoding": "base64", "content": base64.encodebytes(files[name].encode()).decode()})
            if route.split("?")[0] == f"repos/{repo}/rulesets":
                if method == "GET":
                    return 0, json.dumps(list_page(args, rulesets))
                if method == "POST":
                    return write_error or (0, '{"id": 42}')
            m = re.fullmatch(re.escape(f"repos/{repo}/rulesets/") + r"(\d+)", route)
            if m and method == "GET":
                return (0, json.dumps(details[int(m.group(1))])) if int(m.group(1)) in details else (1, "HTTP 404: Not Found")
            if m and method == "PUT":
                return write_error or (0, "{}")
            if files is not None:
                self.unserved.append((method, route))
            return 0, "{}"
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = protect.main(list(argv), gh=gh)
            except SystemExit as e:  # argparse's own refusal: a code for the case to judge, not a crash of the run
                code = e.code
        self.last_stderr = err.getvalue()  # what a refusal printed to stderr, alone
        return code, out.getvalue() + err.getvalue(), calls

    def confirm(self, **kw):
        return self.run_protect("--repo", "acme/widgets", "--check", self.required(), "--confirm", **kw)

    def writes(self, calls):
        """Every call that changes something, as (method, route, body)."""
        return [(a[a.index("-X") + 1], a[-1], b) for a, b in calls if a[a.index("-X") + 1] != "GET"]

    def ruleset_post(self, calls, consequence):
        """The body of the run's one POST to the repo's rulesets. Scope first: a run with no such POST fails here, and `consequence` says what that costs."""
        posts = [(m, r, b) for m, r, b in self.writes(calls) if (m, r) == ("POST", REPO_RULESETS)]
        self.assertEqual(len(posts), 1, "no ruleset POST to the repo's rulesets (writes: %r), so %s" % ([(m, r) for m, r, _ in self.writes(calls)], consequence))
        return posts[0][2]

    def rule_types(self, body):
        return [r["type"] for r in body.get("rules", [])]

    def required_contexts(self, body):
        return [c["context"] for r in body.get("rules", []) if r["type"] == "required_status_checks"
                for c in r["parameters"]["required_status_checks"]]

    def classic_writes(self, calls):
        return [(m, r) for m, r, _ in self.writes(calls) if "/protection" in r]

    def test_the_required_check_is_the_rollup(self):
        self.assertEqual(protect.REQUIRED_CHECK, "all-jobs-passed")  # the one literal of the name in this file

    def gh_reply(self, code, stdout, stderr, started=None):
        """run_gh with _nowindow.run stubbed to give one reply: gh's stdout and stderr as the child process would have them.
        `started` (a list) takes the keywords the child was started with."""
        reply = subprocess.CompletedProcess(["gh"], code, stdout, stderr)

        def run(args, **kw):
            if started is not None:
                started.append(kw)
            return reply
        with unittest.mock.patch.object(protect._nowindow, "run", run):
            return protect.run_gh(["repos/acme/widgets/rulesets"])

    def test_run_gh_gives_the_json_reply_alone_when_gh_exits_0_with_stderr_text(self):
        code, out = self.gh_reply(0, '{"id": 7}', "hint: gh is running in an agent session\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, '{"id": 7}', "run_gh gave gh's stderr text after its JSON reply, so the JSON parse of the caller fails")

    def test_run_gh_reads_on_the_callers_own_login_and_gives_the_json_reply(self):
        started = []
        with unittest.mock.patch.dict(os.environ):
            os.environ.pop("CLAUDE_GH_OWNER", None)  # the caller's own value would pass the assert below with no code
            code, out = self.gh_reply(0, '{"id": 7}', "", started=started)
        self.assertEqual((code, out), (0, '{"id": 7}'))
        self.assertEqual(len(started), 1, "scope: run_gh did not start gh once")
        env = started[0].get("env") or {}
        self.assertEqual(env.get("CLAUDE_GH_OWNER"), "1", "run_gh started gh without CLAUDE_GH_OWNER, so the shim may send the read with an App")

    def test_run_gh_keeps_the_stderr_text_of_a_failed_call(self):  # control: green on the old code, and must stay green
        code, out = self.gh_reply(1, "", "HTTP 404: Not Found")
        self.assertEqual(code, 1)
        self.assertIn("HTTP 404: Not Found", out, "a failed run_gh dropped the stderr text its caller shows")

    def test_preview_changes_nothing_and_names_the_call(self):
        code, out, calls = self.run_protect("--repo", "acme/widgets", "--check", self.required())
        self.assertEqual(code, 0, out)
        self.assertFalse([c for c in calls if "GET" not in c[0]], calls)
        self.assertIn(self.required(), out)
        self.assertIn("--confirm", out)

    def test_an_unprotected_branch_gets_a_ruleset_by_post(self):
        code, out, calls = self.confirm()
        self.assertEqual(code, 0, out)
        self.ruleset_post(calls, "main has no ruleset to set")

    def test_the_ruleset_is_active_and_applies_to_main(self):
        code, out, calls = self.confirm()
        self.assertEqual(code, 0, out)
        body = self.ruleset_post(calls, "it cannot be active on main")
        self.assertEqual(body.get("enforcement"), "active", "the ruleset must be active, not disabled or in evaluate mode")
        self.assertIn("refs/heads/main", body.get("conditions", {}).get("ref_name", {}).get("include", []), "the ruleset must name main")

    def test_the_ruleset_requires_only_the_rollup_check(self):
        code, out, calls = self.confirm()
        self.assertEqual(code, 0, out)
        body = self.ruleset_post(calls, "it cannot require the rollup")
        self.assertEqual(self.required_contexts(body), [self.required()], "the ruleset must require the rollup and no other check")

    def test_the_ruleset_blocks_deletion(self):
        code, out, calls = self.confirm()
        self.assertEqual(code, 0, out)
        body = self.ruleset_post(calls, "it cannot block deletion")
        self.assertIn("deletion", self.rule_types(body), "the ruleset must block deletion of main")

    def test_the_ruleset_blocks_force_pushes(self):
        code, out, calls = self.confirm()
        self.assertEqual(code, 0, out)
        body = self.ruleset_post(calls, "it cannot block force pushes")
        self.assertIn("non_fast_forward", self.rule_types(body), "the ruleset must block force pushes to main")

    def test_only_the_admin_role_may_bypass(self):
        code, out, calls = self.confirm()
        self.assertEqual(code, 0, out)
        body = self.ruleset_post(calls, "it cannot name a bypass")
        self.assertEqual([(b.get("actor_type"), b.get("actor_id")) for b in body.get("bypass_actors", [])],
                         [("RepositoryRole", ADMIN_ROLE)], "the Admin role is the only bypass actor")

    def test_the_admin_bypass_is_on_pull_requests_only(self):
        code, out, calls = self.confirm()
        self.assertEqual(code, 0, out)
        body = self.ruleset_post(calls, "it cannot name a bypass mode")
        self.assertEqual([b.get("bypass_mode") for b in body.get("bypass_actors", [])], ["pull_request"],
                         "the bypass holds on pull requests only, never on a direct push")

    def test_an_existing_ruleset_on_main_is_updated_in_place(self):
        stale = ruled_ruleset(9)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "deletion"]  # the form before the deletion block was added
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")],
                         "the stale ruleset on main is PUT in place, and no second ruleset is POSTed")
        self.assertIn("deletion", self.rule_types(self.writes(calls)[0][2]), "the PUT restores the deletion block")

    def test_a_ruleset_already_in_the_ruled_form_is_left_alone(self):
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: ruled_ruleset(9)})
        self.assertEqual(code, 0, out)
        self.assertEqual(self.writes(calls), [], "a ruleset already in the ruled form has nothing to set")

    def test_a_classic_protection_is_left_alone_and_the_ruleset_is_added(self):
        code, out, calls = self.confirm(existing=["old"])
        self.assertEqual(code, 0, out)
        self.ruleset_post(calls, "a classic protected main still needs the ruleset")
        self.assertEqual(self.classic_writes(calls), [], "the classic protection is not written: its removal is a later act")

    def test_the_ruleset_list_is_read_past_its_first_page(self):
        stale = ruled_ruleset(101)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "deletion"]
        # protect.py asks for 100 to a page: a full first page of 100, and main's ruleset is the 101st, on page 2
        rulesets = [summary(i) for i in range(1, 102)]
        details = {i: ruled_ruleset(i, branch="dev-%d" % i) for i in range(1, 101)}
        details[101] = stale
        code, out, calls = self.confirm(rulesets=rulesets, details=details)
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/101")],
                         "main's ruleset is on page 2: it is PUT, not POSTed as a second ruleset")

    def test_a_ruleset_not_active_on_main_is_set_active(self):
        for mode in ("disabled", "evaluate"):
            with self.subTest(mode=mode):
                stale = ruled_ruleset(9)
                stale["enforcement"] = mode
                code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
                self.assertEqual(code, 0, out)
                self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")],
                                 "a ruleset on main in %s mode is not in the ruled form, so it is PUT" % mode)
                self.assertEqual(self.writes(calls)[0][2].get("enforcement"), "active", "the PUT sets the ruleset active")

    def test_a_ruleset_requiring_other_checks_is_set_to_the_rollup_alone(self):
        stale = ruled_ruleset(9)
        stale["rules"][0] = {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": self.required()}, {"context": "lint"}]}}
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")],
                         "a ruleset that also requires lint is not in the ruled form, so it is PUT")
        self.assertEqual(self.required_contexts(self.writes(calls)[0][2]), [self.required()], "the PUT requires the rollup alone")

    def test_a_ruleset_missing_the_force_push_block_is_set(self):
        stale = ruled_ruleset(9)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "non_fast_forward"]
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")],
                         "a ruleset without the force-push block is not in the ruled form, so it is PUT")
        self.assertIn("non_fast_forward", self.rule_types(self.writes(calls)[0][2]), "the PUT blocks force pushes to main")

    def test_a_ruleset_with_another_bypass_is_set_to_the_admin_role_on_pull_requests(self):
        wrong = {
            "bypass on every push": [{"actor_type": "RepositoryRole", "actor_id": ADMIN_ROLE, "bypass_mode": "always"}],
            "another role": [{"actor_type": "RepositoryRole", "actor_id": ADMIN_ROLE + 1, "bypass_mode": "pull_request"}],
            "no bypass": [],
        }
        for name, actors in wrong.items():
            with self.subTest(bypass=name):
                stale = ruled_ruleset(9)
                stale["bypass_actors"] = actors
                code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
                self.assertEqual(code, 0, out)
                self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")],
                                 "a ruleset whose bypass is %s is not in the ruled form, so it is PUT" % name)
                self.assertEqual(self.writes(calls)[0][2].get("bypass_actors"),
                                 [{"actor_type": "RepositoryRole", "actor_id": ADMIN_ROLE, "bypass_mode": "pull_request"}],
                                 "the PUT bypass is the Admin role on pull requests only")

    def test_an_in_form_ruleset_with_extra_rules_is_left_alone(self):
        ruled = ruled_ruleset(9)
        ruled["rules"] += [{"type": "pull_request", "parameters": {"required_approving_review_count": 1}}, {"type": "required_signatures"}]
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: ruled})
        self.assertEqual(code, 0, out)
        self.assertEqual(self.writes(calls), [], "a ruleset in the ruled form with rules the form does not name has nothing to set")

    def test_a_put_keeps_the_other_rules_the_ruled_form_does_not_name(self):
        stale = ruled_ruleset(9)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "deletion"] + [{"type": "pull_request", "parameters": {"required_approving_review_count": 1}}]
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")], "the stale ruleset is PUT in place")
        self.assertIn("pull_request", self.rule_types(self.writes(calls)[0][2]), "the PUT keeps the held pull_request rule")

    def held_queue(self, ruleset=None):
        """A ruleset that holds the queue (the queue-only one when not given) under the name --queue gives it."""
        ruleset = queue_only_ruleset(7) if ruleset is None else ruleset
        ruleset["name"] = "main-merge-queue"
        return ruleset

    def plain_run(self, held, *argv, default="main"):
        """A run without --queue on a repo holding the rulesets `held`, listed in that order -> (code, output, calls).
        The repo serves `default` as its default branch, and any route it does not serve lands in self.unserved."""
        return self.run_protect("--repo", "acme/widgets", "--check", self.required(), *argv,
                                rulesets=[summary(r["id"]) for r in held], details={r["id"]: r for r in held}, files={}, default=default)

    def covering(self, include, ruleset):
        """`ruleset` under the queue's name, covering its branch through `include`."""
        ruleset["conditions"]["ref_name"]["include"] = [include]
        return self.held_queue(ruleset)

    def stale_shared(self):
        stale = ruled_ruleset(9)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "deletion"]
        return stale

    def assert_named_left_alone(self, out):
        self.assertRegex(out, r"main-merge-queue\b.*\bleft alone\b", "the output does not name the queue ruleset as left alone")

    def test_a_queue_only_ruleset_is_left_alone_and_the_shared_one_is_created(self):
        for include in ("refs/heads/main", "~DEFAULT_BRANCH", "~ALL"):
            with self.subTest(include=include):
                code, out, calls = self.plain_run([self.covering(include, queue_only_ruleset(7))], "--confirm")
                self.assertEqual(code, 0, out)
                body = self.ruleset_post(calls, "the queue ruleset was taken as the shared one and main gets none")
                self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("POST", REPO_RULESETS)], "the queue ruleset is not written")
                self.assertEqual(sorted(self.rule_types(body)), ["deletion", "non_fast_forward", "required_status_checks"], "the POST is the shared form")
                self.assert_named_left_alone(out)
                self.assertEqual(self.unserved, [], "the run asked for a route the repo does not serve")

    def test_a_queue_ruleset_that_covers_main_by_a_token_and_holds_the_shared_rules_leaves_nothing_to_create(self):
        for include, default in (("~DEFAULT_BRANCH", "main"), ("~ALL", "main"), ("~ALL", "trunk")):
            with self.subTest(include=include, default=default):
                code, out, calls = self.plain_run([self.covering(include, queued_ruleset(7))], "--confirm", default=default)
                self.assertEqual(code, 0, out)
                self.assertEqual(self.writes(calls), [], "main already has every shared rule from the queue ruleset")
                self.assert_named_left_alone(out)
                self.assertEqual(self.unserved, [], "the run asked for a route the repo does not serve")
        with self.subTest(include="~DEFAULT_BRANCH", default="trunk"):  # control: green on the old code; main is not the default here
            code, out, calls = self.plain_run([self.covering("~DEFAULT_BRANCH", queued_ruleset(7))], "--confirm", default="trunk")
            self.assertEqual(code, 0, out)
            self.ruleset_post(calls, "a ruleset on the default branch trunk was counted as one on main")
            self.assertNotIn("left alone", out, "a ruleset on the default branch trunk was named as one on main")

    def test_the_preview_names_the_queue_ruleset_as_left_alone(self):
        code, out, calls = self.plain_run([self.held_queue()])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.writes(calls), [], "a preview writes nothing")
        self.assert_named_left_alone(out)

    def test_a_queue_ruleset_listed_first_does_not_hide_the_shared_one(self):
        code, out, calls = self.plain_run([self.held_queue(), self.stale_shared()], "--confirm")
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")],
                         "the shared ruleset listed after the queue one is the one updated")
        self.assert_named_left_alone(out)

    def test_a_shared_ruleset_listed_before_the_queue_one_is_updated(self):  # control: green on the old code
        code, out, calls = self.plain_run([self.stale_shared(), self.held_queue()], "--confirm")
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")])

    def test_one_ruleset_with_the_queue_and_the_shared_rules_is_never_written(self):
        stale = queued_ruleset(7)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "deletion"]
        for name, held in (("in the ruled form", queued_ruleset(7)), ("no deletion block", stale)):
            with self.subTest(held=name):
                code, out, calls = self.plain_run([self.held_queue(held)], "--confirm")
                self.assertEqual(code, 0, out)
                self.assertNotIn(("PUT", REPO_RULESETS + "/7"), [(m, r) for m, r, _ in self.writes(calls)],
                                 "a PUT over the queue ruleset drops the app pin")
                if held is stale:  # the ruled form is missing from main: it goes in a ruleset beside this one
                    self.ruleset_post(calls, "main keeps no deletion block")
                else:
                    self.assertEqual(self.writes(calls), [], "main already has every shared rule, so nothing is written")
                    self.assertRegex(out, r"shared rules are already on\b.*main-merge-queue\b", "the output does not say the shared rules are on")

    def test_a_put_keeps_the_strict_setting_of_the_held_required_checks(self):
        stale = ruled_ruleset(9)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "deletion"]
        stale["rules"][0]["parameters"]["strict_required_status_checks_policy"] = True
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")], "the stale ruleset is PUT in place")
        strict = [r["parameters"].get("strict_required_status_checks_policy") for r in self.writes(calls)[0][2]["rules"] if r["type"] == "required_status_checks"]
        self.assertEqual(strict, [True], "the PUT keeps the held strict setting")

    def test_a_put_keeps_the_conditions_of_the_held_ruleset(self):
        stale = ruled_ruleset(9)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "deletion"]
        stale["conditions"] = {"ref_name": {"include": ["refs/heads/main"], "exclude": ["refs/heads/hotfix-*"]}}
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")], "the stale ruleset is PUT in place")
        self.assertEqual(self.writes(calls)[0][2].get("conditions"), stale["conditions"], "the PUT keeps the held conditions")

    def test_a_put_keeps_the_name_of_the_held_ruleset(self):
        stale = ruled_ruleset(9)
        stale["rules"] = [r for r in stale["rules"] if r["type"] != "deletion"]
        stale["name"] = "main-guard"
        code, out, calls = self.confirm(rulesets=[summary(9)], details={9: stale})
        self.assertEqual(code, 0, out)
        self.assertEqual([(m, r) for m, r, _ in self.writes(calls)], [("PUT", REPO_RULESETS + "/9")], "the stale ruleset is PUT in place")
        self.assertEqual(self.writes(calls)[0][2].get("name"), "main-guard", "the PUT keeps the held ruleset's name")

    def queue(self, *argv, files=None, repo="acme/widgets", **kw):
        """A --queue --confirm run on a repo with the workflows `files` (one ready workflow when not given)."""
        files = {"ci.yml": workflow()} if files is None else files
        got = self.run_protect("--repo", repo, "--check", self.required(), "--queue", "--confirm", *argv, files=files, repo=repo, **kw)
        self.assertEqual(self.unserved, [], "the fixture serves no such route")
        return got

    def assert_refused(self, exit_code, why, *argv, **kw):
        code, out, calls = self.queue(*argv, **kw)
        self.assertEqual(code, exit_code, out)
        self.assertIn(why, self.last_stderr, "the refusal does not name this cause")
        self.assertEqual(self.writes(calls), [], "a refused --queue writes nothing")

    def test_queue_preview_of_a_ready_repo_writes_nothing(self):
        code, out, calls = self.run_protect("--repo", "acme/widgets", "--check", self.required(), "--queue", files={"ci.yml": workflow()})
        self.assertEqual(code, 0, out)
        self.assertIn("merge queue", out)
        self.assertIn("--confirm", out)
        self.assertEqual(self.writes(calls), [], "a preview writes nothing")

    def assert_queue_post(self, calls, message="the repo gets no merge queue"):
        """The one write is a POST of the queue-only ruleset: the queue rule and the rollup pinned to GitHub Actions, nothing else."""
        body = self.ruleset_post(calls, message)
        self.assertEqual(sorted(r["type"] for r in body["rules"]), ["merge_queue", "required_status_checks"], "no deletion or force-push rule")
        self.assertEqual(body.get("bypass_actors") or [], [], "no bypass actor")
        self.assertEqual((body.get("name"), body.get("target"), body.get("enforcement")), ("main-merge-queue", "branch", "active"))
        self.assertEqual(body["conditions"]["ref_name"], {"include": ["refs/heads/main"], "exclude": []})
        self.assertEqual([r.get("parameters") for r in body["rules"] if r["type"] == "merge_queue"], [QUEUE])
        self.assertEqual([r["parameters"]["required_status_checks"] for r in body["rules"] if r["type"] == "required_status_checks"],
                         [[{"context": self.required(), "integration_id": ACTIONS_APP}]], "the rollup alone, pinned to GitHub Actions")

    def test_queue_confirm_creates_the_queue_ruleset(self):
        code, out, calls = self.queue()
        self.assertEqual(code, 0, out)
        self.assert_queue_post(calls)

    def test_queue_takes_each_ready_workflow_shape(self):
        ready = {
            "inline list": {"ci.yml": workflow(on="on: [pull_request, merge_group]\n")},
            "types name checks_requested": {"ci.yaml": workflow(on="on:\n  merge_group:\n    types: [checks_requested]\n")},
            "if: admits merge_group": {"ci.yml": workflow(keys="    if: github.event_name == 'merge_group' || github.event_name == 'push'\n")},
            "beside a workflow with no rollup": {"docs.yml": workflow(job="docs"), "ci.yml": workflow()},
        }
        for shape, files in ready.items():
            with self.subTest(shape=shape):
                code, out, calls = self.queue(files=files)
                self.assertEqual(code, 0, out)
                self.ruleset_post(calls, "a ready repo gets no merge queue")

    def test_queue_refuses_a_workflow_with_no_merge_group_trigger(self):
        texts = {
            "absent": workflow(on="on:\n  pull_request:\n"),
            "only in a comment": workflow(on="on:\n  pull_request:\n  # merge_group:\n"),
        }
        for shape, text in texts.items():
            with self.subTest(shape=shape):
                self.assert_refused(2, "ci.yml has no merge_group trigger", files={"ci.yml": text})

    def test_queue_refuses_types_that_omit_checks_requested(self):
        shapes = {
            "block mapping": "on:\n  merge_group:\n    types: [destroyed]\n",
            "flow mapping": "on:\n  pull_request:\n  merge_group: {types: [destroyed]}\n",
        }
        for shape, on in shapes.items():
            with self.subTest(shape=shape):
                self.assert_refused(2, "ci.yml has no merge_group trigger", files={"ci.yml": workflow(on=on)})

    def test_queue_refuses_a_job_whose_if_excludes_merge_group(self):
        for expr in ("github.event_name == 'pull_request'", "github.event_name != 'merge_group'"):
            with self.subTest(expr=expr):
                self.assert_refused(2, "does not run on merge_group", files={"ci.yml": workflow(keys="    if: %s\n" % expr)})

    def test_queue_refuses_trigger_and_job_in_different_files(self):
        self.assert_refused(2, "ci.yml has no merge_group trigger",
                            files={"queue.yml": workflow(job="other"), "ci.yml": workflow(on="on:\n  pull_request:\n")})

    def test_queue_refuses_a_job_that_reports_under_another_name(self):
        self.assert_refused(2, "reports under another name", files={"ci.yml": workflow(keys="    name: CI done\n")})

    def test_queue_refuses_a_repo_with_no_rollup_job(self):
        self.assert_refused(2, "no workflow on main has an all-jobs-passed job", files={"ci.yml": workflow(job="all-done")})

    def test_queue_refuses_a_branch_that_is_not_the_default(self):
        self.assert_refused(2, "only the default branch, main, not dev", "--branch", "dev")

    def test_queue_cannot_read_the_repo_the_list_or_a_file(self):
        for broken, why in (("repo", "HTTP 500: repo"), ("list", "HTTP 500: list"), ("ci.yml", "HTTP 500: ci.yml"),
                            ("ci.yml:raw", "came with no content")):
            with self.subTest(broken=broken):
                self.assert_refused(1, why, broken=broken)

    def test_queue_cannot_read_an_on_block(self):
        shapes = {
            "flow mapping under pull_request": "on:\n  pull_request: {branches: [main]}\n  merge_group:\n",
            "types that are no list": "on:\n  merge_group:\n    types: *kinds\n",
        }
        for shape, on in shapes.items():
            with self.subTest(shape=shape):
                self.assert_refused(1, "the `on:` of .github/workflows/ci.yml cannot be read", files={"ci.yml": workflow(on=on)})

    def test_queue_cannot_read_an_if(self):
        keys = "    if: ${{ contains(fromJSON(vars.KINDS), github.event_name) }}\n"
        self.assert_refused(1, "runs on merge_group cannot be read", files={"ci.yml": workflow(keys=keys)})

    def test_queue_refuses_when_one_rollup_is_ready_and_another_unreadable(self):
        bad = workflow(on="on:\n  pull_request: {branches: [main]}\n")
        for order in (("a.yml", "b.yml"), ("b.yml", "a.yml")):
            with self.subTest(unreadable=order[1]):
                self.assert_refused(1, "the `on:` of .github/workflows/%s cannot be read" % order[1],
                                    files={order[0]: workflow(), order[1]: bad})

    def run_over(self, held, **kw):
        """A confirmed --queue run on a repo holding the rulesets `held` ({id: ruleset}) -> (code, output, calls)."""
        return self.queue(rulesets=[summary(i) for i in held], details=held, **kw)

    def assert_no_write(self, held, **kw):
        code, out, calls = self.run_over(held, **kw)
        self.assertEqual(self.writes(calls), [], "a branch with a queue already held gets no write\n" + out)
        self.assertTrue({f"repos/{kw.get('repo', 'acme/widgets')}/rulesets/{i}" for i in held} & {a[-1] for a, _ in calls},
                        "no held ruleset was read, so nothing was written for another cause\n" + out)
        return code, out

    def test_queue_adds_its_own_ruleset_beside_one_with_no_active_queue(self):
        extra_check = ruled_ruleset(9)
        extra_check["rules"][0]["parameters"]["required_status_checks"].append({"context": "lint"})
        team = ruled_ruleset(9)
        team["bypass_actors"].append({"actor_type": "Team", "actor_id": 77, "bypass_mode": "always"})
        disabled = ruled_ruleset(9)
        disabled["enforcement"] = "disabled"
        disabled_queue = queued_ruleset(9)
        disabled_queue["enforcement"] = "disabled"
        excluded = queued_ruleset(9)
        excluded["conditions"]["ref_name"]["exclude"] = ["refs/heads/main"]
        for name, held in (("no queue rule", ruled_ruleset(9)), ("extra required check", extra_check), ("Team bypass actor", team),
                           ("disabled", disabled), ("disabled with a queue", disabled_queue), ("queue that excludes main", excluded)):
            with self.subTest(held=name):
                code, out, calls = self.run_over({9: held})
                self.assertEqual(code, 0, out)
                self.assert_queue_post(calls, "the held ruleset is left as it is and the queue gets its own")

    def test_queue_never_edits_a_ruleset_that_holds_the_queue(self):
        unpinned = queued_ruleset(9)
        del unpinned["rules"][0]["parameters"]["required_status_checks"][0]["integration_id"]
        other_settings = queued_ruleset(9)
        other_settings["rules"][-1]["parameters"]["max_entries_to_build"] = 1
        extra_check = queued_ruleset(9)
        extra_check["rules"][0]["parameters"]["required_status_checks"].append({"context": "lint"})
        team = queued_ruleset(9)
        team["bypass_actors"].append({"actor_type": "Team", "actor_id": 77, "bypass_mode": "always"})
        for name, held in (("check not pinned", unpinned), ("other queue settings", other_settings), ("extra required check", extra_check),
                           ("Team bypass actor", team)):
            with self.subTest(held=name):
                code, out = self.assert_no_write({9: held})
                self.assertEqual(code, 0, out)

    def test_queue_names_the_rollup_a_held_queue_lacks(self):
        other = queued_ruleset(9)
        other["rules"][0]["parameters"]["required_status_checks"] = [{"context": "lint"}]
        bare = queued_ruleset(9)
        del bare["rules"][0]
        for name, held in (("another check", other), ("no check rule", bare)):
            with self.subTest(held=name):
                _, out = self.assert_no_write({9: held})
                self.assertIn(self.required(), out, "the output does not name the missing check")
                self.assertNotEqual(out, self.assert_no_write({9: queued_ruleset(9)})[1], "a held queue with the check reads the same")
                self.assertNotIn("already in the ruled form", out)

    def test_queue_never_writes_the_ruleset_of_this_repo(self):
        # live ruleset 29362865: the queue and the rollup, no deletion or force-push block, no bypass actor
        code, out = self.assert_no_write({29362865: queue_only_ruleset(29362865)}, repo="swlshiv/claude-settings")
        self.assertEqual(code, 0, out)
        self.assertIn("queue", out, "the output does not say why nothing was written")

    def test_queue_leaves_a_correct_ruleset_alone(self):
        code, out = self.assert_no_write({9: queued_ruleset(9)})
        self.assertEqual(code, 0, out)

    def test_queue_matches_a_ruleset_on_the_default_branch_token(self):
        held = queue_only_ruleset(9)
        held["conditions"]["ref_name"]["include"] = ["~DEFAULT_BRANCH"]
        code, out = self.assert_no_write({9: held})
        self.assertEqual(code, 0, out)

    def test_queue_picks_the_ruleset_that_already_holds_the_queue(self):
        holder = queued_ruleset(8)
        holder["rules"][-1]["parameters"]["max_entries_to_build"] = 1
        code, out = self.assert_no_write({7: ruled_ruleset(7), 8: holder})
        self.assertEqual(code, 0, out)

    def test_a_ruleset_write_the_api_refuses_exits_1(self):
        code, out, calls = self.confirm(write_error=(1, "HTTP 422: Validation Failed"))
        self.assertEqual(code, 1, "a ruleset write the API refuses must exit 1\n" + out)

    def test_no_checks_is_refused(self):
        for checks in (["--check", ""], ["--check", "  "], []):
            code, out, calls = self.run_protect("--repo", "acme/widgets", *checks, "--confirm")
            self.assertEqual(code, 2, out)
            self.assertEqual(calls, [])

    def test_a_check_other_than_the_rollup_is_refused_before_any_gh_call(self):
        # a name off by a matrix part or a suffix is another check too: only the rollup may reach a PUT
        for name in ("checks", "test (ubuntu, 3.11)", f"{self.required()} (ubuntu)"):
            for confirm in ([], ["--confirm"]):
                with self.subTest(name=name, confirm=bool(confirm)):
                    code, out, calls = self.run_protect("--repo", "acme/widgets", "--check", name, *confirm)
                    self.assertEqual(code, 2, f"--check {name!r}: exit 2 expected\n{out}")
                    self.assertEqual(calls, [], f"--check {name!r}: no gh call expected, not even a GET")

    def test_a_refused_check_names_the_rollup(self):
        for confirm in ([], ["--confirm"]):
            with self.subTest(confirm=bool(confirm)):
                code, out, _ = self.run_protect("--repo", "acme/widgets", "--check", "checks", *confirm)
                self.assertEqual(code, 2, f"--check checks: exit 2 expected\n{out}")
                self.assertIn(self.required(), self.last_stderr, "--check checks: stderr must name the required check")

    def test_two_checks_are_refused_before_any_gh_call(self):
        for confirm in ([], ["--confirm"]):
            with self.subTest(confirm=bool(confirm)):
                code, out, calls = self.run_protect("--repo", "acme/widgets", "--check", self.required(), "--check", f"{self.required()} (ubuntu)", *confirm)
                self.assertEqual(code, 2, "two --check names: exit 2 expected\n" + out)
                self.assertEqual(calls, [], "two --check names: no gh call expected, not even a GET")
                self.assertRegex(self.last_stderr, r"(?i)only one (--)?check", "two --check names: stderr must say only one check is allowed")

    def test_an_empty_check_name_is_not_counted(self):
        code, out, calls = self.run_protect("--repo", "acme/widgets", "--check", "", "--check", self.required(), "--confirm")
        self.assertEqual(code, 0, out)
        body = self.ruleset_post(calls, "the empty name cannot be checked")
        self.assertEqual(self.required_contexts(body), [self.required()], "the empty name is no check: the ruleset names the rollup alone")

    def test_the_same_name_twice_is_one_check(self):
        code, out, calls = self.run_protect("--repo", "acme/widgets", "--check", self.required(), "--check", f" {self.required()}\t", "--confirm")
        self.assertEqual(code, 0, "the same name twice is one check: exit 0 expected\n" + out)
        body = self.ruleset_post(calls, "the repeated name cannot be checked")
        self.assertEqual(self.required_contexts(body), [self.required()], "the same name twice: the ruleset must name the check once")


if __name__ == "__main__":
    unittest.main()
