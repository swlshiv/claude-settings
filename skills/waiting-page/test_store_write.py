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
  The checks that protect the owner's questions, each refused under its code and judged on a session's writes only, never
    on a captured mail: message-time-matches-clock (an item's `added` ahead of the clock), mockup-home,
    option-labels-match-chat, design-commit (a design entry whose `commit` is not a full id an origin ref holds, with `file`
    at it) and page-item-design (check_designs.mjs on a copy of page.html that holds each mockup's bytes at its commit, once
    per item, on the item as the batch leaves it). An unreadable transcript, and a picture check that cannot run, allow the
    write and print a line.
  Then the model review, call_judge.review_page_writes on the item questions the batch writes and its replies to items
    and asks: one model call for a batch with either, none for another, once however often the push is retried, after the
    lease check. An ask's reply is judged beside the ask's `text` as the store holds it at --tip. A refusal carries the
    review's rule name (question-judge, or page-reply-in-proportion for a reply) and reason, and an owner override lifts
    it once. A judge that fails refuses a question as the hook does, with the judge alert; an `Unvetted:` line lets it
    through.

Setup (plan one-step-page-setup): in a repo of the swlshiv account with no waiting page, the first write starts a
missing record branch from an empty tip and sets the page mark and identity. A caller that read no record branch gives
--tip 0000000000000000000000000000000000000000. `--branch roadmap --setup`, with no --tip, --writes or --status, makes the
branch and the mark alone, and on a set up repo says so and commits nothing. A repo with a live artifact page is always
refused, and the refusal names the roll-out: the freeze and the last export. Proof that there is no such page is the
extras file of the default branch, fetched now, and the checkout's own: a read of the first that fails refuses as
unknown, and only git's answer that the file does not exist counts as none.

Each case runs with a stub `claude` on PATH and a config folder of its own: no case calls a real model.

Capture: `bin/mail take --addr <repo/ address> <id> --store-branch <branch>`, run in the same checkout.
  For kind answer, ask or read sent from a page/ address: the store write is one pushed commit whose message holds the mail
    id, and only then is the mail taken. A rerun for a mail id the store branch already holds only takes the mail.
  answer writes answers/<re> (an item id, or park.<id>). An answer's time is the newest of `at` and messages[].at, compared
    as times. One that is not newer than the stored answer, or than the item's lastAnswer, writes no doc and is taken.
  ask creates asks/<the body's id> and never overwrites one. read changes only `dismissed` on an existing item or ask.
  A capture refusal exits 1, prints `refused: <code>`, moves no branch and leaves the mail open. Codes: address (the
    address is not `repo/` plus mail.repo_slug of the checkout's top, so the mail is not this repo's), store-branch (the
    flag is missing), sender (not from page/), body (not JSON), and the writer's missing, private, lease, push, live-branch.
  Any other kind is taken as without the flag, and writes nothing to the store.
  A captured answer's note goes to the inbox of the session CLAUDE_CODE_SESSION_ID names, once per message, in the form
    hooks/local_time.py `--page-note` writes (decision owner-feedback-inbox). A save that cannot run prints a stderr line
    and never undoes the take. No parked answer, "accepted pick" or empty note is saved, and no ask, read or undo.

With no store_write.py beside this file, the run is a stub that does nothing and exits 0, so each case fails by assertion.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from datetime import datetime
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "store_write.py")
ROOT = os.path.realpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "lint"))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import call_judge  # noqa: E402  the one home of the review's rule name
import decision_watch  # noqa: E402  the one home of the judge alert's lead
import override  # noqa: E402  the one writer of an owner's grant
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import _transcript  # noqa: E402  store_writes, the reader of the printed write lines (lint/_transcript.py)
import export_page  # noqa: E402  the store's canonical text
import layout  # noqa: E402  the one home of the record branch's name
import mail  # noqa: E402  the one home of a checkout's repo slug
import page_check  # noqa: E402  the one home of the picture check and its hung code
import question_form  # noqa: E402  the one home of a page block's read
import repo_colour  # noqa: E402  the one home of a repo's page colour
import ruled_store  # noqa: E402  the one home of the step folder's path
import stale_pages  # noqa: E402  the one home of the judge of what to pass on
import store_proof_test as SP  # noqa: E402  the printed lines' contract (hooks/store_proof_test.py)
import store_write  # noqa: E402
import test_mail  # noqa: E402  the one home of the fixture mailbox (hooks/test_mail.py, Store)
import view  # noqa: E402  the one home of the view's bytes

LEASE = os.path.join(ROOT, "hooks", "lease.py")
MAIL_CLI = os.path.join(ROOT, "bin", "mail")
PAGE_ADDR = "repo/acme-widgets"
STALE = os.path.join(HERE, "stale_pages.py")
PROMPT_HOOK = os.path.join(ROOT, "hooks", "local_time.py")  # the UserPromptSubmit hook that reads a typed override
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
    shutil.rmtree(test_mail.ROOT, ignore_errors=True)


sys.path.insert(0, os.path.join(HERE, "tests"))
import status_stub  # noqa: E402  the stub build, shared with test_export_page.py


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


def status_text(data):
    """The status file's bytes, in the form skills/roadmap/build.py status_json writes."""
    return json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def status_data(built, state="open"):
    return {"steps": [{"id": "s-one", "status": state}], "build": {"builtAt": built, "landed": []}}


def write(op, path, data=None, **more):
    collection, doc_id = path.split("/")
    found = dict({"op": op, "collection": collection, "doc_id": doc_id}, **more)
    if data is not None:
        found["data"] = data
    return found


class StoreCase(unittest.TestCase):
    """A bare remote with a store branch and a live record branch, a checkout on main, and the triage lease held by ME."""

    holder = ME  # None: nobody holds the lease
    owner = "acme"  # the account the origin url names
    record = "store"  # the record branch: a copy of the store branch, None for no branch, or {path: text} on its own root

    def setUp(self):
        self.base = os.path.join(RUN_FOLDER, self.id().rsplit(".", 1)[-1])
        self.bare = os.path.join(self.base, self.owner, "widgets.git")  # with acme, its origin url names PAGE_ADDR's repo
        self.clone = os.path.join(self.base, "clone")
        self.seeder = os.path.join(self.base, "seeder")
        os.makedirs(self.base)
        drop = ("CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_HOST_SESSION_ID", "CLAUDE_LANE_SESSION_ID", "GH_REPO",
                "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "HOOK_API_KEY",
                ruled_store.STEP_FOLDER_ENV)
        self.env = {k: v for k, v in os.environ.items() if k not in drop}
        self.env.update(CLAUDE_CODE_SESSION_ID=ME, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@localhost", GIT_COMMITTER_NAME="t",
                        GIT_COMMITTER_EMAIL="t@localhost",
                        GUARD_ITEM_FIELDS_PAGE=os.path.join(HERE, "page.html"))
        self.stub_model()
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
        for path, text in self.beside().items():
            self.put(self.seeder, path, text)
        self.commit(self.seeder, "seed")
        self.git(self.seeder, "push", "-q", "origin", STORE,
                 *(["%s:%s" % (STORE, LIVE)] if self.record == "store" else []))
        if isinstance(self.record, dict):
            self.git(self.seeder, "checkout", "-q", "--orphan", "record-seed")
            self.git(self.seeder, "rm", "-qrf", ".")
            for path, text in self.record.items():
                self.put(self.seeder, path, text)
            self.commit(self.seeder, "record seed")
            self.git(self.seeder, "push", "-q", "origin", "HEAD:refs/heads/" + LIVE)
            self.git(self.seeder, "checkout", "-q", STORE)
        self.git(self.base, "clone", "-q", self.bare.replace(os.sep, "/"), self.clone)  # repo_slug splits on / only
        if self.holder:
            done = subprocess.run([sys.executable, LEASE, "take", "triage", "--holder", self.holder, "--repo-dir", self.clone],
                                  env=self.env, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, "setup: the lease was not taken: " + done.stdout + done.stderr)
        self.start = self.tip()

    def seed(self):
        return seed_docs()

    def beside(self):
        """{path: text} of the files the store branch holds outside waiting/."""
        return {}

    def stub_model(self):
        """A `claude` on PATH that records each prompt and answers as answer_model says, and this case's config folder."""
        self.config = os.path.join(self.base, "config")
        self.model_log = os.path.join(self.base, "model-calls")
        self.model_mode = os.path.join(self.base, "model-mode")
        self.answer_model(ALLOW)
        bin_dir = os.path.join(self.base, "modelbin")
        os.makedirs(bin_dir)
        shim = os.path.join(bin_dir, "claude")
        with open(shim, "w", encoding="utf-8") as handle:
            handle.write(MODEL_SHIM % {"python": sys.executable, "log": self.model_log, "mode": self.model_mode})
        os.chmod(shim, 0o755)
        self.env.update(CLAUDE_CONFIG_DIR=self.config, PATH=bin_dir + os.pathsep + self.env["PATH"])

    def answer_model(self, answer):
        """The stub model's reply text, or "fail" for a model process that exits 1."""
        with open(self.model_mode, "w", encoding="utf-8") as handle:
            handle.write(answer)

    def model_calls(self):
        """The prompt of each model call of this case."""
        if not os.path.exists(self.model_log):
            return []
        with open(self.model_log, encoding="utf-8") as handle:
            return [json.loads(line) for line in handle]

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

    def store(self, writes, branch=STORE, tip=None, env=None, cwd=None, status=None, setup=False, **more):
        """Run the writer on `writes`, or with no --writes when it is None. `status` is the value of a --status file.
        `setup` runs the --setup form, which takes no --tip."""
        flags = []
        if writes is not None:
            payload = os.path.join(self.base, "writes.json")
            with open(payload, "w", encoding="utf-8") as handle:
                json.dump(dict({"writes": writes}, **more), handle)
            flags += ["--writes", payload]
        if status is not None:
            given = os.path.join(self.base, "status-given.json")  # outside the checkout, as triage builds it
            with open(given, "w", encoding="utf-8") as handle:
                handle.write(status_text(status))
            flags += ["--status", given]
        if not os.path.isfile(SCRIPT):
            return subprocess.CompletedProcess([], 0, "", "")  # the stub: no writer yet
        pinned = ["--setup"] if setup else ["--tip", tip or self.start]
        return subprocess.run([sys.executable, SCRIPT, "--branch", branch, *pinned, *flags],
                              cwd=cwd or self.clone, env=env or self.env, capture_output=True, text=True, timeout=120)

    def mark(self, hosted):
        """Origin's record branch gets the page mark `hosted`, pushed after the clone was made, so only a fetch shows it.
        -> the record branch tip."""
        self.git(self.seeder, "fetch", "-q", "origin", LIVE)
        self.git(self.seeder, "checkout", "-q", "--detach", "FETCH_HEAD")
        self.put(self.seeder, "waiting/meta/page.json",
                 export_page.canonical(dict(self.doc("meta/page", ref=LIVE) or {}, hosted=hosted)))
        self.commit(self.seeder, "page mark")
        self.git(self.seeder, "push", "-q", "origin", "HEAD:refs/heads/" + LIVE)
        self.git(self.seeder, "checkout", "-q", STORE)
        return self.tip(LIVE)

    def grant(self, rule):
        """The owner's one-act override of `rule`, as his prompt writes it."""
        path = os.path.join(self.config, "state", "override", ME + ".json")
        override._write_override(ME, path, "once", datetime.fromisoformat("2099-01-01T00:00:00+00:00"), rule)

    def held_question(self):
        """A question write for a batch that is refused from the tip: the stub model refuses every question, and the
        owner's one-act grant is armed. None off POSIX, where the model stub cannot run."""
        if os.name != "posix":
            return []
        self.answer_model(FLAG)
        self.grant(call_judge.QUESTION_RULE)
        return [question(2)]

    def assertGrantKept(self):
        """No refused batch before this called the model, and the grant lifts the next correct write."""
        if os.name != "posix":
            return
        with self.subTest("no model call"):
            self.assertEqual(len(self.model_calls()), 0, "a batch refused from the tip called the model")
        with self.subTest("the grant is left"):
            held = self.tip()
            self.assertWrote(self.store([question(1)], tip=held), parent=held)

    def assertWrote(self, done, parent=None):
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 0, "the write was refused: " + said)
        new = self.tip()
        self.assertNotEqual(new, parent or self.start, "no commit of the writer reached the store branch: " + said)
        self.assertEqual(self.git(self.bare, "rev-list", "--parents", "-n", "1", new).split()[1:], [parent or self.start],
                         "the write is not one commit on the branch tip")
        return new

    def close_batch(self, item_doc, answer, reply=None):
        """The batch stale_pages.py --close-batch prints for this item and answer; with `reply`, its --reply-batch."""
        files = {}
        for name, data in (("item", item_doc), ("answer", answer)):
            files[name] = os.path.join(self.base, name + ".json")
            with open(files[name], "w", encoding="utf-8") as handle:
                json.dump({"id": item_doc["id"], "data": data}, handle)
        mode = ["--close-batch"] if reply is None else ["--reply-batch", "--reply", reply]
        made = subprocess.run([sys.executable, STALE, *mode, "--item", files["item"], "--answer", files["answer"],
                               "--now", "2026-12-01T01:00:00Z"], env=self.env, capture_output=True, text=True)
        self.assertEqual(made.returncode, 0, "setup: no close batch: " + made.stdout + made.stderr)
        return json.loads(made.stdout[made.stdout.index("{"):])

    def refuse_pushes(self, repo):
        """A pre-receive hook that refuses each push to the bare `repo`; returns its path."""
        hook = os.path.join(repo, "hooks", "pre-receive")
        with open(hook, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("#!/bin/sh\necho denied >&2\nexit 1\n")
        os.chmod(hook, 0o755)
        return hook

    def assertPrinted(self, done, new, writes):
        """`done` printed the lines of `writes`, (op, doc, n) each, as hooks/store_proof_test.py states them, and
        _transcript.store_writes reads them back from a transcript of that run."""
        said = done.stdout.splitlines()
        self.assertEqual(said, [*(SP.line(doc, n, op) for op, doc, n in writes), "wrote %s on %s" % (new, STORE)],
                         "the printed lines are not the contract's")
        records = [{"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "s1", "name": "Bash", "input": {"command": SP.COMMAND}}]}},
            {"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "s1", "content": done.stdout}]}}]
        parsed = [write(op, doc, None if n is None else {"n": n}) for op, doc, n in writes]
        self.assertEqual(_transcript.store_writes(records), {"s1": {"action": "batch", "writes": parsed}},
                         "store_writes does not read the printed lines")

    def assertViewMatches(self, new):
        copy = os.path.join(self.base, "copy")
        shutil.rmtree(copy, ignore_errors=True)
        for path in self.git(self.bare, "ls-tree", "-r", "--name-only", new, "waiting").splitlines():
            if path != "waiting/view.json":
                self.put(copy, path[len("waiting/"):], self.git(self.bare, "show", "%s:%s" % (new, path)) + "\n")
        self.assertEqual(self.git(self.bare, "show", new + ":waiting/view.json") + "\n",
                         view.build_view(copy).decode("utf-8"), "view.json is not the view of its own commit")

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

    def failing_git(self, words, names):
        """An env whose git exits 128 on a call that holds one of `words` and names `names`, and passes each other call."""
        bin_dir = os.path.join(self.base, "failbin")
        os.makedirs(bin_dir, exist_ok=True)
        shim = os.path.join(bin_dir, "git")
        with open(shim, "w", encoding="utf-8") as handle:
            handle.write(FAIL_SHIM % {"python": sys.executable, "words": words, "names": names, "git": shutil.which("git")})
        os.chmod(shim, 0o755)
        return dict(self.env, PATH=bin_dir + os.pathsep + self.env["PATH"])

    def pushes(self, log):
        if not os.path.exists(log):
            return 0
        with open(log, encoding="utf-8") as handle:
            return len(handle.readlines())

    def assertRefused(self, done, code, at=None, branch=STORE):
        said = done.stdout + done.stderr
        self.assertIn("refused: " + code, said, "no refusal with this code")
        self.assertNotEqual(done.returncode, 0, "a refusal exits 0")
        self.assertEqual(self.tip(branch), at or self.start, "a refused write moved the branch")


class Writes(StoreCase):
    def test_a_close_batch_is_one_delete_commit_with_its_view(self):
        batch = self.close_batch(item(1), seed_docs()["answers/item-0001"])
        new = self.assertWrote(self.store(batch.pop("writes"), **batch))
        self.assertEqual(self.doc("items/item-0001")["status"], "closed")
        self.assertEqual(self.doc("receipts/item-0001")["filed"], "2026-12-01T01:00:00Z")
        self.assertIsNone(self.doc("answers/item-0001"), "the answer was not deleted")
        self.assertTrue(self.git(self.bare, "log", "-1", "--format=%s", new).startswith("DELETE:"),
                        "a deleting commit's subject does not start DELETE:")
        self.assertEqual(self.git(self.bare, "show", new + ":KEEP"), "outside waiting")
        self.assertViewMatches(new)

    def test_set_update_field_delete_and_str_replace_apply(self):
        done = self.store([
            write("set", "items/item-0003", item(3)),
            write("update", "items/item-0001", {"reply": "Done that.", "replied": WHEN}),
            write("update", "items/item-0002", {"added": {"__delete__": True}}),
            write("update", "asks/ask-1", {"reply": "What is next"}),
            write("str_replace", "asks/ask-1", field="reply", old_str="next", new_str="due"),
            write("update", "asks/ask-1", {"owner": ME, "read": WHEN, "answered": WHEN, "home": "a debt record",
                                           "filed": WHEN}),
        ])
        new = self.assertWrote(done)
        self.assertPrinted(done, new, [("set", "items/item-0003", 3), ("update", "items/item-0001", 1),
                                       ("update", "items/item-0002", 2), ("update", "asks/ask-1", None),
                                       ("str_replace", "asks/ask-1", None), ("update", "asks/ask-1", None)])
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
        gone = self.store([write("delete", "items/item-0003")], tip=new)
        self.assertPrinted(gone, self.assertWrote(gone, parent=new), [("delete", "items/item-0003", 3)])

    def test_str_replace_needs_exactly_one_match(self):
        asked = self.held_question()
        for old in ("absent words", "u"):
            with self.subTest(old=old):
                bad = write("str_replace", "meta/page", field="title", old_str=old, new_str="x")
                self.assertRefused(self.store(asked + [bad]), "match")
        self.assertGrantKept()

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
        bad = write("update", "asks/ask-9", {"reply": "Soon."})
        self.assertRefused(self.store(self.held_question() + [bad]), "missing")
        self.assertGrantKept()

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
        with self.subTest("the default branch of a switched repo"):
            self.mark(True)
            at = self.tip("main")
            done = self.store([write("set", "items/item-0003", item(3))], branch="main", tip=at)
            self.assertRefused(done, "live-branch", at=at, branch="main")

    def test_a_switched_record_branch_takes_a_write(self):
        for number, hosted in ((3, True), (4, False)):  # false is the way back
            with self.subTest(hosted=hosted):
                at = self.mark(hosted)
                done = self.store([write("set", "items/item-%04d" % number, item(number))], branch=LIVE, tip=at)
                self.assertEqual(done.returncode, 0, "a marked record branch was refused: " + done.stdout + done.stderr)
                self.assertEqual(self.doc("items/item-%04d" % number, ref=LIVE), item(number),
                                 "the write did not reach the record branch")

    def test_a_set_that_drops_the_page_mark_is_refused(self):
        """A `set` of meta/page with no `hosted` key would lock this writer out of the record branch."""
        for hosted in (True, False):
            with self.subTest(hosted=hosted):
                at = self.mark(hosted)
                done = self.store([write("set", "meta/page", {"title": "New", "version": 1})], branch=LIVE, tip=at)
                said = done.stdout + done.stderr
                self.assertIn("refused: ", said, "a set that drops the page mark was not refused")
                self.assertIn("hosted", said, "the refusal does not name the mark it keeps")
                self.assertNotEqual(done.returncode, 0, "a refusal exits 0")
                self.assertEqual(self.tip(LIVE), at, "a refused write moved the record branch")
        drops = (("a delete", write("delete", "meta/page")),
                 ("an update that deletes the key", write("update", "meta/page", {"hosted": {"__delete__": True}})),
                 ("an update to text", write("update", "meta/page", {"hosted": "false"})),
                 ("an update to null", write("update", "meta/page", {"hosted": None})),
                 ("a set to text", write("set", "meta/page", {"title": "New", "version": 1, "hosted": "false"})))
        for name, drop in drops:
            with self.subTest(name):
                if not isinstance((self.doc("meta/page", ref=LIVE) or {}).get("hosted"), bool):
                    self.mark(True)  # an earlier write that was wrongly taken removed the mark
                at = self.tip(LIVE)
                done = self.store([drop], branch=LIVE, tip=at)
                said = done.stdout + done.stderr
                self.assertIn("refused: ", said, "%s was not refused" % name)
                self.assertIn("hosted", said, "the refusal does not name the mark it keeps")
                self.assertEqual(self.tip(LIVE), at, "a refused write moved the record branch")

    def test_a_meta_write_that_drops_no_page_mark_passes(self):
        page = {"title": "New", "version": 1}
        with self.subTest("a set on a page with no mark"):
            self.assertWrote(self.store([write("set", "meta/page", page)]))
            self.assertEqual(self.doc("meta/page"), page)
        for name, writes in (("an update that leaves the mark out", write("update", "meta/page", {"title": "Newer"})),
                             ("a set that holds the mark", write("set", "meta/page", dict(page, hosted=True)))):
            with self.subTest(name):
                at = self.mark(True) if name.startswith("an update") else self.tip(LIVE)
                done = self.store([writes], branch=LIVE, tip=at)
                self.assertEqual(done.returncode, 0, "refused: " + done.stdout + done.stderr)
                self.assertIs(self.doc("meta/page", ref=LIVE).get("hosted"), True, "the page mark is gone")
        for op, hosted in (("update", False), ("update", True), ("set", False), ("set", True)):
            with self.subTest("a flip", op=op, hosted=hosted):
                done = self.store([write(op, "meta/page", dict(page, hosted=hosted))], branch=LIVE, tip=self.tip(LIVE))
                self.assertEqual(done.returncode, 0, "a boolean mark was refused: " + done.stdout + done.stderr)
                self.assertIs(self.doc("meta/page", ref=LIVE).get("hosted"), hosted, "the mark did not flip")

    def test_a_record_branch_the_repo_renamed_is_refused(self):
        extras = os.path.relpath(layout._extras(self.clone), self.clone).replace(os.sep, "/")
        self.put(self.clone, extras, json.dumps({"kinds": {}, layout.RECORD_BRANCH: STORE}))
        self.assertEqual(layout.record_branch(self.clone), STORE, "setup: the extras key was not read")
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))]), "live-branch")

    def test_a_touched_doc_changed_since_the_read_tip_refuses(self):
        asked = self.held_question()
        for writes in (write("update", "items/item-0001", {"title": "Mine"}),
                       write("delete", "items/item-0001"),
                       write("set", "items/item-0005", item(5))):  # created by the other writer since the read
            with self.subTest(op=writes["op"], doc=writes["doc_id"]):
                self.elsewhere("items/item-0001", item(1, title="Theirs " + writes["op"]))
                self.elsewhere("items/item-0005", item(5, title="Theirs " + writes["op"]))
                self.git(self.seeder, "push", "-q", "origin", STORE)
                theirs = self.tip()  # read before the write: an argument list evaluates the write first
                self.assertRefused(self.store(asked + [writes]), "changed", at=theirs)
        self.assertGrantKept()

    def test_another_doc_changed_since_the_read_tip_passes(self):
        theirs = self.elsewhere("items/item-0004", item(4))
        self.git(self.seeder, "push", "-q", "origin", STORE)
        self.assertWrote(self.store([write("set", "items/item-0003", item(3))]), parent=theirs)
        self.assertEqual(self.doc("items/item-0004"), item(4))

    def test_a_read_tip_the_branch_does_not_hold_refuses(self):
        stray = self.elsewhere("items/item-0004", item(4))  # never pushed
        local = self.git(self.clone, "rev-parse", "main")  # held here, not in the store branch's history
        asked = self.held_question()
        for tip in (stray, local):
            with self.subTest(tip=tip[:8]):
                self.assertRefused(self.store(asked + [write("set", "items/item-0003", item(3))], tip=tip), "tip")
        self.assertGrantKept()


NO_TIP = "0" * 40  # git's id for no commit: the --tip of a caller that read no record branch
UNMARKED = {"KEEP": "outside waiting\n", "roadmap/steps/s-one.md": "a step\n"}  # a record branch with no waiting/
ARTIFACT = "https://claude.ai/artifact/MVCD3K3cQUZFi4g5VBAbYS"


class SetupCase(StoreCase):
    """A repo of the swlshiv account: its first store write makes its hosted page (plan one-step-page-setup,
    "Setup")."""

    owner = "swlshiv"

    def heads(self):
        """{ref: sha} of each branch of origin, so a branch that was made shows."""
        return self.git(self.bare, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")

    def first_write(self, branch=LIVE, tip=None, env=None):
        return self.store([write("set", "items/item-0003", item(3))], branch=branch,
                          tip=tip or (NO_TIP if self.record is None else self.tip(LIVE)), env=env)

    def extras(self, **keys):
        self.put(self.clone, os.path.relpath(layout._extras(self.clone), self.clone).replace(os.sep, "/"),
                 json.dumps(dict({"kinds": {}}, **keys)))

    def setup_call(self, env=None):
        return self.store(None, branch=LIVE, setup=True, env=env)

    def assertMarked(self, done):
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 0, "the first write of a repo with no page was refused: " + said)
        page = self.doc("meta/page", ref=LIVE) or {}
        self.assertIs(page.get("hosted"), True, "the first write did not set the page mark")
        self.assertEqual((page.get("identity") or {}).get("brand"), repo_colour.identity(self.clone)[0]["brand"],
                         "the page mark does not hold the repo's identity")

    def assertSetUp(self, done):
        self.assertMarked(done)
        self.assertEqual(self.doc("items/item-0003", ref=LIVE), item(3), "the write did not reach the record branch")

    def assertSetupRefused(self, done, before, code=None):
        said = done.stdout + done.stderr
        self.assertIn("refused: " + (code or ""), said, "no refusal with this code")
        self.assertNotEqual(done.returncode, 0, "a refusal exits 0")
        self.assertEqual(self.heads(), before, "a refused write made or moved a branch of origin")
        return said

    def main_extras(self, text):
        """Origin's default branch gets the extras file `text`, pushed after the clone was made."""
        self.git(self.seeder, "checkout", "-q", "main")
        self.put(self.seeder, os.path.relpath(layout._extras(self.seeder), self.seeder).replace(os.sep, "/"), text)
        self.commit(self.seeder, "extras")
        self.git(self.seeder, "push", "-q", "origin", "main")
        self.git(self.seeder, "checkout", "-q", STORE)

    def assertBothFormsRefused(self, word, env=None):
        """--setup and a first write are each refused with `word` in what they say, and push nothing. -> None"""
        at = self.tip(LIVE)
        for form, call in (("--setup", lambda: self.setup_call(env=env)),
                           ("the first write", lambda: self.first_write(env=env))):
            with self.subTest(form):
                self.git(self.bare, "update-ref", "refs/heads/" + LIVE, at)  # an accepted form moved it
                before = self.heads()
                self.assertIn(word, self.assertSetupRefused(call(), before).lower(), "the refusal does not say why")

    def assertArtifactPageRefused(self):
        """A repo whose claude.ai page is live, with no export passed, in both forms the extras hold its link."""
        entry = {"id": "queue", "role": "waiting-page", "export": "waiting",
                 "links": [{"account": "outlook", "url": ARTIFACT}]}
        for name, keys in (("the registry entry", {"artifacts": [entry]}), ("the old key", {"waiting-page": ARTIFACT})):
            with self.subTest(name):
                self.extras(**keys)
                self.assertEqual(layout.waiting_page(self.clone, hosted=False), ARTIFACT, "setup: the page was not read")
                for form, call in (("the first write", self.first_write), ("--setup", self.setup_call)):
                    with self.subTest(form):
                        before = self.heads()
                        said = self.assertSetupRefused(call(), before).lower()
                        for step in ("freeze", "export"):  # the roll-out way, plan step 10
                            self.assertIn(step, said, "the refusal does not name the roll-out: freeze, then last export")


class SetupNoBranch(SetupCase):
    record = None

    def test_the_first_write_starts_the_record_branch_with_the_mark_and_the_item(self):
        self.assertSetUp(self.first_write())
        self.assertEqual(self.git(self.bare, "ls-tree", "--name-only", LIVE), "waiting",
                         "the new record branch holds more than the store")
        shared = subprocess.run(["git", "merge-base", "main", LIVE], cwd=self.bare, env=self.env, capture_output=True)
        self.assertEqual(shared.returncode, 1, "the new record branch does not start from an empty tip")

    def test_a_first_set_of_meta_page_keeps_the_mark_and_identity_setup_makes(self):
        self.assertMarked(self.store([write("set", "meta/page", {"title": "New", "version": 1})], branch=LIVE,
                                     tip=NO_TIP))
        self.assertEqual(self.doc("meta/page", ref=LIVE).get("title"), "New", "the write was lost")

    def test_setup_alone_starts_the_record_branch_with_the_mark_and_no_item(self):
        self.assertMarked(self.setup_call())
        self.assertEqual(self.git(self.bare, "ls-tree", "--name-only", LIVE), "waiting",
                         "the new record branch holds more than the store")
        self.assertEqual(self.git(self.bare, "ls-tree", "--name-only", LIVE, "waiting/items/"), "", "setup made an item")

    def test_a_renamed_record_branch_is_refused_and_the_refusal_names_the_key(self):
        self.extras(**{layout.RECORD_BRANCH: "fork-roadmap"})
        self.assertEqual(layout.record_branch(self.clone), "fork-roadmap", "setup: the extras key was not read")
        for branch in ("fork-roadmap", LIVE):
            with self.subTest(branch=branch):
                before = self.heads()
                said = self.assertSetupRefused(self.first_write(branch=branch), before)
                self.assertIn(layout.RECORD_BRANCH, said, "the refusal does not name the fix, the record-branch key")

    def test_a_live_artifact_page_with_no_record_branch_is_refused(self):
        self.assertArtifactPageRefused()


class SetupUnmarkedBranch(SetupCase):
    record = UNMARKED

    def test_the_first_write_marks_a_branch_with_no_store_and_keeps_its_files(self):
        was = self.tip(LIVE)
        self.assertSetUp(self.first_write())
        for path, text in UNMARKED.items():
            self.assertEqual(self.git(self.bare, "show", "%s:%s" % (LIVE, path)) + "\n", text, "setup lost %s" % path)
        self.git(self.bare, "merge-base", "--is-ancestor", was, LIVE)

    @unittest.skipUnless(os.name == "posix", "the git shim is a script on PATH")
    def test_a_failed_fetch_is_unknown_and_never_a_missing_branch(self):
        self.git(self.clone, "update-ref", "-d", "refs/remotes/origin/" + LIVE)  # nothing local says it exists
        before = self.heads()
        for name, tip in (("the tip it read", self.tip(LIVE)), ("no tip", NO_TIP)):
            with self.subTest(name):
                done = self.first_write(tip=tip, env=self.failing_git(("fetch", "ls-remote"), LIVE))
                self.assertIn("unknown", self.assertSetupRefused(done, before), "a failed fetch is not reported as unknown")


class SetupDone(SetupCase):
    def test_a_repo_already_set_up_keeps_its_page_mark(self):
        for number, hosted in ((3, True), (4, False)):  # false is the way back, which setup never flips
            with self.subTest(hosted=hosted):
                at = self.mark(hosted)
                page = self.doc("meta/page", ref=LIVE)
                done = self.store([write("set", "items/item-%04d" % number, item(number))], branch=LIVE, tip=at)
                self.assertEqual(done.returncode, 0, "refused: " + done.stdout + done.stderr)
                self.assertEqual(self.doc("meta/page", ref=LIVE), page, "a write to a set up repo changed meta/page")

    def test_setup_alone_on_a_set_up_repo_says_so_and_commits_nothing(self):
        for hosted in (True, False):
            with self.subTest(hosted=hosted):
                self.mark(hosted)
                before = self.heads()
                done = self.setup_call()
                said = done.stdout + done.stderr
                self.assertEqual(done.returncode, 0, "setup of a set up repo failed: " + said)
                self.assertIn("already", said.lower(), "it does not say the repo is already set up")
                self.assertEqual(self.heads(), before, "setup of a set up repo committed")

    def test_a_live_artifact_page_with_an_unmarked_store_is_refused(self):
        self.assertArtifactPageRefused()


ARTIFACT_EXTRAS = json.dumps({"kinds": {}, "artifacts": [
    {"id": "queue", "role": "waiting-page", "export": "waiting", "links": [{"account": "outlook", "url": ARTIFACT}]}]})


class SetupDefaultBranch(SetupCase):
    """What the default branch says about an artifact page."""

    record = UNMARKED

    def single_branch_clone(self):
        """self.clone becomes a clone of one lane branch, cut from main as it stands: no origin/main and no origin/HEAD."""
        self.git(self.seeder, "push", "-q", "origin", "main:refs/heads/lane")
        self.clone = os.path.join(self.base, "single")
        self.git(self.base, "clone", "-q", "--single-branch", "--branch", "lane", self.bare.replace(os.sep, "/"),
                 self.clone)
        self.git(self.clone, "remote", "set-head", "origin", "--delete")
        self.assertEqual(self.git(self.clone, "for-each-ref", "--format=%(refname)", "refs/remotes"),
                         "refs/remotes/origin/lane", "setup: the clone holds more than its one branch")

    def test_an_artifact_page_named_on_the_default_branch_alone_is_refused(self):
        self.extras()  # this checkout's branch was cut before the page: its own file has no such key
        self.main_extras(ARTIFACT_EXTRAS)
        self.assertBothFormsRefused("freeze")

    def test_a_default_branch_extras_file_that_is_not_json_is_unknown(self):
        self.main_extras("{")
        self.assertBothFormsRefused("unknown")

    @unittest.skipUnless(os.name == "posix", "the git shim is a script on PATH")
    def test_a_default_branch_extras_file_that_git_cannot_read_is_unknown(self):
        self.main_extras(json.dumps({"kinds": {}}))
        self.assertBothFormsRefused("unknown", env=self.failing_git(("show", "cat-file", "ls-tree"),
                                                                    "layout-extras.json"))

    def test_a_single_branch_clone_reads_the_default_branch_it_does_not_hold(self):
        self.single_branch_clone()
        self.main_extras(ARTIFACT_EXTRAS)
        self.assertBothFormsRefused("freeze")

    def test_a_single_branch_clone_of_a_repo_with_no_extras_file_is_set_up(self):
        self.single_branch_clone()
        self.assertMarked(self.setup_call())


NAMED = {"name": "Widget Works", "brand": "#123456"}  # an identity the repo already holds, unlike the computed one


class SetupNamedPage(SetupCase):
    """A record branch whose meta/page holds an identity and no mark, and no doc."""

    record = {"waiting/meta/page.json": export_page.canonical({"title": "Queue", "identity": NAMED})}

    def assertKept(self, done):
        self.assertEqual(done.returncode, 0, "refused: " + done.stdout + done.stderr)
        page = self.doc("meta/page", ref=LIVE)
        self.assertIs(page.get("hosted"), True, "setup did not set the page mark")
        self.assertEqual({key: (page.get("identity") or {}).get(key) for key in NAMED}, NAMED,
                         "the stored name and brand were replaced")

    def test_setup_keeps_the_stored_identity_and_adds_what_is_missing(self):
        at = self.tip(LIVE)
        for form, call in (("--setup", self.setup_call), ("the first write", self.first_write)):
            with self.subTest(form):
                self.git(self.bare, "update-ref", "refs/heads/" + LIVE, at)
                self.assertKept(call())
                self.assertEqual(self.doc("meta/page", ref=LIVE).get("title"), "Queue", "setup lost a stored key")

    def test_a_first_set_of_meta_page_keeps_the_stored_identity(self):
        self.assertKept(self.store([write("set", "meta/page", {"title": "New", "version": 1})], branch=LIVE,
                                   tip=self.tip(LIVE)))


class SetupLeaseElsewhere(SetupCase):
    record = None
    holder = OTHER

    def test_setup_under_another_sessions_lease_is_refused_and_makes_no_branch(self):
        before = self.heads()
        for form, call in (("the first write", self.first_write), ("--setup", self.setup_call)):
            with self.subTest(form):
                self.assertSetupRefused(call(), before, "lease")


class SetupOldOrigin(SetupCase):
    owner = "shivinate7"
    record = UNMARKED

    def test_an_old_origin_is_refused_and_the_refusal_names_the_new_owner(self):
        before = self.heads()
        said = self.assertSetupRefused(self.first_write(), before)
        self.assertIn("swlshiv", said, "the refusal does not name the fix, an origin of the swlshiv account")


class NoLease(StoreCase):
    holder = None

    def test_no_lease_no_write(self):
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))]), "lease")


class LeaseElsewhere(StoreCase):
    holder = OTHER

    def test_another_holders_lease_no_write(self):
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))]), "lease")


OLD_BUILT, NEW_BUILT = "2026-12-01T00:00:00+00:00", "2026-12-02T00:00:00+00:00"
STATUS_PATH = "waiting/status.json"


class StatusFile(StoreCase):
    """--status <file> commits waiting/status.json, the hosted page's Status data."""

    def beside(self):
        return {STATUS_PATH: status_text(status_data(OLD_BUILT))}

    def held_status(self, ref=STORE):
        return json.loads(self.git(self.bare, "show", "%s:%s" % (ref, STATUS_PATH)))

    def paths_of(self, new):
        return set(self.git(self.bare, "diff", "--name-only", self.start, new).splitlines()) - {"waiting/view.json"}

    def test_status_alone_is_one_commit_of_the_file(self):
        given = status_data(NEW_BUILT, state="done")
        new = self.assertWrote(self.store(None, status=given))
        self.assertEqual(self.paths_of(new), {STATUS_PATH}, "the commit does not change the status file alone")
        self.assertEqual(self.held_status(), given)

    def test_status_lands_in_the_same_commit_as_a_write(self):
        given = status_data(NEW_BUILT, state="done")
        new = self.assertWrote(self.store([write("set", "items/item-0003", item(3))], status=given))
        self.assertEqual(self.paths_of(new), {STATUS_PATH, "waiting/items/item-0003.json"},
                         "the status file and the write are not in one commit")
        self.assertEqual(self.held_status(), given)

    def test_status_that_differs_only_in_built_at_makes_no_commit(self):
        done = self.store(None, status=status_data(NEW_BUILT))
        self.assertEqual(done.returncode, 0, "a status that did not change is not a failure: " + done.stdout + done.stderr)
        self.assertEqual(self.tip(), self.start, "a commit was made for a new builtAt alone")

    def test_a_write_with_no_status_leaves_the_status_file(self):
        self.assertWrote(self.store([write("set", "items/item-0003", item(3))]))
        self.assertEqual(self.held_status(), status_data(OLD_BUILT))


class StatusBuild(StoreCase):
    """With no --status, a write to a moved repo's record branch builds waiting/status.json when roadmap/data/steps changed
    since the file's own build (`build.stepsTree`), in the write's one commit. The build is stubbed (tests/status_stub.py)."""

    STEP = "roadmap/data/steps/s-one.json"
    held_status = StatusFile.held_status
    paths_of = StatusFile.paths_of

    def beside(self):
        return {self.STEP: json.dumps({"id": "s-one", "status": "todo"}) + "\n"}

    branch = LIVE  # the store branch the case writes

    def tip(self, branch=None):
        return StoreCase.tip(self, branch or self.branch)

    def setUp(self):
        super().setUp()
        self.start = self.mark(True)
        self.log = os.path.join(self.base, "builds")

    def on_record(self, files):
        """Another writer's plain-git commit of {path: text} on the store branch, which becomes self.start."""
        self.git(self.seeder, "fetch", "-q", "origin", self.branch)
        self.git(self.seeder, "checkout", "-q", "--detach", "FETCH_HEAD")
        for path, text in files.items():
            self.put(self.seeder, path, text)
        self.commit(self.seeder, "on the record branch")
        self.git(self.seeder, "push", "-q", "origin", "HEAD:refs/heads/" + self.branch)
        self.git(self.seeder, "checkout", "-q", STORE)
        self.start = self.tip()

    def steps_tree(self):
        return self.git(self.bare, "rev-parse", self.branch + ":roadmap/data/steps")

    def file_built_now(self, keyed=True):
        """Commit a status file built from the steps as they are; with keyed False, one from before `stepsTree`."""
        data = status_data(OLD_BUILT)
        if keyed:
            data["build"]["stepsTree"] = self.steps_tree()
        self.on_record({STATUS_PATH: status_text(data)})
        return data

    def change_a_step(self):
        self.on_record({self.STEP: json.dumps({"id": "s-one", "status": "done"}) + "\n"})

    def write_item(self, mode="", **more):
        return self.store([write("set", "items/item-0003", item(3))], branch=self.branch,
                          env=status_stub.env(self.env, self.log, mode), **more)

    def assertRebuilt(self, done):
        new = self.assertWrote(done)
        calls = status_stub.calls(self.log)
        self.assertEqual(len(calls), 1, "the write did not run the build once: %r\n%s" % (calls, done.stdout + done.stderr))
        self.assertIn("--status-json", calls[0])
        self.assertNotIn("--live", calls[0], "the build was given a live file")
        self.assertEqual(self.paths_of(new), {STATUS_PATH, "waiting/items/item-0003.json"},
                         "the new status file and the write are not in one commit")
        self.assertEqual(self.held_status(self.branch)["build"].get("stepsTree"), self.steps_tree(),
                         "the committed file was not built from the steps on the branch")

    def test_a_changed_step_gives_a_new_status_file_in_the_writes_commit(self):
        self.file_built_now()
        self.change_a_step()
        self.assertRebuilt(self.write_item())

    def test_a_store_branch_of_another_name_is_built_too(self):
        self.branch = STORE
        self.file_built_now()
        self.change_a_step()
        self.assertRebuilt(self.write_item())

    def test_a_build_keeps_the_old_files_live_data_and_with_no_old_file_reads_it_unknown(self):
        self.assertWrote(self.write_item())
        first = self.held_status(LIVE)["build"]
        self.assertTrue(first["live"]["read"].startswith("unknown"), "with no old file the live read is not unknown")
        self.assertNotIn("pulls", first["live"], "with no old file a pull list was made up")
        old = status_data(OLD_BUILT)
        old["build"].update(status_stub.LIVE_DATA, stepsTree=self.steps_tree())
        self.on_record({STATUS_PATH: status_text(old)})
        self.change_a_step()
        self.assertWrote(self.write_item())
        held = self.held_status(LIVE)
        self.assertEqual(held["build"]["stepsTree"], self.steps_tree(), "the file was not rebuilt")
        self.assertEqual(held["steps"], {}, "the steps are not the fresh build's")
        for key, was in status_stub.LIVE_DATA.items():
            self.assertEqual(held["build"][key], was, "the automatic build lost the old file's build.%s" % key)

    def test_a_build_keeps_an_old_landed_mark_it_does_not_make_and_its_own_entry_wins(self):
        old = status_data(OLD_BUILT)
        old["build"].update(landed={"s-one": ["#1"], "s-two": ["#2"]}, stepsTree=self.steps_tree())
        self.on_record({STATUS_PATH: status_text(old)})
        self.change_a_step()
        self.assertRebuilt(self.write_item(mode="landed"))
        self.assertEqual(self.held_status(LIVE)["build"]["landed"], {"s-one": ["#1"], "s-two": ["#3"]},
                         "the landed marks are not the old file's, with the fresh build's entry over an old one")

    def test_a_status_file_with_no_steps_tree_counts_as_changed(self):
        self.file_built_now(keyed=False)
        self.assertRebuilt(self.write_item())

    def test_a_build_that_exits_1_after_it_wrote_the_file_still_commits_it(self):
        self.file_built_now()
        self.change_a_step()
        self.assertRebuilt(self.write_item(mode="red"))

    def test_no_step_change_runs_no_build_and_leaves_the_file(self):
        held = self.file_built_now()
        new = self.assertWrote(self.write_item())
        self.assertEqual(status_stub.calls(self.log), [], "a build ran with no step change")
        self.assertEqual(self.paths_of(new), {"waiting/items/item-0003.json"})
        self.assertEqual(self.held_status(LIVE), held)

    def test_a_failed_build_leaves_the_old_file_commits_the_write_and_says_so(self):
        held = self.file_built_now()
        self.change_a_step()
        done = self.write_item(mode="fail")
        new = self.assertWrote(done)
        self.assertEqual(self.paths_of(new), {"waiting/items/item-0003.json"}, "the write did not commit alone")
        self.assertEqual(self.held_status(LIVE), held, "a failed build replaced the old status file")
        self.assertIn("status.json", done.stdout + done.stderr, "nothing says the status file was not rebuilt")

    UNASKED = "step s-one waits on the owner or a trial, and no open item names it"

    def wait_on_owner(self):
        """s-one turns to a step blocked on the owner after the status file's build, so the next write builds it again."""
        self.file_built_now()
        self.on_record({self.STEP: json.dumps({"id": "s-one", "title": "S one", "status": "blocked",
                                               "wait": {"who": "owner", "text": "the verdict"}}) + "\n"})

    def real_build_lines(self, writes):
        done = self.store(writes, branch=self.branch)  # the real roadmap build, not the stub
        self.assertWrote(done)
        self.assertEqual(self.held_status(self.branch)["build"].get("stepsTree"), self.steps_tree(),
                         "scope: the status file was not rebuilt. " + done.stdout + done.stderr)
        return [line for line in (done.stdout + done.stderr).splitlines() if "waits on the owner or a trial" in line]

    def test_a_write_tells_the_writer_of_a_waiting_step_that_no_open_item_names(self):
        self.wait_on_owner()
        self.assertEqual(self.real_build_lines([write("set", "items/item-0003", item(3))]), [self.UNASKED])

    def test_a_waiting_step_is_silent_when_an_item_on_the_branch_names_it(self):
        self.wait_on_owner()
        self.on_record({"waiting/items/item-0009.json": export_page.canonical(item(9, home="step s-one"))})
        self.assertEqual(self.real_build_lines([write("set", "items/item-0003", item(3))]), [])

    def test_a_waiting_step_is_silent_when_the_writes_own_item_names_it(self):
        self.wait_on_owner()
        self.assertEqual(self.real_build_lines([write("set", "items/item-0003", item(3, home="step s-one"))]), [])

    def test_a_status_file_passed_by_hand_wins_over_the_build(self):
        self.file_built_now()
        self.change_a_step()
        given = status_data(NEW_BUILT, state="done")
        self.assertWrote(self.write_item(status=given))
        self.assertEqual(status_stub.calls(self.log), [], "a build ran though --status was passed")
        self.assertEqual(self.held_status(LIVE), given)


def answer(n, at=WHEN, **more):
    return dict({"item": "item-%04d" % n, "n": n, "at": at}, **more)


def undo(doc_id, of, prior=None, coll="answers", act=None):
    """The body of an `undo` mail: `of` is the newest time of the record taken back, `prior` the record to put back.
    No `act` is an Undo; "withdraw" and "unwithdraw" are the page's Withdraw and its Undo."""
    body = {"coll": coll, "id": doc_id, "of": of, "prior": prior, "at": "2026-12-05T00:00:00.000Z"}
    return body if act is None else dict(body, act=act)


class MailSide(StoreCase):
    """StoreCase plus a fixture mailbox whose page address is this checkout's repo."""

    addr = PAGE_ADDR  # a subclass that sets `owner` sets this to match

    def seed(self):
        docs = seed_docs()
        docs["meta/page"]["parked"] = [{"id": "line-1", "title": "A parked line", "ref": "step"}]
        docs["items/item-0003"] = item(3)
        docs["asks/ask-1"]["reply"] = "Soon."
        return docs

    def setUp(self):
        super().setUp()
        self.assertEqual("repo/%s" % mail.repo_slug(self.clone), self.addr, "setup: the checkout is not the page's repo")
        self.mailbox = test_mail.Store(self.base, "mailbox")
        self.env.update(MAILBOX_REPO=self.mailbox.url, MAILBOX_CACHE=os.path.join(self.base, "mail-cache.git"),
                        MAILBOX_HOLD_OFF="1")

    def mail(self, mid, kind, body, re="-", sender="page/phone", addr=None):
        addr = addr or self.addr
        text = body if isinstance(body, str) else json.dumps(body)
        self.mailbox.seed(addr, mid, kind, sender, text, re_id=re)
        return mid

    def take(self, mid, branch=STORE, env=None, addr=None):
        addr = addr or self.addr
        flag = ["--store-branch", branch] if branch else []
        return subprocess.run([sys.executable, MAIL_CLI,"take", "--addr", addr, mid, *flag], cwd=self.clone,
                              env=env or self.env, capture_output=True, text=True, timeout=120)

    def changed(self, since, ref=STORE):
        """The store docs that differ between two commits, the view left out."""
        names = self.git(self.bare, "diff", "--name-only", since, ref).splitlines()
        return sorted(name for name in names if name != "waiting/view.json")

    def assertOpen(self, mid, addr=None):
        addr = addr or self.addr
        self.assertEqual([path for path in self.mailbox.files() if path.endswith("/%s.md" % mid)],
                         ["mail/%s/%s.md" % (addr, mid)], "the mail did not stay open")

    def assertTaken(self, done, mid):
        self.assertEqual(done.returncode, 0, "the mail was not taken: " + done.stdout + done.stderr)
        self.assertEqual([path for path in self.mailbox.files() if path.endswith("/%s.md" % mid)],
                         ["done/%s/%s.md" % (self.addr, mid)], "the take exited 0 and the mail is not under done/")

    def assertCaptured(self, mid, doc, since, *also):
        """The mail `mid` is taken after one commit on `since` that changes `doc` and `also` alone and names the mail."""
        done = self.take(mid)
        self.assertTaken(done, mid)
        new = self.assertWrote(done, parent=since)
        self.assertEqual(self.changed(since, new), sorted("waiting/%s.json" % name for name in (doc, *also)),
                         "capture did not change these docs alone")
        self.assertIn(mid, self.git(self.bare, "log", "-1", "--format=%B", new), "the commit does not name the mail id")
        self.assertViewMatches(new)
        return new

    def assertKept(self, mid, code="", branch=STORE, addr=PAGE_ADDR):
        """A refusal: its code is printed, no branch moves and the mail stays open. -> what was printed."""
        at, mail_at = self.tip(), self.mailbox.tip()
        done = self.take(mid, branch=branch, addr=addr)
        said = done.stdout + done.stderr
        self.assertIn("refused: " + code, said, "no refusal with this code")
        self.assertEqual(done.returncode, 1, "a refusal does not exit 1: " + said)
        self.assertEqual(self.tip(), at, "a refused capture moved the store branch")
        self.assertEqual(self.mailbox.tip(), mail_at, "a refused capture moved the mail ref")
        self.assertOpen(mid, addr)
        return said

    def page_undo_lands_before_the_move(self, mid):
        """The page deletes the open mail `mid` as soon as the store push of its take lands."""
        hook = os.path.join(self.bare, "hooks", "post-receive")
        with open(hook, "w", encoding="utf-8", newline="\n") as handle:
            handle.write('#!/bin/sh\ngit --git-dir="%s" update-ref %s %s %s 2>/dev/null\nexit 0\n'
                         % (self.mailbox.path.replace(os.sep, "/"), test_mail.REFUSED,
                            self.mailbox.without(PAGE_ADDR, mid), self.mailbox.tip()))
        os.chmod(hook, 0o755)

    def take_undone(self, mid, rerun=False, between=None, branch=STORE):
        """Take `mid` while the page takes it back: between the two pushes, or, with `rerun`, after a take whose mail
        push failed; `between()` runs after the page's delete and before that rerun. -> the store tip the capture left."""
        if rerun:
            hook = self.refuse_pushes(self.mailbox.path)
            first = self.take(mid, branch=branch)
            self.assertNotEqual(first.returncode, 0, "setup: a take the mail ref refused exited 0")
            os.remove(hook)
            self.mailbox.drop(PAGE_ADDR, mid)
        else:
            self.page_undo_lands_before_the_move(mid)
            done = first = self.take(mid, branch=branch)
            self.assertNotEqual(done.returncode, 0, "a take of a mail the page took back exited 0: " + done.stdout)
        captured = self.git(self.bare, "log", "--format=%H", "--fixed-strings", "--grep=Mail: " + mid, branch).split()
        self.assertTrue(captured, "the capture did not land before the undo: " + first.stdout + first.stderr)
        self.assertEqual([path for path in self.mailbox.files() if path.endswith("/%s.md" % mid)], [],
                         "setup: the undone mail is still in the mailbox")
        if not rerun:
            return captured[-1]
        self.assertEqual(self.tip(branch), captured[-1], "setup: the store moved past the capture")
        if between:
            between()
        done = self.undone = self.take(mid, branch=branch)  # the uncapturing take, for what it printed
        self.assertNotEqual(done.returncode, 0, "the rerun of an undone mail exited 0: " + done.stdout)
        return captured[-1]


LANE = "cloud/session_L"
GIVEN = "2026-12-10T00:00:00.000Z"  # after stale_pages.DELIVERY_CUTOFF, so a send of it can be recorded
JUDGED = ("notify-step-lane ", "answer-undelivered ", "answer-needs-reply ")


def homed(n, step="s-lane", **changes):
    return item(n, home="step " + step, owner="shiv", **changes)


def closing(n):
    """The writes that close item `n` on an answer."""
    return [write("update", "items/item-%04d" % n, {"status": "closed", "lastAnswer": answer(n, GIVEN, done=True)})]


def judged(done):
    return [line for line in (done.stdout + done.stderr).splitlines() if line.startswith(JUDGED)]


class PassOn(MailSide):
    """After a push, the writer is told what to pass on, for the docs the write touched alone."""

    def seed(self):
        docs = super().seed()
        for n in (4, 6):
            docs["items/item-%04d" % n] = homed(n)
        # item-0005 already owes a send and a reply; no case below touches it
        docs["items/item-0005"] = homed(5, status="closed", lastAnswer=answer(5, GIVEN, done=True))
        docs["answers/item-0005"] = answer(5, GIVEN, note="and why?", choice="none", commentOnly=True)
        docs["items/item-0007"] = homed(7, step="s-bad")
        return docs

    def beside(self):
        return {ruled_store.STEP_DIR + "s-lane.json": json.dumps({"id": "s-lane", "status": "open", "lane": LANE}),
                ruled_store.STEP_DIR + "s-bad.json": "{ not json"}

    def test_a_close_with_no_recorded_send_prints_answer_undelivered_for_its_doc_alone(self):
        first = self.store(closing(4))
        new = self.assertWrote(first)
        self.assertEqual(judged(first), ["answer-undelivered item-0004 (item 4, step s-lane, lane %s)" % LANE],
                         "the close did not name the lane that has no send, for its doc alone")
        sent = write("set", "receipts/item-0006", {"delivered": [{"addr": LANE, "at": "2026-12-10T00:01:00.000Z"}]})
        second = self.store([*closing(6), sent], tip=new)
        self.assertWrote(second, parent=new)
        self.assertEqual(judged(second), [], "a close with a recorded send printed a line")

    def test_a_captured_answer_prints_the_lane_to_tell_and_the_reply_owed(self):
        body = answer(4, GIVEN, note="why this one?", choice="none", label="comment", commentOnly=True)
        done = self.take(self.mail("ans-pass", "answer", body, re="item-0004"))
        self.assertTaken(done, "ans-pass")
        self.assertEqual(sorted(judged(done)), ["answer-needs-reply item-0004 (item 4, owner shiv, answered %s)" % GIVEN,
                                                "notify-step-lane %s (item 4, item-0004, step s-lane)" % LANE],
                         "the capture did not print what to pass on for its answer alone")
        lines = judged(done)
        later = answer(4, "2026-12-10T00:05:00.000Z", choice="b")
        self.take_undone(self.mail("ans-undone", "answer", later, re="item-0004"), rerun=True)
        self.assertEqual(self.doc("answers/item-0004"), body, "setup: the earlier answer did not come back")
        self.assertEqual(sorted(judged(self.undone)), sorted(lines),
                         "the take of a mail the page took back did not print what to pass on")

    def test_a_step_file_that_cannot_be_read_prints_unknown_and_the_write_stands(self):
        done = self.store(closing(7))
        self.assertWrote(done)
        said = (done.stdout + done.stderr).splitlines()
        self.assertTrue([line for line in said if line.startswith("unknown: ") and "s-bad" in line],
                        "an unreadable step file printed no unknown line: %r" % said)

    def test_a_judge_that_fails_prints_unknown_and_the_write_stands(self):
        payload = os.path.join(self.base, "writes.json")
        with open(payload, "w", encoding="utf-8") as handle:
            json.dump({"writes": closing(4)}, handle)
        out, here = io.StringIO(), os.getcwd()
        os.chdir(self.clone)
        try:
            with mock.patch.dict(os.environ, self.env, clear=True), contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(out), \
                    mock.patch.object(stale_pages, "home_lanes", side_effect=RuntimeError("judge broke")) as broke:
                code = store_write.main(["--branch", STORE, "--tip", self.start, "--writes", payload])
        finally:
            os.chdir(here)
        said = out.getvalue()
        self.assertEqual(code, 0, "the write failed: " + said)
        self.assertNotEqual(self.tip(), self.start, "the write did not land: " + said)
        self.assertTrue([line for line in said.splitlines() if line.startswith("unknown:")],
                        "a failed judge printed no unknown line (home_lanes called: %s): %r" % (broke.called, said))


class PassOnNoSteps(MailSide):
    """A store commit that holds no step folder."""

    def seed(self):
        docs = super().seed()
        docs["items/item-0004"] = homed(4)
        return docs

    def test_a_store_with_no_steps_says_no_step_lane_was_checked(self):
        done = self.store(closing(4))
        self.assertWrote(done)
        said = (done.stdout + done.stderr).splitlines()
        self.assertTrue([line for line in said if line.startswith("note: ") and "no step lane was checked" in line],
                        "nothing says the step lanes went unchecked: %r" % said)


class CaptureFanOut(MailSide):
    """A captured save with a written note says how to hand the note to an agent. A moved repo's writer runs no other check per save."""

    def seed(self):
        docs = super().seed()
        for n in (41, 42, 43, 44, 45):
            docs["items/item-%04d" % n] = item(n)
        # a noted answer the writer has read: no count takes it
        docs["answers/item-0045"] = answer(45, GIVEN, choice="a", note="why?")
        docs["receipts/item-0045"] = {"read": "2026-12-10T00:05:00.000Z"}
        # noted answers on settled items, none with a receipt that covers it: no count takes them
        for n, changes in ((46, {"status": "closed", "reply": "Because.", "replied": "2026-12-10T00:05:00.000Z"}),
                           (47, {"status": "closed"}),
                           (48, {"reply": "Because.", "replied": "2026-12-10T00:05:00.000Z"})):
            docs["items/item-%04d" % n] = item(n, **changes)
            docs["answers/item-%04d" % n] = answer(n, GIVEN, choice="a", note="why?")
        return docs

    def capture_answer(self, mid, n, body):
        done = self.take(self.mail(mid, "answer", body, re="item-%04d" % n))
        self.assertTaken(done, mid)
        return [line for line in (done.stdout + done.stderr).splitlines() if "Workflow" in line]

    def test_a_captured_noted_answer_prints_one_fan_out_line_once(self):
        body = answer(41, GIVEN, choice="a", note="I like A but explain why")
        lines = self.capture_answer("ans-noted", 41, body)
        self.assertEqual(len(lines), 1, "the capture of a noted answer printed no single fan-out line: %r" % lines)
        self.assertRegex(lines[0], r"\b41\b", "the fan-out line does not give the item number")
        self.assertRegex(lines[0], r"\bagents?\b", "the fan-out line does not say agent")
        self.assertEqual(self.capture_answer("ans-noted-again", 41, body), [], "the same save taken twice printed a second line")

    def test_each_captured_noted_answer_counts_every_unread_note(self):
        for count, n in enumerate((41, 42, 43, 44), 1):
            lines = self.capture_answer("ans-%d" % n, n, answer(n, GIVEN, choice="a", note="why?"))
            self.assertEqual(len(lines), 1, "take %d printed no single fan-out line: %r" % (count, lines))
        self.assertRegex(lines[0], r"\b4 unread\b", "the fourth take does not count four unread notes")
        for n in (41, 42, 43, 44):
            self.assertRegex(lines[0], r"\b%d\b" % n, "the fourth take does not name item %d" % n)
        self.assertNotRegex(lines[0], r"\b45\b", "the fan-out line names a read answer")

    def test_a_capture_counts_no_settled_note(self):
        lines = self.capture_answer("ans-live", 41, answer(41, GIVEN, choice="a", note="why?"))
        self.assertEqual(len(lines), 1, "the capture printed no single fan-out line: %r" % lines)
        self.assertRegex(lines[0], r"\b1 unread\b.*\b41\b", "the fan-out line counts a settled note")

    def test_a_captured_follow_up_newer_than_the_reply_on_a_closed_item_is_counted(self):
        body = answer(46, GIVEN, choice="a", note="why?", followup=True,
                      messages=[{"text": "and this?", "at": "2026-12-10T00:10:00.000Z"}])
        lines = self.capture_answer("ans-follow", 46, body)
        self.assertEqual(len(lines), 1, "the follow-up printed no single fan-out line: %r" % lines)
        self.assertRegex(lines[0], r"\b46\b", "the fan-out line does not name the followed-up item")

    def test_a_captured_answer_with_no_unread_note_prints_no_fan_out_line(self):
        read = write("set", "receipts/item-0043", {"read": "2026-12-10T00:05:00.000Z"})
        self.assertWrote(self.store([read]))
        for why, mid, n, note in (("a pick with no note", "ans-plain", 42, ""), ("a read answer", "ans-read", 43, "why?")):
            with self.subTest(why):
                lines = self.capture_answer(mid, n, answer(n, GIVEN, choice="a", note=note))
                self.assertEqual(lines, [], "%s printed a fan-out line" % why)


class Capture(MailSide):
    def test_capture_writes_each_answer_shape_then_takes_the_mail(self):
        rows = (("pick", "item-0003", answer(3, note="", choice="a", label="A: Red")),
                ("comment", "item-0002", answer(2, note="why this one?", choice="none", label="comment", commentOnly=True)),
                ("park", "item-0001", answer(1, "2026-12-02T00:00:00.000Z", act="park", note="later")),
                # copy-of: hooks/test_feedback_inbox.py: the parked record page.html answerBody writes; only its keys match, and no non-test file holds them for Python
                ("unpark", "park.line-1", {"parked": True, "id": "line-1", "act": "unpark", "ref": "step", "note": "",
                                           "at": WHEN}))
        for name, target, body in rows:
            with self.subTest(name):
                since = self.tip()
                self.assertCaptured(self.mail("ans-" + name, "answer", body, re=target), "answers/" + target, since)
                self.assertEqual(self.doc("answers/" + target), body)

    def test_capture_creates_an_ask_and_never_overwrites_one(self):
        # The hosted page's files: each id is a 40-hex commit of the mailbox repo (plan page-files).
        files = [{"id": "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567", "name": "shot.png", "type": "image/png", "size": 9}]
        for mid, re, body in (("ask-2", "-", {"id": "ask-2", "text": "Can it wait?", "at": WHEN, "files": files}),
                              ("ask-3", "ask-1", {"id": "ask-3", "text": "Why?", "at": WHEN, "re": "ask-1", "about": 3})):
            with self.subTest(mid):
                since = self.tip()
                self.assertCaptured(self.mail(mid, "ask", body, re=re), "asks/" + mid, since)
                self.assertEqual(self.doc("asks/" + mid), body)
        stored, since = self.doc("asks/ask-1"), self.tip()
        for mid, text in (("ask-1", "What is next"), ("ask-1-other", "Replaced")):
            with self.subTest(replay=mid):
                self.assertTaken(self.take(self.mail(mid, "ask", {"id": "ask-1", "text": text, "at": WHEN})), mid)
                self.assertEqual(self.doc("asks/ask-1"), stored, "a replayed ask replaced the doc and its session reply")
                self.assertEqual(self.changed(since), [])

    def test_capture_read_mark_changes_only_dismissed(self):
        later = "2026-12-03T00:00:00.000Z"
        for mid, doc, to in (("read-item", "items/item-0001", later), ("unread-item", "items/item-0002", None),
                             ("unread-ask", "asks/ask-1", None)):
            with self.subTest(mid):
                since, before = self.tip(), self.doc(doc)
                coll, key = doc.split("/")
                mark = {"coll": coll, "id": key, "dismissed": to, "at": later, "title": "not a mark field"}
                self.assertCaptured(self.mail(mid, "read", mark), doc, since)
                self.assertEqual(self.doc(doc), dict(before, dismissed=to), "a read mark changed more than dismissed")
        mark = {"coll": "answers", "id": "item-0001", "dismissed": later, "at": later}
        self.assertKept(self.mail("read-answer", "read", mark))

    def test_capture_rerun_after_a_take_that_failed_commits_once(self):
        # A parked line has no item, so no lastAnswer: only the mail id in the history says this mail was written.
        # copy-of: hooks/test_feedback_inbox.py: the parked record page.html answerBody writes; only its keys match, and no non-test file holds them for Python
        body = {"parked": True, "id": "line-1", "act": "unpark", "ref": "step", "note": "", "at": WHEN}
        mid = self.mail("ans-rerun", "answer", body, re="park.line-1")
        hook = self.refuse_pushes(self.mailbox.path)
        first = self.take(mid)
        said = first.stdout + first.stderr
        new = self.tip()
        self.assertEqual(self.git(self.bare, "rev-list", "--count", "%s..%s" % (self.start, new)), "1",
                         "the store write did not land before the take: " + said)
        self.assertIn(mid, self.git(self.bare, "log", "-1", "--format=%B", new), "the commit does not name the mail id")
        self.assertNotEqual(first.returncode, 0, "a take the mail ref refused exited 0")
        self.assertOpen(mid)
        # the session closes the parked line's answer before the rerun
        self.assertWrote(self.store([write("delete", "answers/park.line-1")], tip=new), parent=new)
        closed = self.tip()
        os.remove(hook)
        self.assertTaken(self.take(mid), mid)
        self.assertEqual(self.tip(), closed, "the rerun committed again")
        self.assertIsNone(self.doc("answers/park.line-1"), "the rerun brought back the closed answer")
        # allowed: an id that is a prefix of the captured one is another mail
        later = dict(body, at="2026-12-02T00:00:00.000Z")
        self.assertCaptured(self.mail("ans-re", "answer", later, re="park.line-1"), "answers/park.line-1", closed)

    def test_capture_takes_an_older_answer_and_keeps_the_newer(self):
        half = "2026-12-01T00:00:00.500Z"  # as strings, WHEN sorts after this later time
        newer = answer(3, half, choice="b")
        follow = answer(3, half, choice="b", followup=True,
                        messages=[{"text": "and this?", "at": "2026-12-01T00:00:09.000Z"}])
        since = self.tip()
        self.assertCaptured(self.mail("ans-newer", "answer", newer, re="item-0003"), "answers/item-0003", since)
        for name, body, kept in (("older", answer(3, choice="a"), newer),
                                 ("followup", follow, follow),  # the old `at`, a newer message
                                 ("behind-the-message", answer(3, "2026-12-01T00:00:05Z", choice="a"), follow)):
            with self.subTest(name):
                self.assertTaken(self.take(self.mail("ans-" + name, "answer", body, re="item-0003")), "ans-" + name)
                self.assertEqual(self.doc("answers/item-0003"), kept)

    def test_capture_does_not_bring_back_an_answer_after_its_item_closed(self):
        half = "2026-12-01T00:00:00.500Z"
        given = answer(3, half, done=True)
        batch = self.close_batch(item(3), given)
        batch["writes"] = [write_ for write_ in batch["writes"] if write_["collection"] != "answers"]
        self.assertWrote(self.store(batch["writes"]))
        closed = self.tip()
        for name, body in (("same", given), ("older", answer(3, done=True))):
            with self.subTest(name):
                self.assertTaken(self.take(self.mail("ans-" + name, "answer", body, re="item-0003")), "ans-" + name)
                self.assertIsNone(self.doc("answers/item-0003"), "an answer came back after its item closed")
                self.assertEqual(self.changed(closed), [])
        # allowed: an open item that holds a lastAnswer still takes what the owner sends after it
        self.assertWrote(self.store([write("update", "items/item-0002", {"lastAnswer": answer(2, half, done=True)})],
                                    tip=closed), parent=closed)
        for name, body in (("reply-follow-up", answer(2, half, done=True, followup=True,
                                                      messages=[{"text": "and this?", "at": "2026-12-01T00:00:09.000Z"}])),
                           ("later", answer(2, "2026-12-01T00:00:10.000Z", done=True))):
            with self.subTest(name):
                since = self.tip()
                self.assertCaptured(self.mail("ans-" + name, "answer", body, re="item-0002"), "answers/item-0002", since)
                self.assertEqual(self.doc("answers/item-0002"), body)

    def test_capture_without_a_store_branch_refuses_and_inform_is_taken(self):
        rows = (("answer", answer(3, done=True), "item-0003"),
                ("ask", {"id": "ask-2", "text": "x", "at": WHEN}, "-"),
                ("read", {"coll": "items", "id": "item-0001", "dismissed": WHEN, "at": WHEN}, "-"),
                ("undo", undo("item-0001", WHEN), "-"))
        for kind, body, re in rows:
            with self.subTest(kind):
                self.assertKept(self.mail("bare-" + kind, kind, body, re=re), "store-branch", branch=None)
        for mid, branch in (("note-plain", None), ("note-flagged", STORE)):
            with self.subTest(mid):
                self.mail(mid, "inform", "for your information", sender="pc/box/acme-widgets")
                self.assertTaken(self.take(mid, branch=branch), mid)
                self.assertEqual(self.tip(), self.start, "an inform mail wrote to the store")

    def test_capture_refuses_mail_from_a_pc_address(self):
        for kind, body, re in (("answer", answer(3, done=True), "item-0003"),
                               ("ask", {"id": "ask-2", "text": "x", "at": WHEN}, "-"),
                               ("read", {"coll": "items", "id": "item-0001", "dismissed": WHEN, "at": WHEN}, "-"),
                               ("undo", undo("item-0001", WHEN), "-")):
            with self.subTest(kind):
                self.assertKept(self.mail("pc-" + kind, kind, body, re=re, sender="pc/box/acme-widgets"), "sender")

    def test_capture_refuses_mail_for_another_repos_address(self):
        for mid, addr, kind, body, re in (
                ("other-repo", "repo/other-gadgets", "answer", answer(3, done=True), "item-0003"),
                ("undo-other-repo", "repo/other-gadgets", "undo", undo("item-0001", WHEN), "-"),
                ("longer-name", PAGE_ADDR + "-two", "ask", {"id": "ask-2", "text": "x", "at": WHEN}, "-"),
                ("not-repo", "pc/box/acme-widgets", "read",
                 {"coll": "items", "id": "item-0001", "dismissed": WHEN, "at": WHEN}, "-")):
            with self.subTest(addr):
                self.assertKept(self.mail(mid, kind, body, re=re, addr=addr), "address", addr=addr)
        # allowed: the same answer sent to this checkout's own address
        since = self.tip()
        self.assertCaptured(self.mail("own-repo", "answer", answer(2, done=True), re="item-0002"), "answers/item-0002",
                            since)

    def test_capture_refuses_a_body_that_is_not_json(self):
        for kind in ("answer", "ask", "read", "undo"):
            with self.subTest(kind):
                self.assertKept(self.mail("text-" + kind, kind, "sent from the bare form", re="item-0003"), "body")
        mark = {"coll": "items", "id": "item-0001", "at": WHEN}
        for name, kind, body in (("answer-no-at", "answer", {"item": "item-0003", "n": 3, "done": True}),
                                 ("answer-bad-at", "answer", answer(3, "soon", done=True)),
                                 ("mark-word", "read", dict(mark, dismissed="soon")),
                                 ("mark-number", "read", dict(mark, dismissed=1)),
                                 ("ask-no-id", "ask", {"text": "x", "at": WHEN}),
                                 ("ask-path-id", "ask", {"id": "ask/2", "text": "x", "at": WHEN}),
                                 # a body that lost its `prior` must not read as "delete"
                                 ("undo-no-prior", "undo", {"coll": "answers", "id": "item-0001", "of": WHEN,
                                                            "at": WHEN})):
            with self.subTest(name):
                self.assertKept(self.mail(name, kind, body, re="item-0003"), "body")

    def test_capture_refuses_a_missing_target(self):
        for name, kind, body, re, code in (
                ("answer", "answer", answer(9999, done=True), "item-9999", "missing"),
                ("item-mark", "read", {"coll": "items", "id": "item-9999", "dismissed": WHEN, "at": WHEN}, "-", "missing"),
                ("ask-mark", "read", {"coll": "asks", "id": "ask-9", "dismissed": WHEN, "at": WHEN}, "-", "missing"),
                ("unparked-line", "answer", {"parked": True, "id": "line-9", "act": "unpark", "at": WHEN},
                 "park.line-9", "missing"),
                ("answer-with-no-re", "answer", answer(3, done=True), "-", "")):
            with self.subTest(name):
                self.assertKept(self.mail(name, kind, body, re=re), code)

    def test_capture_refuses_private_data_and_does_not_print_it(self):
        private = "jo.smith" + "@" + "mailhost.org"  # built here, so no file holds it
        for kind, body, re in (("answer", answer(3, note="write " + private), "item-0003"),
                               ("ask", {"id": "ask-2", "text": "write " + private, "at": WHEN}, "-")):
            with self.subTest(kind):
                said = self.assertKept(self.mail("private-" + kind, kind, body, re=re), "private")
                self.assertNotIn(private, said)
        with self.subTest("undo-prior"):
            body = undo("item-0001", WHEN, answer(1, note="write " + private))
            said = self.assertKept(self.mail("private-undo", "undo", body), "private")
            self.assertNotIn(private, said)
        token = "ghp_" + "a1B2" * 9  # a path part, so it can be a mail id or a doc id; built here too
        for name, mid, re in (("in-the-mail-id", token, "item-0003"), ("in-the-doc-id", "private-doc", token)):
            with self.subTest(name):
                self.assertKept(self.mail(mid, "answer", answer(3, done=True), re=re), "private")

    def test_capture_refuses_the_live_record_branch(self):
        mid = self.mail("ans-live", "answer", answer(3, done=True), re="item-0003")
        live = self.tip(LIVE)
        self.assertKept(mid, "live-branch", branch=LIVE)
        self.assertEqual(self.tip(LIVE), live, "capture wrote the live record branch")

    def test_capture_takes_mail_into_a_switched_record_branch(self):
        given = answer(3, done=True)
        for hosted, doc_id in ((True, "item-0003"), (False, "item-0002")):  # false is the way back
            with self.subTest(hosted=hosted):
                self.mark(hosted)
                body = dict(given, item=doc_id, n=int(doc_id[-1]))
                mid = self.mail("ans-switched-" + doc_id, "answer", body, re=doc_id)
                self.assertTaken(self.take(mid, branch=LIVE), mid)
                self.assertEqual(self.doc("answers/" + doc_id, ref=LIVE), body, "the answer is not on the record branch")

    def test_capture_keeps_the_mail_open_when_the_store_push_fails(self):
        mid = self.mail("ans-push", "answer", answer(3, done=True), re="item-0003")
        self.refuse_pushes(self.bare)
        self.assertKept(mid, "push")

    @unittest.skipUnless(os.name == "posix", "the git shim is a script on PATH")
    def test_capture_judges_the_mail_again_when_another_writer_closed_the_item(self):
        given = answer(3, done=True)
        theirs = self.elsewhere("items/item-0003", item(3, status="closed", lastAnswer=given))
        env, log = self.racing([theirs])
        mid = self.mail("ans-raced", "answer", given, re="item-0003")
        done = self.take(mid, env=env)
        # two: the store push the other writer beat, then the mailbox push; one alone is the mailbox's
        self.assertGreaterEqual(self.pushes(log), 2, "setup: no store push met the other writer")
        self.assertTaken(done, mid)
        self.assertIsNone(self.doc("answers/item-0003"), "the answer was written over the write that closed its item")
        self.assertEqual(self.tip(), theirs, "capture committed after the other writer closed the item")


# The cases the page's data layer runs too (tests/page.test.mjs), so the two copies of the rules cannot drift.
with open(os.path.join(HERE, "tests", "overlay_cases.json"), encoding="utf-8") as handle:
    OVERLAY = json.load(handle)


class OverlayCases(MailSide):
    def seed(self):
        return {"%s/%s" % (coll, key): doc for coll, docs in OVERLAY["docs"].items() for key, doc in docs.items()}

    def test_capture_writes_what_the_page_lays_over_the_view(self):
        for number, case in enumerate(OVERLAY["cases"]):
            with self.subTest(case["name"]):
                for index, sent in enumerate(case["mail"]):
                    mid = self.mail("ov-%d-%d" % (number, index), sent["kind"], sent["body"], re=sent.get("re", "-"),
                                    sender=sent["from"])
                    done = self.take(mid)
                    refused = sent.get("refused", case.get("refused"))
                    if refused:
                        self.assertIn("refused: " + refused, done.stdout + done.stderr,
                                      "capture did not refuse with this code")
                    else:
                        self.assertTaken(done, mid)
                for want in [case, *case.get("also", [])]:
                    found = self.doc("%s/%s" % (want["coll"], want["id"]))
                    if "field" in want:
                        found = (found or {}).get(want["field"])
                    self.assertEqual(found, want["want"], "the store holds the wrong doc: %s/%s" % (want["coll"], want["id"]))


T1, T2, T3 = "2026-12-02T00:00:00.000Z", "2026-12-03T00:00:00.000Z", "2026-12-04T00:00:00.000Z"


class UndoCapture(MailSide):
    """Undo and Withdraw from the phone, after `mail take` has captured what they take back."""

    def seed(self):
        docs = super().seed()
        for n in (1, 3):
            docs["receipts/item-%04d" % n] = {"filed": WHEN}
        # a ruling, as page.html isRuling reads it: closed, filed by the arbiter's writer
        docs["items/item-0004"] = item(4, kind="decision", status="closed", arbiter=True)
        return docs

    def give(self, mid, body, re, kind="answer"):
        """Capture one record as the page sent it."""
        self.assertTaken(self.take(self.mail(mid, kind, body, re=re)), mid)

    def reply(self, doc_id, answer):
        """The writer replies to `answer`: the item stays open and holds it as `lastAnswer`."""
        at = self.tip()
        batch = self.close_batch(self.doc("items/" + doc_id), answer, reply="Because.")
        self.assertWrote(self.store(batch.pop("writes"), tip=at, **batch), parent=at)
        self.assertEqual(self.doc("items/" + doc_id)["lastAnswer"]["at"], answer["at"], "setup: the reply kept no answer")

    def take_back(self, mid, body, doc, *also):
        """The undo `mid` is one commit that changes `doc` and `also` alone."""
        since = self.tip()
        self.assertCaptured(self.mail(mid, "undo", body), doc, since, *also)

    def take_nothing(self, mid, body):
        """The undo `mid` is taken and writes nothing."""
        since = self.tip()
        self.assertTaken(self.take(self.mail(mid, "undo", body)), mid)
        self.assertEqual(self.tip(), since, "an undo of a record the store no longer holds wrote to the store")

    def test_undo_of_a_first_answer_deletes_it_and_its_receipt(self):
        self.give("ans-first", answer(3, done=True), "item-0003")
        # `of` is a time, not a string: the same instant written with milliseconds
        self.take_back("undo-first", undo("item-0003", "2026-12-01T00:00:00.000Z"), "answers/item-0003",
                       "receipts/item-0003")
        self.assertIsNone(self.doc("answers/item-0003"), "the answer is still stored")
        self.assertIsNone(self.doc("receipts/item-0003"), "the stale receipt is still stored")
        self.assertEqual(self.doc("receipts/item-0001"), {"filed": WHEN}, "another item's receipt went")

    def test_undo_of_a_close_keeps_the_receipt(self):
        self.give("ans-close", answer(3, act="close"), "item-0003")
        self.take_back("undo-close", undo("item-0003", WHEN), "answers/item-0003")
        self.assertEqual(self.doc("receipts/item-0003"), {"filed": WHEN})

    def test_undo_of_a_changed_answer_restores_the_earlier_one(self):
        first, second = answer(3, T1, choice="a"), answer(3, T2, choice="b")
        self.give("ans-first", first, "item-0003")
        self.give("ans-second", second, "item-0003")
        self.take_back("undo-second", undo("item-0003", T2, first), "answers/item-0003")
        self.assertEqual(self.doc("answers/item-0003"), first)
        self.assertEqual(self.doc("receipts/item-0003"), {"filed": WHEN}, "a restored answer lost its receipt")
        day = "2026-12-%02dT00:00:00.000Z"
        # the writer replied to the follow-up sent after `used`, so `used` is not the kept pick and must not come back
        for name, first_day, mark in (("after-a-plain-pick", 4, {}), ("after-a-follow-up", 6, {"followup": True})):
            used = answer(3, day % first_day, choice="a", **mark)
            asked = answer(3, day % (first_day + 1), choice="b", followup=True)
            self.give("ans-used-" + name, used, "item-0003")
            self.give("ans-asked-" + name, asked, "item-0003")
            self.reply("item-0003", asked)
            with self.subTest(name):
                self.take_back("undo-" + name, undo("item-0003", asked["at"], used), "answers/item-0003")
                self.assertIsNone(self.doc("answers/item-0003"), "an Undo stored the pick before the replied follow-up")
        # a kept follow-up got its reply: the Undo of what the owner sends over it puts it back, as the page does
        kept = answer(3, day % 10, choice="a", followup=True)
        self.give("ans-kept", kept, "item-0003")
        self.reply("item-0003", kept)
        # That answers it: page.html answerBody keeps the pick, under a new `at` and act "close"
        closing = dict(kept, at=day % 12, act="close")
        for name, over in (("changed-pick", answer(3, day % 11, choice="b")), ("that-answers-it", closing)):
            self.give("ans-over-" + name, over, "item-0003")
            with self.subTest(name):
                self.take_back("undo-" + name, undo("item-0003", over["at"], kept), "answers/item-0003")
                self.assertEqual(self.doc("answers/item-0003"), kept, "an Undo lost the kept follow-up")

    def test_undo_of_an_added_message_goes_by_the_message_time(self):
        first = answer(3, T1, choice="a", followup=True)
        added = dict(first, messages=[{"text": "and this?", "at": T2}])
        self.give("ans-first", first, "item-0003")
        # a reply keeps a follow-up's answer stored, with the same `at` as `lastAnswer`: the Undo still restores it
        self.reply("item-0003", first)
        self.assertEqual(self.doc("answers/item-0003"), first, "setup: the reply deleted the follow-up")
        self.give("ans-added", added, "item-0003")
        self.take_nothing("undo-before-the-message", undo("item-0003", T1))
        self.assertEqual(self.doc("answers/item-0003"), added)
        self.take_back("undo-added", undo("item-0003", T2, first), "answers/item-0003")
        self.assertEqual(self.doc("answers/item-0003"), first)

    def test_undo_of_an_added_message_over_a_kept_answer_keeps_the_receipt(self):
        # No answers doc: the page builds the message on the item's lastAnswer, keeps its `at`, and its Undo
        # sends no `prior` and leaves the receipt. The message being newer than `at` marks such a record.
        kept = answer(3, T1, choice="a", followup=True)
        since = self.tip()
        self.assertWrote(self.store([write("update", "items/item-0003", {"lastAnswer": kept})], tip=since), parent=since)
        self.give("ans-added", dict(kept, messages=[{"text": "and this?", "at": T2}]), "item-0003")
        self.take_back("undo-added", undo("item-0003", T2), "answers/item-0003")
        self.assertEqual(self.doc("receipts/item-0003"), {"filed": WHEN}, "the kept answer lost its receipt")
        # a changed answer carries its old messages under a newer `at`: that is no added message
        self.give("ans-changed", answer(3, T3, choice="b", messages=[{"text": "and this?", "at": T2}]), "item-0003")
        self.take_back("undo-changed", undo("item-0003", T3), "answers/item-0003", "receipts/item-0003")

    def test_undo_of_an_ask_deletes_that_ask_alone(self):
        stored = self.doc("asks/ask-1")
        self.give("ask-2", {"id": "ask-2", "text": "Can it wait?", "at": T1}, "-", kind="ask")
        self.take_nothing("undo-wrong-time", undo("ask-1", T1, coll="asks"))
        self.take_back("undo-ask", undo("ask-2", T1, coll="asks"), "asks/ask-2")
        self.assertIsNone(self.doc("asks/ask-2"), "the ask is still stored")
        self.assertEqual(self.doc("asks/ask-1"), stored, "another ask changed")

    def test_undo_of_a_park_or_unpark_puts_back_what_was_there(self):
        before = self.doc("answers/item-0001")
        self.give("ans-park", answer(1, T1, act="park", note="later"), "item-0001")
        self.take_back("undo-park", undo("item-0001", T1, before), "answers/item-0001")
        self.assertEqual(self.doc("answers/item-0001"), before)
        # copy-of: hooks/test_feedback_inbox.py: the parked record page.html answerBody writes; only its keys match, and no non-test file holds them for Python
        self.give("ans-unpark", {"parked": True, "id": "line-1", "act": "unpark", "ref": "step", "note": "", "at": T1},
                  "park.line-1")
        self.take_back("undo-unpark", undo("park.line-1", T1), "answers/park.line-1")
        self.assertIsNone(self.doc("answers/park.line-1"), "the unpark is still stored")

    def test_undo_after_a_newer_answer_writes_nothing(self):
        older, newer = answer(3, T1, choice="a"), answer(3, T2, choice="b")
        self.give("ans-older", older, "item-0003")
        self.give("ans-newer", newer, "item-0003")
        for name, prior in (("delete", None), ("restore", answer(3, choice="c"))):
            with self.subTest(name):
                self.take_nothing("undo-" + name, undo("item-0003", T1, prior))
                self.assertEqual(self.doc("answers/item-0003"), newer)
        self.assertEqual(self.doc("receipts/item-0003"), {"filed": WHEN}, "an undo that wrote nothing took the receipt")
        self.take_back("undo-newest", undo("item-0003", T2, older), "answers/item-0003")
        # a reply used the older answer and deleted it: an Undo of a later one takes that one back and restores nothing
        self.reply("item-0003", older)
        self.assertIsNone(self.doc("answers/item-0003"), "setup: the reply left the answer")
        self.give("ans-again", newer, "item-0003")
        receipt = self.doc("receipts/item-0003")
        self.assertIsNotNone(receipt, "setup: the reply left no receipt")
        self.take_back("undo-to-a-used-answer", undo("item-0003", T2, older), "answers/item-0003")
        self.assertIsNone(self.doc("answers/item-0003"), "an Undo to a used answer left an answer stored")
        self.assertEqual(self.doc("receipts/item-0003"), receipt, "an Undo to a used answer changed the receipt")
        # control: a `prior` newer than `lastAnswer` was never used, so it is restored
        self.give("ans-third", answer(3, T3, choice="c"), "item-0003")
        self.take_back("undo-to-an-unused-answer", undo("item-0003", T3, newer), "answers/item-0003")
        self.assertEqual(self.doc("answers/item-0003"), newer)

    def test_undo_after_the_writer_closed_the_item_writes_nothing(self):
        given = answer(3, T1, done=True)
        self.give("ans-given", given, "item-0003")
        at = self.tip()
        batch = self.close_batch(item(3), given)
        self.assertWrote(self.store(batch.pop("writes"), tip=at, **batch), parent=at)
        self.assertIsNone(self.doc("answers/item-0003"), "setup: the close left the answer")
        receipt = self.doc("receipts/item-0003")
        for name, prior in (("delete", None), ("restore", answer(3, done=True))):
            with self.subTest(name):
                self.take_nothing("undo-" + name, undo("item-0003", T1, prior))
                self.assertIsNone(self.doc("answers/item-0003"), "an answer came back after its item closed")
                self.assertEqual(self.doc("receipts/item-0003"), receipt, "the close's receipt changed")
        # control: the same kind of mail still takes back a record the store holds
        self.take_back("undo-held", undo("item-0001", WHEN), "answers/item-0001", "receipts/item-0001")

    def test_withdraw_deletes_the_answer_and_keeps_the_receipt(self):
        given = answer(3, T1, done=True)
        self.give("ans-given", given, "item-0003")
        self.take_nothing("withdraw-other-time", undo("item-0003", T2, act="withdraw"))
        self.assertEqual(self.doc("answers/item-0003"), given)
        self.take_back("withdraw-given", undo("item-0003", T1, act="withdraw"), "answers/item-0003")
        self.assertIsNone(self.doc("answers/item-0003"), "the withdrawn answer is still stored")
        self.assertEqual(self.doc("receipts/item-0003"), {"filed": WHEN}, "a Withdraw took the receipt")

    def test_unwithdraw_restores_on_an_open_item_or_parked_line(self):
        # copy-of: hooks/test_feedback_inbox.py: the parked record page.html answerBody writes; only its keys match, and no non-test file holds them for Python
        line = {"parked": True, "id": "line-1", "act": "unpark", "ref": "step", "note": "", "at": T1}
        # a ruling is closed, and the overturn on it is still the owner's to withdraw and put back
        over = answer(4, T1, choice="overturn")
        for name, target, given in (("item", "item-0003", answer(3, T1, done=True)), ("line", "park.line-1", line),
                                    ("ruling", "item-0004", over)):
            with self.subTest(name):
                self.give("ans-" + name, given, target)
                self.take_back("withdraw-" + name, undo(target, T1, act="withdraw"), "answers/" + target)
                self.take_back("unwithdraw-" + name, undo(target, None, given, act="unwithdraw"), "answers/" + target)
                self.assertEqual(self.doc("answers/" + target), given)
        self.assertEqual(self.doc("receipts/item-0003"), {"filed": WHEN})

    def test_unwithdraw_writes_nothing_over_a_record_or_a_closed_target(self):
        given, newer = answer(3, T1, done=True), answer(3, T2, done=True)
        self.give("ans-newer", newer, "item-0003")
        self.take_nothing("unwithdraw-over-a-record", undo("item-0003", None, given, act="unwithdraw"))
        self.assertEqual(self.doc("answers/item-0003"), newer, "a stored record was replaced")
        at = self.tip()
        batch = self.close_batch(item(3), newer)
        self.assertWrote(self.store(batch.pop("writes"), tip=at, **batch), parent=at)
        self.assertIsNone(self.doc("answers/item-0003"), "setup: the close left the answer")
        for name, target in (("closed-item", "item-0003"), ("no-item", "item-9999"), ("no-line", "park.line-9")):
            with self.subTest(name):
                self.take_nothing("unwithdraw-" + name, undo(target, None, given, act="unwithdraw"))
                self.assertIsNone(self.doc("answers/" + target), "an answer came back for a target that is not open")
        # only an overturn comes back on a ruling, and an overturn opens no other closed item
        for name, target, prior in (("ruling-no-overturn", "item-0004", answer(4, T1, choice="a")),
                                    ("overturn-no-ruling", "item-0003", answer(3, T3, choice="overturn"))):
            with self.subTest(name):
                self.take_nothing("unwithdraw-" + name, undo(target, None, prior, act="unwithdraw"))
                self.assertIsNone(self.doc("answers/" + target), "an answer came back on a closed item")
        # control: the same kind of mail restores on an item that is open and holds no record
        back = answer(2, T1, done=True)
        self.take_back("unwithdraw-open", undo("item-0002", None, back, act="unwithdraw"), "answers/item-0002")
        self.assertEqual(self.doc("answers/item-0002"), back)
        # a reply used that answer and deleted it: the item is open, and the used answer must not come back
        self.reply("item-0002", back)
        self.assertIsNone(self.doc("answers/item-0002"), "setup: the reply left the answer")
        self.take_nothing("unwithdraw-a-used-answer", undo("item-0002", None, back, act="unwithdraw"))
        self.assertIsNone(self.doc("answers/item-0002"), "the used answer is stored again")

    def test_undo_rerun_after_a_take_that_failed_commits_once(self):
        mid = self.mail("undo-rerun", "undo", undo("item-0001", WHEN))
        held = self.doc("answers/item-0001")
        hook = self.refuse_pushes(self.mailbox.path)
        first = self.take(mid)
        said = first.stdout + first.stderr
        new = self.tip()
        self.assertEqual(self.git(self.bare, "rev-list", "--count", "%s..%s" % (self.start, new)), "1",
                         "the undo did not land before the take: " + said)
        self.assertIn(mid, self.git(self.bare, "log", "-1", "--format=%B", new), "the commit does not name the mail id")
        self.assertNotEqual(first.returncode, 0, "a take the mail ref refused exited 0")
        self.assertOpen(mid)
        # the same record is stored again, so only the mail id in the history says this undo was written
        self.git(self.seeder, "pull", "-q", "--ff-only", "origin", STORE)
        again = self.elsewhere("answers/item-0001", held)
        self.git(self.seeder, "push", "-q", "origin", STORE)
        os.remove(hook)
        self.assertTaken(self.take(mid), mid)
        self.assertEqual(self.tip(), again, "the rerun committed again")
        self.assertEqual(self.doc("answers/item-0001"), held)

    def test_take_undone_after_capture_takes_the_record_back(self):
        with self.subTest("first-answer"):
            self.take_undone(self.mail("und-first", "answer", answer(3, T1, done=True), re="item-0003"))
            self.assertIsNone(self.doc("answers/item-0003"), "the undone first answer is still stored")
            self.assertIsNone(self.doc("receipts/item-0003"), "the undone first answer kept its receipt")
        with self.subTest("replaced-answer"):
            held = self.doc("answers/item-0001")
            self.take_undone(self.mail("und-over", "answer", answer(1, T1, choice="b"), re="item-0001"))
            self.assertEqual(self.doc("answers/item-0001"), held, "the replaced answer did not come back")
            self.assertEqual(self.doc("receipts/item-0001"), {"filed": WHEN}, "the replaced answer lost its receipt")
        with self.subTest("ask"):
            self.take_undone(self.mail("und-ask", "ask", {"id": "ask-2", "text": "Can it wait?", "at": T1}))
            self.assertIsNone(self.doc("asks/ask-2"), "the undone ask is still stored")
            self.assertIsNotNone(self.doc("asks/ask-1"), "another ask went")
        with self.subTest("withdraw"):
            given = answer(2, T1, done=True)
            self.give("und-given", given, "item-0002")
            self.take_undone(self.mail("und-withdraw", "undo", undo("item-0002", T1, act="withdraw")))
            self.assertEqual(self.doc("answers/item-0002"), given, "the undone Withdraw left the answer deleted")
        self.assertViewMatches(self.tip())

    def test_take_undone_takes_the_record_back_from_a_switched_record_branch(self):
        self.mark(True)
        mid = self.mail("ans-switched-undone", "answer", answer(3, done=True), re="item-0003")
        captured = self.take_undone(mid, rerun=True, branch=LIVE)
        self.assertEqual(self.doc("answers/item-0003", ref=captured), answer(3, done=True),
                         "setup: the capture wrote no answer")
        self.assertIsNone(self.doc("answers/item-0003", ref=LIVE), "the undone answer is still on the record branch")

    def test_take_rerun_after_a_crash_and_an_undo_takes_the_record_back(self):
        with self.subTest("untouched"):
            self.take_undone(self.mail("rer-first", "answer", answer(3, T1, done=True), re="item-0003"), rerun=True)
            self.assertIsNone(self.doc("answers/item-0003"), "the undone answer is still stored after the rerun")
        # control: a mail under done/ was taken, not taken back, so a second take writes nothing
        with self.subTest("already-taken"):
            given = answer(2, T1, done=True)
            self.give("rer-taken", given, "item-0002")
            at = self.tip()
            self.assertNotEqual(self.take("rer-taken").returncode, 0, "a second take of a taken mail exited 0")
            self.assertEqual(self.tip(), at, "a second take wrote to the store")
            self.assertEqual(self.doc("answers/item-0002"), given, "a second take took the answer back")
        # a newer answer landed after the capture: the undo is of the older one, so nothing is written
        with self.subTest("a-newer-answer-since"):
            mid = self.mail("rer-older", "answer", answer(3, T2, choice="a"), re="item-0003")
            hook = self.refuse_pushes(self.mailbox.path)
            self.assertNotEqual(self.take(mid).returncode, 0, "setup: a take the mail ref refused exited 0")
            os.remove(hook)
            newer = answer(3, T3, choice="b")
            self.give("rer-newer", newer, "item-0003")
            self.mailbox.drop(PAGE_ADDR, mid)
            at = self.tip()
            self.assertNotEqual(self.take(mid).returncode, 0, "the rerun of an undone mail exited 0")
            self.assertEqual(self.tip(), at, "the rerun wrote over a newer answer")
            self.assertEqual(self.doc("answers/item-0003"), newer)
        # the owner sends the identical answer again: that take writes nothing, and the record is now the new mail's
        with self.subTest("the-same-answer-sent-again"):
            sent = answer(1, T1, choice="b")
            self.take_undone(self.mail("rer-sent", "answer", sent, re="item-0001"), rerun=True,
                             between=lambda: self.give("rer-resent", sent, "item-0001"))
            self.assertEqual(self.doc("answers/item-0001"), sent, "the rerun took back an answer a later take holds")
        # the owner withdraws again: that take writes nothing, and the old Withdraw's rerun must not put the answer back
        with self.subTest("a-second-withdraw-since"):
            body = undo("item-0002", T1, act="withdraw")
            self.take_undone(self.mail("rer-withdraw", "undo", body), rerun=True,
                             between=lambda: self.give("rer-withdraw-again", body, "-", kind="undo"))
            self.assertIsNone(self.doc("answers/item-0002"), "the rerun restored an answer a later Withdraw took")
        # the owner answers again and withdraws that answer too: the last act is a Withdraw
        with self.subTest("a-new-answer-withdrawn-since"):
            self.give("rer-a1", answer(2, T2, done=True), "item-0002")

            def answer_and_withdraw():
                self.give("rer-a2", answer(2, T3, done=True), "item-0002")
                self.give("rer-w2", undo("item-0002", T3, act="withdraw"), "-", kind="undo")
                self.assertIsNone(self.doc("answers/item-0002"), "setup: the second Withdraw was not taken")

            self.take_undone(self.mail("rer-w1", "undo", undo("item-0002", T2, act="withdraw")), rerun=True,
                             between=answer_and_withdraw)
            self.assertIsNone(self.doc("answers/item-0002"), "the rerun restored the answer before the one withdrawn last")
        # a later Withdraw that was itself taken back does not count: the failed first one still comes back
        with self.subTest("a-later-withdraw-taken-back"):
            first = answer(2, T1, choice="a")
            self.give("rer-b1", first, "item-0002")

            def take_back_w2_then_a2():
                w2 = self.mail("rer-bw2", "undo", undo("item-0002", T2, act="withdraw"))
                self.take_undone(self.mail("rer-b2", "answer", answer(2, T2, choice="b"), re="item-0002"), rerun=True,
                                 between=lambda: self.take_undone(w2, rerun=True))
                self.assertIsNone(self.doc("answers/item-0002"), "setup: the second answer was not taken back")

            self.take_undone(self.mail("rer-bw1", "undo", undo("item-0002", T1, act="withdraw")), rerun=True,
                             between=take_back_w2_then_a2)
            self.assertEqual(self.doc("answers/item-0002"), first, "a taken-back later Withdraw held the answer deleted")
        # a Withdraw already taken back stays so: after a session deletes the answer, another rerun of it writes nothing
        with self.subTest("already-taken-back"):
            mid = self.mail("rer-undone", "undo", undo("item-0003", T3, act="withdraw"))
            self.take_undone(mid, rerun=True)
            self.assertEqual(self.doc("answers/item-0003"), newer, "setup: the Withdraw was not taken back")
            at = self.tip()
            self.assertWrote(self.store([write("delete", "answers/item-0003")], tip=at), parent=at)
            at = self.tip()
            self.assertNotEqual(self.take(mid).returncode, 0, "a third take of an undone mail exited 0")
            self.assertEqual(self.tip(), at, "a second rerun of a taken-back Withdraw wrote to the store")

    def test_take_undone_writes_nothing_while_an_open_withdraw_names_the_record(self):
        sent = answer(1, T1, choice="b")
        # the Withdraw is still open: putting the earlier answer back would make it name nothing
        with self.subTest("the-withdraw-names-it"):
            withdraw = self.mail("opw-names", "undo", undo("item-0001", "2026-12-02T00:00:00Z", act="withdraw"))
            captured = self.take_undone(self.mail("opw-sent", "answer", sent, re="item-0001"))
            self.assertEqual(self.tip(), captured, "the store was written while a Withdraw of the record was open")
            self.assertTaken(self.take(withdraw), withdraw)
            self.assertIsNone(self.doc("answers/item-0001"), "the withdrawn answer is stored")
        # control: a Withdraw of another time, or of another item, does not hold the undo back
        with self.subTest("open-withdraws-of-other-records"):
            held = answer(3, T1, choice="a")
            self.give("opw-held", held, "item-0003")
            self.mail("opw-other-time", "undo", undo("item-0003", T1, act="withdraw"))
            self.mail("opw-other-item", "undo", undo("item-0002", T2, act="withdraw"))
            self.take_undone(self.mail("opw-over", "answer", answer(3, T2, choice="b"), re="item-0003"))
            self.assertEqual(self.doc("answers/item-0003"), held, "an unrelated Withdraw kept the undone answer")


def block(text, stamp="2026-11-30 18:00"):
    """One inbox block of a page note; `stamp` is Central, and the default is WHEN's."""
    return "### %s CST (UTC-06:00)\n```\n%s\n```\n" % (stamp, text)


NOTE = block("Waiting page note, item 3 (item-0003): why this one?")
NOTED = answer(3, note="why this one?")


class NoteSide(MailSide):
    def feedback_log(self):
        return os.path.join(self.env["CLAUDE_CONFIG_DIR"], "handoffs", ME + ".inbox.md")

    def inboxes(self):
        """{file name: text} of every session inbox the take's config folder holds."""
        folder = os.path.join(self.env["CLAUDE_CONFIG_DIR"], "handoffs")
        found = {}
        for name in os.listdir(folder) if os.path.isdir(folder) else []:
            if name.endswith(".inbox.md"):
                with open(os.path.join(folder, name), "rb") as handle:
                    found[name] = handle.read().decode("utf-8")
        return found

    def assertInbox(self, *blocks):
        self.assertEqual(self.inboxes(), {ME + ".inbox.md": "".join(blocks)} if blocks else {},
                         "the inbox of the taking session does not hold exactly these notes")

    def not_saved_lines(self, done):
        return [line for line in done.stderr.splitlines() if "not saved" in line]


class NoteToInbox(NoteSide):
    def test_a_captured_answer_note_reaches_the_inbox(self):
        sent = answer(3, note="why this one?", messages=[{"text": "why this one?", "at": WHEN},
                                                          {"text": "and when?", "at": "2026-12-01T00:05:00Z"}])
        self.assertCaptured(self.mail("note-1", "answer", sent, re="item-0003"), "answers/item-0003", self.start)
        self.assertInbox(NOTE, block("Waiting page note, item 3 (item-0003): and when?", "2026-11-30 18:05"))

    def test_a_rerun_after_a_failed_take_saves_the_note_once(self):
        mid = self.mail("note-once", "answer", NOTED, re="item-0003")
        hook = self.refuse_pushes(self.mailbox.path)
        self.assertNotEqual(self.take(mid).returncode, 0, "setup: the take did not fail")
        self.assertOpen(mid)
        self.assertInbox(NOTE)  # saved before the mail moves: a take stopped after its push would lose it
        os.remove(hook)
        self.assertTaken(self.take(mid), mid)
        self.assertInbox(NOTE)

    def test_a_rerun_saves_a_note_the_first_run_did_not_save(self):
        mid = self.mail("note-late", "answer", NOTED, re="item-0003")
        os.makedirs(self.feedback_log())  # a folder in the inbox's place: the first run cannot save
        hook = self.refuse_pushes(self.mailbox.path)
        self.assertNotEqual(self.take(mid).returncode, 0, "setup: the take did not fail")
        stored = self.tip()
        self.assertNotEqual(stored, self.start, "setup: the first run did not store the answer")
        os.remove(hook)
        os.rmdir(self.feedback_log())
        self.assertTaken(self.take(mid), mid)
        self.assertEqual(self.tip(), stored, "the rerun committed again")
        self.assertInbox(NOTE)

    def test_a_note_save_that_fails_leaves_the_take_done_and_says_so(self):
        os.makedirs(self.feedback_log())
        mid = self.mail("note-fail", "answer", NOTED, re="item-0003")
        done = self.take(mid)
        self.assertTaken(done, mid)
        self.assertEqual(self.doc("answers/item-0003"), NOTED, "a failed note save undid the store write")
        said = self.not_saved_lines(done)
        self.assertEqual(len(said), 1, "not one stderr line says the note was not saved: %r" % done.stderr)
        self.assertIn(ME + ".inbox.md", said[0], "the line does not name the failure")

    def test_an_answer_with_nothing_typed_saves_nothing(self):
        # copy-of: hooks/test_feedback_inbox.py: the parked record page.html answerBody writes; only its keys match, and no non-test file holds them for Python
        parked = {"parked": True, "id": "line-1", "act": "unpark", "ref": "step", "note": "the entry's text", "at": WHEN}
        for mid, target, body in (("skip-park", "park.line-1", parked),
                                  ("skip-pick", "item-0001", answer(1, "2026-12-02T00:00:00Z", note=" accepted pick ")),
                                  ("skip-blank", "item-0002", answer(2, note="  "))):
            with self.subTest(mid):
                self.assertTaken(self.take(self.mail(mid, "answer", body, re=target)), mid)
                self.assertInbox()
        # control: the owner's own words on the same path are saved
        self.assertTaken(self.take(self.mail("skip-not", "answer", NOTED, re="item-0003")), "skip-not")
        self.assertInbox(NOTE)

    def test_an_ask_read_or_undo_mail_saves_no_note(self):
        rows = (("ask", "none-ask", {"id": "ask-2", "text": "Can it wait?", "at": WHEN, "note": "an ask"}),
                ("read", "none-read", {"coll": "asks", "id": "ask-1", "dismissed": None, "at": WHEN, "note": "a read"}),
                ("undo", "none-undo", dict(undo("item-0001", WHEN), note="an undo")))
        for kind, mid, body in rows:
            with self.subTest(kind):
                self.assertTaken(self.take(self.mail(mid, kind, body)), mid)
                self.assertInbox()
        # control: an answer mail after them is saved
        self.assertTaken(self.take(self.mail("none-answer", "answer", NOTED, re="item-0003")), "none-answer")
        self.assertInbox(NOTE)


class NoteWithNoSessionId(NoteSide):
    holder = "session_writer"  # the lease names the cloud id, so a take with no CLAUDE_CODE_SESSION_ID is still captured

    def test_a_take_with_no_session_id_saves_no_note_and_says_so(self):
        self.env["CLAUDE_CODE_REMOTE_SESSION_ID"] = "cse_writer"
        del self.env["CLAUDE_CODE_SESSION_ID"]
        mid = self.mail("note-anon", "answer", NOTED, re="item-0003")
        done = self.take(mid)
        self.assertTaken(done, mid)
        self.assertEqual(self.doc("answers/item-0003"), NOTED)
        self.assertInbox()
        self.assertEqual(len(self.not_saved_lines(done)), 1,
                         "not one stderr line says the note was not saved: %r" % done.stderr)
        # control: the same take with a session id saves to that session's inbox
        self.env["CLAUDE_CODE_SESSION_ID"] = ME
        self.assertTaken(self.take(self.mail("note-named", "answer", answer(2, note="and this?"), re="item-0002")),
                         "note-named")
        self.assertInbox(block("Waiting page note, item 2 (item-0002): and this?"))


class CaptureNoLease(MailSide):
    holder = None

    def test_capture_with_no_lease_keeps_the_mail_open(self):
        self.assertKept(self.mail("ans-unheld", "answer", answer(3, done=True), re="item-0003"), "lease")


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


FAIL_SHIM = """#!%(python)s
import os, sys
if set(%(words)r) & set(sys.argv[1:]) and any(%(names)r in word for word in sys.argv[1:]):
    sys.stderr.write("fatal: the fixture fails this call\\n")
    sys.exit(128)
os.execv(%(git)r, [%(git)r] + sys.argv[1:])
"""


@unittest.skipUnless(os.name == "posix", "the git shim is a script on PATH")
class UnreadMark(StoreCase):
    def test_a_mark_that_cannot_be_read_is_unknown_and_not_missing(self):
        at = self.mark(True)
        for name, words, names in (("the fetch", ("fetch",), "refs/heads/" + LIVE),
                                   ("the read", ("show", "cat-file", "ls-tree"), "meta/page.json")):
            with self.subTest(name):
                done = self.store([write("set", "items/item-0003", item(3))], branch=LIVE, tip=at,
                                  env=self.failing_git(words, names))
                said = done.stdout + done.stderr
                self.assertIn("refused: ", said, "the write was not refused")
                self.assertEqual(self.tip(LIVE), at, "a refused write moved the record branch")
                self.assertIn("unknown", said, "a mark that could not be read is not reported as unknown")
                self.assertNotIn("only once the page mark there holds", said, "the refusal says the mark lacks `hosted`")


@unittest.skipUnless(os.name == "posix", "the git shim is a script on PATH")
class Collisions(StoreCase):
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
        self.refuse_pushes(self.bare)
        self.assertRefused(self.store([write("set", "items/item-0003", item(3))], env=env), "push")
        self.assertEqual(self.pushes(log), 1)


MODEL_SHIM = """#!%(python)s
import json, sys
with open(%(log)r, "a", encoding="utf-8") as handle:
    handle.write(json.dumps(sys.stdin.buffer.read().decode("utf-8")) + "\\n")
with open(%(mode)r, encoding="utf-8") as handle:
    mode = handle.read()
if mode == "fail":
    sys.stderr.write("stub model failure\\n")
    sys.exit(1)
print(json.dumps({"result": mode}))
"""
ALLOW = '{"ok": true}'
REASON = "stub-reason: the question names no goal."
FLAG = json.dumps({"ok": False, "reason": REASON})
ASKED = "Which paint goes on the shed?"

FUTURE = "2099-01-01T00:00:00Z"  # ahead of any clock that runs this
PAST = "2020-01-01T00:00:00Z"
MOCKUP = "docs/design/item-0004/a.html"
STRAY = "mockups/a.html"  # a real, pushed file outside the design folder
DRAWN = '<div data-sample>caf\u00e9</div><script>addEventListener("load", () => {})</script>'
REDRAWN = "<div data-sample>redrawn</div>"
CHAT = "Page item: item-0003\n\na) Blue\nb) Red\n"
# The card a write of a pick carries, which a finished refuter run of the session read (rule consult-before-ask).
CARD = ("Goal: pick the page colour\nProblem (goal): the colour is open, so it needs your word\n"
        "Based on (assumed): no colour is set\nDeparts from: main \u2014 adds a colour\n"
        "Waiting on: nothing stopped; you pick.")

NODE_SHIM = """#!%(python)s
import json, os, sys
args = sys.argv[1:]
if "--page" not in args:  # view.py's filter is a `node` run too: only the picture check is stubbed
    os.execv(%(node)r, [%(node)r] + args)
with open(args[args.index("--page") + 1], encoding="utf-8") as handle:
    page = handle.read()
with open(args[args.index("--item") + 1], encoding="utf-8") as handle:
    item = json.load(handle)
with open(%(log)r, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"page": page, "item": item}) + "\\n")
with open(%(mode)r) as handle:
    mode = handle.read()
if mode == "unknown":
    sys.stderr.write("check_designs: unknown: no Chromium here\\n")
    sys.exit(3)
print(json.dumps({"problem": "The stub page refuses this picture." if mode == "miss" else None}))
sys.exit(1 if mode == "miss" else 0)
"""


def options(*labels, **more):
    """The `options` of a decision and the `shown` list that rule option-letters-frozen wants beside them."""
    shown = [{"key": "ab"[i], "id": "o%d" % i, "label": label} for i, label in enumerate(labels)]
    return {"options": [dict(option, source="docs/plan.md:12", **more) for option in shown], "shown": shown}


def design(commit, file=MOCKUP, slug="a"):
    entry = {"slug": slug, "label": "Drawing " + slug, "file": file}
    return entry if commit is None else dict(entry, commit=commit)


class Checked:
    """Fixtures of the question checks, mixed into a StoreCase: this session's chat under a config folder of its own, a
    `node` on PATH that records each picture check in place of Chromium, and mockups pushed to origin's main."""

    def setUp(self):
        super().setUp()
        self.node_log = os.path.join(self.base, "node-calls")
        self.node_mode = os.path.join(self.base, "node-mode")
        self.answer_node("pass")
        bin_dir = os.path.join(self.base, "nodebin")
        os.makedirs(bin_dir)
        shim = os.path.join(bin_dir, "node")
        with open(shim, "w", encoding="utf-8") as handle:
            handle.write(NODE_SHIM % {"python": sys.executable, "log": self.node_log, "mode": self.node_mode,
                                      "node": shutil.which("node")})
        os.chmod(shim, 0o755)
        self.env.update(PATH=bin_dir + os.pathsep + self.env["PATH"])
        self.put(self.clone, STRAY, DRAWN)
        self.put(self.clone, MOCKUP, DRAWN)
        self.drawn = self.commit(self.clone, "mockups")
        self.put(self.clone, MOCKUP, REDRAWN)
        self.commit(self.clone, "redraw")
        self.git(self.clone, "push", "-q", "origin", "main")

    def answer_node(self, mode):
        with open(self.node_mode, "w", encoding="utf-8") as handle:
            handle.write(mode)

    def node_calls(self):
        if not os.path.exists(self.node_log):
            return []
        with open(self.node_log, encoding="utf-8") as handle:
            return [json.loads(line) for line in handle]

    def chat(self, text, read=""):
        """This session's transcript: the reply `text`, and with `read` a finished refuter run whose brief is `read`."""
        records = [{"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}]
        if read:
            records += [
                {"type": "assistant", "timestamp": "2026-12-16T15:00:00.000Z", "message": {"content": [
                    {"type": "tool_use", "id": "run", "name": "Agent", "input": {"subagent_type": "refuter", "prompt": read}}]}},
                {"type": "user", "timestamp": "2026-12-16T15:20:00.000Z", "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "run", "content": [{"type": "text", "text": "holds"}]}]},
                 "toolUseResult": {"status": "completed", "agentId": "f1e2d3c4b5a69788", "agentType": "refuter"}}]
        self.put(self.config, "projects/fixture/%s.jsonl" % ME, "".join(json.dumps(r) + "\n" for r in records))

    def stored(self, path, data):
        """Put a doc on the store branch behind the writer's back, as one written before these checks sits there."""
        self.elsewhere(path, data)
        self.git(self.seeder, "push", "-q", "origin", STORE)
        self.start = self.tip()

    def refused_rows(self, code, rows):
        for name, writes in rows:
            with self.subTest(name):
                self.git(self.bare, "update-ref", "refs/heads/" + STORE, self.start)  # an accepted row moved it
                self.assertRefused(self.store(writes), code)


@unittest.skipUnless(os.name == "posix", "the node stub is a script on PATH")
class SetupWithMockups(Checked, SetupCase):
    record = None

    def test_a_first_write_with_no_record_branch_takes_a_pictured_item(self):
        pictured = item(3, designs=[design(self.drawn)])
        self.assertMarked(self.store([write("set", "items/item-0003", pictured)], branch=LIVE, tip=NO_TIP))
        self.assertEqual(self.doc("items/item-0003", ref=LIVE), pictured, "the write did not reach the record branch")
        self.assertEqual(len(self.node_calls()), 1, "the picture check did not run once")


@unittest.skipUnless(os.name == "posix", "the node stub is a script on PATH")
class FutureAdded(Checked, StoreCase):
    def test_an_added_time_ahead_of_the_clock_refuses_the_batch(self):
        good = write("set", "items/item-0004", item(4, added=PAST))
        self.refused_rows("message-time-matches-clock", [
            ("set", [good, write("set", "items/item-0005", item(5, added=FUTURE, rank=1, rankWhy="the newest"))]),
            ("update", [good, write("update", "items/item-0001", {"added": FUTURE})]),
            ("str_replace", [good, write("str_replace", "items/item-0001", field="added", old_str=WHEN, new_str=FUTURE)])])

    def test_a_past_added_passes_and_a_stored_future_one_is_not_judged(self):
        self.stored("items/item-0004", item(4, added=FUTURE))
        self.assertWrote(self.store([write("set", "items/item-0003", item(3, added=PAST)),
                                     write("update", "items/item-0004", {"title": "Renamed"})]))


@unittest.skipUnless(os.name == "posix", "the node stub is a script on PATH")
class MockupHome(Checked, StoreCase):
    def test_a_design_outside_the_design_folder_refuses(self):
        good = write("set", "items/item-0004", item(4, designs=[design(self.drawn)]))
        self.refused_rows("mockup-home", [
            ("outside the folder", [good, write("set", "items/item-0005", item(5, designs=[design(self.drawn, STRAY)]))]),
            ("no file", [write("update", "items/item-0001", {"designs": [{"slug": "a", "commit": self.drawn}]})])])

    def test_a_design_in_the_folder_passes_and_only_item_writes_are_judged(self):
        self.assertWrote(self.store([write("set", "items/item-0004", item(4, designs=[design(self.drawn)])),
                                     write("set", "groups/group-1", {"designs": [design(None, STRAY)]})]))


@unittest.skipUnless(os.name == "posix", "the node stub is a script on PATH")
class ChatLabels(Checked, StoreCase):
    def test_a_label_the_chat_words_differently_refuses(self):
        self.chat(CHAT)
        self.stored("items/item-0003", item(3))
        self.assertRefused(self.store([write("set", "items/item-0004", item(4)),
                                       write("update", "items/item-0003", options("Green", "Red"))]),
                           "option-labels-match-chat")

    def test_matching_labels_pass_and_only_item_writes_are_judged(self):
        self.chat(CHAT, read=CARD + "\nBlue or Red.")
        self.stored("items/item-0003", item(3))
        self.assertWrote(self.store([write("update", "items/item-0003", dict(options("Blue", "Red", gain="The page reads well.", lose="The other colour is gone."), context=CARD)),
                                     write("set", "groups/item-0003", options("Green", "Red"))]))

    def test_no_transcript_allows_the_write_and_says_so(self):
        self.stored("items/item-0003", item(3))
        done = self.store([write("update", "items/item-0003", options("Green", "Red"))])
        self.assertWrote(done)
        said = done.stdout + done.stderr
        self.assertIn("option-labels-match-chat", said, "no note names the check that did not run")
        self.assertIn("unknown", said, "the note does not say the verdict is unknown")


@unittest.skipUnless(os.name == "posix", "the node stub is a script on PATH")
class DesignCommit(Checked, StoreCase):
    def entry(self, commit, **more):
        return [write("set", "items/item-0004", item(4, designs=[design(commit, **more)]))]

    def test_a_commit_origin_does_not_hold_with_the_file_refuses(self):
        self.stored("items/item-0004", item(4, designs=[design(None)]))
        self.put(self.clone, "docs/design/item-0004/local.html", DRAWN)
        local = self.commit(self.clone, "never pushed")
        self.refused_rows("design-commit", [
            ("no commit", self.entry(None)),
            ("a short id that resolves", self.entry(self.drawn[:12])),
            ("a ref name", self.entry("main")),
            ("an unknown id", self.entry("1" * 40)),
            ("held by the checkout alone", self.entry(local, file="docs/design/item-0004/local.html")),
            ("no file at the commit", self.entry(self.drawn, file="docs/design/item-0004/absent.html")),
            ("options set over a stored entry", [write("update", "items/item-0004",
                                                       options("Blue", "Red", design="a"))]),
            ("the second entry", [write("update", "items/item-0001",
                                        {"designs": [design(self.drawn), design(None, slug="b")]})]),
        ])

    def test_a_commit_pushed_elsewhere_is_fetched_and_passes(self):
        self.git(self.seeder, "fetch", "-q", "origin", "main")
        self.git(self.seeder, "checkout", "-q", "-b", "side", "FETCH_HEAD")
        self.put(self.seeder, "docs/design/item-0004/b.html", DRAWN)
        commit = self.commit(self.seeder, "pushed after the clone's last fetch")
        self.git(self.seeder, "push", "-q", "origin", "side")
        self.git(self.seeder, "checkout", "-q", STORE)
        self.assertWrote(self.store(self.entry(commit, file="docs/design/item-0004/b.html")))

    def test_a_write_that_sets_no_picture_leaves_a_stored_entry_alone(self):
        self.stored("items/item-0004", item(4, designs=[design(None)]))
        self.assertWrote(self.store([write("update", "items/item-0004", {"title": "Renamed"})]))
        self.assertEqual(self.node_calls(), [], "a write with no picture ran the picture check")


@unittest.skipUnless(os.name == "posix", "the node stub is a script on PATH")
class Picture(Checked, StoreCase):
    def entry(self):
        return [write("set", "items/item-0004", item(4, designs=[design(self.drawn)]))]

    def test_a_picture_the_page_would_refuse_refuses(self):
        self.answer_node("miss")
        done = self.store(self.entry())
        self.assertRefused(done, "page-item-design")
        self.assertIn("The stub page refuses this picture.", done.stdout + done.stderr, "the page's sentence is lost")

    def test_the_check_reads_the_mockup_at_its_commit(self):
        self.assertWrote(self.store(self.entry()))
        calls = self.node_calls()
        self.assertEqual(len(calls), 1, "not one picture check for one pictured item")
        saved = os.path.join(self.base, "checked.html")
        with open(saved, "w", encoding="utf-8") as handle:
            handle.write(calls[0]["page"])
        self.assertEqual(question_form._page_block(saved, "designData"), {"a": DRAWN},
                         "designData does not hold the mockup's bytes at the named commit")
        self.assertIn("function pictureProblem", calls[0]["page"], "the checked file is not a copy of page.html")

    def test_no_chromium_allows_the_write_and_says_so(self):
        self.answer_node("unknown")
        done = self.store(self.entry())
        self.assertWrote(done)
        self.assertIn("page-item-design", done.stdout + done.stderr, "no line names the check that did not run")
        # A hung run ends the checks of the batch, so its note counts the pictured items after it.
        pictured = [(item(n), {}) for n in (4, 5, 6)]
        for code, left in ((page_check.CHECK_HUNG, 2), (3, 0)):
            with self.subTest(left=left):
                said = io.StringIO()
                with mock.patch.object(store_write.page_check, "run_check_designs",
                                       return_value=(code, "stopped")) as run, contextlib.redirect_stderr(said):
                    store_write.check_pictures(pictured)
                self.assertEqual(run.call_count, 3 - left, "setup: not the runs this row asks for")
                if left:
                    self.assertRegex(said.getvalue(), r"\b2 item\(s\)[^\n]*not checked",
                                     "no note counts the items the hung run left unchecked")
                else:
                    self.assertNotIn("not checked", said.getvalue(), "a count with no hung run")

    def test_two_writes_of_one_item_are_one_check_of_the_merged_item(self):
        self.stored("items/item-0004", item(4))
        self.assertWrote(self.store([
            write("update", "items/item-0004", {"designs": [design(self.drawn)]}),
            write("update", "items/item-0004", options("Blue", "Red", design="a"))]))
        calls = self.node_calls()
        self.assertEqual(len(calls), 1, "not one picture check for one item")
        got = calls[0]["item"]
        self.assertEqual([got.get("title"), [o["label"] for o in got.get("options", [])], len(got.get("designs", []))],
                         ["Item 4", ["Blue", "Red"], 1], "the check did not read the item as the batch leaves it")

    def test_an_update_of_options_alone_checks_the_stored_designs(self):
        self.stored("items/item-0004", item(4, designs=[design(self.drawn)]))
        self.answer_node("miss")
        self.assertRefused(self.store([write("update", "items/item-0004",
                                             options("Blue", "Red", design="a"))]), "page-item-design")

    def test_a_push_collision_does_not_check_again(self):
        theirs = self.elsewhere("items/item-0005", item(5))
        env, log = self.racing([theirs])
        self.assertWrote(self.store(self.entry(), env=env), parent=theirs)
        self.assertEqual(self.pushes(log), 2, "setup: the first push did not collide")
        self.assertEqual(len(self.node_calls()), 1, "the picture check did not run once, outside the push retry")



@unittest.skipUnless(os.name == "posix", "the node stub is a script on PATH")
class ChecksNoLease(Checked, StoreCase):
    holder = None

    def test_the_lease_is_judged_before_the_picture(self):
        self.answer_node("miss")
        self.assertRefused(self.store([write("set", "items/item-0004", item(4, context=ASKED,
                                                                            designs=[design(self.drawn)]))]), "lease")
        self.assertEqual(self.node_calls(), [], "a session with no lease started the picture check")
        self.assertEqual(self.model_calls(), [], "a session with no lease called the model")


@unittest.skipUnless(os.name == "posix", "the node stub is a script on PATH")
class ChecksOnCapture(Checked, MailSide):
    def test_a_captured_mail_on_an_item_that_fails_each_check_is_not_judged(self):
        self.chat(CHAT)
        self.answer_node("miss")
        self.stored("items/item-0003", item(3, added=FUTURE, **options("Green", "Red", design="a"),
                                            designs=[design(None, STRAY)]))
        body = {"coll": "items", "id": "item-0003", "dismissed": WHEN, "at": WHEN}
        self.assertCaptured(self.mail("read-bad", "read", body), "items/item-0003", self.start)
        self.assertEqual(self.node_calls(), [], "a captured mail ran the picture check")
        self.assertEqual(self.model_calls(), [], "a captured mail called the model")


def question(n, context=ASKED):
    """A write that puts a question on the stored item `n`: the review judges it, and no code rule refuses it."""
    return write("update", "items/item-%04d" % n, {"context": context})


@unittest.skipUnless(os.name == "posix", "the model stub is a script on PATH")
class QuestionReview(StoreCase):
    def test_a_refused_review_moves_no_branch(self):
        self.answer_model(FLAG)
        done = self.store([write("set", "items/item-0003", item(3)), question(1)])
        self.assertRefused(done, call_judge.QUESTION_RULE)
        self.assertIn(REASON, done.stdout + done.stderr, "the review's reason is lost")

    def test_an_allowed_review_writes_after_one_call_and_a_batch_with_no_question_makes_none(self):
        note, on_item, on_ask = "Is the blue one washable?", "Yes, it washes clean.", "The shed door is next."
        new = self.assertWrote(self.store([
            question(1), question(2, "Which wood is the shed door?"),
            write("update", "items/item-0001", {"reply": on_item, "lastAnswer": {"at": WHEN, "note": note}}),
            write("update", "asks/ask-1", {"reply": on_ask, "answered": WHEN})]))
        self.assertEqual(self.doc("items/item-0001")["reply"], on_item, "a passed reply to an item was not written")
        self.assertEqual(self.doc("asks/ask-1")["reply"], on_ask, "a passed reply to an ask was not written")
        calls = self.model_calls()
        self.assertEqual(len(calls), 1, "not one model call for one batch with questions and replies")
        self.assertIn(ASKED, calls[0])
        self.assertIn("Which wood is the shed door?", calls[0], "the one call did not read every question")
        for words in (on_item, note, on_ask, "What is next"):
            self.assertIn(words, calls[0], "the one call did not read the replies and the owner's words")
        self.answer_model(FLAG)
        rank = self.assertWrote(self.store([write("update", "items/item-0002", {"rank": 1, "rankWhy": "next"})], tip=new),
                                parent=new)
        self.assertWrote(self.store([write("update", "asks/ask-1", {"owner": ME})], tip=rank), parent=rank)
        self.assertEqual(len(self.model_calls()), 1, "a batch with no question and no reply called the model")

    def typed_override(self, rule):
        """The owner's typed line, through the hook Claude Code runs on it: it binds only to a refusal the log holds."""
        payload = {"hook_event_name": "UserPromptSubmit", "session_id": ME, "cwd": self.clone,
                   "prompt": "override " + rule}
        done = subprocess.run([sys.executable, PROMPT_HOOK], input=json.dumps(payload), cwd=self.clone, env=self.env,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, "setup: the prompt hook failed: " + done.stdout + done.stderr)

    def test_an_override_lets_the_refused_write_through_once(self):
        self.answer_model(FLAG)
        self.assertRefused(self.store([question(1)]), call_judge.QUESTION_RULE)
        self.typed_override(call_judge.QUESTION_RULE)
        # A write the remote rejects did not happen: the grant is given back, and the owner types nothing again.
        hook = self.refuse_pushes(self.bare)
        self.assertRefused(self.store([question(1)]), "push")
        os.remove(hook)
        new = self.assertWrote(self.store([question(1)]))
        self.assertEqual(len(self.model_calls()), 3, "the override skipped the review")
        self.assertRefused(self.store([question(2)], tip=new), call_judge.QUESTION_RULE, at=new)
        said = [write("update", "items/item-0002", {"reply": "Oak."})]
        self.assertRefused(self.store(said, tip=new), call_judge.REPLY_RULE, at=new)
        self.typed_override(call_judge.REPLY_RULE)
        lifted = self.assertWrote(self.store(said, tip=new), parent=new)
        self.assertRefused(self.store([write("update", "items/item-0002", {"reply": "Pine."})], tip=lifted),
                           call_judge.REPLY_RULE, at=lifted)

    def assertReplyRefused(self, path, fields):
        """The reply passes under an allowing model, and under a refusing one moves no branch."""
        passed = self.assertWrote(self.store([write("update", path, fields)]))
        self.answer_model(FLAG)
        done = self.store([write("update", path, dict(fields, reply="A second, far longer answer."))], tip=passed)
        self.assertRefused(done, call_judge.REPLY_RULE, at=passed)
        said = done.stdout + done.stderr
        self.assertIn(REASON, said, "the review's reason is lost")
        self.assertIn(call_judge.REPLY_CITE, said, "the refusal does not cite the reply rule's record")

    def test_a_refused_reply_to_an_item_moves_no_branch(self):
        self.assertReplyRefused("items/item-0001", {"reply": "Painted it blue.",
                                                    "lastAnswer": {"at": WHEN, "note": "Which colour?"}})

    def test_a_refused_reply_to_an_ask_moves_no_branch(self):
        self.assertReplyRefused("asks/ask-1", {"reply": "The shed door.", "answered": WHEN})

    def test_the_review_of_an_ask_reply_reads_the_owners_words_from_the_store_at_the_tip(self):
        # The ask lands after the clone, and this session has no transcript: only the store at --tip holds his words.
        words = "Which roller fits the shed wall?"
        self.elsewhere("asks/ask-2", {"id": "ask-2", "at": WHEN, "text": words})
        self.git(self.seeder, "push", "-q", "origin", STORE)
        held = self.tip()
        self.assertWrote(self.store([write("update", "asks/ask-2", {"reply": "The wide one."})], tip=held), parent=held)
        calls = self.model_calls()
        self.assertEqual(len(calls), 1, "the reply to the ask was not reviewed")
        self.assertIn(words, calls[0], "the review did not get the owner's words the store holds")

    def test_a_judge_that_fails_refuses_with_the_alert_and_an_unvetted_line_writes_with_it(self):
        self.answer_model("fail")
        done = self.store([question(1)])
        said = done.stdout + done.stderr
        self.assertRefused(done, call_judge.QUESTION_RULE)
        self.assertIn("Unvetted:", said, "the refusal does not say how to send the question unchecked")
        self.assertIn(decision_watch.JUDGE_ALERT_HEAD, said, "a failed judge raised no alert")
        done = self.store([question(1, ASKED + "\nUnvetted: the model is down")])
        self.assertWrote(done)
        self.assertIn(decision_watch.JUDGE_ALERT_HEAD, done.stdout + done.stderr, "a failed judge passed in silence")

    def test_a_push_collision_does_not_review_again(self):
        theirs = self.elsewhere("items/item-0005", item(5))
        env, log = self.racing([theirs])
        self.assertWrote(self.store([question(1)], env=env), parent=theirs)
        self.assertEqual(self.pushes(log), 2, "setup: the first push did not collide")
        self.assertEqual(len(self.model_calls()), 1, "the review did not run once, outside the push retry")


class UndoCases(unittest.TestCase):
    """capture's verdict on the undo bodies the Worker's test runs too (tests/undo_cases.json, host/core.test.mjs).
    The git steps are stubbed, so the checks of the body run and no repository is read."""

    def verdict(self, body):
        """"takes", or the code capture refuses the body with."""
        with mock.patch.object(store_write, "must", return_value="top\n"), \
                mock.patch.object(store_write.mail, "repo_slug", return_value="acme-widgets"), \
                mock.patch.object(store_write, "check_branch"), mock.patch.object(store_write, "check_lease"), \
                mock.patch.object(store_write, "write_store"):
            try:
                store_write.capture(STORE, "undo-1", "undo", PAGE_ADDR, "page/phone", "-", json.dumps(body))
            except store_write.Refused as refused:
                return refused.code
        return "takes"

    def test_capture_gives_each_shared_undo_body_its_verdict(self):
        with open(os.path.join(HERE, "tests", "undo_cases.json"), encoding="utf-8") as f:
            cases = json.load(f)
        for kind in ("good", "bad", "differ"):
            self.assertTrue(cases[kind], "no %s rows" % kind)
        rows = [(row, "takes") for row in cases["good"]] + [(row, "body") for row in cases["bad"]]
        rows += [(row, "takes" if row["takes"] == "capture" else "body") for row in cases["differ"]]
        for row, want in rows:
            with self.subTest(row["what"]):
                self.assertEqual(self.verdict(row["body"]), want)


if __name__ == "__main__":
    unittest.main()
