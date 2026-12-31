#!/usr/bin/env python3
"""Cases for skills/waiting-page/page_grant.py, the checker that says whether a fetched page answer is the owner's grant.

    python3 -m unittest skills/waiting-page/test_page_grant.py

PAGE_GRANT_UNDER_TEST names the script to run (default: page_grant.py beside this file), so the same cases run
against another checkout and show red there.

The checker reads only what a session fetched with ArtifactData (DIR/answers/<ID>.json, DIR/items/<ID>.json) and the
repo's extras file (its "artifacts" registry, read by lint/layout.py). Relay text is never an input. Each case builds
its own fixture under this run's folder, so no fixture file is checked in.

Verdict, one line on stdout. A counted line is page_grant.COUNTED_LINE with its fields filled in, plus
note=<json string> when the answer has a note (exit 0).
  not counted: <reason>                                                  exit 1
  unknown: <reason>                                                      exit 2 (no readable registry, a fetched file not one JSON object)
The rules are SKILL.md "Read the answers" ("A decision answer is clear only when") and "Route and close".

`--mail` (class MailMode; decision page-moves-off-claude-artifacts, "page_grant mail mode") judges an answer that came as
page mail: `page_grant.py --mail --root CHECKOUT --page-url URL --item ID --pick KEY [--as-lane SLUG]`. The store is the
record branch of CHECKOUT's origin, the mail is MAILBOX_REPO's, at `repo/<owner>-<repo>`. page_grant.PAGE_BOT holds the
App's bot name. The page's mail commit has that name as its author and `GitHub` as its committer.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CMD = os.environ.get("PAGE_GRANT_UNDER_TEST") or os.path.join(HERE, "page_grant.py")
LINT = os.path.realpath(os.path.join(HERE, "..", "..", "lint"))
sys.path.insert(0, LINT)
sys.path.insert(0, HERE)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import test_store_write as SW  # noqa: E402  the one home of the store, checkout and page mailbox fixture (MailSide)

RUN_FOLDER = None
EXTRAS = ".claude/layout-extras.json"  # the repo's extras file, where lint/layout.json "extras" points
PAGE_ID = "Wp7kQ2mZx9LrT4vB"
PAGE_URL = "https://claude.ai/artifact/" + PAGE_ID
PAGE_CODE_URL = "https://claude.ai/code/artifact/" + PAGE_ID
NOTES_ID = "Nq3hT8sVc2YbK5wD"
NOTES_URL = "https://claude.ai/artifact/" + NOTES_ID
OUTLOOK_URL = "https://claude.ai/artifact/Ol5rU9pWq2Xb7Nc4"  # the waiting page's link in another account
OTHER_URL = "https://claude.ai/artifact/Zz9Qq1Ww2Ee3Rr4T"  # an artifact link that the registry does not hold
ITEM_ID = "review-fix-check-go"
ITEM_N = 231
LANE = "owner-word-relay"  # the lane a routed close names: the item's `lane`, and the --as-lane a routing session passes
ADDED = "2026-11-04T12:00:00Z"  # the item's `added`, before the answer
AT = "2026-11-04T13:56:29.078Z"  # the answer's `at`, as the live answer of item 231 holds it
ABSENT = object()  # set a field to ABSENT to leave it out of a fixture
PICK = "a"  # the pick every case passes unless it names another; a decision with no pick is not counted


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()
    SW.setUpModule()


def tearDownModule():
    SW.tearDownModule()
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


def merged(doc, fields):
    doc.update(fields)
    return {key: value for key, value in doc.items() if value is not ABSENT}


def options(keys):
    return [{"key": key, "label": "Option " + key.upper()} for key in keys]


def item(**fields):
    """Item 231 as the page holds it: an open pick-one decision with options a and b."""
    doc = {"id": ITEM_ID, "n": ITEM_N, "added": ADDED, "status": "open", "multi": False, "ranked": False,
           "arbiter": False, "options": options("ab")}
    return merged(doc, fields)


def answer(**fields):
    """The owner's answer to item 231 as the page saves it: choice a, no note."""
    return merged({"at": AT, "choice": "a", "item": ITEM_ID, "n": ITEM_N, "note": ""}, fields)


def routed(**fields):
    """Item 231 as a routed close holds it: closed, with `home` and `lane` set and `lastAnswer` at this answer's `at`. A case
    gives one field to change it, or ABSENT to leave it out, so each refusal is for that one condition alone."""
    doc = {"status": "closed", "home": "answered-leaves-page", "lane": LANE,
           "lastAnswer": {"choice": "a", "note": "", "at": AT}}
    doc.update(fields)
    return doc


def label_of(choice):
    """The label the counted line prints for a choice: the option's label, a list of them for several, null for overturn.
    options() names each label, so the key fixes it."""
    if choice == "overturn":
        return None
    if "+" in choice:
        return ["Option " + key.upper() for key in choice.split("+")]
    return "Option " + choice.upper()


def verdict(choice, note=None):
    """The counted line for item 231. `choice` is a key, or `a+c` for a list. The label goes after `at`, before `note`."""
    line = "counted item=%s n=%d choice=%s at=%s label=%s" % (ITEM_ID, ITEM_N, choice, AT, json.dumps(label_of(choice)))
    return line if note is None else line + " note=" + json.dumps(note)


def registry():
    """The repo's registry: a notes page that is not exported, and the waiting page last."""
    return [
        {"id": "notes", "role": "notes", "export": False, "links": [{"account": "main", "url": NOTES_URL}]},
        {"id": "waiting", "role": "waiting-page", "export": "waiting", "links": [{"account": "main", "url": PAGE_URL}]},
    ]


def full_registry():
    """Full size: 24 entries before the waiting page, which stays last."""
    many = [{"id": "entry-%02d" % n, "role": "notes-%02d" % n, "export": False,
             "links": [{"account": "main", "url": "https://claude.ai/artifact/Entry%02dAbCdEfGh0" % n}]} for n in range(1, 25)]
    return many + registry()[1:]


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def snapshot(folder):
    """{relative path: bytes} for every file under `folder`."""
    out = {}
    for dirpath, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(dirpath, name)
            with open(path, "rb") as handle:
                out[os.path.relpath(path, folder)] = handle.read()
    return out


def load_checker():
    """The checker as a module, for the constants settings.json's Relayed Grant entry is pinned to (COMMAND). Bytecode is
    not written, so the load leaves no __pycache__ beside the script."""
    spec = importlib.util.spec_from_file_location("page_grant_under_test", CMD)
    module = importlib.util.module_from_spec(spec)
    was = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = was
    return module


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)  # test-temp-standard: never the system temp dir
        self.addCleanup(self.tmp.cleanup)

    def repo(self, artifacts=None, extras=True, old_key=None):
        """A repo root with its extras file. `artifacts` replaces the default registry; extras=False leaves the file out.
        `old_key` writes the old top-level "waiting-page" key too, as a repo that predates the registry holds it."""
        root = tempfile.mkdtemp(prefix="repo-", dir=self.tmp.name)
        if extras:
            registry_list = registry() if artifacts is None else artifacts
            # lint/layout.py refuses an extras file with no "kinds" object, so the fixture carries an empty one.
            data = {"kinds": {}, "artifacts": registry_list}
            if old_key is not None:
                data["waiting-page"] = old_key
            write_text(os.path.join(root, EXTRAS), json.dumps(data))
        return root

    def new_fetch(self):
        """A fetch folder made by the checker's own `--new-fetch`, as SKILL.md has a session make one per check."""
        r = subprocess.run([sys.executable, CMD, "--new-fetch", self.tmp.name], capture_output=True, text=True,
                           timeout=60, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(r.returncode, 0, "--new-fetch failed: stdout %r, stderr %r" % (r.stdout, r.stderr))
        line = r.stdout.strip()
        self.assertTrue(line.startswith("fetch "), "--new-fetch printed %r, not `fetch <dir>`" % line)
        return line[len("fetch "):]

    def fetch(self, items=None, answers=None, hand=False):
        """A fetched folder. A collection given as None has no folder, as ArtifactData leaves it for a missing document.
        A document given as a str is written verbatim, so a case can hold a file that is not JSON. hand=True builds the
        folder by hand, with no `--new-fetch`, as a session that skips the step would."""
        root = tempfile.mkdtemp(prefix="fetched-", dir=self.tmp.name) if hand else self.new_fetch()
        for name, docs in (("items", items), ("answers", answers)):
            if docs is None:
                continue
            os.makedirs(os.path.join(root, name), exist_ok=True)
            for doc_id, data in docs.items():
                write_text(os.path.join(root, name, doc_id + ".json"), data if isinstance(data, str) else json.dumps(data))
        return root

    def pair(self, item_fields=None, answer_fields=None):
        """A fetched folder with item 231 and its answer, each with the given fields set or left out (ABSENT)."""
        return self.fetch(items={ITEM_ID: item(**(item_fields or {}))},
                          answers={ITEM_ID: answer(**(answer_fields or {}))})

    def check(self, root, fetched, page=PAGE_URL, item_id=ITEM_ID, pick=PICK, as_lane=None, **extra):
        args = [sys.executable, CMD, "--root", root, "--page-url", page, "--item", item_id, "--fetched", fetched]
        if pick is not None:
            args += ["--pick", pick]
        if as_lane is not None:  # "" and "   " are given as they are: a blank --as-lane is a value the check refuses
            args += ["--as-lane", as_lane]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **extra)
        return subprocess.run(args, capture_output=True, text=True, timeout=60, env=env)

    def assertCounted(self, r, line):
        self.assertEqual(r.returncode, 0, "a clear answer is not counted: exit %d, stdout %r, stderr %r"
                         % (r.returncode, r.stdout, r.stderr))
        self.assertEqual(r.stdout.splitlines(), [line], "the counted line differs from the answer")

    def assertLabelled(self, r, line):
        """The counted line with its label. A line with no label, or a label not quoted as JSON, fails on that alone."""
        self.assertEqual(r.returncode, 0, "a clear answer is not counted: exit %d, stdout %r, stderr %r"
                         % (r.returncode, r.stdout, r.stderr))
        self.assertEqual(r.stdout.splitlines(), [line],
                         "the counted line does not print the picked option's label as label=<json>")

    def assertNotCounted(self, r, case, reason=None):
        """`reason`, a lower-case word, must appear in the verdict's reason, so the case fails for its own rule."""
        self.assertEqual(r.returncode, 1, "%s: expected exit 1, got %d, stdout %r, stderr %r"
                         % (case, r.returncode, r.stdout, r.stderr))
        lines = r.stdout.splitlines()
        self.assertEqual(len(lines), 1, "%s: expected one verdict line, got %r" % (case, lines))
        self.assertTrue(lines[0].startswith("not counted: "), "%s: verdict is not `not counted:`: %r" % (case, lines[0]))
        if reason is not None:
            self.assertIn(reason, lines[0].lower(), "%s: the reason does not name %r: %r" % (case, reason, lines[0]))

    def assertUnknown(self, r, case):
        self.assertEqual(r.returncode, 2, "%s: expected exit 2, got %d, stdout %r, stderr %r"
                         % (case, r.returncode, r.stdout, r.stderr))
        lines = r.stdout.splitlines()
        self.assertEqual(len(lines), 1, "%s: expected one verdict line, got %r" % (case, lines))
        self.assertTrue(lines[0].startswith("unknown: "), "%s: verdict is not `unknown:`: %r" % (case, lines[0]))
        self.assertNotIn("Traceback", r.stderr, "%s: the checker crashed" % case)


class Counted(Base):
    def test_replay_item_231_counted(self):
        r = self.check(self.repo(), self.pair(), pick="a")
        self.assertCounted(r, 'counted item=review-fix-check-go n=231 choice=a at=2026-11-04T13:56:29.078Z label="Option A"')

    def test_code_artifact_form_of_the_page_counted(self):
        r = self.check(self.repo(), self.pair(), page=PAGE_CODE_URL, pick="a")
        self.assertCounted(r, verdict("a"))

    def test_note_printed_as_json_string(self):
        r = self.check(self.repo(), self.pair(answer_fields={"note": 'Ship "it" now'}), pick="a")
        self.assertCounted(r, verdict("a", note='Ship "it" now'))

    def test_at_later_by_milliseconds_in_same_second_counted(self):
        r = self.check(self.repo(), self.pair(item_fields={"added": "2026-11-04T13:56:29Z"}), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_multi_list_counted_as_joined_keys(self):
        r = self.check(self.repo(), self.pair(item_fields={"multi": True, "options": options("abc")},
                                              answer_fields={"choice": ["a", "c"]}), pick="a+c")
        self.assertCounted(r, verdict("a+c"))

    def test_overturn_on_arbiter_ruling_counted(self):
        r = self.check(self.repo(), self.pair(item_fields={"arbiter": True}, answer_fields={"choice": "overturn"}),
                       pick="overturn")
        self.assertCounted(r, verdict("overturn"))

    def test_open_item_with_lane_set_counted(self):
        """The relay case: a lane took the answer, so the item is still open with its `lane` set. The checker counts it."""
        r = self.check(self.repo(), self.pair(item_fields={"lane": "owner-word-relay"}), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_open_item_with_lane_and_last_answer_and_answer_kept_counted(self):
        """The answer is kept until the receiver reports done: the item is open with `lane` and `lastAnswer` set, and
        answers/<id> is still there. Counted on the relayed pick: for an open item the checker never reads `lane` or `lastAnswer`."""
        last = {"choice": "a", "note": "", "at": AT}
        r = self.check(self.repo(), self.pair(item_fields={"lane": "owner-word-relay", "lastAnswer": last}), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_routed_item_closed_with_home_and_matching_last_answer_counted(self):
        """The busy-lane path closes the item at routing with `home` and `lane` set, and keeps `lastAnswer` and answers/<id>
        until the receiver's done report. The routing session passes --as-lane equal to the item's lane, and the relayed
        pick counts while `lastAnswer.at` is the answer's `at`."""
        r = self.check(self.repo(), self.pair(item_fields=routed()), pick="a", as_lane=LANE)
        self.assertCounted(r, verdict("a"))

    def test_routed_item_with_no_arbiter_field_counted(self):
        """`arbiter` not true is the rule: an absent `arbiter` is not true, so a routed item without the field counts,
        with --as-lane equal to its lane."""
        r = self.check(self.repo(), self.pair(item_fields=routed(arbiter=ABSENT)), pick="a", as_lane=LANE)
        self.assertCounted(r, verdict("a"))

    def test_item_with_no_status_field_counted(self):
        """An item with no `status` field at all is open, as the page reads it. A checker that read a missing status
        as closed would refuse this answer."""
        r = self.check(self.repo(), self.pair(item_fields={"status": ABSENT}), pick="a")
        self.assertCounted(r, verdict("a"))

    # The doc key is the item id (roadmap step page-item-id-check).
    def test_item_with_no_id_field_counted_under_its_key(self):
        """The key of items/<key> is the item's id, so an item with no `id` field is counted under its key. Red on the old
        checker, which refuses it: `answer is for item ..., not ...`, because it reads item.id."""
        r = self.check(self.repo(), self.pair(item_fields={"id": ABSENT}), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_item_whose_id_field_differs_from_its_key_counted(self):
        """An `id` field that differs from the key is ignored: the key is the id. Red on the old checker, which refuses it
        with `answer is for item ..., not ...`, because it reads item.id."""
        r = self.check(self.repo(), self.pair(item_fields={"id": "other-id"}), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_closed_arbiter_ruling_overturn_counted(self):
        """An arbiter ruling is written closed; its overturn still counts."""
        r = self.check(self.repo(), self.pair(item_fields={"status": "closed", "arbiter": True},
                                              answer_fields={"choice": "overturn"}), pick="overturn")
        self.assertCounted(r, verdict("overturn"))

    def test_added_with_explicit_offset_counted(self):
        """06:00 at -06:00 is 12:00Z, so the answer at 13:56Z is still later."""
        r = self.check(self.repo(), self.pair(item_fields={"added": "2026-11-04T06:00:00-06:00"}), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_pick_matching_counted(self):
        r = self.check(self.repo(), self.pair(), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_pick_multi_matching_counted(self):
        r = self.check(self.repo(), self.pair(item_fields={"multi": True, "options": options("abc")},
                                              answer_fields={"choice": ["a", "c"]}), pick="a+c")
        self.assertCounted(r, verdict("a+c"))

    def test_full_size_options_answer_last_key_counted(self):
        r = self.check(self.repo(), self.pair(item_fields={"options": options("abcdefghijkl")},
                                              answer_fields={"choice": "l"}), pick="l")
        self.assertCounted(r, verdict("l"))

    def test_full_size_registry_waiting_page_last_counted(self):
        r = self.check(self.repo(artifacts=full_registry()), self.pair(), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_checker_writes_only_its_stamp(self):
        root, fetched = self.repo(), self.pair()
        before = (snapshot(root), snapshot(fetched))
        r = self.check(root, fetched, pick="a")
        self.assertCounted(r, verdict("a"))
        self.assertEqual((snapshot(root), snapshot(fetched)), before, "the checker changed a file under root or fetched")
        self.assertFalse(os.path.exists(fetched + ".stamp"), "the checker left its stamp unused")
        self.assertTrue(os.path.isfile(fetched + ".stamp.used"), "the checker did not keep its used stamp")


MARK = "meta/page"  # the page mark's doc on the record branch: waiting/meta/page.json


class Record(Base):
    """A swlshiv repo whose origin is a bare repo on disk, with the record branch `roadmap` in it. A commit is
    {"<collection>/<id>": doc, or None to delete it}."""

    def git(self, where, *args):
        done = subprocess.run(["git", "-C", where, "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, "setup: git %s: %s" % (" ".join(args), done.stderr))
        return done.stdout.strip()

    def land(self, *commits):
        """Push `commits` to the record branch from another checkout, as the store writer and triage do."""
        for docs in commits:
            for doc_id, doc in docs.items():
                path = os.path.join(self.writer, "waiting", doc_id + ".json")
                if doc is None:
                    os.remove(path)
                else:
                    write_text(path, json.dumps(doc))
            self.git(self.writer, "add", "-A")
            self.git(self.writer, "commit", "-q", "--allow-empty", "-m", "write waiting")
        self.git(self.writer, "push", "-q", "origin", "HEAD:roadmap")

    def hosted_repo(self, hosted=True, held=(), depth=None, artifacts=None):
        """The checkout, its record branch fetched with the mark (hosted=None writes none), item 231 and then `held`.
        `depth` makes that fetch shallow. `artifacts` replaces the registry."""
        base = tempfile.mkdtemp(prefix="record-", dir=self.tmp.name)
        self.bare = os.path.join(base, "swlshiv", "widgets.git")
        self.writer = os.path.join(base, "writer")
        for where, flags in ((self.bare, ["--bare"]), (self.writer, [])):
            os.makedirs(where)
            self.git(where, "init", "-q", *flags)
        url = "file:///" + self.bare.replace(os.sep, "/").lstrip("/")
        self.git(self.writer, "remote", "add", "origin", url)
        first = {"items/" + ITEM_ID: item()}
        if hosted is not None:
            first[MARK] = {"hosted": hosted}
        self.land(first, *held)
        root = self.repo(artifacts=artifacts)
        self.git(root, "init", "-q")
        self.git(root, "remote", "add", "origin", url)
        self.git(root, "fetch", "-q", *(["--depth=%d" % depth] if depth else []), "origin")
        return root


class Hosted(Record):
    """Rule 1 with a hosted page address: lint/layout.json's "hosted-origin", path "/" and addr repo/<owner>-<repo>, in
    a swlshiv repo whose origin/roadmap holds `hosted: true` in waiting/meta/page.json."""
    with open(os.path.join(LINT, "layout.json"), encoding="utf-8") as handle:
        ORIGIN = json.load(handle)["hosted-origin"]
    URL = ORIGIN + "/?addr=repo/swlshiv-widgets"

    def test_hosted_page_url_counted_only_at_the_repos_address(self):
        root = self.hosted_repo()
        self.assertCounted(self.check(root, self.pair(), page=self.URL), verdict("a"))
        self.assertCounted(self.check(root, self.pair(), page=PAGE_URL), verdict("a"))
        other = self.ORIGIN + "/?addr=repo/swlshiv-gadgets"
        self.assertNotCounted(self.check(root, self.pair(), page=other), "another repo's address",
                              reason="registered waiting page")

    def test_hosted_page_url_in_an_unmarked_repo_not_counted(self):
        """Control: a repo whose mark is not true judges a hosted link as today."""
        r = self.check(self.hosted_repo(hosted=False), self.pair(), page=self.URL)
        self.assertNotCounted(r, "hosted link, the repo is not marked", reason="registered waiting page")

    def test_fetched_check_with_no_registry_entry_stays_unknown(self):
        """Control: the hosted mark opens the mail route only, never the old claude.ai read."""
        root = self.hosted_repo(artifacts=[])
        for page in (self.URL, PAGE_URL):
            with self.subTest(page=page):
                self.assertUnknown(self.check(root, self.pair(), page=page), "--fetched with no registry entry")


ANSWER_DOC = "answers/" + ITEM_ID
OTHER_ANSWER = answer(at="2026-11-04T13:00:00Z", choice="b")  # an earlier answer to item 231, never the fetched one


class OldPageAfterSwitch(Record):
    """`--fetched` in a repo whose mark is `hosted: true`: the old claude.ai page can still show an answer that the new
    page changed or withdrew, and git's record branch is what says so."""

    def git_starts(self, root):
        """The argv of each git process one counted check started itself; children of those are left out."""
        log = os.path.join(tempfile.mkdtemp(dir=self.tmp.name), "trace")
        self.assertCounted(self.check(root, self.pair(), GIT_TRACE2_EVENT=log), verdict("a"))
        if not os.path.isfile(log):
            return []
        with open(log, encoding="utf-8") as handle:
            events = [json.loads(line) for line in handle]
        return [e["argv"] for e in events if e.get("event") == "start" and "/" not in e.get("sid", "")]

    def test_same_answer_in_git_counted(self):
        """Control. Git's copy is the same by item, picks, note and `at`; a field outside those does not differ it."""
        for case, extra in (("same doc", {}), ("git's copy also holds a label", {"label": "A: Option A"})):
            with self.subTest(case):
                root = self.hosted_repo(held=[{ANSWER_DOC: answer(**extra)}])
                self.assertCounted(self.check(root, self.pair()), verdict("a"))
        # A session never writes answers/: its words are the item's `reply`, and every entry in `messages` is the owner's.
        first = {"text": "go", "at": AT}
        session = {"items/" + ITEM_ID: item(reply="Done, see the item.", replied="2026-11-04T14:00:00Z")}
        for case, held, fields in (("a session's reply", session, {}),
                                   ("a message the old page holds too", {}, {"note": "go", "messages": [first]})):
            with self.subTest(case):
                root = self.hosted_repo(held=[{ANSWER_DOC: answer(**fields), **held}])
                line = verdict("a") + (' note="go"' if fields else "")
                self.assertCounted(self.check(root, self.pair(answer_fields=fields)), line)
        later = {"text": "but wait for the run", "at": "2026-11-04T14:00:00Z"}
        for case, fetched, more in (("his followup", {"note": "go"}, {"followup": True}),
                                    ("his message", {}, {"messages": [later]}),
                                    ("his second message", {"note": "go", "messages": [first]},
                                     {"messages": [first, later]})):
            with self.subTest(case):
                root = self.hosted_repo(held=[{ANSWER_DOC: answer(**dict(fetched, **more))}])
                r = self.check(root, self.pair(answer_fields=fetched))
                self.assertEqual(r.returncode, 0, "%s: the same pick is not counted: %r %r" % (case, r.stdout, r.stderr))
                line = verdict("a") + (' note="go"' if fetched else "")
                self.assertEqual(r.stdout.splitlines()[:1], [line], "%s: the counted line differs" % case)
                for words in ("more", "new page", "read"):
                    self.assertIn(words, r.stdout.lower(),
                                  "%s: the output does not say he wrote more on the new page: read it" % case)

    def test_different_answer_in_git_not_counted(self):
        """The new answer lands after this checkout's last fetch, so only a fresh fetch sees it."""
        for case, fields in (("another pick", {"choice": "b"}), ("another note", {"note": "wait"}),
                             ("another time", {"at": "2026-11-04T14:00:00Z"})):
            with self.subTest(case):
                root = self.hosted_repo(held=[{ANSWER_DOC: answer()}])
                self.land({ANSWER_DOC: answer(**fields)})
                r = self.check(root, self.pair())
                self.assertNotCounted(r, case, reason="newer answer")
                self.assertIn("new page", r.stdout, "the text does not say where the newer answer is")
        # The old page's `at` is later than git's, so he answered there last. The second time differs from AT only in
        # milliseconds, where the two strings sort the other way.
        for case, at in (("old page an hour later", "2026-11-04T13:00:00Z"),
                         ("old page 78 ms later", "2026-11-04T13:56:29Z")):
            with self.subTest(case):
                root = self.hosted_repo(held=[{ANSWER_DOC: answer(at=at, choice="b")}])
                r = self.check(root, self.pair())
                self.assertNotCounted(r, case, reason="old page")
                self.assertIn("later", r.stdout, "the text does not say the old page holds the later answer")
                self.assertIn("in words", r.stdout, "the text does not say to ask him in words which answer stands")
                self.assertNotIn("newer", r.stdout, "the text still says a newer answer sits on the new page")

    def test_answer_git_held_and_removed_not_counted(self):
        for case, commits in (("removed", [{ANSWER_DOC: answer()}, {ANSWER_DOC: None}]),
                              ("replaced, then removed", [{ANSWER_DOC: answer()}, {ANSWER_DOC: OTHER_ANSWER},
                                                          {ANSWER_DOC: None}])):
            with self.subTest(case):
                root = self.hosted_repo()
                self.land(*commits)
                r = self.check(root, self.pair())
                self.assertNotCounted(r, case, reason="removed")
                for words in ("held", "taken back", "filed", "read the item"):
                    self.assertIn(words, r.stdout, "the text does not say git held it and removed it, taken back or filed")

    def test_answer_git_never_held_counted(self):
        """Control: a late answer from an old open tab. In one, another answer to the item was removed."""
        for case, commits in (("no answer ever", []), ("another answer removed", [{ANSWER_DOC: OTHER_ANSWER},
                                                                                  {ANSWER_DOC: None}])):
            with self.subTest(case):
                root = self.hosted_repo(held=commits)
                self.assertCounted(self.check(root, self.pair()), verdict("a"))

    def test_late_answer_is_judged_against_gits_item(self):
        """The old page still shows the item open; git's item is closed."""
        root = self.hosted_repo()
        self.land({"items/" + ITEM_ID: item(status="closed")})
        self.assertNotCounted(self.check(root, self.pair()), "git's item is closed", reason="status")

    def test_unreadable_record_branch_or_history_is_unknown(self):
        with self.subTest("the fetch fails"):
            root = self.hosted_repo(held=[{ANSWER_DOC: answer()}])
            os.rename(self.bare, self.bare + ".gone")
            self.assertUnknown(self.check(root, self.pair()), "the record branch cannot be fetched")
        with self.subTest("the history is cut off"):
            root = self.hosted_repo(held=[{ANSWER_DOC: answer()}, {ANSWER_DOC: None}], depth=1)
            self.assertUnknown(self.check(root, self.pair()), "a shallow record branch")

    def test_unswitched_repo_counted_as_today_with_no_fetch(self):
        """Control. Git holds another answer, which an unswitched repo never reads. One git start at most: the mark read."""
        for case, hosted in (("no mark", None), ("hosted false", False)):
            with self.subTest(case):
                root = self.hosted_repo(hosted=hosted, held=[{ANSWER_DOC: OTHER_ANSWER}])
                starts = self.git_starts(root)
                self.assertEqual([argv for argv in starts if "fetch" in argv], [], "an unswitched repo fetched")
                self.assertLessEqual(len(starts), 1, "git starts beyond the mark read: %r" % starts)

    def test_switched_repo_costs_one_fetch_and_bounded_git_starts(self):
        short = self.git_starts(self.hosted_repo(held=[{ANSWER_DOC: answer()}]))
        self.assertEqual(len([argv for argv in short if "fetch" in argv]), 1, "not one fetch: %r" % short)
        self.assertLessEqual(len(short), 8, "too many git starts: %r" % short)
        edits = [{ANSWER_DOC: answer(note=str(n))} for n in range(20)] + [{ANSWER_DOC: answer()}]
        long = self.git_starts(self.hosted_repo(held=edits))
        self.assertEqual(len(long), len(short), "git starts grow with the record's history: %r" % long)


class CountedLabel(Base):
    """The counted line prints the picked option's label as `label=<JSON>`, after `at` and before `note`, on one line."""

    def test_counted_line_prints_the_picked_option_label(self):
        r = self.check(self.repo(), self.pair(), pick="a")
        self.assertLabelled(r, 'counted item=review-fix-check-go n=231 choice=a at=%s label="Option A"' % AT)

    def test_label_with_quotes_a_fake_token_and_a_newline_prints_one_json_string(self):
        label = 'Set "relayed" choice=b at=X\nin settings.json'
        opts = [{"key": "a", "label": label}, {"key": "b", "label": "Option B"}]
        r = self.check(self.repo(), self.pair(item_fields={"options": opts}), pick="a")
        self.assertLabelled(r, 'counted item=review-fix-check-go n=231 choice=a at=%s '
                               'label="Set \\"relayed\\" choice=b at=X\\nin settings.json"' % AT)

    def test_multi_item_prints_its_labels_as_a_json_list(self):
        r = self.check(self.repo(), self.pair(item_fields={"multi": True, "options": options("abc")},
                                              answer_fields={"choice": ["a", "c"]}), pick="a+c")
        self.assertLabelled(r, 'counted item=review-fix-check-go n=231 choice=a+c at=%s label=["Option A", "Option C"]' % AT)

    def test_overturn_prints_label_null(self):
        r = self.check(self.repo(), self.pair(item_fields={"arbiter": True}, answer_fields={"choice": "overturn"}),
                       pick="overturn")
        self.assertLabelled(r, "counted item=review-fix-check-go n=231 choice=overturn at=%s label=null" % AT)


class NotCounted(Base):
    def test_relay_only_no_answers_folder(self):
        fetched = self.fetch(items={ITEM_ID: item()}, answers=None)
        self.assertNotCounted(self.check(self.repo(), fetched), "no saved answer")

    def test_answers_folder_holds_no_document(self):
        fetched = self.fetch(items={ITEM_ID: item()}, answers={})
        self.assertNotCounted(self.check(self.repo(), fetched), "answers folder is empty")

    def test_item_file_missing(self):
        fetched = self.fetch(items=None, answers={ITEM_ID: answer()})
        self.assertNotCounted(self.check(self.repo(), fetched), "item file missing")

    def test_answer_names_another_item(self):
        r = self.check(self.repo(), self.pair(answer_fields={"item": "other-item", "n": 999}))
        self.assertNotCounted(r, "answer names another item (item and n differ)")

    def test_n_matches_but_item_differs(self):
        r = self.check(self.repo(), self.pair(answer_fields={"item": "other-item"}))
        self.assertNotCounted(r, "answer n matches, item differs")

    def test_n_differs_but_item_matches(self):
        r = self.check(self.repo(), self.pair(answer_fields={"n": 999}))
        self.assertNotCounted(r, "answer n differs, item matches")

    def test_at_earlier_than_added(self):
        r = self.check(self.repo(), self.pair(answer_fields={"at": "2026-11-04T11:00:00Z"}))
        self.assertNotCounted(r, "answer at is earlier than item added")

    def test_at_equal_to_added(self):
        r = self.check(self.repo(), self.pair(item_fields={"added": AT}))
        self.assertNotCounted(r, "answer at equals item added (later is required)")

    def test_page_url_not_in_registry(self):
        r = self.check(self.repo(), self.pair(), page=OTHER_URL)
        self.assertNotCounted(r, "page URL is not the registered waiting page")

    def test_page_url_is_another_registry_entry(self):
        r = self.check(self.repo(), self.pair(), page=NOTES_URL)
        self.assertNotCounted(r, "page URL is a registry entry that is not the waiting page")

    def test_page_url_with_an_empty_links_entry_and_the_old_key_counted(self):
        """A waiting entry with links [] reads the old top-level "waiting-page" key as its one link, as lint/layout.py
        is_waiting_page_url does. A grant on that page counts."""
        entries = registry()
        entries[1] = dict(entries[1], links=[])
        r = self.check(self.repo(artifacts=entries, old_key=PAGE_URL), self.pair(), pick="a")
        self.assertCounted(r, verdict("a"))

    def test_page_url_with_an_empty_links_entry_and_no_old_key_not_counted(self):
        """Control: the same entry with no old key holds no link, so no page URL is the registered waiting page."""
        entries = registry()
        entries[1] = dict(entries[1], links=[])
        r = self.check(self.repo(artifacts=entries), self.pair(), pick="a")
        self.assertNotCounted(r, "page URL is not the registered waiting page")

    def test_page_url_that_is_another_account_link_of_the_page_counted(self):
        """The waiting entry holds one link per account. The link of another account is
        the waiting page too, so a grant made from that account counts."""
        entries = registry()
        entries[1] = dict(entries[1], links=[{"account": "main", "url": PAGE_URL}, {"account": "outlook", "url": OUTLOOK_URL}])
        r = self.check(self.repo(artifacts=entries), self.pair(), page=OUTLOOK_URL, pick="a")
        self.assertCounted(r, verdict("a"))

    def test_choice_not_an_option_key(self):
        r = self.check(self.repo(), self.pair(answer_fields={"choice": "z"}))
        self.assertNotCounted(r, "choice is not an option key")

    def test_choice_none(self):
        r = self.check(self.repo(), self.pair(answer_fields={"choice": "none"}))
        self.assertNotCounted(r, "choice none asks for new options")

    def test_choice_none_with_clear_direction(self):
        r = self.check(self.repo(), self.pair(answer_fields={"choice": "none", "note": "Take option b, go ahead"}))
        self.assertNotCounted(r, "choice none with a note is still not counted: the routing session judges the note")

    def test_overturn_on_non_arbiter_item(self):
        r = self.check(self.repo(), self.pair(answer_fields={"choice": "overturn"}))
        self.assertNotCounted(r, "overturn on an item with arbiter not true")

    def test_multi_empty_list(self):
        r = self.check(self.repo(), self.pair(item_fields={"multi": True, "options": options("abc")},
                                              answer_fields={"choice": []}))
        self.assertNotCounted(r, "multi choice is an empty list")

    def test_multi_repeated_key(self):
        r = self.check(self.repo(), self.pair(item_fields={"multi": True, "options": options("abc")},
                                              answer_fields={"choice": ["a", "a"]}))
        self.assertNotCounted(r, "multi choice repeats a key")

    def test_multi_entry_not_an_option_key(self):
        r = self.check(self.repo(), self.pair(item_fields={"multi": True, "options": options("abc")},
                                              answer_fields={"choice": ["a", "z"]}))
        self.assertNotCounted(r, "multi choice holds a key that is not an option")

    def test_multi_string_choice(self):
        r = self.check(self.repo(), self.pair(item_fields={"multi": True, "options": options("abc")},
                                              answer_fields={"choice": "a"}))
        self.assertNotCounted(r, "a string choice on a multi item")

    def test_list_choice_on_pick_one_item(self):
        r = self.check(self.repo(), self.pair(answer_fields={"choice": ["a"]}))
        self.assertNotCounted(r, "a list choice on a pick-one item")

    def test_task_note_only_no_done(self):
        r = self.check(self.repo(), self.pair(item_fields={"kind": "task", "options": []},
                                              answer_fields={"choice": ABSENT, "note": "Half done, see context"}))
        self.assertNotCounted(r, "task answer with a note and no done")

    def test_pick_mismatch(self):
        r = self.check(self.repo(), self.pair(), pick="b")
        self.assertNotCounted(r, "page pick is a, the relayed pick is b")

    def test_status_closed_decision_not_counted(self):
        r = self.check(self.repo(), self.pair(item_fields={"status": "closed"}))
        self.assertNotCounted(r, "item status closed: only an open item takes an answer", reason="status")

    def test_closed_arbiter_ruling_answer_not_overturn_not_counted(self):
        r = self.check(self.repo(), self.pair(item_fields={"status": "closed", "arbiter": True}))
        self.assertNotCounted(r, "closed arbiter ruling answered with a pick: only overturn passes", reason="status")

    # A closed item counts only as a routed close (`routed()`): each case below knocks out one condition, and is refused for it.
    # `reason` pins only a word the current refusal and the routed refusal both print: "closed", or "arbiter", or "status".
    def test_routed_item_with_no_home_not_counted(self):
        r = self.check(self.repo(), self.pair(item_fields=routed(home=ABSENT)))
        self.assertNotCounted(r, "closed item with no home", reason="closed")

    def test_routed_item_with_a_home_that_is_not_a_non_empty_string_not_counted(self):
        for home in ("", None, 7):
            with self.subTest(home=home):
                r = self.check(self.repo(), self.pair(item_fields=routed(home=home)))
                self.assertNotCounted(r, "closed item with home %s" % json.dumps(home), reason="closed")

    def test_routed_item_with_a_blank_home_not_counted(self):
        r = self.check(self.repo(), self.pair(item_fields=routed(home="   ")))
        self.assertNotCounted(r, "closed item with a blank home", reason="closed")

    def test_routed_item_with_no_lane_not_counted(self):
        """A normal close sets `home` and keeps its `lastAnswer`, with no `lane`. Only a routed close, one with `lane` set, counts."""
        r = self.check(self.repo(), self.pair(item_fields=routed(lane=ABSENT)))
        self.assertNotCounted(r, "closed item with home and lastAnswer and no lane", reason="closed")

    def test_routed_item_with_a_lane_that_is_not_a_non_empty_string_not_counted(self):
        for lane in ("", "   ", None, 7):
            with self.subTest(lane=lane):
                r = self.check(self.repo(), self.pair(item_fields=routed(lane=lane)))
                self.assertNotCounted(r, "closed item with lane %s" % json.dumps(lane), reason="closed")

    def test_routed_item_whose_last_answer_at_is_another_answers_at_not_counted(self):
        """The routed answer is the one on the item: a lastAnswer from an earlier answer does not vouch for this one."""
        earlier = {"choice": "a", "note": "", "at": "2026-11-04T13:00:00.000Z"}
        r = self.check(self.repo(), self.pair(item_fields=routed(lastAnswer=earlier)))
        self.assertNotCounted(r, "closed item whose lastAnswer.at is another answer's at", reason="closed")

    def test_routed_item_with_no_last_answer_not_counted(self):
        r = self.check(self.repo(), self.pair(item_fields=routed(lastAnswer=ABSENT)))
        self.assertNotCounted(r, "closed item with home and lane and no lastAnswer", reason="closed")

    def test_routed_item_with_a_last_answer_that_is_not_an_object_or_has_no_at_not_counted(self):
        """The checker reads `at` only from an object: a string, or an object with no `at`, is refused, never a crash."""
        for last in ("a", {"choice": "a", "note": ""}):
            with self.subTest(lastAnswer=last):
                r = self.check(self.repo(), self.pair(item_fields=routed(lastAnswer=last)))
                self.assertNotCounted(r, "closed item with lastAnswer %s" % json.dumps(last), reason="closed")

    def test_routed_arbiter_ruling_answered_with_a_pick_not_counted(self):
        """An arbiter ruling counts only as an overturn. A pick on a routed arbiter ruling is not counted."""
        r = self.check(self.repo(), self.pair(item_fields=routed(arbiter=True)))
        self.assertNotCounted(r, "closed arbiter ruling with lane and home answered with a pick", reason="arbiter")

    def test_routed_item_with_a_status_other_than_closed_not_counted(self):
        """Only a status of exactly "closed" is a routed close. A parked, capitalised, blank, null or done item with lane,
        home and a lastAnswer at this answer's at is not counted."""
        for status in ("parked", "Closed", "", None, "done"):
            with self.subTest(status=status):
                r = self.check(self.repo(), self.pair(item_fields=routed(status=status)))
                self.assertNotCounted(r, "item with status %s, lane, home and a matching lastAnswer" % json.dumps(status),
                                      reason="status")

    def test_answer_at_zone_less_not_counted(self):
        r = self.check(self.repo(), self.pair(answer_fields={"at": "2026-11-04T13:56:29.078"}))
        self.assertNotCounted(r, "answer at has no zone", reason="zone")

    def test_item_added_zone_less_not_counted(self):
        r = self.check(self.repo(), self.pair(item_fields={"added": "2026-11-04T10:00:00"}))
        self.assertNotCounted(r, "item added has no zone", reason="zone")

    def test_decision_without_pick_not_counted(self):
        r = self.check(self.repo(), self.pair(), pick=None)
        self.assertNotCounted(r, "decision run with no --pick", reason="pick")

    def test_task_with_done_not_counted(self):
        """A task answer grants no act, even with done set true."""
        r = self.check(self.repo(), self.pair(item_fields={"kind": "task", "options": []},
                                              answer_fields={"choice": ABSENT, "done": True}), pick="done")
        self.assertNotCounted(r, "task answer with done true", reason="task")


class AsLane(Base):
    """Ruling own-844-a-page-grant-as-lane-flag (owner, 19:56 CST Nov 14): rule 4 counts a routed close only when --as-lane
    equals the item's lane. An open item and a closed arbiter overturn need no --as-lane and count as they do today."""

    def test_routed_close_with_as_lane_equal_to_its_lane_counted(self):
        r = self.check(self.repo(), self.pair(item_fields=routed()), pick="a", as_lane=LANE)
        self.assertCounted(r, verdict("a"))

    def test_routed_close_with_as_lane_equal_to_its_lane_on_full_size_registry_counted(self):
        r = self.check(self.repo(artifacts=full_registry()), self.pair(item_fields=routed()), pick="a", as_lane=LANE)
        self.assertCounted(r, verdict("a"))

    def test_routed_close_with_as_lane_of_another_lane_not_counted(self):
        """Scope first: the same routed close counts with its own lane, so the refusal below is for the lane alone. The
        refusal names the lane mismatch: the word `lane`, and the lane the flag gave or the item's lane."""
        self.assertCounted(self.check(self.repo(), self.pair(item_fields=routed()), pick="a", as_lane=LANE), verdict("a"))
        r = self.check(self.repo(), self.pair(item_fields=routed()), pick="a", as_lane="other-lane")
        self.assertNotCounted(r, "routed close with --as-lane of another lane", reason="lane")
        line = r.stdout.strip()
        self.assertTrue("other-lane" in line or LANE in line, "the refusal names neither lane: %r" % line)

    def test_routed_close_with_no_as_lane_not_counted(self):
        """A routed close counts only with --as-lane, so one with the flag left out is refused, and the refusal names the flag."""
        r = self.check(self.repo(), self.pair(item_fields=routed()), pick="a")
        self.assertNotCounted(r, "routed close with no --as-lane", reason="as-lane")

    def test_routed_close_with_blank_as_lane_not_counted(self):
        r = self.check(self.repo(), self.pair(item_fields=routed()), pick="a", as_lane="")
        self.assertNotCounted(r, "routed close with --as-lane empty", reason="lane")

    def test_routed_close_with_whitespace_as_lane_not_counted(self):
        r = self.check(self.repo(), self.pair(item_fields=routed()), pick="a", as_lane="   ")
        self.assertNotCounted(r, "routed close with --as-lane of spaces", reason="lane")

    def test_closed_arbiter_overturn_on_a_routed_item_counted_without_as_lane(self):
        """An arbiter overturn needs no --as-lane, even when the item holds a lane and a home."""
        last = {"choice": "overturn", "note": "", "at": AT}
        r = self.check(self.repo(), self.pair(item_fields=routed(arbiter=True, lastAnswer=last),
                                              answer_fields={"choice": "overturn"}), pick="overturn")
        self.assertCounted(r, verdict("overturn"))

    def test_open_item_with_no_lane_counted_with_as_lane(self):
        """An open item with no `lane` counts with --as-lane: the flag is read only for a routed close, so an open item
        ignores it. Scope first: the item counts with no --as-lane, so the refusal below would be for the flag alone."""
        self.assertCounted(self.check(self.repo(), self.pair(), pick="a"), verdict("a"))
        r = self.check(self.repo(), self.pair(), pick="a", as_lane="other-lane")
        self.assertCounted(r, verdict("a"))

    def test_open_item_with_lane_of_another_lane_counted_with_as_lane(self):
        """An open item with `lane` set to LANE counts with --as-lane of another lane: an open item is not a routed close,
        so its `lane` is not compared. The relay case holds `lane` on an open item, and the flag does not refuse it.
        Scope first: the same open item counts with no --as-lane."""
        self.assertCounted(self.check(self.repo(), self.pair(item_fields={"lane": LANE}), pick="a"), verdict("a"))
        r = self.check(self.repo(), self.pair(item_fields={"lane": LANE}), pick="a", as_lane="other-lane")
        self.assertCounted(r, verdict("a"))

    def test_closed_arbiter_overturn_with_as_lane_of_another_lane_counted(self):
        """An arbiter overturn counts with a mismatched --as-lane, as it does with none: the flag is read only for a routed
        close, and an arbiter ruling is never one. The item holds LANE and a home, so the mismatch is real.
        Scope first: the same overturn counts with no --as-lane."""
        last = {"choice": "overturn", "note": "", "at": AT}
        self.assertCounted(self.check(self.repo(), self.pair(item_fields=routed(arbiter=True, lastAnswer=last),
                                                             answer_fields={"choice": "overturn"}), pick="overturn"),
                           verdict("overturn"))
        r = self.check(self.repo(), self.pair(item_fields=routed(arbiter=True, lastAnswer=last),
                                              answer_fields={"choice": "overturn"}), pick="overturn", as_lane="other-lane")
        self.assertCounted(r, verdict("overturn"))

    def test_routed_close_with_item_lane_padded_and_as_lane_counted(self):
        """Pins today's behaviour on purpose: the item's `lane` is compared after strip, so a lane with surrounding spaces
        counts with --as-lane equal to its trimmed slug. A padded lane written by a page edit still reaches its receiver.
        Scope first: the unpadded lane counts with the same --as-lane."""
        self.assertCounted(self.check(self.repo(), self.pair(item_fields=routed()), pick="a", as_lane=LANE), verdict("a"))
        r = self.check(self.repo(), self.pair(item_fields=routed(lane="  " + LANE + " ")), pick="a", as_lane=LANE)
        self.assertCounted(r, verdict("a"))

    def test_as_lane_is_in_command(self):
        """COMMAND is the line settings.json's Relayed Grant entry quotes, so the flag belongs in it."""
        command = load_checker().COMMAND
        self.assertIn("--as-lane", command.split(), "page_grant.COMMAND does not quote --as-lane: %r" % command)

    def test_as_lane_is_in_help(self):
        r = subprocess.run([sys.executable, CMD, "--help"], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(r.returncode, 0, "--help failed: stderr %r" % r.stderr)
        self.assertIn("--as-lane", r.stdout, "--help does not list --as-lane")


class Provenance(Base):
    """Decision relayed-grant-read-from-page: the files must come from this one fetch, never an older one or a hand."""

    def test_new_fetch_makes_an_empty_folder_and_a_stamp_beside_it(self):
        fetched = self.new_fetch()
        self.assertEqual(os.listdir(fetched), [], "the new fetch folder is not empty")
        self.assertTrue(os.path.isfile(fetched + ".stamp"), "no stamp beside the new fetch folder")

    def test_hand_built_folder_not_counted(self):
        fetched = self.fetch(items={ITEM_ID: item()}, answers={ITEM_ID: answer()}, hand=True)
        self.assertNotCounted(self.check(self.repo(), fetched), "folder made by hand", reason="--new-fetch")

    def test_reused_folder_not_counted(self):
        root, fetched = self.repo(), self.pair()
        self.assertCounted(self.check(root, fetched), verdict("a"))
        self.assertNotCounted(self.check(root, fetched), "same folder checked twice", reason="already checked")

    def test_withdrawn_answer_left_in_reused_folder_not_counted(self):
        """The owner withdraws the answer; a re-fetch into the old folder saves no file, so the old answer stays."""
        root, fetched = self.repo(), self.pair()
        self.assertNotCounted(self.check(root, fetched, pick="b"), "first check, wrong pick")
        self.assertNotCounted(self.check(root, fetched), "withdrawn answer left in a reused folder",
                              reason="already checked")

    def test_answer_older_than_the_stamp_not_counted(self):
        fetched = self.pair()
        made = os.stat(fetched + ".stamp").st_mtime_ns
        os.utime(os.path.join(fetched, "answers", ITEM_ID + ".json"), ns=(made - 10 ** 9, made - 10 ** 9))
        self.assertNotCounted(self.check(self.repo(), fetched), "answer file older than the fetch", reason="older")

    def test_folder_with_another_items_file_not_counted(self):
        fetched = self.fetch(items={ITEM_ID: item(), "other-item": item(id="other-item")},
                             answers={ITEM_ID: answer()})
        self.assertNotCounted(self.check(self.repo(), fetched), "folder holds another item's file", reason="holds")

    def test_wrong_page_url_check_uses_the_folder_up(self):
        root, fetched = self.repo(), self.pair()
        self.assertNotCounted(self.check(root, fetched, page=OTHER_URL), "first check, wrong page URL")
        self.assertNotCounted(self.check(root, fetched), "same folder, right URL", reason="already checked")

    def test_unknown_registry_check_uses_the_folder_up(self):
        fetched = self.pair()
        self.assertUnknown(self.check(self.repo(extras=False), fetched), "first check, repo with no extras file")
        self.assertNotCounted(self.check(self.repo(), fetched), "same folder, right root", reason="already checked")

    def test_stray_file_check_uses_the_folder_up(self):
        fetched = self.fetch(items={ITEM_ID: item(), "other-item": item(id="other-item")},
                             answers={ITEM_ID: answer()})
        self.assertNotCounted(self.check(self.repo(), fetched), "first check, stray file", reason="holds")
        os.remove(os.path.join(fetched, "items", "other-item.json"))
        self.assertNotCounted(self.check(self.repo(), fetched), "stray file removed", reason="already checked")

    def test_stamp_copied_onto_a_hand_built_folder_not_counted(self):
        made = self.new_fetch()
        fetched = self.fetch(items={ITEM_ID: item()}, answers={ITEM_ID: answer()}, hand=True)
        shutil.copy(made + ".stamp", fetched + ".stamp")
        self.assertNotCounted(self.check(self.repo(), fetched), "another folder's stamp", reason="--new-fetch")


class Unknown(Base):
    def test_no_extras_file(self):
        r = self.check(self.repo(extras=False), self.pair())
        self.assertUnknown(r, "repo has no extras file")

    def test_registry_holds_no_artifacts(self):
        r = self.check(self.repo(artifacts=[]), self.pair())
        self.assertUnknown(r, "registry is empty, so no waiting page is known")

    def test_fetched_answer_not_json(self):
        fetched = self.fetch(items={ITEM_ID: item()}, answers={ITEM_ID: "not json {"})
        self.assertUnknown(self.check(self.repo(), fetched), "fetched answer file is not JSON")


BOT = "swlshiv-waiting-page[bot]"  # the author of the page's mail commit, as a live send wrote it
SHIPPED, UNSET = "shipped", "unset"  # page_grant.PAGE_BOT as the script ships, or patched to None
MAIL_ITEM = "item-0003"
FIRST_AT, SECOND_AT = "2026-12-02T00:00:00.000Z", "2026-12-03T00:00:00.000Z"
# Loads the checker, patches PAGE_BOT to None when argv[2] is UNSET, and runs main.
RUN_PATCHED = (
    "import importlib.util, sys\n"
    "spec = importlib.util.spec_from_file_location('page_grant_under_test', sys.argv[1])\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "if sys.argv[2] == 'unset':\n"
    "    module.PAGE_BOT = None\n"
    "sys.exit(module.main(sys.argv[3:]))\n")


def saved(choice="a", at=FIRST_AT):
    """The answer body page.html sends for item-0003."""
    return answer(at=at, choice=choice, item=MAIL_ITEM, n=3, label="%s: Option %s" % ((choice.upper(),) * 2))


def mail_verdict(choice="a", at=FIRST_AT):
    return "counted item=%s n=3 choice=%s at=%s label=%s" % (MAIL_ITEM, choice, at, json.dumps(label_of(choice)))


class MailBase(SW.MailSide):
    """`--mail` helpers. `captured` runs the real `bin/mail take`; `hand_taken` builds by hand a state capture refuses to write."""

    def seed(self):
        docs = super().seed()
        docs["items/" + MAIL_ITEM] = SW.item(3, kind="decision", options=options("ab"))
        docs["meta/page"]["hosted"] = True  # the repo has switched to the hosted page
        return docs

    def remark(self, **mark):
        """The store's page mark with `hosted` as given, or with no such key."""
        page = {k: v for k, v in self.doc("meta/page").items() if k != "hosted"}
        self.git(self.seeder, "pull", "-q", "--ff-only", "origin", SW.STORE)
        self.elsewhere("meta/page", dict(page, **mark), "write waiting")
        self.git(self.seeder, "push", "-q", "origin", SW.STORE)

    def setUp(self):
        super().setUp()
        self.by_bot = dict(self.mailbox.env, GIT_AUTHOR_NAME=BOT, GIT_COMMITTER_NAME="GitHub")
        self.by_session = dict(self.mailbox.env)
        self.mailbox.env = self.by_bot

    def captured(self, mid, body):
        self.assertTaken(self.take(self.mail(mid, "answer", body, re=MAIL_ITEM)), mid)

    def captured_not_taken(self, mid, body):
        """The store holds the capture and the mail is still open: the take's mail push was refused."""
        self.mail(mid, "answer", body, re=MAIL_ITEM)
        hook = os.path.join(self.mailbox.path, "hooks", "pre-receive")
        write_text(hook, "#!/bin/sh\nexit 1\n")
        os.chmod(hook, 0o755)
        done = self.take(mid)
        os.remove(hook)
        self.assertEqual(done.returncode, 1, "setup: the take did not fail: " + done.stdout + done.stderr)
        self.assertEqual(self.doc("answers/" + MAIL_ITEM), body, "setup: the store does not hold the capture")
        self.assertOpen(mid)

    def hand_taken(self, mid, mail_body=None, kind="answer", sender="page/phone", addr=None, by=None):
        """The store holds saved(), noted `mid`, in a commit that names `mid`, and done/ holds the mail that `by` added.
        The mail's body is that answer with `mail_body`'s fields over it."""
        addr = addr or self.addr
        stored = dict(saved(), note=mid)  # the note makes each call a new commit of the answer
        self.elsewhere("answers/" + MAIL_ITEM, stored, "write waiting\n\nMail: %s" % mid)
        self.git(self.seeder, "push", "-q", "origin", SW.STORE)
        self.mailbox.env = by or self.by_bot
        self.mailbox.seed(addr, mid, kind, sender, json.dumps(dict(stored, **(mail_body or {}))), re_id=MAIL_ITEM)
        self.mailbox.env = self.by_session  # the move to done/ is a session's commit, as a take's is
        env = dict(self.by_session, GIT_INDEX_FILE=os.path.join(self.mailbox.path, "done.index"))
        tip, old = self.mailbox.tip(), "mail/%s/%s.md" % (addr, mid)
        self.git_env(env, "read-tree", tip)
        blob = self.git_env(env, "rev-parse", "%s:%s" % (tip, old))
        self.git_env(env, "update-index", "--add", "--cacheinfo", "100644,%s,done/%s/%s.md" % (blob, addr, mid))
        self.git_env(env, "update-index", "--index-info", text="0 %s\t%s\n" % ("0" * len(blob), old))  # mode 0 drops the path
        tree = self.git_env(env, "write-tree")
        new = self.git_env(env, "commit-tree", tree, "-m", "take %s" % mid, "-p", tip)
        self.git_env(env, "update-ref", "refs/heads/mail", new, tip)

    def git_env(self, env, *args, text=None):
        done = subprocess.run(["git", *args], cwd=self.mailbox.path, env=env, input=text, capture_output=True, text=True,
                              timeout=60)
        self.assertEqual(done.returncode, 0, "setup: git %s: %s" % (" ".join(args), done.stderr))
        return done.stdout.strip()

    def check(self, pick="a", bot=SHIPPED, url=PAGE_URL, **env):
        """One `--mail` run, with no --page-url when `url` is None. The extras file names the fixture's store as the record branch, as after cutover, and is
        removed again, because capture refuses the record branch."""
        extras = self.lay_extras()
        try:
            return subprocess.run([sys.executable, "-c", RUN_PATCHED, CMD, bot, "--mail", "--root", self.clone,
                                   *(["--page-url", url] if url else []), "--item", MAIL_ITEM, "--pick", pick],
                                  cwd=self.base, env=dict(self.env, PYTHONDONTWRITEBYTECODE="1", **env),
                                  capture_output=True, text=True, timeout=60)
        finally:
            if extras:
                os.remove(extras)

    def lay_extras(self):
        """Write the checkout's extras file for one run; its path."""
        extras = os.path.join(self.clone, EXTRAS)
        write_text(extras, json.dumps({"kinds": {}, "artifacts": registry(), "record-branch": SW.STORE}))
        return extras

    def assertMailCounted(self, r, line=None):
        said = "exit %d, stdout %r, stderr %r" % (r.returncode, r.stdout, r.stderr)
        self.assertEqual(r.returncode, 0, "a clear mail answer is not counted: " + said)
        self.assertIn(line or mail_verdict(), r.stdout, "the counted line differs from the answer: " + said)

    def assertRefused(self, r, *words, codes=(1,)):
        """A refusal with one of `codes`, whose line holds one of `words`."""
        said = "exit %d, stdout %r, stderr %r" % (r.returncode, r.stdout, r.stderr)
        self.assertIn(r.returncode, codes, "not refused with the expected exit: " + said)
        head = {1: "not counted: ", 2: "unknown: ", 3: "held: "}[r.returncode]
        self.assertTrue(r.stdout.startswith(head), "no %r verdict line: %s" % (head, said))
        self.assertNotIn("counted item=", r.stdout, "a refusal printed a counted line: " + said)
        self.assertNotIn("Traceback", r.stderr, "the checker crashed: " + said)
        self.assertTrue(any(word in r.stdout.lower() for word in words), "the reason names none of %r: %s" % (words, said))


class MailMode(MailBase):
    """`--mail` in a repo whose registry holds the waiting page."""

    def test_mail_answer_taken_back_after_capture_not_counted(self):
        self.captured_not_taken("ans-1", saved())
        self.mailbox.drop(SW.PAGE_ADDR, "ans-1")
        self.assertRefused(self.check(), "done")

    def test_mail_answer_captured_and_taken_counted_with_no_line_after_it(self):
        self.captured("ans-1", saved())
        r = self.check()
        self.assertMailCounted(r)
        self.assertEqual(r.stdout.splitlines(), [mail_verdict()], "a counted mail answer prints more than its line")

    def test_mail_check_needs_no_page_url_and_still_judges_one_it_is_given(self):
        self.captured("ans-1", saved())
        self.assertMailCounted(self.check(url=None))  # the command the Relayed Grant entry quotes names none
        self.assertRefused(self.check(url="https://claude.ai/artifact/AnotherPageOfNobody123"), "page url")
        fetched = subprocess.run([sys.executable, CMD, "--root", self.clone, "--item", MAIL_ITEM, "--fetched", self.base],
                                 capture_output=True, text=True, timeout=60)
        self.assertEqual((fetched.returncode, fetched.stdout), (2, ""), "only --mail may leave out --page-url")
        self.assertIn("the check needs --page-url", fetched.stderr)

    def test_mail_answer_counts_only_while_the_page_mark_holds_hosted(self):
        self.captured("ans-1", saved())
        for mark, counts in (({}, False), ({"hosted": True}, True), ({"hosted": False}, True), ({"hosted": "yes"}, False)):
            with self.subTest(mark=mark):
                self.remark(**mark)
                r = self.check()
                if counts:  # false is the way back: mail he sent before it still counts
                    self.assertMailCounted(r)
                else:
                    self.assertRefused(r, "hosted")

    def test_mail_answer_with_no_done_file_not_counted(self):
        self.captured_not_taken("ans-1", saved())
        self.assertRefused(self.check(), "done")

    def test_mail_answer_put_back_by_an_undo_mail_not_counted(self):
        self.captured("ans-1", saved())
        self.captured("ans-2", saved("b", SECOND_AT))
        self.assertMailCounted(self.check(pick="b"), mail_verdict("b", SECOND_AT))  # control: the newest answer mail
        undo = {"coll": "answers", "id": MAIL_ITEM, "of": SECOND_AT, "prior": saved(), "at": SECOND_AT}
        self.assertTaken(self.take(self.mail("undo-1", "undo", undo)), "undo-1")
        self.assertEqual(self.doc("answers/" + MAIL_ITEM), saved(), "setup: the undo did not put the first answer back")
        r = self.check()
        self.assertRefused(r, "undo", codes=(1, 3))
        self.assertIn("words", r.stdout, "the refusal does not say that he confirms in words")

    def test_mail_answer_last_written_by_a_commit_that_names_no_mail_not_counted(self):
        self.captured("ans-1", saved())
        self.assertMailCounted(self.check())  # control: the capture's commit wrote it last
        self.git(self.seeder, "pull", "-q", "--ff-only", "origin", SW.STORE)
        for choice in ("b", "a"):  # the second write puts back the text that mail ans-1 holds
            self.elsewhere("answers/" + MAIL_ITEM, saved(choice), "write waiting")
            self.git(self.seeder, "push", "-q", "origin", SW.STORE)
        self.assertRefused(self.check(), "names no one mail")

    def test_mail_answer_with_an_open_mail_naming_the_item_not_counted(self):
        self.captured("ans-1", saved())
        other = MAIL_ITEM + "1"  # holds the item's id as a prefix
        self.mail("other-ans", "answer", dict(saved(), item=other), re=other)
        self.mail("other-undo", "undo", {"coll": "answers", "id": other, "of": FIRST_AT, "prior": None, "at": FIRST_AT})
        self.assertMailCounted(self.check())  # control: open mail names another item only
        # Mail to a role of the repo sits in a folder under the page address and is no page mail.
        self.mail("to-triage", "answer", dict(saved(), item=MAIL_ITEM), re=MAIL_ITEM, addr=SW.PAGE_ADDR + "/triage")
        self.assertMailCounted(self.check())
        undo = {"coll": "answers", "id": MAIL_ITEM, "of": FIRST_AT, "prior": None, "at": SECOND_AT}
        for mid, kind, body, re_id in (("open-ans", "answer", saved("b", SECOND_AT), MAIL_ITEM),
                                       ("open-undo", "undo", undo, "-")):
            with self.subTest(kind):
                self.mail(mid, kind, body, re=re_id)
                self.assertRefused(self.check(), "open")
                self.mailbox.drop(SW.PAGE_ADDR, mid)

    def traced(self, name):
        """The argv of each git process of one counted check, after one untraced check has filled the mail cache."""
        self.assertMailCounted(self.check())
        log = os.path.join(self.base, name)
        self.assertMailCounted(self.check(GIT_TRACE2_EVENT=log))
        with open(log, encoding="utf-8") as handle:
            events = [json.loads(line) for line in handle]
        return [event["argv"] for event in events if event.get("event") == "start"]

    def test_mail_check_fetches_the_mailbox_before_the_record_branch(self):
        self.captured("ans-1", saved())
        fetches = [any("refs/heads/mail" in word for word in argv) for argv in self.traced("trace") if "fetch" in argv]
        self.assertIn(True, fetches, "the check did not fetch the mailbox")
        self.assertIn(False, fetches, "the check did not fetch the record branch")
        self.assertTrue(fetches[0], "the record branch was fetched before the mailbox")

    def test_mail_check_starts_no_git_process_per_open_mail(self):
        self.captured("ans-1", saved())
        few = len(self.traced("trace-none"))
        for n in range(20):
            self.mail("open-%02d" % n, "answer", dict(saved(), item="item-0002"), re="item-0002")
        self.assertEqual(len(self.traced("trace-many")), few, "20 open mails changed the number of git processes")

    def test_mail_header_from_or_kind_wrong_not_counted(self):
        for name, fields, word in (("from", {"sender": "cloud/session_x"}, "page/"), ("kind", {"kind": "inform"}, "kind")):
            with self.subTest(name):
                self.hand_taken("mail-" + name, **fields)
                self.assertRefused(self.check(), word)
        self.hand_taken("mail-good")
        self.assertMailCounted(self.check())  # control: the same hand-built state with the page's header

    def test_mail_added_by_a_session_identity_not_counted(self):
        self.hand_taken("mail-bot")
        self.assertMailCounted(self.check())  # control: the bot is the author, GitHub the committer
        others = (("a person", "Pat Person", "GitHub"), ("claude", "Claude", "Claude"),
                  ("another app", "github-actions[bot]", "GitHub"), ("no suffix", BOT[:-len("[bot]")], "GitHub"),
                  ("committer only", "Pat Person", BOT))
        for n, (name, author, committer) in enumerate(others):
            with self.subTest(name):
                self.hand_taken("mail-other-%d" % n,
                                by=dict(self.by_session, GIT_AUTHOR_NAME=author, GIT_COMMITTER_NAME=committer))
                self.assertRefused(self.check(), "bot")

    def test_mail_answer_unknown_while_the_bot_name_is_unset(self):
        self.captured("ans-1", saved())
        self.assertRefused(self.check(bot=UNSET), "bot", codes=(2,))
        self.assertMailCounted(self.check())  # control: the same state with the shipped name

    def test_mail_read_that_fails_is_unknown_though_an_earlier_run_holds_a_copy(self):
        self.captured("ans-1", saved())
        self.assertMailCounted(self.check())  # fills the mail cache and the record branch's tracking ref
        missing = os.path.join(self.base, "no-such-repo.git")
        with self.subTest("mailbox"):
            self.assertRefused(self.check(MAILBOX_REPO=missing), "mail", codes=(2,))
        with self.subTest("record branch"):
            self.git(self.clone, "remote", "set-url", "origin", os.path.join(self.base, "gone", "acme", "widgets.git")
                     .replace(os.sep, "/"))
            self.assertRefused(self.check(), "fetch", SW.STORE, "record", codes=(2,))

    def test_mail_at_another_repos_address_not_counted(self):
        self.hand_taken("ans-1", addr="repo/acme-gadgets")
        self.assertRefused(self.check(), "done", "address")

    def test_mail_body_that_differs_from_the_stored_answer_not_counted(self):
        self.hand_taken("ans-1", mail_body={"choice": "b", "label": "B: Option B"})
        self.assertRefused(self.check(), "body")

    def test_mail_answer_is_judged_by_the_answer_rules(self):
        self.captured("ans-1", saved())
        self.assertRefused(self.check(pick="b"), "pick")


class HostedNoEntryMail(MailBase):
    """`--mail` in a repo set up through the hosted page: no extras file, so no registry entry, a swlshiv origin and the
    default record branch, whose page mark holds `hosted: true`."""

    owner = "swlshiv"
    addr = "repo/swlshiv-widgets"
    URL = Hosted.ORIGIN + "/?addr=repo/swlshiv-widgets"

    def lay_extras(self):
        """No extras file. The record branch is brought level with the store capture wrote, which stands in for it."""
        self.git(self.bare, "update-ref", "refs/heads/" + SW.LIVE, "refs/heads/" + SW.STORE)
        return None

    def test_mail_answer_counted_with_no_registry_entry(self):
        self.captured("ans-1", saved())
        self.assertMailCounted(self.check(url=None))

    def test_mail_page_url_counted_only_at_the_repos_hosted_address(self):
        self.captured("ans-1", saved())
        self.assertMailCounted(self.check(url=self.URL))
        for url in (Hosted.ORIGIN + "/?addr=repo/swlshiv-gadgets", PAGE_URL):
            with self.subTest(url=url):
                self.assertRefused(self.check(url=url), "page url")

    def test_mail_not_taken_is_refused_with_no_registry_entry(self):
        self.captured_not_taken("ans-1", saved())
        self.assertRefused(self.check(url=None), "done")

    def test_open_mail_naming_the_item_is_refused_with_no_registry_entry(self):
        self.captured("ans-1", saved())
        self.mail("open-ans", "answer", saved("b", SECOND_AT), re=MAIL_ITEM)
        self.assertRefused(self.check(url=None), "open mail")

    def test_commit_naming_no_mail_is_refused_with_no_registry_entry(self):
        self.captured("ans-1", saved())
        self.git(self.seeder, "pull", "-q", "--ff-only", "origin", SW.STORE)
        for choice in ("b", "a"):
            self.elsewhere("answers/" + MAIL_ITEM, saved(choice), "write waiting")
            self.git(self.seeder, "push", "-q", "origin", SW.STORE)
        self.assertRefused(self.check(url=None), "names no one mail")

    def test_mark_with_no_hosted_true_or_false_stays_refused_with_no_registry_entry(self):
        """Control: with no entry and no boolean `hosted` in the mark, nothing says where the page is."""
        self.captured("ans-1", saved())
        for mark in ({}, {"hosted": "yes"}):
            with self.subTest(mark=mark):
                self.remark(**mark)
                self.assertRefused(self.check(url=None), "hosted", "waiting-page", codes=(1, 2))


if __name__ == "__main__":
    unittest.main()
