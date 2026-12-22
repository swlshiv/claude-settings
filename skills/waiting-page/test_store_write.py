"""Fixture suite for store_write.py: one batch of page writes becomes one pushed commit on the store branch.

Run: python3 skills/waiting-page/test_store_write.py

The contract the cases hold.
  python3 store_write.py --branch <store branch> --tip <commit the caller read> --writes <file>, run in a checkout whose
    `origin` holds the branch and the lease. The file holds {"writes": [...]} in the ArtifactData batch shape; other keys pass.
  Exit 0: one commit on origin's branch, its parent the branch tip, holding the docs under waiting/<collection>/<id>.json in
    export_page.canonical text and waiting/view.json as view.build_view reads that commit. No working tree, index, HEAD or
    local branch moves.
  A refusal: a non-zero exit, a line `refused: <code>`, and origin's branch where it was. The codes: lease, live-branch,
    tip, changed, match, answers, dismissed, ask, private, collision, push, shape, missing, view, unknown, and the rule name of
    hooks/question_form.py (item-field-rendered, parked-line-id) for a write its item_hit or park_id_hit refuses.

With no store_write.py beside this file, the run is a stub that does nothing and exits 0, so each case fails by assertion.
"""
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "store_write.py")
ROOT = os.path.realpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "lint"))
sys.path.insert(0, HERE)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import export_page  # noqa: E402  the store's canonical text
import layout  # noqa: E402  the one home of the record branch's name
import view  # noqa: E402  the one home of the view's bytes

LEASE = os.path.join(ROOT, "hooks", "lease.py")
STALE = os.path.join(HERE, "stale_pages.py")
STORE = "test-store"
LIVE = layout.DEFAULT_RECORD_BRANCH
ME, OTHER = "session-writer", "session-other"
WHEN = "2026-12-01T00:00:00Z"
RUN_FOLDER = None


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


def item(n, **changes):
    # copy-of: skills/waiting-page/test_export_page.py: a bare note item, with none of that item's options or links
    found ={"id": "item-%04d" % n, "n": n, "kind": "note", "status": "open", "title": "Item %d" % n, "added": WHEN}
    found.update(changes)
    return found


def seed_docs():
    return {
        "meta/page": {"title": "Queue", "version": 1},
        "items/item-0001": item(1),
        "items/item-0002": item(2, dismissed=WHEN),
        "answers/item-0001": {"at": WHEN, "done": True},
        "asks/ask-1": {"id": "ask-1", "at": WHEN, "text": "What is next", "dismissed": WHEN},
    }


def write(op, path, data=None, **more):
    collection, doc_id = path.split("/")
    found = dict({"op": op, "collection": collection, "doc_id": doc_id}, **more)
    if data is not None:
        found["data"] = data
    return found


class StoreCase(unittest.TestCase):
    """A bare remote with a store branch and a live record branch, a checkout on main, and the triage lease held by ME."""

    holder = ME  # None: nobody holds the lease

    def setUp(self):
        self.base = os.path.join(RUN_FOLDER, self.id().rsplit(".", 1)[-1])
        self.bare = os.path.join(self.base, "origin.git")
        self.clone = os.path.join(self.base, "clone")
        self.seeder = os.path.join(self.base, "seeder")
        os.makedirs(self.base)
        drop = ("CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_HOST_SESSION_ID", "CLAUDE_LANE_SESSION_ID", "GH_REPO",
                "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")
        self.env = {k: v for k, v in os.environ.items() if k not in drop}
        self.env.update(CLAUDE_CODE_SESSION_ID=ME, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@localhost", GIT_COMMITTER_NAME="t",
                        GIT_COMMITTER_EMAIL="t@localhost",
                        GUARD_ITEM_FIELDS_PAGE=os.path.join(HERE, "page.html"))
        self.git(self.base, "init", "-q", "--bare", "-b", "main", self.bare)
        self.git(self.base, "init", "-q", "-b", "main", self.seeder)
        self.git(self.seeder, "remote", "add", "origin", self.bare)
        self.put(self.seeder, "README", "fixture\n")
        self.commit(self.seeder, "main")
        self.git(self.seeder, "push", "-q", "origin", "main")
        self.git(self.seeder, "checkout", "-q", "--orphan", STORE)
        self.git(self.seeder, "rm", "-qrf", ".")
        for path, data in self.seed().items():
            self.put(self.seeder, "waiting/%s.json" % path, export_page.canonical(data))
        self.put(self.seeder, "KEEP", "outside waiting\n")
        self.commit(self.seeder, "seed")
        self.git(self.seeder, "push", "-q", "origin", STORE, "%s:%s" % (STORE, LIVE))
        self.git(self.base, "clone", "-q", self.bare, self.clone)
        if self.holder:
            done = subprocess.run([sys.executable, LEASE, "take", "triage", "--holder", self.holder, "--repo-dir", self.clone],
                                  env=self.env, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, "setup: the lease was not taken: " + done.stdout + done.stderr)
        self.start = self.tip()

    def seed(self):
        return seed_docs()

    def git(self, cwd, *args):
        done = subprocess.run(["git", *args], cwd=cwd, env=self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, "setup: git %s: %s" % (" ".join(args), done.stderr))
        return done.stdout.strip()

    def put(self, repo, path, text):
        full = os.path.join(repo, *path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def commit(self, repo, message):
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", message)
        return self.git(repo, "rev-parse", "HEAD")

    def tip(self, branch=STORE):
        return self.git(self.bare, "rev-parse", "refs/heads/" + branch)

    def doc(self, path, ref=STORE):
        done = subprocess.run(["git", "show", "%s:waiting/%s.json" % (ref, path)], cwd=self.bare, env=self.env,
                              capture_output=True, text=True, encoding="utf-8")
        return json.loads(done.stdout) if done.returncode == 0 else None

    def elsewhere(self, path, data, message="another writer"):
        """A commit by another writer on top of the seeder's head; returns its sha. It is not pushed."""
        self.put(self.seeder, "waiting/%s.json" % path, export_page.canonical(data))
        return self.commit(self.seeder, message)

    def store(self, writes, branch=STORE, tip=None, env=None, cwd=None, **more):
        payload = os.path.join(self.base, "writes.json")
        with open(payload, "w", encoding="utf-8") as handle:
            json.dump(dict({"writes": writes}, **more), handle)
        if not os.path.isfile(SCRIPT):
            return subprocess.CompletedProcess([], 0, "", "")  # the stub: no writer yet
        return subprocess.run([sys.executable, SCRIPT, "--branch", branch, "--tip", tip or self.start, "--writes", payload],
                              cwd=cwd or self.clone, env=env or self.env, capture_output=True, text=True, timeout=120)

    def assertWrote(self, done, parent=None):
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 0, "the write was refused: " + said)
        new = self.tip()
        self.assertNotEqual(new, parent or self.start, "no commit of the writer reached the store branch: " + said)
        self.assertEqual(self.git(self.bare, "rev-list", "--parents", "-n", "1", new).split()[1:], [parent or self.start],
                         "the write is not one commit on the branch tip")
        return new

    def assertRefused(self, done, code, at=None, branch=STORE):
        said = done.stdout + done.stderr
        self.assertIn("refused: " + code, said, "no refusal with this code")
        self.assertNotEqual(done.returncode, 0, "a refusal exits 0")
        self.assertEqual(self.tip(branch), at or self.start, "a refused write moved the branch")


class Writes(StoreCase):
    def test_a_close_batch_is_one_delete_commit_with_its_view(self):
        files = {}
        for name, data in (("item", item(1)), ("answer", seed_docs()["answers/item-0001"])):
            files[name] = os.path.join(self.base, name + ".json")
            with open(files[name], "w", encoding="utf-8") as handle:
                json.dump({"id": "item-0001", "data": data}, handle)
        made = subprocess.run([sys.executable, STALE, "--close-batch", "--item", files["item"], "--answer", files["answer"],
                               "--now", "2026-12-01T01:00:00Z"], env=self.env, capture_output=True, text=True)
        self.assertEqual(made.returncode, 0, "setup: no close batch: " + made.stdout + made.stderr)
        batch = json.loads(made.stdout[made.stdout.index("{"):])
        new = self.assertWrote(self.store(batch.pop("writes"), **batch))
        self.assertEqual(self.doc("items/item-0001")["status"], "closed")
        self.assertEqual(self.doc("receipts/item-0001")["filed"], "2026-12-01T01:00:00Z")
        self.assertIsNone(self.doc("answers/item-0001"), "the answer was not deleted")
        self.assertTrue(self.git(self.bare, "log", "-1", "--format=%s", new).startswith("DELETE:"),
                        "a deleting commit's subject does not start DELETE:")
        self.assertEqual(self.git(self.bare, "show", new + ":KEEP"), "outside waiting")
        copy = os.path.join(self.base, "copy")
        for path in self.git(self.bare, "ls-tree", "-r", "--name-only", new, "waiting").splitlines():
            if path != "waiting/view.json":
                self.put(copy, path[len("waiting/"):], self.git(self.bare, "show", "%s:%s" % (new, path)) + "\n")
        self.assertEqual(self.git(self.bare, "show", new + ":waiting/view.json") + "\n",
                         view.build_view(copy).decode("utf-8"), "view.json is not the view of its own commit")

    def test_set_update_field_delete_and_str_replace_apply(self):
        new = self.assertWrote(self.store([
            write("set", "items/item-0003", item(3)),
            write("update", "items/item-0001", {"reply": "Done that.", "replied": WHEN}),
            write("update", "items/item-0002", {"added": {"__delete__": True}}),
            write("update", "asks/ask-1", {"reply": "What is next"}),
            write("str_replace", "asks/ask-1", field="reply", old_str="next", new_str="due"),
            write("update", "asks/ask-1", {"owner": ME, "read": WHEN, "answered": WHEN, "home": "a debt record",
                                           "filed": WHEN}),
        ]))
        ask = self.doc("asks/ask-1")
        self.assertEqual([ask.get(field) for field in ("owner", "read", "answered", "home", "filed")],
                         [ME, WHEN, WHEN, "a debt record", WHEN])
        self.assertEqual(self.doc("items/item-0003"), item(3))
        self.assertEqual(self.doc("items/item-0001"), item(1, reply="Done that.", replied=WHEN))
        self.assertNotIn("added", self.doc("items/item-0002"))
        self.assertEqual(self.doc("asks/ask-1")["reply"], "What is due")
        self.assertEqual(self.git(self.bare, "show", new + ":waiting/items/item-0003.json") + "\n",
                         export_page.canonical(item(3)))
        self.assertFalse(self.git(self.bare, "log", "-1", "--format=%s", new).startswith("DELETE:"),
                         "a commit that deletes nothing starts DELETE:")

    def test_str_replace_needs_exactly_one_match(self):
        for old in ("absent words", "u"):
            with self.subTest(old=old):
                self.assertRefused(self.store([write("str_replace", "meta/page", field="title", old_str=old, new_str="x")]),
                                   "match")

    def test_no_working_tree_index_or_local_ref_moves(self):
        self.put(self.clone, "README", "dirty\n")
        self.put(self.clone, "untracked", "mine\n")

        def state():
            return (self.git(self.clone, "rev-parse", "HEAD"), self.git(self.clone, "symbolic-ref", "HEAD"),
                    self.git(self.clone, "status", "--porcelain"), self.git(self.clone, "ls-files", "-s"),
                    self.git(self.clone, "for-each-ref", "refs/heads"), sorted(os.listdir(self.clone)))

        before = state()
        self.assertWrote(self.store([write("set", "items/item-0003", item(3))]))
        self.assertEqual(state(), before, "the writer touched the checkout")

    def test_a_write_from_a_linked_worktree_lands_and_leaves_it_clean(self):
        linked = os.path.join(self.base, "linked")
        self.git(self.clone, "worktree", "add", "-q", "--detach", linked)
        head = self.git(linked, "rev-parse", "HEAD")
        self.assertWrote(self.store([write("set", "items/item-0003", item(3))], cwd=linked))
        self.assertEqual(self.git(linked, "status", "--porcelain"), "", "the writer left the worktree dirty")
        self.assertEqual(self.git(linked, "rev-parse", "HEAD"), head, "the writer moved the worktree's HEAD")


class EmptyStore(StoreCase):
    def seed(self):
        return {}

    def test_the_first_write_to_an_empty_store(self):
        self.assertWrote(self.store([write("set", "items/item-0001", item(1))]))
        self.assertEqual(self.doc("items/item-0001"), item(1))


class Refusals(StoreCase):
    def test_a_bad_item_refuses_the_whole_batch(self):
        self.assertRefused(self.store([write("set", "items/item-0003", item(3)),
                                       write("update", "items/item-0001", {"n": "9"})]), "item-field-rendered")

    def test_a_bad_parked_line_refuses(self):
        self.assertRefused(self.store([write("update", "meta/page", {"parked": [{"title": "no id"}]})]), "parked-line-id")

    def test_dismissed_on_an_item_refuses(self):
        self.assertRefused(self.store([write("update", "items/item-0001", {"dismissed": WHEN})]), "item-field-rendered")

    def test_dismissed_on_an_ask_refuses(self):
        for writes in (write("update", "asks/ask-1", {"dismissed": "2026-12-02T00:00:00Z"}),
                       write("set", "asks/ask-2", {"id": "ask-2", "at": WHEN, "text": "x", "dismissed": WHEN}),
                       write("str_replace", "asks/ask-1", field="dismissed", old_str="00:00:00", new_str="01:00:00")):
            with self.subTest(op=writes["op"]):
                self.assertRefused(self.store([writes]), "dismissed")

    def test_a_stored_dismissed_is_kept(self):
        self.assertWrote(self.store([write("update", "items/item-0002", {"title": "Renamed"}),
                                     write("update", "asks/ask-1", {"reply": "Soon."})]))
        self.assertEqual(self.doc("items/item-0002")["dismissed"], WHEN)
        self.assertEqual(self.doc("asks/ask-1")["dismissed"], WHEN)
        self.assertEqual(self.doc("asks/ask-1")["reply"], "Soon.")
        first = self.tip()
        bare = item(2, title="Replaced")
        self.assertWrote(self.store([write("set", "items/item-0002", bare)], tip=first), parent=first)
        self.assertEqual(self.doc("items/item-0002"), dict(bare, dismissed=WHEN), "a set did not keep the stored dismissed")

    def test_no_session_deletes_an_ask(self):
        self.assertWrote(self.store([write("update", "asks/ask-1", {"reply": "Soon."})]))  # allowed: a reply is added
        replied = self.tip()
        self.assertRefused(self.store([write("delete", "asks/ask-1")], tip=replied), "ask", at=replied)

    def test_no_session_replaces_an_ask(self):
        rows = [("set stored", write("set", "asks/ask-1", {"id": "ask-1", "at": WHEN, "text": "Replaced"})),
                ("set new", write("set", "asks/ask-2", {"id": "ask-2", "at": WHEN, "text": "New"})),
                ("set of only an allowed field", write("set", "asks/ask-1", {"reply": "r"}))]
        rows += [("str_replace " + field, write("str_replace", "asks/ask-1", field=field, old_str=old, new_str=new))
                 for field, old, new in (("text", "next", "due"), ("at", "00:00:00", "01:00:00"), ("id", "ask-1", "ask-7"))]
        rows += [("update " + name, write("update", "asks/ask-1", data)) for name, data in (
            ("text", {"text": "Replaced"}),
            ("at", {"at": "2026-12-02T00:00:00Z"}),
            ("re", {"re": "ask-0"}),
            ("about", {"about": 1}),
            ("id", {"id": "ask-7"}),
            ("a field no list names", {"note": "x"}),
            ("an allowed field beside the stored text", {"reply": "Soon.", "text": "What is next"}))]
        for name, written in rows:
            with self.subTest(name):
                self.git(self.bare, "update-ref", "refs/heads/" + STORE, self.start)  # an accepted row moved it
                self.assertRefused(self.store([written]), "ask")

    def test_an_update_of_a_missing_doc_refuses(self):
        self.assertRefused(self.store([write("update", "asks/ask-9", {"reply": "Soon."})]), "missing")

    def test_a_badly_shaped_write_refuses(self):
        ask = {"id": "ask-2", "at": WHEN, "text": "x"}
        for name, writes in (
                ("no write", []),
                ("unknown op", [write("put", "asks/ask-2", ask)]),
                ("unknown collection", [write("set", "nope/ask-2", ask)]),
                ("doc_id with a space", [write("set", "asks/ask 2", ask)]),
                ("data not an object", [write("set", "asks/ask-2", [])]),
                ("empty old_str", [write("str_replace", "asks/ask-1", field="text", old_str="", new_str="x")])):
            with self.subTest(name):
                self.assertRefused(self.store(writes), "shape")

    def test_no_session_writes_an_answer(self):
        for writes in (write("set", "answers/item-0002", {"at": WHEN, "done": True}),
                       write("update", "answers/item-0001", {"choice": "a"}),
                       write("str_replace", "answers/item-0001", field="at", old_str="2026", new_str="2027")):
            with self.subTest(op=writes["op"]):
                self.assertRefused(self.store([writes]), "answers")
        self.assertWrote(self.store([write("delete", "answers/item-0001")]))
        self.assertIsNone(self.doc("answers/item-0001"), "the answer was not deleted")

    def test_private_data_refuses_and_is_not_printed(self):
        private = "jo.smith" + "@" + "mailhost.org"  # built here, so no file holds it
        done = self.store([write("set", "items/item-0003", item(3, title="write " + private))])
        self.assertRefused(done, "private")
        self.assertNotIn(private, done.stdout + done.stderr)

    def test_the_live_record_branch_and_the_default_branch_are_refused(self):
        for branch in (LIVE, "main"):
            with self.subTest(branch=branch):
                at = self.tip(branch)
                done = self.store([write("set", "items/item-0003", item(3))], branch=branch, tip=at)
                self.assertRefused(done, "live-branch", at=at, branch=branch)

    def test_a_record_branch_the_repo_renamed_is_refused(self):
        extras = os.path.relpath(layout._extras(self.clone), self.clone).replace(os.sep, "/")
        self.put(self.clone, extras, json.dumps({"kinds": {}, layout.RECORD_BRANCH: STORE}))
        self.assertEqual(layout.record_branch(self.clone), STORE, "setup: the extras key was not read")
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))]), "live-branch")

    def test_a_touched_doc_changed_since_the_read_tip_refuses(self):
        for writes in (write("update", "items/item-0001", {"title": "Mine"}),
                       write("delete", "items/item-0001"),
                       write("set", "items/item-0005", item(5))):  # created by the other writer since the read
            with self.subTest(op=writes["op"], doc=writes["doc_id"]):
                self.elsewhere("items/item-0001", item(1, title="Theirs " + writes["op"]))
                self.elsewhere("items/item-0005", item(5, title="Theirs " + writes["op"]))
                self.git(self.seeder, "push", "-q", "origin", STORE)
                theirs = self.tip()  # read before the write: an argument list evaluates the write first
                self.assertRefused(self.store([writes]), "changed", at=theirs)

    def test_another_doc_changed_since_the_read_tip_passes(self):
        theirs = self.elsewhere("items/item-0004", item(4))
        self.git(self.seeder, "push", "-q", "origin", STORE)
        self.assertWrote(self.store([write("set", "items/item-0003", item(3))]), parent=theirs)
        self.assertEqual(self.doc("items/item-0004"), item(4))

    def test_a_read_tip_the_branch_does_not_hold_refuses(self):
        stray = self.elsewhere("items/item-0004", item(4))  # never pushed
        local = self.git(self.clone, "rev-parse", "main")  # held here, not in the store branch's history
        for tip in (stray, local):
            with self.subTest(tip=tip[:8]):
                self.assertRefused(self.store([write("set", "items/item-0003", item(3))], tip=tip), "tip")


class NoLease(StoreCase):
    holder = None

    def test_no_lease_no_write(self):
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))]), "lease")


class LeaseElsewhere(StoreCase):
    holder = OTHER

    def test_another_holders_lease_no_write(self):
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))]), "lease")


SHIM = """#!%(python)s
import os, subprocess, sys
if "push" in sys.argv[1:]:
    with open(%(log)r, "a") as handle:
        handle.write("push\\n")
    done = len(open(%(log)r).readlines())
    queue = %(queue)r
    if done <= len(queue):  # another writer lands just before this push, which is then a non-fast-forward
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.check_call([%(git)r, "--git-dir", %(bare)r, "update-ref", %(ref)r, queue[done - 1]], env=env)
os.execv(%(git)r, [%(git)r] + sys.argv[1:])
"""


@unittest.skipUnless(os.name == "posix", "the git shim is a script on PATH")
class Collisions(StoreCase):
    def racing(self, queue):
        """An env whose `git push` first moves the store branch to the next commit of `queue`, and the push log."""
        if queue:
            self.git(self.seeder, "push", "-q", "origin", "%s:refs/heads/theirs" % queue[-1])
        log = os.path.join(self.base, "pushes")
        bin_dir = os.path.join(self.base, "bin")
        os.makedirs(bin_dir)
        shim = os.path.join(bin_dir, "git")
        with open(shim, "w", encoding="utf-8") as handle:
            handle.write(SHIM % {"python": sys.executable, "log": log, "queue": queue, "git": shutil.which("git"),
                                 "bare": self.bare, "ref": "refs/heads/" + STORE})
        os.chmod(shim, 0o755)
        return dict(self.env, PATH=bin_dir + os.pathsep + self.env["PATH"]), log

    def pushes(self, log):
        if not os.path.exists(log):
            return 0
        with open(log, encoding="utf-8") as handle:
            return len(handle.readlines())

    def test_a_collision_keeps_both_writes(self):
        theirs = self.elsewhere("items/item-0004", item(4))
        env, log = self.racing([theirs])
        new = self.assertWrote(self.store([write("set", "items/item-0003", item(3))], env=env), parent=theirs)
        held = json.loads(self.git(self.bare, "show", new + ":waiting/view.json"))["items"]
        self.assertLessEqual({"item-0003", "item-0004"}, set(held), "the view was not rebuilt on the new tip")
        self.assertEqual(self.pushes(log), 2)

    def test_a_collision_on_the_same_doc_refuses(self):
        theirs = self.elsewhere("items/item-0001", item(1, title="Theirs"))
        env, _ = self.racing([theirs])
        self.assertRefused(self.store([write("update", "items/item-0001", {"title": "Mine"})], env=env), "changed", at=theirs)

    def test_three_collisions_stop_after_three_pushes(self):
        queue = [self.elsewhere("items/item-%04d" % n, item(n)) for n in (4, 5, 6, 7)]
        env, log = self.racing(queue)
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))], env=env), "collision", at=queue[2])
        self.assertEqual(self.pushes(log), 3)

    def test_another_rejection_is_not_retried(self):
        env, log = self.racing([])
        hook = os.path.join(self.bare, "hooks", "pre-receive")
        with open(hook, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("#!/bin/sh\necho denied >&2\nexit 1\n")
        os.chmod(hook, 0o755)
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))], env=env), "push")
        self.assertEqual(self.pushes(log), 1)


if __name__ == "__main__":
    unittest.main()
