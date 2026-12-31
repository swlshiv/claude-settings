"""Fixture suite for a pull request's `Step:` lines and the close that files them. Run:
python3 skills/roadmap/test_step_line.py

The record is decision stalled-steps, "Each pull request says done or what is left". The interface under test:

step_line.parse(body) -> (lines, bad). `lines` is one dict per valid line, in body order:
{"id": str or None, "kind": "done" | "left" | "none", "who": "session" | "owner" | "trial" | None,
"text": str, "covers": int or None}. `bad` is each `Step:` line that has none of the forms.

build.settle(repo, slug, main_branch="main") -> {"why": None or "unknown (...)", "noLine": [pull number]}. It edits
the step files and the mark, roadmap/data/meta/settled.json {"since": ISO time}, in the record-branch checkout `repo`.
It commits nothing. A step it files holds `settled` (the pull numbers it took) and, while something is left,
`wait` {"who", "text", "pr"}.

The fixtures come from test_build.py, and GitHub is its faked rest_get seam.
"""
import json
import os
import pathlib
import sys
import unittest
import urllib.parse
from unittest import mock

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import step_line  # noqa: E402
import test_build  # noqa: E402  the one home of the upkeep fixture (make_repo, UpkeepFixture)

build = test_build.build
SINCE = "2026-01-01T00:00:00Z"
MARK = "roadmap/data/meta/settled.json"


def setUpModule():
    # Fixture.setUp takes its folder from test_build.RUN_FOLDER, which only test_build's own module hooks set.
    test_build.setUpModule()


def tearDownModule():
    test_build.tearDownModule()


def line(sid, kind, text, who=None, covers=None):
    return {"id": sid, "kind": kind, "who": who, "text": text, "covers": covers}


class ParseStepLines(unittest.TestCase):
    def test_each_form_is_read(self):
        body = ("Summary.\n\n"
                "Step: c1 done: test_a passes\n"
                "Step: c2 done: test_b passes covers #12\n"
                "Step: c3 left session: the other half\n"
                "Step: c4 left owner: pick a colour\n"
                "Step: c5 left trial: try it on the phone\n"
                "Step: none: a typo fix")
        self.assertEqual(step_line.parse(body), ([
            line("c1", "done", "test_a passes"),
            line("c2", "done", "test_b passes", covers=12),
            line("c3", "left", "the other half", who="session"),
            line("c4", "left", "pick a colour", who="owner"),
            line("c5", "left", "try it on the phone", who="trial"),
            line(None, "none", "a typo fix"),
        ], []))

    def test_comment_openers_and_a_lone_quote_in_the_text_are_kept(self):
        text = "Don't count `// a`, `/* b` or # c in \"d"
        self.assertEqual(step_line.parse("Step: c1 done: %s\nStep: c2 left session: %s" % (text, text))[0],
                         [line("c1", "done", text), line("c2", "left", text, who="session")])

    def test_a_malformed_line_is_returned_as_bad(self):
        bad = ["Step: c1", "Step: c1 done:", "Step: c1 left: rest", "Step: c1 left nobody: rest",
               "Step: c1 left owner:", "Step: none:", "Step: c1 finished: yes"]
        self.assertEqual(step_line.parse("\n".join(bad + ["Step: c2 done: ok"])), ([line("c2", "done", "ok")], bad))

    def test_a_commented_or_fenced_template_line_is_not_read(self):
        body = ("<!--\nStep: c1 done: commented\n-->\n\n"
                "```\nStep: c2 done: fenced\n\nStep: c3 done: fenced too\n```\n\n"
                "Step: c4 done: real\n\n"
                "\U0001f916 Generated with [Claude Code](https://claude.com/claude-code)")
        self.assertEqual(step_line.parse(body), ([line("c4", "done", "real")], []))

    def test_a_body_with_no_line_or_no_body_reads_empty_and_a_line_still_reads(self):
        self.assertEqual([step_line.parse(None), step_line.parse(""), step_line.parse("Next step: ship."), step_line.parse("Step: c1 done: ok")[0]],
                         [([], []), ([], []), ([], []), [line("c1", "done", "ok")]])


class Settle(test_build.UpkeepFixture):
    def setUp(self):
        super().setUp()
        token = mock.patch.dict("os.environ", {"GH_TOKEN": "t"})
        token.start()
        self.addCleanup(token.stop)
        self.set_mark(SINCE)

    # fixture helpers: each commits, so a later settle finds no uncommitted step
    def commit_all(self):
        test_build.git(self.repo, "add", "-A")
        test_build.git(self.repo, "commit", "-q", "--allow-empty", "-m", "record")

    def set_mark(self, since):
        (self.repo / MARK).write_text(json.dumps({"since": since}), encoding="utf-8")
        self.commit_all()

    def steps(self, **steps):
        for sid, fields in steps.items():
            self.write_step(sid, dict(test_build.STEP, **fields))
        self.commit_all()

    def step(self, sid):
        return json.loads((self.data / "steps" / (sid + ".json")).read_text(encoding="utf-8"))

    def files(self):
        """The bytes of every step file and of the mark."""
        paths = sorted((self.data / "steps").iterdir()) + [self.repo / MARK]
        return {p.name: p.read_bytes() for p in paths}

    def pull(self, number, body, day=1, merged=True, base="main", title=None, branch=None, month=2):
        at = "2026-%02d-%02dT00:00:00Z" % (month, day)
        row = self.rest_draft(number, branch or "lane/x%d" % number, title=title or "pull %d" % number, draft=False)
        row.update(body=body, state="closed", merged_at=at if merged else None, updated_at=at, base={"ref": base})
        return row

    def serve(self, *pulls, fail_page=None):
        """GitHub's closed-pulls list, newest update first, 100 a page."""
        rows = sorted(pulls, key=lambda r: r["updated_at"], reverse=True)

        def reply(url, token):
            page = int(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("page", ["1"])[0])
            if page == fail_page:
                raise test_build.http_error(502)
            return rows[(page - 1) * 100:page * 100], test_build.headers_of()

        self.rest_get.side_effect = reply

    def settle(self, *pulls, **kwargs):
        self.serve(*pulls, **kwargs)
        return build.settle(self.repo, self.SLUG)

    def statuses(self, *ids):
        return [self.step(sid)["status"] for sid in ids]

    def test_done_line_closes_the_step_with_the_proof_in_one_read(self):
        self.steps(c2={})
        result = self.settle(self.pull(7, "Step: c2 done: test_a passes"))
        step = self.step("c2")
        self.assertEqual(step["status"], "done", "a merged done line did not close its step")
        self.assertIn("Done check green on main: #7", step["note"], "the step does not name the pull that closed it")
        self.assertNotEqual(step["updatedAt"], test_build.STEP["updatedAt"], "updatedAt was not moved")
        self.assertEqual(build.done_without_check({"c2": step}), [], "the upkeep row flags the close")
        self.assertEqual(step["settled"], [7], "the step does not record the pull it took")
        self.assertEqual(result, {"why": None, "noLine": []})
        self.assertEqual(self.rest_get.call_count, 1, "a short page costs one GitHub read")
        since = json.loads((self.repo / MARK).read_text(encoding="utf-8"))["since"]
        self.assertGreater(build.zoned_time(since), build.zoned_time(SINCE), "the mark did not move")

    def test_only_a_pull_merged_into_main_since_the_mark_is_taken(self):
        self.steps(c2={}, c3={}, c4={}, c5={})
        self.settle(self.pull(7, "Step: c2 done: ok"),
                    self.pull(8, "Step: c3 done: ok", merged=False),
                    self.pull(9, "Step: c4 done: ok", base="other"),
                    self.pull(6, "Step: c5 done: ok") | {"merged_at": "2025-12-01T00:00:00Z",
                                                                  "updated_at": "2025-12-01T00:00:00Z"})
        self.assertEqual(self.statuses("c2", "c3", "c4", "c5"), ["done", "todo", "todo", "todo"],
                         "c2 merged to main since the mark; c3 closed unmerged, c4 other base, c5 before the mark")

    def test_left_line_blocks_and_the_newest_merge_holds_the_wait(self):
        self.steps(c2={"wait": {"who": "trial", "text": "earlier", "pr": 3}}, c3={}, c4={})
        self.settle(self.pull(12, "Step: c2 left session: twelve", day=1),
                    self.pull(9, "Step: c2 left owner: nine", day=3),
                    self.pull(13, "Step: c3 left session: half\nStep: c3 done: ok"),
                    self.pull(14, "Step: c4 done: ok\nStep: c4 left owner: rest"))
        step = self.step("c2")
        self.assertEqual((step["status"], step.get("wait")),
                         ("blocked", {"who": "owner", "text": "nine", "pr": 9}),
                         "the newest merge's left line is the whole remainder, oldest merge filed first")
        self.assertEqual(sorted(step["settled"]), [9, 12])
        self.assertEqual([(self.step(sid)["status"], (self.step(sid).get("wait") or {}).get("text"))
                          for sid in ("c3", "c4")], [("blocked", "half"), ("blocked", "rest")],
                         "one body's done line closed over its own left line (c3 left first, c4 done first)")

    def test_done_closes_over_another_pulls_wait_only_with_covers(self):
        self.steps(c2={}, c3={})
        self.settle(self.pull(7, "Step: c2 left session: half\nStep: c3 left owner: half", day=1),
                    self.pull(8, "Step: c2 done: ok\nStep: c3 done: ok covers #7", day=2))
        self.assertEqual(self.statuses("c2", "c3"), ["blocked", "done"],
                         "c2's done has no covers #7 and c3's has it")
        self.assertEqual(self.step("c2")["wait"]["pr"], 7, "the wait was lost")
        self.assertFalse(self.step("c3").get("wait"), "a closed step still holds a wait")

    def test_done_on_a_feel_step_waits_for_its_device_trial(self):
        self.steps(c2={"feel": True}, c3={"feel": True, "deviceCheck": {"how": "device", "at": SINCE}})
        self.settle(self.pull(7, "Step: c2 done: ok\nStep: c3 done: ok"))
        self.assertEqual(self.statuses("c2", "c3"), ["blocked", "done"], "c2 has no device trial and c3 has one")

    def test_step_with_parts_closes_when_each_part_is_done_and_no_wait_stands(self):
        held = {"who": "owner", "text": "sign off", "pr": 3}
        self.steps(a={}, b={}, p={"parts": ["a", "b"]},
                   q={"parts": ["a", "b"], "status": "blocked", "wait": held})
        self.settle(self.pull(7, "Step: a done: ok"))
        self.assertEqual(self.statuses("a", "p"), ["done", "todo"], "p closed with part b open")
        self.commit_all()
        self.settle(self.pull(8, "Step: b done: ok", day=2))
        self.assertEqual(self.statuses("b", "p", "q"), ["done", "done", "blocked"],
                         "p has each part done; q holds a wait")
        self.commit_all()
        self.steps(c={"status": "done"}, d={}, r={"parts": ["c", "d"]}, s={"parts": ["c"]})
        self.settle(self.pull(9, "Step: r done: ok\nStep: s done: ok", day=3))
        self.assertEqual(self.statuses("r", "s"), ["todo", "done"],
                         "a done line closed r over its open part d; s has each part done")

    def test_a_repeat_read_changes_no_step(self):
        self.steps(c2={})
        pull = self.pull(7, "Step: c2 done: ok")
        self.settle(pull)
        self.assertEqual(self.statuses("c2"), ["done"], "the first read did not file the line")
        # triage reopens the step, and the same pull is read again
        self.steps(c2=dict(self.step("c2"), status="todo"))
        self.set_mark(SINCE)
        before = self.step("c2")
        self.settle(pull)
        self.assertEqual(self.step("c2"), before, "a pull the step already took was filed again")

    def test_a_failed_read_changes_no_step_and_keeps_the_mark(self):
        self.steps(c2={})
        pulls = [self.pull(7, "Step: c2 done: ok", day=2)]
        pulls += [self.pull(100 + n, "Step: none: x") for n in range(100)]  # page 1 holds 100 rows, #7 among them
        before = self.files()
        result = self.settle(*pulls, fail_page=2)
        self.assertTrue(str(result["why"]).startswith("unknown"), "a failed second page read as known: %r" % result)
        self.assertEqual(self.files(), before, "a partial read changed a step or the mark")
        # control: the same pulls, read whole, are filed
        self.settle(*pulls)
        self.assertEqual(self.statuses("c2"), ["done"], "a whole two-page read did not file the line")

    def test_no_token_reads_unknown_and_changes_nothing(self):
        self.steps(c2={})
        before = self.files()
        with mock.patch.dict("os.environ"):
            del os.environ["GH_TOKEN"]
            result = self.settle(self.pull(7, "Step: c2 done: ok"))
        self.assertTrue(str(result["why"]).startswith("unknown"), "no token read as known: %r" % result)
        self.assertEqual(self.files(), before)

    def test_a_step_with_uncommitted_edits_is_skipped_and_the_mark_kept(self):
        self.steps(c2={}, c3={})
        self.write_step("c2", dict(test_build.STEP, note="triage is typing"))
        mine = (self.data / "steps" / "c2.json").read_bytes()
        mark = (self.repo / MARK).read_bytes()
        self.settle(self.pull(7, "Step: c2 done: ok\nStep: c3 done: ok"))
        self.assertEqual(self.statuses("c3"), ["done"], "a clean step beside it was not filed")
        self.assertEqual((self.data / "steps" / "c2.json").read_bytes(), mine, "an uncommitted edit was written over")
        self.assertEqual((self.repo / MARK).read_bytes(), mark, "the mark moved past a skipped step")

    def test_a_merged_pull_that_names_a_step_with_no_valid_line_is_listed(self):
        self.steps(c2={}, c3={}, c4={}, c5={}, c6={}, c7={}, c8={})
        result = self.settle(self.pull(12, "Step: c6 done: ok\nStep: c8 left: rest"),
                             self.pull(13, "Step: c7 done: ok\nStep: c7 left Session: rest"),
                             self.pull(7, None, branch="lane/c2"),
                             self.pull(8, "Step: c3", title="Fix c3"),
                             self.pull(9, "Step: none: a note only", branch="lane/c4"),
                             self.pull(10, "Step: c5 done: ok", branch="lane/c5"),
                             self.pull(11, "no step here"))
        self.assertNotIn("done", self.statuses("c6", "c7", "c8"),
                         "a body with a malformed Step: line closed a step (c6 beside `left:`, c7 beside `left Session:`)")
        self.assertEqual(sorted(result["noLine"]), [7, 8, 12, 13])
        self.assertEqual(self.statuses("c2", "c3", "c4", "c5"), ["todo", "todo", "todo", "done"])


if __name__ == "__main__":
    unittest.main()
