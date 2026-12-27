"""Fixture suite for the pace family (merge/merge_pace.py): the four pace lines the merge tool prints after a merge lands.
Run: python3 merge/test_merge_pace.py

THE CONTRACT THE CASES PIN (decision pace-numbers-reader):
- The window runs from the committer time of the first commit in `plan_base..sha` to the time GitHub landed the pull request (`merged_at`),
  which after_lock gets as pace=(head, base tip, merged_at). A merge of main into the lane brings in no earlier start. The merge commit's git
  date is never the end: under a merge queue it is when the queue built the commit. No merged_at gives one unknown line for all four.
- Number one prints the wall-clock span with both ends in US Central. Numbers two and three are lint/pace_numbers.py's lines over this
  session's transcript, found by CLAUDE_CODE_SESSION_ID. Number four counts the load-brake refusals in guard.log inside the window, with
  their readings; `n/a (cloud)` in a cloud session.
- A number that cannot be read prints `unknown: <reason>`. No base tip gives one unknown line for all four. A reader fault never raises.
- after_lock prints the lines once per landed merge, and prints none when it is given no pace.
"""
import contextlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import merge  # noqa: E402  merge/merge.py, which loads the pace family as merge._pc
sys.path.insert(1, str(HERE.parent / "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _transcript  # noqa: E402  lint/_transcript.py, the reader pace_numbers calls

SID = "0f5c2d1e-aaaa-bbbb-cccc-000000000001"
# The lane: first commit 10:00 CST, a merge of main into it at 11:00, its last commit 12:00; the merge commit 13:30 CST.
BASE_T, FIRST_T, MAINLATE_T, MIX_T, LAST_T, MERGE_T = (
    "2026-12-01T09:00:00-06:00", "2026-12-01T10:00:00-06:00", "2026-12-01T10:30:00-06:00",
    "2026-12-01T11:00:00-06:00", "2026-12-01T12:00:00-06:00", "2026-12-01T13:30:00-06:00")
LANDED_AT = "2026-12-01T20:20:00Z"  # merged_at, as GitHub writes it: 14:20 CST, 50 min after the queue built the merge commit


def git(cwd, *args, when=None):
    env = dict(os.environ)
    if when:
        env.update(GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, env=env, check=True)
    return out.stdout.strip()


class PaceEnv(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pace-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        r = self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(r)
        git(r, "init", "-q", "-b", "main")
        git(r, "config", "user.email", "t@example.com")
        git(r, "config", "user.name", "t")
        git(r, "commit", "-q", "--allow-empty", "-m", "base", when=BASE_T)
        git(r, "checkout", "-q", "-b", "lane")
        git(r, "commit", "-q", "--allow-empty", "-m", "first", when=FIRST_T)
        git(r, "checkout", "-q", "main")
        git(r, "commit", "-q", "--allow-empty", "-m", "main moves", when=MAINLATE_T)
        git(r, "checkout", "-q", "lane")
        git(r, "merge", "-q", "--no-edit", "main", when=MIX_T)
        git(r, "commit", "-q", "--allow-empty", "-m", "last", when=LAST_T)
        self.sha = git(r, "rev-parse", "HEAD")
        git(r, "checkout", "-q", "main")
        self.plan_base = git(r, "rev-parse", "HEAD")
        git(r, "merge", "-q", "--no-ff", "-m", "merge lane", "lane", when=MERGE_T)
        self.commit = git(r, "rev-parse", "HEAD")
        # The config dir: guard.log and the session transcript under projects/<folder>/<sid>.jsonl.
        self.config = os.path.join(self.tmp, "config")
        os.makedirs(os.path.join(self.config, "projects", "C--repo"))
        self.transcript = os.path.join(self.config, "projects", "C--repo", SID + ".jsonl")
        env = {"CLAUDE_CONFIG_DIR": self.config, "CLAUDE_CODE_SESSION_ID": SID}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("CLAUDE_CODE_REMOTE", None)

    def write_transcript(self, records):
        with open(self.transcript, "w", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec) + "\n")

    def write_log(self, lines):
        with open(os.path.join(self.config, "guard.log"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def run_after_lock(self, pace, judge=None, where_else=None, code=0):
        """after_lock with the sweep stubbed (self.sweep). The judges' checks are the real ones: with no plan, neither runs."""
        said = []
        with mock.patch.object(merge, "say", side_effect=lambda *a: said.extend(a)), \
                mock.patch.object(merge, "run_safe_sweep") as self.sweep:
            code = merge.after_lock(self.repo, {}, 7, mock.Mock(), {"base": "main"}, self.commit, judge, where_else, code, pace=pace)
        return code, said

    def lines(self, plan_base="same", merged_at=LANDED_AT):
        said = self.run_after_lock((self.sha, self.plan_base if plan_base == "same" else plan_base, merged_at))[1]
        return [x for x in said if x.startswith("pace: ")]


class Window(PaceEnv):
    def test_wall_clock_from_first_lane_commit_to_merge(self):
        # Catches: a start read from the main commit the lane merged in (10:30), or from the lane's last commit; an end read from the
        # merge commit's date (13:30) and not from merged_at.
        self.write_transcript([])
        self.write_log([])
        out = self.lines()
        self.assertEqual(out[0], "pace: wall-clock: 4 h 20 min, from the first lane commit "
                                 "(2026-12-01 10:00 CST) to the merge (2026-12-01 14:20 CST)")

    def test_no_base_tip_is_one_unknown_line(self):
        # Catches: a guessed window when one of its ends is not known: no base tip before the merge, or no merged_at (where the merge
        # commit's date would print as the landing time).
        self.write_transcript([])
        self.write_log([])
        for given, why in (({"plan_base": None}, "the base tip before the merge is not known"), ({"merged_at": None}, "merged_at")):
            with self.subTest(**given):
                out = self.lines(**given)
                self.assertEqual(len(out), 1, out)
                self.assertTrue(out[0].startswith("pace: unknown: ") and why in out[0], out)


class Agents(PaceEnv):
    def test_transcript_found_by_session_id(self):
        # Catches: the agent lines not read from this session's transcript.
        self.write_log([])
        spawn = {"type": "assistant", "timestamp": "2026-12-01T16:30:00Z",
                 "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Agent", "input": {}}]}}
        done = {"type": "user", "timestamp": "2026-12-01T17:00:00Z", "toolUseResult": {"agentId": "a1"},
                "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]}}
        self.write_transcript([{"type": "user", "timestamp": "2026-12-01T16:00:00Z", "message": {"content": "go"}},
                               spawn, done,
                               {"type": "user", "timestamp": "2026-12-01T19:30:00Z", "message": {"content": "end"}}])
        out = self.lines()
        self.assertEqual(out[1], "pace: agents run: 1, most at once: 1")
        self.assertTrue(out[2].startswith("pace: minutes with no agent running: 180"), out)
        # A session that moved into a worktree has its chat file in two project folders: an older copy that stops, and one still
        # written that holds the older records too. Catches: the two-copy refusal, the older copy read (1 agent), or the copy
        # picked by its folder's name, as each folder holds the newest once.
        stale = [{"type": "user", "timestamp": "2026-12-01T16:00:00Z", "message": {"content": "go"}}, spawn, done]
        spawn2 = {"type": "assistant", "timestamp": "2026-12-01T18:00:00Z",
                  "message": {"content": [{"type": "tool_use", "id": "t2", "name": "Agent", "input": {}}]}}
        done2 = {"type": "user", "timestamp": "2026-12-01T18:30:00Z", "toolUseResult": {"agentId": "a2"},
                 "message": {"content": [{"type": "tool_result", "tool_use_id": "t2", "content": "ok"}]}}
        live = stale + [spawn2, done2, {"type": "user", "timestamp": "2026-12-01T19:30:00Z", "message": {"content": "end"}}]
        folders = ("C--repo", "C--repo--claude-worktrees-lane")
        # `appended`: a title record, which carries no timestamp, lands on the stale copy after the live copy's last write.
        title = {"type": "custom-title", "customTitle": "t"}
        for newest, older in (folders, folders[::-1]):
            for appended in (False, True):
                with self.subTest(newest=newest, appended=appended):
                    old = (older, stale + [title], 1_000_007_200) if appended else (older, stale, 1_000_000_000)
                    for folder, records, mtime in (old, (newest, live, 1_000_003_600)):
                        self.transcript = os.path.join(self.config, "projects", folder, SID + ".jsonl")
                        os.makedirs(os.path.dirname(self.transcript), exist_ok=True)
                        self.write_transcript(records)
                        os.utime(self.transcript, (mtime, mtime))
                    out = self.lines()
                    self.assertEqual(out[1], "pace: agents run: 2, most at once: 1", out)
                    self.assertTrue(out[2].startswith("pace: minutes with no agent running: 150"), out)

    def test_no_session_id_says_why(self):
        # Catches: a silent or guessed agent count when the run has no session.
        self.write_log([])
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": ""}):
            out = self.lines()
        self.assertEqual(out[1], "pace: unknown: CLAUDE_CODE_SESSION_ID is not set, so this run has no session transcript")
        self.assertEqual(len(out), 3, out)

    def test_missing_transcript_says_why(self):
        self.write_log([])
        out = self.lines()
        self.assertEqual(out[1], "pace: unknown: no single transcript file for session %s" % SID)


class Brake(PaceEnv):
    def test_refusals_in_window_with_readings(self):
        # Catches: a refusal outside the window counted, an allow line counted, or the reading dropped.
        self.write_transcript([])
        self.write_log([
            "2026-12-01T09:30:00-06:00\tAgent\tdeny\tload-brake\tmemory 91.0% in use\t" + SID,
            "2026-12-01T11:15:00-06:00\tAgent\tdeny\tload-brake\tmemory 95.2% in use\t" + SID,
            "2026-12-01T11:20:00-06:00\tAgent\tallow\tload-brake\tmemory 70.0% in use\t" + SID,
            "2026-12-01T11:25:00-06:00\tBash\tdeny\tother-rule\tsomething\t" + SID,
            "2026-12-01T14:00:00-06:00\tAgent\tdeny\tload-brake\tmemory 93.0% in use\t" + SID,  # after the merge commit, before the landing
            "2026-12-01T14:30:00-06:00\tAgent\tdeny\tload-brake\tmemory 92.0% in use\t" + SID,
        ])
        out = self.lines()
        self.assertEqual(out[-1], "pace: load-brake refusals: 2 (11:15 CST memory 95.2% in use; 14:00 CST memory 93.0% in use)")

    def test_cloud_reads_na(self):
        # Catches: a 0 in a cloud session, which claims a reading never taken.
        self.write_transcript([])
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}):
            out = self.lines()
        self.assertEqual(out[-1], "pace: load-brake refusals: n/a (cloud)")

    def test_unreadable_log_says_why(self):
        self.write_transcript([])
        out = self.lines()
        self.assertTrue(out[-1].startswith("pace: load-brake refusals: unknown: guard.log cannot be read"), out)


class AfterLock(PaceEnv):
    def test_prints_pace_once(self):
        # Catches: a landed merge that prints no pace lines, so the session writes "unknown".
        self.write_transcript([{"type": "user", "timestamp": "2026-12-01T16:00:00Z", "message": {"content": "go"}},
                               {"type": "user", "timestamp": "2026-12-01T19:30:00Z", "message": {"content": "end"}}])
        self.write_log([])
        pace = (self.sha, self.plan_base, LANDED_AT)
        code, said = self.run_after_lock(pace)
        self.assertEqual(code, 0)
        alone = [x for x in said if x.startswith("pace: ")]
        self.assertEqual(len(alone), 4, said)
        self.assertTrue(alone[0].startswith("pace: wall-clock:"), said)
        # A judge's check ends while the pace reader is inside its transcript read: the check's line goes to stdout, never into the
        # pace lines. Events order the two threads; each wait's bound is only a hang guard.
        reading, printed, missed = threading.Event(), threading.Event(), []
        real_read, real_say = _transcript.read_transcript, merge.say

        def held_read(path):
            reading.set()
            if not printed.wait(10):
                missed.append("the check's done line did not print while the transcript read was open")
            return real_read(path)

        def check(plan, n):
            if not reading.wait(10):
                missed.append("the pace reader did not reach its transcript read")
            return []

        def say(*lines):
            real_say(*lines)
            if lines[0].startswith("merge: phase where-else: done"):
                printed.set()

        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(_transcript, "read_transcript", held_read), \
                mock.patch.object(merge, "where_else_run", check), mock.patch.object(merge, "say", say), \
                mock.patch.object(merge, "run_safe_sweep"):
            code = merge.after_lock(self.repo, {}, 7, mock.Mock(), {"base": "main"}, self.commit, None, ["plan"], 0, pace=pace)
        printed_lines = out.getvalue().splitlines()
        self.assertEqual(missed, [], "the check's print and the transcript read did not overlap: %s" % printed_lines)
        self.assertEqual(code, 0)
        self.assertEqual([x for x in printed_lines if "merge: phase" in x and not x.startswith("merge: phase ")], [],
                         "a phase line was printed inside another line")
        self.assertEqual([x for x in printed_lines if x.startswith("pace: ")], alone,
                         "the pace lines differ from those of a run with no check beside them")

    def test_no_pace_prints_none(self):
        code, said = self.run_after_lock(None)
        self.assertFalse([x for x in said if x.startswith("pace: ")], said)

    def test_reader_fault_never_raises_or_moves_exit_code(self):
        # Catches: a reader exception that breaks the after-merge steps of a merge that has already landed.
        with mock.patch.object(merge._pc, "pace_transcript_path", side_effect=RuntimeError("boom")):
            code, said = self.run_after_lock((self.sha, self.plan_base, LANDED_AT))
        self.assertEqual(code, 0)
        self.assertIn("pace: unknown: the pace reader failed (RuntimeError: boom)", said)
        # A judge's check whose model call raises, times out or finds nothing loses nothing else: the other check's lines, the pace lines,
        # the sweep and the exit code stand.
        import decision_watch
        prose_plan = [(["a.md"], [("a.md", 1)], "prose prompt", {})]
        where_plan = [("where-else", "where prompt")]
        stale = ({"verdicts": [{"path": "a.md", "line": 1, "verdict": "stale", "why": "old"}]}, None)
        place = ({"places": [{"path": "b.py", "why": "same mistake"}]}, None)
        timed_out = (None, decision_watch.MODEL_TIMEOUT_ERROR)
        for case, prose, where, wanted in (
                ("the prose judge raises", RuntimeError("boom"), place, ("1 model error", "b.py: same mistake")),
                ("the where-else call raises", stale, RuntimeError("boom"), ("a.md:1", "where-else UNKNOWN")),
                ("the prose judge times out", timed_out, place, ("1 timed out", "b.py: same mistake")),
                ("the where-else check finds nothing", stale, ({"places": []}, None), ("a.md:1",))):
            with self.subTest(case):
                def answer(prompt, *args, row=None, _prose=prose, _where=where, **kwargs):
                    given = _where if row == "merge where-else judge" else _prose
                    if isinstance(given, Exception):
                        raise given
                    return given
                with mock.patch.object(decision_watch, "invoke_model", answer):
                    code, said = self.run_after_lock((self.sha, self.plan_base, LANDED_AT), judge=prose_plan, where_else=where_plan, code=1)
                self.assertEqual(code, 1, said)
                for text in wanted:
                    self.assertTrue(any(text in line for line in said), f"no report line holds {text!r}: {said}")
                self.assertEqual(sum(1 for x in said if x.startswith("pace: wall-clock:")), 1, said)
                self.assertEqual(self.sweep.call_count, 1, said)


if __name__ == "__main__":
    unittest.main()
