#!/usr/bin/env python3
"""Sets a ruleset on an adopting repo's branch with the one required check, so no repo starts with none.

    python3 protect.py --repo <owner>/<name> --check all-jobs-passed [--branch main] [--queue] [--confirm]

The check this tool sets is the all-jobs-passed rollup (decision same-check-kinds), the constant REQUIRED_CHECK; any other --check name is refused.
This is the form for an adopting repo. Main's own merge.requiredChecks is "first-proof" and requires no check (a repo with no CI sets "none") (decision main-branch-protection).
The ruleset follows decision main-branch-protection: active, on the named branch,
the rollup as its one required check, deletion and force-push blocked, and the repository Admin role as its one bypass actor, on pull requests only.
It sets no strict policy of its own and no pull-request rule: those are planned, not ruled.
Without --confirm it only reads the repo's rulesets and prints what it would set. With --confirm it writes: a branch with no ruleset gets one
(POST); a branch whose ruleset differs from the ruled form is updated in place (PUT, its other rules, its conditions and its strict setting kept);
a ruleset already in the form is left alone.
Without --queue, a ruleset that holds a merge_queue rule and covers the branch (by its name, by ~ALL, or by ~DEFAULT_BRANCH when the branch is the
default one), in force or not, is never edited: it is named as left alone, and the shared ruleset is updated or created beside it. With no shared
ruleset, and such a queue ruleset already in the ruled form, nothing is written. The default branch is read only when a ruleset's ~DEFAULT_BRANCH
decides the answer. The classic branch protection is never read or written here: its removal is a later act.
--queue switches the default branch's merge queue on, and never edits an existing ruleset. Where an active ruleset already holds a merge queue for the
branch it writes nothing, and refuses when no active ruleset on the branch requires the rollup. Otherwise it POSTs one ruleset of its own that holds only
the merge_queue rule (QUEUE_PARAMS, read from claude-settings ruleset 29362865) and the rollup pinned to GitHub Actions: no deletion or force-push rule
and no bypass actor. Before any preview or write it reads the workflows of the default branch, and refuses unless one of them has a merge_group trigger
and an all-jobs-passed job that runs on it. A workflow it cannot read is a refusal.
Under merge.requiredChecks "protection", merge/merge.py reads the required checks from the ruleset first, so this is their one home. Under "none" or "first-proof" it reads none.
Exit 0 done or previewed, 1 a gh call failed or the default branch or the queue's workflows cannot be read, 2 a bad argument, a check other than REQUIRED_CHECK, or a repo not ready for a queue.
"""
import argparse
import base64
import fnmatch
import json
import re
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a child start with no console window (hooks/_nowindow.py)
from required_check import REQUIRED_CHECK  # noqa: E402  the one home of the required check's name (hooks/required_check.py)

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9_./-]+$")
# The Admin repository role's actor_id. 5 is unconfirmed against a live ruleset (none exists yet); read it back at the first live one.
ADMIN_ROLE_ID = 5
BYPASS = {"actor_type": "RepositoryRole", "actor_id": ADMIN_ROLE_ID, "bypass_mode": "pull_request"}
OWNED_RULES = ("required_status_checks", "deletion", "non_fast_forward")  # the rule types the ruled form names; any other rule on a ruleset is kept
PAGE = 100
# The queue settings of claude-settings ruleset 29362865 (decision `merge-needs-current-base` holds the rulings behind them).
# copy-of: merge/test_merge.py: GitHub's merge_queue parameter names; the older list is a test fixture, which this shipped script cannot import
QUEUE_PARAMS = {"merge_method": "MERGE", "max_entries_to_build": 6, "min_entries_to_merge": 1, "max_entries_to_merge": 100,
                "min_entries_to_merge_wait_minutes": 0, "grouping_strategy": "ALLGREEN", "check_response_timeout_minutes": 360}
ACTIONS_APP_ID = 15368  # GitHub Actions: the queue's required check is pinned to it, as that ruleset pins it


def run_gh(args, body=None):
    """-> (code, output) of `gh api`, with `body` as its JSON input. Every call is the caller's own login (CLAUDE_GH_OWNER): an App's read of a ruleset
    holds no bypass_actors, which this script judges."""
    p = _nowindow.run([_nowindow.resolve_program("gh"), "api", *args] + (["--input", "-"] if body is not None else []),
                       input=json.dumps(body) if body is not None else None, capture_output=True, text=True,
                       env={**os.environ, "CLAUDE_GH_OWNER": "1"})
    if p.returncode == 0:  # gh 2.105 prints a hint on stderr with exit 0: the caller parses JSON, so a success gives stdout alone
        return 0, p.stdout.strip()
    return p.returncode, (p.stdout + p.stderr).strip()


def list_rulesets(repo, gh):
    """-> every ruleset summary of the repo, all pages (a list read gives 30 unless asked for more), or None when a read fails.
    Rulesets of an organization are skipped: this repo cannot write them."""
    found = []
    for n in range(1, 50):
        code, out = gh(["-X", "GET", "-f", f"per_page={PAGE}", "-f", f"page={n}", f"repos/{repo}/rulesets"])
        try:
            page = json.loads(out) if code == 0 else None
        except ValueError:
            return None
        if not isinstance(page, list):
            return None
        found += [r for r in page if r.get("source_type", "Repository") == "Repository"]
        if len(page) < PAGE:
            return found
    return None


def read_json(gh, args):
    """-> the parsed JSON of one GET. Raises ValueError when the call fails or its answer is not JSON."""
    code, out = gh(["-X", "GET", *args])
    if code:
        raise ValueError(out)
    return json.loads(out)


def queue_refusal(repo, branch, gh):
    """-> None when the default branch's workflows are ready for a merge queue, else (exit code, why): 2 not ready, 1 cannot read."""
    why, unread, ready = [], [], False
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lint"))
        from compliance_probes import CiWorkflow, ci_triggers, uncommented  # the one reader of a workflow's triggers and job runs
        from workflow_steps import job_name

        default = read_json(gh, [f"repos/{repo}"])["default_branch"]
        if branch != default:
            return 2, f"--queue takes only the default branch, {default}, not {branch}"
        ref = ["-f", f"ref={default}"]
        for entry in read_json(gh, [*ref, f"repos/{repo}/contents/.github/workflows"]):
            path = entry["path"]
            if not path.endswith((".yml", ".yaml")):
                continue
            got = read_json(gh, [*ref, f"repos/{repo}/contents/{urllib.parse.quote(path)}"])
            if got["encoding"] != "base64":
                raise ValueError(f"{path} came with no content")
            text = "\n".join(uncommented(base64.b64decode(got["content"]).decode("utf-8-sig")))
            flow = CiWorkflow(text)
            if flow.block(REQUIRED_CHECK) is None:
                continue
            events = ci_triggers(text)
            if events is None:
                unread.append(f"the `on:` of {path} cannot be read")
            elif "merge_group" not in events or (events["merge_group"] is not None and "checks_requested" not in events["merge_group"]):
                why.append(f"{path} has no merge_group trigger")
            elif (job_name(text, REQUIRED_CHECK) != REQUIRED_CHECK  # a matrix, a called workflow or an expression name renames the row
                  or re.search(r"^    (uses:|name:.*\$\{\{)|^      matrix:", flow.block(REQUIRED_CHECK), re.M)):
                why.append(f"the {REQUIRED_CHECK} job of {path} reports under another name")
            else:
                runs = flow.runs(REQUIRED_CHECK, "merge_group", False)
                if runs is None:
                    unread.append(f"whether {REQUIRED_CHECK} of {path} runs on merge_group cannot be read")
                elif not runs:
                    why.append(f"{REQUIRED_CHECK} of {path} does not run on merge_group")
                else:
                    ready = True
    except Exception as e:  # any failed read or parse is a refusal, never a pass
        return 1, f"cannot read the workflows of {repo}: {type(e).__name__}: {e}"
    if unread:  # one unread rollup refuses, whatever another file reads
        return 1, "; ".join(unread)
    if ready:
        return None
    return 2, "; ".join(why) or f"no workflow on {default} has an {REQUIRED_CHECK} job"


def holds_queue(ruleset):
    return any(r["type"] == "merge_queue" for r in ruleset.get("rules", []))


def required_checks(ruleset):
    return [c["context"] for r in ruleset.get("rules", []) if r["type"] == "required_status_checks" for c in r["parameters"]["required_status_checks"]]


def active_on_default(ruleset, ref):
    """-> True when `ruleset` is active on `ref`, the default branch's full ref."""
    names = ruleset.get("conditions", {}).get("ref_name", {})

    def named(key):
        return any(p in ("~ALL", "~DEFAULT_BRANCH") or fnmatch.fnmatchcase(ref, p) for p in names.get(key, []))

    return ruleset.get("target") == "branch" and ruleset.get("enforcement") == "active" and named("include") and not named("exclude")


def queue_covers(ruleset, ref, is_default):
    """-> True when `ruleset` covers `ref`, in force or not: by name, by ~ALL, or by ~DEFAULT_BRANCH where `is_default()` says `ref` is the default branch."""
    names = ruleset.get("conditions", {}).get("ref_name", {})

    def named(key, match):
        patterns = names.get(key, [])
        return "~ALL" in patterns or any(match(p) for p in patterns) or ("~DEFAULT_BRANCH" in patterns and is_default())

    return ruleset.get("target") == "branch" and named("include", ref.__eq__) and not named("exclude", lambda p: fnmatch.fnmatchcase(ref, p))


def differences(ruleset, check):
    """-> what in `ruleset` departs from the ruled form, as short phrases; [] when it already is that form. A rule or setting the form does not name is not compared."""
    rules = ruleset.get("rules", [])
    contexts = required_checks(ruleset)
    types = {r["type"] for r in rules}
    gaps = []
    if ruleset.get("enforcement") != "active":
        gaps.append(f"enforcement is {ruleset.get('enforcement')}")
    if contexts != [check]:
        gaps.append(f"required checks are {', '.join(contexts) or 'none'}")
    gaps += [f"no {t} rule" for t in ("deletion", "non_fast_forward") if t not in types]
    if [{k: b.get(k) for k in BYPASS} for b in ruleset.get("bypass_actors", [])] != [BYPASS]:
        gaps.append("bypass is not the Admin role on pull requests only")
    return gaps


def ruled_body(check, branch, name, held=None):
    """-> the ruleset body of the ruled form. `held` is the ruleset it replaces: its name, conditions, strict setting and other rules carry over.
    The API wants a strict value on a required-check rule, and the ruling names none: a new rule gets false (the classic gold form's value)."""
    held = held or {}
    strict = next((r["parameters"].get("strict_required_status_checks_policy", False) for r in held.get("rules", []) if r["type"] == "required_status_checks"), False)
    rules = [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": check}], "strict_required_status_checks_policy": strict}},
             {"type": "deletion"}, {"type": "non_fast_forward"}]
    rules += [r for r in held.get("rules", []) if r["type"] not in OWNED_RULES]
    return {"name": held.get("name", name), "target": "branch", "enforcement": "active",
            "conditions": held.get("conditions") or {"ref_name": {"include": [f"refs/heads/{branch}"], "exclude": []}},
            "rules": rules, "bypass_actors": [dict(BYPASS)]}


def queue_body(check, branch):
    """-> the body of the queue's own ruleset: the merge_queue rule and the check pinned to GitHub Actions, with no other rule and no bypass actor."""
    required = [{"context": check, "integration_id": ACTIONS_APP_ID}]
    return {"name": f"{branch}-merge-queue", "target": "branch", "enforcement": "active",
            "conditions": {"ref_name": {"include": [f"refs/heads/{branch}"], "exclude": []}},
            "rules": [{"type": "required_status_checks", "parameters": {"required_status_checks": required, "strict_required_status_checks_policy": False}},
                      {"type": "merge_queue", "parameters": dict(QUEUE_PARAMS)}],
            "bypass_actors": []}


def main(argv, gh=run_gh):
    ap = argparse.ArgumentParser(description="Set a ruleset with the required check.")
    ap.add_argument("--repo", required=True, help="owner/name")
    ap.add_argument("--check", action="append", default=[], help=f"the one required check, only {REQUIRED_CHECK} is allowed; a second distinct name is refused")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--queue", action="store_true", help="switch the merge queue on for the default branch")
    ap.add_argument("--confirm", action="store_true", help="set the ruleset; without it, only preview")
    a = ap.parse_args(argv)
    checks = list(dict.fromkeys(c.strip() for c in a.check if c.strip()))  # the same name twice is one check
    if not REPO_RE.match(a.repo) or not BRANCH_RE.match(a.branch):
        print("protect: --repo must be owner/name, and --branch a plain branch name", file=sys.stderr)
        return 2
    if not checks:
        print("protect: no --check named. A repo never starts with none.", file=sys.stderr)
        return 2
    if len(checks) > 1:  # action="append" keeps a second name so it reaches this refusal, not a silent overwrite
        print(f"protect: only one --check is allowed, got {len(checks)} ({', '.join(checks)}). A ruleset requires exactly one check, "
              f"the {REQUIRED_CHECK} rollup (decision same-check-kinds).", file=sys.stderr)
        return 2
    if checks[0] != REQUIRED_CHECK:  # the allowed name is the constant merge.py emits, never a copy
        print(f"protect: --check {checks[0]!r} is refused. This tool sets one check, {REQUIRED_CHECK} (decision same-check-kinds).", file=sys.stderr)
        return 2
    if a.queue:
        refused = queue_refusal(a.repo, a.branch, gh)
        if refused:
            print(f"protect: no merge queue for {a.repo}: {refused[1]}", file=sys.stderr)
            return refused[0]
    base = f"repos/{a.repo}/rulesets"
    listed = list_rulesets(a.repo, gh)
    if listed is None:
        print(f"protect: cannot read the rulesets of {a.repo}", file=sys.stderr)
        return 1
    ref, held, active = f"refs/heads/{a.branch}", None, []  # `active`: the rulesets in force on the branch, read for --queue
    kept = []  # without --queue: the rulesets on the branch that hold a merge queue, never edited
    default = []  # the default branch's name, once read

    def is_default():
        if not default:
            default.append(read_json(gh, [f"repos/{a.repo}"])["default_branch"])
        return default[0] == a.branch

    for summary in listed:  # the list read gives no conditions or rules: each ruleset is read whole
        code, out = gh(["-X", "GET", f"{base}/{summary['id']}"])
        try:
            one = json.loads(out) if code == 0 else None
        except ValueError:
            one = None
        if not isinstance(one, dict):
            print(f"protect: cannot read ruleset {summary['id']} of {a.repo}: {out}", file=sys.stderr)
            return 1
        if a.queue:  # --queue has proven that the branch is the default one
            active += [one] if active_on_default(one, ref) else []
        elif holds_queue(one):  # a PUT of the ruled form would drop its app pin
            try:
                kept += [one] if queue_covers(one, ref, is_default) else []
            except (ValueError, KeyError, TypeError) as e:
                print(f"protect: cannot read the default branch of {a.repo}: {type(e).__name__}: {e}", file=sys.stderr)
                return 1
        elif one.get("target") == "branch" and ref in one.get("conditions", {}).get("ref_name", {}).get("include", []):
            held = held or one
    if kept:
        print(f"protect: the merge queue ruleset {', '.join(r.get('name', '') for r in kept)} on {a.branch} is left alone.")
    queues = [r for r in active if holds_queue(r)]
    if queues:
        where = f"the ruleset {', '.join(r.get('name', '') for r in queues)} already holds the merge queue on {a.branch}"
        contexts = [c for r in active for c in required_checks(r)]
        if checks[0] not in contexts:
            print(f"protect: {where}, but no active ruleset there requires {checks[0]} (required checks are {', '.join(contexts) or 'none'}). "
                  "Nothing is written: --queue never edits a ruleset.", file=sys.stderr)
            return 2
        print(f"protect: {where}. Nothing to set.")
        return 0
    if a.queue:
        call, body = ["-X", "POST", base], queue_body(checks[0], a.branch)
        what = (f"create the ruleset {body['name']} on {a.branch} that switches the merge queue on and requires {checks[0]} from GitHub Actions, "
                "and edit no existing ruleset")
    elif held is None:
        complete = [r.get("name", "") for r in kept if not differences(r, checks[0])]
        if complete:
            print(f"protect: the shared rules are already on in the ruleset {complete[0]} on {a.branch}. Nothing to set.")
            return 0
        call, body = ["-X", "POST", base], ruled_body(checks[0], a.branch, f"{a.branch}-required-check")
        what = f"create a ruleset on {a.branch} that requires {checks[0]}, blocks deletion and force-push, and lets the Admin role bypass on pull requests"
    else:
        gaps = differences(held, checks[0])
        if not gaps:
            print(f"protect: the ruleset {held.get('name')} on {a.branch} is already in the ruled form. Nothing to set.")
            return 0
        call, body = ["-X", "PUT", f"{base}/{held['id']}"], ruled_body(checks[0], a.branch, held.get("name", ""), held)
        what = f"update the ruleset {held.get('name')} on {a.branch} to the ruled form (now: {'; '.join(gaps)})"
    if not a.confirm:
        print(f"protect: would {what}. Run again with --confirm to set it.")
        return 0
    code, out = gh(call, body)
    if code:
        print(f"protect: the call failed: {out}", file=sys.stderr)
        return 1
    print(f"protect: {what}. Done.")
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
