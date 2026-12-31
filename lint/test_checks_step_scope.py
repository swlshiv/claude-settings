"""Pins the scope condition on the `checks` job's steps (lane ci-skip-untouched-steps, slice 2).

ci-scope.sh sets `code` false for a change that touches only .md files. A step that reads no .md file takes the scope condition
`needs.scope.outputs.code == 'true'`, with no event fallback, so a docs-only pull request skips it, and so does a push whose flag is
false. A step that reads a .md file stays unscoped. The step lists are the audit of main's checks.yml when this was written, by step name.

Pinned here:
  1. each NO-MD and NAMES-ONLY step carries the scope condition, exactly.
  2. each MUST-STAY-UNSCOPED step has no scope output in its `if:` (the suites term aside), and each PR-only step keeps its own `if:`.
  3. each MAIN_STEPS name is a step of the checks job (no rename or drop), and a step outside MAIN_STEPS reads no scope output
     but the records-only skip and its own suites term (SuiteStepsNameTheirOwnSuite).
  4. a docs-only pull request leaves `code` false, skips each scoped step, and leaves STE lint running.
     The fail-safe flags are not repeated: lint/test_ci_scope.py pins them in Scope.test_push_schedule_and_dispatch_run_everything_even_for_docs,
     Scope.test_unreadable_diff_runs_everything, and Scope.test_merge_change_turns_the_merge_job_on (a .py change sets code).
  5. the entry file of each scoped step names no tracked .md file, unless ALLOWED lists that name with a reason.
  6. no file a scoped step reaches at any distance reads test_guard.py or a tracked .md file
     (TRANSITIVE_MD_READERS), unless TRANSITIVE_ALLOWED lists that name for the file with a reason.
  7. each doc step (DOC_STEPS) carries the scope condition of its doc groups, one constant per group set, and the .md names
     its entry names are under a doc flag its `if:` reads (ALLOWED names aside).
  8. a docs-only change runs exactly the doc steps that list its group, or `any`, with no other step's change. A records-only
     merge queue run or push leaves out, of those, the steps whose suite is in RECORD_FREE_SUITES (DocsOnlyQueueRunSteps).
  9. the long steps the hang stop wraps (HangStopWrap): each runs its command through bin/verdict, keeps its env, and sets its
     full-log switch to 1; its hang stop is the 600 s default. No job or step in any workflow or action sets a time cap, the
     Windows jobs and the mutation jobs included (decision time-limits-end-hangs-only).
  10. each mutation shard job (MutateVerdictCache) keeps its saved verdicts across a rerun of the same run: a restore step before
     its shard step and a save step after it, on the folder the shard step names under runner.temp.

Steps are read by lint/workflow_steps.py. The `if:` evaluator is eval_if in lint/test_windows_split.py.
Item 5 reads the entry file only. Item 7 reads each name as md_names_reached reads it: a whole path, or the constant
arguments of an os.path.join, so join(ROOT, "docs", "decisions", "x.md") reads docs/decisions/x.md. A leading `..` segment
is folded, so join(HERE, "..", "docs", "x.md") reads docs/x.md. A join through pathlib `/` or an f-string is not read: a
stated limit. Item 6 follows imports
and read calls (open, run, join and the like), so a read one or two files down is seen. A comment names nothing in Python.
"""
import ast
import itertools
import json
import os
import posixpath
import re
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import workflow_steps as ws  # noqa: E402  the one home of the step parser
from test_ci_scope import DOC_CASES, DOC_FLAGS, doc_groups, step_runs, suite_steps, run as scope_run  # noqa: E402  ci-scope.sh run in a temp repo, the doc groups, the step `if:` reader, the suite-step reader
from test_windows_split import (  # noqa: E402  the one home of the `if:` evaluator, the scope conditions and the doc condition builder
    NO_MD_SCOPE_CONDITION, SCOPE_DOC_ANY, SCOPE_DOC_DECISIONS, SCOPE_DOC_DECISIONS_MAP_OTHER, SCOPE_DOC_DECISIONS_OTHER,
    SCOPE_DOC_DECISIONS_RULES, SCOPE_DOC_DECISIONS_RULES_OTHER, SCOPE_DOC_DECISIONS_RULES_SKILLS, SCOPE_DOC_DECISIONS_RULES_SKILLS_OTHER, SCOPE_DOC_RULES,
    SCOPE_DOC_RULES_AGENTS, SCOPE_DOC_SKILLS,
    SCOPE_DOC_SKILLS_AGENTS,
    SCOPE_DOC_SKILLS_DECISIONS, SCOPE_DOC_SKILLS_OTHER, doc_scope_condition, drop_condition, eval_if, job_if_without_records, keep_running_off,
    run_lines, suite_names, unwrap, LINUX_SUITES, RECORDS_ONLY_CONDITION, eval_value)
from test_windows_split import PUSH_RULING, top_level_conjuncts, top_level_disjuncts, yaml_scalar  # noqa: E402  the one home of the splitters, the scalar reader and the ruling
from test_windows_split import INSTALL_CMD, INSTALL_SHARD_VAR, MACOS_GUARD, MACOS_SLICE_ENV, VERDICT_FULL_LOG_VAR, VERDICT_RUN, all_jobs, windows_jobs  # noqa: E402  the wrapped steps' commands and env, the verdict prefix, the job readers
from test_windows_split import MUTATE_JOBS, CAP_75_JOBS  # noqa: E402  the eight mutation shard jobs, in shard order (shard i/8 runs in job i); the 28 jobs that held the 75-minute cap
from test_windows_split import LINT_FAMILY  # noqa: E402  the lint family: merge.lintJobs of .github/stamp.json (checks, checks-2, checks-3)
from test_windows_split import drop_suites_term, doc_suite_scope  # noqa: E402  the one home of the suites term's reading (the readers take it off), and the doc suite's `if:`
from test_ci_scope import runs_suite  # noqa: E402  the one home of the test-suite step reader (SUITE_CMD: a step that runs a test_*.py file)
from test_hang_shell import WRAPPER, job_default_shell, top_default_shell  # noqa: E402  the one home of the hang shell's shell-line readers
from test_ci_scope import suite_paths  # noqa: E402  the suite path of a step (the suites term itself is read by SUITES_TERM_READ)
from test_ci_scope import UNMAPPED_RECORDS, record_folders, whole_tree_suites  # noqa: E402  the unmapped records, the record folders, the selector's lists

ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "merge"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import merge  # noqa: E402  the one home of the ready pass's job split (merge.ready_job_groups, READY_JOB_PREFIX)
from guard_paths import WORKFLOW_COMMAND_SPLIT  # noqa: E402  the one home of a shell command split (hooks/guard_paths.py)
WORKFLOW = ".github/workflows/checks.yml"
JOB = "checks"
# The old checks job split into the lint family and the two suite jobs. The lint family is read from merge.lintJobs, so a job
# that moves into it is covered here too.
SPLIT_JOBS = (*LINT_FAMILY, *ws.LINUX_HOOK_JOBS, "checks-rest", "checks-rest-2", "checks-rest-3")
# Suites of the split jobs that run in a job outside SPLIT_JOBS, whose other steps are not of the split. Each is read with the
# split jobs' steps, by its name, in the job that holds it.
GUESTS = {"checks-merge-git-2": ("Mutation verdict fixture suite", "Mutation replay fixture suite"),
          "checks-install-checkout": ("Waiting page view fixture suite",)}


def split_steps(text):
    """(job, step block) for each step of the split jobs, then each guest step of each GUESTS job."""
    out = []
    for job in (*SPLIT_JOBS, *GUESTS):
        block = ws.job_block(text, job)
        if block is not None:
            out += [(job, st) for st in ws.step_blocks(block) if job not in GUESTS or identity(st) in GUESTS[job]]
    return out
PR_ONLY_IF = "${{ github.event_name == 'pull_request' }}"
# The same if, narrowed by one lint flag that ci-scope.sh sets (step ci-skip-untouched-steps slice 1).
PR_ONLY_LINT_IF = re.compile(r"^\$\{\{ github\.event_name == 'pull_request' && needs\.scope\.outputs\.lint_\w+ == 'true' \}\}$")
STE_LINT = "STE lint"
DOC = "docs/decisions/x.md"
# The Linux jobs whose steps a push run reads: the checks job and its split, and the guard and shoot jobs. The mutate-guard jobs and
# mutation-report stay out: their job-level `if:` skips every push (`github.event_name != 'push'`), so no push run reads a step of theirs.
LINUX_SUITE_JOBS = (*LINT_FAMILY, *ws.LINUX_HOOK_JOBS, "checks-rest", "checks-rest-2", "checks-rest-3", "checks-guard", "checks-guard-2", "checks-guard-3", "checks-guard-4",
                    "checks-fixtureless", *GUESTS, "checks-shoot", "checks-waiting-page", "checks-page-2")
FALLBACK = "github.event_name != 'pull_request'"

# The audit's NO-MD steps: each reads no .md file at run time, so each takes the scope condition.
# copy-of: .github/workflows/checks.yml: the step table that the checks step scope suite keeps each name in the workflow
NO_MD = [
    'Config watch fixture suite',
    'Config watch fast-exit suite',
    'Claude Code compaction check fixture suite',
    'Decision watch fixture suite',
    'Prose judge fixture suite',
    'Send fill fixture suite',
    'Refusal note fixture suite',
    'Refusal note agent row suite',
    'Refusal note route row suite',
    'Question form option-key gap suite',
    'Question form option-label suite',
    'Question form letters-frozen suite',
    'Question form placeholder suite',
    'Remove-prompt answer fixture suite',
    'Local time line fixture suite',
    'CI wake-up fixture suite',
    'Feedback inbox fixture suite',
    'Waiting export check suite',
    'Page link check suite',
    'Git mailbox suite',
    'Compile queue CPU log suite',
    'No-window helper fixture suite',
    'Session gh login hook suite',
    'Session gh login plain-line suite',
    'Tree export symlink fixture suite',
    'Auto-mode allow entry suite',
    'Stall watch fixture suite',
    'Stall watch stop suite',
    'Stall watch mask suite',
    'Simulator boot-record fixture suite',
    'Start check suite',
    'Quiet child report suite',
    'Session setup suite',
    'Directory before a segment suite',
    'Push closing paren suite',
    'Refusal settle fixture suite',
    'Stop-hook triage hold suite',
    'Stop-hook refusal log suite',
    'Stop-hook question route suite',
    'Stop-hook placeholder suite',
    'Stop-hook page writer suite',
    'Stop-hook stamped copy suite',
    'Stop-hook route row falsifier suite',
    'Stop-hook hand-off cite suite',
    'Stop-hook model line suite',
    'Stop-hook sheet check suite',
    'Item search tool suite',
    'Clause parser suite',
    'Stop-hook landing fixture suite',
    'Stop-hook notification markup suite',
    'Stop-hook relay turn suite',
    'Quiet report mark suite',
    'Ruling home fixture suite',
    'Ruling census fixture suite',
    'Ruled store fixture suite',
    'Guard log report fixture suite',
    'Pace numbers fixture suite',
    'Zero-case runs suite',
    'Suites have main suite',
    'Suites have main check',
    'Guard outcome claims fixture suite',
    'Verdict runner fixture suite',
    'Native check poster fixture suite',
    'Simulator boot action fixture suite',
    'Wait-pid helper fixture suite',
    'Wait-until helper fixture suite',
    'Hook-cap-test classify fixture suite',
    'Hook text helper fixture suite',
    'Cut list helper fixture suite',
    'Red-run refusal reason fixture suite',
    'Cut lists fixture suite',
    'Outline helper fixture suite',
    'sim-lease fixture suite',
    'Fixture copy helper suite',
    'Test-run signing opt-out fixture suite',
    'Debt notes union merge fixture suite',
    'all-jobs-passed job list check',
    'all-jobs-passed job list fixture suite',
    'Scope detector fixture suite',
    'install.sh shard pins suite',
    'Mutation report-mode fixture suite',
    'Hook platform exit fixture suite',
    'Hook dup-name fixture suite',
    'Stand-in signature fixture suite',
    'Stand-in signature check',  # walks the repo and parses .py files only: no .md at run time
    'Test temp helper fixture suite',  # reads lint/_test_temp.py and lint/test_test_temp.py only: no .md at run time
    'Tests set config fixture suite',  # reads lint/check_tests_set_config.py and .py test files only: no .md at run time
    'Merge config layout fixture suite',  # reads .github/stamp.json and its own file only: no .md at run time
    'Tests set config check',  # walks the repo and parses test_*.py files only (no .md read). It names no file, so not NAMES_ONLY
    'Plan refuter fixture suite',
    'Added files fixture suite',
    'Copy finder fixture suite',
    'Time-pinned finder fixture suite',
    'Hook dup-name check',
    'Label once fixture suite',
    'Spot check pack fixture suite',  # reads lint/spot_check_pack.py and its own fixtures only: no .md at run time
    'Repo colour fixture suite',
    'Waiting page staleness fixture suite',
    'Waiting page splice fixture suite',
    'Waiting page view fixture suite',
    'Waiting page store writer suite',
    'Waiting page grant check suite',
    'Waiting page grant answer-label suite',
    'Waiting page grant held suite',
    'Waiting page question source suite',
    'Artifact cite fixture suite',
    'Roadmap builder fixture suite',
    'Layout readers hold no record path',
    'Shared resource declaration fixture suite',
    'iPhone mockup check fixture suite',
    'Unknown-read contract fixture suite',
    'Python 3.9 floor check',
    'Playwright setup action suite',
    'Phone install action suite',
    'Full run once action suite',
    'Mutant anchor census',
    'Mutant anchor census fixture suite',
]

# The audit's NAMES-ONLY steps: each names a file, or copies only hooks/ and lint/ files, which already set `code`.
NAMES_ONLY = [
    'Windows split suite',
    'Hook stub check',
    'Cut list check',
]

# The audit's MUST-STAY-UNSCOPED steps: each reads a .md file at run time, or is not audited yet (fail safe), so each stays unscoped.
# The doc steps are not listed here: DOC_STEPS below gives each one the scope condition of the doc groups it reads.
# copy-of: .github/workflows/checks.yml: UnscopedAndPrOnlySteps.test_each_must_stay_unscoped_step_reads_no_scope_output fails when a name leaves the workflow
MUST_STAY_UNSCOPED = [
    'Skill model rows check',
    'Precompact handoff fixture suite',
    'Handoff wave-2 fixture suite',
    'Daily note fixture suite',
    'Layout fixture suite',
    'Mod version fixture suite',
    'Mod version bump',
    'Code check',
    'Workflow supply-chain audit (zizmor)',
    'Debt retire fixture suite',
    'Comment narration fixture suite',
    'Ruling kind fixture suite',
    'Checks step scope suite',  # names tracked .md files as data; a docs-only rename would turn main red if it carried the scope condition
    'Scratchpad owner fixture suite',  # runs test_guard.py, whose section files read skills/impeccable/SKILL.md
    'Guard wrappers fixture suite',  # runs test_guard.py through drive_test_guard
    'Touched-test selector fixture suite',  # its section-filter cases run test_guard.py, which opens skills/impeccable/SKILL.md while it loads tests/guard/s25010-impeccable.py
    'Skill model rows fixture suite',  # its checks job step has no `if:` (test_check_skill_model_rows.py pins it)
    'Project-ops roles check',  # reads the session-tiers record and the project-ops templates at run time (audit hook, run-time open)
    'Project-ops roles fixture suite',  # its real-repo case reads the same record and templates at run time
    'Reply judge fixture suite',  # reads CLAUDE.md at run time (hooks/test_reply_judge.py), so a CLAUDE.md-only pull request must run it
    'Judge failure alert contract suite',  # its reply row runs hooks/reply_judge.py, which reads CLAUDE.md at run time, so a CLAUDE.md-only pull request must run it
    'Nightly skip fixture suite',  # not audited yet, so it stays unscoped (fail safe)
    'Proc env read suite',  # not audited yet, so it stays unscoped (fail safe)
    'Stable workflow move job suite',  # not audited yet, so it stays unscoped (fail safe)
    'Hook stub fixture suite',  # copies hooks/precompact_handoff_prompt.md into its fixture tree (audit hook, run-time open)
    'Record slug fixture suite',  # copies hooks/precompact_handoff_prompt.md into its fixture tree (audit hook, run-time open)
    'Red-run trailer fixture suite',  # copies hooks/precompact_handoff_prompt.md into its fixture tree (audit hook, run-time open)
    'Branch sweep fixture suite',  # not audited for .md reads, so it stays unscoped (fail safe)
    'Shared names suite',  # copies hooks/precompact_handoff_prompt.md into its fixture tree (audit hook, run-time open)
    'Guard probe helper fixture suite',  # copies hooks/precompact_handoff_prompt.md into its fixture tree (audit hook, run-time open)
    'Job runner fixture suite (bin/ci-job)',  # copies hooks/precompact_handoff_prompt.md into its fixture tree (audit hook, run-time open)
    'Deny checks never raise suite (shard 1 of 2)',  # opens hooks/precompact_handoff_prompt.md at run time (audit hook, run-time open)
    'Deny checks never raise suite (shard 2 of 2)',  # opens hooks/precompact_handoff_prompt.md at run time (audit hook, run-time open)
    'Mutation JS engine fixture suite',  # not audited: a multi-line, node or bash run that the in-process audit hook could not watch (fail safe)
    'Mutation replay fixture suite',  # not audited: a multi-line, node or bash run that the in-process audit hook could not watch (fail safe)
    'Mutation CI report fixture suite',  # not audited: a multi-line, node or bash run that the in-process audit hook could not watch (fail safe)
    'Record stamp engine fixture suite',  # not audited: a multi-line, node or bash run that the in-process audit hook could not watch (fail safe)
    'Scanner trap suite',  # not audited: a multi-line, node or bash run that the in-process audit hook could not watch (fail safe)
    'Record stamp action fixture suite',  # not audited: a multi-line, node or bash run that the in-process audit hook could not watch (fail safe)
]

# The doc steps. Each reads the doc groups listed (ci-scope.sh's doc_<group> flags), so its `if:` is the scope condition of those
# groups. A step whose read is wider than its groups, or not verified, takes ("any",): it runs on every docs-only pull request.
# Each entry script is read to pin its groups. Not pinned here, and left in MUST_STAY_UNSCOPED as on main:
#   'Mod version fixture suite' and 'Mod version bump': the map gives them code and doc_other, but their reads are mods/ paths.
#   'Skill model rows check': its `if:` stays absent (test_check_skill_model_rows.py pins it).
# copy-of: .github/workflows/checks.yml: DocStepScopeConditions.test_each_doc_step_carries_the_scope_condition_of_its_groups fails when a name leaves the workflow
DOC_STEPS = {
    # One group.
    'SendMessage state fixture suite': ("decisions",),
    'Stop-hook owner-safe reason suite': ("decisions",),
    'Settings matcher fixture suite': ("decisions",),
    'Session start notice suite': ("decisions",),  # its test class SessionStartRolePickTests reads docs/decisions/session-tiers.md
    'Stop-hook review-record fixture suite': ("rules",),
    'Call judge fixture suite': ("rules",),  # reads output-styles/shiv-stylisms.md at run time (REAL_STYLE, the reply-judge rule text)
    'Landed-directory manifest agreement': ("skills",),
    'project-ops skill scaffold suite': ("skills",),
    'ios-apps skill starter suite': ("skills",),
    'Lease file suite': ("skills",),  # hooks/test_lease.py reads skills/project-ops/templates/operating-model.md
    # Several groups.
    'Agent brief fixture suite': ("rules", "agents"),
    'Blind brief fixture suite': ("skills", "agents"),
    'Git mailbox wait suite': ("skills", "decisions"),
    'Stop-hook cannot-claim suite': ("decisions", "rules"),  # its slug check stats docs/decisions/<id>.md (lint/report_guard.py _names_rule_id)
    'Rule audit fixture suite': ("decisions", "rules", "skills", "other"),  # it and the audit read probes.md, the ci-hygiene skill and the debts README
    'Rule mechanization audit': ("decisions", "rules", "skills", "other"),
    'Route judge measure fixture suite': ("decisions", "rules", "other"),
    'Landed-directory check fixture suite': ("skills", "decisions"),  # HelperHomeRecordTests reads the helper-home decision record
    'Artifact cite check': ("decisions", "other"),
    'Waiting page park relay prose suite': ("skills", "other"),
    'Map check': ("decisions", "map", "other"),  # reads the map pages and debt records; map.config.json sets no decisionsDir, so no decision record is read
    # Reads the three Markdown copies of the widening definition and the decision question-form (lint/test_widening_copies.py).
    'Widening copies suite': ("decisions", "rules", "skills"),
    # Any .md: the read is wider than the groups above, or not verified.
    # Its children stand in an empty folder, and it opens docs/decisions/agent-model-cap.md and four files of agents/.
    # Its group stays "any": a narrower one would change what a draft runs.
    'Stop-hook guard fixture suite (shard 1 of 2)': ("any",),
    'Stop-hook guard fixture suite (shard 2 of 2)': ("any",),
    'Glossary homes and avoided names': ("any",),  # reads every home (decisions, rule anchors, agents, debts) and any .md path
    'Glossary fixture suite': ("any",),
    'STE lint': ("any",),
    'STE lint action fixture suite': ("any",),
    'Retired names, one word per meaning': ("any",),
    'Retired names fixture suite': ("any",),
    'Retired repo fixture suite': ("any",),
    'Record slug length': ("any",),
    'Cost line pins': ("any",),
    'Prompt rule-id lint': ("any",),
    'Cost line pin fixture suite': ("any",),
    'Prompt rule-id fixture suite': ("any",),
    'Hook catalog fixture suite': ("any",),
    'Hook catalog check': ("any",),
    'Decisions on a concept page': ("any",),
    'Pages script fixture suite': ("any",),
    'Stale prose check fixture suite': ("any",),
    'Compliance probes fixture suite (shard 1 of 4)': ("any",),
    'Compliance probes fixture suite (shard 2 of 4)': ("any",),
    'Compliance probes fixture suite (shard 3 of 4)': ("any",),
    'Compliance probes fixture suite (shard 4 of 4)': ("any",),
    'Now-central helper fixture suite': ("any",),
    'Python 3.9 floor fixture suite': ("any",),
    'Silent undo fixture suite (shard 1 of 4)': ("any",),
    'Silent undo fixture suite (shard 2 of 4)': ("any",),
    'Silent undo fixture suite (shard 3 of 4)': ("any",),
    'Silent undo fixture suite (shard 4 of 4)': ("any",),
    'Question form fixture suite': ("any",),
    'Agent and skill model floor': ("any",),
    'Agent and skill model floor fixture suite': ("any",),
    'Agent push form fixture suite': ("any",),
}

# One constant per distinct group set of DOC_STEPS (lint/test_windows_split.py builds each one from its groups).
SCOPE_OF = {
    frozenset(["any"]): SCOPE_DOC_ANY,
    frozenset(["decisions"]): SCOPE_DOC_DECISIONS,
    frozenset(["rules"]): SCOPE_DOC_RULES,
    frozenset(["skills"]): SCOPE_DOC_SKILLS,
    frozenset(["rules", "agents"]): SCOPE_DOC_RULES_AGENTS,
    frozenset(["skills", "agents"]): SCOPE_DOC_SKILLS_AGENTS,
    frozenset(["decisions", "rules"]): SCOPE_DOC_DECISIONS_RULES,
    frozenset(["decisions", "rules", "other"]): SCOPE_DOC_DECISIONS_RULES_OTHER,
    frozenset(["decisions", "rules", "skills", "other"]): SCOPE_DOC_DECISIONS_RULES_SKILLS_OTHER,
    frozenset(["decisions", "other"]): SCOPE_DOC_DECISIONS_OTHER,
    frozenset(["decisions", "map", "other"]): SCOPE_DOC_DECISIONS_MAP_OTHER,
    frozenset(["skills", "other"]): SCOPE_DOC_SKILLS_OTHER,
    frozenset(["skills", "decisions"]): SCOPE_DOC_SKILLS_DECISIONS,
    frozenset(["decisions", "rules", "skills"]): SCOPE_DOC_DECISIONS_RULES_SKILLS,
}
DOC_FLAG = re.compile(r"needs\.scope\.outputs\.doc_(\w+)")


def expected_if(groups):
    """The `if:` a doc step carries: the scope condition of its groups, as the workflow writes it. The one builder of that string."""
    return "${{ %s }}" % SCOPE_OF[frozenset(groups)]


def doc_step_scope(name, st):
    """The scope condition step `name` (step `st`) carries before its records-only skip. A doc step that runs a suite takes the suite's
    own suites term in its code arm (doc_suite_scope); a step that runs no suite keeps SCOPE_OF's condition for its groups."""
    scope = SCOPE_OF[frozenset(DOC_STEPS[name])]
    paths = suite_paths(st)
    return doc_suite_scope(scope, paths[0]) if paths and name in suite_step_names() else scope


def doc_flags_of(expr):
    """The doc groups an `if:` reads: the doc_<group> flags it names."""
    return set(DOC_FLAG.findall(expr or ""))


def tracked_groups(tok, tracked):
    """The doc groups of the tracked .md file a name stands for: the file itself, or each file the name is the end of."""
    full = [tok] if tok in tracked else [n for n in tracked if n.endswith("/" + tok)]
    return set().union(*[doc_groups(n) for n in full]) if full else set()


def doc_name_problems(entry, flags, text, tracked):
    """The .md names in an entry's text that no flag in `flags` covers, as "name (groups)". A name ALLOWED for the entry is
    written or named there, not read, so it is not counted. The `any` flag covers every name."""
    allowed = set(ALLOWED.get(entry, ([], ""))[0])
    problems = []
    for tok in sorted(md_names_reached(text, tracked) - allowed):
        groups = tracked_groups(tok, tracked)
        if "any" in flags or (groups - {"any"}) & flags:
            continue
        problems.append("%s (%s)" % (tok, ", ".join(sorted(groups - {"any"})) or "any only"))
    return problems


def runs_on(expr, flags):
    """Whether a step runs on a pull request whose output is `flags` (each doc flag and `code`; a flag it lacks reads 'false').
    A step with no `if:` runs."""
    if expr is None:
        return True
    e = re.sub(r"needs\.scope\.outputs\.(\w+) == 'true'", lambda m: "'%s' == 'true'" % flags.get(m.group(1), "false"), expr)
    return eval_if(e, "pull_request", "false")


# The steps that run only on a pull request, each with its own `if:`. The scope condition does not touch them.
# copy-of: .github/workflows/checks.yml: the step table that the checks step scope suite keeps each name in the workflow
PR_ONLY = [
    'Red-run trailer',
    'Pending red run check',
    'Plan refuter line',
    'Ruling kind check',
    'Silent undo check',
    'Comment narration check',
    'Copied lists check',
    'Model row restated check',
    'Time-pinned new-finding check',
]

# The checks job's step names. An unnamed step is its `uses:` reference.
# copy-of: .github/workflows/checks.yml: the step table that the checks step scope suite keeps each name in the workflow
MAIN_STEPS = [
    'uses: actions/checkout@08c6903cd8c0fde910a37f88322edcfb5dd907a8',
    'uses: actions/setup-python@e797f83bcb11b83ae66e0230d6156d7c80228e7c',
    'Workflow supply-chain audit (zizmor)',
    'Code-check tools',
    'Code check',
    'Action metadata suite',
    'Code-check action suite',
    'Ruling-kind records-dir suite',
    'Janitor sweep fixture suite',
    'Janitor sweep mutation test',
    'Reap proof Git Bash one-home suite',
    'Config watch fixture suite',
    'Config watch fast-exit suite',
    'Shared names suite',
    'Precompact handoff fixture suite',
    'Claude Code compaction check fixture suite',
    'Handoff wave-2 fixture suite',
    'Decision watch fixture suite',
    'Judge failure alert contract suite',
    'Reply judge fixture suite',
    'Prose judge fixture suite',
    'SendMessage state fixture suite',
    'Send fill fixture suite',
    'Refusal note fixture suite',
    'Refusal note agent row suite',
    'Refusal note route row suite',
    'Call judge fixture suite',
    'Question form fixture suite',
    'Question form option-key gap suite',
    'Question form option-label suite',
    'Question form letters-frozen suite',
    'Question form placeholder suite',
    'Remove-prompt answer fixture suite',
    'Agent brief fixture suite',
    'Blind brief fixture suite',
    'Local time line fixture suite',
    'Guard probe helper fixture suite',
    'CI wake-up fixture suite',
    'Feedback inbox fixture suite',
    'Waiting export check suite',
    'Page link check suite',
    'Daily note fixture suite',
    'Git mailbox suite',
    'Git mailbox wait suite',
    'Compile queue CPU log suite',
    'No-window helper fixture suite',
    'Session gh login hook suite',
    'Session gh login plain-line suite',
    'Tree export symlink fixture suite',
    'Auto-mode allow entry suite',
    'Stall watch fixture suite',
    'Stall watch stop suite',
    'Stall watch mask suite',
    'Proc env read suite',
    'Simulator boot-record fixture suite',
    'Guard wrappers fixture suite',
    'Deny checks never raise suite (shard 1 of 2)',
    'Deny checks never raise suite (shard 2 of 2)',
    'Session start notice suite',
    'Start check suite',
    'Quiet child report suite',
    'Lease file suite',
    'Roadmap write suite',
    'Session setup suite',
    'Directory before a segment suite',
    'Push closing paren suite',
    'Refusal settle fixture suite',
    'Stop-hook guard fixture suite (shard 1 of 2)',
    'Stop-hook guard fixture suite (shard 2 of 2)',
    'Stop-hook triage hold suite',
    'Stop-hook refusal log suite',
    'Stop-hook question route suite',
    'Stop-hook placeholder suite',
    'Stop-hook page writer suite',
    'Stop-hook stamped copy suite',
    'Stop-hook route row falsifier suite',
    'Stop-hook hand-off cite suite',
    'Stop-hook model line suite',
    'Stop-hook sheet check suite',
    'Item search tool suite',
    'Clause parser suite',
    'Stop-hook cannot-claim suite',
    'Stop-hook landing fixture suite',
    'Stop-hook notification markup suite',
    'Stop-hook relay turn suite',
    'Quiet report mark suite',
    'Stop-hook owner-safe reason suite',
    'Stop-hook review-record fixture suite',
    'STE auto-fix fixture suite',
    'Ruling home fixture suite',
    'Scratchpad owner fixture suite',
    'Ruling census fixture suite',
    'Rule audit fixture suite',
    'Stale prose check fixture suite',
    'Ruled store fixture suite',
    'Route judge measure fixture suite',
    'Guard log report fixture suite',
    'Pace numbers fixture suite',
    'Case runner suite',
    'Zero-case runs suite',
    'Suites have main suite',
    'Suites have main check',
    'Guard outcome claims fixture suite',
    'Verdict runner fixture suite',
    'Screen check fixture suite',
    'Native check poster fixture suite',
    'Simulator boot action fixture suite',
    'Wait-pid helper fixture suite',
    'Wait-until helper fixture suite',
    'Hook-cap-test classify fixture suite',
    'Hook text helper fixture suite',
    'Cut list helper fixture suite',
    'Red-run refusal reason fixture suite',
    'Guard merge-checks summary fixture suite',
    'Cut lists fixture suite',
    'Outline helper fixture suite',
    'Now-central helper fixture suite',
    'sim-lease fixture suite',
    'Fixture copy helper suite',
    'Test-run signing opt-out fixture suite',
    'Debt notes union merge fixture suite',
    'Job runner fixture suite (bin/ci-job)',
    'Rule mechanization audit',
    'Windows split suite',
    'all-jobs-passed job list check',
    'all-jobs-passed job list fixture suite',
    'Scope detector fixture suite',
    'install.sh shard pins suite',
    'Touched-test selector fixture suite',
    'Nightly skip fixture suite',
    'rm shim fixture suite',
    'gh shim App token suite',
    'Mutation verdict fixture suite',
    'Mutation report-mode fixture suite',
    'Mutation JS engine fixture suite',
    'Mutation replay fixture suite',
    'Mutation CI report fixture suite',
    'Landed-directory check fixture suite',
    'Settings matcher fixture suite',
    'Hook platform exit fixture suite',
    'Hook stub fixture suite',
    'Hook dup-name fixture suite',
    'Stand-in signature fixture suite',
    'Stand-in signature check',
    'Test temp helper fixture suite',
    'Tests set config fixture suite',
    'Merge config layout fixture suite',
    'Tests set config check',
    'Record slug fixture suite',
    'Cost line pin fixture suite',
    'Prompt rule-id fixture suite',
    'Red-run trailer fixture suite',
    'Branch sweep fixture suite',
    'Plan refuter fixture suite',
    'Added files fixture suite',
    'Copy finder fixture suite',
    'Time-pinned finder fixture suite',
    'Time-pinned new-finding check',
    'Mod version fixture suite',
    'Hook catalog fixture suite',
    'Hook catalog check',
    'Decisions on a concept page',
    'Pages script fixture suite',
    'Hook stub check',
    'Cut list check',
    'Hook dup-name check',
    'Record slug length',
    'Cost line pins',
    'Prompt rule-id lint',
    'Mutant anchor census',
    'Mutant anchor census fixture suite',
    'Red-run trailer',
    'Pending red run check',
    'Kept growth suite',
    'Plan refuter line',
    'Map check',
    'Layout fixture suite',
    'Label once fixture suite',
    'Shared test picker suite',
    'Spot check pack fixture suite',
    'Repo colour fixture suite',
    'Retired repo fixture suite',
    'Waiting page staleness fixture suite',
    'Waiting page splice fixture suite',
    'Waiting page view fixture suite',
    'Waiting page store writer suite',
    'Waiting page grant check suite',
    'Waiting page grant answer-label suite',
    'Waiting page grant held suite',
    'Waiting page question source suite',
    'Waiting page park relay prose suite',
    'Artifact cite fixture suite',
    'Artifact cite check',
    'Roadmap builder fixture suite',
    'Layout readers hold no record path',
    'Shared resource declaration fixture suite',
    'iPhone mockup check fixture suite',
    'Compliance probes fixture suite (shard 1 of 4)',
    'Compliance probes fixture suite (shard 2 of 4)',
    'Compliance probes fixture suite (shard 3 of 4)',
    'Compliance probes fixture suite (shard 4 of 4)',
    'Record the tree the shards test',  # its if: is the shards' own; lint/test_windows_split.py PROBE_SCOPES pins what it proves
    'Glossary fixture suite',
    'Glossary homes and avoided names',
    'Retired names, one word per meaning',
    'Retired names fixture suite',
    'project-ops skill scaffold suite',
    'ios-apps skill starter suite',
    'sim-test fixture suite',
    'Mod version bump',
    'Ruling kind fixture suite',
    'Ruling kind check',
    'Silent undo fixture suite (shard 1 of 4)',
    'Silent undo fixture suite (shard 2 of 4)',
    'Silent undo fixture suite (shard 3 of 4)',
    'Silent undo fixture suite (shard 4 of 4)',
    'Debt retire fixture suite',
    'Silent undo check',
    'Comment narration fixture suite',
    'Comment narration check',
    'Copied lists check',
    'Unknown-read contract fixture suite',
    'Unknown-read contract (guard + session_start)',
    'Guard-set lists (guardset4, guardset7, guardset8)',
    'Landed-directory manifest agreement',
    'Agent and skill model floor',
    'Agent and skill model floor fixture suite',
    'Model row restated check',
    'Agent push form fixture suite',
    'Skill model rows check',
    'Skill model rows fixture suite',
    'Project-ops roles check',
    'Project-ops roles fixture suite',
    'Python 3.9 floor check',
    'Python 3.9 floor fixture suite',
    'No-window spawn check',
    'PowerShell syntax check, install.ps1',
    'Install thin start suite',
    'STE lint',
    'STE lint action fixture suite',
    'Playwright setup action suite',
    'Phone install action suite',
    'Full run once action suite',
    'Record stamp engine fixture suite',
    'Scanner trap suite',
    'Record stamp action fixture suite',
    'Stable workflow move job suite',
    'Opt-in CI template fixture suites',
    'Mod and map-skill tests',
    'Widening copies suite',
    'Checks step scope suite',
]

# Each entry file that names a tracked .md file, with the names and one reason. A name here is written into a temp
# folder or repo, named in a comment, or a hook's payload: it is not read from the repo. A new name in a scoped entry
# turns the guard red; so does a listed name the file no longer names.
ALLOWED = {
    "hooks/test_agent_brief.py": (["debts/notes.md", "docs/debts/notes.md"], "the old notes file names the brief is compared against, in its text and in a temp cwd; neither file is opened"),
    "hooks/test_call_judge.py": (["README.md", "docs/design/last-answer-notes.md", "docs/todo.md", "skills/waiting-page/SKILL.md"], "README.md and docs/todo.md are written into a temp repo; the other names are in comments"),
    "hooks/test_decision_watch.py": (["CLAUDE.md", "decisions/reply-judge-never-refuses.md", "docs/decisions/agent-model-cap.md"], "CLAUDE.md and the model record are written into temp repos; the reply-judge record name is in a comment"),
    "hooks/test_feedback_inbox.py": ([".claude/CLAUDE.md", "CLAUDE.md", "README.md", "docs/debts/notes.md", "docs/notes/README.md", "docs/todo.md"], "fixture repos track or write these names in temp dirs; docs/notes/README.md is written into a temp repo, and the suite never reads the root copy; the frozen notes file is named by the case that checks the home judge refuses it"),
    "hooks/test_prose_judge.py": (["README.md", "decisions/test-strategy-reset.md", "CLAUDE.md", "docs/decisions/agent-model-cap.md"], "a hook payload's file path and edit text; CLAUDE.md and the model record are written into temp folders only"),
    "hooks/test_question_form_letters_frozen.py": (["docs/decisions/option-keys-are-letters.md"], "named in the module docstring"),
    "hooks/test_session_start.py": ([".claude/CLAUDE.md", "CLAUDE.md"], "written into temp config and checkout dirs"),
    "hooks/test_page_link_check.py": (["README.md"], "the shared fixture writes it into a temp repo; it is never read"),
    "hooks/test_waiting_export.py": (["README.md"], "a fixture tool result line"),
    "lint/rule_audit.py": (["GLOSSARY.md", "README.md"], "file names in EVERY_CHILD_HAS, compared as strings; the repo's own copies are never opened"),
    "lint/test_rule_audit.py": (["GLOSSARY.md", "README.md"], "written into temp trees and named in EVERY_CHILD_HAS; the repo's own copies are never opened"),
    "lint/test_report_guard_sheet_check.py": (["GLOSSARY.md", "docs/decisions/guard-guards-mistakes-only.md"], "paths inside fixture search calls in transcript records; neither file is opened"),
    "lint/check_python_floor.py": (["README.md"], "named in the module docstring; the check does not open it"),
    "hooks/test_sendmessage_state.py": (["CLAUDE.md", "README.md"], "written into a temp CLAUDE_CONFIG_DIR and a temp repo"),
    "skills/project-ops/tests/test_scaffold.py": (["CLAUDE.md"], "written into temp folders; the scaffold's own file list names it"),
    "lint/test_all_jobs_passed.py": (["CLAUDE.md", "README.md"], "a changed path handed to the scope detector as a fixture; the file is never read"),
    "lint/test_ci_scope.py": ([
        "README.md", "reference/copies-and-accounts.md", "reference/repo-pages.md", "skills/ci-hygiene/SKILL.md",
        "CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md", "GLOSSARY.md", "output-styles/shiv-stylisms.md", "skills/waiting-page/SKILL.md",
        "skills/waiting-page/reference/copies-and-accounts.md",
        "skills/waiting-page/reference/designs.md", "skills/waiting-page/reference/repo-pages.md",
        "skills/waiting-page/reference/republish.md", "skills/waiting-page/reference/routing-and-sessions.md",
        "tests/fixture/docs/map/core.md", "tests/fixture/docs/map/traces/home.md", "docs/records.md",
        "agents/builder.md", "docs/decisions/agent-model-cap.md", "docs/decisions/session-tiers.md", "skills/impeccable/SKILL.md",
        "hooks/precompact_handoff_prompt.md", "skills/project-ops/templates/brief.md",
        "docs/decisions/standing-merge-grant.md", "docs/decisions/auto-mode-owner-acts.md", "docs/debts/windows-merge-dead-pid-trees.md",
    ], "paths that run() commits into temp git repos, the doc-group cases' rule and glossary paths and the guard-inputs cases' three modified .md files included; the records-only skip "
       "fixtures name the generated page as the one file a records push changes; the file reads no tracked .md at run time; the sim-suite data-file list and its fixture "
       "name hooks/precompact_handoff_prompt.md, asserted by name, never read; the data-change case names skills/project-ops/templates/brief.md as a changed path, never read, "
       "and its three other records are named as data the scope script takes as text, never opened"),
    "lint/test_find_copies.py": ([
        ".github/pull_request_template.md", "reference/document.md", "skills/impeccable/SKILL.md",
        "skills/impeccable/reference/document.md", "skills/plain-english-map/SKILL.md",
    ], "written into the temp tree by make_parent"),
    "lint/test_item_search.py": (["GLOSSARY.md", "docs/todo.md"], "fixture repo files written into temp repos (GLOSSARY.md is one, a --prior-work run reads it there), and the expected output lines; the suite never reads the repo's GLOSSARY.md or docs/todo.md"),
    "lint/test_notes_union_merge.py": (["docs/catalog.md", "docs/debts/notes.md", "docs/records.md"], "merge fixtures in temp repos"),
    "lint/test_report_guard_stalled.py": (["skills/roadmap/SKILL.md"], "a command in a fixture transcript"),
    "lint/test_ruled_store.py": (["README.md"], "a fixture file in make_repo"),
    "lint/test_sim_lease.py": (["decisions/test-temp-standard.md"], "named in the module docstring"),
    "skills/roadmap/test_build.py": (["README.md", "debts/notes.md", "docs/debts/notes.md", "docs/todo.md"],
                                     "fixture repo files, and the expected home and panel text of the notes cases; none is read from the repo"),
    "skills/waiting-page/test_stale_pages.py": (["CLAUDE.md"], "written into a temp claude folder"),
}

ENTRY = re.compile(r"(?:^|[\s;&|(])(?:python3?|bash|node)\s+(?!-)([^\s'\"]+)", re.M)
MD_TOKEN = re.compile(r"[\w.\-/]*\.md\b")
CODE_TOKEN = re.compile(r"[\w.\-/]*\.(?:py|sh|mjs)\b")
# A read a step's run makes: a call that runs a process, opens a file or joins a path. A name in its arguments is a read.
READ_CALLS = {"run", "call", "check_call", "check_output", "Popen", "system", "join", "open", "read_text", "read_bytes"}
# A reader: a name for a read of a tracked .md file, or of test_guard.py. test_guard.py loads tests/guard/*.py, and one
# of those reads skills/impeccable/SKILL.md, so a step that reaches the runner reads a .md file at run time.
TRANSITIVE_MD_READERS = ["skills/impeccable/SKILL.md", "test_guard.py", "drive_test_guard", "tests/guard"]
# A reader named in a file that does not read it at run time, with one reason. The ALLOWED rule, for these names.
TRANSITIVE_ALLOWED = {
    "lint/test_ci_scope.py": (["test_guard.py"], "a changed path the scope detector is given; no file is run"),
    "hooks/guard_impeccable.py": (["skills/impeccable/SKILL.md"], "impeccable_command_verbs opens it only when a command verb check runs; an in-process audit hook over the 83 scoped python suites saw no open (read 13:32 CST Nov 14; a suite's own child processes were not watched)"),
    "lint/rule_audit.py": (["test_guard.py"], "section_dir and _with_sections only parse hooks/test_guard.py and tests/guard/*.py as Python; nothing runs them or opens skills/impeccable"),
    "lint/test_rule_audit.py": (["test_guard.py", "tests/guard"], "builds its own hooks/test_guard.py and tests/guard fixture in a temp tree"),
    "lint/test_check_hook_dup_names.py": (["tests/guard"], "writes its own tests/guard fixture sections in a temp tree; the check parses them as Python and opens no .md"),
    "lint/test_check_mutant_anchors.py": (["test_guard.py", "tests/guard"], "copies hooks/test_guard.py and tests/guard into its own temp tree; the census it runs parses them with the AST, and this file runs no suite or opens skills/impeccable"),
    "hooks/mutate_guard.py": (["test_guard.py"], "strace, round 1 review: no open of skills/impeccable at run time"),
    "hooks/test_mutate_ci.py": (["test_guard.py"], "strace, round 1 review: no open of skills/impeccable at run time"),
    "lint/check_unknown_reads_contract.py": (["test_guard.py"], "strace, round 1 review: no open of skills/impeccable at run time"),
}
# A shell or JS line that runs or reads something: a command word, or a shell file in command position (COMMAND_PATH). The `sh` after
# a dot is a file extension (merge/install_from_main.sh), not the command.
INVOKE = re.compile(r"\b(python3?|node|bash|zsh|dash|source|cat|readFileSync|readFile|spawnSync|spawn|execFileSync|execFile|exec)\b|(?<!\.)\bsh\b")
# A .sh or .py path run as a command: first on a line, after a separator, an open paren, a backtick, `{`, `!` or `$(`, optionally
# after `.`, exec, then, do or else.
COMMAND_PATH = re.compile(r"(?:^|[;&|(`{!]|\$\()\s*(?:(?:\.|exec|then|do|else)\s+)?[\w.\-/]*\.(?:py|sh|mjs)\b")
# A case arm's pattern: the words before its `)`. Those words name no read; the arm's body after the `)` is looked at.
CASE_PATTERN = re.compile(r"^\s*(?:[^\s()'\"$`;&|]+\|)*[^\s()'\"$`;&|]+\)")


def read_repo(rel):
    """The text of the repo file `rel`. CHECKS_YML names another checks.yml, for a red or green run on a scratch copy."""
    path = os.environ.get("CHECKS_YML") if rel == WORKFLOW else None
    with open(path or os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def value(st, key):
    v = ws.step_key(st, key)
    return None if v is None else ws.drop_comment(v)


def identity(st):
    name = value(st, "name")
    if name is not None:
        return name
    uses = value(st, "uses")
    # checks-2's Code-check tools setup step is unnamed on purpose (a step name is the key of a ready check): it is no `uses:` step either.
    return "uses: " + uses if uses is not None else "(no name, no uses)"


def if_of(st):
    """A checks-job step's `if:` without its keep-running guard (keep_running_off, the one home of that strip)."""
    return keep_running_off(value(st, "if"))


def suite_step_names():
    """The names of the steps of the three lint jobs that run a test suite. Each reads the records-only skip (SuiteStepsTakeTheRecordsOnlySkip)."""
    text = read_repo(WORKFLOW)
    guests = (suite_names(text, job) & set(steps) for job, steps in GUESTS.items())
    return set().union(*guests, *(suite_names(text, job) for job in SPLIT_JOBS))


def scope_skip_problems(name, got, scope):
    """The problems with step `name`'s `if:` (`got`, its keep-running guard already off, with its `${{ }}`) against its scope condition
    `scope`. The records-only skip comes off first (drop_condition): what is left must be `scope`. The skip must be there exactly when
    the step runs a suite. A step that runs no suite carries none; a suite step reads it (SuiteStepsTakeTheRecordsOnlySkip)."""
    expr = unwrap(got) or ""
    problems = []
    if drop_condition(expr) != scope:
        problems.append("step %r: if is %r, want the scope condition %r, with the records-only skip after it for a suite step" % (name, got, scope))
    has_skip, suite = RECORDS_ONLY_CONDITION in expr, name in suite_step_names()
    if has_skip != suite:
        problems.append("step %r: the records-only skip is %s, want it %s (a suite step reads it; a step that runs no suite carries none)"
                        % (name, "there" if has_skip else "absent", "there" if suite else "absent"))
    return problems


def checks_steps():
    """The steps of the checks job and the two jobs it split into, or None when the workflow has no checks job."""
    text = read_repo(WORKFLOW)
    if ws.job_block(text, SPLIT_JOBS[0]) is None:
        return None
    return [st for _job, st in split_steps(text)]


def runs_on_pull_request_with(st, code):
    """True when the step runs on a pull request whose scope `code` flag is `code` (every scope output set alike)."""
    expr = if_of(st)
    return True if expr is None else eval_if(expr, "pull_request", code)


def entries(st):
    """The python3, bash or node files a step runs, in order."""
    return ENTRY.findall(ws.run_body(st) or "")


def tracked_md():
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return out.split()


def folded_path(run):
    """The path a run of constant join arguments names. `.` and `..` segments fold, and a leading `..` is dropped: the repo's
    readers start in lint/ or hooks/, so join(HERE, "..", "docs", "x.md") names docs/x.md. "" when nothing is left."""
    p = posixpath.normpath("/".join(run))
    while p.startswith("../"):
        p = p[3:]
    return "" if p in (".", "..") else p


def split_join_names(text):
    """The paths that os.path.join builds from runs of constant arguments: join(ROOT, "docs", "x.md") is docs/x.md (folded_path).
    A non-constant argument ends a run. A join through pathlib `/` or an f-string is not read: a stated limit. Empty when
    `text` does not parse as Python: its joins are then read as text."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and callee(node) == "join":
            run = []
            for arg in node.args + [None]:  # None closes the last run
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    run.append(arg.value)
                    continue
                path = folded_path(run) if run else ""
                if path:
                    out.add(path)
                run = []
    return out


def md_names_reached(text, tracked):
    """The tokens of `text` that name a tracked .md file: the same path, or a path that ends in one. A name written
    whole is seen, and so is a path split across the constant arguments of os.path.join (split_join_names)."""
    reached = set()
    for tok in MD_TOKEN.findall(text) + sorted(split_join_names(text)):
        for name in tracked:
            if tok == name or ("/" in tok and name.endswith("/" + tok)):
                reached.add(tok)
                break
    return reached


def tracked_code():
    """The tracked .py, .sh and .mjs files: what a read can name."""
    out = subprocess.run(["git", "ls-files", "*.py", "*.sh", "*.mjs"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return out.split()


def name_index(code):
    """{base name: [paths]} of the code files."""
    index = {}
    for path in code:
        index.setdefault(os.path.basename(path), []).append(path)
    return index


def named_files(name, here, index):
    """The code files a name can mean: a path, or a path that ends in it (`name` has a `/`), else a file of that base name,
    the one in folder `here` first."""
    if "/" in name:
        return {p for paths in index.values() for p in paths if p == name or p.endswith("/" + name)}
    same = index.get(name, [])
    return set([p for p in same if os.path.dirname(p) == here] or same)


def callee(node):
    f = node.func
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""


def read_strings(arg):
    """The strings inside one argument of a read call. An os.path.join of constants also counts as one string, so
    join(HERE, "tests", "guard") reads as tests/guard."""
    out = []
    for sub in ast.walk(arg):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            out.append(sub.value)
        elif isinstance(sub, ast.Call) and callee(sub) == "join":
            out.append("/".join(a.value for a in sub.args if isinstance(getattr(a, "value", None), str)))
    return out


def invoke_lines(text):
    """The lines of a non-Python file that run or read something, each as the text a read is looked for in. A comment names
    nothing. A case arm's pattern is cut off before its `)`, so a path that only names a file in a pattern is no read."""
    names = []
    for ln in text.splitlines():
        if ln.lstrip().startswith(("#", "//")):
            continue
        body = CASE_PATTERN.sub("", ln, count=1)
        if INVOKE.search(body) or COMMAND_PATH.search(body):
            names.append(body)
    return names


def scan_file(rel, text, index):
    """(files reached, names read) for one file. A Python file is read with ast: its imports, and the strings and names
    of its read calls, so a comment or a docstring names nothing. Any other file, or a Python file that does not parse,
    is read line by line: an invoke line (invoke_lines), not a comment. A name ALLOWED for the file reaches no file either."""
    here = os.path.dirname(rel)
    allowed = TRANSITIVE_ALLOWED.get(rel, ([], ""))[0]

    def targets(name):
        return set() if any(a in name for a in allowed) else named_files(name, here, index)

    tree = None
    if rel.endswith(".py"):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            tree = None
    reaches, names = set(), []
    if tree is None:
        names = invoke_lines(text)
    else:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    reaches |= targets(alias.name.split(".")[-1] + ".py")
            elif isinstance(node, ast.ImportFrom) and node.module:
                reaches |= targets(node.module.split(".")[-1] + ".py")
            elif isinstance(node, ast.Name):
                names.append(node.id)
            elif isinstance(node, ast.FunctionDef):
                names.append(node.name)
            elif isinstance(node, ast.Call) and callee(node) in READ_CALLS:
                for arg in node.args + [k.value for k in node.keywords]:
                    names.extend(read_strings(arg))
                if callee(node) != "join":
                    continue
            if isinstance(node, ast.Call) and callee(node) == "join":
                names.extend(read_strings(node))  # a join held in a constant and opened later still names its path
    for name in names:
        for token in CODE_TOKEN.findall(name):
            reaches |= targets(token)
    return reaches, names


def readers_in(rel, names):
    """The TRANSITIVE_MD_READERS names a file reads: its own path holds one, or one of its names does and TRANSITIVE_ALLOWED
    does not list it for the file."""
    allowed = TRANSITIVE_ALLOWED.get(rel, ([], ""))[0]
    return [m for m in TRANSITIVE_MD_READERS if m in rel or (m not in allowed and any(m in n for n in names))]


def walk_readers(entry, read_text, index, memo):
    """The hits: (reader, file, chain) for each reader the entry reaches, at any distance.
    read_text(rel) gives a file's text, or None when it is absent.
    memo caches each file's scan across the walks that share it."""
    chains = {entry: (entry,)}
    queue, hits = [entry], []
    while queue:
        rel = queue.pop(0)
        if rel not in memo:
            memo[rel] = scan_file(rel, read_text(rel) or "", index)
        reaches, names = memo[rel]
        hits += [(m, rel, chains[rel]) for m in readers_in(rel, names)]
        for nxt in sorted(reaches):
            if nxt not in chains:
                chains[nxt] = chains[rel] + (nxt,)
                queue.append(nxt)
    return hits


def repo_text(rel):
    """A tracked file's text, or None when the file is absent."""
    return read_repo(rel) if os.path.isfile(os.path.join(ROOT, rel)) else None


def describe_hits(hits):
    return "; ".join("%s in %s, reached as %s" % (m, rel, " > ".join(chain)) for m, rel, chain in hits)


def scoped_steps(steps):
    """(identity, step) for each step the entry guard covers: the audit's NO-MD and NAMES-ONLY steps. A named step missing from the
    job is left out here; the scope condition test reports it. An unlisted step is no audit step even when its `if:` is the bare
    code flag: that form is also a flag-only step's, and the flag-only steps are not audited."""
    by_id = {identity(st): st for st in steps}
    names = NO_MD + NAMES_ONLY
    return [(n, by_id[n]) for n in names if n in by_id]


class ChecksStepBase(unittest.TestCase):
    def steps(self):
        steps = checks_steps()
        self.assertIsNotNone(steps, "%s has no `%s` job" % (WORKFLOW, JOB))
        return steps

    def named(self, steps, name):
        for st in steps:
            if identity(st) == name:
                return st
        self.fail("step %r is in none of the jobs %s" % (name, ", ".join(SPLIT_JOBS)))


class ScopeConditionOnNoMdSteps(ChecksStepBase):
    def test_each_no_md_and_names_only_step_carries_the_scope_condition(self):
        steps = self.steps()
        for name in NO_MD + NAMES_ONLY:
            with self.subTest(step=name):
                problems = scope_skip_problems(name, if_of(self.named(steps, name)), NO_MD_SCOPE_CONDITION)
                self.assertEqual(problems, [], "%s (%s)" % (problems, PUSH_RULING))


class UnscopedAndPrOnlySteps(ChecksStepBase):
    def test_each_must_stay_unscoped_step_reads_no_scope_output(self):
        # The records-only skip is the one scope read a suite step takes (SuiteStepsTakeTheRecordsOnlySkip); any other scope read fails.
        steps = self.steps()
        for name in MUST_STAY_UNSCOPED:
            with self.subTest(step=name):
                # The suites term (SuitesTermRead) is the one more read a suite step takes: it is taken off, and any other scope read fails.
                expr = without_suites_term(job_if_without_records(if_of(self.named(steps, name))) or "")
                self.assertNotIn("needs.scope.outputs", expr, "step %r reads a scope output in its if: %r" % (name, expr))

    def test_each_pr_only_step_keeps_its_pull_request_if(self):
        steps = self.steps()
        for name in PR_ONLY:
            with self.subTest(step=name):
                got = if_of(self.named(steps, name))
                self.assertTrue(got == PR_ONLY_IF or PR_ONLY_LINT_IF.match(got or ""),
                                "step %r: if is %r, want its pull-request if, with at most one lint_* flag" % (name, got))


class StepNames(ChecksStepBase):
    def test_each_main_step_name_is_in_the_checks_job(self):
        got = [identity(st) for st in self.steps()]
        for name in MAIN_STEPS:
            with self.subTest(step=name):
                self.assertIn(name, got, "pinned step %r is missing or renamed in the checks job" % name)

    def test_each_step_outside_main_steps_reads_no_scope_output(self):
        for st in self.steps():
            name = identity(st)
            if name in MAIN_STEPS:
                continue
            with self.subTest(step=name):
                expr = job_if_without_records(if_of(st)) or ""
                self.assertNotIn("needs.scope.outputs", expr, "unlisted step %r reads a scope output: %r" % (name, expr))

    def test_each_hard_coded_list_names_a_main_step(self):
        for name in NO_MD + NAMES_ONLY + MUST_STAY_UNSCOPED + PR_ONLY + list(DOC_STEPS):
            with self.subTest(step=name):
                self.assertIn(name, MAIN_STEPS, "a pinned list names a step main does not have")

    def test_no_step_is_on_two_lists(self):
        listed = NO_MD + NAMES_ONLY + MUST_STAY_UNSCOPED + PR_ONLY + list(DOC_STEPS)
        twice = sorted({n for n in listed if listed.count(n) > 1})
        self.assertEqual(twice, [], "a step is on two pinned lists")


# A step's name says what it runs. Read from checks.yml, every job: a step named check runs no test file, and a step that runs a test
# file says suite. Each exception below names a step that tests something other than a suite, with its reason. Its name stays: it is a
# ready-list name (merge.readyChecks) or a guard family, and other pins read that name.
CHECK_WORDS = ("check", "checks")
SUITE_WORDS = ("suite", "suites")
SUITE_NAME_EXCEPTIONS = {}


def all_job_steps():
    """(job, step block) for each step of each job of checks.yml, in file order. The pins read every job, not only the checks job."""
    text = read_repo(WORKFLOW)
    body = text.split("\njobs:\n", 1)[1]
    return [(job, st) for job in re.findall(r"^  ([A-Za-z0-9_.-]+):\s*$", body, re.M)
            for st in ws.step_blocks(ws.job_block(text, job))]


def last_word(name):
    """The last word of a step name, a trailing parenthesised note set aside."""
    words = re.findall(r"[A-Za-z]+", re.sub(r"\([^()]*\)\s*$", "", name or ""))
    return words[-1].lower() if words else ""


class StepNameSaysWhatItRuns(unittest.TestCase):
    def test_a_step_named_check_runs_no_test_file(self):
        bad = ["%s / %s" % (job, identity(st)) for job, st in all_job_steps()
               if last_word(identity(st)) in CHECK_WORDS and runs_suite(st)]
        self.assertEqual(bad, [], "a step named check runs a test file, so the ready pass reads it as a suite: %s" % bad)

    def test_a_step_that_runs_a_test_file_says_suite_or_is_an_exception(self):
        bad = ["%s / %s" % (job, identity(st)) for job, st in all_job_steps()
               if runs_suite(st) and last_word(identity(st)) not in SUITE_WORDS and (job, identity(st)) not in SUITE_NAME_EXCEPTIONS]
        self.assertEqual(bad, [], "a step that runs a test file does not say suite, and is no exception: %s" % bad)

    def test_each_exception_names_a_step_that_runs_a_test_file_and_not_suite(self):
        steps = {(job, identity(st)): st for job, st in all_job_steps()}
        for key, reason in SUITE_NAME_EXCEPTIONS.items():
            with self.subTest(step=key):
                self.assertTrue(reason.strip(), "SUITE_NAME_EXCEPTIONS[%r] has no reason" % (key,))
                self.assertIn(key, steps, "the exception names a step that no job has")
                self.assertTrue(runs_suite(steps[key]), "the exception names a step that runs no test file")
                self.assertNotIn(last_word(key[1]), SUITE_WORDS, "the exception names a step that already says suite")


class DocsOnlyPullRequest(ChecksStepBase):
    def test_a_decision_doc_change_leaves_code_false(self):
        got = scope_run([DOC])
        self.assertEqual(got["code"], "false", "a docs-only change set code: %r" % got)

    def test_every_scoped_step_skips_on_that_pull_request(self):
        got = scope_run([DOC])
        self.assertEqual(got["code"], "false", "a docs-only change set code: %r" % got)
        steps = self.steps()
        for name in NO_MD + NAMES_ONLY:
            with self.subTest(step=name):
                self.assertFalse(runs_on_pull_request_with(self.named(steps, name), got["code"]),
                                 "step %r still runs on a docs-only pull request" % name)

    def test_ste_lint_runs_on_a_docs_only_pull_request_through_doc_any(self):
        got = scope_run([DOC])
        self.assertIn("doc_any", got, "output doc_any missing: %r" % got)
        st = self.named(self.steps(), STE_LINT)
        self.assertEqual(if_of(st), expected_if(("any",)), "STE lint: if is %r, want the doc_any scope condition" % if_of(st))
        self.assertTrue(runs_on(if_of(st), got), "STE lint does not run on a docs-only pull request: %r" % got)


class MdNamesInText(unittest.TestCase):
    TRACKED = ["CLAUDE.md", "README.md", "docs/decisions/x.md", ".claude/CLAUDE.md"]

    def test_a_whole_tracked_path_in_a_string_is_reached(self):
        text = 'open(os.path.join(ROOT, "docs/decisions/x.md"))'
        self.assertEqual(md_names_reached(text, self.TRACKED), {"docs/decisions/x.md"})

    def test_a_suffix_path_reaches_the_tracked_file_it_ends(self):
        self.assertEqual(md_names_reached('write("decisions/x.md")', self.TRACKED), {"decisions/x.md"})

    def test_a_name_after_a_hash_inside_a_string_is_reached(self):
        self.assertEqual(md_names_reached('label = "# README.md"', self.TRACKED), {"README.md"})

    def test_a_name_on_a_later_line_of_a_template_literal_is_reached(self):
        text = "const t = `\nRead the rules in\nCLAUDE.md\n`;\n"
        self.assertEqual(md_names_reached(text, self.TRACKED), {"CLAUDE.md"})

    def test_a_lone_quote_in_text_does_not_hide_a_name(self):
        self.assertEqual(md_names_reached("Don't read CLAUDE.md first", self.TRACKED), {"CLAUDE.md"})

    def test_a_dotted_claude_path_is_its_own_name(self):
        self.assertEqual(md_names_reached('"(.claude/CLAUDE.md)"', self.TRACKED), {".claude/CLAUDE.md"})

    def test_a_path_split_across_join_arguments_is_reached(self):
        text = 'path = os.path.join(ROOT, "docs", "decisions", "x.md")\n'
        self.assertEqual(md_names_reached(text, self.TRACKED), {"docs/decisions/x.md"})

    # A parent segment at the front of a join: the repo's own reads climb from lint/ to the repo root this way.
    def test_a_join_through_a_parent_segment_is_reached(self):
        text = 'path = os.path.join(HERE, "..", "docs", "decisions", "x.md")\n'
        self.assertEqual(md_names_reached(text, self.TRACKED), {"docs/decisions/x.md"})

    # Control: a name between two constants ends the run, so the two pieces are not joined into a tracked path. The joined
    # path "docs/catalog.md" is tracked, so a run that is not reset (the over-join mutant) reaches it and goes red.
    def test_a_join_with_a_name_between_its_constants_joins_nothing(self):
        text = 'path = os.path.join("docs", SUB, "catalog.md")\n'
        self.assertEqual(md_names_reached(text, self.TRACKED + ["docs/catalog.md"]), set())

    def test_an_untracked_name_is_not_reached(self):
        self.assertEqual(md_names_reached('open("missing.md")', self.TRACKED), set())

    def test_empty_text_and_empty_tracked_list_reach_nothing(self):
        self.assertEqual(md_names_reached("", self.TRACKED), set())
        self.assertEqual(md_names_reached('"CLAUDE.md"', []), set())

    def test_every_tracked_name_is_reached_at_full_size(self):
        tracked = tracked_md()
        self.assertTrue(tracked, "git ls-files lists no .md file")
        text = "\n".join('"%s"' % name for name in tracked)
        self.assertEqual(md_names_reached(text, tracked), set(tracked))


class ScopedEntriesNameNoUnlistedMd(ChecksStepBase):
    def test_each_scoped_entry_names_no_tracked_md_file_it_does_not_list(self):
        steps = self.steps()
        tracked = tracked_md()
        for name, st in scoped_steps(steps):
            with self.subTest(step=name):
                files = entries(st)
                self.assertTrue(files, "step %r runs no python3, bash or node file the guard can read" % name)
                for entry in files:
                    with self.subTest(entry=entry):
                        self.assertTrue(os.path.isfile(os.path.join(ROOT, entry)), "%s is not a file" % entry)
                        listed = set(ALLOWED.get(entry, ([], ""))[0])
                        extra = sorted(md_names_reached(read_repo(entry), tracked) - listed)
                        self.assertEqual(extra, [], "%s names a tracked .md file that ALLOWED does not list" % entry)

    def test_each_allowance_is_scoped_and_still_names_its_file(self):
        steps = self.steps()
        tracked = tracked_md()
        scoped = {entry for _, st in scoped_steps(steps) for entry in entries(st)}
        scoped |= {entry for name in DOC_STEPS for entry in entries(self.named(steps, name))}  # a doc step's ALLOWED names are not read
        for entry, (names, reason) in ALLOWED.items():
            with self.subTest(entry=entry):
                self.assertIn(entry, scoped, "%s is allowed, but no scoped step runs it" % entry)
                # A listed name no longer tracked was renamed or removed by the change; only names still in the repo are checked.
                listed = [n for n in names if n in tracked]
                stale = sorted(set(listed) - md_names_reached(read_repo(entry), tracked))
                self.assertEqual(stale, [], "%s no longer names %s: drop those names from ALLOWED" % (entry, stale))


class AllowanceNamesAfterAMove(unittest.TestCase):
    ENTRY = "hooks/test_call_judge.py"  # a scoped entry that ALLOWED lists with its names
    GONE = "docs/renamed-away-for-test.md"  # not tracked, as after a rename

    def failures_with(self, names):
        with mock.patch.dict(ALLOWED, {self.ENTRY: (names, "fixture")}):
            result = unittest.TestResult()
            ScopedEntriesNameNoUnlistedMd("test_each_allowance_is_scoped_and_still_names_its_file").run(result)
        return result.failures + result.errors

    def test_a_listed_name_no_longer_tracked_is_not_red(self):
        self.assertEqual(self.failures_with(ALLOWED[self.ENTRY][0] + [self.GONE]), [])

    def test_a_listed_name_still_tracked_but_unnamed_is_red(self):
        tracked = tracked_md()
        named = md_names_reached(read_repo(self.ENTRY), tracked)
        still = next(n for n in tracked if n not in named)
        failures = self.failures_with(ALLOWED[self.ENTRY][0] + [still])
        self.assertTrue(any(repr(still) in err for _, err in failures), "a tracked name the entry does not name is not red")


class TransitiveReaders(ChecksStepBase):
    def test_no_scoped_step_reaches_a_reader_of_a_md_file(self):
        steps = self.steps()
        index, memo = name_index(tracked_code()), {}
        for name, st in scoped_steps(steps):
            for entry in entries(st):
                with self.subTest(step=name, entry=entry):
                    hits = walk_readers(entry, repo_text, index, memo)
                    self.assertEqual(hits, [], "step %r reads at run time: %s" % (name, describe_hits(hits)))

    def test_the_walk_sees_the_scratchpad_owner_reader(self):
        # A control: the walk is not blind to a reader it must catch (hooks/test_scratchpad_owner.py runs test_guard.py).
        hits = walk_readers("hooks/test_scratchpad_owner.py", repo_text, name_index(tracked_code()), {})
        self.assertIn("test_guard.py", [m for m, _, _ in hits], "the walk does not see test_guard.py from its runner")


class TransitiveWalkFixtures(unittest.TestCase):
    def walk(self, files, entry="a/entry.py"):
        return walk_readers(entry, files.get, name_index(list(files)), {})

    def test_a_read_reached_through_an_import_is_a_hit(self):
        files = {"a/entry.py": "import helper\n",
                 "a/helper.py": "import os, subprocess\nsubprocess.run(['python3', os.path.join(HERE, 'test_guard.py')])\n",
                 "hooks/test_guard.py": "x = 1\n"}
        hits = self.walk(files)
        self.assertIn("a/helper.py", [rel for _, rel, _ in hits], "the read in the imported file is not seen")

    def test_a_path_joined_into_a_constant_and_opened_later_is_a_hit(self):
        files = {"a/entry.py": "import helper\n",
                 "a/helper.py": "import os\nSKILL = os.path.join(HERE, '..', 'skills', 'impeccable', 'SKILL.md')\nopen(SKILL)\n"}
        hits = self.walk(files)
        self.assertIn("a/helper.py", [rel for _, rel, _ in hits], "a path held in a constant is not seen")

    def test_a_read_many_hops_out_is_a_hit(self):
        files = {"a/entry.py": "import one\n", "a/one.py": "import two\n", "a/two.py": "import three\n",
                 "a/three.py": "import four\n", "a/four.py": "import subprocess\nsubprocess.run(['python3', 'test_guard.py'])\n"}
        hits = self.walk(files)
        self.assertIn("a/four.py", [rel for _, rel, _ in hits], "a read four hops out is not seen")

    def test_a_name_only_in_a_comment_is_not_a_read(self):
        files = {"a/entry.py": "# Do not run hooks/test_guard.py here, it's slow\nX = '#'\n"}
        self.assertEqual(self.walk(files), [], "a comment that names the runner counts as a read")

    def test_a_comment_opener_inside_a_string_does_not_hide_a_read(self):
        files = {"a/entry.py": "LABEL = '# not a comment'\nsubprocess.run(['python3', 'hooks/test_guard.py'])\n"}
        self.assertEqual([m for m, _, _ in self.walk(files)], ["test_guard.py"], "a read after a '#' string is not seen")

    def test_a_js_template_line_and_a_lone_quote_do_not_hide_a_read(self):
        files = {"a/entry.mjs": "const t = `\nspawnSync('node', ['hooks/test_guard.py'])\n`;\necho Don't run it; python3 hooks/test_guard.py\n"}
        self.assertEqual([m for m, _, _ in self.walk(files, entry="a/entry.mjs")], ["test_guard.py"],
                         "a read on a template or a quoted line is not seen")

    def test_a_case_pattern_that_names_a_md_file_is_no_read(self):
        # ci-scope.sh's case arm lists skills/impeccable/SKILL.md to set the guard flag, beside merge/install_from_main.sh. A pattern runs
        # no file, and the .sh of the second name is an extension, not a command word.
        files = {"a/entry.sh": "case \"$f\" in\n  merge/install_from_main.sh|skills/impeccable/SKILL.md) on=\"$on guard\" ;;\nesac\n"}
        self.assertEqual(self.walk(files, entry="a/entry.sh"), [], "a case pattern that names a .md file counts as a read")

    def test_a_shell_line_that_reads_a_md_file_is_a_hit(self):
        files = {"a/entry.sh": "cat skills/impeccable/SKILL.md\n"}
        self.assertEqual([m for m, _, _ in self.walk(files, entry="a/entry.sh")], ["skills/impeccable/SKILL.md"],
                         "a read in a shell line is not seen")

    def test_an_absolute_python_path_is_a_read(self):
        files = {"a/entry.sh": "/usr/bin/python3 hooks/test_guard.py\n"}
        self.assertIn("test_guard.py", [m for m, _, _ in self.walk(files, entry="a/entry.sh")],
                      "a python3 run under an absolute path is not seen")

    def test_an_absolute_bash_path_is_a_read(self):
        files = {"a/entry.sh": "/bin/bash hooks/test_guard.py\n"}
        self.assertIn("test_guard.py", [m for m, _, _ in self.walk(files, entry="a/entry.sh")],
                      "a bash run under an absolute path is not seen")

    def test_a_versioned_python_name_is_a_read(self):
        files = {"a/entry.sh": "python3.11 hooks/test_guard.py\n"}
        self.assertIn("test_guard.py", [m for m, _, _ in self.walk(files, entry="a/entry.sh")],
                      "a versioned python3 name is not seen")

    def test_an_absolute_cat_path_is_a_read(self):
        files = {"a/entry.sh": "/bin/cat skills/impeccable/SKILL.md\n"}
        self.assertIn("skills/impeccable/SKILL.md", [m for m, _, _ in self.walk(files, entry="a/entry.sh")],
                      "a cat under an absolute path is not seen")

    def test_a_read_file_sync_method_call_in_a_mjs_file_is_a_read(self):
        files = {"a/entry.mjs": 'const s = fs.readFileSync("skills/impeccable/SKILL.md")\n'}
        self.assertIn("skills/impeccable/SKILL.md", [m for m, _, _ in self.walk(files, entry="a/entry.mjs")],
                      "a readFileSync method call is not seen")

    def test_an_absolute_bash_run_of_a_shell_file_follows_that_file(self):
        files = {"a/entry.sh": "/bin/bash lint/helper.sh\n", "lint/helper.sh": "cat skills/impeccable/SKILL.md\n"}
        self.assertIn(("skills/impeccable/SKILL.md", "lint/helper.sh"), [(m, rel) for m, rel, _ in self.walk(files, entry="a/entry.sh")],
                      "a bash run under an absolute path does not follow the shell file it runs")

    def follows_helper(self, line):
        files = {"a/entry.sh": line + "\n", "lint/helper.sh": "cat skills/impeccable/SKILL.md\n"}
        self.assertIn(("skills/impeccable/SKILL.md", "lint/helper.sh"), [(m, rel) for m, rel, _ in self.walk(files, entry="a/entry.sh")],
                      "%r does not follow the shell file it runs" % line)

    def test_a_bare_shell_file_run_is_a_read(self):
        self.follows_helper("lint/helper.sh")

    def test_a_dot_sourced_shell_file_is_a_read(self):
        self.follows_helper(". lint/helper.sh")

    def test_a_shell_file_in_command_substitution_is_a_read(self):
        self.follows_helper("$(lint/helper.sh)")

    def test_a_zsh_run_of_a_shell_file_is_a_read(self):
        self.follows_helper("zsh lint/helper.sh")

    def test_a_dash_run_of_a_shell_file_is_a_read(self):
        self.follows_helper("dash lint/helper.sh")

    def test_a_command_after_a_case_arm_is_a_read(self):
        self.follows_helper("  merge/x.sh) bash lint/helper.sh ;;")

    def test_a_case_arm_naming_a_shell_file_is_no_read(self):
        # The arm of ci-scope.sh line 205, copied: a pattern that names a .sh path and a .md path, and a body with no command.
        arm = ('      bin/sim-test|docs/decisions/agent-model-cap.md|merge/install_from_main.sh|janitor/sweep.py|janitor/temp_sweep.py|'
               'lint/_guard_sections.py|lint/check_record_slugs.py|lint/check_red_run.py|lint/check_skill_model_rows.py|lint/hook_catalog.py|'
               'lint/rule_audit.py|lint/ruled_store.py|lint/stale_cites.py|skills/impeccable/SKILL.md|testing/shallow_clone.py) '
               'on="$on guard checks_guard " ;;\n')
        files = {"a/entry.sh": 'case "$f" in\n' + arm + "esac\n"}
        self.assertEqual(self.walk(files, entry="a/entry.sh"), [], "a case arm that names a .sh and a .md path counts as a read")

    def test_an_empty_file_reaches_and_reads_nothing(self):
        self.assertEqual(self.walk({"a/entry.py": ""}), [])


class WholeTreeReadersOnAModsChange(ChecksStepBase):
    """The whole-tree readers run on a mods-only pull request. A non-.md path under mods/ sets `code` (lint/test_ci_scope.py pins the
    flags), and each reader runs on `code` or a doc flag. Named failure: a mods-only change skips the retired-names, retired-repo,
    glossary and hook-catalog readers, which read every tracked file."""
    PATH = "mods/plain-diff/check.mjs"
    READERS = ("Retired repo fixture suite", "Retired names, one word per meaning", "Glossary homes and avoided names", "Hook catalog check")

    def test_each_whole_tree_reader_runs_on_a_mods_only_change(self):
        got = scope_run([self.PATH], existing=[self.PATH])
        self.assertEqual(got.get("mods"), "true", "the mods change did not set mods: %r" % got)
        # Scope first: which steps run means nothing without the flags. A mods-only change must set code, or these readers skip it.
        self.assertEqual(got.get("code"), "true", "the mods-only change does not set code, so the whole-tree readers skip it: %r" % got)
        steps = self.steps()
        for name in self.READERS:
            with self.subTest(step=name):
                self.assertTrue(runs_on(if_of(self.named(steps, name)), got), "step %r skips a mods-only change: %r" % (name, got))


class DocStepScopeConditions(ChecksStepBase):
    # A doc step reads a .md file, so it keeps its doc flag. A record-free suite's step takes its suites term too (doc_suite_scope).
    def test_each_doc_step_carries_the_scope_condition_of_its_groups(self):
        steps = self.steps()
        for name, groups in DOC_STEPS.items():
            with self.subTest(step=name):
                st = self.named(steps, name)
                problems = scope_skip_problems(name, if_of(st), doc_step_scope(name, st))
                self.assertEqual(problems, [], "the scope condition of %s, with no event fallback (%s): %s" % (groups, PUSH_RULING, problems))

    def test_each_doc_step_group_set_has_one_constant_built_from_its_groups(self):
        for groups in sorted({tuple(g) for g in DOC_STEPS.values()}):
            with self.subTest(groups=groups):
                self.assertIn(frozenset(groups), SCOPE_OF, "no constant for the groups %r" % (groups,))
        for key, constant in SCOPE_OF.items():
            with self.subTest(groups=sorted(key)):
                self.assertEqual(constant, doc_scope_condition(tuple(sorted(key))), "the constant is not built from its groups")


class DocStepEntriesReadOnlyTheirFlags(ChecksStepBase):
    def test_each_doc_step_entry_names_only_files_its_if_reads(self):
        steps, tracked = self.steps(), tracked_md()
        for name in DOC_STEPS:
            st = self.named(steps, name)
            flags = doc_flags_of(if_of(st))
            for entry in entries(st):
                with self.subTest(step=name, entry=entry):
                    problems = doc_name_problems(entry, flags, read_repo(entry), tracked)
                    self.assertEqual(problems, [], "%s names .md files its if: does not read: %s" % (name, ", ".join(problems)))

    def test_a_name_under_a_flag_the_if_does_not_read_is_reported(self):
        # Control: the Blind brief suite names a skill file, so a flag set without `skills` must report it.
        entry = "hooks/test_blind_brief.py"
        got = doc_name_problems(entry, {"agents"}, read_repo(entry), tracked_md())
        self.assertTrue(any(p.startswith("skills/design-explore/SKILL.md") for p in got), got)

    # Named failure: a decision record read through os.path.join arguments is not reported when the step's if does not read the
    # decisions group, so a docs-only edit to that record skips a step that reads it. The entry is in no ALLOWED list.
    def test_a_split_join_read_of_a_decision_record_is_reported_without_its_flag(self):
        entry = "fixture/split_read.py"
        text = 'import os\nROOT = "."\nRECORD = os.path.join(ROOT, "docs", "decisions", "x.md")\n'
        tracked = ["docs/decisions/x.md", "skills/a/SKILL.md"]
        self.assertEqual(doc_name_problems(entry, {"skills"}, text, tracked), ["docs/decisions/x.md (decisions)"],
                         "the split read of a decision record is not reported when the if reads only skills")

    # Control beside it: the same read is no problem once the if reads the decisions group.
    def test_a_split_join_read_of_a_decision_record_with_its_flag_is_no_problem(self):
        entry = "fixture/split_read.py"
        text = 'import os\nROOT = "."\nRECORD = os.path.join(ROOT, "docs", "decisions", "x.md")\n'
        tracked = ["docs/decisions/x.md", "skills/a/SKILL.md"]
        self.assertEqual(doc_name_problems(entry, {"decisions"}, text, tracked), [])


class DocStepsAgreeWithLinuxSplit(ChecksStepBase):
    def test_each_doc_step_run_in_the_linux_split_has_its_groups_condition(self):
        steps = self.steps()
        for name, groups in DOC_STEPS.items():
            for cmd in run_lines(self.named(steps, name)):
                if cmd not in LINUX_SUITES:
                    continue
                with self.subTest(step=name, cmd=cmd):
                    want = doc_scope_condition(tuple(groups))
                    self.assertEqual(LINUX_SUITES[cmd][0], want, "%r: row condition is %r, want %r (%s)" % (cmd, LINUX_SUITES[cmd][0], want, PUSH_RULING))


class DocsOnlyPullRequestSteps(ChecksStepBase):
    def assert_steps_run_by_groups(self, path):
        got = scope_run([path], existing=[path])
        for f in DOC_FLAGS:  # the flags come first: which steps run means nothing without them
            self.assertIn(f, got, "output %s missing for %s: %r" % (f, path, got))
        self.assertEqual(got["code"], "false", "%s set code: %r" % (path, got))
        steps = self.steps()
        ran = {name for name in DOC_STEPS if runs_on(if_of(self.named(steps, name)), got)}
        want = {name for name, groups in DOC_STEPS.items() if set(groups) & doc_groups(path)}
        self.assertEqual(sorted(ran), sorted(want), "%s: the doc steps that run are not the ones that list its groups" % path)

    def test_a_decision_doc_change_runs_exactly_the_steps_that_list_decisions_or_any(self):
        self.assert_steps_run_by_groups("docs/decisions/x.md")

    def test_each_doc_path_runs_exactly_the_steps_that_list_its_groups(self):
        for path, _ in DOC_CASES:
            with self.subTest(path=path):
                self.assert_steps_run_by_groups(path)

    # Named failure: a new decision record does not run the cannot-claim suite. Its slug check stats the record, so a record
    # that names a rule id (the pre-push-hook record) turns that suite's cannot-claim case red, and the step skipped it.
    def test_a_new_decision_record_runs_the_cannot_claim_suite(self):
        path = "docs/decisions/pre-push-hook.md"
        got = scope_run([path])
        self.assertEqual(got.get("doc_decisions"), "true", f"doc_decisions is not on for {path}: {got}")
        self.assertEqual(got.get("code"), "false", f"{path} set code: {got}")
        step = self.named(self.steps(), "Stop-hook cannot-claim suite")
        self.assertTrue(runs_on(if_of(step), got),
                        f"the cannot-claim suite skips a docs-only edit to {path}: its if is {if_of(step)!r}")

    # Named failure: a docs-only edit to the helper-home decision record skips the landed-dirs suite, which opens that record. The
    # flags are read first (P7): the record's decisions flag is on and code is off, then the step's `if:` decides.
    def test_a_docs_only_edit_to_the_helper_home_record_runs_the_landed_dirs_suite(self):
        path = "docs/decisions/builders-cannot-edit-tests.md"
        got = scope_run([path], existing=[path])
        self.assertEqual(got.get("doc_decisions"), "true", f"doc_decisions is not on for {path}: {got}")
        self.assertEqual(got.get("code"), "false", f"{path} set code: {got}")
        step = self.named(self.steps(), "Landed-directory check fixture suite")
        self.assertTrue(runs_on(if_of(step), got),
                        f"the landed-dirs suite skips a docs-only edit to {path}: its if is {if_of(step)!r}")

    # Control beside it: a docs-only edit to a doc that no skill or decision group holds skips the landed-dirs suite, as before.
    def test_a_docs_only_edit_outside_the_skill_and_decision_groups_skips_the_landed_dirs_suite(self):
        path = "docs/notes.md"
        got = scope_run([path], existing=[path])
        self.assertEqual(got.get("doc_other"), "true", f"doc_other is not on for {path}: {got}")
        self.assertEqual(got.get("code"), "false", f"{path} set code: {got}")
        step = self.named(self.steps(), "Landed-directory check fixture suite")
        self.assertFalse(runs_on(if_of(step), got), f"the landed-dirs suite runs for a docs-only edit to {path}: its if is {if_of(step)!r}")


class DocsOnlyQueueRunSteps(ChecksStepBase):
    """A docs-only merge queue run or push picks suites, so its suites output is a list; a pull request's is `all`, so
    DocsOnlyPullRequestSteps never reaches the suites term. Each doc step of the run's groups runs on its doc flag, whatever the list
    names, but for the step of a suite in RECORD_FREE_SUITES (the selector): no record can turn that suite red, so it takes the list as
    a condition. The list leaves it out only when every changed path is a record (decision push-skip-on-proven-tree)."""

    RUNS = (("merge_group", {}), ("push", {"proven": True}))

    def record_free_steps(self, steps):
        free = set(whole_tree_suites("RECORD_FREE_SUITES"))
        return {name for name in DOC_STEPS if free & set(suite_paths(self.named(steps, name)))}

    def records_only(self, path):
        """True when a change to `path` alone is a records-only change to ci-scope.sh: a .md under a record folder that its
        `unmapped` arm does not name."""
        return path not in UNMAPPED_RECORDS and path.endswith(".md") and path.startswith(tuple(f + "/" for f in record_folders()))

    def assert_steps(self, path, event, kw, skipped):
        got = scope_run([path], existing=[path], event=event, base="auto", **kw)
        self.assertEqual(got.get("code"), "false", f"{path} set code: {got}")
        steps = self.steps()
        ran = {name for name in DOC_STEPS if step_runs(if_of(self.named(steps, name)), got, event, draft=kw.get("draft", False))}
        want = {name for name, groups in DOC_STEPS.items() if set(groups) & doc_groups(path)} - skipped
        self.assertEqual(sorted(ran), sorted(want),
                         f"{path} on {event}: the doc steps that run are not the ones wanted; suites {got.get('suites')!r}")

    def test_a_records_only_queue_run_or_push_skips_each_record_free_doc_step(self):
        free = self.record_free_steps(self.steps())
        self.assertTrue(free, "no doc step runs a suite of RECORD_FREE_SUITES, so a records-only run can leave none out")
        paths = [path for path, _ in DOC_CASES if self.records_only(path)]
        self.assertTrue(paths, "no DOC_CASES path is a records-only change")
        for event, kw in self.RUNS:
            for path in paths:
                with self.subTest(event=event, path=path):
                    self.assert_steps(path, event, kw, free)

    # README.md, CLAUDE.md, a map page, a skill page and an agents file are DOC_CASES paths, and no records-only change.
    def test_a_queue_run_or_push_on_any_other_doc_or_an_unmapped_record_runs_each_doc_step_of_its_groups(self):
        paths = [path for path, _ in DOC_CASES if not self.records_only(path)] + list(UNMAPPED_RECORDS)
        for event, kw in self.RUNS:
            for path in paths:
                with self.subTest(event=event, path=path):
                    self.assert_steps(path, event, kw, set())

    def test_a_draft_schedule_or_dispatch_run_on_a_doc_runs_each_doc_step_of_its_groups(self):
        for event, kw in (("pull_request", {"draft": True}), ("schedule", {}), ("workflow_dispatch", {})):
            # README.md is no record: a draft runs each step of its groups there too.
            for path in [p for p, _ in DOC_CASES if self.records_only(p)] + ["README.md"]:
                with self.subTest(event=event, path=path):
                    got = scope_run([path], existing=[path], event=event, base="auto", **kw)
                    steps = self.steps()
                    ran = {name for name in DOC_STEPS if step_runs(if_of(self.named(steps, name)), got, event, draft=kw.get("draft", False))}
                    want = {name for name, groups in DOC_STEPS.items() if set(groups) & doc_groups(path)}
                    self.assertEqual(sorted(want - ran), [], f"{path} on {event}: a doc step of its groups is skipped: {got}")

    # Named failure: a doc step whose suite is not record-free takes the suites list as a condition, so a queue run that does not
    # pick its suite skips its doc change. A doc step may lose a run only through RECORD_FREE_SUITES.
    def test_each_doc_flag_alone_starts_each_step_that_reads_it_unless_its_suite_is_record_free(self):
        free = set(whole_tree_suites("RECORD_FREE_SUITES"))
        steps = [st for st in self.steps() if doc_flags_of(if_of(st)) and not free & set(suite_paths(st))]
        self.assertTrue(steps, "no step of the lint jobs reads a doc flag, so this case would pass on nothing")
        base = scope_run(["README.md"], existing=["README.md"], event="merge_group", base="auto")
        off = dict(base, code="false", suites=" ", records_only_skip="false", **{f: "false" for f in DOC_FLAGS})
        for st in steps:
            for group in sorted(doc_flags_of(if_of(st))):
                with self.subTest(step=identity(st), flag=group):
                    got = dict(off, **{"doc_" + group: "true"})
                    self.assertTrue(step_runs(if_of(st), got, "merge_group"), f"doc_{group} alone does not start it: {if_of(st)!r}")


# A failed step does not stop the later steps of the `checks` job. Every test and lint step runs, and the job ends red when any step
# failed. A step keeps running when `!cancelled()` is a top-level `&&` part of its `if:`,
# joined with its own condition. GitHub reads a step with no `if:` as success(), which stops at the first failure.
KEEP_RUNNING = "!cancelled()"
# The steps with no keep-running condition, by label: the checkout, which every later step needs, and setup-python, which every later
# step runs under. No other step is exempt: a step with no `if:` is skipped once an earlier step fails, and the steps that use its
# tools then fail for a missing tool. A label is the step's name, else `uses:` and its action path (no pin).
KEEP_RUNNING_EXEMPT = ("uses: actions/checkout", "uses: actions/setup-python")


def step_label(st):
    name = ws.step_key(st, "name")
    if name is not None:
        return yaml_scalar(name)
    uses = ws.step_key(st, "uses")
    return ("uses: " + yaml_scalar(uses).split("@")[0]) if uses is not None else "(no name, no uses)"


def keeps_running(expr):
    """True when a step's raw `if:` (or None, which GitHub reads as success()) has `!cancelled()` as a top-level `&&` part."""
    return KEEP_RUNNING in top_level_conjuncts(expr)


def family_job_steps(text, jobs=LINT_FAMILY):
    """(job, step) for each step of each job in `jobs` (the lint family by default), job by job in family order. A job the workflow
    lacks adds none; the presence test names it."""
    pairs = []
    for job in jobs:
        block = ws.job_block(text, job)
        if block is not None:
            pairs += [(job, st) for st in ws.step_blocks(block)]
    return pairs


def stops_at_a_failure(steps):
    """The labels of the steps a failed step skips: each one outside the exemption with no keep-running condition. A wait step takes no
    `if:` and always runs."""
    return [step_label(st) for st in steps
            if step_label(st) not in KEEP_RUNNING_EXEMPT and not ws.is_wait_step(st) and not keeps_running(ws.step_key(st, "if"))]


def family_steps(text):
    """The steps of each lint family job (LINT_FAMILY), job by job in family order (family_job_steps without the job)."""
    return [st for _, st in family_job_steps(text)]


class KeepRunningAfterFailure(unittest.TestCase):
    """On checks.yml: every step of the lint family jobs after the checkout and setup steps keeps running after a failure, and no
    step is allowed to go green past one (continue-on-error). Each case reads the real file."""

    def steps(self):
        text = read_repo(WORKFLOW)
        for job in LINT_FAMILY:
            self.assertIsNotNone(ws.job_block(text, job), "%s has no `%s` job" % (WORKFLOW, job))
        return family_steps(text)

    def test_each_step_after_setup_carries_the_keep_running_condition(self):
        # Named failure: a step with no `if:`, or an `if:` without `!cancelled()` as a top-level part, stops at the first failed step.
        missing = stops_at_a_failure(self.steps())
        self.assertEqual(missing, [], "%d step(s) of the lint family lack %s as a top-level part of their if:, so a failure stops them: %s"
                         % (len(missing), KEEP_RUNNING, missing))

    def test_no_step_of_the_checks_job_uses_continue_on_error(self):
        # Named failure: continue-on-error on a step, or on the job, lets a red step leave the job green.
        found = [step_label(st) for st in self.steps() if ws.step_key(st, "continue-on-error") is not None]
        self.assertEqual(found, [], "these steps set continue-on-error, so a red step leaves the job green: %s" % found)
        text = read_repo(WORKFLOW)
        for job in LINT_FAMILY:
            job_level = re.search(r"^    continue-on-error:", ws.job_block(text, job) or "", re.M)
            self.assertIsNone(job_level, "the %s job sets continue-on-error at job level, so a red step leaves it green" % job)

    def test_the_exemption_names_only_steps_of_the_checks_job_and_each_once(self):
        # Named failure: an exemption names no step of the family, so it is stale, or it repeats, so it is no one list.
        labels = [step_label(st) for st in self.steps()]
        stale = [n for n in KEEP_RUNNING_EXEMPT if n not in labels]
        self.assertEqual(stale, [], "these exempt labels name no step of the lint family: %s" % stale)
        self.assertEqual(len(set(KEEP_RUNNING_EXEMPT)), len(KEEP_RUNNING_EXEMPT), "the exemption list repeats a label")

    def test_the_keep_running_reader_takes_only_a_top_level_conjunct(self):
        # Scanner cases (building-scanner-respects-strings): a comment opener or a doubled quote inside a string is text, and a
        # `!cancelled()` under an `||`, inside quotes, or with a lone quote before it is no keep-running condition.
        self.assertTrue(keeps_running("${{ !cancelled() }}"))
        self.assertTrue(keeps_running("${{ needs.scope.outputs.code == 'true' && !cancelled() }}"))
        self.assertTrue(keeps_running("${{ (a || b) && !cancelled() }}"))
        self.assertTrue(keeps_running("${{ x == '#' && !cancelled() }}"))
        self.assertTrue(keeps_running("${{ a == 'it''s' && !cancelled() }}"))
        self.assertFalse(keeps_running("${{ a || !cancelled() }}"))
        self.assertFalse(keeps_running("${{ x == '!cancelled()' }}"))
        self.assertFalse(keeps_running("${{ x == 'Don't' && !cancelled() }}"))
        self.assertFalse(keeps_running(None))
        # A wait step is one by its `wait-all:` key and no `run:`, never by its name.
        wait, run = "      - name: Wait for every suite\n        wait-all:\n", "        run: python3 lint/x.py\n"
        self.assertEqual(stops_at_a_failure([wait, wait.replace("Wait for every suite", "Any name")]), [])
        self.assertEqual(stops_at_a_failure([wait + run, "      - name: Wait for every suite\n" + run]), ["Wait for every suite"] * 2)


class CodeCheckToolsKeepRunning(unittest.TestCase):
    """F1, on checks.yml. The code-check tools step has no `if:`, so a failed step before it skips it, and the Code-check action suite after
    it reds for the missing tool. The exemption list holds only the checkout and setup steps."""

    steps = KeepRunningAfterFailure.steps

    def test_code_check_tools_carries_the_keep_running_condition(self):
        # Named failure: "Code-check tools" has no `if:`, so it does not keep running after a failed step.
        found = [st for st in self.steps() if step_label(st) == "Code-check tools"]
        self.assertEqual(len(found), 1, "the lint family has %d steps labelled Code-check tools, want one" % len(found))
        raw = ws.step_key(found[0], "if")
        self.assertTrue(keeps_running(raw), "Code-check tools does not keep running after a failed step: its if is %r" % raw)

    def test_each_exempt_step_is_the_checkout_or_a_setup_step(self):
        # Control: the two exempt steps are the checkout and a setup step, each one a step every later step needs.
        loose = [n for n in KEEP_RUNNING_EXEMPT
                 if not (n.startswith("uses: actions/checkout") or n.startswith("uses: actions/setup-"))]
        self.assertEqual(loose, [], "these exempt steps are neither the checkout nor a setup step: %s" % loose)


def fallback_steps(steps):
    """The identities of the steps whose `if:` has the event fallback as a top-level `||` term beside a term that reads a scope output."""
    found = []
    for st in steps:
        expr = if_of(st)
        if expr is None:
            continue
        terms = top_level_disjuncts(drop_condition(unwrap(expr)))  # the records-only conjunct comes off: `(E) && RECORDS_ONLY` reads E
        if FALLBACK in terms and any("needs.scope.outputs." in t for t in terms):
            found.append(identity(st))
    return found


class LinuxSuiteStepsObeyTheirFlag(unittest.TestCase):
    """The event fallback comes off each Linux suite step's `if:` (PUSH_RULING). A step whose flag is false is skipped on a push as on a
    pull request. ci-scope.sh turns every flag on for a push, so no push run changes its verdict."""

    def setUp(self):
        self.text = read_repo(WORKFLOW)

    def test_each_linux_suite_job_is_in_the_workflow_on_ubuntu(self):
        for job in LINUX_SUITE_JOBS:
            with self.subTest(job=job):
                block = ws.job_block(self.text, job)
                self.assertIsNotNone(block, "%s is not a job of %s, so the case reads none of its steps" % (job, WORKFLOW))
                self.assertRegex(block, r"(?m)^    runs-on: ubuntu-latest$", "%s is not an ubuntu job; the Linux case reads it" % job)

    def test_no_linux_suite_step_holds_the_event_fallback_beside_its_scope_flag(self):
        for job in LINUX_SUITE_JOBS:
            with self.subTest(job=job):
                got = fallback_steps(ws.step_blocks(ws.job_block(self.text, job)))
                self.assertEqual(got, [], "%s: these steps hold `%s` beside a scope flag, so a push runs them with the flag false (%s): %s"
                                 % (job, FALLBACK, PUSH_RULING, got))

    def test_a_step_whose_flag_is_false_is_skipped_on_a_push_as_on_a_pull_request(self):
        for job in LINUX_SUITE_JOBS:
            for st in ws.step_blocks(ws.job_block(self.text, job)):
                expr = job_if_without_records(if_of(st))  # the records-only skip is no flag: SuiteStepsTakeTheRecordsOnlySkip pins it
                if expr is None or "needs.scope.outputs." not in expr:
                    continue
                with self.subTest(job=job, step=identity(st)):
                    self.assertFalse(eval_if(expr, "pull_request", "false"), "%s: step %r runs on a pull request with its flag false: %r"
                                     % (job, identity(st), expr))
                    self.assertFalse(eval_if(expr, "push", "false"), "%s: step %r runs on a push with its flag false (%s): %r"
                                     % (job, identity(st), PUSH_RULING, expr))

    def test_the_windows_steps_stay_outside_the_case_and_keep_the_fallback(self):
        # Control: the case reads only the Linux suite jobs, and the Windows steps keep their fallback.
        for job in ("checks-windows", "checks-windows-rest"):
            with self.subTest(job=job):
                self.assertNotIn(job, LINUX_SUITE_JOBS)
                flagged = [st for st in ws.step_blocks(ws.job_block(self.text, job)) if "needs.scope.outputs." in (if_of(st) or "")]
                self.assertTrue(any(eval_if(if_of(st), "push", "false") for st in flagged),
                                "%s: no step runs on a push with its flag false, so the Windows fallback is gone; the ruling covers Linux only" % job)


class FallbackStepShapes(unittest.TestCase):
    """fallback_steps on one-job fixtures: the step shapes the case must tell apart. Each value is one `if:` as checks.yml writes it."""

    def flagged(self, *values):
        text = "".join("      - name: step %d\n        if: %s\n        run: echo %d\n" % (i, v, i) for i, v in enumerate(values))
        return fallback_steps(ws.step_blocks(text))

    def test_the_fallback_beside_a_flag_is_flagged(self):
        self.assertEqual(self.flagged("${{ needs.scope.outputs.code == 'true' || github.event_name != 'pull_request' }}"), ["step 0"])

    def test_the_fallback_inside_the_keep_running_pair_is_flagged(self):
        self.assertEqual(self.flagged("${{ !cancelled() && (needs.scope.outputs.code == 'true' || github.event_name != 'pull_request') }}"),
                         ["step 0"])

    def test_the_flag_alone_is_not_flagged(self):
        self.assertEqual(self.flagged("${{ !cancelled() && needs.scope.outputs.code == 'true' }}"), [])

    def test_a_fallback_with_no_scope_flag_is_not_flagged_here(self):
        # A step with no scope flag is the existing rules' case (ScopeConditionOnNoMdSteps and the MAIN_STEPS pins), not this one.
        self.assertEqual(self.flagged("${{ github.event_name != 'pull_request' }}"), [])

    def test_a_flag_and_not_pull_request_is_no_fallback(self):
        # On a push the flag decides this step, so it is no fallback.
        self.assertEqual(self.flagged("${{ needs.scope.outputs.code == 'true' && github.event_name != 'pull_request' }}"), [])

    def test_a_lone_quote_in_a_trailing_comment_does_not_hide_the_fallback(self):
        self.assertEqual(self.flagged("${{ needs.scope.outputs.code == 'true' || github.event_name != 'pull_request' }} # don't"), ["step 0"])

    def test_an_empty_job_has_no_fallback_step(self):
        self.assertEqual(fallback_steps(ws.step_blocks("")), [])

    def test_every_step_of_a_full_job_is_named(self):
        values = ["${{ needs.scope.outputs.code == 'true' || github.event_name != 'pull_request' }}"] * 40
        self.assertEqual(self.flagged(*values), ["step %d" % i for i in range(40)])


class KeepRunningTopLevelOr(unittest.TestCase):
    """F2. GitHub reads `!cancelled() && x || y` as `(!cancelled() && x) || y`, so a step with that condition runs after a failure
    through `y`. Only a `||` inside parentheses after the guard keeps the guard a top-level conjunct."""

    def test_a_top_level_or_after_the_guard_is_not_keep_running(self):
        # Named failure: keeps_running takes the guard as a conjunct of an `||` expression, so the step runs past a failure it should not.
        for expr in ("${{ !cancelled() && x || y }}",
                     "${{ !cancelled() && needs.scope.outputs.code == 'true' || github.event_name != 'pull_request' }}",
                     "${{ !cancelled() && a && b || c }}"):
            with self.subTest(expr=expr):
                self.assertFalse(keeps_running(expr), "keeps_running reads %r as keep-running, but GitHub reads its `||` at the top level" % expr)

    def test_a_parenthesised_or_after_the_guard_is_keep_running(self):
        # Control: the `||` inside parentheses is one condition, so the guard stays a top-level conjunct.
        for expr in ("${{ !cancelled() && (x || y) }}", "${{ !cancelled() && x && (y || z) }}"):
            with self.subTest(expr=expr):
                self.assertTrue(keeps_running(expr), "keeps_running does not keep %r running, but its `||` is inside parentheses" % expr)


class SuiteStepsTakeTheRecordsOnlySkip(unittest.TestCase):
    """ci-scope.sh sets records_only_skip on a comment-only delta too, so a job that starts on such a run (checks
    does, for its comment lints) reads each suite step's own if:. A suite step without the skip clause runs its suite on that run.
    Each suite step of the three lint jobs must read the clause; a step that runs a suite and reads no clause is named."""

    def test_each_suite_step_in_the_three_lint_jobs_reads_the_records_only_skip(self):
        text = read_repo(WORKFLOW)
        for job in SPLIT_JOBS:
            steps = suite_steps(text, job)
            self.assertTrue(steps, "the fixture: %s holds no suite step" % job)
            for name, cond in steps:
                with self.subTest(job=job, step=name):
                    self.assertIn(RECORDS_ONLY_CONDITION, cond or "",
                                  "%s / %r runs a suite and its if: %r has no records-only skip" % (job, name, cond))
        for job, guests in GUESTS.items():
            conds = dict(suite_steps(text, job))
            for name in guests:
                with self.subTest(job=job, step=name):
                    self.assertIn(name, conds, "%s holds no suite step %r" % (job, name))
                    self.assertIn(RECORDS_ONLY_CONDITION, conds[name] or "",
                                  "%s / %r runs a suite and its if: %r has no records-only skip" % (job, name, conds[name]))


# The long CI steps the hang stop wraps (decision hang-stop): (job, step name, the command the
# step runs today, the env it keeps). The wrap keeps each command and each env value, so no shard or slice is lost.
HANG_WRAP = (
    ("checks-install-checkout", "install.sh checkout-detection suite (shard 1 of 4)", INSTALL_CMD, {INSTALL_SHARD_VAR: "1/4"}),
    ("checks-install-checkout-2", "install.sh checkout-detection suite (shard 2 of 4)", INSTALL_CMD, {INSTALL_SHARD_VAR: "2/4"}),
    ("checks-install-checkout-3", "install.sh checkout-detection suite (shard 3 of 4)", INSTALL_CMD, {INSTALL_SHARD_VAR: "3/4"}),
    ("checks-install-checkout-4", "install.sh checkout-detection suite (shard 4 of 4)", INSTALL_CMD, {INSTALL_SHARD_VAR: "4/4"}),
    ("shell-macos", "install.sh checkout-detection suite (shard 1 of 2)", INSTALL_CMD, {INSTALL_SHARD_VAR: "1/2"}),
    ("shell-macos-2", "install.sh checkout-detection suite (shard 2 of 2)", INSTALL_CMD, {INSTALL_SHARD_VAR: "2/2"}),
    ("checks-macos", "Guard fixture suite (macOS slice)", MACOS_GUARD, MACOS_SLICE_ENV),
    ("checks-guard-progress", "Guard progress beat suite", "python3 hooks/test_guard_beat.py", {}),
)
# The hang stop is 600 s on every job (decision hang-stop): a step sets it to 600, or leaves it to the default.
HANG_STOP_SECONDS = "600"
MUTATION_JOBS = (*MUTATE_JOBS, "mutation-report")  # the shard jobs, then the report job (lint/test_windows_split.py)


def hang_step(text, job, name):
    """The step of `job` named `name`, read with the step parser (lint/workflow_steps.py), or None."""
    return next((st for st in ws.step_blocks(ws.job_block(text, job) or "") if identity(st) == name), None)


def timeout_lines():
    """'file:line' for each line that sets timeout-minutes: a job's, a step's, or a composite action's step, in every workflow file
    and every actions/*/action.yml. A comment that names the key is no setting: the line must start with the key."""
    rels = [os.path.join(".github", "workflows", n) for n in sorted(os.listdir(os.path.join(ROOT, ".github", "workflows")))]
    actions = os.path.join(ROOT, "actions")
    rels += [os.path.join("actions", n, "action.yml") for n in sorted(os.listdir(actions))
             if os.path.isfile(os.path.join(actions, n, "action.yml"))]
    found = []
    for rel in rels:
        for i, line in enumerate(read_repo(rel).split("\n"), 1):
            if re.match(r"\s*(?:- )?timeout-minutes:", line):
                found.append("%s:%d" % (rel, i))
    return found


def workflow_job_caps():
    """{(workflow file name, job): its job-level timeout-minutes as written, or None} for every job of every file in .github/workflows.
    A job's block comes from the step parser's one home (ws.job_block); the cap is the one line at four spaces."""
    folder = os.path.join(ROOT, ".github", "workflows")
    caps = {}
    for name in sorted(n for n in os.listdir(folder) if n.endswith((".yml", ".yaml"))):
        text = read_repo(os.path.join(".github", "workflows", name))
        m = re.search(r"^jobs:[ \t]*$(.*)", text, re.M | re.S)
        for job in re.findall(r"^  ([\w-]+):[ \t]*$", m.group(1) if m else "", re.M):
            cap = re.search(r"^    timeout-minutes:[ \t]*([^\s#]+)", ws.job_block(text, job) or "", re.M)
            caps[(name, job)] = cap.group(1) if cap else None
    return caps


# The suites term every suite step carries (decision scope-queue-steps; test_ci_scope.suites_term): the step runs when the suites output is
# `all`, or lists the step's own suite, padded.
SUITES_TERM_READ = re.compile(r"contains\(needs\.scope\.outputs\.suites, ' ([^']*) '\)")


def without_suites_term(expr):
    """`expr` with its suites term taken off (drop_suites_term, the one home of that read), so a check of the other reads sees only those."""
    return drop_suites_term(expr) or ""


def python_test_suite(path):
    """True for a Python suite the selector picks: a `test_*.py` file, the name the selector reads (lint_suites_main)."""
    return re.fullmatch(r"(?:.*/)?test_[^/]*\.py", path) is not None


# The suite steps no suites term reaches, each with its reason. Each step's if: names no suites term: it runs on every run that is not
# records-only, or on its own scope flag, as its reason says. The selector picks only Python test suites (python_test_suite), so a step
# that runs any other suite is always-on: the selector cannot see its helpers. Each name must be a suite step of a split job that runs a
# non-Python file; a stale name fails (SuiteStepsNameTheirOwnSuite.test_each_always_on_step_is_a_real_suite_step_of_its_kind).
ALWAYS_ON_SUITE_STEPS = {
    "Record stamp engine fixture suite": "a Node suite (actions/stamp/test_stamp.mjs), on every run that is not records-only",
    "Scanner trap suite": "a Node suite (lint/test_scanner_traps.mjs), on every run that is not records-only",
    "Record stamp action fixture suite": "a shell suite (actions/stamp/test_action.sh), on every run that is not records-only",
    "sim-test fixture suite": "a shell suite (lint/test_sim_test.sh), on its own shell_macos flag, not on the suites term",
    "Opt-in CI template fixture suites": "the selector cannot see their helpers: its shell and Node suites run on every run that is not records-only",
}
# The Python suite steps that name no suites term either, each with its reason. A loop-read step: the selector reads a test file's imports
# and reads (hooks/mutate_guard.py), so it cannot follow the runner files that lint/test_zero_case_runs.py takes from a list in a loop; a
# term would skip the step on a queue run that changes one of them. A whole-tree CI step: it compares the whole tree against its base commit,
# so it must run on every run that is not records-only. Each name must be a suite step of a split job that runs only Python test files.
LOOP_READ_SUITE_STEPS = {
    "Zero-case runs suite": "its runner files come from the RUNNERS list in a loop, which the selector cannot follow: it runs on every run that is not records-only",
}
WHOLE_TREE_SUITE_STEPS = {
    "Scope differential suite": "it compares the whole tree against its base commit, so it must run on every run that is not records-only",
}
UNTERMED_SUITE_STEPS = {**ALWAYS_ON_SUITE_STEPS, **LOOP_READ_SUITE_STEPS, **WHOLE_TREE_SUITE_STEPS}


class SuiteStepsNameTheirOwnSuite(unittest.TestCase):
    """Reading stated here (the brief's literal reading): every suite step of the split jobs, flag-gated or not, names its own suite in
    its if:, except the UNTERMED_SUITE_STEPS names. The plan's narrower reading (the 65 steps whose only scope read is the records-only
    skip) is an Input Needed item. A step's own suite is the one its run line names (test_ci_scope.suite_paths)."""

    def suite_steps_of_split_jobs(self):
        text = read_repo(WORKFLOW)
        return [(job, st) for job, st in split_steps(text) if runs_suite(st)]

    def test_every_suite_step_names_its_own_suite_and_no_other(self):
        for job, st in self.suite_steps_of_split_jobs():
            name = identity(st)
            if name in UNTERMED_SUITE_STEPS:
                continue
            paths = suite_paths(st)
            with self.subTest(job=job, step=name):
                raw = value(st, "if") or ""
                named = SUITES_TERM_READ.findall(raw)
                self.assertTrue(paths, "%s / %r is a suite step with no suite path" % (job, name))
                self.assertEqual(sorted(set(named)), sorted(set(paths)),
                                 "%s / %r runs %s and its if: %r must name exactly that suite in the suites term" % (job, name, paths, raw))
                self.assertIn("needs.scope.outputs.suites == 'all'", raw, "%s / %r: the term takes every step on suites all" % (job, name))
                self.assertIn(RECORDS_ONLY_CONDITION, raw, "%s / %r keeps the records-only skip beside its term" % (job, name))

    def test_each_always_on_step_is_a_real_suite_step_of_its_kind(self):
        """A step in ALWAYS_ON_SUITE_STEPS runs a suite that is not Python. A step in LOOP_READ_SUITE_STEPS or WHOLE_TREE_SUITE_STEPS runs
        only Python suites. A stale name fails for any of these sets."""
        found = {identity(st): (job, paths) for job, st in self.suite_steps_of_split_jobs() for paths in [suite_paths(st)]}
        for name, reason in UNTERMED_SUITE_STEPS.items():
            with self.subTest(step=name):
                self.assertTrue(reason.strip(), "the entry %r has no reason" % name)
                self.assertIn(name, found, "unterminated step %r is no suite step of the split jobs: a stale name" % name)
                paths = found[name][1]
                if name in ALWAYS_ON_SUITE_STEPS:
                    self.assertFalse(all(python_test_suite(p) for p in paths),
                                     "always-on step %r runs only Python test suites %s: the selector sees those, so it takes the term" % (name, paths))
                else:
                    self.assertTrue(all(python_test_suite(p) for p in paths),
                                    "step %r runs a non-Python suite %s, outside ALWAYS_ON_SUITE_STEPS: it belongs there" % (name, paths))

    def test_every_non_python_suite_step_is_always_on(self):
        for job, st in self.suite_steps_of_split_jobs():
            name = identity(st)
            if not all(python_test_suite(p) for p in suite_paths(st)):
                with self.subTest(job=job, step=name):
                    self.assertIn(name, ALWAYS_ON_SUITE_STEPS, "%s / %r runs a non-Python suite %s and has no always-on reason" % (job, name, suite_paths(st)))

    def test_each_always_on_step_carries_no_suites_term(self):
        """A step in UNTERMED_SUITE_STEPS names no suites term: the selector never picks its suites, so a term would skip them on a queue run."""
        for job, st in self.suite_steps_of_split_jobs():
            name = identity(st)
            if name in UNTERMED_SUITE_STEPS:
                with self.subTest(job=job, step=name):
                    raw = value(st, "if") or ""
                    self.assertNotIn("needs.scope.outputs.suites", raw, "%s / %r is always-on and carries a suites term: %r" % (job, name, raw))


class ScopeDifferentialStep(unittest.TestCase):
    """The Scope differential suite compares the whole tree against its base commit, so its if: is the records-only skip alone (no scope
    flag, no suites term: WHOLE_TREE_SUITE_STEPS), and its env takes the base from the pull request's base sha."""

    NAME = "Scope differential suite"
    JOB = "checks-3"
    IF = "!cancelled() && needs.scope.outputs.records_only_skip != 'true'"
    BASE_CHAIN = "github.event.pull_request.base.sha || github.event.merge_group.base_sha || github.sha"

    def step(self):
        text = read_repo(WORKFLOW)
        st = next((s for s in ws.step_blocks(ws.job_block(text, self.JOB) or "") if identity(s) == self.NAME), None)
        self.assertIsNotNone(st, "job %s has no step named %r, so this pin reads nothing" % (self.JOB, self.NAME))
        return st

    def test_the_step_runs_on_every_run_that_is_not_records_only(self):
        got = unwrap(value(self.step(), "if"))
        self.assertEqual(got, self.IF, "the step's if: must be exactly the records-only skip, with no scope flag: %r" % got)

    def test_the_step_takes_its_base_from_the_pull_request_base_sha(self):
        base = unwrap(ws.step_env(self.step()).get("SCOPE_DIFF_BASE"))
        self.assertIsNotNone(base, "the step has no SCOPE_DIFF_BASE env, so the differential has no base to compare against")
        self.assertEqual(base, self.BASE_CHAIN, "the step's SCOPE_DIFF_BASE must take the pull request's base, then the merge group's, then this commit, in that order: %r" % base)


class HangStopWrap(unittest.TestCase):
    """The long CI steps run under the hang shell (test_hang_shell.py): each keeps its command and env, its hang stop is the 600 s
    default, and no step or job carries a time cap. GitHub's own job limit is a job's net (decision hang-stop).
    The step parser reads the step keys. A job-level key is read by the one-line match lint/test_windows_split.py uses for a job's
    timeout-minutes, since the step parser has no job-level reader."""

    def setUp(self):
        self.text = read_repo(WORKFLOW)

    def step(self, job, name):
        st = hang_step(self.text, job, name)
        self.assertIsNotNone(st, "%s has no step named %r" % (job, name))
        return st

    def test_each_wrapped_step_runs_its_own_command(self):
        # The command stays whole, bare or behind bin/verdict: the hang shell (test_hang_shell.py HangShellWiring) is the stop now.
        for job, name, cmd, _env in HANG_WRAP:
            with self.subTest(step=name):
                got = ws.drop_comment(ws.run_body(self.step(job, name)) or "").strip()
                self.assertIn(got, (cmd, VERDICT_RUN + cmd), "%s: step %r runs %r, want its own command %r, bare or behind bin/verdict"
                              % (job, name, got, cmd))

    def test_each_wrapped_step_keeps_its_env_arguments(self):
        for job, name, _cmd, env in HANG_WRAP:
            with self.subTest(step=name):
                got = ws.step_env(self.step(job, name))
                for key, want in env.items():
                    self.assertEqual(got.get(key), want, "%s: step %r env %s is %r, want %r (an argument the wrap must keep)"
                                     % (job, name, key, got.get(key), want))

    def test_each_wrapped_step_keeps_the_hang_stop_at_600_seconds(self):
        for job, name, _cmd, _env in HANG_WRAP:
            with self.subTest(step=name):
                got = ws.step_env(self.step(job, name)).get("VERDICT_HANG_SECONDS")
                self.assertIn(got, (None, HANG_STOP_SECONDS), "%s: step %r VERDICT_HANG_SECONDS is %r, want none (the 600 s default) or %s: "
                              "every job has the same hang stop" % (job, name, got, HANG_STOP_SECONDS))

    def test_each_wrapped_step_sets_the_full_log_switch_to_one(self):
        for job, name, _cmd, _env in HANG_WRAP:
            with self.subTest(step=name):
                got = ws.step_env(self.step(job, name)).get(VERDICT_FULL_LOG_VAR)
                self.assertIsNotNone(got, "%s: step %r sets no VERDICT_FULL_LOG, so its FAIL or HANG shows only the excerpt (decision hang-stop)"
                                     % (job, name))
                self.assertEqual(yaml_scalar(got), "1", "%s: step %r VERDICT_FULL_LOG is %r, want 1" % (job, name, got))

    def test_no_other_step_sets_the_full_log_switch(self):
        # The steps that set the switch are a subset of HANG_WRAP, and no other line sets it. A job-level
        # env would reach every step of its job, and it is no step's env, so the line count catches it.
        found = set()
        for job in all_jobs(self.text):
            for st in ws.step_blocks(ws.job_block(self.text, job) or ""):
                if VERDICT_FULL_LOG_VAR in ws.step_env(st):
                    found.add((job, identity(st)))
        wrapped = {(job, name) for job, name, _, _ in HANG_WRAP}
        self.assertLessEqual(found, wrapped, "steps outside HANG_WRAP set VERDICT_FULL_LOG: %s" % sorted(found - wrapped))
        set_lines = [line for line in self.text.splitlines() if re.match(r"\s*%s:" % VERDICT_FULL_LOG_VAR, line)]
        self.assertEqual(len(set_lines), len(found), "VERDICT_FULL_LOG is set on %d lines but on %d steps: a job or top-level env sets it"
                         % (len(set_lines), len(found)))

    def test_no_workflow_job_step_or_action_step_carries_a_timeout(self):
        # Named failure: a workflow job or step, or a composite action's step, still sets timeout-minutes. Decision
        # time-limits-end-hangs-only removes every time cap. A job with none ends at GitHub's own 360 minutes, and the hang stop ends a hang first.
        # Scope first: the scan reads checks.yml's jobs, and each of the 28 jobs that held the 75 cap is among them.
        jobs = workflow_job_caps()
        self.assertIn((os.path.basename(WORKFLOW), "checks-install-checkout"), jobs, "the scan read no checks.yml job, so it proves nothing")
        for job in CAP_75_JOBS:
            with self.subTest(job=job):
                self.assertIn((os.path.basename(WORKFLOW), job), jobs, "checks.yml has no %s job" % job)
        found = timeout_lines()
        self.assertEqual(found, [], "these lines still set a time cap, which decision time-limits-end-hangs-only removes: %s" % ", ".join(found))

    def test_exactly_the_wrapped_steps_run_through_the_hang_shell(self):
        # The wrapped steps run under the workflow's hang shell (test_hang_shell.py),
        # so each inherits the default shell, which calls the wrapper, and none names a shell of its own.
        self.assertIn(WRAPPER, top_default_shell(self.text) or "", "checks.yml's top-level defaults.run.shell does not call %s, "
                      "so the wrapped steps have no hang stop" % WRAPPER)
        for job, name, _cmd, _env in HANG_WRAP:
            with self.subTest(step=name):
                self.assertIsNone(ws.step_key(self.step(job, name), "shell"), "%s: step %r names its own shell, which skips the hang shell"
                                  % (job, name))
                own = job_default_shell(ws.job_block(self.text, job) or "")
                self.assertTrue(own is None or WRAPPER in own, "%s sets its own defaults.run.shell %r, which skips the hang shell" % (job, own))

    def test_exactly_the_wrapped_steps_run_through_verdict(self):
        routed = set()
        for job in all_jobs(self.text):
            for st in ws.step_blocks(ws.job_block(self.text, job) or ""):
                if ws.drop_comment(ws.run_body(st) or "").strip().startswith(VERDICT_RUN):
                    routed.add((job, identity(st)))
        self.assertEqual(routed, {(job, name) for job, name, _, _ in HANG_WRAP},
                         "the steps that run through bin/verdict are not those of HANG_WRAP (decision hang-stop)")

    def test_no_windows_job_step_sets_a_time_cap_or_a_stop_other_than_the_hang_stop(self):
        # The Windows steps get the same hang stop as the rest: none sets it, or sets it to 600 (the stop works on Windows through the job object).
        for job in sorted(windows_jobs(self.text)):
            with self.subTest(job=job):
                for st in ws.step_blocks(ws.job_block(self.text, job) or ""):
                    got = ws.step_env(st).get("VERDICT_HANG_SECONDS")
                    self.assertIn(got, (None, HANG_STOP_SECONDS), "%s: step %r sets VERDICT_HANG_SECONDS %r, want none or %s, the hang stop on every job"
                                  % (job, identity(st), got, HANG_STOP_SECONDS))

    def test_each_mutation_step_keeps_the_hang_stop_and_the_hang_shell(self):
        # A mutation step gets the same stop as every step: no output and no CPU for 600 s. Its longest quiet stretch on a full queue run
        # was 199 s, so the hang stop never reaches it. Named failure: a mutation step sets its own hang stop, or names its own shell,
        # which skips the hang shell.
        for job in MUTATION_JOBS:
            with self.subTest(job=job):
                body = ws.job_block(self.text, job)
                self.assertIsNotNone(body, "%s is not a job in %s" % (job, WORKFLOW))
                wrapper = job_default_shell(body) or top_default_shell(self.text) or ""
                self.assertIn(WRAPPER, wrapper, "%s runs its steps through %r, not the hang shell %s" % (job, wrapper, WRAPPER))
                for st in ws.step_blocks(body):
                    env = ws.step_env(st)
                    self.assertIn(env.get("VERDICT_HANG_SECONDS"), (None, HANG_STOP_SECONDS),
                                  "%s: step %r has VERDICT_HANG_SECONDS %r, want none or %s, the hang stop every step has"
                                  % (job, identity(st), env.get("VERDICT_HANG_SECONDS"), HANG_STOP_SECONDS))
                    self.assertIsNone(ws.step_key(st, "shell"), "%s: step %r names its own shell, which skips the hang shell" % (job, identity(st)))


# The folder a mutation shard saves its verdicts in: the name hooks/mutate_shared.py reads (VERDICT_DIR_ENV).
MUTATE_VERDICT_VAR = "MUTATE_VERDICT_DIR"
RUNNER_TEMP = "${{ runner.temp }}/"
RESTORE_ACTION = "actions/cache/restore"
SAVE_ACTION = "actions/cache/save"
GUARD_SCOPE = "needs.scope.outputs.guard == 'true'"
FULL_SHA = re.compile(r"@[0-9a-f]{40}$")


def github_expr(name):
    """The `${{ github.<name> }}` expression in a cache key, spaced as the workflow writes it or not."""
    return re.compile(r"\$\{\{\s*github\.%s\s*\}\}" % re.escape(name))


class MutateVerdictCache(unittest.TestCase):
    """Each mutation shard job keeps its per-mutant verdicts across a rerun of the same run (decision hang-stop: a stopped run resumes).
    Per shard job: the shard step sets MUTATE_VERDICT_DIR to a folder under runner.temp; an actions/cache/restore step before it and an
    actions/cache/save step after it both use that folder. The restore key names the job and the run id, and a rerun (a later attempt of
    the same run id) finds attempt 1's save through a restore-keys prefix: a cache key matches only exactly, so a prefix is the only way.
    The save key names the job, the run id and the run attempt, since a cache key cannot be overwritten and each job saves its own.
    The save step runs after a failed shard step (always()). Both cache steps carry the shard step's scope condition."""

    def setUp(self):
        self.text = read_repo(WORKFLOW)

    def shard(self, index, job):
        """(the job's steps, the index of its shard step). The scope is read first: the shard step must carry the guard scope."""
        steps = ws.step_blocks(ws.job_block(self.text, job) or "")
        name = "Guard mutation test, shard %d/%d" % (index, len(MUTATE_JOBS))
        found = [i for i, st in enumerate(steps) if value(st, "name") == name]
        self.assertEqual(len(found), 1, "%s: want one step named %r, found %d" % (job, name, len(found)))
        self.assertEqual(top_level_conjuncts(value(steps[found[0]], "if")), [GUARD_SCOPE],
                         "%s: the shard step's if is %r, want the guard scope" % (job, value(steps[found[0]], "if")))
        return steps, found[0]

    def only_cache_step(self, steps, action, job):
        """(index, step) of the one step of `job` that runs `action`, read with its `uses:` pin."""
        found = [(i, st) for i, st in enumerate(steps) if (value(st, "uses") or "").startswith(action + "@")]
        self.assertEqual(len(found), 1, "%s: want one %s step, found %d (the verdicts are not %s)"
                         % (job, action, len(found), "saved" if action == SAVE_ACTION else "restored"))
        return found[0]

    def test_each_shard_step_sets_the_verdict_folder_under_runner_temp(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, at = self.shard(index, job)
                folder = yaml_scalar(ws.step_env(steps[at]).get(MUTATE_VERDICT_VAR))
                self.assertTrue(folder.startswith(RUNNER_TEMP) and len(folder) > len(RUNNER_TEMP),
                                "%s: the shard step sets %s to %r, want a folder under ${{ runner.temp }}" % (job, MUTATE_VERDICT_VAR, folder))

    def test_each_shard_job_has_one_restore_step_before_its_shard_step(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, at = self.shard(index, job)
                i, _st = self.only_cache_step(steps, RESTORE_ACTION, job)
                self.assertLess(i, at, "%s: the restore step (step %d) comes after its shard step (step %d)" % (job, i, at))

    def test_each_restore_step_is_pinned_to_a_full_sha(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, _at = self.shard(index, job)
                _i, st = self.only_cache_step(steps, RESTORE_ACTION, job)
                self.assertRegex(value(st, "uses"), FULL_SHA, "%s: the restore step is not pinned to a full commit sha" % job)

    def test_each_restore_step_carries_the_shard_scope_and_no_run_on_failure(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, _at = self.shard(index, job)
                _i, st = self.only_cache_step(steps, RESTORE_ACTION, job)
                self.assertEqual(top_level_conjuncts(value(st, "if")), [GUARD_SCOPE],
                                 "%s: the restore step's if is %r, want the shard's guard scope alone" % (job, value(st, "if")))

    def test_each_restore_step_reads_the_shard_folder_and_keys_it_by_job_and_run_id(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, at = self.shard(index, job)
                folder = yaml_scalar(ws.step_env(steps[at]).get(MUTATE_VERDICT_VAR))
                _i, st = self.only_cache_step(steps, RESTORE_ACTION, job)
                with_ = ws.step_with(st)
                self.assertEqual(yaml_scalar(with_.get("path")), folder, "%s: the restore step's path is %r, want the shard folder %r"
                                 % (job, with_.get("path"), folder))
                key = with_.get("key") or ""
                self.assertRegex(key, github_expr("job"), "%s: the restore key %r does not name the job" % (job, key))
                self.assertRegex(key, github_expr("run_id"), "%s: the restore key %r does not name the run id" % (job, key))

    def test_each_restore_key_prefix_matches_only_its_own_jobs_and_runs_saves(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, _at = self.shard(index, job)
                _i, restore = self.only_cache_step(steps, RESTORE_ACTION, job)
                _j, save = self.only_cache_step(steps, SAVE_ACTION, job)
                save_key = ws.step_with(save).get("key") or ""
                prefixes = [p.strip() for p in (ws.step_with(restore).get("restore-keys") or "").split("\n") if p.strip()]
                usable = [p for p in prefixes if save_key.startswith(p) and p.endswith("-") and github_expr("job").search(p)
                          and github_expr("run_id").search(p) and not github_expr("run_attempt").search(p)]
                self.assertTrue(usable, "%s: no restore-keys prefix of the save key %r names the job and run id and ends in a dash, "
                                "so a rerun of the run finds no save (a cache key matches only exactly; restore-keys match by prefix)"
                                % (job, save_key))

    def test_each_shard_job_has_one_save_step_after_its_shard_step(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, at = self.shard(index, job)
                i, _st = self.only_cache_step(steps, SAVE_ACTION, job)
                self.assertGreater(i, at, "%s: the save step (step %d) comes before its shard step (step %d)" % (job, i, at))

    def test_each_save_step_runs_after_a_failed_shard_step_and_carries_the_shard_scope(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, _at = self.shard(index, job)
                _i, st = self.only_cache_step(steps, SAVE_ACTION, job)
                self.assertEqual(sorted(top_level_conjuncts(value(st, "if"))), sorted(["always()", GUARD_SCOPE]),
                                 "%s: the save step's if is %r, want always() with the shard's guard scope (it runs after a failed shard step)"
                                 % (job, value(st, "if")))

    def test_each_save_step_is_pinned_to_a_full_sha(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, _at = self.shard(index, job)
                _i, st = self.only_cache_step(steps, SAVE_ACTION, job)
                self.assertRegex(value(st, "uses"), FULL_SHA, "%s: the save step is not pinned to a full commit sha" % job)

    def test_each_save_step_keys_its_job_run_id_and_attempt_and_saves_the_shard_folder(self):
        for index, job in enumerate(MUTATE_JOBS, 1):
            with self.subTest(job=job):
                steps, at = self.shard(index, job)
                folder = yaml_scalar(ws.step_env(steps[at]).get(MUTATE_VERDICT_VAR))
                _i, st = self.only_cache_step(steps, SAVE_ACTION, job)
                with_ = ws.step_with(st)
                key = with_.get("key") or ""
                for name in ("job", "run_id", "run_attempt"):
                    self.assertRegex(key, github_expr(name), "%s: the save key %r does not name github.%s" % (job, key, name))
                self.assertEqual(yaml_scalar(with_.get("path")), folder, "%s: the save step's path is %r, want the shard folder %r"
                                 % (job, with_.get("path"), folder))


# The ready pass runs merge.readyChecks in .github/stamp.json. Each quick check of the lint family is named there, or in READY_LIST_SKIPS
# with its reason, keyed by (job, step name) so a step of the same name in another job is not skipped. A quick check is a lint-family
# step that is none of: a setup or install step, a mutation test, a step that runs only after a failure, or a test suite. The first
# three are read from the step's uses:, run: and if:. A step that runs a test file is a suite only when its name ends in suite or
# suites. A test-file step named check reads as a quick check here, and StepNameSaysWhatItRuns refuses it in checks.yml. A test-file
# step whose name says neither is reported, so no step is skipped in silence.
READY_LIST_SKIPS = {
    ("checks", "Pending red run check"): "runs the lane's test files, so only CI runs it",
    ("scope", "Detect which jobs and suites this change needs"): "CI's scope step: its flags come from the run's own base and green-head "
                                                                 "context (EVENT, BASE_SHA, GREEN_HEAD), and the ready pass runs ci-scope.sh itself",
    ("checks-debt-retire", "Compare the merge commit's tree with the PR head's"): "reads the merge commit CI builds for the pull request "
                                                                                  "run (HEAD^{tree}) and writes CI's job output",
    ("checks-debt-retire", "Debt retire check"): "needs the guard shards' results from the CI run (DEBT_RETIRE_SHARD_PROVEN) and the "
                                                 "pull request's base and head from its event",
    ("checks-rest", "PowerShell syntax check, install.ps1"): "needs pwsh, which this Mac does not have",
    ("checks-windows", "Report the Windows environment"): "prints the Windows runner's own environment (its ps and python); no Mac lane "
                                                          "reproduces it",
    ("pointer-windows", "Install set test, Windows PowerShell 5.1"): "a PowerShell 5.1 test on the Windows runner; this Mac lacks "
                                                                    "Windows PowerShell 5.1",
    ("pointer-windows", "Memory monitor test, Windows PowerShell 5.1"): "a PowerShell 5.1 test on the Windows runner; this Mac lacks "
                                                                       "Windows PowerShell 5.1",
    ("pointer-windows", "Install bin eol test, Windows PowerShell 5.1"): "a PowerShell 5.1 test on the Windows runner; this Mac lacks "
                                                                        "Windows PowerShell 5.1",
    ("all-jobs-passed", None): "reads the results of the other jobs in CI (needs:), so a lane has none to read",
    ("ci-done", "Comment when a job ended red"): "posts a PR comment from the CI run's job results",
    ("checks", "Code-check action suite"): "installs the pinned tools into this Mac's pipx on each run, which changes the owner's "
                                           "machine; CI runs it on its own runner",
    ("checks-rest", "Mod and map-skill tests"): "a test suite with an install step, about 62 s here; CI runs it on the ready pull request",
    ("checks-windows", "Mod and map-skill tests"): "a test suite with an install step, about 62 s here; CI runs it on the ready pull request",
    ("checks-windows-rest-2", "Unknown-read contract (guard + session_start)"): "its command is bare python, written for the Windows runner, "
                                                                                 "which this Mac lacks; the checks job runs the same script as python3",
    ("checks-install-checkout", "Case verdicts (shard 1 of 4)"): "prints the install suite's per-case lines from its log; the suite step "
                                                                 "above decides the verdict, and this step fails on CI when the log is lost",
    ("checks-install-checkout-2", "Case verdicts (shard 2 of 4)"): "prints the install suite's per-case lines from its log; the suite step "
                                                                   "above decides the verdict, and this step fails on CI when the log is lost",
    ("checks-install-checkout-3", "Case verdicts (shard 3 of 4)"): "prints the install suite's per-case lines from its log; the suite step "
                                                                   "above decides the verdict, and this step fails on CI when the log is lost",
    ("checks-install-checkout-4", "Case verdicts (shard 4 of 4)"): "prints the install suite's per-case lines from its log; the suite step "
                                                                   "above decides the verdict, and this step fails on CI when the log is lost",
}
SETUP_USES = ("actions/checkout", "actions/setup-", "actions/cache/")  # setup, and the CI cache steps that keep state between runs
INSTALL_PART = re.compile(r"(?:npm|pnpm|yarn)\s+(?:ci|install)\b|(?:pip3?|pipx)\s+install\b")  # matched at the start of one command
PATH_ECHO = re.compile(r"echo\b.*>>\s*\"?\$\{?GITHUB_PATH\b")  # puts an installed tool on PATH: setup beside an install, not a check
AFTER_FAILURE_IF = re.compile(r"(?<![!\w])failure\(\)")  # failure() as a call; !failure() is not after a failure
SUITE_LAST = ("suite", "suites")  # the last word of a suite's name
CHECK_LAST = ("check", "checks", "lint", "lints", "audit", "bump", "census")  # the last word of a check's name
TEST_FILE_CMD = re.compile(r"(?:^|[\s/])(?:test_[\w.-]*|[\w.-]+\.test)\.(?:py|mjs|sh|js|ps1)(?=\s|$)")  # a command that runs a test file
SETUP_LOCAL = re.compile(r"\$/actions/[\w.-]*-setup$")  # a local setup action, such as $/actions/playwright-setup
OUTPUT_ECHO = re.compile(r"echo\b.*>>\s*\"?\$\{?GITHUB_OUTPUT\b")  # writes a job output for the merge: no check runs
MKDIR_ONLY = re.compile(r"mkdir\b")  # makes a folder: setup, no check
ECHO_ONLY = re.compile(r"echo\b")  # prints a line: a marker, no check
VERSION_LINE = re.compile(r"(?:python3?|git|node|npm)\s+--version\b")  # prints a tool's version: neither a check nor a test


def ready_entries():
    """merge.readyChecks of .github/stamp.json, as the list of names the ready pass runs."""
    with open(os.path.join(ROOT, ".github", "stamp.json"), encoding="utf-8") as f:
        return json.load(f)["merge"]["readyChecks"]


def ready_pairs(names):
    """(job, step name) of each readyChecks name, split as the ready pass splits it (merge.ready_job_groups): a bare name is a step of job
    checks, `<job>:<step>` names its job."""
    return [(job, bare) for job, pairs in merge.ready_job_groups(names).items() for _, bare in pairs]


def ready_string(job, name):
    """The readyChecks name that runs step `name` of `job`: the bare name for job checks, `<job>:<name>` for any other job."""
    return name if job == "checks" else "%s:%s" % (job, name)


def step_name(st):
    """A step's name as YAML reads it, quotes and comment off, or None for a step with no name."""
    raw = ws.step_key(st, "name")
    return None if raw is None else yaml_scalar(raw)


def name_kind(name):
    """'suite' or 'check' by the last word of a step name, or None when that word says neither. A trailing parenthesised note is set
    aside first: `Silent undo fixture suite (shard 1 of 4)` is a suite. Only the last word counts, so `Made-up test-file check`
    is no suite."""
    words = re.findall(r"[A-Za-z]+", re.sub(r"\([^()]*\)\s*$", "", name or ""))
    last = words[-1].lower() if words else ""
    return "suite" if last in SUITE_LAST else "check" if last in CHECK_LAST else None


def commands(st):
    """The commands a step runs: each run line that is no comment, split where a shell joins commands (guard_paths' one home), stripped."""
    return [part.strip() for line in run_lines(st) if not line.startswith("#") for part in WORKFLOW_COMMAND_SPLIT.split(line)
            if part.strip()]


def is_install(st):
    """True when every command the step runs installs or puts an installed tool on PATH, and at least one installs. A check after an
    install (`pip install ruff && ruff check .`) makes the step no install step."""
    cmds = commands(st)
    return any(INSTALL_PART.match(c) for c in cmds) and all(INSTALL_PART.match(c) or PATH_ECHO.match(c) for c in cmds)


def pr_can_start(expr):
    """True when a job's if: (unwrapped) can be true on a pull request: some setting of the scope flags it names (each "true" or
    "false") makes it true, with event pull_request. An if: this reader cannot read counts as started."""
    # The suites output is left out: a pull request reads it as all (eval_value's default), so it never sets a job's if:.
    flags = sorted(set(re.findall(r"needs\.scope\.outputs\.(\w+)", expr)) - {"suites"})
    for combo in itertools.product(("true", "false"), repeat=len(flags)):
        try:
            if eval_value(expr, "pull_request", "true", results={}, values=dict(zip(flags, combo))):
                return True
        except (KeyError, ValueError, TypeError):
            return True
    return False


def pr_job_names(text):
    """The jobs of the workflow that a pull request run can start, in workflow order: a job with no own if: starts, and a job whose
    if: can be true on a pull request does too (pr_can_start). The on: triggers are no jobs."""
    m = re.search(r"^jobs:[ \t]*$", text, re.M)
    names = []
    for job in re.findall(r"^  ([A-Za-z0-9_-]+):[ \t]*$", text[m.end():] if m else "", re.M):
        block = ws.job_block(text, job)
        if block is None:
            continue
        cond = re.search(r"^    if:[ \t]*(.*?)[ \t]*$", block, re.M)
        if cond is None or pr_can_start(unwrap(cond.group(1))):
            names.append(job)
    return names


def pr_job_steps(text, jobs=None):
    """(job, step) for each step of each job that a pull request run can start (pr_job_names), or of `jobs` when given, job by job.
    A job's steps are read from its steps: key to the end of the job, so a needs: list is no step."""
    pairs = []
    for job in (pr_job_names(text) if jobs is None else jobs):
        block = ws.job_block(text, job)
        i = block.find("\n    steps:\n") if block else -1
        if i < 0:
            continue
        body = block[i:]
        if any(re.match(r"^    \S", line) for line in body.split("\n")[2:]):
            raise ValueError("job %s: steps: is not its last key, so its steps cannot be read to the end" % job)
        pairs += [(job, st) for st in ws.step_blocks(body)]
    return pairs


def step_kind(st):
    """What a step of a checked job is: 'setup', 'install', 'output', 'marker', 'mutation', 'after-failure', 'off-pr' (its if: cannot be
    true on a pull request) 'suite' or 'wait' (a wait-all step with no run:), or None for a quick check, or 'unclear' for a test-file step whose name says neither suite nor
    check. A setup, install, output, marker, mutation or after-failure step is named by what its uses:, run: and if: do, and checks
    nothing. A step that runs a test file is a suite only when its name ends in suite or suites AND every command it runs is a test
    file (a version print aside); a suite-named step that also runs anything else is a quick check."""
    if ws.is_wait_step(st):
        return "wait"
    cmds = commands(st)
    uses = value(st, "uses") or ""
    if uses.startswith(SETUP_USES) or SETUP_LOCAL.search(uses):
        return "setup"
    if is_install(st):
        return "install"
    if cmds and all(MKDIR_ONLY.match(c) for c in cmds):
        return "setup"
    if cmds and all(OUTPUT_ECHO.match(c) for c in cmds):
        return "output"
    if cmds and all(ECHO_ONLY.match(c) for c in cmds):
        return "marker"
    if os.path.basename(uses).startswith("mutation") or any(os.path.basename(e).startswith(("mutate", "test_mutate")) for e in entries(st)):
        return "mutation"
    if AFTER_FAILURE_IF.search(value(st, "if") or ""):
        return "after-failure"
    if value(st, "if") is not None and not pr_can_start(unwrap(value(st, "if"))):
        return "off-pr"
    if not any(TEST_FILE_CMD.search(c) for c in cmds):
        return None
    kind = name_kind(step_name(st))
    if kind == "check":
        return None
    if kind == "suite":
        return "suite" if all(TEST_FILE_CMD.search(c) for c in cmds if not VERSION_LINE.match(c)) else None
    return "unclear"


def family_kinds(text, jobs=None):
    """(job, step name, kind) for each step of `jobs` (default: the jobs a pull request run can start), job by job: kind is step_kind's,
    and the name is None for an unnamed step."""
    return [(job, step_name(st), step_kind(st)) for job, st in pr_job_steps(text, jobs)]


def ready_problems(text, names, skips, jobs=None):
    """The steps of `jobs` (default: the jobs a pull request run can start) that the ready list gets wrong, as (job, step name, cause).
    'missing': a quick check named neither in `names` (readyChecks) nor in `skips` (READY_LIST_SKIPS, keyed by (job, step name)).
    'unclear': a test-file step whose name says neither suite nor check, and that neither `names` nor `skips` covers (a name that is
    listed is run by the ready pass already; a skip is for a step that cannot run on a lane, such as a PowerShell test)."""
    named = set(ready_pairs(names))
    problems = []
    for job, name, kind in family_kinds(text, jobs):
        if kind is None and (job, name) not in named and (job, name) not in skips:
            problems.append((job, name, "missing"))
        elif kind == "unclear" and (job, name) not in named and (job, name) not in skips:
            problems.append((job, name, "unclear"))
    return problems


def problem_message(job, name, cause):
    """The failure text of one ready_problems row: it names the step, the exact readyChecks name to add, and the other route."""
    if cause == "unclear":
        return ("step %r of job %s runs a test file, and its name says neither suite (a name ending in suite or suites) nor check (check, "
                "lint, audit, bump, census). Rename it to say which, or add its name to merge.readyChecks" % (name, job))
    if name is None:
        return "an unnamed quick check in job %s: give the step a name, then add that name to merge.readyChecks" % job
    return ("step %r of job %s is a quick check, and is in neither merge.readyChecks nor READY_LIST_SKIPS. Add \"%s\" to merge.readyChecks "
            "in .github/stamp.json, or give the step a READY_LIST_SKIPS entry with a reason in lint/test_checks_step_scope.py"
            % (name, job, ready_string(job, name)))


# Words that run a command only a Windows runner has. A readyChecks step that runs one cannot pass on a lane's machine, so the ready
# pass reads it unknown and refuses.
WINDOWS_ONLY_COMMANDS = ("python", "py", "pwsh", "powershell", "powershell.exe", "pwsh.exe", "cmd", "cmd.exe")
COMMAND_WRAPPERS = ("bin/verdict", "verdict", "env", "time", "exec")
ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def command_word(cmd):
    """The word that runs a command: its first word once env assignments and the verdict wrapper are dropped, or None."""
    words = cmd.split()
    while words and (ENV_ASSIGNMENT.match(words[0]) or words[0] in COMMAND_WRAPPERS):
        words = words[1:]
    return words[0] if words else None


def windows_only_word(cmd):
    """The word of a command that only a Windows runner has (a WINDOWS_ONLY_COMMANDS word, or a .ps1 script), or None."""
    word = command_word(cmd)
    if word is not None and (word in WINDOWS_ONLY_COMMANDS or word.lower().endswith(".ps1")):
        return word
    return None


def ready_command_problems(text, names):
    """(job, step name, word) for each step that `names` (merge.readyChecks) names, for each command it runs that only a Windows
    runner has. The steps are read from each job's steps: key, as ready_problems reads them."""
    problems = []
    for entry in names:
        job, name = ready_pairs([entry])[0]
        for _, st in pr_job_steps(text, [job]):
            if step_name(st) == name:
                problems += [(job, name, word) for word in (windows_only_word(cmd) for cmd in commands(st)) if word]
    return problems


class ReadyListMatchesCi(unittest.TestCase):
    """The ready pass's list (merge.readyChecks, .github/stamp.json) against the steps of every job a pull request run starts, in
    checks.yml. Each case reads the real files."""

    def test_each_quick_check_of_every_pr_job_is_named_or_skipped(self):
        for job, name, cause in ready_problems(read_repo(WORKFLOW), ready_entries(), READY_LIST_SKIPS):
            with self.subTest(job=job, step=name, cause=cause):
                self.fail(problem_message(job, name, cause))

    def test_each_ready_check_runs_a_command_a_lane_has(self):
        for job, name, word in ready_command_problems(read_repo(WORKFLOW), ready_entries()):
            with self.subTest(job=job, step=name, word=word):
                self.fail("merge.readyChecks names %r, and its step runs %r, which only a Windows runner has: a lane's machine cannot "
                          "run it, so the ready pass reads it unknown. Run a command a lane has (python3, bash, node), or drop the name"
                          % (name, word))

    def test_each_ready_check_names_a_step_of_its_job(self):
        text = read_repo(WORKFLOW)
        for entry in ready_entries():
            job, name = ready_pairs([entry])[0]
            with self.subTest(entry=entry):
                block = ws.job_block(text, job)
                self.assertIsNotNone(block, "merge.readyChecks names %r, and %s has no job %s" % (entry, WORKFLOW, job))
                names = [step_name(st) for st in ws.step_blocks(block)]
                self.assertIn(name, names, "merge.readyChecks names %r, and job %s has no step named %r" % (entry, job, name))

    def test_each_skip_is_a_quick_check_with_a_reason_and_no_ready_entry(self):
        text = read_repo(WORKFLOW)
        kinds = {(job, name): kind for job, name, kind in family_kinds(text)}
        named = set(ready_pairs(ready_entries()))
        for (job, name), reason in READY_LIST_SKIPS.items():
            with self.subTest(job=job, step=name):
                self.assertTrue(reason.strip(), "READY_LIST_SKIPS[%r] has no reason" % ((job, name),))
                self.assertIn(kinds.get((job, name)), (None, "unclear"), "READY_LIST_SKIPS names step %r of job %s, which is neither a quick "
                              "check nor a test-file step of that job" % (name, job))
                self.assertNotIn((job, name), named, "%r of job %s is in merge.readyChecks too: drop its READY_LIST_SKIPS entry"
                                 % (name, job))


# A made-up workflow: a quick check, a suite, a check that runs a test file, a step whose name says neither, a `#` inside quotes in a
# name and in a run line, an install followed by a check in one step, a test-file step named `test` (not `suite`), a lone quote in a
# name and in a run line, and a step of a second job (named by `<job>:<step>`) with the same name as a step of job checks.
MADE_UP_WORKFLOW = """jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Made-up tools
        run: |
          npm ci --prefix lint/tools
          echo "$PWD/lint/tools" >> "$GITHUB_PATH"
      - name: Made-up quick check
        run: python3 lint/check_made_up.py
      - name: Made-up fixture suite
        run: python3 lint/test_made_up.py
      - name: Made-up test-file check
        run: python3 lint/test_made_up_check.py
      - name: Made-up step
        run: python3 lint/test_made_up_step.py
      - name: "Quick # check with a hash"
        run: python3 lint/check_hash.py --note "# not a comment"
      - name: Made-up web setup and check
        run: |
          npm ci --prefix web
          npx tsc --noEmit
      - name: Made-up ruff install and check
        run: pip install ruff && ruff check .
      - name: Made-up hook wiring test
        run: python3 lint/test_made_up_wiring.py
      - name: Hook's lint
        run: python3 lint/check_quote.py "it's"
  checks-2:
    runs-on: ubuntu-latest
    steps:
      - name: Made-up second-job check
        run: python3 lint/check_second.py
      - name: Made-up quick check
        run: python3 lint/check_second_same.py
"""
MADE_UP_JOBS = ("checks", "checks-2")
MADE_UP_NAMES = ["Quick # check with a hash", "checks-2:Made-up second-job check"]


class ReadyListRulesOnAMadeUpWorkflow(unittest.TestCase):
    def test_a_quick_check_not_listed_fails_by_name_with_the_string_to_add(self):
        rest = ("jobs:\n  checks-rest:\n    needs: scope\n    if: ${{ needs.scope.outputs.records_only_skip != 'true' && needs.scope.outputs.pr_full != 'false' }}\n"
                "    steps:\n      - name: Made-up rest check\n        run: python3 lint/check_rest.py\n")
        self.assertIn(("checks-rest", "Made-up rest check", "missing"), ready_problems(rest, [], {}), "a job the default scope leaves out")
        problems = ready_problems(MADE_UP_WORKFLOW, MADE_UP_NAMES, {}, MADE_UP_JOBS)
        self.assertIn(("checks", "Made-up quick check", "missing"), problems, problems)
        self.assertIn(("checks", "Made-up test-file check", "missing"), problems, problems)
        self.assertIn(("checks", "Made-up step", "unclear"), problems, problems)
        self.assertIn(("checks", "Made-up hook wiring test", "unclear"), problems, problems)
        message = problem_message("checks", "Made-up quick check", "missing")
        self.assertIn("'Made-up quick check'", message, message)
        self.assertIn('"Made-up quick check" to merge.readyChecks', message, message)

    def test_only_a_step_whose_every_command_installs_is_no_quick_check(self):
        problems = ready_problems(MADE_UP_WORKFLOW, [], {}, MADE_UP_JOBS)
        self.assertNotIn(("checks", "Made-up tools", "missing"), problems, problems)
        self.assertIn(("checks", "Made-up web setup and check", "missing"), problems, problems)
        self.assertIn(("checks", "Made-up ruff install and check", "missing"), problems, problems)

    def test_a_suite_step_of_test_files_fails_nothing_and_a_suite_that_also_checks_fails(self):
        suite_only = "jobs:\n  checks:\n    steps:\n      - name: Made-up fixture suite\n        run: python3 lint/test_made_up.py\n"
        self.assertEqual(ready_problems(suite_only, [], {}, MADE_UP_JOBS), [], "a suite of test files")
        sh_suite = "jobs:\n  checks:\n    steps:\n      - name: Made-up sh suite\n        run: sh lint/test_made_up.sh\n"
        self.assertEqual(ready_problems(sh_suite, [], {}, MADE_UP_JOBS), [], "a sh test file is a test file")
        mixed = ("jobs:\n  checks:\n    steps:\n      - name: Made-up mixed suite\n        run: |\n"
                 "          python3 lint/test_made_up_suite.py\n          python3 lint/check_made_up_suite.py\n")
        self.assertIn(("checks", "Made-up mixed suite", "missing"), ready_problems(mixed, [], {}, MADE_UP_JOBS),
                      "a suite-named step that also runs a check")

    def test_a_step_that_only_makes_a_folder_or_echoes_is_no_quick_check(self):
        plumbing = ("jobs:\n  checks:\n    steps:\n      - name: Made-up folder\n        run: mkdir -p \"$DIR\"\n"
                    "      - name: Made-up marker\n        run: echo \"head is queued\"\n"
                    "      - name: Wait for every suite\n        wait-all:\n")
        self.assertEqual(ready_problems(plumbing, [], {}, MADE_UP_JOBS), [])
        # A step only named like the wait step, with a run:, is still a quick check.
        named = "jobs:\n  checks:\n    steps:\n      - name: Wait for every suite\n        run: python3 lint/check_x.py\n"
        self.assertEqual(len(ready_problems(named, [], {}, MADE_UP_JOBS)), 1)

    def test_a_mutation_test_file_is_no_quick_check(self):
        mutation = "jobs:\n  checks:\n    steps:\n      - name: Made-up mutation check\n        run: python3 hooks/test_mutate_made_up.py\n"
        self.assertEqual(ready_problems(mutation, [], {}, MADE_UP_JOBS), [])

    def test_a_skip_covers_an_unclear_test_file_step_that_cannot_run_here(self):
        powershell = "jobs:\n  checks:\n    steps:\n      - name: Made-up PowerShell test\n        run: pwsh -File lint/test_made_up.ps1\n"
        self.assertEqual(ready_problems(powershell, [], {("checks", "Made-up PowerShell test"): "pwsh is not on this Mac"}, MADE_UP_JOBS), [])
        self.assertIn(("checks", "Made-up PowerShell test", "unclear"), ready_problems(powershell, [], {}, MADE_UP_JOBS))

    def test_a_listed_step_that_runs_a_windows_only_command_is_a_problem(self):
        windows = ("jobs:\n  checks:\n    steps:\n      - name: Made-up bare python check\n        run: python lint/check_made_up.py\n"
                   "      - name: Made-up python3 check\n        run: python3 lint/check_made_up.py\n"
                   "      - name: Made-up ps1 check\n        run: ./lint/check_made_up.ps1\n")
        names = ["Made-up bare python check", "Made-up python3 check", "Made-up ps1 check"]
        self.assertEqual(ready_command_problems(windows, names),
                         [("checks", "Made-up bare python check", "python"), ("checks", "Made-up ps1 check", "./lint/check_made_up.ps1")],
                         "a bare python or a .ps1 script is a Windows-only command, and python3 is not")

    def test_a_version_print_beside_a_suite_is_no_check(self):
        page = ("jobs:\n  checks:\n    steps:\n      - name: Made-up page suite\n        run: |\n"
                "          python3 --version && git --version\n          node --test lint/test_made_up_page.mjs\n")
        self.assertEqual(ready_problems(page, [], {}, MADE_UP_JOBS), [])

    def test_quoted_names_read_whole_a_hash_and_a_lone_quote(self):
        found = ready_problems(MADE_UP_WORKFLOW, [], {}, MADE_UP_JOBS)
        self.assertIn(("checks", "Quick # check with a hash", "missing"), found, found)
        self.assertIn(("checks", "Hook's lint", "missing"), found, found)
        self.assertNotIn(("checks", "Quick # check with a hash", "missing"), ready_problems(MADE_UP_WORKFLOW, MADE_UP_NAMES, {}, MADE_UP_JOBS))

    def test_a_bare_name_does_not_name_a_second_job_step(self):
        problems = ready_problems(MADE_UP_WORKFLOW, ["Made-up second-job check"], {}, MADE_UP_JOBS)
        self.assertIn(("checks-2", "Made-up second-job check", "missing"), problems, problems)

    def test_listed_names_clear_every_problem_and_a_skip_only_its_own_job(self):
        names = MADE_UP_NAMES + ["Made-up quick check", "Made-up test-file check", "Made-up step", "Made-up web setup and check",
                                 "Made-up ruff install and check", "Made-up hook wiring test", "Hook's lint",
                                 "checks-2:Made-up quick check"]
        self.assertEqual(ready_problems(MADE_UP_WORKFLOW, names, {}, MADE_UP_JOBS), [])
        found = ready_problems(MADE_UP_WORKFLOW, MADE_UP_NAMES[:1], {("checks", "Made-up quick check"): "a reason"}, MADE_UP_JOBS)
        self.assertNotIn(("checks", "Made-up quick check", "missing"), found, found)
        self.assertIn(("checks-2", "Made-up quick check", "missing"), found, found)


class MergeGroupBases(unittest.TestCase):
    """A step that runs on a merge group run and takes its base from the event takes the merge group's base too. A merge group run
    has no pull request, so github.event.pull_request.base.sha, github.event.before and github.base_ref are empty there, and such a
    step skips its check or diffs nothing: the Code check step read success with no base to diff against. The scan reads every job
    of the workflow, so a base taken in any job is judged, not only the checks job's."""

    BASE_FROM_EVENT = ("github.event.pull_request.base.sha", "github.event.before", "github.base_ref")
    MERGE_GROUP_BASE = "github.event.merge_group.base"
    SCOPE = ("scope", "Detect which jobs and suites this change needs")

    def test_each_step_on_a_merge_group_run_that_takes_an_event_base_takes_the_merge_group_base_too(self):
        text = read_repo(WORKFLOW)
        places = []
        for job, info in all_jobs(text).items():
            for st in ws.step_blocks(ws.job_block(text, job)):
                code = "\n".join(ln for ln in st.splitlines() if not ln.lstrip().startswith("#"))
                if not any(src in code for src in self.BASE_FROM_EVENT):
                    continue
                if not (runs_on_merge_group(info["if"]) and runs_on_merge_group(if_of(st))):
                    continue
                places.append((job, identity(st)))
                with self.subTest(job=job, step=identity(st)):
                    self.assertIn(self.MERGE_GROUP_BASE, code, "step %r of job %r runs on a merge group run and takes its base from the "
                                  "event, but not from %s: the base is empty there, so the check skips with no base to diff against"
                                  % (identity(st), job, self.MERGE_GROUP_BASE))
        self.assertIn(("checks", "Code check"), places, "the scan does not reach the Code check step, so it proves nothing about it")

    def test_the_scope_step_takes_the_merge_group_base_so_the_queue_run_scopes(self):
        # Owner, 01:18 CST Dec 14: a merge queue run scopes from its queue base, as a pull request scopes from its base. The scope step's
        # BASE_SHA reads github.event.merge_group.base_sha, so the queue run is diffed and not run whole.
        text = read_repo(WORKFLOW)
        st = next((s for s in ws.step_blocks(ws.job_block(text, self.SCOPE[0])) if identity(s) == self.SCOPE[1]), None)
        self.assertIsNotNone(st, "the scope job has no step named %r, so this pin reads nothing" % (self.SCOPE[1],))
        base = ws.step_env(st).get("BASE_SHA")
        self.assertIsNotNone(base, "the scope step has no BASE_SHA env, so the base it takes is unknown")
        self.assertIn("github.event.merge_group.base_sha", base, "the scope step's BASE_SHA does not take the merge group's base, so a "
                      "merge queue run has no base to scope from and runs every flag: %r" % base)


class FlagStepsOnAMergeGroup(ChecksStepBase):
    # A step gated on a scope flag or on a non-pull-request event reads `flag == 'true' || github.event_name != 'pull_request'`, or,
    # in a job a merge queue run starts, `flag == 'true' || (github.event_name != 'pull_request' && github.event_name != 'merge_group')`.
    # On a merge group run such a step must follow its flag, so a merge queue run whose diff turns the flag off does not still run the
    # step. Named failure: a docs-only merge queue run runs the heavy steps, since a merge group is not a pull request.
    FLAG_OR_EVENT = re.compile(r"needs\.scope\.outputs\.\w+ == 'true' \|\| \(?github\.event_name != 'pull_request'")

    def test_each_flag_or_event_step_on_a_merge_group_stays_off_when_its_flag_is_false(self):
        text = read_repo(WORKFLOW)
        gated = []
        for job, info in all_jobs(text).items():
            if not runs_on_merge_group(info["if"]):
                continue
            for st in ws.step_blocks(ws.job_block(text, job)):
                cond = if_of(st)
                if cond is not None and self.FLAG_OR_EVENT.search(cond) and runs_on_merge_group(cond):
                    gated.append((job, identity(st), cond))
        self.assertTrue(any(job == "pointer-windows" for job, _, _ in gated),
                        "no step of pointer-windows is gated on a flag or a non-pull-request event, so this case reads nothing: %r"
                        % ([job for job, _, _ in gated],))
        for job, name, cond in gated:
            with self.subTest(job=job, step=name):
                self.assertFalse(bool(eval_value(cond, "merge_group", "false", action="checks_requested")),
                                 "step %r of job %r turns on for a merge group whose scope flags are false: %r" % (name, job, cond))


def runs_on_merge_group(expr):
    """True when an `if:` (a job's or a step's, None for none) can hold on a merge group run, with each scope output true or false.
    A needs read of another job's result is taken as success, and every other job's output reads as the scope output (eval_if
    sets them all alike). A merge group run's action is checks_requested, which an if: that reads github.event.action needs."""
    if expr is None:
        return True
    e = re.sub(r"needs\.[\w-]+\.result", "'success'", expr)
    e = re.sub(r"needs\.[\w-]+\.outputs\.(\w+)", r"needs.scope.outputs.\1", e)
    return any(bool(eval_value(e, "merge_group", flag, action="checks_requested")) for flag in ("true", "false"))


if __name__ == "__main__":
    unittest.main()
