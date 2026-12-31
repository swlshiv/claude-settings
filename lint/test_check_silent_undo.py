#!/usr/bin/env python3
"""Fixture suite for lint/check_silent_undo.py. Run: python3 lint/test_check_silent_undo.py

Every case builds a throwaway repo with a local `origin` and asks the check for a verdict.
Red cases: a squash that carries the pre-deletion copy of a file (a revert nobody wrote), and a
merge that drops a parent's added line.
"""
import atexit, contextlib, difflib, inspect, io, json, multiprocessing.process, os, shutil, signal, subprocess, sys, tempfile, time, unittest, unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: the run folder's one home (lint/_test_temp.py)
import check_debt_retire as D  # noqa: E402  the debt-close check: the scope each Retire-run case is read against
from test_check_debt_retire import PROSE, RUN_URL, Runs, debt  # noqa: E402  one home of the debt shape and the fake run reader
sys.path.insert(0, os.path.join(HERE, "..", "merge"))
import check_silent_undo as C  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  copies what git lists, so no fixture lists files (testing/tracked_tree.py)
import shallow_clone as SC  # noqa: E402  the one shallow-clone fixture (testing/shallow_clone.py)
from shards import shard_loader  # noqa: E402  the one shard helper: SILENT_UNDO_SHARD=<i>/<n> (testing/shards.py)
sys.path.append(os.path.join(HERE, "..", "hooks"))
import answered_claims as AC  # noqa: E402  the owner citation the lost-quote read takes (hooks/answered_claims.py OWNER_CITE), imported, never copied
import question_form as QF  # noqa: E402  the owner date the lost-quote read takes (hooks/question_form.py _OWNER_DATE), imported, never copied
import own_session  # noqa: E402  the line the guard asks a pull request body for (own_session_line)

RUN = os.path.realpath(_test_temp.run_folder())  # every temp repo of this run lives under it, removed at exit
atexit.register(shutil.rmtree, RUN, True)

ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_AUTHOR_NAME="t",
           GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
# Fixture-only git config. The workflow's gc.auto=0 and maintenance.auto=false (checks.yml:34-39) never reach this suite:
# bin/ci-job gives a step its own env only. Without these keys every commit, merge, fetch and revert starts a background
# `git maintenance run --auto`. Appended after the signing opt-out's entries (lint/_test_git.py), which stay.
GIT_FIXTURE_CONFIG = (("gc.auto", "0"), ("maintenance.auto", "false"), ("receive.autogc", "false"))
_first = int(ENV.get("GIT_CONFIG_COUNT") or 0)
for _index, (_key, _value) in enumerate(GIT_FIXTURE_CONFIG, start=_first):
    ENV["GIT_CONFIG_KEY_%d" % _index] = _key
    ENV["GIT_CONFIG_VALUE_%d" % _index] = _value
ENV["GIT_CONFIG_COUNT"] = str(_first + len(GIT_FIXTURE_CONFIG))
os.environ.update({k: ENV[k] for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")})
os.environ.update({k: v for k, v in ENV.items() if k.startswith(("GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))})

BODY = "".join("line %d\n" % i for i in range(1, 21))


REPOS = []


def tearDownModule():
    for r in REPOS:
        r.tmp.cleanup()


OPT_OUT_KEYS = ("GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


def without_opt_out(env):
    """`env` without the test-run signing opt-out (lint/_test_git.py). Only a case that signs on purpose uses it."""
    return {k: v for k, v in env.items() if not k.startswith(OPT_OUT_KEYS)}


class Repo:
    def __init__(self, origin_head=None):
        """origin_head pins origin/HEAD, the default-branch ref the check reads first. None keeps the machine's own default:
        a bare repo's HEAD is `main` on this Mac and `master` where git's default is master, and a fetch makes origin/HEAD
        only on some gits. True: origin/HEAD is origin/main after every push. False: origin/HEAD is absent, since the bare's
        HEAD names no branch."""
        self.signs = False  # a case that signs on purpose sets this, and its git runs without the opt-out
        self.origin_head = origin_head
        self.tmp = tempfile.TemporaryDirectory(dir=RUN)
        REPOS.append(self)
        self.dir = os.path.join(self.tmp.name, "w")
        origin = self.origin = os.path.join(self.tmp.name, "o.git")  # the bare that shallow_clone reads
        self.sh("init", "-q", "--bare", origin, cwd=self.tmp.name)
        if origin_head is False:
            self.sh("symbolic-ref", "HEAD", "refs/heads/unborn", cwd=origin)  # no branch: no fetch makes origin/HEAD
        self.sh("init", "-q", "-b", "main", self.dir, cwd=self.tmp.name)
        self.sh("remote", "add", "origin", origin)

    def sh(self, *a, cwd=None, ok=True, date=None):
        env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date) if date else None
        if self.signs:
            env = without_opt_out(env or os.environ)
        r = subprocess.run(["git", *a], cwd=cwd or self.dir, capture_output=True, env=env)
        out, err = r.stdout.decode("utf-8"), r.stderr.decode("utf-8", "replace")  # UTF-8, as put writes: cp1252 cannot read it
        assert r.returncode == 0 or not ok, (a, out, err)
        return out.strip()

    def put(self, path, text):
        """Write `text` as UTF-8 with LF endings. The Windows locale codec (cp1252) cannot write the copied lint/hooks tree."""
        full = os.path.join(self.dir, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def commit(self, msg, date=None, **files):
        for k, v in files.items():
            self.put(k.replace("__", "/").replace("_md", ".md").replace("_txt", ".txt"), v)
        self.sh("add", "-A")
        self.sh("commit", "-q", "-m", msg, date=date)
        return self.sh("rev-parse", "HEAD")

    def push(self):
        self.sh("push", "-q", "origin", "main")
        self.sh("fetch", "-q", "origin")
        if self.origin_head is True:
            self.sh("remote", "set-head", "origin", "main")

    def verdict(self, head="HEAD"):
        got, self.notes = C.check(self.dir, "origin/main", head)
        return got

    def shallow_clone(self, branch):
        """A depth-1 clone of origin's `branch` in this repo's temp folder, made by the one shallow-clone fixture. Every branch
        comes at depth 1, so origin/main is in the clone and the read has its base."""
        dst = os.path.join(self.tmp.name, "clone-" + branch)
        error = SC.make(self.origin, dst, self.sh("rev-parse", branch, cwd=self.origin), branch=branch)
        assert not error, error
        return dst


def base_repo():
    r = Repo()
    r.put("app.txt", BODY + "function Card() {}\n")
    r.put("other.txt", "other v1\n")
    r.commit("base")
    r.push()
    return r


def land_pr_on_main(r, branch="pr1", msg="delete Card", **files):
    """PR 1 on `branch`, cut from main: its commit `msg` (default: deletes Card from app.txt) merges into main with a merge commit.
    `files` replaces that edit. Pushes main."""
    r.sh("checkout", "-q", "-b", branch)
    r.commit(msg, **(files or {"app_txt": BODY}))
    r.sh("checkout", "-q", "main")
    r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", branch)
    r.push()


class Red(unittest.TestCase):
    def setUp(self):
        self.r = base_repo()

    def merged_pr(self, branch="pr1", msg="delete Card", **files):
        """PR 1: deletes Card from app.txt, merges into main with a merge commit. `files` replaces that edit."""
        land_pr_on_main(self.r, branch, msg, **files)

    def test_revert_of_a_prior_pr(self):
        self.merged_pr()
        r = self.r
        r.sh("checkout", "-q", "-b", "oops")
        r.commit("tidy other", other_txt="other v2\n")
        r.sh("revert", "--no-edit", "-m", "1", "main")
        got = r.verdict()
        self.assertTrue(any("app.txt" in p and "undoing" in p for p in got), got)

    def test_revert_with_trailer_passes(self):
        self.merged_pr()
        r = self.r
        r.sh("checkout", "-q", "-b", "oops")
        r.sh("revert", "--no-edit", "-m", "1", "main")
        r.sh("commit", "-q", "--amend", "-m", "Bring Card back\n\nDrops-lines: app.txt -- the owner wants Card back")
        self.assertEqual(r.verdict(), [])
        self.assertEqual(r.notes, ["ALLOWED app.txt: the owner wants Card back"])

    def test_stale_branch_keep_ours_merge(self):
        """banchi shape: cut before the PR, merge main keeping ours, land: the old file returns."""
        r = self.r
        r.sh("checkout", "-q", "-b", "stale")
        r.sh("checkout", "-q", "main")
        self.merged_pr("pr1")
        r.sh("checkout", "-q", "stale")
        r.commit("wording", other_txt="other v2\n")
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "main")
        got = r.verdict()
        self.assertTrue(any("app.txt" in p and "whole file restored" in p for p in got), got)

    def test_stale_merge_whose_first_commit_postdates_the_pr_is_read(self):
        """The banchi shape with the clock pinned. The branch is cut before the PR merges, and its
        first commit lands about an hour after the merge. The window starts where the branch's own
        first-parent line left main, so the PR is in it and the restore is read. The dates do not set
        the window. Fixed dates pin that gap on every run."""
        r = self.r
        r.sh("checkout", "-q", "-b", "stale")
        r.sh("checkout", "-q", "main")
        r.sh("checkout", "-q", "-b", "pr1")
        r.commit("delete Card", date="2026-01-01T10:00:00", app_txt=BODY)
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1", date="2026-01-01T10:01:00")
        r.push()
        r.sh("checkout", "-q", "stale")
        r.commit("wording", date="2026-01-01T11:00:00", other_txt="other v2\n")
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "main", date="2026-01-01T11:01:00")
        got = r.verdict()
        self.assertTrue(any("app.txt" in p and "whole file restored" in p for p in got), got)

    def test_stale_branch_hunk_level(self):
        """Main added a comment after the PR; the branch restores Card but keeps the comment."""
        self.merged_pr()
        r = self.r
        r.sh("checkout", "-q", "-b", "silent")
        r.commit("wording", app_txt=BODY + "function Card() {}\n")
        got = r.verdict()
        self.assertTrue(any("app.txt" in p and "undoing" in p for p in got), got)

    def test_conflict_resolved_taking_ours_drops_the_other_side(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat edits line 5", app_txt=BODY.replace("line 5\n", "line 5 feat\n") + "function Card() {}\n")
        r.sh("checkout", "-q", "main")
        r.commit("main edits line 5", app_txt=BODY.replace("line 5\n", "line 5 main\nmain extra\n") + "function Card() {}\n")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "main", ok=False)  # conflicts
        r.sh("checkout", "--ours", "app.txt")
        r.sh("add", "app.txt")
        r.sh("commit", "-q", "--no-edit")
        got = r.verdict()
        self.assertTrue(any("app.txt" in p and "drops" in p and "main extra" in p for p in got), got)

    def test_hand_drop_in_a_merge_without_conflict(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main adds", app_txt=BODY + "function Card() {}\nadded by main\n")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY + "function Card() {}\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main")
        got = r.verdict()
        self.assertTrue(any("added by main" in p for p in got), got)

    def test_trailer_on_the_merge_allows_the_drop(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main adds", app_txt=BODY + "function Card() {}\nadded by main\n")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY + "function Card() {}\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main\n\nDrops-lines: app.txt -- main's line is dead")
        self.assertEqual(r.verdict(), [])

    def assert_names_a_delete(self, path):
        """The branch deleted `path`, which an earlier PR added: each finding says so, never a restore."""
        got = [p for p in self.r.verdict() if p.startswith(path + ":")]
        self.assertTrue(got, "no finding for %s" % path)
        for p in got:
            self.assertIn("deleted", p)
            self.assertNotIn("restored", p)
            self.assertNotIn("hunk reversed", p)

    def test_a_delete_of_a_file_a_prior_pr_added_says_deleted(self):
        """A file a merged PR added, then deleted on a later branch, reads as deleted."""
        self.merged_pr(msg="add debt", docs__debts__missing_md="debt body line\nsecond line\n")
        r = self.r
        r.sh("checkout", "-q", "-b", "gone")
        r.sh("rm", "-q", "docs/debts/missing.md")
        r.sh("commit", "-q", "-m", "drop the debt")
        self.assert_names_a_delete("docs/debts/missing.md")

    def test_a_delete_of_a_file_a_prior_pr_added_and_main_then_edited_says_deleted(self):
        """The same, with a later main commit that edits the file: the whole-file blob no longer matches."""
        self.merged_pr(msg="add debt", docs__debts__missing_md="debt body line\nsecond line\n")
        r = self.r
        r.commit("main edits the debt", docs__debts__missing_md="debt body line\nsecond line\nthird line\n")
        r.push()
        r.sh("checkout", "-q", "-b", "gone")
        r.sh("rm", "-q", "docs/debts/missing.md")
        r.sh("commit", "-q", "-m", "drop the debt")
        self.assert_names_a_delete("docs/debts/missing.md")


class PrBodyEscape(unittest.TestCase):
    """A `Drops-lines: <path> -- <reason>` line in the PR body excuses its path, as a commit trailer does.
    A line with no reason, or one for another path, excuses nothing. Each use prints ALLOWED."""

    def setUp(self):
        r = self.r = base_repo()
        r.sh("checkout", "-q", "-b", "pr1")
        r.commit("delete Card", app_txt=BODY)
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1")
        r.push()
        r.sh("checkout", "-q", "-b", "oops")
        r.commit("tidy other", other_txt="other v2\n")
        r.sh("revert", "--no-edit", "-m", "1", "main")

    def test_a_pr_body_line_excuses_its_path(self):
        got, notes = C.check(self.r.dir, "origin/main", "HEAD",
                             pr_body="Drops-lines: other.txt -- not this file\nDrops-lines: app.txt -- the owner wants Card back\n")
        self.assertEqual(got, [])
        self.assertEqual(notes, ["ALLOWED app.txt: the owner wants Card back"])

    def test_a_pr_body_line_without_a_reason_excuses_nothing(self):
        for body in ("Drops-lines: app.txt\n", "Drops-lines: app.txt --\n", "Drops-lines: app.txt -- \n"):
            with self.subTest(body=body):
                got, notes = C.check(self.r.dir, "origin/main", "HEAD", pr_body=body)
                self.assertTrue(any("app.txt" in p and "undoing" in p for p in got), got)
                self.assertFalse(any(n.startswith("ALLOWED") for n in notes), notes)

    def test_a_pr_body_line_for_another_path_does_not_excuse(self):
        got, notes = C.check(self.r.dir, "origin/main", "HEAD", pr_body="Drops-lines: other.txt -- wrong file\n")
        self.assertTrue(any("app.txt" in p and "undoing" in p for p in got), got)
        self.assertFalse(any(n.startswith("ALLOWED") for n in notes), notes)

    def test_a_commit_trailer_still_excuses_with_no_pr_body(self):  # control
        r = self.r
        r.sh("commit", "-q", "--amend", "-m", "Bring Card back\n\nDrops-lines: app.txt -- the owner wants Card back")
        got, notes = C.check(r.dir, "origin/main", "HEAD")
        self.assertEqual(got, [])
        self.assertEqual(notes, ["ALLOWED app.txt: the owner wants Card back"])

    # Trailer rule for the body: drop fenced blocks and <!-- --> comments first, then only the last paragraph counts.
    LINE = "Drops-lines: app.txt -- the owner wants Card back"

    def excused(self, body):
        got, notes = C.check(self.r.dir, "origin/main", "HEAD", pr_body=body)
        return got == [] and notes == ["ALLOWED app.txt: the owner wants Card back"], (got, notes)

    def assert_nothing_excused(self, bodies):
        for body in bodies:
            with self.subTest(body=body):
                got, notes = C.check(self.r.dir, "origin/main", "HEAD", pr_body=body)
                self.assertTrue(any("app.txt" in p and "undoing" in p for p in got), got)
                self.assertFalse(any(n.startswith("ALLOWED") for n in notes), notes)

    def test_a_line_inside_a_fenced_block_excuses_nothing(self):
        L = self.LINE
        self.assert_nothing_excused([
            "```\n%s\n```\n" % L,
            "Example of the trailer:\n\n```\n%s\n```\n" % L,
            "```text\n%s\n```\n\nDone.\n" % L,
            "~~~\n%s\n~~~\n" % L,
        ])

    def test_a_line_inside_an_html_comment_excuses_nothing(self):
        L = self.LINE
        self.assert_nothing_excused([
            "<!--\n%s\n-->\n" % L,
            "<!-- template\n%s -->\n" % L,
            "Summary.\n\n<!--\nold note\n\n%s\n-->\n" % L,
            "<!-- %s -->\n" % L,  # not at column 0: a guard that must stay green
        ])

    def test_a_line_in_an_earlier_paragraph_excuses_nothing(self):
        L = self.LINE
        self.assert_nothing_excused([
            "%s\n\nSome closing prose.\n" % L,
            "Summary.\n\n%s\n\nTest plan: ran it.\n" % L,
        ])

    def test_a_line_in_the_last_paragraph_excuses_its_path(self):  # control
        L = self.LINE
        for body in ("Summary.\n\n%s\n" % L,
                     "Summary.\n\nCo-Authored-By: x <x@x>\n%s\n" % L,
                     "%s\n" % L):
            with self.subTest(body=body):
                ok, why = self.excused(body)
                self.assertTrue(ok, why)

    def test_trailing_blank_lines_a_fence_or_a_comment_do_not_hide_the_last_paragraph(self):  # control
        # Pick: drop fences and comments first, then take the last paragraph. A PR template often ends with a
        # checklist fence or a comment; the trailer above it is still the last prose paragraph.
        L = self.LINE
        for body in ("Summary.\n\n%s\n\n\n" % L,
                     "Summary.\n\n%s\n\n```\nlog output\n\nmore\n```\n" % L,
                     "Summary.\n\n%s\n\n<!--\nreviewer note\n-->\n" % L,
                     "Summary.\n\n%s\n\n```\nx\n```\n\n<!-- y -->\n\n" % L,
                     "Summary.\n\n%s\n```\nx\n```\n\n---\n%s\n" % (L, self.FOOT),  # a fence with the footer below
                     "Summary.\n\n%s\n\n```\nx\n```\n---\n%s\n" % (L, self.FOOT)):
            with self.subTest(body=body):
                ok, why = self.excused(body)
                self.assertTrue(ok, why)

    # Claude Code ends every PR body with one attribution paragraph. A trailer just above it must still count.
    ATTR = "\U0001F916 Generated with [Claude Code](https://claude.com/claude-code)"

    def test_a_trailer_above_the_attribution_paragraph_excuses_its_path(self):
        L, A = self.LINE, self.ATTR
        for body in ("Summary.\n\n%s\n\n%s\n" % (L, A),
                     "Summary.\n\n%s\n\n  %s  \n\n\n" % (L, A),
                     "Summary.\n\n%s\n\n%s\n" % (L, A.split(" ", 1)[1])):  # without the emoji
            with self.subTest(body=body):
                ok, why = self.excused(body)
                self.assertTrue(ok, why)

    def test_a_trailer_above_the_attribution_paragraph_excuses_its_path_with_crlf(self):
        L, A = self.LINE, self.ATTR
        ok, why = self.excused("Summary.\r\n\r\n%s\r\n\r\n%s\r\n" % (L, A))
        self.assertTrue(ok, why)

    def test_a_trailer_above_the_attribution_and_more_prose_excuses_nothing(self):  # control
        L, A = self.LINE, self.ATTR
        self.assert_nothing_excused(["Summary.\n\n%s\n\n%s\n\nClosing prose.\n" % (L, A)])

    def test_a_trailer_in_the_same_paragraph_as_the_attribution_still_excuses(self):  # control, current behaviour
        L, A = self.LINE, self.ATTR
        ok, why = self.excused("Summary.\n\n%s\n%s\n" % (L, A))
        self.assertTrue(ok, why)

    def test_a_paragraph_with_other_text_and_the_attribution_is_not_skipped(self):  # control
        L, A = self.LINE, self.ATTR
        self.assert_nothing_excused(["Summary.\n\n%s\n\nSee notes. %s\n" % (L, A),
                                     "Summary.\n\n%s\n\n%s extra\n" % (L, A),
                                     "Summary.\n\n%s\n\nNotes:\n%s\n" % (L, A)])

    # The GitHub posting tool appends a footer: a `---` rule, then the Generated-by line. Batch #668 put its trailer above it.
    FOOT = "_Generated by [Claude Code](https://claude.ai/code/session_01MVD32PXm1757wMqHinaZZG)_"

    def test_a_trailer_above_the_posting_footer_excuses_its_path(self):
        L, F, A = self.LINE, self.FOOT, self.ATTR
        for body in ("Summary.\n\n%s\n\n---\n%s" % (L, F),  # the #668 shape
                     "Summary.\n\n%s\n\n---\n\n%s\n" % (L, F),
                     "Summary.\r\n\r\n%s\r\n\r\n---\r\n%s\r\n" % (L, F),
                     "Summary.\n\n%s\n\n%s\n\n---\n%s\n" % (L, A, F),
                     "Summary.\n\n%s\n\n  ---  \n  %s  \n\n\n" % (L, F.replace("https://claude.ai/code/session_01MVD32PXm1757wMqHinaZZG", "https://claude.ai/code"))):
            with self.subTest(body=body):
                ok, why = self.excused(body)
                self.assertTrue(ok, why)
        # Extra blank lines, or a comment's leftover lines, above the footer are no paragraph.
        gaps = {"%d blank lines" % n: "\n" * (n + 1) for n in (2, 3, 5)}
        gaps.update({"blank lines with spaces": "\n" + "  \n" * 3, "blank lines with tabs": "\n" + "\t\n" * 3,
                     "a comment on its own lines": "\n\n<!-- note -->\n\n",
                     "a comment over more lines": "\n\n<!--\nnote\n-->\n\n"})
        for name, gap in gaps.items():
            body = "Summary.\n\n%s%s---\n%s\n" % (L, gap, F)
            for ends, text in (("lf", body), ("crlf", body.replace("\n", "\r\n"))):
                with self.subTest(gap=name, ends=ends):
                    ok, why = self.excused(text)
                    self.assertTrue(ok, "what stands above the footer hid the Drops-lines line: %r" % (why,))
        # The posting route rewrites the attribution line into the footer, so the session link stands with no attribution above it.
        S = self.SESSION
        for name, body in (("footer below the link", "Summary.\n\n%s\n\n%s\n\n\n---\n%s" % (L, S, F)),
                           ("crlf", "Summary.\r\n\r\n%s\r\n\r\n%s\r\n\r\n---\r\n%s\r\n" % (L, S, F)),
                           ("footer above the link", "Summary.\n\n%s\n\n---\n%s\n\n%s\n" % (L, F, S)),
                           ("footer above the trailer", "Summary.\n\n---\n%s\n\n%s\n\n%s\n" % (F, L, S))):
            with self.subTest(link=name):
                ok, why = self.excused(body)
                self.assertTrue(ok, "a session link beside the posted footer hid the Drops-lines line: %r" % (why,))
        # The line a body names its session by, as the guard asks for it (hooks/own_session.py), is closing text as the bare link is.
        cloud, desktop = self.session_lines()
        for name, body in (("footer below", "Summary.\n\n%s\n\n%s\n\n---\n%s\n" % (L, cloud, F)),
                           ("crlf", "Summary.\r\n\r\n%s\r\n\r\n%s\r\n\r\n---\r\n%s\r\n" % (L, cloud, F)),
                           ("footer above", "Summary.\n\n%s\n\n---\n%s\n\n%s\n" % (L, F, cloud)),
                           ("under the attribution", "Summary.\n\n%s\n\n%s\n\n%s\n" % (L, self.ATTR, cloud)),
                           ("a desktop session", "Summary.\n\n%s\n\n%s\n\n---\n%s\n" % (L, desktop, F))):
            with self.subTest(session_line=name):
                ok, why = self.excused(body)
                self.assertTrue(ok, "the Session: line hid the Drops-lines line: %r" % (why,))

    def test_a_trailer_above_prose_and_the_posting_footer_excuses_nothing(self):  # control
        L, F = self.LINE, self.FOOT
        self.assert_nothing_excused(["Summary.\n\n%s\n\nClosing prose.\n\n---\n%s\n" % (L, F),
                                     "Summary.\n\n%s\n\n---\n\nClosing prose.\n" % L,
                                     "Summary.\n\n%s\n\n---\nSee %s\n" % (L, F),
                                     "Summary.\n\n%s\n\n---\n%s extra\n" % (L, F),
                                     "Summary.\n\n%s\n\nNotes\n---\n%s\n" % (L, F),
                                     "Summary.\n\n%s\n\n%s\n" % (L, F),  # no rule: not the posting footer
                                     "Summary.\n\n%s\n\n\n\nClosing prose.\n\n\n\n---\n%s\n" % (L, F),
                                     "Summary.\n\n%s\n\n\n\n\n\nClosing prose.\n\n\n\n\n\n---\n%s\n" % (L, F),
                                     "Summary.\n\n%s\n\n```\nx\n```\n\n---\n%s\n" % (L, F)])  # a fenced block set off by blank lines
        # With the footer in the body, only a paragraph that holds the session link and nothing else is skipped.
        S = self.SESSION
        self.assert_nothing_excused(["Summary.\n\n%s\n\n%s\n\n---\n%s\n" % (L, last, F) for last in (
            "The fix is described at %s" % S, "%s has the log" % S, "Closing prose.\n%s" % S,
            "https://claude.ai/code/notes", "Session: %s ran the suite twice." % S, "Session: see %s" % S,
            "Session: %s\nClosing prose." % S, "Session: notes from the review")]
            + ["Summary.\n\n%s\n\nClosing prose.\n\n%s\n\n---\n%s\n" % (L, S, F),  # the trailer in the middle of the body
               "Summary.\n\n%s\n\n---\n%s\n\nClosing prose.\n\n%s\n" % (L, F, S)])
        # With no posted footer and no attribution, neither the link nor the Session: line is skipped.
        self.assert_nothing_excused(["Summary.\n\n%s\n\n%s\n" % (L, last) for last in (S, *self.session_lines())])

    # Claude's session URL line follows the attribution: as its own paragraph, or on the attribution's next line. The URL is
    # no prose, so the key line above the attribution still counts, as it does without the URL.
    SESSION = "https://claude.ai/code/session_013NEJL2SdAA1CCG5eTFVFVr"

    def session_lines(self):
        """-> the cloud and the desktop form of the line the guard asks a pull request body for."""
        lines = []
        for own in (self.SESSION.rsplit("/", 1)[1], "local_01234567-89ab-cdef-0123-456789abcdef"):
            with unittest.mock.patch.object(own_session, "own_body_id", return_value=own):
                lines.append(own_session.own_session_line())
        return lines

    def assert_reads_as_without_url(self, pairs):
        """Each (body without the URL, the same body with it): the first is excused (scope), and the second must be too."""
        for plain, with_url in pairs:
            with self.subTest(body=with_url):
                ok, why = self.excused(plain)
                self.assertTrue(ok, "scope: the body without the URL is not excused: %r" % (why,))
                ok, why = self.excused(with_url)
                self.assertTrue(ok, "a session URL line after the attribution hid the Drops-lines line: %r" % (why,))

    def test_a_session_url_after_the_attribution_reads_as_no_url(self):
        L, A, S, F = self.LINE, self.ATTR, self.SESSION, self.FOOT
        self.assert_reads_as_without_url([
            ("Summary.\n\n%s\n\n%s\n" % (L, A), "Summary.\n\n%s\n\n%s\n\n%s\n" % (L, A, S)),  # its own paragraph
            ("Summary.\n\n%s\n\n%s\n" % (L, A), "Summary.\n\n%s\n\n%s\n%s\n" % (L, A, S)),  # the attribution's next line
            ("Summary.\n\n%s\n\n%s\n" % (L, A), "Summary.\n\n%s\n\n%s\n\n  %s  \n\n\n" % (L, A, S)),  # padded, as the attribution case is
            ("Summary.\n\n%s\n\n%s\n\n---\n%s\n" % (L, A, F), "Summary.\n\n%s\n\n%s\n\n%s\n\n---\n%s\n" % (L, A, S, F)),  # footer after it
            ("Summary.\n\n%s\n\n%s\n\n---\n%s\n" % (L, A, F), "Summary.\n\n%s\n\n%s\n%s\n\n---\n%s\n" % (L, A, S, F)),  # next line, then footer
            ("%s\n\n%s\n" % (L, A), "%s\n\n%s\n\n%s\n" % (L, A, S)),  # no Summary: the key line is the only paragraph left
        ])
        # Extra blank lines between the attribution and the URL, bare or holding spaces or tabs, lf and crlf.
        plain = "Summary.\n\n%s\n\n%s\n" % (L, A)
        pairs = []
        for gap in ["\n" * (n + 1) for n in (2, 3, 5)] + ["\n" + "  \n" * 3, "\n" + "\t\n" * 3]:
            with_url = "Summary.\n\n%s\n\n%s%s%s\n" % (L, A, gap, S)
            pairs += [(plain, with_url), (plain.replace("\n", "\r\n"), with_url.replace("\n", "\r\n"))]
        self.assert_reads_as_without_url(pairs)

    def test_a_session_url_after_the_attribution_reads_as_no_url_with_crlf(self):
        L, A, S = self.LINE, self.ATTR, self.SESSION
        self.assert_reads_as_without_url([
            ("Summary.\r\n\r\n%s\r\n\r\n%s\r\n" % (L, A), "Summary.\r\n\r\n%s\r\n\r\n%s\r\n\r\n%s\r\n" % (L, A, S)),
            ("Summary.\r\n\r\n%s\r\n\r\n%s\r\n" % (L, A), "Summary.\r\n\r\n%s\r\n\r\n%s\r\n%s\r\n" % (L, A, S)),
        ])

    # The key line can share its paragraph with the attribution, with the session URL as its own paragraph after it. The
    # URL must not change the reading: the body without it is excused, so the body with it is too.
    def test_a_session_url_paragraph_after_a_key_line_in_the_attribution_paragraph_reads_as_no_url(self):
        L, S = self.LINE, self.SESSION
        bare = self.ATTR.split(" ", 1)[1]  # the attribution without the emoji, as the reviewer's body wrote it
        self.assert_reads_as_without_url([
            ("Summary.\n\n%s\n%s\n" % (L, bare), "Summary.\n\n%s\n%s\n\n%s\n" % (L, bare, S)),
            ("Summary.\n\n%s\n%s\n" % (L, self.ATTR), "Summary.\n\n%s\n%s\n\n%s\n" % (L, self.ATTR, S)),  # with the emoji
        ])

    def test_a_session_url_paragraph_after_a_key_line_in_the_attribution_paragraph_reads_as_no_url_with_crlf(self):
        L, S = self.LINE, self.SESSION
        bare = self.ATTR.split(" ", 1)[1]
        self.assert_reads_as_without_url([
            ("Summary.\r\n\r\n%s\r\n%s\r\n" % (L, bare), "Summary.\r\n\r\n%s\r\n%s\r\n\r\n%s\r\n" % (L, bare, S)),
            ("Summary.\r\n\r\n%s\r\n%s\r\n" % (L, self.ATTR), "Summary.\r\n\r\n%s\r\n%s\r\n\r\n%s\r\n" % (L, self.ATTR, S)),
        ])

    def test_a_session_url_paragraph_after_a_key_line_in_the_attribution_paragraph_and_prose_excuses_nothing(self):  # control
        L, S = self.LINE, self.SESSION
        bare = self.ATTR.split(" ", 1)[1]
        ok, why = self.excused("Summary.\n\n%s\n%s\n" % (L, bare))  # scope: the key line and attribution are read
        self.assertTrue(ok, "scope: the body without the URL is not excused: %r" % (why,))
        self.assert_nothing_excused(["Summary.\n\n%s\n%s\n\n%s\n\nClosing prose.\n" % (L, bare, S),
                                     "Summary.\n\n%s\n%s\n\n%s\nClosing prose.\n" % (L, bare, S)])  # prose on the URL's next line

    def test_a_session_url_paragraph_with_no_attribution_at_the_end_of_the_paragraph_above_is_prose(self):  # control
        L, S = self.LINE, self.SESSION
        bare = self.ATTR.split(" ", 1)[1]
        ok, why = self.excused("Summary.\n\n%s\n%s\n" % (L, bare))  # scope: the key line and attribution are read
        self.assertTrue(ok, "scope: the body without the URL is not excused: %r" % (why,))
        self.assert_nothing_excused(["Summary.\n\n%s\n\n%s\n" % (L, S),  # the key line alone, then the URL paragraph
                                     "Summary.\n\n%s\nSome other line\n\n%s\n" % (L, S),  # the paragraph above ends in other text
                                     "Summary.\n\n%s\n%s extra\n\n%s\n" % (L, bare, S),  # the attribution line has text after it
                                     "Summary.\n\n%s\n%s\nSome prose.\n\n%s\n" % (L, bare, S)])  # the paragraph above ends in prose

    def test_a_session_url_with_no_key_line_excuses_nothing(self):  # control
        L, A, S, F = self.LINE, self.ATTR, self.SESSION, self.FOOT
        ok, why = self.excused("Summary.\n\n%s\n\n%s\n" % (L, A))  # scope: the key line and attribution are read
        self.assertTrue(ok, "scope: the body with the key line and no URL is not excused: %r" % (why,))
        self.assert_nothing_excused(["Summary.\n\n%s\n\n%s\n" % (A, S),
                                     "Summary.\n\n%s\n%s\n" % (A, S),
                                     "Summary.\n\nSome prose.\n\n%s\n\n%s\n" % (A, S),
                                     "Summary.\n\n```\n%s\n```\n\n%s\n\n%s\n" % (L, A, S),  # a fenced key line is no key line
                                     "Summary.\n\n%s\n\n%s\n\n---\n%s\n" % (A, S, F)])

    def test_a_session_url_after_the_key_line_and_attribution_excuses_nothing_when_prose_follows(self):  # control
        L, A, S = self.LINE, self.ATTR, self.SESSION
        ok, why = self.excused("Summary.\n\n%s\n\n%s\n" % (L, A))  # scope: the key line and attribution are read
        self.assertTrue(ok, "scope: the body without the URL is not excused: %r" % (why,))
        self.assert_nothing_excused(["Summary.\n\n%s\n\n%s\n\n%s\n\nClosing prose.\n" % (L, A, S),
                                     "Summary.\n\n%s\n\n%s\n%s\nClosing prose.\n" % (L, A, S),
                                     "Summary.\n\n%s\n\n%s\nClosing prose.\n" % (L, A),  # prose on the attribution's next line
                                     "Summary.\n\n%s\n\nSome prose.\n\n%s\n\n%s\n" % (L, A, S)])  # prose between the key line and it

    def test_a_text_after_the_attribution_that_is_not_a_session_url_is_prose(self):  # control
        L, A, S = self.LINE, self.ATTR, self.SESSION
        ok, why = self.excused("Summary.\n\n%s\n\n%s\n" % (L, A))  # scope: the key line and attribution are read
        self.assertTrue(ok, "scope: the body without the URL is not excused: %r" % (why,))
        self.assert_nothing_excused(["Summary.\n\n%s\n\n%s\n\nhttps://example.com/code/session_013NEJL2SdAA1CCG5eTFVFVr\n" % (L, A),  # another host
                                     "Summary.\n\n%s\n\n%s\n\nhttps://claude.ai/code/notes\n" % (L, A),  # this host, no session
                                     "Summary.\n\n%s\n\n%s\n\nSee %s\n" % (L, A, S),  # text before the session URL
                                     "Summary.\n\n%s\n\n%s\n\n%s extra\n" % (L, A, S),  # text after it
                                     "Summary.\n\n%s\n\n%s\nhttps://example.com/\n" % (L, A)])  # the attribution's next line

    def test_a_key_line_in_the_attribution_paragraph_with_the_url_still_excuses(self):  # control, current behaviour
        L, A, S = self.LINE, self.ATTR, self.SESSION
        ok, why = self.excused("Summary.\n\n%s\n%s\n%s\n" % (L, A, S))
        self.assertTrue(ok, "a key line in the attribution's paragraph with the URL stopped excusing: %r" % (why,))

    def test_one_check_starts_at_most_fourteen_git_processes(self):
        """One check() on this fixture, with no excuse, starts at most 14 git processes. A count of spawns, never a clock.
        The long-lived cat-file --batch counts once. The fixture's own git calls run before the count is armed."""
        spawns = SpawnCount()
        with spawns.armed():
            got, _ = C.check(self.r.dir, "origin/main", "HEAD")
        self.assertTrue(any("app.txt" in p and "undoing" in p for p in got), "premise: the check did not reach its verdict: %r" % (got,))
        self.assertGreater(spawns.n, 0, "premise: SpawnCount saw no git spawn")
        self.assertLessEqual(spawns.n, 14, "git spawns for one check() on the PrBodyEscape fixture: %d, at most 14" % spawns.n)


BLOCK = "alpha one\nbeta two\ngamma three\ndelta four\nepsilon five\nzeta six\n"


class Debt19(unittest.TestCase):
    """The three shapes that walked past the banchi revert guard: age, re-wording, a widened hunk."""

    def setUp(self):
        r = self.r = Repo()
        r.put("app.txt", BODY + BLOCK)
        r.put("other.txt", "other v1\n")
        r.commit("base")
        r.push()

    def pr_deletes_block(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "pr1")
        r.commit("delete block", app_txt=BODY)
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1")
        r.push()

    def test_age_is_read_without_a_floor(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "stale")
        r.sh("checkout", "-q", "main")
        self.pr_deletes_block()
        for i in range(6):
            r.commit("filler %d" % i, other_txt="other v%d\n" % (i + 2))
        r.push()
        r.sh("checkout", "-q", "stale")
        r.commit("wording", other_txt="mine\n")
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "main")
        got = r.verdict()
        self.assertTrue(any("app.txt" in p for p in got), got)

    def test_restored_block_with_one_line_reworded(self):
        self.pr_deletes_block()
        r = self.r
        r.sh("checkout", "-q", "-b", "reword")
        r.commit("restore", app_txt=BODY + BLOCK.replace("delta four", "delta 4, reworded"))
        got = r.verdict()
        self.assertTrue(any("app.txt" in p for p in got), got)

    def test_reversal_widened_by_an_adjacent_edit(self):
        self.pr_deletes_block()
        r = self.r
        r.sh("checkout", "-q", "-b", "widen")
        r.commit("restore and touch the line above", app_txt=BODY.replace("line 20\n", "line 20 edited\n") + BLOCK)
        got = r.verdict()
        self.assertTrue(any("app.txt" in p for p in got), got)

    def test_two_lines_reworded_is_a_new_edit(self):
        self.pr_deletes_block()
        r = self.r
        r.sh("checkout", "-q", "-b", "newedit")
        r.commit("rewrite", app_txt=BODY + "alpha 1\nbeta 2\ngamma three\ndelta four\nepsilon five\nzeta six\n")
        self.assertEqual(r.verdict(), [])  # the stated ceiling: more than one altered line is a new edit


class Stale(unittest.TestCase):
    """Single-parent form: main gained lines after the branch was cut, and
    the branch carries a version without them. A rebase moves the cut to the rebase base, and that
    commit is read. The dates do not set the window."""
    T0, T1, T2 = "2026-01-01T10:00:00", "2026-01-02T10:00:00", "2026-01-03T10:00:00"

    def setUp(self):
        r = self.r = Repo()
        r.put("app.txt", BODY)
        r.put("other.txt", "other v1\n")
        r.commit("base", date="2025-12-01T10:00:00")
        r.push()
        r.sh("checkout", "-q", "-b", "feat")
        # the branch edits the line next to where main will insert
        r.commit("feat edits line 5", date=self.T0, app_txt=BODY.replace("line 5\n", "line 5 B\n"))
        r.sh("checkout", "-q", "main")
        r.commit("A adds lines", date=self.T1, app_txt=BODY.replace("line 5\n", "line 5\nA new 1\nA new 2\n"))
        r.push()
        r.sh("checkout", "-q", "feat")

    def land_squash(self):
        r = self.r
        r.sh("checkout", "-q", "main")
        r.sh("merge", "--squash", "feat")
        r.sh("commit", "-q", "-m", "squash feat", date=self.T2)

    def land_merge(self):
        r = self.r
        r.sh("checkout", "-q", "main")
        r.sh("merge", "--no-ff", "-m", "Merge feat", "feat", date=self.T2)

    def hits(self):
        return [h for h in C.history(self.r.dir, "main", 60)[1] if "app.txt" in h]

    def rebase_takes_its_own_side(self):
        self.r.sh("rebase", "-X", "theirs", "main")

    def rewrite_from_a_stale_copy(self):
        r = self.r
        r.sh("merge", "-X", "theirs", "--no-edit", "main", date=self.T1)  # A is now in the branch
        r.commit("rewrite app.txt from the copy read before A", date=self.T2,
                 app_txt=BODY.replace("line 5\n", "line 5 B\n"))

    def test_rebase_takes_ours_is_red_on_the_branch(self):
        self.rebase_takes_its_own_side()
        got = self.r.verdict()
        self.assertTrue(any("app.txt" in p for p in got), got)

    def test_rebase_takes_ours_is_red_landed_as_squash(self):
        self.rebase_takes_its_own_side()
        self.land_squash()
        self.assertTrue(self.hits())

    def test_rebase_takes_ours_is_red_landed_as_merge_commit(self):
        self.rebase_takes_its_own_side()
        self.land_merge()
        self.assertTrue(self.hits())

    def test_stale_rewrite_is_red_on_the_branch(self):
        self.rewrite_from_a_stale_copy()
        got = self.r.verdict()
        self.assertTrue(any("app.txt" in p for p in got), got)

    def test_stale_rewrite_is_red_landed_as_squash(self):
        self.rewrite_from_a_stale_copy()
        self.land_squash()
        self.assertTrue(self.hits())

    def test_stale_rewrite_is_red_landed_as_merge_commit(self):
        self.rewrite_from_a_stale_copy()
        self.land_merge()
        self.assertTrue(self.hits())

    def test_main_work_before_the_cut_is_not_read(self):
        """Cry-wolf guard: lines main gained BEFORE the fork point may be removed on purpose.
        Main gains A's lines, then one more commit (the fork commit); the window starts there, so A is outside it."""
        r = self.r
        r.sh("checkout", "-q", "main")
        r.commit("main moves on past A", date="2026-01-15T10:00:00", other_txt="other v2\n")
        r.push()  # origin/main must move past A, or the fork point resolves to A and the test goes red
        r.sh("checkout", "-q", "-B", "late", "main")
        r.commit("late work removes A's lines on purpose", date="2026-02-01T10:00:00", app_txt=BODY)
        self.assertEqual(r.verdict(), [])

    def test_similar_looking_lines_do_not_hide_a_drop(self):
        """`A new 1` and `B new 1` read alike. A merge that swaps one for the other drops main's line."""
        r = self.r
        first = r.sh("rev-list", "--max-parents=0", "main")
        r.sh("checkout", "-q", "-B", "swap", first)
        r.commit("swap branch work", date=self.T0, other_txt="other v2\n")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY.replace("line 5\n", "line 5\nB new 1\nB new 2\n"))
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main", date=self.T2)
        got = r.verdict()
        self.assertTrue(any("A new 1" in p for p in got), got)

    def test_a_real_rewrite_by_the_resolver_is_not_a_drop(self):
        r = self.r
        first = r.sh("rev-list", "--max-parents=0", "main")
        r.sh("checkout", "-q", "-B", "rw", first)
        r.commit("rw branch work", date=self.T0, other_txt="other v2\n")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY.replace("line 5\n", "line 5\nA new 1 \nA new 2.\n"))
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main", date=self.T2)
        self.assertEqual(r.verdict(), [])


class Value(unittest.TestCase):
    """A stale value overwrite in its smallest form: A changed one value line, and
    the branch carries the old one back. Similar lines must not hide it."""
    T0, T1, T2 = "2026-01-01T10:00:00", "2026-01-02T10:00:00", "2026-01-03T10:00:00"
    PAIRS = [("retries = 4", "retries = 5"), ("ten minutes", "one hour")]

    def build(self, old, new):
        r = self.r = Repo()
        text = lambda first, val: "".join("l%d\n" % i for i in range(1, 6)) + first + "\n" + val + "\n" + "tail\n"
        r.put("cfg.txt", text("head", old))
        r.commit("base", date="2025-12-01T10:00:00", cfg_txt=text("head", old))
        r.push()
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat edits the line above", date=self.T0, cfg_txt=text("head B", old))
        r.sh("checkout", "-q", "main")
        r.commit("A changes the value", date=self.T1, cfg_txt=text("head", new))
        r.push()
        r.sh("checkout", "-q", "feat")

    def test_rebase_that_takes_its_own_side_restores_the_old_value(self):
        for old, new in self.PAIRS:
            with self.subTest(old=old):
                self.build(old, new)
                self.r.sh("rebase", "-X", "theirs", "main")
                got = self.r.verdict()
                self.assertTrue(any("cfg.txt" in p for p in got), got)

    def test_merge_taking_ours_restores_the_old_value(self):
        for old, new in self.PAIRS:
            with self.subTest(old=old):
                self.build(old, new)
                self.r.sh("merge", "-X", "ours", "--no-edit", "main", date=self.T2)
                got = self.r.verdict()
                self.assertTrue(any("cfg.txt" in p and "drops" in p for p in got), got)

    def test_a_third_value_is_a_rewrite_not_a_reversal(self):
        """Both sides changed the line, and the resolver picked a value that is neither."""
        r = self.r = Repo()
        text = lambda val: "".join("l%d\n" % i for i in range(1, 6)) + val + "\ntail\n"
        r.commit("base", date="2025-12-01T10:00:00", cfg_txt=text("RULE_FLOOR = 80"))
        r.push()
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat bumps", date=self.T0, cfg_txt=text("RULE_FLOOR = 85"))
        r.sh("checkout", "-q", "main")
        r.commit("main bumps", date=self.T1, cfg_txt=text("RULE_FLOOR = 91"))
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "main", ok=False)
        r.put("cfg.txt", text("RULE_FLOOR = 94"))
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main", date=self.T2)
        self.assertEqual(r.verdict(), [])

    def test_a_re_wrapped_paragraph_is_not_a_drop(self):
        r = self.r = Repo()
        body = "".join("l%d\n" % i for i in range(1, 8))
        r.commit("base", date="2025-12-01T10:00:00", doc_txt=body)
        r.push()
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", date=self.T0, other_txt="x\n")
        r.sh("checkout", "-q", "main")
        r.commit("A adds a paragraph", date=self.T1, doc_txt=body.replace("l3\n", "l3\nalpha beta gamma delta\nepsilon zeta eta theta\niota kappa\n"))
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-edit", "main", date=self.T1)
        r.commit("re-wrap it", date=self.T2, doc_txt=body.replace("l3\n", "l3\nalpha beta gamma\ndelta epsilon zeta eta\ntheta iota kappa\n"))
        self.assertEqual(r.verdict(), [])


class Flips(unittest.TestCase):
    """Lines that look alike but state something else must not pass as a rewrite."""
    T0, T1, T2 = "2026-01-01T10:00:00", "2026-01-02T10:00:00", "2026-01-03T10:00:00"
    S0 = "The batch runner merges a pull request after the owner yes, and records the merge in the pending record."
    S1 = S0[:-1] + ", for an unproven push, not for a proven one."  # every original word, then a clause with a negation

    @staticmethod
    def cfg_text(v):
        """cfg.txt: five lines, then the line v (no line when v is empty), then a tail."""
        return "".join("l%d\n" % i for i in range(1, 6)) + (v + "\n" if v else "") + "tail\n"

    def resolve(self, base_line, a_line, result_line, path="cfg.txt"):
        """main changes base_line to a_line (A) in `path`. The branch merges main by hand and writes result_line."""
        r = self.r = Repo()
        r.put(path, self.cfg_text(base_line))
        r.commit("base", date="2025-12-01T10:00:00")
        r.push()
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", date=self.T0, other_txt="x\n")
        r.sh("checkout", "-q", "main")
        r.put(path, self.cfg_text(a_line))
        r.commit("A", date=self.T1)
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put(path, self.cfg_text(result_line))
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main", date=self.T2)
        self.assertIn(path, r.sh("diff", "--name-only", "main", "HEAD").split(), "premise: the merge changes %s" % path)
        return r.verdict()

    def red(self, *case, path="cfg.txt"):
        got = self.resolve(*case, path=path)
        self.assertTrue(any(path in p for p in got), "the merge that changed %s was not flagged: case %r, verdict %r" % (path, case, got))

    def in_place(self, main_line, branch_line, path="cfg.txt"):
        """PR 1 merges main with `path` holding main_line. PR 2, cut after it, rewrites that line in place to branch_line. -> the verdict."""
        r = self.r = Repo()
        r.put(path, self.cfg_text(""))
        r.commit("base", date="2025-12-01T10:00:00")
        r.push()
        r.sh("checkout", "-q", "-b", "pr1")
        r.put(path, self.cfg_text(main_line))
        r.commit("main adds the line", date=self.T1)
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1", date=self.T1)
        r.push()
        r.sh("checkout", "-q", "-b", "pr2")
        r.put(path, self.cfg_text(branch_line))
        r.commit("rewrite the line", date=self.T2)
        self.assertIn(path, r.sh("diff", "--name-only", "main", "HEAD").split(), "premise: the rewrite changes %s" % path)
        return r.verdict()

    def test_a_stale_value_with_trailing_tokens_is_the_base_line(self):
        for tail in (" #s", ",", ";"):
            with self.subTest(tail=tail):
                self.red("timeout = 30", "timeout = 60", "timeout = 30" + tail)

    def test_a_negation_flip_is_not_a_rewrite(self):
        self.red("deploy now", "do not deploy now", "do deploy now!")
        self.red("deploy now", "never deploy now", "deploy now")

    def test_an_operator_flip_is_not_a_rewrite(self):
        self.red("x == 5", "x < 5", "x >= 5")
        self.red("a * b", "a - b", "a + b")

    def test_a_line_pasted_into_a_comment_is_not_a_re_wrap(self):
        self.red("", "timeout = 60", "# was timeout = 60 before")

    def test_a_line_that_only_gained_an_argument_passes(self):
        self.assertEqual(self.resolve("run(a, b)", "run(a, b, env=e)", "run(a, b, env=e, timeout=T)"), [])

    def test_a_third_value_still_passes(self):
        self.assertEqual(self.resolve("RULE_FLOOR = 80", "RULE_FLOOR = 91", "RULE_FLOOR = 94"), [])

    def test_an_appended_negation_clause_is_not_a_merge_drop(self):
        """main adds the sentence; the merge keeps every original word and appends a clause that holds a negation."""
        self.assertEqual(self.resolve("", self.S0, self.S1), [], "a negation clause appended after every original word read as a drop")

    def test_an_appended_negation_clause_is_not_an_in_place_reversal(self):
        """PR 1 merges the sentence; PR 2, cut after it, rewrites the sentence in place by appending the clause."""
        self.assertEqual(self.in_place(self.S0, self.S1), [], "a negation clause appended in place read as an undo")

    def test_an_appended_negation_clause_on_a_short_line_passes(self):  # control: green on the old code, a guard for the fix
        self.assertEqual(self.resolve("deploy now", "deploy now fast", "deploy now fast, never past 55 minutes"), [])

    def test_a_real_dropped_line_is_still_flagged(self):  # control
        self.red("", self.S0, "")
        self.red("deploy now", "deploy now fast", "")
        self.assertTrue(any("cfg.txt" in p for p in self.in_place(self.S0, "")), "an in-place delete of the line was not flagged")

    def test_a_negation_inside_the_original_words_is_still_flagged(self):  # control
        inside = self.S0.replace("merges a pull", "does not merge a pull")
        self.red("", "deploy now", "deploy not now")
        self.red("", self.S0, inside)
        self.assertTrue(any("cfg.txt" in p for p in self.in_place(self.S0, inside)), "an in-place negation inside the words was not flagged")

    def test_a_hash_comment_paste_is_flagged(self):
        """`x = run(cfg)` becomes `x = True`, and the original words sit after a # with a negation: a comment, not an edit."""
        self.red("", "x = run(cfg)", "x = True  # run(cfg) is not needed")

    def test_a_hash_comment_paste_is_flagged_in_place(self):
        self.assertTrue(any("cfg.txt" in p for p in self.in_place("x = run(cfg)", "x = True  # run(cfg) is not needed")),
                        "an in-place paste of the words into a # comment was not flagged")

    def test_a_slash_comment_paste_with_its_semicolon_is_flagged(self):  # control: flagged on the old code too, a guard for the fix
        self.red("", "x = run(cfg);", "x = true;  // run(cfg) is not needed")

    def test_a_slash_comment_paste_with_its_semicolon_is_flagged_in_place(self):  # control
        self.assertTrue(any("cfg.txt" in p for p in self.in_place("x = run(cfg);", "x = true;  // run(cfg) is not needed")),
                        "an in-place paste of the words into a // comment, with the semicolon, was not flagged")

    def test_a_slash_comment_paste_without_a_semicolon_is_flagged(self):
        self.red("", "x = run(cfg)", "x = true  // run(cfg) is not needed")

    def test_a_slash_comment_paste_without_a_semicolon_is_flagged_in_place(self):
        self.assertTrue(any("cfg.txt" in p for p in self.in_place("x = run(cfg)", "x = true  // run(cfg) is not needed")),
                        "an in-place paste of the words into a // comment, without a semicolon, was not flagged")

    def test_a_line_with_no_words_keeps_the_old_rule(self):
        """`}` becomes `} not reachable`. A line with no words has no original words to keep in order, so extends() must
        not read the added negation as a clause. Unit claim on extends(), the one home of that rule, with a control: a line
        with words still passes when a clause follows its words."""
        self.assertFalse(C.extends("}", "} not reachable"), "a line with no words passed extends(): the negated clause was read as an addition")
        self.assertTrue(C.extends("run(a)", "run(a), never past 55 minutes"), "control: a clause after the words no longer passes extends()")

    def test_a_line_with_no_words_keeps_the_old_rule_in_place(self):
        """The in-place path reaches the same decision: rewritten() takes extends() for a hunk, so a wordless line changed
        to a negated line is no rewrite."""
        self.assertFalse(C.extends("}", "} not reachable"), "a line with no words passed extends(): the negated clause was read as an addition")
        self.assertFalse(C.rewritten("}", [(("}",), ("} not reachable",))]), "rewritten() took a wordless line's negated change as a rewrite")
        self.assertTrue(C.extends("run(a)", "run(a), never past 55 minutes"), "control: a clause after the words no longer passes extends()")

    # Code keeps the rule that a negation anywhere in the new line is a change. Only prose (.md, .txt, .rst) may take
    # an appended negation clause as an addition, so these pin the code side of that split.

    def test_a_code_conditional_added_to_a_merged_python_line_is_flagged(self):
        self.red("", "retry = 3", "retry = 3 if not CI else 0", path="app.py")

    def test_a_code_conditional_added_to_a_merged_shell_line_is_flagged(self):
        self.red("", "if ready:", "if ready and not blocked:", path="run.sh")

    def test_a_code_conditional_added_in_place_in_python_is_flagged(self):
        got = self.in_place("retry = 3", "retry = 3 if not CI else 0", path="app.py")
        self.assertTrue(any("app.py" in p for p in got), "an in-place conditional on a python line was not flagged: %r" % got)

    def test_a_code_conditional_added_in_place_in_shell_is_flagged(self):
        got = self.in_place("if ready:", "if ready and not blocked:", path="run.sh")
        self.assertTrue(any("run.sh" in p for p in got), "an in-place conditional on a shell line was not flagged: %r" % got)

    def test_a_negated_tail_after_a_python_string_with_a_hash_is_flagged(self):
        self.red("", 's = "a#b"', 's = "a#b" if not CI', path="s.py")

    def test_an_appended_negation_clause_is_not_a_merge_drop_in_markdown(self):  # control: green on the old code, a guard for the fix
        self.assertEqual(self.resolve("", self.S0, self.S1, path="guide.md"), [],
                         "a negation clause appended after every original word read as a drop in a .md file")

    def test_a_lone_quote_in_prose_keeps_its_appended_clause(self):  # control: green on the old code, a guard for the fix
        self.assertEqual(self.resolve("", "Don't do it", "Don't do it, never past 55 minutes", path="guide.md"), [],
                         "a lone quote in a .md line made its appended clause read as a drop")

    def test_a_url_in_prose_keeps_its_appended_clause(self):  # control: green on the old code, a guard for the fix
        self.assertEqual(self.resolve("", "see http://x.io", "see http://x.io, not for CI", path="guide.md"), [],
                         "the // inside a URL made the appended clause of a .md line read as a drop")


class MainLineDrop:
    """The one home of the fixture for a case that merges main into a feat branch and drops lines main added to
    app.txt. main is pushed with app.txt at BODY, and feat is cut from it with the commit `cut_feat` writes."""
    T0, T1, T2 = "2026-01-01T10:00:00", "2026-01-02T10:00:00", "2026-01-03T10:00:00"
    ORIGIN_HEAD = None  # the origin_head option of the Repo that cut_feat makes; None keeps the machine's default

    def cut_feat(self, msg, **files):
        r = self.r = Repo(origin_head=self.ORIGIN_HEAD)
        r.put("app.txt", BODY)
        r.commit("base", date="2025-12-01T10:00:00", other_txt="o1\n")
        r.push()
        r.sh("checkout", "-q", "-b", "feat")
        r.commit(msg, date=self.T0, **files)

    def main_commit(self, msg, date, **files):
        """A commit on main, pushed; the checkout goes back to feat."""
        r = self.r
        r.sh("checkout", "-q", "main")
        r.commit(msg, date=date, **files)
        r.push()
        r.sh("checkout", "-q", "feat")

    def merge_main_dropping(self, msg, date):
        """Merges main into feat, then sets app.txt back to BODY: every line main added to it, with no conflict."""
        r = self.r
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY)
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", msg, date=date)

    LINE = "main line: added by main after the cut"

    def octopus_of(self, carrier, merged, drop=False):
        """Builds the merge on a fresh repo from cut_feat. side-a and side-b each add their own file, cut from feat. Main then
        adds LINE to app.txt. The carrier, one of feat, side-a and side-b, merges main. feat then takes `merged` in one merge
        commit. Two names in `merged` make an octopus. With `drop`, the commit is amended to set app.txt back to BODY, so the
        carrier's line is dropped. -> (the head sha, the carrier's sha)."""
        self.cut_feat("feat adds its own file", feat_txt="feat\n")
        r = self.r
        for name in ("side-a", "side-b"):
            r.sh("checkout", "-q", "-b", name, "feat")
            r.put(name + ".txt", name + "\n")
            r.commit(name + " adds its own file")
            r.sh("checkout", "-q", "feat")
        self.main_commit("main adds a line", self.T1, app_txt=BODY + self.LINE + "\n")
        r.sh("checkout", "-q", carrier)
        r.sh("merge", "-q", "--no-edit", "--no-ff", "main")
        carried = r.sh("rev-parse", carrier)
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge %s into feat" % " and ".join(merged), *merged)
        if drop:
            self.drop_main_lines()
        return r.sh("rev-parse", "HEAD"), carried

    def drop_main_lines(self):
        """Sets app.txt back to BODY and amends HEAD: every line main added to it is dropped, with no conflict."""
        self.r.put("app.txt", BODY)
        self.r.sh("add", "-A")
        self.r.sh("commit", "-q", "--amend", "--no-edit")

    def parent_count(self, rev):
        return len(self.r.sh("rev-list", "--parents", "-n", "1", rev).split()) - 1

    def assert_origin_head(self, origin_head):
        """Premise: origin/HEAD is origin/main when origin_head is True, and absent when False. Pins the default-branch refs."""
        head = self.r.sh("rev-parse", "--verify", "-q", "origin/HEAD", ok=False)
        if origin_head is True:
            self.assertEqual(head, self.r.sh("rev-parse", "origin/main"), "premise: origin/HEAD is not origin/main")
        else:
            self.assertEqual(head, "", "premise: origin/HEAD resolves to %s, though the fixture pins it absent" % head[:9])

    def assert_dropped(self, head, carried):
        """Premise: the carrier's app.txt holds the line, and the merge's app.txt does not."""
        self.assertIn(self.LINE, self.r.sh("show", carried + ":app.txt"), "premise: parent %s does not hold the line" % carried[:9])
        self.assertNotIn(self.LINE, self.r.sh("show", head + ":app.txt"), "premise: merge %s still holds the line" % head[:9])

    def assert_drops(self, problems, carried, head):
        """One FAIL names the line the merge drops and the parent that held it, by that parent's sha."""
        named = [p for p in problems if "drops" in p and carried[:9] in p and self.LINE in p]
        self.assertTrue(named, "merge %s drops the line parent %s holds, and no finding names it: %r" % (head[:9], carried[:9], problems))


class OwnHistory(MainLineDrop, unittest.TestCase):
    """A line the branch alone added is the branch's work. Removing it later, or in a merge, is no loss."""

    def setUp(self):
        self.cut_feat("feat adds a line", app_txt=BODY + "own line one\nown line two\n")

    def main_moves(self, n, date):
        self.main_commit("main moves %d" % n, date, other_txt="o%d\n" % n)

    def merge_dropping_own_lines(self, date):
        self.merge_main_dropping("Merge main, drop my own lines", date)

    def test_a_merge_that_removes_the_branchs_own_lines_is_green(self):
        self.main_moves(2, self.T1)
        self.merge_dropping_own_lines(self.T2)
        self.assertEqual(self.r.verdict(), [])

    def test_the_same_through_a_second_in_branch_merge_of_main(self):
        r = self.r
        self.main_moves(2, self.T1)
        r.sh("merge", "--no-edit", "main", date=self.T1)  # keeps the lines
        self.main_moves(3, self.T2)
        self.merge_dropping_own_lines(self.T2)
        self.assertEqual(r.verdict(), [])

    def test_a_later_branch_commit_that_removes_them_is_green(self):
        self.main_moves(2, self.T1)
        r = self.r
        r.commit("remove my lines", date=self.T2, app_txt=BODY)
        r.sh("merge", "--no-edit", "main", date=self.T2)
        self.assertEqual(r.verdict(), [])

    def test_a_flagged_line_is_printed_in_full_with_no_cap(self):
        r = self.r
        r.sh("checkout", "-q", "main")
        lines = "".join("main added line number %d with a long tail %s\n" % (i, "x" * 150) for i in range(8))
        r.commit("main adds many", date=self.T1, app_txt=BODY + lines)
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main", ok=False)
        r.sh("checkout", "--ours", "app.txt")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main taking ours", date=self.T2)
        got = "\n".join(r.verdict())
        for i in range(8):
            self.assertIn("main added line number %d with a long tail %s" % (i, "x" * 150), got)


class IntegrationBase(unittest.TestCase):
    """This repo merges through integration branches. A PR based on `integ` is checked against
    origin/integ, and main's lines are not integ's: a parent that integ lacks can still carry them."""
    T0, T1, T2 = "2026-01-01T10:00:00", "2026-01-02T10:00:00", "2026-01-03T10:00:00"

    def test_merging_main_with_ours_into_a_pr_on_integ_is_red(self):
        r = Repo()
        text = lambda v: "".join("l%d\n" % i for i in range(1, 6)) + v + "\ntail\n"
        r.commit("base", date="2025-12-01T10:00:00", cfg_txt=text("timeout = 30"))
        r.push()
        r.sh("checkout", "-q", "-b", "integ")
        r.commit("integ moves", date=self.T0, other_txt="integ\n")
        r.sh("push", "-q", "origin", "integ")
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat edits the line above", date=self.T0, cfg_txt=text("timeout = 30").replace("l5\n", "l5 B\n"))
        r.sh("checkout", "-q", "main")
        r.commit("A", date=self.T1, cfg_txt=text("timeout = 60"))
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "-X", "ours", "--no-edit", "main", date=self.T2)
        r.sh("fetch", "-q", "origin")
        got, _ = C.check(r.dir, "origin/integ", "HEAD")
        self.assertTrue(any("cfg.txt" in p and "timeout = 60" in p for p in got), got)


class Green(unittest.TestCase):
    def setUp(self):
        self.r = base_repo()

    def test_clean_merge_keeping_both_sides(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main", app_txt=BODY + "function Card() {}\nmore\n")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "-q", "--no-edit", "main")
        self.assertEqual(r.verdict(), [])

    def test_unrelated_branch_and_branch_at_main(self):
        r = self.r
        self.assertEqual(r.verdict(), [])
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", other_txt="other v2\n")
        self.assertEqual(r.verdict(), [])

    def test_pure_move_to_another_file(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main adds", app_txt=BODY + "function Card() {}\nmoved fn\n")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY + "function Card() {}\n")
        r.put("other.txt", "other v2\nmoved fn\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main, move fn")
        self.assertEqual(r.verdict(), [])

    def test_reorder_inside_a_file(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main adds", app_txt=BODY + "function Card() {}\nfirst\nsecond\n")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY + "function Card() {}\nsecond\nfirst\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main, reorder")
        self.assertEqual(r.verdict(), [])

    def test_whitespace_only_rewrite_of_a_merged_line(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main adds", app_txt=BODY + "function Card() {}\nif (x) { go(); }\n")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY + "function Card() {}\n    if (x)   { go(); }\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main, reindent")
        self.assertEqual(r.verdict(), [])

    def test_whitespace_only_flip_is_not_a_reversal(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "pr1")
        r.commit("reindent", app_txt=BODY + "function  Card()  {}\n")
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1")
        r.push()
        r.sh("checkout", "-q", "-b", "back")
        r.commit("reindent back", app_txt=BODY + "function Card() {}\n")
        self.assertEqual(r.verdict(), [])


WORKFLOW_YML = """\
name: {name}
on:
  pull_request:
  push:
    branches: [main]
{perm}jobs:
  gate:
    runs-on: ubuntu-latest
{t_build}    steps:
{pins}      - name: Check out
        uses: actions/checkout@v4
      - name: Run the gate
        run: python3 lint/run_gate.py
      - name: Run the unit tests
        run: python3 -m unittest discover -s lint
      - name: Report the result
        run: python3 lint/report.py --format json
{allpass}  lint:
    runs-on: ubuntu-latest
{t_lint}    steps:
      - name: Check out
        uses: actions/checkout@v4
      - name: Lint the shell and the YAML
        run: python3 lint/run_lint.py --strict
"""
PERM = "permissions: read-all\n"
TIMEOUT = "    timeout-minutes: 15\n"
PIN = "      - uses: actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b # v5.3.0\n"
PIN_BUMPED = "      - uses: actions/setup-python@f3e1a7c9d2b45a60e8d1c4b7a9f20e3d5c6b8a71 # v5.4.0\n"
PINS = PIN + "".join("      - uses: actions/%s@%s # %s\n" % x for x in (
    ("cache", "6849a6489940f00c2f30c0fb92c6274307ccb58a", "v4.1.2"),
    ("upload-artifact", "b4b15b8c7c6ac21ea08fcf65892d2ee8f75cf882", "v4.4.3")))


def workflow(name="gates", perm="", t_build="", t_lint="", pins="", allpass=""):
    """The workflow file as the base has it. Each block keyword is what main's earlier PR adds."""
    return WORKFLOW_YML.format(name=name, perm=perm, t_build=t_build, t_lint=t_lint, pins=pins, allpass=allpass)


def after_51(**edits):
    """The workflow once PR 51 has landed: a unique line, three pin lines, and one line added in two jobs."""
    return workflow(**dict(dict(perm=PERM, t_build=TIMEOUT, t_lint=TIMEOUT, pins=PINS), **edits))


class RenamedFile(unittest.TestCase):
    """Under --no-renames a rename reads as a delete plus an add, so the file it left looks reverted.
    A renamed file must get the verdict the same edits get in place: green for what the rename carries,
    refused for what it drops. Incident: joyous 53 renamed gates.yml to checks.yml, then bumped pins that
    PR 51 had added to gates.yml. The check refused with `hunk reversed`, and nothing was lost.
    PR 51 adds, in separate hunks: PERM (one line), PINS (three lines), and TIMEOUT in two jobs."""
    OLD, NEW = ".github/workflows/gates.yml", ".github/workflows/checks.yml"

    def setUp(self):
        r = self.r = Repo()
        r.put(self.OLD, workflow())
        r.commit("base")
        r.push()

    def land_51(self):
        r = self.r
        r.sh("checkout", "-q", "-b", "pr51")
        r.put(self.OLD, after_51())
        r.commit("add the pins and the limits")
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #51", "pr51")
        r.push()

    def rename(self, text):
        r = self.r
        r.sh("mv", self.OLD, self.NEW)
        r.put(self.NEW, text)
        r.commit("rename gates to checks")

    def paired(self):
        """Status letters git gives the branch against main with renames on: R when it pairs the file, A and D when not."""
        return sorted(line[0] for line in self.r.sh("diff", "-M", "--name-status", "origin/main", "HEAD").splitlines())

    def assertRefused(self, got):
        self.assertTrue(any(("gates.yml" in p or "checks.yml" in p) and "undoing" in p for p in got), got)

    def test_a_pure_rename_of_a_file_main_added_lines_to_is_green(self):
        self.land_51()
        self.r.sh("checkout", "-q", "-b", "ren")
        self.rename(after_51())
        self.assertEqual(self.paired(), ["R"])
        self.assertEqual(self.r.verdict(), [])

    def test_a_rename_with_a_name_edit_and_a_pin_bump_is_green(self):
        """The incident. Control: the same two edits in place are green (next test), so the rename alone decides."""
        self.land_51()
        self.r.sh("checkout", "-q", "-b", "ren")
        self.rename(after_51(name="checks", pins=PINS.replace(PIN, PIN_BUMPED)))
        self.assertEqual(self.paired(), ["R"])
        self.assertEqual(self.r.verdict(), [])

    def test_the_same_name_edit_and_pin_bump_in_place_is_green(self):  # control
        self.land_51()
        self.r.sh("checkout", "-q", "-b", "bump")
        self.r.put(self.OLD, after_51(name="checks", pins=PINS.replace(PIN, PIN_BUMPED)))
        self.r.commit("edit the name and bump a pin")
        self.assertEqual(self.r.verdict(), [])

    def test_a_rename_that_deletes_a_line_main_added_is_refused(self):
        self.land_51()
        self.r.sh("checkout", "-q", "-b", "ren")
        self.rename(after_51(perm=""))
        self.assertEqual(self.paired(), ["R"])
        self.assertRefused(self.r.verdict())

    def test_a_rename_that_drops_one_of_two_identical_added_lines_is_refused(self):
        """Main added the line twice. One copy stays in the new path, and that copy is no move for the one that went."""
        self.land_51()
        self.r.sh("checkout", "-q", "-b", "ren")
        self.rename(after_51(t_lint=""))
        self.assertEqual(self.paired(), ["R"])
        self.assertRefused(self.r.verdict())

    def test_a_rename_git_does_not_pair_that_drops_a_line_main_added_is_refused(self):
        """Under 50 percent alike git reports a delete and an add. The check fails closed: the drop still shows."""
        self.land_51()
        self.r.sh("checkout", "-q", "-b", "ren")
        notes = "".join("  # step %d: a note the old file does not hold, with a long tail of its own %s\n" % (i, "x" * 60) for i in range(30))
        self.rename(after_51(name="checks", perm="").replace("jobs:\n", notes + "jobs:\n"))
        self.assertEqual(self.paired(), ["A", "D"])
        self.assertRefused(self.r.verdict())

    def cut_rename_then_merge_main(self):
        """A branch cut before PR 51 renames the file, then merges main: git carries PR 51's lines to the new path."""
        r = self.r
        r.sh("checkout", "-q", "-b", "ren")
        self.rename(workflow(name="checks"))
        r.sh("checkout", "-q", "main")
        self.land_51()
        r.sh("checkout", "-q", "ren")
        r.sh("merge", "-q", "--no-edit", "origin/main")
        self.assertEqual(r.sh("show", "HEAD:" + self.NEW), after_51(name="checks").strip(), "the merge must carry PR 51 across the rename")

    def test_a_rename_then_a_merge_of_main_is_green(self):
        """The lost-line read: the merge holds every line PR 51 added, under the new name."""
        self.cut_rename_then_merge_main()
        self.assertEqual(self.paired(), ["R"])
        self.assertEqual(self.r.verdict(), [])

    def test_a_rename_then_a_merge_of_main_then_a_pin_bump_is_green(self):
        self.cut_rename_then_merge_main()
        self.r.put(self.NEW, after_51(name="checks", pins=PINS.replace(PIN, PIN_BUMPED)))
        self.r.commit("bump a pin")
        self.assertEqual(self.r.verdict(), [])

    def conflicted_limit(self, renamed, main_renames=False):
        """Main moves the limit 10 to 15, renaming the file first when main_renames; the branch moves it to 20, renamed
        or not; the merge resolves to 30, a third value, at the name the merge keeps."""
        r, limit = self.r, lambda n: workflow(t_build="    timeout-minutes: %d\n" % n)
        r.put(self.OLD, limit(10))
        r.commit("set a limit")
        r.push()
        r.sh("checkout", "-q", "-b", "ren")
        if renamed:
            r.sh("mv", self.OLD, self.NEW)
        r.put(self.NEW if renamed else self.OLD, limit(20))
        r.commit("move the limit to 20")
        r.sh("checkout", "-q", "main")
        if main_renames:
            r.sh("mv", self.OLD, self.NEW)
        r.put(self.NEW if main_renames else self.OLD, limit(15))
        r.commit("move the limit to 15")
        r.push()
        r.sh("checkout", "-q", "ren")
        r.sh("merge", "--no-edit", "origin/main", ok=False)  # both sides moved the line: a conflict
        r.put(self.NEW if renamed or main_renames else self.OLD, limit(30))
        r.sh("add", "-A")
        r.sh("commit", "-q", "--no-edit")

    def test_a_rename_then_a_merge_that_resolves_a_changed_line_to_a_third_value_is_green(self):
        """The lost-line read for a line main changed, not added. In place a third value is a rewrite (the next test)."""
        self.conflicted_limit(renamed=True)
        self.assertEqual(self.paired(), ["R"])
        self.assertEqual(self.r.verdict(), [])

    def test_the_same_merge_with_a_third_value_in_place_is_green(self):  # control
        self.conflicted_limit(renamed=False)
        self.assertEqual(self.r.verdict(), [])

    def test_main_renames_then_a_merge_that_resolves_a_changed_line_to_a_third_value_is_green(self):
        """The mod read for a path main renamed. The base holds the limit only under the old name, so main's edit reads
        across the two names, and the rewrite excuse holds as it does in place (the control above). Read at the new
        name, the base has no such file, the excuse fails, and the merge is refused."""
        self.conflicted_limit(renamed=False, main_renames=True)
        self.assertEqual(self.r.sh("ls-tree", "--name-only", "origin/main", "--", self.OLD), "", "main must rename the file")
        self.assertIn("timeout-minutes: 30", self.r.sh("show", "HEAD:" + self.NEW))
        self.assertEqual(self.r.verdict(), [])


ALLPASS = "      - uses: swlshiv/claude-settings/actions/all-jobs-passed@1cc47f015bdaf073d8cb0f043a988c28d09aa3e1 # main, Oct %d\n"


class PinComment:
    """Steps the pin-comment cases share: the old and new path, the merge of main, and the drop check."""
    OLD, NEW = RenamedFile.OLD, RenamedFile.NEW

    def merge_main(self, resolve=None):
        """Merge main. With resolve, the merge is held, resolve(text) sets the new path, and that is the merge commit."""
        r = self.r
        if resolve is None:
            r.sh("merge", "-q", "--no-edit", "origin/main")
            return
        r.sh("merge", "-q", "--no-commit", "--no-ff", "origin/main")
        with open(os.path.join(r.dir, self.NEW)) as f:
            merged = f.read()
        r.put(self.NEW, resolve(merged))
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main into the rename")

    def assertDropsPinLine(self, got):
        self.assertTrue(any("drops 1 line" in p and "all-jobs-passed" in p for p in got), got)


class RenamedPinComment(PinComment, unittest.TestCase):
    """Main edits one pinned line after the branch cut: only its trailing comment date. The branch renames the file
    and bumps a pin. The merge of main must carry the date to the new path. Git pairs the rename at 90 percent
    similarity in both directions, which can make a merge write the older date (29) where main wrote 30. Cases: a
    merge that carries main's date is green; a merge that drops the line is refused; a merge that writes the older
    date is refused by the line rule. A comment-only change stays a drop, as on main."""

    def setUp(self):
        r = self.r = Repo()
        r.put(self.OLD, workflow(allpass=ALLPASS % 29))
        r.commit("base")
        r.push()
        r.sh("checkout", "-q", "-b", "ren")
        r.sh("mv", self.OLD, self.NEW)
        r.put(self.NEW, workflow(name="checks", pins=PINS.replace(PIN, PIN_BUMPED), allpass=ALLPASS % 29))
        r.commit("rename gates to checks and bump a pin")
        r.sh("checkout", "-q", "main")
        r.put(self.OLD, workflow(allpass=ALLPASS % 30))
        r.commit("main edits the all-jobs-passed date")
        r.push()
        r.sh("checkout", "-q", "ren")

    def test_a_rename_then_a_merge_that_carries_main_s_edited_date_is_green(self):
        self.merge_main()
        self.assertIn((ALLPASS % 30).rstrip("\n"), self.r.sh("show", "HEAD:" + self.NEW))
        self.assertEqual(RenamedFile.paired(self), ["R"])
        self.assertEqual(self.r.verdict(), [])

    def test_a_rename_then_a_merge_that_drops_main_s_edited_line_is_refused(self):
        self.merge_main(resolve=lambda text: text.replace(ALLPASS % 30, ""))
        self.assertNotIn("all-jobs-passed", self.r.sh("show", "HEAD:" + self.NEW))
        self.assertDropsPinLine(self.r.verdict())

    def test_a_rename_then_a_merge_that_writes_the_older_date_is_refused(self):
        """The incident's shape: the same SHA, the older comment date. Refused today by the line rule."""
        self.merge_main(resolve=lambda text: text.replace(ALLPASS % 30, ALLPASS % 29))
        self.assertDropsPinLine(self.r.verdict())


class RenamedOnMain(PinComment, unittest.TestCase):
    """Main renames the file, and the branch edits the pinned line's date on the old name after the cut. The merge
    of main carries that edit to the new path, so it is the branch's own work: green. The check reads main's side of
    the rename, and the base holds the line only under the old name, so the base lookup misses it and the line counts
    as main's and is refused. Twin: main edits the line on the new name and the merge drops that edit: refused."""

    def build(self, main_edits):
        r = self.r = Repo()
        r.put(self.OLD, workflow(allpass=ALLPASS % 29))
        r.commit("base")
        r.push()
        r.sh("checkout", "-q", "-b", "edit")
        branch = workflow(allpass=ALLPASS % 29, pins=PINS.replace(PIN, PIN_BUMPED)) if main_edits else workflow(allpass=ALLPASS % 30)
        r.put(self.OLD, branch)
        r.commit("the branch's own edit on the old name")
        r.sh("checkout", "-q", "main")
        r.sh("mv", self.OLD, self.NEW)
        if main_edits:
            r.put(self.NEW, workflow(allpass=ALLPASS % 30))
        r.commit("rename gates to checks")
        r.push()
        r.sh("checkout", "-q", "edit")

    def test_the_branch_edits_the_old_name_and_a_merge_of_main_that_renamed_it_is_green(self):
        self.build(main_edits=False)
        self.merge_main()
        self.assertIn((ALLPASS % 30).rstrip("\n"), self.r.sh("show", "HEAD:" + self.NEW))
        self.assertEqual(self.r.verdict(), [])

    def test_main_edits_the_line_on_the_new_name_and_a_merge_that_drops_that_edit_is_refused(self):
        self.build(main_edits=True)
        self.merge_main(resolve=lambda text: text.replace(ALLPASS % 30, ""))
        self.assertDropsPinLine(self.r.verdict())


class Unknown(unittest.TestCase):
    def test_no_upstream_is_unknown(self):
        r = Repo()
        r.commit("only", a_txt="x\n")
        with self.assertRaises(C.Unknown):
            C.check(r.dir, "origin/nope", "HEAD")

    def test_shallow_is_unknown(self):
        r = base_repo()
        r.commit("two", other_txt="v2\n")
        r.push()
        sh = os.path.join(r.tmp.name, "shallow")
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + os.path.join(r.tmp.name, "o.git"), sh], check=True, capture_output=True)
        with self.assertRaises(C.Unknown):
            C.check(sh, "origin/main", "HEAD")

    def run_main(self, env_ci, *extra):
        r = Repo()
        r.commit("only", a_txt="x\n")
        old = os.environ.pop("CI", None)
        if env_ci:
            os.environ["CI"] = "1"
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = C.main(["--repo", r.dir, "--upstream", "origin/nope", *extra])
        finally:
            os.environ.pop("CI", None)
            if old is not None:
                os.environ["CI"] = old
        return code, out.getvalue()

    def test_unknown_exit_codes(self):
        # Exit 2 is the repo's unknown code (a read that could not run, never a finding). A ready row reads exit 1 as fail.
        self.assertEqual(self.run_main(False)[0], 0)
        self.assertEqual(self.run_main(True)[0], 2, "CI=1 with an unknown read did not exit 2, the unknown code")
        code, out = self.run_main(False, "--strict")
        self.assertEqual(code, 2, "--strict with an unknown read did not exit 2, the unknown code")
        self.assertIn("UNKNOWN", out)


class History(unittest.TestCase):
    def test_history_finds_a_landed_stale_merge(self):
        r = base_repo()
        r.sh("checkout", "-q", "-b", "stale")
        r.sh("checkout", "-q", "main")
        r.sh("checkout", "-q", "-b", "pr1")
        r.commit("delete Card", app_txt=BODY)
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1")
        r.sh("checkout", "-q", "stale")
        r.commit("wording", other_txt="v2\n")
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "main")
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #2", "stale")
        n, hits = C.history(r.dir, "main", 60)
        self.assertTrue(any("app.txt" in h and "whole file" in h for h in hits), hits)


def history_repo(stale=3):
    """A main with one of each thing the audit sorts: a clean merge (`side`), an allowed drop (`ok.txt`), a reverted commit
    (`rev.txt`) and, newest, `stale` branches that merged main keeping their own side, each dropping the line main added to
    its `f<i>.txt`."""
    r = base_repo()
    r.sh("checkout", "-q", "-b", "side")
    r.commit("side work", side_txt="side\n")
    r.sh("checkout", "-q", "main")
    r.commit("main work", main_txt="main\n")
    r.sh("merge", "-q", "--no-ff", "-m", "clean merge", "side")
    for name in ("ok", "rev"):
        r.commit("add " + name, **{name + "_txt": "%s one\n%s two\n" % (name, name)})
        r.sh("revert", "--no-edit", "HEAD")
        if name == "ok":
            r.sh("commit", "-q", "--amend", "-m", "take ok back\n\nDrops-lines: ok.txt -- not wanted")
    for i in range(stale):
        r.commit("start f%d" % i, **{"f%d_txt" % i: "kept %d\n" % i})
        r.sh("checkout", "-q", "-b", "stale%d" % i)
        r.sh("checkout", "-q", "main")
        r.commit("main adds to f%d" % i, **{"f%d_txt" % i: "kept %d\nadded by main %d\n" % (i, i)})
        r.sh("checkout", "-q", "stale%d" % i)
        r.commit("wording %d" % i, **{"w%d_txt" % i: "w\n"})
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "main")
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge stale%d" % i, "stale%d" % i)
    return r


def audit(r, *extra, script=None, env=None):
    """The --history CLI on repo r, as a user runs it. -> (exit code, stdout bytes, stderr text). CI is unset."""
    env = dict(os.environ if env is None else env)
    env.pop("CI", None)
    got = subprocess.run([sys.executable, script or os.path.join(HERE, "check_silent_undo.py"), "--history", "main", "--repo", r.dir, *extra],
                         capture_output=True, env=env, timeout=300)  # a hang guard, far above the run
    return got.returncode, got.stdout, got.stderr.decode("utf-8", "replace")


# Runs main() with the start method set to spawn, and names the class of each worker process it starts on stderr.
SPAWN_RUNNER = """import multiprocessing, multiprocessing.process, sys
sys.path.insert(0, %r)
import check_silent_undo as C

if __name__ == "__main__":
    multiprocessing.set_start_method("spawn", force=True)
    real = multiprocessing.process.BaseProcess.start

    def start(self):
        sys.stderr.write("worker-class " + type(self).__name__ + "\\n")
        real(self)
    multiprocessing.process.BaseProcess.start = start
    sys.exit(C.main(sys.argv[1:]))
"""

# A `git` first on PATH. It holds the `diff <parent> <merge>` of the merge HOLD until that of the merge RELEASE starts.
# With two workers, the other one reaches RELEASE only after it ended every task before it, so HOLD ends after them.
HOLDING_GIT = """#!%(python)s
import os, subprocess, sys, time
args = sys.argv[1:]
if "diff" in args and args[-1] == %(release)r:
    open(%(flag)r, "w").close()
if "diff" in args and args[-1] == %(hold)r and not os.path.exists(%(held)r):
    end = time.monotonic() + 60  # a hang guard: no verdict reads the time
    while not os.path.exists(%(flag)r) and time.monotonic() < end:
        time.sleep(0.02)
    with open(%(held)r, "a") as f:
        f.write("released\\n" if os.path.exists(%(flag)r) else "timeout\\n")
sys.exit(subprocess.call([%(git)r, *args]))
"""

# A `git` first on PATH. At the `diff <parent> <merge>` of the merge DOOMED it logs its parent, the worker, and kills it.
KILLING_GIT = """#!%(python)s
import os, signal, subprocess, sys
args = sys.argv[1:]
if "diff" in args and args[-1] == %(doomed)r:
    with open(%(log)r, "a") as f:
        f.write("%%d\\n" %% os.getppid())
    os.kill(os.getppid(), signal.SIGKILL)
    sys.exit(1)
sys.exit(subprocess.call([%(git)r, *args]))
"""

# A `git` first on PATH. At the `diff <parent> <merge>` of any of MERGES it logs its parent, the worker, and waits for the
# file `release`, so the worker is in a read for as long as the case needs.
WAITING_GIT = """#!%(python)s
import os, subprocess, sys, time
args = sys.argv[1:]
if "diff" in args and args[-1] in %(merges)r:
    with open(%(log)r, "a") as f:
        f.write("%%d\\n" %% os.getppid())
    end = time.monotonic() + 120  # a hang guard for a case that died: no verdict reads the time
    while not os.path.exists(%(release)r) and time.monotonic() < end:
        time.sleep(0.02)
    sys.exit(1)
sys.exit(subprocess.call([%(git)r, *args]))
"""


def fake_git(script, **slots):
    """Writes `script` as a `git` in a new folder. -> (the folder, an environment with it first on PATH)."""
    bin_dir = tempfile.mkdtemp(dir=RUN)
    slots = {k: os.path.join(bin_dir, v[1]) if isinstance(v, tuple) else v for k, v in slots.items()}
    fake = os.path.join(bin_dir, "git")
    with open(fake, "w", encoding="utf-8") as f:
        f.write(script % dict(slots, python=sys.executable, git=shutil.which("git")))
    os.chmod(fake, 0o755)
    return bin_dir, dict(os.environ, PATH=bin_dir + os.pathsep + os.environ["PATH"])


def in_folder(name):
    """A fake_git slot: the path of `name` in the fake's own folder."""
    return ("in folder", name)


def logged_pids(path):
    """The process ids a fake git logged, one a line. A line still being written is left for the next read."""
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {int(l) for l in f.read().split("\n")[:-1]}


def running(pid):
    """Whether process `pid` still runs. A zombie has ended, and waits only for its parent to read its exit."""
    if not _test_temp.pid_alive(pid):
        return False
    try:
        with open("/proc/%d/stat" % pid, encoding="utf-8", errors="replace") as f:
            return f.read().rpartition(")")[2].split()[0] != "Z"
    except FileNotFoundError:
        return not os.path.isdir("/proc")


def wait_for(done, cap=30):
    """Polls `done()` until it is true, or for `cap` seconds (a hang guard, far above the wait). -> the last answer."""
    end = time.monotonic() + cap
    while not done() and time.monotonic() < end:
        time.sleep(0.02)
    return done()


class HistoryJobs(unittest.TestCase):
    """--history --jobs N: each commit is one task in a worker process, and the user sees what --jobs 1 prints."""

    @classmethod
    def setUpClass(cls):
        cls.r = history_repo()

    def one(self):
        """What --jobs 1 prints on the fixture, after the check that it holds each kind of thing."""
        rc, out, err = audit(self.r, "--jobs", "1")
        self.assertEqual(rc, 0, "--history --jobs 1 did not exit 0: " + err)
        text = out.decode("utf-8")
        self.assertIn("added by main 0", text, "premise: no lost line in the fixture")
        self.assertIn("rev.txt", text, "premise: no reversal in the fixture")
        self.assertNotIn("ok.txt", text, "premise: the allowed drop was reported")
        self.assertNotIn("side.txt", text, "premise: the clean merge was reported")
        return out

    def test_three_jobs_print_the_bytes_that_one_job_prints(self):
        want = self.one()
        rc, out, err = audit(self.r, "--jobs", "3")
        self.assertEqual(rc, 0, "--jobs 3 did not exit 0: " + err)
        self.assertEqual(out, want, "--jobs 3 printed other bytes than --jobs 1")
        self.assertLessEqual(len(err.splitlines()), 1, "under 100 items, stderr holds more than one line: " + err)

    def test_spawned_workers_print_the_bytes_that_one_job_prints(self):
        want = self.one()
        runner = os.path.join(self.r.tmp.name, "spawn_runner.py")
        with open(runner, "w", encoding="utf-8") as f:
            f.write(SPAWN_RUNNER % HERE)
        rc, out, err = audit(self.r, "--jobs", "3", script=runner)
        self.assertEqual(rc, 0, "--jobs 3 under spawn did not exit 0: " + err)
        classes = [l.split()[1] for l in err.splitlines() if l.startswith("worker-class ")]
        self.assertTrue(classes, "--jobs 3 started no worker process: " + err)
        self.assertEqual(set(classes), {"SpawnProcess"}, "a worker did not start by spawn: %r" % classes)
        self.assertEqual(out, want, "spawned workers printed other bytes than --jobs 1")

    @unittest.skipUnless(os.name == "posix", "the fixture is a `git` script on PATH, which Windows does not start")
    def test_the_output_order_holds_when_a_later_commit_ends_first(self):
        want = self.one().decode("utf-8")
        # rev-list order, which the output follows: merges 1 and 3 have a finding, and merge 4 is a task after both
        _, first, _, later, after = self.r.sh("rev-list", "--merges", "main").split()[:5]
        for m in (first, later):
            self.assertIn("merge %s drops" % m[:9], want, "premise: a merge the case orders has no finding")
        bin_dir, env = fake_git(HOLDING_GIT, hold=first, release=after, flag=in_folder("flag"), held=in_folder("held"))
        rc, out, err = audit(self.r, "--jobs", "2", env=env)
        self.assertEqual(rc, 0, "--jobs 2 did not exit 0: " + err)
        with open(os.path.join(bin_dir, "held"), encoding="utf-8") as f:
            self.assertEqual(f.read().split()[0], "released", "the later task did not start while the earlier one was held, so the order was not tested")
        self.assertEqual(out.decode("utf-8"), want, "the output order followed the order the tasks ended in")

    def test_a_commit_no_worker_can_read_is_named_and_is_not_clear(self):
        r = history_repo(stale=1)
        r.sh("checkout", "-q", "-b", "evil")
        r.commit("evil side", e_txt="e\n")
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "--no-commit", "evil")
        r.put("e.txt", "a text only this merge holds\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "evil merge")
        bad = r.sh("rev-parse", "HEAD")
        blob = r.sh("rev-parse", "HEAD:e.txt")
        path = os.path.join(r.dir, ".git", "objects", blob[:2], blob[2:])
        os.chmod(path, 0o644)
        os.remove(path)
        for jobs in ("1", "3"):
            with self.subTest(jobs=jobs):
                rc, out, err = audit(r, "--jobs", jobs, "--strict")
                text = out.decode("utf-8", "replace")
                self.assertIn("UNKNOWN", text, "an unreadable commit printed no UNKNOWN: " + text + err)
                self.assertIn(bad[:9], text, "the UNKNOWN does not name the commit that was not read")
                self.assertNotIn("commit(s) read", text, "a commit was not read, and the audit still printed its total")
                self.assertEqual(rc, 2, "--strict with an unread commit did not exit 2")

    @unittest.skipUnless(os.name == "posix", "the fixture is a `git` script on PATH, which Windows does not start")
    def test_a_worker_that_dies_leaves_the_audit_unknown_with_no_total(self):
        doomed = self.r.sh("rev-list", "--merges", "main").split()[0]
        bin_dir, env = fake_git(KILLING_GIT, doomed=doomed, log=in_folder("killed"))
        rc, out, err = audit(self.r, "--jobs", "3", "--strict", env=env)
        text = out.decode("utf-8", "replace")
        self.assertTrue(logged_pids(os.path.join(bin_dir, "killed")), "premise: no worker read the merge, so none was killed: " + err)
        self.assertNotIn("commit(s) read", text, "a worker died, and the audit still printed its total")
        self.assertRegex(text, r"UNKNOWN: commit [0-9a-f]{9} was not read", "a dead worker printed no UNKNOWN that names a commit: " + text + err)
        self.assertEqual(rc, 2, "--strict with a dead worker did not exit 2: " + err)

    @unittest.skipUnless(os.name == "posix", "Windows has no SIGTERM to deliver (terminate() is TerminateProcess) and does not start the `git` script on PATH")
    def test_sigterm_to_the_audit_alone_leaves_no_worker(self):
        merges = self.r.sh("rev-list", "--merges", "main").split()
        bin_dir, env = fake_git(WAITING_GIT, merges=merges, log=in_folder("workers"), release=in_folder("release"))
        env.pop("CI", None)
        log, said = os.path.join(bin_dir, "workers"), os.path.join(bin_dir, "said")
        with open(said, "wb") as f:  # a file, not a pipe: a worker left alive would hold a pipe open
            proc = subprocess.Popen([sys.executable, os.path.join(HERE, "check_silent_undo.py"), "--history", "main", "--repo",
                                     self.r.dir, "--jobs", "2"], stdout=f, stderr=f, env=env)

        def end_all():
            open(os.path.join(bin_dir, "release"), "w").close()
            for pid in logged_pids(log):
                if running(pid):
                    os.kill(pid, signal.SIGKILL)
            proc.kill()
            proc.wait()
        self.addCleanup(end_all)
        wait_for(lambda: len(logged_pids(log)) == 2 or proc.poll() is not None)
        workers = logged_pids(log)
        with open(said, encoding="utf-8", errors="replace") as f:
            self.assertEqual((len(workers), proc.poll()), (2, None), "premise: two workers are not waiting in git: " + f.read())
        self.assertNotIn(proc.pid, workers, "premise: the audit's own process made the read")
        proc.terminate()
        self.assertTrue(wait_for(lambda: proc.poll() is not None), "SIGTERM did not end the audit")
        wait_for(lambda: not any(map(running, workers)))
        self.assertEqual([p for p in workers if running(p)], [], "workers still run after SIGTERM ended the audit")

    def starts(self, *extra, processors=3):
        """How many processes main() starts on the fixture through multiprocessing, on a machine that lets this process use
        `processors` of its 8. git children are not counted."""
        made, real = [], multiprocessing.process.BaseProcess.start

        def start(proc):
            made.append(proc)
            real(proc)
        out = io.StringIO()
        with unittest.mock.patch.object(multiprocessing.process.BaseProcess, "start", start), \
                unittest.mock.patch.object(os, "sched_getaffinity", lambda pid: set(range(processors)), create=True), \
                unittest.mock.patch.object(os, "cpu_count", lambda: 8), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                rc = C.main(["--history", "main", "--repo", self.r.dir, *extra])
            except SystemExit as e:
                self.fail("main(--history %s) exited %s" % (" ".join(extra), e.code))
        self.assertEqual(rc, 0, out.getvalue())
        return len(made)

    def test_one_job_starts_no_process(self):
        self.assertGreater(self.starts("--jobs", "3"), 0, "control: --jobs 3 started no process, so this count sees none")
        self.assertEqual(self.starts("--jobs", "1"), 0, "--jobs 1 started a process")

    @unittest.skipUnless(hasattr(os, "sched_getaffinity"), "this platform counts its processors with os.cpu_count")
    def test_the_default_job_count_is_the_processors_this_process_may_use(self):
        self.assertEqual(self.starts(processors=1), 0, "with 1 usable processor of 8, the default started a process")
        self.assertEqual(self.starts(processors=3), 3, "with 3 usable processors of 8, the default did not start 3 workers")


class RatioLimits(unittest.TestCase):
    """rewritten() asks whether a new line reads at least 0.9 (0.8 for a line both sides changed) like the lost line. The
    lines are one word each, so ratio() alone decides: 2 * matched / 40."""
    LINE = "abcdefghijklmnopqrst"

    def reads_as_rewrite(self, line, new, modified):
        return C.rewritten(line, [((line,), (new,))], modified=modified)

    def test_each_limit_keeps_its_verdict_on_both_sides(self):
        for changed_chars, modified, want in ((2, False, True), (3, False, False), (4, True, True), (5, True, False)):
            new = self.LINE[:-changed_chars] + "UVWXYZ"[:changed_chars]
            with self.subTest(ratio=1 - changed_chars / 20, modified=modified):
                self.assertIs(self.reads_as_rewrite(self.LINE, new, modified), want)
        self.assertIs(self.reads_as_rewrite(self.LINE, self.LINE[::-1], True), False,
                      "the same letters in another order read as a rewrite: an upper bound of ratio() was used as ratio()")

    def ratio_calls(self, *pairs):
        """(verdicts, calls of SequenceMatcher.ratio) for rewritten() over `pairs` of (line, new, modified)."""
        calls, real = [], difflib.SequenceMatcher.ratio

        def ratio(matcher):
            calls.append(1)
            return real(matcher)
        with unittest.mock.patch.object(difflib.SequenceMatcher, "ratio", ratio):
            got = [self.reads_as_rewrite(*p) for p in pairs]
        return got, len(calls)

    def test_a_pair_that_quick_ratio_rules_out_never_reaches_ratio(self):
        # lines no other case holds: a kept comparison would hide the call
        got, calls = self.ratio_calls(("ghijklmnopqrstuvwxyz", "ghijklmnopqrstuvwxAB", False))
        self.assertEqual((got, calls > 0), ([True], True), "control: a pair over the limit did not call ratio()")
        for modified in (False, True):
            with self.subTest(modified=modified):
                got, calls = self.ratio_calls(("cdefghijklmnopqrstuv", "ABCDEFGHIJKLMNOPQRST", modified))
                self.assertEqual(got, [False])
                self.assertEqual(calls, 0, "quick_ratio() is under the limit, and ratio() was still called")

    def test_the_same_pair_is_compared_once_and_each_limit_keeps_its_own_verdict(self):
        line, new = "mnopqrstuvwxyzabcdef", "mnopqrstuvwxyzabcGHI"  # ratio 0.85: over 0.8, under 0.9
        got, calls = self.ratio_calls((line, new, True), (line, new, True))
        self.assertEqual(got, [True, True])
        self.assertEqual(calls, 1, "one pair at one limit was compared more than once in this process")
        self.assertEqual(self.ratio_calls((line, new, False))[0], [False], "the verdict at 0.8 was reused at 0.9")


class MergeTool(unittest.TestCase):
    def test_merge_tool_refuses_a_stale_branch(self):
        import merge
        r = base_repo()
        r.sh("checkout", "-q", "-b", "stale")
        r.sh("checkout", "-q", "main")
        r.sh("checkout", "-q", "-b", "pr1")
        r.commit("delete Card", app_txt=BODY)
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1")
        r.push()
        r.sh("checkout", "-q", "stale")
        r.commit("wording", other_txt="v2\n")
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "main")
        with self.assertRaises(merge.Stop) as cm:
            merge.undo_check(r.dir, "origin/main")
        self.assertIn("app.txt", str(cm.exception))
        r.sh("checkout", "-q", "main")
        merge.undo_check(r.dir, "origin/main")  # a branch at main: green, no raise


def undo_outcome(wt):
    """(class name, message) of what merge.undo_check says about wt's HEAD against origin/main; ("clean", "") when it returns."""
    import merge
    try:
        merge.undo_check(wt, "origin/main")
    except merge.Stop as e:
        return type(e).__name__, str(e)
    return "clean", ""


def undo_outcome_and_fetches(wt):
    """(class name, message, steps): undo_outcome(wt), and the step of each fetch that deepen_shallow ran on wt, in order."""
    import merge
    steps, real = [], merge.git_fetch_retry_lock

    def record(root, *args):
        steps.append(args[0])  # deepen_shallow calls git_fetch_retry_lock(wt, step, *refs)
        return real(root, *args)
    with unittest.mock.patch.object(merge, "git_fetch_retry_lock", record):
        kind, msg = undo_outcome(wt)
    return kind, msg, steps


def add_empty_commits(r, branch, n):
    """`n` empty commits on `branch`, the first cut from main's tip. One fast-import stream writes them all: a 600-commit
    history costs one git start."""
    if not n:
        return
    stream = []
    for i in range(n):
        msg = "filler %d\n" % i
        stream.append("commit refs/heads/%s\ncommitter t <t@t> 1700000000 +0000\ndata %d\n%s" % (branch, len(msg), msg))
        if i == 0:
            stream.append("from refs/heads/main\n")
    subprocess.run(["git", "fast-import", "--quiet"], input="".join(stream).encode(), cwd=r.dir, check=True, capture_output=True)


def landed_pr_repo(revert=True, fillers=0):
    """PR 1 has landed on main, and branch `lane` is cut from main after that. With `revert`, lane reverts the merge, which puts
    Card back: a silent undo of main's work. Without it, lane only edits other.txt. lane is pushed; the checkout is on lane.
    With `fillers`, lane first takes that many empty commits, so the revert sits `fillers` + 2 commits past the merge."""
    r = base_repo()
    land_pr_on_main(r)
    merged = r.sh("rev-parse", "main")
    r.sh("branch", "lane")
    add_empty_commits(r, "lane", fillers)
    r.sh("checkout", "-q", "lane")
    r.commit("tidy other", other_txt="other v2\n")
    if revert:
        r.sh("revert", "--no-edit", "-m", "1", merged)
    r.sh("push", "-q", "origin", "lane")
    return r


class ShallowDeepen(unittest.TestCase):
    """On a shallow clone the merge tool's gate deepens the history and reads the branch, where it read unknown. A deepen that
    fails stays unknown and refuses. Each control reads the same fixture whole, so a red case fails on the shallow read, not on
    its fixture."""

    def assert_shallow_clone(self, r, sh, branch):
        """Premise: the clone is shallow, holds origin/main, and its HEAD is origin's `branch` tip."""
        self.assertEqual(r.sh("rev-parse", "--is-shallow-repository", cwd=sh), "true", "premise: the clone is not shallow")
        self.assertTrue(r.sh("rev-parse", "--verify", "-q", "origin/main", cwd=sh, ok=False), "premise: the clone has no origin/main")
        self.assertEqual(r.sh("rev-parse", "HEAD", cwd=sh), r.sh("rev-parse", "origin/" + branch, cwd=sh),
                         "premise: HEAD is not origin/%s" % branch)

    def failed_deepen_clone(self, how):
        """A shallow clone of the landed-PR fixture whose deepen fetch fails and so stays shallow. `remote_gone` removes origin;
        `no_remote` points the clone at a path that is not there."""
        r = landed_pr_repo(revert=True)
        sh = r.shallow_clone("lane")
        self.assert_shallow_clone(r, sh, "lane")
        if how == "remote_gone":
            _test_temp.rmtree_quiet(r.origin)  # swallows its errors, so the premise below checks the remote is gone
            self.assertFalse(os.path.exists(r.origin), "premise: the fixture remote survived its removal, so the deepen would not fail")
        else:
            r.sh("remote", "set-url", "origin", "file://" + os.path.join(r.tmp.name, "absent.git"), cwd=sh)
        return sh

    def test_a_shallow_clone_is_deepened_and_its_silent_undo_is_found(self):
        r = landed_pr_repo(revert=True)
        sh = r.shallow_clone("lane")
        self.assert_shallow_clone(r, sh, "lane")
        kind, msg = undo_outcome(sh)
        self.assertEqual(kind, "Dropped", "the shallow clone's silent undo is not found; the read is %s: %s" % (kind, msg))
        self.assertIn("app.txt", msg, "the refusal does not name the reverted file: %s" % msg)

    def test_a_shallow_clone_with_no_undo_reads_clean_after_the_deepen(self):
        r = landed_pr_repo(revert=False)
        sh = r.shallow_clone("lane")
        self.assert_shallow_clone(r, sh, "lane")
        kind, msg = undo_outcome(sh)
        self.assertEqual(kind, "clean", "a shallow clone with no undo is not read clean; the read is %s: %s" % (kind, msg))

    def test_a_failed_deepen_stays_unknown_and_refuses(self):
        for how in ("remote_gone", "no_remote"):
            with self.subTest(how=how):
                kind, msg = undo_outcome(self.failed_deepen_clone(how))
                self.assertEqual(kind, "Unread", "a failed deepen is not refused as Unread; the read is %s: %s" % (kind, msg))

    def test_an_unreadable_history_refuses_as_unread(self):
        import merge
        for how, repo, base in (("remote_gone", self.failed_deepen_clone("remote_gone"), "origin/main"),
                                ("no_remote", self.failed_deepen_clone("no_remote"), "origin/main"),
                                ("whole clone, missing base", landed_pr_repo(revert=True), "origin/nope")):
            with self.subTest(how=how):
                try:
                    merge.undo_check(getattr(repo, "dir", repo), base)
                except merge.Stop as e:
                    self.assertIsInstance(e, merge.Unread, "not refused as Unread, so a flag may lift it: %s: %s" % (type(e).__name__, e))
                else:
                    self.fail("an unreadable history was not refused")

    def test_control_full_clone_reads_both_fixtures(self):
        for revert, want in ((True, "Dropped"), (False, "clean")):
            with self.subTest(revert=revert):
                r = landed_pr_repo(revert)
                kind, msg = undo_outcome(r.dir)
                self.assertEqual(kind, want, "the whole clone reads the fixture as %s, not %s: %s" % (kind, want, msg))
                if revert:
                    self.assertIn("app.txt", msg, "the whole clone's refusal does not name app.txt: %s" % msg)

    def test_control_unshallowed_clone_refuses_the_same_undo(self):
        r = landed_pr_repo(revert=True)
        sh = r.shallow_clone("lane")
        self.assert_shallow_clone(r, sh, "lane")
        r.sh("fetch", "-q", "--unshallow", "origin", cwd=sh)
        kind, msg = undo_outcome(sh)
        self.assertEqual(kind, "Dropped", "the clone once unshallowed does not read the undo; the read is %s: %s" % (kind, msg))
        self.assertIn("app.txt", msg, "the unshallowed clone's refusal does not name app.txt: %s" % msg)

    def test_a_revert_past_the_first_deepen_step_is_read_after_the_second(self):
        """The revert sits 62 commits past the merge: past --deepen=50, short of the whole history. The second step (--deepen=500)
        must run and reach the merge. The clone must not need --unshallow for it."""
        r = landed_pr_repo(revert=True, fillers=60)
        span = int(r.sh("rev-list", "--count", "main..lane"))
        self.assertTrue(50 < span <= 550, "premise: the revert is %d commits past the merge, not past the first step and within both" % span)
        sh = r.shallow_clone("lane")
        self.assert_shallow_clone(r, sh, "lane")
        kind, msg, steps = undo_outcome_and_fetches(sh)
        deepen = [s for s in steps if s.startswith("--deepen=")]
        self.assertGreaterEqual(len(deepen), 2, "the second deepen step did not run; the fetches were %s" % steps)
        self.assertNotIn("--unshallow", steps, "the clone needed --unshallow; the second deepen step did not reach the merge: %s" % steps)
        self.assertEqual(kind, "Dropped", "the clone past the first step does not read the undo; the read is %s: %s" % (kind, msg))
        self.assertIn("app.txt", msg, "the refusal does not name the reverted file: %s" % msg)
        control = undo_outcome(r.dir)[0]
        self.assertEqual(control, "Dropped", "control: the whole clone of the same fixture does not read the undo; it reads %s" % control)

    def test_a_revert_past_both_deepen_steps_is_read_after_unshallow(self):
        """The revert sits 602 commits past the merge, past --deepen=50 and --deepen=500 together, so only --unshallow reaches it."""
        r = landed_pr_repo(revert=True, fillers=600)
        span = int(r.sh("rev-list", "--count", "main..lane"))
        self.assertGreater(span, 550, "premise: the revert is %d commits past the merge, not past both deepen steps" % span)
        sh = r.shallow_clone("lane")
        self.assert_shallow_clone(r, sh, "lane")
        kind, msg, steps = undo_outcome_and_fetches(sh)
        self.assertIn("--unshallow", steps, "the --unshallow step did not run; the fetches were %s" % steps)
        self.assertEqual(kind, "Dropped", "the clone once unshallowed does not read the undo; the read is %s: %s" % (kind, msg))
        self.assertIn("app.txt", msg, "the refusal does not name the reverted file: %s" % msg)
        control = undo_outcome(r.dir)[0]
        self.assertEqual(control, "Dropped", "control: the whole clone of the same fixture does not read the undo; it reads %s" % control)


class OctopusUndoCheck(MainLineDrop, unittest.TestCase):
    """The merge tool's gate passes a clean octopus merge with no reason flag. The flag's text lists an octopus merge among the
    causes of an unread history. The check reads a clean octopus pairwise (lint/check_silent_undo.py, lost_lines), so it is not unknown."""

    def test_a_clean_octopus_merge_passes_the_undo_check_with_no_flag(self):
        for carrier in ("feat", "side-a", "side-b"):
            with self.subTest(carrier=carrier):
                head, _ = self.octopus_of(carrier, ("side-a", "side-b"))
                self.assertEqual(self.parent_count(head), 3, "premise: the head is an octopus merge of three parents")
                kind, msg = undo_outcome(self.r.dir)
                self.assertEqual(kind, "clean", "a clean octopus merge with %s holding the line stops at the gate: %s: %s" % (carrier, kind, msg))


# ------------------------------------------------------ scan cost and NUL lines


def scanner_lines(tag):
    """20 lines of source-like text: comment openers inside strings, a lone apostrophe, a template
    literal over three lines, a pipe, an unbalanced paren. A combined pattern must escape all of them."""
    out = []
    for i in range(4):
        out += ['%s%da = "/* opener %d"' % (tag, i, i), '%s%db = "// slash %d" # hash %d' % (tag, i, i, i),
                "<p>Don't %s%d</p>" % (tag, i), "%s%dc = a | (b %d" % (tag, i, i)]
    return out + ["%s = `template open" % tag, "%s middle" % tag, "%s close`" % tag, "%s plain 20" % tag]


def drop_merge(lines, own=False):
    """A merge commit that drops `lines` from app.txt. own=False: main added them, so upstream holds
    them. own=True: the branch added them itself and main did not. -> (repo, merge sha)."""
    body = BODY + "function Card() {}\n" + "".join(l + "\n" for l in lines)
    r = base_repo()
    r.sh("checkout", "-q", "-b", "feat")
    if own:
        r.commit("feat adds lines", app_txt=body)
        r.sh("checkout", "-q", "main")
        r.commit("main moves", other_txt="other v2\n")
    else:
        r.commit("feat", other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main adds lines", app_txt=body)
    r.push()
    r.sh("checkout", "-q", "feat")
    r.sh("merge", "--no-commit", "--no-ff", "main")
    r.put("app.txt", BODY + "function Card() {}\n")
    r.sh("add", "-A")
    r.sh("commit", "-q", "-m", "Merge main, drop the lines")
    return r, r.sh("rev-parse", "HEAD")


def git_calls(fn):
    """Run fn with the git helper wrapped. -> (fn's result, [argv tuple of each git call])."""
    calls, real = [], C.git

    def counting(cwd, *a, **kwargs):
        calls.append(a)
        return real(cwd, *a, **kwargs)
    with unittest.mock.patch.object(C, "git", counting):
        return fn(), calls


def probes(calls):
    """The calls that find a line's adding commit: a pickaxe, or an ancestry test."""
    return [a for a in calls if (a[0] == "log" and any(x.startswith("-G") for x in a)) or (a[0] == "merge-base" and "--is-ancestor" in a)]


class CallBound(unittest.TestCase):
    """The check reads every lost line of a file in one `git log -p`, never one `git log -G` per line. A merge
    that drops 20 lines of one file must cost a fixed number of git calls, not one per line."""

    def lost(self, lines, own=False):
        r, m = drop_merge(lines, own)
        found, calls = git_calls(lambda: C.lost_lines(r.dir, m, ("origin/main",)))
        return r, found, calls

    def test_main_carried_lines_cost_the_same_at_20_as_at_5(self):
        _, found20, c20 = self.lost(scanner_lines("m"))
        _, found5, c5 = self.lost(scanner_lines("m")[:5])
        self.assertEqual([len(x[2]) for x in found20], [20])
        self.assertEqual([len(x[2]) for x in found5], [5])
        self.assertLessEqual(len(c20) - len(c5), 3, "git calls: N=5 %d, N=20 %d, probes at N=20 %d" % (len(c5), len(c20), len(probes(c20))))
        # An absolute bound too: a constant overhead of four probes passes the difference above.
        self.assertLessEqual(len(probes(c20)), 3, "probes at N=20: %d of %d git calls" % (len(probes(c20)), len(c20)))

    def test_own_lines_cost_the_same_at_20_as_at_5(self):
        _, found20, c20 = self.lost(scanner_lines("o"), own=True)
        _, found5, c5 = self.lost(scanner_lines("o")[:5], own=True)
        self.assertEqual(found20, [])
        self.assertEqual(found5, [])
        self.assertLessEqual(len(c20) - len(c5), 3, "git calls: N=5 %d, N=20 %d, probes at N=20 %d" % (len(c5), len(c20), len(probes(c20))))
        self.assertLessEqual(len(probes(c20)), 3, "probes at N=20: %d of %d git calls" % (len(probes(c20)), len(c20)))


class Scanner(unittest.TestCase):
    """Source-like lines are matched as plain text. Main-carried ones are all flagged; the branch's own are none."""

    def test_all_twenty_main_carried_lines_are_flagged(self):
        r, _ = drop_merge(scanner_lines("m"))
        text = "\n".join(r.verdict())
        for line in scanner_lines("m"):
            self.assertIn(" ".join(line.split()), text)

    def test_none_of_the_twenty_own_lines_is_flagged(self):
        r, _ = drop_merge(scanner_lines("o"), own=True)
        self.assertEqual(r.verdict(), [])


# ------------------------------------------------ own lines past position 25


OWN30 = ["own line %02d" % i for i in range(1, 31)]  # more than 25: a per-file cap of 25 would leave own lines unread
MAIN30 = ["main line %02d" % i for i in range(1, 31)]
TAIL = ["main tail %d" % i for i in range(1, 4)]  # lost after the 30 own lines, so past position 25 of the lost list


def dropped_from_parent(r, m, n, lines):
    """True when merge m's n-th parent holds `lines` in app.txt and m holds none of them."""
    held = r.sh("show", "%s^%d:app.txt" % (m, n)).split("\n")
    merged = r.sh("show", "%s:app.txt" % m).split("\n")
    return all(l in held for l in lines) and not any(l in merged for l in lines)


def mixed_merge():
    """A merge that drops 30 own lines and 3 main lines of one file from its first parent, feat. feat adds the
    own lines above `function Card`, then merges main, which adds TAIL below it. `other` branches from the base
    and holds neither kind, so the merge base has none of them. -> (repo, merge sha)."""
    card = "function Card() {}\n"
    r = base_repo()
    base = r.sh("rev-parse", "HEAD")
    r.sh("checkout", "-q", "-b", "feat")
    r.commit("feat adds own lines", app_txt=BODY + "".join(l + "\n" for l in OWN30) + card)
    r.sh("checkout", "-q", "main")
    r.commit("main adds the tail", app_txt=BODY + card + "".join(l + "\n" for l in TAIL))
    r.push()
    r.sh("checkout", "-q", "feat")
    r.sh("merge", "-q", "--no-edit", "--no-ff", "main")
    r.sh("checkout", "-q", "-b", "other", base)
    r.commit("other", other_txt="other v2\n")
    r.sh("checkout", "-q", "feat")
    r.sh("merge", "-q", "--no-commit", "--no-ff", "other")
    r.put("app.txt", BODY + card)
    r.sh("add", "-A")
    r.sh("commit", "-q", "-m", "Merge other, drop the lines")
    return r, r.sh("rev-parse", "HEAD")


class OwnLineCap(unittest.TestCase):
    """branch_only_lines reads every lost line of one file as the branch's own or not, never a capped prefix.
    A merge that drops more than 25 own lines of one file must not read as undone main work."""

    def test_a_merge_that_drops_thirty_own_lines_of_one_file_reads_clean(self):
        r, m = drop_merge(OWN30, own=True)
        self.assertTrue(dropped_from_parent(r, m, 1, OWN30), "premise: the merge drops the 30 own lines from its first parent")
        self.assertEqual(C.lost_lines(r.dir, m, ("origin/main",)), [], "own lines past position 25 read as lost")
        self.assertEqual(r.verdict(), [], "own lines past position 25 read as lost")

    def test_thirty_main_carried_lines_a_merge_drops_are_all_flagged(self):
        r, m = drop_merge(MAIN30, own=False)
        self.assertTrue(dropped_from_parent(r, m, 2, MAIN30), "premise: the merge drops the 30 main lines from its second parent")
        flagged = [l for _, _, lines in C.lost_lines(r.dir, m, ("origin/main",)) for l in lines]
        self.assertEqual(sorted(flagged), sorted(MAIN30), "main-carried lines past position 25 are not all flagged")
        text = "\n".join(r.verdict())
        for line in MAIN30:
            self.assertIn(line, text, "main-carried line missing from the verdict")

    def test_own_lines_past_the_cap_are_not_flagged_beside_main_lines_past_it(self):
        r, m = mixed_merge()
        self.assertGreater(len(OWN30), 25, "premise: the 30 own lines are more than the old 25-line cap")
        before = r.sh("show", "%s^1:app.txt" % m).split("\n")
        self.assertEqual([l for l in before if l in OWN30 or l in TAIL], OWN30 + TAIL, "premise: the first parent lists the own lines, then the 3 main lines")
        self.assertTrue(dropped_from_parent(r, m, 1, OWN30 + TAIL), "premise: the merge drops all 33 lines from its first parent")
        flagged = [l for _, _, lines in C.lost_lines(r.dir, m, ("origin/main",)) for l in lines]
        self.assertEqual([l for l in flagged if l in OWN30], [], "own lines past position 25 reported as lost, beside the main lines")
        self.assertEqual(sorted(flagged), sorted(TAIL), "the flagged lines are not exactly the 3 main lines past position 25")
        text = "\n".join(r.verdict())
        self.assertEqual([l for l in OWN30 if l in text], [], "the verdict names own lines past position 25")

    def test_thirty_own_lines_cost_the_same_git_calls_as_five(self):
        r30, m30 = drop_merge(OWN30, own=True)
        _, c30 = git_calls(lambda: C.lost_lines(r30.dir, m30, ("origin/main",)))
        r5, m5 = drop_merge(OWN30[:5], own=True)
        _, c5 = git_calls(lambda: C.lost_lines(r5.dir, m5, ("origin/main",)))
        self.assertLessEqual(len(c30) - len(c5), 3, "git calls: N=5 %d, N=30 %d, probes at N=30 %d" % (len(c5), len(c30), len(probes(c30))))
        self.assertLessEqual(len(probes(c30)), 3, "probes at N=30: %d of %d git calls" % (len(probes(c30)), len(c30)))


OWN1000 = ["own line %04d" % i for i in range(1, 1001)]  # far past any per-file cap of a realistic size
SUB_NOTE = "own note: main tail 30"  # a branch-own line that holds "main tail 30" as a substring
TAIL30 = ["main tail %02d" % i for i in range(1, 31)]


def note_merge(kept):
    """feat (the older commit) adds OWN30 and SUB_NOTE above `function Card`. main (the later commit) adds TAIL30
    below it. feat merges main, then `other` (from the base, holding neither) is merged in, and the result keeps
    the own lines and TAIL30[:kept], dropping SUB_NOTE and the rest of the tail. -> (repo, merge sha)."""
    card = "function Card() {}\n"
    r = base_repo()
    base = r.sh("rev-parse", "HEAD")
    r.sh("checkout", "-q", "-b", "feat")
    r.commit("feat adds own lines and a note", date="2025-12-01T10:00:00", app_txt=BODY + "".join(l + "\n" for l in OWN30 + [SUB_NOTE]) + card)
    r.sh("checkout", "-q", "main")
    r.commit("main adds the tail", date="2025-12-02T10:00:00", app_txt=BODY + card + "".join(l + "\n" for l in TAIL30))
    r.push()
    r.sh("checkout", "-q", "feat")
    r.sh("merge", "-q", "--no-edit", "--no-ff", "main")
    r.sh("checkout", "-q", "-b", "other", base)
    r.commit("other", other_txt="other v2\n")
    r.sh("checkout", "-q", "feat")
    r.sh("merge", "-q", "--no-commit", "--no-ff", "other")
    r.put("app.txt", BODY + "".join(l + "\n" for l in OWN30) + card + "".join(l + "\n" for l in TAIL30[:kept]))
    r.sh("add", "-A")
    r.sh("commit", "-q", "-m", "Merge other, drop the note and the tail")
    return r, r.sh("rev-parse", "HEAD")


class OwnLineScale(unittest.TestCase):
    """A per-file cap of any realistic size is far below 1000 lines. A merge that drops 1000 own lines of one
    file reads clean, so a cap of any size goes red here."""

    def test_a_merge_that_drops_a_thousand_own_lines_of_one_file_reads_clean(self):
        r, m = drop_merge(OWN1000, own=True)
        self.assertTrue(dropped_from_parent(r, m, 1, OWN1000), "premise: the merge drops the 1000 own lines from its first parent")
        self.assertEqual(C.lost_lines(r.dir, m, ("origin/main",)), [], "own lines read as lost in a merge that drops 1000 of them")
        self.assertEqual(r.verdict(), [], "the verdict flags own lines in a merge that drops 1000 of them")


class OwnLineSubstring(unittest.TestCase):
    """branch_only_lines finds a lost line's adding commit with `line in text`, a substring test over the changed
    lines of each commit. A branch-own line that holds a main line as a substring is then taken for that main
    line's adder, so the main line reads as own. The match must be whole lines."""

    def test_a_main_line_an_own_line_holds_as_a_substring_is_flagged(self):
        r, m = note_merge(29)
        self.assertTrue(dropped_from_parent(r, m, 1, [SUB_NOTE, TAIL30[29]]), "premise: the merge drops the note and main tail 30 from its first parent")
        flagged = [l for _, _, lines in C.lost_lines(r.dir, m, ("origin/main",)) for l in lines]
        self.assertEqual(sorted(flagged), [TAIL30[29]], "main tail 30 reads as own: the own note holds its text as a substring")
        self.assertTrue(r.verdict(), "the verdict reads clean though main tail 30 was dropped")

    def test_five_main_lines_dropped_beside_the_note_are_all_flagged(self):
        r, m = note_merge(25)
        dropped = TAIL30[25:]  # main tail 26 to 30
        self.assertTrue(dropped_from_parent(r, m, 1, [SUB_NOTE] + dropped), "premise: the merge drops the note and main tail 26 to 30 from its first parent")
        flagged = [l for _, _, lines in C.lost_lines(r.dir, m, ("origin/main",)) for l in lines]
        self.assertEqual(sorted(flagged), sorted(dropped), "a dropped main line reads as own: the own note holds its text as a substring")


class NulLine(unittest.TestCase):
    """A UTF-16 file puts a NUL byte in every line. The line main added and the merge dropped is a FAIL, not a crash.
    A failed read counts the line: branch_only_lines returns set() on Unknown, so the line is never clear."""

    def test_a_utf16_line_main_added_and_the_merge_dropped_is_a_fail(self):
        r = base_repo()
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat", other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        with open(os.path.join(r.dir, "wide.txt"), "wb") as f:
            f.write("main note\n".encode("utf-16"))
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "main adds a UTF-16 note")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.sh("rm", "-q", "-f", "wide.txt")
        r.sh("commit", "-q", "-m", "Merge main, drop the note")
        got = r.verdict()
        self.assertTrue(any("wide.txt" in p for p in got), got)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = C.main(["--repo", r.dir, "--upstream", "origin/main"])
        self.assertEqual(code, 1, out.getvalue())
        self.assertIn("FAIL", out.getvalue())
        # A failed read counts the line, so it is never clear.
        self.assertFalse(C.branch_only(r.dir, "HEAD", ["nosuchrev"], "wide.txt", "x", ["HEAD"]))


class OwnContentLines(unittest.TestCase):
    """A line whose content starts `++` or `--` shows in a diff as `+++` or `---`. branch_only_lines drops
    those by prefix, so the branch's own line never finds its adding commit and counts as lost (false FAIL).
    The old per-line `git log -G` read them as content."""

    def test_branch_own_plus_plus_and_dash_dash_lines_dropped_by_the_merge_are_green(self):
        r = base_repo()
        r.sh("checkout", "-q", "-b", "feat")
        r.commit("feat adds a ++ line and a -- note", app_txt=BODY + "function Card() {}\n++i;\n-- note\n")
        r.commit("feat rewords the note", app_txt=BODY + "function Card() {}\n++i;\n-- note v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main moves", other_txt="other v2\n")
        r.push()
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.put("app.txt", BODY + "function Card() {}\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main, drop my lines")
        self.assertEqual(r.verdict(), [])


class BlobReads(unittest.TestCase):
    """Blobs reads `rev:path` through one cat-file process. The header must read the path as one field
    (a path may hold a space), a missing path reads as "" (lost_in_parent reads a deleted file this way),
    and an EOF header means the history cannot be read: Unknown, never an empty blob."""

    def test_a_path_with_a_space_reads_its_text_and_a_missing_one_reads_empty(self):
        r = base_repo()
        r.put("lint/with space.txt", "spaced text\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "spaced path")
        b = C.Blobs(r.dir)
        try:
            self.assertEqual(b.get("HEAD", "lint/with space.txt").split(), ["spaced", "text"])
            # A missing path reads as empty: the "missing" reply, a different branch.
            self.assertEqual(b.get("HEAD", "lint/no such.py"), "")
        finally:
            b.close()

    def test_an_eof_header_is_unknown_not_an_empty_blob(self):
        class Dead:
            def __init__(self, *a, **k):
                self.stdin, self.stdout = io.BytesIO(), io.BytesIO(b"")

            def wait(self, *a, **k):
                return 0
        r = base_repo()
        with unittest.mock.patch.object(C.subprocess, "Popen", Dead):
            b = C.Blobs(r.dir)
        with self.assertRaises(C.Unknown):
            b.get("HEAD", "app.txt")


class RawBytes(unittest.TestCase):
    """Control bytes and carriage returns are data. A changed line that holds \\x01 is still one line:
    the log parse splits on \\x01, so the line and its adding commit must survive it. A path that ends in
    \\r must not be read as the path without the \\r: the cat-file line protocol drops that CR."""

    def test_a_branch_line_with_a_control_byte_keeps_its_text_and_its_adder(self):
        r = base_repo()
        r.sh("checkout", "-q", "-b", "feat")
        adder = r.commit("feat adds a control byte", app_txt=BODY + "function Card() {}\nctl\x01char\n")
        base = r.sh("merge-base", "origin/main", "feat")
        got, calls = git_calls(lambda: C.branch_only_lines(r.dir, adder, [base], "app.txt", ["ctl\x01char"], ["origin/main"]))
        self.assertEqual(got, {"ctl\x01char"})
        self.assertEqual([a[2] for a in calls if a[0] == "merge-base" and "--is-ancestor" in a], [adder])

    def test_a_path_ending_in_cr_is_never_read_as_another_path(self):
        r = base_repo()
        b = C.Blobs(r.dir)
        try:
            try:
                got = b.get("HEAD", "app.txt\r")
            except C.Unknown:
                return  # a refusal is a verdict
            self.assertEqual(got, "", "app.txt\\r read as another path: %r" % got[:40])
        finally:
            b.close()


class FailReads:
    """Every read of `rev:path` fails while the block is armed, as a read fails mid-scan: `git show`
    exits 128, and cat-file answers `missing` for a blob it holds. Other reads are real. main reads with
    `git show`; the Blobs reader reads with cat-file, so both are patched. `hits` counts the failed reads.
    With no path, the spec is `rev` as it is, such as `origin/main^{commit}`, which Blobs.commit asks cat-file for."""

    def __init__(self, rev, path=None):
        self.want, self.hits = (rev if path is None else "%s:%s" % (rev, path)), 0
        self.real_run, self.real_popen = subprocess.run, subprocess.Popen

    def run(self, args, *a, **k):
        if list(args[-2:]) == ["show", self.want]:
            self.hits += 1
            return subprocess.CompletedProcess(args, 128, "", "fatal: injected read failure")
        return self.real_run(args, *a, **k)

    def popen(self, args, *a, **k):
        proc = self.real_popen(args, *a, **k)
        return CatFile(self, proc) if list(args[-2:]) == ["cat-file", "--batch"] else proc

    def armed(self):
        return unittest.mock.patch.multiple(subprocess, run=self.run, Popen=self.popen)


class CatFile:
    """A cat-file process. The reply to a faulted request reads `missing`; its blob is consumed so
    the protocol stays in step for the next request."""

    def __init__(self, fault, proc):
        self.fault, self.proc, self.req = fault, proc, None
        self.stdin, self.stdout = Feed(self), Reply(self)

    def wait(self, *a, **k):
        return self.proc.wait(*a, **k)


class Feed:
    def __init__(self, owner):
        self.owner = owner

    def write(self, data):
        self.owner.req = data.decode("utf-8", "surrogateescape").strip()
        return self.owner.proc.stdin.write(data)

    def flush(self):
        return self.owner.proc.stdin.flush()

    def close(self):
        return self.owner.proc.stdin.close()


class Reply:
    def __init__(self, owner):
        self.owner = owner

    def readline(self):
        o = self.owner
        if o.req == o.fault.want:
            o.fault.hits += 1
            head = o.proc.stdout.readline()
            o.proc.stdout.read(int(head.split()[2]) + 1)
            return (o.req + " missing\n").encode("utf-8", "surrogateescape")
        return o.proc.stdout.readline()

    def read(self, n):
        return self.owner.proc.stdout.read(n)

    def close(self):
        return self.owner.proc.stdout.close()


class SharedLineRead(unittest.TestCase):
    """A file is byte-identical at the merge and at the parent that added its two lines, and the claim
    commit on top does not touch it. The two lines are main's, and the merge keeps them: no drop. A read
    that fails is no text. It may end the check as UNKNOWN, but it must never become a drop, and two
    windows of one merge must agree."""

    DEC = "docs/decisions/fixture-shared-line.md"
    HEAD_TXT = "---\nid: D-618\n---\n\n```refs\ncode: src/a.ts\n```\n\n"
    TAIL_TXT = "**Decision.** Search is Design 1.\n\n- A query is OR.\n- Two lists.\n"
    T0, T1, T2, T3 = "2025-12-01T10:00:00", "2026-01-01T10:00:00", "2026-01-02T10:00:00", "2026-01-03T10:00:00"

    def build(self, lane_edits):
        """The q_max shape. Main adds two lines to the file after the cut. The lane never touches the
        file, or with lane_edits adds a line at its tail. The lane merges main and keeps the lines.
        A claim commit that does not touch the file goes on top. -> (repo, merge sha, claim sha)."""
        r = Repo()
        r.put("app.txt", BODY)
        r.put(self.DEC, self.HEAD_TXT + self.TAIL_TXT)
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "base", date=self.T0)
        r.push()
        r.sh("checkout", "-q", "-b", "lane")
        r.put("lane.txt", "lane work\n")
        if lane_edits:
            r.put(self.DEC, self.HEAD_TXT + self.TAIL_TXT + "- Lane note.\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "lane work", date=self.T1)
        r.sh("checkout", "-q", "main")
        r.put(self.DEC, self.HEAD_TXT + "Kind: build\nPlan: specs/x.md (web)\n\n" + self.TAIL_TXT)
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "main adds kind and plan", date=self.T2)
        r.push()
        r.sh("checkout", "-q", "lane")
        r.sh("merge", "-q", "--no-edit", "origin/main", date=self.T3)
        merged = r.sh("rev-parse", "HEAD")
        r.put("claims.txt", "D-779 D-780\n")
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Claim record numbers", date=self.T3)
        return r, merged, r.sh("rev-parse", "HEAD")

    def outcome(self, r, head):
        try:
            return C.check(r.dir, "origin/main", head)
        except C.Unknown as e:
            return e

    def assertNoDrop(self, got, merged):
        if isinstance(got, C.Unknown):
            return  # a read that cannot run is UNKNOWN, never a drop
        drops = [x for x in got[0] if "drops" in x and merged[:9] in x]
        self.assertEqual(drops, [], "a failed read became a drop")

    def assertSameOrUnknown(self, a, b):
        if isinstance(a, C.Unknown) or isinstance(b, C.Unknown):
            return
        self.assertEqual(a[0], b[0], "the preview window and the confirm window disagree")

    def test_the_q_max_shape_with_a_claim_on_top_is_green(self):
        r, merged, claim = self.build(lane_edits=False)
        self.assertEqual(self.outcome(r, merged)[0], [])
        self.assertEqual(self.outcome(r, claim)[0], [])

    def test_a_lane_that_edits_the_file_and_a_failed_read_is_never_a_drop(self):
        # A failed read of the merge file is never a drop.
        r, merged, claim = self.build(lane_edits=True)
        clean = self.outcome(r, merged)
        self.assertNotIsInstance(clean, C.Unknown)
        self.assertEqual(clean[0], [], "clean without faults")
        fault = FailReads(merged, self.DEC)
        with fault.armed():
            preview = self.outcome(r, merged)
        self.assertGreater(fault.hits, 0, "the faulted read never ran")
        self.assertNoDrop(preview, merged)
        self.assertSameOrUnknown(preview, self.outcome(r, claim))


class Plumb:
    """Trees and commits made with plumbing, never the worktree. Windows refuses a colon in a path
    unless core.protectNTFS is off, so the fixture turns it off: the names become real tree entries."""

    def __init__(self, r):
        self.r, self.n = r, 0

    def run(self, *a, inp=None, env=None):
        p = subprocess.run(["git", "-C", self.r.dir, "-c", "core.protectNTFS=false", *a], input=inp,
                           capture_output=True, env=dict(os.environ, **(env or {})))
        assert p.returncode == 0, (a, p.stderr)
        return p.stdout.decode("utf-8", "replace").strip()

    def blob(self, text):
        return self.run("hash-object", "-w", "--stdin", inp="".join(l + "\n" for l in text).encode("utf-8"))

    def tree(self, entries):
        """entries: (mode, sha, name bytes). -> tree sha, read through a private index file."""
        self.n += 1
        idx = os.path.join(self.r.tmp.name, "index-%d" % self.n)
        rows = b"".join(b"%s %s 0\t%s\n" % (m.encode(), s.encode(), name) for m, s, name in entries)
        self.run("update-index", "--index-info", inp=rows, env={"GIT_INDEX_FILE": idx})
        return self.run("write-tree", env={"GIT_INDEX_FILE": idx})

    def commit(self, tree, parents, when):
        args = ["commit-tree", tree]
        for p in parents:
            args += ["-p", p]
        return self.run(*args, "-m", "fixture", env={"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when})


class ListedReads(unittest.TestCase):
    """A read that fails on a path the tree lists is UNKNOWN, never empty text. absent() must hold for
    three shapes: a path that starts with a colon (ls-tree reads it as pathspec magic); a non-UTF-8 name
    (it must be read byte for byte; a name that misses on every revision is no clean verdict); and a
    gitlink (not a blob: its text is "", and reading it is no failure)."""
    T0, T1, T2, T3 = "2025-12-01T10:00:00", "2026-01-01T10:00:00", "2026-01-02T10:00:00", "2026-01-03T10:00:00"

    def repo(self):
        r = Repo()
        return r, Plumb(r)

    def test_a_failed_read_of_a_colon_path_is_unknown(self):
        r, p = self.repo()
        app, name = p.blob(["app"]), b":/X"
        base = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["1", "2", "3"]), name)]), [], self.T0)
        lane = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["1 lane", "2", "3"]), name)]), [base], self.T1)
        main = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["1", "2", "3", "main added"]), name)]), [base], self.T2)
        merged = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["1 lane", "2", "3", "main added"]), name)]), [lane, main], self.T3)
        r.sh("update-ref", "refs/remotes/origin/main", main)
        with FailReads(merged, ":/X").armed():
            with self.assertRaises(C.Unknown):
                C.check(r.dir, "origin/main", merged)

    def test_a_drop_in_a_non_utf8_tracked_name_is_never_clean(self):
        r, p = self.repo()
        app, name = p.blob(["app"]), b"caf\xe9.txt"
        base = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["x", "y", "z"]), name)]), [], self.T0)
        lane = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["x", "y", "z", "lane line"]), name)]), [base], self.T1)
        main = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["x", "y", "z", "main line"]), name)]), [base], self.T2)
        merged = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["x", "y", "z", "lane line"]), name)]), [lane, main], self.T3)
        r.sh("update-ref", "refs/remotes/origin/main", main)
        try:
            bad, _ = C.check(r.dir, "origin/main", merged)
        except C.Unknown:
            return  # a read that cannot run is UNKNOWN: a verdict, not clean
        self.assertTrue(any("drops" in x and "main line" in x for x in bad), "clean: the merge drops main's line and the check missed it")

    def test_a_gitlink_with_an_absent_commit_is_not_unknown(self):
        r, p = self.repo()
        app = p.blob(["app"])
        pin = lambda sha: ("160000", sha, b"sub")
        base = p.commit(p.tree([("100644", app, b"app.txt"), pin("1" * 40)]), [], self.T0)
        lane = p.commit(p.tree([("100644", app, b"app.txt"), pin("3" * 40)]), [base], self.T1)
        main = p.commit(p.tree([("100644", app, b"app.txt"), pin("2" * 40)]), [base], self.T2)
        merged = p.commit(p.tree([("100644", app, b"app.txt"), pin("4" * 40)]), [lane, main], self.T3)
        r.sh("update-ref", "refs/remotes/origin/main", main)
        got = C.check(r.dir, "origin/main", merged)
        self.assertEqual(got[0], [], "a gitlink reads as empty text: no drop, no Unknown")


class PrintedFindings(unittest.TestCase):
    """main() prints each finding. A non-UTF-8 name reaches the print as text with surrogates, which a strict
    stream cannot encode: the print raised, and the finding was lost. Each run, under a strict cp1252 stream
    and a strict utf-8 stream, must print a readable finding that names the file, with no traceback, and exit
    with its normal code: 1 for a FAIL, 0 for an UNKNOWN (CI unset) and for --history."""

    ENCODINGS = ("cp1252", "utf-8")
    T0, T1, T2, T3 = ListedReads.T0, ListedReads.T1, ListedReads.T2, ListedReads.T3

    def drop_repo(self):
        """The non-UTF-8 drop: main's line is in the file on main, and the merge drops it. -> (repo, merge sha)."""
        r = Repo()
        p = Plumb(r)
        app, name = p.blob(["app"]), b"caf\xe9.txt"
        base = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["x", "y", "z"]), name)]), [], self.T0)
        lane = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["x", "y", "z", "lane line"]), name)]), [base], self.T1)
        main = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["x", "y", "z", "main line"]), name)]), [base], self.T2)
        merged = p.commit(p.tree([("100644", app, b"app.txt"), ("100644", p.blob(["x", "y", "z", "lane line"]), name)]), [lane, main], self.T3)
        r.sh("update-ref", "refs/remotes/origin/main", main)
        return r, merged

    def run_main(self, argv, encoding):
        """main(argv) with stdout a strict stream of `encoding`. -> (rc, what was printed). A raise is a failure."""
        out = io.TextIOWrapper(io.BytesIO(), encoding=encoding, errors="strict", newline="\n")
        with unittest.mock.patch.dict(os.environ), contextlib.redirect_stdout(out):
            os.environ.pop("CI", None)
            try:
                rc = C.main(argv)
            except Exception as e:  # the traceback is the failure
                self.fail("main raised %s under %s: %s" % (type(e).__name__, encoding, e))
        out.flush()
        return rc, out.buffer.getvalue().decode(encoding, "replace")

    def test_a_fail_prints_a_readable_finding_and_exits_1(self):
        r, merged = self.drop_repo()
        for enc in self.ENCODINGS:
            with self.subTest(encoding=enc):
                rc, text = self.run_main(["--upstream", "origin/main", "--head", merged, "--repo", r.dir], enc)
                self.assertEqual(rc, 1)
                self.assertIn("FAIL", text)
                self.assertIn("caf", text)
                self.assertIn(".txt", text)
                self.assertIn("main line", text)

    def test_an_unknown_prints_a_readable_finding_and_exits_0(self):
        r, merged = self.drop_repo()
        fault = FailReads(merged, "caf\udce9.txt")  # the read of the name fails: UNKNOWN, the name is not UTF-8
        for enc in self.ENCODINGS:
            with self.subTest(encoding=enc), fault.armed():
                rc, text = self.run_main(["--upstream", "origin/main", "--head", merged, "--repo", r.dir], enc)
                self.assertEqual(rc, 0)
                self.assertIn("UNKNOWN", text)
                self.assertIn("caf", text)
                self.assertIn(".txt", text)
        self.assertGreater(fault.hits, 0, "the faulted read never ran")

    def test_history_prints_a_readable_finding_and_exits_0(self):
        r, merged = self.drop_repo()
        for enc in self.ENCODINGS:
            with self.subTest(encoding=enc):
                rc, text = self.run_main(["--history", merged, "--repo", r.dir], enc)
                self.assertEqual(rc, 0)
                self.assertIn("drops", text)
                self.assertIn("caf", text)
                self.assertIn(".txt", text)


class BodyReadFails:
    """A `git log` that reads the commit message body (%B or %b) exits 128 while the block is armed. That is the hint's
    read: allowed() reads trailers only, and the scan reads subjects. Other reads are real. `hits` counts the failures."""

    def __init__(self):
        self.hits, self.real_run = 0, subprocess.run

    def run(self, args, *a, **k):
        if "log" in args and any(x.startswith("--format=") and ("%B" in x or "%b" in x) for x in args):
            self.hits += 1
            return subprocess.CompletedProcess(args, 128, "", "fatal: injected read failure")
        return self.real_run(args, *a, **k)

    def armed(self):
        return unittest.mock.patch.object(subprocess, "run", self.run)


class SpawnCount:
    """Counts the `git` processes started while the block is armed. Every spawn, `subprocess.run` too, goes through Popen,
    so Popen is the one place counted. A count, never a clock."""

    def __init__(self):
        self.n, self.real = 0, subprocess.Popen

    def popen(self, args, *a, **k):
        if list(args)[:1] == ["git"]:
            self.n += 1
        return self.real(args, *a, **k)

    def armed(self):
        return unittest.mock.patch.object(subprocess, "Popen", self.popen)


class RestoredLine(MainLineDrop, unittest.TestCase):
    """A line a merge drops stays refused until a later commit on the branch puts it back in the same file, at least
    as many times as the parent had it. A restore in another file, or a partial one, clears nothing."""
    run_main = PrintedFindings.run_main

    def setUp(self):
        self.cut_feat("feat", other_txt="o2\n")

    def main_adds(self, *lines):
        self.main_commit("main adds", self.T1, app_txt=BODY + "".join(line + "\n" for line in lines))

    def merge_dropping_main_lines(self):
        self.merge_main_dropping("Merge main, drop its lines", self.T2)

    def at(self, rev, path):
        return self.r.sh("show", "%s:%s" % (rev, path))

    def test_a_dropped_line_a_later_commit_puts_back_in_the_same_file_is_green(self):
        self.main_adds("added by main")
        self.merge_dropping_main_lines()
        self.r.commit("put the line back", date=self.T2, app_txt=BODY + "added by main\n")
        self.assertIn("added by main", self.at("HEAD", "app.txt"), "premise: the head holds the line again")
        self.assertEqual(self.r.verdict(), [], "a line a later commit put back in the same file was still refused")

    def test_a_line_put_back_in_a_different_file_is_still_refused(self):  # guard
        self.main_adds("added by main")
        self.merge_dropping_main_lines()
        self.r.commit("put the line back in another file", date=self.T2, other_txt="o2\nadded by main\n")
        self.assertNotIn("added by main", self.at("HEAD", "app.txt"), "premise: the head lacks the line in app.txt")
        self.assertIn("added by main", self.at("HEAD", "other.txt"), "premise: the head holds the line in other.txt")
        got = self.r.verdict()
        self.assertTrue(got, "a line restored in another file cleared the drop")
        self.assertTrue(any(p.startswith("app.txt:") and "added by main" in p for p in got),
                        "no finding names the dropped line in app.txt: %r" % got)

    def test_a_line_main_added_twice_and_restored_once_is_still_refused(self):  # guard
        self.main_adds("twice-added line", "twice-added line")
        self.merge_dropping_main_lines()
        self.r.commit("put one copy back", date=self.T2, app_txt=BODY + "twice-added line\n")
        self.assertEqual(self.at("origin/main", "app.txt").count("twice-added line"), 2, "premise: main added the line twice")
        self.assertEqual(self.at("HEAD", "app.txt").count("twice-added line"), 1, "premise: the head holds one copy")
        got = self.r.verdict()
        self.assertTrue(got, "one restored copy of a line main added twice cleared the drop")
        self.assertTrue(any(p.startswith("app.txt:") and "twice-added line" in p for p in got),
                        "no finding names the dropped line in app.txt: %r" % got)

    def test_a_line_main_added_twice_and_restored_twice_is_green(self):
        self.main_adds("twice-added line", "twice-added line")
        self.merge_dropping_main_lines()
        self.r.commit("put both copies back", date=self.T2, app_txt=BODY + "twice-added line\ntwice-added line\n")
        self.assertEqual(self.at("HEAD", "app.txt").count("twice-added line"), 2, "premise: the head holds both copies")
        self.assertEqual(self.r.verdict(), [], "a line restored at the count main added it was still refused")

    def test_a_dropped_line_with_no_later_commit_is_refused_and_the_remedy_names_the_trailer(self):  # guard
        self.main_adds("added by main")
        self.merge_dropping_main_lines()
        self.assertNotIn("added by main", self.at("HEAD", "app.txt"), "premise: the head is the merge, which dropped the line")
        got = self.r.verdict()
        self.assertTrue(got, "a merge that dropped a line main added passed")
        self.assertTrue(any(p.startswith("app.txt:") and "added by main" in p for p in got),
                        "no finding names the dropped line in app.txt: %r" % got)
        rc, text = self.run_main(["--repo", self.r.dir, "--upstream", "origin/main"], "utf-8")
        remedy = [line for line in text.splitlines() if "put the work back" in line]
        self.assertEqual(rc, 1, "the refused merge did not exit 1")
        self.assertTrue(remedy and ("%s:" % C.TRAILER) in remedy[0],
                        "the remedy line does not name the %s trailer" % C.TRAILER)

    def test_two_dropped_lines_one_put_back_names_only_the_other(self):
        self.main_adds("restored alpha", "still missing beta")
        self.merge_dropping_main_lines()
        self.r.commit("put alpha back", date=self.T2, app_txt=BODY + "restored alpha\n")
        self.assertIn("restored alpha", self.at("HEAD", "app.txt"), "premise: the head holds the restored line")
        self.assertNotIn("still missing beta", self.at("HEAD", "app.txt"), "premise: the head lacks the second line")
        got = self.r.verdict()
        self.assertTrue(any(p.startswith("app.txt:") for p in got), "no finding names app.txt: %r" % got)
        text = "\n".join(got)
        self.assertIn("still missing beta", text, "the line the head still lacks was not named")
        self.assertNotIn("restored alpha", text, "a line a later commit put back in the same file was still named")

    def test_two_merges_that_each_drop_one_copy_of_a_line_are_not_both_cleared_by_one_restored_copy(self):
        r = self.r
        fork = r.sh("rev-parse", "HEAD")  # the feat commit: a second lane starts here, on the same base
        self.main_adds("added by main")
        self.merge_dropping_main_lines()
        merge_a = r.sh("rev-parse", "HEAD")
        r.sh("checkout", "-q", "-b", "feat2", fork)
        # its own message: the same parents, tree and date would make this the first merge's commit
        self.merge_main_dropping("Merge main into the second lane, drop its line", self.T2)
        merge_c = r.sh("rev-parse", "HEAD")
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-edit", "feat2", date=self.T2)
        r.commit("put the line back", date=self.T2, app_txt=BODY + "added by main\n")
        self.assertNotEqual(merge_a, merge_c, "premise: the two merges are two commits")
        self.assertNotIn("added by main", self.at(merge_a, "app.txt"), "premise: the first merge dropped the line")
        self.assertNotIn("added by main", self.at(merge_c, "app.txt"), "premise: the second merge dropped the line")
        self.assertEqual(self.at("HEAD", "app.txt").count("added by main"), 1, "premise: the head holds one copy")
        got = self.r.verdict()
        self.assertEqual(len(got), 1, "two merges each dropped one copy, the head holds one: want 1 finding, got %r" % got)
        self.assertIn("added by main", got[0], "the finding does not name the dropped line: %r" % got)

    def test_a_loss_at_a_renamed_file_is_not_cleared_by_a_later_file_recreated_at_the_old_name(self):
        r = self.r
        self.main_adds("added by main")
        r.sh("merge", "--no-commit", "--no-ff", "main")
        r.sh("mv", "app.txt", "app2.txt")
        r.put("app2.txt", BODY)  # the merge renames app.txt to app2.txt and drops the line main added to it
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main, rename app.txt, drop its line", date=self.T2)
        merge = r.sh("rev-parse", "HEAD")
        r.commit("recreate the old name with the line", date=self.T2, app_txt=BODY + "added by main\n")
        names = r.sh("ls-tree", "--name-only", merge).split()
        self.assertIn("app2.txt", names, "premise: the merge renamed app.txt to app2.txt")
        self.assertNotIn("app.txt", names, "premise: the merge left no app.txt")
        self.assertNotIn("added by main", self.at("HEAD", "app2.txt"), "premise: the head lacks the line at the new name")
        self.assertIn("added by main", self.at("HEAD", "app.txt"), "premise: the head holds the line at the old name")
        got = self.r.verdict()
        self.assertTrue(got, "a line dropped at the new name was cleared by a file recreated at the old name")
        self.assertTrue(any("added by main" in g for g in got), "no finding names the dropped line: %r" % got)


REMEDY_BEGIN, REMEDY_END = "--- begin commit message ---", "--- end commit message ---"  # the marker lines a refusal prints around its message
PROOF = "git log -1 --format='%(trailers:key=Drops-lines)'"  # the command a refusal prints to read the trailer back


def printed_message(text):
    """The commit message a refusal prints: the unprefixed lines between the two marker lines, each with its newline.
    None when the text holds no such block, or a marker more than once."""
    lines = text.splitlines()
    if lines.count(REMEDY_BEGIN) != 1 or lines.count(REMEDY_END) != 1:
        return None
    i, j = lines.index(REMEDY_BEGIN), lines.index(REMEDY_END)
    return "\n".join(lines[i + 1:j]) + "\n" if i < j else None


def read_back(message):
    """Commits `message` in a scratch repo, with a real path and reason in place of the placeholders, and reads the
    Drops-lines trailer back with git. -> what git reads: empty when the line is not in the last paragraph."""
    text = message.replace("<path>", "app.txt").replace("<reason>", "the owner wants Card back")
    scratch = Repo()
    path = os.path.join(scratch.tmp.name, "COMMIT_MSG")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    scratch.put("note.txt", "a file\n")
    scratch.sh("add", "-A")
    scratch.sh("commit", "-q", "-F", path)
    return scratch.sh("log", "-1", "--format=%(trailers:key=Drops-lines)")


class DropsLinesHint(unittest.TestCase):
    """A `Drops-lines:` line that git does not parse as a trailer (it is not in the last paragraph) excuses nothing.
    A refusal names the commit and says where the trailer goes. The hint never excuses a finding, and it shows
    only beside a finding: a misplaced line with no finding prints nothing (no hint and no note). Where check() puts the
    hint (problems or notes) is not pinned: each case reads both, and the printed cases read the output."""

    HINT = "not as a trailer"
    CO = "Co-Authored-By: Someone <someone@example.com>"
    WHY = "Drops-lines: app.txt -- the owner wants Card back"
    ABOVE = "Bring Card back\n\n%s\n\n%s" % (WHY, CO)  # its own paragraph above Co-Authored-By
    IN_BODY = "Bring Card back\n\nWhy:\n%s\nthe rest of the why\n\n%s" % (WHY, CO)  # a line inside a body paragraph
    RIGHT = "Bring Card back\n\nWhy.\n\n%s\n%s" % (WHY, CO)  # one last paragraph: git parses it
    run_main = PrintedFindings.run_main

    def setUp(self):
        self.r = base_repo()

    def land_pr(self, msg="delete Card"):
        """PR 1 deletes Card from app.txt, and lands on main with a merge commit. `msg` is the message of its commit."""
        r = self.r
        r.sh("checkout", "-q", "-b", "pr1")
        r.commit(msg, app_txt=BODY)
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1")
        r.push()

    def revert_with(self, msg):
        """Branch `oops`: revert PR 1 (a finding on app.txt), reword that commit to `msg`, then add a plain commit on top.
        -> the sha of the reworded commit. HEAD is the plain one, so the hint must name the right commit, not the last."""
        r = self.r
        r.sh("checkout", "-q", "-b", "oops")
        r.sh("revert", "--no-edit", "-m", "1", "main")
        r.sh("commit", "-q", "--amend", "-m", msg)
        sha = r.sh("rev-parse", "HEAD")
        r.commit("tidy other", other_txt="other v2\n")
        return sha

    def parsed(self, sha):
        return self.r.sh("log", "-1", "--no-show-signature", "--format=%(trailers:key=Drops-lines,valueonly)", sha).strip()

    def said(self):
        """-> (problems, every line check() says: problems and notes)."""
        got = self.r.verdict()
        return got, "\n".join(got + self.r.notes)

    def assertHintFor(self, sha, text):
        self.assertTrue(any(sha[:7] in l and self.HINT in l for l in text.splitlines()), text)  # one line: the sha and the hint
        self.assertIn("last paragraph", text)

    def assertRefusedWithHint(self, sha, got, text):
        self.assertEqual(self.parsed(sha), "", "fixture: git must not parse the line as a trailer")
        self.assertTrue(any("app.txt" in p for p in got), got)  # the refusal holds
        self.assertHintFor(sha, text)
        self.assertNotIn(self.r.sh("rev-parse", "HEAD")[:7], text)  # the culprit, not the head

    def test_a_misplaced_line_in_any_paragraph_is_refused_with_a_hint(self):
        """Rows: the line in its own paragraph above Co-Authored-By, and a line inside a body paragraph. Each row holds the
        hint's wording through both APIs: check()'s refusal names the commit, and misplaced_message() names the message."""
        for msg in (self.ABOVE, self.IN_BODY):
            with self.subTest(msg=msg):
                self.r = base_repo()
                self.land_pr()
                sha = self.revert_with(msg)
                got, text = self.said()
                self.assertRefusedWithHint(sha, got, text)
                hint = C.misplaced_message(self.r.dir, msg)
                self.assertTrue(hint and all(self.HINT in h for h in hint), hint)

    def test_a_trailer_that_parses_is_excused_with_no_hint(self):
        self.land_pr()
        sha = self.revert_with(self.RIGHT)
        self.assertEqual(self.parsed(sha), "app.txt -- the owner wants Card back", "fixture: git must parse the trailer")
        got, text = self.said()
        self.assertEqual(got, [])
        self.assertEqual(self.r.notes, ["ALLOWED app.txt: the owner wants Card back"])
        # The CLI on the same repo: exit 0, the ALLOWED line, no hint.
        rc, out = self.run_main(["--upstream", "origin/main", "--head", "HEAD", "--repo", self.r.dir], "utf-8")
        self.assertEqual(rc, 0)
        self.assertIn("ALLOWED app.txt", out)
        self.assertNotIn(self.HINT, out)

    def test_a_trailer_with_no_reason_keeps_the_finding_and_gets_no_hint(self):
        """git returns it, so placement is right: the missing reason is the fault, and a placement hint would be wrong.
        Rows: a bare path with and without Co-Authored-By below it, and an empty value."""
        for msg in ("Bring Card back\n\nDrops-lines: app.txt\n%s" % self.CO,
                    "Bring Card back\n\nDrops-lines: app.txt",
                    "Bring Card back\n\nDrops-lines:\n%s" % self.CO):
            with self.subTest(msg=msg):
                self.r = base_repo()
                self.land_pr()
                sha = self.revert_with(msg)
                self.assertTrue(self.r.sh("log", "-1", "--format=%(trailers:key=Drops-lines)", sha).startswith("Drops-lines:"),
                                "fixture: git must parse the trailer")
                got, text = self.said()
                self.assertTrue(any("app.txt" in p for p in got), got)
                self.assertNotIn(self.HINT, text)

    def test_a_misplaced_line_with_no_finding_prints_nothing(self):
        """Chosen: no hint and no note. The line costs nothing when the check is green."""
        r = self.r
        r.sh("checkout", "-q", "-b", "quiet")
        sha = r.commit(self.ABOVE, other_txt="other v2\n")
        self.assertEqual(self.parsed(sha), "", "fixture: git must not parse the line as a trailer")
        got, text = self.said()
        self.assertEqual(got, [])
        self.assertEqual(r.notes, [])

    def test_a_mid_line_mention_of_the_word_gets_no_hint(self):
        """Only a line that starts with `Drops-lines:` counts. A message that talks about the word is not a mistake."""
        self.land_pr()
        self.revert_with("Explain Drops-lines: the check reads trailers\n\nWe say Drops-lines: app.txt -- x in prose.\n\n%s" % self.CO)
        got, text = self.said()
        self.assertTrue(any("app.txt" in p for p in got), got)
        self.assertNotIn(self.HINT, text)

    def test_a_misplaced_line_on_a_commit_already_on_main_gets_no_hint(self):
        """The scanned range is upstream..head. A commit main already holds is not the author's to fix."""
        self.land_pr(self.ABOVE)
        self.revert_with("Bring Card back")
        got, text = self.said()
        self.assertTrue(any("app.txt" in p for p in got), got)
        self.assertNotIn(self.HINT, text)

    def test_main_prints_the_hint_and_still_exits_1(self):
        self.land_pr()
        sha = self.revert_with(self.ABOVE)
        rc, text = self.run_main(["--upstream", "origin/main", "--head", "HEAD", "--repo", self.r.dir], "utf-8")
        self.assertEqual(rc, 1)
        self.assertIn("FAIL", text)
        self.assertTrue(any(l.startswith("silent-undo:") and sha[:7] in l and self.HINT in l for l in text.splitlines()), text)
        self.assertIn("last paragraph", text)

    def test_the_merge_tool_refusal_carries_the_hint(self):
        import merge
        self.land_pr()
        sha = self.revert_with(self.ABOVE)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(merge.Stop) as cm:
            merge.undo_check(self.r.dir, "origin/main")
        text = out.getvalue() + "\n" + str(cm.exception)
        self.assertIn("app.txt", str(cm.exception))  # the refusal holds
        self.assertTrue(any(sha[:7] in l and self.HINT in l for l in text.splitlines()), text)

    # ------------------------------------------------ the remedy a refusal prints

    def remedy_run(self):
        """PR 1 lands and `oops` reverts it, so main() refuses the branch. -> (rc, the text main() prints)."""
        self.land_pr()
        self.revert_with("Bring Card back")
        return self.run_main(["--upstream", "origin/main", "--head", "HEAD", "--repo", self.r.dir], "utf-8")

    def test_a_refusal_prints_a_complete_commit_message(self):
        """The remedy is a commit message: a subject line, a blank line, then one last paragraph that holds the Drops-lines
        line with Co-Authored-By and Claude-Session under it and no blank line between them."""
        rc, text = self.remedy_run()
        self.assertEqual(rc, 1, "premise: the refused check exits 1: %r" % text)
        block = printed_message(text)
        self.assertIsNotNone(block, "the refusal prints no commit message between the marker lines: %r" % text)
        lines = block.splitlines()
        self.assertTrue(lines, "the commit message block is empty: %r" % block)
        self.assertTrue(lines[0].strip(), "the commit message has no subject line: %r" % block)
        self.assertEqual(lines[1:2], [""], "the subject is not followed by a blank line: %r" % block)
        last = lines[2:]
        self.assertNotIn("", last, "the trailers are split by a blank line, so git reads only the part after it: %r" % block)
        self.assertIn("Drops-lines: <path> -- <reason>", last, "the last paragraph has no Drops-lines line with placeholders: %r" % block)
        self.assertTrue(any(l.startswith("Co-Authored-By:") for l in last), "the last paragraph has no Co-Authored-By line: %r" % block)
        self.assertTrue(any(l.startswith("Claude-Session:") for l in last), "the last paragraph has no Claude-Session line: %r" % block)

    def test_the_printed_message_reads_its_trailer_once_committed(self):
        """The proof: committed with git, with a real path and reason in place of the placeholders, the printed message reads
        back as a Drops-lines trailer."""
        rc, text = self.remedy_run()
        block = printed_message(text)
        self.assertIsNotNone(block, "the refusal prints no commit message, so there is nothing to commit: %r" % text)
        read = read_back(block)
        self.assertIn("app.txt -- the owner wants Card back", read, "git reads no Drops-lines trailer from the printed message: %r" % read)

    def test_the_refusal_prints_the_proof_command(self):
        """After the commit, the refusal says how to read the trailer back."""
        rc, text = self.remedy_run()
        self.assertIn(PROOF, text, "the refusal does not print the proof command: %r" % text)

    def test_a_green_check_prints_no_remedy(self):  # control: green on the old code, and must stay so
        """No finding: no marker block and no proof command. The green output stays as it is."""
        r = self.r
        r.sh("checkout", "-q", "-b", "clean")
        r.commit("other work", other_txt="other v2\n")
        rc, text = self.run_main(["--upstream", "origin/main", "--head", "HEAD", "--repo", r.dir], "utf-8")
        self.assertEqual(rc, 0, "premise: a branch with no finding exits 0: %r" % text)
        self.assertIsNone(printed_message(text), "a green check printed a commit message: %r" % text)
        self.assertNotIn(PROOF, text, "a green check printed the proof command")

    def test_a_drops_lines_line_in_its_own_paragraph_reads_as_nothing_and_is_hinted(self):  # control
        """The pitfall the remedy's layout avoids: a Drops-lines line in its own paragraph above Co-Authored-By reads as no
        trailer, and misplaced() names the commit."""
        self.land_pr()
        sha = self.revert_with(self.ABOVE)
        self.assertEqual(self.parsed(sha), "", "fixture: git must not parse the line as a trailer")
        hints = C.misplaced(self.r.dir, "origin/main..HEAD")
        self.assertTrue(any(sha[:9] in h and self.HINT in h for h in hints), "misplaced() does not name the commit: %r" % hints)

    def test_the_merge_refusal_prints_the_complete_remedy(self):
        """merge.undo_check refuses with the same remedy: the commit message between the markers, which git reads back as a
        trailer, and the proof command."""
        import merge
        self.land_pr()
        self.revert_with("Bring Card back")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(merge.Stop) as cm:
            merge.undo_check(self.r.dir, "origin/main")
        text = str(cm.exception)
        self.assertIn("app.txt", text, "premise: the refusal names the file")
        block = printed_message(text)
        self.assertIsNotNone(block, "the merge refusal prints no commit message between the marker lines: %r" % text)
        self.assertIn("app.txt -- the owner wants Card back", read_back(block), "git reads no Drops-lines trailer from the merge refusal's message")
        self.assertIn(PROOF, text, "the merge refusal does not print the proof command: %r" % text)

    # ------------------------------------------------ the remedy names the PR body's rule

    def test_the_remedy_says_a_pr_body_line_counts_only_in_the_last_paragraph_of_the_pr_body(self):
        """The remedy says where a PR-body line must sit, so a reader who wrote it mid-body sees why it excuses nothing."""
        self.assertIn("last paragraph of the PR body", C.remedy_text(),
                      "the remedy does not say a PR-body line counts only in the last paragraph of the PR body")

    def test_a_refusal_prints_the_pr_body_last_paragraph_rule(self):
        """The CLI refusal prints the same remedy, so the rule reaches the reader at the refusal."""
        rc, text = self.remedy_run()
        self.assertEqual(rc, 1, "premise: the refused check exits 1: %r" % text)
        self.assertIn("last paragraph of the PR body", text,
                      "the CLI refusal does not say a PR-body line counts only in the last paragraph of the PR body: %r" % text)

    def test_the_merge_refusal_prints_the_pr_body_last_paragraph_rule(self):
        """merge.undo_check refuses with the same remedy, so the rule reaches the merge tool's reader too."""
        import merge
        self.land_pr()
        self.revert_with("Bring Card back")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(merge.Stop) as cm:
            merge.undo_check(self.r.dir, "origin/main")
        text = out.getvalue() + "\n" + str(cm.exception)
        self.assertIn("app.txt", str(cm.exception))  # the refusal holds
        self.assertIn("last paragraph of the PR body", text,
                      "the merge refusal does not say a PR-body line counts only in the last paragraph of the PR body: %r" % text)

    # ------------------------------------------------ a PR-body line outside its last paragraph

    BODY_WHY = "Drops-lines: app.txt -- the owner wants Card back"
    BODY_PLAN = "Test plan: ran it."

    def body_check(self, body):
        """check() with the PR body, on the revert of PR 1 (the finding). -> (problem lines, notes)."""
        return C.check(self.r.dir, "origin/main", "HEAD", pr_body=body)

    def test_a_pr_body_line_outside_its_last_paragraph_gets_one_hint_and_still_refuses(self):
        """check() reads the PR body as git reads a message. A Drops-lines line above its last paragraph excuses nothing,
        and check() adds one hint line that names the PR body. The hint never excuses the finding."""
        self.land_pr()
        self.revert_with("Bring Card back")
        rows = ("Summary.\n\n%s\n\n%s\n" % (self.BODY_WHY, self.BODY_PLAN),                       # its own paragraph, above the last
                "Summary.\n%s\nthe rest of the why\n\n%s\n" % (self.BODY_WHY, self.BODY_PLAN),     # a line inside a body paragraph
                "Summary.\n\n%s\n\n%s\n\n%s\n" % (self.BODY_WHY, self.BODY_PLAN, PrBodyEscape.ATTR))  # above the closing attribution
        for body in rows:
            with self.subTest(body=body):
                got, notes = self.body_check(body)
                self.assertTrue(any("app.txt" in p for p in got), "the misplaced line excused the finding: %r" % got)
                self.assertFalse(any(n.startswith("ALLOWED") for n in notes), notes)
                marked = [l for l in got + notes if "outside its last paragraph" in l]
                self.assertEqual(len(marked), 1, "want one hint line outside its last paragraph: %r" % (got + notes,))
                self.assertIn("PR body", marked[0], "the hint does not name the PR body: %r" % marked[0])

    def test_a_pr_body_line_in_the_last_paragraph_gets_no_hint_while_the_finding_stands(self):  # control
        """A line in the last paragraph counts. For another path it excuses nothing, so the finding stands, and no hint is said.
        Rows: the plain last paragraph, then the same with a closing fence, and with the attribution after it.
        A builder who hints on any Drops-lines line in the body fails here."""
        self.land_pr()
        self.revert_with("Bring Card back")
        other = "Drops-lines: other.txt -- not this file"
        rows = ("Summary.\n\n%s\n" % other,
                "Summary.\n\n%s\n\n```\nlog output\n```\n" % other,
                "Summary.\n\n%s\n\n%s\n" % (other, PrBodyEscape.ATTR))
        for body in rows:
            with self.subTest(body=body):
                got, notes = self.body_check(body)
                self.assertTrue(any("app.txt" in p for p in got), "premise: the finding stands: %r" % got)
                self.assertEqual([l for l in got + notes if "outside its last paragraph" in l], [],
                                 "a hint for a line in the last paragraph: %r" % (got + notes,))

    def test_a_pr_body_line_with_no_finding_prints_no_hint(self):  # control
        """No finding, no hint, however the body reads."""
        r = self.r
        r.sh("checkout", "-q", "-b", "quiet")
        r.commit("other work", other_txt="other v2\n")
        got, notes = self.body_check("Summary.\n\n%s\n\n%s\n" % (self.BODY_WHY, self.BODY_PLAN))
        self.assertEqual(got, [], got)
        self.assertEqual(notes, [], notes)

    def test_a_pr_body_with_no_misplaced_line_gets_no_hint(self):  # control
        """A hint shows only for a line that starts `Drops-lines:` outside the last paragraph. The finding stands in each row.
        Rows: the words mid-line in prose, the line only inside a fenced block, only inside an HTML comment, no such line."""
        self.land_pr()
        self.revert_with("Bring Card back")
        rows = ("Summary.\n\nWe say %s in prose.\n\n%s\n" % (self.BODY_WHY, self.BODY_PLAN),
                "Summary.\n\n```\n%s\n```\n\n%s\n" % (self.BODY_WHY, self.BODY_PLAN),
                "Summary.\n\n<!--\n%s\n-->\n\n%s\n" % (self.BODY_WHY, self.BODY_PLAN),
                "Summary.\n\n%s\n" % self.BODY_PLAN)
        for body in rows:
            with self.subTest(body=body):
                got, notes = self.body_check(body)
                self.assertTrue(any("app.txt" in p for p in got), "premise: the finding stands: %r" % got)
                self.assertEqual([l for l in got + notes if "outside its last paragraph" in l], [],
                                 "a hint with no misplaced line: %r" % (got + notes,))

    # ------------------------------------------------ which reason is kept

    def two_reasons(self, first, second):
        """PR 1 lands; `oops` reverts it, so app.txt has a finding. The revert commit carries the first reason, and a later
        commit on the branch carries the second. The branch's tip is the later commit."""
        self.land_pr()
        self.revert_with("Bring Card back\n\nDrops-lines: app.txt -- %s" % first)
        self.r.commit("tidy again\n\nDrops-lines: app.txt -- %s" % second, other_txt="other v3\n")

    def test_the_oldest_commit_reason_is_kept(self):  # characterization: green on this head
        """Two commits carry a reason for the same path. allowed() keeps the oldest: git lists the newest first and each
        line overwrites the one before it. check() prints that reason, and the later one does not replace it."""
        self.two_reasons("FIRST wrong reason", "SECOND right reason")
        self.assertEqual(C.allowed(self.r.dir, "origin/main..HEAD"), {"app.txt": "FIRST wrong reason"},
                         "allowed() did not keep the oldest commit's reason")
        got = self.r.verdict()
        self.assertEqual(got, [], "premise: the revert is excused by the trailers")
        self.assertEqual(self.r.notes, ["ALLOWED app.txt: FIRST wrong reason"], "check() does not print the oldest commit's reason")

    def test_a_pr_body_reason_beats_both_commits(self):  # characterization: green on this head
        """The PR body's Drops-lines line is read after the commits, so it overwrites both of their reasons."""
        self.two_reasons("FIRST wrong reason", "SECOND right reason")
        body = "Why this lands.\n\nDrops-lines: app.txt -- BODY reason"
        self.assertEqual(C.allowed(self.r.dir, "origin/main..HEAD", body), {"app.txt": "BODY reason"},
                         "the PR body's reason did not beat the commits")
        got, notes = C.check(self.r.dir, "origin/main", "HEAD", pr_body=body)
        self.assertEqual(got, [], "premise: the revert is excused by the PR body")
        self.assertEqual(notes, ["ALLOWED app.txt: BODY reason"], "check() does not print the PR body's reason")

    def test_the_remedy_says_a_pr_body_line_replaces_the_reason_only_where_the_merge_tool_reads_it(self):
        """The remedy tells the reader that the oldest commit's reason is kept, and that a PR-body line replaces it only
        where the merge tool reads the body. One line of the text must hold both halves, so a word in another line cannot pass."""
        self.assertTrue(any("oldest" in line and "PR-body line replaces it only where the merge tool reads the body" in line
                            for line in C.remedy_text().splitlines()),
                        "the remedy does not say the oldest reason is kept, and that a PR-body line replaces it only where the merge tool reads the body")

    # ------------------------------------------------ reads of the message

    def test_a_folded_parsed_trailer_does_not_hide_a_misplaced_line(self):
        """A trailer value folded onto a continuation line is one trailer. It must not pass for a second Drops-lines line."""
        self.land_pr()
        sha = self.revert_with("Bring Card back\n\nDrops-lines: app.txt -- wrong place\n\n"
                               "Drops-lines: other.txt -- reason that\n continues here\n%s" % self.CO)
        got_trailer = self.parsed(sha)
        self.assertIn("other.txt", got_trailer, "fixture: git must parse the folded trailer")
        self.assertIn("continues here", got_trailer, "fixture: git must fold the continuation into it")
        got, text = self.said()
        self.assertTrue(any("app.txt" in p for p in got), got)  # the refusal holds
        self.assertHintFor(sha, text)

    def test_a_control_byte_in_the_body_does_not_hide_a_misplaced_line(self):
        """A \\x01 byte before the line. A reader that splits records on that byte loses the commit and says nothing."""
        self.land_pr()
        sha = self.revert_with("Bring Card back\n\nWhy:\x01 a stray control byte\n\n%s\n\n%s" % (self.WHY, self.CO))
        self.assertIn("\x01", self.r.sh("log", "-1", "--format=%B", sha), "fixture: the message must hold the byte")
        self.assertEqual(self.parsed(sha), "", "fixture: git must not parse the line as a trailer")
        got, text = self.said()
        self.assertTrue(any("app.txt" in p for p in got), got)
        self.assertHintFor(sha, text)

    def misplaced_repo_with_a_failing_hint_read(self):
        """A finding on app.txt, a misplaced line on the commit, and a message read that fails. The hint is an extra: a
        failed read of it must not turn the FAIL into an UNKNOWN (exit 0 locally) or into an owner override."""
        self.land_pr()
        sha = self.revert_with(self.ABOVE)
        self.assertEqual(self.parsed(sha), "", "fixture: git must not parse the line as a trailer")
        return BodyReadFails()

    def test_main_and_the_merge_tool_still_refuse_with_the_finding_when_the_hint_read_fails(self):
        """The hint read fails. main still exits 1 with the finding, and the merge tool still refuses."""
        import merge
        fault = self.misplaced_repo_with_a_failing_hint_read()
        with fault.armed():
            rc, text = self.run_main(["--upstream", "origin/main", "--head", "HEAD", "--repo", self.r.dir], "utf-8")
        self.assertGreater(fault.hits, 0, "the faulted read never ran")
        self.assertEqual(rc, 1, text)
        self.assertIn("FAIL", text)
        self.assertIn("app.txt", text)
        before = fault.hits
        with fault.armed(), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(merge.Stop) as cm:
            merge.undo_check(self.r.dir, "origin/main")
        self.assertGreater(fault.hits, before, "the faulted read never ran on the merge leg")
        self.assertIn("app.txt", str(cm.exception))

    def test_a_failed_hint_read_still_refuses_the_finding(self):
        """The hint read fails, and the finding still stops the merge leg."""
        import merge
        fault = self.misplaced_repo_with_a_failing_hint_read()
        with fault.armed(), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(merge.Stop) as cm:
            merge.undo_check(self.r.dir, "origin/main")
        self.assertGreater(fault.hits, 0, "the faulted read never ran")
        self.assertIn("app.txt", str(cm.exception))

    # ------------------------------------------------ the repo's config, and the cost of the read

    def test_a_fixed_grep_pattern_type_in_the_repo_config_does_not_hide_the_hint(self):
        """grep.patternType=fixed makes `git log --grep` read its pattern as a literal string. A hint that filters
        commits with a regex through --grep then matches none, and prints nothing."""
        self.r.sh("config", "grep.patternType", "fixed")
        self.land_pr()
        sha = self.revert_with(self.ABOVE)
        got, text = self.said()
        self.assertRefusedWithHint(sha, got, text)

    def test_a_signed_commit_with_log_show_signature_gets_the_right_sha_in_the_hint(self):
        """log.showSignature=true makes `git log` print a signature block before a signed commit's record. A read that
        lets it in shifts the sha, trailers and body fields of that commit, so the hint names a wrong sha. The culprit is
        ssh-signed here with a key made offline in the temp dir. Without ssh-keygen the case cannot be built: it skips."""
        ssh_keygen = shutil.which("ssh-keygen")
        if not ssh_keygen:
            self.skipTest("ssh-keygen is absent: a signed commit cannot be built")
        key = os.path.join(self.r.tmp.name, "k")
        subprocess.run([ssh_keygen, "-q", "-t", "ed25519", "-N", "", "-C", "t@t", "-f", key],
                       check=True, capture_output=True)
        with open(key + ".pub", encoding="utf-8") as f:
            kind, blob = f.read().split()[:2]
        signers = os.path.join(self.r.tmp.name, "signers")
        with open(signers, "w", encoding="utf-8") as f:
            f.write('t@t namespaces="git" %s %s\n' % (kind, blob))
        self.land_pr()
        # This case signs on purpose, so its git runs without the opt-out. The signer is the local ssh-keygen with the
        # key above, named here so no global signer (a cloud signing program) is ever called.
        self.r.signs = True
        for k, v in (("gpg.format", "ssh"), ("user.signingkey", key), ("gpg.ssh.allowedSignersFile", signers),
                     ("gpg.ssh.program", ssh_keygen), ("commit.gpgsign", "true"), ("log.showSignature", "true")):
            self.r.sh("config", k, v)
        sha = self.revert_with(self.ABOVE)
        self.assertEqual(self.r.sh("log", "-1", "--no-show-signature", "--format=%G?", sha), "G",
                         "fixture: the commit must carry a good signature")
        self.assertIn("Good", self.r.sh("log", "-1", "--no-patch", sha), "fixture: log.showSignature must print the block")
        got, text = self.said()
        self.assertRefusedWithHint(sha, got, text)

    def test_the_hint_costs_a_constant_number_of_git_spawns_at_fifty_candidates(self):
        """50 commits each hold a misplaced line. Reading them must not cost a git process per commit: at most 2 in all.
        A count of spawns, not a time. `misplaced` is the hint's read. A clean commit at the tip, whose line git reads, is in
        the same range: the output is exactly the 50 candidates, and the clean commit is not named."""
        r = self.r
        r.sh("checkout", "-q", "-b", "many")
        for i in range(50):
            r.sh("commit", "-q", "--allow-empty", "-m", "Bring Card back %d\n\n%s\n\n%s" % (i, self.WHY, self.CO))
        r.sh("commit", "-q", "--allow-empty", "-m", self.RIGHT)
        clean = r.sh("rev-parse", "HEAD")[:9]
        fault = SpawnCount()
        with fault.armed():
            out = C.misplaced(r.dir, "origin/main..HEAD")
        self.assertIn(self.HINT, "\n".join(out), out)  # the read ran, and found the candidates
        self.assertEqual(len(out), 50, "the hint names %d commits for 50 candidates and one clean commit: %r" % (len(out), out))
        self.assertFalse(any(clean in h for h in out), "the clean commit is named: %r" % out)
        self.assertLessEqual(fault.n, 2, "git spawns for 50 candidate commits: %d" % fault.n)

    def test_misplaced_message_hints_a_line_sharing_the_last_paragraph_with_prose(self):
        """Prose in the last paragraph stops git from reading the line, so the line is misplaced too."""
        hint = C.misplaced_message(self.r.dir, "Bring Card back\n\nWhy the card returns.\n%s" % self.WHY)
        self.assertTrue(hint and all(self.HINT in h for h in hint), hint)

    def test_misplaced_message_is_empty_for_a_clean_message(self):
        self.assertEqual(C.misplaced_message(self.r.dir, self.RIGHT), [])

    def test_misplaced_message_starts_no_process_without_a_key_line(self):
        """A message with no line that starts with the key is not sent to git: zero spawns, and no hint."""
        fault = SpawnCount()
        with fault.armed():
            out = C.misplaced_message(self.r.dir, "Bring Card back\n\nWhy the card returns.\n%s" % self.CO)
        self.assertEqual(out, [])
        self.assertEqual(fault.n, 0, "git spawns for a message with no key line: %d" % fault.n)


class RecordsPage(unittest.TestCase):
    """docs/records.md is excused only when it equals the generator's output for the head. Here the generator
    writes the d-one row, the debt file still stands, and a hand edit drops the row: an undo, so it is refused."""

    def test_a_page_that_differs_from_the_generator_is_still_refused(self):
        import hook_catalog as gen
        debts = "## Debts\n\n| Slug | Gist | Link |\n|---|---|---|\n"
        row = "| `d-one` | Keep the page honest. | [`debts/d-one.md`](../debts/d-one.md) |\n"
        r = base_repo()
        r.commit("records index", **{"docs/records.md": gen.RECORDS_INTRO})
        r.push()
        r.sh("checkout", "-q", "-b", "pr1")
        r.commit("add debt d-one", **{"debts/d-one.md": "**What.** Keep the page honest.\n", "docs/records.md": gen.RECORDS_INTRO + debts + row})
        r.sh("checkout", "-q", "main")
        r.sh("merge", "-q", "--no-ff", "-m", "Merge pull request #1", "pr1")
        r.push()
        r.sh("checkout", "-q", "-b", "oops")
        r.commit("drop the d-one row by hand", **{"docs/records.md": gen.RECORDS_INTRO})
        got = r.verdict()
        self.assertTrue(any("docs/records.md" in p for p in got), got)
        self.assertEqual(C.generated_page(r.dir, "HEAD", {"docs/records.md"}), ("docs/records.md", False))


    @staticmethod
    def without_debt_rows(text):
        """The layout file's text with the debts kind no longer listed on the records page."""
        layout = json.loads(text)
        assert layout["kinds"]["debts"].pop("listed") is True  # a no-op edit would make a false red
        return json.dumps(layout, indent=2) + "\n"
    KEEP = "# Keep the records index\n"
    DEBT = "**What.** Keep the page honest.\n"
    GONE = "| `d-gone` | Gone. | [`debts/d-gone.md`](../debts/d-gone.md) |\n"
    PY = dict(ENV, PYTHONDONTWRITEBYTECODE="1")  # no __pycache__ in a fixture: `git add -A` would commit it

    def put_lf(self, r, files):
        """Write files with LF endings, as the generator does: Repo.put's one write."""
        for path, text in files.items():
            r.put(path, text)

    def commit_all(self, r, msg):
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", msg)

    def regenerate(self, r):
        """Run the repo's own generator as a person does (--records-only), and check that it wrote the page."""
        run = subprocess.run([sys.executable, os.path.join(r.dir, "lint", "hook_catalog.py"), "--records-only", "--root", r.dir],
                             cwd=r.dir, capture_output=True, text=True, env=self.PY)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("wrote docs/records.md", run.stdout, run.stdout + run.stderr)

    def fixture(self):
        """A pushed base. The checker and its generator are committed before the fork, so a later change to them is
        outside the reversal window. The debt block lands as its own insertion into a page that already exists,
        the shape the reversal check reads as an undo: a page made whole in one commit is not."""
        r = base_repo()
        self.put_lf(r, tracked_tree.read_tracked("lint", "hooks"))  # the checker, its generator and their imports
        self.put_lf(r, {"plans/keep.md": self.KEEP})
        self.regenerate(r)
        self.commit_all(r, "the checker, its generator, a plan and the records page")
        self.put_lf(r, {"debts/d-one.md": self.DEBT})
        self.regenerate(r)
        self.commit_all(r, "a debt and its row")
        r.push()
        return r

    def test_a_generator_that_drops_the_debt_rows_is_refused_when_it_regenerates_the_page(self):
        """Safety hole: a page was excused when it equalled the generator that the head ships. Here the head edits that generator
        to drop the debt rows, regenerates the page, and passes with no trailer. The fixture runs its own checker, as CI
        runs the head's checkout, so the head's generator is the oracle that the safety hole trusted."""
        r = self.fixture()
        r.sh("checkout", "-q", "-b", "oops")
        with open(os.path.join(r.dir, "lint", "layout.json"), encoding="utf-8", newline="") as f:
            text = f.read()
        self.put_lf(r, {"lint/layout.json": self.without_debt_rows(text)})
        self.regenerate(r)
        self.commit_all(r, "drop the debts from the records page")
        with open(os.path.join(r.dir, "docs", "records.md"), encoding="utf-8") as f:
            self.assertNotIn("d-one", f.read())  # the regenerated page really lost the debt row
        run = subprocess.run([sys.executable, os.path.join(r.dir, "lint", "check_silent_undo.py"), "--repo", r.dir],
                             cwd=r.dir, capture_output=True, text=True, env=self.PY)
        out = run.stdout + run.stderr
        self.assertNotIn("UNKNOWN", out, out)
        self.assertEqual(run.returncode, 1, out)
        self.assertIn("silent-undo: FAIL:", out, out)  # the debt rows vanished with no trailer: refused

    def test_a_regenerated_page_with_no_hand_edit_is_accepted(self):
        """Accepted: the head's page is the generator's output and no one typed in it. The fork commit typed a row for
        a debt with no file. Regenerating drops that row. The reversal is real, and the page's equality excuses it."""
        r = self.fixture()
        with open(os.path.join(r.dir, "docs", "records.md"), encoding="utf-8") as f:
            page = f.read()
        stale = page.replace("| `d-one`", self.GONE + "| `d-one`", 1)
        self.assertNotEqual(stale, page)  # the typed row really went in
        self.put_lf(r, {"docs/records.md": stale})
        self.commit_all(r, "type a row for a debt with no file")
        r.push()
        r.sh("checkout", "-q", "-b", "regen")
        self.regenerate(r)
        self.commit_all(r, "regenerate the records page")
        got = r.verdict()
        self.assertEqual(got, [], (got, r.notes))
        self.assertTrue(any("ALLOWED docs/records.md" in n for n in r.notes), r.notes)

    TOOL = os.path.join(HERE, "hook_catalog.py")  # the merge tool's own generator: the oracle when upstream has none

    def run_generator(self, r, path):
        """Run the generator at `path` against r as a person does (--records-only), and check that it wrote the page."""
        run = subprocess.run([sys.executable, path, "--records-only", "--root", r.dir],
                             cwd=r.dir, capture_output=True, text=True, env=self.PY)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("wrote docs/records.md", run.stdout, run.stdout + run.stderr)

    def test_a_head_generator_never_judges_the_page_when_upstream_has_none(self):
        """With no generator on the base, the page is judged by the merge tool's own
        generator. Here the base has no lint/ folder. The head ships its own generator, which drops the debt rows, and
        regenerates the page with it. The tool's generator still writes the debt row, so the head's page differs and
        is refused. If the head's generator were the oracle, the page would match it and pass."""
        r = base_repo()
        self.put_lf(r, {"plans/keep.md": self.KEEP})
        self.run_generator(r, self.TOOL)
        self.commit_all(r, "the records page, with no generator on main")
        self.put_lf(r, {"debts/d-one.md": self.DEBT})
        self.run_generator(r, self.TOOL)
        self.commit_all(r, "a debt and its row")
        r.push()
        self.assertNotIn("lint/hook_catalog.py", r.sh("ls-tree", "-r", "--name-only", "origin/main"))  # the base has no generator
        r.sh("checkout", "-q", "-b", "oops")
        head = tracked_tree.read_tracked("lint", "hooks")  # the generator and its imports; without them it crashes and fails closed
        head["lint/layout.json"] = self.without_debt_rows(head["lint/layout.json"])
        self.put_lf(r, head)
        self.run_generator(r, os.path.join(r.dir, "lint", "hook_catalog.py"))
        with open(os.path.join(r.dir, "docs", "records.md"), encoding="utf-8") as f:
            self.assertNotIn("d-one", f.read())  # the head's own page really lost the debt row
        self.commit_all(r, "drop the debts from the records page, with the generator that drops them")
        got, notes = C.check(r.dir, "origin/main", "HEAD", tool=self.TOOL)
        self.assertTrue(any("docs/records.md" in p for p in got), (got, notes))


class ConceptBlock(unittest.TestCase):
    """A concept page holds hand-written lines (title, purpose, `## Members`) and a generated block between the
    generator's markers. Regenerating the block is no undo: the check renders it from the commits the page records.
    Dropping a hand line that main wrote is an undo, and so is a block that is no longer that render. A page whose
    markers are not one pair gets no exemption. The markers, the folder and the block's text come from
    lint/hook_catalog.py, never from a copy here."""

    HAND = (("title", "# Concept: merging\n\n"), ("purpose", "Purpose: keep the merge pilot small.\n\n"),
            ("members", "## Members\n\n"))
    R_ONE = {"id": "r-one", "at": "2026-11-10T09:00:00-06:00", "ruling": "Keep the pilot small.", "source": "owner"}
    R_ONE_OLD = dict(R_ONE, ruling="Keep the pilot.")  # the wording the older store commit holds
    R_TWO = {"id": "r-two", "at": "2026-11-20T09:00:00-06:00", "ruling": "Gate the merge.", "source": "owner"}
    MEMBERS = ("ruling: r-one", "ruling: r-two")

    def setUp(self):
        import hook_catalog as gen  # the one home of the markers, the folder and render_concept
        self.gen = gen
        self.path = "%s/merging.md" % gen.CONCEPTS_DIR

    def page(self, root, drop=None, store=None, records=None, members=()):
        """The page with its hand lines but `drop`, its `members` listed under the heading, and its block from the
        generator's render for the commits `store` and `records` (None: no built line). The rulings of `members` are
        read from the store at `store`, as the ruled store holds that commit. The block is always a render."""
        hand = "".join(text for name, text in self.HAND if name != drop)
        listed = "".join("- %s\n" % m for m in members) + ("\n" if members else "")
        bare = hand + listed + self.gen.CONCEPT_BEGIN + "\n" + self.gen.CONCEPT_END + "\n"
        entries = self.gen.ruled_store.read_store(root, store)[0] if store and members else []
        return self.gen.render_concept(bare, root, entries=entries, commit=store, records_commit=records)

    def git_in(self, r, *args, text=None):
        """The stdout of one git start in `r`, with `text` on stdin. Bytes both ways: text mode on Windows writes "\\r\\n" for
        each "\\n", and mktree then stores the names with a "\\r" in them."""
        done = subprocess.run(["git", "-C", r.dir, *args], input=None if text is None else text.encode("utf-8"),
                              capture_output=True, check=True)
        return done.stdout.decode("utf-8").strip()

    def store_commit(self, r, rulings, parent=None):
        """A commit whose tree holds each ruling as a file in the ruled store's folder. Built with plumbing, so the working
        tree and main keep their own files. Returns its sha, which a concept page records as its store commit."""
        tree = self.git_in(r, "mktree", text="".join("100644 blob %s\t%s.json\n" % (
            self.git_in(r, "hash-object", "-w", "--stdin", text=json.dumps(e)), e["id"]) for e in rulings))
        for name in reversed(self.gen.ruled_store.STORE_DIR.strip("/").split("/")):
            tree = self.git_in(r, "mktree", text="040000 tree %s\t%s\n" % (tree, name))
        return self.git_in(r, "commit-tree", tree, "-m", "store", *(["-p", parent] if parent else []))

    def land(self, r, msg, text):
        """Commit the page to main and push it. Returns main's tip."""
        r.commit(msg, **{self.path: text})
        r.push()
        return r.sh("rev-parse", "HEAD")

    def main_regenerates(self, r, base):
        """The base page with its block empty, then main's regeneration of it: the built lines main wrote. Returns main's
        tip. A branch cut from there is the case under test."""
        self.land(r, "concept page", self.page(r.dir))
        return self.land(r, "main regenerates the block", self.page(r.dir, store=base, records=base))

    def test_a_regenerated_block_that_drops_the_records_line_main_wrote_is_not_an_undo(self):
        """The branch regenerates the block from its own store commit and records no records commit: the page is an
        old-form page, so the check renders it with no records line too. Main's records line goes, and that is the
        generator's own output for the page, not an undo."""
        r = base_repo()
        base = r.sh("rev-parse", "HEAD")
        tip = self.main_regenerates(r, base)
        r.sh("checkout", "-q", "-b", "oops")
        main_text = r.sh("show", "%s:%s" % (tip, self.path))
        self.assertIsNotNone(self.gen.CONCEPT_BUILT_RECORDS.search(main_text))  # premise: main's page holds the records line
        head = self.page(r.dir, store=tip)
        self.assertIsNone(self.gen.CONCEPT_BUILT_RECORDS.search(head))  # premise: the branch's page has none
        r.commit("regenerate the block from the branch's store commit", **{self.path: head})
        got = r.verdict()
        self.assertEqual(got, [], (got, r.notes))

    def test_a_regenerated_block_that_swaps_both_built_lines_is_not_an_undo(self):
        """Control: the branch regenerates both built lines with new commits. The same-shape swap reads as a rewrite,
        not an undo, so the check must stay clean on it."""
        r = base_repo()
        base = r.sh("rev-parse", "HEAD")
        tip = self.main_regenerates(r, base)
        r.sh("checkout", "-q", "-b", "oops")
        r.commit("regenerate both built lines from the branch's own commits", **{self.path: self.page(r.dir, store=tip, records=tip)})
        got = r.verdict()
        self.assertEqual(got, [], (got, r.notes))

    def main_adds_then_branch_drops(self, drop):
        """Main inserts the hand line `drop` into the page. A branch cut from there regenerates the block, which is fine,
        and leaves that line out, which is an undo: the finding names main's commit that the branch undoes."""
        r = base_repo()
        base = r.sh("rev-parse", "HEAD")
        self.land(r, "concept page", self.page(r.dir, drop=drop, store=base, records=base))
        tip = self.land(r, "main adds the hand line", self.page(r.dir, store=base, records=base))
        r.sh("checkout", "-q", "-b", "oops")
        r.commit("regenerate the block and leave the hand line out",
                 **{self.path: self.page(r.dir, drop=drop, store=tip, records=tip)})
        got = r.verdict()
        self.assertTrue(any(self.path in p and "main adds the hand line" in p for p in got), (got, r.notes))

    def test_dropping_a_title_main_wrote_is_still_an_undo(self):
        self.main_adds_then_branch_drops("title")

    def test_dropping_a_purpose_paragraph_main_wrote_is_still_an_undo(self):
        self.main_adds_then_branch_drops("purpose")

    def test_dropping_a_members_heading_main_wrote_is_still_an_undo(self):
        self.main_adds_then_branch_drops("members")

    def malformed_regen(self, broken):
        """The twin of the first case with its markers broken. `broken` turns that regeneration into a page whose
        markers are not one pair, which gets no exemption."""
        r = base_repo()
        base = r.sh("rev-parse", "HEAD")
        tip = self.main_regenerates(r, base)
        r.sh("checkout", "-q", "-b", "oops")
        page = broken(self.page(r.dir, store=tip))
        with self.assertRaises(self.gen.ConceptError):  # the premise: the markers are not one pair
            self.gen.concept_block_span(page)
        r.commit("regenerate the block, with its markers broken", **{self.path: page})
        got = r.verdict()
        self.assertTrue(any(self.path in p for p in got), (got, r.notes))

    def test_a_page_with_a_second_begin_marker_gets_no_exemption(self):
        self.malformed_regen(lambda text: text + self.gen.CONCEPT_BEGIN + "\n")

    def test_a_page_with_a_second_end_marker_gets_no_exemption(self):
        self.malformed_regen(lambda text: text + self.gen.CONCEPT_END + "\n")

    def test_a_hand_edited_block_that_drops_the_records_line_main_wrote_is_still_an_undo(self):
        """The block no longer equals the render: a line typed into it, on top of the regeneration above. Only the
        render is exempt, so the check refuses it. An edit that loses no main line is not this check's; --check owns it."""
        r = base_repo()
        base = r.sh("rev-parse", "HEAD")
        tip = self.main_regenerates(r, base)
        r.sh("checkout", "-q", "-b", "oops")
        fresh = self.page(r.dir, store=tip)
        typed = fresh.replace(self.gen.CONCEPT_BEGIN + "\n", self.gen.CONCEPT_BEGIN + "\nTyped by hand.\n", 1)
        self.assertNotEqual(typed, fresh)  # the premise: the block no longer equals the render
        r.commit("hand-edit the block after regenerating it", **{self.path: typed})
        got = r.verdict()
        self.assertTrue(any(self.path in p for p in got), (got, r.notes))

    def commit_files(self, r, msg, files):
        """Commit each path in `files` (path -> text) as it is, with no key mangling. Returns the tip."""
        for path, text in files.items():
            r.put(path, text)
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", msg)
        r.push()
        return r.sh("rev-parse", "HEAD")

    def test_a_page_regenerated_from_an_older_store_commit_still_drops_the_rulings_main_wrote(self):
        """Main's page records the newer store commit, which adds the second ruling. The branch's page records the older
        commit, which lacks it, so its block drops the line main wrote. The page is its own exact render, so only the
        undo check can refuse it."""
        r = base_repo()
        old = self.store_commit(r, [self.R_ONE])
        new = self.store_commit(r, [self.R_ONE, self.R_TWO], parent=old)
        self.land(r, "concept page", self.page(r.dir, store=old, members=("ruling: r-one",)))
        tip = self.land(r, "main regenerates from the newer store", self.page(r.dir, store=new, members=self.MEMBERS))
        self.assertIn(self.R_TWO["ruling"], r.sh("show", "%s:%s" % (tip, self.path)))  # premise: main's page holds the second line
        r.sh("checkout", "-q", "-b", "oops")
        r.commit("regenerate from the older store commit", **{self.path: self.page(r.dir, store=old, members=self.MEMBERS)})
        got = r.verdict()
        self.assertTrue(any(self.path in p for p in got), (got, r.notes))

    def test_a_page_regenerated_from_an_older_records_commit_still_drops_the_record_lines_main_wrote(self):
        """Main's page records the newer records commit, where the record has a second ruling bullet. The branch's page
        records the older commit, where it has one bullet, so its block drops the line main wrote. Only the undo check
        can refuse it."""
        r = base_repo()
        path = "%s/rec-x.md" % self.gen.layout.layout()["kinds"]["decisions"]["path"]

        def record(*bullets):
            return "# Rec X\n\n## The ruling\n\n" + "".join("- **%s.** Keep the pilot small. %s\n" % b for b in bullets)

        older = self.commit_files(r, "a record with one ruling", {path: record(("First head", "2026-11-10"))})
        self.land(r, "concept page", self.page(r.dir, records=older, members=("record: rec-x",)))
        newer = self.commit_files(r, "the record gains a second ruling",
                                  {path: record(("First head", "2026-11-10"), ("Second head", "2026-11-20"))})
        tip = self.land(r, "main regenerates from the newer records", self.page(r.dir, records=newer, members=("record: rec-x",)))
        self.assertIn("Second head", r.sh("show", "%s:%s" % (tip, self.path)))  # premise: main's page holds the second bullet
        r.sh("checkout", "-q", "-b", "oops")
        r.commit("regenerate from the older records commit", **{self.path: self.page(r.dir, records=older, members=("record: rec-x",))})
        got = r.verdict()
        self.assertTrue(any(self.path in p for p in got), (got, r.notes))

    def head_drops_rulings(self, r, members, store, records=None):
        """The head edits the generator so render_concept writes no ruling lines, regenerates the page with that generator
        at `store` and `records`, and commits both. The rulings of `members` are read from `store`."""
        import importlib.util
        source = os.path.join(r.dir, "lint", "hook_catalog.py")
        with open(source, encoding="utf-8") as f:
            text = f.read()
        writes_rulings = "_concept_store_lines(ruling_ids, entries) + "
        self.assertEqual(text.count(writes_rulings), 1)  # premise: the one expression that writes the ruling lines
        r.put("lint/hook_catalog.py", text.replace(writes_rulings, ""))
        spec = importlib.util.spec_from_file_location("head_hook_catalog", source)
        head_gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(head_gen)
        entries = self.gen.ruled_store.read_store(r.dir, store)[0]
        head = head_gen.render_concept(self.page(r.dir, members=members), r.dir, entries=entries, commit=store, records_commit=records)
        self.assertNotIn(self.R_TWO["ruling"], head)  # premise: the head's own render drops the rulings
        r.put(self.path, head)
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "drop the rulings in the generator, and regenerate the page with it")

    def check_cli(self, r):
        """(exit code, output) of the checker run as a script in the fixture, as CI runs the head's checkout."""
        run = subprocess.run([sys.executable, os.path.join(r.dir, "lint", "check_silent_undo.py"), "--repo", r.dir],
                             cwd=r.dir, capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        return run.returncode, run.stdout + run.stderr

    def test_a_head_generator_that_drops_the_rulings_does_not_excuse_its_own_render(self):
        """The head edits the generator so render_concept drops the ruling lines, regenerates the page with it, and commits
        both. Its store commit is an older one than main's, so the ancestry rule refuses it first. The exemption must
        still render with upstream's generator, which writes the lines."""
        r = base_repo()
        self.commit_files(r, "the checker and its generator", tracked_tree.read_tracked("lint", "hooks"))
        old = self.store_commit(r, [self.R_ONE])
        new = self.store_commit(r, [self.R_ONE, self.R_TWO], parent=old)
        self.land(r, "concept page", self.page(r.dir, store=old, members=("ruling: r-one",)))
        self.land(r, "main regenerates from the newer store", self.page(r.dir, store=new, members=self.MEMBERS))
        r.sh("checkout", "-q", "-b", "oops")
        self.head_drops_rulings(r, self.MEMBERS, old)
        code, out = self.check_cli(r)
        self.assertNotIn("UNKNOWN", out, out)
        self.assertEqual(code, 1, out)
        self.assertIn(self.path, out, out)

    def test_a_head_generator_that_drops_the_rulings_still_fails_at_the_same_commits_as_main(self):
        """The head's page records the same store and records commits as main's page, so the ancestry rule passes it.
        Only the render with upstream's generator can refuse it: its own generator writes no ruling lines."""
        r = base_repo()
        self.commit_files(r, "the checker and its generator", tracked_tree.read_tracked("lint", "hooks"))
        store = self.store_commit(r, [self.R_ONE, self.R_TWO])
        records = self.git_in(r, "rev-parse", "HEAD")
        self.land(r, "concept page", self.page(r.dir, store=store, records=records, members=("ruling: r-one",)))
        self.land(r, "main adds the second ruling", self.page(r.dir, store=store, records=records, members=self.MEMBERS))
        r.sh("checkout", "-q", "-b", "oops")
        self.head_drops_rulings(r, self.MEMBERS, store, records)
        code, out = self.check_cli(r)
        self.assertNotIn("UNKNOWN", out, out)
        self.assertEqual(code, 1, out)
        self.assertIn(self.path, out, out)

    def test_a_deleted_records_quote_held_in_a_concept_page_hand_line_with_an_empty_block_is_no_finding(self):
        """The concept page is a place a lost quote may survive in: its hand text counts and its generated block does not.
        The branch deletes a record whose owner quote the page holds in a hand line, with the block empty: no finding for the record."""
        r = base_repo()
        quote = "Keep the pilot small, and gate the merge on a green run."
        record_path = "docs/decisions/pilot-small.md"
        hand_line = '- owner, 2026-11-20 14:46 CST: "%s"' % quote
        old = record("Pilot small", "rule:speak-plainly", hand_line)
        page = ("# Concept: merging\n\nPurpose: keep the merge pilot small.\n\n" + hand_line + "\n\n## Members\n\n"
                + self.gen.CONCEPT_BEGIN + "\n" + self.gen.CONCEPT_END + "\n")
        r.put(record_path, old)
        r.put(self.path, page)
        r.commit("the record and the concept page on main")
        r.put("fork.txt", "fork point\n")  # the fork commit: the reversal read takes it, so it never reads the commit that added the record
        r.commit("fork point after the record and the concept page")
        r.push()
        r.sh("checkout", "-q", "-b", "oops")
        r.sh("rm", "-q", record_path)
        r.commit("drop the record")
        self.assertEqual(r.sh("diff", "--name-status", "origin/main", "HEAD", "--", record_path), "D\t" + record_path,
                         "scope: the range must delete the record")
        self.assertTrue([u for u in units(old) if quote in u and owner_dated(u)],
                        "scope: the record's old text must hold the quote as one dated unit")
        block = page.partition(self.gen.CONCEPT_BEGIN)[2].partition(self.gen.CONCEPT_END)[0]
        self.assertEqual(block.strip(), "", "scope: the page's generated block must be empty")
        got = r.verdict()
        self.assertEqual([p for p in got if p.startswith(record_path + ":")], [],
                         "the quote survives in the page's hand text, so the deleted record loses nothing: verdict %r, notes %r"
                         % (got, r.notes))


NO_EXCUSE ="check() takes no run_state: a Retire-run cite cannot excuse a debt close (decision debt-close-runs-retire)"


class RetireCite(unittest.TestCase):
    """A debt close is excused only by a `Retire-run: <slug> -- <run URL>` line in the PR body's last paragraph, for a run that
    is green on the PR head or above it, and only for the debt's own path (decision debt-close-runs-retire). The green case is
    the #1099 shape: a prose Retire and that cite. Each other case changes one input and must keep its finding. Each case first
    reads the same PR through the debt-close check, so its kind is known before the silent-undo verdict is read."""

    SLUG = "session-start-env-reaches-neon"
    DEBT = "docs/debts/%s.md" % SLUG
    NOTE = "docs/other/second-note.md"
    CITE = "Summary.\n\nRetire-run: %s -- %s\n"
    RED_RETIRE = "Delete the old helper. Check: `tests/test_fail.py`."
    MOVED = "docs/moved.md"
    OTHER = "docs/debts/other-debt.md"
    OTHER_SLUG = "other-debt"
    OTHER_RUN_URL = "https://github.com/fixture/repo/actions/runs/43"
    NOTE_LINE = "- **Note.** Added on main after the cut.\n"

    def setUp(self):
        self.r = base_repo()
        self.r.put(".claude/layout-extras.json", json.dumps({"kinds": {}, "rolled-out": True}) + "\n")
        self.r.put("tests/test_pass.py", "import sys\nsys.exit(0)\n")
        self.r.put("tests/test_fail.py", "import sys\nsys.exit(1)\n")
        self.r.sh("add", "-A")
        self.r.sh("commit", "-q", "-m", "base: the layout file and two test files")
        self.r.push()

    def land(self, paths):
        """A merged PR that adds `paths` ({path: text}, .md only) to main: the step Red.merged_pr makes."""
        Red.merged_pr(self, branch="landed", msg="add the files", **{p[:-3].replace("/", "__") + "_md": t for p, t in paths.items()})

    def drop(self, *paths):
        """A branch cut from main that deletes `paths`. -> its head sha."""
        self.r.sh("checkout", "-q", "-b", "retire")
        for p in paths:
            self.r.sh("rm", "-q", p)
        self.r.sh("commit", "-q", "-m", "drop the files")
        return self.r.sh("rev-parse", "HEAD")

    def assert_deleted(self, head, *paths):
        names = self.r.sh("diff", "--name-status", "-M", "origin/main", head).splitlines()
        for p in paths:
            self.assertIn("D\t" + p, names, "the PR does not delete %s, so the case proves nothing" % p)

    def cut_then_main_adds_the_note(self):
        """Cut `retire` from main, then main adds NOTE_LINE to the debt, then `retire` merges main in: it holds that line."""
        self.r.sh("checkout", "-q", "-b", "retire")
        self.r.put("other.txt", "branch work\n")
        self.r.sh("add", "-A")
        self.r.sh("commit", "-q", "-m", "branch work")
        self.r.sh("checkout", "-q", "main")
        self.r.put(self.DEBT, debt(PROSE) + self.NOTE_LINE)
        self.r.sh("add", "-A")
        self.r.sh("commit", "-q", "-m", "main adds a line to the debt")
        self.r.push()
        self.r.sh("checkout", "-q", "retire")
        self.r.sh("merge", "-q", "--no-edit", "origin/main")

    def drop_note(self, path):
        full = os.path.join(self.r.dir, path)
        with open(full) as f:
            text = f.read()
        self.assertIn(self.NOTE_LINE, text, "the branch does not hold main's line, so the case proves nothing")
        self.r.put(path, text.replace(self.NOTE_LINE, ""))

    def two_cited_closes(self):
        """Two debts. DEBT: landed by a PR, then main adds NOTE_LINE after the cut; the branch deletes it, so the delete undoes
        main's line and has a finding with no cite. OTHER: on main with no PR, so its delete has no finding. Both are cited."""
        self.r.put(self.OTHER, debt("Delete the other helper once nothing reads it."))
        self.r.sh("add", "-A")
        self.r.sh("commit", "-q", "-m", "add the other debt on main with no PR")
        self.r.push()
        self.land({self.DEBT: debt(PROSE)})
        self.cut_then_main_adds_the_note()
        self.r.sh("rm", "-q", self.DEBT, self.OTHER)
        self.r.sh("commit", "-q", "-m", "delete both debts")
        head = self.r.sh("rev-parse", "HEAD")
        self.assert_deleted(head, self.DEBT, self.OTHER)
        body = (self.CITE % (self.SLUG, RUN_URL)) + ("Retire-run: %s -- %s\n" % (self.OTHER_SLUG, self.OTHER_RUN_URL))
        return head, body

    def scope(self, head, body, runs):
        """(slug, kind) of each close the debt-close check gives this PR: the kind the case is about."""
        return sorted((f.slug, f.kind) for f in D.check(self.r.dir, "origin/main", head, pr_body=body, run_state=runs))

    def silent(self, head, body="", runs=None, strict=False):
        """(problems, notes) of the silent-undo check on `head`, cited by `body` with the reader `runs`.
        strict: the case needs the excuse, so check() must take run_state; a missing parameter is a named red.
        Otherwise the reader is passed only when check() takes it, so on a check without the parameter the case
        reads the finding it keeps."""
        params = inspect.signature(C.check).parameters
        if strict:
            self.assertIn("run_state", params, NO_EXCUSE)
        kw = {"run_state": runs} if "run_state" in params else {}
        return C.check(self.r.dir, "origin/main", head, pr_body=body, **kw)

    @staticmethod
    def finding(problems, path):
        return [p for p in problems if p.startswith(path + ":")]

    @staticmethod
    def allowed(notes):
        return [n for n in notes if n.startswith("ALLOWED ")]

    def test_green_cite_on_a_prose_retire_excuses_the_debt_delete(self):
        """The #1099 shape: the debt's Retire names no test, and the PR body's last paragraph cites a green run on the head."""
        self.land({self.DEBT: debt(PROSE)})
        head = self.drop(self.DEBT)
        self.assert_deleted(head, self.DEBT)
        body = self.CITE % (self.SLUG, RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [], "scope: the debt-close check does not clear this close")
        problems, notes = self.silent(head, body, Runs(("success", head)), strict=True)
        self.assertEqual(problems, [], (problems, notes))
        self.assertEqual(len(self.allowed(notes)), 1, notes)
        self.assertTrue(self.allowed(notes)[0].startswith("ALLOWED %s:" % self.DEBT), notes)

    def test_a_cite_for_another_slug_does_not_excuse_the_debt_delete(self):
        self.land({self.DEBT: debt(PROSE)})
        head = self.drop(self.DEBT)
        self.assert_deleted(head, self.DEBT)
        body = self.CITE % ("another-slug", RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [(self.SLUG, "prose")], "scope")
        problems, notes = self.silent(head, body, Runs(("success", head)))
        self.assertTrue(self.finding(problems, self.DEBT), (problems, notes))

    def test_a_cited_run_that_failed_does_not_excuse_the_debt_delete(self):
        self.land({self.DEBT: debt(PROSE)})
        head = self.drop(self.DEBT)
        self.assert_deleted(head, self.DEBT)
        body = self.CITE % (self.SLUG, RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("failure", head))), [(self.SLUG, "red")], "scope")
        problems, notes = self.silent(head, body, Runs(("failure", head)))
        self.assertTrue(self.finding(problems, self.DEBT), (problems, notes))

    def test_a_green_run_below_the_pr_head_does_not_excuse_the_debt_delete(self):
        self.land({self.DEBT: debt(PROSE)})
        head = self.drop(self.DEBT)
        self.assert_deleted(head, self.DEBT)
        body = self.CITE % (self.SLUG, RUN_URL)
        below = self.r.sh("rev-parse", "origin/main")  # the parent of the PR head: an ancestor, not a commit at or above it
        self.assertEqual(self.scope(head, body, Runs(("success", below))), [(self.SLUG, "red")], "scope")
        problems, notes = self.silent(head, body, Runs(("success", below)))
        self.assertTrue(self.finding(problems, self.DEBT), (problems, notes))

    def test_no_run_reader_excuses_nothing(self):
        self.land({self.DEBT: debt(PROSE)})
        head = self.drop(self.DEBT)
        self.assert_deleted(head, self.DEBT)
        body = self.CITE % (self.SLUG, RUN_URL)
        self.assertEqual(self.scope(head, body, None), [(self.SLUG, "unknown")], "scope")
        problems, notes = self.silent(head, body, None)  # no run_state: the default, so the case passes the argument only if check() takes one
        self.assertTrue(self.finding(problems, self.DEBT), (problems, notes))

    def test_a_run_reader_that_raises_excuses_nothing(self):
        self.land({self.DEBT: debt(PROSE)})
        head = self.drop(self.DEBT)
        self.assert_deleted(head, self.DEBT)
        body = self.CITE % (self.SLUG, RUN_URL)
        boom = RuntimeError("the run read failed: HTTP 502")
        self.assertEqual(self.scope(head, body, Runs(boom)), [(self.SLUG, "unknown")], "scope")
        problems, notes = self.silent(head, body, Runs(boom))
        self.assertTrue(self.finding(problems, self.DEBT), (problems, notes))

    def test_a_green_cite_does_not_excuse_a_retire_test_that_fails(self):
        self.land({self.DEBT: debt(self.RED_RETIRE)})
        head = self.drop(self.DEBT)
        self.assert_deleted(head, self.DEBT)
        body = self.CITE % (self.SLUG, RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [(self.SLUG, "red")], "scope")
        problems, notes = self.silent(head, body, Runs(("success", head)))
        self.assertTrue(self.finding(problems, self.DEBT), (problems, notes))

    def test_a_cite_matching_a_deleted_non_debt_file_does_not_excuse_it(self):
        self.land({self.NOTE: "A note.\n"})
        head = self.drop(self.NOTE)
        self.assert_deleted(head, self.NOTE)
        body = self.CITE % (os.path.basename(self.NOTE)[:-3], RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [], "scope: no debt closes in this PR")
        problems, notes = self.silent(head)  # no cite: the deletion is a finding on its own
        self.assertTrue(self.finding(problems, self.NOTE), (problems, notes))
        problems, notes = self.silent(head, body, Runs(("success", head)))
        self.assertTrue(self.finding(problems, self.NOTE), (problems, notes))
        self.assertEqual(self.allowed(notes), [], notes)

    def test_a_cite_matching_the_deleted_debts_notes_file_does_not_excuse_it(self):
        self.land({"docs/debts/notes.md": "# Notes\n\n- A note.\n"})
        head = self.drop("docs/debts/notes.md")
        self.assert_deleted(head, "docs/debts/notes.md")
        body = self.CITE % ("notes", RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [], "scope: the notes file is not a debt")
        problems, notes = self.silent(head)
        self.assertTrue(self.finding(problems, "docs/debts/notes.md"), (problems, notes))
        problems, notes = self.silent(head, body, Runs(("success", head)))
        self.assertTrue(self.finding(problems, "docs/debts/notes.md"), (problems, notes))
        self.assertEqual(self.allowed(notes), [], notes)

    def test_a_cite_in_an_earlier_paragraph_does_not_excuse_the_debt_delete(self):
        self.land({self.DEBT: debt(PROSE)})
        head = self.drop(self.DEBT)
        self.assert_deleted(head, self.DEBT)
        body = "Retire-run: %s -- %s\n\nA later paragraph that cites nothing.\n" % (self.SLUG, RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [(self.SLUG, "prose")], "scope")
        problems, notes = self.silent(head, body, Runs(("success", head)))
        self.assertTrue(self.finding(problems, self.DEBT), (problems, notes))

    def test_the_debt_delete_is_excused_and_a_second_deleted_file_stays(self):
        self.land({self.DEBT: debt(PROSE), self.NOTE: "A note.\n"})
        head = self.drop(self.DEBT, self.NOTE)
        self.assert_deleted(head, self.DEBT, self.NOTE)
        body = self.CITE % (self.SLUG, RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [], "scope: the debt close is cleared")
        problems, notes = self.silent(head, body, Runs(("success", head)), strict=True)
        self.assertEqual(self.finding(problems, self.DEBT), [], (problems, notes))
        self.assertTrue(self.finding(problems, self.NOTE), (problems, notes))
        self.assertTrue(any(n.startswith("ALLOWED %s:" % self.DEBT) for n in notes), notes)

    def test_a_rename_out_of_the_debts_folder_that_drops_a_main_line_keeps_its_finding(self):
        self.land({self.DEBT: debt(PROSE)})
        self.cut_then_main_adds_the_note()
        self.r.sh("mv", self.DEBT, self.MOVED)
        self.drop_note(self.MOVED)
        self.r.sh("add", "-A")
        self.r.sh("commit", "-q", "-m", "rename the debt out and drop the main line")
        head = self.r.sh("rev-parse", "HEAD")
        names = self.r.sh("diff", "--name-status", "-M", "origin/main", head)
        self.assertIn("\t%s\t%s" % (self.DEBT, self.MOVED), names, "the PR does not rename the debt out, so the case proves nothing")
        body = self.CITE % (self.SLUG, RUN_URL)
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [], "scope: the debt-close check clears this rename")
        problems, notes = self.silent(head, body, Runs(("success", head)), strict=True)
        self.assertTrue(self.finding(problems, self.DEBT), "the cite excused a rename out of docs/debts that drops a main line: "
                        "only a whole delete is excused (problems %r, notes %r)" % (problems, notes))

    def test_a_rename_out_of_the_debts_folder_that_drops_a_main_line_has_a_finding_with_no_cite(self):  # control
        self.land({self.DEBT: debt(PROSE)})
        self.cut_then_main_adds_the_note()
        self.r.sh("mv", self.DEBT, self.MOVED)
        self.drop_note(self.MOVED)
        self.r.sh("add", "-A")
        self.r.sh("commit", "-q", "-m", "rename the debt out and drop the main line")
        head = self.r.sh("rev-parse", "HEAD")
        problems, notes = self.silent(head)
        self.assertTrue(self.finding(problems, self.DEBT), (problems, notes))

    def test_only_the_close_with_a_finding_has_its_run_read(self):
        head, body = self.two_cited_closes()
        self.assertEqual(self.scope(head, body, Runs(("success", head))), [], "scope: both debt closes are cleared")
        bare, _ = self.silent(head)
        self.assertTrue(self.finding(bare, self.DEBT), "premise: the debt's delete undoes main's line, so it has a finding with no cite")
        self.assertEqual(self.finding(bare, self.OTHER), [], "premise: the debt main added with no PR has no finding")
        flagged = Runs(("success", head))
        problems, notes = self.silent(head, body, flagged, strict=True)
        self.assertEqual(self.finding(problems, self.DEBT), [], (problems, notes))
        self.assertEqual(flagged.urls, [RUN_URL], "run_state read a cited run for a close with no silent-undo finding")

    def test_the_close_with_a_finding_still_has_its_own_run_read(self):  # control
        head, body = self.two_cited_closes()
        flagged = Runs(("success", head))
        self.silent(head, body, flagged, strict=True)
        self.assertIn(RUN_URL, flagged.urls, "the close with the finding did not read its own cited run")


def octopus_verdict(repo_dir, head):
    """(problem lines, notes) that check() gives for an octopus head. An UNKNOWN fails the case as an assert, with its reason."""
    try:
        return C.check(repo_dir, "origin/main", head)
    except C.Unknown as e:
        raise AssertionError("check() answers UNKNOWN for the octopus merge %s, not a verdict: %s" % (head[:9], e))


class RevivedNote(unittest.TestCase):
    """A note the branch deleted must not come back when a merge brings the base in. The notes file merges by union (the
    real `.gitattributes` line), so a merge that conflicts at the file's end keeps the base's copy with no clash. Each of the
    first six cases runs twice: with that line, and with no `.gitattributes`, where the same merge conflicts and is resolved by
    hand. The doubled-note cases and the reworded and in-place cases run with the union line only: the doubling and the reword come from the
    union driver, which a plain merge does not use."""

    ATTRIBUTES = os.path.join(os.path.dirname(HERE), ".gitattributes")  # the real file: its union line is what is under test
    NOTES = "docs/debts/notes.md"
    HEADING = "# Notes: findings too unlikely to hit to be debts"
    UNTOUCHED = "- untouched-note: a finding the branch never touches (lint/check_untouched.py)"
    RETIRED = "- retired-note: a finding the branch retires (lint/check_retired.py)"
    OWN = "- branch-note: a finding the branch adds (lint/check_branch.py)"
    MAIN = "- main-note: a finding main adds after the cut (lint/check_main.py)"
    DOUBLED = "- doubled-note: a finding a union merge doubles (lint/check_doubled.py)"
    LATER = "- later-note: a finding main adds after the doubled note (lint/check_later.py)"
    REWORDED = "- retired-note: a finding the branch retires, reworded (lint/check_retired.py)"
    IN_PLACE = "an edit in place does not keep a note"  # the refusal's words, compared lowercased
    NONSLUG = "- AskUserQuestion gain/loss rule may refuse terse real choices: check it on real questions."  # no slug: a space before the colon
    NONSLUG_MAIN = "- a note with no slug form, appended on main (lint/check_second.py)"
    NONSLUG_EDITED = "- AskUserQuestion gain/loss rule may refuse terse real choices: check it on real questions, reworded."
    SIBLING = "- AskUserQuestion gain/loss rule may refuse terse real choices: keep it as it is."  # shares NONSLUG's first 40 characters
    SIBLING_NEW = "- AskUserQuestion gain/loss rule may refuse terse real choices: a note main adds."

    def text(self, *lines):
        return "".join(line + "\n" for line in (self.HEADING,) + lines)

    def notes_at(self, rev):
        return self.r.sh("show", "%s:%s" % (rev, self.NOTES)).splitlines()

    def start(self, union, retire=True, base=None, branch=None, main=None):
        """A base whose notes hold untouched-note and retired-note, then an unrelated main commit, so the fork point is that
        commit and not the one that added the notes. The branch deletes retired-note, or with retire False appends a line of
        its own. Main then appends main-note after retired-note, so the two edits meet at the end of the file. `base`, `branch`
        and `main` replace those notes lines (after the heading) for the cases that need other text. -> the branch's commit.
        The layout file makes the notes path docs/debts/notes.md, as RetireCite does."""
        base = (self.UNTOUCHED, self.RETIRED) if base is None else base
        if branch is None:
            branch = (self.UNTOUCHED,) if retire else (self.UNTOUCHED, self.RETIRED, self.OWN)
        main = (self.UNTOUCHED, self.RETIRED, self.MAIN) if main is None else main
        r = self.r = Repo()
        self.union = union
        r.put(".claude/layout-extras.json", json.dumps({"kinds": {}, "rolled-out": True}) + "\n")
        if union:
            shutil.copyfile(self.ATTRIBUTES, os.path.join(r.dir, ".gitattributes"))
        r.commit("notes", docs__debts__notes_md=self.text(*base))
        r.commit("unrelated main commit", other_txt="other v1\n")
        r.push()
        r.sh("checkout", "-q", "-b", "feat")
        self.assertEqual(r.sh("check-attr", "merge", "--", self.NOTES).rsplit(": ", 1)[-1], "union" if union else "unspecified",
                         "premise: this variant's driver for the notes file")
        self.retire = None
        edit = r.commit("the branch edits the notes", docs__debts__notes_md=self.text(*branch))
        if retire:
            self.retire = edit
        r.sh("checkout", "-q", "main")
        r.commit("main appends", docs__debts__notes_md=self.text(*main))
        r.push()
        r.sh("checkout", "-q", "feat")
        return edit

    def merge_main(self, final=None):
        """Merges main into the branch and commits the result. self.merged is the file git wrote before any resolution. `final`,
        when given, is the text the merge commit holds instead. -> the head sha."""
        r = self.r
        r.sh("merge", "--no-commit", "--no-ff", "main", ok=False)  # a conflict is resolved below, never left open
        with open(os.path.join(r.dir, *self.NOTES.split("/")), encoding="utf-8") as f:
            self.merged = f.read()
        self.assertEqual("<<<<<<<" in self.merged, not self.union, "premise: the merge conflicts only without the union line")
        if final is not None:
            r.put(self.NOTES, final)
        r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge main into the branch")
        head = r.sh("rev-parse", "HEAD")
        self.assertEqual(len(r.sh("rev-list", "--parents", "-n", "1", head).split()), 3, "premise: the head is a merge commit")
        return head

    def body(self, rev):
        """The notes lines at rev with the heading dropped: the lines a case builds the file from."""
        return self.notes_at(rev)[1:]

    def copies(self, rev):
        """How many copies of doubled-note the notes file at rev holds."""
        return self.body(rev).count(self.DOUBLED)

    def commit_notes(self, msg, lines, on_main=False):
        """Commits the notes file as the heading and `lines`, on the branch or on main. Main is pushed, so the check's upstream
        holds that commit. -> the sha."""
        if on_main:
            self.r.sh("checkout", "-q", "main")
        sha = self.r.commit(msg, docs__debts__notes_md=self.text(*lines))
        if on_main:
            self.r.push()
            self.r.sh("checkout", "-q", "feat")
        return sha

    def drop_one_copy(self, head):
        """The branch's commit that deletes the first copy of doubled-note at head. -> its sha."""
        lines = self.body(head)
        lines.remove(self.DOUBLED)
        return self.commit_notes("delete one copy of the doubled note", lines)

    def assert_refused(self, got, slug="retired-note", deleted=None):
        """One problem line names the note and the commit that deleted it: retired-note and self.retire, unless the case names
        another slug and commit."""
        deleted = deleted or self.retire
        named = [p for p in got if slug in p and deleted[:7] in p]
        self.assertTrue(named, "%s came back through the merge, and no problem names it with %s: %r" % (slug, deleted[:7], got))

    def test_union_merge_that_brings_back_a_deleted_note_is_refused(self):
        self.start(union=True)
        head = self.merge_main()
        self.assertIn(self.RETIRED, self.notes_at(head), "premise: the union merge brought retired-note back")
        self.assert_refused(self.r.verdict())

    def test_plain_merge_that_brings_back_a_deleted_note_is_refused(self):
        self.start(union=False)
        head = self.merge_main(final=self.text(self.UNTOUCHED, self.RETIRED, self.MAIN))
        self.assertIn(self.RETIRED, self.notes_at(head), "premise: the resolved plain merge brought retired-note back")
        self.assert_refused(self.r.verdict())

    def test_union_merge_that_leaves_the_deleted_note_out_passes(self):
        self.start(union=True)
        head = self.merge_main(final=self.text(self.UNTOUCHED, self.MAIN))
        self.assertIn(self.RETIRED, self.merged, "premise: the union merge had brought retired-note back before the merge commit dropped it")
        self.assertNotIn(self.RETIRED, self.notes_at(head), "premise: the merge commit leaves retired-note out")
        self.assertEqual(self.r.verdict(), [])

    def test_plain_merge_that_leaves_the_deleted_note_out_passes(self):
        self.start(union=False)
        head = self.merge_main(final=self.text(self.UNTOUCHED, self.MAIN))
        self.assertNotIn(self.RETIRED, self.notes_at(head), "premise: the resolved plain merge leaves retired-note out")
        self.assertEqual(self.r.verdict(), [])

    def test_a_note_the_branch_never_touched_passes_with_union(self):
        self.start(union=True, retire=False)
        head = self.merge_main()
        self.assertIn(self.UNTOUCHED, self.notes_at(head), "premise: untouched-note is in the head")
        self.assertEqual(self.r.verdict(), [])

    def test_a_note_the_branch_never_touched_passes_plain(self):
        self.start(union=False, retire=False)
        head = self.merge_main(final=self.text(self.UNTOUCHED, self.RETIRED, self.OWN, self.MAIN))
        self.assertIn(self.UNTOUCHED, self.notes_at(head), "premise: untouched-note is in the head")
        self.assertEqual(self.r.verdict(), [])

    def start_doubled(self):
        """The branch adds doubled-note and main adds it too, at the file's end, so the union merge of main keeps two copies."""
        return self.start(union=True, retire=False, branch=(self.UNTOUCHED, self.RETIRED, self.DOUBLED, self.OWN),
                          main=(self.UNTOUCHED, self.RETIRED, self.MAIN, self.DOUBLED))

    def test_a_dedupe_of_a_doubled_note_passes(self):
        self.start_doubled()
        head = self.merge_main()
        self.assertEqual(self.copies(head), 2, "premise: the union merge doubled doubled-note")
        head = self.drop_one_copy(head)
        self.assertEqual(self.copies(head), 1, "premise: the branch's own delete left one copy")
        self.assertEqual(self.r.verdict(), [], "one copy left by a dedupe was refused, as if a merge had revived the note")

    def test_a_dedupe_of_two_copies_on_main_passes_without_a_merge(self):
        self.start(union=True, retire=False, base=(self.UNTOUCHED, self.RETIRED, self.DOUBLED, self.DOUBLED),
                   branch=(self.UNTOUCHED, self.RETIRED, self.DOUBLED),
                   main=(self.UNTOUCHED, self.RETIRED, self.DOUBLED, self.DOUBLED, self.MAIN))
        self.assertEqual(self.copies("main"), 2, "premise: main holds two copies of doubled-note")
        self.assertEqual(self.copies("HEAD"), 1, "premise: the branch's own delete left one copy")
        self.assertEqual(self.r.verdict(), [], "a dedupe of two copies on main was refused, with no merge in the branch")

    def test_a_doubled_note_deduped_then_brought_back_by_a_merge_is_refused(self):  # control
        self.start_doubled()
        head = self.merge_main()
        dedupe = self.drop_one_copy(head)
        self.assertEqual(self.copies(dedupe), 1, "premise: the dedupe left one copy")
        self.commit_notes("main keeps two copies of the doubled note", self.body("main") + [self.DOUBLED], on_main=True)
        head = self.merge_main()
        self.assertEqual(self.copies(head), 2, "premise: the merge of main put the second copy back")
        self.assert_refused(self.r.verdict(), slug="doubled-note", deleted=dedupe)

    def test_a_doubled_note_deleted_whole_then_brought_back_by_a_merge_is_refused(self):  # control
        self.start_doubled()
        head = self.merge_main()
        whole = self.commit_notes("delete both copies of the doubled note", [l for l in self.body(head) if l != self.DOUBLED])
        self.assertEqual(self.copies(whole), 0, "premise: the branch's delete left no copy")
        self.commit_notes("main adds a note after the doubled note", self.body("main") + [self.LATER], on_main=True)
        head = self.merge_main()
        self.assertEqual(self.copies(head), 1, "premise: the union merge re-added one copy")
        self.assert_refused(self.r.verdict(), slug="doubled-note", deleted=whole)

    def test_a_dedupe_on_a_merged_in_side_branch_passes(self):
        self.start_doubled()
        head = self.merge_main()
        self.assertEqual(self.copies(head), 2, "premise: the union merge doubled doubled-note")
        self.r.sh("checkout", "-q", "-b", "side")
        lines = self.body(head)
        lines.remove(self.DOUBLED)
        self.commit_notes("side deletes one copy of the doubled note", lines)
        self.r.sh("checkout", "-q", "feat")
        self.r.sh("merge", "--no-ff", "-m", "Merge the side branch into the branch", "side")
        head = self.r.sh("rev-parse", "HEAD")
        self.assertEqual(len(self.r.sh("rev-list", "--parents", "-n", "1", head).split()), 3, "premise: the head is a merge commit")
        self.assertEqual(self.copies(head), 1, "premise: the merged side branch left one copy")
        self.assertEqual(self.r.verdict(), [], "a dedupe on a merged-in side branch was refused as a revival")

    def test_a_note_the_branch_deletes_then_re_adds_on_purpose_passes(self):  # control
        self.start(union=True)
        head = self.commit_notes("the branch re-adds retired-note on purpose", [self.UNTOUCHED, self.RETIRED])
        self.assertIn(self.RETIRED, self.notes_at(head), "premise: the re-add put retired-note back in the head")
        self.assertEqual(self.r.verdict(), [], "a note the branch deleted and then re-added on purpose was refused")

    def test_a_merge_brings_back_a_deleted_note_reworded_is_refused(self):  # control
        self.start(union=True, main=(self.UNTOUCHED, self.REWORDED, self.MAIN))
        head = self.merge_main()
        self.assertIn(self.REWORDED, self.notes_at(head), "premise: the union merge brought retired-note back reworded")
        self.assertNotIn(self.RETIRED, self.notes_at(head), "premise: the head holds no copy of the original text")
        self.assert_refused(self.r.verdict())

    def test_a_merge_brings_back_a_deleted_note_then_an_edit_in_place_is_refused(self):
        self.start(union=True)
        head = self.merge_main()
        self.assertIn(self.RETIRED, self.notes_at(head), "premise: the union merge brought retired-note back")
        self.commit_notes("reword the revived note in place", [self.REWORDED if line == self.RETIRED else line for line in self.body(head)])
        self.assertEqual(len(self.r.sh("rev-list", "--parents", "-n", "1", "HEAD").split()), 2, "premise: the reword is a non-merge commit")
        self.assertEqual(sum(line.startswith("- retired-note:") for line in self.body("HEAD")), 1,
                         "premise: the reword left one copy of retired-note")
        self.assertNotIn(self.RETIRED, self.body("HEAD"), "premise: the reword replaced the original text")
        got = self.r.verdict()
        self.assert_refused(got)
        named = [p for p in got if "retired-note" in p and self.retire[:7] in p]
        self.assertIn(self.IN_PLACE, named[0].lower(), "the refusal for retired-note does not say that an edit in place does not keep a note: %r" % named)

    def test_a_merge_brings_back_a_deleted_note_then_deleted_and_re_added_passes(self):  # control
        self.start(union=True)
        head = self.merge_main()
        self.assertIn(self.RETIRED, self.notes_at(head), "premise: the union merge brought retired-note back")
        deleted = self.commit_notes("delete the revived note again", [line for line in self.body(head) if line != self.RETIRED])
        self.assertNotIn(self.RETIRED, self.notes_at(deleted), "premise: the last commit deletes retired-note")
        self.commit_notes("re-add the note on purpose", self.body(head))
        self.assertIn(self.RETIRED, self.notes_at("HEAD"), "premise: the re-add put retired-note back in the head")
        self.assertEqual(self.r.verdict(), [], "a note a merge brought back, then deleted and re-added on purpose, was refused")

    def octopus(self):
        """Merges two side branches into the branch in one commit, so the head has three parents. Each side is cut from the
        branch's head and adds its own file. Neither touches the notes file, so the octopus strategy merges no content. -> the head sha."""
        r = self.r
        feat = r.sh("rev-parse", "HEAD")
        for name in ("side-a", "side-b"):
            r.sh("checkout", "-q", "-b", name, feat)
            r.put(name + ".txt", name + "\n")
            r.sh("add", "-A")
            r.sh("commit", "-q", "-m", "%s adds its own file" % name)
        r.sh("checkout", "-q", "feat")
        r.sh("merge", "--no-ff", "-m", "Octopus merge of two side branches", "side-a", "side-b")
        head = r.sh("rev-parse", "HEAD")
        self.assertEqual(len(r.sh("rev-list", "--parents", "-n", "1", head).split()), 4, "premise: the head is an octopus merge of three parents")
        return head

    def unknown_of(self, head):
        """The Unknown that check() raises for head, or None when check() returns a verdict."""
        try:
            C.check(self.r.dir, "origin/main", head)
        except C.Unknown as e:
            return e
        return None

    def main_on(self, head, *extra):
        """main() on the branch's repo at head, with CI unset. -> (rc, the lines it printed)."""
        with unittest.mock.patch.dict(os.environ), contextlib.redirect_stdout(io.StringIO()) as out:
            os.environ.pop("CI", None)
            rc = C.main(["--repo", self.r.dir, "--upstream", "origin/main", "--head", head, *extra])
        return rc, out.getvalue().splitlines()

    def test_an_octopus_merge_does_not_hide_a_revived_note(self):
        self.start(union=True)
        self.merge_main()
        head = self.octopus()
        problems, _ = octopus_verdict(self.r.dir, head)
        self.assert_refused(problems)

    def test_an_octopus_verdict_carries_its_notes_as_a_list(self):
        self.start(union=True)
        self.merge_main()
        head = self.octopus()
        _, notes = octopus_verdict(self.r.dir, head)
        self.assertIsInstance(notes, list, "the verdict for the octopus merge carries no notes list: %r" % (notes,))

    def test_the_merge_refusal_for_an_octopus_finding_carries_the_complete_remedy(self):
        """The refusal of merge.undo_check for an octopus merge that revives a note: the finding, then the complete remedy and
        its proof command. The octopus is read, so the refusal does not say the history could not be read."""
        import merge
        self.start(union=True)
        self.merge_main()
        self.octopus()
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(merge.Stop) as cm:
            merge.undo_check(self.r.dir, "origin/main")
        text = str(cm.exception)
        self.assertIn("retired-note", text, "premise: the refusal names the revived note")
        self.assertIn(self.retire[:7], text, "premise: the refusal names the commit that deleted the note")
        self.assertNotIn("could not read the whole history", text, "the refusal for an octopus merge says the history was not read: %r" % text)
        block = printed_message(text)
        self.assertIsNotNone(block, "the octopus refusal prints no commit message between the marker lines: %r" % text)
        self.assertIn("app.txt -- the owner wants Card back", read_back(block), "git reads no Drops-lines trailer from the octopus refusal's message")
        self.assertIn(PROOF, text, "the octopus refusal does not print the proof command: %r" % text)

    def test_main_prints_the_finding_and_no_unknown_for_an_octopus_merge(self):
        self.start(union=True)
        self.merge_main()
        head = self.octopus()
        rc, lines = self.main_on(head)
        self.assertEqual(rc, 1, "main() exits 0 on an octopus merge that hides a revived note: %r" % lines)
        fail = [l for l in lines if "FAIL" in l and "retired-note" in l and self.retire[:7] in l]
        self.assertTrue(fail, "main() printed no FAIL line for retired-note: %r" % lines)
        unknown = [l for l in lines if "UNKNOWN" in l]
        self.assertFalse(unknown, "main() prints UNKNOWN for an octopus merge it can read: %r" % lines)

    def test_a_clean_octopus_merge_passes(self):
        self.start(union=True, retire=False)
        self.merge_main()
        head = self.octopus()
        problems, _ = octopus_verdict(self.r.dir, head)
        self.assertEqual(problems, [], "a clean octopus merge is refused: %r" % problems)
        rc, lines = self.main_on(head)
        self.assertEqual(rc, 0, "main() exits 1 on a clean octopus merge, without --strict: %r" % lines)
        self.assertFalse([l for l in lines if "UNKNOWN" in l], "main() prints UNKNOWN for a clean octopus merge: %r" % lines)
        rc, lines = self.main_on(head, "--strict")
        self.assertEqual(rc, 0, "--strict exits 1 on a clean octopus merge: %r" % lines)

    def test_another_unknown_from_the_history_read_carries_no_findings(self):  # control
        self.start(union=True)
        head = self.merge_main()
        boom = C.Unknown("git cat-file failed on a read of the history: test")
        with unittest.mock.patch.object(C, "lost_lines", side_effect=boom):
            e = self.unknown_of(head)
        self.assertIsNotNone(e, "premise: the faulted read raised")
        self.assertEqual(str(e), str(boom), "a read that is not the octopus read changed its Unknown: %r" % str(e))
        self.assertFalse(getattr(e, "problems", None), "a read that is not the octopus read carries findings: %r" % (getattr(e, "problems", None),))

    def test_a_merge_brings_back_a_deleted_non_slug_note_is_refused(self):
        self.start(union=True, base=(self.UNTOUCHED, self.RETIRED, self.NONSLUG), branch=(self.UNTOUCHED, self.RETIRED),
                   main=(self.UNTOUCHED, self.RETIRED, self.NONSLUG, self.MAIN))
        head = self.merge_main()
        self.assertIn(self.NONSLUG, self.notes_at(head), "premise: the union merge brought the non-slug note back")
        self.assert_refused(self.r.verdict(), slug=self.NONSLUG[2:])

    def test_a_merge_brings_back_a_deleted_non_slug_note_in_a_file_of_only_such_notes_is_refused(self):
        self.start(union=True, base=(self.NONSLUG,), branch=(), main=(self.NONSLUG, self.NONSLUG_MAIN))
        head = self.merge_main()
        self.assertEqual(set(self.body(head)), {self.NONSLUG, self.NONSLUG_MAIN},
                         "premise: the head holds only non-slug notes, with the deleted one back")
        self.assert_refused(self.r.verdict(), slug=self.NONSLUG[2:])

    def test_a_non_slug_note_the_branch_deletes_then_re_adds_on_purpose_passes(self):  # control
        self.start(union=True, base=(self.UNTOUCHED, self.NONSLUG), branch=(self.UNTOUCHED,),
                   main=(self.UNTOUCHED, self.NONSLUG, self.MAIN))
        head = self.commit_notes("the branch re-adds the non-slug note on purpose", [self.UNTOUCHED, self.NONSLUG])
        self.assertIn(self.NONSLUG, self.notes_at(head), "premise: the re-add put the non-slug note back in the head")
        self.assertEqual(self.r.verdict(), [], "a non-slug note the branch deleted and re-added on purpose was refused")

    def test_an_in_place_edit_of_a_non_slug_note_is_not_a_revival(self):  # control
        self.start(union=True, base=(self.UNTOUCHED, self.NONSLUG, self.RETIRED),
                   branch=(self.UNTOUCHED, self.NONSLUG_EDITED, self.RETIRED),
                   main=(self.UNTOUCHED, self.NONSLUG, self.RETIRED, self.MAIN))
        head = self.merge_main()
        self.assertIn(self.NONSLUG_EDITED, self.notes_at(head), "premise: the branch's in-place edit is in the head")
        self.assertNotIn(self.NONSLUG, self.notes_at(head), "premise: the head holds no copy of the original text")
        self.assertEqual(self.r.verdict(), [], "an in-place edit of a non-slug note was refused as a revival")

    def test_a_deleted_non_slug_note_does_not_flag_a_different_note_with_the_same_start(self):  # control
        self.start(union=True, base=(self.UNTOUCHED, self.NONSLUG, self.SIBLING), branch=(self.UNTOUCHED, self.SIBLING),
                   main=(self.UNTOUCHED, self.NONSLUG, self.SIBLING, self.SIBLING_NEW))
        head = self.merge_main()
        self.assertEqual(self.body(head), [self.UNTOUCHED, self.SIBLING, self.SIBLING_NEW],
                         "premise: the head holds the sibling and the new note, not the deleted one")
        self.assertEqual(self.r.verdict(), [], "a deleted non-slug note flagged a different note that shares its first 40 characters")


class OctopusDrop(MainLineDrop, unittest.TestCase):
    """An octopus merge that drops a line is FAIL, whichever parent holds the line. Only the carrier holds it, so each
    parent position gets its own case. The two-parent cases share the fixture. They pass on the old code. That shows the
    drop is real, and that the FAIL text names the parent the way a dropped line does."""

    CARRIERS = ("feat", "side-a", "side-b")  # parents ^1, ^2 and ^3 of the octopus

    def test_an_octopus_that_drops_a_line_from_any_parent_is_refused(self):
        for carrier in self.CARRIERS:
            with self.subTest(carrier=carrier):
                head, carried = self.octopus_of(carrier, ("side-a", "side-b"), drop=True)
                self.assertEqual(self.parent_count(head), 3, "premise: the head is an octopus merge of three parents")
                self.assert_dropped(head, carried)
                problems, _ = octopus_verdict(self.r.dir, head)
                self.assert_drops(problems, carried, head)

    def test_a_clean_octopus_merge_passes_whichever_parent_holds_the_line(self):
        for carrier in self.CARRIERS:
            with self.subTest(carrier=carrier):
                head, _ = self.octopus_of(carrier, ("side-a", "side-b"))
                self.assertEqual(self.parent_count(head), 3, "premise: the head is an octopus merge of three parents")
                problems, _ = octopus_verdict(self.r.dir, head)
                self.assertEqual(problems, [], "a clean octopus merge with %s holding the line is refused: %r" % (carrier, problems))

    def test_a_two_parent_merge_that_drops_a_line_is_refused(self):  # control
        for carrier in ("feat", "side-a"):
            with self.subTest(carrier=carrier):
                head, carried = self.octopus_of(carrier, ("side-a",), drop=True)
                self.assertEqual(self.parent_count(head), 2, "premise: the head is a merge of two parents")
                self.assert_dropped(head, carried)
                self.assert_drops(self.r.verdict(head), carried, head)

    def test_a_clean_two_parent_merge_passes(self):  # control
        head, _ = self.octopus_of("side-a", ("side-a",))
        self.assertEqual(self.parent_count(head), 2, "premise: the head is a merge of two parents")
        self.assertEqual(self.r.verdict(head), [], "a clean two-parent merge that carries the line is refused")


class OctopusCommonBase(MainLineDrop, unittest.TestCase):
    """An octopus merge is read against the base all its parents share. A two-way merge is read against the base of its own
    pair. The two bases differ when a line that main adds and removes sits in the pair's base but not in the octopus's, so
    the octopus and the two-way read of the same parents can disagree. Each shape below makes them disagree. Every case runs
    once per first parent, since the octopus is read parent by parent."""

    T3, T4 = "2026-01-04T10:00:00", "2026-01-05T10:00:00"

    def merge_of(self, first, others, msg, drop=False):
        """A merge of `others` into `first`, on a new branch. With `drop`, the commit drops the lines main added. -> the head sha."""
        r = self.r
        r.sh("checkout", "-q", "-b", "m-" + first, first)
        r.sh("merge", "-q", "--no-ff", "-m", msg, *others)
        if drop:
            self.drop_main_lines()
        return r.sh("rev-parse", "HEAD")

    def build_removal(self):
        """main adds LINE, then deletes it. p2 is cut at the add and keeps the line. p1 is cut at the add and merges main after
        the delete, so it has none. feat is cut before the add. -> the sha of the two-way chain: p2 with p1, then feat."""
        self.cut_feat("feat adds its own file", feat_txt="feat\n")
        r = self.r
        self.main_commit("main adds the line", self.T1, app_txt=BODY + self.LINE + "\n")
        added = r.sh("rev-parse", "main")
        r.sh("checkout", "-q", "-b", "p2", added)
        r.commit("p2 adds its own file", date=self.T2, p2_txt="p2\n")
        self.p2 = r.sh("rev-parse", "HEAD")
        r.sh("checkout", "-q", "-b", "p1", added)
        r.commit("p1 adds its own file", date=self.T2, p1_txt="p1\n")
        self.main_commit("main deletes the line", self.T3, app_txt=BODY)
        r.sh("checkout", "-q", "p1")
        r.sh("merge", "-q", "--no-edit", "--no-ff", "main")
        r.sh("checkout", "-q", "-b", "chain", "p2")
        r.sh("merge", "-q", "--no-ff", "-m", "chain: p2 with p1", "p1")
        r.sh("merge", "-q", "--no-ff", "-m", "chain: then feat", "feat")
        return r.sh("rev-parse", "HEAD")

    def build_readd(self):
        """main adds LINE, deletes it, then re-adds it. origin/main stops at the delete, and the re-add stays on local main.
        So the upstream holds no line for the drop to undo, while the default branch still holds the re-add. third is cut at
        the add, dropper at the delete, and carrier at the re-add. The carrier's sha is self.carrier."""
        self.cut_feat("feat adds its own file", feat_txt="feat\n")
        r = self.r
        self.main_commit("main adds the line", self.T1, app_txt=BODY + self.LINE + "\n")
        added = r.sh("rev-parse", "main")
        r.sh("checkout", "-q", "-b", "third", added)
        r.commit("third adds its own file", date=self.T2, third_txt="third\n")
        self.main_commit("main deletes the line", self.T3, app_txt=BODY)
        deleted = r.sh("rev-parse", "main")
        r.sh("checkout", "-q", "-b", "dropper", deleted)
        r.commit("dropper adds its own file", date=self.T3, dropper_txt="dropper\n")
        r.sh("checkout", "-q", "main")
        r.commit("main re-adds the line", date=self.T4, app_txt=BODY + self.LINE + "\n")
        readded = r.sh("rev-parse", "main")
        r.sh("checkout", "-q", "-b", "carrier", readded)
        r.commit("carrier adds its own file", date=self.T4, carrier_txt="carrier\n")
        self.carrier = r.sh("rev-parse", "HEAD")

    def test_an_octopus_whose_tree_is_its_chain_tip_is_clean(self):
        chain = self.build_removal()
        parents = ("p2", "p1", "feat")
        for first in parents:
            with self.subTest(first=first):
                head = self.merge_of(first, [p for p in parents if p != first], "octopus: %s first" % first)
                self.assertEqual(self.parent_count(head), 3, "premise: the head is an octopus merge of three parents")
                self.assertEqual(self.r.sh("rev-parse", head + "^{tree}"), self.r.sh("rev-parse", chain + "^{tree}"),
                                 "premise: octopus %s does not hold the tree of its chain tip %s" % (head[:9], chain[:9]))
                self.assert_dropped(head, self.p2)
                problems, _ = octopus_verdict(self.r.dir, head)
                self.assertEqual(problems, [], "octopus %s holds the tree of its chain tip %s, and is refused: %r" % (head[:9], chain[:9], problems))

    def test_the_two_way_chain_of_the_same_parents_is_clean(self):  # control
        chain = self.build_removal()
        self.assertEqual(self.parent_count(chain), 2, "premise: the chain tip is a merge of two parents")
        self.assertEqual(self.r.verdict(chain), [], "the two-way chain tip %s, of the same parents, is refused" % chain[:9])

    def test_an_octopus_that_drops_a_line_the_pair_base_shows_is_refused(self):
        self.build_readd()
        parents = ("dropper", "carrier", "third")
        for first in parents:
            with self.subTest(first=first):
                head = self.merge_of(first, [p for p in parents if p != first], "octopus: %s first" % first, drop=True)
                self.assertEqual(self.parent_count(head), 3, "premise: the head is an octopus merge of three parents")
                self.assert_dropped(head, self.carrier)
                problems, _ = octopus_verdict(self.r.dir, head)
                self.assert_drops(problems, self.carrier, head)

    def test_a_two_way_merge_of_the_same_pair_that_drops_the_line_is_refused(self):  # control
        self.build_readd()
        pair = self.merge_of("dropper", ["carrier"], "pair: dropper with carrier", drop=True)
        self.assertEqual(self.parent_count(pair), 2, "premise: the head is a merge of two parents")
        self.assert_dropped(pair, self.carrier)
        self.assert_drops(self.r.verdict(pair), self.carrier, pair)

    def assert_readd_drop_found(self, origin_head):
        """build_readd's octopus drop, with origin/HEAD pinned by origin_head. The carrier's adder is on local main only, so
        the default-branch refs must include local main for each parent order to report the line the carrier holds."""
        self.ORIGIN_HEAD = origin_head
        self.build_readd()
        self.assert_origin_head(origin_head)
        parents = ("dropper", "carrier", "third")
        for first in parents:
            with self.subTest(first=first):
                head = self.merge_of(first, [p for p in parents if p != first], "octopus: %s first" % first, drop=True)
                self.assertEqual(self.parent_count(head), 3, "premise: the head is an octopus merge of three parents")
                self.assert_dropped(head, self.carrier)
                problems, _ = octopus_verdict(self.r.dir, head)
                self.assert_drops(problems, self.carrier, head)

    def test_readd_drop_is_found_with_origin_head_present(self):
        self.assert_readd_drop_found(True)

    def test_readd_drop_is_found_with_origin_head_absent(self):  # control: the path Linux CI takes
        self.assert_readd_drop_found(False)

    def test_clean_octopus_with_origin_head_origin_main_and_main_at_one_commit_is_not_refused(self):  # control
        self.ORIGIN_HEAD = True
        for carrier in ("feat", "side-a", "side-b"):
            with self.subTest(carrier=carrier):
                head, _ = self.octopus_of(carrier, ("side-a", "side-b"))
                self.assert_origin_head(True)
                self.assertEqual(self.r.sh("rev-parse", "main"), self.r.sh("rev-parse", "origin/main"),
                                 "premise: local main is not origin/main")
                self.assertEqual(self.parent_count(head), 3, "premise: the head is an octopus merge of three parents")
                problems, _ = octopus_verdict(self.r.dir, head)
                self.assertEqual(problems, [], "a clean octopus with %s holding the line is refused: %r" % (carrier, problems))

    def upstream_two_ahead_of_local_main(self):
        """origin/main takes two commits that local main never takes: the first adds LINE to app.txt, the second deletes
        `line 5`, which feat never touches. feat edits `line 15`, so app.txt is read on both sides of a merge. Local main is
        put back at the cut, so origin/main is two commits ahead of it, and origin/HEAD tracks origin/main."""
        self.ORIGIN_HEAD = True
        self.cut_feat("feat edits line 15", feat_txt="feat\n", app_txt=BODY.replace("line 15\n", "line 15 feat\n"))
        r = self.r
        cut = r.sh("rev-parse", "main")
        self.main_commit("upstream adds LINE", self.T1, app_txt=BODY + self.LINE + "\n")
        self.main_commit("upstream deletes line 5", self.T2, app_txt=BODY.replace("line 5\n", "") + self.LINE + "\n")
        r.sh("update-ref", "refs/heads/main", cut)
        self.assertEqual(r.sh("rev-list", "--count", "main..origin/main"), "2", "premise: origin/main is not two commits ahead of local main")
        self.assert_origin_head(True)

    def merge_upstream_into(self, branch, drop=False):
        """A new branch from feat that merges origin/main with no conflict. With drop, the merge commit sets app.txt to
        upstream's copy less LINE, the hand-dropped line. -> the merge's sha."""
        r = self.r
        r.sh("checkout", "-q", "-b", branch, "feat")
        r.sh("merge", "--no-commit", "--no-ff", "origin/main")
        if drop:
            r.put("app.txt", BODY.replace("line 5\n", "").replace("line 15\n", "line 15 feat\n"))
            r.sh("add", "-A")
        r.sh("commit", "-q", "-m", "Merge origin/main into " + branch, date=self.T3)
        return r.sh("rev-parse", "HEAD")

    def test_a_clean_merge_of_upstream_ahead_of_local_main_is_not_refused(self):  # control
        """Local main trails origin/main by two commits, and the merge loses no line. check() finds nothing: `line 5` is in the
        merge base, so upstream's deletion of it is not a loss, whatever local main still holds."""
        self.upstream_two_ahead_of_local_main()
        head = self.merge_upstream_into("clean")
        self.assertEqual(self.parent_count(head), 2, "premise: the head is a merge of two parents")
        self.assertEqual(self.r.verdict(head), [], "a clean merge of origin/main, with local main behind it, is refused")

    def test_a_hand_drop_of_upstream_line_with_local_main_behind_is_refused(self):
        """The merge drops LINE, which origin/main added and local main does not hold. The finding names LINE and origin/main."""
        self.upstream_two_ahead_of_local_main()
        origin = self.r.sh("rev-parse", "origin/main")
        head = self.merge_upstream_into("drop", drop=True)
        self.assert_dropped(head, origin)
        self.assert_drops(self.r.verdict(head), origin, head)

    def test_a_failed_read_of_upstream_inside_check_is_unknown(self):
        """check() reads upstream's commit twice. resolve_upstream reads it through C.git (`rev-parse --verify`, with ok=), and
        check_run reads it again as up_sha through Blobs.commit (cat-file). Each leg fails one of those reads. A failed git read
        is UNKNOWN (silent-undo-check-design), so check() raises it and does not go on with no upstream sha."""
        self.upstream_two_ahead_of_local_main()
        head = self.merge_upstream_into("clean")
        self.assertEqual(self.r.verdict(head), [], "premise: with no fault, check() gives no finding for the clean merge")
        with self.subTest(read="resolve_upstream's C.git read"):
            real, hits = C.git, []

            def faulty(cwd, *a, **k):
                if a == ("rev-parse", "--verify", "-q", "origin/main^{commit}") and "ok" in k and sys._getframe(1).f_code.co_name == "resolve_upstream":
                    hits.append(a)
                    raise C.Unknown("git rev-parse failed: injected read failure")
                return real(cwd, *a, **k)

            with unittest.mock.patch.object(C, "git", faulty):
                with self.assertRaises(C.Unknown, msg="check() went on after resolve_upstream's read of upstream failed") as cm:
                    C.check(self.r.dir, "origin/main", head)
            self.assertEqual(len(hits), 1, "premise: the fault fired %d times, not once at resolve_upstream's read of upstream" % len(hits))
            self.assertIn("injected", str(cm.exception), "check() raised an Unknown that is not the failed read: %r" % str(cm.exception))
        with self.subTest(read="check_run's Blobs.commit read of up_sha"):
            fault = FailReads("origin/main^{commit}")  # cat-file answers `missing` for the commit read: Blobs.commit gives None
            with fault.armed():
                with self.assertRaises(C.Unknown, msg="check() went on after Blobs.commit's read of upstream's commit failed") as cm:
                    C.check(self.r.dir, "origin/main", head)
            self.assertEqual(fault.hits, 1, "premise: the fault fired %d times, not once at check_run's read of up_sha" % fault.hits)
            self.assertIn("origin/main names no commit", str(cm.exception), "check() raised an Unknown that is not the failed read: %r" % str(cm.exception))


class DefaultBase(unittest.TestCase):
    """With no --upstream, a local run judges the branch against its base: the upstream the branch tracks, which for a
    stacked branch is the branch it stacks on. Until then the default is origin/main. An explicit --upstream always wins.
    With no base found, the run prints the base it used and falls back to origin/main. Each fixture sets its tracking with
    --track or --no-track, so the answer does not depend on autoSetupMerge. The PR-base lookup (gh) is not fixtured here."""

    T0, T1, T2, T3, T4 = ("2026-01-01T10:00:00", "2026-01-02T10:00:00", "2026-01-03T10:00:00",
                          "2026-01-04T10:00:00", "2026-01-05T10:00:00")

    def run_main(self, argv):
        return PrintedFindings.run_main(self, argv, "utf-8")

    @staticmethod
    def findings(text):
        """The FAIL lines and their bullet lines: what a run found, without any base line it prints."""
        return [l for l in text.splitlines() if ": FAIL: " in l or l.startswith("      - ")]

    @classmethod
    def undoes_main_revert(cls, text):
        """True when a finding says a change undoes a commit whose subject names Q (main's add, or main's revert of it)."""
        return any("undoing" in l and "main adds Q" in l for l in cls.findings(text))

    @staticmethod
    def named_base(text):
        """The printed lines that name origin/main as the base the run used. The one home of that reading."""
        return [l for l in text.splitlines() if "origin/main" in l and "base" in l.lower()]

    def stacked_revert(self):
        """main adds Q. feat1, cut from main, reverts Q and is pushed. feat2 stacks on feat1 and tracks origin/feat1."""
        r = Repo()
        r.commit("base", date=self.T0, app_txt=BODY + "function Card() {}\n")
        r.push()
        q = r.commit("main adds Q", date=self.T1, app_txt=BODY + "function Card() {}\nQ1\n")
        r.push()
        r.sh("checkout", "-q", "-b", "feat1", "origin/main")
        r.sh("revert", "--no-edit", q, date=self.T2)
        r.sh("push", "-q", "origin", "feat1")
        r.sh("checkout", "-q", "-b", "feat2", "--track", "origin/feat1")
        r.commit("feat2 other", date=self.T3, other_txt="other v2\n")
        return r

    def stacked_merge_drop(self):
        """feat1 adds P1 and is pushed. feat2 stacks on feat1. feat1 then adds P2 and is pushed. feat2 merges feat1 keeping
        its own side, so P2 is dropped. P1 and P2 are on feat1 only: main never had them."""
        r = Repo()
        r.commit("base", date=self.T0, app_txt=BODY + "function Card() {}\n")
        r.push()
        r.sh("checkout", "-q", "-b", "feat1", "origin/main")
        r.commit("feat1 adds P1", date=self.T1, app_txt=BODY + "function Card() {}\nP1\n")
        r.sh("push", "-q", "origin", "feat1")
        r.sh("checkout", "-q", "-b", "feat2", "--track", "origin/feat1")
        r.commit("feat2 other", date=self.T2, other_txt="other v2\n")
        r.sh("checkout", "-q", "feat1")
        r.commit("feat1 adds P2", date=self.T3, app_txt=BODY + "function Card() {}\nP1\nP2\n")
        r.sh("push", "-q", "origin", "feat1")
        r.sh("checkout", "-q", "feat2")
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "origin/feat1", date=self.T4)
        return r

    def based_on_main(self):
        """A branch cut from origin/main and tracking it. It merges main keeping its own side, so main's K1 is dropped."""
        r = Repo()
        r.commit("base", date=self.T0, app_txt=BODY + "function Card() {}\n")
        r.push()
        r.sh("checkout", "-q", "-b", "stale", "--track", "origin/main")
        r.commit("stale work", date=self.T1, other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main adds K1", date=self.T2, app_txt=BODY + "function Card() {}\nK1\n")
        r.push()
        r.sh("checkout", "-q", "stale")
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "origin/main", date=self.T3)
        return r

    def no_base(self):
        """A local branch with no upstream, cut from local main. No base is found, so the run falls back to origin/main."""
        r = Repo()
        r.commit("base", date=self.T0, app_txt=BODY + "function Card() {}\n")
        r.push()
        r.sh("checkout", "-q", "-b", "solo", "--no-track")
        r.commit("solo work", date=self.T1, other_txt="other v2\n")
        return r

    def own_copy(self):
        """A branch cut from origin/main and pushed with -u, so it tracks its own pushed copy. Its merge of main keeps its
        own side and drops main's K1. The merge is pushed, so the branch's own copy holds the drop. main holds K1."""
        r = Repo()
        r.commit("base", date=self.T0, app_txt=BODY + "function Card() {}\n")
        r.push()
        r.sh("checkout", "-q", "-b", "selfb", "--no-track", "origin/main")
        r.commit("selfb work", date=self.T1, other_txt="other v2\n")
        r.sh("checkout", "-q", "main")
        r.commit("main adds K1", date=self.T2, app_txt=BODY + "function Card() {}\nK1\n")
        r.push()
        r.sh("checkout", "-q", "selfb")
        r.sh("merge", "-q", "-s", "ours", "--no-edit", "origin/main", date=self.T3)
        r.sh("push", "-q", "-u", "origin", "selfb")
        return r

    def pushed_as_other_name(self, local, remote, publish=True):
        """main adds Q. The branch `local` is cut at Q, gets one commit, and is pushed as `remote` with -u, so it tracks its
        own old copy under that name (the same name when local == remote). Then main reverts Q. The branch merges main keeping
        its own side, which puts Q back. That merge is pushed, unless publish is False: then it is a new local commit, ahead
        of the branch's own copy. Landing the head on main undoes the revert."""
        r = Repo()
        r.commit("base", date=self.T0, app_txt=BODY + "function Card() {}\n")
        r.push()
        q = r.commit("main adds Q", date=self.T1, app_txt=BODY + "function Card() {}\nQ1\n")
        r.push()
        r.sh("checkout", "-q", "-b", local, "--no-track", q)
        r.commit("%s work" % local, date=self.T2, other_txt="other v2\n")
        spec = "refs/heads/%s:refs/heads/%s" % (local, remote)  # full refs: a tag of the same name makes a bare name ambiguous
        r.sh("push", "-q", "-u", "origin", spec)
        r.sh("checkout", "-q", "main")
        r.sh("revert", "--no-edit", q, date=self.T3)
        r.push()
        r.sh("checkout", "-q", local)
        r.sh("merge", "-q", "-s", "ours", "--no-ff", "--no-edit", "origin/main", date=self.T4)
        if publish:
            r.sh("push", "-q", "origin", spec)
        return r

    def gone_upstream(self):
        """feat2 stacks on feat1 and tracks origin/feat1. feat1 is deleted on origin and pruned locally: the merge key stays,
        the upstream is gone."""
        r = self.stacked_revert()
        r.sh("push", "-q", "origin", "--delete", "feat1")
        r.sh("fetch", "-q", "--prune", "origin")
        return r

    def test_no_flag_judges_a_stacked_branch_against_its_base_not_main(self):
        r = self.stacked_revert()
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/feat1",
                         "premise: feat2 does not track its base origin/feat1")
        _, text = self.run_main(["--repo", r.dir, "--upstream", "origin/main"])
        self.assertTrue(any("undoing" in l and "main adds Q" in l for l in self.findings(text)),
                        "premise: against main, feat1's revert of Q is a finding. Output: %r" % text)
        rc, text = self.run_main(["--repo", r.dir])
        self.assertEqual((rc, self.findings(text)), (0, []),
                         "no --upstream: feat2 was judged against origin/main, not its base origin/feat1")
        self.assertIn("silent-undo: base: origin/feat1 (the branch's tracked upstream)", text.splitlines(),
                      "no --upstream: the printed base line is not feat2's tracked upstream. Output: %r" % text)

    def test_an_explicit_upstream_prints_no_base_line(self):
        r = self.stacked_revert()
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/feat1",
                         "premise: feat2 tracks origin/feat1, so the flag alone decides the base")
        rc, text = self.run_main(["--repo", r.dir, "--upstream", "origin/main"])
        self.assertTrue(self.undoes_main_revert(text),
                        "premise: --upstream origin/main still runs and finds the revert of Q. Output: %r" % text)
        self.assertEqual([l for l in text.splitlines() if l.startswith("silent-undo: base:")], [],
                         "--upstream origin/main printed a base line, so the base was not the flag's alone. Output: %r" % text)

    def test_no_flag_reports_a_line_only_the_base_added_that_a_merge_drops(self):
        r = self.stacked_merge_drop()
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/feat1",
                         "premise: feat2 does not track its base origin/feat1")
        _, text = self.run_main(["--repo", r.dir, "--upstream", "origin/feat1"])
        self.assertIn("- P2", text, "premise: against its base origin/feat1, the merge drops P2. Output: %r" % text)
        rc, text = self.run_main(["--repo", r.dir])
        self.assertIn("- P2", text, "no --upstream: the merge dropped P2, a line only the base holds, and nothing reported it")
        self.assertEqual(rc, 1, "no --upstream: the run did not exit 1 on the dropped P2. Output: %r" % text)

    def test_explicit_upstream_main_still_judges_a_stacked_branch_against_main(self):  # control
        r = self.stacked_revert()
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/feat1",
                         "premise: feat2 tracks origin/feat1, so the flag alone decides the base")
        rc, text = self.run_main(["--repo", r.dir, "--upstream", "origin/main"])
        self.assertEqual(rc, 1, "--upstream origin/main: the run no longer fails on the revert of Q. Output: %r" % text)
        self.assertTrue(any("undoing" in l and "main adds Q" in l for l in self.findings(text)),
                        "--upstream origin/main: the revert of Q is no longer reported")

    def test_no_flag_on_a_branch_based_on_main_reports_what_explicit_main_reports(self):  # control
        r = self.based_on_main()
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/main",
                         "premise: the branch tracks origin/main")
        rc_flag, text_flag = self.run_main(["--repo", r.dir, "--upstream", "origin/main"])
        self.assertIn("- K1", text_flag, "premise: against origin/main, the merge drops K1. Output: %r" % text_flag)
        rc, text = self.run_main(["--repo", r.dir])
        self.assertEqual((rc, self.findings(text)), (rc_flag, self.findings(text_flag)),
                         "no --upstream on a branch based on main differs from --upstream origin/main")

    def test_no_flag_with_no_base_found_prints_the_base_it_used(self):
        r = self.no_base()
        self.assertEqual(r.sh("config", "--get", "branch.solo.merge", ok=False), "",
                         "premise: solo tracks no upstream")
        rc, text = self.run_main(["--repo", r.dir])
        self.assertEqual(rc, 0, "no base found: a clean branch exits %d. Output: %r" % (rc, text))
        self.assertTrue(self.named_base(text), "no base found: the run did not print the base it used (origin/main). Output: %r" % text)

    def test_a_branch_that_tracks_its_own_pushed_copy_is_judged_against_main(self):
        r = self.own_copy()
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/selfb",
                         "premise: selfb does not track its own pushed copy origin/selfb")
        _, text = self.run_main(["--repo", r.dir, "--upstream", "origin/main"])
        self.assertIn("- K1", text, "premise: against origin/main, the merge drops K1. Output: %r" % text)
        rc, text = self.run_main(["--repo", r.dir])
        self.assertIn("- K1", text, "no --upstream: the branch's own pushed copy was taken as its base, so K1's drop was not judged. "
                                    "Output: %r" % text)
        self.assertTrue(self.named_base(text), "no --upstream: no printed base line names origin/main. Output: %r" % text)

    def test_a_branch_pushed_under_another_name_is_judged_against_main(self):
        r = self.pushed_as_other_name("foo", "bar")
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/bar",
                         "premise: foo does not track its pushed copy origin/bar")
        _, text = self.run_main(["--repo", r.dir, "--upstream", "origin/main"])
        self.assertTrue(self.undoes_main_revert(text),
                        "premise: against origin/main, the pushed copy undoes main's revert of Q. Output: %r" % text)
        _, text = self.run_main(["--repo", r.dir])
        self.assertTrue(self.undoes_main_revert(text),
                        "no --upstream: foo was judged against its old copy origin/bar, not origin/main. Output: %r" % text)

    def test_a_tag_named_like_a_stacked_branch_does_not_hide_its_base(self):
        r = self.stacked_merge_drop()
        r.sh("tag", "feat2")  # a tag of the branch's own name, at its head
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/feat1",
                         "premise: feat2 does not track its base origin/feat1")
        self.assertNotEqual(r.sh("rev-parse", "--verify", "-q", "refs/tags/feat2", ok=False), "",
                            "premise: the tag feat2 exists")
        _, text = self.run_main(["--repo", r.dir, "--upstream", "origin/feat1"])
        self.assertIn("- P2", text, "premise: against its base origin/feat1, the merge drops P2. Output: %r" % text)
        rc, text = self.run_main(["--repo", r.dir])
        self.assertIn("- P2", text, "no --upstream: with a tag named feat2, the base origin/feat1 was not used. Output: %r" % text)

    def test_a_gone_upstream_is_named_as_gone_and_judged_against_main(self):
        r = self.gone_upstream()
        self.assertEqual(r.sh("config", "--get", "branch.feat2.merge"), "refs/heads/feat1",
                         "premise: feat2 keeps its merge key")
        self.assertEqual(r.sh("rev-parse", "--verify", "-q", "refs/remotes/origin/feat1", ok=False), "",
                         "premise: origin/feat1 is pruned")
        rc, text = self.run_main(["--repo", r.dir])
        self.assertTrue([l for l in self.named_base(text) if "gone" in l],
                        "no --upstream: the printed base line does not say the upstream is gone. Output: %r" % text)
        self.assertTrue(self.undoes_main_revert(text),
                        "no --upstream: a gone upstream was not judged against origin/main. Output: %r" % text)

    def test_a_same_name_branch_ahead_of_its_own_copy_is_judged_against_main(self):
        r = self.pushed_as_other_name("foo", "foo", publish=False)
        self.assertEqual(r.sh("rev-parse", "--abbrev-ref", "@{u}"), "origin/foo",
                         "premise: foo does not track its own copy origin/foo")
        self.assertNotEqual(r.sh("rev-parse", "HEAD"), r.sh("rev-parse", "origin/foo"),
                            "premise: foo's tip is not its own copy's tip, so the local merge is ahead of the copy")
        _, text = self.run_main(["--repo", r.dir, "--upstream", "origin/main"])
        self.assertTrue(self.undoes_main_revert(text),
                        "premise: against origin/main, the local merge undoes main's revert of Q. Output: %r" % text)
        _, text = self.run_main(["--repo", r.dir])
        self.assertTrue(self.named_base(text),
                        "no --upstream: the base is not origin/main, so the own copy was taken as the base. Output: %r" % text)
        self.assertTrue(self.undoes_main_revert(text),
                        "no --upstream: the revert of Q, undone by the local merge, was not caught. Output: %r" % text)


# ------------------------------------------------------------------ lost quotes and Mistake/Harm lines


def units(text):
    """The units of a file as the lost-quote read takes them: paragraphs, split on blank lines."""
    return [u.strip() for u in text.split("\n\n") if u.strip()]


def owner_dated(unit):
    """True when the imported owner-date regexes read `unit` as dated: the check's own readers, never a copy."""
    return bool(QF._OWNER_DATE.search(unit) or AC.OWNER_CITE.search(unit))


def record(title, home, *units_):
    """A record file: its title, its Home: line, then each unit as a paragraph."""
    return "\n\n".join(["# " + title, "Home: " + home] + list(units_)) + "\n"


class LostQuote(unittest.TestCase):
    """A range that deletes a record keeps the record's owner quotes and its Mistake/Harm lines, or the check is red
    (decision silent-undo-check-design). Each case first reads the fixture's old record, so the unit it probes is reached."""

    QUOTE = "Keep the ruled store whole across every merge."
    OWNER = '- owner, 2026-11-20 14:46 CST: "%s"' % QUOTE
    MISTAKE = "Mistake: the agent pushed a red commit to main."
    HARM = "Harm: main stayed red for an hour."
    KEEP = "docs/decisions/keep-store.md"
    COPY = "docs/decisions/copy-keep.md"
    CURLY = "docs/decisions/curly-keep.md"
    SHORT = "docs/decisions/short-keep.md"
    ECHO = "docs/decisions/echo-rule.md"
    PLACEHOLDER = "docs/decisions/placeholder-rule.md"
    RULE = "docs/decisions/rule-keep.md"
    GUARD = "docs/decisions/guard-keep.md"
    HOME = "hooks/keep_store.py"
    GUARD_HOME = "hooks/guard_keep.py"
    GUARD_FORM = "docs/decisions/guard-form.md"
    STRAY = "docs/decisions/stray-quote.md"
    DESK = "docs/decisions/desk-note.md"
    FENCED = "docs/decisions/fence-open.md"
    NESTED = "docs/decisions/nested-quote.md"
    KEPT_ENTRY = "docs/decisions/kept-entry.md"
    HEADED = "docs/decisions/heading-quote.md"
    OPENER = "docs/decisions/stray-opener.md"
    KEPT_QUOTE = "docs/decisions/kept-quote.md"

    def setUp(self):
        self.r = Repo(origin_head=True)
        self.add_main({
            self.KEEP: record("Keep the ruled store whole", self.HOME, self.OWNER),
            self.HOME: '"""Keeps the ruled store whole."""\n\nKEEP = 1\n',
            self.GUARD: record("Guard keeps main green", self.GUARD_HOME, self.MISTAKE, self.HARM),
            self.GUARD_HOME: "GUARD = 1\n",
            "CLAUDE.md": "# Rules\n\nSpeak plainly.\n",
            "docs/decisions/older-rule.md": record("Older rule", "rule:speak-plainly",
                                                   '- owner, 2026-11-01 09:00 CST: "Old text."'),
            "docs/decisions/newer-rule.md": record("Newer rule", "rule:speak-plainly",
                                                   '- owner, 2026-11-25 10:00 CST: "New text."'),
        }, "base")

    def add_main(self, files, msg):
        """Commits `files` to main, then a filler commit, and pushes: the base the case's branch is cut from. The filler
        is the fork commit, so the reversal read, which takes the fork commit, never reads the commit that added a record."""
        for path, text in files.items():
            self.r.put(path, text)
        self.r.commit(msg)
        self.r.put("fork.txt", msg + "\n")
        self.base = self.r.commit("fork point after " + msg)
        self.r.push()

    def pr(self, delete=None, edits=None, msg="drop the record"):
        """Branch pr1 from main: deletes `delete` (default: the lost-quote record), writes `edits`, commits `msg`."""
        r = self.r
        r.sh("checkout", "-q", "-b", "pr1")
        for path in ((self.KEEP,) if delete is None else delete):
            r.sh("rm", "-q", path)
        for path, text in (edits or {}).items():
            r.put(path, text)
        r.commit(msg)

    def excuse(self, slug, path=None):
        """A commit message whose last paragraph excuses the deleted record with `superseded by <slug>`."""
        return "drop the record\n\nDrops-lines: %s -- superseded by %s" % (path or self.KEEP, slug)

    def reached(self, path, probe, dated=True):
        """Scope before subject (P7): the range deletes `path`, and its old text holds `probe` in one unit. `dated`
        True: that unit carries an owner date; False: it carries none; None: the case asserts no date."""
        r = self.r
        self.assertEqual(r.sh("diff", "--name-status", self.base, "HEAD", "--", path), "D\t" + path,
                         "the range does not delete %s, so the case probes nothing" % path)
        hit = [u for u in units(r.sh("show", "%s:%s" % (self.base, path))) if probe in u]
        self.assertTrue(hit, "the old record of %s holds no unit with %r" % (path, probe))
        if dated is not None:
            self.assertEqual(owner_dated(hit[0]), dated, "the unit with %r has the wrong owner-date reading" % probe)

    def flagged(self, path, got, cause):
        self.assertTrue([p for p in got if p.startswith(path + ":")],
                        "%s: the read let %s through, verdict %r" % (cause, path, got))

    def clean(self, got, cause):
        self.assertEqual(got, [], "%s: the read flagged a case its rule allows, verdict %r" % (cause, got))

    # red: the range loses a protected unit

    def test_a_lost_owner_quote_is_red(self):
        self.pr()
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "the quote is in no surviving file")

    def test_a_quote_missing_from_the_home_file_is_red(self):
        self.pr(edits={"hooks/other_keep.py": '# owner, 2026-11-20 14:46 CST: "%s"\n\nOTHER = 2\n' % self.QUOTE})
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "the quote sits in a code file that is not the record's Home file")

    def test_a_short_quote_with_no_matching_date_is_red(self):
        self.add_main({self.SHORT: record("Short", self.HOME, '- owner, 2026-11-20 14:46 CST: "Keep it."')},
                      "add a short record")
        self.pr(delete=(self.SHORT,), edits={self.ECHO: record("Echo", self.HOME, '- owner, 2026-11-25 10:00 CST: "Keep it."')})
        self.reached(self.SHORT, "Keep it.")
        self.flagged(self.SHORT, self.r.verdict(), "a two-word quote survives only in a unit with another date")

    def test_a_quote_surviving_only_in_the_records_index_is_red(self):
        self.pr(edits={"docs/records.md": "# Records\n\n%s\n" % self.OWNER})
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "the quote survives only in docs/records.md, an index, not a record")

    def test_a_quote_surviving_only_in_a_note_is_red(self):
        self.pr(edits={"docs/notes/keep-note.md": '- keep-note: owner, 2026-11-20 14:46 CST: "%s"\n' % self.QUOTE})
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "the quote survives only in a note, which is not a record")

    def test_a_quote_surviving_only_in_a_test_is_red(self):
        self.pr(edits={"lint/test_keep_store.py": 'QUOTE = "%s"\n' % self.QUOTE})
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "the quote survives only in a test, which is not a record")

    def test_a_quote_surviving_only_in_another_file_the_range_deletes_is_red(self):
        self.add_main({self.COPY: record("Copy", self.HOME, self.OWNER)}, "add a copy")
        self.pr(delete=(self.KEEP, self.COPY))
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "the only other copy of the quote is in a file the range deletes too")

    def test_a_plain_drops_lines_reason_does_not_excuse_a_lost_quote_is_red(self):
        self.pr(msg="drop the record\n\nDrops-lines: %s -- cleanup" % self.KEEP)
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "a plain Drops-lines reason excused a lost quote")

    def test_a_guard_record_whose_mistake_line_is_not_in_its_home_is_red(self):
        self.pr(delete=(self.GUARD,))
        self.reached(self.GUARD, self.MISTAKE, dated=None)
        self.flagged(self.GUARD, self.r.verdict(), "a guard's Mistake line has no copy in its Home file")

    def test_a_guard_record_whose_harm_line_is_not_in_its_home_is_red(self):
        self.add_main({self.GUARD_HOME: '"""Guard.\n\n%s\n"""\n\nGUARD = 1\n' % self.MISTAKE}, "home keeps the mistake")
        self.pr(delete=(self.GUARD,))
        self.reached(self.GUARD, self.HARM, dated=None)
        self.flagged(self.GUARD, self.r.verdict(), "a guard's Harm line has no copy in its Home file, though its Mistake line has one")

    def test_a_superseded_by_excuse_naming_a_missing_record_is_red(self):
        self.pr(msg=self.excuse("no-such-rule"))
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "the superseded-by excuse names a record that is not on the merged tree")

    def test_a_superseded_by_excuse_naming_an_older_record_is_red(self):
        self.pr(msg=self.excuse("older-rule"))
        self.reached(self.KEEP, self.QUOTE)
        self.flagged(self.KEEP, self.r.verdict(), "the superseded-by excuse names a record older than the one it excuses")

    # green: the rule's own allowed cases

    def test_a_quote_rewrapped_in_another_record_passes(self):
        self.pr(edits={"docs/decisions/wrapped-rule.md": record(
            "Wrapped", self.HOME, '- owner, 2026-11-20 14:46 CST: "Keep the ruled store whole\n  across every merge."')})
        self.reached(self.KEEP, self.QUOTE)
        self.clean(self.r.verdict(), "a quote rewrapped in a kept record")

    def test_a_curly_quoted_span_surviving_with_straight_quotes_passes(self):
        curly = "“%s”" % self.QUOTE
        self.add_main({self.CURLY: record("Curly", self.HOME, "- owner, 2026-11-20 14:46 CST: " + curly)}, "add a curly record")
        self.pr(delete=(self.CURLY,), edits={"docs/decisions/straight-rule.md": record("Straight", self.HOME, self.OWNER)})
        self.reached(self.CURLY, curly)
        self.clean(self.r.verdict(), "a curly-quoted span whose straight-quoted copy survives")

    def test_a_quote_in_the_home_file_docstring_passes(self):
        self.pr(edits={self.HOME: '"""Keeps the ruled store whole.\n\n%s\n"""\n\nKEEP = 1\n' % self.OWNER})
        self.reached(self.KEEP, self.QUOTE)
        self.clean(self.r.verdict(), "a quote in the Home file's docstring")

    def test_the_challenger_placeholder_with_no_date_passes(self):
        self.add_main({self.PLACEHOLDER: record("Placeholder", self.HOME, 'Use "Challenger" as the stand-in name in the example.')},
                      "add a placeholder record")
        self.pr(delete=(self.PLACEHOLDER,))
        self.reached(self.PLACEHOLDER, '"Challenger"', dated=False)
        self.clean(self.r.verdict(), "the Challenger placeholder, which carries no date, was read as an owner quote")

    def test_a_valid_superseded_by_excuse_passes(self):
        self.pr(msg=self.excuse("newer-rule"))
        self.reached(self.KEEP, self.QUOTE)
        self.assertIn("2026-11-25", self.r.sh("show", "HEAD:docs/decisions/newer-rule.md"),
                      "the excused record lost its later owner date")
        self.clean(self.r.verdict(), "a superseded-by excuse naming a later record")

    def test_an_edit_with_no_file_deleted_passes(self):
        self.pr(delete=(), edits={self.KEEP: record("Keep the store", self.HOME, '- owner, 2026-11-20 14:46 CST: "Keep the store."')})
        self.assertEqual(self.r.sh("diff", "--name-status", self.base, "HEAD", "--", self.KEEP), "M\t" + self.KEEP,
                         "the case edits no deletion, so it probes nothing")
        self.assertIn(self.QUOTE, self.r.sh("show", "%s:%s" % (self.base, self.KEEP)), "the old record lost its quote")
        self.clean(self.r.verdict(), "an edit that drops a quote from a kept file")

    def test_a_mistake_line_moved_into_the_home_docstring_passes(self):
        self.pr(delete=(self.GUARD,), edits={self.GUARD_HOME: '"""Guard keeps main green.\n\n%s\n\n%s\n"""\n\nGUARD = 1\n' % (self.MISTAKE, self.HARM)})
        self.reached(self.GUARD, self.MISTAKE, dated=None)
        self.clean(self.r.verdict(), "a guard's Mistake and Harm lines moved into its Home file's docstring")

    def test_a_home_rule_anchor_with_the_quote_in_claude_md_passes(self):
        self.add_main({self.RULE: record("Rule keep", "rule:speak-plainly", self.OWNER)}, "add a rule-homed record")
        self.pr(delete=(self.RULE,), edits={"CLAUDE.md": "# Rules\n\nSpeak plainly.\n\n%s\n" % self.OWNER})
        self.reached(self.RULE, self.QUOTE)
        self.assertIn("Home: rule:speak-plainly", self.r.sh("show", "%s:%s" % (self.base, self.RULE)),
                      "the case's record is not homed on a rule anchor")
        self.clean(self.r.verdict(), "a rule-anchored record whose quote survives in CLAUDE.md")

    def test_a_short_quote_with_a_matching_date_passes(self):
        self.add_main({self.SHORT: record("Short", self.HOME, '- owner, 2026-11-20 14:46 CST: "Keep it."')}, "add a short record")
        self.pr(delete=(self.SHORT,), edits={self.ECHO: record("Echo", self.HOME, '- owner, 2026-11-20 09:30 CST: "Keep it."')})
        self.reached(self.SHORT, "Keep it.")
        self.clean(self.r.verdict(), "a short quote whose surviving unit shares its date")

    # A kept quote reads the same on both sides: a code span inside it is part of the quote.

    SPANNED = "docs/decisions/spanned-keep.md"
    MOVED = "docs/decisions/moved-keep.md"

    def moved_case(self, quote, kept=None):
        """A record with `quote`, renamed to MOVED; `kept` is the quote at the new name (default: unchanged)."""
        text = record("Spanned", self.HOME, '- owner, 2026-11-20 14:46 CST: "%s"' % quote)
        self.add_main({self.SPANNED: text}, "add a spanned record")
        self.pr(delete=(self.SPANNED,), edits={self.MOVED: text if kept is None else text.replace(quote, kept)})
        self.reached(self.SPANNED, quote.split("`")[0].strip())

    def test_a_renamed_record_whose_quote_spans_a_code_span_passes(self):
        self.moved_case("Merge with `merge N --confirm` and never by hand.")
        self.clean(self.r.verdict(), "a pure rename of a quote that spans a code span")

    def test_a_renamed_record_whose_quote_ends_on_a_code_span_passes(self):
        self.moved_case("Merge only with `merge N --confirm`")
        self.clean(self.r.verdict(), "a pure rename of a quote that ends on a code span")

    def test_a_renamed_record_whose_short_quote_holds_a_code_span_passes(self):
        self.moved_case("Use `merge` now.")
        self.clean(self.r.verdict(), "a pure rename of a short quote that holds a code span")

    def test_a_renamed_record_that_changes_the_code_span_in_a_quote_is_red(self):
        self.moved_case("Merge with `merge N --confirm` and never by hand.", kept="Merge with `gh pr merge` and never by hand.")
        self.flagged(self.SPANNED, self.r.verdict(), "the code span inside the quote changed")

    def test_a_renamed_record_that_drops_a_quote_with_a_code_span_is_red(self):
        self.moved_case("Merge with `merge N --confirm` and never by hand.", kept="Nothing.")
        self.flagged(self.SPANNED, self.r.verdict(), "the quote is gone from the renamed record")

    def test_a_dropped_quote_that_ends_on_a_code_span_is_red(self):
        self.moved_case("Merge only with `merge N --confirm`", kept="Nothing.")
        self.flagged(self.SPANNED, self.r.verdict(), "a quote that ends on a code span is gone")

    def test_a_quote_mark_inside_a_code_span_opens_no_quote(self):
        self.add_main({self.SPANNED: record("Spanned", self.HOME, '- owner, 2026-11-20 14:46 CST: run `echo "a b c"` once.')},
                      "add a record with a mark in a code span")
        self.pr(delete=(self.SPANNED,))
        self.clean(self.r.verdict(), "a quoted argument inside a code span was read as an owner quote")

    # Guard forms the read must take, survivors wrapped over comment lines, a stray quote, an unclosed fence.

    def guard_form_case(self, probe, cause, *units_):
        """A guard record whose units are `units_`, in a guard form, deleted; its Home file holds none of them."""
        self.add_main({self.GUARD_FORM: record("Guard it stops", self.GUARD_HOME, *units_)}, "add a guard record")
        self.pr(delete=(self.GUARD_FORM,))
        self.reached(self.GUARD_FORM, probe, dated=None)
        self.flagged(self.GUARD_FORM, self.r.verdict(), cause)

    def test_a_mistake_it_stops_label_loss_is_red(self):
        unit = "Mistake it stops: the agent pushed a red commit to main."
        self.guard_form_case(unit, "a guard's `Mistake it stops:` unit is in no surviving place", unit)

    def test_a_mistake_it_guards_label_loss_is_red(self):
        unit = "Mistake it guards: the agent pushed a red commit to main."
        self.guard_form_case(unit, "a guard's `Mistake it guards:` unit is in no surviving place", unit)

    def test_a_harm_it_stops_heading_loss_is_red(self):
        # the form of docs/decisions/two-worktrees-one-branch.md: a `## Harm it stops` heading, then its text
        text = "A commit from the stale tree reverts work silently, and the diff looks like a normal edit."
        self.guard_form_case(text, "a guard's `## Harm it stops` text is in no surviving place", "## Harm it stops", text)

    def test_a_bold_mistake_label_loss_is_red(self):
        unit = "**Mistake**: the agent pushed a red commit to main."
        self.guard_form_case(unit, "a guard's bold `**Mistake**:` unit is in no surviving place", unit)

    def test_a_mistake_label_after_a_sentence_loss_is_red(self):
        unit = "Main went red for an hour. Mistake: the agent pushed a red commit to main."
        self.guard_form_case(unit, "a guard's Mistake label after a sentence is in no surviving place", unit)

    def test_a_mistake_line_wrapped_in_home_comments_passes(self):
        self.pr(delete=(self.GUARD,), edits={self.GUARD_HOME: "# Guard keeps main green.\n#\n# Mistake: the agent pushed a red\n"
                                                              "# commit to main.\n#\n# Harm: main stayed red for an hour.\n\nGUARD = 1\n"})
        self.reached(self.GUARD, self.MISTAKE, dated=None)
        self.clean(self.r.verdict(), "a Mistake line wrapped over the Home file's comment lines")

    def test_an_owner_quote_wrapped_in_home_comments_passes(self):
        self.pr(edits={self.HOME: '# owner, 2026-11-20 14:46 CST: "Keep the ruled store\n# whole across every merge."\n\nKEEP = 1\n'})
        self.reached(self.KEEP, self.QUOTE)
        self.clean(self.r.verdict(), "a 3+ word owner quote wrapped over the Home file's comment lines")

    def test_a_stray_quote_does_not_hide_the_owner_quote_after_it_is_red(self):
        # the stray inch mark pairs with the quote's opening mark, so the span it makes is a text that a kept record holds
        quote = "Keep the desk monitor wide at all times."  # its own quote: no kept record holds it
        self.add_main({
            self.STRAY: record("Stray quote", self.HOME, '- owner, 2026-11-20 14:46 CST: the 5" monitor, the one on the desk, is "%s"' % quote),
            self.DESK: record("Desk note", self.HOME, "The monitor, the one on the desk, is the wide one."),
        }, "add a stray-quote record")
        self.pr(delete=(self.STRAY,))
        self.reached(self.STRAY, quote)
        self.assertIn('5"', self.r.sh("show", "%s:%s" % (self.base, self.STRAY)), "the case lost its stray inch mark")
        self.flagged(self.STRAY, self.r.verdict(), "a stray quote hid the owner quote after it")

    def test_an_unclosed_code_fence_does_not_hide_a_later_owner_quote_is_red(self):
        quote = "Close every fence before the owner speaks."  # its own quote: no kept record holds it
        self.add_main({self.FENCED: "# Fence left open\n\nHome: hooks/keep_store.py\n\n```\nx = 1\n\n"
                                    '- owner, 2026-11-20 14:46 CST: "%s"\n' % quote},
                      "add a record with an unclosed fence")
        self.pr(delete=(self.FENCED,))
        self.reached(self.FENCED, quote)
        self.flagged(self.FENCED, self.r.verdict(), "an unclosed code fence hid the owner quote after it")

    def test_a_nested_quote_loses_its_outer_span_is_red(self):
        # the form of docs/decisions/auto-mode-owner-acts.md: an outer quote with an inner pair of marks; the inner entry name survives
        outer = 'Amend settings.json autoMode.allow entry "Merge Tool Read Checks" now, without the refusal words'
        self.add_main({
            self.NESTED: record("Nested quote", self.HOME, '- owner, 2026-11-15 11:30 CST: "%s"' % outer),
            self.KEPT_ENTRY: record("Kept entry", self.HOME, 'The entry "Merge Tool Read Checks" stays.'),
        }, "add a nested-quote record")
        self.pr(delete=(self.NESTED,))
        self.reached(self.NESTED, outer)
        self.flagged(self.NESTED, self.r.verdict(), "a nested quote lost its outer span, and only the inner span was read")

    def guard_mistake_case(self, unit, cause):
        self.guard_form_case(unit, cause, unit)

    def test_a_mistake_with_a_date_label_loss_is_red(self):
        unit = "Mistake, 2026-11-20: the agent pushed a red commit to main."
        self.guard_mistake_case(unit, "a guard's `Mistake, <date>:` unit is in no surviving place")

    def test_a_mistake_reported_label_loss_is_red(self):
        unit = "Mistake, reported: the agent pushed a red commit to main."
        self.guard_mistake_case(unit, "a guard's `Mistake, reported:` unit is in no surviving place")

    def test_a_mistake_dated_in_words_loss_is_red(self):
        # the form of docs/decisions/gh-api-budget.md, line 19
        unit = "Mistake, Nov 24, 2026: every merge-tool PR read read unknown."
        self.guard_mistake_case(unit, "a guard's `Mistake, <date in words>:` unit is in no surviving place")

    def test_a_heading_directly_above_an_owner_quote_loss_is_red(self):
        # the owner line is a paragraph, not a list item: only the heading's own unit keeps it from being hidden under the heading
        quote = "Keep the desk lamp off during reviews."
        self.add_main({self.HEADED: "# Heading case\n\nHome: %s\n\n## Keep the store\nowner, 2026-11-20 14:46 CST: \"%s\"\n"
                                    % (self.HOME, quote)}, "add a heading-above-quote record")
        self.pr(delete=(self.HEADED,))
        self.reached(self.HEADED, quote)
        self.flagged(self.HEADED, self.r.verdict(), "a heading directly above an owner quote hid the quote")

    def test_a_stray_opener_before_a_real_quote_loss_is_red(self):
        quote = "Keep the hall light on until nine."
        self.add_main({self.OPENER: record("Stray opener", self.HOME, '- owner, 2026-11-20 14:46 CST: a "stray "%s"' % quote)},
                      "add a stray-opener record")
        self.pr(delete=(self.OPENER,))
        self.reached(self.OPENER, quote)
        self.flagged(self.OPENER, self.r.verdict(), "a stray opener before a real quote hid the quote")

    def test_a_stray_opener_before_a_real_quote_that_survives_passes(self):
        quote = "Keep the hall light on until nine."
        self.add_main({
            self.OPENER: record("Stray opener", self.HOME, '- owner, 2026-11-20 14:46 CST: a "stray "%s"' % quote),
            self.KEPT_QUOTE: record("Kept quote", self.HOME, "The hall rule stands: %s" % quote),
        }, "add a stray-opener record and a kept copy of its quote")
        self.pr(delete=(self.OPENER,))
        self.reached(self.OPENER, quote)
        self.clean(self.r.verdict(), "a stray opener before a real quote that a kept record holds")


class ShardWiring(unittest.TestCase):
    """SILENT_UNDO_SHARD=<i>/<n> is read by this file's entry point, as MERGE_SHARD is by merge/test_merge.py. A bad value fails
    loudly and runs nothing."""

    ONE_TEST = "Scanner.test_none_of_the_twenty_own_lines_is_flagged"  # one fast case, named by -k

    def run_one(self, shard):
        env = {k: v for k, v in os.environ.items() if k != "SILENT_UNDO_SHARD"}  # the caller's value never reaches the child
        if shard is not None:
            env["SILENT_UNDO_SHARD"] = shard
        return subprocess.run([sys.executable, os.path.abspath(__file__), "-k", self.ONE_TEST],
                              capture_output=True, text=True, env=env)

    def test_a_bad_shard_value_fails_loudly_and_runs_nothing(self):
        # Named failure: the entry point ignores SILENT_UNDO_SHARD, so 2/1 runs the test and exits 0 with a "Ran " line.
        # The unset control first: the -k pattern must match one case, or the subject below is red for the wrong reason.
        control = self.run_one(None)
        self.assertEqual(control.returncode, 0, "no shard value: the one case did not pass: " + control.stdout + control.stderr)
        self.assertIn("Ran 1 test", control.stdout + control.stderr, "the -k pattern matched no single case")
        r = self.run_one("2/1")
        self.assertNotEqual(r.returncode, 0, "SILENT_UNDO_SHARD=2/1 exited 0: " + r.stdout + r.stderr)
        self.assertIn("SILENT_UNDO_SHARD", r.stdout + r.stderr, "the shard error does not name SILENT_UNDO_SHARD")
        self.assertNotIn("Ran ", r.stdout + r.stderr, "SILENT_UNDO_SHARD=2/1 ran tests")


if __name__ == "__main__":
    unittest.main(testLoader=shard_loader("SILENT_UNDO_SHARD"))
