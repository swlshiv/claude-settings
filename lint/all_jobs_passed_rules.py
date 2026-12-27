#!/usr/bin/env python3
"""The one home of the all-jobs-passed wiring rules. lint/check_all_jobs_passed.py runs the cs rules on checks.yml, and
lint/test_all_jobs_passed.py holds their fixture cases.

The cs rules (all_problems) check .github/workflows/checks.yml. The child rules (child_problems) check a child
repo's workflow that pins the shared action. They need no scope job, no ci-done and no checkout step.

A child job's own if decides whether it blocks a PR, so a push-only job stays out of needs. A child that splits its draft,
ready and queue runs takes this repo's fast-PR form: its rollup may run on a draft whose draft_unqueued is false, and
scope-skips names exactly the needed jobs that carry the fast-PR clause.

Stdlib only, no PyYAML. Check a child workflow with:
python3 lint/all_jobs_passed_rules.py --workflow PATH
It prints each problem. It exits 1 on any problem, 0 when clean, and 2 when the file cannot be read.
"""
import itertools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
from shared_names import SETTINGS_REPO  # noqa: E402  the one home of the repo owner, stdlib only
from test_windows_split import (ALL_JOBS_PASSED_JOB, CHECKS_DEBT_JOB, CHECKS_JOB, LINT_FAMILY, MACOS_JOBS, NIGHTLY_SKIP_JOB, PUSH_OFF_JOBS, PUSH_SKIP_JOB, QUEUE_SHARDS, RECORDS_ONLY_CONDITION, SHORT_RUN_OUTPUT, all_jobs, checks_if_problems, draft_guard_only, drop_condition, eval_if, eval_value, job_needs_of, queue_shard_ok,  # noqa: E402,F401  the one home of the scope condition and scalar parsers
                                job_if_without_records, push_guard_only, push_off_only, short_run_heavy_jobs, shard_base, shard_push_off, unwrap, yaml_scalar)  # NIGHTLY_SKIP_JOB and PUSH_SKIP_JOB are read from here by actions/push-skip/push-skip.py
from workflow_steps import job_block, job_names, step_blocks, step_key  # noqa: E402,F401  the one home of the step parser, and of the map from a job id to its check name
from workflow_steps import ANY_JOB_KEY, JOB_LINE_END, block_scalar, drop_comment, step_inputs, uncommented  # noqa: E402  the same home: the YAML forms

# The comment delta skip (ci-scope.sh's skip_comment_delta) starts the checks job after a records-only skip: it reads the changed text for
# its comment lints. Its job-level if is the run guard, then the records-only condition, then the clause named here. A clause only runs
# its job more, so the job still skips on the records-only skip alone. Any other clause, or another order, fails the job-level rules.
COMMENT_DELTA_CLAUSE = "needs.scope.outputs.skip_comment_delta == 'true'"
# The records-only short run (ruling MQa): each heavy job carries this clause last in its job-level if, after RECORDS_ONLY_CONDITION.
# check.sh passes a skip only for the jobs that carry it (short_run_jobs). The other readers judge an if without it (rules_jobs).
SHORT_RUN_CONDITION = f"needs.scope.outputs.{SHORT_RUN_OUTPUT} != 'true'"
SHORT_RUN_CLAUSE = f" && {SHORT_RUN_CONDITION}"
# The fast-PR form (plan D of the queue builds): each heavy job carries this clause last in its job-level if, after the short-run clause. The scope job
# writes pr_full false only on a pull request whose base has a merge queue. check.sh passes a named skip only on that exact value (scope-skips).
PR_FULL_FLAG = "pr_full"
PR_FULL_CONDITION = f"needs.scope.outputs.{PR_FULL_FLAG} != 'false'"
PR_FULL_CLAUSE = f" && {PR_FULL_CONDITION}"
# The one job the daily keeps on a proven head (mutation-report: a queue run does not prove its whole daily run, since the catch-share report stays off there) ends its if in this form instead: a pull request, a push and a
# merge group read the same as the plain clause, since github.event_name is not schedule there.
PR_FULL_DAILY_CLAUSE = f" && ({PR_FULL_CONDITION} || github.event_name == 'schedule')"
# The four install.sh checkout-detection jobs (checks-install-checkout, -2, -3, -4) end their if in this form: on a queued base a ready pull request whose diff sets the `code` flag runs them
# (scope's install_pr, ci-scope.sh). A pull request that sets no install_pr, a push and a merge group read the same as the plain clause.
PR_FULL_INSTALL_CLAUSE = f" && ({PR_FULL_CONDITION} || needs.scope.outputs.install_pr == 'true')"
# The clause each lint family job and the debt retire job carry last in their job-level if: none starts on the run of marking a draft ready once the draft run of that head is proven (scope's
# draft_proven, written only on a queued base), since that run counts. Unproven, they run and decide. check.sh passes those skips on the same output. The other readers judge an if without it (without_ready).
READY_CLAUSE = " && (github.event.action != 'ready_for_review' || needs.scope.outputs.draft_proven != 'true')"
QUEUE_DEFERRED_JOB = "queue-deferred"  # the marker job: it runs only when pr_full is false; the merge tool reads its check row (merge/merge.py QUEUE_DEFERRED_JOB)
# The lint jobs whose job-level if carries the delta clause: checks-9 and checks-11 carry the checks job-level if word for word. The other lint family
# jobs hold no comment lint, so they have no clause and skip on the records-only skip alone. Their empty entries keep them among the
# run-condition jobs off_problems reads.
COMMENT_DELTA_JOBS = (CHECKS_JOB, CHECKS_DEBT_JOB, "checks-9", "checks-11")
DELTA_CLAUSES = {job: (COMMENT_DELTA_CLAUSE,) if job in COMMENT_DELTA_JOBS else () for job in (*LINT_FAMILY, CHECKS_DEBT_JOB)}

ALL_JOBS_PASSED_USES = "$/actions/all-jobs-passed"
ALL_JOBS_PASSED_IF = "${{ always() && (github.event_name == 'merge_group' || (github.event_name == 'pull_request' && (!github.event.pull_request.draft || needs.scope.outputs.draft_unqueued == 'false'))) }}"
ALL_JOBS_PASSED_RUNS_ON = "ubuntu-latest"
TO_JSON = "${{ toJSON(needs) }}"
FAN_IN = "ci-done"  # comments on a red run; it needs all-jobs-passed, and all-jobs-passed never needs it
CHECKOUT_PIN = re.compile(r"actions/checkout@[0-9a-f]{40}")
STEP_KEYS_BARRED = ("if", "continue-on-error")  # either one lets a failed needed job leave the action step green
REMOTE_ACTION = SETTINGS_REPO + "/actions/all-jobs-passed"  # how a child repo names the shared action
ACTION_REF = "stable"  # the one ref a child repo may pin the shared action at (ruling 68b)
# All that a child's rollup if may hold, so eval_value reads it as GitHub does. GitHub binds `!` tighter than `==`, so no `!` stands before a comparison.
ROLLUP_ATOMS = ("always()", "github.event_name == or != 'pull_request', 'merge_group', 'push', 'schedule' or 'workflow_dispatch'",
                "github.event.pull_request.draft", "needs.scope.outputs.draft_unqueued == 'false'")
ROLLUP_TOKENS = re.compile(r"(?:\s|&&|\|\||[()]|!(?!\s*(?:github\.event_name|needs\.))|always\(\)|github\.event\.pull_request\.draft"
                           r"|github\.event_name\s*[!=]=\s*'(?:pull_request|merge_group|push|schedule|workflow_dispatch)'"
                           r"|needs\.scope\.outputs\.draft_unqueued\s*==\s*'false')*")


def job_key(block, key):
    """A job-level key's value (4 spaces under the job), comment removed, or None when the job lacks the key."""
    m = re.search(rf"^    {re.escape(key)}:[ \t]*(.*?)[ \t]*$", block or "", re.M)
    return yaml_scalar(m.group(1)) if m else None


def steps_part(block):
    """A job block from its `steps:` key (a trailing comment allowed) on, so a block-list needs is never read as steps."""
    m = re.search(r"^    steps:[ \t]*(?:#.*)?$", block or "", re.M)
    return block[m.end():] if m else ""


def step_with(step, key):
    """A step's `with:` value (10 spaces under the step), comment removed, or None."""
    m = re.search(rf"^          {re.escape(key)}:[ \t]*(.*?)[ \t]*$", step, re.M)
    return yaml_scalar(m.group(1)) if m else None


def needs_of(block):
    """The job names a job block needs: a flow list (on one line or several), one scalar, or a block list whose items sit at
    the key's indent or deeper. It stops at the first line that is not an item, such as the next key. Comment lines are
    skipped. None when the block has no needs key."""
    m = re.search(r"^    needs:[ \t]*(.*?)[ \t]*$", block or "", re.M)
    if not m:
        return None
    inline = yaml_scalar(m.group(1))
    if inline.startswith("["):
        flow = inline
        if "]" not in flow:
            for line in block[m.end():].split("\n")[1:]:
                flow += " " + yaml_scalar(line)
                if "]" in line:
                    break
        return [yaml_scalar(n) for n in flow.split("]")[0].lstrip("[").split(",") if n.strip()]
    if inline:
        return [inline]
    names = []
    for line in block[m.end():].split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = re.match(r"^ {4,}- (.*)$", line)
        if not item:
            break
        names.append(yaml_scalar(item.group(1)))
    return names


class AllSucceeded(dict):
    """Every needed job's result, success: a job-level if may read needs.<job>.result (checks reads scope's)."""

    def __missing__(self, job):
        return "success"


# A string literal, or GitHub syntax that eval_value does not read. The strings are matched too, so their text stays as written.
GITHUB_FORMS = re.compile(r"'(?:[^']|'')*'"
                          r"|contains\(\s*needs\.\*\.result\s*,\s*'([^']*)'\s*\)"
                          r"|\binputs\.[\w-]+(?:\s*(==|!=)\s*(true|false|null|0(?![\w.])|''))?")


def readable(expr):
    """`expr`, a job-level if, as eval_value reads it on a green pull_request: each `inputs.*` is empty, as GitHub reads a missing
    input (equal to false, null, 0 and '', not to true), and contains(needs.*.result, x) is true only for x 'success'."""
    def read(m):
        text = m.group(0)
        if text.startswith("'"):
            return text
        if text.startswith("contains"):
            return repr(m.group(1).lower() == "success")
        if m.group(2):
            return repr((m.group(2) == "==") != (m.group(3) == "true"))
        return "''"
    return GITHUB_FORMS.sub(read, expr)


def reads_pr_full(expr):
    """True when a job-level if ends in the fast-PR condition, alone or as the last `&&` term."""
    inner = unwrap(expr) or ""
    return inner == PR_FULL_CONDITION or inner.endswith(PR_FULL_CLAUSE) or inner.endswith(PR_FULL_DAILY_CLAUSE) or inner.endswith(PR_FULL_INSTALL_CLAUSE)


def queue_proof_jobs(text):
    """The jobs a daily may skip on a merge queue run's proof, sorted: the needed jobs whose job-level if ends in the plain fast-PR clause
    (reads_pr_full), less any that ends in the daily clause (PR_FULL_DAILY_CLAUSE), which the daily keeps running. The one list the strict
    queue proof (actions/push-skip/push-skip.py) judges, read from checks.yml, so a job the daily still runs is never asked for proof."""
    needed, _off, _problems = split_jobs(text)
    jobs = all_jobs(text)
    return sorted(name for name in needed if reads_pr_full(jobs[name]["if"]) and not (unwrap(jobs[name]["if"]) or "").endswith(PR_FULL_DAILY_CLAUSE))


def without_ready(expr):
    """`expr`, a job-level if (with its `${{ }}` when it has one), with the lint family's ready-run clause taken off its end. An if without the clause comes back as it is."""
    inner = unwrap(expr)
    if inner is None or not inner.endswith(READY_CLAUSE):
        return expr
    rest = inner[:-len(READY_CLAUSE)]
    return "${{ " + rest + " }}" if yaml_scalar(expr).startswith("${{") else rest


def without_pr_full(expr):
    """`expr`, a job-level if (with its `${{ }}` when it has one), with the fast-PR clause taken off its end: `${{ E && PR_FULL }}` gives
    `${{ E }}`. An if without the clause comes back as it is."""
    inner = unwrap(expr)
    clause = next((c for c in (PR_FULL_CLAUSE, PR_FULL_DAILY_CLAUSE, PR_FULL_INSTALL_CLAUSE) if inner is not None and inner.endswith(c)), None)
    if clause is None:
        return expr
    rest = inner[:-len(clause)]
    return "${{ " + rest + " }}" if yaml_scalar(expr).startswith("${{") else rest


def without_short_run(expr):
    """`expr`, a job-level if (with its `${{ }}` when it has one), with the fast-PR clause (without_pr_full) and then the short-run clause
    taken off its end: `${{ E && SHORT && PR_FULL }}` gives `${{ E }}`. The fast-PR clause is the outermost, so every reader that
    judges an if before the short run reads it before the fast-PR form too. An if without the clauses comes back as it is."""
    expr = without_pr_full(expr)
    inner = unwrap(expr)
    if inner is None or not inner.endswith(SHORT_RUN_CLAUSE):
        return expr
    rest = inner[:-len(SHORT_RUN_CLAUSE)]
    return "${{ " + rest + " }}" if yaml_scalar(expr).startswith("${{") else rest


def rules_jobs(text):
    """all_jobs(text), each job's if through without_ready and without_short_run: the job as the rules judged it before the ready-run clause, the short run and the fast-PR form."""
    return {name: {**job, "if": without_short_run(without_ready(job["if"]))} for name, job in all_jobs(text).items()}


def short_run_jobs(text):
    """The jobs whose job-level if carries the short-run clause, sorted. check.sh passes a skip only for these."""
    return sorted(name for name, job in all_jobs(text).items()
                  if job["if"] is not None and SHORT_RUN_CONDITION in yaml_scalar(job["if"]))


def short_run_problems(text):
    """The clause sits on exactly the heavy jobs. A lint job or the debt retire job that carries it would skip on a short run, and
    check.sh would pass that skip. A heavy job without it would still run on a short run."""
    carrying, heavy = short_run_jobs(text), short_run_heavy_jobs(text)
    problems = [f"{name} carries the short-run skip but is not a heavy job: it would skip on a short run" for name in carrying if name not in heavy]
    problems += [f"heavy job {name} lacks the short-run skip: it runs on a short run" for name in heavy if name not in carrying]
    return problems


def split_jobs(text):
    """(needed, off, problems) over the jobs of checks.yml. A job is off all-jobs-passed when its job-level if is false on a
    non-draft pull_request with every scope flag true and the records-only skip not set. all-jobs-passed, ci-done and the queue-deferred marker are neither needed nor off."""
    needed, off, problems = [], [], []
    for name, job in rules_jobs(text).items():
        if name in (ALL_JOBS_PASSED_JOB, FAN_IN, QUEUE_DEFERRED_JOB):
            continue
        if job["if"] is None:
            needed.append(name)
            continue
        try:
            # A pull request that is not records-only starts the job: the records-only skip reads as not set, whatever flag value the rest reads.
            on = bool(eval_value(readable(yaml_scalar(job["if"]).replace(RECORDS_ONLY_CONDITION, "'on' != 'off'")), "pull_request", "true", results=AllSucceeded()))
        except Exception as ex:  # an if this reader cannot evaluate counts as needed, and is named
            problems.append(f"{name}: job-level if is unreadable ({ex!r}): {job['if']}")
            on = True
        (needed if on else off).append(name)
    return sorted(needed), sorted(off), problems


def shape_problems(text):
    """The all-jobs-passed job: no name (its job key is the required check's name), ubuntu-latest, no time cap, and the exact if."""
    block = job_block(text, ALL_JOBS_PASSED_JOB)
    if block is None:
        return [f"no {ALL_JOBS_PASSED_JOB} job in checks.yml"]
    problems = []
    if re.search(r"^    name:", block, re.M):
        problems.append(f"{ALL_JOBS_PASSED_JOB} sets name:, but its job key is the required check's name")
    if job_key(block, "runs-on") != ALL_JOBS_PASSED_RUNS_ON:
        problems.append(f"{ALL_JOBS_PASSED_JOB} runs on {job_key(block, 'runs-on')}, want {ALL_JOBS_PASSED_RUNS_ON}")
    if job_key(block, "timeout-minutes") is not None:
        problems.append(f"{ALL_JOBS_PASSED_JOB} sets timeout-minutes, a time cap (decision time-limits-end-hangs-only)")
    if job_key(block, "if") != ALL_JOBS_PASSED_IF:
        problems.append(f"{ALL_JOBS_PASSED_JOB} if is {job_key(block, 'if')}, want {ALL_JOBS_PASSED_IF}")
    return problems


def needs_problems(text, scoped=()):
    """all-jobs-passed needs each job that runs on a non-draft PR once, and nothing else: not a shard, not ci-done. A job whose if:
    cannot be read is no problem inside needs:, and outside it has its own line and is not also missing. `scoped`: a child's jobs
    that only some scope value starts (child_scoped)."""
    block = job_block(text, ALL_JOBS_PASSED_JOB)
    if block is None:
        return [f"no {ALL_JOBS_PASSED_JOB} job in checks.yml"]
    needed, _, problems = split_jobs(text)
    needed = sorted({*needed, *scoped})
    got = needs_of(block)
    unread = {line.partition(":")[0] for line in problems}
    problems = [line for line in problems if line.partition(":")[0] not in (got or [])]
    if got is None:
        return problems + [f"{ALL_JOBS_PASSED_JOB} has no needs key"]
    if not needed:
        problems.append("the reader derived no needed job: an empty match would prove nothing")
    if FAN_IN in got:
        problems.append(f"{ALL_JOBS_PASSED_JOB} needs {FAN_IN}, which needs it: a cycle")
    if len(set(got)) != len(got):
        problems.append(f"{ALL_JOBS_PASSED_JOB} lists a job twice: {sorted(got)}")
    missing, extra = sorted(set(needed) - set(got) - unread), sorted(set(got) - set(needed))
    if missing or extra:
        problems.append(f"{ALL_JOBS_PASSED_JOB} needs differ from the jobs that run on a PR: "
                        f"missing {missing}, extra {extra}")
    problems += [f"{name} is needed and its job-level if reads a scope output, so a run that skips it reads red: put that condition "
                 f"in its steps, or end the if in the pr_full clause ({PR_FULL_CONDITION})" for name in sorted(set(scoped) & set(got))]
    return problems


def step_key_problems(step):
    """The action step may not set its own if or continue-on-error: a failed needed job would otherwise read green."""
    return [f"the action step sets {key}:, so a failed needed job could read green"
            for key in STEP_KEYS_BARRED if step_key(step, key) is not None]


def steps_problems(text):
    """all-jobs-passed's steps in order: a checkout pinned to a commit with persist-credentials false, then the action fed
    toJSON(needs)."""
    block = job_block(text, ALL_JOBS_PASSED_JOB)
    if block is None:
        return [f"no {ALL_JOBS_PASSED_JOB} job in checks.yml"]
    steps = step_blocks(steps_part(block))
    if len(steps) != 2:
        return [f"{ALL_JOBS_PASSED_JOB} has {len(steps)} steps, want 2: a pinned checkout, then the action"]
    checkout, fan = steps
    problems = []
    uses = yaml_scalar(step_key(checkout, "uses") or "")
    if not CHECKOUT_PIN.fullmatch(uses):
        problems.append(f"all-jobs-passed's checkout is not pinned to a commit: {uses!r}")
    if step_with(checkout, "persist-credentials") != "false":
        problems.append("all-jobs-passed's checkout keeps its token: persist-credentials must be false")
    if yaml_scalar(step_key(fan, "uses") or "") != ALL_JOBS_PASSED_USES:
        problems.append(f"the second step uses {step_key(fan, 'uses')}, want {ALL_JOBS_PASSED_USES}")
    if step_with(fan, "needs") != TO_JSON:
        problems.append(f"the action gets needs {step_with(fan, 'needs')!r}, want {TO_JSON}")
    problems += step_key_problems(fan)
    return problems


def delta_clauses_off(name, raw):
    """`raw` (with its `${{ }}`) with job `name`'s delta clauses taken off: RECORDS_ONLY_CONDITION followed by DELTA_CLAUSES[name], in
    that order, gives RECORDS_ONLY_CONDITION. checks keeps its run guard before the clauses, `GUARD && (RECORDS_ONLY_CONDITION || clauses)`,
    and gives `GUARD && RECORDS_ONLY_CONDITION`. The ready-run clause comes off first (without_ready). Any other if, and a job with no delta
    clauses, comes back as it is."""
    raw = without_ready(raw)
    clauses = DELTA_CLAUSES.get(name)
    if not clauses:
        return raw
    e = unwrap(raw)
    joined = " || ".join((RECORDS_ONLY_CONDITION, *clauses))
    if e == joined:
        return RECORDS_ONLY_CONDITION
    guard, sep, tail = (e or "").rpartition(" && ")
    if sep and guard and tail == f"({joined})":
        return f"{guard} && {RECORDS_ONLY_CONDITION}"
    return raw


def records_only_if(expr, name):
    """True when a job-level if is the records-only skip alone, or that skip followed by job `name`'s delta clauses (delta_clauses_off).
    check.sh passes the job's skip on a run whose scope job says records_only_skip true, and reads any wider condition as a skip it
    cannot tell from a failure."""
    return unwrap(delta_clauses_off(name, expr)) == RECORDS_ONLY_CONDITION


def shard_records_only_if(expr):
    """True when a shard's job-level if is the draft guard followed by the records-only skip: `(DRAFT GUARD) && RECORDS_ONLY_CONDITION`."""
    inner = drop_condition(unwrap(expr))
    return inner is not None and inner != unwrap(expr) and draft_guard_only(inner)


def off_problems(text):
    """Only a shard job or a macOS job (daily and dispatch only, owner 01:33 CST Nov 16) may stay off all-jobs-passed. A needed job has no job-level if, except scope (its draft rule),
    a Windows full shard (the draft guard), checks (its run condition, checks_if_problems), a job on the R61 push-off list
    whose if is the push guard alone (owner page item 880, 11:53 CST Nov 15), and the records-only skip (RECORDS_ONLY_CONDITION alone,
    or after a shard's draft guard or push guard): check.sh passes the skip it makes, and no wider condition. all-jobs-passed runs on
    a pull_request only, a pull_request always runs a push-guarded job, so its skip is never read there; a shard keeps the draft guard
    beside the push guard. A push-off job may also join the records-only skip, as `(push guard) && RECORDS_ONLY_CONDITION`."""
    jobs = rules_jobs(text)
    needed, off, problems = split_jobs(text)
    for name in off:
        if not shard_base(name) and name not in MACOS_JOBS:
            problems.append(f"{name} is off all-jobs-passed but is not a shard or a macOS job: its job-level if skips it on a PR")
    for name in needed:
        if shard_base(name):
            # R62: a Windows full shard runs on a ready pull request, so it is needed. Its job-level if is the draft guard only.
            rest = job_if_without_records(jobs[name]["if"])
            if name in QUEUE_SHARDS and queue_shard_ok(name, rest):
                continue  # the queue's half of a Windows guard shard starts like its base job: only its suite step skips a pull_request
            if not draft_guard_only(jobs[name]["if"] or "") and not shard_push_off(rest or "") and not shard_records_only_if(jobs[name]["if"]) and not records_only_if(jobs[name]["if"], name):
                problems.append(f"shard {name} is in all-jobs-passed's needs but its job-level if is not the draft guard: "
                                f"{jobs[name]['if']}")
        elif name in PUSH_OFF_JOBS and jobs[name]["if"] is not None and push_off_only(job_if_without_records(jobs[name]["if"])):
            continue  # a listed job (R61 push-off list) with the push guard alone, or with the records-only skip joined: a pull_request runs it, so the rollup needs it and never reads a skip
        elif name in DELTA_CLAUSES and jobs[name]["if"] is not None and not checks_if_problems(job_needs_of(text, name), delta_clauses_off(name, jobs[name]["if"])):
            continue  # checks, its lint family jobs and the Debt retire job run on any shard result and skip only when scope did not succeed, which all-jobs-passed already reads red; their delta clauses only run them more
        elif name != "scope" and jobs[name]["if"] is not None and not records_only_if(jobs[name]["if"], name):
            problems.append(f"{name} is needed and keeps a job-level if: all-jobs-passed reads its skip as red, "
                            "so its scope condition belongs in its steps")
    return problems


UNREAD_SKIPS = "scope-skips is set, but no value can be read"


def scope_skips_raw(text):
    """The scope-skips input of all-jobs-passed's action step as written (comment removed), or None when the job, the step or the
    input is missing. The value may sit on the key's line, on the next, deeper one, or in a `>` or `|` block, and the key may be quoted. A step
    that sets the key in any other way gives UNREAD_SKIPS, which is not JSON, so it is refused and never read as no input. The one reader of the input: the
    lint and actions/push-skip/push-skip.py both call it."""
    block = job_block(text, ALL_JOBS_PASSED_JOB)
    raw = None
    for step in step_blocks(steps_part(block)) if block is not None else []:
        uses = yaml_scalar(step_key(step, "uses") or "")
        if uses == ALL_JOBS_PASSED_USES or uses.partition("@")[0] == REMOTE_ACTION:
            raw = skips_value(step)
    return raw


def skips_value(step):
    """One step's scope-skips value as scope_skips_raw gives it."""
    m = re.search(r"""^          (["']?)scope-skips\1[ \t]*:[ \t]*(.*?)[ \t]*$""", step, re.M)
    if m:
        value = m.group(2)
        if re.fullmatch(r"[>|][-+0-9]*", yaml_scalar(value)):  # a block: its deeper lines are the value, a `#` in them included
            return re.match(r"(?:\n(?: {11,}.*| *)(?=\n|$))*", step[m.end():]).group(0).strip() or UNREAD_SKIPS
        if not value or value.startswith("#"):
            lines = (ln for ln in step[m.end():].split("\n")[1:] if ln.strip() and not ln.lstrip().startswith("#"))
            line = next(lines, "")
            value = line.strip() if line.startswith(" " * 11) else ""
        return yaml_scalar(value) if value else UNREAD_SKIPS
    return UNREAD_SKIPS if re.search(r"""scope-skips["']?[ \t]*:""", re.sub(r"(?m)(^|[ \t])#.*$", "", step)) else None


def scope_skips_map(text):
    """The jobs the scope-skips input names, each with its non-empty flag list. Empty when the input is missing, is not JSON or is not
    one object, and a name whose value is not a non-empty list is left out: the same entries check.sh reads, so nothing is named that
    all-jobs-passed would not pass."""
    raw = scope_skips_raw(text)
    try:
        got = json.loads(raw) if raw else None
    except ValueError:
        return {}
    if not isinstance(got, dict):
        return {}
    return {name: flags for name, flags in got.items() if isinstance(flags, list) and flags}


def scope_skips_problems(text, required=True):
    """all-jobs-passed's scope-skips input names exactly the needed jobs whose job-level if ends in the fast-PR condition (reads_pr_full), each
    with the one flag pr_full: check.sh passes a skipped job on any entry, and reads a records-only run as green only when the input is set.
    A named job with no clause would skip with nothing to decide it. A needed job with the clause and no entry would skip red on a queued pull request.
    With `required` False (a child), a missing input reads as '{}'."""
    block = job_block(text, ALL_JOBS_PASSED_JOB)
    if block is None:
        return [f"no {ALL_JOBS_PASSED_JOB} job in checks.yml"]
    raw = scope_skips_raw(text)
    if not raw and not required:
        raw = "{}"
    if raw is None:
        return ["all-jobs-passed has no scope-skips input, so a records-only run reads red; set it to '{}'"]
    try:
        got = json.loads(raw)
    except ValueError:
        return [f"scope-skips is not JSON: {raw!r}"]
    if not isinstance(got, dict) or not all(isinstance(v, list) for v in got.values()):
        return [f"scope-skips is not one object of job: [flag, ...]: {raw!r}"]
    jobs = all_jobs(text)
    needed = set(needs_of(block) or [])
    carrying = {name for name in needed if reads_pr_full(jobs.get(name, {}).get("if"))}
    problems = []
    for name in sorted(got):
        if got[name] != [PR_FULL_FLAG]:
            problems.append(f"scope-skips names {name} with {got[name]}, want [{PR_FULL_FLAG!r}]: the fast-PR form is its only scope skip")
        elif name not in needed:
            problems.append(f"scope-skips names {name}, which all-jobs-passed does not need")
        elif name not in carrying:
            problems.append(f"scope-skips names {name}, but its job-level if does not end in the fast-PR clause ({PR_FULL_CONDITION}): it would skip with nothing to decide it")
    problems += [f"{name} carries the fast-PR clause but scope-skips does not name it: a queued pull request reads its skip as red" for name in sorted(carrying - set(got))]
    return problems


def scope_if_problems(text):
    """scope runs on every event, a draft PR included (the draft run is the fast-PR form: pr_full false skips the heavy jobs, and the lint family runs the ready checks, decision lanes-run-no-full-ci-job).
    all-jobs-passed has its own draft skip."""
    job = all_jobs(text).get("scope")
    if job is None or job["if"] is None:
        return ["scope has no if: a daily run that the skip job skipped would run every job"]
    expr = yaml_scalar(job["if"])
    try:
        problems = []
        if not eval_if(expr, "pull_request", "true", draft=False):
            problems.append("scope skips a ready PR")
        if not eval_if(expr, "pull_request", "true", draft=True):
            problems.append("scope skips a draft PR: the draft run would run no ready check")
        if not eval_if(expr, "push", "false"):
            problems.append("scope skips a push")
        return problems
    except Exception as ex:
        return [f"scope if is unreadable ({ex!r}): {expr}"]


def ci_done_problems(text):
    """ci-done needs all-jobs-passed, so a red all-jobs-passed posts the comment."""
    block = job_block(text, FAN_IN)
    if block is None:
        return [f"no {FAN_IN} job in checks.yml"]
    if ALL_JOBS_PASSED_JOB not in (needs_of(block) or []):
        return [f"{FAN_IN} does not need {ALL_JOBS_PASSED_JOB}: a red all-jobs-passed would post no comment"]
    return []


def all_problems(text):
    return (shape_problems(text) + needs_problems(text) + steps_problems(text) + off_problems(text)
            + scope_skips_problems(text) + scope_if_problems(text) + ci_done_problems(text) + short_run_problems(text))


def triggers_on(text, event):
    """True, False or None (unreadable) for "the workflow has an `event` trigger". An `on:` of a shape ci_triggers cannot read is
    True when that block names the event, else None."""
    from workflow_steps import ci_block, ci_triggers, uncommented  # the one home of the trigger reader
    bare = "\n".join(uncommented(text))
    events = ci_triggers(bare)
    if events is not None:
        return event in events
    inline, body = ci_block(bare, "on") or ("", [])
    return True if re.search(rf"\b{event}\b", "\n".join([inline, *body])) else None


def child_if_problems(block, queued=False, pushed=True):
    """A child's all-jobs-passed if: on one line, only ROLLUP_ATOMS, and judged by meaning. It holds always(), since without it
    GitHub skips the job when a needed job fails, and a skipped required check reads green. It is true on a ready PR, and on a
    merge_group when `queued` (the workflow has that trigger). It is false on a draft PR unless draft_unqueued is 'false', and on
    a push when `pushed`."""
    name = f"{ALL_JOBS_PASSED_JOB} if"
    line = re.search(r"^    if:[ \t]*(.*)$", block, re.M)
    if line:
        after = next((ln for ln in block[line.end():].split("\n")[1:] if ln.strip() and not ln.lstrip().startswith("#")), "")
        if line.group(1).startswith((">", "|")) or after.startswith(" " * 5):
            return [f"{name} runs over more than one line, and GitHub reads each one: write it on one line"]
    raw = job_key(block, "if")
    if not raw:
        return [f"{ALL_JOBS_PASSED_JOB} has no if: without always() a red needed job would skip it, and a skip reads green"]
    expr = raw[3:-2] if raw.startswith("${{") and raw.endswith("}}") else raw
    if not ROLLUP_TOKENS.fullmatch(expr):
        return [f"{name} holds more than the rules read: {raw}. Only these may stand there: {'; '.join(ROLLUP_ATOMS)}. Join them "
                "with &&, ||, ! and parentheses, and put a comparison that follows ! in parentheses"]
    problems = [] if "always()" in expr else [f"{name} lacks always(): GitHub skips it when a needed job fails, and a skip reads green"]
    outputs = ("true", "false", "")  # draft_unqueued: the one scope output the atoms read
    # (event, draft, the value wanted, the outputs it must hold for, what is wrong otherwise)
    arms = [("pull_request", False, True, outputs, "false on a ready pull_request"),
            ("pull_request", True, False, ("true", ""), "true on a draft pull_request (only needs.scope.outputs.draft_unqueued == 'false' may start it on one)")]
    arms += [("push", False, False, outputs, "true on a push")] * pushed
    arms += [("merge_group", False, True, outputs, "false on a merge_group, which the workflow triggers on: the queue would read a skip as green")] * queued
    try:
        return problems + [f"{name} is {wrong}" for event, draft, want, outs, wrong in arms
                           if any(bool(eval_value(expr, event, "", draft=draft, values={"draft_unqueued": out})) != want for out in outs)]
    except Exception as ex:
        return problems + [f"{name} is unreadable ({ex!r}): {raw}"]


def child_fast_pr_problems(text):
    """A child's fast-PR form: no needed job reads pr_full in another form."""
    jobs = all_jobs(text)
    problems = []
    for name in sorted(set(needs_of(job_block(text, ALL_JOBS_PASSED_JOB)) or [])):
        expr = jobs.get(name, {}).get("if")
        if expr and f"needs.scope.outputs.{PR_FULL_FLAG}" in expr and not reads_pr_full(expr):
            problems.append(f"{name} reads {PR_FULL_FLAG} in another form than the fast-PR clause at the end of its if "
                            f"({PR_FULL_CONDITION}): a failed scope would skip it")
    return problems


UNREAD_WITH = f"{ALL_JOBS_PASSED_JOB}: the with: of the {REMOTE_ACTION} step cannot be read"


def plain_jobs(text):
    """`text` in the form all_jobs reads: LF line ends, no quotes or comment on a job line, and each job-level if: on one line."""
    lines = text.replace("\r\n", "\n").split("\n")
    out, at = [], 0
    while at < len(lines):
        line = lines[at]
        at += 1
        key = re.fullmatch(rf"  ({ANY_JOB_KEY}){JOB_LINE_END}", line)
        condition = re.fullmatch(r"    if:(?:[ \t]+(.*?))?[ \t]*", line)
        if key:
            line = "  %s:" % key.group(1).strip("\"'")
        elif re.fullmatch(r"jobs:[ \t]+#.*", line):
            line = "jobs:"
        elif condition:
            under = list(itertools.takewhile(lambda later: not later.strip() or later.startswith("     "), lines[at:]))
            at += len(under)
            head = drop_comment(condition.group(1) or "")
            value = block_scalar(head, under, 5)
            if value is None:
                value = " ".join(filter(None, (drop_comment(part.strip()) for part in [head, *under])))
            else:
                value = value.replace("\n", " ").strip()
                if value[:1] in ("'", '"'):  # a block's text is no quoted scalar: keep yaml_scalar off its first string
                    value = "${{ %s }}" % value
            line = "    if: %s" % value
        out.append(line)
    return "\n".join(out)


def scope_starts(expr):
    """True when some value of the scope outputs that `expr`, a job-level if, reads starts its job on a ready pull_request."""
    names = sorted(set(re.findall(r"needs\.scope\.outputs\.(\w+)", expr)))
    values = dict.fromkeys(["true", "false", "", "other", *re.findall(r"'([^']*)'", expr)])
    return bool(names) and any(eval_value(expr, "pull_request", "true", results=AllSucceeded(), values=dict(zip(names, picked)))
                               for picked in itertools.product(values, repeat=len(names)))


def child_scoped(text):
    """The jobs split_jobs calls off, with every scope output 'true', that another value of a scope output starts. A child's
    scope job may write any value. split_jobs read each of these ifs, so none raises here."""
    jobs = rules_jobs(text)
    return [name for name in split_jobs(text)[1]
            if scope_starts(readable(yaml_scalar(jobs[name]["if"]).replace(RECORDS_ONLY_CONDITION, "'on' != 'off'")))]


def child_action_steps(block):
    """[(ref, step)] of each step of a job block that uses the shared action, comments cut."""
    steps = step_blocks(steps_part("\n".join(uncommented(block or ""))))
    uses = [(yaml_scalar(step_key(st, "uses") or ""), st) for st in steps]
    return [(u.partition("@")[2], st) for u, st in uses if u.partition("@")[0] == REMOTE_ACTION]


def child_action_problems(block):
    """One step uses the shared action at @stable, fed toJSON(needs). Any other ref is red."""
    ours = child_action_steps(block)
    if len(ours) != 1:
        return [f"{ALL_JOBS_PASSED_JOB} has {len(ours)} steps that use {REMOTE_ACTION}, want 1"]
    ref, step = ours[0]
    problems = []
    if ref != ACTION_REF:
        problems.append(f"{REMOTE_ACTION} is pinned to {ref!r}, want @{ACTION_REF}")
    inputs = step_inputs(step)
    needs = None if inputs is None else inputs.get("needs", "")
    if needs is None:
        problems.append(UNREAD_WITH)
    elif "".join(needs.split()).lower() != "".join(TO_JSON.split()).lower():
        problems.append(f"the action gets needs {needs!r}, want {TO_JSON}")
    return problems + step_key_problems(step)


def child_problems(text):
    """The generic rules for a child repo's workflow that pins the shared action."""
    text = text.replace("\r\n", "\n")  # the readers match on LF line ends
    block = job_block(text, ALL_JOBS_PASSED_JOB)
    if block is None:
        return [f"no {ALL_JOBS_PASSED_JOB} job in the workflow"]
    # An unreadable `on:` proves no queue, and does not prove there is no push.
    queued, pushed = triggers_on(text, "merge_group") is True, triggers_on(text, "push") is not False
    plain = plain_jobs(text)
    return (child_if_problems(block, queued, pushed) + needs_problems(plain, child_scoped(plain)) + child_action_problems(block)
            + scope_skips_problems(plain, required=False) + child_fast_pr_problems(plain))


def child_unread(text):
    """The child_problems lines that say a part of the file was not read: unknown, never a gap."""
    return {UNREAD_WITH, *split_jobs(plain_jobs(text))[2]}.intersection(child_problems(text))


def check_workflow(path, rules=child_problems):
    """Print each problem `rules` finds in the file's text (the child rules, or all_problems for this repo's own checks.yml).
    Exit 1 on any, 0 when clean, 2 when the file cannot be read."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError) as ex:
        print(f"cannot read {path}: {ex}")
        sys.exit(2)
    problems = rules(text)
    for problem in problems:
        print(problem)
    sys.exit(1 if problems else 0)


def workflow_text(path):
    """The workflow's text with LF line ends, or exit 2 when it cannot be read."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read().replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError) as ex:
        print(f"cannot read {path}: {ex}")
        sys.exit(2)


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    if len(sys.argv) == 3 and sys.argv[1] == "--workflow":
        check_workflow(sys.argv[2])
    if len(sys.argv) == 3 and sys.argv[1] == "--short-run-jobs":
        # check.sh reads the names here, from the calling workflow, so no list is copied (rule building-allow-list-is-the-constant).
        import json
        print(json.dumps(short_run_jobs(workflow_text(sys.argv[2]))))
        sys.exit(0)
    print("usage: all_jobs_passed_rules.py --workflow PATH | --short-run-jobs PATH")
    sys.exit(2)
