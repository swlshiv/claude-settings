#!/usr/bin/env python3
"""Guard for the splits of .github/workflows/checks.yml: the Windows split, the Linux split and the macOS split.

WindowsSplit proves: (1) each suite command in REQUIRED runs in exactly one `windows-latest` job (none
dropped, none run twice); (2) at least MIN_JOBS `windows-latest` jobs carry those suites.
Cut F adds: the guard suite has its own Windows job (GUARD_JOB) and runs off it nowhere else; its
slice (GUARD_TESTS=windows-slice) runs only on pull_request; the guard mutation test has its own
Linux job (MUTATE_JOB) and runs nowhere else; both jobs skip on the `guard` scope flag. A scoped job's
job-level if, if any, holds only the draft guard, or a macOS job's daily-only if (macos_daily_ok), each read after the records-only
condition is taken off (job_if_without_records); its scope condition sits in each step (read_scope_condition, step_rest), so a step
cannot run outside the scope condition.

Why not rule_audit.py: it reads step names only. This needs job boundaries and `run:` lines.
Line-based parse, stdlib only, like rule_audit. Only single-line `run: <cmd>` steps count.
CHECKS_YML overrides the path (used for red runs on a scratch copy).

CiCoverage also proves every tracked test file has a run step: test_*.py, test_*.sh, test_*.mjs, *.test.mjs,
*.test.js and *.test.ps1. A file the mod-test collector prints is covered by the step that runs that collector.

SplitJobs does the same for the Linux split (the four jobs of CHECKS_SUITE_JOBS) and the macOS split (checks-macos, checks-macos-b,
checks-macos-sweep): each suite runs in exactly one job of its split, with its pinned `if:` and `shell:`. StepConservation reads the
macOS shell and checks split (shell-macos, shell-macos-2, checks-macos, checks-macos-sweep) against the old jobs' steps. It also reads the Linux guard split
(checks-guard, checks-guard-2): the guard suite runs in one shard per job, each with its GUARD_SHARD value, and both shards
are named in the all-jobs-passed and ci-done needs.

Run with:  python3 lint/test_windows_split.py -v
"""
import functools
import itertools
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
from workflow_steps import BACKGROUND_JOBS, CHECKS_SUITE_JOBS, WAKE_STEP, is_wait_step, LINUX_HOOK_JOBS, drop_comment, gating_text, job_block, job_names, lint_family, run_body, shell_name, step_blocks, step_env, step_key  # noqa: E402  the one home of the step parser, and of the map from a job id to its check name
from test_install_src_shards import list_cases  # noqa: E402  the one home of the install suite's case selection (--list)
import _test_temp  # noqa: E402  test-temp-standard: the run folder's one home (lint/_test_temp.py)
CHECKS = os.environ.get("CHECKS_YML") or os.path.join(HERE, "..", ".github", "workflows", "checks.yml")
MERGE_CONFIG = os.path.join(HERE, "..", ".github", "stamp.json")
MIN_JOBS = 3
_ROW_NAMES = {}  # checks.yml's {job id: check name}, read once per run by check_row_names


def check_row_names():
    """{job id: the name its check row carries} for each job of checks.yml, through job_names (the one map). A job with no `name:` keeps its id."""
    if not _ROW_NAMES:
        with open(CHECKS, encoding="utf-8") as f:
            _ROW_NAMES.update(job_names(f.read()))
    return _ROW_NAMES


def check_row_name(job):
    """The name a check row carries for job id `job` in checks.yml. Idempotent: a name that is no job id reads as itself."""
    return check_row_names().get(job, job)


LINT_FAMILY = lint_family(MERGE_CONFIG)  # the checks.yml jobs of the lint family

# The shard count of each split suite: the one home of the counts. A family is its base job and `<base>-2` to `<base>-<n>`, one job
# per shard, each full step carrying its shard value (`<VAR>: <i>/<n>`, i = 1..n). Adding a shard means bumping its count here and
# adding the job: ShardFamilies fails until checks.yml holds both.
SHARD_COUNTS = {"checks-windows-merge": 10, "checks-windows-guard": 8, "checks-guard": 4, "checks-install-checkout": 4, "shell-macos": 2,
                "checks-merge-git": 2, "checks-windows-sweep": 3}

# The 28 jobs of checks.yml that held timeout-minutes 75. The 75-minute job cap is removed from each (decision ci-job-caps).
CAP_75_JOBS = (
    "checks", "checks-rest", "checks-merge-install", "checks-merge-git",
    "checks-install-checkout", "checks-install-checkout-2", "checks-install-checkout-3",
    "shell-macos", "shell-macos-2", "checks-macos", "checks-macos-b", "checks-macos-sweep",
    "checks-windows-guard", "checks-windows-guard-2", "checks-windows-guard-3", "checks-windows-guard-4", "checks-windows-guard-5",
    "checks-windows-merge", "checks-windows-merge-2", "checks-windows-merge-3", "checks-windows-merge-4", "checks-windows-merge-5",
    "checks-windows-merge-6", "checks-windows-merge-7", "checks-windows-merge-8", "checks-windows-merge-9", "checks-windows-merge-10",
    "checks-windows-sweep",
)


def family(base):
    """The job names of one shard family, base first: `base`, `base-2` ... `base-<n>`, with n from SHARD_COUNTS."""
    return tuple([base] + [f"{base}-{i}" for i in range(2, SHARD_COUNTS[base] + 1)])


WINDOWS_MERGE_JOBS = family("checks-windows-merge")
# The whole-file merge suites' own jobs, apart from checks-windows-merge so that a queue run waits for one job and not for the sum.
# They are no shards: an id that ends in a number would read as one (shard_base).
WINDOWS_MERGE_PARTS = ("checks-windows-merge-state", "checks-windows-merge-reads")
WINDOWS_GUARD_JOBS = family("checks-windows-guard")
WINDOWS_SWEEP_SHARDS = family("checks-windows-sweep")  # the janitor fixture suite (SWEEP_SHARD); the mutation test has jobs of its own
# The two halves of the Windows sweep mutation test (MUTATE_SHARD). A letter, since an id that ends in a number reads as a shard (shard_base).
WINDOWS_SWEEP_MUTATION_JOBS = ("checks-windows-sweep-mutation", "checks-windows-sweep-mutation-b")
LINUX_GUARD_JOBS = family("checks-guard")
INSTALL_JOBS = family("checks-install-checkout")
# The install suite's second family: the two macOS shell jobs (shell-macos, shell-macos-2), one shard each (SHARD_COUNTS). Neither is on
# all-jobs-passed, so the Linux family's needs and ci-done checks read INSTALL_JOBS alone.
SHELL_MACOS_JOBS = family("shell-macos")
INSTALL_FAMILIES = (INSTALL_JOBS, SHELL_MACOS_JOBS)
# A merge queue run of the Windows guard suite runs the fifth of the cases that shard 1 of 5 held (GUARD_SHARD 1/5; owner, 14:55 CST
# Dec 21, 2026), split over four jobs: 1/20 in the base job and 6/20, 11/20 and 16/20 in the queue shards, which together are the
# cases of 1/5. The queue also runs both halves of the janitor sweep suite. A queue shard takes the base job's shape: the job-level
# push guard (queue_shard_ok) and the full step's pin (BASE_IF_PIN), which for the guard skips the step on a pull_request. The other
# shards stay daily only.
GUARD_DAILY_SHARDS, GUARD_QUEUE_SHARDS = WINDOWS_GUARD_JOBS[1:5], WINDOWS_GUARD_JOBS[5:]
QUEUE_SHARDS = GUARD_QUEUE_SHARDS + WINDOWS_SWEEP_SHARDS[1:]
GUARD_SHARD_VALUES = dict(zip(WINDOWS_GUARD_JOBS, ("1/20", "2/5", "3/5", "4/5", "5/5", "6/20", "11/20", "16/20")))

# The run commands of the old single `checks-windows` job. Edit here only on purpose.
# copy-of: .github/workflows/checks.yml: WindowsSplit.test_each_suite_runs_exactly_once fails when a name leaves the workflow
REQUIRED = [
    "python hooks/test_guard.py",
    "python janitor/test_sweep.py",
    "python janitor/mutate_sweep.py",
    "python hooks/test_config_watch.py",
    "python hooks/test_precompact_handoff.py",
    "python hooks/test_decision_watch.py",
    "python hooks/test_prose_judge.py",
    "python hooks/test_rm_prompt_answer.py",
    "python hooks/test_agent_brief.py",
    "python hooks/test_wrappers.py",
    "python lint/test_report_guard.py",
    "python hooks/test_ruling_home.py",
    "python lint/test_ruling_census.py",
    "python lint/test_verdict.py",
    "python lint/test_hook_platform_exit.py",
    "python lint/check_unknown_reads_contract.py",
    "python janitor/test_session_end_sweep.py",
    "python janitor/test_install_launchd.py",
    "python janitor/test_install_schtasks.py",
    "sh hooks/test_install_windows.sh",
    "node actions/stamp/test_stamp.mjs",
    "bash actions/stamp/test_action.sh",
    "python actions/touched-tests/test_action.py",
    "python actions/ci-done-comment/test_comment.py",
    "python merge/test_launch.py",
    "python merge/test_merge.py",
    "python merge/test_cmd.py",
    "python merge/test_cloud_allow.py",
    "python merge/test_merge_audit_prs.py",
    "python merge/test_merge_pr_ledger.py",
    "python merge/test_merge_queue.py",
    "python merge/test_merge_ready_pass.py",
    "python merge/test_merge_lock.py",
    "python merge/test_merge_role.py",
    "python merge/test_merge_review_rounds.py",
    "python merge/test_merge_records.py",
    "python merge/test_merge_claim.py",
    "python merge/test_merge_net.py",
    "python merge/test_merge_config.py",
    "python merge/test_merge_host.py",
    "python merge/test_merge_head_runs.py",
    "python merge/test_merge_review_log.py",
    "python merge/test_merge_review_read.py",
]


# The suites the single `checks` job ran (Linux) and the single `checks-macos` job ran (macOS) before the split, each with
# its step's `if:` and `shell:`. checks-hooks, checks-rest, checks-merge-install, checks-install-checkout and checks-merge-git took some
# of them (Linux), and checks-macos-b some of the macOS ones, so each suite runs in exactly one job of its split. A suite is a run of a
# test file, a mutation test or the mod tests. The Linux jobs are CHECKS_SUITE_JOBS, its one home in lint/workflow_steps.py; the macOS
# lists stay here.
LINUX_SPLIT = CHECKS_SUITE_JOBS
LINUX_CODE = "needs.scope.outputs.code == 'true'"
LINUX_CODE_SWEEP = f"{LINUX_CODE} && needs.scope.outputs.sweep == 'true'"
LINUX_SWEEP = "needs.scope.outputs.sweep == 'true'"
LINUX_MODS = "needs.scope.outputs.mods == 'true'"  # its keep-running guard comes off before the pin reads it (keep_running_off)
# The scope condition on a step that reads no .md file, unwrapped as unwrap() reads an `if:`. lint/test_checks_step_scope.py pins which steps take it.
# No event fallback: a push runs a Linux suite step only when its flag is true, as a pull request does.
NO_MD_SCOPE_CONDITION = "needs.scope.outputs.code == 'true'"
# The failure messages of the flag-alone pins carry this text.
PUSH_RULING = "owner ruling A, option b, 19:02 CST Nov 23 2026: a Linux suite step obeys its scope flag on every event"
# The scope condition of a step that reads the doc groups in `groups` (ci-scope.sh's doc_<group> flags): code and those flags, with no
# event fallback, as NO_MD_SCOPE_CONDITION has it. The flags come in DOC_GROUPS order, so a group tuple in any order builds one
# string. lint/test_checks_step_scope.py shares these constants.
DOC_GROUPS = ("decisions", "rules", "skills", "agents", "glossary", "map", "other", "any")


def doc_scope_condition(groups):
    """The inner expression of the scope condition for the doc groups `groups`. A name outside DOC_GROUPS is an error."""
    unknown = [g for g in groups if g not in DOC_GROUPS]
    if unknown:
        raise ValueError("not a doc group: %s" % unknown)
    return " || ".join(["needs.scope.outputs.code == 'true'"] + ["needs.scope.outputs.doc_%s == 'true'" % g for g in DOC_GROUPS if g in groups])


CODE_ARM = "needs.scope.outputs.code == 'true'"


@functools.lru_cache(maxsize=None)
def record_free_suites():
    """The selector's RECORD_FREE_SUITES, read once: each read parses all of hooks/mutate_guard.py."""
    from test_ci_scope import whole_tree_suites  # lazy: test_ci_scope imports this module
    return frozenset(whole_tree_suites("RECORD_FREE_SUITES"))


def doc_suite_scope(want_if, path):
    """The `if:` a suite step that runs the test file `path` carries, from `want_if`, its doc condition (a SCOPE_DOC_* constant). A doc
    suite's code arm takes the suite's own suites term (test_ci_scope.suites_term), so the doc flags run it on a queue run whatever the
    suites list names (decision scope-queue-steps). A suite of RECORD_FREE_SUITES (the selector, hooks/mutate_guard.py) takes its term after
    the whole doc condition, so a records-only queue run, whose list leaves it out, skips it (decision push-skip-on-proven-tree). A
    condition with no doc flag, or a path that is no test_*.py file, comes back as it is."""
    if "doc_" not in (want_if or "") or not os.path.basename(path).startswith("test_"):
        return want_if
    from test_ci_scope import suites_term  # lazy: test_ci_scope imports this module
    if path in record_free_suites():
        return "(%s) && %s" % (want_if, suites_term(path))
    assert want_if.startswith(CODE_ARM), "a doc condition starts with the code arm: %r" % want_if
    return "(%s && %s)%s" % (CODE_ARM, suites_term(path), want_if[len(CODE_ARM):])


# One constant per distinct group set that a doc step reads (the set of lint/test_checks_step_scope.py DOC_STEPS).
SCOPE_DOC_ANY = doc_scope_condition(("any",))
SCOPE_DOC_DECISIONS = doc_scope_condition(("decisions",))
SCOPE_DOC_RULES = doc_scope_condition(("rules",))
SCOPE_DOC_SKILLS = doc_scope_condition(("skills",))
SCOPE_DOC_RULES_AGENTS = doc_scope_condition(("rules", "agents"))
SCOPE_DOC_DECISIONS_RULES = doc_scope_condition(("decisions", "rules"))
SCOPE_DOC_DECISIONS_OTHER = doc_scope_condition(("decisions", "other"))
SCOPE_DOC_DECISIONS_MAP_OTHER = doc_scope_condition(("decisions", "map", "other"))
SCOPE_DOC_DECISIONS_RULES_OTHER = doc_scope_condition(("decisions", "rules", "other"))
SCOPE_DOC_SKILLS_OTHER = doc_scope_condition(("skills", "other"))
SCOPE_DOC_SKILLS_DECISIONS = doc_scope_condition(("skills", "decisions"))
SCOPE_DOC_SKILLS_AGENTS = doc_scope_condition(("skills", "agents"))
SCOPE_DOC_DECISIONS_RULES_SKILLS = doc_scope_condition(("decisions", "rules", "skills"))
SCOPE_DOC_DECISIONS_RULES_SKILLS_OTHER = doc_scope_condition(("decisions", "rules", "skills", "other"))
# copy-of: .github/workflows/checks.yml: lint/test_windows_split.py keeps this table equal to the workflow's run commands
LINUX_SUITES = {
    "python3 actions/test_action_metadata.py": (LINUX_CODE, None),
    "python3 actions/code-check/test_action.py": (LINUX_CODE, None),
    "python3 actions/test_ruling_kind_records_dir.py": (LINUX_CODE, None),
    "python3 janitor/test_sweep.py": (LINUX_CODE_SWEEP, None),
    "python3 janitor/mutate_sweep.py": (LINUX_SWEEP, None),
    "python3 hooks/test_config_watch.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_config_watch_fast_exit.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_reinstall_stale.py": (None, None),
    "python3 hooks/test_follow_main.py": (None, None),
    "python3 hooks/test_shared_names.py": (None, None),
    "python3 hooks/test_precompact_handoff.py": (None, None),
    "python3 hooks/test_cc_version_check.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_handoff_wave2.py": (None, None),
    "python3 hooks/test_decision_watch.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_reply_judge.py": (None, None),
    "python3 hooks/test_prose_judge.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_sendmessage_state.py": (SCOPE_DOC_DECISIONS, None),
    "python3 hooks/test_refusal_note.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_call_judge.py": (SCOPE_DOC_RULES, None),
    "python3 hooks/test_question_form.py": (SCOPE_DOC_ANY, None),
    "python3 hooks/test_rm_prompt_answer.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_agent_brief.py": (SCOPE_DOC_RULES_AGENTS, None),
    "python3 hooks/test_blind_brief.py": (SCOPE_DOC_SKILLS_AGENTS, None),
    "python3 hooks/test_local_time.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_title_status.py": (None, None),
    "python3 hooks/test_probe.py": (None, None),
    "python3 hooks/test_ci_wake.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_feedback_inbox.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_waiting_export.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_page_link_check.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_daily_note.py": (None, None),
    "python3 hooks/test_nowindow.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_compile_queue_cpu.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_auto_mode_allow.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_stall_watch.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_stall_watch_stop.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_stall_watch_mask.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_sim_boot_record.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_wrappers.py": (None, None),
    "python3 hooks/test_scratchpad_owner.py": (None, None),
    "python3 hooks/test_session_start.py": (SCOPE_DOC_DECISIONS, None),  # its test class reads the session roles decision record
    "python3 hooks/test_lease.py": (SCOPE_DOC_SKILLS, None),  # its role-line cases read the operating-model template
    "python3 hooks/test_session_setup.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_guard_merge_imports.py": (None, None),
    "python3 lint/test_refusal_route.py": (None, None),
    "python3 lint/test_report_guard_cannot.py": (SCOPE_DOC_DECISIONS_RULES, None),  # its slug check stats docs/decisions/<id>.md
    "python3 lint/test_ste_autofix.py": (LINUX_CODE, None),
    "python3 hooks/test_ruling_home.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_ruling_census.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_rule_audit.py": (SCOPE_DOC_DECISIONS_RULES_SKILLS_OTHER, None),
    "python3 lint/test_stale_cites.py": (SCOPE_DOC_ANY, None),
    "python3 lint/test_guard_log_report.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_guard_outcome.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_verdict.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_wait_pid.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_tracked_tree.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_test_git.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_notes_union_merge.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_ci_job.py": (None, None),
    "python3 lint/test_windows_split.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_all_jobs_passed.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/check_all_jobs_passed.py --workflow .github/workflows/checks.yml": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_ci_scope.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_checks_step_scope.py": (None, None),
    "python3 lint/test_guard_inputs.py": (None, None),
    "python3 lint/test_rm_shim.py": (LINUX_CODE, None),
    "python3 hooks/test_mutate_shared.py": (None, None),
    "python3 hooks/test_mutate_report.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 hooks/test_mutate_js.py": (None, None),
    "python3 hooks/test_mutate_replay.py": (None, None),
    "python3 lint/test_check_landed_dirs.py": (SCOPE_DOC_SKILLS_DECISIONS, None),  # its helper-home case opens a decision record
    "python3 lint/test_settings_matcher.py": (SCOPE_DOC_DECISIONS, None),
    "python3 lint/test_hook_platform_exit.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_check_hook_stubs.py": (None, None),
    "python3 lint/test_check_hook_dup_names.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_check_record_slugs.py": (None, None),
    "python3 lint/test_check_red_run.py": (None, None),
    "python3 lint/test_branch_sweep.py": (None, None),
    "python3 lint/test_find_copies.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_find_time_pinned.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_check_mod_versions.py": (None, None),
    "python3 lint/test_hook_catalog.py": (SCOPE_DOC_ANY, None),
    "python3 lint/test_pages_script.py": (SCOPE_DOC_ANY, None),
    "python3 lint/test_layout.py": (None, None),
    "python3 lint/test_label_once.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_repo_colour.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_retired_repos.py": (SCOPE_DOC_ANY, None),
    "python3 skills/waiting-page/test_stale_pages.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 skills/waiting-page/test_splice.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_check_artifact_cites.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 skills/roadmap/test_build.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_check_shared_resources.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_check_ios_mockup.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/test_check_glossary.py": (SCOPE_DOC_ANY, None),
    "python3 lint/test_retired_names.py": (SCOPE_DOC_ANY, None),
    "python3 lint/test_widening_copies.py": (SCOPE_DOC_DECISIONS_RULES_SKILLS, None),
    "python3 lint/check_retired_names.py": (SCOPE_DOC_ANY, None),
    "python3 skills/project-ops/tests/test_scaffold.py": (SCOPE_DOC_SKILLS, None),
    "python3 skills/ios-apps/tests/test_new_app.py": (SCOPE_DOC_SKILLS, None),
    "python3 lint/test_check_ruling_kind.py": (None, None),
    "python3 lint/test_check_comment_narration.py": (None, None),
    "python3 lint/test_check_copied_lists.py": (None, None),
    "python3 lint/test_check_unknown_reads_contract.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 lint/check_unknown_reads_contract.py": (LINUX_CODE, None),
    "python3 lint/test_check_agent_models.py": (SCOPE_DOC_ANY, None),
    "python3 lint/test_agent_push_form.py": (SCOPE_DOC_ANY, None),
    "python3 lint/test_check_skill_model_rows.py": (None, None),
    "python3 lint/test_check_project_ops_roles.py": (None, None),
    "python3 lint/test_no_window_spawn.py": (None, None),
    "python3 lint/check_no_window_spawn.py": (None, None),
    "python3 janitor/test_session_end_sweep.py": (LINUX_CODE, None),
    "python3 janitor/test_install_launchd.py": (LINUX_CODE, None),
    "python3 janitor/test_install_schtasks.py": (LINUX_CODE, None),
    "python3 actions/ste-lint/test_action.py": (SCOPE_DOC_ANY, None),
    "python3 actions/playwright-setup/test_action.py": (NO_MD_SCOPE_CONDITION, None),
    "python3 actions/phone-install/test_phone_install.py": (NO_MD_SCOPE_CONDITION, None),
    "node actions/stamp/test_stamp.mjs": (None, None),
    "node lint/test_scanner_traps.mjs": (None, None),
    "bash actions/stamp/test_action.sh": (None, "bash"),
    "bash actions/all-jobs-passed/test_action.sh": (LINUX_CODE, "bash"),
    "bash actions/ci-alarm/test_action.sh": (LINUX_CODE, "bash"),
    "python3 actions/ci-alarm/test_clear_rule.py": (LINUX_CODE, "bash"),
    "python3 actions/ci-done-comment/test_comment.py": (LINUX_CODE, "bash"),
    "bash actions/ruling-kind/test_action.sh": (LINUX_CODE, "bash"),
    "python3 actions/readme-links/test_readme_links.py": (LINUX_CODE, "bash"),
    "bash githooks/main-ref/test_hook.sh": (LINUX_CODE, "bash"),
    "node --test testing/skip-locally-fail-in-ci.test.mjs": (LINUX_CODE, "bash"),
    "node --test testing/shards.test.mjs": (LINUX_CODE, "bash"),
    "python3 merge/test_launch.py": (LINUX_CODE, None),
    "python3 merge/test_cmd.py": (LINUX_CODE, None),
    "python3 merge/test_cloud_allow.py": (LINUX_CODE, None),
    "python3 merge/test_repaired_merges.py": (LINUX_CODE, None),
    "python3 merge/test_lane_lint.py": (LINUX_CODE, None),
    "python3 merge/test_merge_split_loader.py": (LINUX_CODE, None),
    "python3 merge/test_merge_lane_lint.py": (LINUX_CODE, None),
    "python3 merge/test_merge_lane_touched.py": (LINUX_CODE, None),
    "python3 merge/test_merge_lane_tree.py": (LINUX_CODE, None),
    "python3 merge/test_merge_lane_ready_checks.py": (LINUX_CODE, None),
    "python3 merge/test_merge_lane_pass.py": (LINUX_CODE, None),
    "python3 merge/test_merge_lane_resume.py": (LINUX_CODE, None),
    "python3 merge/test_merge_lane_mutate.py": (LINUX_CODE, None),
    "python3 merge/test_merge_audit_prs.py": (LINUX_CODE, None),
    "python3 merge/test_merge_pr_ledger.py": (LINUX_CODE, None),
    "python3 merge/test_merge_queue.py": (LINUX_CODE, None),
    "python3 merge/test_merge_ready_pass.py": (LINUX_CODE, None),
    "python3 merge/test_merge_lock.py": (LINUX_CODE, None),
    "python3 merge/test_merge_role.py": (LINUX_CODE, None),
    "python3 merge/test_merge_review_rounds.py": (LINUX_CODE, None),
    "python3 merge/test_merge_records.py": (LINUX_CODE, None),
    "python3 merge/test_merge_claim.py": (LINUX_CODE, None),
    "python3 merge/test_merge_net.py": (LINUX_CODE, None),
    "python3 merge/test_merge_config.py": (LINUX_CODE, None),
    "python3 merge/test_merge_host.py": (LINUX_CODE, None),
    "python3 merge/test_merge_head_runs.py": (LINUX_CODE, None),
    "python3 merge/test_merge_review_log.py": (LINUX_CODE, None),
    "python3 merge/test_merge_review_read.py": (LINUX_CODE, None),
    "python3 merge/test_idle_lanes.py": (LINUX_CODE, None),
    "python3 merge/test_lost_work.py": (LINUX_CODE, None),
    "python3 merge/test_ledger_out.py": (LINUX_CODE, None),
    "python3 merge/test_holds_head.py": (LINUX_CODE, None),
    "sh merge/test_install_from_main.sh": (LINUX_CODE, None),
    "sh hooks/test_cloud_setup.sh": (LINUX_CODE, None),
    "bash .github/scripts/mod-tests.sh": (LINUX_MODS, "bash"),
}
# The Linux merge suite runs in a shard family (SHARD_COUNTS, one job per shard, MERGE_SHARD=i/n), so it is no single-job row above.
# Each shard job's step keeps the row's `if:` and `shell:`, and its own shard value, in shard order.
LINUX_MERGE_CMD = "python3 merge/test_merge.py"
LINUX_MERGE_JOBS = family("checks-merge-git")
LINUX_PROSE_CMD = "python3 merge/test_merge_prose_judge.py"  # the prose judge cases moved out of test_merge.py; same two shards
LINUX_MAIN_RUN_CMD = "python3 merge/test_merge_main_run.py"  # the main-run cases moved out of test_merge.py; same two shards
LINUX_REPORT_GUARD_CMD = "python3 lint/test_report_guard.py"
LINUX_REPORT_GUARD_JOBS = ("checks-4", "checks-12")  # lint jobs, so no `<base>-<n>` family names: SHARD_COUNTS cannot spell them
# The never-raise suite runs in two hook jobs, one shard each (NEVER_RAISE_SHARD, testing/shards.py cuts each check's inputs).
LINUX_NEVER_RAISE_CMD = "python3 hooks/test_checks_never_raise.py"
LINUX_NEVER_RAISE_JOBS = ("checks-hooks-4", "checks-hooks-7")
NEVER_RAISE_SHARD_VAR = "NEVER_RAISE_SHARD"
LINUX_SHARDED = {  # cmd: (if, shell, shard jobs, shard variable). A reader passes `if` through doc_suite_scope, as it does a
    # LINUX_SUITES row's. That call imports test_ci_scope, which imports this module, so no module-level code may make it.
    LINUX_REPORT_GUARD_CMD: (SCOPE_DOC_ANY, None, LINUX_REPORT_GUARD_JOBS, "REPORT_GUARD_SHARD"),
    LINUX_NEVER_RAISE_CMD: (None, None, LINUX_NEVER_RAISE_JOBS, NEVER_RAISE_SHARD_VAR),
    LINUX_MERGE_CMD: (LINUX_CODE, None, LINUX_MERGE_JOBS, "MERGE_SHARD"),
    LINUX_PROSE_CMD: (LINUX_CODE, None, LINUX_MERGE_JOBS, "MERGE_SHARD"),
    LINUX_MAIN_RUN_CMD: (LINUX_CODE, None, LINUX_MERGE_JOBS, "MERGE_SHARD"),
}

# The Windows prose judge and main-run cases: the same files as LINUX_PROSE_CMD and LINUX_MAIN_RUN_CMD, run in each checks-windows-merge
# shard job with its shard value, on the `if` of that job's merge step. ShardFamilies pins both.
WINDOWS_PROSE_CMD = "python merge/test_merge_prose_judge.py"
WINDOWS_MAIN_RUN_CMD = "python merge/test_merge_main_run.py"
# The sharded family files that a checks-windows-merge shard job runs beside its merge step (each on that step's `if`).
WINDOWS_SHARDED_CMDS = (WINDOWS_PROSE_CMD, WINDOWS_MAIN_RUN_CMD)

# The macOS split. R61 (owner pick b, 15:29 CST Nov 12): checks-macos runs one mac-tagged slice of the guard suite
# (GUARD_TESTS=macos-slice, no GUARD_SHARD), and no other macOS job runs the guard suite.
MACOS_SPLIT = ("checks-macos", "checks-macos-b", "checks-macos-sweep")
# The janitor sweep suites moved off checks-macos to their own job (ruling 70a, owner, 11:46 CST Dec 3), so the mutation test's one home is that job.
MACOS_SWEEP_JOBS = ("checks-macos-sweep",)
MACOS_GUARD = "python3 hooks/test_guard.py"
MACOS_SLICE_JOB = "checks-macos"
MACOS_SLICE_ENV = {"GUARD_TESTS": "macos-slice"}
# A macOS job whose runs-on is an expression that reads the scope job's mac_runner output, a list of macOS labels from
# mac-runner.py. is_macos counts that job as macOS, so the macOS checks still see it.
# MAC_PICK_RUNS_ON is that runs-on text. The constant that holds it is not on this base, so the fixture keeps its own copy.
MAC_PICK = "needs.scope.outputs.mac_runner"
MAC_PICK_RUNS_ON = (f"${{{{ (github.event_name == 'pull_request' && github.event.pull_request.head.repo.full_name != github.repository) "
                    f"&& fromJSON('[\"macos-latest\"]') || fromJSON({MAC_PICK}) }}}}")
# R61 part 1: a push starts no macOS runner. Each job named here keeps `github.event_name != 'push'` as its job-level if.
MACOS_JOBS = ("shell-macos", "shell-macos-2", "checks-macos", "checks-macos-b", "checks-macos-sweep")
# The Windows rest jobs, each with the scope output its suite steps read: the one home of the family. checks_windows_rest_2
# repeats checks_windows_rest's value.
WINDOWS_REST_FLAGS = {"checks-windows-rest": "checks_windows_rest", "checks-windows-rest-2": "checks_windows_rest_2",
                      "checks-windows-rest-3": "checks_windows_rest_2", "checks-windows-rest-4": "checks_windows_rest",
                      "checks-windows-rest-5": "checks_windows_rest_2", "checks-windows-rest-6": "checks_windows_rest_2",
                      "checks-windows-rest-7": "checks_windows_rest_2", "checks-windows-rest-8": "checks_windows_rest",
                      "checks-windows-rest-9": "checks_windows_rest"}
WINDOWS_REST_JOBS = tuple(WINDOWS_REST_FLAGS)
# The Windows suites that run as shards placed in named jobs, each beside other suites: command -> (shard variable, {job: value}).
# The one home of that placement: placed_shard_problems holds checks.yml to it exactly.
PLACED_SHARDS = {
    "python lint/test_report_guard.py": ("REPORT_GUARD_SHARD", {"checks-windows-rest-5": "1/3", "checks-windows-rest-6": "2/3",
                                                                "checks-windows-rest-7": "3/3"}),
    "python hooks/test_session_start.py": ("SESSION_START_SHARD", {"checks-windows-rest-5": "1/2", "checks-windows-rest-6": "2/2"}),
}
# The two steps that moved into a rest job whose flag is the other rest name, and keep their own if. checks_windows_rest_2 repeats
# checks_windows_rest (.github/scripts/ci-scope.sh), so each reads the flag it read before. Every other rest step reads its job's flag.
MOVED_REST_FLAGS = {("checks-windows-rest-7", "python hooks/test_stall_watch_stop.py"): "checks_windows_rest",
                    ("checks-windows-rest-7", "python hooks/test_session_setup.py"): "checks_windows_rest"}


def rest_flag(job, cmd):
    """The scope flag the suite step `cmd` of merge or rest job `job` reads."""
    return MOVED_REST_FLAGS.get((job, cmd), SUITE_FLAG.get(job))
# The one R61 list of jobs a push starts no runner for (owner page item 880, 11:53 CST Nov 15): the macOS jobs, every Windows job and
# every mutation job. The daily scheduled run runs them. Each job keeps `github.event_name != 'push'` as its job-level if; a shard's is
# daily only (SHARD_JOB_IF). Linux fast jobs are every other ubuntu job (the default reading of item 880).
WINDOWS_PUSH_OFF_JOBS = ("pointer-windows", "checks-windows", *WINDOWS_GUARD_JOBS, *WINDOWS_MERGE_JOBS, *WINDOWS_MERGE_PARTS,
                         *WINDOWS_SWEEP_SHARDS, *WINDOWS_SWEEP_MUTATION_JOBS, *WINDOWS_REST_JOBS)
# The guard mutation test's Linux shard jobs, in shard order: shard i of 8 runs in job i with MUTATE_SHARD=i/8 (cut F; 3 to 8 shards).
MUTATE_JOB = "checks-mutate-guard"
MUTATE_JOBS = [MUTATE_JOB] + [MUTATE_JOB + "-" + letter for letter in "bcdefgh"]
MUTATE_PUSH_OFF_JOBS = (*MUTATE_JOBS, "mutation-report")
PUSH_OFF_JOBS = MACOS_JOBS + WINDOWS_PUSH_OFF_JOBS + MUTATE_PUSH_OFF_JOBS
# The shards, whose job-level if is daily only (SHARD_JOB_IF, shard_daily_ok).
PUSH_OFF_SHARDS = GUARD_DAILY_SHARDS + WINDOWS_MERGE_JOBS[1:]
# R61 part 3: the 03:17 nightly's skip job, and the one scope output it reads (the skip job's output).
NIGHTLY_SKIP_JOB = "nightly-skip"
PUSH_SKIP_JOB = "push-skip"
SCOPE_NEEDS = {NIGHTLY_SKIP_JOB, PUSH_SKIP_JOB}  # scope's if reads each skip job's skip output, so it needs both
# The values the skip job's output can hold: unset (''), skip (`true`) or run (`false`). A guard predicate must give one answer for all.
SKIP_VALUES = ("", "true", "false")
MAC_OWN = "(needs.scope.outputs.checks_macos == 'true' || github.event_name != 'pull_request') && !cancelled()"
MAC_CODE = f"{MAC_OWN} && needs.scope.outputs.code == 'true'"
MAC_SWEEP = "!cancelled() && needs.scope.outputs.sweep == 'true'"  # the mutation step carries only its sweep flag (R62)
MAC_MODS = f"{MAC_OWN} && needs.scope.outputs.mods == 'true'"
# copy-of: .github/workflows/checks.yml: SplitJobs.test_each_macos_suite_runs_once_in_its_split_and_the_guard_slice_in_checks_macos fails when a name leaves the workflow
MACOS_SUITES = {
    "python3 hooks/test_guard_load_os.py": (MAC_CODE, None),
    "python3 lint/test_rm_shim.py": (MAC_CODE, None),
    "python3 lint/test_hook_platform_exit.py": (MAC_CODE, None),
    "python3 lint/check_unknown_reads_contract.py": (MAC_CODE, None),
    "python3 janitor/test_sweep.py": (MAC_CODE, None),
    "python3 janitor/mutate_sweep.py": (MAC_SWEEP, None),
    "python3 hooks/test_config_watch.py": (MAC_OWN, None),
    "python3 hooks/test_config_watch_fast_exit.py": (MAC_OWN, None),
    "python3 hooks/test_shared_names.py": (MAC_OWN, None),
    "python3 hooks/test_precompact_handoff.py": (MAC_OWN, None),
    "python3 hooks/test_cc_version_check.py": (MAC_OWN, None),
    "python3 hooks/test_handoff_wave2.py": (MAC_OWN, None),
    "python3 hooks/test_decision_watch.py": (MAC_OWN, None),
    "python3 hooks/test_reply_judge.py": (MAC_OWN, None),
    "python3 hooks/test_prose_judge.py": (MAC_OWN, None),
    "python3 hooks/test_sendmessage_state.py": (MAC_OWN, None),
    "python3 hooks/test_refusal_note.py": (MAC_OWN, None),
    "python3 hooks/test_call_judge.py": (MAC_OWN, None),
    "python3 hooks/test_question_form.py": (MAC_OWN, None),
    "python3 hooks/test_rm_prompt_answer.py": (MAC_OWN, None),
    "python3 hooks/test_agent_brief.py": (MAC_OWN, None),
    "python3 hooks/test_blind_brief.py": (MAC_OWN, None),
    "python3 hooks/test_local_time.py": (MAC_OWN, None),
    "python3 hooks/test_title_status.py": (MAC_OWN, None),
    "python3 hooks/test_probe.py": (MAC_OWN, None),
    "python3 hooks/test_ci_wake.py": (MAC_OWN, None),
    "python3 hooks/test_feedback_inbox.py": (MAC_OWN, None),
    "python3 hooks/test_waiting_export.py": (MAC_OWN, None),
    "python3 hooks/test_page_link_check.py": (MAC_OWN, None),
    "python3 hooks/test_daily_note.py": (MAC_OWN, None),
    "python3 hooks/test_stall_watch.py": (MAC_OWN, None),
    "python3 hooks/test_sim_boot_record.py": (MAC_OWN, None),
    "python3 hooks/test_wrappers.py": (MAC_OWN, None),
    "python3 hooks/test_session_start.py": (MAC_OWN, None),
    "python3 hooks/test_session_setup.py": (MAC_OWN, None),
    "python3 lint/test_report_guard.py": (MAC_OWN, None),
    "python3 hooks/test_ruling_home.py": (MAC_OWN, None),
    "python3 lint/test_ruling_census.py": (MAC_OWN, None),
    "python3 lint/test_verdict.py": (MAC_OWN, None),
    "python3 lint/test_wait_pid.py": (MAC_OWN, None),
    "python3 janitor/test_session_end_sweep.py": (MAC_CODE, None),
    "python3 janitor/test_install_launchd.py": (MAC_CODE, None),
    "python3 janitor/test_install_schtasks.py": (MAC_CODE, None),
    "node actions/stamp/test_stamp.mjs": (MAC_OWN, None),
    "bash actions/stamp/test_action.sh": (MAC_OWN, None),
    "bash .github/scripts/mod-tests.sh": (MAC_MODS, "bash"),
}


# The two macOS jobs that the shell and sweep split took apart, as checks.yml held them before the split (its base): each job's runs-on,
# its job-level `if:`, and its steps without checkout and setup-python. A step is (name, `if:` expression, run text, env), its env
# without INSTALL_SRC_SHARD. StepConservation reads the live checks.yml against this table, so each old step must land in one new job.
MAC_RUNS_ON = "macos-latest"
MAC_SHELL_PLAIN = "needs.scope.outputs.shell_macos == 'true' || github.event_name != 'pull_request'"
MAC_SHELL_CODE = "(needs.scope.outputs.shell_macos == 'true' || github.event_name != 'pull_request') && needs.scope.outputs.code == 'true'"
HANG_ENV = {"VERDICT_FULL_LOG": '"1"', "VERDICT_HANG_SECONDS": "600"}  # the two keys a bin/verdict step adds (decision hang-stop)
HANG_SLICE_ENV = {"GUARD_TESTS": "macos-slice", **HANG_ENV}
SHELL_JOB_IF = ("${{ github.event_name != 'pull_request' && github.event_name != 'push' && github.event_name != 'merge_group' && "
                "(needs.scope.outputs.shell_macos == 'true' || github.event_name != 'pull_request') }}")
CHECKS_JOB_IF = ("${{ github.event_name != 'pull_request' && github.event_name != 'push' && github.event_name != 'merge_group' && "
                 "(needs.scope.outputs.checks_macos == 'true' || needs.scope.outputs.sweep == 'true' || github.event_name != 'pull_request') }}")
# Each old job and the new jobs that hold its steps. The install suite's shards are the old job's one step, in each of its new jobs.
MAC_SPLIT_INTO = {"shell-macos": ("shell-macos", "shell-macos-2"), "checks-macos": ("checks-macos", "checks-macos-sweep")}
OLD_MAC_JOBS = {
    "shell-macos": (SHELL_JOB_IF, (
        ("Report the shell this job actually runs", MAC_SHELL_PLAIN, "/bin/bash --version | head -n1\ncommand -v bash\nbash --version | head -n1", {}),
        ("Shell syntax check, install.sh", MAC_SHELL_PLAIN, "bash -n install.sh", {}),
        ("install.sh checkout-detection suite", MAC_SHELL_CODE, "bin/verdict sh hooks/test_install_src.sh", HANG_ENV),
        ("install_from_main suite", MAC_SHELL_CODE, "sh merge/test_install_from_main.sh", {}),
        ("ios-ship fixture suite (/bin/bash 3.2)", MAC_SHELL_CODE, "/bin/bash lint/test_ios_ship.sh", {}),
        ("ios-ship fixture suite (bash on PATH)", MAC_SHELL_CODE, "bash lint/test_ios_ship.sh", {}),
        ("sim-test fixture suite (/bin/bash 3.2)", MAC_SHELL_CODE, "/bin/bash lint/test_sim_test.sh", {}),
        ("sim-test fixture suite (bash on PATH)", MAC_SHELL_CODE, "bash lint/test_sim_test.sh", {}),
        ("duo-fold fixture suite (/bin/bash 3.2)", MAC_SHELL_CODE, "/bin/bash lint/test_duo_fold.sh", {}),
        ("duo-fold fixture suite (bash on PATH)", MAC_SHELL_CODE, "bash lint/test_duo_fold.sh", {}),
    )),
    "checks-macos": (CHECKS_JOB_IF, (
        ("Guard fixture suite (macOS slice)", MAC_CODE, "bin/verdict python3 hooks/test_guard.py", HANG_SLICE_ENV),
        ("Load reader against the OS tools suite", MAC_CODE, "python3 hooks/test_guard_load_os.py", {}),
        ("rm shim fixture suite", MAC_CODE, "python3 lint/test_rm_shim.py", {}),
        ("Hook platform exit fixture suite", MAC_CODE, "python3 lint/test_hook_platform_exit.py", {}),
        ("Janitor sweep fixture suite", MAC_CODE, "python3 janitor/test_sweep.py", {}),
        ("Janitor sweep mutation test", MAC_SWEEP, "python3 janitor/mutate_sweep.py", {}),
        ("Config watch fixture suite", MAC_OWN, "python3 hooks/test_config_watch.py", {}),
        ("Config watch fast-exit suite", MAC_OWN, "python3 hooks/test_config_watch_fast_exit.py", {}),
        ("Shared names suite", MAC_OWN, "python3 hooks/test_shared_names.py", {}),
        ("Precompact handoff fixture suite", MAC_OWN, "python3 hooks/test_precompact_handoff.py", {}),
        ("Claude Code compaction check fixture suite", MAC_OWN, "python3 hooks/test_cc_version_check.py", {}),
        ("Handoff wave-2 fixture suite", MAC_OWN, "python3 hooks/test_handoff_wave2.py", {}),
        ("Decision watch fixture suite", MAC_OWN, "python3 hooks/test_decision_watch.py", {}),
        ("Reply judge fixture suite", MAC_OWN, "python3 hooks/test_reply_judge.py", {}),
        ("Prose judge fixture suite", MAC_OWN, "python3 hooks/test_prose_judge.py", {}),
        ("SendMessage state fixture suite", MAC_OWN, "python3 hooks/test_sendmessage_state.py", {}),
        ("Send fill fixture suite", MAC_OWN, "python3 hooks/test_send_fill.py", {}),
        ("Refusal note fixture suite", MAC_OWN, "python3 hooks/test_refusal_note.py", {}),
        ("Refusal note agent row suite", MAC_OWN, "python3 hooks/test_refusal_note_agent.py", {}),
        ("Refusal note route row suite", MAC_OWN, "python3 hooks/test_refusal_note_route.py", {}),
        ("Call judge fixture suite", MAC_OWN, "python3 hooks/test_call_judge.py", {}),
        ("Question form fixture suite", MAC_OWN, "python3 hooks/test_question_form.py", {}),
        ("Question form option-key gap suite", MAC_OWN, "python3 hooks/test_question_form_option_gap.py", {}),
        ("Remove-prompt answer fixture suite", MAC_OWN, "python3 hooks/test_rm_prompt_answer.py", {}),
        ("Agent brief fixture suite", MAC_OWN, "python3 hooks/test_agent_brief.py", {}),
        ("Blind brief fixture suite", MAC_OWN, "python3 hooks/test_blind_brief.py", {}),
        ("Local time line fixture suite", MAC_OWN, "python3 hooks/test_local_time.py", {}),
        ("Session title status fixture suite", MAC_OWN, "python3 hooks/test_title_status.py", {}),
        ("Guard probe helper fixture suite", MAC_OWN, "python3 hooks/test_probe.py", {}),
        ("Simulator boot-record fixture suite", MAC_OWN, "python3 hooks/test_sim_boot_record.py", {}),
        ("Guard wrappers fixture suite", MAC_OWN, "python3 hooks/test_wrappers.py", {}),
        ("Session start notice suite", MAC_OWN, "python3 hooks/test_session_start.py", {}),
        ("Session setup suite", MAC_OWN, "python3 hooks/test_session_setup.py", {}),
        ("Start check suite", MAC_OWN, "python3 hooks/test_start_check.py", {}),
        ("Refusal settle fixture suite", MAC_OWN, "python3 lint/test_report_guard_refusal.py", {}),
        ("Stop-hook guard fixture suite", MAC_OWN, "python3 lint/test_report_guard.py", {}),
        ("Stop-hook question route suite", MAC_OWN, "python3 lint/test_report_guard_route.py", {}),
        ("Stop-hook stamped copy suite", MAC_OWN, "python3 lint/test_report_guard_stamped.py", {}),
        ("Stop-hook route row falsifier suite", MAC_OWN, "python3 lint/test_report_guard_falsifier.py", {}),
        ("Stop-hook hand-off cite suite", MAC_OWN, "python3 lint/test_report_guard_handoff.py", {}),
        ("Clause parser suite", MAC_OWN, "python3 lint/test_clause.py", {}),
        ("Stop-hook cannot-claim suite", MAC_OWN, "python3 lint/test_report_guard_cannot.py", {}),
        ("Stop-hook landing fixture suite", MAC_OWN, "python3 lint/test_report_guard_landing.py", {}),
        ("Stop-hook owner-safe reason suite", MAC_OWN, "python3 lint/test_report_guard_remedy.py", {}),
        ("Ruling home fixture suite", MAC_OWN, "python3 hooks/test_ruling_home.py", {}),
        ("Ruling census fixture suite", MAC_OWN, "python3 lint/test_ruling_census.py", {}),
        ("Verdict runner fixture suite", MAC_OWN, "python3 lint/test_verdict.py", {}),
        ("Wait-pid helper fixture suite", MAC_OWN, "python3 lint/test_wait_pid.py", {}),
        ("Wait-until helper fixture suite", MAC_OWN, "python3 lint/test_wait_until.py", {}),
        ("Now-central helper fixture suite", MAC_OWN, "python3 lint/test_now_central.py", {}),
        ("Unknown-read contract (guard + session_start)", MAC_CODE, "python3 lint/check_unknown_reads_contract.py", {}),
        ("Record stamp engine fixture suite", MAC_OWN, "node actions/stamp/test_stamp.mjs", {}),
        ("Record stamp action fixture suite", MAC_OWN, "bash actions/stamp/test_action.sh", {}),
        ("Mod and map-skill tests", MAC_MODS, "bash .github/scripts/mod-tests.sh", {}),
    )),
}
MAC_BOILER_USES = ("actions/checkout", "actions/setup-python")


def mac_steps(text, job):
    """A job's steps without checkout and setup-python, as (name without its shard suffix, `if:` expression, run text, env without
    INSTALL_SRC_SHARD, the install shard value or None). The wake step is no suite step (step_blocks leaves it out)."""
    out = []
    for st in step_blocks(job_block(text, job) or ""):
        uses = step_key(st, "uses") or ""
        if uses.startswith(MAC_BOILER_USES):
            continue
        name = re.sub(r" \(shard \d+ of \d+\)$", "", step_key(st, "name") or uses)
        env = step_env(st)
        out.append((name, unwrap(step_key(st, "if")), drop_comment(run_body(st) or "").strip(),
                    {k: v for k, v in env.items() if k != INSTALL_SHARD_VAR}, env.get(INSTALL_SHARD_VAR)))
    return out


def mac_step_key(name, cond, run, env):
    return (name, cond, run, tuple(sorted(env.items())))


def macos_conservation_problems(text):
    """Each old macOS job's steps land in the new jobs that split it (MAC_SPLIT_INTO): one new home each, and each install shard once.
    Also each new job's runs-on and job-level if equal the old job's, it carries no 75-minute cap, its wake step names it, and ci-done needs it.
    One problem per cause; a problem names the old job or the new job it is about."""
    problems = []
    jobs = all_jobs(text)
    ci_done = job_block(text, "ci-done") or ""
    for old, news in MAC_SPLIT_INTO.items():
        old_if, old_steps = OLD_MAC_JOBS[old]
        want = {mac_step_key(name, cond, run, env): (name, run) for name, cond, run, env in old_steps}
        homes = {k: [] for k in want}
        for job in news:
            blk = job_block(text, job)
            if blk is None:
                problems.append(f"no {job} job, which {old} splits into")
                continue
            if jobs[job]["os"] != MAC_RUNS_ON:
                problems.append(f"{job}: runs-on is {jobs[job]['os']}, {old} has {MAC_RUNS_ON}")
            if jobs[job]["if"] != old_if:
                problems.append(f"{job}: job-level if is not {old}'s: {jobs[job]['if']!r}")
            if (f"          job: {job}\n") not in blk:
                problems.append(f"{job}: its wake step does not name {job}")
            if not re.search(rf"^      - {re.escape(job)}$", ci_done, re.M):
                problems.append(f"ci-done does not need {job}")
            for name, cond, run, env, shard in mac_steps(text, job):
                k = mac_step_key(name, cond, run, env)
                if k in homes:
                    homes[k].append((job, shard))
                else:
                    problems.append(f"{job}: step {name!r} was not in {old}")
        for k, (name, run) in want.items():
            got = homes[k]
            if INSTALL_CMD in run:
                shards = sorted(str(shard) for _, shard in got)
                wanted = sorted(f"{i}/{len(news)}" for i in range(1, len(news) + 1))
                if shards != wanted:
                    problems.append(f"{old}: install suite has shards {shards} in {[j for j, _ in got]}, want {wanted} once each")
            elif len(got) != 1:
                problems.append(f"{old}: step {name!r} lands in {[j for j, _ in got]}, want exactly one job")
    return problems


def all_jobs(text):
    """{job: {"os", "if": job-level if or None, "needs": raw needs text or None, "steps": [{key: value}]}}.

    Step keys sit at 8 spaces, or inline after `- ` at 6. Block scalars (`run: |`) read as "|".
    """
    jobs, job, in_jobs = {}, None, False
    for line in text.splitlines():
        if re.match(r"^jobs:\s*$", line):
            in_jobs = True
        elif in_jobs and (m := re.match(r"^  ([\w-]+):\s*$", line)):
            job = jobs[m.group(1)] = {"os": None, "if": None, "needs": None, "steps": []}
        elif not job:
            continue
        elif m := re.match(r"^    (runs-on|if|needs):\s*(\S.*?)\s*$", line):
            job[{"runs-on": "os", "if": "if", "needs": "needs"}[m.group(1)]] = m.group(2)
        elif m := re.match(r"^      - (\w+):\s*(.*?)\s*$", line):
            job["steps"].append({m.group(1): m.group(2)})
        elif (m := re.match(r"^        (\w+):\s*(.*?)\s*$", line)) and job["steps"]:
            job["steps"][-1][m.group(1)] = m.group(2)
        elif (m := re.match(r"^          (\w+):\s*(.*?)\s*$", line)) and job["steps"]:  # an `env:` block key
            if not isinstance(job["steps"][-1].get("env"), dict):
                job["steps"][-1]["env"] = {}
            job["steps"][-1]["env"][m.group(1)] = m.group(2)
    # The red-job wake step (a `job:` input) ends every job and is no suite step (decision ci-wait-reads-run-status).
    for job in jobs.values():
        job["steps"] = [st for st in job["steps"]
                        if not ("actions/ci-done-comment" in st.get("uses", "") and "job" in (st.get("env") or {}))]
    return jobs


def windows_jobs(text):
    return {n: j for n, j in all_jobs(text).items() if j["os"] == "windows-latest"}


# A Windows slice step (MERGE_TESTS / GUARD_TESTS=windows-slice) runs only the marked cases. It has the same `run:` as
# the full step, so the pins name it by this key.
SLICE = "python merge/test_merge.py [windows-slice]"
GUARD_CMD = "python hooks/test_guard.py"
GUARD_SLICE = "python hooks/test_guard.py [windows-slice]"
GUARD_JOB = "checks-windows-guard"
# A long suite splits across shard jobs: the base job, then `<base>-2` to `<base>-<n>`. The full step of each
# carries SHARD_VAR[base]=<i>/<n> in its step env, and the n values cover 1 to n once each, so every case runs
# once. A shard job past the first runs on schedule and on dispatch only (ruling, owner, 21:19 CST Nov 24 2026: a ready
# pull_request runs only the Windows-marked tests, in each base job's slice step). Its if is SHARD_JOB_IF, with the
# records-only condition after it (`(SHARD_JOB_IF) && RECORDS_ONLY_CONDITION`), and its steps carry the base job's scope
# condition, so a run with no flag for the base job runs no shard.
SHARD_VAR = {"checks-windows-guard": "GUARD_SHARD", "checks-windows-merge": "MERGE_SHARD", "checks-windows-sweep": "SWEEP_SHARD"}
SHARD_CMD = {"checks-windows-guard": "python hooks/test_guard.py", "checks-windows-merge": "python merge/test_merge.py",
             "checks-windows-sweep": "python janitor/test_sweep.py"}
# A suite step of a base job that is a whole-file step, not a shard: the audit cases (merge/test_merge_audit_prs.py), the PR list and
# release cases (merge/test_merge_pr_ledger.py), the queue cases (merge/test_merge_queue.py), the ready
# pass cases (merge/test_merge_ready_pass.py), the lock cases
# (merge/test_merge_lock.py), the role cases (merge/test_merge_role.py), the review cases
# (merge/test_merge_review_rounds.py), the records, claim, transport, config, host read and head-run cases (merge/test_merge_records.py,
# test_merge_claim.py, test_merge_net.py, test_merge_config.py, test_merge_host.py, test_merge_head_runs.py), the review log parser cases (merge/test_merge_review_log.py), the review state cases
# (merge/test_merge_review_read.py) and the cloud allow rules cases (merge/test_cloud_allow.py) carry no windows-slice mark, so the
# ready-PR slice never ran them, and their steps are off on a ready pull_request like the base job's full step. Each value is the
# tuple of the run commands of those steps.
# copy-of: .github/workflows/checks.yml: REQUIRED holds each name too, so WindowsSplit.test_each_suite_runs_exactly_once fails when one leaves
FULL_OFF_READY_PR = {"checks-windows-merge": ("python merge/test_merge_lock.py", "python merge/test_cloud_allow.py"),
                     "checks-windows-merge-state": ("python merge/test_merge_queue.py", "python merge/test_merge_ready_pass.py",
                                                    "python merge/test_merge_review_log.py", "python merge/test_merge_review_read.py"),
                     # copy-of: .github/workflows/checks.yml: test_each_suite_runs_exactly_once fails when a step of this job leaves
                     "checks-windows-merge-reads": ("python merge/test_merge_audit_prs.py", "python merge/test_merge_pr_ledger.py",
                                                    "python merge/test_merge_role.py", "python merge/test_merge_review_rounds.py",
                                                    "python merge/test_merge_records.py", "python merge/test_merge_claim.py",
                                                    "python merge/test_merge_net.py", "python merge/test_merge_config.py",
                                                    "python merge/test_merge_host.py", "python merge/test_merge_head_runs.py")}
# The whole-file steps of the Windows merge jobs that a merge queue run runs. Every other one runs on the daily and a dispatch alone: the
# queue runs the Windows-marked merge cases (decision windows-prs-run-marked-tests), and the steps of one job run one after another, so each
# file added here makes every queue run of a merge change longer.
# copy-of: .github/workflows/checks.yml: the list says what the queue may run, and test_a_queue_run_runs_only_the_listed_whole_file_steps_of_the_windows_merge_job fails when a step of those jobs differs
QUEUE_WHOLE_FILES = ("python merge/test_merge_audit_prs.py", "python merge/test_merge_pr_ledger.py", "python merge/test_merge_queue.py",
                     "python merge/test_merge_lock.py", "python merge/test_merge_review_log.py", "python merge/test_merge_review_read.py")
SHARD_JOB_IF = "${{ github.event_name != 'pull_request' && github.event_name != 'push' && github.event_name != 'merge_group' }}"
QUEUE_SHARD_JOB_IF = "${{ github.event_name != 'push' }}"


def shard_base(name):
    """The base job a shard job belongs to (`checks-windows-guard-2` -> `checks-windows-guard`), or None."""
    m = re.fullmatch(r"(.+)-([2-9]|[1-9][0-9]+)", name)
    return m.group(1) if m and m.group(1) in SHARD_VAR else None


# The guard mutation test moves off `checks` (Linux) to its own Linux job (cut F).
MUTATE_CMD = "python3 hooks/mutate_guard.py"
# The bin/shoot suite and its browser install have their own Linux job, off the `checks` lint job.
SHOOT_CMD = 'NODE_PATH="$PWD/.github/shoot/node_modules" node --test lint/test_shoot.mjs'
SHOOT_JOB = "checks-shoot"
# The export suite runs in SHOOT_JOB too: its picture cases run check_designs.mjs in Playwright, and loadPlaywright reads NODE_PATH.
EXPORT_CMD = 'NODE_PATH="$PWD/.github/shoot/node_modules" python3 skills/waiting-page/test_export_page.py'
# The shoot job's Linux steps take the flag alone, with no event fallback.
EXPORT_IF = "needs.scope.outputs.shoot == 'true'"
# The waiting page suite has its own job, so SHOOT_JOB keeps its cap (decision ci-job-caps). ROADMAP_CMD stays in SHOOT_JOB.
PAGE_SUITE_CMD = 'NODE_PATH="$PWD/.github/shoot/node_modules" node --test skills/waiting-page/tests/page.test.mjs skills/waiting-page/tests/test_check_designs.mjs'
PAGE_SUITE_JOB = "checks-waiting-page"
PAGE_SUITE_JOBS = (PAGE_SUITE_JOB, "checks-page-2")  # the first id is older than the glossary name, so no `<base>-<n>` family names them
# page.test.mjs runs in both jobs, each with its share of the cases (PAGE_SHARD, testing/shards.mjs). The small files run in the first alone.
PAGE_SHARD_CMD = 'NODE_PATH="$PWD/.github/shoot/node_modules" node --test skills/waiting-page/tests/page.test.mjs'
PAGE_SHARD_VAR = "PAGE_SHARD"
ROADMAP_CMD = 'NODE_PATH="$PWD/.github/shoot/node_modules" node --test skills/roadmap/tests/page.test.mjs'
# The opt-in fixtureless family runs the guard runner in two shards, on the guard flag as the checks-guard shards are.
# FIXTURELESS_SHARDS is each family job with its FIXTURELESS_SHARD value: its own job, and SHOOT_JOB, which installs Playwright.
FIXTURELESS_JOB = "checks-fixtureless"
FIXTURELESS_SHARD_VAR = "FIXTURELESS_SHARD"
FIXTURELESS_SHARDS = {FIXTURELESS_JOB: "1/2", SHOOT_JOB: "2/2"}
# The scope flag each job skips on when the flag is not its own name.
FLAG_OF = {GUARD_JOB: "guard", MUTATE_JOB: "guard", SHOOT_JOB: "shoot", "checks-macos-b": "checks_macos", "checks-macos-sweep": "checks_macos",
           "shell-macos-2": "shell_macos",
           **{name: "checks_guard" for name in LINUX_GUARD_JOBS[1:]}, FIXTURELESS_JOB: "checks_guard"}
FLAG_OF.update({name: "shoot" for name in PAGE_SUITE_JOBS})
# Each other Windows sweep job reads the flag that checks-windows-sweep reads.
FLAG_OF.update({name: "checks_windows_sweep" for name in (*WINDOWS_SWEEP_SHARDS[1:], *WINDOWS_SWEEP_MUTATION_JOBS)})
FLAG_OF.update({name: "guard" for name in MUTATE_JOBS})
# The lint jobs run on every PR with no scope condition: the Linux jobs, read from their one home CHECKS_SUITE_JOBS.
LINT_JOBS = CHECKS_SUITE_JOBS
# all-jobs-passed is the one required check. Its needs are checked in lint/test_all_jobs_passed.py.
ALL_JOBS_PASSED_JOB = "all-jobs-passed"


def key(st):
    """A step's run command; a test_merge or test_guard step with its slice env reads as its SLICE."""
    run = st.get("run")
    env = st.get("env") if isinstance(st.get("env"), dict) else {}
    if run == "python merge/test_merge.py" and "MERGE_TESTS" in env:
        return SLICE
    if run == GUARD_CMD and "GUARD_TESTS" in env:
        return GUARD_SLICE
    return run


def values_partition(values):
    """True when the shard values ("i/n": every n-th case from the i-th) together take each case exactly once."""
    pairs = [re.fullmatch(r"([1-9][0-9]*)/([1-9][0-9]*)", str(v)) for v in values]
    if not pairs or not all(m and int(m.group(1)) <= int(m.group(2)) for m in pairs):
        return False
    pairs = [(int(m.group(1)), int(m.group(2))) for m in pairs]
    cycle = math.lcm(*(n for _, n in pairs))
    return sorted(c for i, n in pairs for c in range(i - 1, cycle, n)) == list(range(cycle))


def placed_shard_problems(text, cmds=None):
    """Each PLACED_SHARDS suite (or each of `cmds`) runs in exactly the jobs of its row, one step each, with that job's shard value,
    and the row's values together take every case exactly once."""
    wj = windows_jobs(text)
    problems = []
    for cmd in PLACED_SHARDS if cmds is None else cmds:
        var, want = PLACED_SHARDS[cmd]
        got = sorted((n, st["env"].get(var, "") if isinstance(st.get("env"), dict) else "")
                     for n, j in wj.items() for st in j["steps"] if key(st) == cmd)
        if got != sorted(want.items()):
            problems.append(f"{cmd!r} runs on windows-latest as (job, {var}) {got}, want {sorted(want.items())}")
        if not values_partition(want.values()):
            problems.append(f"{cmd!r}: the {var} values of PLACED_SHARDS do not take each case exactly once")
    return problems


def shard_problems(cmd, homes):
    """A suite in several jobs is one shard family: its base job and `<base>-2`..`<base>-<n>`, each full step with
    SHARD_VAR=<i>/<n>, whose values together take every case exactly once (values_partition). [] when the homes are such a family."""
    names = [n for n, _ in homes]
    bases = {shard_base(n) or n for n in names}
    base = next(iter(bases))
    if len(bases) != 1 or base not in SHARD_VAR or SHARD_CMD[base] != cmd:
        return [f"{cmd!r} runs {len(homes)} times on windows-latest: {names}"]
    n = len(homes)
    want_names = {base} | {f"{base}-{i}" for i in range(2, n + 1)}
    got = sorted((st.get("env") or {}).get(SHARD_VAR[base], "") if isinstance(st.get("env"), dict) else ""
                 for _, st in homes)
    problems = []
    if set(names) != want_names or len(names) != n:
        problems.append(f"{cmd!r} shard jobs are {names}, want {sorted(want_names)}")
    if not values_partition(got):
        problems.append(f"{cmd!r} {SHARD_VAR[base]} values are {got}, want each case in exactly one: a case would run twice or never")
    return problems


def placement_problems(text):
    """Strings naming each suite not run exactly once, or too few carrying jobs."""
    wj = windows_jobs(text)
    jobs = {n: [key(st) for st in j["steps"]] for n, j in wj.items()}
    problems = []
    # The merge slice (ruling, owner, 21:19 CST Nov 24 2026) is one step, in checks-windows-merge. A text with that job must carry it
    # there; a text with no such job, and no slice, is no merge suite to place.
    homes = [n for n, runs in jobs.items() for r in runs if r == SLICE]
    if homes != ["checks-windows-merge"] and ("checks-windows-merge" in wj or homes):
        problems.append(f"{SLICE!r} runs {len(homes)} times on windows-latest: {homes}, want 1 in checks-windows-merge")
    for cmd in REQUIRED:
        homes = [(n, st) for n, j in wj.items() for st in j["steps"] if key(st) == cmd]
        if len(homes) > 1 and cmd == WINDOWS_MUTATE_CMD:  # its two halves, held by sweep_mutation_problems
            if sweep_mutation_problems(text):
                problems.append(f"{cmd!r} runs {len(homes)} times on windows-latest: {[n for n, _ in homes]}, and they are not its two halves")
        elif len(homes) > 1:
            problems += placed_shard_problems(text, [cmd]) if cmd in PLACED_SHARDS else shard_problems(cmd, homes)
        elif len(homes) != 1 or any(isinstance(st.get("env"), dict) and SHARD_VAR.get(n) in st["env"]
                                    for n, st in homes):
            problems.append(f"{cmd!r} runs {len(homes)} times on windows-latest: {[n for n, _ in homes]}"
                            + (" (a lone shard value)" if homes else ""))
    carrying = [n for n, runs in jobs.items() if any(r in REQUIRED for r in runs)]
    if len(carrying) < MIN_JOBS:
        problems.append(f"{len(carrying)} windows-latest jobs carry the suites, need {MIN_JOBS}: {carrying}")
    return problems


# Steps whose `shell:` is pinned. Any other REQUIRED step must set none.
SHELL = {"sh hooks/test_install_windows.sh": "bash", "bash actions/stamp/test_action.sh": "bash"}
# The event clause a job that can start on a merge queue run reads in place of `github.event_name != 'pull_request'`: a queue run
# is no pull request, and it follows its scope flags like a push.
QUEUE_EVENT_CLAUSE = "(github.event_name != 'pull_request' && github.event_name != 'merge_group')"
# Steps whose own condition (the part after the scope condition) is pinned. The mutation test runs on every event, a ready
# pull_request included, and on its scope flag. The two suite entries are the Windows shards' full steps (a shard runs on schedule
# and dispatch only, so its step carries no event clause); the base job's full step is BASE_IF_PIN.
IF_PIN = {"python janitor/mutate_sweep.py":
          "${{ !cancelled() && needs.scope.outputs.sweep == 'true' }}",
          # The merge shards' full step: its own flag, and code on push (R62).
          "python merge/test_merge.py": "${{ !cancelled() && (needs.scope.outputs.code == 'true' || github.event_name == 'pull_request') && (needs.scope.outputs.checks_windows_merge == 'true' || github.event_name != 'pull_request') }}",
          # The guard shards' full step: the guard-inputs gate (windows_guard, .github/guard-inputs.txt) and code on push.
          GUARD_CMD: "${{ !cancelled() && (needs.scope.outputs.code == 'true' || github.event_name == 'pull_request') && needs.scope.outputs.windows_guard == 'true' }}"}
# The base job's full step (ruling, owner, 21:19 CST Nov 24 2026). It is off on a ready pull_request, where the base job's slice
# step runs instead, and otherwise carries the shard pin's rule. The merge job's is off on a queue run too, for the same reason.
BASE_IF_PIN = {"python merge/test_merge.py": "${{ !cancelled() && " + QUEUE_EVENT_CLAUSE + " && (needs.scope.outputs.code == 'true' || github.event_name == 'pull_request') && (needs.scope.outputs.checks_windows_merge == 'true' || " + QUEUE_EVENT_CLAUSE + ") }}",
               GUARD_CMD: "${{ !cancelled() && github.event_name != 'pull_request' && (needs.scope.outputs.code == 'true' || github.event_name == 'pull_request') && needs.scope.outputs.windows_guard == 'true' }}"}


def slice_on_pull_request(expr, queue=False):
    """True when a slice step's own condition `expr` runs on a ready pull_request and on no push, schedule or dispatch (ruling, owner,
    21:19 CST Nov 24 2026), with every scope flag set. `queue` (the merge slice) also requires it to run on a merge_group; without
    `queue` a merge_group is not read. None or a condition that does not read as a run is False."""
    if not expr:
        return False
    try:
        return eval_if(expr, "pull_request", "true") and (not queue or eval_if(expr, "merge_group", "true")) and not any(
            eval_if(expr, event, "true") for event in ("push", "schedule", "workflow_dispatch"))
    except Exception:
        return False


FLAGS = ["checks_windows", "checks_windows_merge", "checks_windows_rest", "checks_macos", "shell_macos", "pointer_windows",
         "code", "guard", "sweep", "shoot"]


def eval_value(expr, event, flag_value, draft=False, nightly_skip="", push_skip="", results=None, needs=(), steps=None, values=None,
               outputs=None, action=None):
    """The value of an `${{ }}` expression, as eval_if reads it. Every scope output reads flag_value, except the outputs named in
    `values` ({output: value}) and the fast-PR flag PR_FULL_FLAG, which reads "true" unless `values` names it (a pull request on a base with
    no merge queue sets it true, ci-scope.sh). With `results` None every status function reads True, as eval_if always has. With `results`
    ({job: result}), needs.<job>.result reads that job's result, and the status functions read the jobs in `needs`: success() is
    all of them succeeded, failure() any failed, cancelled() False (the run is not cancelled), always() True. With `steps`
    ({step id: {output: value}}), steps.<id>.outputs.<name> reads that output. With `outputs` ({job: {output: value}}),
    needs.<job>.outputs.<name> reads that job's output. Any other reference raises, so a case never reads
    a value it did not set. Reads only !cancelled(), success(), always(), &&, ||, !, parentheses, == and != on github.event_name,
    github.event.pull_request.draft, github.event.action (`action`, which an if: that reads it must be given), needs.scope.outputs.*,
    and the skip output of the two skip jobs (nightly_skip and push_skip: the value given, '' when unset, as GitHub reads an output
    no step set). It reads contains(a, b) on two such values, and needs.scope.outputs.suites, which reads "all" unless `values` names it."""
    e = expr.strip()
    if e.startswith("${{") and e.endswith("}}"):
        e = e[3:-2]
    from all_jobs_passed_rules import PR_FULL_FLAG  # lazy: that module imports this one (the one home of the flag's name)
    e = e.replace("github.event.pull_request.draft", repr(draft))
    if action is not None:
        e = e.replace("github.event.action", repr(action))
    elif "github.event.action" in e:
        raise ValueError(f"an if: reads github.event.action, and no action was given: {expr!r}")
    if results is None:
        e = e.replace("!cancelled()", "True").replace("success()", "True").replace("always()", "True")
    else:
        e = e.replace("!cancelled()", "True").replace("cancelled()", "False").replace("always()", "True")
        e = e.replace("success()", repr(all(results[j] == "success" for j in needs)))
        e = e.replace("failure()", repr(any(results[j] == "failure" for j in needs)))
    e = e.replace("&&", " and ").replace("||", " or ")
    e = e.replace("github.event_name", repr(event))
    # The suites output reads "all" unless `values` names it: a case that does not name it gets every suite step, as before the term.
    e = re.sub(r"needs\.scope\.outputs\.(\w+)",
               lambda m: repr((values or {}).get(m.group(1), "all" if m.group(1) == SUITES_OUTPUT else
                                                 "true" if m.group(1) == PR_FULL_FLAG else flag_value)), e)
    # Only the two skip jobs' skip outputs are read. Any other job's output stays unread, so the reader raises on it, as before.
    e = re.sub(rf"needs\.{re.escape(NIGHTLY_SKIP_JOB)}\.outputs\.skip\b", repr(nightly_skip), e)
    e = re.sub(rf"needs\.{re.escape(PUSH_SKIP_JOB)}\.outputs\.skip\b", repr(push_skip), e)
    if results is not None:
        e = re.sub(r"needs\.([\w-]+)\.result", lambda m: repr(results[m.group(1)]), e)
    if outputs is not None:
        e = re.sub(r"needs\.([\w-]+)\.outputs\.([\w-]+)", lambda m: repr(outputs[m.group(1)][m.group(2)]), e)
    if steps is not None:
        e = re.sub(r"steps\.([\w-]+)\.outputs\.([\w-]+)", lambda m: repr(steps[m.group(1)][m.group(2)]), e)
    e = re.sub(r"!(?!=)", " not ", e)
    return eval(e, {"__builtins__": {}, "contains": _contains})


SUITES_OUTPUT = "suites"  # the scope output the suite steps' term reads (decision scope-queue-steps)


def _contains(haystack, needle):
    """GitHub's contains() on two strings: a case-insensitive substring test."""
    return needle.lower() in haystack.lower()


def eval_if(expr, event, flag_value, draft=False, nightly_skip="", push_skip=""):
    """Evaluate an `if:` (a job's, a step's or a scope condition) for an event with every scope output set to flag_value and
    github.event.pull_request.draft set to draft. Reads what eval_value reads, with no results and no steps."""
    return bool(eval_value(expr, event, flag_value, draft, nightly_skip, push_skip))


def yaml_scalar(raw):
    """A YAML value without its trailing comment or outer quotes. `#` starts a comment only after a space and outside
    quotes, so `'a # b'` and `${{ x == '#' }}` keep their `#`, and a lone quote in plain text (`Don't`) is text."""
    s = (raw or "").strip()
    if s[:1] in ("'", '"'):
        end = s.find(s[0], 1)
        return s[1:end] if end != -1 else s
    m = re.search(r"(?:^|\s)#", s)
    return (s[:m.start()] if m else s).rstrip()


def unwrap(raw):
    """A value's expression with `${{ }}` removed, or None when the value is absent."""
    if raw is None:
        return None
    s = yaml_scalar(raw)
    return s[3:-2].strip() if s.startswith("${{") and s.endswith("}}") else s


# The records-only skip (ci-scope.sh's records_only_skip output, read as needs.scope.outputs.records_only_skip) turns off some
# run steps. A step that takes the condition ends in it: `(E) && RECORDS_ONLY_CONDITION`, `success() && RECORDS_ONLY_CONDITION` when it has
# no if:, or RECORDS_ONLY_CONDITION alone when it reads no scope flag. Which steps take it:
#   CONDITIONED_JOBS: every run step.
#   SUITE_CONDITIONED_JOBS: each run step that runs a test suite (suite_names), and no other run step. A step that runs no suite,
#   such as a doc step or a lint check, takes none. Every suite step of the three lint jobs reads the skip (SuiteStepsTakeTheRecordsOnlySkip).
RECORDS_ONLY_CONDITION = "needs.scope.outputs.records_only_skip != 'true'"
CONDITIONED_JOBS = WINDOWS_GUARD_JOBS + WINDOWS_MERGE_JOBS + WINDOWS_MERGE_PARTS + WINDOWS_REST_JOBS
SUITE_CONDITIONED_JOBS = ("checks", "checks-9", *LINUX_HOOK_JOBS, "checks-rest", "checks-rest-2", "checks-rest-3")
SPEC_JOBS = CONDITIONED_JOBS + SUITE_CONDITIONED_JOBS
# The records-only short run (ruling MQa, owner, 19:08 CST Dec 3, 2026). A run whose diff turns no test flag on gets the scope output
# SHORT_RUN_OUTPUT, true. Its heavy jobs (short_run_heavy_jobs) skip on it, and the lint family and the debt retire job still run.
# The short run never widens RECORDS_ONLY_CONDITION: that skip would also drop the STE, ruling-kind and slug lints.
SHORT_RUN_OUTPUT = "records_only_short_run"


def short_run_heavy_jobs(text):
    """The jobs a records-only short run skips: all-jobs-passed's needs, less the lint family, the debt retire job and the three decision
    jobs (scope, nightly-skip, push-skip). Read from the rollup's needs, the list all-jobs-passed judges."""
    keep = {*LINT_FAMILY, CHECKS_DEBT_JOB, "scope", NIGHTLY_SKIP_JOB, PUSH_SKIP_JOB}
    return [name for name in job_needs_of(text, ALL_JOBS_PASSED_JOB) if name not in keep]


def suite_names(text, job):
    """The names of the steps of `job` that run a test suite (test_ci_scope.suite_steps, the one home of that reading, imported here
    because that module imports this one). A step with no name stands as None."""
    from test_ci_scope import suite_steps
    return {name for name, _ in suite_steps(text, job)}


def spec_conditioned(name, st, suites):
    """True when the spec gives run step `st` of job `name` the records-only condition: every run step of CONDITIONED_JOBS, and a run
    step of SUITE_CONDITIONED_JOBS whose name is in `suites`, the names of job `name`'s suite steps (suite_names)."""
    return name in CONDITIONED_JOBS or (name in SUITE_CONDITIONED_JOBS and st.get("name") in suites)


# The suites term a suite step ends in (decision scope-queue-steps; test_ci_scope.suites_term): `(suites == 'all' || contains(suites, ' P '))`,
# one contains per suite the step runs. The one home of its reading: the readers below take it off before they read the records-only skip.
SUITES_TERM = r"\(needs\.scope\.outputs\.suites == 'all'(?: \|\| contains\(needs\.scope\.outputs\.suites, '[^']*'\))*\)"


def drop_suites_term(expr):
    """`expr` without the suites term it ends in: `E && (suites term)` gives E. A term with nothing before it gives None, the no-if: default.
    Any other expression, or None, comes back as it is. The term is read only at the end, where the builder writes it."""
    if expr is None:
        return None
    m = re.fullmatch(rf"(.+?) && {SUITES_TERM}", expr)
    if m:
        return m.group(1)
    return None if re.fullmatch(SUITES_TERM, expr) else expr


def drop_condition(expr):
    """An `if:` expression without the records-only condition: `(E) && RECORDS_ONLY_CONDITION` gives E, and `success() && RECORDS_ONLY_CONDITION` gives None, the
    no-if: default. A record-free doc suite writes its suites term between the two, `(E) && (suites term) && RECORDS_ONLY_CONDITION`
    (doc_suite_scope), and gives `(E) && (suites term)`. A suites term after the records-only condition is taken off first
    (drop_suites_term). Any other expression, or None, comes back as it is."""
    expr = drop_suites_term(expr)
    listed = re.fullmatch(rf"(\(.+\) && {SUITES_TERM}) && {re.escape(RECORDS_ONLY_CONDITION)}", expr or "")
    if listed:
        return listed.group(1)
    if expr == f"success() && {RECORDS_ONLY_CONDITION}":
        return None
    m = re.fullmatch(rf"\((.+)\) && {re.escape(RECORDS_ONLY_CONDITION)}", expr or "")
    return m.group(1) if m else expr


# The keep-running guard on each step of the checks job after its checkout, setup and tools install: a failed step stops none after
# it. KeepRunningAfterFailure reads the guard on checks.yml. A pin reads the condition after it.
KEEP_RUNNING = "!cancelled()"


def keep_running_off(raw):
    """A step's raw `if:` (with its `${{ }}`) without the keep-running guard. `${{ !cancelled() && E }}` gives `${{ E }}`, and
    `${{ !cancelled() }}` gives None, the no-if: default. When E is one `||` condition in the parentheses the build wrapped it in,
    that pair comes off too: `${{ !cancelled() && (A || B) }}` gives `${{ A || B }}`. Nothing else comes off. A `||` after the guard
    with no parentheses is no keep-running condition, so raw comes back whole and the pin fails on it. A step without the guard
    comes back whole too: KeepRunningAfterFailure names that step."""
    e = unwrap(raw)
    if raw is None or not raw.lstrip().startswith("${{") or not e.startswith(KEEP_RUNNING):
        return raw
    rest = e[len(KEEP_RUNNING):]
    if rest == "":
        return None
    if not rest.startswith(" && "):
        return raw
    rest = rest[len(" && "):]
    if rest.startswith("(") and _pair_closes_at_end(rest) and top_level_or(rest[1:-1]):
        rest = rest[1:-1].strip()
    elif top_level_or(rest):
        return raw
    return "${{ %s }}" % rest


# The only if: a checks-job step may carry is the keep-running guard alone, which never skips the step on a normal run. Any other if: can
# skip it, and a skipped step then reads as passing. The CiWiring pins of the fixture suites read this one home.
KEEP_RUNNING_IF = "${{ %s }}" % KEEP_RUNNING


def only_keep_running_if(step):
    """True when a checks-job step has no if:, the keep-running condition alone, or the keep-running condition with a scope condition
    of scope flags and then the records-only skip (`!cancelled() && (E) && RECORDS`), or with the skip alone (a step that reads no
    scope flag). Any other if: fails the pin. A scope condition that reads a job, a status function or github.event is another if:."""
    if "if" not in step or step["if"] == KEEP_RUNNING_IF:
        return True
    off = keep_running_off(step["if"])
    if off == step["if"]:
        return False  # no keep-running condition at all
    expr = unwrap(off)
    if expr == RECORDS_ONLY_CONDITION:
        return True
    scope = drop_condition(expr)
    return scope != expr and "github." not in scope and not re.search(r"\b(?:success|failure|always|cancelled)\(\)|needs\.(?!scope\.outputs\.)", scope)


def step_if(st):
    """A step's `if:` expression with the records-only condition taken off, or None when the step has none. The pins read a step's
    own condition this way, and condition_problems pins the condition."""
    return drop_condition(unwrap(st.get("if")))


def job_if_without_records(raw):
    """A job-level `if:` (raw, with its `${{ }}`) with the records-only condition taken off, unwrapped. The condition alone gives None,
    the job has no if. `(E) && RECORDS_ONLY_CONDITION` gives E, which a shard reads as its draft guard. Any other if comes back as it
    is, so a wider one still fails the job-level rules. runs_with_condition pins the skip's value instead of taking it off."""
    e = drop_suites_term(unwrap(raw))  # a suite step's suites term is no part of the job's if:
    if e == RECORDS_ONLY_CONDITION:
        return None
    return drop_condition(e)


def delta_off(name, raw):
    """`raw` (a job-level `if:`, with its `${{ }}`) with job `name`'s delta clauses taken off (all_jobs_passed_rules.delta_clauses_off, the
    one home of the delta forms). Imported here, not at the top, because that module imports this one."""
    from all_jobs_passed_rules import delta_clauses_off
    return delta_clauses_off(name, raw)


def short_run_off(raw):
    """`raw` (a job-level `if:`, with its `${{ }}`) with the records-only short-run clause taken off (all_jobs_passed_rules.without_short_run,
    the one home of that clause). A heavy job carries the clause last, after the records-only skip, so a pin that reads the job's own
    condition reads it without the clause. Any other if comes back as it is. Imported here, not at the top, because that module imports
    this one."""
    from all_jobs_passed_rules import without_short_run
    return without_short_run(raw)


def condition_problem(name, st):
    """None when run step `st` of job `name` ends in the condition: `(E) && RECORDS_ONLY_CONDITION`, `success() && RECORDS_ONLY_CONDITION`
    (no if:), or RECORDS_ONLY_CONDITION alone (a step that reads no scope flag). checks' keep-running guard comes off first
    (keep_running_off), since a checks step carries it, and so does a step of checks-9, cut from checks. Else the problem, named."""
    raw = drop_suites_term(unwrap(keep_running_off(st.get("if")) if name in (CHECKS_JOB, "checks-9") else st.get("if")))  # a suite step's term is last
    if raw in (RECORDS_ONLY_CONDITION, f"success() && {RECORDS_ONLY_CONDITION}") or re.fullmatch(rf"\(.+\) && {re.escape(RECORDS_ONLY_CONDITION)}", raw or ""):
        return None
    return f"{name} / {st.get('name') or st.get('run')}: the if: does not end in the records-only condition: {raw!r}"


def condition_spec_problem(name, st, suites=()):
    """None when run step `st` of job `name` has the condition the spec gives it, else the problem, named. A step the spec does not
    condition carries no condition. A step it conditions has condition_problem's form. `suites` is suite_names of the job."""
    if not spec_conditioned(name, st, suites):
        if RECORDS_ONLY_CONDITION in (st.get("if") or ""):
            return f"{name} / {st.get('name') or st.get('run')}: the if: carries the records-only condition, which the spec does not give this step: {unwrap(st.get('if'))!r}"
        return None
    return condition_problem(name, st)


def condition_problems(text, jobs=SPEC_JOBS):
    """condition_spec_problem for each run step of each job in `jobs`. Also one problem for each named job the workflow lacks, for a
    job with no run step, and for a suite job with no run step that runs a suite, so a check never passes on nothing."""
    found = all_jobs(text)
    problems = []
    for name in jobs:
        if name not in found:
            problems.append(f"{name}: no such job in checks.yml")
            continue
        runs = [st for st in found[name]["steps"] if "run" in st]
        if not runs:
            problems.append(f"{name}: no run step, so the condition has nothing to check")
            continue
        suites = suite_names(text, name) if name in SUITE_CONDITIONED_JOBS else ()
        if name in SUITE_CONDITIONED_JOBS and not suites:
            problems.append(f"{name}: no run step runs a suite, so the condition has nothing to check")
        problems += [p for p in (condition_spec_problem(name, st, suites) for st in runs) if p]
    return problems


def paren_close(expr):
    """The index of the parenthesis that closes expr's first `(`, or None. A paren inside single quotes is text."""
    depth, quoted = 0, False
    for i, ch in enumerate(expr):
        if ch == "'":
            quoted = not quoted
        elif quoted:
            continue
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
    return None


def paren_prefix(expr):
    """X when expr reads `(X) && ...` with X closed by its own parenthesis, else None."""
    if not expr or expr[0] != "(":
        return None
    i = paren_close(expr)
    return expr[1:i] if i is not None and expr[i + 1:].startswith(" && ") else None


def paren_inner(expr):
    """X when expr is `(X)` and its first parenthesis closes at the end, else None."""
    if not expr or expr[0] != "(":
        return None
    i = paren_close(expr)
    return expr[1:i] if i == len(expr) - 1 else None


def top_level_or(expr):
    """True when expr has a `||` outside parentheses and outside single quotes. A quote that never closes makes the
    rest unreadable, so that counts as True too."""
    depth, quoted = 0, False
    for i, ch in enumerate(expr):
        if ch == "'":
            quoted = not quoted
        elif quoted:
            continue
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and expr.startswith("||", i):
            return True
    return quoted


ALWAYS_LEAD = "always() && "
# The one step that may carry always(): the cache save after a failed shard step, its uses pinned to a 40-hex sha (a trailing
# `# vN` comment allowed). Every other step takes the scope rules with no always() term.
CACHE_SAVE_PIN = re.compile(r"actions/cache/save@[0-9a-f]{40}(?:\s|$)")


def is_cache_save(st):
    """True when the step's uses: is the cache save action pinned to a 40-hex sha (CACHE_SAVE_PIN)."""
    return bool(CACHE_SAVE_PIN.match(st.get("uses") or ""))


def scope_condition_rest(expr, scope_condition, save=False):
    """What a step's `if` adds to the scope condition: "" for the bare scope condition, E for `(scope condition) && E`, None when the
    step lacks the scope condition or E has a `||` outside parentheses, since that lets the step run outside the scope condition.
    Only a cache save step (save, is_cache_save) may instead be `always() && (G)`, or `always() && G` when G has no top-level `||`;
    both return "always()", since the save runs after a failed shard step. Every other always() form is None: always() alone, always()
    beside another term, always() || G, and a top-level `||` past the form."""
    if scope_condition is None or expr is None:
        return None
    if expr == scope_condition:
        return ""
    if save and expr == ALWAYS_LEAD + f"({scope_condition})":
        return "always()"
    if save and expr == ALWAYS_LEAD + scope_condition and not top_level_or(scope_condition):
        return "always()"
    lead = f"({scope_condition}) && "
    rest = expr[len(lead):] if expr.startswith(lead) else ""
    if not rest or top_level_or(rest):
        return None
    return rest


def scope_candidate(expr, save=False):
    """The scope condition one step's `if` names: X from `always() && X` (X bare or in parentheses) on a cache save step, X from
    `(X) && E`, else the whole if. Any other step reads only the `(X) && E` prefix, as before always() was taken."""
    if save and expr.startswith(ALWAYS_LEAD):
        rest = expr[len(ALWAYS_LEAD):]
        return paren_inner(rest) or rest
    return paren_prefix(expr) or expr


def read_scope_condition(job):
    """G, the scope condition a scoped job's steps carry. Each step with an `if` gives a candidate (scope_candidate). None when no
    step carries an `if`, or when the candidates differ."""
    cands = {scope_candidate(step_if(st), is_cache_save(st)) for st in job["steps"] if step_if(st) is not None}
    return cands.pop() if len(cands) == 1 else None


def step_rest(st, scope_condition):
    """A step's own condition E: what the scope condition leaves of the step's if. "" for the bare scope condition, None when
    the step lacks the scope condition. Every scoped step carries it, a shard's included (R62). Only a cache save takes always()."""
    return scope_condition_rest(step_if(st), scope_condition, is_cache_save(st))


LINUX_RULE_EVENTS = ("push", "schedule", "workflow_dispatch", "pull_request")


def is_linux(job):
    """A Linux job: its runs-on starts with ubuntu, as scope_problems reads the scope job's own runner."""
    return (job.get("os") or "").startswith("ubuntu")


def linux_flag_problems(name, scope_condition):
    """A Linux job's scope condition is true exactly when the flags say so: with every flag false it skips, with every flag true it
    runs, on every event (PUSH_RULING)."""
    problems = []
    for ev in LINUX_RULE_EVENTS:
        for flag_value in ("false", "true"):
            got = eval_if(scope_condition, ev, flag_value)
            if got != (flag_value == "true"):
                verb = "runs" if got else "skips"
                problems.append(f"{name}: scope condition {verb} on {ev} with every flag {flag_value}: {scope_condition} ({PUSH_RULING})")
    return problems


def scope_condition_property_problems(name, scope_condition, job, flag=None):
    """G keeps the scope condition's rules: it reads the job's own scope flag, and it is one disjunction (a `&&` in it, outside
    QUEUE_EVENT_CLAUSE, means a step's E was not parenthesised, so E runs inside the scope condition). A Linux job's condition follows
    the flags exactly (linux_flag_problems). Any other job's condition is true on push, schedule and dispatch with every flag false,
    true on pull_request with every flag true, and false on pull_request with every flag false."""
    own = flag or name.replace("-", "_")
    problems = []
    if f"needs.scope.outputs.{own}" not in scope_condition:
        problems.append(f"{name}: scope condition does not read needs.scope.outputs.{own}: {scope_condition}")
    if "&&" in scope_condition.replace(QUEUE_EVENT_CLAUSE, ""):
        problems.append(f"{name}: scope condition has &&, so a step's condition is not parenthesised: {scope_condition}")
    try:
        if is_linux(job):
            problems += linux_flag_problems(name, scope_condition)
        else:
            for ev in ("push", "schedule", "workflow_dispatch"):
                if not eval_if(scope_condition, ev, "false"):
                    problems.append(f"{name}: scope condition skips on {ev}: {scope_condition}")
            if not eval_if(scope_condition, "pull_request", "true"):
                problems.append(f"{name}: scope condition skips on pull_request with every flag true: {scope_condition}")
            if eval_if(scope_condition, "pull_request", "false"):
                problems.append(f"{name}: scope condition runs on pull_request with every flag false: {scope_condition}")
    except Exception as ex:
        problems.append(f"{name}: scope condition is not in the allowed form ({ex!r}): {scope_condition}")
    return problems


def scope_condition_step_problems(name, job, scope_condition):
    """Every step of a scoped job carries the scope condition: bare, or as `(scope condition) && E`."""
    return [f"{name}: step {st.get('name') or st.get('uses') or st.get('run')} lacks the scope condition: {step_if(st)}"
            for st in job["steps"] if step_rest(st, scope_condition) is None]


def draft_guard_only(expr):
    """True when a job-level `if:` holds only the draft guard (ci-hygiene steps 11 and 19): it skips a draft PR, runs on a
    ready PR and on push, and reads no scope flag, so its answer does not change with the flags. Any other expression is False.
    It also reads no other job's output: the answer must match for every skip value (SKIP_VALUES)."""
    e = unwrap(expr)
    if not e:
        return False
    try:
        return all(eval_if(e, event, flag, draft=draft, nightly_skip=nightly_skip) == want for nightly_skip in SKIP_VALUES for event, flag, draft, want in (
            ("pull_request", "false", True, False),
            ("pull_request", "false", False, True),
            ("pull_request", "true", False, True),
            ("push", "false", False, True),
            ("push", "true", False, True)))
    except Exception:
        return False


# The full Windows suite's steps carry the draft guard, bare (checkout and setup) or as `(draft guard) && E`. The guard suite's E reads
# code and windows_guard. The merge and rest suites' E reads code (merge) and their own flag (SUITE_FLAG): a ready pull_request runs
# them only with that flag set.
DRAFT_GUARD = "github.event_name != 'pull_request' || !github.event.pull_request.draft"
# Each merge and rest job's scope output, read by its suite steps as the gated Windows jobs read theirs (checks-windows reads
# checks_windows). A rest job's output is its row of WINDOWS_REST_FLAGS.
SUITE_FLAG = {**{name: "checks_windows_merge" for name in WINDOWS_MERGE_JOBS + WINDOWS_MERGE_PARTS}, **WINDOWS_REST_FLAGS}
SWEEP_STEP_CMDS = ("python3 janitor/mutate_sweep.py", "python janitor/mutate_sweep.py")
# checks-macos keeps its sweep-union checkout and setup (sweep_job_problems reads them), so it stays a sweep job after its sweep steps left.
SWEEP_JOBS = ("checks-macos", "checks-macos-sweep", *WINDOWS_SWEEP_SHARDS, *WINDOWS_SWEEP_MUTATION_JOBS)


def starts_on_merge_group(job):
    """True when a merge queue run starts the job: its job-level if holds on a merge_group run for some value of the scope flags."""
    return not job["if"] or any(eval_if(job["if"], "merge_group", flag) for flag in ("true", "false"))


def sweep_union(own, queue=False):
    """The condition a sweep job's checkout and setup carry: its own flag, the sweep flag, or an event other than pull_request (R62).
    A job that a merge queue run starts (queue) reads QUEUE_EVENT_CLAUSE for that event, so the run follows its flags."""
    event = QUEUE_EVENT_CLAUSE if queue else "github.event_name != 'pull_request'"
    return f"needs.scope.outputs.{own} == 'true' || needs.scope.outputs.sweep == 'true' || {event}"


def full_suite_problems(name, job):
    """R62 for a full-suite job (full_suite_job). Every step carries the draft guard, bare or as `(draft guard) && E`. A suite
    step keeps !cancelled(), and its E reads code (the push condition on the steps that have one), the guard family's windows_guard,
    and the merge and rest job's own flag (SUITE_FLAG), and no other scope flag."""
    problems = []
    for st in job["steps"]:
        expr = step_if(st)
        label = st.get("name") or st.get("uses") or st.get("run")
        rest = scope_condition_rest(expr, DRAFT_GUARD)
        if rest is None:
            problems.append(f"{name}: step {label} lacks the draft guard: {expr}")
            continue
        if st.get("uses"):
            continue  # checkout and setup carry the draft guard alone
        if "!cancelled()" not in rest:
            problems.append(f"{name}: step {label} lacks !cancelled(): {expr}")
        flags = set(re.findall(r"needs\.scope\.outputs\.(\w+)", rest))
        if name in (GUARD_JOB, "checks-windows-merge", *WINDOWS_MERGE_PARTS) and "code" not in flags:
            problems.append(f"{name}: step {label} does not read code, so a push runs the suite with no code change: {expr}")
        # The guard family (the base and its shards) also reads windows_guard, the guard-inputs gate. Merge and rest read their own flag.
        if (shard_base(name) or name) == GUARD_JOB:
            want = {"code", "windows_guard"}
        else:
            want = {"code", rest_flag(name, key(st))} if name in SUITE_FLAG else {"code"}
        if flags - want:
            problems.append(f"{name}: step {label} reads scope flags {sorted(flags - want)}, want only {sorted(want)}: {expr}")
    return problems


def sweep_job_problems(name, job, flag=None):
    """R62 for a job with the janitor sweep mutation step. Its suite steps carry one scope condition G, which reads the job's own
    flag and keeps the property rules. The mutation step carries only `!cancelled() && sweep` (pinned by IF_PIN and MACOS_SUITES).
    Checkout and setup carry the sweep union, so a PR that sets only the sweep flag still checks out."""
    own = flag or name.replace("-", "_")
    problems = []
    suite = [st for st in job["steps"] if not st.get("uses") and key(st) not in SWEEP_STEP_CMDS]
    setup = [st for st in job["steps"] if st.get("uses")]
    conds = {scope_candidate(e) for e in map(step_if, suite) if e is not None}
    if suite:  # a job that holds only the mutation step (one step per job) has no suite step to carry the condition
        if len(conds) != 1:
            return problems + [f"{name}: its suite steps carry no one scope condition (none carries one, or they disagree)"]
        scope_condition = conds.pop()
        problems += scope_condition_property_problems(name, scope_condition, job, flag)
        for st in suite:
            if scope_condition_rest(step_if(st), scope_condition) is None:
                problems.append(f"{name}: step {st.get('name') or st.get('run')} lacks the scope condition: {step_if(st)}")
    want = sweep_union(own, starts_on_merge_group(job))
    for st in setup:
        if step_if(st) != want:
            problems.append(f"{name}: {st.get('uses')} carries {step_if(st)!r}, want {want!r}")
    for st in job["steps"]:
        if key(st) in SWEEP_STEP_CMDS and "needs.scope.outputs.sweep == 'true'" not in (step_if(st) or ""):
            problems.append(f"{name}: the sweep mutation step does not read the sweep flag: {step_if(st)}")
    return problems


def job_check_problems(name, job, flag=None):
    """`needs: scope`. A shard past the first has the daily-only job-level if (shard_daily_ok, SHARD_JOB_IF) and nothing else. The lint
    jobs (LINT_JOBS) have no scope condition. A lint or scoped job's job-level if, if any, is the draft guard (draft_guard_only).
    The records-only condition may stand alone as a job-level if, or follow a shard's daily-only if as `(SHARD_JOB_IF) && RECORDS`;
    job_if_without_records takes it off before these rules read the rest. A shard's if with it bare, or unparenthesised, fails.
    A scoped job's scope condition G is the one its steps carry (read_scope_condition), every step carries G
    (scope_condition_step_problems), and G keeps the scope condition rules (scope_condition_property_problems). `flag` names
    the scope output for a job whose flag is not its own name (FLAG_OF)."""
    problems = []
    if not re.fullmatch(r"\[?\s*scope\s*\]?", job["needs"] or ""):
        problems.append(f"{name}: needs is {job['needs']}, want scope")
    expr = job["if"]
    rest = job_if_without_records(delta_off(name, short_run_off(expr)))  # the short-run clause, then the delta clauses come off first
    if shard_base(name) and name not in QUEUE_SHARDS:  # a queue shard reads as a base job
        return problems + ([] if shard_daily_ok(name, rest) else [f"{name}: shard job if is {expr}, want {SHARD_JOB_IF}"])
    if name in LINT_JOBS:  # they run on every PR: no scope condition, and a job-level if only when it is the draft guard
        return problems + ([] if rest is None or draft_guard_only(rest) else [f"{name}: job-level if: {expr}"])
    # A macOS job's job-level if is daily only (macos_daily_ok): no push, no pull_request, a schedule and a dispatch. The push guard
    # alone is no daily form, so a macOS job is not exempt as a push-off job.
    # A Windows or mutation job's job-level if is the push guard (push_off_job_if, owner page item 880), with the draft guard on a shard.
    # The records-only condition may join it: rest has that condition taken off.
    if rest is not None and not draft_guard_only(rest) and not (name in MACOS_JOBS and macos_daily_ok(name, rest)) \
            and not (name in PUSH_OFF_JOBS and name not in MACOS_JOBS and push_off_job_if(name, rest)):
        why = ("is not daily only (a schedule and a dispatch)" if name in MACOS_JOBS
               else "keeps a job-level if, its scope condition belongs in its steps")
        return problems + [f"{name}: job-level if {why}: {expr}"]
    if full_suite_job(name):
        return problems + full_suite_problems(name, job)
    if name in SWEEP_JOBS:
        return problems + sweep_job_problems(name, job, flag)
    if name == SHOOT_JOB:  # two scope conditions, one per kind of step, so no one condition to read
        return problems + shoot_condition_problems(job)
    scope_condition = read_scope_condition(job)
    if scope_condition is None:
        return problems + [f"{name}: its steps carry no one scope condition (none carries one, or they disagree)"]
    return problems + scope_condition_property_problems(name, scope_condition, job, flag) + scope_condition_step_problems(name, job, scope_condition)


def scope_needs_of(text):
    """The job names scope needs: its block list under `needs:`, else its inline value. Empty when it needs none or has no scope."""
    m_block = re.search(r"^  scope:\s*$(.*?)(?=^  [\w-]+:\s*$|\Z)", text, re.M | re.S)
    if not m_block:
        return set()
    m = re.search(r"^    needs:[ \t]*\n((?:      - [\w-]+[ \t]*\n)+)", m_block.group(1), re.M)
    if m:
        return set(re.findall(r"^\s+-\s+([\w-]+)\s*$", m.group(1), re.M))
    return set(re.findall(r"[\w-]+", (all_jobs(text).get("scope") or {}).get("needs") or ""))


def scope_problems(text):
    """A `scope` job on ubuntu with every flag as a job output; every other job passes job_check_problems
    (the lint jobs in LINT_JOBS need scope but run always). The lint family (LINT_FAMILY) has its own needs and if rules
    (test_scope_job_checks_every_other_job reads them with checks_if_problems), and the Debt retire job its needs
    (checks_needs_problems, DebtRetireJob), so each is skipped here. The queue-deferred marker has its own if and needs
    (QueueDeferredJob in test_all_jobs_passed.py), so it is skipped here too."""
    from all_jobs_passed_rules import QUEUE_DEFERRED_JOB  # lazy: that module imports this one (the one home of the marker job's name)
    jobs = all_jobs(text)
    problems = []
    sc = jobs.get("scope")
    if not sc:
        return ["no scope job"]
    if not (sc["os"] or "").startswith("ubuntu"):
        problems.append(f"scope runs on {sc['os']}, want ubuntu")
    got_needs = scope_needs_of(text)
    if got_needs != SCOPE_NEEDS:
        problems.append(f"scope has needs {sorted(got_needs)}, want {sorted(SCOPE_NEEDS)}")
    block = re.search(r"^  scope:\s*$(.*?)(?=^  [\w-]+:\s*$|\Z)", text, re.M | re.S).group(1)
    for f in FLAGS:
        if not re.search(rf"^      {f}:\s*\S", block, re.M):
            problems.append(f"scope job has no output {f}")
    for name, job in jobs.items():
        # ci-done is the fan-in that comments when a run ends red: it needs every job, not scope
        # alone (actions/ci-done-comment/test_comment.py checks its needs and if). The two skip jobs have their own checks.
        if name not in ("scope", "ci-done", ALL_JOBS_PASSED_JOB, NIGHTLY_SKIP_JOB, PUSH_SKIP_JOB, QUEUE_DEFERRED_JOB, CHECKS_JOB,
                        CHECKS_DEBT_JOB, *LINT_FAMILY):
            problems += job_check_problems(name, job, FLAG_OF.get(name))
    return problems


def hardening_problems(text):
    """A carrying job has `needs: scope`, its scope condition in its steps (job_check_problems) and setup-python; a REQUIRED step
    keeps `!cancelled()`, its pinned shell and its pinned condition (the part after the scope condition)."""
    problems = []
    # One merge slice: one mention, the env of the checks-windows-merge slice step (ruling, owner, 21:19 CST Nov 24 2026). A job,
    # workflow or $GITHUB_ENV copy would slice a run.
    n = text.count("MERGE_TESTS")
    merge_homes = sorted(name for name, j in all_jobs(text).items() for st in j["steps"] if "MERGE_TESTS" in (st.get("env") or {}))
    if n != 1 or merge_homes != ["checks-windows-merge"]:
        problems.append(f"MERGE_TESTS appears {n} times in checks.yml, in {merge_homes}, want 1 in checks-windows-merge (the slice's env)")
    # A shard value outside a full step's own env (job, workflow or $GITHUB_ENV) would cut that suite's cases in every run.
    # The Debt retire step is a home for the whole suite alone (WHOLE_SUITE_SHARD), which cuts no case.
    # The Linux shard steps (each LINUX_SHARDED command) and the Windows sharded family steps are homes too: each sets its own MERGE_SHARD in its env.
    for var in (*SHARD_VAR.values(), *(v for v, _ in PLACED_SHARDS.values()), NEVER_RAISE_SHARD_VAR):
        homes = sum(1 for j in all_jobs(text).values() for st in j["steps"]
                    if isinstance(st.get("env"), dict) and var in st["env"]
                    and (key(st) in REQUIRED or st.get("run") == MACOS_GUARD or key(st) in LINUX_SHARDED or key(st) in WINDOWS_SHARDED_CMDS or key(st) in PLACED_SHARDS
                         or (var, st["env"][var]) == WHOLE_SUITE_SHARD and st.get("name") == DEBT_STEP_NAME))
        # The whole name only: REPORT_GUARD_SHARD holds GUARD_SHARD. A comment that names the var is no home.
        mentions = sum(len(re.findall(rf"(?<!\w){var}(?!\w)", strip_comment(line))) for line in text.splitlines())
        if mentions != homes:
            problems.append(f"{var} appears {mentions} times in checks.yml, want {homes} (once per shard step's env)")
    for name, job in windows_jobs(text).items():
        steps = job["steps"]
        if not any(key(st) in REQUIRED for st in steps):
            continue
        problems += job_check_problems(name, job, FLAG_OF.get(name))
        if not any(st.get("uses", "").startswith("actions/setup-python@") for st in steps):
            problems.append(f"{name}: no setup-python")
        scope = read_scope_condition(job)
        for st in steps:
            cmd = key(st)
            if cmd == SLICE and not slice_on_pull_request(step_rest(st, scope), queue=True):
                problems.append(f"{name}: the merge slice does not run on a ready pull_request and a queue run alone: {step_if(st)}")
            if cmd not in REQUIRED:
                continue
            if "!cancelled()" not in (step_if(st) or ""):
                problems.append(f"{name}: {cmd!r} if lacks !cancelled(): {step_if(st)}")
            own_if = step_if(st) if cmd in SWEEP_STEP_CMDS else step_rest(st, scope)  # the sweep step has no scope condition
            # A base job's full step has its own pin (BASE_IF_PIN); a shard's, and the sweep step's, pin is IF_PIN.
            pins = BASE_IF_PIN if (shard_base(name) is None or name in QUEUE_SHARDS) and cmd in BASE_IF_PIN else IF_PIN
            if cmd in pins and own_if != unwrap(pins[cmd]):
                problems.append(f"{name}: {cmd!r} condition is not the pinned text: {step_if(st)}")
            if shell_name(st.get("shell")) != SHELL.get(cmd):  # the shell a hang-shell line wraps, not the line
                problems.append(f"{name}: {cmd!r} shell is {shell_name(st.get('shell'))}, want {SHELL.get(cmd)}")
    return problems


def guard_problems(text):
    """Cut F. The guard suite has its own windows-latest job, GUARD_JOB. Its full step runs on schedule, dispatch and on push when code
    changed; a ready pull_request runs its one slice step instead (ruling, owner, 21:19 CST Nov 24 2026). No other Windows job runs
    the guard suite."""
    jobs = windows_jobs(text)
    if GUARD_JOB not in jobs:
        return [f"no windows-latest job named {GUARD_JOB}"]
    problems = []
    for name, job in jobs.items():
        if name not in (GUARD_JOB, ) and shard_base(name) != GUARD_JOB and any(
                key(st) in (GUARD_CMD, GUARD_SLICE) for st in job["steps"]):
            problems.append(f"{name} runs the guard suite; it belongs to {GUARD_JOB} and its shard jobs alone")
        if shard_base(name) and any(key(st) in (SLICE, GUARD_SLICE) for st in job["steps"]):
            problems.append(f"{name} runs a slice; the slice belongs to the base job, the required check")
    job = jobs[GUARD_JOB]
    problems += job_check_problems(GUARD_JOB, job, FLAG_OF[GUARD_JOB])
    scope = read_scope_condition(job)
    steps = {}
    for st in job["steps"]:
        steps.setdefault(key(st), st)
    if GUARD_CMD not in steps:
        problems.append(f"{GUARD_JOB} has no step {GUARD_CMD!r}")
    if GUARD_CMD in steps and step_rest(steps[GUARD_CMD], scope) != unwrap(BASE_IF_PIN[GUARD_CMD]):
        problems.append(f"{GUARD_JOB}: full guard condition is not the pinned text: {step_if(steps[GUARD_CMD])}")
    # Ruling (owner, 21:19 CST Nov 24 2026): the base job's one slice step runs the Windows-marked guard cases on a ready pull_request.
    slices = [st for st in job["steps"] if key(st) == GUARD_SLICE]
    if len(slices) != 1:
        problems.append(f"{GUARD_JOB} runs {GUARD_SLICE!r} {len(slices)} times, want 1: a ready pull_request runs its Windows-marked cases there")
    elif not slice_on_pull_request(step_rest(slices[0], scope)):
        problems.append(f"{GUARD_JOB}: the slice step does not run on a ready pull_request alone: {step_if(slices[0])}")
    # One mention per slice step's env, and no other: the Windows slice (GUARD_JOB) and the macOS slice (R61, MACOS_SLICE_JOB).
    g = text.count("GUARD_TESTS")
    homes = sorted(n for n, j in all_jobs(text).items() for st in j["steps"] if "GUARD_TESTS" in (st.get("env") or {}))
    if g != len(homes) or any(h not in (GUARD_JOB, MACOS_SLICE_JOB) for h in homes):
        problems.append(f"GUARD_TESTS appears {g} times in checks.yml, in {homes}: want one slice step's env per slice, "
                        f"in {GUARD_JOB} or {MACOS_SLICE_JOB}")
    # The opt-in fixtureless family is the one family a job may set, and only in a step that runs the guard runner with that value.
    # A family in any other step would make CI run one family and call it green. Every mention must sit in such a step's env.
    f = text.count("GUARD_FAMILY")
    homes = [(n, st) for n, j in all_jobs(text).items() for st in j["steps"] if "GUARD_FAMILY" in (st.get("env") or {})]
    if f != len(homes):
        problems.append(f"GUARD_FAMILY appears {f} times in checks.yml, in {len(homes)} step envs: want each mention in a step's env")
    for n, st in homes:
        value = yaml_scalar(str(st["env"]["GUARD_FAMILY"]))
        if value != "fixtureless" or st.get("run") != "python3 hooks/test_guard.py":
            problems.append(f"{n}: GUARD_FAMILY={value} with run {st.get('run')}, want fixtureless with python3 hooks/test_guard.py")
    # The family's shards are FIXTURELESS_SHARDS: a shard missing, repeated or in another job leaves members unrun or runs them twice.
    shards = sorted((n, yaml_scalar(str(st["env"].get(FIXTURELESS_SHARD_VAR, "")))) for n, st in homes)
    if homes and shards != sorted(FIXTURELESS_SHARDS.items()):
        problems.append(f"GUARD_FAMILY is set in {shards} (job, {FIXTURELESS_SHARD_VAR}), want {sorted(FIXTURELESS_SHARDS.items())}")
    mentions = sum(len(re.findall(rf"(?<!\w){FIXTURELESS_SHARD_VAR}(?!\w)", strip_comment(line))) for line in text.splitlines())
    in_family = sum(FIXTURELESS_SHARD_VAR in st["env"] for _, st in homes)
    if mentions != in_family:
        problems.append(f"{FIXTURELESS_SHARD_VAR} appears {mentions} times in checks.yml, want {in_family} (once per family step's env)")
    return problems


def mutate_problems(text):
    """Cut F. The guard mutation test runs in the MUTATE_JOBS shards on Linux, one shard each (MUTATE_SHARD=i/3), and in no other job."""
    jobs = all_jobs(text)
    homes = [n for n, j in jobs.items() for st in j["steps"] if st.get("run") == MUTATE_CMD]
    problems = []
    if sorted(homes) != sorted(MUTATE_JOBS):
        problems.append(f"{MUTATE_CMD!r} runs in {homes}, want exactly {MUTATE_JOBS!r}")
    for index, name in enumerate(MUTATE_JOBS, start=1):
        if name not in jobs:
            continue
        if not (jobs[name]["os"] or "").startswith("ubuntu"):
            problems.append(f"{name} runs on {jobs[name]['os']}, want ubuntu-latest")
        shards = [yaml_scalar(str((st.get("env") or {}).get("MUTATE_SHARD", ""))) for st in jobs[name]["steps"] if st.get("run") == MUTATE_CMD]
        if shards != [f"{index}/{len(MUTATE_JOBS)}"]:
            problems.append(f"{name}: the mutate step sets MUTATE_SHARD {shards}, want ['{index}/{len(MUTATE_JOBS)}']")
    return problems


def shoot_condition_problems(job):
    """SHOOT_JOB holds suites on two flags. A setup step (`uses:`) carries SHOOT_SETUP_SCOPE, so either flag gets its setup. A suite
    step carries its one flag alone: the fixtureless family's on LINUX_GUARD_IF, any other on EXPORT_IF."""
    problems = []
    for st in job["steps"]:
        if st.get("uses"):
            want = SHOOT_SETUP_SCOPE
        else:
            want = LINUX_GUARD_IF if FAMILY_VAR in (st.get("env") or {}) else EXPORT_IF
        if step_if(st) != want:
            problems.append(f"{SHOOT_JOB}: step {st.get('name') or st.get('uses') or st.get('run')} has if {step_if(st)}, want {want}")
    return problems


def shoot_problems(text):
    """The shoot suite runs in SHOOT_JOB on Linux and in no other job. Each step of that job carries its pinned condition
    (shoot_condition_problems), so no step can skip a suite, or its setup, and read green. No other
    job installs a browser. A red SHOOT_JOB blocks a merge through all-jobs-passed's needs (test_all_jobs_passed.py)."""
    jobs = all_jobs(text)
    homes = [n for n, j in jobs.items() for st in j["steps"] if st.get("run") == SHOOT_CMD]
    problems = []
    if homes != [SHOOT_JOB]:
        problems.append(f"{SHOOT_CMD!r} runs in {homes}, want exactly [{SHOOT_JOB!r}]")
    job = jobs.get(SHOOT_JOB)
    if job:
        if not (job["os"] or "").startswith("ubuntu"):
            problems.append(f"{SHOOT_JOB} runs on {job['os']}, want ubuntu-latest")
        problems += shoot_condition_problems(job)
    # The raw job text, so an install inside a `run: |` block counts too.
    installs = [n for n in jobs if n != SHOOT_JOB and "playwright install" in (job_block(text, n) or "")]
    if installs:
        problems.append(f"a browser install runs outside {SHOOT_JOB}: {installs}")
    return problems


def export_suite_problems(text):
    """The export suite runs in SHOOT_JOB and in no other job, as EXPORT_CMD, with its `if:` and `shell:` pinned (EXPORT_IF, bash)
    and no env. Its picture cases need the Playwright that only SHOOT_JOB installs, so a copy elsewhere would fail there."""
    named = [n for n in all_jobs(text) for st in step_blocks(job_block(text, n))
             if any("test_export_page.py" in ln for ln in run_lines(st))]
    if named != [SHOOT_JOB]:
        return [f"the export suite runs in {named}, want exactly [{SHOOT_JOB!r}]"]
    homes = split_homes(text, [SHOOT_JOB], EXPORT_CMD)
    if len(homes) != 1:
        return [f"{SHOOT_JOB}: no step runs {EXPORT_CMD!r}, so the export suite's run line is not the pinned one"]
    return pin_problems(SHOOT_JOB, homes[0][1], EXPORT_CMD, EXPORT_IF, "bash")


def waiting_page_problems(text):
    """The page suite runs in PAGE_SUITE_JOBS on Linux and in no other job: the first runs PAGE_SUITE_CMD, each other one
    PAGE_SHARD_CMD, and their PAGE_SHARD values together take each case once. The roadmap suite runs in SHOOT_JOB alone. Every step of a
    page suite job carries the scope condition alone (step_rest), so no step can add a condition that skips it and read green. The
    condition's form is scope_problems'. Named failure: a suite in the wrong job, in two, or in none; a shard value that drops or repeats
    a case; a step that adds to or lacks the scope condition."""
    jobs = all_jobs(text)
    problems, values = [], []
    for cmd, want in ((PAGE_SUITE_CMD, [PAGE_SUITE_JOB]), (PAGE_SHARD_CMD, list(PAGE_SUITE_JOBS[1:])), (ROADMAP_CMD, [SHOOT_JOB])):
        homes = split_homes(text, list(jobs), cmd)
        if [job for job, _ in homes] != want:
            problems.append(f"{cmd!r} runs in {[job for job, _ in homes]}, want exactly {want}")
        if cmd != ROADMAP_CMD:
            values += [step_env(st).get(PAGE_SHARD_VAR, "") for _, st in homes]
    if not values_partition(values):
        problems.append(f"{PAGE_SHARD_VAR} values are {values}, want each case in exactly one: a case would run twice or never")
    for name in (name for name in PAGE_SUITE_JOBS if name in jobs):
        job = jobs[name]
        if not (job["os"] or "").startswith("ubuntu"):
            problems.append(f"{name} runs on {job['os']}, want ubuntu-latest")
        scope_condition = read_scope_condition(job)
        if scope_condition is None:
            problems.append(f"{name}: its steps carry no one scope condition (none carries one, or they disagree)")
        else:
            problems += [f"{name}: step {st.get('name') or st.get('uses') or st.get('run')} does not carry the scope "
                         f"condition alone: {step_if(st)}" for st in job["steps"] if step_rest(st, scope_condition) != ""]
    return problems


def run_lines(st):
    """A step's run commands: one per non-blank line of its run text, so a block scalar gives each of its lines."""
    return [ln.strip() for ln in (run_body(st) or "").split("\n") if ln.strip()]


# The hang stop wraps a step's command in bin/verdict (decision hang-stop). A step that runs its command through it still runs it.
# Its seconds and its full-log switch are the two env keys a wrapped step adds; HangStopWrap (lint/test_checks_step_scope.py) pins their
# values, so no pin here reads them.
VERDICT_RUN = "bin/verdict "
VERDICT_HANG_VAR = "VERDICT_HANG_SECONDS"
VERDICT_FULL_LOG_VAR = "VERDICT_FULL_LOG"
WRAP_ENV_VARS = (VERDICT_HANG_VAR, VERDICT_FULL_LOG_VAR)  # the env keys a wrapped step adds, and no other


def split_homes(text, jobs, cmd):
    """(job, step) for each step of the named jobs that runs `cmd` on one of its lines, bare or through VERDICT_RUN."""
    return [(job, st) for job in jobs for st in step_blocks(job_block(text, job))
            if cmd in run_lines(st) or VERDICT_RUN + cmd in run_lines(st)]


def pin_problems(name, st, cmd, want_if, want_shell, want_env=None, keep_running=False):
    """A suite's step keeps the `if:` and `shell:` pinned for it, and its env: none, or the shard value (want_env). With keep_running,
    the step is a checks-job step: its keep-running guard comes off before the pin reads it (keep_running_off)."""
    raw_if = keep_running_off(step_key(st, "if")) if keep_running else step_key(st, "if")
    got_if, got_env = job_if_without_records(raw_if), step_env(st)  # the records-only skip comes off, bare or after the scope condition
    if VERDICT_RUN + cmd in run_lines(st):
        got_env = {k: v for k, v in got_env.items() if k not in WRAP_ENV_VARS}  # the wrap's two added keys; every other key stays pinned
    problems = []
    if got_if != want_if:
        problems.append(f"{name}: {cmd!r} if is {got_if!r}, want {want_if!r}")
    if step_key(st, "shell") != want_shell:
        problems.append(f"{name}: {cmd!r} shell is {step_key(st, 'shell')!r}, want {want_shell!r}")
    if got_env != (want_env or {}):
        problems.append(f"{name}: {cmd!r} env is {got_env}, want {want_env or {}}")
    return problems


def job_env_problems(text, jobs):
    """A job-level env reaches every step of its job, so it would override each suite's env."""
    return [f"{j}: job-level env, every step of the job takes it" for j in jobs
            if re.search(r"^    env:", job_block(text, j) or "", re.M)]


INSTALL_CMD = "sh hooks/test_install_src.sh"
INSTALL_SHARD_VAR = "INSTALL_SRC_SHARD"
# The log the suite's Case verdicts step reads. An install shard step may name it beside its shard value; the value is read from the step.
INSTALL_LOG_VAR = "VERDICT_LOG"
# A suite whose shards are steps of one job, not jobs: (command, shard variable, shard count, job). Each shard is one step of that job,
# with the suite's own `if:` and env: its variable's i/n value and nothing else.
SILENT_UNDO_CMD = "python3 lint/test_check_silent_undo.py"
SILENT_UNDO_SHARD_VAR = "SILENT_UNDO_SHARD"
COMPLIANCE_CMD = "python3 lint/test_compliance_probes.py"
COMPLIANCE_SHARD_VAR = "COMPLIANCE_SHARD"
IN_JOB_SHARDS = ((SILENT_UNDO_CMD, SILENT_UNDO_SHARD_VAR, 4, "checks"), (COMPLIANCE_CMD, COMPLIANCE_SHARD_VAR, 4, "checks-14"))


def in_job_shard_problems(text, cmd, var, n, job):
    """`cmd` runs as n steps of `job`, one per shard i/n of `var`, each with the scope `if:` and no env but `var`. Named failures: a step
    outside `job`, a shard count other than n, and a value set other than i/n for i in 1..n (a shard missing or repeated)."""
    homes = split_homes(text, list(all_jobs(text)), cmd)
    elsewhere = sorted({name for name, _ in homes if name != job})
    if elsewhere:
        return [f"{cmd!r} runs in {elsewhere}, want its shards only in {job!r}"]
    if len(homes) != n:
        return [f"{cmd!r} runs {len(homes)} steps in {job!r}, want {n} shards"]
    values = [step_env(st).get(var) for _, st in homes]
    want = [f"{i}/{n}" for i in range(1, n + 1)]
    if sorted(values, key=str) != sorted(want, key=str):
        return [f"{cmd!r} {var} values are {values}, want each of {want} once"]
    problems = []
    for name, st in homes:
        problems += pin_problems(name, st, cmd, doc_suite_scope(SCOPE_DOC_ANY, cmd.split()[-1]), None, {var: step_env(st)[var]}, keep_running=True)
    return problems


def install_shard_env(st, value):
    """The env an install shard step wants: its INSTALL_SRC_SHARD value, and VERDICT_LOG when the step names it. The log's value is read
    from the step, so no copy of the path is kept here. Every other key stays unwanted: pin_problems reports it."""
    return {INSTALL_SHARD_VAR: value, **{k: v for k, v in step_env(st).items() if k == INSTALL_LOG_VAR}}


def install_shard_problems(text):
    """The install.sh checkout-detection suite runs once in each INSTALL_JOBS shard, each step with its INSTALL_SRC_SHARD=i/n value and
    the Linux code `if:`. Named failure: a case that runs in two shards, or in none, because a shard value is missing or repeated.
    Each IN_JOB_SHARDS suite runs its shards as steps of one job (in_job_shard_problems)."""
    problems = []
    homes = split_homes(text, INSTALL_JOBS, INSTALL_CMD)
    names = sorted(job for job, _ in homes)
    if names != sorted(INSTALL_JOBS):
        problems.append(f"{INSTALL_CMD!r} runs in {names}, want one shard in each of {sorted(INSTALL_JOBS)}")
    else:
        for job, st in homes:
            value = f"{INSTALL_JOBS.index(job) + 1}/{len(INSTALL_JOBS)}"
            problems += pin_problems(job, st, INSTALL_CMD, LINUX_CODE, None, install_shard_env(st, value), keep_running=True)
    for cmd, var, n, job in IN_JOB_SHARDS:
        problems += in_job_shard_problems(text, cmd, var, n, job)
    return problems


def linux_split_problems(text):
    """Each LINUX_SUITES command runs in exactly one LINUX_SPLIT job, with the `if:` and `shell:` pinned for it. The install suite
    and the IN_JOB_SHARDS suites are no LINUX_SUITES rows: their shards are install_shard_problems'."""
    problems = job_env_problems(text, LINUX_SPLIT)
    for cmd, (want_if, want_shell) in LINUX_SUITES.items():
        homes = split_homes(text, LINUX_SPLIT, cmd)
        if len(homes) != 1:
            problems.append(f"{cmd!r} runs {len(homes)} times in {LINUX_SPLIT}: {[j for j, _ in homes]}")
        else:
            problems += pin_problems(homes[0][0], homes[0][1], cmd, doc_suite_scope(want_if, cmd.split()[-1]), want_shell, keep_running=True)
    for cmd, (want_if, want_shell, shard_jobs, var) in LINUX_SHARDED.items():
        for index, job in enumerate(shard_jobs, 1):
            steps = [st for st in step_blocks(job_block(text, job) or "") if cmd in run_lines(st)]
            if len(steps) != 1:
                problems.append(f"{job}: {cmd!r} runs {len(steps)} times, want once (shard {index} of {len(shard_jobs)})")
            else:
                problems += pin_problems(job, steps[0], cmd, doc_suite_scope(want_if, cmd.split()[-1]), want_shell, want_env={var: f"{index}/{len(shard_jobs)}"}, keep_running=True)
    return problems


def macos_split_problems(text):
    """Each MACOS_SUITES command runs in exactly one MACOS_SPLIT job, pinned as above. The guard suite is not in the table:
    macos_slice_problems pins its one slice."""
    problems = job_env_problems(text, MACOS_SPLIT)
    for cmd, (want_if, want_shell) in MACOS_SUITES.items():
        homes = split_homes(text, MACOS_SPLIT, cmd)
        if len(homes) != 1:
            problems.append(f"{cmd!r} runs {len(homes)} times in {MACOS_SPLIT}: {[j for j, _ in homes]}")
        else:
            problems += pin_problems(homes[0][0], homes[0][1], cmd, want_if, want_shell)
    return problems + macos_slice_problems(text)


def is_macos(job):
    """A macOS job: a literal macos-* runs-on, or the runner pick that reads needs.scope.outputs.mac_runner (MAC_PICK)."""
    runs_on = job["os"] or ""
    return runs_on.startswith("macos") or MAC_PICK in runs_on


def macos_slice_problems(text):
    """R61 part 2: the guard suite runs once on macOS, as the mac-tagged slice (GUARD_TESTS=macos-slice) in MACOS_SLICE_JOB,
    with no GUARD_SHARD and on the MAC_CODE condition. No other macOS job runs a guard step, so checks-macos-b runs none."""
    macos = [n for n, j in all_jobs(text).items() if is_macos(j)]
    homes = split_homes(text, macos, MACOS_GUARD)
    problems = []
    if [j for j, _ in homes] != [MACOS_SLICE_JOB]:
        problems.append(f"{MACOS_GUARD!r} runs in {[j for j, _ in homes]}, want exactly one slice in {MACOS_SLICE_JOB} "
                        "and no guard step in any other macOS job")
    for job, st in homes:
        if job == MACOS_SLICE_JOB:
            problems += pin_problems(job, st, MACOS_GUARD, MAC_CODE, None, MACOS_SLICE_ENV)
    return problems


SHOOT_SCOPE = "needs.scope.outputs.shoot == 'true'"
SHOOT_IF = f"${{{{ {SHOOT_SCOPE} }}}}"
SHOOT_SETUP_IF = f"${{{{ {SHOOT_SCOPE} || needs.scope.outputs.checks_guard == 'true' }}}}"


def shoot_doc(lint_run="ruff", install_if=SHOOT_SETUP_IF, suite_if=SHOOT_IF, suite_run=SHOOT_CMD,
              runs_on="ubuntu-latest", extra="", shoot_extra="", roadmap_run=None, waiting_run=None, waiting_runs_on="ubuntu-latest",
              waiting_checkout_if=SHOOT_IF, waiting_install_if=SHOOT_IF, waiting_suite_if=SHOOT_IF, waiting_shards=("1/2", "2/2")):
    """A workflow for the shoot and waiting page checkers: the lint job `checks`; SHOOT_JOB with its setup step and suite, then
    roadmap_run and shoot_extra when set; PAGE_SUITE_JOBS, each with its checkout, install and suite, when waiting_run (the first job's
    run line) is set, with the PAGE_SHARD values waiting_shards (an empty value writes no env, a short tuple writes fewer jobs). `extra`
    adds steps to the lint job. An `if` of None leaves that step's `if:` out."""
    def if_line(expr):
        return f"        if: {expr}\n" if expr else ""
    install = if_line(install_if)
    suite = if_line(suite_if)
    roadmap = f"      - name: roadmap page suite\n        run: {roadmap_run}\n" if roadmap_run else ""
    waiting = ""
    if waiting_run:
        checkout = MOD_CHECKOUT.split("\n", 1)[0] + "\n"  # the pinned checkout line has one home, MOD_CHECKOUT
        runs = (waiting_run, PAGE_SHARD_CMD)
        waiting = "".join(
            f"  {name}:\n    runs-on: {waiting_runs_on}\n    needs: scope\n    steps:\n" + checkout + if_line(waiting_checkout_if)
            + f"      - name: Install the pinned Playwright and Chromium\n{if_line(waiting_install_if)}        uses: {PLAYWRIGHT_USES}\n"
            + f"      - name: waiting page suite\n{if_line(waiting_suite_if)}"
            + (f"        env:\n          {PAGE_SHARD_VAR}: {value}\n" if value else "") + f"        run: {run}\n"
            for name, run, value in zip(PAGE_SUITE_JOBS, runs, waiting_shards))
    return ("jobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n"
            f"      - name: lint\n        run: {lint_run}\n" + extra
            + f"  {SHOOT_JOB}:\n    runs-on: {runs_on}\n    needs: scope\n    steps:\n"
            + f"      - name: Install the pinned Playwright and Chromium\n{install}        uses: {PLAYWRIGHT_USES}\n"
            + f"      - name: shoot fixture suite\n{suite}        run: {suite_run}\n" + roadmap + shoot_extra + waiting)


# The Linux guard split: the guard suite runs in the LINUX_GUARD_JOBS shards, one per job, each with its GUARD_SHARD value. Each shard step is
# pinned as the macOS guard shards are: the scope `if:`, no shell, and the suite's own env plus its shard value.
LINUX_GUARD_SHARD = {name: f"{i}/{len(LINUX_GUARD_JOBS)}" for i, name in enumerate(LINUX_GUARD_JOBS, 1)}
LINUX_GUARD = "python3 hooks/test_guard.py"
# The Linux guard shards' steps take the flag alone, with no event fallback.
LINUX_GUARD_IF = "needs.scope.outputs.checks_guard == 'true'"
LINUX_GUARD_ENV = {"NODE_PATH": "${{ github.workspace }}/.github/shoot/node_modules", "GUARD_CHROMIUM": '"1"'}
PLAYWRIGHT_USES = "$/actions/playwright-setup"
# The condition of SHOOT_JOB's setup steps: its shoot suites and its family shard each need them.
SHOOT_SETUP_SCOPE = f"{EXPORT_IF} || {LINUX_GUARD_IF}"
# Each fixtureless family job sets this variable on its guard step, and no guard shard does.
FAMILY_VAR = "GUARD_FAMILY"
FAMILY_VALUE = "fixtureless"


def linux_guard_family_jobs(text):
    """The jobs with a step whose env sets GUARD_FAMILY. The Linux split counts them beside the shards."""
    return sorted(n for n, j in all_jobs(text).items() if any(FAMILY_VAR in (st.get("env") or {}) for st in j["steps"]))


def linux_guard_split_problems(text):
    """The Linux guard split: the guard suite runs in exactly the LINUX_GUARD_SHARD jobs, one shard each, plus the FIXTURELESS_SHARDS
    jobs, which alone set GUARD_FAMILY=fixtureless, and in no other Linux job. Each shard step is pinned by pin_problems, and so is
    each family step, with the family value and its FIXTURELESS_SHARD in place of a GUARD_SHARD. A job-level GUARD_SHARD reaches
    every step of its job, so job_env_problems flags it; a workflow-level one is hardening_problems' to flag."""
    family = linux_guard_family_jobs(text)
    problems = job_env_problems(text, tuple(LINUX_GUARD_SHARD) + tuple(family))
    linux = [n for n, j in all_jobs(text).items() if (j["os"] or "").startswith("ubuntu")]
    homes = split_homes(text, linux, LINUX_GUARD)
    names = sorted(job for job, _ in homes)
    if family != sorted(FIXTURELESS_SHARDS):
        problems.append(f"{FAMILY_VAR} is set in {family}, want {sorted(FIXTURELESS_SHARDS)}: the fixtureless family's shards")
    want = sorted([*LINUX_GUARD_SHARD, *FIXTURELESS_SHARDS])
    if names != want:
        problems.append(f"{LINUX_GUARD!r} runs in {names}, want one step in each of {want}")
    for job, st in homes:
        if job in LINUX_GUARD_SHARD:
            own = {"GUARD_SHARD": LINUX_GUARD_SHARD[job]}
        elif job in FIXTURELESS_SHARDS:
            own = {FAMILY_VAR: FAMILY_VALUE, FIXTURELESS_SHARD_VAR: FIXTURELESS_SHARDS[job]}
        else:
            continue
        problems += pin_problems(job, st, LINUX_GUARD, LINUX_GUARD_IF, None, {**LINUX_GUARD_ENV, **own})
    return problems


def linux_guard_install_problems(text):
    """Each Linux guard shard job and family job installs Playwright, the browser the guard's checker renders with, under the scope
    `if:`. SHOOT_JOB's install serves its shoot suites too, so it carries SHOOT_SETUP_SCOPE."""
    problems = []
    for job in (*LINUX_GUARD_SHARD, *FIXTURELESS_SHARDS):
        want = SHOOT_SETUP_SCOPE if job == SHOOT_JOB else LINUX_GUARD_IF
        installs = [st for st in step_blocks(job_block(text, job) or "") if step_key(st, "uses") == PLAYWRIGHT_USES]
        if not installs:
            problems.append(f"{job} has no Playwright install step ({PLAYWRIGHT_USES})")
        for st in installs:
            problems += pin_problems(job, st, PLAYWRIGHT_USES, want, None)
    return problems


class WindowsSplit(unittest.TestCase):
    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.assertTrue(windows_jobs(self.text), "parsed no windows-latest job: wrong path or parse")

    def test_each_suite_runs_exactly_once(self):
        bad = [p for p in placement_problems(self.text) if "times" in p]
        self.assertEqual(bad, [])
        # The mutation test is placed
        # once in its own job. Named failure: a mutation test dropped or doubled, so mutants go unrun.
        self.assertEqual(mutate_problems(self.text), [])

    def test_the_shoot_suite_has_its_own_job(self):
        # Named failure: the browser install shares the `checks` cap again. Whether a red shoot suite blocks a merge is
        # test_all_jobs_passed.py's: all-jobs-passed must need SHOOT_JOB, and that test derives its needs from checks.yml.
        self.assertEqual(shoot_problems(self.text), [])

    def test_the_shoot_checker_sees_its_defects(self):
        good = shoot_doc()
        self.assertEqual(shoot_problems(good), [])
        bad = {"back in checks": shoot_doc(extra=f"      - name: s\n        run: {SHOOT_CMD}\n"),
               "install in checks": shoot_doc(lint_run="playwright install --with-deps chromium"),
               "install in a checks block": shoot_doc(lint_run="|\n          ruff\n          playwright install chromium"),
               "suite step adds its own condition": shoot_doc(suite_if=f"${{{{ ({SHOOT_SCOPE}) && false }}}}"),
               "suite step lacks the scope condition": shoot_doc(suite_if=None),
               "suite step on the setup condition": shoot_doc(suite_if=SHOOT_SETUP_IF),
               "setup step lacks the scope condition": shoot_doc(install_if=None),
               # Named failure: a guard-only change skips the setup, so the family shard cannot run.
               "setup step waits on shoot alone": shoot_doc(install_if=SHOOT_IF),
               "setup step waits on checks_guard alone": shoot_doc(install_if=f"${{{{ {LINUX_GUARD_IF} }}}}"),
               "on windows": shoot_doc(runs_on="windows-latest"),
               "suite dropped": shoot_doc(suite_run="true")}
        for label, text in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(shoot_problems(text), label)

    def test_the_export_suite_is_pinned_in_the_shoot_job(self):
        # Named failure: the export suite runs in `checks` again, which installs no browser, or in SHOOT_JOB without the
        # NODE_PATH prefix, so its picture cases find no Playwright and go red.
        self.assertEqual(export_suite_problems(self.text), [], PUSH_RULING)

    def test_the_export_suite_checker_sees_its_defects(self):
        export = (f"      - name: export suite\n        if: ${{{{ {EXPORT_IF} }}}}\n"
                  f"        shell: bash\n        run: {EXPORT_CMD}\n")

        def doc(shoot=export, checks=""):
            return ("jobs:\n  checks:\n    runs-on: ubuntu-latest\n    needs: scope\n    steps:\n"
                    "      - name: lint\n        run: ruff\n" + checks
                    + f"  {SHOOT_JOB}:\n    runs-on: ubuntu-latest\n    needs: scope\n    steps:\n"
                    f"      - name: Install Chromium\n        if: ${{{{ {EXPORT_IF} }}}}\n        run: playwright install chromium\n"
                    + shoot)

        self.assertEqual(export_suite_problems(doc()), [])
        bad = {"in checks": doc(checks=export),
               "dropped": doc(shoot=""),
               "no NODE_PATH prefix": doc(shoot=export.replace(EXPORT_CMD, "python3 skills/waiting-page/test_export_page.py")),
               "shell not bash": doc(shoot=export.replace("        shell: bash\n", "")),
               "if adds its own condition": doc(shoot=export.replace(EXPORT_IF, f"({EXPORT_IF}) && false")),
               "if lacks the scope condition": doc(shoot=export.replace(f"        if: ${{{{ {EXPORT_IF} }}}}\n", "")),
               "env set": doc(shoot=export.replace("        run:", "        env:\n          BASE_REF: main\n        run:"))}
        for label, text in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(export_suite_problems(text), label)

    def test_the_waiting_page_suite_has_its_own_job(self):
        # Named failure: the waiting page suite back in checks-shoot, where it hit that job's cap, or the roadmap suite moved out of it.
        self.assertEqual(waiting_page_problems(self.text), [])

    def test_the_waiting_page_checker_sees_its_defects(self):
        good = shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD)
        self.assertEqual(waiting_page_problems(good), [])
        bad = {"waiting suite back in checks-shoot": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                              shoot_extra=f"      - name: w\n        run: {PAGE_SUITE_CMD}\n"),
               "waiting suite in checks": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                    extra=f"      - name: w\n        run: {PAGE_SUITE_CMD}\n"),
               "waiting suite dropped": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run="true"),
               "waiting job missing": shoot_doc(roadmap_run=ROADMAP_CMD),
               "waiting job on windows": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                   waiting_runs_on="windows-latest"),
               "roadmap suite dropped": shoot_doc(waiting_run=PAGE_SUITE_CMD),
               # Named failure: the shard values leave cases that no job runs, or that two jobs run.
               "second page shard missing": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD, waiting_shards=("1/2",)),
               "both page shards take one half": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD, waiting_shards=("1/2", "1/2")),
               "a page shard has no value": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD, waiting_shards=("1/2", "")),
               "the page shards leave a third out": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD, waiting_shards=("1/3", "2/3")),
               # Named failure: a step's if adds to the scope condition, so the step can skip the waiting page suite and read green.
               "waiting suite step adds its own condition": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                                     waiting_suite_if=f"${{{{ ({SHOOT_SCOPE}) && false }}}}"),
               "waiting suite step appends && false": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                               waiting_suite_if=f"${{{{ {SHOOT_SCOPE} && false }}}}"),
               "waiting suite step lacks the scope condition": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                                        waiting_suite_if=None),
               "waiting install step adds its own condition": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                                       waiting_install_if=f"${{{{ ({SHOOT_SCOPE}) && false }}}}"),
               "waiting install step lacks the scope condition": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                                          waiting_install_if=None),
               "waiting checkout step adds its own condition": shoot_doc(roadmap_run=ROADMAP_CMD, waiting_run=PAGE_SUITE_CMD,
                                                                        waiting_checkout_if=f"${{{{ ({SHOOT_SCOPE}) && false }}}}")}
        for label, text in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(waiting_page_problems(text), label)

    def test_scope_condition_names_an_and_outside_the_queue_clause(self):
        # A `&&` in a scope condition is allowed only inside QUEUE_EVENT_CLAUSE. Named failure: a step's E joined to the scope
        # condition without parentheses, so E runs inside it. The real jobs are read by test_scope_job_checks_every_other_job.
        job, flag = {"os": "windows-latest"}, "pointer_windows"
        good = f"needs.scope.outputs.{flag} == 'true' || {QUEUE_EVENT_CLAUSE}"
        bad = f"needs.scope.outputs.{flag} == 'true' || github.event_name != 'pull_request' && github.event_name != 'merge_group'"
        self.assertEqual(scope_condition_property_problems("pointer-windows", good, job, flag), [],
                         "the queue clause, parenthesised, is named as a missing parenthesis")
        self.assertTrue([p for p in scope_condition_property_problems("pointer-windows", bad, job, flag) if "has &&" in p],
                        "a top-level && in a scope condition is not named")

    def test_scope_job_checks_every_other_job(self):
        self.assertEqual(scope_problems(self.text), [])
        # checks has its own home (CHECKS_JOB): assert the job exists first, so a missing job names only that cause.
        self.assertIsNotNone(job_block(self.text, CHECKS_JOB), "checks.yml has no checks job")
        # checks' if begins with !cancelled(), so a failed guard shard cannot skip checks and hide its own lint failures. checks_if_problems
        # reads always() as the same run, so the first term is pinned on its own.
        if_raw = unwrap(job_if_of(self.text, CHECKS_JOB))
        self.assertTrue(if_raw and if_raw.startswith("!cancelled() && "), f"checks: its if does not begin with !cancelled(): {if_raw}")
        # checks runs iff scope succeeded and the records-only skip is not set, whatever the guard shards did (checks_if_problems).
        self.assertEqual(checks_run_problems(self.text), [])
        # The other lint family jobs (checks-2, checks-3) need scope and run on the same condition, each read with its own delta
        # clauses off (delta_off names the job's clauses). Named failure: a family job's if lets it run on a failed scope or on the
        # records-only skip. A job that carries the comment-delta clause has its if covered by this reading.
        for job in LINT_FAMILY:
            if job == CHECKS_JOB:
                continue
            with self.subTest(job=job):
                self.assertIsNotNone(job_block(self.text, job), f"lint family job {job} is not in checks.yml")
                self.assertEqual(job_needs_of(self.text, job), ["scope"], f"{job}: needs are not [scope]")
                self.assertEqual(checks_if_problems(["scope"], delta_off(job, job_if_of(self.text, job)), job), [],
                                 f"{job}: its run condition is not checks' condition (its if: {job_if_of(self.text, job)})")
        self.assertEqual(condition_problems(self.text), [], "a run step does not carry the records-only condition the spec gives it")
        # The guard and mutate jobs skip on the
        # guard flag. Named failure: a cut job runs or never runs on push, schedule and dispatch.
        jobs = all_jobs(self.text)
        for name in (GUARD_JOB, MUTATE_JOB):
            self.assertIn(name, jobs, f"no job named {name}")
            self.assertEqual(job_check_problems(name, jobs[name], FLAG_OF[name]), [])
        # checks-guard-2 is the Linux guard shard, on checks_guard through FLAG_OF. Named failure: its steps name another flag,
        # so the shard starts on that flag's scope. The defect swaps the flag in every step: one scope condition, not steps that
        # disagree (which would be a different cause).
        job = job_block(self.text, "checks-guard-2")
        self.assertIsNotNone(job, "no job named checks-guard-2")
        self.assertEqual(self.text.count(job), 1, "the fixture: checks-guard-2's block appears once in checks.yml")
        self.assertEqual(job.count(LINUX_GUARD_IF), len(step_blocks(job)),
                         "the fixture: every step of checks-guard-2 carries LINUX_GUARD_IF")
        swapped = job.replace(LINUX_GUARD_IF, "needs.scope.outputs.checks_macos == 'true'")
        problems = [p for p in scope_problems(self.text.replace(job, swapped, 1)) if p.startswith("checks-guard-2:")]
        self.assertEqual(len(problems), 1, f"checks-guard-2 problems: {problems}")
        self.assertIn("does not read needs.scope.outputs.checks_guard", problems[0])

    def test_the_check_form_sees_its_defects(self):
        scope_condition = "needs.scope.outputs.checks_macos == 'true' || github.event_name != 'pull_request'"

        def job(steps=None, job_if=None, needs="scope"):
            if steps is None:
                steps = [{"name": "setup", "if": f"${{{{ {scope_condition} }}}}"},
                         {"name": "lint", "if": f"${{{{ ({scope_condition}) && !cancelled() }}}}"}]
            return {"needs": needs, "if": job_if, "steps": steps}

        self.assertEqual(job_check_problems("checks-macos-sweep", job(), "checks_macos"), [])
        # The cache save after a failed shard step passes with always() beside the scope condition, on the scoped path (step_rest).
        # checks-macos-sweep is a sweep job, where no suite step takes always() (the bad entry below), so this control runs on checks-macos-b.
        save_pinned = "actions/cache/save@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0"
        self.assertEqual(job_check_problems("checks-macos-b", job(steps=[{"if": f"${{{{ {scope_condition} }}}}"},
                                                                        {"uses": save_pinned, "if": f"${{{{ always() && ({scope_condition}) }}}}"}]),
                         "checks_macos"), [])
        self.assertEqual(job_check_problems("checks", {"needs": "scope", "if": None, "steps": []}), [])
        self.assertTrue(job_check_problems("checks", {"needs": None, "if": None, "steps": []}))
        # ci-hygiene steps 11 and 19: a job-level if that holds only the draft guard is allowed on a lint job and a scoped job.
        draft = "${{ !github.event.pull_request.draft }}"
        for name, flag in (("checks-merge-install", None), ("checks-macos-b", "checks_macos")):
            with self.subTest(job=name, defect="the draft guard as job-level if is refused"):
                self.assertEqual(job_check_problems(name, job(job_if=draft), flag), [])
        lint_bad = {
            "a job-level if reads a flag": job(job_if="${{ needs.scope.outputs.code == 'true' }}"),
            "a job-level if is a trigger guard": job(job_if="${{ github.event_name == 'pull_request' }}"),
            "draft guard and scope in one job-level if": job(job_if=f"${{{{ !github.event.pull_request.draft && ({scope_condition}) }}}}"),
        }
        for label, j in lint_bad.items():
            with self.subTest(defect=label):
                self.assertTrue(job_check_problems("checks-merge-install", j), label)
                self.assertTrue(job_check_problems("checks-macos-b", j, "checks_macos"), label)
        bad = {
            "job-level if kept": job(job_if=f"${{{{ {scope_condition} }}}}"),
            "pr_only": job([{"if": "${{ needs.scope.outputs.checks_macos == 'true' }}"}]),  # skips on push when the flag is false
            "not_pr_always": job([{"if": "${{ github.event_name != 'pull_request' }}"}]),  # never reads the flag
            "other_flag": job([{"if": f"${{{{ {scope_condition.replace('checks_macos', 'checks_windows')} }}}}"}]),
            "always_on_pr": job([{"if": "${{ !cancelled() || needs.scope.outputs.checks_macos == 'true' }}"}]),  # runs on PR with every flag false
            "parens dropped, one step": job([{"if": f"${{{{ {scope_condition} && !cancelled() }}}}"}]),
            "parens dropped, beside a bare scope condition": job([{"if": f"${{{{ {scope_condition} && !cancelled() }}}}"}, {"if": f"${{{{ {scope_condition} }}}}"}]),
            "one step missing the scope condition": job([{"if": f"${{{{ {scope_condition} }}}}"}, {"name": "bare"}]),
            "steps disagree": job([{"if": f"${{{{ {scope_condition} }}}}"},
                                   {"if": f"${{{{ ({scope_condition.replace('checks_macos', 'shell_macos')}) && !cancelled() }}}}"}]),
            "no step carries a scope condition": job([{"name": "a"}]),
            "top-level or past the scope condition": job([{"if": f"${{{{ ({scope_condition}) && !cancelled() || always() }}}}"}]),  # runs outside it
            "top-level or past the scope condition, event only": job([{"if": f"${{{{ ({scope_condition}) && !cancelled() || github.event_name == 'push' }}}}"}]),
            "wrong needs": job(needs="checks"),
            # always() counts only beside the scope condition. Each of these pairs a scoped step with one defective step.
            "always() with no scope condition, beside the scope": job([{"if": f"${{{{ {scope_condition} }}}}"}, {"if": "${{ always() }}"}]),
            "always() || scope, beside the scope": job([{"if": f"${{{{ {scope_condition} }}}}"},
                                                        {"if": f"${{{{ always() || {scope_condition} }}}}"}]),
            # A suite step (no uses) takes no always() form, even parenthesised: sweep_job_problems reads the rule before always().
            "always() && (scope) on a suite step": job([{"if": f"${{{{ {scope_condition} }}}}"},
                                                        {"if": f"${{{{ always() && ({scope_condition}) }}}}"}]),
        }
        for label, j in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(job_check_problems("checks-macos-sweep", j, "checks_macos"), label)

    def test_always_beside_the_scope_condition_is_only_a_cache_save_term(self):
        # Forms that pass: the bare scope condition; (scope) && E on any step; on a cache save (save=True), always() with the scope
        # parenthesised, or bare when the scope has no top-level ||. Named failures on a save: always() alone, always() beside another
        # term, always() || scope, a top-level || past the form, and bare always() over a scope with a top-level ||. On any other
        # step (save=False) both always() forms fail, so the rule is the one before always() was taken.
        g = "needs.scope.outputs.guard == 'true'"
        g2 = "needs.scope.outputs.guard == 'true' || github.event_name != 'pull_request'"
        ok = {"bare scope": (g, g, False, ""),
              "(scope) && !cancelled()": (f"({g}) && !cancelled()", g, False, "!cancelled()"),
              "always() && (scope), on a save": (f"always() && ({g})", g, True, "always()"),
              "always() && scope, on a save": (f"always() && {g}", g, True, "always()"),
              "always() && (scope with ||), on a save": (f"always() && ({g2})", g2, True, "always()")}
        for label, (expr, scope, save, want) in ok.items():
            with self.subTest(form=label):
                self.assertEqual(scope_condition_rest(expr, scope, save), want, label)
        refused = {"always() alone, on a save": ("always()", g, True),
                   "always() beside another term, on a save": ("always() && !cancelled()", g, True),
                   "always() || scope, on a save": (f"always() || {g}", g, True),
                   "always() && scope, then a top-level ||, on a save": (f"always() && {g} || github.event_name == 'push'", g, True),
                   "bare always() over a scope with a top-level ||, on a save": (f"always() && {g2}", g2, True),
                   "always() && (scope), on a step that is not a save": (f"always() && ({g})", g, False),
                   "always() && scope, on a step that is not a save": (f"always() && {g}", g, False)}
        for label, (expr, scope, save) in refused.items():
            with self.subTest(defect=label):
                self.assertIsNone(scope_condition_rest(expr, scope, save), label)
        # scope_candidate reads the scope out of a save's always() form only; any other step reads its (X) && E prefix alone.
        self.assertEqual(scope_candidate(f"always() && ({g})", True), g)
        self.assertEqual(scope_candidate(f"always() && {g}", True), g)
        self.assertEqual(scope_candidate(f"always() && {g}"), f"always() && {g}")
        self.assertEqual(scope_candidate(f"({g}) && !cancelled()"), g)
        # paren_inner keeps a quoted parenthesis as text.
        self.assertEqual(paren_inner("(a == ')')"), "a == ')'")
        self.assertIsNone(paren_inner("(a) && (b)"))

    def test_the_always_first_form_passes_only_on_a_cache_save(self):
        # Pins the always-first form, always() beside the scope condition: it passes only on a cache save step pinned to a 40-hex
        # sha. This test does not pin `(G) && always()`, which the older `(G) && E` rule passes on any scoped step.
        # Controls: the pinned save takes always() beside the scope condition, parenthesised, on a scoped job; a full-suite checkout
        # takes the draft guard bare. Named failures, each on a scoped job's second step: a restore, a save pinned to a tag or to 39
        # hex digits, a checkout, a run step (parenthesised or bare), bare always(), and a top-level || past the save's form. A
        # full-suite checkout with always() fails too (full_suite_problems: the draft guard, bare or as (draft guard) && E).
        scope_condition = "needs.scope.outputs.checks_macos == 'true' || github.event_name != 'pull_request'"
        save_pinned = "actions/cache/save@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0"
        always_form = f"always() && ({scope_condition})"

        def scoped(uses, if_, run=None):
            # A run step is built with no uses: key at all, the shape a real run step has.
            second = {"run": run} if run is not None else {"uses": uses}
            return {"needs": "scope", "if": None,
                    "steps": [{"if": f"${{{{ {scope_condition} }}}}"}, {**second, "if": f"${{{{ {if_} }}}}"}]}

        self.assertEqual(job_check_problems("checks-macos-b", scoped(save_pinned, always_form), "checks_macos"), [])
        bad = {"a cache restore takes always()": scoped("actions/cache/restore@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0", always_form),
               "a save pinned to a tag takes always()": scoped("actions/cache/save@v6", always_form),
               "a save pinned to 39 hex digits takes always()": scoped("actions/cache/save@55cc8345863c7cc4c66a329aec7e433d2d1c52a # v6.1.0",
                                                                       always_form),
               "a checkout takes always()": scoped("actions/checkout@08c6903cd8c0fde910a37f88322edcfb5dd907a8 # v5.0.0", always_form),
               "a run step takes always(), parenthesised": scoped(None, always_form, run="echo save"),
               "a run step takes always(), bare": scoped(None, f"always() && {scope_condition}", run="echo save"),
               "the save takes bare always()": scoped(save_pinned, "always()"),
               "the save has a top-level || past the form": scoped(save_pinned, f"{always_form} || true")}
        for label, j in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(job_check_problems("checks-macos-b", j, "checks_macos"), label)
        draft = "github.event_name != 'pull_request' || !github.event.pull_request.draft"
        checkout = "actions/checkout@08c6903cd8c0fde910a37f88322edcfb5dd907a8 # v5.0.0"
        self.assertEqual(full_suite_problems("checks-windows-merge", {"steps": [{"uses": checkout, "if": f"${{{{ {draft} }}}}"}]}), [])
        self.assertTrue(full_suite_problems("checks-windows-merge",
                                            {"steps": [{"uses": checkout, "if": f"${{{{ always() && ({draft}) }}}}"}]}))
        # Each Windows merge part job takes the code rule too: a moved step without `code` runs the suite on a push with no code change.
        jobs = windows_jobs(self.text)
        code = "(needs.scope.outputs.code == 'true' || github.event_name == 'pull_request') && "
        for name in WINDOWS_MERGE_PARTS:
            with self.subTest(job=name):
                self.assertIn(name, jobs, f"no {name} job")
                self.assertEqual(full_suite_problems(name, jobs[name]), [])
                first = next(st for st in jobs[name]["steps"] if "run" in st)
                self.assertIn(code, first["if"], "scope: the step's if does not hold the code clause to drop")
                dropped = {"steps": [{**first, "if": first["if"].replace(code, "")}]}
                self.assertTrue([p for p in full_suite_problems(name, dropped) if "does not read code" in p],
                                f"{name}: a step with no code clause passes")

    def test_a_records_only_job_if_is_allowed_alone_or_after_the_shard_if_and_no_wider(self):
        # Controls: the records-only condition alone on a scoped job, and a shard's daily-only if with the records-only condition after it
        # in parentheses, pass the job-level rules. Named failure: the records-only job-level if is refused, or a shard's daily-only if
        # reads as absent beside it. The old `(draft guard) && records-only` shard if moved to the defects below (ruling, owner, 21:19
        # CST Nov 24 2026: a ready pull_request would start that shard).
        records = f"${{{{ {RECORDS_ONLY_CONDITION} }}}}"
        for name, expr in (("checks-windows-merge", records),
                           ("checks-windows-guard-2", f"${{{{ ({unwrap(SHARD_JOB_IF)}) && {RECORDS_ONLY_CONDITION} }}}}"),
                           ("checks-windows-guard-2", SHARD_JOB_IF)):
            with self.subTest(job=name, if_=expr):
                self.assertEqual(job_check_problems(name, {"needs": "scope", "if": expr, "steps": []}), [])
        # Named failures: a job-level if wider than the records-only condition is flagged. A shard keeps its draft guard only with the
        # condition after it in parentheses, since `||` binds looser than `&&` and a bare shard if would drop the draft guard.
        wider = {
            "a shard keeps the records-only condition alone": ("checks-windows-guard-2", records),
            "a shard's draft guard, the R62 if, beside the records-only condition":
                ("checks-windows-guard-2", f"${{{{ ({DRAFT_GUARD}) && {RECORDS_ONLY_CONDITION} }}}}"),
            "a shard's draft guard is not parenthesised before the condition":
                ("checks-windows-guard-2", f"${{{{ {DRAFT_GUARD} && {RECORDS_ONLY_CONDITION} }}}}"),
            "a scoped job's flag beside the condition":
                ("checks-windows-merge", f"${{{{ (needs.scope.outputs.code == 'true') && {RECORDS_ONLY_CONDITION} }}}}"),
            "the condition or a push trigger":
                ("checks-windows-merge", f"${{{{ {RECORDS_ONLY_CONDITION} || github.event_name == 'push' }}}}"),
            "a lint job's flag beside the condition":
                ("checks-merge-install", f"${{{{ {RECORDS_ONLY_CONDITION} && needs.scope.outputs.code == 'true' }}}}"),
        }
        for label, (name, expr) in wider.items():
            with self.subTest(defect=label, job=name):
                self.assertTrue(job_check_problems(name, {"needs": "scope", "if": expr, "steps": []}), f"{label}: {expr}")

    def test_suites_keep_their_conditions(self):
        self.assertEqual(hardening_problems(self.text), [])
        self.assertEqual(condition_problems(self.text), [], "a run step does not carry the records-only condition the spec gives it")

    def test_a_comment_that_names_a_shard_value_is_no_home(self):
        # Rows: a full-line comment, a trailing comment on a shard key, and a comment after a lone apostrophe.
        # Named failure: a comment that names GUARD_SHARD counts as a shard home, so checks.yml goes red for a comment.
        # The value is the live first shard of the Linux guard, so a new shard count does not stale it.
        shard = LINUX_GUARD_SHARD["checks-guard"]
        key = f"          GUARD_SHARD: {shard}\n"
        self.assertIn(key, self.text)  # the fixture: a full step's shard key
        cases = {
            "a full-line comment": self.text + f"# GUARD_SHARD={shard} sets the shard on the full step only\n",
            "a trailing comment on a shard key": self.text.replace(key, f"          GUARD_SHARD: {shard}  # GUARD_SHARD\n", 1),
            "a comment after a lone apostrophe": self.text + f"      - run: echo Don't # GUARD_SHARD={shard}\n",
        }
        baseline = hardening_problems(self.text)  # a comment changes no verdict, whatever the file's own verdict is
        for label, text in cases.items():
            with self.subTest(case=label):
                self.assertEqual(hardening_problems(text), baseline, label)

    def test_a_shard_value_in_quotes_or_after_a_lone_quote_is_a_leak(self):
        # Rows: a comment opener inside quotes, a lone apostrophe before a leak, and a leak on the line after an open quote.
        # Named failure: a quote or an apostrophe hides a shard value that reaches $GITHUB_ENV, so it goes unflagged.
        cases = {
            "a comment opener inside quotes": self.text + '      - run: echo "# x" && echo GUARD_SHARD=1/2 >> "$GITHUB_ENV"\n',
            "a lone apostrophe before the leak": self.text + "      - run: echo Don't; echo GUARD_SHARD=1/2 >> \"$GITHUB_ENV\"\n",
            "a leak after an open quote on the line above": self.text + ('      - run: |\n          echo "start\n'
                                                                         '          echo GUARD_SHARD=1/2 >> "$GITHUB_ENV"\n'
                                                                         '          end"\n'),
        }
        for label, text in cases.items():
            with self.subTest(case=label):
                self.assertTrue([p for p in hardening_problems(text) if "GUARD_SHARD appears" in p], label)

    def test_each_placed_shard_runs_in_its_named_job(self):
        self.assertEqual(placed_shard_problems(self.text), [])

    def test_checker_sees_placed_shard_defects(self):
        def doc(homes):
            jobs = {}
            for cmd, job, var, value in homes:
                jobs.setdefault(job, []).append(f"      - run: {cmd}\n" + (f"        env:\n          {var}: {value}\n" if value else ""))
            return "jobs:\n" + "".join(f"  {job}:\n    runs-on: windows-latest\n    steps:\n" + "".join(steps)
                                       for job, steps in jobs.items())

        good = [(cmd, job, var, value) for cmd, (var, values) in PLACED_SHARDS.items() for job, value in values.items()]
        self.assertEqual(placed_shard_problems(doc(good)), [])
        cmd, job, var, value = good[1]
        for label, homes in (("a shard dropped", good[:1] + good[2:]),
                             ("a value repeated", good[:1] + [(cmd, job, var, good[0][3])] + good[2:]),
                             ("a value missing", good[:1] + [(cmd, job, var, "")] + good[2:]),
                             ("a shard in the wrong job", good[:1] + [(cmd, "checks-windows-rest-9", var, value)] + good[2:])):
            with self.subTest(defect=label):
                self.assertEqual(len([p for p in placed_shard_problems(doc(homes)) if cmd in p]), 1)

    def test_checker_sees_drop_and_duplicate(self):
        # R62: no merge slice step, so a doc has none unless slice_ puts one in job 0 (a defect).
        def doc(*jobs, slice_=False):
            return "jobs:\n" + "".join(
                f"  j{i}:\n    runs-on: windows-latest\n    steps:\n"
                + "".join(f"      - run: {c}\n" for c in cmds)
                + ("      - run: python merge/test_merge.py\n        env:\n          MERGE_TESTS: windows-slice\n"
                   if slice_ and i == 0 else "")
                for i, cmds in enumerate(jobs)
            )
        self.assertEqual(placement_problems(doc(REQUIRED[:7], REQUIRED[7:14], REQUIRED[14:])), [])
        self.assertTrue(placement_problems(doc(REQUIRED[:7], REQUIRED[7:14], REQUIRED[14:], slice_=True)))
        self.assertTrue(placement_problems(doc(REQUIRED[1:7], REQUIRED[7:14], REQUIRED[14:])))
        self.assertTrue(placement_problems(doc(REQUIRED[:8], REQUIRED[7:14], REQUIRED[14:])))

    def test_checker_sees_the_merge_slice_defects(self):
        scope_condition = DRAFT_GUARD  # R62: the draft guard is the scope condition; the code condition rides in each step's own condition
        full_e = unwrap(IF_PIN["python merge/test_merge.py"])
        slice_e = "!cancelled() && (github.event_name == 'pull_request' || github.event_name == 'merge_group') && needs.scope.outputs.code == 'true'"

        # Ruling (owner, 21:19 CST Nov 24 2026): the base job's full step is off on a ready pull_request, and its slice step runs
        # there (the R62 merge slice is back). A queue run does the same. The good doc has both steps in that shape.
        # Built from the literal text, not from BASE_IF_PIN, the pin this case is checked against: a wrong base pin must fail it.
        full_new = full_e.replace("!cancelled() && ", "!cancelled() && (github.event_name != 'pull_request' && github.event_name != 'merge_group') && ", 1).replace("checks_windows_merge == 'true' || github.event_name != 'pull_request'", "checks_windows_merge == 'true' || " + QUEUE_EVENT_CLAUSE)

        def doc(with_slice=False, env="windows-slice", full=full_e, slice_cond=slice_e):
            full_step = f"      - name: Full\n        if: ${{{{ ({scope_condition}) && {full} }}}}\n        run: python merge/test_merge.py\n"
            slice_step = (f"      - name: Slice\n        if: ${{{{ ({scope_condition}) && {slice_cond} }}}}\n        env:\n"
                          f"          MERGE_TESTS: {env}\n        run: python merge/test_merge.py\n") if with_slice else ""
            return ("jobs:\n  checks-windows-merge:\n    runs-on: windows-latest\n    needs: scope\n    steps:\n"
                    f"      - uses: actions/setup-python@abc # v6\n        if: ${{{{ {scope_condition} }}}}\n" + full_step + slice_step)

        good = doc(with_slice=True, full=full_new)
        self.assertEqual(hardening_problems(good), [])
        self.assertFalse(any("MERGE_TESTS appears" in p for p in hardening_problems(good)))
        self.assertFalse(any("runs 1 times on windows-latest" in p for p in placement_problems(good)))  # the ready-PR slice is allowed
        self.assertTrue(hardening_problems(doc(with_slice=True, full=full_new, slice_cond=slice_e.replace(
            "(github.event_name == 'pull_request' || github.event_name == 'merge_group') && ", ""))))  # a slice on every event runs the cases on the daily too
        off_queue = slice_e.replace("(github.event_name == 'pull_request' || github.event_name == 'merge_group')",
                                    "github.event_name == 'pull_request'")
        self.assertTrue(any("the merge slice does not run" in p for p in hardening_problems(
            doc(with_slice=True, full=full_new, slice_cond=off_queue))))  # a queue run runs no Windows-marked merge case
        self.assertTrue(hardening_problems(doc(full=slice_e)))  # full run on pull_request only: the pin is every event
        for bad in (good.replace("    runs-on: windows-latest\n", "    runs-on: windows-latest\n    env:\n      MERGE_TESTS: windows-slice\n"),
                    "env:\n  MERGE_TESTS: windows-slice\n" + good,
                    good.replace("    steps:\n", "    steps:\n      - run: echo MERGE_TESTS=windows-slice >> $GITHUB_ENV\n")):
            self.assertTrue(hardening_problems(bad), bad)  # a merge slice env outside its step is a defect
        self.assertTrue(hardening_problems(doc(full=full_e.replace("needs.scope.outputs.code == 'true' || ", ""))))  # the push condition dropped
        # A merge suite step may read its own flag, but not another job's.
        self.assertTrue(any("reads scope flags" in p for p in hardening_problems(doc(full=full_e.replace("outputs.code", "outputs.checks_windows")))))

    def test_checker_sees_the_shard_defects(self):
        scope_condition = DRAFT_GUARD  # R62: the base job's steps carry the draft guard, and the code condition rides in the full step
        full_e = unwrap(IF_PIN[GUARD_CMD])
        base_full = unwrap(BASE_IF_PIN[GUARD_CMD])  # the base job's full step (ruling, owner, 21:19 CST Nov 24 2026)
        slice_e = "!cancelled() && github.event_name == 'pull_request' && needs.scope.outputs.code == 'true'"

        def job(name, shard, base=False, slice_=False, step=None):
            # The base job is scoped: the scope condition sits in each step. A shard keeps its job-level if and its steps' own ifs.
            def cond(e):
                return f"${{{{ ({scope_condition}) && {e} }}}}" if base else f"${{{{ {e} }}}}"

            head = f"  {name}:\n    runs-on: windows-latest\n    needs: scope\n" + ("" if base else f"    if: {SHARD_JOB_IF}\n")
            setup = "      - uses: actions/setup-python@abc # v6\n" + (f"        if: ${{{{ {scope_condition} }}}}\n" if base else "")
            full = (f"      - name: Full\n        if: {cond(step or (base_full if base else full_e))}\n"
                    + (f"        env:\n          GUARD_SHARD: {shard}\n" if shard else "")
                    + "        run: python hooks/test_guard.py\n")
            sl = (f"      - name: Slice\n        if: {cond(slice_e)}\n        env:\n          GUARD_TESTS: windows-slice\n"
                  "        run: python hooks/test_guard.py\n") if slice_ else ""
            return head + "    steps:\n" + setup + full + sl

        def doc(*jobs):
            return "jobs:\n" + "".join(jobs)

        def place(text):
            return [p for p in placement_problems(text) if "test_guard" in p]

        # Ruling (owner, 21:19 CST Nov 24 2026): the base job has its slice step, which a ready pull_request runs.
        base = job("checks-windows-guard", "1/3", base=True, slice_=True)
        good = doc(base, job("checks-windows-guard-2", "2/3"), job("checks-windows-guard-3", "3/3"))
        self.assertEqual(place(good), [])
        self.assertEqual(guard_problems(good), [])
        self.assertEqual(job_check_problems("checks-windows-guard-2", {"needs": "scope", "if": SHARD_JOB_IF, "steps": []}), [])
        halved = doc(job("checks-windows-guard", "1/4", base=True, slice_=True), job("checks-windows-guard-2", "2/2"),
                     job("checks-windows-guard-3", "3/4"))
        self.assertEqual(place(halved), [], "a shard split in two halves takes each case once")
        for name in GUARD_QUEUE_SHARDS:
            for expr, ok in ((QUEUE_SHARD_JOB_IF, True), (SHARD_JOB_IF, False), (DRAFT_GUARD, False)):
                with self.subTest(queue_shard=name, expr=expr):
                    self.assertEqual(queue_shard_ok(name, expr), ok)
            # The queue shard's full step is the base job's: a step that runs on a pull_request is a defect.
            for step, defect in ((base_full, False), (full_e, True)):
                with self.subTest(queue_shard=name, step=step):
                    found = hardening_problems(doc(job(name, "6/20", base=True, step=step)))
                    self.assertEqual(any(p.startswith(f"{name}:") and "not the pinned text" in p for p in found), defect, found)
        bad = {
            "a shard dropped": doc(base, job("checks-windows-guard-2", "2/3")),
            "a shard doubled": doc(base, job("checks-windows-guard-2", "2/3"), job("checks-windows-guard-3", "2/3")),
            "a shard unset": doc(base, job("checks-windows-guard-2", "2/3"), job("checks-windows-guard-3", "")),
            "n disagrees": doc(base, job("checks-windows-guard-2", "2/2"), job("checks-windows-guard-3", "3/3")),
            "a base job with no slice step": doc(job("checks-windows-guard", "1/3", base=True),
                                                 job("checks-windows-guard-2", "2/3"), job("checks-windows-guard-3", "3/3")),
            "a lone shard": doc(job("checks-windows-guard", "1/3", base=True, slice_=True)),
            "a stray job name": doc(base, job("checks-windows-guard-2", "2/3"), job("checks-windows-rest", "3/3")),
        }
        for label, text in bad.items():
            self.assertTrue(place(text) or guard_problems(text), label)
        # A shard job that runs on pull_request, or runs the slice, takes the PR verdict out of the required check.
        flag_if = "${{ needs.scope.outputs.guard == 'true' || github.event_name != 'pull_request' }}"  # a shard's job-level if on a flag
        self.assertTrue(job_check_problems("checks-windows-guard-2", {"needs": "scope", "if": flag_if, "steps": []}))
        self.assertTrue(guard_problems(doc(base, job("checks-windows-guard-2", "2/3", slice_=True),
                                           job("checks-windows-guard-3", "3/3"))))
        # A shard value set for the whole job or workflow would cut the PR slice too.
        self.assertFalse([p for p in hardening_problems(good) if "GUARD_SHARD appears" in p])
        for leak in (good.replace("    steps:\n", "    env:\n      GUARD_SHARD: 1/3\n    steps:\n", 1),
                     "env:\n  GUARD_SHARD: 1/3\n" + good):
            self.assertTrue([p for p in hardening_problems(leak) if "GUARD_SHARD appears" in p], leak)

    def test_the_guard_suite_has_its_own_windows_job(self):
        self.assertEqual(guard_problems(self.text), [])
        guard_jobs = [n for n in CONDITIONED_JOBS if n.startswith(GUARD_JOB)]
        self.assertEqual(condition_problems(self.text, guard_jobs), [], "a guard job's run step does not end in the records-only condition")

    # The guard-inputs gate: each of the three guard shard steps reads windows_guard in its own condition, so a shard runs only for a
    # diff that touches a guard input. Named failure: a shard step runs on every pull request, and the gate saves nothing.
    def test_each_guard_shard_step_reads_windows_guard(self):
        jobs = windows_jobs(self.text)
        for name in WINDOWS_GUARD_JOBS:
            with self.subTest(job=name):
                job = jobs.get(name)
                self.assertIsNotNone(job, f"no windows-latest job named {name}")
                steps = [st for st in job["steps"] if key(st) == GUARD_CMD]
                self.assertEqual(len(steps), 1, f"{name} has {len(steps)} full guard steps, want 1")
                rest = step_rest(steps[0], read_scope_condition(job))
                if name == GUARD_JOB or name in QUEUE_SHARDS:
                    # Ruling (owner, 21:19 CST Nov 24 2026): the base job's full step is off on a ready pull_request, and its gate
                    # is still windows_guard. Named failure: the full step runs beside the slice on a ready pull_request.
                    self.assertIsNotNone(rest, f"{name}: the full guard step carries no scope condition")
                    self.assertIn("github.event_name != 'pull_request'", rest, f"{name}: the full guard step runs on a ready pull_request")
                    self.assertIn("needs.scope.outputs.windows_guard == 'true'", rest, f"{name}: the full guard step lacks windows_guard")
                else:
                    self.assertEqual(rest, unwrap(IF_PIN[GUARD_CMD]),
                                     f"{name}: the full guard step's condition is not the pinned text (it lacks windows_guard)")

    def test_checks_sets_fixtureless_family_only(self):
        # Only the FIXTURELESS_SHARDS jobs set GUARD_FAMILY, to fixtureless, each with its own FIXTURELESS_SHARD. Named failure: a
        # family shard runs in no job, twice or in a third job, or another family runs, so members go unrun and CI reads green.
        self.assertEqual([p for p in guard_problems(self.text) if "GUARD_FAMILY" in p or FIXTURELESS_SHARD_VAR in p], [])
        homes = sorted(n for n, j in all_jobs(self.text).items() for st in j["steps"] if "GUARD_FAMILY" in (st.get("env") or {}))
        self.assertEqual(homes, sorted(FIXTURELESS_SHARDS), f"want {sorted(FIXTURELESS_SHARDS)} to set GUARD_FAMILY, found {homes}")
        second = f"          {FIXTURELESS_SHARD_VAR}: 2/2\n"
        self.assertEqual(self.text.count(second), 1, "the fixture: one step env sets the second shard")
        third = self.text + ("\n  extra-family:\n    runs-on: ubuntu-latest\n    steps:\n      - name: Extra\n        env:\n"
                             "          GUARD_FAMILY: fixtureless\n" + second + "        run: python3 hooks/test_guard.py\n")
        stray = self.text + ("\n  extra-shard:\n    runs-on: ubuntu-latest\n    steps:\n      - name: Extra\n        env:\n"
                             + second + "        run: python3 hooks/test_guard.py\n")
        bad = {
            "a family other than fixtureless": (self.text.replace("GUARD_FAMILY: fixtureless", "GUARD_FAMILY: shared-tree", 1),
                                                "want fixtureless"),
            "a third family job": (third, "GUARD_FAMILY is set in"),
            "the second shard repeats 1/2": (self.text.replace(second, second.replace("2/2", "1/2")), "GUARD_FAMILY is set in"),
            "the second shard has no value": (self.text.replace(second, ""), "GUARD_FAMILY is set in"),
            "a family mention outside a step's env": (self.text + "\n# GUARD_FAMILY=shared-tree\n", "GUARD_FAMILY appears"),
            "a shard value on a step that runs no family": (stray, f"{FIXTURELESS_SHARD_VAR} appears"),
        }
        for label, (text, cause) in bad.items():
            with self.subTest(defect=label):
                self.assertTrue([p for p in guard_problems(text) if cause in p], f"{label} is not flagged")

    def test_checker_sees_the_guard_slice_and_mutate_defects(self):
        scope_condition = DRAFT_GUARD  # R62: the draft guard is the scope condition; the code condition rides in the full step
        full_e = unwrap(IF_PIN[GUARD_CMD])
        slice_e = "!cancelled() && github.event_name == 'pull_request' && needs.scope.outputs.code == 'true'"

        # Ruling (owner, 21:19 CST Nov 24 2026): the base job's full step is off on a ready pull_request and its slice step runs there.
        full_new = full_e.replace("!cancelled() && ", "!cancelled() && github.event_name != 'pull_request' && ", 1)

        def doc(full=full_e, slice_env=None, scope_condition_=scope_condition, job_if=None, extra="", more="", slice_cond=slice_e):
            # slice_env, when given, names a slice step of the job, with its condition slice_cond.
            slice_step = (f"      - name: Slice\n        if: ${{{{ ({scope_condition_}) && {slice_cond} }}}}\n        env:\n"
                          f"          GUARD_TESTS: {slice_env}\n        run: python hooks/test_guard.py\n") if slice_env else ""
            return ("jobs:\n  checks-windows-guard:\n    runs-on: windows-latest\n    needs: scope\n"
                    + (f"    if: {job_if}\n" if job_if else "") + extra + "    steps:\n"
                    f"      - uses: actions/setup-python@abc # v6\n        if: ${{{{ {scope_condition_} }}}}\n"
                    f"      - name: Full\n        if: ${{{{ ({scope_condition_}) && {full} }}}}\n        run: python hooks/test_guard.py\n"
                    + slice_step + more)
        self.assertEqual(guard_problems(doc(full=full_new, slice_env="windows-slice")), [])
        self.assertTrue(guard_problems(doc(full=full_new)))  # no slice step: a ready pull_request runs no guard case beside the full step
        self.assertTrue(guard_problems(doc(full=full_new, slice_env="windows-slice", slice_cond=slice_e.replace(
            "github.event_name == 'pull_request' && ", ""))))  # a slice on every event runs the guard cases on the daily too
        self.assertTrue(guard_problems(doc(full=slice_e)))  # full suite runs on pull_request only
        self.assertTrue(guard_problems(doc(extra="    env:\n      GUARD_TESTS: windows-slice\n")))  # job-level env
        self.assertTrue(guard_problems(doc(job_if="needs.scope.outputs.code == 'true'")))  # a job-level if on the scoped job
        self.assertTrue(guard_problems(doc(full=full_e.replace("outputs.code", "outputs.checks_windows"))))  # reads its own flag
        self.assertTrue(guard_problems(doc(full=full_e.replace("needs.scope.outputs.code == 'true' || ", ""))))  # push condition dropped
        self.assertTrue(guard_problems(doc(scope_condition_="needs.scope.outputs.guard == 'true'")))  # a step without the draft guard
        self.assertTrue(guard_problems(doc(more="  checks-windows:\n    runs-on: windows-latest\n    needs: scope\n"
                                               "    if: ${{ needs.scope.outputs.checks_windows == 'true' }}\n"
                                               "    steps:\n      - run: python hooks/test_guard.py\n")))
        def shard_job(name, shard, os_="ubuntu-latest"):
            return (f"  {name}:\n    runs-on: {os_}\n    steps:\n      - run: python3 hooks/mutate_guard.py\n"
                    f"        env:\n          MUTATE_SHARD: {shard}\n")
        n = len(MUTATE_JOBS)  # the fixture is one job per shard of MUTATE_JOBS, so a shard count change moves it with the constant
        parts = [shard_job(name, f"{i}/{n}") for i, name in enumerate(MUTATE_JOBS, 1)]
        full = "jobs:\n" + "".join(parts)
        self.assertEqual(mutate_problems(full), [])
        self.assertTrue(mutate_problems(full.replace(MUTATE_JOBS[2], "checks")))  # a shard in the lint job
        self.assertTrue(mutate_problems(full.replace(f"{MUTATE_JOBS[2]}:\n    runs-on: ubuntu-latest",
                                                     f"{MUTATE_JOBS[2]}:\n    runs-on: windows-latest")))  # on Windows
        self.assertEqual(mutate_problems(full.replace(f"MUTATE_SHARD: 2/{n}", f"MUTATE_SHARD: \"2/{n}\"  # shard two")), [])  # quotes and comment
        self.assertEqual(mutate_problems("jobs:\n" + "".join(reversed(parts))), [])  # job order is free
        self.assertTrue(mutate_problems(full.replace(f"2/{n}", f"1/{n}")))  # two shards run the same mutants
        self.assertTrue(mutate_problems(full.replace(f"        env:\n          MUTATE_SHARD: {n}/{n}\n", "")))  # no shard set: runs all
        self.assertTrue(mutate_problems("jobs:\n" + shard_job(MUTATE_JOBS[0], f"1/{n}")))  # shards 2 to n missing
        self.assertTrue(mutate_problems(full + shard_job("checks", f"1/{n}")))  # runs twice


def split_doc(jobs):
    """checks.yml text for `jobs`, {name: (runs-on, [(cmd, if, shell, env)])}, each step laid out as the real file lays it out."""
    out = ["jobs:"]
    for name, (runs_on, steps) in jobs.items():
        out.append(f"  {name}:\n    runs-on: {runs_on}\n    needs: scope\n    steps:")
        for cmd, if_, shell, env in steps:
            out.append("      - name: suite")
            if if_ is not None:
                out.append(f"        if: ${{{{ {if_} }}}}")
            if shell:
                out.append(f"        shell: {shell}")
            if env:
                out.append("        env:")
                out += [f"          {k}: {v}" for k, v in env.items()]
            out.append(f"        run: {cmd}")
    return "\n".join(out) + "\n"


def linux_guard_shard(value, if_=LINUX_GUARD_IF, shell=None, env=None):
    """One Linux guard shard step for split_doc: the suite with its env, its GUARD_SHARD value and any `env` override."""
    return (LINUX_GUARD, if_, shell, {**LINUX_GUARD_ENV, "GUARD_SHARD": value, **(env or {})})


def linux_guard_family_step(value, if_=LINUX_GUARD_IF):
    """A fixtureless family step for split_doc: the suite with GUARD_FAMILY=fixtureless and FIXTURELESS_SHARD `value`, or no shard
    value when it is None."""
    shard = {} if value is None else {FIXTURELESS_SHARD_VAR: value}
    return (LINUX_GUARD, if_, None, {**LINUX_GUARD_ENV, FAMILY_VAR: FAMILY_VALUE, **shard})


def linux_guard_doc(a=None, b=None, extra=None, family=True):
    """checks.yml text for the planned Linux guard split: every LINUX_GUARD_JOBS shard runs its GUARD_SHARD value from
    LINUX_GUARD_SHARD, and each FIXTURELESS_SHARDS job runs its family step unless family is False. The step lists a and b
    replace checks-guard's and checks-guard-2's steps, and extra jobs are added as given."""
    jobs = {name: ("ubuntu-latest", [linux_guard_shard(LINUX_GUARD_SHARD[name])]) for name in LINUX_GUARD_JOBS}
    jobs["checks-guard"] = ("ubuntu-latest", [linux_guard_shard(LINUX_GUARD_SHARD["checks-guard"])] if a is None else a)
    if b is not None:
        jobs["checks-guard-2"] = ("ubuntu-latest", b)
    if family:
        jobs.update({name: ("ubuntu-latest", [linux_guard_family_step(value)]) for name, value in FIXTURELESS_SHARDS.items()})
    return split_doc({**jobs, **(extra or {})})


def planned_linux_guard_split(text):
    """checks.yml text with the planned Linux guard split, built from the real file: checks-guard keeps its job with GUARD_SHARD
    1/2 in the guard step's env, a copy of that job named checks-guard-2 carries GUARD_SHARD 2/2, and checks-guard-2 follows
    checks-guard in each fan-in. A file that already has checks-guard-2 is returned as it is, so the cases stay true after the
    split lands."""
    if "\n  checks-guard-2:\n" in text:
        return text
    job = job_block(text, "checks-guard")
    env_end = '          GUARD_CHROMIUM: "1"\n'
    assert job.count(env_end) == 1, "the checks-guard guard step's env changed: this fixture must follow it"
    first = job.replace(env_end, env_end + "          GUARD_SHARD: 1/2\n")
    second = job.replace(env_end, env_end + "          GUARD_SHARD: 2/2\n")
    text = text.replace("  checks-guard:" + job, "  checks-guard:" + first + "  checks-guard-2:" + second, 1)
    return text.replace("      - checks-guard\n", "      - checks-guard\n      - checks-guard-2\n")


def fan_in_rules():
    """The two fan-in rules as (needs_of, needs_problems, ci_done_problems): all-jobs-passed's needs (all_jobs_passed_rules) and
    ci-done's needs (actions/ci-done-comment/test_comment.py). Imported here, not at the top: all_jobs_passed_rules imports this
    file, so a module-level import would be circular."""
    from all_jobs_passed_rules import needs_of, needs_problems  # noqa: E402  the one home of the all-jobs-passed needs rule
    sys.path.insert(0, os.path.join(HERE, "..", "actions", "ci-done-comment"))
    import test_comment  # noqa: E402  the one home of the ci-done needs rule
    return needs_of, needs_problems, test_comment.ci_done_problems


def without_need(text, job, name):
    """`text` with `name` taken out of the needs of `job` (the job's own block, from its key to the next job key)."""
    block = job_block(text, job)
    entry = f"      - {name}\n"
    assert block and entry in block, f"{name} is not in {job}'s needs"
    return text.replace(block, block.replace(entry, "", 1), 1)


class StepConservation(unittest.TestCase):
    """The macOS split keeps every old step: each step of shell-macos and checks-macos lands in exactly one new job, and each install
    shard once. Each new job keeps the old runs-on and job-level if, carries no 75-minute cap, names its own wake step, and ci-done needs it. Each case
    reads the real checks.yml, or a fixture built from it with one defect."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def swap_in_job(self, job, old, new):
        """The file with `old` replaced by `new` once, inside `job`'s block. The fixture asserts `old` is in that block once."""
        blk = job_block(self.text, job)
        self.assertIsNotNone(blk, f"checks.yml has no {job} job")
        self.assertEqual(blk.count(old), 1, f"the fixture: {old!r} appears once in {job}")
        return self.text.replace(blk, blk.replace(old, new, 1), 1)

    def test_scope_the_table_and_the_new_jobs_exist(self):
        # Scope first: the table holds steps, and each job it splits into exists, before any step is counted.
        for old, news in MAC_SPLIT_INTO.items():
            self.assertTrue(OLD_MAC_JOBS[old][1], f"the table holds no steps for {old}")
            for job in news:
                self.assertIsNotNone(job_block(self.text, job), f"checks.yml has no {job} job")

    def test_each_old_macos_step_lands_in_one_new_job_and_each_install_shard_once(self):
        self.assertEqual(macos_conservation_problems(self.text), [])

    def test_an_empty_sweep_job_loses_each_sweep_step(self):
        # Named failure: checks-macos-sweep holds no steps, so each of checks-macos's sweep steps lands in no job.
        blk = job_block(self.text, "checks-macos-sweep")
        self.assertIsNotNone(blk, "checks.yml has no checks-macos-sweep job")
        self.assertEqual(self.text.count(blk), 1, "the fixture: checks-macos-sweep's block appears once")
        empty = self.text.replace(blk, "    runs-on: macos-latest\n    needs: scope\n    steps:\n", 1)
        problems = macos_conservation_problems(empty)
        for name in ("Janitor sweep fixture suite", "Janitor sweep mutation test"):
            with self.subTest(step=name):
                self.assertIn(f"checks-macos: step {name!r} lands in [], want exactly one job", problems)

    def test_each_defect_is_named_once(self):
        # Each defect is one cause, so its problem list is that one line.
        cases = {
            "the wake step of checks-macos-sweep names another job": (
                self.swap_in_job("checks-macos-sweep", "          job: checks-macos-sweep\n", "          job: checks-macos\n"),
                ["checks-macos-sweep: its wake step does not name checks-macos-sweep"]),
            "checks-macos-sweep runs on another runner": (
                self.swap_in_job("checks-macos-sweep", "    runs-on: macos-latest\n", "    runs-on: macos-14\n"),
                ["checks-macos-sweep: runs-on is macos-14, checks-macos has macos-latest"]),
            "ci-done drops shell-macos-2": (
                self.swap_in_job("ci-done", "      - shell-macos-2\n", ""),
                ["ci-done does not need shell-macos-2"]),
            "the second install shard repeats shard 1": (
                self.swap_in_job("shell-macos-2", "INSTALL_SRC_SHARD: 2/2", "INSTALL_SRC_SHARD: 1/2"),
                ["shell-macos: install suite has shards ['1/2', '1/2'] in ['shell-macos', 'shell-macos-2'], want ['1/2', '2/2'] once each"]),
        }
        for label, (text, want) in cases.items():
            with self.subTest(defect=label):
                self.assertEqual(macos_conservation_problems(text), want, label)


# The named steps of three lint jobs that run no test file, as they stood before the late cuts. CiCoverage names a
# dropped test file, but no other read names a dropped check step: merge.lintJobs and merge.readyChecks are edited by the same
# change as checks.yml, so they cannot be the source. Keyed by (old job, the job its tail moves to).
LINT_CHECK_STEPS = {
    # copy-of: .github/workflows/checks.yml: the step names as they stood before the cuts; lint_check_step_problems reads them against the workflow, so a dropped step goes red, which a list read from the workflow cannot do
    ("checks", "checks-9"): (
        "Workflow supply-chain audit (zizmor)", "Code-check tools", "Code check", "Plan refuter line", "Artifact cite check",
        "Layout readers hold no record path", "Glossary homes and avoided names", "Retired names, one word per meaning",
        "Mod version bump", "Ruling kind check", "Rules and records move together", "Silent undo check",
        "Stable readers accept this tree", "Git argument lists check", "Comment narration check", "Copied lists check",
        "Guard dispatcher rule check", "Unknown-read contract (guard + session_start)",
        "Guard-set lists (guardset4, guardset7, guardset8)", "Landed-directory manifest agreement", "Agent and skill model floor",
        "Model row restated check", "Skill model rows check", "Project-ops roles check", "Python 3.9 floor check",
        "No-window spawn check", "One-home UTF-8 check", "STE lint", "Suites have main check", "Hook catalog check",
        "Decisions on a concept page", "Record slug length", "Cost line pins", "Prompt rule-id lint", "Mutant anchor census",
    ),
    ("checks-2", "checks-10"): ("Map check",),
    # copy-of: .github/workflows/checks.yml: the step names as they stood before the cuts; lint_check_step_problems reads them against the workflow, so a dropped step goes red, which a list read from the workflow cannot do
    ("checks-3", "checks-11"): (
        "Rule mechanization audit", "all-jobs-passed job list check", "Tests set config check", "Time-pinned new-finding check",
        "Hook stub check", "Cut list check", "Hook dup-name check",
    ),
}


def lint_check_step_problems(text):
    """Each LINT_CHECK_STEPS name is the name of exactly one step across its two jobs. A job that does not exist holds none."""
    problems = []
    for pair, names in LINT_CHECK_STEPS.items():
        held = [(job, step_key(st, "name")) for job in pair for st in step_blocks(job_block(text, job) or "")]
        for name in names:
            homes = [job for job, got in held if got == name]
            if len(homes) != 1:
                problems.append(f"{pair[0]}: step {name!r} lands in {homes}, want exactly one of {list(pair)}")
    return problems


class LintToolSplit(unittest.TestCase):
    """The "CI and lint tool suites" job was the long pole of a draft and a merge queue run (owner, 14:55 CST Dec 21, 2026), so
    its steps run in two lint-family jobs, checks-3 and checks-5. The three lint jobs of a draft run then nearly tied, so checks-6, checks-7
    and checks-8 were split off them. checks-9 to checks-14 take the second half of one older job each, cut after a named step
    (LATE_CUTS). Each split-off job is a job of checks.yml in the lint family."""

    # (old job, the last step it keeps, new job, the first step that moves)
    LATE_CUTS = (
        ("checks", "Copied lists fixture suite", "checks-9", "Copied lists check"),
        ("checks-2", "Stop-hook cannot-claim suite", "checks-10", "Stop-hook landing fixture suite"),
        ("checks-3", "Widening copies suite", "checks-11", "Checks step scope suite"),
        ("checks-4", "Stop-hook guard fixture suite (shard 1 of 2)", "checks-12", "Stop-hook guard fixture suite (shard 2 of 2)"),
        ("checks-8", "Scope detector fixture suite", "checks-13", "Touched-test selector fixture suite"),
        ("checks-5", "Job runner fixture suite (bin/ci-job)", "checks-14", "Compliance probes fixture suite (shard 1 of 4)"),
    )
    # New jobs that took their old job's only comment lint: they keep the comment-delta clause, and the old job has none.
    DELTA_MOVES = ("checks-11",)
    # checks-10 runs the zero-case runs suite, which needs the pinned tsc on PATH, as checks-2 sets it up
    TSC_STEP_LINES = ("          npm ci --ignore-scripts --prefix actions/code-check/tools\n",
                      '          echo "$PWD/actions/code-check/tools/node_modules/.bin" >> "$GITHUB_PATH"\n')

    def test_no_check_step_of_a_cut_lint_job_drops_out(self):
        with open(CHECKS, encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(lint_check_step_problems(text), [])

    def test_each_late_cut_moves_the_tail_of_its_old_job_to_a_new_job_set_up_alike(self):
        from all_jobs_passed_rules import COMMENT_DELTA_CLAUSE, COMMENT_DELTA_JOBS  # imported here: all_jobs_passed_rules imports this module
        with open(CHECKS, encoding="utf-8") as f:
            text = f.read()
        jobs = all_jobs(text)

        def named(job):
            return [n for n in (step_key(st, "name") for st in step_blocks(job_block(text, job)) if not is_wait_step(st)) if n]

        for old, last, new, first in self.LATE_CUTS:
            with self.subTest(job=new):
                self.assertIn(new, jobs, f"{new} is not a job of checks.yml")
                self.assertEqual(named(old)[-1:], [last], f"{old} does not end at the cut")
                self.assertEqual(named(new)[:1], [first], f"{new} does not start at the cut")
                moved = new in self.DELTA_MOVES
                for key in ("os", "if", "needs"):
                    want = jobs[new][key]
                    if moved and key == "if":
                        want = want.replace(f"({RECORDS_ONLY_CONDITION} || {COMMENT_DELTA_CLAUSE})", RECORDS_ONLY_CONDITION)
                    self.assertEqual(jobs[old][key], want, f"{old} has another {key} than the cut to {new} gives it")
                self.assertEqual(jobs[new]["steps"][:2], jobs[old]["steps"][:2], f"{new} has another checkout or setup-python than {old}")
                self.assertIn(f"\n          job: {new}\n", job_block(text, new), f"{new} has no wake step that names it")
                self.assertEqual((old in COMMENT_DELTA_JOBS, new in COMMENT_DELTA_JOBS),
                                 (False, True) if moved else (new in COMMENT_DELTA_JOBS,) * 2,
                                 f"COMMENT_DELTA_JOBS does not hold {old} and {new} as the cut gives them")
                if new == "checks-10":
                    for line in self.TSC_STEP_LINES:
                        self.assertIn(line, job_block(text, new), "checks-10 does not put the pinned tsc on PATH")

    def test_each_split_off_lint_job_is_a_lint_family_job(self):
        from all_jobs_passed_rules import needs_of  # imported here: all_jobs_passed_rules imports this module
        with open(CHECKS, encoding="utf-8") as f:
            text = f.read()
        jobs = all_jobs(text)
        split_off = ("checks-3", "checks-5", "checks-6", "checks-7", "checks-8", *(cut[2] for cut in self.LATE_CUTS))
        self.assertEqual([name for name in split_off if name not in jobs], [], "a split-off lint job is not a job of checks.yml")
        for name in split_off:
            with self.subTest(job=name):
                self.assertIn(name, LINT_FAMILY, f"{name} is not in merge.lintJobs, so bin/ci-job runs no step of it")
                self.assertIn(name, CHECKS_SUITE_JOBS, f"{name} is not in CHECKS_SUITE_JOBS, so no split check reads its suites")
                for rollup in (ALL_JOBS_PASSED_JOB, "ci-done"):
                    self.assertIn(name, needs_of(job_block(text, rollup)) or [], f"{rollup} does not need {name}")
        # A command is its run line with its step env (the shards of one suite differ by env). A block scalar reads as "|", no command.
        runs = [(st["run"], str(sorted(st["env"].items())) if isinstance(st.get("env"), dict) else "")
                for name in LINT_FAMILY for st in jobs[name]["steps"] if st.get("run") not in (None, "|")]
        self.assertTrue(runs, "no lint-family command was read")
        self.assertEqual(sorted(r for r in set(runs) if runs.count(r) > 1), [], "a command runs in two lint-family steps")


def in_a_row(text):
    """`text` with no `background: true` line, so a case that quotes a step word for word reads it in either form."""
    return re.sub(r"(?m)^        background: true\n", "", text)


class SplitJobs(unittest.TestCase):
    """The Linux split (the four jobs of CHECKS_SUITE_JOBS) and the macOS split (checks-macos, checks-macos-b): each suite of the old
    single job runs in exactly one job of its split, with its pinned `if:` and `shell:` and no env (LINUX_SUITES, MACOS_SUITES)."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_each_linux_suite_runs_once_in_its_split(self):
        self.assertEqual(linux_split_problems(self.text), [], PUSH_RULING)
        # The install suite runs once in each of its counted shard jobs, not once in the split (SHARD_COUNTS).
        self.assertEqual(install_shard_problems(self.text), [])
        linux_conditioned = [n for n in SPEC_JOBS if n in LINUX_SPLIT]
        self.assertEqual(condition_problems(self.text, linux_conditioned), [], "a Linux split job's run step does not carry the records-only condition the spec gives it")

    def test_an_install_shard_step_takes_verdict_log_and_no_other_extra_key(self):
        # Named failure: the install shard pin takes every env key a shard step sets, so a stray key beside INSTALL_SRC_SHARD passes.
        anchor = f"          INSTALL_SRC_SHARD: 1/{len(INSTALL_JOBS)}\n"
        self.assertEqual(self.text.count(anchor), 1, "checks.yml does not hold the install shard 1 step's INSTALL_SRC_SHARD line once")
        problems = install_shard_problems(self.text.replace(anchor, anchor + "          STRAY_KEY: \"1\"\n", 1))
        self.assertTrue(any("STRAY_KEY" in p for p in problems), f"a stray env key beside INSTALL_SRC_SHARD passes the install shard pin: {problems}")

    def test_the_guard_outcome_suite_is_pinned_in_the_linux_split(self):
        # Named failure: the guard outcome suite has no LINUX_SUITES row, so the `if:` of its checks.yml step is not pinned.
        self.assertTrue("python3 lint/test_guard_outcome.py" in LINUX_SUITES,
                        "the guard outcome suite has no LINUX_SUITES row, so its if: in checks.yml is not pinned")
        from test_ci_scope import suites_term  # lazy: test_ci_scope imports this module (the one home of the suites term)
        scope = f"(needs.scope.outputs.code == 'true') && {RECORDS_ONLY_CONDITION}"  # the scope condition, then the records-only skip
        term = suites_term("lint/test_guard_outcome.py")  # the suite step's own term, last
        text = in_a_row(self.text)
        step = ("      - name: Guard outcome claims fixture suite\n"
                f"        if: ${{{{ !cancelled() && {scope} && {term} }}}}\n"
                "        run: python3 lint/test_guard_outcome.py\n")
        self.assertIn(step, text, "the fixture: checks.yml runs the guard outcome suite with this if:")
        drifted = text.replace(step, step.replace(f" && {scope}", f" && {RECORDS_ONLY_CONDITION}", 1), 1)
        self.assertTrue([p for p in linux_split_problems(drifted) if "lint/test_guard_outcome.py" in p],
                        "an if: that drops the code scope from the guard outcome suite is not flagged (%s)" % PUSH_RULING)
        no_skip = text.replace(step, step.replace(f" && {RECORDS_ONLY_CONDITION}", "", 1), 1)
        self.assertTrue([p for p in linux_split_problems(no_skip) + condition_problems(no_skip, [CHECKS_JOB])
                         if "lint/test_guard_outcome.py" in p or "Guard outcome claims" in p],
                        "an if: that drops the records-only skip from the guard outcome suite is not flagged (%s)" % PUSH_RULING)

    def test_every_lint_form_step_stays_in_the_lint_family(self):
        """`merge --lane-lint` runs the lint family (merge.lintJobs, read by bin/ci-job checks --lint), so a lint step moved into a
        Linux split job outside the family would run in CI but never in lane lint. What counts as a lint step is bin/ci-job's one
        definition (is_lint), read from it, never copied. Three times a merge of main put one in checks-hooks or checks-rest."""
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader("ci_job_for_split", os.path.join(HERE, "..", "bin", "ci-job"))
        ci_job = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(ci_job)
        stray = []
        for job in CHECKS_SUITE_JOBS:
            if job in LINT_FAMILY:
                continue
            for step in step_blocks(job_block(self.text, job)):
                if ci_job.is_lint(step):
                    stray.append((job, step_key(step, "name") or ci_job.uses(step)))
        self.assertEqual(stray, [])

    def test_no_step_name_repeats_across_the_checks_split(self):
        """A step run twice by the split reads as one step. The setup steps carry no name."""
        seen, repeat = set(), []
        for job in CHECKS_SUITE_JOBS:
            for step in step_blocks(job_block(self.text, job)):
                name = step_key(step, "name")
                if name and not is_wait_step(step):
                    if name in seen:
                        repeat.append(name)
                    seen.add(name)
        self.assertEqual(repeat, [])

    def test_the_linux_hook_jobs_are_exactly_the_listed_ones(self):
        # Named failure: a hook job in no list, so the pins that read LINUX_HOOK_JOBS skip it.
        found = [name for name in job_names(self.text) if name == "checks-hooks" or name.startswith("checks-hooks-")]
        self.assertEqual(sorted(found), sorted(LINUX_HOOK_JOBS), "checks.yml's hook jobs are not LINUX_HOOK_JOBS (lint/workflow_steps.py)")

    def test_the_never_raise_suite_shares_its_job_only_with_its_reach_suite(self):
        # Named failure: the merge queue waits for the sum of a never-raise shard and each suite beside it, or the suite runs in a
        # third job. The shard values of the two jobs are linux_split_problems' (LINUX_SHARDED).
        from test_ci_scope import suite_paths  # lazy: test_ci_scope imports this module
        longest, reach = LINUX_NEVER_RAISE_CMD.split()[-1], "hooks/test_checks_never_raise_reach.py"
        first, second = LINUX_NEVER_RAISE_JOBS
        held = {name: [p for step in step_blocks(job_block(self.text, name)) for p in suite_paths(step)] for name in job_names(self.text)}
        holders = [name for name, paths in held.items() if longest in paths]
        self.assertEqual(sorted(holders), sorted(LINUX_NEVER_RAISE_JOBS), f"{longest} runs in {holders}, want one shard in each of its two jobs")
        self.assertEqual([p for p in held[first] if p not in (longest, reach)], [], f"{first} runs these beside {longest}")
        self.assertEqual([p for p in held[second] if p != longest], [], f"{second} runs these beside {longest}")

    def test_each_macos_suite_runs_once_in_its_split_and_the_guard_slice_in_checks_macos(self):
        self.assertEqual(macos_split_problems(self.text), [])

    def test_a_macos_shard_value_outside_its_step_is_flagged(self):
        # The shard values are counted as homes in hardening_problems, so a stray one (here at job level) is a named problem.
        leak = self.text.replace("    steps:\n", "    env:\n      GUARD_SHARD: 1/2\n    steps:\n", 1)
        self.assertEqual(hardening_problems(self.text), [])
        self.assertEqual(condition_problems(self.text), [], "a run step does not carry the records-only condition the spec gives it")
        self.assertTrue([p for p in hardening_problems(leak) if "GUARD_SHARD appears" in p])
        for var in ("REPORT_GUARD_SHARD", "SESSION_START_SHARD"):
            with self.subTest(var=var):
                stray = self.text.replace("    steps:\n", f"    env:\n      {var}: 1/2\n    steps:\n", 1)
                self.assertTrue([p for p in hardening_problems(stray) if p.startswith(f"{var} appears")])

    def test_checker_sees_the_linux_split_defects(self):
        def written(cmd, want_if):
            """Row `cmd`'s if: as CI writes it: a record-free doc suite's ends in the records-only skip, after its suites term."""
            path = cmd.split()[-1]
            scope = doc_suite_scope(want_if, path)
            listed = "doc_" in (want_if or "") and path in record_free_suites()
            return f"{scope} && {RECORDS_ONLY_CONDITION}" if listed else scope

        rows = [(c, written(c, i), s, {}) for c, (i, s) in LINUX_SUITES.items()]

        def doc(rs, extra=(), never_raise=("1/2", "2/2")):
            """The rows cut into one contiguous share per job of LINUX_SPLIT; each (job, row) in `extra` is a copy added to that job."""
            cuts = [len(rs) * k // len(LINUX_SPLIT) for k in range(len(LINUX_SPLIT) + 1)]
            jobs = {job: list(rs[cuts[k]:cuts[k + 1]]) for k, job in enumerate(LINUX_SPLIT)}
            for job, row in extra:
                jobs[job].append(row)
            # The Linux merge suite's shard jobs (in LINUX_SPLIT too): each also runs it once, with its own MERGE_SHARD (LINUX_SHARDED).
            for k, job in enumerate(LINUX_MERGE_JOBS, 1):
                for cmd in (LINUX_MERGE_CMD, LINUX_PROSE_CMD, LINUX_MAIN_RUN_CMD):
                    jobs[job].append((cmd, LINUX_CODE, None, {"MERGE_SHARD": f"{k}/{len(LINUX_MERGE_JOBS)}"}))
            guard_if, guard_shell, guard_jobs, guard_var = LINUX_SHARDED[LINUX_REPORT_GUARD_CMD]
            guard_if = doc_suite_scope(guard_if, LINUX_REPORT_GUARD_CMD.split()[-1])
            for k, job in enumerate(guard_jobs, 1):
                jobs.setdefault(job, []).append((LINUX_REPORT_GUARD_CMD, guard_if, guard_shell, {guard_var: f"{k}/{len(guard_jobs)}"}))
            for job, value in zip(LINUX_NEVER_RAISE_JOBS, never_raise):
                jobs[job].append((LINUX_NEVER_RAISE_CMD, None, None, {NEVER_RAISE_SHARD_VAR: value} if value else {}))
            return split_doc({job: ("ubuntu-latest", share) for job, share in jobs.items()})

        self.assertEqual(linux_split_problems(doc(rows)), [])
        c0, i0, s0, _ = rows[0]
        bad = {
            "a suite dropped": doc(rows[1:]),
            "a suite run twice in one job": doc(rows, extra=[(LINUX_SPLIT[-1], rows[-1])]),
            "a suite run in two jobs": doc(rows, extra=[(LINUX_SPLIT[1], rows[0])]),  # rows[0] is in the first job
            "a suite's if changed": doc([(c0, "needs.scope.outputs.code == 'false'", s0, {})] + rows[1:]),
            "a suite's shell added": doc([(c0, i0, "bash", {})] + rows[1:]),
            "a suite's env set": doc([(c0, i0, s0, {"BASE_REF": "main"})] + rows[1:]),
            "a never-raise shard missing": doc(rows, never_raise=("1/2",)),
            "both never-raise jobs run shard 1": doc(rows, never_raise=("1/2", "1/2")),
            "a never-raise job runs the whole suite": doc(rows, never_raise=("", "2/2")),
            "a job-level env": doc(rows).replace("    needs: scope\n    steps:", "    needs: scope\n    env:\n      BASE_REF: main\n    steps:", 1),
        }
        for label, text in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(linux_split_problems(text), label)

        # The silent-undo suite's four shards are steps of `checks` (IN_JOB_SHARDS): the good set passes, each defect is named.
        scope = f"!cancelled() && ({doc_suite_scope(SCOPE_DOC_ANY, SILENT_UNDO_CMD.split()[-1])}) && {RECORDS_ONLY_CONDITION}"  # the `if:` as checks.yml writes it, parens and all
        shard_steps = [(SILENT_UNDO_CMD, scope, None, {SILENT_UNDO_SHARD_VAR: f"{i}/4"}) for i in range(1, 5)]

        def shard_check(text):
            return in_job_shard_problems(text, SILENT_UNDO_CMD, SILENT_UNDO_SHARD_VAR, 4, "checks")

        self.assertEqual(shard_check(split_doc({"checks": ("ubuntu-latest", shard_steps)})), [], "the four shards, one step each")
        shard_bad = {
            "a shard missing": split_doc({"checks": ("ubuntu-latest", shard_steps[:3])}),
            "a shard value repeated": split_doc({"checks": ("ubuntu-latest", shard_steps[:3] + shard_steps[1:2])}),
            "a shard in another job": split_doc({"checks": ("ubuntu-latest", shard_steps[:3]), "checks-2": ("ubuntu-latest", shard_steps[3:])}),
        }
        for label, text in shard_bad.items():
            with self.subTest(defect=label):
                self.assertTrue(shard_check(text), label)

    def test_checker_sees_the_macos_split_defects(self):
        rows = [(c, i, s, {}) for c, (i, s) in MACOS_SUITES.items()]
        half = len(rows) // 2
        slice_step = (MACOS_GUARD, MAC_CODE, None, MACOS_SLICE_ENV)

        def doc_on(runs_on):
            def doc(a=None, b=None, extra=None):
                a = rows[:half] + [slice_step] if a is None else a
                b = rows[half:] if b is None else b
                return split_doc({"checks-macos": (runs_on, a), "checks-macos-b": (runs_on, b), **(extra or {})})
            return doc

        # Each case runs on a literal macos-* runs-on and on the runner pick: the checker must see both as macOS.
        for runs_on in ("macos-latest", MAC_PICK_RUNS_ON):
            with self.subTest(runs_on=runs_on):
                doc = doc_on(runs_on)
                with self.subTest(case="the good split passes"):
                    self.assertEqual(macos_split_problems(doc()), [])
                # Named failure: on the pick, a slice in checks-macos-b is reported as in no job, so the problem names no job.
                with self.subTest(case="a slice in checks-macos-b names that job"):
                    self.assertIn("['checks-macos-b']", "\n".join(macos_slice_problems(doc(a=rows[:half], b=rows[half:] + [slice_step]))))
                c0, i0, s0, _ = rows[0]
                bad = {
                    "a suite dropped": doc(a=rows[1:half] + [slice_step]),
                    "a suite run in both jobs": doc(b=rows[half:] + [rows[0]]),
                    "a suite's if changed": doc(a=[(c0, "needs.scope.outputs.code == 'false'", s0, {})] + rows[1:half] + [slice_step]),
                    "a suite's env set": doc(a=[(c0, i0, s0, {"BASE_REF": "main"})] + rows[1:half] + [slice_step]),
                    "the slice dropped from checks-macos": doc(a=rows[:half]),
                    "the slice in checks-macos-b too": doc(b=rows[half:] + [slice_step]),
                    "a shard value on the slice": doc(a=rows[:half] + [(MACOS_GUARD, MAC_CODE, None, {**MACOS_SLICE_ENV, "GUARD_SHARD": "1/2"})]),
                    "the slice in a third macOS job": doc(extra={"checks-macos-c": (runs_on, [slice_step])}),
                }
                for label, text in bad.items():
                    with self.subTest(defect=label):
                        self.assertTrue(macos_split_problems(text), label)

    def test_the_unknown_reads_check_runs_once_in_each_split(self):
        # Named failure: check_unknown_reads_contract.py runs twice, or not at all, in a split, and no case notices.
        # Rows: a copy in checks-macos-b, a drop from checks-macos, and a drop from checks (Linux).
        mac_step = ("      - name: Unknown-read contract (guard + session_start)\n"
                    "        if: ${{ (needs.scope.outputs.checks_macos == 'true' || github.event_name != 'pull_request') && !cancelled() && needs.scope.outputs.code == 'true' }}\n"
                    "        run: python3 lint/check_unknown_reads_contract.py\n")
        linux_step = ("      - name: Unknown-read contract (guard + session_start)\n"
                      "        if: ${{ !cancelled() && needs.scope.outputs.code == 'true' }}\n"
                      "        run: python3 lint/check_unknown_reads_contract.py\n")
        text = in_a_row(self.text)
        self.assertIn(mac_step, text)  # the fixture: checks-macos runs the check
        self.assertIn(linux_step, text)  # the fixture: checks runs the check
        self.assertIn("  checks-macos-b:\n", text)
        head, sep, tail = text.partition("  checks-macos-b:\n")
        copied = head + sep + tail.replace("    steps:\n", "    steps:\n" + mac_step, 1)
        cases = {
            "a copy in checks-macos-b": (copied, macos_split_problems),
            "the check dropped from checks-macos": (text.replace(mac_step, "", 1), macos_split_problems),
            "the check dropped from checks (Linux)": (text.replace(linux_step, "", 1), linux_split_problems),
        }
        for label, (bad, check) in cases.items():
            with self.subTest(defect=label):
                self.assertTrue([p for p in check(bad) if "check_unknown_reads_contract" in p], label)

    def test_the_linux_guard_runs_in_its_counted_shard_jobs(self):
        # The guard runner's homes are the counted shard jobs plus the FIXTURELESS_SHARDS jobs, which set GUARD_FAMILY=fixtureless.
        # Named failure: the guard suite runs in one Linux job, in a shard missing, in a sixth job, in a third family job, or in
        # neither, so its cases do not each run once.
        self.assertEqual(linux_guard_split_problems(self.text), [], PUSH_RULING)
        self.assertEqual(linux_guard_family_jobs(self.text), sorted(FIXTURELESS_SHARDS), "want the two fixtureless family jobs")

    def test_the_linux_guard_shards_install_playwright(self):
        # Named failure: a guard shard job has no Playwright install, so the guard's checker has no browser to render with.
        self.assertEqual(linux_guard_install_problems(self.text), [], PUSH_RULING)

    def test_checker_sees_the_linux_guard_split_defects(self):
        self.assertEqual(linux_guard_split_problems(linux_guard_doc()), [])  # the control: the planned split passes
        # Each row carries the live first shard value, so a row is flagged only for its own defect, not for a wrong total.
        first = LINUX_GUARD_SHARD["checks-guard"]
        bad = {
            "the second shard missing": split_doc({"checks-guard": ("ubuntu-latest", [linux_guard_shard(first)])}),
            "the second shard's value dropped": linux_guard_doc(b=[(LINUX_GUARD, LINUX_GUARD_IF, None, dict(LINUX_GUARD_ENV))]),
            "both shards carry the first value": linux_guard_doc(b=[linux_guard_shard(first)]),
            "a sixth Linux job runs the guard": linux_guard_doc(
                extra={f"checks-guard-{len(LINUX_GUARD_JOBS) + 1}": ("ubuntu-latest", [linux_guard_shard(first)])}),
            "the family jobs removed": linux_guard_doc(family=False),
            "the second family shard missing": linux_guard_doc(extra={SHOOT_JOB: ("ubuntu-latest", [])}),
            "both family shards carry 1/2": linux_guard_doc(extra={SHOOT_JOB: ("ubuntu-latest", [linux_guard_family_step("1/2")])}),
            "a family shard with no value": linux_guard_doc(extra={SHOOT_JOB: ("ubuntu-latest", [linux_guard_family_step(None)])}),
            "a third family job": linux_guard_doc(
                extra={"checks-fixtureless-2": ("ubuntu-latest", [linux_guard_family_step("2/2")])}),
            "a family step's if changed": linux_guard_doc(extra={FIXTURELESS_JOB: ("ubuntu-latest", [linux_guard_family_step(
                "1/2", if_="needs.scope.outputs.checks_macos == 'true'")])}),
            "the guard in neither shard job": linux_guard_doc(a=[], b=[]),
            "no job at all": "jobs:\n",
            "GUARD_SHARD in a job's env": linux_guard_doc().replace(
                "    needs: scope\n    steps:", f"    needs: scope\n    env:\n      GUARD_SHARD: {first}\n    steps:", 1),
            "the shard's if changed": linux_guard_doc(a=[linux_guard_shard(
                first, if_="needs.scope.outputs.checks_macos == 'true' || github.event_name != 'pull_request'")]),
            "the shard's if dropped": linux_guard_doc(a=[linux_guard_shard(first, if_=None)]),
            "a shell added to a shard": linux_guard_doc(a=[linux_guard_shard(first, shell="bash")]),
            "the suite's env changed": linux_guard_doc(a=[linux_guard_shard(first, env={"GUARD_CHROMIUM": '"0"'})]),
        }
        for label, text in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(linux_guard_split_problems(text), label)

    def test_the_planned_linux_guard_split_passes_the_split_and_install_checks(self):
        # The full-size control: the planned split of the real file passes both checks, so each defect below is the only flag.
        planned = planned_linux_guard_split(self.text)
        self.assertEqual(linux_guard_split_problems(planned), [], PUSH_RULING)
        self.assertEqual(linux_guard_install_problems(planned), [])

    def test_checker_sees_the_planned_install_defects(self):
        planned = planned_linux_guard_split(self.text)
        job = job_block(planned, "checks-guard-2")
        install = f"        if: ${{{{ {LINUX_GUARD_IF} }}}}\n        uses: {PLAYWRIGHT_USES}\n"
        self.assertIn(install, job, "the fixture: checks-guard-2's install step carries the scope if (%s)" % PUSH_RULING)
        bad = {
            "the install step's if changed": planned.replace(job, job.replace(
                install, install.replace(LINUX_GUARD_IF, "needs.scope.outputs.code == 'true'"), 1), 1),
            "no install step in checks-guard-2": planned.replace(job, job.replace(
                f"        uses: {PLAYWRIGHT_USES}\n", "        uses: actions/checkout@v5\n", 1), 1),
        }
        for name in FIXTURELESS_SHARDS:
            family = job_block(planned, name)
            self.assertIn(f"        uses: {PLAYWRIGHT_USES}\n", family, f"the fixture: {name} installs Playwright")
            bad[f"no install step in {name}"] = planned.replace(family, family.replace(
                f"        uses: {PLAYWRIGHT_USES}\n", "        uses: actions/checkout@v5\n", 1), 1)
        for label, text in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(linux_guard_install_problems(text), label)

    def test_hardening_does_not_flag_the_linux_shard_values(self):
        # The two Linux shard values are homes: each sits in a guard step's env, as the Windows and macOS shard values do.
        self.assertEqual([p for p in hardening_problems(planned_linux_guard_split(self.text)) if "GUARD_SHARD" in p], [])

    def test_hardening_flags_a_stray_guard_shard_value(self):
        # Named failure: a GUARD_SHARD value that no shard step owns reaches every step that inherits it (job or workflow env).
        ci_wake = ("python3 hooks/test_ci_wake.py", None, None, {"GUARD_SHARD": "1/2"})
        stray = {
            "in the workflow env": "env:\n  GUARD_SHARD: 1/2\n" + linux_guard_doc(),
            "on a step that runs no guard shard": linux_guard_doc(extra={"checks-ci-wake": ("ubuntu-latest", [ci_wake])}),
        }
        for label, text in stray.items():
            with self.subTest(defect=label):
                self.assertTrue([p for p in hardening_problems(text) if "GUARD_SHARD appears" in p], label)

    def test_both_guard_shards_are_in_each_fan_in(self):
        # Named failure: a guard shard runs on a pull request but is in neither all-jobs-passed's needs nor ci-done's, so its red
        # cannot block the merge or post the wake comment. The names come from LINUX_GUARD_SHARD, the one home of the split.
        needs_of, _, _ = fan_in_rules()
        for job in ("all-jobs-passed", "ci-done"):
            self.assertIsNotNone(job_block(self.text, job), job)
            for shard in LINUX_GUARD_SHARD:
                with self.subTest(job=job, shard=shard):
                    self.assertIn(shard, needs_of(job_block(self.text, job)) or [], f"{shard} is not in {job}'s needs")

    def test_a_shard_left_out_of_either_fan_in_is_flagged(self):
        _, needs_problems, ci_done_problems = fan_in_rules()
        planned = planned_linux_guard_split(self.text)
        # The control: the planned text passes both fan-in rules, so each defect below is the only flag.
        self.assertEqual(needs_problems(planned), [])
        self.assertEqual(ci_done_problems(planned), [])
        for job, check in (("all-jobs-passed", needs_problems), ("ci-done", ci_done_problems)):
            for shard in LINUX_GUARD_SHARD:
                with self.subTest(job=job, shard=shard):
                    self.assertTrue(check(without_need(planned, job, shard)), f"{shard} left out of {job}")

    def test_ci_done_needs_checks_install_checkout_and_checks_merge_git(self):
        # Named failure: a split job runs on a pull request but is not in ci-done's needs, so a red run posts no wake comment for it.
        needs_of, _, _ = fan_in_rules()
        self.assertIsNotNone(job_block(self.text, "ci-done"), "checks.yml has no ci-done job")
        needs = needs_of(job_block(self.text, "ci-done")) or []
        self.assertEqual([j for j in ("checks-install-checkout", "checks-merge-git") if j not in needs], [],
                         "ci-done's needs lack a Linux split job")


# ---- R61 (owner pick b, 15:29 CST Nov 12): macOS runs once per batch. The macOS jobs skip a push at job level, checks-macos
# runs one mac-tagged guard slice, and the 03:17 nightly is conditioned on main's head. Each helper reads checks.yml text; each
# case reads the real file, so it is red until the change lands.

# The scope condition's truth table on a run: (event, draft, the skip job's output, scope runs?). An unset output is ''.
# A draft pull request runs scope: its run is the fast-PR form, where the lint family runs the ready checks on GitHub (owner, 21:24 CST Dec 12 2026).
NIGHTLY_TRUTH = (("push", False, "", True), ("pull_request", False, "", True), ("pull_request", True, "", True),
                 ("workflow_dispatch", False, "", True), ("schedule", False, "false", True), ("schedule", False, "", True),
                 ("schedule", False, "true", False))


def push_guard_only(expr):
    """True when a job-level `if:` is the push guard and nothing else: true on a pull_request (draft or not), a schedule and a
    workflow_dispatch, false on a push. It reads no scope flag, so its answer holds for every flag value, and it reads no other
    job's output: the answer must match for every skip value (SKIP_VALUES)."""
    e = unwrap(expr)
    if not e:
        return False
    try:
        return all(eval_if(e, event, flag, draft=draft, nightly_skip=nightly_skip) == want for nightly_skip in SKIP_VALUES for event, flag, draft, want in (
            ("pull_request", "false", True, True), ("pull_request", "true", False, True),
            ("schedule", "false", False, True), ("workflow_dispatch", "false", False, True),
            ("push", "false", False, False), ("push", "true", False, False)))
    except Exception:
        return False


def schedule_only(expr):
    """True when a job-level `if:` runs on a schedule and nowhere else: false on a push, a pull_request and a workflow_dispatch.
    Like push_guard_only, its answer must match for every skip value."""
    e = unwrap(expr)
    if not e:
        return False
    try:
        return all(eval_if(e, event, "false", nightly_skip=nightly_skip) == want for nightly_skip in SKIP_VALUES for event, want in (
            ("schedule", True), ("pull_request", False), ("push", False), ("workflow_dispatch", False)))
    except Exception:
        return False


def push_off_only(expr):
    """True when a job-level `if:` is the push guard and nothing else: false on a push with any flag and any draft state, true on a
    schedule, a dispatch, a merge_group (the merge queue runs a needed job, so a push guard runs there too) and a pull_request that is
    not a draft. A draft pull_request may read either way (a shard keeps the draft guard, see shard_push_off). It reads no scope flag and
    no other job's output, so its answer holds for every flag and skip value."""
    e = unwrap(expr)
    if not e:
        return False
    try:
        return all(eval_if(e, event, flag, draft=draft, nightly_skip=skip) == want
                   for skip in SKIP_VALUES for flag in ("true", "false")
                   for event, draft, want in (("push", False, False), ("push", True, False), ("schedule", False, True),
                                              ("workflow_dispatch", False, True), ("pull_request", False, True),
                                              ("merge_group", False, True)))
    except Exception:
        return False


def shard_push_off(expr):
    """True when a shard's job-level `if:` is daily only (SHARD_JOB_IF, ruling, owner, 21:19 CST Nov 24 2026): true on a schedule and a
    dispatch, false on a push, on a draft pull_request and on a ready pull_request. Holds for every scope flag and skip value, since
    it reads none. A merge_group is no daily run, so the shard is off there too. shard_daily_ok adds the check that the job is a shard."""
    e = unwrap(expr)
    if not e:
        return False
    try:
        return all(eval_if(e, event, flag, draft=draft, nightly_skip=skip) == want
                   for skip in SKIP_VALUES for flag in ("true", "false")
                   for event, draft, want in (("push", False, False), ("pull_request", False, False), ("pull_request", True, False),
                                              ("merge_group", False, False), ("schedule", False, True),
                                              ("workflow_dispatch", False, True)))
    except Exception:
        return False


def shard_daily_ok(name, expr):
    """True when job `name` is a shard (shard_base) and its job-level if is daily only (shard_push_off)."""
    return shard_base(name) is not None and shard_push_off(expr)


def queue_shard_ok(name, expr):
    """True when job `name` is a queue shard (QUEUE_SHARDS) and its job-level if is the base job's push guard (push_off_only). Its
    full step, not the job, skips a pull_request (BASE_IF_PIN)."""
    return name in QUEUE_SHARDS and push_off_only(expr)


def push_off_job_if(name, expr):
    """True when job `name`'s job-level if is its push-off form: the push guard alone for a job that is not a shard, or the daily-only
    if for a shard (shard_daily_ok). A shard never takes the push guard alone: a ready pull_request would start it."""
    if expr is None:
        return False
    if name in PUSH_OFF_SHARDS:
        return shard_daily_ok(name, expr)
    return push_off_only(expr)


def holds_push_guard(name, expr):
    """True when a job-level if keeps the push guard: the push-off form, or a macOS job's daily-only if, which also starts on no push."""
    return push_off_job_if(name, expr) or (name in MACOS_JOBS and macos_daily_ok(name, expr))


def push_guard_jobs(text):
    """The jobs whose job-level if keeps the push guard (holds_push_guard), sorted."""
    return sorted(n for n, j in all_jobs(text).items() if j["if"] is not None and holds_push_guard(n, j["if"]))


def macos_daily_ok(name, expr):
    """True when `expr` is macOS job `name`'s job-level if: false on a push, false on a merge_group, false on a pull_request whatever its
    flags and draft state, true on a schedule and a workflow_dispatch. A step-level skip still starts the macOS runner, so the job-level
    if keeps it off."""
    if name not in MACOS_JOBS or not expr:
        return False
    flags = sorted(set(re.findall(r"needs\.scope\.outputs\.(\w+)", expr)))
    try:
        for values in itertools.product(("true", "false"), repeat=len(flags)):
            vals = dict(zip(flags, values))
            if eval_with(expr, "push", vals) or eval_with(expr, "merge_group", vals) or not eval_with(expr, "schedule", vals) \
                    or not eval_with(expr, "workflow_dispatch", vals):
                return False
            if any(eval_with(expr, "pull_request", vals, draft=draft) for draft in (False, True)):
                return False
        return True
    except Exception:
        return False


def macos_daily_problems(text):
    """Each MACOS_JOBS job's job-level if is daily only (macos_daily_ok), and each macOS job has one: a pull_request with no macOS
    path would still start its runner. No job outside PUSH_OFF_JOBS holds the push guard (item 880 added the Windows and mutation jobs)."""
    jobs = all_jobs(text)
    problems = []
    for name in MACOS_JOBS:
        job = jobs.get(name)
        if job is None:
            problems.append(f"no {name} job")
        elif job["if"] is None:
            problems.append(f"{name} has no job-level if: a pull_request with no macOS path still starts its macOS runner")
        elif not macos_daily_ok(name, job["if"]):
            problems.append(f"{name} job-level if is not daily only (a schedule and a dispatch): {job['if']}")
    for name in push_guard_jobs(text):
        if name not in PUSH_OFF_JOBS:
            problems.append(f"{name} has the push guard as its job-level if and is not on the R61 push-off list")
    return problems


def skip_job_problems(text):
    """R61 part 3: the nightly skip job is an ubuntu job with no job-level if, so it runs on every event: a skipped one would skip every
    job behind scope, since a skipped ancestor skips a job whose own if holds no status function. It reads no flag and needs no other job."""
    nightly_skip = all_jobs(text).get(NIGHTLY_SKIP_JOB)
    if nightly_skip is None:
        return [f"no {NIGHTLY_SKIP_JOB} job: a scheduled run has nothing to read"]
    problems = []
    if nightly_skip["if"] is not None:
        problems.append(f"{NIGHTLY_SKIP_JOB} if is {nightly_skip['if']}, want none: if it is skipped, every job behind scope skips")
    if not (nightly_skip["os"] or "").startswith("ubuntu"):
        problems.append(f"{NIGHTLY_SKIP_JOB} runs on {nightly_skip['os']}, want ubuntu")
    return problems


def skip_block_problems(text):
    """R61 part 3: the skip job's own block holds exactly read-only actions and contents, and a skip output that a step sets."""
    if NIGHTLY_SKIP_JOB not in all_jobs(text):
        return [f"no {NIGHTLY_SKIP_JOB} job: a scheduled run has nothing to read"]
    block = job_block(text, NIGHTLY_SKIP_JOB) or ""
    problems = []
    perms = re.search(r"^    permissions:[ \t]*(?:#[^\n]*)?\n((?:      \S[^\n]*\n)+)", block, re.M)
    got = dict(re.findall(r"^      (\w+):[ \t]*(\S+)", perms.group(1), re.M)) if perms else {}
    if got != {"actions": "read", "contents": "read"}:
        problems.append(f"{NIGHTLY_SKIP_JOB} permissions are {got}, want exactly actions: read and contents: read")
    if not re.search(r"^    outputs:[ \t]*(?:#[^\n]*)?\n      skip:[ \t]*\$\{\{[ \t]*steps\.[\w-]+\.outputs\.skip[ \t]*\}\}", block, re.M):
        problems.append(f"{NIGHTLY_SKIP_JOB} has no skip output that a step sets")
    return problems


def scope_waits_on_skip_jobs_problems(text):
    """R61 part 3: scope needs both skip jobs, and its if skips a scheduled run exactly when nightly-skip says skip. A skipped
    scope skips every job through needs; an unset or failed skip job reads '' and runs everything (unknown is not skip)."""
    sc = all_jobs(text).get("scope") or {}
    problems = []
    if scope_needs_of(text) != SCOPE_NEEDS:
        problems.append(f"scope needs {sorted(scope_needs_of(text))}, want {sorted(SCOPE_NEEDS)}: scope must wait on both skip jobs")
    expr = sc.get("if")
    if expr is None:
        return problems + ["scope has no if"]
    # A job whose needed job is skipped is skipped too, unless its if holds a status function at the top level. The truth table
    # below reads always() as true, so it cannot see this: a push, where the skip job is skipped, would skip scope and every job.
    if not any(c in ("always()", "!cancelled()") for c in top_level_conjuncts(expr)):
        problems.append("scope if has no top-level always() or !cancelled() conjunct: if the skip job is skipped, scope and every job skip")
    for event, draft, skip, runs in NIGHTLY_TRUTH:
        try:
            got = eval_if(expr, event, "true", draft=draft, nightly_skip=skip)
        except Exception as ex:
            return problems + [f"scope if is unreadable ({ex!r}): {expr}"]
        if got != runs:
            problems.append(f"scope on {event} (draft {draft}, skip output {skip!r}) runs {got}, want {runs}")
    return problems


def _pair_closes_at_end(e):
    """True when the `(` at index 0 of `e` closes at its last character, outside quotes: `(a) && (b)` does not."""
    depth, quoted = 0, False
    for i, ch in enumerate(e):
        if ch == "'":
            quoted = not quoted
        elif not quoted and ch == "(":
            depth += 1
        elif not quoted and ch == ")":
            depth -= 1
            if depth == 0:
                return i == len(e) - 1
    return False


def top_level_conjuncts(expr):
    """The `&&` parts of an `if:` at the top level: outside quotes and parentheses. A status function inside a quoted string or
    under an `||` is not one of them. A top-level `||` binds loosest: the whole expression is one part."""
    e = unwrap(expr) or ""
    while e.startswith("(") and e.endswith(")") and _pair_closes_at_end(e):  # one pair around all of the expression
        e = e[1:-1].strip()
    parts, depth, quoted, start, i = [], 0, False, 0, 0
    while i < len(e):
        ch = e[i]
        if ch == "'":
            quoted = not quoted
        elif not quoted:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif depth == 0 and e.startswith("||", i):
                return [e.strip()]
            elif depth == 0 and e.startswith("&&", i):
                parts.append(e[start:i].strip())
                start = i + 2
                i += 2
                continue
        i += 1
    return parts + [e[start:].strip()]


def top_level_disjuncts(expr):
    """The `||` parts of an `if:` at the top level: outside quotes and parentheses, read as top_level_conjuncts reads them. An `&&`
    binds tighter, so `a && b || c` gives `a && b` and `c`. An expression with no top-level `||` is one part."""
    e = unwrap(expr) or ""
    while e.startswith("(") and e.endswith(")") and _pair_closes_at_end(e):  # one pair around all of the expression
        e = e[1:-1].strip()
    parts, depth, quoted, start, i = [], 0, False, 0, 0
    while i < len(e):
        ch = e[i]
        if ch == "'":
            quoted = not quoted
        elif not quoted:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif depth == 0 and e.startswith("||", i):
                parts.append(e[start:i].strip())
                start = i + 2
                i += 2
                continue
        i += 1
    return parts + [e[start:].strip()]


class MacOnceByBatch(unittest.TestCase):
    """R61 on checks.yml. Each case reads the real file, so it is red until the change lands. The checker self-tests run on
    synthetic text and pass on any file: each defect below is the only flag."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_each_macos_job_is_daily_only_at_job_level(self):
        # Named failure: a macOS job's job-level if lets it run on a push or a pull_request, or keeps it off a schedule or a dispatch.
        self.assertEqual(macos_daily_problems(self.text), [])

    def test_a_macos_job_never_runs_on_a_push_a_merge_group_or_a_pull_request_whatever_its_flags(self):
        # Named failure: a macOS job starts on a push, on a merge_group (the merge queue is no daily run), or on a pull_request with any
        # scope flag and draft or ready (owner, 01:33 CST Nov 16).
        jobs = all_jobs(self.text)
        for name in MACOS_JOBS:
            expr = jobs.get(name, {}).get("if")
            self.assertIsNotNone(expr, f"{name} has no job-level if")
            for values in itertools.product(("true", "false"), repeat=3):
                vals = dict(zip(("shell_macos", "checks_macos", "sweep"), values))
                with self.subTest(job=name, flags=vals):
                    self.assertFalse(eval_with(expr, "push", vals), f"{name} runs on a push")
                    self.assertFalse(eval_with(expr, "merge_group", vals), f"{name} runs on a merge_group with flags {vals}: {expr}")
                    for draft in (False, True):
                        self.assertFalse(eval_with(expr, "pull_request", vals, draft=draft),
                                         f"{name} runs on a pull_request (draft {draft}) with flags {vals}: {expr}")

    def test_the_macos_jobs_run_on_a_schedule_and_a_dispatch(self):
        # Named failure: a macOS job is skipped on the daily schedule or on a dispatch, so the scheduled and the manual run never prove it.
        # Scope first: the workflow's triggers name both events, read from the text before the jobs.
        triggers = self.text.split("\njobs:", 1)[0]
        for event in ("schedule", "workflow_dispatch"):
            self.assertRegex(triggers, rf"(?m)^  {event}:", f"checks.yml has no {event} trigger")
        for name in MACOS_JOBS:
            with self.subTest(job=name):
                expr = all_jobs(self.text).get(name, {}).get("if")
                self.assertIsNotNone(expr, f"{name} has no job-level if")
                for event in ("schedule", "workflow_dispatch"):
                    self.assertTrue(eval_if(expr, event, "true"), f"{name} does not run on {event}")

    def test_checks_macos_runs_one_guard_slice_and_checks_macos_b_runs_none(self):
        # Named failure: checks-macos still runs a guard shard, or checks-macos-b still runs a guard step.
        self.assertEqual(macos_slice_problems(self.text), [])

    def test_the_nightly_skip_is_an_ubuntu_job_with_no_job_level_if(self):
        # Named failure: no skip job, or one with a job-level if, so it is skipped on a pull request and every job behind scope skips.
        self.assertEqual(skip_job_problems(self.text), [])

    def test_the_nightly_skip_holds_read_only_permissions_and_a_skip_output(self):
        # Named failure: the skip job can write, or has no skip output for scope to read.
        self.assertEqual(skip_block_problems(self.text), [])

    def test_scope_waits_on_the_skip_and_skips_a_scheduled_run_only_when_the_skip_says_skip(self):
        # Named failure: a scheduled run reruns a green main, or a skipped nightly-skip job skips a push or a red run.
        self.assertEqual(scope_waits_on_skip_jobs_problems(self.text), [])

    def test_checker_sees_the_push_guard_defects(self):
        # The control: a macOS job whose job-level if is daily only, with its scope condition in the steps, passes. Each defect is flagged.
        def job_text(name, if_):
            text = split_doc({name: ("macos-latest", [(MACOS_GUARD, MAC_CODE, None, {})])})
            return text.replace("    needs: scope\n", f"    needs: scope\n    if: ${{{{ {if_} }}}}\n", 1)

        expr = "github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'"
        self.assertEqual(job_check_problems("checks-macos", all_jobs(job_text("checks-macos", expr))["checks-macos"]), [])
        bad = {
            "a push-only guard": ("checks-macos", "github.event_name == 'push'"),
            "a pull-request-only guard": ("checks-macos", "github.event_name == 'pull_request'"),
            "a pull_request run with no flag": ("checks-macos", "github.event_name != 'push'"),
            # Re-pointed (owner page item 880, 11:53 CST Nov 15): the push guard on a Windows job is the new shape, so it is no defect.
            # The defect is the push guard on a job outside the R61 list, or a Windows job whose push guard also reads a flag.
            "the push guard on a job outside the R61 list": ("checks-rest", "github.event_name != 'push'"),
            "the push guard with a flag on a Windows job": ("checks-windows", "github.event_name != 'push' && needs.scope.outputs.checks_windows == 'true'"),
            "the scope skip without the push guard": ("checks-macos", "needs.scope.outputs.checks_macos == 'true' || needs.scope.outputs.sweep == 'true' || github.event_name != 'pull_request'"),
            "the push guard with checks_macos and no sweep": ("checks-macos", "github.event_name != 'push' && (needs.scope.outputs.checks_macos == 'true' || github.event_name != 'pull_request')"),
            "the push guard with a flag of another job": ("checks-macos", "github.event_name != 'push' && (needs.scope.outputs.checks_windows == 'true' || needs.scope.outputs.sweep == 'true' || github.event_name != 'pull_request')"),
            "the push guard reads the skip job": ("checks-macos", "github.event_name != 'push' && needs.nightly-skip.outputs.skip != 'true'"),
        }
        for label, (name, if_) in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(job_check_problems(name, all_jobs(job_text(name, if_))[name]), label)

    def test_checker_sees_the_nightly_skip_defects(self):
        # The control: an ubuntu skip job with no job-level if, read-only permissions and skip output passes, and so does
        # a scope that waits on it. Each defect below is flagged, and only the named defect.
        # Trailing comments on the if, the permissions and the outputs headers, and a # inside a quoted step, read as
        # text or as a comment as YAML does: none of them changes the answer.
        nightly_skip = ("  nightly-skip:\n    runs-on: ubuntu-latest\n"
                "    permissions:  # read-only\n      actions: read  # reads runs\n      contents: read\n"
                "    outputs:  # the gate's answer\n      skip: ${{ steps.decide.outputs.skip }}\n"
                "    steps:\n      - id: gate\n        run: echo \"skip=false # not a comment\" >> \"$GITHUB_OUTPUT\"\n")
        scope = ("  scope:\n    if: ${{ always() && needs.nightly-skip.outputs.skip != 'true' && needs.push-skip.outputs.skip != 'true' }}\n"
                 "    needs:\n      - nightly-skip\n      - push-skip\n    runs-on: ubuntu-latest\n    steps:\n"
                 "      - run: echo scope\n")
        self.assertEqual(skip_job_problems("jobs:\n" + nightly_skip), [])
        self.assertEqual(skip_block_problems("jobs:\n" + nightly_skip), [])
        self.assertEqual(scope_waits_on_skip_jobs_problems("jobs:\n" + scope + nightly_skip), [])
        # A scope that waits on nightly-skip alone is the defect this scope check names.
        self.assertTrue(scope_waits_on_skip_jobs_problems("jobs:\n" + scope.replace("    needs:\n      - nightly-skip\n      - push-skip\n",
                                                                                    "    needs:\n      - nightly-skip\n") + nightly_skip))
        # The control, with !cancelled() as the status function: it passes too.
        self.assertEqual(scope_waits_on_skip_jobs_problems("jobs:\n" + scope.replace("always()", "!cancelled()") + nightly_skip), [])
        skip_bad = {
            "the skip job skips on a pull request": nightly_skip.replace(
                "    runs-on:", "    if: ${{ github.event_name == 'schedule' }}  # the 03:17 run only\n    runs-on:", 1),
            "the skip job on macOS": nightly_skip.replace("ubuntu-latest", "macos-latest"),
        }
        for label, text in skip_bad.items():
            with self.subTest(defect=label):
                self.assertTrue(skip_job_problems("jobs:\n" + text), label)
        block_bad = {
            "contents write": nightly_skip.replace("contents: read", "contents: write"),
            "no skip output": nightly_skip.replace("    outputs:  # the gate's answer\n      skip: ${{ steps.decide.outputs.skip }}\n", ""),
        }
        for label, text in block_bad.items():
            with self.subTest(defect=label):
                self.assertTrue(skip_block_problems("jobs:\n" + text), label)
        scope_bad = {
            "scope does not wait on nightly-skip": scope.replace("      - nightly-skip\n", ""),
            "scope does not wait on push-skip": scope.replace("      - push-skip\n", ""),
            "scope ignores nightly-skip": scope.replace(" && needs.nightly-skip.outputs.skip != 'true'", ""),
            "a draft PR is skipped": scope.replace("always() && ", "always() && (github.event_name != 'pull_request' || !github.event.pull_request.draft) && ", 1),
            # R61 part 3 status function: without a top-level always() or !cancelled(), if the skip job is skipped, scope skips on push.
            "scope without a status function": scope.replace("always() && ", ""),
            "always() only inside a quoted string": scope.replace("always() && ", "'always()' && ", 1),
            "always() only under an or": scope.replace("always() && ", "(always() || github.event_name == 'push') && ", 1),
        }
        for label, text in scope_bad.items():
            with self.subTest(defect=label):
                self.assertTrue(scope_waits_on_skip_jobs_problems("jobs:\n" + text + nightly_skip), label)


def runs_on_event(expr, event, draft=False):
    """True when a job whose job-level if is `expr` runs on `event`. A job with no job-level if runs on every event. The push-off forms
    read no scope flag, so the flag reads false."""
    if expr is None:
        return True
    return eval_if(expr, event, "false", draft=draft)


class PushOffDaily(unittest.TestCase):
    """Owner page item 880 (11:53 CST Nov 15): a push starts no Windows job and no mutation job. Their job-level if is the push guard, and
    the daily scheduled run runs them. Each case reads the real checks.yml, so it is red until the change lands. The predicate cases
    below read synthetic ifs and pass on any file."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.jobs = all_jobs(self.text)

    def mutation_jobs(self):
        return sorted(n for n in self.jobs if n.startswith(MUTATE_JOB) or n == "mutation-report")

    def test_every_windows_job_and_mutation_job_is_on_the_push_off_list(self):
        # Named failure: a Windows or mutation job that is not on the list, so no case keeps it off a push.
        named = sorted(windows_jobs(self.text)) + self.mutation_jobs()
        self.assertTrue(named, "checks.yml has no Windows or mutation job to check")  # scope before the subject
        for name in named:
            with self.subTest(job=name):
                self.assertIn(name, PUSH_OFF_JOBS, f"{name} runs on Windows or is a mutation job and is not on the push-off list")

    def test_every_name_on_the_push_off_list_is_a_job_of_checks_yml(self):
        # Control, green on the old code: the list names the jobs the file has, so the cases below read real jobs.
        for name in PUSH_OFF_JOBS:
            with self.subTest(job=name):
                self.assertIn(name, self.jobs, f"the push-off list names {name}, which checks.yml does not have")

    def test_each_windows_and_mutation_job_has_the_push_guard_as_its_job_level_if(self):
        # Named failure: a Windows or mutation job with no job-level if, or one that is not the push guard, so a push starts its runner.
        for name in WINDOWS_PUSH_OFF_JOBS + MUTATE_PUSH_OFF_JOBS:
            with self.subTest(job=name):
                expr = self.jobs.get(name, {}).get("if")
                self.assertIsNotNone(expr, f"{name} has no job-level if, so a push starts its runner")
                # The records-only condition may join the push guard, so the push guard is read with that condition taken off.
                self.assertTrue(push_off_job_if(name, job_if_without_records(short_run_off(expr))), f"{name} job-level if is not the push guard: {expr}")

    def test_no_windows_or_mutation_job_starts_on_a_push(self):
        # Named failure: the job-level if reads a push as a run, so the job starts on every push to main.
        for name in WINDOWS_PUSH_OFF_JOBS + MUTATE_PUSH_OFF_JOBS:
            with self.subTest(job=name):
                self.assertFalse(runs_on_event(self.jobs.get(name, {}).get("if"), "push"), f"{name} starts on a push")

    def test_each_push_off_job_still_runs_on_a_schedule_and_on_a_dispatch(self):
        # Control, green on the old code: the daily scheduled run and a dispatch run every job the push skips, so none is lost.
        # Named failure: a push-off if that also skips the schedule, so the daily never runs the job.
        for name in WINDOWS_PUSH_OFF_JOBS + MUTATE_PUSH_OFF_JOBS:
            for event in ("schedule", "workflow_dispatch"):
                with self.subTest(job=name, event=event):
                    self.assertTrue(runs_on_event(self.jobs.get(name, {}).get("if"), event), f"{name} does not run on {event}")

    def test_each_push_off_job_still_runs_on_a_ready_pull_request_and_a_merge_group_except_a_windows_shard(self):
        # Ruling (owner, 21:19 CST Nov 24 2026): a ready pull request runs only the Windows-marked tests, so the shards of guard and
        # merge (PUSH_OFF_SHARDS) are off on it. Every other Windows and mutation job still runs. A merge queue run needs the same jobs as
        # a ready pull request (all-jobs-passed reads them), and no shard starts there either. Named failure: a shard starts on a ready
        # pull request or a merge_group, or a job that the ready run or the merge queue needs does not.
        for event in ("pull_request", "merge_group"):
            for name in WINDOWS_PUSH_OFF_JOBS + MUTATE_PUSH_OFF_JOBS:
                want = name not in PUSH_OFF_SHARDS
                with self.subTest(job=name, event=event):
                    self.assertEqual(runs_on_event(self.jobs.get(name, {}).get("if"), event), want,
                                     f"{name} runs on a {event}: {not want}, want {want}")

    def test_each_shard_keeps_the_draft_guard_beside_the_push_guard(self):
        # Named failure: a shard's job-level if drops the draft guard, so a draft pull request starts every shard. Control on the old file.
        for name in PUSH_OFF_SHARDS:
            with self.subTest(job=name):
                expr = self.jobs.get(name, {}).get("if")
                self.assertIsNotNone(expr, f"{name} has no job-level if, so a draft pull request starts it")
                self.assertFalse(runs_on_event(expr, "pull_request", draft=True), f"{name} runs on a draft pull request: {expr}")


class PushOffPredicates(unittest.TestCase):
    """The push-off predicates on synthetic ifs. Each defect below is the only thing that changes the answer."""

    def test_the_push_guard_alone_is_push_off(self):
        self.assertTrue(push_off_job_if("checks-windows", "github.event_name != 'push'"))
        self.assertTrue(push_off_job_if("checks-mutate-guard", "${{ github.event_name != 'push' }}"))

    def test_the_daily_only_shard_if_is_push_off_on_a_shard(self):
        # Ruling (owner, 21:19 CST Nov 24 2026): a shard's job-level if is daily only, so it is off on a pull_request too, draft or
        # ready. The R62 form (the push guard with the draft guard) lets a ready pull_request start a shard, so the ruling takes it out.
        # The merge queue is no daily run, so the daily-only if also names merge_group (SHARD_JOB_IF). The red for the form without it is
        # in the real-file cases (PushOffDaily), since these predicates are the test file's own helpers.
        expr = "${{ (github.event_name != 'pull_request' && github.event_name != 'push' && github.event_name != 'merge_group') }}"
        self.assertTrue(push_off_job_if("checks-windows-guard-2", expr))

    def test_a_push_guard_that_reads_a_flag_is_not_push_off(self):
        expr = "github.event_name != 'push' && needs.scope.outputs.checks_windows == 'true'"
        self.assertFalse(push_off_job_if("checks-windows", expr), "a push guard that reads a flag starts the job on a push when the flag is set")

    def test_a_push_only_guard_is_not_push_off(self):
        self.assertFalse(push_off_job_if("checks-windows", "github.event_name == 'push'"))

    def test_an_or_clause_that_drops_the_dispatch_run_is_not_push_off(self):
        # Named failure: the or-clause skips a dispatch run, so the daily's dispatch twin never runs the job.
        self.assertFalse(push_off_job_if("checks-windows", "github.event_name == 'schedule' || github.event_name == 'pull_request'"),
                         "an or-clause that skips a dispatch run is accepted as the push guard")

    def test_no_job_level_if_is_not_push_off(self):
        self.assertFalse(push_off_job_if("checks-windows", None))


FULL_SUITE_BASES = (GUARD_JOB, "checks-windows-merge", *WINDOWS_MERGE_PARTS, "checks-windows-rest")
PLATFORM_SWEEP_FLAG = {"macOS": "checks_macos", "Windows": "checks_windows_sweep"}


def full_suite_job(name):
    """True for a job of the full Windows suite: a guard or merge base or shard, or a rest job (R62)."""
    return (shard_base(name) or name) in FULL_SUITE_BASES or name.startswith("checks-windows-rest")


def step_label(st):
    """A step's name, else its action or run command, for a failure message."""
    return st.get("name") or st.get("uses") or key(st)


def runs_on(job, st, event, flag_value, draft):
    """True when a step of `job` runs on `event`, with every scope flag set to flag_value and the pull request's draft state.
    The job's own if counts, with the records-only condition taken off (job_if_without_records), so a shard's draft guard is read
    with its steps. The records-only skip is read by runs_with_condition, which sets it."""
    jif = job_if_without_records(short_run_off(job["if"]))  # the short-run clause is no flag: every flag here is one value, so it comes off too
    if jif is not None and not eval_if(jif, event, flag_value, draft=draft):
        return False
    expr = step_if(st)
    return expr is None or eval_if(expr, event, flag_value, draft=draft)


def runs_with_condition(job, st, event, flag_value, draft, skip_value):
    """runs_on with the records-only skip output set to `skip_value`. It reads the raw `if:` texts, since runs_on reads each step's
    condition with the records-only condition taken off."""
    def pin(raw):
        return None if raw is None else raw.replace("needs.scope.outputs.records_only_skip", repr(skip_value))
    if job["if"] is not None and not eval_if(pin(short_run_off(job["if"])), event, flag_value, draft=draft):
        return False
    expr = pin(st.get("if"))
    return expr is None or eval_if(expr, event, flag_value, draft=draft)


def eval_with(expr, event, values, default="false", draft=False, action=None):
    """eval_if with one value per scope flag: `values` maps a flag to its value, and every other flag reads `default`.
    `action` is the event's action (github.event.action), such as ready_for_review; an if: that reads it needs one."""
    return bool(eval_value(expr, event, default, draft=draft, values=values, action=action))


def runs_with_values(job, st, event, values, draft=False, action=None):
    """runs_on with one value per scope output (eval_with), the job's own if counted too. It reads the step's raw `if:`, so a
    records-only value in `values` counts."""
    if job["if"] is not None and not eval_with(job["if"], event, values, draft=draft, action=action):
        return False
    expr = st.get("if")
    return expr is None or eval_with(expr, event, values, draft=draft, action=action)


MAC_MUTATE_CMD = "python3 janitor/mutate_sweep.py"
WINDOWS_MUTATE_CMD = "python janitor/mutate_sweep.py"
SWEEP_MUTATE_VAR = "MUTATE_SHARD"


def sweep_mutation_problems(text):
    """No sliced run of the sweep mutation test passes as the whole. Windows: the command runs in the WINDOWS_SWEEP_MUTATION_JOBS and
    in no other job, and the step envs hold MUTATE_SHARD i/n for i in 1..n, each once, and nothing else. macOS: it runs once, whole,
    with no env (the Linux run is a LINUX_SUITES row). No job-level or workflow-level env sets a slice."""
    problems = []
    top = re.search(r"^env:[^\n]*\n((?:[ \t]+[^\n]*\n|[ \t]*\n)*)", text, re.M)
    if top and SWEEP_MUTATE_VAR in top.group(1):
        problems.append(f"the workflow-level env sets {SWEEP_MUTATE_VAR}")
    jobs = job_names(text)
    n = len(WINDOWS_SWEEP_MUTATION_JOBS)
    rows = ((WINDOWS_MUTATE_CMD, WINDOWS_SWEEP_MUTATION_JOBS, [{SWEEP_MUTATE_VAR: f"{i}/{n}"} for i in range(1, n + 1)]),
            (MAC_MUTATE_CMD, MACOS_SWEEP_JOBS, [{}]))
    for cmd, allowed, envs in rows:
        homes = split_homes(text, MACOS_JOBS if cmd == MAC_MUTATE_CMD else jobs, cmd)
        names = [job for job, _ in homes]
        problems += job_env_problems(text, names)
        want = sorted(allowed) if len(envs) > 1 else None
        if (want is not None and sorted(names) != want) or (want is None and (len(names) != 1 or names[0] not in allowed)):
            problems.append(f"{cmd!r} runs in {names}, want once in each of {list(allowed)}" if want else
                            f"{cmd!r} runs in {names}, want once in one of {list(allowed)}")
        got = sorted((step_env(st) for _, st in homes), key=repr)
        if got != sorted(envs, key=repr):
            problems.append(f"{cmd!r} step envs are {got}, want {envs}")
        problems += [f"{job}: the step runs {run_lines(st)}, want {cmd!r} alone" for job, st in homes if run_lines(st) != [cmd]]
    return problems


class SweepOnReadyPull(unittest.TestCase):
    """R62, "each suite once per batch, on the batch PR", on checks.yml. The two janitor sweep mutation steps (macOS and Windows)
    run on a ready pull_request, as they do on push, schedule and dispatch. Each case reads the real file."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def sweep_home(self, jobs, cmd):
        # Scope first: the step must be in exactly one of the jobs before its condition is read.
        homes = split_homes(self.text, jobs, cmd)
        self.assertEqual(len(homes), 1, f"{cmd!r} runs {len(homes)} times in {jobs}, want once")
        return homes[0]

    def sweep_steps(self):
        return [("macOS", MACOS_SWEEP_JOBS, MAC_MUTATE_CMD),
                *(("Windows", [job], WINDOWS_MUTATE_CMD) for job in WINDOWS_SWEEP_MUTATION_JOBS)]

    def test_the_macos_sweep_mutation_runs_on_a_ready_pull_request(self):
        # Named failure: the macOS sweep step's if still excludes pull_request, so a ready PR skips the mutation test.
        _, cmd_jobs, cmd = self.sweep_steps()[0]
        job, st = self.sweep_home(cmd_jobs, cmd)
        expr = unwrap(step_key(st, "if"))
        self.assertIsNotNone(expr, f"{job} sweep step has no if")
        self.assertTrue(eval_if(expr, "pull_request", "true"), f"{job} sweep step does not run on a ready pull_request: {expr}")

    def test_the_windows_sweep_mutation_runs_on_a_ready_pull_request(self):
        # Named failure: the Windows sweep step's if still excludes pull_request, so a ready PR skips the mutation test.
        for _, cmd_jobs, cmd in self.sweep_steps()[1:]:
            with self.subTest(job=cmd_jobs[0]):
                job, st = self.sweep_home(cmd_jobs, cmd)
                expr = unwrap(step_key(st, "if"))
                self.assertIsNotNone(expr, f"{job} sweep step has no if")
                self.assertTrue(eval_if(expr, "pull_request", "true"), f"{job} sweep step does not run on a ready pull_request: {expr}")

    def test_both_sweep_mutations_run_on_a_ready_pull_request_whatever_their_platform_flag_says(self):
        # Named failure: a sweep step is conditioned on its platform's scope flag, so a ready PR whose flag is false skips the mutation.
        for label, cmd_jobs, cmd in self.sweep_steps():
            flag = PLATFORM_SWEEP_FLAG[label]
            job, st = self.sweep_home(cmd_jobs, cmd)
            expr = unwrap(step_key(st, "if"))
            with self.subTest(job=job):
                self.assertTrue(eval_with(expr, "pull_request", {flag: "false", "sweep": "true"}),
                                f"{job} sweep step does not run on a ready pull_request when {flag} is false: {expr}")

    def test_both_sweep_mutations_still_run_on_push_schedule_and_dispatch(self):
        # Control, green on the old code: the change must keep the events the step already ran on.
        for label, cmd_jobs, cmd in self.sweep_steps():
            job, st = self.sweep_home(cmd_jobs, cmd)
            expr = unwrap(step_key(st, "if"))
            for event in ("push", "schedule", "workflow_dispatch"):
                with self.subTest(job=job, event=event):
                    self.assertTrue(eval_if(expr, event, "true"), f"{label} sweep step does not run on {event}: {expr}")

    def test_both_sweep_mutations_run_every_mutant_once_and_no_slice_passes_as_the_whole(self):
        # Named failure: a sliced mutation run reads as the whole run, so the mutants outside the slice are never run.
        a, b = WINDOWS_SWEEP_MUTATION_JOBS
        code = "needs.scope.outputs.sweep == 'true'"

        def half(value, cmd=WINDOWS_MUTATE_CMD):
            return ("windows-latest", [(cmd, code, None, {SWEEP_MUTATE_VAR: value} if value else {})])

        def doc(a_job=half("1/2"), b_job=half("2/2"), mac=half("", MAC_MUTATE_CMD), extra=()):
            linux = ("ubuntu-latest", [(MAC_MUTATE_CMD, code, None, {})])  # the Linux run, which LINUX_SUITES holds
            jobs = {a: a_job, "checks-rest": linux, "checks-macos-sweep": mac, **dict(extra)}
            if b_job:
                jobs[b] = b_job
            return split_doc(jobs)

        self.assertEqual(sweep_mutation_problems(doc()), [], "the two halves, and macOS whole")
        bad = {
            "a missing half": doc(b_job=None),
            "the same half twice": doc(b_job=half("1/2")),
            "a third job with the command": doc(extra=[("checks-windows-x", half("1/2"))]),
            "a half as the only run": doc(a_job=half("1/2"), b_job=None),
            "a half on Windows with no value": doc(b_job=half("")),
            "a value in the job env": doc().replace("    needs: scope\n", "    needs: scope\n    env:\n      MUTATE_SHARD: 1/2\n", 1),
            "a value in the workflow env": "env:\n  MUTATE_SHARD: 1/2\n" + doc(),
            "a slice on macOS": doc(mac=half("1/2", MAC_MUTATE_CMD)),
            "macOS missing": doc(mac=half("", "true")),
        }
        for label, text in bad.items():
            with self.subTest(defect=label):
                self.assertTrue(sweep_mutation_problems(text), label)
        # placement_problems counts the two halves as one run of the suite, and no other pair.
        def counted(text):
            return [p for p in placement_problems(text) if p.startswith(repr(WINDOWS_MUTATE_CMD))]

        self.assertEqual(counted(doc()), [], "the two halves read as the suite run twice")
        self.assertTrue(counted(doc(b_job=half("1/2"))), "the same half twice reads as one run of the suite")
        self.assertEqual(sweep_mutation_problems(self.text), [], "checks.yml")


class WindowsSweepJobs(unittest.TestCase):
    """One step per Windows sweep job: the janitor fixture suite and the mutation test each run in a job of their own (SWEEP_JOBS)."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.jobs = all_jobs(f.read())

    def test_each_windows_sweep_job_holds_one_step(self):
        # Named failure: a Windows sweep job runs both the fixture suite and the mutation test, so their two caps share one job.
        for job in (name for name in SWEEP_JOBS if name.startswith("checks-windows-sweep")):
            with self.subTest(job=job):
                self.assertIn(job, self.jobs, f"{job} is not a job in checks.yml")
                runs = [st.get("run") for st in self.jobs[job]["steps"] if st.get("run")]
                self.assertEqual(len(runs), 1, f"{job} runs {len(runs)} steps, want one: {runs}")

    def test_the_sweep_shard_jobs_differ_in_their_shard_value_alone(self):
        # Named failure: one shard's step carries another condition or command, so half of the sweep cases skip on a run where the rest run.
        base, count = WINDOWS_SWEEP_SHARDS[0], len(WINDOWS_SWEEP_SHARDS)
        same = lambda st: {k: v for k, v in st.items() if k not in ("name", "env", "with")}
        for i, name in enumerate(WINDOWS_SWEEP_SHARDS, 1):
            with self.subTest(job=name):
                self.assertIn(name, self.jobs, f"{name} is not a job in checks.yml")
                self.assertEqual(self.jobs[name]["if"], self.jobs[base]["if"], f"{name}: its job-level if is not {base}'s")
                self.assertEqual([same(st) for st in self.jobs[name]["steps"]], [same(st) for st in self.jobs[base]["steps"]],
                                 f"{name}: its steps are not {base}'s")
                suite = [st for st in self.jobs[name]["steps"] if st.get("run") == SHARD_CMD[base]]
                self.assertEqual([st.get("env") for st in suite], [{SHARD_VAR[base]: f"{i}/{count}"}], f"{name}: wrong shard value")
        # The two halves of the mutation test are alike in the same way; sweep_mutation_problems holds their values.
        first, second = WINDOWS_SWEEP_MUTATION_JOBS
        with self.subTest(job=second):
            self.assertIn(second, self.jobs, f"{second} is not a job in checks.yml")
            self.assertEqual(self.jobs[second]["if"], self.jobs[first]["if"], f"{second}: its job-level if is not {first}'s")
            self.assertEqual([same(st) for st in self.jobs[second]["steps"]], [same(st) for st in self.jobs[first]["steps"]],
                             f"{second}: its steps are not {first}'s")


class ReadyPullShards(unittest.TestCase):
    """checks.yml under R62, "each suite once per batch, on the batch PR", and its lean (the full Windows shards run on the ready
    pull_request, and the slices go). The scope job runs on a ready pull_request and waits on both skip outputs. The
    ReadyPullFullSuite class holds the step rules. Each case reads the real file."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_the_scope_job_runs_on_a_ready_pull_request_and_waits_on_both_skip_outputs(self):
        # Named failure: scope skips a ready PR, or runs a push or a scheduled run that its skip output says to skip.
        jobs = all_jobs(self.text)
        self.assertIn("scope", jobs, "no scope job")
        expr = jobs["scope"]["if"]
        self.assertIsNotNone(expr, "scope has no if")
        self.assertTrue(eval_if(expr, "pull_request", "true"), f"scope does not run on a ready pull_request: {expr}")
        self.assertFalse(eval_if(expr, "push", "true", push_skip="true"), f"scope runs when push-skip says skip: {expr}")
        self.assertFalse(eval_if(expr, "schedule", "true", nightly_skip="true"), f"scope runs when nightly-skip says skip: {expr}")
        self.assertTrue(eval_if(expr, "push", "true", push_skip=""), f"scope skips a push that push-skip leaves unset: {expr}")

    def test_a_shard_job_steps_carry_their_base_jobs_condition_text(self):
        # Named failure: a shard's steps carry a different condition from its base job's, so the two run on different events.
        # A text pin that R62 does not state: it holds under R62 because shards and bases change together.
        jobs = windows_jobs(self.text)
        shards = [n for n in jobs if shard_base(n) and n not in SWEEP_JOBS]  # WindowsSweepJobs holds the sweep shards to each other
        self.assertTrue(shards, "no Windows shard jobs")
        for name in shards:
            base = shard_base(name)
            with self.subTest(job=name):
                want = read_scope_condition(jobs[base])
                self.assertIsNotNone(want, f"{base} steps carry no one scope condition")
                self.assertEqual(read_scope_condition(jobs[name]), want, f"{name} scope condition is not {base}'s")
        # A shard's run steps end in the records-only condition, as its base job's do.
        self.assertEqual(condition_problems(self.text, shards), [], "a shard's run step does not end in the records-only condition")

    # Ruling (owner, 21:19 CST Nov 24 2026): a ready PR runs only the tests marked Windows-specific, so each
    # base job runs its slice step there. The R62 cases below asserted the slice gone; the ruling reverses that.
    def test_the_windows_guard_job_runs_one_windows_slice_step(self):
        # Named failure: checks-windows-guard has no windows-slice guard step, so a ready PR runs no Windows-marked guard case.
        jobs = windows_jobs(self.text)
        self.assertIn(GUARD_JOB, jobs, f"no {GUARD_JOB} job")
        keys = [key(st) for st in jobs[GUARD_JOB]["steps"]]
        self.assertEqual(keys.count(GUARD_SLICE), 1, f"{GUARD_JOB} runs {GUARD_SLICE!r} {keys.count(GUARD_SLICE)} times, want 1")

    def test_the_windows_merge_job_runs_one_windows_slice_step(self):
        # Named failure: checks-windows-merge has no windows-slice merge step, so a ready PR runs no Windows-marked merge case.
        jobs = windows_jobs(self.text)
        self.assertIn("checks-windows-merge", jobs, "no checks-windows-merge job")
        keys = [key(st) for st in jobs["checks-windows-merge"]["steps"]]
        self.assertEqual(keys.count(SLICE), 1, f"checks-windows-merge runs {SLICE!r} {keys.count(SLICE)} times, want 1")

    def test_each_windows_slice_host_job_keeps_its_slice_step(self):
        # Named failure: a base job that hosts a Windows slice no longer runs its slice step. The slice step is the claim here: the job's
        # time cap is held by the global scan in lint/test_checks_step_scope.py.
        jobs = windows_jobs(self.text)
        for name, slice_step in SLICE_OF.items():
            with self.subTest(job=name):
                self.assertIn(name, jobs, f"no {name} job")
                keys = [key(st) for st in jobs[name]["steps"]]
                self.assertEqual(keys.count(slice_step), 1, f"{name} runs {slice_step!r} {keys.count(slice_step)} times, want 1")

    def test_the_windows_slice_env_is_set_once_on_a_step_of_each_windows_base_job_and_nowhere_else(self):
        # Named failure: a windows-slice value is set on a job, on the workflow, on a shard, or on a second step, so a run carries it twice.
        # It reads the parsed step envs, and counts the mentions outside comments, so a comment cannot satisfy it.
        homes = sorted((name, var) for name, job in windows_jobs(self.text).items() for st in job["steps"]
                       for var, val in (st.get("env") or {}).items() if val == "windows-slice")
        self.assertEqual(homes, [(GUARD_JOB, "GUARD_TESTS"), ("checks-windows-merge", "MERGE_TESTS")],
                         "the windows-slice envs are not one per base job's slice step")
        mentions = sum(strip_comment(line).count("windows-slice") for line in self.text.splitlines())
        self.assertEqual(mentions, 2, f"windows-slice appears {mentions} times outside comments in checks.yml, want 2 (one per slice)")

    # Ruling (owner, 21:19 CST Nov 24 2026). Each reads the real checks.yml and the one home of the shard list (PUSH_OFF_SHARDS).
    def test_each_windows_shard_runs_on_schedule_and_dispatch_and_on_no_draft_ready_or_push_run(self):
        # Named failure: a shard starts on a push, a draft pull request or a ready pull request, so a PR runs the full suite again.
        jobs = all_jobs(self.text)
        for name in PUSH_OFF_SHARDS:
            self.assertIn(name, jobs, f"{name} is not a job of checks.yml")
            expr = jobs[name]["if"]
            self.assertIsNotNone(expr, f"{name} has no job-level if, so every event starts it")
            for event, draft, want in (("pull_request", True, False), ("pull_request", False, False), ("push", False, False),
                                       ("schedule", False, True), ("workflow_dispatch", False, True)):
                with self.subTest(job=name, event=event, draft=draft):
                    got = eval_with(expr, event, {"records_only_skip": "false"}, draft=draft)
                    self.assertEqual(got, want, f"{name} on {event} (draft {draft}) runs {got}, want {want}: {expr}")

    def test_each_windows_base_job_runs_its_full_step_on_schedule_and_its_slice_on_a_ready_pull_request(self):
        # Named failure: a base job's full step runs on a ready pull request (its cases run twice), or its slice runs on a schedule.
        # Named failure: a queue run runs the merge job's full git-half part 1 and not its Windows-marked slice.
        jobs = windows_jobs(self.text)
        for base in (GUARD_JOB, "checks-windows-merge"):
            self.assertIn(base, jobs, f"no {base} job")
            job = jobs[base]
            fulls = [st for st in job["steps"] if key(st) == SHARD_CMD[base]]
            slices = [st for st in job["steps"] if key(st) == SLICE_OF[base]]
            self.assertEqual(len(fulls), 1, f"{base} has {len(fulls)} full-suite steps, want 1")
            self.assertEqual(len(slices), 1, f"{base} has {len(slices)} windows-slice steps, want 1")
            values = flags_in(job["if"], *[st.get("if") for st in job["steps"]])
            values["records_only_skip"] = "false"
            with self.subTest(job=base, step="full"):
                self.assertFalse(runs_with_values(job, fulls[0], "pull_request", values),
                                 f"{base} full-suite step runs on a ready pull_request: {fulls[0].get('if')}")
                self.assertTrue(runs_with_values(job, fulls[0], "schedule", values),
                                f"{base} full-suite step does not run on schedule: {fulls[0].get('if')}")
            with self.subTest(job=base, step="slice"):
                self.assertTrue(runs_with_values(job, slices[0], "pull_request", values),
                                f"{base} windows-slice step does not run on a ready pull_request: {slices[0].get('if')}")
                self.assertFalse(runs_with_values(job, slices[0], "schedule", values),
                                 f"{base} windows-slice step runs on schedule: {slices[0].get('if')}")
            if base != "checks-windows-merge":
                continue
            with self.subTest(job=base, step="slice on a queue run"):
                self.assertTrue(runs_with_values(job, slices[0], "merge_group", values),
                                f"{base} windows-slice step does not run on a queue run: {slices[0].get('if')}")
            with self.subTest(job=base, step="full on a queue run"):
                self.assertFalse(runs_with_values(job, fulls[0], "merge_group", values),
                                 f"{base} full-suite step runs on a queue run: {fulls[0].get('if')}")

    def test_a_queue_run_runs_only_the_listed_whole_file_steps_of_the_windows_merge_job(self):
        # Named failure: a split of merge/test_merge.py gives a new file a step that a queue run starts, so unmarked cases that ran on the
        # daily alone make each queue run longer. The daily runs every whole-file step, listed or not.
        jobs = windows_jobs(self.text)
        names = ("checks-windows-merge", *WINDOWS_MERGE_PARTS)
        for name in names:
            self.assertIn(name, jobs, f"no {name} job")
        # The base job holds other run steps (its slice and launcher steps), so only its listed ones are read. Every run step of a
        # part is a whole-file step, so a new file that no list names is read too.
        steps = [(name, st) for name in names for st in jobs[name]["steps"]
                 if "run" in st and (name in WINDOWS_MERGE_PARTS or key(st) in FULL_OFF_READY_PR[name])]
        self.assertEqual(set(QUEUE_WHOLE_FILES) - {key(st) for _, st in steps}, set(), "a listed step is no whole-file step of these jobs")
        for name, st in steps:
            job = jobs[name]
            values = flags_in(job["if"], *[s.get("if") for s in job["steps"]])
            values["records_only_skip"] = "false"
            with self.subTest(job=name, step=key(st)):
                self.assertEqual(runs_with_values(job, st, "merge_group", values), key(st) in QUEUE_WHOLE_FILES,
                                 f"a queue run and QUEUE_WHOLE_FILES disagree on {key(st)}: {st.get('if')}")
                self.assertTrue(runs_with_values(job, st, "schedule", values), f"the daily does not run {key(st)}: {st.get('if')}")

    def test_the_long_windows_merge_suites_are_split_over_the_merge_jobs(self):
        # Named failure: the merge suites run one after another on one job again, so the queue waits for their sum.
        jobs = windows_jobs(self.text)
        long = {"python merge/test_merge_review_read.py",
                "python merge/test_merge_queue.py",
                "python merge/test_merge_audit_prs.py",
                "python merge/test_merge_pr_ledger.py",
                WINDOWS_MAIN_RUN_CMD}
        held = {name: long & {key(st) for st in job["steps"]} for name, job in jobs.items()}
        self.assertEqual(long - set().union(*held.values()), set(), "scope: these long merge suites run in no Windows job")
        self.assertEqual([name for name, found in held.items() if found == long], [], "one job holds every long merge suite")
        parts = sorted(name for name in jobs if name.startswith("checks-windows-merge-") and not shard_base(name))
        self.assertEqual(parts, sorted(WINDOWS_MERGE_PARTS), "the Windows merge part jobs are not WINDOWS_MERGE_PARTS")

    def test_a_ready_pull_request_starts_the_seven_windows_jobs_and_no_shard(self):
        # Named failure: a daily-only shard starts on a ready pull_request. The expected set is every Windows job less those shards (a
        # queue shard starts like its base job and skips its full step), so the failure names each job the run would start beyond it.
        jobs = all_jobs(self.text)
        windows = sorted(windows_jobs(self.text))
        self.assertTrue(windows, "checks.yml has no Windows job")
        values = flags_in(*[jobs[n]["if"] for n in windows])
        values["records_only_skip"] = "false"
        started = sorted(n for n in windows if jobs[n]["if"] is None or eval_with(jobs[n]["if"], "pull_request", values))
        self.assertEqual(started, sorted(set(windows) - set(PUSH_OFF_SHARDS)),
                         f"a ready pull_request starts {len(started)} Windows jobs, want every one but the daily-only shards")


SLICE_OF = {GUARD_JOB: GUARD_SLICE, "checks-windows-merge": SLICE}  # the slice step key of each Windows base job (owner, 21:19 Nov 24)


def flags_in(*exprs):
    """Every scope output the expressions name, each set to true: the most permissive read of each job's own ifs. The short-run output is no
    test flag, so it is left out: it stays at its default, which reads the short-run clause as not taken."""
    return {flag: "true" for expr in exprs if expr for flag in re.findall(r"needs\.scope\.outputs\.(\w+)", expr) if flag != SHORT_RUN_OUTPUT}


class ReadyPullFullSuite(unittest.TestCase):
    """R62, "each suite once per batch, on the batch PR", with its lean: a ready pull_request runs the Windows merge and rest suites
    when their own scope flag is set. The guard shards run there when windows_guard is set (the
    guard-inputs gate). A draft pull_request with no flag set runs none of their steps, and a shard's draft guard stays on its job.
    Push, schedule and dispatch keep their flag rules. Each case reads the real file."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.jobs = windows_jobs(self.text)

    def suite_jobs(self):
        # Scope first: the bases R62 names must exist before any of their steps is read.
        names = [n for n in self.jobs if full_suite_job(n)]
        for base in FULL_SUITE_BASES:
            self.assertIn(base, names, f"no {base} job in the full Windows suite")
        return names

    # R62 re-pointed for windows_guard: the owner granted the narrowing (waiting-page item 901 a, 18:20 CST Nov 15). Re-pointed again for
    # Ruling (owner, 21:19 CST Nov 24 2026): a ready pull_request runs only the Windows-marked slice, not the full step.
    def test_a_ready_pull_request_with_each_suite_flag_set_runs_the_slice_and_no_full_step_or_shard_step(self):
        # Named failure: a ready pull_request runs a base job's full step next to its slice (the cases run twice), or a shard step, or
        # a step conditioned on a scope flag other than its own, or on code. The guard shards read windows_guard, and the merge and rest
        # suites read their own flag (SUITE_FLAG), so this case sets each one true; the sibling case below sets the guard's false.
        # The records-only condition is the one a ready pull_request does not meet: with it shut, no run step runs.
        for name in self.suite_jobs():
            job = self.jobs[name]
            base = shard_base(name) or name
            for st in job["steps"]:
                if base == GUARD_JOB:
                    values = {"windows_guard": "true"}
                else:
                    values = {rest_flag(name, key(st)): "true"} if name in SUITE_FLAG else {}
                if shard_base(name) and name not in QUEUE_SHARDS:
                    want = False  # a daily-only shard is off on a ready pull_request at job level (owner, 21:19 CST Nov 24 2026)
                elif base in SHARD_CMD and key(st) in (SHARD_CMD[base], *WINDOWS_SHARDED_CMDS):
                    want = False  # the full steps are off on a ready pull_request; the slice step runs there instead (owner, 21:19)
                elif base in FULL_OFF_READY_PR and key(st) in FULL_OFF_READY_PR[base]:
                    want = False  # the audit and queue cases' whole-file steps: no slice mark covers them, so a ready pull_request runs none of them
                else:
                    want = True
                with self.subTest(job=name, step=step_label(st)):
                    self.assertEqual(runs_with_values(job, st, "pull_request", values), want,
                                     f"{name} step {step_label(st)!r} runs on a ready pull_request: want {want} with {values or 'no flag set'}")
                if want and "run" in st:
                    with self.subTest(job=name, step=step_label(st), condition="shut"):
                        self.assertFalse(runs_with_values(job, st, "pull_request", dict(values, records_only_skip="true")),
                                         f"{name} step {step_label(st)!r} runs on a ready pull_request with the records-only condition shut")

    def test_a_docs_only_ready_pull_request_runs_no_guard_step_past_the_base_checkout_and_setup(self):
        # Ruling (owner, 21:19 CST Nov 24 2026). With windows_guard false, the base job's slice and full
        # step are off, its checkout and setup still run, and no guard shard runs at all on a ready pull_request (job level).
        # Named failure on the R62 file: a guard shard's checkout or step runs on a ready pull_request, so the shard runs its cases.
        for name in self.suite_jobs():
            if (shard_base(name) or name) != GUARD_JOB:
                continue
            job = self.jobs[name]
            for st in job["steps"]:
                with self.subTest(job=name, step=step_label(st)):
                    runs = runs_with_values(job, st, "pull_request", {"windows_guard": "false"})
                    if (shard_base(name) and name not in QUEUE_SHARDS) or "run" in st:
                        self.assertFalse(runs, f"{name} step {step_label(st)!r} runs on a ready pull_request with windows_guard false")
                    else:
                        self.assertTrue(runs, f"{name} step {step_label(st)!r} is a checkout or setup step and does not run on a ready PR")

    def test_a_shard_job_skips_a_draft_pull_request_and_a_ready_one_at_job_level(self):
        # Ruling (owner, 21:19 CST Nov 24 2026): a shard runs on schedule and dispatch only, so a ready pull_request skips it at
        # job level too. Named failure: a shard's job-level if lets a ready pull_request start it.
        for name in self.suite_jobs():
            if shard_base(name) is None or name in QUEUE_SHARDS:  # a queue shard starts like its base job
                continue
            expr = short_run_off(self.jobs[name]["if"])
            with self.subTest(job=name):
                self.assertIsNotNone(expr, f"{name} has no job-level if, so a draft pull_request starts its shard")
                self.assertFalse(eval_if(expr, "pull_request", "true", draft=True), f"{name} runs on a draft pull_request: {expr}")
                self.assertFalse(eval_if(expr, "pull_request", "false", draft=False), f"{name} runs on a ready pull_request: {expr}")

    def test_no_step_of_a_full_suite_job_runs_on_a_draft_pull_request_with_no_flag_set(self):
        # Control, green on the old code: a draft with every flag false runs no suite step, so the R62 change must keep that.
        for name in self.suite_jobs():
            job = self.jobs[name]
            for st in job["steps"]:
                with self.subTest(job=name, step=step_label(st)):
                    self.assertFalse(runs_on(job, st, "pull_request", "false", draft=True),
                                     f"{name} step {step_label(st)!r} runs on a draft pull_request with no scope flag set")

    def test_the_full_suite_steps_run_on_schedule_and_dispatch_and_not_on_a_push_with_every_flag_set(self):
        # Re-pointed (owner page item 880, 11:53 CST Nov 15): a push starts no Windows job, so no full suite step runs on a push. The
        # daily schedule and a dispatch still run every step with every flag set. Named failure on the old file: a step runs on a push.
        # Ruling (owner, 21:19 CST Nov 24 2026): the slice step is the ready-PR step, so it is off on a schedule and a dispatch, and
        # each base job's full step still runs there. Named failure: a slice step runs on the daily, so the daily runs the cases twice.
        for base, slice_key in SLICE_OF.items():
            with self.subTest(job=base):
                count = sum(key(st) == slice_key for st in self.jobs[base]["steps"])
                self.assertEqual(count, 1, f"{base} has {count} windows-slice steps, want 1: the daily has no slice step to keep off")
        for name in self.suite_jobs():
            job = self.jobs[name]
            for st in job["steps"]:
                is_slice = key(st) in SLICE_OF.values()
                for event in ("push", "schedule", "workflow_dispatch"):
                    with self.subTest(job=name, step=step_label(st), event=event):
                        if event == "push" and name in PUSH_OFF_JOBS:
                            self.assertFalse(runs_on(job, st, event, "true", draft=False),
                                             f"{name} step {step_label(st)!r} runs on a push, which item 880 takes off the push path")
                        elif is_slice:
                            self.assertFalse(runs_on(job, st, event, "true", draft=False),
                                             f"{name} step {step_label(st)!r} runs on {event}: the slice is the ready-PR step only")
                        else:
                            self.assertTrue(runs_on(job, st, event, "true", draft=False),
                                            f"{name} step {step_label(st)!r} does not run on {event} with every flag set")


class TopLevelOr(unittest.TestCase):
    def test_an_or_in_parens_or_quotes_is_not_top_level(self):
        self.assertFalse(top_level_or("(a == 'x||y') && (b || c)"))
        self.assertFalse(top_level_or("a == 'x(' && (b || c)"))  # a paren inside quotes opens no group

    def test_an_or_after_a_quoted_paren_is_top_level(self):
        self.assertTrue(top_level_or("a == 'x(' || b"))  # the or sits after the quoted paren, outside it
        self.assertTrue(top_level_or("(a) && b || c"))

    def test_a_lone_quote_makes_the_rest_unreadable(self):
        self.assertTrue(top_level_or("a == 'Don't' && b"))  # the quote after Don never closes: unreadable, so True
        self.assertTrue(top_level_or("a == 'x' && b == 'y"))


class ScanCases(unittest.TestCase):
    """The line scanner's cases: a comment opener inside quotes is text, a lone quote in text is text, a paren inside
    quotes does not close the scope condition, and a line in a block body is not a key."""

    def test_a_comment_opener_inside_quotes_is_text(self):
        self.assertEqual(yaml_scalar("'a # b' # note"), "a # b")
        self.assertEqual(yaml_scalar('"x #y" # z'), "x #y")
        self.assertEqual(yaml_scalar("${{ x == '#' }}"), "${{ x == '#' }}")
        self.assertEqual(yaml_scalar("# only a comment"), "")

    def test_a_lone_quote_in_text_is_text(self):
        self.assertEqual(yaml_scalar("echo Don't # note"), "echo Don't")
        self.assertEqual(yaml_scalar("Don't"), "Don't")

    def test_a_paren_inside_quotes_does_not_close_the_scope_condition(self):
        self.assertEqual(paren_prefix("(a == ')') && !cancelled()"), "a == ')'")
        self.assertIsNone(paren_prefix("a == 'x' && !cancelled()"))

    def test_a_block_body_line_is_not_a_key(self):
        text = ("jobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - name: body\n        run: |\n"
                "          # if: not a key\n          needs: not a key\n          echo \"Don't # stop\"\n"
                "        if: ${{ needs.scope.outputs.code == 'true' }}\n")
        job = all_jobs(text)["a"]
        self.assertIsNone(job["if"])
        self.assertIsNone(job["needs"])
        self.assertEqual(step_if(job["steps"][0]), "needs.scope.outputs.code == 'true'")


# Mod and map-skill tests: one step in each of the jobs checks-rest (Linux), checks-windows and checks-macos, on
# the `mods` scope flag. The step runs .github/scripts/mod-tests.sh with no argument, and that script is the
# one home of both suites. A copy of either suite in a run step would drift, so no step may hold one. The
# script finds every *.test.mjs and *.test.js file under mods/ except node_modules, so a new mods/<name>/
# joins with no edit here. It carries the exit code of every file: a failing first or last file fails it.
# The checker self-tests (ModTestStepChecker) run on synthetic text and pass now: they show each defect is
# seen. MOD_SCRIPT_NAME marks the step that runs the script.
MOD_FLAG = "mods"
MOD_JOBS = ["checks-rest", "checks-windows", "checks-macos"]
MOD_SCRIPT_NAME = "mod-tests.sh"
MOD_CMD = "bash .github/scripts/mod-tests.sh"
MOD_SCRIPT = os.environ.get("MOD_TESTS_SH") or os.path.join(HERE, "..", ".github", "scripts", MOD_SCRIPT_NAME)
CHECKOUT =re.compile(r"^(?:      - |        )uses:[ \t]*actions/checkout@", re.M)
# A copy of either suite in a run command: the mod glob, a bare `node --test`, or the skill folder.
INLINE_COPY = re.compile(r"\*\.test\.m?js|\bnode\s+--test\s*$|plain-english-map")


def mod_steps(text, job):
    """The steps of one job whose run names the mod-test script."""
    return [st for st in step_blocks(job_block(text, job)) if MOD_SCRIPT_NAME in (run_body(st) or "")]


def mods_scope_problems(text):
    """The scope job must export the mods output. Without it needs.scope.outputs.mods is empty and the step never runs."""
    scope = job_block(text, "scope") or ""
    if not re.search(r"^      mods:[ \t]*\$\{\{[ \t]*steps\.scope\.outputs\.mods[ \t]*\}\}[ \t]*$", scope, re.M):
        return ["scope job does not export the mods output"]
    return []


def job_mod_step_problems(text, job):
    """Pins on the one mod-test step of one job. [] when the step is right."""
    homes = mod_steps(text, job)
    if len(homes) != 1:
        return [f"{job}: {len(homes)} steps run {MOD_SCRIPT_NAME}, want 1"]
    st = homes[0]
    steps = [s for s in step_blocks(job_block(text, job)) if not is_wait_step(s)]
    i = steps.index(st)
    problems = []
    cond = unwrap(step_key(st, "if")) or ""
    scope_condition = paren_prefix(cond)  # the job's scope condition is checked with the job; the event may read there, not in the step
    own = cond[len(f"({scope_condition}) && "):] if scope_condition is not None else cond
    if "!cancelled()" not in cond:
        problems.append(f"{job}: mod step if lacks !cancelled(): {cond}")
    if f"needs.scope.outputs.{MOD_FLAG} == 'true'" not in cond:
        problems.append(f"{job}: mod step if does not read needs.scope.outputs.{MOD_FLAG}: {cond}")
    if "github.event_name" in own:
        problems.append(f"{job}: mod step if reads the event; the {MOD_FLAG} flag alone decides: {cond}")
    if step_key(st, "shell") != "bash":
        problems.append(f"{job}: mod step shell is {step_key(st, 'shell')}, want bash")
    if step_key(st, "continue-on-error") is not None:
        problems.append(f"{job}: mod step sets continue-on-error, which swallows the exit code")
    body = (run_body(st) or "").strip()
    if body != MOD_CMD:
        problems.append(f"{job}: mod step runs {body!r}, want {MOD_CMD!r} with no argument")
    checkout = [j for j, s in enumerate(steps) if CHECKOUT.search(s)]
    if not checkout or checkout[0] > i:
        problems.append(f"{job}: no actions/checkout before the mod step")
    if i != len(steps) - 1:
        problems.append(f"{job}: mod step is not the last step")
    return problems


def mods_step_problems(text):
    """Pins on the mod-test step of each job in MOD_JOBS, and no inline copy of either suite anywhere."""
    problems = []
    for job in MOD_JOBS:
        problems += job_mod_step_problems(text, job)
    problems += [f"a run step holds a copy of a mod or map-skill suite: {c!r}"
                 for c in run_commands(text) if INLINE_COPY.search(c)]
    return problems


def mods_problems(text):
    return mods_scope_problems(text) + mods_step_problems(text)


def script_problems(script):
    """Pins on the script's text. A pipe or `|| true` hides a failing file's exit code. Comment lines and
    `case` patterns (`mods|skill)`) are not pipes."""
    code = [re.sub(r"^\s*[\w|\"'*-]+\)", "", ln) for ln in script.splitlines() if not ln.lstrip().startswith("#")]
    body = "\n".join(code)
    problems = []
    if re.search(r"(?<!\|)\|(?!\|)", body):
        problems.append("mod script pipes a command: the pipe takes the last command's exit code")
    if re.search(r"\|\|\s*(?:true|:)(?!\w)", body):
        problems.append("mod script ends a command with || true or || :")
    return problems


class ScriptRun:
    """What one run of the mod script left: exit code, merged output, and the npm calls its shim saw."""
    def __init__(self, rc, out, npm):
        self.rc, self.out, self.npm = rc, out, npm


def run_mod_script(arg, files, dirs=(), find_exit=None, cwd=".", script=None):
    """Run the script file in a scratch repo, with `arg` (None for no argument). files maps a path to True
    (passes), False (fails), or the source text to write as is. dirs are empty folders to make. find_exit, when set, puts a `find` first on
    PATH that runs the real find and then exits with that code, as a find does that meets an error after it
    listed files. An `npm` shim records its arguments, so no run reaches the network. cwd is a repo-relative
    folder to start in."""
    with tempfile.TemporaryDirectory() as root:
        work = os.path.join(root, "repo")
        shim = os.path.join(root, "shim")
        os.makedirs(shim)
        for d in (*dirs, cwd, ".github/scripts"):
            os.makedirs(os.path.join(work, d), exist_ok=True)
        calls = os.path.join(root, "npm.log")
        shims = {"npm": f'#!/bin/sh\necho "$@" >> "{calls}"\nexit 0\n'}
        if find_exit is not None:
            shims["find"] = f'#!/bin/sh\n"{shutil.which("find")}" "$@"\nexit {find_exit}\n'
        for name, body in shims.items():
            with open(os.path.join(shim, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(body)
            os.chmod(os.path.join(shim, name), 0o755)
        env = dict(os.environ, PATH=shim + os.pathsep + os.environ["PATH"])
        for rel, ok in files.items():
            full = os.path.join(work, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            text = ok if isinstance(ok, str) else ("// fixture\n" if ok else 'throw new Error("planted failure");\n')
            with open(full, "w", encoding="utf-8") as f:
                f.write(text)
        target = os.path.join(work, ".github", "scripts", MOD_SCRIPT_NAME)
        shutil.copyfile(script or MOD_SCRIPT, target)
        r = subprocess.run([shutil.which("bash"), "--noprofile", "--norc", target.replace("\\", "/")] + ([arg] if arg is not None else []),
                           cwd=os.path.join(work, cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=300, env=env)
        npm = open(calls, encoding="utf-8").read().splitlines() if os.path.exists(calls) else []
        return ScriptRun(r.returncode, r.stdout, npm)


SKILL_OK = {"skills/plain-english-map/tests/ok.test.mjs": True}
NPM_CI = "ci --ignore-scripts --no-audit --no-fund"
# A mod test that reads its input, as a test that reads stdin does: it takes every line the loop has left.
STDIN_READER = 'import { readFileSync } from "node:fs";\nreadFileSync(0, "utf8");\n'


class ModTestStep(unittest.TestCase):
    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_the_scope_job_exports_the_mods_flag(self):
        self.assertEqual(mods_scope_problems(self.text), [])

    def test_each_of_the_three_jobs_runs_the_script_in_one_pinned_step(self):
        for job in MOD_JOBS:
            with self.subTest(job=job):
                self.assertEqual(job_mod_step_problems(self.text, job), [])

    def test_no_run_step_holds_a_copy_of_either_suite(self):
        copies = [c for c in run_commands(self.text) if INLINE_COPY.search(c)]
        self.assertEqual(copies, [])

    def test_main_config_requires_first_proof_and_mods_adds_no_name(self):
        """Ruling own-merge-on-lint-pass: main's stamp pins merge.requiredChecks "first-proof", so a local confirm needs a proof of the head
        (decision merge-needs-current-base). The mod step adds no name to that pin, so a name added there would show as a list."""
        with open(MERGE_CONFIG, encoding="utf-8") as f:
            required = json.load(f)["merge"]["requiredChecks"]
        self.assertEqual(required, "first-proof", 'main\'s stamp must pin requiredChecks "first-proof" (decision merge-needs-current-base)')


@unittest.skipUnless(shutil.which("bash") and shutil.which("node") and shutil.which("find"), "needs bash, node and find on PATH")
class ModTestScript(unittest.TestCase):
    def setUp(self):
        self.assertTrue(os.path.exists(MOD_SCRIPT), f"{MOD_SCRIPT} is missing, so no job runs a mod test")

    def test_the_script_text_has_no_pipe_and_no_or_true(self):
        with open(MOD_SCRIPT, encoding="utf-8") as f:
            self.assertEqual(script_problems(f.read()), [])

    def test_the_script_fails_when_any_mod_test_fails(self):
        cases = [
            ("all pass", {"mods/a/a.test.mjs": True, "mods/b/b.test.mjs": True}, True),
            ("first file fails", {"mods/a/first.test.mjs": False, "mods/b/b.test.mjs": True}, False),
            ("last file fails, in a new mod", {"mods/a/a.test.mjs": True, "mods/zz-new/last.test.mjs": False}, False),
            ("nested tests/ file fails", {"mods/a/a.test.mjs": True, "mods/a/tests/b.test.mjs": False}, False),
            ("*.test.js file fails", {"mods/a/a.test.mjs": True, "mods/a/c.test.js": False}, False),
            # Control: a dependency's own test under node_modules is not ours to run.
            ("node_modules test fails", {"mods/a/a.test.mjs": True, "mods/a/node_modules/dep/d.test.js": False}, True),
        ]
        for label, files, ok in cases:
            with self.subTest(case=label):
                r = run_mod_script("mods", files)
                self.assertEqual(r.rc == 0, ok, f"{label}: exit {r.rc}\n{r.out}")

    def test_a_mod_test_that_reads_stdin_does_not_hide_the_files_after_it(self):
        # Named cause: phase_mods feeds the file list on the loop's stdin, so a file that reads stdin takes the lines
        # after it, and the loop ends before the failing file runs. find does not sort, so the script's own list order
        # sets the roles: the reader first, the failing file second, a passing file third.
        names = ["mods/a/a.test.mjs", "mods/b/b.test.mjs", "mods/c/c.test.mjs"]
        probe = run_mod_script("list", {**SKILL_OK, **{name: True for name in names}})
        self.assertEqual(probe.rc, 0, probe.out)
        listed = [line for line in probe.out.splitlines() if line in names]
        self.assertEqual(len(listed), 3, "list does not name the three fixture files:\n" + probe.out)
        for label, first in (("file reads stdin", STDIN_READER), ("control: first file reads no stdin", True)):
            with self.subTest(case=label):
                r = run_mod_script("mods", {listed[0]: first, listed[1]: False, listed[2]: True})
                self.assertIn("planted failure", r.out, f"{label}: the failing second file did not run\n{r.out}")
                self.assertNotEqual(r.rc, 0, f"{label}: the phase exited 0 although the second file fails\n{r.out}")

    def test_the_script_fails_when_it_finds_no_test_or_find_errors(self):
        """`done < <(find ...)` drops find's exit code, and an empty loop exits 0 with nothing run."""
        ok = {"mods/a/a.test.mjs": True}
        cases = [
            ("mods/ is missing", {}, (), None),
            ("mods/ is empty", {}, ("mods",), None),
            ("mods/ holds no test file", {"mods/a/readme.md": True}, (), None),
            ("only a node_modules test file", {"mods/a/node_modules/dep/d.test.js": True}, (), None),
            ("find exits 2 after it listed a passing file", ok, (), 2),
        ]
        for label, files, dirs, find_exit in cases:
            with self.subTest(case=label):
                r = run_mod_script("mods", files, dirs, find_exit)
                self.assertNotEqual(r.rc, 0, f"{label}: the script exited 0\n{r.out}")
        self.assertEqual(run_mod_script("mods", ok).rc, 0)  # control: one passing file and a clean find pass

    def test_the_script_prints_the_file_count_before_it_runs_them(self):
        files = {"mods/a/a.test.mjs": True, "mods/a/tests/b.test.mjs": True, "mods/c/c.test.js": False,
                 "mods/a/node_modules/dep/d.test.js": True, "mods/a/readme.md": True}
        r = run_mod_script("mods", files)
        lines = r.out.splitlines()
        self.assertIn("mod tests: 3 files", lines, r.out)
        self.assertLess(r.out.index("mod tests: 3 files"), r.out.index("planted failure"), "the count came after a run")

    def test_the_script_runs_from_the_repo_root_whatever_the_cwd(self):
        r = run_mod_script("mods", {"mods/a/a.test.mjs": True}, cwd="mods/a")
        self.assertEqual(r.rc, 0, r.out)
        self.assertIn("mod tests: 1 files", r.out.splitlines())

    def test_an_unknown_argument_exits_2_and_runs_nothing(self):
        for arg in ("bogus", "all", "--help", "MODS"):
            with self.subTest(arg=arg):
                r = run_mod_script(arg, dict(SKILL_OK, **{"mods/a/a.test.mjs": True}))
                self.assertEqual(r.rc, 2, r.out)
                self.assertEqual(r.npm, [])
                self.assertNotIn("mod tests:", r.out)

    def test_the_mods_argument_runs_phase_one_only(self):
        r = run_mod_script("mods", dict(SKILL_OK, **{"mods/a/a.test.mjs": True}))
        self.assertEqual((r.rc, r.npm), (0, []), r.out)

    def test_the_skill_argument_runs_phase_two_only(self):
        # A failing mod file must not matter: phase one does not run.
        r = run_mod_script("skill", dict(SKILL_OK, **{"mods/a/a.test.mjs": False}))
        self.assertEqual(r.rc, 0, r.out)
        self.assertEqual(r.npm, [NPM_CI])
        self.assertNotIn("mod tests:", r.out)

    def test_the_skill_phase_fails_when_a_skill_test_fails(self):
        r = run_mod_script("skill", {"skills/plain-english-map/tests/bad.test.mjs": False})
        self.assertNotEqual(r.rc, 0, r.out)

    def test_no_argument_runs_both_phases_and_phase_two_runs_after_a_phase_one_failure(self):
        mods_ok, mods_bad = {"mods/a/a.test.mjs": True}, {"mods/a/a.test.mjs": False}
        skill_bad = {"skills/plain-english-map/tests/bad.test.mjs": False}
        cases = [
            ("both pass", dict(SKILL_OK, **mods_ok), True),
            ("phase one fails", dict(SKILL_OK, **mods_bad), False),
            ("phase two fails", dict(skill_bad, **mods_ok), False),
            ("both fail", dict(skill_bad, **mods_bad), False),
        ]
        for label, files, ok in cases:
            with self.subTest(case=label):
                r = run_mod_script(None, files)
                self.assertEqual(r.rc == 0, ok, f"{label}: exit {r.rc}\n{r.out}")
                self.assertEqual(r.npm, [NPM_CI], f"{label}: phase two did not run, or ran twice")
                self.assertIn("mod tests: 1 files", r.out.splitlines())


MOD_CHECKOUT = ("      - uses: actions/checkout@08c6903cd8c0fde910a37f88322edcfb5dd907a8 # v5.0.0\n"
                "        with:\n          fetch-depth: 0\n\n")
MOD_STEP = ("      - name: Mod and map-skill tests\n"
            "        if: ${{ !cancelled() && needs.scope.outputs.mods == 'true' }}\n"
            "        shell: bash\n"
            f"        run: {MOD_CMD}\n")
MOD_SCRIPT_TEXT = ("#!/usr/bin/env bash\n"
                   "# Phase one.\n"
                   "case \"${1:-}\" in\n"
                   "  mods|skill|\"\") ;;\n"
                   "  *) exit 2 ;;\n"
                   "esac\n"
                   "list=$(find mods -name node_modules -prune -o -name '*.test.mjs' -print) || exit 1\n"
                   "fail=0\n"
                   "while IFS= read -r f; do\n"
                   "  node \"$f\" || fail=1\n"
                   "done <<< \"$list\"\n"
                   "exit \"$fail\"\n")


def mod_doc(steps=None, extra=None, checkout=True, scope_out=True):
    """A synthetic checks fragment: the three jobs, each with a checkout, then its steps. `steps` maps a job to
    its step text (default MOD_STEP). `extra` maps a job to a step added after the mod step."""
    steps, extra = steps or {}, extra or {}
    scope = "      mods: ${{ steps.scope.outputs.mods }}\n" if scope_out else "      code: ${{ steps.scope.outputs.code }}\n"
    jobs = "".join(f"  {j}:\n    runs-on: ubuntu-latest\n    needs: scope\n    steps:\n"
                   + (MOD_CHECKOUT if checkout else "") + steps.get(j, MOD_STEP) + extra.get(j, "")
                   for j in MOD_JOBS)
    return "jobs:\n  scope:\n    outputs:\n" + scope + jobs + "  pointer-windows:\n    runs-on: windows-latest\n    steps:\n      - run: echo\n"


def only(job, body):
    """The steps argument of mod_doc that changes one job's mod step."""
    return {job: body}


class ModTestStepChecker(unittest.TestCase):
    def test_the_checker_passes_the_right_step(self):
        self.assertEqual(mods_problems(mod_doc()), [])

    def test_the_checker_sees_each_defect(self):
        inline_glob = ("      - name: Mod tests\n        run: |\n"
                       "          find mods -name '*.test.mjs' -print\n")
        inline_skill = "      - name: Skill\n        run: |\n          cd skills/plain-english-map/tests\n          node --test\n"
        defects = {
            "no step in checks-rest": mod_doc(steps=only("checks-rest", "")),
            "step missing from checks-windows": mod_doc(steps=only("checks-windows", "")),
            "step missing from checks-macos": mod_doc(steps=only("checks-macos", "")),
            "step passes an argument": mod_doc(steps=only("checks-macos", MOD_STEP.replace(".sh\n", ".sh mods\n"))),
            "step passes skill": mod_doc(steps=only("checks-rest", MOD_STEP.replace(".sh\n", ".sh skill\n"))),
            "step calls another script": mod_doc(steps=only("checks-rest", MOD_STEP.replace("mod-tests.sh", "mod-tests.sh; echo"))),
            "two steps in one job": mod_doc(steps=only("checks-windows", MOD_STEP + MOD_STEP)),
            "inline copy of the mod glob in checks-rest": mod_doc(extra={"checks-rest": inline_glob}),
            "inline copy of the mod glob in checks-windows": mod_doc(extra={"checks-windows": inline_glob}),
            "inline copy of the skill run": mod_doc(extra={"checks-rest": inline_skill}),
            "old mod step kept beside the new one": mod_doc(steps=only("checks-rest", inline_glob + MOD_STEP)),
            "wrong flag": mod_doc(steps=only("checks-windows", MOD_STEP.replace("outputs.mods", "outputs.code"))),
            "no !cancelled()": mod_doc(steps=only("checks-macos", MOD_STEP.replace("!cancelled() && ", ""))),
            "reads the event": mod_doc(steps=only("checks-rest", MOD_STEP.replace("== 'true' }}", "== 'true' && github.event_name != 'pull_request' }}"))),
            "no shell": mod_doc(steps=only("checks-windows", MOD_STEP.replace("        shell: bash\n", ""))),
            "shell sh": mod_doc(steps=only("checks-macos", MOD_STEP.replace("shell: bash", "shell: sh"))),
            "shell pwsh": mod_doc(steps=only("checks-windows", MOD_STEP.replace("shell: bash", "shell: pwsh"))),
            "continue-on-error": mod_doc(steps=only("checks-rest", MOD_STEP.replace("        shell: bash\n", "        shell: bash\n        continue-on-error: true\n"))),
            "no checkout": mod_doc(checkout=False),
            "a step after the mod step": mod_doc(extra={"checks-macos": "      - run: echo\n"}),
            "scope lacks the mods output": mod_doc(scope_out=False),
        }
        for label, doc in defects.items():
            with self.subTest(defect=label):
                self.assertTrue(mods_problems(doc), label)

    def test_each_defect_names_its_job(self):
        for job in MOD_JOBS:
            with self.subTest(job=job):
                problems = mods_step_problems(mod_doc(steps=only(job, "")))
                self.assertEqual([p.split(":")[0] for p in problems], [job], problems)

    def test_the_checker_misreads_no_comment_or_block_scalar(self):
        # Rows: a comment that names the script is no step, and a `run: |` block that holds only the script line is
        # the step. Named failure: a commented-out step reads as present, or a block step as absent.
        commented = "      # run: bash .github/scripts/mod-tests.sh\n"
        self.assertTrue(mods_step_problems(mod_doc(steps=only("checks-rest", commented))))
        block = MOD_STEP.replace(f"run: {MOD_CMD}\n", f"run: |\n          {MOD_CMD}\n")
        self.assertEqual(mods_step_problems(mod_doc(steps=only("checks-rest", block))), [])
        trailing = mod_doc(extra={"checks-rest": "      # find mods -name '*.test.mjs'\n"})
        self.assertEqual(mods_step_problems(trailing), [])  # a comment line is not a run

    def test_the_script_checker_sees_each_defect(self):
        self.assertEqual(script_problems(MOD_SCRIPT_TEXT), [])  # control: case patterns and || are no pipe
        defects = {
            "pipe": MOD_SCRIPT_TEXT.replace('node "$f" || fail=1', 'node "$f" | tail -1'),
            "or true": MOD_SCRIPT_TEXT.replace("|| fail=1", "|| true"),
            "or colon": MOD_SCRIPT_TEXT.replace("|| fail=1", "|| :"),
            "pipe after a case pattern line": MOD_SCRIPT_TEXT.replace("exit 2 ;;", "echo x | cat ;;"),
        }
        for label, text in defects.items():
            with self.subTest(defect=label):
                self.assertTrue(script_problems(text), label)
        commented = MOD_SCRIPT_TEXT + "# node a | tail -1 || true\n"
        self.assertEqual(script_problems(commented), [])  # a comment line is not code


# ---- every test file runs in a CI step. A test file that no run step names never fails a pull
# request, so its red stays invisible. Failure classes: (a) product, a test file has no run line in
# checks.yml; (b) test, this parser misreads a run line (a comment, a quote, a block scalar); (c) stale,
# a test file was renamed or removed and its run line was not. Scope: the tracked files whose basename
# matches TEST_FILE. Tracked only, because a file git does not track, or a copy under node_modules, is
# not a suite CI runs. A `_test_` name is a helper (lint/_test_git.py) and never matches. mutate_*.py is
# not a suite (mutate_shared.py is plumbing). The mod and map-skill tests are not listed by name: COLLECTOR
# prints them, and a file it prints counts as covered only when a run step is exactly MOD_CMD, since that
# step is what runs them.
REPO = os.path.normpath(os.path.join(HERE, ".."))
COLLECTOR = MOD_CMD.split()[-1]  # the path MOD_CMD runs, so the collector's path has one home
TEST_FILE = re.compile(r"^(?:test_.*\.(?:py|sh|mjs)|.*\.test\.(?:mjs|js|ps1))$")


def strip_comment(text):
    """`text` up to a `#` that opens a shell comment: at the start, or after a space, outside quotes. A quote opens
    only at the start of a word, so the apostrophe in `don't` is text and a `#` after it still opens a comment."""
    quote = ""
    for i, ch in enumerate(text):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'" and (i == 0 or text[i - 1] in " \t(=:"):
            quote = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i]
    return text


# A block scalar head: `|` or `>`, then an optional indent digit and chomping sign, then an optional comment.
BLOCK_HEAD = re.compile(r"^[|>][0-9+-]*(?:[ \t]+#.*)?$")
RUN_KEY = re.compile(r"^(\s*)(- )?run:[ \t]*(.*)$")


def run_commands(text):
    """Each shell command a workflow runs: a one-line `run:` value, and each line of a block scalar
    under `run:`. A block holds the lines indented deeper than its key, so a sibling key (`env:`) ends
    it. A comment line, or a trailing comment, is not a command."""
    commands, block = [], None  # block: the column of the open run key
    for line in text.splitlines():
        body = line.strip()
        column = len(line) - len(line.lstrip(" "))
        if block is not None and body and column <= block:
            block = None
        if block is not None:
            commands.append(strip_comment(body))
            continue
        found = RUN_KEY.match(line)
        if not found:
            continue
        key_column = len(found.group(1)) + (2 if found.group(2) else 0)  # `- run:` keys sit after the dash
        value = found.group(3).strip()
        if BLOCK_HEAD.match(value):
            block = key_column
        else:
            commands.append(strip_comment(value))
    return commands


# A run step may name a path with a `./` or `$VAR/` (or `${VAR}/`) prefix. The prefix is dropped first.
# A folder in front of the path (`hooks/lint/test_x.py`) still names another file.
PATH_PREFIX = re.compile(r"(?<![\w.$/-])(?:\./|\$\{?\w+\}?/)")


def names_path(commands, path):
    """True when a command names `path` as a whole word, after a path prefix is dropped.
    `test_x_stop.py` does not name `test_x.py`, and `hooks/lint/test_x.py` does not name `lint/test_x.py`."""
    pattern = re.compile(r"(?<![\w./-])" + re.escape(path) + r"(?![\w./-])")
    return any(pattern.search(PATH_PREFIX.sub("", command)) for command in commands)


def find_test_files(root):
    """Repo-relative posix paths of the tracked test files under `root`, sorted. git lists the paths, so an
    untracked file is not a test. A folder that is not a git repo fails the read and raises, so it never reads
    as holding no tests."""
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True, stdout=subprocess.PIPE).stdout
    paths = [p for p in listed.decode("utf-8").split("\0") if p]
    return sorted(p for p in paths if TEST_FILE.match(p.split("/")[-1]))


def runs_collector(commands):
    """True when a run step is exactly the collector's command. `list`, `mods` and an echo of the command run something else."""
    return any(command.strip() == MOD_CMD for command in commands)


def collected_files(root):
    """The files the collector prints for `list` in `root`, one repo-relative path per line. A nonzero exit raises,
    so a collector that fails cannot read as an empty list."""
    run = subprocess.run([shutil.which("bash") or "bash", COLLECTOR, "list"], cwd=root,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if run.returncode != 0:
        raise RuntimeError("%s list exits %d: %s" % (COLLECTOR, run.returncode, run.stderr.strip()))
    return [line for line in run.stdout.splitlines() if line]


class CiCoverage(unittest.TestCase):
    def test_every_test_file_runs_in_a_ci_step(self):
        with open(CHECKS, encoding="utf-8") as handle:
            commands = run_commands(gating_text(handle.read()))
        collected = set(collected_files(REPO)) if runs_collector(commands) else set()
        missing = [p for p in find_test_files(REPO) if p not in collected and not names_path(commands, p)]
        # No rename remedy: a `_test_` name is outside the scope, so a rename would hide a real test from this check.
        self.assertEqual(missing, [], "no run step in checks.yml covers: " + ", ".join(missing)
                         + ". Add a run step in .github/workflows/checks.yml.")

    def test_a_comment_line_is_not_a_run(self):
        # Rows: a comment line, a trailing comment, and a comment line inside a block. Named failure: a
        # commented-out suite counted as run, so CI looks covered when it is not.
        cases = [
            ("comment line", "      - run: echo\n      # run: python3 lint/test_x.py\n"),
            ("trailing comment", "      - run: echo  # python3 lint/test_x.py\n"),
            ("comment line in a block", "      - run: |\n          echo start\n          # python3 lint/test_x.py\n"),
            ("comment after a lone quote", "      - run: echo don't  # python3 lint/test_x.py\n"),
        ]
        for case, text in cases:
            with self.subTest(case):
                self.assertFalse(names_path(run_commands(text), "lint/test_x.py"))

    def test_a_hash_inside_quotes_is_not_a_comment(self):
        text = '      - run: echo "a # b" && python3 lint/test_x.py\n'
        self.assertTrue(names_path(run_commands(text), "lint/test_x.py"))

    def test_a_lone_quote_does_not_hide_a_run(self):
        # Rows: a lone quote in a run keeps the run, and a lone quote in a step name is not a run.
        # Named failure: a quote hides a suite or fakes one.
        cases = [
            ("quote in a run", "      - run: echo don't && python3 lint/test_x.py\n", True),
            ("quote in a name", "      - name: Don't skip lint/test_x.py\n", False),
        ]
        for case, text, runs in cases:
            with self.subTest(case):
                self.assertEqual(bool(names_path(run_commands(text), "lint/test_x.py")), runs)

    def test_a_block_scalar_line_is_a_run(self):
        text = "      - run: |\n          echo start\n          python3 lint/test_x.py\n"
        self.assertTrue(names_path(run_commands(text), "lint/test_x.py"))

    def test_a_block_ends_at_the_next_step(self):
        text = ("      - run: |\n          echo\n"
                "      - name: lint/test_x.py\n"
                "      - run: python3 lint/test_y.py\n")
        commands = run_commands(text)
        self.assertFalse(names_path(commands, "lint/test_x.py"))
        self.assertTrue(names_path(commands, "lint/test_y.py"))

    def test_a_longer_or_deeper_name_does_not_cover_a_shorter_one(self):
        text = "      - run: python3 lint/test_x_stop.py\n      - run: python3 mylint/test_x.py\n"
        self.assertFalse(names_path(run_commands(text), "lint/test_x.py"))

    def test_a_chomping_block_indicator_is_a_block(self):
        # Heads "| # c" and ">- # c": a trailing comment after the indicator still opens a block.
        # Named failure: a block run is missed.
        for head in ("|-", ">-", "|+", "| # c", ">- # c"):
            with self.subTest(head=head):
                text = "      - run: %s\n          echo start\n          python3 lint/test_x.py\n" % head
                self.assertTrue(names_path(run_commands(text), "lint/test_x.py"))

    def test_a_dot_slash_path_is_a_run(self):
        text = "      - run: python3 ./lint/test_x.py\n"
        self.assertTrue(names_path(run_commands(text), "lint/test_x.py"))

    def test_a_workspace_variable_path_is_a_run(self):
        for path in ("$GITHUB_WORKSPACE/lint/test_x.py", "${GITHUB_WORKSPACE}/lint/test_x.py"):
            with self.subTest(path=path):
                text = "      - run: python3 %s\n" % path
                self.assertTrue(names_path(run_commands(text), "lint/test_x.py"))

    def test_a_sibling_key_ends_a_run_block(self):
        text = ("      - run: |\n          echo start\n"
                "        env:\n          MERGE_TESTS: lint/test_x.py\n")
        self.assertFalse(names_path(run_commands(text), "lint/test_x.py"))

    def test_a_path_under_another_folder_is_not_a_run(self):
        for path in ("hooks/lint/test_x.py", "$GITHUB_WORKSPACE/hooks/lint/test_x.py"):
            with self.subTest(path=path):
                text = "      - run: python3 %s\n" % path
                self.assertFalse(names_path(run_commands(text), "lint/test_x.py"))

    def test_an_unreadable_folder_fails_the_scan(self):
        with self.assertRaises(OSError):
            find_test_files(os.path.join(HERE, "no-such-folder-for-the-scan"))


# ---- CI coverage cases on fixture repos. Each case runs the real CiCoverage case on a fixture: the module globals
# REPO and CHECKS are swapped for the fixture folder and its checks.yml, and the case reads what that run says.
# So a case tests the real scan, not a copy of it. The scan must read REPO and CHECKS at call time.

RUN_FOLDER = None  # set by setUpModule, so an import makes no folder
ENV_PATCH = None


def setUpModule():
    global RUN_FOLDER, ENV_PATCH
    import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
    RUN_FOLDER = _test_temp.run_folder()
    # A git hook sets these. A fixture git would then write the real index. The patch restores os.environ after the run.
    ENV_PATCH = mock.patch.dict(os.environ)
    ENV_PATCH.start()
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        os.environ.pop(name, None)


def tearDownModule():
    if ENV_PATCH:
        ENV_PATCH.stop()
    if RUN_FOLDER and os.path.isdir(RUN_FOLDER):
        sys.path.insert(0, os.path.join(HERE, "..", "testing"))
        import tracked_tree  # noqa: E402  test-temp-standard: teardown removes the run folder (testing/tracked_tree.py)
        tracked_tree.rm_tree(RUN_FOLDER)


def write_file(root, rel, text):
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def checks_yml(*jobs):
    """checks.yml text, in the layout lint/workflow_steps.py reads. A job is (name, runs-on, steps), or (name, runs-on,
    steps, job keys): job keys are lines such as `if: false`, at 4 spaces. A step is a run command, or a list of its
    lines: the first line is the step's first key, on the `      - ` line, and the rest are keys at 8 spaces."""
    text = "jobs:\n"
    for name, runs_on, steps, *rest in jobs:
        text += "  %s:\n    runs-on: %s\n" % (name, runs_on)
        text += "".join("    %s\n" % key for key in (rest[0] if rest else ()))
        text += "    steps:\n"
        for step in steps:
            lines = step if isinstance(step, list) else ["run: %s" % step]
            text += "      - %s\n" % lines[0] + "".join("        %s\n" % line for line in lines[1:])
    return text


def collector_stub(paths, exit_code):
    """A stand-in for .github/scripts/mod-tests.sh: `list` prints `paths`, then exits `exit_code`."""
    lines = "".join("printf '%%s\\n' %s\n" % shlex.quote(path) for path in paths)
    return '#!/usr/bin/env bash\nif [ "${1:-}" = list ]; then\n%sexit %d\nfi\nexit 0\n' % (lines, exit_code)


def make_repo(tracked=(), untracked=(), checks="", collected=(), collector_exit=0, git=True):
    """A fixture repo in a new folder of this run. `tracked` paths are git-added, `untracked` paths are on disk
    only, and each file holds one line. `checks` is .github/workflows/checks.yml. With git False the folder is no
    repo. Returns the folder."""
    root = tempfile.mkdtemp(prefix="cov-", dir=RUN_FOLDER)
    for rel in (*tracked, *untracked):
        write_file(root, rel, "fixture\n")
    write_file(root, ".github/workflows/checks.yml", checks)
    write_file(root, ".github/scripts/mod-tests.sh", collector_stub(collected, collector_exit))
    if git:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if tracked:
            subprocess.run(["git", "add", "--"] + list(tracked), cwd=root, check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return root


def scan(root):
    """The real CiCoverage case run on fixture `root`: None when it passes, else the error it raised."""
    checks = os.path.join(root, ".github", "workflows", "checks.yml")
    with mock.patch.dict(globals(), {"REPO": root, "CHECKS": checks}):
        try:
            CiCoverage("test_every_test_file_runs_in_a_ci_step").test_every_test_file_runs_in_a_ci_step()
        except Exception as error:  # the gap report is an AssertionError; a failed collector raises its own error
            return error
    return None


def gap_text(root):
    """The gap report on fixture `root`, "" when the case passes. An error that is not a gap report is raised."""
    error = scan(root)
    if error is None:
        return ""
    if isinstance(error, AssertionError):
        return str(error)
    raise error


TEST_FILE_CHECKS = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_ok.py"]))  # names one test file
COLLECTED = ("mods/a/x.test.mjs", "skills/plain-english-map/tests/y.test.mjs")


class CiCoverageScope(unittest.TestCase):
    def test_tracked_js_and_mjs_test_files_are_reported(self):
        # Named cause: the scope reads only test_*.py, test_*.sh and *.test.ps1, so a JS test file is missed.
        text = gap_text(make_repo(tracked=["lint/test_ok.py", "lint/test_x.mjs", "lib/y.test.mjs", "lib/z.test.js"],
                                  checks=TEST_FILE_CHECKS))
        for path in ("lint/test_x.mjs", "lib/y.test.mjs", "lib/z.test.js"):
            with self.subTest(path=path):
                self.assertIn(path, text, "a tracked test file with no run line is not reported")
        self.assertNotIn("lint/test_ok.py", text, "a test file that a run step names is reported")

    def test_an_untracked_test_file_is_not_reported(self):
        # Named cause: the scan walks the disk, so a test file that git does not track counts.
        text = gap_text(make_repo(tracked=["lint/test_ok.py"], untracked=["lint/test_y.py"], checks=TEST_FILE_CHECKS))
        self.assertNotIn("lint/test_y.py", text, "an untracked test file is reported: the scan read the disk, not git")

    def test_a_js_file_under_untracked_node_modules_is_not_reported(self):
        text = gap_text(make_repo(tracked=["lint/test_ok.py", "lib/a.test.js"],
                                  untracked=["node_modules/pkg/b.test.js"], checks=TEST_FILE_CHECKS))
        with self.subTest("tracked"):
            self.assertIn("lib/a.test.js", text, "a tracked *.test.js with no run line is not reported")
        with self.subTest("untracked"):
            self.assertNotIn("node_modules/pkg/b.test.js", text,
                             "a *.test.js under an untracked node_modules is reported")

    def test_a_helper_named_with_an_underscore_is_not_reported(self):
        # A `_test_` name is a helper (lint/_test_git.py). The test-file row shows the scope is live, so the
        # helper rows cannot pass on a scan that reads nothing.
        helpers = ["lint/_test_helper.py", "lint/_test_helper.mjs", "lint/_test_git.mjs"]
        text = gap_text(make_repo(tracked=["lint/test_ok.py", "lint/test_x.mjs"] + helpers, checks=TEST_FILE_CHECKS))
        with self.subTest("test file"):
            self.assertIn("lint/test_x.mjs", text, "a tracked test_*.mjs with no run line is not reported")
        for helper in helpers:
            with self.subTest(helper=helper):
                self.assertNotIn(helper, text, "a helper named _test_* is reported as a test")

    def test_an_empty_git_repo_lists_no_test_files(self):
        # The empty state. Splitting git's empty output must not give one blank name.
        self.assertEqual(find_test_files(make_repo(checks=TEST_FILE_CHECKS)), [],
                         "an empty git repo lists a file it does not track")

    def test_a_name_with_a_space_or_non_ascii_comes_back_exact(self):
        # Without -z, git quotes such a name and the scan no longer matches the file.
        names = ["lint/test_my file.py", "lint/test_caf\u00e9.py"]
        self.assertEqual(find_test_files(make_repo(tracked=names, checks=TEST_FILE_CHECKS)), sorted(names),
                         "a tracked name with a space or a non-ASCII character came back altered")

    def test_a_non_git_folder_raises(self):
        # Named cause: the scan lists tracked files through git, so a folder that is no repo must fail the read.
        root = make_repo(untracked=["lint/test_x.py"], git=False)
        probe = subprocess.run(["git", "rev-parse"], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertNotEqual(probe.returncode, 0, "the fixture folder is inside a git repo, so the case proves nothing")
        try:
            found = find_test_files(root)
        except (OSError, subprocess.CalledProcessError):
            return
        self.fail("find_test_files listed %s for a folder that is not a git repo; it must raise" % found)

    def test_a_file_named_only_in_a_windows_job_is_covered(self):
        checks = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_ok.py"]),
                            ("checks-windows", "windows-latest", ["python lint/test_win.py"]))
        text = gap_text(make_repo(tracked=["lint/test_ok.py", "lint/test_win.py"], checks=checks))
        self.assertNotIn("lint/test_win.py", text, "a file that only a windows-latest job names is reported")

    def test_the_gap_report_names_the_run_step_and_no_rename(self):
        # Named failure: the report offers a rename to `_test_<name>`. A `_test_` name is outside the scope, so the
        # rename hides a real test from the check.
        text = gap_text(make_repo(tracked=["lint/test_x.py"], checks=TEST_FILE_CHECKS))
        with self.subTest("file"):
            self.assertIn("lint/test_x.py", text, "an unnamed test file is not reported")
        with self.subTest("add a run step"):
            self.assertIn("run step", text, "the gap report does not name the add-a-run-step remedy")
        with self.subTest("no rename"):
            self.assertNotIn("rename", text, "the gap report offers a rename, which hides a real test from the scope")
        with self.subTest("no _test_ name"):
            self.assertNotIn("_test_", text, "the gap report names a _test_ file, which the scope does not read")

    def test_a_test_dot_file_gets_a_run_step_remedy_only(self):
        # Named failure: the report offers a rename to _test_<name> for a `.test.*` file. That name still matches the
        # scope, so the rename would not clear the gap.
        text = gap_text(make_repo(tracked=["lint/test_ok.py", "lib/_test_x.test.mjs"], checks=TEST_FILE_CHECKS))
        with self.subTest("file"):
            self.assertIn("lib/_test_x.test.mjs", text, "a tracked .test.mjs with no run line is not reported")
        with self.subTest("run step"):
            self.assertIn("run step", text, "the gap report does not name the run-step remedy")
        with self.subTest("no rename"):
            self.assertNotIn("rename", text, "the gap report offers a rename for a .test.* file, which stays in scope")


# The sentinel is tracked and named by no run step, so every gating fixture reports it. Its report shows the scan read the
# fixture, and that is checked before any assert on GATING_FILE (P7: assert the scope before the subject).
GAP_SENTINEL = "lint/test_gap.py"
GATING_FILE = "lint/test_x.py"


class CiCoverageGating(unittest.TestCase):
    """A step or job that cannot fail a pull request does not count its file as covered. Each row runs the real scan."""

    def assert_gap(self, checks, reported, cause):
        text = gap_text(make_repo(tracked=[GAP_SENTINEL, GATING_FILE], checks=checks))
        self.assertIn(GAP_SENTINEL, text, "the scan did not report the unnamed sentinel, so it read no fixture")
        if reported:
            self.assertIn(GATING_FILE, text, cause)
        else:
            self.assertNotIn(GATING_FILE, text, cause)

    def test_a_gating_step_is_reported(self):
        # Rows: a step with continue-on-error: true, or a `${{ true }}` form (the spacing varies), or an always-false if:,
        # with the key below or on the dash line.
        rows = [
            ("continue-on-error: true", ["run: python3 lint/test_x.py", "continue-on-error: true"]),
            ("continue-on-error: ${{ true }}", ["run: python3 lint/test_x.py", "continue-on-error: ${{ true }}"]),
            ("continue-on-error: ${{true}}", ["run: python3 lint/test_x.py", "continue-on-error: ${{true}}"]),
            ("if: false", ["run: python3 lint/test_x.py", "if: false"]),
            ("if: ${{ false }}", ["run: python3 lint/test_x.py", "if: ${{ false }}"]),
            ("if: false on the dash line", ["if: false", "run: python3 lint/test_x.py"]),
        ]
        for label, step in rows:
            with self.subTest(label):
                checks = checks_yml(("checks", "ubuntu-latest", [step]))
                self.assert_gap(checks, True, "the only step naming lint/test_x.py has %s, which cannot fail a pull "
                                "request, yet the file counts as covered" % label)

    def test_a_gating_job_is_reported(self):
        # Rows: the job holding the only step that names the file has continue-on-error: true (or a `${{ true }}` form), or if: false.
        rows = [
            ("continue-on-error: true", ["continue-on-error: true"]),
            ("continue-on-error: ${{ true }}", ["continue-on-error: ${{ true }}"]),
            ("continue-on-error: ${{true}}", ["continue-on-error: ${{true}}"]),
            ("if: false", ["if: false"]),
        ]
        for label, job_keys in rows:
            with self.subTest(label):
                checks = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_x.py"], job_keys))
                self.assert_gap(checks, True, "the job holding the only step naming lint/test_x.py has %s, which cannot "
                                "fail a pull request, yet the file counts as covered" % label)

    def test_a_lone_quote_in_a_gating_step_name_is_reported(self):
        # Named failure: a lone quote in a step name is text, so it must not hide the gating key below it.
        step = ["name: Don't run it", "run: python3 lint/test_x.py", "continue-on-error: true"]
        self.assert_gap(checks_yml(("checks", "ubuntu-latest", [step])), True,
                        "the only step naming lint/test_x.py has continue-on-error: true after a lone quote in its name, "
                        "which cannot fail a pull request, yet the file counts as covered")

    def test_a_step_that_can_fail_a_pull_request_is_not_reported(self):
        # Rows: a normal step; a key that is false, or a value that can be false (a matrix expression, an if: that can be
        # true), on the step or the job; a file named by
        # a gating and a normal step; gating text that is not a key (a comment, a run block, a quoted run).
        block = '|\n          echo "continue-on-error: true"\n          python3 lint/test_x.py'
        scope = "needs.scope.outputs.code == 'true'"
        rows = [
            ("a normal step", ["python3 lint/test_x.py"], []),
            ("continue-on-error: false", [["run: python3 lint/test_x.py", "continue-on-error: false"]], []),
            ("continue-on-error: a matrix expression", [["run: python3 lint/test_x.py", "continue-on-error: ${{ matrix.experimental }}"]], []),
            ("an if: that can be true, on the step", [["run: python3 lint/test_x.py", "if: %s" % scope]], []),
            ("an if: that can be true, on the job", ["python3 lint/test_x.py"], ["needs: scope", "if: %s" % scope]),
            ("the file in a normal step and a gating step",
             ["python3 lint/test_x.py", ["run: python3 lint/test_x.py", "continue-on-error: true"]], []),
            ("a commented-out continue-on-error: true", [["run: python3 lint/test_x.py", "# continue-on-error: true"]], []),
            ("continue-on-error: true in a run block", [block], []),
            ("continue-on-error: true in a quoted run", ['echo "# continue-on-error: true" && python3 lint/test_x.py'], []),
        ]
        for label, steps, job_keys in rows:
            with self.subTest(label):
                checks = checks_yml(("checks", "ubuntu-latest", steps, job_keys))
                self.assert_gap(checks, False, "%s: the step can fail a pull request, yet the file is reported as a gap"
                                % label)


# Node's default `node --test` patterns (Node 22), matched against a file's name and against its path under the folder
# the run starts in. The collector must list the same files for the skill's tests.
NODE_TEST_NAME = re.compile(r"(?:.*\.test|.*-test|.*_test|test-.*|test)\.(?:cjs|mjs|js)$")
NODE_TEST_DIR = re.compile(r"(?:^|/)test/.+\.(?:cjs|mjs|js)$")
SKILL_TESTS = "skills/plain-english-map/tests"


def node_test_files(folder):
    """Repo-relative paths of the files a default Node test run finds under `folder`: recursive, node_modules skipped."""
    found = []
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "node_modules"]
        for name in names:
            path = os.path.join(dirpath, name)
            inside = os.path.relpath(path, folder).replace(os.sep, "/")
            if NODE_TEST_NAME.match(name) or NODE_TEST_DIR.search(inside):
                found.append(os.path.relpath(path, REPO).replace(os.sep, "/"))
    return found


def mod_check_files(folder):
    """Repo-relative paths of the check.mjs files under `folder`: recursive, node_modules skipped."""
    found = []
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "node_modules"]
        for name in names:
            if name == "check.mjs":
                found.append(os.path.relpath(os.path.join(dirpath, name), REPO).replace(os.sep, "/"))
    return found


class CiCoverageCollector(unittest.TestCase):
    def test_mod_tests_list_prints_what_both_phases_run(self):
        # The oracle: the mods find (node_modules pruned), the check.mjs files under mods, which mod_check_files
        # walks on its own, and Node's default test run under the skill's tests.
        bash = shutil.which("bash")
        mods = subprocess.run([bash, "-c", "find mods -name node_modules -prune -o \\( -name '*.test.mjs' -o -name '*.test.js' \\) -print"],
                              cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(mods.returncode, 0, "the mods find exits %d: %s" % (mods.returncode, mods.stderr))
        expected = sorted(mods.stdout.splitlines() + mod_check_files(os.path.join(REPO, "mods"))
                          + node_test_files(os.path.join(REPO, SKILL_TESTS)))
        self.assertTrue(expected, "the two oracles list no file, so the case proves nothing")
        # An npm shim that fails and logs. A list run must never reach the skill phase's install.
        shim = tempfile.mkdtemp(prefix="npm-", dir=RUN_FOLDER)
        npm_log = os.path.join(shim, "npm.log")
        write_file(shim, "npm", '#!/bin/sh\necho "$@" >> "%s"\nexit 1\n' % npm_log)
        os.chmod(os.path.join(shim, "npm"), 0o755)
        env = dict(os.environ, PATH=shim + os.pathsep + os.environ.get("PATH", ""))
        listed = subprocess.run([bash, ".github/scripts/mod-tests.sh", "list"], cwd=REPO, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        with self.subTest("exit code"):
            self.assertEqual(listed.returncode, 0,
                             "mod-tests.sh list exits %d: %s" % (listed.returncode, listed.stderr.strip()))
        with self.subTest("files"):
            self.assertEqual(sorted(listed.stdout.splitlines()), expected,
                             "mod-tests.sh list prints other files than the two phases' finds")
        with self.subTest("npm"):
            self.assertFalse(os.path.exists(npm_log), "mod-tests.sh list ran npm")

    def test_a_file_the_collector_does_not_print_is_reported(self):
        # The collector counts only the files it runs. Named failure: every mjs test counted as covered once a run
        # line names the collector.
        printed, unprinted = "mods/a/x.test.mjs", "mods/a/other.test.mjs"
        checks = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_ok.py", MOD_CMD]))
        root = make_repo(tracked=["lint/test_ok.py", printed, unprinted], collected=[printed], checks=checks)
        scoped = find_test_files(root)
        for path in (printed, unprinted):
            with self.subTest(path=path):
                self.assertIn(path, scoped, "%s is not a scoped test file, so its coverage proves nothing" % path)
        text = gap_text(root)
        with self.subTest("unprinted"):
            self.assertIn(unprinted, text, "a test file the collector does not print is covered by the collector")
        with self.subTest("printed"):
            self.assertNotIn(printed, text, "a file the collector prints is reported")

    def test_a_collected_file_is_covered_when_a_run_line_names_the_collector(self):
        checks = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_ok.py", MOD_CMD]))
        root = make_repo(tracked=["lint/test_ok.py"] + list(COLLECTED), collected=COLLECTED, checks=checks)
        text = gap_text(root)
        for path in COLLECTED:
            with self.subTest(path=path):
                self.assertIn(path, find_test_files(root),
                              "%s is not a scoped test file, so its coverage proves nothing" % path)
                self.assertNotIn(path, text, "a collected file is reported although a run line names the collector")

    def test_a_collected_file_is_reported_when_no_run_line_names_the_collector(self):
        root = make_repo(tracked=["lint/test_ok.py"] + list(COLLECTED), collected=COLLECTED, checks=TEST_FILE_CHECKS)
        text = gap_text(root)
        for path in COLLECTED:
            with self.subTest(path=path):
                self.assertIn(path, text,
                              "a collected file is not reported when no run line names the collector: %s" % path)

    def test_a_collected_file_is_covered_when_only_a_windows_job_names_the_collector(self):
        checks = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_ok.py"]),
                            ("checks-windows", "windows-latest", [MOD_CMD]))
        path = COLLECTED[0]
        root = make_repo(tracked=["lint/test_ok.py", path], collected=[path], checks=checks)
        self.assertIn(path, find_test_files(root), "%s is not a scoped test file, so its coverage proves nothing" % path)
        self.assertNotIn(path, gap_text(root),
                         "a collected file is reported when only a windows-latest job names the collector")

    def test_a_comment_or_name_line_does_not_name_the_collector(self):
        # Named failure: a commented run line, or a step name that spells the collector, counted as the run.
        base = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_ok.py"]))
        path = COLLECTED[0]
        rows = (("comment", "      # run: %s\n" % MOD_CMD), ("name", "      - name: %s\n" % MOD_CMD))
        for label, extra in rows:
            with self.subTest(label):
                root = make_repo(tracked=["lint/test_ok.py", path], collected=[path], checks=base + extra)
                self.assertIn(path, find_test_files(root),
                              "%s is not a scoped test file, so its coverage proves nothing" % path)
                self.assertIn(path, gap_text(root), "a %s line that spells the collector counts as its run" % label)

    def test_a_run_line_counts_for_the_collector_only_when_it_is_the_collector_command(self):
        # Named failure: a run line that adds an argument, or echoes the command, counted as the collector's run.
        path = COLLECTED[0]
        rows = (("list argument", "%s list" % MOD_CMD), ("mods argument", "%s mods" % MOD_CMD),
                ("echo", "echo %s" % MOD_CMD))
        for label, command in rows:
            with self.subTest(label):
                checks = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_ok.py", command]))
                root = make_repo(tracked=["lint/test_ok.py", path], collected=[path], checks=checks)
                self.assertIn(path, find_test_files(root),
                              "%s is not a scoped test file, so its coverage proves nothing" % path)
                self.assertIn(path, gap_text(root),
                              "a run line that is not exactly the collector command counts as its run: %s" % label)

    def test_the_collector_lists_the_files_a_default_node_run_finds(self):
        # Named failure: the collector lists only top-level *.test.mjs under the skill's tests, so a nested file, a
        # `_test.mjs` file or a file under test/ is missed. node_modules is never listed.
        planted = [SKILL_TESTS + "/nested/deep.test.mjs", SKILL_TESTS + "/b_test.mjs", SKILL_TESTS + "/test/c.js",
                   SKILL_TESTS + "/test-e.mjs", SKILL_TESTS + "/test.mjs"]
        root = make_repo(untracked=["mods/a/x.test.mjs"] + planted + [SKILL_TESTS + "/node_modules/pkg/d.test.mjs"])
        shutil.copyfile(MOD_SCRIPT, os.path.join(root, ".github", "scripts", "mod-tests.sh"))
        listed = subprocess.run([shutil.which("bash"), COLLECTOR, "list"], cwd=root,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        with self.subTest("exit code"):
            self.assertEqual(listed.returncode, 0,
                             "mod-tests.sh list exits %d: %s" % (listed.returncode, listed.stderr.strip()))
        with self.subTest("files"):
            self.assertEqual(sorted(listed.stdout.splitlines()), sorted(["mods/a/x.test.mjs"] + planted),
                             "mod-tests.sh list misses a file the default Node run finds under the skill's tests")

    def test_a_failing_collector_fails_the_scan(self):
        checks = checks_yml(("checks", "ubuntu-latest", ["python3 lint/test_ok.py", MOD_CMD]))
        error = scan(make_repo(tracked=["lint/test_ok.py"] + list(COLLECTED), collector_exit=3, checks=checks))
        self.assertIsNotNone(error, "the scan passed although the collector exits 3; a failed collector must fail it")
        self.assertNotIsInstance(error, AssertionError, "a failed collector reads as a gap report, not as an error")
        self.assertRegex(str(error), r"\b3\b", "the collector's error does not name its exit code 3: %s" % error)


class KeepRunningOff(unittest.TestCase):
    """keep_running_off strips exactly `!cancelled() && ` from the start of a checks-job step's `if:`, and one pair of parentheses
    around a `||` condition. Each case is one `if:` as checks.yml writes it."""

    OR_CONDITION = "needs.scope.outputs.code == 'true' || needs.scope.outputs.doc_any == 'true'"  # an OR fixture, with no event fallback

    def test_the_guard_comes_off_a_plain_condition(self):
        self.assertEqual(keep_running_off("${{ !cancelled() && needs.scope.outputs.code == 'true' }}"),
                         "${{ needs.scope.outputs.code == 'true' }}")

    def test_a_bare_guard_is_the_no_if_default(self):
        self.assertIsNone(keep_running_off("${{ !cancelled() }}"))

    def test_one_pair_around_an_or_condition_comes_off(self):
        self.assertEqual(keep_running_off("${{ !cancelled() && (%s) }}" % self.OR_CONDITION), "${{ %s }}" % self.OR_CONDITION)

    def test_only_the_outer_pair_comes_off(self):
        self.assertEqual(keep_running_off("${{ !cancelled() && ((x) || (y)) }}"), "${{ (x) || (y) }}")

    def test_an_or_without_parentheses_stays_whole(self):
        # `!cancelled() && A || B` reads as `(!cancelled() && A) || B`: the guard is no top-level conjunct, so the text stays whole.
        raw = "${{ !cancelled() && A || B }}"
        self.assertEqual(keep_running_off(raw), raw)

    def test_a_first_pair_that_does_not_close_at_the_end_is_no_wrapper(self):
        raw = "${{ !cancelled() && (A) && (B || C) }}"
        self.assertEqual(keep_running_off(raw), "${{ (A) && (B || C) }}")

    def test_a_guard_under_an_or_is_no_guard(self):
        raw = "${{ !cancelled() || needs.scope.outputs.checks_macos == 'true' }}"
        self.assertEqual(keep_running_off(raw), raw)

    def test_a_guard_that_does_not_lead_is_no_guard(self):
        raw = "${{ needs.scope.outputs.code == 'true' && !cancelled() }}"
        self.assertEqual(keep_running_off(raw), raw)

    def test_a_step_without_the_guard_comes_back_whole(self):
        raw = "${{ %s }}" % self.OR_CONDITION
        self.assertEqual(keep_running_off(raw), raw)
        self.assertIsNone(keep_running_off(None))

    def test_guard_text_inside_quotes_is_no_guard(self):
        raw = "${{ x == '!cancelled() && y' }}"
        self.assertEqual(keep_running_off(raw), raw)


# ---- More shards: the shard count of each split suite, pinned against checks.yml. SHARD_COUNTS is the one home of each count.
# ShardFamilies reads checks.yml, so it is red until the workflow holds the counts. ShardControls reads only the install suite's
# own case selection, so it stays green.
MERGE_CMD = "python merge/test_merge.py"
MERGE_VAR = "MERGE_SHARD"
GUARD_VAR = "GUARD_SHARD"
INSTALL_VAR = "INSTALL_SRC_SHARD"
# (suite, its step's run line, its shard variable, the family of jobs that must hold its shards)
SHARD_SUITES = (
    ("windows merge", MERGE_CMD, MERGE_VAR, WINDOWS_MERGE_JOBS),
    ("windows prose judge", WINDOWS_PROSE_CMD, MERGE_VAR, WINDOWS_MERGE_JOBS),
    ("windows main-run", WINDOWS_MAIN_RUN_CMD, MERGE_VAR, WINDOWS_MERGE_JOBS),
    ("linux merge", LINUX_MERGE_CMD, MERGE_VAR, LINUX_MERGE_JOBS),
    ("linux prose judge", LINUX_PROSE_CMD, MERGE_VAR, LINUX_MERGE_JOBS),
    ("linux main-run", LINUX_MAIN_RUN_CMD, MERGE_VAR, LINUX_MERGE_JOBS),
    ("windows guard", GUARD_CMD, GUARD_VAR, WINDOWS_GUARD_JOBS),
    ("windows sweep", SHARD_CMD["checks-windows-sweep"], SHARD_VAR["checks-windows-sweep"], WINDOWS_SWEEP_SHARDS),
    ("linux guard", LINUX_GUARD, GUARD_VAR, LINUX_GUARD_JOBS),
    ("install checkout-detection", INSTALL_CMD, INSTALL_VAR, INSTALL_JOBS),
)


def shard_env(text, cmd, var, within=None):
    """{job: value} of each job with a step that runs `cmd`, bare or through bin/verdict, and sets `var` in its env. A job with no such
    step is absent. A different command behind bin/verdict is no match. With `within`, only the named jobs count."""
    found = {}
    for name, job in all_jobs(text).items():
        for st in job["steps"]:
            env = st.get("env") if isinstance(st.get("env"), dict) else {}
            if key(st) in (cmd, VERDICT_RUN + cmd) and var in env:
                found[name] = env[var]
    return found if within is None else {j: v for j, v in found.items() if j in within}


def expected_values(family):
    """{job: "i/n"} for the family in shard order: the value each shard job must carry."""
    return {job: f"{i}/{len(family)}" for i, job in enumerate(family, 1)}


def shard_values(family):
    """expected_values, but the Windows guard family, whose queue fifth is halved, reads GUARD_SHARD_VALUES."""
    return dict(GUARD_SHARD_VALUES) if family == WINDOWS_GUARD_JOBS else expected_values(family)


class ShardFamilies(unittest.TestCase):
    def setUp(self):
        from all_jobs_passed_rules import needs_of  # noqa: E402  imported here: all_jobs_passed_rules imports this module
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.needs = needs_of(job_block(self.text, ALL_JOBS_PASSED_JOB)) or []
        self.ci_done = needs_of(job_block(self.text, "ci-done")) or []

    def test_windows_merge_runs_in_the_counted_shard_jobs(self):
        # Named failure: the merge suite runs in fewer shard jobs than the counted total, so its cases past the last shard never run.
        self.assertEqual(shard_env(self.text, MERGE_CMD, MERGE_VAR), expected_values(WINDOWS_MERGE_JOBS))

    def test_windows_sharded_family_steps_run_on_the_events_of_their_merge_step_in_every_shard_job(self):
        # Named failure: a prose judge or main-run step in a merge shard job has an `if` other than that job's merge step's, so its cases run on other events.
        # One difference is allowed: a queue run runs the base job's slice in place of its merge step, and still runs these two.
        jobs = windows_jobs(self.text)
        for name in WINDOWS_MERGE_JOBS:
            with self.subTest(job=name):
                merge = [st for st in jobs[name]["steps"] if key(st) == MERGE_CMD]
                self.assertEqual(len(merge), 1, f"{name} runs the merge suite {len(merge)} times, want 1")
                for cmd in WINDOWS_SHARDED_CMDS:
                    with self.subTest(cmd=cmd):
                        steps = [st for st in jobs[name]["steps"] if key(st) == cmd]
                        self.assertEqual(len(steps), 1, f"{name} runs {cmd} {len(steps)} times, want 1")
                        want = step_if(merge[0]).replace(f"!cancelled() && {QUEUE_EVENT_CLAUSE} && ",
                                                         "!cancelled() && github.event_name != 'pull_request' && ")
                        self.assertEqual(step_if(steps[0]), want, f"{name}: the step for {cmd} has an if other than its merge step's")

    def test_windows_guard_runs_in_the_counted_shard_jobs(self):
        self.assertEqual(shard_env(self.text, GUARD_CMD, GUARD_VAR), shard_values(WINDOWS_GUARD_JOBS))

    def test_linux_guard_runs_in_the_counted_shard_jobs(self):
        self.assertEqual(shard_env(self.text, LINUX_GUARD, GUARD_VAR), expected_values(LINUX_GUARD_JOBS))

    def test_install_checkout_detection_runs_in_the_counted_shard_jobs(self):
        # Named failure: the install suite runs whole in one job, so its 27.9 min case list is still one job's cap.
        self.assertEqual(shard_env(self.text, INSTALL_CMD, INSTALL_VAR, INSTALL_JOBS), expected_values(INSTALL_JOBS))

    def test_install_checkout_detection_runs_in_the_counted_macos_shard_jobs(self):
        # Named failure: a macOS shell job runs the install suite whole, or its shard value is missing, so its cases run twice or not at all.
        self.assertEqual(shard_env(self.text, INSTALL_CMD, INSTALL_VAR, SHELL_MACOS_JOBS), expected_values(SHELL_MACOS_JOBS))

    def test_install_checkout_detection_has_no_home_outside_its_two_families(self):
        # Named failure: a sixth job runs the install suite, or a counted shard is missing, so the suite's cases run in a job no family counts.
        self.assertEqual(shard_env(self.text, INSTALL_CMD, INSTALL_VAR),
                         {**expected_values(INSTALL_JOBS), **expected_values(SHELL_MACOS_JOBS)})

    def test_each_shard_total_is_the_number_of_jobs_that_run_the_suite(self):
        # The one place: the `/n` of every shard value is the count of jobs that run the suite, and that count is SHARD_COUNTS.
        # The install suite runs in two families (INSTALL_FAMILIES), so its totals are each family's own count.
        for label, cmd, var, family in SHARD_SUITES:
            with self.subTest(suite=label):
                families = INSTALL_FAMILIES if cmd == INSTALL_CMD else (family,)
                got = shard_env(self.text, cmd, var)
                want = {job: value for fam in families for job, value in shard_values(fam).items()}
                self.assertEqual(len(got), len(want), f"{label}: {len(got)} jobs run it, want {len(want)}: {sorted(got)}")
                self.assertEqual({v.split("/")[1] for v in got.values()}, {v.split("/")[1] for v in want.values()},
                                 f"{label}: a shard total differs from the pinned totals: {got}")
                self.assertEqual(got, want, f"{label}: shard values {got}, want {want}")

    def test_the_macos_shell_jobs_are_on_ci_done_and_off_all_jobs_passed(self):
        # The macOS shell jobs run on a dispatch and a daily only, so all-jobs-passed never needs them, and ci-done does.
        # Named failure: a macOS shell shard is missing from ci-done's needs, so a red run posts no wake comment for it.
        for job in SHELL_MACOS_JOBS:
            with self.subTest(job=job):
                self.assertIn(job, self.ci_done, f"ci-done does not need {job}: {self.ci_done}")
                self.assertNotIn(job, self.needs, f"{ALL_JOBS_PASSED_JOB} needs {job}, which a pull request never starts")

    def test_all_jobs_passed_needs_every_shard_job(self):
        # Ruling (owner, 21:19 CST Nov 24 2026): the Windows shards of guard and merge (PUSH_OFF_SHARDS) are off on a ready pull
        # request, so all-jobs-passed does not need them; the daily run carries their red. Named failure: a Linux shard is missing from
        # the needs, so its red cannot block the merge, or a Windows shard a ready pull request skips is still needed.
        for label, _, _, family in SHARD_SUITES:
            for job in family:
                with self.subTest(suite=label, job=job):
                    if job in PUSH_OFF_SHARDS:
                        self.assertNotIn(job, self.needs, f"{ALL_JOBS_PASSED_JOB} needs {job}, which a ready pull request skips")
                    else:
                        self.assertIn(job, self.needs, f"{ALL_JOBS_PASSED_JOB} does not need {job}: {self.needs}")
        for job in WINDOWS_SWEEP_MUTATION_JOBS:  # no shard family, so no SHARD_SUITES row names them
            with self.subTest(job=job):
                self.assertIn(job, self.needs, f"{ALL_JOBS_PASSED_JOB} does not need {job}: {self.needs}")

    def test_ci_done_needs_every_shard_job(self):
        # Named failure: a shard job is missing from ci-done's needs, so a red run posts no wake comment for it.
        for label, _, _, family in SHARD_SUITES:
            for job in family:
                with self.subTest(suite=label, job=job):
                    self.assertIn(job, self.ci_done, f"ci-done does not need {job}: {self.ci_done}")
        for job in WINDOWS_SWEEP_MUTATION_JOBS:
            with self.subTest(job=job):
                self.assertIn(job, self.ci_done, f"ci-done does not need {job}: {self.ci_done}")

    def test_the_install_shard_variable_is_set_once_per_shard_job(self):
        # Named failure: INSTALL_SRC_SHARD is set at job level or beside another shard, so one shard's value reaches other steps.
        lines = [ln for ln in self.text.splitlines() if ln.lstrip().startswith(f"{INSTALL_VAR}:")]
        want = sum(len(fam) for fam in INSTALL_FAMILIES)
        self.assertEqual(len(lines), want, f"{INSTALL_VAR} is set {len(lines)} times, want one per shard job ({want})")


class ShardControls(unittest.TestCase):
    """Green control: the install suite's own case selection covers every case once at each counted total."""

    def assert_each_case_once(self, count):
        code, all_names, _, _ = list_cases()
        self.assertEqual(code, 0, "the install suite --list exits non-zero with no shard set")
        picked = []
        for i in range(1, count + 1):
            code, names, _, err = list_cases(f"{i}/{count}")
            self.assertEqual(code, 0, f"shard {i}/{count} of the install suite exits {code}: {err}")
            picked += names
        self.assertEqual(sorted(picked), sorted(all_names), f"the {count} shards do not select each case once")

    def test_the_install_suite_selects_each_case_in_exactly_one_counted_shard(self):
        self.assert_each_case_once(SHARD_COUNTS["checks-install-checkout"])

    def test_the_install_suite_selects_each_case_once_at_the_macos_count(self):
        self.assert_each_case_once(SHARD_COUNTS["shell-macos"])


class VerdictWrappedShards(unittest.TestCase):
    """A shard step run through bin/verdict (decision hang-stop) is still found by its shard value. A different command behind
    bin/verdict is not, and a wrapped step that loses its shard value still gets an env problem."""

    @staticmethod
    def workflow(run):
        return ("jobs:\n  job-a:\n    runs-on: ubuntu-latest\n    steps:\n      - name: suite\n        env:\n"
                "          INSTALL_SRC_SHARD: 1/3\n          VERDICT_HANG_SECONDS: 600\n" + f"        run: {run}\n")

    def test_a_wrapped_shard_step_is_found_by_its_shard_value(self):
        # Named failure: shard_env matches only the bare command, so a step wrapped in bin/verdict drops out of its shard family.
        got = shard_env(self.workflow(VERDICT_RUN + INSTALL_CMD), INSTALL_CMD, INSTALL_VAR)
        self.assertEqual(got, {"job-a": "1/3"}, f"the wrapped install step is not counted as a shard: {got}")

    def test_a_different_command_behind_verdict_is_no_shard(self):
        # Named failure: a pin that accepts any command behind bin/verdict counts a step that runs another suite as this suite's shard.
        got = shard_env(self.workflow(VERDICT_RUN + "sh hooks/other_suite.sh"), INSTALL_CMD, INSTALL_VAR)
        self.assertEqual(got, {}, f"a different command behind bin/verdict is counted as the install suite's shard: {got}")

    def test_a_wrapped_step_that_loses_its_shard_value_is_still_a_problem(self):
        # Named failure: the wrap's seconds are the one key left out of the env pin; a lost INSTALL_SRC_SHARD still goes red.
        # Only the env problem is asserted here: the if: is not the subject of this case.
        step = ("      - name: suite\n        if: ${{ needs.scope.outputs.code == 'true' }}\n        env:\n"
                "          VERDICT_HANG_SECONDS: 600\n" + f"        run: {VERDICT_RUN + INSTALL_CMD}\n")
        problems = pin_problems("job-a", step, INSTALL_CMD, "x", None, {INSTALL_VAR: "1/3"})
        self.assertTrue(any("env is" in p for p in problems), f"a wrapped step with no shard value has no env problem: {problems}")

    @staticmethod
    def shard_step_with_env(run, env_lines):
        """An install shard step (INSTALL_SRC_SHARD 1/3) that runs `run`, with the env lines env_lines added to its env."""
        return ("      - name: suite\n        if: ${{ needs.scope.outputs.code == 'true' }}\n        env:\n"
                "          INSTALL_SRC_SHARD: 1/3\n" + env_lines + f"        run: {run}\n")

    @staticmethod
    def shard_env_problems(step, cmd):
        """The env problems the pin gives the step, with the shard value wanted. The if: is not the subject of these cases."""
        return [p for p in pin_problems("job-a", step, cmd, "x", None, {INSTALL_VAR: "1/3"}) if "env is" in p]

    def test_a_wrapped_step_with_the_full_log_switch_has_no_env_problem(self):
        # Named failure: the pin reads the full-log switch as a stray env key, so the wrapped shard steps go red once they set it.
        step = self.shard_step_with_env(VERDICT_RUN + INSTALL_CMD, "          VERDICT_HANG_SECONDS: 600\n          VERDICT_FULL_LOG: \"1\"\n")
        self.assertEqual(self.shard_env_problems(step, INSTALL_CMD), [], "a wrapped step with the full-log switch has an env problem")

    def test_an_unwrapped_step_with_the_full_log_switch_is_an_env_problem(self):
        # Control, green on the old pin: the switch is a wrap key only on a step that runs through bin/verdict.
        step = self.shard_step_with_env(INSTALL_CMD, "          VERDICT_FULL_LOG: \"1\"\n")
        self.assertTrue(self.shard_env_problems(step, INSTALL_CMD), "an unwrapped step with the full-log switch passes the env pin")

    def test_a_wrapped_step_with_another_verdict_key_is_still_an_env_problem(self):
        # Control, green on the old pin: the pin lets in the two wrap keys and no other, so a wrapped step's VERDICT_HEARTBEAT still fails.
        step = self.shard_step_with_env(VERDICT_RUN + INSTALL_CMD,
                                        "          VERDICT_HANG_SECONDS: 600\n          VERDICT_FULL_LOG: \"1\"\n          VERDICT_HEARTBEAT: \"5\"\n")
        self.assertTrue(self.shard_env_problems(step, INSTALL_CMD), "a wrapped step's other VERDICT_ key passes the env pin")


# ---- The Debt retire check takes the Linux guard suite's proof from the guard shards (decision ci-cut-in-steps). Its job waits for every guard shard in LINUX_GUARD_JOBS, the family
# SHARD_COUNTS sets, so a count change moves the proof's shard list with it and no shard list is written here. A skip that trusts half the shards
# proves half the suite.
CHECKS_JOB = "checks"
# The job that holds the Debt retire check, and the needs it reads its proof from. The step is found by its name (debt_job_of), so each
# test reads whichever job holds it. The cut moves the step to CHECKS_DEBT_JOB, and DebtRetireJob pins that name.
CHECKS_DEBT_JOB = "checks-debt-retire"
DEBT_STEP_NAME = "Debt retire check"
# The compliance probe suite's four shards run side by side in one job, which proves that suite as the guard shards prove theirs.
PROBE_JOB = "checks-14"
PROBE_PATH = "lint/test_compliance_probes.py"
PROBE_CMD = "python3 " + PROBE_PATH
PROOF_JOBS = (*LINUX_GUARD_JOBS, PROBE_JOB)  # each job whose tree the Debt retire check's proof reads
DEBT_NEEDS = {"scope", *PROOF_JOBS}
JOB_RESULTS = ("success", "failure", "skipped", "cancelled")
EVENT_NAMES = ("pull_request", "push", "schedule")
# The env name the Debt retire check step sets and lint/check_debt_retire.py reads. test_check_debt_retire.py repeats the literal,
# since its red copy cannot import this file's names.
DEBT_PROOF_VAR = "DEBT_RETIRE_SHARD_PROVEN"
WHOLE_SUITE_SHARD = ("GUARD_SHARD", "1/1")  # the Debt retire step's env: every case, split over one process per CPU
GUARD_PATH = "hooks/test_guard.py"  # the suite the guard shards run (LINUX_GUARD)
RETIRE_RUN = re.compile(r"(?:^|\s)lint/check_debt_retire\.py(?:\s|$)", re.M)
TREE_STEP = "debt_proof_tree"  # the step id whose `equal` output says the shards' tree proves the PR head: one tree, or a queue group that holds the head
SHARD_TREE_OUT = "tree"  # the job output of each Linux guard shard, read from a step of that job; the same name is the step's output


def job_needs_of(text, name):
    """The job names job `name` lists under `needs:`, as a block list or an inline list. [] when it needs none."""
    block = job_block(text, name) or ""
    m = re.search(r"^    needs:[ \t]*\n((?:      - [\w-]+[ \t]*\n)+)", block, re.M)
    if m:
        return re.findall(r"^      - ([\w-]+)[ \t]*$", m.group(1), re.M)
    m = re.search(r"^    needs:[ \t]*(\S.*?)[ \t]*$", block, re.M)
    return re.findall(r"[\w-]+", m.group(1)) if m else []


def job_if_of(text, name):
    """The job-level `if:` of job `name` as written, or None when it has none."""
    m = re.search(r"^    if:[ \t]*(\S.*?)[ \t]*$", job_block(text, name) or "", re.M)
    return m.group(1) if m else None


def condition_of(expr):
    """An `if:` as GitHub reads it. With no status function in it, GitHub implies success() over the needs, so the job runs only
    when they all succeeded. Returns `${{ success() && (...) }}` for such an `if:`, and the `if:` as written otherwise."""
    body = expr.strip()
    inner = body[3:-2].strip() if body.startswith("${{") and body.endswith("}}") else body
    if re.search(r"\b(?:success|failure|cancelled|always)\(\)", inner):
        return body
    return "${{ success() && (%s) }}" % inner


def checks_needs_problems(needs, job):
    """Job `job` (the one that holds the Debt retire check) needs scope and every Linux guard shard, so it can read their results.
    One problem per name it lacks or adds."""
    return ([f"{job}: needs no {name}, so it cannot read that shard's result" for name in sorted(DEBT_NEEDS - set(needs))]
            + [f"{job}: needs {name}, which is neither scope nor a job that proves a suite" for name in sorted(set(needs) - DEBT_NEEDS)])


def checks_if_problems(needs, expr, job=CHECKS_JOB):
    """checks runs iff scope succeeded and the records-only skip is not set, whatever the guard shards did, on each event. The run
    is not cancelled. A shard that fails must not skip checks, or its lint suite is lost. A scope that did not succeed must skip
    checks: its steps skip on a pull request when the flags are empty, and a job whose steps all skip reads success (a silent pass).
    `needs` is the job's needs as written; `expr` is its job-level if: as written, None for no if:. `job` names the job in the
    problems (checks by default; a lint family job reads the same condition)."""
    names = sorted(set(needs) | {"scope"})
    cond = condition_of(expr if expr is not None else "${{ success() }}")
    bad = []
    for combo, records, event in itertools.product(itertools.product(JOB_RESULTS, repeat=len(names)), ("false", "true"), EVENT_NAMES):
        results = dict(zip(names, combo))
        try:
            ran = bool(eval_value(cond, event, "true", results=results, needs=names, values={"records_only_skip": records}))
        except (KeyError, NameError, SyntaxError, TypeError) as e:
            return [f"{job}: its if does not read as a condition over its needs: {e!r}"]
        if ran != (results["scope"] == "success" and records != "true"):
            bad.append(f"{results}, records-only {records}, {event}: ran={ran}")
    if bad:
        return [f"{job}: wrong run condition in {len(bad)} cases, first: {bad[0]}"]
    return []


def checks_run_problems(text):
    """checks_if_problems of checks.yml's own run condition, with its delta clauses taken off first (delta_off): the delta clauses start
    checks on a comment-only delta, which the records-only reading does not model."""
    return checks_if_problems(job_needs_of(text, CHECKS_JOB), delta_off(CHECKS_JOB, job_if_of(text, CHECKS_JOB)))


def proof_value(expr, event, flag, **kw):
    """The text the env value `expr` holds: each `${{ }}` in it read by eval_value, the text between them kept, a false value as ''.
    Blanks are folded, so a value that holds no path reads ''."""
    raw = expr.strip()
    if len(raw) > 1 and raw[0] == raw[-1] and raw[0] in "'\"":
        raw = raw[1:-1]
    text = re.sub(r"\$\{\{.*?\}\}", lambda m: str(eval_value(m.group(0), event, flag, **kw) or ""), raw)
    return " ".join(text.split())


def proof_wrong(expr):
    """The cases where the Debt retire proof `expr` reads other than the proof rule: the guard path only when every Linux guard
    shard succeeded, the scope flag is 'true' and the merge commit's tree equals the PR head's; '' in every other case."""
    needs = ("scope", *PROOF_JOBS)
    wrong = []
    for shards, flag, equal in itertools.product(itertools.product(JOB_RESULTS, repeat=len(LINUX_GUARD_JOBS)), ("true", "false", ""), ("true", "false")):
        results = {"scope": "success", PROBE_JOB: "skipped", **dict(zip(LINUX_GUARD_JOBS, shards))}
        want = GUARD_PATH if all(r == "success" for r in shards) and flag == "true" and equal == "true" else ""
        try:
            got = proof_value(expr, "pull_request", flag, results=results, needs=needs,
                              steps={TREE_STEP: {"equal": equal, "tree": "t1"}},
                              outputs={**{job: {SHARD_TREE_OUT: "t1"} for job in LINUX_GUARD_JOBS}, PROBE_JOB: {SHARD_TREE_OUT: ""}})
        except (KeyError, NameError, SyntaxError) as e:
            return ["%s reads %r, which no step or job of checks sets" % (DEBT_PROOF_VAR, e)]
        if (got or "") != want:
            wrong.append("shards %s, scope flag %r, trees equal %s: %s=%r" % (dict(zip(LINUX_GUARD_JOBS, shards)), flag, equal, DEBT_PROOF_VAR, got))
    return wrong


def debt_homes(text):
    """The sorted names of the jobs with a step named DEBT_STEP_NAME: checks on main, CHECKS_DEBT_JOB once the step moves."""
    return sorted(name for name, job in all_jobs(text).items() if any(st.get("name") == DEBT_STEP_NAME for st in job["steps"]))


def debt_job_of(text):
    """The one job that holds the Debt retire check, or "" when there is no single home. "" reads as a failure, not a crash."""
    homes = debt_homes(text)
    return homes[0] if len(homes) == 1 else ""


def debt_job_steps(text):
    """The step blocks of the job that holds the Debt retire check, in order."""
    return step_blocks(job_block(text, debt_job_of(text)) or "")


def tree_repo(folder, merge_of):
    """A scratch repo in `folder`. The PR head H adds b.txt to the base. HEAD is a merge commit whose parent is H and whose tree
    is H's when merge_of is "head", else the base's. Returns H's sha."""
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                              cwd=folder, capture_output=True, text=True, env=env, check=True).stdout.strip()

    git("init", "-q", "-b", "main")
    with open(os.path.join(folder, "a.txt"), "w", encoding="utf-8") as f:
        f.write("base\n")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    base = git("rev-parse", "HEAD")
    with open(os.path.join(folder, "b.txt"), "w", encoding="utf-8") as f:
        f.write("head\n")
    git("add", "-A")
    git("commit", "-q", "-m", "head")
    head = git("rev-parse", "HEAD")
    tree = git("rev-parse", "HEAD^{tree}" if merge_of == "head" else base + "^{tree}")
    git("checkout", "-q", "--detach", git("commit-tree", tree, "-p", head, "-m", "merge"))
    return head


def run_step_script(script, folder, head_sha, queued_head=""):
    """The step's script run as its runner runs it (bash -e, in `folder`) with the env the step gives it. A merge queue run has an
    empty `head_sha` and names the pull request's head in `queued_head`. Returns (the outputs the script wrote, the process)."""
    from git_bash import find_git_bash  # hooks/git_bash.py, the one home of the Git Bash lookup (on sys.path from line 41)
    bash = find_git_bash()  # a bare "bash" on Windows is the WSL launcher, which cannot see $GITHUB_OUTPUT
    if bash is None:
        raise AssertionError("Git Bash not found: find_git_bash() returned None (hooks/git_bash.py)")
    out = os.path.join(folder, "github-output.txt")
    env = {**os.environ, "HEAD_SHA": head_sha, "QUEUED_HEAD": queued_head, "GITHUB_OUTPUT": out, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    got = subprocess.run([bash, "-e", "-c", script], cwd=folder, capture_output=True, text=True, env=env)
    if not os.path.exists(out):
        return {}, got
    with open(out, encoding="utf-8") as f:
        return dict(line.split("=", 1) for line in f.read().splitlines() if "=" in line), got


ALL_SHARDS_OK = {job: "success" for job in LINUX_GUARD_JOBS}


def same_tree(tree):
    """Every Linux guard shard's tree output set to `tree`."""
    return {job: tree for job in LINUX_GUARD_JOBS}


def tree_of(folder, rev="HEAD"):
    """The tree of `rev` in the scratch repo `folder`."""
    return subprocess.run(["git", "rev-parse", rev + "^{tree}"], cwd=folder, capture_output=True, text=True, check=True).stdout.strip()


def job_outputs_of(text, name):
    """The job-level `outputs:` of job `name` as {key: value text}, {} when it has none."""
    m = re.search(r"^    outputs:[ \t]*\n((?:      \S.*\n?)+)", job_block(text, name) or "", re.M)
    return dict(re.findall(r"^      ([\w-]+):[ \t]*(.*?)[ \t]*$", m.group(1), re.M)) if m else {}


def shard_tree_step(text, name):
    """The step of shard job `name` that writes the tree its checkout holds: the step whose id its job output SHARD_TREE_OUT
    reads. None when the job has no such output, or no step of that id."""
    pattern = r"\$\{\{\s*steps\.([\w-]+)\.outputs\." + re.escape(SHARD_TREE_OUT) + r"\s*\}\}"
    m = re.fullmatch(pattern, job_outputs_of(text, name).get(SHARD_TREE_OUT, ""))
    if not m:
        return None
    for st in step_blocks(job_block(text, name) or ""):
        if step_key(st, "id") == m.group(1):
            return st
    return None


def shard_tree_problems(text):
    """One problem per job of PROOF_JOBS that exposes no tree: its job output must read a step of that job."""
    return [f"{name}: no job output {SHARD_TREE_OUT} reads a step of this job, so the proof cannot read the tree it tested"
            for name in PROOF_JOBS if shard_tree_step(text, name) is None]


def shard_tree_value(expr, shards, flag, equal, trees, debt):
    """The value the Debt retire proof `expr` reads in one case: each Linux guard shard's result (`shards`), the scope flag, the
    merge commit's tree equal to the PR head's (`equal`), each shard's tree output (`trees`), and the debt check's tree (`debt`,
    the tree output of TREE_STEP)."""
    return proof_value(expr, "pull_request", flag, results={"scope": "success", PROBE_JOB: "skipped", **shards}, needs=("scope", *PROOF_JOBS),
                       steps={TREE_STEP: {"equal": equal, "tree": debt}},
                       outputs={**{job: {SHARD_TREE_OUT: trees[job]} for job in LINUX_GUARD_JOBS}, PROBE_JOB: {SHARD_TREE_OUT: ""}})


def shard_tree_cases():
    """Every case of the tree rule, as (shard results, scope flag, merge tree equal, shard trees, debt tree). First each result
    of the shards and each flag and equal value, with every tree the same; then each tree set with every shard succeeded."""
    same = same_tree("t1")
    for shards, flag, equal in itertools.product(itertools.product(JOB_RESULTS, repeat=len(LINUX_GUARD_JOBS)), ("true", "false", ""),
                                                 ("true", "false")):
        yield dict(zip(LINUX_GUARD_JOBS, shards)), flag, equal, same, "t1"
    for trees, debt in itertools.product(itertools.product(("t1", "t2", ""), repeat=len(LINUX_GUARD_JOBS)), ("t1", "t2", "")):
        yield ALL_SHARDS_OK, "true", "true", dict(zip(LINUX_GUARD_JOBS, trees)), debt


def reference_proof():
    """A proof that reads every tree the rule names, built from the job names: the green control of the tree rule, so the cases
    above can all go green. It is a fixture of these cases, not the product's proof."""
    results = " && ".join(f"needs.{job}.result == 'success'" for job in LINUX_GUARD_JOBS)
    trees = " && ".join(f"needs.{job}.outputs.{SHARD_TREE_OUT} == steps.{TREE_STEP}.outputs.{SHARD_TREE_OUT}" for job in LINUX_GUARD_JOBS)
    return ("${{ " + results + " && needs.scope.outputs.checks_guard == 'true' && steps." + TREE_STEP + ".outputs.equal == 'true'"
            " && steps." + TREE_STEP + ".outputs." + SHARD_TREE_OUT + " != '' && " + trees + " && '" + GUARD_PATH + "' || '' }} "
            "${{ needs." + PROBE_JOB + ".result == 'success' && steps." + TREE_STEP + ".outputs.equal == 'true'"
            " && steps." + TREE_STEP + ".outputs." + SHARD_TREE_OUT + " != '' && needs." + PROBE_JOB + ".outputs." + SHARD_TREE_OUT +
            " == steps." + TREE_STEP + ".outputs." + SHARD_TREE_OUT + " && '" + PROBE_PATH + "' || '' }}")


def shard_tree_proof_wrong(expr):
    """The cases where the Debt retire proof `expr` reads other than the tree rule: the guard path only when every Linux guard
    shard succeeded, the scope flag is 'true', the merge commit's tree equals the PR head's, the debt check's tree is set, and
    every shard's tree equals it. '' in every other case."""
    wrong = []
    for shards, flag, equal, trees, debt in shard_tree_cases():
        want = GUARD_PATH if (all(r == "success" for r in shards.values()) and flag == "true" and equal == "true" and debt
                              and all(trees[job] == debt for job in LINUX_GUARD_JOBS)) else ""
        try:
            got = shard_tree_value(expr, shards, flag, equal, trees, debt)
        except (KeyError, NameError, SyntaxError, TypeError) as e:
            return ["%s reads %r, which no job or step of checks sets for this case" % (DEBT_PROOF_VAR, e)]
        if (got or "") != want:
            wrong.append("shards %s, scope flag %r, merge tree equal %s, shard trees %s, debt tree %r: %s=%r"
                         % (shards, flag, equal, trees, debt, DEBT_PROOF_VAR, got))
    return wrong


# The scope outputs of a run, by what it does to the probe suite's four steps: each case is (label, outputs). Some run the steps and
# some skip all of them, which leaves checks-14 green with nothing run.
def scope_state(code, suites, doc_any):
    return {"code": code, "suites": suites, "doc_any": doc_any, "records_only_skip": "false", "checks_guard": "true", "pr_full": "true"}


PROBE_SCOPES = (
    ("a code run that runs every suite", scope_state("true", "all", "false")),
    ("a code run that picks the probe suite", scope_state("true", " %s " % PROBE_PATH, "false")),
    ("a docs change", scope_state("false", "all", "true")),
    ("a code run that picks other suites only", scope_state("true", " lint/test_other.py ", "false")),
    ("neither code nor docs", scope_state("false", "all", "false")),
)


def probe_suite_steps(text):
    return [st for st in step_blocks(job_block(text, PROBE_JOB) or "") if (run_body(st) or "").strip() == PROBE_CMD]


def step_runs(st, values):
    expr = step_key(st, "if")
    return expr is None or bool(eval_value(expr, "merge_group", "false", values=values))


def probe_tree(text, values, result, tree):
    """checks-14's tree output in a run: '' when the job was skipped, or when the step that writes it did not run."""
    step = shard_tree_step(text, PROBE_JOB)
    return tree if step is not None and result != "skipped" and step_runs(step, values) else ""


def proven_paths(text, expr, values, result, equal, debt, tree, guard_ok):
    """The paths the proof `expr` of checks.yml `text` names in one run."""
    shards = {job: "success" if guard_ok else "failure" for job in LINUX_GUARD_JOBS}
    return sorted(proof_value(
        expr, "merge_group", "false", values=values, needs=("scope", *PROOF_JOBS), results={"scope": "success", PROBE_JOB: result, **shards},
        steps={TREE_STEP: {"equal": equal, "tree": debt}},
        outputs={**same_tree_outputs(debt if guard_ok else ""), PROBE_JOB: {SHARD_TREE_OUT: probe_tree(text, values, result, tree)}}).split())


def same_tree_outputs(tree):
    return {job: {SHARD_TREE_OUT: tree} for job in LINUX_GUARD_JOBS}


def probe_proof_wrong(text, expr):
    """The runs where the proof names other paths than the rule: the probe suite exactly when checks-14 succeeded, its suite steps ran,
    the merge commit's tree equals the PR head's, and checks-14's tree equals the debt step's; the guard suite by its own rule,
    whatever checks-14 did. Neither proof takes from the other."""
    wrong = []
    steps = probe_suite_steps(text)
    for (label, values), result, equal, debt, tree, guard_ok in itertools.product(
            PROBE_SCOPES, JOB_RESULTS, ("true", "false"), ("t1", ""), ("t1", "t2", ""), (True, False)):
        ran = bool(steps) and step_runs(steps[0], values)
        holds = equal == "true" and debt != ""
        want = sorted(([PROBE_PATH] if holds and result == "success" and ran and tree == debt else [])
                      + ([GUARD_PATH] if holds and guard_ok else []))
        try:
            got = proven_paths(text, expr, values, result, equal, debt, tree, guard_ok)
        except (KeyError, NameError, SyntaxError, TypeError, ValueError) as e:
            return ["%s reads %r, which no job or step of checks sets for this case" % (DEBT_PROOF_VAR, e)]
        if got != want:
            wrong.append("%s, %s %s, merge tree equal %s, its tree %r, debt tree %r, guard shards %s: names %s, want %s"
                         % (label, PROBE_JOB, result, equal, tree, debt, "green" if guard_ok else "red", got, want))
    return wrong


def all_proven_paths(text, expr):
    """The paths the proof names when every job that proves a suite succeeded on the debt step's tree: every path it can name."""
    return proven_paths(text, expr, PROBE_SCOPES[0][1], "success", "true", "t1", "t1", True)


class ChecksShardCases(unittest.TestCase):
    """The job that holds the Debt retire check waits for every Linux guard shard, and the check takes its proof from them.
    A shard job's result alone is no proof: a job whose steps all skip reads success. So the var is set only when every shard succeeded and the scope flag says
    the shards ran, and the merge commit they checked out holds the PR head's tree (TREE_STEP)."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.assertIsNotNone(job_block(self.text, CHECKS_JOB), "scope: checks.yml has no checks job")
        homes = debt_homes(self.text)
        self.assertEqual(len(homes), 1, "scope: the Debt retire check sits in %s, want one job" % homes)
        self.debt_job = homes[0]

    def debt_step(self):
        steps = [st for st in step_blocks(job_block(self.text, self.debt_job)) if RETIRE_RUN.search(run_body(st) or "")]
        self.assertEqual(len(steps), 1, "scope: checks.yml has %d steps in checks that run the Debt retire check, want 1" % len(steps))
        return steps[0]

    def proof_raw(self):
        env = step_env(self.debt_step())
        self.assertIn(DEBT_PROOF_VAR, env, "checks.yml: the Debt retire check sets no %s, so the guard shards' proof never reaches it" % DEBT_PROOF_VAR)
        return env[DEBT_PROOF_VAR]

    def test_g1_the_debt_retire_job_needs_scope_and_every_guard_shard(self):
        self.assertEqual(checks_needs_problems(job_needs_of(self.text, self.debt_job), self.debt_job), [])

    def test_g2_checks_runs_iff_scope_succeeded_and_records_only_is_not_set(self):
        self.assertEqual(checks_run_problems(self.text), [])

    def test_g3_the_debt_step_sets_the_proof_only_when_every_shard_scope_flag_and_trees_hold(self):
        wrong = proof_wrong(self.proof_raw())
        self.assertFalse(wrong, "%s is set wrongly in %d cases, first: %s" % (DEBT_PROOF_VAR, len(wrong), wrong[:1]))

    def test_g4_the_run_condition_check_refuses_each_wrong_if(self):
        """g4 is a real check: each wrong run condition for the Debt retire job's needs fails it, and the form the design uses passes."""
        needs = sorted(DEBT_NEEDS)
        for label, expr in (
            ("always() runs checks when scope is skipped or failed", "${{ always() }}"),
            ("!cancelled() alone runs checks when scope is skipped or failed", "${{ !cancelled() }}"),
            ("the scope result alone skips checks when a shard fails", "${{ needs.scope.result == 'success' }}"),
            ("no if: GitHub's success() over every need skips checks when a shard fails", None),
            ("the records-only skip is not read, so checks runs when it is set", "${{ !cancelled() && needs.scope.result == 'success' }}"),
        ):
            with self.subTest(defect=label):
                self.assertTrue(checks_if_problems(needs, expr), label)
        with self.subTest(defect="the form the design uses is accepted"):
            self.assertEqual(checks_if_problems(needs, "${{ !cancelled() && needs.scope.result == 'success' && "
                                                        "needs.scope.outputs.records_only_skip != 'true' }}"), [])
        from all_jobs_passed_rules import COMMENT_DELTA_CLAUSE  # the one home of the delta clauses
        with self.subTest(defect="the form with the comment clause is accepted once it comes off"):
            delta_form = (f"${{{{ !cancelled() && needs.scope.result == 'success' && "
                          f"({RECORDS_ONLY_CONDITION} || {COMMENT_DELTA_CLAUSE}) }}}}")
            self.assertEqual(checks_if_problems(needs, delta_off(CHECKS_JOB, delta_form)), [],
                             "checks' comment-only delta form is refused: the delta clauses checks names are not only the comment clause")
        with self.subTest(defect="the record-folder clause is refused, since checks takes no such clause"):
            # The literal is the refused form: the rules module no longer names the record-folder clause, so the test cannot import it.
            # The form is the one checks.yml named before, so delta_off strips it on a head that still names the clause.
            record_form = (f"${{{{ !cancelled() && needs.scope.result == 'success' && ({RECORDS_ONLY_CONDITION} || "
                           f"{COMMENT_DELTA_CLAUSE} || needs.scope.outputs.skip_record_delta == 'true') }}}}")
            self.assertTrue(checks_if_problems(needs, delta_off(CHECKS_JOB, record_form)),
                            "checks accepts the record-folder clause, so a decision, notes or debts file starts it on the skip")

    def test_g5_a_tree_step_in_checks_runs_before_the_debt_step_and_reads_the_pr_head(self):
        steps = debt_job_steps(self.text)
        ids = [step_key(st, "id") for st in steps]
        self.assertTrue(TREE_STEP in ids, "checks.yml: no step in checks has id %s (ids present: %s), so nothing compares the merge commit's tree with the PR head's"
                        % (TREE_STEP, [i for i in ids if i]))
        tree = steps[ids.index(TREE_STEP)]
        debt = [i for i, st in enumerate(steps) if RETIRE_RUN.search(run_body(st) or "")]
        self.assertTrue(debt, "scope: checks has no Debt retire step")
        self.assertLess(ids.index(TREE_STEP), debt[0], "the tree step runs after the Debt retire step, so the debt step's var reads no result")
        self.assertIn("HEAD_SHA", step_env(tree), "the tree step has no HEAD_SHA, so it cannot read the PR head's tree")

    def test_g6_the_tree_step_reads_equal_only_when_the_merge_commit_and_the_pr_head_hold_one_tree(self):
        steps = debt_job_steps(self.text)
        ids = [step_key(st, "id") for st in steps]
        self.assertTrue(TREE_STEP in ids, "checks.yml: no step in checks has id %s (ids present: %s)" % (TREE_STEP, [i for i in ids if i]))
        script = run_body(steps[ids.index(TREE_STEP)])
        self.assertTrue(script, "checks.yml: the tree step has no run script")
        for label, merge_of, head_is_readable, want_equal in (
            ("the merge commit and the PR head hold one tree", "head", True, True),
            ("the merge commit's tree differs from the PR head's", "base", True, False),
            ("the PR head's sha cannot be read", "head", False, False),
        ):
            with self.subTest(case=label):
                folder = tempfile.mkdtemp(prefix="tree-", dir=_test_temp.run_folder())
                self.addCleanup(shutil.rmtree, folder, True)
                head = tree_repo(folder, merge_of)
                outs, got = run_step_script(script, folder, head if head_is_readable else "0" * 40)
                equal = outs.get("equal", "")
                if want_equal:
                    self.assertEqual(equal, "true", "the tree step did not report the equal trees: %s" % got.stderr[-300:])
                else:
                    self.assertNotEqual(equal, "true", "the tree step reported equal trees for: %s" % label)

    def test_g6b_on_a_queue_run_the_shards_prove_the_group_tree_that_holds_the_pr_head(self):
        """The queue lands the group's tree, and the shards tested it. Main moves while a pull request waits, so that tree differs from the
        head's: the compare alone then ran the whole guard suite again, in the job that holds the queue."""
        steps = debt_job_steps(self.text)
        ids = [step_key(st, "id") for st in steps]
        self.assertTrue(TREE_STEP in ids, "checks.yml: no step in checks has id %s (ids present: %s)" % (TREE_STEP, [i for i in ids if i]))
        tree = steps[ids.index(TREE_STEP)]
        self.assertIn("QUEUED_HEAD", step_env(tree), "the tree step has no QUEUED_HEAD, so it cannot tell a queue run")
        folder = tempfile.mkdtemp(prefix="queue-tree-", dir=_test_temp.run_folder())
        self.addCleanup(shutil.rmtree, folder, True)
        head = tree_repo(folder, "base")  # the group's tree differs from the head's, and the group commit holds the head
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        outside = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit-tree", "HEAD^{tree}", "-m", "other"],
                                 cwd=folder, capture_output=True, text=True, env=env, check=True).stdout.strip()
        for label, queued, want_equal in (
            ("the group commit holds the queued head", head, True),
            ("the group commit does not hold the queued head", outside, False),
            ("the queued head cannot be read", "0" * 40, False),
            ("no queued head was read", "", False),
        ):
            with self.subTest(case=label):
                out = os.path.join(folder, "github-output.txt")
                if os.path.exists(out):
                    os.remove(out)
                outs, got = run_step_script(run_body(tree), folder, "", queued)
                self.assertEqual(outs.get("equal"), "true" if want_equal else "false", "%s: %s" % (label, got.stderr[-300:]))
                self.assertEqual(outs.get(SHARD_TREE_OUT), tree_of(folder), "the tree output is not the group's tree")

    def test_g6c_the_debt_step_names_the_whole_suite_as_a_shard_and_sets_no_process_count(self):
        """With no shard proof the step runs the whole guard suite. Named as shard 1/1, it takes one process per CPU; unnamed, it took 102
        minutes in one. Every Retire suite inherits the step's env, and hooks/test_guard.py refuses GUARD_JOBS beside MUTATE_ONLY."""
        step = self.debt_step()
        var, whole = WHOLE_SUITE_SHARD
        self.assertEqual(step_env(step).get(var), whole, "the Debt retire step names no whole-suite shard, so the guard suite runs in one process")
        self.assertNotIn("GUARD_JOBS", step, "GUARD_JOBS reaches a Retire suite that starts the guard suite with MUTATE_ONLY, and turns it red")
        cut = self.text.replace("%s: %s\n" % (var, whole), "%s: 1/2\n" % var, 1)
        self.assertNotEqual(cut, self.text, "the fixture: the step's shard line is not found")
        self.assertTrue([p for p in hardening_problems(cut) if "GUARD_SHARD appears" in p], "a Debt retire step that runs half the suite is not flagged")

    def test_g7_the_proof_names_every_linux_guard_shard_and_one_it_omits_is_refused(self):
        raw = self.proof_raw()
        named = set(re.findall(r"needs\.([\w-]+)\.result", raw))
        self.assertEqual(sorted(set(LINUX_GUARD_JOBS) - named), [],
                         "checks.yml: the Debt retire proof reads no result of these guard shards, so one can fail and still skip the suite")
        for shard in LINUX_GUARD_JOBS:
            with self.subTest(omits=shard):
                cut = raw.replace("needs.%s.result" % shard, "'success'")
                self.assertNotEqual(cut, raw, "the fixture: the proof reads no result of %s" % shard)
                self.assertTrue(proof_wrong(cut), "a proof that reads %s as success passes the suite when %s fails" % (shard, shard))

    def test_g8_one_shard_that_did_not_succeed_leaves_the_proof_unset(self):
        raw = self.proof_raw()
        for shard in LINUX_GUARD_JOBS:
            for result in ("failure", "skipped", "cancelled"):
                with self.subTest(shard=shard, result=result):
                    got = shard_tree_value(raw, {**ALL_SHARDS_OK, shard: result}, "true", "true", same_tree("t1"), "t1")
                    self.assertFalse(got, "%s is %r with %s %s, so the guard suite is skipped on a shard that did not pass"
                                     % (DEBT_PROOF_VAR, got, shard, result))

    def test_g9_each_linux_guard_shard_exposes_the_tree_it_tested_as_a_job_output(self):
        self.assertEqual(shard_tree_problems(self.text), [],
                         "checks.yml: a Linux guard shard exposes no tree from a step of its own, so the Debt retire proof cannot read the tree it tested")

    def test_g10_the_structure_check_names_the_shard_that_lacks_the_output(self):
        """g9 is a real check: a shard with its output step passes it, and a shard without one is named."""
        synthetic = (
            "  checks-guard:\n"
            "    outputs:\n"
            "      tree: ${{ steps.shard_tree.outputs.tree }}\n"
            "    steps:\n"
            "      - name: Record the tree\n"
            "        id: shard_tree\n"
            "        run: echo \"tree=$(git rev-parse 'HEAD^{tree}')\" >> \"$GITHUB_OUTPUT\"\n"
            "  checks-guard-2:\n"
            "    steps:\n"
            "      - name: Guard fixture suite (shard 2 of 4)\n"
            "        run: python3 hooks/test_guard.py\n"
        )
        named = [p.split(":", 1)[0] for p in shard_tree_problems(synthetic)]
        self.assertIn("checks-guard-2", named, "the structure check does not name a shard with no tree output: %r" % named)
        self.assertNotIn("checks-guard", named, "the structure check names a shard that has its tree output and step: %r" % named)

    def test_g11_each_shard_tree_step_writes_the_tree_of_its_checked_out_head(self):
        for shard in PROOF_JOBS:
            with self.subTest(shard=shard):
                step = shard_tree_step(self.text, shard)
                self.assertIsNotNone(step, "checks.yml: %s exposes no tree output from a step of its own, so it records no tree" % shard)
                folder = tempfile.mkdtemp(prefix="shard-tree-", dir=_test_temp.run_folder())
                self.addCleanup(shutil.rmtree, folder, True)
                head = tree_repo(folder, "base")  # the checkout's HEAD tree is the base's, not the PR head's
                outs, got = run_step_script(run_body(step), folder, head)
                self.assertEqual(outs.get(SHARD_TREE_OUT), tree_of(folder),
                                 "%s writes tree %r, not the tree of its checked-out HEAD: %s" % (shard, outs.get(SHARD_TREE_OUT), got.stderr[-300:]))

    def test_g12_the_debt_check_tree_step_writes_the_tree_of_its_checkout(self):
        steps = debt_job_steps(self.text)
        ids = [step_key(st, "id") for st in steps]
        self.assertTrue(TREE_STEP in ids, "checks.yml: no step in checks has id %s, so the Debt retire proof has no tree to compare" % TREE_STEP)
        folder = tempfile.mkdtemp(prefix="debt-tree-", dir=_test_temp.run_folder())
        self.addCleanup(shutil.rmtree, folder, True)
        head = tree_repo(folder, "base")
        outs, got = run_step_script(run_body(steps[ids.index(TREE_STEP)]), folder, head)
        self.assertEqual(outs.get(SHARD_TREE_OUT), tree_of(folder),
                         "%s writes tree %r, not the tree the Debt retire check runs on: %s" % (TREE_STEP, outs.get(SHARD_TREE_OUT), got.stderr[-300:]))

    def test_g13_the_proof_is_set_when_every_shard_tree_equals_the_debt_check_tree(self):
        got = shard_tree_value(self.proof_raw(), ALL_SHARDS_OK, "true", "true", same_tree("t1"), "t1")
        self.assertEqual(got, GUARD_PATH, "%s is %r when every shard and the debt check hold one tree, want %r" % (DEBT_PROOF_VAR, got, GUARD_PATH))

    def test_g14_one_shard_tree_that_differs_from_the_debt_tree_leaves_the_proof_unset(self):
        raw = self.proof_raw()
        for shard in LINUX_GUARD_JOBS:
            with self.subTest(differs=shard):
                trees = same_tree("t1")
                trees[shard] = "t2"
                got = shard_tree_value(raw, ALL_SHARDS_OK, "true", "true", trees, "t1")
                self.assertFalse(got, "%s is %r though %s tested a tree other than the debt check's" % (DEBT_PROOF_VAR, got, shard))

    def test_g15_one_shard_with_an_empty_tree_output_leaves_the_proof_unset(self):
        raw = self.proof_raw()
        for shard in LINUX_GUARD_JOBS:
            with self.subTest(empty=shard):
                trees = same_tree("t1")
                trees[shard] = ""
                got = shard_tree_value(raw, ALL_SHARDS_OK, "true", "true", trees, "t1")
                self.assertFalse(got, "%s is %r though %s wrote no tree output" % (DEBT_PROOF_VAR, got, shard))
        with self.subTest(empty="every shard and the debt check"):
            got = shard_tree_value(raw, ALL_SHARDS_OK, "true", "true", same_tree(""), "")
            self.assertFalse(got, "%s is %r though no tree was recorded anywhere" % (DEBT_PROOF_VAR, got))

    def test_g16_the_proof_reads_the_tree_rule_in_every_case(self):
        wrong = shard_tree_proof_wrong(self.proof_raw())
        self.assertFalse(wrong, "%s is set wrongly in %d cases, first: %s" % (DEBT_PROOF_VAR, len(wrong), wrong[:1]))

    def test_g18_the_probe_suite_is_proven_only_when_checks_14_ran_it_on_the_debt_tree(self):
        steps = probe_suite_steps(self.text)
        self.assertEqual(sorted(step_env(st).get("COMPLIANCE_SHARD") for st in steps), ["1/4", "2/4", "3/4", "4/4"],
                         "scope: %s does not run the probe suite in its four shards" % PROBE_JOB)
        self.assertEqual(len({step_key(st, "if") for st in steps}), 1, "scope: the four shard steps do not share one if:")
        self.assertEqual({step_runs(steps[0], values) for _, values in PROBE_SCOPES}, {True, False},
                         "scope: no scope state runs the shard steps, or none skips them")
        wrong = probe_proof_wrong(self.text, self.proof_raw())
        self.assertFalse(wrong, "%s is set wrongly in %d cases, first: %s" % (DEBT_PROOF_VAR, len(wrong), wrong[:1]))

    def test_g17_a_proof_that_reads_every_tree_passes_the_tree_rule(self):
        """The green control of the tree rule: a proof that reads each shard's tree and the debt check's tree passes the sweeps
        above and the older proof sweep, so g8, g13 to g16 can all go green."""
        ref = reference_proof()
        self.assertEqual(shard_tree_proof_wrong(ref), [], "the tree rule refuses a proof that reads every tree it names")
        self.assertEqual(proof_wrong(ref), [], "the older proof sweep refuses a proof that reads every tree it names")
        synthetic = ("  %s:\n    outputs:\n      tree: ${{ steps.t.outputs.tree }}\n    steps:\n      - name: tree\n        id: t\n"
                     "        if: ${{ needs.scope.outputs.doc_any == 'true' || (needs.scope.outputs.code == 'true' && "
                     "(needs.scope.outputs.suites == 'all' || contains(needs.scope.outputs.suites, ' %s '))) }}\n        run: true\n"
                     % (PROBE_JOB, PROBE_PATH))
        synthetic += "".join("      - name: shard %%d\n        if: ${{ needs.scope.outputs.doc_any == 'true' || (needs.scope.outputs.code == 'true' && "
                             "(needs.scope.outputs.suites == 'all' || contains(needs.scope.outputs.suites, ' %s '))) }}\n        run: %s\n"
                             % (PROBE_PATH, PROBE_CMD) % i for i in range(1, 5))
        self.assertEqual(probe_proof_wrong(synthetic, ref), [], "the probe rule refuses a proof that reads what it names")


# ---- The Debt retire check moves to its own job, CHECKS_DEBT_JOB, which needs scope and every Linux guard shard (the shards it reads
# its proof from). checks then needs scope alone, so a red guard shard no longer holds back checks' lint suites. The job name is a
# literal here: before the job exists these cases fail on the assert, not on a crash over a missing name.
class DebtRetireJob(unittest.TestCase):
    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def test_a_checks_needs_only_scope(self):
        needs = job_needs_of(self.text, CHECKS_JOB)
        self.assertEqual(sorted(needs), ["scope"], "checks needs %s, want only scope: a guard shard still holds back its lint suites" % needs)

    def test_b_the_debt_retire_step_sits_only_in_its_job_and_that_job_needs_scope_and_the_shards(self):
        homes = debt_homes(self.text)  # the scope first: which job holds the step
        self.assertEqual(homes, [CHECKS_DEBT_JOB], "the %s step sits in %s, want only %s" % (DEBT_STEP_NAME, homes, CHECKS_DEBT_JOB))
        self.assertEqual(checks_needs_problems(job_needs_of(self.text, CHECKS_DEBT_JOB), CHECKS_DEBT_JOB), [])

    def test_c_the_debt_retire_job_joins_the_suite_split_and_both_fan_ins(self):
        for label, names in (("CHECKS_SUITE_JOBS", CHECKS_SUITE_JOBS),
                             ("the needs of all-jobs-passed", job_needs_of(self.text, ALL_JOBS_PASSED_JOB)),
                             ("the needs of ci-done", job_needs_of(self.text, "ci-done"))):
            with self.subTest(home=label):
                self.assertIn(CHECKS_DEBT_JOB, names, "%s does not name %s" % (label, CHECKS_DEBT_JOB))

    def test_d_the_debt_retire_job_has_checks_job_level_if_word_for_word(self):
        # checks' if is the run condition, with the comment delta clause. A comment-only run sets records_only_skip and
        # skip_comment_delta both; checks runs then, so the Debt retire check must run then too (its if is read from checks here).
        self.assertIsNotNone(job_block(self.text, CHECKS_DEBT_JOB), "checks.yml has no %s job" % CHECKS_DEBT_JOB)
        want = job_if_of(self.text, CHECKS_JOB)
        self.assertIsNotNone(want, "checks.yml: checks has no job-level if to copy")
        got = job_if_of(self.text, CHECKS_DEBT_JOB)
        self.assertEqual(got, want, "%s if differs from checks' if, so a comment-only run skips the Debt retire check: %s" % (CHECKS_DEBT_JOB, got))


class FixturelessFamilyJob(unittest.TestCase):
    """F2. The fixtureless family is opt-in: an unfiltered run does not reach its fresh check, so the FIXTURELESS_SHARDS jobs must
    name the family as GUARD_FAMILY=fixtureless and run the guard runner. Named failure: a shard runs in no job, so its fresh
    checks never run in CI, and a member that reads an unbuilt fixture goes unseen."""

    def test_one_step_runs_the_fixtureless_family(self):
        with open(CHECKS, encoding="utf-8") as f:
            jobs = all_jobs(f.read())
        homes = sorted((name, st["env"].get(FIXTURELESS_SHARD_VAR)) for name, job in jobs.items() for st in job["steps"]
                       if (st.get("env") or {}).get("GUARD_FAMILY") == "fixtureless" and st.get("run") == "python3 hooks/test_guard.py")
        self.assertEqual(homes, sorted(FIXTURELESS_SHARDS.items()),
                         "want one step per shard that runs python3 hooks/test_guard.py with GUARD_FAMILY=fixtureless")


# A step that reads what earlier steps did: a status function other than `!cancelled()`, or a step or job result. Quoted text is no read.
STATUS_READ = re.compile(r"\b(?:success|failure)\s*\(|\bsteps\.|\bjob\.status\b")
STEP_FILE_WRITE = re.compile(r"GITHUB_(?:ENV|PATH|OUTPUT)")


def every_step(text, job):
    """Each step of `job`, the red-job wake step too (step_blocks leaves it out)."""
    return [p for p in re.split(r"^(?=      - )", job_block(text, job) or "", flags=re.M) if p.startswith("      - ")]


def in_background(st):
    return drop_comment(step_key(st, "background") or "") == "true"


class BackgroundSuites(unittest.TestCase):
    """checks.yml: the suite steps of BACKGROUND_JOBS run side by side on the runner's four CPUs, and one wait step ends them."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()

    def background_jobs(self):
        """(job, all its steps) for each listed job, after asserting that each holds a background step, so no case reads nothing."""
        jobs = [(job, every_step(self.text, job)) for job in BACKGROUND_JOBS]
        none = [job for job, steps in jobs if not any(map(in_background, steps))]
        self.assertEqual(none, [], "these listed jobs have no background step, so their suites run one after another: %s" % none)
        return jobs

    def test_each_suite_step_of_a_listed_job_runs_in_the_background_and_of_no_other(self):
        from test_ci_scope import runs_suite  # lazy: test_ci_scope imports this module
        self.assertEqual([job for *_, job in IN_JOB_SHARDS if job not in BACKGROUND_JOBS], [],
                         "these jobs hold the shards of one suite and are not listed to run them side by side")
        in_row = []
        for job in BACKGROUND_JOBS:
            suites = [st for st in every_step(self.text, job) if runs_suite(st)]
            self.assertTrue(suites, "the fixture: %s holds no suite step" % job)
            in_row += ["%s / %s" % (job, step_key(st, "name")) for st in suites if not in_background(st)]
        self.assertEqual(in_row, [], "%d suite step(s) lack `background: true`, so the run waits on each in turn: %s" % (len(in_row), in_row[:5]))
        other = [job for job in job_names(self.text) if job not in BACKGROUND_JOBS and any(map(in_background, every_step(self.text, job)))]
        self.assertEqual(other, [], "these unlisted jobs run steps side by side, where a time limit or a shared file can turn a run red: %s" % other)

    def test_each_background_job_has_one_wait_step_after_its_background_steps_and_before_the_wake(self):
        for job, steps in self.background_jobs():
            with self.subTest(job=job):
                waits = [i for i, st in enumerate(steps) if is_wait_step(st)]
                self.assertEqual(len(waits), 1, "%s has %d wait steps, want one: with none, the job ends before a suite reports" % (job, len(waits)))
                self.assertIsNone(step_key(steps[waits[0]], "if"), "%s: GitHub refuses the whole file for an `if:` on a wait step, so no job runs" % job)
                late = [step_key(st, "name") for st in steps[waits[0]:] if in_background(st)]
                self.assertEqual(late, [], "%s: these background steps start after the wait, so the wake step does not see them fail: %s" % (job, late))
                early = [i for i, st in enumerate(steps) if WAKE_STEP.search(st) and i < waits[0]]
                self.assertEqual(early, [], "%s: the wake step runs before the wait, so a red suite wakes no session" % job)

    def test_no_background_step_hands_anything_to_a_later_step(self):
        for job, steps in self.background_jobs():
            bad = [step_key(st, "name") or step_key(st, "uses") for st in steps if in_background(st) and (
                step_key(st, "id") is not None or step_key(st, "uses") is not None
                or STEP_FILE_WRITE.search("\n".join(ln for ln in st.split("\n") if not ln.lstrip().startswith("#"))))]
            self.assertEqual(bad, [], "%s: a later step can start before these background steps set what it reads "
                             "(an id, a uses: step, or a write to GITHUB_ENV, GITHUB_PATH or GITHUB_OUTPUT): %s" % (job, bad))

    def test_a_step_that_reads_a_background_steps_result_comes_after_the_wait(self):
        for job, steps in self.background_jobs():
            first = next(i for i, st in enumerate(steps) if in_background(st))
            end = next((i for i, st in enumerate(steps) if is_wait_step(st)), len(steps))
            early = []
            for st in steps[first:end]:
                cond = re.sub(r"'(?:[^']|'')*'", "''", drop_comment(step_key(st, "if") or ""))
                if not in_background(st) and ("!cancelled()" not in cond or STATUS_READ.search(cond)):
                    early.append(step_key(st, "name") or step_key(st, "uses"))
            self.assertEqual(early, [], "%s: these steps judge the job's result before the background suites end, so a red suite is "
                             "missed: %s" % (job, early))


if __name__ == "__main__":
    unittest.main()
