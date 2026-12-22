"""The shared fakes of the batch verdict cases: merge/test_combine_train.py, merge/test_lane_lint.py and merge/test_merge.py.

One home (rule building-one-home-per-capability): a host that serves the integration history the verdict's reader reads, the freeze blocks and
checks runs of that history, the machine load, and the verdict's expected reason. The reason is computed from the reader's own measures, never
from a count of members (decision session-tiers, item 2). This module holds no test case.

The fake answers four routes: the closed pull list (`pulls` with `state=closed`), the open pull list (`pulls` with `state=open`, which
Host.open_pulls sends as a field: the open integration PRs a case holds, none by default), the base's rules (`rules/branches/<base>`: none, so
no merge queue) and the runs of an integration head (`actions/runs?head_sha=SHA`). Every other route is the real host's to answer.
"""
import contextlib
import datetime
import json
import re
import unittest.mock

import merge  # the merge tool; every suite that imports this module has merge/ on its path


def head_of(number):
    return "%040x" % (0xabc000 + number)


NONE_DROPPED = "Dropped: none"  # the line every build prints when it drops no member; a body with no Dropped line at all is old data


def closed_pr(number, name, body, state="closed"):
    """An integration PR as the pulls list gives it, its body the text `body`. `state` is "closed" (the default, a merged batch) or "open"."""
    merged = "2026-11-20T12:00:00Z" if state == "closed" else None
    return {"number": number, "state": state, "merged_at": merged, "title": "Batch %s" % name, "body": body,
            "head": {"ref": merge.integration_branch(name), "sha": head_of(number)}, "base": {"ref": "main"}}


def integration_pr(number, name, lanes, dropped=()):
    """A closed integration PR as the pulls list gives it. Its body is the freeze block merge.freeze_lines writes, the one home of the block."""
    return closed_pr(number, name, "\n".join(merge.freeze_lines(name, {n: head_of(n) for n in lanes}, dropped=dropped, base="%040x" % 1)))


def block_pr(number, name, lanes, dropped=None, state="closed"):
    """An integration PR whose body is the freeze block written out line by line, so a case states the form it reads: a `Dropped: #N` line for
    each dropped member, NONE_DROPPED when nothing dropped. `dropped` None is old data: a block with no Dropped line at all. `state` as closed_pr's."""
    lines = [merge.BATCH_BEGIN, f"Batch: {name}", "Base: %040x" % 1, *(f"Lane: #{n} {head_of(n)}" for n in sorted(lanes))]
    if dropped is not None:
        lines += [f"Dropped: #{n}" for n in dropped] or [NONE_DROPPED]
    return closed_pr(number, name, "\n".join([*lines, merge.BATCH_END]), state=state)


def lane_pr(number, state="open", body="no freeze block here"):
    """An ordinary lane PR (no integration branch) as the pulls list gives it, its body `body`. `state` as closed_pr's: a case puts an open lane beside
    the integration PRs, or a closed one among the closed pulls."""
    merged = "2026-11-20T12:00:00Z" if state == "closed" else None
    return {"number": number, "state": state, "merged_at": merged, "title": "A lane", "body": body, "head": {"ref": "lane-plain", "sha": head_of(number)},
            "base": {"ref": "main"}}


def checks_run(head_number, seconds, name="checks"):
    """A completed run of the head: started at a fixed time, so its run time is `seconds` (no real clock is read)."""
    start = datetime.datetime(2026, 11, 20, 10, 0, 0)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return {"name": name, "event": "pull_request", "status": "completed", "conclusion": "success", "head_sha": head_of(head_number),
            "run_started_at": start.strftime(fmt), "updated_at": (start + datetime.timedelta(seconds=seconds)).strftime(fmt)}


def folding_history():
    """The integration history the hint cases serve: one closed PR of four kept members and one dropped, with a 1200 s checks run on its head.
    With the load at 1.0 per CPU, a backlog of two or more members folds on it (k * 550 against 550 + 0.2 * 1200)."""
    pr = integration_pr(3001, "measured", lanes=[3101, 3102, 3103, 3104], dropped=[3105])
    return [pr], {head_of(3001): [checks_run(3001, 1200), checks_run(3001, 180, name="lane-touched-tests")]}


class RecordedHost:
    """A fake of the REST reads a host gives: pages(rel) for a list and api(rel) for one object (merge.Host.pages, merge.Host.api). It serves
    the closed pull list, the open pull list (`open_pulls`, the open integration PRs a case holds, none by default), the base's rules (`rules`,
    none by default) and the runs of a head it holds. `handles` says whether a route is one of them; `calls` keeps every route it answered.
    api answers (code, text) as merge.Host.api does, so the reader's host_json takes the tuple branch the real host takes."""

    def __init__(self, pulls=(), runs=None, open_pulls=(), rules=()):
        self.pulls, self.runs, self.calls = list(pulls), dict(runs or {}), []
        self.open_list = list(open_pulls)
        self.rules = list(rules)

    def sha_of(self, rel):
        m = re.search(r"actions/runs\?.*head_sha=([0-9a-f]{40})", rel)
        return m.group(1) if m else None

    def route(self, rel, fields=None):
        """The route a list read asks for: its `state` is a field (Host.open_pulls sends state=open as one), so it joins the route."""
        state = (fields or {}).get("state")
        return f"{rel}?state={state}" if state and "state=" not in rel else rel

    def handles(self, rel):
        return (("pulls" in rel and ("state=closed" in rel or "state=open" in rel)) or rel.startswith("rules/branches/")
                or self.sha_of(rel) in self.runs)

    def answer(self, rel, wrap):
        self.calls.append(rel)
        if rel.startswith("rules/branches/"):
            return list(self.rules)  # the base's rules: none unless a case passes some (a merge_queue rule), so no queue and no required check
        if "state=closed" in rel:
            return list(self.pulls)
        if "state=open" in rel:
            return list(self.open_list)
        runs = list(self.runs[self.sha_of(rel)])
        return {"workflow_runs": runs} if wrap else runs

    def open_pulls(self):
        """merge.Host.open_pulls: the open pull list, one read (kept in `calls`)."""
        return self.answer("pulls?state=open", wrap=False)

    def pages(self, rel, key=None, fields=None, bulk=False, memo=True):
        return self.answer(self.route(rel, fields), wrap=False)

    def api(self, rel, *extra, method="GET", fields=None, body=None, idempotent=False, landed=None, bulk=False, memo=True):
        return 0, json.dumps(self.answer(rel, wrap=True))


def served_history(host, prs, runs, open_pulls=(), rules=()):
    """Serve the closed integration PRs `prs`, the open pull list `open_pulls` (none by default), the base's rules `rules` (none by default) and the
    runs `runs` ({head sha: [run]}) from `host` itself: its REST reads answer those routes, and every other route is read the real way (the
    shim's, in the cases that use one; a GraphQL read is always the shim's). -> the RecordedHost that answers, for its call log."""
    fake = RecordedHost(pulls=prs, runs=runs, open_pulls=open_pulls, rules=rules)
    real_pages, real_api = getattr(host, "pages", None), getattr(host, "api", None)  # a fake host may have one of the two reads only

    def unserved(rel):
        raise AssertionError("the host serves no route %r, and the fake holds only the integration history" % rel)

    def pages(rel, *a, **k):
        route = fake.route(rel, k.get("fields"))
        if fake.handles(route):
            return fake.answer(route, wrap=False)
        return (real_pages or (lambda r, *x, **y: unserved(r)))(rel, *a, **k)

    def api(rel, *a, **k):
        if fake.handles(rel):
            return fake.api(rel, *a, **k)
        return (real_api or (lambda r, *x, **y: unserved(r)))(rel, *a, **k)

    host.pages, host.api = pages, api
    return fake


@contextlib.contextmanager
def served_on_host_class(prs, runs):
    """Serve the history from every merge.Host made inside the block, for a run that makes its own host. Other routes are read the real way."""
    fake = RecordedHost(pulls=prs, runs=runs)
    real_pages, real_api = merge.Host.pages, merge.Host.api

    def pages(self, rel, *a, **k):
        route = fake.route(rel, k.get("fields"))
        return fake.answer(route, wrap=False) if fake.handles(route) else real_pages(self, rel, *a, **k)

    def api(self, rel, *a, **k):
        return fake.api(rel, *a, **k) if fake.handles(rel) else real_api(self, rel, *a, **k)

    with unittest.mock.patch.object(merge.Host, "pages", pages), unittest.mock.patch.object(merge.Host, "api", api):
        yield fake


@contextlib.contextmanager
def load_at(value):
    """The load per CPU reads `value` (merge.mutate_load_per_cpu), so no case reads the real machine."""
    with unittest.mock.patch.object(merge, "mutate_load_per_cpu", lambda: value):
        yield


def member(number, proof=False):
    return {"number": number, "proof": proof}


def measures(lint=550.0, clash=0.1, rebuild=600.0, load=1.0):
    return {"lint_seconds": lint, "clash_rate": clash, "rebuild_seconds": rebuild, "load": load}


def verdict_of(test, members, values):
    """combine_train.batch_verdict on `members` and `values`. A missing name fails by this assert, so a run reads FAIL, not ERROR."""
    import combine_train  # imported in the case, so a missing tool fails these cases alone
    fn = getattr(combine_train, "batch_verdict", None)
    test.assertIsNotNone(fn, "combine_train names no batch_verdict, so no minutes verdict decides a backlog")
    return fn(members, values)


def expected_reason(test, host, numbers):
    """The verdict's reason for the backlog `numbers` (members without proof), on the measures the reader reads from `host`."""
    import combine_train  # imported in the case, so a missing tool fails these cases alone
    reader = getattr(combine_train, "read_measures", None)
    test.assertIsNotNone(reader, "combine_train names no read_measures, so the verdict has no measured inputs")
    with load_at(1.0):
        values = reader(host)
    return verdict_of(test, [member(n) for n in numbers], values).reason
