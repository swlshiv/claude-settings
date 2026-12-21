#!/usr/bin/env python3
"""The dry combine train (roadmap step combine-train-tool): fold the queued batches behind the frozen ones, in dry rounds, and print per-batch numbers.

  python3 merge/combine_train.py --queue FILE --root DIR [--lint] [--from-rest]
  python3 merge/combine_train.py --queue FILE --root DIR --build --name NAME
  python3 merge/combine_train.py --root DIR --build --name NAME
  python3 merge/combine_train.py --root DIR --build --name NAME --own N [N ...]

Standalone, but for one lazy import: merge.py's combine_hint, which queue_hint of merge/merge_queue.py calls, imports `batch_verdict` and `read_measures` when it prints a hint, so the verdict that
decides a backlog has one home here. A hint is no merge verdict. It never runs `git push`, `gh pr ready`, `gh pr merge` or creates a pull request.
Its writes are git objects (`git merge-tree`, `git commit-tree`) in the checkout DIR and one temporary worktree per batch, removed at the end.
--build also writes one local branch ref, and the fetches it needs (below).

--build (roadmap step combine-train-build; the front PR stays alone). No count of members gates the build: whoever asks for --build gets one, and the hints alone
  are gated by the minutes verdict (batch_verdict, below; decision session-tiers, item 2):
  with --queue, the queued batches' members are the ready backlog. With no --queue, the members are merge.reviewed_read's rows whose act is `lane lint` (a head with no proof yet; a `batch` row holds a lint PASS or a green rollup and merges alone, stamp first-proof), in
  number order, each at the head its row reads. A row whose pull's base ref is not main drops first (the base filter); the lowest-numbered member left is
  the front PR (session reading, 11:41 CST Nov 20), which merges alone and is never a member. A reviewed draft with a lint PASS on its current head is a member too, unless an open integration PR carries it
  (merge.ready_batch_numbers). A row of any other act stays out. With or without --queue, a member that is not free (not_free) is no member: it prints `not a member #N`, it is no
  `Dropped:` line (no clash put it out, so it must not feed the clash rate), and a failed read of read_holds prints unknown, builds nothing and exits 2. With or without --queue, a member whose queued head has a failed job, or whose runs cannot be read
  (named unknown), leaves by name before the count is judged again (owner word, 15:14 CST Nov 25: drop a failing member; merge.Host.batch_member_runs, which reads no run under stamp requiredChecks none and skips a job merge.ignoreChecks names).
  With fewer than two members left (none, or one after the runs' leavers) the run prints `merge alone`, builds nothing and exits 3 (2 when a read was unknown). Otherwise it builds the local branch merge.integration_branch(NAME) from the newest origin/main (one fetch): one no-ff merge commit per kept member,
  in queue order, so the first-parent chain is the build order and each second parent is a member head. A member's live head is read at
  refs/pull/N/head on origin (one `git ls-remote`); one that is not the queued head leaves by name. A member that clashes with the batch so far leaves by
  name with its paths. No conflict is fixed by hand. A merge is made with merge.merge_tree and `git commit-tree`, the way the dry fold makes one, so
  the checkout DIR keeps its branch and its files. The run prints merge.freeze_lines, the integration PR's body (ruling own-811-c-marker-line): a `Lane:` line for each built member and a `Dropped:` line
  for each left-out one, so read_measures can read the clash rate from the PR. The runner
  pushes the branch and opens the draft PR, so the build pushes nothing. A branch of that name that exists is never replaced.

--own N... (with --build, no --queue): only the listed pull requests, each of which this session opened (its body holds own_session.own_session_link), reviewed on a main base
  (merge.ready_batch_numbers, or a queued one, which not_free judges against the window). One that lacks the link, or a session with no id, refuses the whole run. A member main's ci-scope.sh
  turns every job flag on for (scope_all_on) is named and stays out. A cloud session does not build where main has a merge queue. The verdict line is a warning only. The front-PR rule is not
  applied: the session named the list. Cost more: read_measures' reads in place of read_holds, one temporary tree of main, one git diff and one script run per member.

The verdict (batch_verdict): a backlog folds when k lane lints, one at a time, cost more minutes than one lint of the batch head plus the clash rate times one rebuild,
k being the free members that hold no proof. Under a merge_queue rule it also goes alone when the batch would not beat the queue's wait, or would add a queue run (queue_wait). A member is free (not_free) when no open integration PR carries
it and, under a merge_queue rule, it is not in the queue, or it is no queued batch and sits past the window (max_entries_to_build, counted over every session's entries). A load at or over the load brake's CPU limit (the `load-per-cpu-darwin` row of `hooks/limits.json`) goes alone (a local lane lint and the ready checks wait under that load: decision machine-load-brake, who reads the CPU), and so does any unknown
input (a queue or an open pull list that cannot be read included, which frees no member), named in the reason (a clash rate of 0 needs no rebuild time: its term is 0). read_measures reads the inputs on demand, with no log, file or timer: the machine load (merge.mutate_load_per_cpu), the clash rate and the rebuild time from the
closed integration PRs (one pull-list read, then the checks run of each of the three newest rebuilt ones; with the open pull list (read_holds) at most five host reads), the queue (the base's rules, then under a merge_queue rule one GraphQL read), and the lint time from LINT_SECONDS, a floor: the reason says "at least".

The queue file's schema is this tool's own: skills/project-ops/scripts/check_runner_state.py, which the runner-queue step names as its home, is not in
the repo, so there is no reader to reuse. The shape is
                   {"prs": [{"number": N, "head": SHA}, ...] in priority order,
                   "batches": [{"name": B, "state": "in-ci" | "next-in-line" | "queued", "members": [N, ...]}, ...]}.
Every batch name and every rule below is a reading of the decision text in docs/decisions/session-tiers.md ("Rolling combine train"), which
is not built as a rule. The header line names the readings:
  (a) an in-ci or next-in-line batch is frozen: it prints as it is, and no fold touches it. The queued batches behind them fold into one batch.
  (b) a fold pairs adjacent tips, 8 to 4 to 2 to 1. A pair whose merge conflicts leaves its later side by name with its conflicting paths; a later side
      that holds several members retries them one by one, so only the clashing member leaves.
  (c) dry rounds ignore a move of main (the newest main joins at the final build, which is not this tool's).
  (d) the fast checks run once per round, on the round's leading tip, and once for a batch that needs no round. A later round's tips hold the
      earlier ones, so the last round checks the whole batch. Their home is merge.readyChecks in .github/stamp.json on origin/main, run through
      one `bin/ci-job JOB --step NAME ... --base origin/main` per job (merge.ready_job_groups, merge.ci_job_run). The tool re-implements none of them.
  (e) with --lint, one `bin/ci-job checks --lint` run on each folded batch's final tree.
  (f) before any pairing, each queued member is merge-tested against origin/main in DIR. A member that clashes with main leaves by name with its
      paths and `(clash with main)`. A merge with main is no pair tried, and a main clash is not in the clash rate's numerator.

The clash rate is the members a pair clash left out, over the pairs tried (a group merge and each retry of its members are each a pair).
A number the tool did not measure prints `unknown` or `n/a (reason)`, never 0 and never a guess.
Exit: 0 ok, 1 a member left out or a check failed, 2 something unknown or a run that could not start (a git that is not on PATH included), 3 --build merges alone (fewer than two members).
Cost: per fold, one `git merge-tree` start per member (against main) and per pair tried and one `git commit-tree` start per merge; per round, one ci-job run per job of the checks when they have a home;
with --lint, one more ci-job run per batch. --build adds two fetches (origin/main, then refs/pull/N/head of the members), one `git ls-remote`, and the gh reads of merge.reviewed_read when it has no --queue; with or without --queue it adds the reads of read_holds and one more fetch of main (load_config in Host.batch_member_runs; fetch_main fetches it again, which this tool leaves as two) and,
per member of a folded batch, the two gh calls of Host.checks (check runs, statuses; one more `actions/runs` read when the rows link several runs), none under requiredChecks none. One temporary worktree per batch. Nothing is logged or left running.
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  the git wrapper (merge.merge_tree) and the one ci-job run (merge.ci_job_run); merge.CI_JOB is its tool path
import own_session  # noqa: E402  the one reader of a body's session line (hooks/own_session.py), which --own judges by
import _nowindow  # noqa: E402  the one home of a child start with no console window (hooks/_nowindow.py); merge.py puts hooks/ on sys.path

BASE = "origin/main"
SCOPE_SCRIPT = ".github/scripts/ci-scope.sh"  # main's one home of which checks read which paths; --own leaves out a PR it turns every one on for
STATES = ("in-ci", "next-in-line", "queued")
FROZEN = ("in-ci", "next-in-line")
NO_HOME = "unknown (fast-checks-before-ready not landed)"
LOAD_PLATFORM = "darwin"  # the row of the one CPU limit (hooks/limits.json load-per-cpu-darwin) that this tool judges by on every host: only the Mac has a row, and the tool judged load on any host before the row existed
LINT_SECONDS = 550.0  # a floor, not a measure: one lane lint idle, measured once on one PR head (the usage text of merge.py lane_lint). A lint under load or on a wide change takes longer, and (k-1) * lint only grows with lint, so a low reading can miss a fold but never make a false one. No run records a lint's time, so this stays the reading until one does
REBUILT_READ = 3  # the newest rebuilt integration PRs whose checks run is timed
CHECKS_RUN = "checks"  # the workflow run a batch head's rebuild waits on (.github/workflows/checks.yml)
MEASURES = (("lint_seconds", "lint seconds"), ("clash_rate", "clash rate"), ("rebuild_seconds", "rebuild seconds"), ("load", "load"))
BatchVerdict = collections.namedtuple("BatchVerdict", "fold reason")
BATCH_NAME = re.compile(r"[a-z0-9-]{1,32}")  # the batch name merge.parse_freeze reads
HEADER = ("combine-train: dry run, no push, no gh pr ready or merge. Readings used: (a) in-ci and next-in-line batches are frozen and the queued "
          "batches behind them fold into one; (b) a clashing member leaves by name; (c) dry rounds ignore a move of main; "
          "(d) the fast checks run once per round on its leading tip; (e) --lint runs once on a folded batch's final tree; "
          "(f) each member is merge-tested against origin/main first, and a clash with main leaves by name. Queue schema: the tool's own.")


class QueueError(Exception):
    pass


class ReadError(Exception):
    """merge.reviewed_read could not give the members of --build with no --queue."""


def git(root, *args):
    """-> (exit code, stdout, stderr) of one git call in `root`. The identity and signing are pinned so `commit-tree` needs no user config."""
    cmd = ["git", "-C", root, "-c", "user.name=combine-train", "-c", "user.email=combine-train@invalid", "-c", "commit.gpgsign=false", *args]
    r = _nowindow.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")  # an OSError (no git on PATH) goes to main
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def read_queue(path):
    """-> (heads {number: sha}, batches [(name, state, [members])]). A queue that cannot be read or has the wrong shape raises QueueError, naming the file."""
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as e:
        raise QueueError(f"the queue file {path} cannot be read: {e}")
    try:
        heads = {int(p["number"]): str(p["head"]) for p in doc["prs"]}
        batches = []
        for b in doc["batches"]:
            if b["state"] not in STATES:
                raise QueueError(f"the queue file {path}: batch {b['name']} has the state {b['state']!r}, not one of {', '.join(STATES)}")
            batches.append((str(b["name"]), b["state"], [int(m) for m in b["members"]]))
    except (KeyError, TypeError, ValueError) as e:
        raise QueueError(f"the queue file {path} has the wrong shape ({type(e).__name__}: {e}); it needs prs [number, head] and batches [name, state, members]")
    seen = {}
    for name, _state, members in batches:
        for m in members:
            if m in seen:
                raise QueueError(f"the queue file {path}: PR #{m} is a member of batch {seen[m]} and batch {name}")
            seen[m] = name
    return heads, batches


def ready_steps(root):
    """-> (steps, why). steps: merge.readyChecks of .github/stamp.json on origin/main, or None with `why` (the unknown line to print)."""
    code, out, err = git(root, "show", f"{BASE}:.github/stamp.json")
    if code:
        return None, f"unknown (.github/stamp.json on {BASE} cannot be read: {err or out})"
    try:
        steps = json.loads(out).get("merge", {}).get("readyChecks")
    except (ValueError, AttributeError) as e:
        return None, f"unknown (.github/stamp.json on {BASE} is not readable JSON: {e})"
    if not steps:
        return None, NO_HOME
    return list(steps), None


def minutes(seconds):
    m = seconds / 60.0
    return "<0.01" if 0 < m < 0.005 else f"{m:.2f}"


def tag(members):
    return " ".join(f"#{n}" for n in members)


ABSENT = object()  # measures has no "queue" key: the base has no merge_queue rule


def unread(measures):
    """-> why the free members cannot be told (a read of read_holds failed, so its value is None), or None. An absent value is no failed read."""
    queue = measures.get("queue", ABSENT)
    if queue is None:
        return "the merge queue cannot be read, so which PRs sit past its window is unknown"
    if measures.get("carried", ABSENT) is None or (queue is not ABSENT and queue.get("batches", ABSENT) is None):
        return "the open pull requests cannot be read, so which PRs an open batch holds is unknown"
    return None


def not_free(number, measures):
    """-> why PR `number` can join no batch, or None when it is free. The one home: batch_verdict, build and merge.combine_hint read it, after unread.
    A lane an open integration PR carries is never picked for another batch. A queued batch is never refolded, at any position. Any other queued PR is free only past
    the window (position 1 is the front, every session's entries counted): inside it, the queue is already building it."""
    carrier = (measures.get("carried") or {}).get(number)
    if carrier:
        return f"the open integration PR #{carrier} carries it"
    queue = measures.get("queue")
    if not queue or number not in queue["order"]:
        return None
    if number in (queue.get("batches") or ()):
        return "it is a batch in the merge queue"
    position = queue["order"].index(number) + 1
    if position <= queue["window"]:
        return f"it sits at position {position} of the merge queue, inside the {queue['window']} that build at once"
    return None


def queue_wait(free, measures):
    """-> None when the base has no merge queue, else {"beats": True | False | None, "text": one clause}: the queue's wait and queue runs of the `free` members alone and as one batch
    (decision session-tiers, the batch test of 19:56 CST Dec 16, 2026: a batch must beat the queue's wait and must not add runs).
    One run time T is the rebuild median, a stand-in: no queue run is timed. With a clash rate of 0 there is no T, and it cancels out of the comparison, so it is counted in run
    times; with a clash rate above 0 and no T, or an unread clash rate, this returns None.
    The queue builds `window` entries at once. Alone, n members behind A other entries (those ahead of the last queued member when every member is queued, else all E) end after ceil((A + n) / window) run times and cost n queue runs. As a batch they
    take one draft run, then ceil((E + 1) / window) run times in the queue, plus the clash rate times one rebuild; 2 runs and the clash rate times one rebuild.
    `beats` is False when the batch ends no sooner or costs more runs. It measures run counts and a queue model; it does not measure the wait of a member in the queue today."""
    queue = measures.get("queue")
    clash, rebuild = measures.get("clash_rate"), measures.get("rebuild_seconds")
    if not queue or not queue.get("window") or not free or clash is None or (rebuild is None and clash):  # an unmeasured input decides nothing
        return None
    n = len(free)
    numbers = {m["number"] for m in free}
    order = queue["order"]
    ahead = len(set(order) - numbers)
    queued = [order.index(x) for x in numbers if x in order]
    ahead_alone = max(queued) + 1 - n if len(queued) == n else ahead  # entries behind the last member do not delay the members alone
    unit = 1.0 if rebuild is None else rebuild
    window = queue["window"]
    alone = -(-(ahead_alone + n) // window)
    batch = 1 + -(-(ahead + 1) // window) + clash
    runs = 2 + clash
    beats = batch < alone and runs <= n
    wait = (lambda x: f"{x:.1f} run times") if rebuild is None else (lambda x: f"about {minutes(x * unit)} min")
    note = "no queue run is timed" if rebuild is None else "one run time is the rebuild median, a stand-in: no queue run is timed"
    return {"beats": beats, "text": f"in the queue, {n} alone end in {wait(alone)} with {n} queue runs; as a batch {wait(batch)} with {runs:.1f} runs ({note})"}


def batch_verdict(members, measures):
    """-> BatchVerdict(fold, reason): fold when k lane lints, one at a time, cost more seconds than one lint of the batch head plus the clash rate times one
    rebuild (k * lint > lint + clash_rate * rebuild; lint is a floor, so each time in the reason reads "at least"), with k the free members (not_free) that hold no proof (a head with a proof merges alone: stamp first-proof). `members` are
    {"number": N, "proof": bool}; `measures` is read_measures' dict. Any input that is None (a failed read of read_holds included, unread), and a load at or over the CPU limit (guard_load_brake.cpu_limit), go alone, and the reason says which.
    A function of its inputs and of the CPU limit in force: it reads the CPU limit's row and the brake mode file (state/brake-mode.json), nothing else. The reason carries no PR number, so a hint line that holds it names only the members."""
    unknown = [label for key, label in MEASURES if measures.get(key) is None and not (key == "rebuild_seconds" and measures.get("clash_rate") == 0)]  # clash 0 times any rebuild is 0: a clean history needs no rebuild time
    if unknown:
        return BatchVerdict(False, f"unmeasured {', '.join(unknown)}, so no minutes verdict is made")  # not the word `unknown`: a hint line with it and `clash` reads as an unknown clash read
    import guard_load_brake  # the one home of the CPU limit and of this caller's word for an over CPU; hooks/ is on sys.path through merge.py
    if guard_load_brake.judge_cpu(measures["load"], "combine", LOAD_PLATFORM)["action"] == "merge alone":
        return BatchVerdict(False, f"the load is {measures['load']:.1f} per CPU, at or over the limit of {guard_load_brake.cpu_limit(LOAD_PLATFORM):.1f}, so the batch goes alone, and a lint waits for the load to fall, then starts")
    why = unread(measures)
    if why:
        return BatchVerdict(False, f"{why}, and the batch goes alone")
    free = [m for m in members if not not_free(m["number"], measures)]
    queue = measures.get("queue")
    k = sum(1 for m in free if not m.get("proof"))
    rebuild = measures["rebuild_seconds"] or 0.0  # None only when the clash rate is 0 (unknown above), so the term is 0
    one_by_one = k * measures["lint_seconds"]
    batched = measures["lint_seconds"] + measures["clash_rate"] * rebuild
    waited = queue_wait(free, measures)
    return BatchVerdict(one_by_one > batched and not (waited and waited["beats"] is False),
                        f"{k} lane lints one at a time take at least {minutes(one_by_one)} min; one batch lint and the expected rebuild take at least {minutes(batched)} min "
                        f"(lint time is a floor: {minutes(measures['lint_seconds'])} min idle; clash rate {measures['clash_rate']:.2f}, rebuild {minutes(rebuild)} min)"
                        + (f"; the queue builds {queue['window']} at once" if queue else "")
                        + (f"; {waited['text']}" + (", so the batch goes alone" if waited["beats"] is False else "") if waited else "")
                        + (f"; {len(members) - len(free)} of the {len(members)} members sit in an open batch or inside the queue's window, so they are not counted" if len(free) < len(members) else ""))


def integration_counts(pull):
    """-> (members, dropped, marked): the members (a lane listed as both Lane and Dropped counts once) and the dropped members of the freeze block of the closed PR `pull`, and
    whether the block holds a `Dropped:` line (`Dropped: none` too), read through merge.parse_freeze, the one home of the grammar; None when it is no integration PR (no
    block, a body parse_freeze cannot read, or a head ref that is not merge.integration_branch of the block's name)."""
    try:
        block = merge.parse_freeze(pull.get("body") or "")
    except Exception:  # merge.Stop on an unreadable block: the PR is read as a lane PR, as merge.is_integration_pr does
        return None
    if not block or pull["head"]["ref"] != merge.integration_branch(block["name"]):
        return None
    return len(set(block["lanes"]) | set(block["dropped"])), len(set(block["dropped"])), block["marked"]


def host_json(result):
    """The parsed body of one host.api read. The host answers (exit code, text); a scripted host may answer the parsed body itself."""
    if isinstance(result, tuple):
        code, out = result[0], result[1]
        if code:
            raise ValueError(str(out)[:200])
        return json.loads(out)
    return result


def run_seconds(runs):
    """-> the seconds the newest completed, green CHECKS_RUN of `runs` took, or None when there is none."""
    done = [r for r in runs if r.get("name") == CHECKS_RUN and r.get("status") == "completed" and r.get("conclusion") == "success"
            and r.get("run_started_at") and r.get("updated_at")]
    if not done:
        return None
    last = max(done, key=lambda r: r["updated_at"])

    def when(text):
        return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")
    return (when(last["updated_at"]) - when(last["run_started_at"])).total_seconds()


def read_measures(host):
    """-> {"lint_seconds", "clash_rate", "rebuild_seconds", "load"}, each a number or None (unknown). Read on demand, nothing kept. Host reads: one list of
    closed pulls (the newest page), then one run list for each of the REBUILT_READ newest integration PRs that were rebuilt (a `Dropped:` line in the
    block), and read_holds' one open pull list, so at most five. clash_rate is the dropped members over all members of the integration PRs on that page; rebuild_seconds is the median
    time of their checks runs. Without an integration PR both are None, and a failed read leaves what it feeds None: never a guess, never 0.
    The keys of read_holds ("carried", "queue": not MEASURES, they hold no minutes) come with them."""
    values = {"lint_seconds": LINT_SECONDS, "clash_rate": None, "rebuild_seconds": None, "load": merge.mutate_load_per_cpu()}
    try:
        pulls = host_json(host.api("pulls?state=closed", fields={"sort": "updated", "direction": "desc", "per_page": 100}))
        found = sorted(((p["number"], p, integration_counts(p)) for p in pulls), key=lambda row: -row[0])
        found = [row for row in found if row[2]]
        found = [row for row in found if row[2][2]]  # a block with no `Dropped:` line is old data: its drops are unread, so it counts for nothing
        members = sum(count for _n, _p, (count, _dropped, _marked) in found)
        if members:
            values["clash_rate"] = sum(dropped for _n, _p, (_count, dropped, _marked) in found) / members
        times = []
        for _n, p, _counts in [row for row in found if row[2][1]][:REBUILT_READ]:
            seconds = run_seconds(host.pages(f"actions/runs?head_sha={p['head']['sha']}", "workflow_runs"))
            if seconds is not None:
                times.append(seconds)
        if times:
            values["rebuild_seconds"] = statistics.median(times)
    except Exception:  # a failed read is unknown, never a verdict: merge.py's Stop is no name this tool may reach
        values["clash_rate"] = values["rebuild_seconds"] = None
    values.update(read_holds(host))
    return values


def read_holds(host):
    """-> the two inputs that say which PRs are free (not_free), read on demand:
    "carried": {lane PR: the open integration PR that carries it} (merge.integration_carriers), absent on a host with no open_pulls, None when the read failed.
    "queue": absent when the base has no merge_queue rule (a host with no queue_rule reads as none), None when Host.queue_rule or Host.queue_order fails, else
    {"window": max_entries_to_build, "order": the whole queue's PR numbers in position order, "batches": the queued PRs that are open integration PRs, or None
    when the open read failed}.
    Reads: the base's rules (kept for the run), under a merge_queue rule one GraphQL read, and one open pull list (Host.open_pulls), none when the caller holds
    that list already and set it as host.open_in_hand (merge.combine_hint)."""
    values = {}
    try:
        rule = getattr(host, "queue_rule", lambda: None)()
        if rule is not None:
            window = rule["parameters"]["max_entries_to_build"]
            if not isinstance(window, int) or isinstance(window, bool) or window < 1:
                raise ValueError("no window")
            values["queue"] = {"window": window, "order": list(host.queue_order())}
    except Exception:  # merge.Stop included: an unread queue is None, which unread reads as unknown, never as no queue
        values["queue"] = None
    try:
        pulls = getattr(host, "open_in_hand", None)
        if pulls is None:
            if not hasattr(host, "open_pulls"):
                return values
            pulls = host.open_pulls()
        values["carried"] = merge.integration_carriers(pulls)
        if values.get("queue"):
            batches = {d["number"] for d in pulls if merge.is_integration_pr({"branch": (d.get("head") or {}).get("ref"), "body": d.get("body") or ""})}
            values["queue"]["batches"] = [n for n in values["queue"]["order"] if n in batches]
    except Exception:  # merge.Stop included: unknown, never "no open batch"
        values["carried"] = None
        if values.get("queue"):
            values["queue"]["batches"] = None
    return values


class Tip:
    """One side of a pair: a commit and the members it holds, in order."""

    def __init__(self, commit, members):
        self.commit, self.members = commit, members


class Fold:
    """The dry fold of one batch: its tips, what left, the merge counts, and its round and check lines."""

    def __init__(self, root, heads, members, clock):
        self.root, self.heads, self.clock = root, heads, clock
        self.tips = [Tip(heads[m], [m]) for m in members]
        self.left = []        # (member, "clash" | "unknown", detail)
        self.tried = 0        # pairs tried: every merge of two tips, never a merge with main
        self.clashed = 0      # members a pair clash left out
        self.rounds = 0
        self.seconds = 0.0
        self.lines = []       # round and check lines, in order
        self.unknown = False
        self.failed = False

    def merge_pair(self, a, b_members, b_commit):
        """Merge tip `a` with `b_commit` (holding `b_members`). -> the new Tip, or None with the members left out recorded."""
        state, tree, files = merge.merge_tree(self.root, a.commit, b_commit)
        if state == "unknown":
            return None, state, files
        self.tried += 1
        if state == "conflict":
            return None, state, files
        code, out, err = git(self.root, "commit-tree", tree, "-p", a.commit, "-p", b_commit, "-m", f"dry fold of {tag(a.members + b_members)}")
        if code:
            return None, "unknown", [f"git commit-tree failed: {err or out}"]
        return Tip(out, a.members + b_members), state, []

    def leave(self, members, state, files, against, pair=True):
        """Record `members` as left out. `against` is the text after "clash with"; `pair` is false for a clash with main, which the clash rate leaves out."""
        for m in members:
            if state == "conflict":
                self.clashed += pair
                self.left.append((m, "clash", f"{', '.join(files) or '(no file name read)'} (clash with {against})"))
            else:
                self.left.append((m, "unknown", f"{' '.join(files)}"))
                self.unknown = True

    def pair(self, a, b):
        """Fold tip `b` onto tip `a`. -> the tip that continues. A later side that holds several members and clashes retries its members one by one."""
        tip, state, files = self.merge_pair(a, b.members, b.commit)
        if tip:
            return tip
        if state == "conflict" and len(b.members) > 1:
            for m in b.members:
                tip, st, fl = self.merge_pair(a, [m], self.heads[m])
                if tip:
                    a = tip
                else:
                    self.leave([m], st, fl, tag(a.members))
            return a
        self.leave(b.members, state, files, tag(a.members))
        return a

    def test_main(self):
        """Reading (f): merge-test each member's head against BASE, and drop the member that clashes (or cannot be tested) before any pairing."""
        kept = []
        for tip in self.tips:
            state, _tree, files = merge.merge_tree(self.root, BASE, tip.commit)
            if state == "clean":
                kept.append(tip)
            else:
                self.leave(tip.members, state, files, "main", pair=False)
        self.tips = kept

    def round(self, check):
        """One round: pair adjacent tips, carry an odd one over, then run `check(tip, label)` on the leading tip."""
        start = self.clock()
        before = self.tried, self.clashed
        slot = len(self.lines)
        self.lines.append("")  # the round's own line goes before its check lines, once its minutes are known
        out = []
        for i in range(0, len(self.tips) - 1, 2):
            out.append(self.pair(self.tips[i], self.tips[i + 1]))
        if len(self.tips) % 2:
            out.append(self.tips[-1])
        self.tips = out
        self.rounds += 1
        check(self.tips[0], f"round {self.rounds}")
        took = self.clock() - start
        self.seconds += took
        self.lines[slot] = f"round {self.rounds}: {self.tried - before[0]} pairs tried, {self.clashed - before[1]} clashed, {minutes(took)} minutes"


class Checks:
    """The fast checks of one batch, run in one temporary worktree that moves to each tip."""

    def __init__(self, root, steps, why, fold):
        self.root, self.steps, self.why, self.fold = root, steps, why, fold
        self.wt = None
        self.stopped = False  # after an unknown, no further ci-job run for this batch

    def at(self, commit):
        """-> the worktree path with `commit` checked out, or None with the failure recorded as unknown."""
        if self.wt is None:
            path = tempfile.mkdtemp(prefix="combine-train-")
            code, out, err = git(self.root, "worktree", "add", "-q", "--detach", path, commit)
            if code:
                shutil.rmtree(path, ignore_errors=True)
                self.fold.unknown = True
                self.fold.lines.append(f"unknown: no temporary worktree for {commit[:9]}: {err or out}")
                return None
            self.wt = path
            return path
        code, out, err = git(self.wt, "checkout", "-q", "--detach", commit)
        if code:
            self.fold.unknown = True
            self.fold.lines.append(f"unknown: the temporary worktree could not move to {commit[:9]}: {err or out}")
            return None
        return self.wt

    def close(self):
        if self.wt:
            git(self.root, "worktree", "remove", "--force", self.wt)
            shutil.rmtree(self.wt, ignore_errors=True)
            git(self.root, "worktree", "prune")
            self.wt = None

    def run(self, tip, label):
        """Run the fast checks on `tip`, one ci-job run per job (merge.ready_job_groups), and add one line for them to the fold's lines (printed after the round lines)."""
        f = self.fold
        if self.steps is None:
            if not self.stopped:
                f.lines.append(f"{label}: fast checks {self.why}")
                self.stopped = True
                f.unknown = True
            return
        if self.stopped:
            return
        wt = self.at(tip.commit)
        if wt is None:
            self.stopped = True
            return
        states, lines, log = [], [], []
        for job, group in merge.ready_job_groups(self.steps).items():
            args = [job, "--pinned", *[a for _, bare in group for a in ("--step", bare)], "--base", BASE]
            job_state, job_lines, job_log, _ = merge.ci_job_run(wt, *args)
            states.append(job_state)
            lines += job_lines
            log += job_log
        state = "fail" if "fail" in states else "unknown" if "unknown" in states else "pass"
        where = f"{label}, leading tip {tag(tip.members)}"
        if state == "pass":
            f.lines.append(f"{where}: fast checks ok" + (f" (skipped: {', '.join(lines)})" if lines else ""))
        elif state == "fail":
            f.failed = True
            f.lines.append(f"{where}: fast checks FAIL")
            f.lines.extend("  " + l for l in lines + log)
        else:
            f.unknown = True
            self.stopped = True
            f.lines.append(f"{where}: fast checks unknown, no further run for this batch")
            f.lines.extend("  " + l for l in lines + log)

    def lint(self, tip):
        """One `ci-job checks --lint` on the final tree. -> the lint minutes line value."""
        f = self.fold
        wt = self.at(tip.commit)
        if wt is None:
            return "unknown (no worktree)"
        start = f.clock()
        state, lines, log, _ = merge.ci_job_run(wt, "checks", "--lint", "--base", BASE)
        took = f.clock() - start
        if state == "pass":
            return minutes(took)
        if state == "fail":
            f.failed = True
            f.lines.append("lint FAIL")
        else:
            f.unknown = True
            f.lines.append("lint unknown")
        f.lines.extend("  " + l for l in lines + log)
        return f"{minutes(took)} (lint FAIL)" if state == "fail" else "unknown"


def fold_batch(name, members, heads, steps, why, lint, clock, root):
    """Fold one queued batch. -> (the printed block as lines, left out count, failed, unknown)."""
    fold = Fold(root, heads, members, clock)
    checks = Checks(root, steps, why, fold)
    lint_value = "n/a (not run)"
    try:
        fold.test_main()
        if len(fold.tips) == 1:
            checks.run(fold.tips[0], "no round")
        while len(fold.tips) > 1:
            fold.round(checks.run)
        if lint and fold.tips:
            lint_value = checks.lint(fold.tips[0])
    finally:
        checks.close()
    kept = tag(fold.tips[0].members) if fold.tips else "(none)"
    lines = [f"batch {name} (queued, folded): {kept}"]
    lines.extend(fold.lines)
    for m, kind, detail in fold.left:
        lines.append(f"left out #{m}: {detail}" if kind == "clash" else f"left out #{m}: unknown ({detail})")
    lines.append(f"members in: {len(members)}")
    lines.append(f"members left out: {len(fold.left)}")
    lines.append(f"clash rate: {fold.clashed}/{fold.tried}" if fold.tried else "clash rate: n/a (no pair tried)")
    lines.append(f"dry rounds: {fold.rounds}")
    lines.append(f"dry-round minutes: {minutes(fold.seconds)}" if fold.rounds else "dry-round minutes: n/a (no round run)")
    lines.append(f"lint minutes: {lint_value}")
    lines.append("CI minutes: n/a (dry run)")
    return lines, len(fold.left), fold.failed, fold.unknown


def plain_block(name, state, members, why):
    """The block of a batch that is not folded (`why`: "frozen", or "empty" for a queued batch with no member), with its numbers named as not measured."""
    return [f"batch {name} ({state}, {why}): {tag(members)}",
            f"members in: {len(members)}", "members left out: 0", f"clash rate: n/a ({why}, no fold)",
            f"dry rounds: n/a ({why})", f"dry-round minutes: n/a ({why})", "lint minutes: n/a (not run)", "CI minutes: n/a (dry run)"]


def main(argv, clock=None):
    clock = clock or time.monotonic
    p = argparse.ArgumentParser(prog="combine_train.py", description="The dry combine train: fold the queued batches behind the frozen ones.")
    p.add_argument("--queue", help="the queue JSON file")
    p.add_argument("--root", required=True, help="a checkout of the repo that holds the PR heads")
    p.add_argument("--lint", action="store_true", help="run `ci-job checks --lint` once on each folded batch's final tree")
    p.add_argument("--from-rest", action="store_true", help="read the queue from GitHub (not built)")
    p.add_argument("--build", action="store_true", help="build the local integration branch from the queued members, or with no --queue from the reviewed `lane lint` rows on main (the heads with no proof yet), push nothing")
    p.add_argument("--name", help="the batch name of --build: the branch is merge.integration_branch(NAME)")
    p.add_argument("--own", nargs="+", type=int, metavar="N", help="with --build: batch only these pull requests, which this session opened (their bodies hold this session's link)")
    args = p.parse_args(argv)
    if args.own and not args.build or args.own and args.queue:
        print("unknown: --own goes with --build and no --queue; it reads this session's own reviewed pull requests")
        return 2
    if args.from_rest:
        print("unknown (not built): --from-rest; give --queue FILE")
        return 2
    if not args.queue and not args.build:
        print("unknown: no queue given; give --queue FILE")
        return 2
    if args.build and args.lint:
        print("unknown: --build runs no lint; drop --lint")
        return 2
    if args.build and not (args.name and BATCH_NAME.fullmatch(args.name)):
        print("unknown: --build needs --name NAME, 1 to 32 characters of a-z, 0-9 and -")
        return 2
    own = None
    try:
        if args.own:
            members, heads, own = own_rows(args.root, args.own)
        elif args.queue:
            heads, batches = read_queue(args.queue)
            members = [m for _n, st, ms in batches if st == "queued" for m in ms]
        else:
            members, heads = batch_rows(args.root)
    except (QueueError, ReadError) as e:
        print(f"unknown: {e}")
        return 2
    try:
        if args.build:
            return build(args, heads, members, own)
        return run(args, heads, batches, clock)
    except OSError as e:  # a program that cannot start, in practice git missing from PATH
        print(f"unknown: a program cannot start ({e.filename or 'git'}: {e.strerror or e}); the dry fold needs git on PATH")
        return 2


def run(args, heads, batches, clock):
    """The queue is read: print the header, then one block per batch. -> the exit code."""
    print(HEADER)
    queued = [(n, m) for n, st, m in batches if st == "queued"]
    folded = [m for _n, ms in queued for m in ms]
    steps, why = ready_steps(args.root) if folded else (None, None)
    left = failed = unknown = False
    printed_fold = False
    for name, state, members in batches:
        if state in FROZEN:
            print("\n".join(plain_block(name, state, members, "frozen")))
        elif not printed_fold:  # every queued batch folds into the one batch printed at the first queued place
            printed_fold = True
            fname = "+".join(n for n, _m in queued)
            gone = [m for m in folded if m not in heads]
            if gone:
                print(f"batch {fname} (queued, folded): unknown (the queue file's prs hold no head for {tag(gone)})")
                unknown = True
            elif not folded:
                print("\n".join(plain_block(fname, "queued", [], "empty")))
            else:
                lines, out, bad, unk = fold_batch(fname, folded, heads, steps, why, args.lint, clock, args.root)
                print("\n".join(lines))
                left, failed, unknown = left or out > 0, failed or bad, unknown or unk
    return 2 if unknown else 1 if left or failed else 0


def fetch_heads(root, members, heads):
    """One `git fetch` of refs/pull/N/head for every member. -> {member: why} for each member whose head is not in `root` afterwards (all of them on a failed fetch)."""
    if not members:
        return {}
    code, out, err = git(root, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "origin", *[f"refs/pull/{m}/head" for m in members])
    first = (err or out or "no output").splitlines()[0]
    missing = {}
    for m in members:
        if code:
            missing[m] = f"git fetch of refs/pull/{m}/head failed: {first}"
        elif git(root, "cat-file", "-e", f"{heads[m]}^{{commit}}")[0]:
            missing[m] = f"the head {heads[m][:9]} is not in the checkout after the fetch"
    return missing


def fetch_main(root):
    """Fetch the newest BASE. -> (sha, None), or (None, why)."""
    branch = BASE.split("/", 1)[1]
    code, out, err = git(root, "fetch", "--quiet", "--no-tags", "origin", f"+refs/heads/{branch}:refs/remotes/{BASE}")
    if code:
        return None, f"git fetch of {branch} failed: {(err or out or 'no output').splitlines()[0]}"
    code, out, err = git(root, "rev-parse", "--verify", f"{BASE}^{{commit}}")
    return (out, None) if not code else (None, f"{BASE} cannot be read: {err or out}")


def live_heads(root, members):
    """-> ({member: sha of refs/pull/N/head on origin}, why or None). A member with no such ref is absent from the map; a failed read gives why."""
    code, out, err = git(root, "ls-remote", "origin", *[f"refs/pull/{m}/head" for m in members])
    if code:
        return {}, f"git ls-remote of the pull heads failed: {(err or out or 'no output').splitlines()[0]}"
    live = {}
    for line in out.splitlines():
        sha, _, ref = line.partition("\t")
        m = re.fullmatch(r"refs/pull/(\d+)/head", ref)
        if m:
            live[int(m.group(1))] = sha
    return live, None


def batch_rows(root):
    """The members of --build with no --queue. -> ([member numbers in order], {number: head sha}) from merge.reviewed_read's rows that merge.ready_batch_numbers takes (act `lane lint` with no lint yet, or a reviewed draft with a lint PASS on its current head), on a pull whose base ref is main, the
    lowest-numbered one (the front PR) left out. Raises ReadError when the read fails or a `lane lint` row has no pull request behind it."""
    rows = []
    try:
        _lines, pulls, _totals = merge.reviewed_read(merge.Host(cwd=root), None, ledger=rows)
    except Exception as e:  # merge.py's own stops (Stop, NetStop) are not in the tool's allowed merge.py names; any failed read is unknown, never a build
        raise ReadError(f"merge.reviewed_read could not be read ({type(e).__name__}: {' '.join(str(e).split())[:200]}); give --queue FILE")
    heads = {d["number"]: d["head"]["sha"] for d in pulls}
    ready = merge.ready_batch_numbers(rows, pulls)  # a row with no pull stays, so `gone` still names it
    gone = [n for n in ready if n not in heads]
    if gone:
        raise ReadError(f"merge.reviewed_read gave no head for {tag(gone)}")
    return ready[1:], heads


def cloud_session():
    """True in a cloud session (the one test merge.py reads)."""
    return os.environ.get("CLAUDE_CODE_REMOTE") == "true"


def own_rows(root, numbers):
    """The members of --build --own. -> ([the listed numbers, sorted], {number: head sha}, {number: {"act", "base", "ready"}}), "ready" being whether merge.ready_batch_numbers
    takes it. Raises ReadError, naming every cause, when this session has no id, when the read fails, or when a listed PR is no open PR or its body lacks this session's link
    (own_session.own_session_link: take_out_refusal lets a local session with no lease through, so it is not used). One refusal ends the whole run: a batch built from part of
    the list is not the list the session asked for."""
    if not own_session.own_body_id():
        raise ReadError("this session has no session id, so it cannot tell which pull requests it opened; --own builds nothing")
    rows = []
    try:
        _lines, pulls, _totals = merge.reviewed_read(merge.Host(cwd=root), None, ledger=rows)
    except Exception as e:  # any failed read is unknown, never a build (as batch_rows)
        raise ReadError(f"merge.reviewed_read could not be read ({type(e).__name__}: {' '.join(str(e).split())[:200]})")
    by_number = {d["number"]: d for d in pulls}
    refused = []
    for n in sorted(set(numbers)):
        if n not in by_number:
            refused.append(f"#{n} is no open pull request")
        elif not own_session.own_session_link(by_number[n].get("body")):
            refused.append(f"#{n} was not opened by this session: its body has no link to this session")
    if refused:
        raise ReadError("; ".join(refused) + "; --own builds nothing")
    ready = set(merge.ready_batch_numbers(rows, pulls))
    acts = {r["number"]: r["act"] for r in rows}
    state = {n: {"act": acts.get(n), "base": by_number[n]["base"]["ref"], "ready": n in ready} for n in sorted(set(numbers))}
    return sorted(state), {d["number"]: d["head"]["sha"] for d in pulls}, state


def own_refusal(number, state, holds):
    """-> why listed PR `number` is no member of an --own batch, or None. It must be reviewed with no proof yet on a main base (the ready set), or a queued PR (its row reads act
    `batch`, and it sits in the merge queue; not_free then judges its place against the window (decision session-tiers, "free game")."""
    if state["base"] != "main":
        return f"its base is {state['base']}, not main"
    if state["ready"]:
        return None
    queue = holds.get("queue")
    if state["act"] == "batch" and queue and number in queue["order"]:
        return None
    return f"it is not a reviewed pull request that holds no proof yet (its row reads: {state['act'] or 'no row'})"


def scope_all_on(root, base, files_of):
    """-> {member: (True when main's ci-scope.sh turns every job flag on for its files, False when not, None when it cannot be told; why)}. The script is main's copy
    (`git show`), run in a detached tree of main with each member's paths as SCOPE_FILES (no change to bin/ci-job); every flag named by its JOBS line must read true.
    A PR cannot rewrite its own classifier. Cost: one git show, one worktree add and remove, one script run per member."""
    code, script, err = git(root, "show", f"{base}:{SCOPE_SCRIPT}")
    jobs = re.search(r'^JOBS="([^"]*)"', script or "", re.M)
    if code or not jobs:
        why = f"{base}'s {SCOPE_SCRIPT} cannot be read" + ("" if code else " (it has no JOBS line)")
        return {m: (None, why) for m in files_of}
    names = jobs.group(1).split()
    out = {}
    tmp = tempfile.mkdtemp(prefix="combine-scope-")
    wt = os.path.join(tmp, "main")
    try:
        copy = os.path.join(tmp, "ci-scope.sh")
        with open(copy, "w", encoding="utf-8", newline="\n") as f:
            f.write(script + "\n")
        added = git(root, "worktree", "add", "--detach", wt, base)
        if added[0]:
            return {m: (None, f"a tree of {base} could not be made: {(added[2] or added[1]).splitlines()[0][:120]}") for m in files_of}
        for m, files in files_of.items():
            flags_file = os.path.join(tmp, f"flags-{m}")
            env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "SCOPE_")) and k not in ("EVENT", "BASE_SHA", "HEAD_REF", "GREEN_HEAD", "PR_HEAD", "DRAFT")}
            env.update(EVENT="pull_request", BASE_SHA=git(root, "rev-parse", base)[1], HEAD_REF="", GITHUB_OUTPUT=flags_file, SCOPE_FILES="\n".join(files))
            try:
                rc, text, stopped = _nowindow.run_until_hang([_nowindow.resolve_program("bash"), copy], cwd=wt, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT)
                with open(flags_file, encoding="utf-8") as f:
                    flags = dict(line.strip().split("=", 1) for line in f if "=" in line)
            except (OSError, ValueError) as e:
                out[m] = (None, f"{SCOPE_SCRIPT} could not run ({type(e).__name__})")
                continue
            if stopped or rc or any(n not in flags for n in names):
                out[m] = (None, f"{SCOPE_SCRIPT} " + ("hung" if stopped else f"failed (exit {rc})" if rc else "wrote no flag for " + ", ".join(n for n in names if n not in flags)))
            else:
                out[m] = (all(flags[n] == "true" for n in names), "")
    finally:
        git(root, "worktree", "remove", "--force", wt)
        git(root, "worktree", "prune")
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def build(args, heads, members, own=None):
    """--build: see the module docstring. -> the exit code: 0 built with nothing left out; 1 a member left out; 2 unknown; 3 merge alone (fewer than two members)."""
    if len(members) < 2:  # one member is no batch; no count of more triggers one (decision session-tiers, item 2)
        print(f"merge alone: {len(members)} ready members, fewer than two; no integration branch built")
        return 3
    gone = [m for m in members if m not in heads]
    if gone:
        print(f"unknown (the queue file's prs hold no head for {tag(gone)})")
        return 2
    branch = merge.integration_branch(args.name)
    if not git(args.root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")[0]:
        print(f"unknown: the branch {branch} already exists in {args.root}; this run replaces no branch. Pick another --name")
        return 2
    base, why = fetch_main(args.root)
    if why:
        print(f"unknown: {why}")
        return 2
    host = merge.Host(cwd=args.root)
    holds = read_measures(host) if own else read_holds(host)  # the same rule the verdict and the hint judge by; --own reads all the measures once, for its verdict line
    why = unread(holds)
    if why:
        print(f"unknown: {why}, so no integration branch is built")
        return 2
    if own and cloud_session() and holds.get("queue", ABSENT) is not ABSENT:
        print("unknown: a cloud session cannot build where main has a merge queue; run --own from a session on the computer")
        return 2
    held = {m: not_free(m, holds) for m in members}
    for m in members:
        if own and not held[m]:
            held[m] = own_refusal(m, own[m], holds)
    for m in members:
        if held[m]:
            print(f"not a member #{m}: {held[m]}")
    members = [m for m in members if not held[m]]
    if len(members) < 2:
        print(f"merge alone: {len(members)} of the {len(held)} ready members can join a batch, fewer than two; no integration branch built")
        return 3
    members_in = len(members)
    try:  # after the branch check and the fetch of main, so a refused name or a failed fetch reads no run and names itself; a queued build judges its members the same way a list build does
        members, runs_left = merge.Host(cwd=args.root).batch_member_runs(members, heads)
    except Exception as e:  # merge.py's Stop (an unreadable stamp) is not in the tool's allowed merge.py names; any failed read is unknown, never a build
        print(f"unknown: the runs of the members' heads could not be judged: {' '.join(str(e).split())[:200]}")
        return 2
    unknown = any(u for _m, _d, u in runs_left)  # (member, detail, unknown): the members whose own head's runs leave them out, before the count is judged again
    runs_left = [(m, d) for m, d, _u in runs_left]
    if len(members) < 2:
        for m, detail in sorted(runs_left):
            print(f"left out #{m}: {detail}")
        print(f"merge alone: {len(members)} ready members left after {len(runs_left)} left out for their runs, fewer than two; no integration branch built")
        return 2 if unknown else 3
    live, why = live_heads(args.root, members)
    if why:
        print(f"unknown: {why}")
        return 2
    left, kept = list(runs_left), []  # left: (member, detail), the runs' leavers first; kept: members whose live head is the queued head
    for m in members:
        if m not in live:
            left.append((m, f"unknown (origin serves no refs/pull/{m}/head)"))
            unknown = True
        elif live[m] != heads[m]:
            left.append((m, f"live head {live[m][:9]} is not the queued head {heads[m][:9]}"))
        else:
            kept.append(m)
    missing = fetch_heads(args.root, kept, heads)
    for m, detail in missing.items():
        left.append((m, f"unknown ({detail})"))
        unknown = True
    kept = [m for m in kept if m not in missing]
    if own and kept:
        scoped = scope_all_on(args.root, BASE, {m: git(args.root, "diff", "--name-only", "--no-renames", f"{base}...{heads[m]}")[1].splitlines() for m in kept})
        for m in list(kept):
            every, detail = scoped[m]
            if every is None:
                left.append((m, f"unknown ({detail})"))
                unknown = True
                kept.remove(m)
            elif every:
                print(f"not a member #{m}: it turns every CI check on ({BASE}'s {SCOPE_SCRIPT}), so it merges alone")
                kept.remove(m)
        if len(kept) < 2:
            for m, detail in sorted(left):
                print(f"left out #{m}: {detail}")
            print(f"merge alone: {len(kept)} of the {members_in} members can join a batch, fewer than two; no integration branch built")
            return 2 if unknown else 3
    tip, built = base, []
    for m in kept:
        state, tree, files = merge.merge_tree(args.root, tip, heads[m])
        if state == "clean":
            code, out, err = git(args.root, "commit-tree", tree, "-p", tip, "-p", heads[m], "-m", f"Merge #{m} ({heads[m][:9]}) into {branch}")
            if not code:
                tip = out
                built.append(m)
                continue
            left.append((m, f"unknown (git commit-tree failed: {err or out})"))
            unknown = True
        elif state == "conflict":
            against = BASE.split("/", 1)[1] if merge.merge_tree(args.root, base, heads[m])[0] == "conflict" else f"the batch so far ({tag(built)})"
            left.append((m, f"{', '.join(files) or '(no file name read)'} (clash with {against})"))
        else:
            left.append((m, f"unknown ({' '.join(files)})"))
            unknown = True
    if built:
        code, out, err = git(args.root, "update-ref", f"refs/heads/{branch}", tip, "0" * 40)  # the zero old value refuses a branch that exists
        if code:
            print(f"unknown: the branch {branch} could not be written: {err or out}")
            return 2
    print(f"combine-train --build: local branch {branch} from {BASE} {base[:9]}. Pushes nothing; no gh pr create, ready or merge. "
          "Readings: members in queue order; a live head that is not the queued head, or a clash with the batch so far, leaves by name; no conflict is fixed by hand.")
    print(f"batch {args.name} (built): {tag(built) or '(none)'}")
    if own:
        judged = [{"number": m, "proof": own[m]["act"] != "lane lint"} for m in built]
        verdict = batch_verdict(judged, holds)
        waited = queue_wait(judged, holds) if not unread(holds) else None
        if all(m["proof"] for m in judged) and waited:  # no lint term applies when every member holds a proof: the queue alone judges
            pays, why = waited["beats"], waited["text"]
        else:
            pays, why = verdict.fold, verdict.reason
        print(f"verdict (a warning; an explicit --build is never gated by it): {'a batch pays' if pays else 'send each alone'}: {why}")
    for m, detail in sorted(left):
        print(f"left out #{m}: {detail}")
    print(f"members in: {members_in}")
    print(f"members left out: {len(left)}")
    if not built:
        print("no branch built: every member left out")
        return 2 if unknown else 1
    print(f"branch {branch} at {tip}")
    print("integration PR body (the runner pushes the branch and opens the draft):")
    print("\n".join(merge.freeze_lines(args.name, {m: heads[m] for m in built}, dropped=sorted(m for m, _detail in left), base=base)))
    return 2 if unknown else 1 if left else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
