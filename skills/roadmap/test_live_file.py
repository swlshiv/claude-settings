"""Fixture suite for skills/roadmap/live_file.py, the writer of the build's --live file.
Run: python3 skills/roadmap/test_live_file.py

The command runs in process as a script (runpy), so test_build's seams hold: no case reads the network.
"""
import contextlib
import datetime
import io
import json
import os
import pathlib
import runpy
import subprocess
import sys
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_build as tb  # noqa: E402  the one home of the roadmap fixture repo and the GitHub seam (it sets the lint path)

build = tb.build
COMMAND = HERE / "live_file.py"
SHA = "0123456789abcdef0123456789abcdef01234567"
CREATED = "2026-12-01T08:00:00Z"
URL = "https://github.com/owner/fixture/pull/%d"
BEFORE = "2026-12-20T10:00:00+00:00"  # the command's clock until the pulls read
AFTER = "2026-12-20T10:05:00+00:00"  # the command's clock from the pulls read on
OLD = b"the file of an earlier good run\n"
_NO_TITLE = object()  # a sessions row with no title key
CLOUD = "session_01AbCdEfGhIjKlMnOpQr"
LOCAL = "local_0f8fad5b-d9cb-469f-a165-70867728950e"
BODY = "Words of the description.\n\nhttps://claude.ai/code/%s\n"


def setUpModule():
    tb.setUpModule()


def tearDownModule():
    tb.tearDownModule()


class LiveFileFixture(tb.UpkeepFixture):
    def setUp(self):
        super().setUp()
        folder = pathlib.Path(self.tmp.name)
        self.ledger = folder / "ledger.json"
        self.target = folder / "out" / "live.json"
        self.target.parent.mkdir()

    def pull(self, number, branch, draft=False, body=None):
        """A GitHub list row (rest_draft) with the fields the added keys are read from. body None is GitHub's null."""
        row = self.rest_draft(number, branch, 60, title="title %d" % number, draft=draft)
        row["head"]["sha"] = SHA
        row.update(created_at=CREATED, html_url=URL % number, body=body)
        return row

    def write_ledger(self, value=None):
        if value is None:
            value = {"readAt": tb.iso_ago(1), "rows": [tb.ledger_row(3, "batch"),
                                                       tb.ledger_row(9, "lane round 2", owner="lane")]}
        self.ledger.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")
        return value

    def argv(self):
        return ["--repo", str(self.repo), "--ledger", str(self.ledger), "--out", str(self.target)]

    def command(self):
        """(exit code, stderr) of live_file.py run as __main__ with the three flags."""
        self.assertTrue(COMMAND.is_file(), "skills/roadmap/live_file.py does not exist")
        out, err, code = io.StringIO(), io.StringIO(), 0
        with mock.patch.object(sys, "argv", [str(COMMAND), *self.argv()]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                runpy.run_path(str(COMMAND), run_name="__main__")
            except SystemExit as e:
                code = e.code
        if isinstance(code, str):
            err.write(code)
            code = 1
        return code or 0, err.getvalue()

    def written(self):
        code, err = self.command()
        self.assertEqual(code, 0, "the command refused a good read: %s" % err)
        return json.loads(self.target.read_text(encoding="utf-8"))

    def requested_urls(self):
        return [tb.request_url(c) for c in self.rest_get.call_args_list]


class GoodFile(LiveFileFixture):
    def test_the_file_holds_the_read_time_the_pulls_and_the_ledger_and_no_other_key(self):
        ledger = self.write_ledger({"readAt": tb.iso_ago(1), "rows": [tb.ledger_row(3, "batch")], "more": [1]})
        self.serve_pulls([self.pull(3, "feat-three", body=BODY % CLOUD), self.pull(9, "feat-nine", draft=True)])
        value = self.written()
        self.assertEqual(sorted(value), ["ledger", "pulls", "readAt"], "the file's top keys are wrong")
        self.assertEqual(value["ledger"], ledger, "the ledger is not the one read")
        rows = {r["number"]: r for r in value["pulls"]}
        self.assertEqual(sorted(rows), [3, 9], "the file does not list the two open pulls")
        for n, branch, draft in ((3, "feat-three", False), (9, "feat-nine", True)):
            want = dict(number=n, title="title %d" % n, branch=branch, draft=draft, head=SHA, createdAt=CREATED,
                        url=URL % n)
            self.assertEqual({k: rows[n].get(k) for k in want}, want, "the row of #%d is wrong" % n)
        self.assertEqual((rows[3].get("session"), rows[9].get("session", "no key")), (CLOUD, None),
                         "the session keys are wrong")
        self.assertNotIn("Words of the description", self.target.read_text(encoding="utf-8"), "a pull body was written")
        self.assertEqual(len(self.requested_urls()), 1, "GitHub was read more than once: %s" % self.requested_urls())
        self.assertEqual(os.listdir(self.target.parent), ["live.json"], "a file is left beside the target")

    def test_read_at_is_the_time_before_the_pulls_read(self):
        self.write_ledger()
        self.serve_pulls([self.pull(3, "feat-three")])
        serve = self.rest_get.side_effect
        clock = tb.fixed_clock(BEFORE)

        def reply(url, token):
            clock.datetime.now = tb.fixed_clock(AFTER).datetime.now
            return serve(url, token)

        self.rest_get.side_effect = reply
        with mock.patch.dict(sys.modules, {"datetime": clock}):
            read_at = self.written()["readAt"]
        parsed = datetime.datetime.fromisoformat(read_at.replace("Z", "+00:00"))
        self.assertIsNotNone(parsed.tzinfo, "readAt has no time zone: %r" % read_at)
        self.assertEqual(parsed, datetime.datetime.fromisoformat(BEFORE), "readAt was not taken before the pulls read")

    def test_build_reads_the_written_file_and_each_pull_carries_its_act_and_owner(self):
        self.write_ledger()
        self.serve_pulls([self.pull(3, "feat-three", body=BODY % CLOUD), self.pull(9, "feat-nine")])
        self.written()
        page, _ = self.build_from_main("--live", str(self.target), expect=(0, 1, None))
        live = tb.build_info(page)["live"]
        self.assertFalse(str(live["read"]).startswith("unknown"), "the build did not read the file: %s" % live["read"])
        self.assertEqual({p["number"]: (p.get("act"), p.get("owner")) for p in live["pulls"]},
                         {3: ("batch", "batch runner"), 9: ("lane round 2", "lane")},
                         "the built pulls do not carry the ledger's acts and owners")
        self.assertEqual({p["number"]: p.get("session", "no key") for p in live["pulls"]}, {3: CLOUD, 9: None},
                         "the built pulls do not keep the session")

    def test_the_pulls_are_read_from_the_repo_name_the_record_branch_extras_give(self):
        tb.git(self.repo, "checkout", "-q", "roadmap")
        (self.repo / build.EXTRAS).write_text(json.dumps({"github": "other/name"}), encoding="utf-8")
        tb.git(self.repo, "add", build.EXTRAS)
        tb.git(self.repo, "commit", "-q", "-m", "extras")
        tb.git(self.repo, "checkout", "-q", "main")
        self.write_ledger()
        self.serve_pulls([self.pull(3, "feat-three")])
        self.written()
        urls = self.requested_urls()
        self.assertEqual(len(urls), 1, "the open pulls were not read exactly once: %s" % urls)
        self.assertIn("/repos/other/name/pulls?", urls[0], "the extras' github name was not used")

class StatusFile(LiveFileFixture):
    def test_the_status_file_carries_each_session_and_url_but_no_head_or_created_at(self):
        self.publish(pulls=[dict(self.live_pull(3, "feat-three"), session=CLOUD, url=URL % 3, head=SHA, createdAt=CREATED),
                            dict(self.live_pull(9, "feat-nine"), session=None)])
        pulls = json.loads(self.status_from_main("--live", str(self.live))[0])["build"]["live"].get("pulls") or []
        self.assertEqual([p["number"] for p in pulls], [3, 9], "a pull is lost")
        self.assertEqual(pulls[1].get("session", "no key"), None, "a pull that names no session lost its null session")
        self.assertEqual({k: pulls[0].get(k) for k in ("session", "url")}, {"session": CLOUD, "url": URL % 3})
        self.assertEqual([k for k in ("head", "createdAt") if k in pulls[0]], [], "a private key is published")

    def test_a_pull_carries_its_sessions_title_into_the_status_file(self):
        ids = {n: "session_01TitleRow%016d" % n for n in range(3, 13)}
        lane = build.title_status.cloud_title("owner/claude-settings", "status-titles")  # bin/lane-start's label
        self.assertTrue(lane.endswith("]: Status Titles"), "scope: not the lane label: " + lane)
        rows = [tb.session_row(ids[3], "running"), tb.session_row(ids[4], build.ARCHIVED_SESSION),
                tb.session_row(ids[5], "running"), tb.session_row(ids[6], "running"),
                tb.session_row(ids[7], "running"), tb.session_row(ids[9], "running"), tb.session_row(ids[10], "running"),
                tb.session_row(ids[11], "running"), tb.session_row(ids[12], "running")]
        for row, title in zip(rows, ("Wake Fixes", "Old Work", _NO_TITLE, "   ", 7, "No Pull Names This", None, lane, "?? " + lane)):
            if title is not _NO_TITLE:
                row["title"] = title
        pulls = [dict(self.live_pull(n, "feat-%d" % n), session=ids[n], url=URL % n) for n in ids]
        pulls[list(ids).index(9)]["session"] = None  # #9 names no session
        self.publish(pulls=pulls, sessions=rows)
        live = build.live_work(str(self.live), {}, "owner/fixture")
        self.assertEqual((live["skipped"], live["staleWhy"]), ([], None), "a title made the read unknown")
        out = json.loads(self.status_from_main("--live", str(self.live))[0])["build"]["live"]
        self.assertEqual({p["number"]: p["sessionTitle"] for p in out["pulls"] if "sessionTitle" in p},
                         {3: "Wake Fixes", 4: "Old Work", 11: "Status Titles", 12: "Status Titles"}, "the pulls do not carry their sessions' titles")
        self.publish(pulls=pulls)
        out = json.loads(self.status_from_main("--live", str(self.live))[0])["build"]["live"]
        self.assertEqual([p["number"] for p in out["pulls"] if "sessionTitle" in p], [],
                         "a file with no sessions list gave a title")


class Refusals(LiveFileFixture):
    def assert_refused(self, *words):
        """The command exits 1 and says why, leaves an existing file as it was, and makes none where there was none."""
        for before in (OLD, None):
            with self.subTest(existing=before is not None):
                if before is None:
                    self.target.unlink(missing_ok=True)
                else:
                    self.target.write_bytes(before)
                code, err = self.command()
                self.assertEqual(code, 1, "the exit code is not 1: %s" % err)
                for word in words:
                    self.assertIn(word, err, "stderr does not say why")
                self.assertEqual(os.listdir(self.target.parent), [] if before is None else ["live.json"],
                                 "a refusal made a file")
                if before is not None:
                    self.assertEqual(self.target.read_bytes(), before, "a refusal changed the existing file")

    def test_an_unknown_pulls_read_prints_its_why_and_writes_nothing(self):
        self.write_ledger()
        self.serve_pulls(tb.http_error(403))
        self.assert_refused("HTTP 403")

    def test_a_missing_or_wrong_shape_ledger_writes_nothing(self):
        self.serve_pulls([self.pull(3, "feat-three")])
        cases = {"missing": None, "not JSON": "{rows", "a list": [], "no rows": {"readAt": tb.iso_ago(1)},
                 "rows not a list": {"readAt": tb.iso_ago(1), "rows": {}}}
        for name, value in cases.items():
            with self.subTest(ledger=name):
                self.ledger.unlink(missing_ok=True)
                if value is not None:
                    self.write_ledger(value)
                self.assert_refused("ledger")

    def test_run_as_a_script_with_no_token_it_exits_1_and_writes_nothing(self):
        self.assertTrue(COMMAND.is_file(), "skills/roadmap/live_file.py does not exist")
        self.write_ledger()
        run = subprocess.run([sys.executable, str(COMMAND), *self.argv()], capture_output=True, text=True,
                             env=tb.fixture_env())
        self.assertEqual(run.returncode, 1, "the exit code is not 1: %s" % run.stderr)
        self.assertIn("GH_TOKEN", run.stderr, "stderr does not say why")
        self.assertFalse(self.target.exists(), "a refusal made a file")

    def test_a_write_that_fails_at_the_replace_leaves_the_existing_file_whole(self):
        self.write_ledger()
        self.serve_pulls([self.pull(3, "feat-three")])
        self.target.write_bytes(OLD)
        moves = []

        def refuse(src, dst, *args, **kwargs):
            moves.append((pathlib.Path(src).resolve().parent, pathlib.Path(dst).resolve()))
            raise OSError("the disk is full")

        with mock.patch.object(os, "replace", refuse):
            try:
                code, _ = self.command()
            except OSError:
                code = 1
        self.assertEqual(self.target.read_bytes(), OLD, "the target was written in place, not replaced whole")
        self.assertEqual(moves, [(self.target.parent.resolve(), self.target.resolve())],
                         "no temp file beside the target was moved onto it")
        self.assertNotEqual(code, 0, "a failed write reads as a success")


class AddedPullKeys(LiveFileFixture):
    """open_pulls_rest's row gains head, createdAt, url and session. Its other keys and its refusals do not change."""

    def read(self, row):
        self.serve_pulls([row])
        rows, why = build.open_pulls_rest(self.SLUG)
        self.assertIsNone(why, "the read was refused")
        return rows[0]

    def old_keys(self, row):
        # copy-of: skills/roadmap/build.py: the expected row is the pin on open_pulls_rest, so a pointer would assert nothing
        return {"number": 3, "title": "title 3", "branch": "feat-three", "head_repo": self.SLUG, "draft": False,
                "updated_at": build.zoned_time(row["updated_at"])}

    def test_a_row_gains_head_created_at_and_url_and_keeps_its_old_keys(self):
        row = self.pull(3, "feat-three")
        self.assertEqual(self.read(row), dict(self.old_keys(row), head=SHA, createdAt=CREATED, url=URL % 3, session=None))

    def test_a_row_leaves_out_each_added_key_github_did_not_give(self):
        for field, key in (("sha", "head"), ("created_at", "createdAt"), ("html_url", "url")):
            with self.subTest(missing=field):
                row = self.pull(3, "feat-three")
                del (row["head"] if field == "sha" else row)[field]
                want = dict(self.old_keys(row), head=SHA, createdAt=CREATED, url=URL % 3, session=None)
                del want[key]
                self.assertEqual(self.read(row), want)

    def test_session_is_the_last_session_id_the_body_names_and_the_body_is_not_kept(self):
        cases = {
            "a cloud id": (BODY % CLOUD, CLOUD),
            "a local id": ("Opened by %s." % LOCAL, LOCAL),
            "cloud then local": ("%s\n%s" % (BODY % CLOUD, LOCAL), LOCAL),
            "local then cloud": ("%s\n%s" % (LOCAL, BODY % CLOUD), CLOUD),
            "no id": ("Words of the description.", None),
            "a null body": (None, None),
            "look-alike words": ("test_session_start.py session_queue session_start", None),
            "19 characters after session_": (CLOUD[:-1], None),
            "a letter first after session_": ("session_abcdefghijklmnopqrstuvwx", None),
            "a word character before": ("x" + CLOUD, None),
            "a word character after": (CLOUD + "_x", None),
            "a local id that is not a full uuid": (LOCAL[:-1], None),
            "an id then look-alike words": (BODY % CLOUD + "test_session_start.py", CLOUD),
        }
        for name, (body, session) in cases.items():
            with self.subTest(body=name):
                row = self.pull(3, "feat-three", body=body)
                want = dict(self.old_keys(row), head=SHA, createdAt=CREATED, url=URL % 3)
                want["session"] = session
                self.assertEqual(self.read(row), want)

    def test_a_row_keeps_the_steps_of_the_body_s_done_and_left_lines(self):
        hidden = "<!--\nStep: in-comment done: x\n-->\n\n```js\nconst s = `\nStep: in-fence done: x\n`;\n```\n\n"
        body = "Don't stop. Search for \"//\" and `/*` here.\n\n" + hidden + "Step: c2 done: the check\nStep: c3 left owner: a pick\nStep: none: no other step\n"
        self.assertEqual(self.read(self.pull(3, "feat-three", body=body)).get("steps"), ["c2", "c3"],
                         "the row does not hold the steps its body's Step lines name, as step_line.py reads them")


if __name__ == "__main__":
    unittest.main()
