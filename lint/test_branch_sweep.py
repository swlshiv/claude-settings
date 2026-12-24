#!/usr/bin/env python3
"""The branch sweep (decision cloud-branch-delete): what it lists, what it keeps, what it deletes.

Each case drives a bare origin and a full clone of it, real step leases (hooks/lease.py), and a fake gh that serves the REST answers. A kept
branch's tip is on main unless the case says otherwise, so only the rule under test keeps it, and a merged sibling shows that the sweep ran.

The contract the sweep (actions/branch-sweep/sweep.py) provides:
    python3 actions/branch-sweep/sweep.py --repo DIR [--default NAME]
    env SWEEP_DELETE   deletes only when it is exactly `true`; anything else, or unset, lists only
    env SWEEP_NOW      the clock, `YYYY-MM-DDTHH:MM:SSZ`; unset means the real time
    env GITHUB_REPOSITORY  owner/name of the repo the REST reads ask about
It reads REST with `gh api`: open pull requests, and repos/{r}/activity, both paginated, one call each. It reads .github/stamp.json
(merge.keepBranches) and the record branch (lint/layout.py record_branch) from DIR, and live step leases from DIR's origin.
It prints `delete <name>` for each branch it would delete, and `count <kind> <N>` for `delete` and for each kept kind with N above 0.
The kinds are the KIND names in the cases below. A read that fails prints a line that says `unknown` and no `delete` line. A branch whose
tip moved after the read is kept, and a line names it and says `moved`.

Run: python3 lint/test_branch_sweep.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import _test_git  # noqa: E402  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(ROOT, "testing"))
import tracked_tree  # noqa: E402  fixture teardown removes the tree (testing/tracked_tree.py)
sys.path.insert(0, os.path.join(ROOT, "merge"))
import merge  # noqa: E402  the merge tool, the home of the merge lock's branch name

SWEEP = os.path.join(ROOT, "actions", "branch-sweep", "sweep.py")
ACTION = os.path.join(ROOT, "actions", "branch-sweep", "action.yml")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "branch-sweep.yml")
LEASE = os.path.join(ROOT, "hooks", "lease.py")
NOW = "2030-01-02T12:00:00Z"
RECENT = "2030-01-01T13:00:00Z"  # 23 hours before NOW
OLD = "2030-01-01T11:00:00Z"  # 25 hours before NOW
REPO = "owner/repo"
RUN_FOLDER = _test_temp.run_folder()
REAL_GIT = shutil.which("git")

_base = {k: v for k, v in os.environ.items() if not k.startswith(("GH_", "GITHUB_", "GIT_", "SWEEP_"))}
ENV = _test_git.apply(dict(_base, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
                           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t"))

# Serves the two REST reads from a JSON file of pages. One page without --paginate or page=N, as gh does.
FAKE_GH = r'''#!%(python)s
import json, os, subprocess, sys, urllib.parse
args = sys.argv[1:]
open(os.environ["FAKE_GH_LOG"], "a").write(json.dumps(args) + "\n")
jq, paginate, slurp, path, skip = None, False, False, None, False
for i, a in enumerate(args):
    if skip:
        skip = False
    elif a in ("--jq", "-q"):
        jq, skip = args[i + 1], True
    elif a == "--paginate":
        paginate = True
    elif a == "--slurp":
        slurp = True
    elif a in ("-H", "--header", "--cache"):
        skip = True
    elif a.startswith("-"):
        sys.exit("fake gh: unhandled flag " + a)
    elif a != "api":
        path = a
url = urllib.parse.urlsplit((path or "").lstrip("/"))
query = dict(urllib.parse.parse_qsl(url.query))
kind = {"repos/%(repo)s/pulls": "pulls", "repos/%(repo)s/activity": "activity"}.get(url.path)
if args[:1] != ["api"] or kind is None:
    sys.exit("fake gh: unhandled call: " + " ".join(args))
if os.environ.get("FAKE_GH_FAIL") == kind:
    sys.exit("gh: Server Error (HTTP 502)")
pages = json.load(open(os.environ["FAKE_GH_DATA"]))[kind] or [[]]
if "page" in query:
    n = int(query["page"])
    pages = pages[n - 1:n] or [[]]
elif not paginate:
    pages = pages[:1]
if kind == "activity":
    def wanted(item):
        return (query.get("activity_type") in (None, item["activity_type"])
                and query.get("ref") in (None, item["ref"], item["ref"][len("refs/heads/"):])
                and not ("time_period" in query and item["timestamp"] < "%(recent)s"))
    pages = [[item for item in page if wanted(item)] for page in pages]
if jq:
    for page in pages:
        done = subprocess.run(["jq", "-r", jq], input=json.dumps(page), text=True)
        if done.returncode:
            sys.exit(done.returncode)
elif slurp:
    print(json.dumps(pages))
else:
    print(json.dumps([item for page in pages for item in page]))
'''

# Runs the sweep as its file does, but the delete push of feature/stuck raises as a process that cannot start does.
UNSTARTED = r'''import sys
sys.path.insert(0, %r)
import sweep
real = sweep.run


def run(args, stdin=None):
    if "push" in args and ":refs/heads/feature/stuck" in args:
        raise OSError("no process could be started")
    return real(args, stdin)


sweep.run = run
sys.exit(sweep.main(sys.argv[1:]))
''' % os.path.dirname(SWEEP)

# Logs each git call. FAKE_GIT_HANG names a branch whose delete push prints nothing and never ends. FAKE_GIT_FAIL fails an ls-remote of the lease refs. FAKE_GIT_MOVE (bare, branch, sha) moves that branch in the
# bare origin just before the first push that names it, as a lane pushing between the sweep's read and its delete would.
FAKE_GIT = r'''#!%(python)s
import json, os, subprocess, sys, time
args = sys.argv[1:]
open(os.environ["FAKE_GIT_LOG"], "a").write(json.dumps(args) + "\n")
if os.environ.get("FAKE_GIT_FAIL") == "leases" and "ls-remote" in args and any("lease/" in a for a in args):
    print("fatal: unable to access the remote", file=sys.stderr)
    sys.exit(128)
hang = os.environ.get("FAKE_GIT_HANG")
if hang and "push" in args and ":refs/heads/" + hang in args:
    time.sleep(600)
move = os.environ.get("FAKE_GIT_MOVE")
if move and "push" in args:
    bare, name, sha = json.loads(move)
    if any(a.endswith(":refs/heads/" + name) or a.endswith(":" + name) or a == name for a in args):
        subprocess.run(["%(git)s", "-C", bare, "update-ref", "refs/heads/" + name, sha], check=True)
os.execv("%(git)s", ["git"] + args)
'''


def pushed(name, when=OLD, kind="push"):
    return {"ref": "refs/heads/" + name, "timestamp": when, "activity_type": kind}


def pull(head, base="main"):
    return {"head": {"ref": head, "repo": {"full_name": REPO}}, "base": {"ref": base, "repo": {"full_name": REPO}}}


class Fixture:
    """A bare origin with main at m2 (parent m1), a clone of it, and the fake gh and git on PATH."""

    def __init__(self, test, default="main", stamp=None, extras=None):
        self.root = tempfile.mkdtemp(prefix="bsweep-", dir=RUN_FOLDER)
        test.addCleanup(tracked_tree.rm_tree, self.root)
        self.bare, self.clone, self.bin = (os.path.join(self.root, n) for n in ("origin.git", "clone", "bin"))
        self.default = default
        os.makedirs(self.bin)
        self.git(self.root, "init", "-q", "--bare", "-b", default, self.bare)
        self.git(self.root, "clone", "-q", self.bare, self.clone)
        self.git(self.clone, "checkout", "-q", "-b", default)
        config = {"defaultBranch": default, "kinds": [],
                  "merge": {"method": "merge", "requiredChecks": "protection", "keepBranches": ["pages", "keep/me"]}}
        self.write(".github/stamp.json", json.dumps(config) if stamp is None else stamp)
        self.write(".claude/layout-extras.json", json.dumps({"record-branch": "records", "kinds": {}}) if extras is None else extras)
        self.git(self.clone, "add", "-A")
        self.git(self.clone, "commit", "-q", "-m", "main 1")
        self.m1 = self.git(self.clone, "rev-parse", "HEAD")
        self.m2 = self.commit("main 2", self.m1)
        self.git(self.clone, "reset", "-q", "--soft", self.m2)
        self.git(self.clone, "push", "-q", "origin", default)
        for name, text in (("gh", FAKE_GH), ("git", FAKE_GIT)):
            path = os.path.join(self.bin, name)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text % {"python": sys.executable, "git": REAL_GIT, "repo": REPO, "recent": RECENT})
            os.chmod(path, 0o755)

    def git(self, cwd, *args):
        done = subprocess.run([REAL_GIT, "-C", cwd, *args], capture_output=True, text=True, env=ENV)
        if done.returncode:
            raise RuntimeError("git %s failed: %s" % (" ".join(args), done.stderr.strip()))
        return done.stdout.strip()

    def write(self, rel, text):
        path = os.path.join(self.clone, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def commit(self, message, parent, date=None):
        env = dict(ENV, GIT_COMMITTER_DATE=date) if date else ENV
        tree = self.git(self.clone, "rev-parse", parent + "^{tree}")
        done = subprocess.run([REAL_GIT, "-C", self.clone, "commit-tree", tree, "-p", parent, "-m", message],
                              capture_output=True, text=True, env=env, check=True)
        return done.stdout.strip()

    def branch(self, name, sha=None):
        """Put branch `name` on origin at `sha` (m1, a commit on main, when not given)."""
        self.git(self.clone, "push", "-q", "origin", "%s:refs/heads/%s" % (sha or self.m1, name))

    def lease(self, verb, slug):
        done = subprocess.run([sys.executable, LEASE, *verb.split(), "step-" + slug, "--holder", "lane-1", "--repo-dir", self.clone],
                              capture_output=True, text=True, env=ENV)
        if done.returncode:
            raise RuntimeError("lease %s step-%s failed: %s" % (verb, slug, (done.stdout + done.stderr).strip()))

    def shallow(self):
        """Replace the clone with what a checkout without `fetch-depth: 0` holds: the default branch's tip alone."""
        tracked_tree.rm_tree(self.clone)
        self.git(self.root, "clone", "-q", "--depth", "1", "file://" + self.bare, self.clone)

    def refs(self):
        """{branch: sha} on origin."""
        out = self.git(self.bare, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/")
        return dict(line[len("refs/heads/"):].split(" ") for line in out.splitlines())

    def sweep(self, delete=True, pulls=(), activity=(), env=(), program=(SWEEP,)):
        """Run the sweep. `pulls` and `activity` are lists of pages. Returns the run, with .deletes and .counts read from stdout."""
        data = os.path.join(self.root, "rest.json")
        with open(data, "w", encoding="utf-8") as f:
            json.dump({"pulls": list(pulls), "activity": list(activity)}, f)
        run_env = dict(ENV, PATH=self.bin + os.pathsep + ENV["PATH"], GITHUB_REPOSITORY=REPO, GH_TOKEN="x", SWEEP_NOW=NOW,
                       FAKE_GH_DATA=data, FAKE_GH_LOG=os.path.join(self.root, "gh.log"),
                       FAKE_GIT_LOG=os.path.join(self.root, "git.log"))
        if delete:
            run_env["SWEEP_DELETE"] = "true"
        run_env.update(env)
        self.git(self.clone, "fetch", "-q", "--prune", "origin")
        done = subprocess.run([sys.executable, *program, "--repo", self.clone, "--default", self.default],
                              capture_output=True, text=True, env=run_env)
        rows = [line.split() for line in done.stdout.splitlines()]
        done.deletes = sorted(row[1] for row in rows if len(row) > 1 and row[0] == "delete")
        done.counts = {row[1]: int(row[2]) for row in rows if len(row) == 3 and row[0] == "count"}
        return done

    def calls(self, log):
        path = os.path.join(self.root, log)
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f]


@unittest.skipIf(os.name == "nt", "the sweep runs on an ubuntu runner; the fake gh and git are shebang scripts")
class Sweep(unittest.TestCase):
    def check(self, fx, kept, gone, **rest):
        """With deletes on: `gone` are listed and leave origin, every name of `kept` ({name: kind}) is not listed and stays at its sha."""
        before = fx.refs()
        for name in list(kept) + gone:
            self.assertIn(name, before, "the fixture did not put %s on origin" % name)
        done = fx.sweep(**rest)
        said = done.stdout + done.stderr
        for name in gone:
            self.assertIn(name, done.deletes, "%s is not in the delete list:\n%s" % (name, said))
        for name in kept:
            self.assertNotIn(name, done.deletes, "%s is in the delete list:\n%s" % (name, said))
        after = fx.refs()
        for name in gone:
            self.assertNotIn(name, after, "%s is still on origin:\n%s" % (name, said))
        for name in kept:
            self.assertEqual(after.get(name), before[name], "%s did not stay at its sha:\n%s" % (name, said))
        self.assertEqual(done.counts.get("delete"), len(gone), "wrong delete count:\n" + said)
        for kind in set(kept.values()):
            self.assertEqual(done.counts.get(kind), list(kept.values()).count(kind), "wrong %s count:\n%s" % (kind, said))
        return done

    def test_merged_branch_is_deleted_and_the_default_stays(self):
        fx = Fixture(self)
        fx.branch("feature/merged")
        self.check(fx, {"main": "default"}, ["feature/merged"])

    def test_tip_on_an_archive_branch_only_is_deleted_and_the_archive_stays(self):
        fx = Fixture(self)
        work = fx.commit("unmerged work", fx.m1)
        fx.branch("feature/archived", work)
        fx.branch("archive/old", work)
        self.check(fx, {"archive/old": "archive"}, ["feature/archived"])

    def test_unmerged_branch_is_kept(self):
        fx = Fixture(self)
        fx.branch("feature/wip", fx.commit("forked from an older main", fx.m1))
        fx.branch("feature/merged")
        self.check(fx, {"feature/wip": "unmerged"}, ["feature/merged"])

    def test_main_is_kept_when_another_branch_is_the_default(self):
        fx = Fixture(self, default="trunk")
        fx.branch("main")
        fx.branch("feature/merged")
        self.check(fx, {"trunk": "default", "main": "main"}, ["feature/merged"])

    def test_stable_is_kept(self):
        fx = Fixture(self)
        fx.branch("stable")
        fx.branch("feature/merged")
        self.check(fx, {"stable": "stable"}, ["feature/merged"])

    def test_record_branch_of_the_layout_is_kept(self):
        fx = Fixture(self)
        fx.branch("records")
        fx.branch("roadmap")  # not this repo's record branch
        self.check(fx, {"records": "record"}, ["roadmap"])

    def test_record_branch_is_roadmap_when_the_repo_names_none(self):
        fx = Fixture(self, extras='{"kinds": {}}')
        fx.branch("roadmap")
        fx.branch("records")
        self.check(fx, {"roadmap": "record"}, ["records"])

    def test_keep_branches_of_the_config_are_kept(self):
        fx = Fixture(self)
        for name in ("pages", "keep/me", "keep/me-not"):
            fx.branch(name)
        self.check(fx, {"pages": "keep-list", "keep/me": "keep-list"}, ["keep/me-not"])

    def test_lease_refs_are_kept(self):
        fx = Fixture(self)
        fx.branch("lease/coordinator")
        fx.branch("leased-not")
        self.check(fx, {"lease/coordinator": "lease-ref"}, ["leased-not"])

    def test_merge_queue_branches_are_kept(self):
        fx = Fixture(self)
        fx.branch("gh-readonly-queue/main/pr-1-abc")
        fx.branch("feature/merged")
        self.check(fx, {"gh-readonly-queue/main/pr-1-abc": "queue"}, ["feature/merged"])

    def test_merge_lock_branches_are_kept(self):
        fx = Fixture(self)
        # the name comes from the merge tool: the sweep holds a copy of its prefix
        lock = merge.lock_ref("main").removeprefix("refs/heads/")
        fx.branch(lock)
        fx.branch("feature/merged")
        self.check(fx, {lock: "merge-lock"}, ["feature/merged"])

    def test_open_pull_request_head_is_kept_from_page_two(self):
        fx = Fixture(self)
        fx.branch("feature/pr-head")
        fx.branch("feature/merged")
        fx.branch("feature/other")
        self.check(fx, {"feature/pr-head": "pr-head", "feature/other": "pr-head"}, ["feature/merged"],
                   pulls=[[pull("feature/other")], [pull("feature/pr-head")]])

    def test_open_pull_request_base_is_kept(self):
        fx = Fixture(self)
        fx.branch("feature/stack-base")
        fx.branch("feature/merged")
        fx.branch("feature/top", fx.commit("stacked", fx.m1))
        self.check(fx, {"feature/stack-base": "pr-base"}, ["feature/merged"],
                   pulls=[[pull("feature/top", base="feature/stack-base")]])

    def test_branches_of_a_live_step_lease_are_kept_and_of_a_released_one_deleted(self):
        fx = Fixture(self)
        for name in ("held", "lane/held", "done", "lane/done"):
            fx.branch(name)
        fx.lease("take", "held")
        fx.lease("take", "done")
        fx.lease("give back", "done")
        self.check(fx, {"held": "step-lease", "lane/held": "step-lease"}, ["done", "lane/done"])

    def test_branch_pushed_in_the_last_24_hours_is_kept(self):
        fx = Fixture(self)
        dated = fx.commit("committed an hour ago", fx.m2, date="2030-01-02T11:00:00Z")
        fx.git(fx.clone, "push", "-q", "origin", dated + ":refs/heads/main")
        fx.branch("old-commit-new-push")
        fx.branch("new-archive")
        fx.branch("new-commit-old-push", dated)
        self.check(fx, {"old-commit-new-push": "recent-push", "new-archive": "recent-push"}, ["new-commit-old-push"],
                   activity=[[pushed("new-commit-old-push")],
                             [pushed("old-commit-new-push", RECENT), pushed("new-archive", RECENT, "branch_creation")]])

    def test_unsafe_names_are_kept(self):
        fx = Fixture(self)
        unsafe = ["-x", "a+b", "feat#1"]
        for name in unsafe:
            fx.git(fx.bare, "update-ref", "refs/heads/" + name, fx.m1)
        fx.branch("feat-1.2_x/y")
        self.check(fx, dict.fromkeys(unsafe, "unsafe-name"), ["feat-1.2_x/y"])

    def test_list_mode_sends_no_delete(self):
        for value in ({}, {"SWEEP_DELETE": "false"}, {"SWEEP_DELETE": ""}):
            with self.subTest(env=value):
                fx = Fixture(self)
                fx.branch("feature/merged")
                before = fx.refs()
                done = fx.sweep(delete=False, env=value)
                self.assertEqual(done.deletes, ["feature/merged"], done.stdout + done.stderr)
                self.assertEqual(done.counts.get("delete"), 1, done.stdout + done.stderr)
                self.assertEqual(fx.refs(), before, "a list run changed origin")
                self.assertEqual([c for c in fx.calls("git.log") if "push" in c], [], "a list run started a git push")

    def test_moved_tip_is_kept(self):
        fx = Fixture(self)
        fx.branch("feature/moving")
        fx.branch("feature/still")
        # m2 is on main too, so only a delete that names the sha it read can keep the branch
        done = fx.sweep(env={"FAKE_GIT_MOVE": json.dumps([fx.bare, "feature/moving", fx.m2])})
        said = done.stdout + done.stderr
        self.assertEqual(fx.refs().get("feature/moving"), fx.m2, "the moved branch did not stay:\n" + said)
        self.assertNotIn("feature/still", fx.refs(), "a moved tip stopped the other delete:\n" + said)
        self.assertTrue(any("moved" in line and "feature/moving" in line for line in said.splitlines()),
                        "no line says that feature/moving moved:\n" + said)

    def test_delete_push_that_hangs_or_does_not_start_keeps_that_branch_only(self):
        for label, how in (("hangs", {"env": {"FAKE_GIT_HANG": "feature/stuck", "VERDICT_HANG_SECONDS": "5"}}),
                           ("does not start", {"program": ("-c", UNSTARTED)})):
            with self.subTest(push=label):
                fx = Fixture(self)
                fx.branch("feature/stuck")
                fx.branch("feature/zlast")  # deleted after the stuck one
                done = fx.sweep(**how)
                said = done.stdout + done.stderr
                self.assertEqual(done.returncode, 0, "the run did not end green:\n" + said)
                self.assertIn("::warning::could not delete feature/stuck", said, "no warning names the branch:\n" + said)
                self.assertIn("feature/stuck", fx.refs(), "the branch did not stay:\n" + said)
                self.assertNotIn("feature/zlast", fx.refs(), "the failed push stopped the next delete:\n" + said)

    def unknown(self, fx, env):
        """A run whose read fails deletes nothing and says unknown; the same fixture with good reads does delete."""
        fx.branch("feature/merged")
        before = fx.refs()
        done = fx.sweep(env=env)
        said = done.stdout + done.stderr
        self.assertEqual(fx.refs(), before, "a failed read still changed origin:\n" + said)
        self.assertEqual(done.deletes, [], "a failed read still listed a delete:\n" + said)
        self.assertIn("unknown", said.lower(), "the run does not say unknown:\n" + said)
        self.assertNotIn("Traceback", said, "the run crashed:\n" + said)

    def test_failed_read_deletes_nothing(self):
        for label, env in (("pull requests", {"FAKE_GH_FAIL": "pulls"}), ("activity", {"FAKE_GH_FAIL": "activity"}),
                           ("leases", {"FAKE_GIT_FAIL": "leases"})):
            with self.subTest(read=label):
                fx = Fixture(self)
                self.unknown(fx, env)
                self.assertNotIn("feature/merged", (fx.sweep(), fx.refs())[1], "control: good reads deleted nothing")

    def test_unreadable_config_deletes_nothing(self):
        for label, files in (("stamp.json", {"stamp": "{not json"}), ("record branch", {"extras": '{"record-branch": "a..b", "kinds": {}}'})):
            with self.subTest(read=label):
                self.unknown(Fixture(self, **files), {})

    def test_checkout_without_full_history_says_unknown_and_lists_nothing(self):
        fx = Fixture(self)
        fx.branch("feature/merged")
        full = fx.sweep(delete=False)
        self.assertEqual(full.deletes, ["feature/merged"], "control: a full clone lists it:\n" + full.stdout + full.stderr)
        fx.shallow()
        before = fx.refs()
        done = fx.sweep()
        said = done.stdout + done.stderr
        self.assertIn("unknown", said.lower(), "the run does not say unknown:\n" + said)
        self.assertIn("fetch-depth: 0", said, "the run does not name the fix:\n" + said)
        self.assertEqual((done.deletes, done.counts), ([], {}), "the run still lists:\n" + said)
        self.assertEqual(fx.refs(), before, "the run changed origin:\n" + said)
        self.assertEqual(done.returncode, 0, "the run did not end green:\n" + said)

    def test_repo_with_only_the_default_deletes_nothing(self):
        fx = Fixture(self)
        done = fx.sweep()
        self.assertEqual((done.deletes, done.counts.get("delete"), done.counts.get("default")), ([], 0, 1), done.stdout + done.stderr)

    def test_many_branches_cost_two_rest_calls(self):
        fx = Fixture(self)
        names = ["feature/merged-%03d" % i for i in range(120)]
        fx.git(fx.clone, "push", "-q", "origin", *["%s:refs/heads/%s" % (fx.m1, name) for name in names])
        self.check(fx, {}, names, activity=[[pushed(name) for name in names[:100]], [pushed(name) for name in names[100:]]])
        self.assertEqual(len(fx.calls("gh.log")), 2, "gh calls must not grow with the branches: %r" % fx.calls("gh.log"))


class Callers(unittest.TestCase):
    def read(self, path):
        self.assertTrue(os.path.isfile(path), "missing: " + os.path.relpath(path, ROOT))
        with open(path, encoding="utf-8") as f:
            return [line.split(" #")[0].rstrip() for line in f if not line.lstrip().startswith("#")]

    def test_action_deletes_only_on_request(self):
        lines = self.read(ACTION)
        at = lines.index("  delete:") if "  delete:" in lines else -1
        self.assertGreaterEqual(at, 0, "action.yml has no `delete` input")
        block = []
        for line in lines[at + 1:]:
            if not line.startswith("    "):
                break
            block.append(line.strip().replace("'", "").replace('"', ""))
        self.assertIn("default: false", block, "the `delete` input is not off by default")
        self.assertIn("SWEEP_DELETE: ${{ inputs.delete }}", [line.strip() for line in lines],
                      "action.yml does not hand the input to the sweep")

    def test_workflow_calls_the_action_and_lists_only(self):
        text = "\n".join(self.read(WORKFLOW))
        for want in ("push:", "branches: [main]", "workflow_dispatch:", "fetch-depth: 0", "uses: ./actions/branch-sweep"):
            self.assertIn(want, text)
        self.assertNotIn("delete:", text, "this caller turns deletes on or sets the input")
        self.assertNotIn("SWEEP_DELETE", text, "this caller sets the sweep's switch itself")


if __name__ == "__main__":
    unittest.main()
