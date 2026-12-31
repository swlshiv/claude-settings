"""Tests for the roadmap-write script (hooks/roadmap_write.py). Each runs against a bare origin of its own. Standard library only.
Run it: python3 hooks/test_roadmap_write.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOKS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HOOKS)
import lease  # noqa: E402

SCRIPT = os.path.join(HOOKS, "roadmap_write.py")
HOLDER = "0f0e0d0c-1111-2222-3333-444455556666"
BUILD = "NOTE_WORDS = 8\ndef note_words(step):\n    return len(str(step.get('note') or '').split())\n"
STEP = {"id": "a-step", "title": "A step", "status": "doing", "note": "Old note.", "wait": {"who": "owner"}}


def git(where, *args):
    done = subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@localhost", *args],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def put(where, path, text):
    path = os.path.join(where, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class RecordWriter(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.origin = os.path.join(folder.name, "o", "r.git")
        self.work = os.path.join(folder.name, "work")
        os.makedirs(self.origin)
        os.makedirs(self.work)
        git(self.origin, "init", "-q", "--bare")
        git(self.work, "init", "-q", "-b", "roadmap")
        git(self.work, "config", "user.name", "t")
        git(self.work, "config", "user.email", "t@localhost")
        put(self.work, "roadmap/data/steps/a-step.json", json.dumps(STEP))
        put(self.work, "roadmap/build.py", BUILD)
        git(self.work, "add", "-A")
        git(self.work, "commit", "-q", "-m", "seed")
        git(self.work, "remote", "add", "origin", self.origin)
        git(self.work, "push", "-q", "origin", "roadmap")
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("CLAUDE")}
        self.env["CLAUDE_CODE_SESSION_ID"] = HOLDER

    def take(self):
        lease.take(self.work, "origin", "triage", HOLDER)

    def write(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args, "--dir", self.work], capture_output=True, text=True,
                              env=self.env)

    def done(self, *args):
        run = self.write(*args)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout

    def refused(self, word, *args):
        tip = self.tip()
        run = self.write(*args)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn(word, run.stderr)
        self.assertEqual(self.tip(), tip, "a refused write moved the record branch")

    def tip(self):
        return git(self.origin, "rev-parse", "roadmap")

    def record(self, path):
        return json.loads(git(self.origin, "show", "roadmap:" + path))

    def test_a_session_without_the_hat_writes_nothing(self):
        self.refused("lease/triage", "close", "a-step", "--proof", "PR 1")

    def test_close_sets_done_with_its_proof_and_reads_no_working_tree(self):
        self.take()
        put(self.work, "roadmap/data/steps/a-step.json", "a local edit")
        self.done("close", "a-step", "--proof", "PR 1")
        step = self.record("roadmap/data/steps/a-step.json")
        self.assertEqual((step["status"], step["note"]), ("done", "Old note. Done: PR 1"))
        self.assertNotIn("wait", step)

    def test_add_set_and_note(self):
        self.take()
        self.done("add", "b-step", "--title", "B", "--why", "w", "--source", "s")
        self.done("set", "b-step", "status=doing", "lane=session_1", "blockedBy=a-step")
        self.done("note", "b-step", "Found it.")
        step = self.record("roadmap/data/steps/b-step.json")
        self.assertEqual((step["status"], step["lane"], step["blockedBy"], step["note"], step["repo"]),
                         ("doing", "session_1", ["a-step"], "Found it.", "o/r"))
        self.refused("exists", "add", "b-step", "--title", "B", "--why", "w", "--source", "s")

    def test_set_refuses_done_and_an_unknown_field(self):
        self.take()
        self.refused("close", "set", "a-step", "status=done")
        self.refused("field", "set", "a-step", "title=x")
        self.refused("status is one of", "set", "a-step", "status=parked")
        self.done("set", "a-step", "status=active")
        self.refused("missing", "note", "no-such-step", "x")

    def test_a_note_over_the_branchs_cap_is_refused(self):
        self.take()
        self.refused("cap", "note", "a-step", "one two three four five six seven")

    def test_ruling_needs_what_it_supersedes(self):
        self.take()
        args = ("ruling", "r-1", "--title", "T", "--ruling", "R", "--quote", "Q", "--source", "S")
        self.refused("supersedes", *args)
        self.done(*args, "--supersedes-none", "new question")
        self.assertEqual(self.record("roadmap/rulings/r-1.json")["status"], "open")

    def test_push_export_sends_export_commits_only(self):
        self.take()
        put(self.work, "waiting/items/1.json", "{}\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-q", "-m", "Export the page copy: 1 file(s)")
        self.done("push-export")
        self.assertEqual(self.tip(), git(self.work, "rev-parse", "HEAD"))
        put(self.work, "waiting/items/2.json", "{}\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-q", "-m", "a hand edit")
        self.refused("no export commit", "push-export")

    def test_push_export_refuses_a_path_outside_the_export_folders(self):
        self.take()
        put(self.work, "briefs/x.md", "x\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-q", "-m", "Export the page copy: 1 file(s)")
        self.refused("no export commit", "push-export")


if __name__ == "__main__":
    unittest.main()
