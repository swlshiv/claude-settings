#!/usr/bin/env python3
"""Mutation test for janitor/sweep.py and hooks/guard.py's sweep-facing primitives.

Stdlib only. Same shape and vocabulary as hooks/mutate_guard.py (KILLED / SURVIVED / WRONG
CAUSE) and the same fifth field: the case name a mutant's own FAIL lines must carry, so a kill
on an unrelated case never counts as proof. `python3 janitor/mutate_sweep.py` either kills
every mutant below or names the ones it does not.

WHY TWO TARGETS, NOT ONE. janitor/sweep.py holds no code of its own for the ancestor test, the
`git cherry` patch test, the remote-contains test, or the pid-vs-start-time liveness read: it
calls hooks/guard.py's own tested primitives for each. A mutation test that only edited sweep.py
could touch none of those four protections. So a mutant carries a TARGET ("sweep" or "guard")
and this file mutates a copy of whichever file holds the line.

A THIRD TARGET, "session_end_sweep", covers the SessionEnd hook itself (janitor/session_end_
sweep.py), proven against its own suite (janitor/test_session_end_sweep.py) instead of
test_sweep.py -- see SUITE_FOR_TARGET below. Its scaffold also carries a copy of the real
REPO_ROOT/settings.json, never mutated, because that suite's HookBudgetFitsUnderItsHostCeiling
arm reads it.

WHY A SCAFFOLD DIRECTORY, NOT AN ENV VAR. hooks/test_guard.py and hooks/test_config_watch.py
each read a `*_UNDER_TEST` environment variable naming the copy to import (see
hooks/mutate_guard.py's own TARGETS table). janitor/test_sweep.py has no such variable. So this
mutation test rebuilds the two-directory shape (`hooks/`, `janitor/`) that `janitor/test_sweep.py`
computes its own import path from (`HERE = dirname(test_sweep.py)`, `REPO_ROOT = dirname(HERE)`,
`sys.path.insert(0, REPO_ROOT/hooks)`) inside a fresh temporary directory per mutant, and
copies the REAL `janitor/test_sweep.py` into it byte for byte. Running that copy from that
scaffold makes `import sweep` and `import guard` resolve to whichever copies -- mutated or
real -- this mutation test placed next to it. The real `janitor/test_sweep.py` on disk is never
touched, and nothing is left behind: see `run_mutant` and `main`'s `finally`.

A MUTATION WHOSE ANCHOR TEXT IS NOT FOUND is STALE and fails loudly, the same rule
hooks/mutate_guard.py enforces, checked for every mutation before any suite runs.

A RED SUITE IS NOT ENOUGH. `janitor/test_sweep.py` runs as plain `unittest.main(verbosity=2)`,
which prints its per-case progress and its failure headings to STDERR, not STDOUT. Both streams
are scanned for lines containing "FAIL", and a mutant's death only counts when the required
case name shows up in one of them: a mutant that crashes the suite, or that some UNRELATED case
happens to catch, is WRONG CAUSE, not KILLED.

A CLEAN LAYOUT MUST RUN ITS SUITE. A mutant's FAIL lines prove a kill only when the same unmutated
layout passes its suite. So each suite that has a chosen, unskipped mutant gets one control: one filtered
run of that suite on an unmutated scaffold in its own folder (`run_control`). The folder is removed before
the next job starts, and the control runs inside the MUTATE_JOBS cap. A red, empty or raising control reads
that suite's mutants UNKNOWN and exits 1. Cost: one filtered suite run and one temp scaffold per suite per
run. It writes no log, starts no timer, and leaves no long-lived process beyond the run's own pool.

A mutant no case kills is a survivor, and the run exits 1.

Run:
    python3 janitor/mutate_sweep.py
Only some mutants (label fragments, comma-separated; every anchor is still checked):
    MUTATE_ONLY="deadline,oldest first" python3 janitor/mutate_sweep.py
"""
import functools
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "hooks"))
import mutate_shared  # noqa: E402

SWEEP = os.path.join(HERE, "sweep.py")
SUITE = os.path.join(HERE, "test_sweep.py")
GUARD = os.path.join(REPO_ROOT, "hooks", "guard.py")

# A third target, added for the SessionEnd hook's own budget protection (remaining-time
# spend): the hook has its own suite, test_session_end_sweep,
# which additionally reads the real REPO_ROOT/settings.json (HookBudgetFitsUnderItsHostCeiling)
# -- so its scaffold needs that file too, never mutated, copied alongside the rest.
SESSION_END_SWEEP = os.path.join(HERE, "session_end_sweep.py")
SESSION_END_SUITE = os.path.join(HERE, "test_session_end_sweep.py")
SETTINGS_JSON = os.path.join(REPO_ROOT, "settings.json")

# A fourth target: the agent-end reaper. Its cases live in test_sweep.py (AgentEndReapTests), and
# that suite imports it, so every scaffold carries a copy, mutated or not.
AGENT_END_REAP = os.path.join(HERE, "agent_end_reap.py")

SOURCES = {"sweep": SWEEP, "guard": GUARD, "session_end_sweep": SESSION_END_SWEEP,
           "agent_end_reap": AGENT_END_REAP}
# Each guard sibling module, hooks/guard_<name>.py, is a target keyed `guard_<name>`. Every
# scaffold carries the whole guard family, so `import guard` finds its siblings there.
SOURCES.update({
    os.path.splitext(os.path.basename(path))[0]: path
    for path in mutate_shared.guard_files(os.path.dirname(GUARD)) if path != GUARD
})
# hooks/git_reads.py holds the reads sweep.py and session_end_sweep.py call, so it is a target too.
GIT_READS = os.path.join(REPO_ROOT, "hooks", "git_reads.py")
SOURCES["git_reads"] = GIT_READS
# The same file again, for the dead-ref-lock rows: their cases live in hooks/test_git_reads.py, which drives the merge tool's callers.
LOCK_READS = "git_reads_locks"
SOURCES[LOCK_READS] = GIT_READS
# The platform adapters that answer for one pid and end a timed-out tree. sweep.py and mail.py read
# _nowindow.pid_running. No other mutation run holds these files. merge.py's line over that answer has no row: merge/test_merge.py
# imports suites and records from most of the tree, which no scaffold here holds. Each key is one file and one suite:
# the mutated text replaces that one file in the scaffold.
PID_SOURCES = {
    "nowindow": os.path.join(REPO_ROOT, "hooks", "_nowindow.py"),
    "nowindow_posix": os.path.join(REPO_ROOT, "hooks", "_nowindow.py"),
    "mail": os.path.join(REPO_ROOT, "hooks", "mail.py"),
}
SOURCES.update(PID_SOURCES)


def is_guard_key(name: str) -> bool:
    """True for "guard", each "guard_<name>" sibling key, and "git_reads"."""
    return name == "guard" or name.startswith("guard_") or name == "git_reads"


# Which suite proves a mutation of a given target. Every "sweep"/"guard" mutant is proven against
# test_sweep.py, exactly as before; "session_end_sweep" mutants are proven against the hook's own
# suite instead.
SUITE_FOR_TARGET = {
    **{name: "test_sweep.py" for name in SOURCES if is_guard_key(name)},
    "sweep": "test_sweep.py",
    "guard": "test_sweep.py",
    "session_end_sweep": "test_session_end_sweep.py",
    "agent_end_reap": "test_sweep.py",
    LOCK_READS: "../hooks/test_git_reads.py",
    "nowindow": "test_sweep.py",
    "nowindow_posix": "../hooks/test_nowindow.py",
    "mail": "../hooks/test_mail_wait.py",
}

# (label, target, anchor text found once in the source, its mutated replacement, the case name
# (or a distinctive fragment of it) that MUST appear among the suite's own FAIL lines). One
# mutant per PROTECTION, not per line: the seven refusals, the keep rule in both directions, the
# only-copy remote-contains test, the pid-vs-start-time liveness read, the tombstone's write
# order, the purge's age source, and the --confirm check. `target` says which file's copy carries
# the anchor: "sweep" for janitor/sweep.py's own code, "guard" or "guard_<name>" for the guard
# module that holds the primitive sweep.py calls and never re-implements (see the module docstring
# above).
MUTATIONS = [
    # ---- a tracked file under assume-unchanged or skip-worktree keeps its tree ----
    ('hidden edit: the judge sends a reap on unasked',
     'sweep',
     'return (_hidden_edit_keep(path) if decision["action"] == "reap" else None) or decision',
     'return decision',
     'test_a_hidden_edit_beside_an_ordinary_dirty_one_keeps_the_tree'),
    ('hidden edit: the removal does not ask again',
     'sweep',
     'hidden = _hidden_edit_keep(path)\n',
     'hidden = None\n',
     'test_a_hidden_edit_written_after_the_judge_keeps_the_tree'),
    ('hidden edit: only skip-worktree counts',
     'sweep',
     '(parts[0].islower() or parts[0] == "S")',
     '(parts[0] == "S")',
     'test_a_hidden_edit_keeps_a_clean_tree'),
    ('hidden edit: only assume-unchanged counts',
     'sweep',
     '(parts[0].islower() or parts[0] == "S")',
     'parts[0].islower()',
     'test_a_hidden_edit_keeps_a_clean_tree'),
    ('hidden edit: the sparse setting is dropped',
     'sweep',
     '"-c", "sparse.expectFilesOutsideOfPatterns=true",\n',
     '\n',
     'test_an_edit_outside_a_sparse_cone_keeps_the_tree'),
    ('hidden edit: a failed ls-files reads as clean',
     'sweep',
     'if listed is None or listed.returncode != 0:\n        return _blind(path, NO_HIDDEN)',
     'if listed is None or listed.returncode != 0:\n        return None',
     'test_a_failed_hidden_bit_read_keeps_the_tree'),
    ('hidden edit: a failed hash-object reads as clean',
     'sweep',
     'if len(made) != len(files):\n            return _blind(path, NO_HIDDEN)',
     'if len(made) != len(files):\n            return None',
     'test_a_failed_hidden_bit_read_keeps_the_tree'),
    ('hidden edit: the content is not compared',
     'sweep',
     'differs += [name for (name, blob), got in zip(files.items(), made) if got != blob]',
     'differs += []',
     'test_a_hidden_edit_keeps_a_clean_tree'),
    ('hidden edit: a keep leaves the lifted lock off',
     'sweep',
     'lifted the lock before it stopped processes\n            decision["relocked"] = relock_worktree(root, path, decision)',
     'lifted the lock before it stopped processes\n            pass',
     'test_a_hidden_edit_keep_puts_back_a_lock_already_lifted'),
    # ---- a kept tree says what could not be read: each anchor is the reason phrase, one double-quoted literal in sweep.py ----
    ('a conflicted index reads as unreadable',
     'sweep',
     '"the index holds an unmerged path"',
     '""',
     'test_a_stopped_merge_that_cannot_be_archived_keeps_the_tree'),
    ('failed read not named: git status',
     'sweep',
     '"git status could not be read"',
     '""',
     'test_a_failed_read_keeps_the_tree_and_is_named'),
    ('failed read not named: the ignored read',
     'sweep',
     '"git status --ignored could not be read"',
     '""',
     'test_a_failed_read_keeps_the_tree_and_is_named'),
    ('failed read not named: the idle read',
     'sweep',
     '"the idle time could not be read"',
     '""',
     'test_a_failed_read_keeps_the_tree_and_is_named'),
    ('failed read not named: the pushed check',
     'sweep',
     '"the pushed check could not be read"',
     '""',
     'test_a_failed_read_keeps_the_tree_and_is_named'),
    ('failed read not named: the merged check',
     'sweep',
     '"the merged check could not be read"',
     '""',
     'test_a_failed_read_keeps_the_tree_and_is_named'),
    ('failed read not named: the tracking refs',
     'sweep',
     '"the remote-tracking refs could not be read"',
     '""',
     'test_a_failed_read_keeps_the_tree_and_is_named'),
    ('failed read not named: the dirty files',
     'sweep',
     '"the dirty files could not be read"',
     '""',
     'test_a_failed_read_keeps_the_tree_and_is_named'),
    ('failed read not named: the unpushed commits',
     'sweep',
     '"the unpushed commits could not be read"',
     '""',
     'test_a_failed_read_keeps_the_tree_and_is_named'),
    ('a failed fetch is not reported',
     'sweep',
     'git fetch failed:',
     '',
     'test_a_failed_fetch_is_reported_once_and_is_no_trees_reason'),
    ('a failed fetch is added to the reason of a tree with a failed read',
     'sweep',
     '        result["worktrees"].append(decision)\n        if entry.get("pushed_head"):',
     '        if _is_blind(decision["reason"]) and result.get("fetch_failed"):\n'
     '            decision["reason"] += ": fetch failed"\n'
     '        result["worktrees"].append(decision)\n        if entry.get("pushed_head"):',
     'test_a_failed_fetch_is_reported_once_and_is_no_trees_reason'),
    # ---- what a keep's line says: the archive, the failed lock read, the unscanned counts ----
    ('kept line: no keep names the archive',
     'sweep',
     'decision["reason"] += words',
     'pass',
     'test_a_live_lock_taken_after_the_listing_keeps_the_tree'),
    ('kept line: a removal keep does not name the archive',
     'sweep',
     '    _remove_worktree(root, path, decision)\n    _name_archive(decision)\n',
     '    _remove_worktree(root, path, decision)\n',
     'test_a_hidden_edit_keep_puts_back_a_lock_already_lifted'),
    ('kept line: a keep made in the sweep pass does not name the archive',
     'sweep',
     '_name_archive(decision)  # a keep from any step above',
     'pass  # a keep from any step above',
     'test_a_dirty_archive_that_does_not_happen_names_the_unpushed_archive'),
    ('kept line: an unread idle time behind a lock is not named',
     'sweep',
     'else NO_IDLE if own is True',
     'else "" if own is True',
     'test_an_unreadable_ancestor_read_keeps_the_own_lock'),
    ('kept line: a refused repository counts its leftover folders',
     'sweep',
     'and not sum(husk_counts.values()):',
     'and False:',
     'test_fast_run_gives_no_stray_count_for_a_repository_it_refuses'),
    ('kept line: a lock date that cannot be parsed is not named',
     'sweep',
     '            return NO_LOCK\n    return NO_PROCESSES',
     '            return ""\n    return NO_PROCESSES',
     'test_unreadable_lock_start_keeps'),
    ('kept line: an unread process start is not named',
     'sweep',
     '            return NO_LOCK\n    return NO_PROCESSES',
     '            return NO_LOCK\n    return ""',
     'test_unreadable_process_start_is_unknown_not_stale'),
    ('kept line: an unread parent process is not named',
     'sweep',
     'else NO_PARENT if own is None',
     'else "" if own is None',
     'test_an_unreadable_ancestor_read_keeps_the_own_lock'),
    ('kept line: an unread merged check behind a lock is not named',
     'sweep',
     'else NO_MERGED if ready is None else None)',
     'else "" if ready is None else None)',
     'test_an_unreadable_ancestor_read_keeps_the_own_lock'),
    ('kept line: a live holder gains a failed-read phrase',
     'sweep',
     'else NO_MERGED if ready is None else None)',
     'else NO_MERGED if ready is None else NO_PROCESSES)',
     'test_running_agent_lock_keeps'),
    ('kept line: a --branches run does not mark its counts unscanned',
     'sweep',
     'result["strays_unscanned"] = True',
     'result["strays_unscanned"] = mode == "fast"',
     'test_fast_run_says_the_strays_were_not_scanned'),
    ('kept line: the unscanned leftover folders print as a count',
     'sweep',
     '    elif unscanned:\n        print("  leftover folders: %s" % unscanned, file=out)\n',
     '',
     'test_fast_run_says_the_strays_were_not_scanned'),
    ('kept line: a full sweep prints unknown',
     'sweep',
     'for r in results if r.get("strays_unscanned")), None)',
     'for r in results), None)',
     'test_fast_run_says_the_strays_were_not_scanned'),
    # ---- agent end and the archive push: why nothing went, one push URL, a stopped read ----
    ('agent end: a failed status read gives no reason',
     "sweep",
     'return {"notArchived": "unpushed: git status could not be read"}\n',
     'return {}\n',
     'test_agent_end_unreadable_read_says_why_and_pushes_nothing'),
    ('agent end: a failed live-session read gives no reason',
     "sweep",
     'return {"notArchived": "unpushed: the live sessions could not be read"}\n',
     'return {}\n',
     'test_agent_end_unreadable_read_says_why_and_pushes_nothing'),
    ('agent end: a failed merged read gives no reason',
     "sweep",
     'return {"notArchived": "unpushed: whether HEAD is merged could not be read"}\n',
     'return {}\n',
     'test_agent_end_unreadable_read_says_why_and_pushes_nothing'),
    ('split push URL: the archive push goes anyway (agent end)',
     "sweep",
     '    if pushed_to.stdout.splitlines() != fetched.stdout.splitlines():\n',
     '    if False:\n',
     'test_agent_end_split_push_url_pushes_nothing_to_either'),
    ('split push URL: the archive push goes anyway (unpushed sweep)',
     "sweep",
     '    if pushed_to.stdout.splitlines() != fetched.stdout.splitlines():\n',
     '    if False:\n',
     'test_split_push_url_keeps_the_unpushed_tree'),
    ('split push URL: the archive push goes anyway (dirty archive)',
     "sweep",
     '    if pushed_to.stdout.splitlines() != fetched.stdout.splitlines():\n',
     '    if False:\n',
     'test_split_push_url_keeps_the_dirty_tree'),
    ('split push URL: only remote.origin.pushurl is checked',
     "sweep",
     '    if pushed_to.stdout.splitlines() != fetched.stdout.splitlines():\n',
     '    if (git_reads._git(path, "config", "remote.origin.pushurl").stdout.strip()\n            or fetched.stdout.strip()) != fetched.stdout.strip():\n',
     'test_agent_end_split_push_url_pushes_nothing_to_either'),
    ('split push URL: only remote.origin.pushurl is checked (unpushed sweep)',
     "sweep",
     '    if pushed_to.stdout.splitlines() != fetched.stdout.splitlines():\n',
     '    if (git_reads._git(path, "config", "remote.origin.pushurl").stdout.strip()\n            or fetched.stdout.strip()) != fetched.stdout.strip():\n',
     'test_split_push_url_keeps_the_unpushed_tree'),
    ('remote ref: a read stopped on a hang is an answer',
     "sweep",
     '    if code != 0 or stopped:\n        return None\n    for line in listed',
     '    if code != 0:\n        return None\n    for line in listed',
     'test_remote_ref_of_a_read_stopped_on_a_hang_is_unknown'),
    # ---- the seven refusals (plan, "the refusals") ----
    ("refusal: the protected prefix never keeps a branch",
     "sweep",
     '    for prefix in protected_prefixes:\n'
     '        if branch.startswith(prefix):\n'
     '            return {"name": branch, "action": "keep", "reason": "protected-prefix:" + prefix}',
     '    for prefix in protected_prefixes:\n'
     '        if False:\n'
     '            return {"name": branch, "action": "keep", "reason": "protected-prefix:" + prefix}',
     "test_refusal_protected_prefix"),
    ("refusal: a checked-out branch is reaped anyway",
     "sweep",
     '    if branch in checked_out_branches:\n'
     '        return {"name": branch, "action": "keep", "reason": "checked-out"}',
     '    if branch in checked_out_branches and False:\n'
     '        return {"name": branch, "action": "keep", "reason": "checked-out"}',
     "test_refusal_checked_out_branch"),
    ("same-run cut: a removed worktree no longer releases its branch",
     "sweep",
     '                            if e.get("branch") and e["path"] not in removed}\n',
     '                            if e.get("branch")}\n',
     "test_confirm_removes_the_worktree_and_its_branch_in_one_run"),
    ("same-run cut: a removed worktree frees its branch name for a kept second holder",
     "sweep",
     '                            if e.get("branch") and e["path"] not in removed}\n',
     '                            if e.get("branch") and e["branch"] not in '
     '{x["branch"] for x in entries if x["path"] in removed}}\n',
     "test_a_second_kept_worktree_on_the_same_branch_keeps_it_held"),
    ("same-run cut: a failed removal still releases its branch",
     "sweep",
     '        gone = gone and not decision.get("error")\n',
     '        gone = gone\n',
     "test_a_failed_removal_keeps_the_branch_held"),
    ("same-run cut: a kept worktree releases its branch",
     "sweep",
     '        gone = decision["action"] == "reap"\n',
     '        gone = True\n',
     "test_a_kept_worktree_keeps_its_branch_held"),
    ("modes: --root accepts a primary whose common dir is not the original",
     "sweep",
     '                _is_toplevel(primary) and os.path.normcase(',
     '                _is_toplevel(primary) or os.path.normcase(',
     "test_root_whose_git_dir_sits_in_another_repos_root_exits_1"),
    ("modes: --root accepts a clone whose git dir is not under its own folder",
     "sweep",
     '        if primary is not None and not (\n',
     '        if False and not (\n',
     "test_root_in_a_separate_git_dir_clone_exits_1"),
    ("modes: --tier1 waits for --confirm again",
     "sweep",
     '    if mode == "tier1":\n        confirm = True\n',
     '    if mode == "tier1":\n        confirm = confirm\n',
     "test_tier1_prunes_stale_registrations_with_no_confirm_and_touches_nothing_else"),
    ("modes: --tier1 reaps branches too",
     "sweep",
     '    branches = [] if mode in ("tier1", "fast") else list_local_branches(root)\n',
     '    branches = list_local_branches(root)\n',
     "test_tier1_prunes_stale_registrations_with_no_confirm_and_touches_nothing_else"),
    ("modes: --branches removes worktrees",
     "sweep",
     '    judged = _oldest_idle_first(to_judge) if mode in ("full", "fast") else []\n',
     '    judged = _oldest_idle_first(to_judge)\n',
     "test_branches_reaps_a_merged_branch_but_removes_no_worktree_and_holds_theirs"),
    ("modes: --branches prunes registrations",
     "sweep",
     '    if mode not in ("branches", "fast"):\n        result["pruned"] =',
     '    if True:\n        result["pruned"] =',
     "test_branches_reaps_a_merged_branch_but_removes_no_worktree_and_holds_theirs"),
    ("modes: --branches reaps on an empty worktree list",
     "sweep",
     '    if mode == "branches" and not entries:\n',
     '    if False:\n',
     "test_branches_refuses_when_the_worktree_list_is_empty"),
    ("modes: --root keeps a worktree path instead of its primary checkout",
     "sweep",
     '        roots.append(primary)\n',
     '        roots.append(os.path.abspath(args.root))\n',
     "test_root_resolves_a_linked_worktree_to_its_primary_checkout"),
    ("modes: --root outside a repository exits 0",
     "sweep",
     '            print("janitor: %s is not inside a repository" % args.root, file=sys.stderr)\n            return 1\n',
     '            print("janitor: %s is not inside a repository" % args.root, file=sys.stderr)\n            return 0\n',
     "test_root_outside_any_repository_exits_1"),
    ("modes: a single-tier mode still runs the process tiers",
     "sweep",
     '    if mode != "full":\n        return 0\n',
     '    if False:\n        return 0\n',
     "test_single_tier_modes_do_no_process_work"),
    ("refusal: a dirty worktree no longer keeps",
     "sweep",
     '    if dirty:\n'
     '        return {"path": path, "action": "keep", "reason": "dirty"}',
     '    if False:\n'
     '        return {"path": path, "action": "keep", "reason": "dirty"}',
     "test_refusal_dirty_worktree"),
    ("refusal: a live session no longer keeps its worktree",
     "sweep",
     '        return _blind(path, NO_SESSIONS)\n'
     '    if live:\n'
     '        return {"path": path, "action": "keep", "reason": "live-session"}',
     '        return _blind(path, NO_SESSIONS)\n'
     '    if False:\n'
     '        return {"path": path, "action": "keep", "reason": "live-session"}',
     "test_refusal_live_session_worktree"),
    ("refusal: a locked worktree no longer keeps",
     "sweep",
     '    if entry.get("locked_reason") is not None:\n'
     '        holder = entry.get("locked_reason") or "locked"',
     '    if False:\n'
     '        holder = entry.get("locked_reason") or "locked"',
     "test_refusal_locked_worktree_names_its_holder"),
    ("refusal: main/master is no longer exempt",
     "sweep",
     '    if branch in ("main", "master"):\n'
     '        return {"name": branch, "action": "keep", "reason": "default-branch"}',
     '    if branch in ("no-such-default-branch",):\n'
     '        return {"name": branch, "action": "keep", "reason": "default-branch"}',
     "test_refusal_default_branch_itself"),
    # only_on="posix": test_refusal_unreadable_subject_is_kept drives its subject through a
    # blind-git PATH stand-in. On Windows a list-form subprocess call never reaches a PATH shim
    # (decisions/list-form-subprocess-ignores-a-path-shim-on-windows.md), so `empty` never comes
    # back None and the case is skipped there: it cannot prove this mutant.
    ("refusal: an unreadable branch subject reaps instead of keeping",
     "sweep",
     '    if label is None:\n'
     '        return {"name": branch, "action": "keep", "reason": "unreadable-subject: " + NO_MERGED}',
     '    if False:\n'
     '        return {"name": branch, "action": "keep", "reason": "unreadable-subject: " + NO_MERGED}',
     "test_refusal_unreadable_subject_is_kept",
     "posix"),
    # decide_worktree reads "unreadable" four times over: dirty, the git-ignored entries, live and
    # pushed. Dirty, live and pushed each have their own `is None` guard here. The fourth keep sits in
    # `_ignored_keep`, another function, so one anchor cannot reach it; this row filters its result at
    # the one call site instead. `_ignored_keep` returns the unreadable keep only for `lines is None`,
    # so that is the only result dropped, and its ignored-kept keeps stay. hooks/test_guard.py's
    # blind-git fixture makes EVERY git read None at once, so dropping one guard alone is masked by the
    # next. This mutant drops all four together, the only way to make this protection (an unreadable
    # subject KEEPS, never reaps) absent under that fixture. The lock is not a git read any more
    # (parse_worktree_list reads it once per pass), so it is not one of the four.
    # only_on="posix": test_refusal_unreadable_subject_worktree's blind-git PATH stand-in is never
    # reached by a list-form subprocess call on Windows, so this suite's case is skipped there and
    # cannot prove this mutant.
    ("refusal: no unreadable worktree subject keeps any more (all four reads)",
     "sweep",
     '    if dirty is None:\n'
     '        return _blind(path, NO_STATUS)\n'
     '    if dirty:\n'
     '        return {"path": path, "action": "keep", "reason": "dirty"}\n'
     '    # One read for the git-ignored entries: a tree holding one outside the throwaway set stays\n'
     '    # (decided 12:24 CST Nov 30, 2026). Every route that removes a tree judges through this function.\n'
     '    kept_ignored = _ignored_keep(where, path)\n'
     '    if kept_ignored:\n'
     '        return kept_ignored\n'
     '    # The lock comes from the entry `parse_worktree_list` read once for the pass, not a fresh\n'
     '    # `worktree list` per tree (measured: one of the reads that made a sweep outrun its 25 s).\n'
     '    # `remove_worktree` still has git refuse a locked tree.\n'
     '    stale_agent_lock = False\n'
     '    own_lock = False\n'
     '    if entry.get("locked_reason") is not None:\n'
     '        holder = entry.get("locked_reason") or "locked"\n'
     '        stale_agent_lock = finish_gated_lock_verdict(holder, finished_host_lock)\n'
     '        if stale_agent_lock is not True:\n'
     '            own = own_lock_rule and own_agent_lock_verdict(holder)\n'
     '            ready = False\n'
     '            if own is True and (not fast or batch is not None):\n'
     '                ready = _own_lock_ready(where, path, batch, lock_idle)\n'
     '            own_lock = ready is True\n'
     '            if not own_lock:\n'
     '                unread = (_unread_lock_start(holder) if stale_agent_lock is None\n'
     '                          else NO_PARENT if own is None or host_ours is None\n'
     '                          else NO_IDLE if own is True and lock_idle is None\n'
     '                          else NO_MERGED if ready is None else None)\n'
     '                return {"path": path, "action": "keep",\n'
     '                        "reason": "locked: %s%s" % (holder, "; " + unread if unread else "")}\n'
     '    # This verdict has the dirty, locked and unmerged keeps, so a record whose folder is gone stands in no tree.\n'
     '    live = git_reads.worktree_live_session(path, absent_is_out=True)\n'
     '    if live is None:\n'
     '        return _blind(path, NO_SESSIONS)\n'
     '    if live:\n'
     '        return {"path": path, "action": "keep", "reason": "live-session"}\n'
     '    to_archive = False\n'
     '    pushed = True if fast else fully_pushed(path)\n'
     '    if pushed is None:\n'
     '        return _blind(path, NO_PUSHED)',
     '    if False:\n'
     '        return _blind(path, NO_STATUS)\n'
     '    if dirty:\n'
     '        return {"path": path, "action": "keep", "reason": "dirty"}\n'
     '    # One read for the git-ignored entries: a tree holding one outside the throwaway set stays\n'
     '    # (decided 12:24 CST Nov 30, 2026). Every route that removes a tree judges through this function.\n'
     '    kept_ignored = _ignored_keep(where, path)\n'
     '    if kept_ignored and not _is_blind(kept_ignored["reason"]):\n'
     '        return kept_ignored\n'
     '    # The lock comes from the entry `parse_worktree_list` read once for the pass, not a fresh\n'
     '    # `worktree list` per tree (measured: one of the reads that made a sweep outrun its 25 s).\n'
     '    # `remove_worktree` still has git refuse a locked tree.\n'
     '    stale_agent_lock = False\n'
     '    own_lock = False\n'
     '    if entry.get("locked_reason") is not None:\n'
     '        holder = entry.get("locked_reason") or "locked"\n'
     '        stale_agent_lock = finish_gated_lock_verdict(holder, finished_host_lock)\n'
     '        if stale_agent_lock is not True:\n'
     '            own = own_lock_rule and own_agent_lock_verdict(holder)\n'
     '            ready = False\n'
     '            if own is True and (not fast or batch is not None):\n'
     '                ready = _own_lock_ready(where, path, batch, lock_idle)\n'
     '            own_lock = ready is True\n'
     '            if not own_lock:\n'
     '                unread = (_unread_lock_start(holder) if stale_agent_lock is None\n'
     '                          else NO_PARENT if own is None or host_ours is None\n'
     '                          else NO_IDLE if own is True and lock_idle is None\n'
     '                          else NO_MERGED if ready is None else None)\n'
     '                return {"path": path, "action": "keep",\n'
     '                        "reason": "locked: %s%s" % (holder, "; " + unread if unread else "")}\n'
     '    # This verdict has the dirty, locked and unmerged keeps, so a record whose folder is gone stands in no tree.\n'
     '    live = git_reads.worktree_live_session(path, absent_is_out=True)\n'
     '    if False:\n'
     '        return _blind(path, NO_SESSIONS)\n'
     '    if live:\n'
     '        return {"path": path, "action": "keep", "reason": "live-session"}\n'
     '    to_archive = False\n'
     '    pushed = True if fast else fully_pushed(path)\n'
     '    if False:\n'
     '        return _blind(path, NO_PUSHED)',
     "test_refusal_unreadable_subject_worktree",
     "posix"),
    # The opt-in that lets a removed record folder stand in no tree (StaleCwdRecordTests). Ignoring it leaves
    # the absent folder unreadable for the removal verdict, which then keeps a clean merged tree. The deleted-cwd
    # case is the one that must die.
    ("liveness: worktree_live_session ignores the absent_is_out opt-in for a removed record folder",
     "git_reads",
     '            if under is None and absent_is_out and target_identity is not None and _folder_is_gone(cwd_resolved):\n'
     '                under = False\n',
     '            if False:\n'
     '                under = False\n',
     "test_clean_merged_tree_is_reaped_beside_a_record_whose_folder_is_gone"),
    # The default of the opt-in. Defaulting it to True lets the husk read, the husk verdict and the branch-cut
    # holder reads, which pass no flag, read a removed record's folder as out and act. The killer is the case that
    # reads a flagless call beside such a record and expects unknown.
    ("liveness: worktree_live_session defaults the absent_is_out opt-in to True",
     "git_reads",
     'def worktree_live_session(target: str, absent_is_out: bool = False):',
     'def worktree_live_session(target: str, absent_is_out: bool = True):',
     "test_a_read_with_no_flag_beside_a_gone_record_answers_unknown"),
    # only_on="linux": AgentEndDeadHostLockTests is skipped off Linux (the live lock's start ticks are
    # read from /proc), so this suite's case cannot prove this mutant on Windows or macOS.
    # The finish gate on a live-form lock whose host is dead (decision when-a-worktree-may-be-removed,
    # the finished-agent section). The ungated verdict frees such a lock with no proof of the finish,
    # and a general sweep reaps the tree with a shell the agent may have left inside.
    ("finish gate: a dead host's live lock frees its tree with no finish proof (ungated verdict)",
     "sweep",
     '        stale_agent_lock = finish_gated_lock_verdict(holder, finished_host_lock)\n',
     '        stale_agent_lock = stale_agent_lock_verdict(holder)\n',
     "test_a_dead_host_live_lock_with_no_stop_row_keeps_the_tree",
     "linux"),

    # ---- the keep rule, both directions (plan, "Phase 2") ----
    ("keep rule: the ancestry test never proves a branch empty",
     "git_reads",
     '    if answer.returncode == 0:\n'
     '        return True, ""',
     '    if answer.returncode == 0:\n'
     '        return False, ""',
     "test_ancestor_reaps"),
    ("keep rule: the git-cherry patch test never proves a branch empty",
     "git_reads",
     '    answer = _git(where, "cherry", base, branch)\n'
     '    if answer is None or answer.returncode != 0:\n'
     '        return None\n'
     '    return not any(line.startswith("+") for line in answer.stdout.splitlines())',
     '    answer = _git(where, "cherry", base, branch)\n'
     '    if answer is None or answer.returncode != 0:\n'
     '        return None\n'
     '    return False',
     "test_the_patch_test_sees_through_the_rebase_and_reaps"),

    # ---- the only-copy rule (plan, "Phase 2") ----
    ("only-copy: stop asking whether a remote carries the branch",
     "git_reads",
     '    answer = _git(\n'
     '        where, "for-each-ref", "--contains", branch, "--format=%(refname)", "refs/remotes"\n'
     '    )\n'
     '    if answer is None or answer.returncode != 0:\n'
     '        return None\n'
     '    return bool(answer.stdout.strip())',
     '    answer = _git(\n'
     '        where, "for-each-ref", "--contains", branch, "--format=%(refname)", "refs/remotes"\n'
     '    )\n'
     '    if answer is None or answer.returncode != 0:\n'
     '        return None\n'
     '    return False',
     "test_on_remote_reaps"),

    # ---- the liveness test (plan, "Phase 2") ----
    ("liveness: match the process id alone, ignore the recorded start time",
     "git_reads",
     '    if not isinstance(record, dict):\n'
     '        return False\n'
     '    pid = record.get("pid")\n'
     '    started = record.get("startedAt")\n'
     '    if not isinstance(started, (int, float)) or isinstance(started, bool):\n'
     '        return False\n'
     '    actual = _process_start_ms(pid)\n'
     '    if actual is PROCESS_START_UNREADABLE:\n'
     '        return None\n'
     '    if actual is None:\n'
     '        return False\n'
     '    diff = actual - started\n'
     '    if diff > SESSION_LIVE_TOLERANCE_MS:\n'
     '        return None\n'
     '    return diff >= -SESSION_LIVE_TOLERANCE_MS',
     '    if not isinstance(record, dict):\n'
     '        return False\n'
     '    pid = record.get("pid")\n'
     '    actual = _process_start_ms(pid)\n'
     '    return actual is not None',
     "test_mismatched_start_time_reads_as_unreadable_not_dead"),

    # ---- the tombstone (plan, "Phase 2") ----
    ('tombstone: write the ref AFTER the delete instead of before',
     'sweep',
     '    commit = tip.stdout.strip()\n    tomb = git_reads._git(root, "update-ref", TOMBSTONE_REF_PREFIX + branch, commit)\n    if tomb is None or tomb.returncode != 0:\n        decision["error"] = "tombstone write failed; branch NOT deleted"\n        return\n    append_restore_log(restore_log_path, root, branch, commit)\n    if expected is not None and moved(git_reads._git(root, "rev-parse", "refs/heads/" + branch)):\n        return\n    delete = git_reads._git(root, "branch", "-D", branch)\n    if delete is None or delete.returncode != 0:\n        decision["error"] = "delete failed after the tombstone landed: %s" % (\n            delete.stderr.strip() if delete is not None else "git gave no answer"\n        )\n',
     '    commit = tip.stdout.strip()\n    delete = git_reads._git(root, "branch", "-D", branch)\n    if delete is None or delete.returncode != 0:\n        decision["error"] = "delete failed after the tombstone landed: %s" % (\n            delete.stderr.strip() if delete is not None else "git gave no answer"\n        )\n        return\n    tomb = git_reads._git(root, "update-ref", TOMBSTONE_REF_PREFIX + branch, commit)\n    if tomb is None or tomb.returncode != 0:\n        decision["error"] = "tombstone write failed; branch NOT deleted"\n        return\n    append_restore_log(restore_log_path, root, branch, commit)\n',
     'test_a_failed_delete_still_leaves_the_tombstone_and_the_branch'),
    ("tombstone: read the purge age from the ref's own mtime, not the restore log",
     "sweep",
     '        age_ms = now_ms - when',
     '        ref_path = os.path.join(repo, ".git", "refs", "janitor", "reaped", branch)\n'
     '        try:\n'
     '            mtime_ms = int(os.path.getmtime(ref_path) * 1000)\n'
     '        except OSError:\n'
     '            mtime_ms = now_ms\n'
     '        age_ms = now_ms - mtime_ms',
     "test_confirm_drops_a_tombstone_past_the_ttl"),
    ("tombstone: a failed tombstone write no longer stops the branch delete",
     "sweep",
     '    if tomb is None or tomb.returncode != 0:\n'
     '        decision["error"] = "tombstone write failed',
     '    if False:\n'
     '        decision["error"] = "tombstone write failed',
     "test_a_failed_tombstone_write_stops_the_delete"),
    ("tombstone: an unresolved branch tip no longer leaves the branch alone",
     "sweep",
     '    if tip is None or tip.returncode != 0:\n'
     '        decision["error"] = "could not resolve the branch tip',
     '    if False:\n'
     '        decision["error"] = "could not resolve the branch tip',
     "test_an_unresolved_branch_tip_leaves_the_branch_alone"),
    ("purge: a non-numeric time_ms is no longer an unreadable entry",
     "sweep",
     '                or not isinstance(when, (int, float)) or isinstance(when, bool):',
     '                or False:',
     "test_a_non_numeric_time_ms_is_kept_not_purged"),
    ("purge: the ref is dropped by branch name, with no check that it holds the entry's commit",
     "sweep",
     '            if held.returncode == 1 or held.stdout.strip() != commit:\n'
     '                if held.returncode == 0:\n'
     '                    decision["reason"] += "; ref kept: it holds a younger restore point"\n'
     '                continue\n'
     '            dropped = git_reads._git(repo, "update-ref", "-d", ref, commit)',
     '            dropped = git_reads._git(repo, "update-ref", "-d", ref)',
     "test_an_expired_entry_keeps_the_ref_that_holds_the_younger_commit"),
    ("purge: an unexpired entry for the same commit no longer keeps the ref",
     "sweep",
     '            if row_key(entry) in unexpired:\n',
     '            if False:\n',
     "test_an_expired_entry_keeps_the_ref_while_an_unexpired_entry_names_its_commit"),
    ("purge: the repo key is the raw string, not the normalised real path",
     "sweep",
     '        return (os.path.normcase(os.path.realpath(repo)), branch.lower()',
     '        return (repo, branch.lower()',
     "test_an_unexpired_row_protects_the_ref_across_spellings_of_its_repo"),
    ("purge: the branch in the key keeps its case, so a case-folded ref is dropped",
     "sweep",
     'branch.lower() if isinstance(branch, str) else branch, e.get("commit"))\n',
     'branch, e.get("commit"))\n',
     "test_an_expired_entry_keeps_the_ref_when_an_unexpired_entry_differs_only_by_case"),
    ("purge: a git failure reading the ref is read as a gone ref",
     "sweep",
     '            if held is None or held.returncode not in (0, 1) or (\n',
     '            if held is None or (\n',
     "test_a_failed_ref_read_is_reported_and_keeps_the_ref"),
    ("purge: exit 1 with a stderr message (a broken ref) is read as a gone ref",
     "sweep",
     '                    held.returncode == 1 and held.stderr.strip()):\n',
     '                    False):\n',
     "test_a_broken_ref_file_is_an_error_not_a_gone_ref"),

    # ---- --confirm ----
    ("--confirm: reap branches for real with no --confirm on the line",
     "sweep",
     '        result["branches"].append(decision)\n'
     '        if confirm and decision["action"] == "reap":\n'
     '            reap_branch(root, branch, decision, restore_log_path)',
     '        result["branches"].append(decision)\n'
     '        if decision["action"] == "reap":\n'
     '            reap_branch(root, branch, decision, restore_log_path)',
     "test_preview_names_reapable_subjects_but_touches_neither"),

    # ---- the opt-out file: a present-but-malformed value must refuse, not default. A present
    # `sweep` that is not a boolean, or a present `protectedPrefixes` that is not a list of
    # strings, must refuse the whole repository -- the same direction an unreadable file already
    # takes -- rather than fall through to the permissive default and sweep a repository that
    # stated a wish the sweep could not read.
    ("opt-out: a malformed present sweep/protectedPrefixes value falls back to the permissive default",
     "sweep",
     '    if "sweep" in data and not isinstance(data["sweep"], bool):\n'
     '        return None\n'
     '    for key in ("protectedPrefixes", "huskNames", "buildDirs"):\n'
     '        if key in data and (not isinstance(data[key], list)\n'
     '                            or not all(isinstance(item, str) for item in data[key])):\n'
     '            return None\n'
     '    return data\n',
     '    return data\n',
     "test_sweep_string_false_refuses_the_whole_repository"),

    # ---- the primary-checkout exclusion ----
    #
    # sweep.py run against a LINKED WORKTREE's own path (a shape session_end_sweep.py exists to
    # prevent, but sweep.py must not depend on every caller getting that right) must still
    # exclude the clone's real primary checkout. Otherwise it is labeled `REAP removable`, and
    # `git worktree remove` fails only because git itself refuses to remove a main working
    # tree -- a refusal this program must not lean on. This mutant drops the exclusion
    # `_is_primary_checkout` decides on: the primary checkout falls through to
    # `decide_worktree` and gets a real decision recorded against it.
    ("primary-checkout: the clone's own main working tree is no longer excluded from decide_worktree",
     "sweep",
     '        is_primary = _is_primary_checkout(entry["path"])\n'
     '        if is_primary is True:\n'
     '            return None  # the clone\'s one primary checkout: no decision is ever recorded',
     '        is_primary = _is_primary_checkout(entry["path"])\n'
     '        if False:\n'
     '            return None  # MUTANT: the exclusion never fires',
     "test_no_decision_is_recorded_against_the_primary_checkout_when_swept_via_a_linked_worktree"),

    # ---- the SessionEnd hook's budget protections ----
    #
    # Spend what remains, not what was guessed: `remaining_sweep_timeout_seconds` must shrink
    # (or refuse to run the sweep at all) as the hook's own elapsed time eats into its budget,
    # rather than always handing the sweep the whole budget. Ignoring `elapsed_seconds` entirely
    # fails test_too_little_budget_left_returns_none, among others.
    ("budget: the sweep timeout ignores how much of the hook's budget is already spent",
     "session_end_sweep",
     '    remaining = seconds_left(elapsed_seconds)\n',
     '    remaining = seconds_left(0.0)  # MUTANT: elapsed_seconds is never consulted\n',
     "test_too_little_budget_left_returns_none"),


    # An elapsed reading this function cannot trust (negative, or non-finite) must not be spent
    # as if it were free time. Dropping the validation block fails the negative row and the nan
    # row of test_too_little_budget_left_returns_none (one subTest per row). The inf row and the
    # over-ceiling row still return None without the block, so they stay green.
    ("budget: an untrustworthy elapsed reading (negative or non-finite) is spent as real time",
     "session_end_sweep",
     '    if (\n'
     '        not isinstance(elapsed_seconds, (int, float))\n'
     '        or isinstance(elapsed_seconds, bool)\n'
     '        or not math.isfinite(elapsed_seconds)\n'
     '        or elapsed_seconds < 0\n'
     '        or MIN_USEFUL_SWEEP_SECONDS is None\n'
     '    ):\n'
     '        return None\n'
     '    remaining = seconds_left(elapsed_seconds)\n',
     '    if MIN_USEFUL_SWEEP_SECONDS is None:\n'
     '        return None\n'
     '    remaining = seconds_left(elapsed_seconds)  # MUTANT: no validation\n',
     "test_too_little_budget_left_returns_none"),

    # The hook's own reap call, `[sys.executable, SWEEP_PATH, root, "--confirm",
    # "--deadline-seconds", N]`, is the one subprocess.run in this program that deletes a branch
    # for real. Dropping `--confirm` turns the reap silently into a preview: sweep.py's own
    # `if confirm and decision["action"] == "reap":` then never fires, so `reap-me-a` survives.
    # `test_sweeps_repo_a_leaves_repo_b_untouched` runs the REAL sweep.py against a REAL git
    # repository, unmocked, and asserts the branch is gone.
    ("confirm: the sweep call drops --confirm, so a reap silently becomes a preview",
     "session_end_sweep",
     '            [sys.executable, SWEEP_PATH, root, "--confirm",',
     '            [sys.executable, SWEEP_PATH, root,',
     "test_sweeps_repo_a_leaves_repo_b_untouched"),
    ("strict: the SessionEnd sweep call passes --attended",
     "session_end_sweep",
     '            [sys.executable, SWEEP_PATH, root, "--confirm",',
     '            [sys.executable, SWEEP_PATH, root, "--confirm", "--attended",',
     "test_the_sweep_is_not_passed_the_attended_flag"),
    ("session-end argv: the deadline flag is dropped, so the sweep runs with no deadline",
     "session_end_sweep",
     '             "--deadline-seconds", str(sweep_timeout)],',
     '             ],',
     "test_the_sweep_is_passed_the_time_left_as_a_deadline_flag"),
    ("session-end argv: the time left is replaced by the constant 25",
     "session_end_sweep",
     '             "--deadline-seconds", str(sweep_timeout)],',
     '             "--deadline-seconds", "25"],',
     "test_the_sweep_is_passed_the_time_left_as_a_deadline_flag"),

    # only_on="posix": LooseProcessTests is skipped on Windows (its sh-loop fixture is POSIX only).
    ("loose processes: an unreadable owner is left out instead of listed",
     "sweep",
     '        if owner is False:\n            continue\n',
     '        if owner is not True:\n            continue\n',
     "test_unreadable_owner_is_listed_as_unknown",
     "posix"),
    ("loose processes: a live session's wrapper is listed",
     "sweep",
     '        if orphan is False:\n            continue\n',
     '        if False:\n            continue\n',
     "test_a_live_sessions_wrapper_is_not_listed",
     "posix"),
    ("loose processes: an unreadable orphan read is left out",
     "sweep",
     '        found.append({"pid": pid, "command": command,',
     '        if orphan is None:\n            continue\n'
     '        found.append({"pid": pid, "command": command,',
     "test_an_unreadable_orphan_read_is_listed_as_unknown",
     "posix"),

    # ---- orphaned TCP listeners ----
    #
    # ---- the agent-end reaper and the deepest-checkout match it depends on ----
    ("deepest checkout: the first containing checkout wins again, the primary over its worktree",
     "sweep",
     '    return max(matches, key=lambda path: len(os.path.normcase(os.path.realpath(path))))',
     '    return matches[0]',
     "test_the_deepest_checkout_wins_over_the_primary_that_contains_it"),
    ("agent worktrees: the sweep judges a listener in `.claude/worktrees/*` again",
     "sweep",
     '        if cwd is None or _under_agent_worktree(cwd):\n            continue',
     '        if cwd is None:\n            continue',
     "test_the_sweep_leaves_an_orphan_in_an_agent_worktree_to_the_reaper"),
    ("agent-end reap: the log replace takes no deadline, so off Windows a refused replace loses its row",
     "agent_end_reap",
     "file_lock.replace_file(temp, path, give_up_at=deadline)",
     "file_lock.replace_file(temp, path)",
     "test_a_replace_refused_six_times_loses_no_row"),
    ("agent-end reap: the primary checkout is no longer refused as a target",
     "agent_end_reap",
     '    if primary:\n        return "primary-checkout", []',
     '    if False:\n        return "primary-checkout", []',
     "test_the_primary_checkout_is_never_a_target"),
    ("agent-end reap: a live session in the worktree no longer keeps everything",
     "agent_end_reap",
     '    if live:\n        return "live-session", []',
     '    if False:\n        return "live-session", []',
     "test_a_live_session_in_the_worktree_keeps_everything"),
    ("agent-end reap: a live parent outside the worktree no longer keeps the process",
     "agent_end_reap",
     '        if not sweep._cwd_under_checkout(cwd, target):\n            return False',
     '        if not sweep._cwd_under_checkout(cwd, target):\n            return True',
     "test_a_process_whose_live_parent_sits_outside_is_kept"),
    ("agent-end reap: a process outside the target worktree is considered too",
     "agent_end_reap",
     '        if cwd is None or not sweep._cwd_under_checkout(cwd, target):\n            continue',
     '        if cwd is None:\n            continue',
     "test_an_orphan_in_another_worktree_is_not_even_considered"),
    ("agent-end reap: a finished tree idle under 30 minutes is removed",
     "agent_end_reap",
     'decide_agent_end_worktree(root, entry, sweep.AGENT_END_IDLE_SECONDS)',
     'decide_agent_end_worktree(root, entry, None)',
     "test_an_other_agent_tree_idle_31_minutes_is_removed_and_29_minutes_is_kept"),
    ("agent-end reap: an agent id is no longer checked, so a path in it escapes the worktrees",
     "agent_end_reap",
     'AGENT_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")',
     'AGENT_ID = re.compile(r"^.{1,64}$")',
     "test_an_unsafe_or_unknown_agent_id_names_nothing"),
    ("agent-end reap: the queue is not rotated past the cursor, so each run restarts at git's top",
     "agent_end_reap",
     '    queue = resume_after_cursor(queue, read_cursor(root))',
     '    queue = resume_after_cursor(queue, None)',
     "test_second_run_starts_past_first_runs_trees"),
    ("agent-end reap: the cursor is never written, so a run leaves none for the next",
     "agent_end_reap",
     '        write_cursor(root, last_kept)',
     '        pass',
     "test_a_run_writes_at_most_one_cursor_file_of_bounded_size"),
    ("agent-end reap: a run that removed every tree it judged still rewrites the cursor, to a gone tree",
     "agent_end_reap",
     '            rows.append(decision)\n            if decision["action"] != "reap" or decision.get("error"):  # a failed removal leaves the tree on disk\n                last_kept = _tree_key(entry["path"])',
     '            rows.append(decision)\n            last_kept = _tree_key(entry["path"])',
     "test_a_run_that_removed_every_tree_it_judged_resumes_past_them"),
    ("agent-end reap: a failed removal does not move the cursor (the error is no longer read as kept)",
     "agent_end_reap",
     '            if decision["action"] != "reap" or decision.get("error"):  # a failed removal leaves the tree on disk',
     '            if decision["action"] != "reap":  # a failed removal leaves the tree on disk',
     "test_a_run_whose_removals_failed_leaves_a_cursor_past_them"),
    # only_on="linux": the proving case is in AgentEndDeadHostLockTests, skipped off Linux (/proc).
    # `_restore_cut_short` reads the finish proof for a locked tree: a cut-short removal under a dead
    # host's lock is written back only when the agent is proven finished. Passing False reads every
    # such tree as unproven, so the half-removed tree is never restored and stays dirty.
    ("cut-short restore: a finished dead-host tree is not restored (the finish proof is read as absent)",
     "sweep",
     '            entry.get("locked_reason") or "", bool(entry.get("finished"))) is not True):\n',
     '            entry.get("locked_reason") or "", False) is not True):\n',
     "test_a_cut_short_finished_dead_host_tree_is_restored_by_the_next_end",
     "linux"),
    ("cut-short restore: no marker is needed",
     "sweep",
     '    if not admin or not os.path.isfile(os.path.join(admin, REMOVAL_MARKER)):\n',
     '    if not admin:\n',
     "test_a_half_removed_tree_is_not_written_back_beside_other_work_a_lock_a_user_or_a_failed_read"),
    ("cut-short restore: any dirty line is taken",
     "sweep",
     'not all(line.startswith((" D ", "??")) for line in dirty)',
     'False',
     "test_a_half_removed_tree_is_not_written_back_beside_other_work_a_lock_a_user_or_a_failed_read"),
    ("cut-short restore: an untracked path stops it",
     "sweep",
     'line.startswith((" D ", "??"))',
     'line.startswith(" D ")',
     "test_a_confirmed_sweep_repairs_a_half_removed_tree_and_removes_it_with_no_archive"),
    ("cut-short restore: no deletion is needed",
     "sweep",
     '\n'
     '            or not any(line.startswith(" D ") for line in dirty)):',
     '):',
     "test_a_half_removed_tree_is_not_written_back_beside_other_work_a_lock_a_user_or_a_failed_read"),
    ("cut-short restore: a lock no longer stops it",
     "sweep",
     '    if locked is None or (locked and finish_gated_lock_verdict(\n',
     '    if False and (locked and finish_gated_lock_verdict(\n',
     "test_the_write_back_alone_stops_at_a_lock_a_live_session_and_a_process"),
    ("cut-short restore: a live session no longer stops it",
     "sweep",
     '    if git_reads.worktree_live_session(path) is not False:\n'
     '        return\n'
     '    inside',
     '    inside',
     "test_the_write_back_alone_stops_at_a_lock_a_live_session_and_a_process"),
    ("cut-short restore: a process inside no longer stops it",
     "sweep",
     '    if inside != []:\n'
     '        return\n'
     '    if full_sweep',
     '    if full_sweep',
     "test_the_write_back_alone_stops_at_a_lock_a_live_session_and_a_process"),
    ("cut-short restore: an archive opt-out no longer stops it",
     "sweep",
     '_archive_opt_out(where, path)[0] or ',
     '',
     "test_a_half_removed_tree_is_not_written_back_beside_other_work_a_lock_a_user_or_a_failed_read"),
    ("cut-short restore: a hidden edit no longer stops it",
     "sweep",
     ' or _hidden_edit_keep(path)):',
     '):',
     "test_a_half_removed_tree_is_not_written_back_beside_other_work_a_lock_a_user_or_a_failed_read"),
    ("cut-short restore: it runs before the other checks",
     "sweep",
     '    dirty_tree = bool(entry.get("archive_dirty") and dirty)\n',
     '    dirty_tree = bool(entry.get("archive_dirty") and dirty)\n'
     '    if dirty_tree and entry.get("restore_cut_short"):\n'
     '        _restore_cut_short(where, entry, True)\n',
     "test_a_half_removed_tree_is_not_written_back_beside_other_work_a_lock_a_user_or_a_failed_read"),
    ("cut-short restore: a preview writes back",
     "sweep",
     '    if confirm:  # `decide_worktree` uses it',
     '    if True:  # `decide_worktree` uses it',
     "test_a_preview_writes_nothing_back_into_a_half_removed_tree"),
    ("cut-short restore: the second judging writes back again",
     "sweep",
     'dict(entry, restore_cut_short=False)',
     'entry',
     "test_a_write_back_that_fails_is_not_tried_again"),
    ("cut-short restore: a refused remove keeps its marker",
     "sweep",
     '            _drop_marker_of_intact_tree(path, ',
     '            (path, ',
     "test_a_remove_git_refused_leaves_no_marker_so_a_later_deletion_is_archived"),
    ("cut-short restore: the marker goes though files are gone",
     "sweep",
     ' or set(listed.stdout.split(b"\\0")) - before - {b""}:',
     ':',
     "test_a_remove_that_fails_half_way_keeps_its_marker"),
    ("cut-short restore: files missing before the remove count as its damage",
     "sweep",
     ' - before - ',
     ' - ',
     "test_a_remove_git_refused_leaves_no_marker_so_a_later_deletion_is_archived"),
    ("cut-short restore: a failed after-read drops the marker",
     "sweep",
     '    if listed is None or listed.returncode != 0 or set(',
     '    if listed is not None and set(',
     "test_a_remove_that_fails_half_way_keeps_its_marker"),
    ("cut-short restore: a tree with no .git drops its marker",
     "sweep",
     '        return  # git would answer for the repository above this folder\n',
     '        pass\n',
     "test_a_remove_that_fails_half_way_keeps_its_marker"),
    # `decide_listener`'s own three refusals, same shape as the branch/worktree refusals
    # above: each one is a keep this sweep must never lose, proven by mutating it out and
    # watching a REAL fixture listener (janitor/test_sweep.py's ListenerDecisionTests, a real
    # process this suite starts itself) reap where it must not.
    ("listener: a non-orphaned process is no longer refused, and reaps anyway",
     "sweep",
     '    if not orphan:\n'
     '        return {**base, "action": "keep", "reason": "not-orphaned"}',
     '    if False:\n'
     '        return {**base, "action": "keep", "reason": "not-orphaned"}',
     "test_non_orphaned_listener_is_kept"),
    ("listener: a live Claude session in the same checkout no longer keeps its listener",
     "sweep",
     '    if live:\n'
     '        return {**base, "action": "keep", "reason": "live-session"}',
     '    if False:\n'
     '        return {**base, "action": "keep", "reason": "live-session"}',
     "test_orphaned_listener_with_live_session_is_kept"),
    ("listener: a listener owned by someone else is no longer refused, and reaps anyway",
     "sweep",
     '    if not owner:\n'
     '        return {**base, "action": "keep", "reason": "not-current-user"}',
     '    if False:\n'
     '        return {**base, "action": "keep", "reason": "not-current-user"}',
     "test_owner_mismatch_is_kept"),
    # The listener's dirty, process and own-pid checks, and a failed dirty read (decide_listener in janitor/sweep.py).
    # Each mutant is killed by the case that keeps the listener for exactly that reason.
    ("listener dirty: a checkout with uncommitted work no longer keeps its listener",
     "sweep",
     '    if dirty:\n        return {**base, "action": "keep", "reason": "dirty"}',
     '    if False:\n        return {**base, "action": "keep", "reason": "dirty"}',
     "test_orphaned_listener_is_kept_for_uncommitted_work_beside_such_a_record"),
    ("listener process: another process inside the checkout no longer keeps its listener",
     "sweep",
     '    if others:\n        return {**base, "action": "keep", "reason": process_inside_reason(others)}',
     '    if False:\n        return {**base, "action": "keep", "reason": process_inside_reason(others)}',
     "test_orphaned_listener_is_kept_for_a_process_inside_beside_such_a_record"),
    ("listener own pid: the listener's own process counts as a process inside its checkout",
     "sweep",
     '    others = _pids_but_listener(inside, pid)\n',
     '    others = list(inside)\n',
     "test_orphaned_listener_is_reaped_beside_such_a_record_when_its_checkout_is_clean"),
    ("listener descendant: a process under the listener counts as a process inside its checkout",
     "sweep",
     ' and not _descends_from(p, listener_pid)]',
     ']',
     "test_orphaned_listener_is_reaped_beside_its_own_descendant_when_its_checkout_is_clean"),
    ("listener failed read: a failed dirty read of the checkout reads as clean",
     "sweep",
     '    dirty = read_dirty(entry["checkout"])\n    if dirty is None:\n',
     '    dirty = bool(read_dirty(entry["checkout"]))\n    if False:\n',
     "test_orphaned_listener_is_kept_unreadable_when_the_dirty_read_returns_none"),

    ("dead-rooted: a script missing from a live directory is judged dead, and reaps",
     "sweep",
     '    if os.path.isdir(probe):\n        return None\n    levels = 0',
     '    levels = 0',
     "test_missing_script_in_a_live_directory_is_kept",
     "posix"),

    ("loose: a process without the shell-snapshots mark is listed as loose",
     "sweep",
     '        if not command or SESSION_MARK not in command or pid == os.getpid():',
     '        if not command or pid == os.getpid():',
     "test_marked_orphan_is_listed_and_unmarked_is_not",
     "posix"),

    ("prune: a preview prunes the stale registration for real",
     "sweep",
     '    if confirm and names:\n        done = git_reads._git(root, "worktree", "prune")',
     '    if names:\n        done = git_reads._git(root, "worktree", "prune")',
     "test_preview_names_the_stale_registration_and_prunes_nothing"),

    ("prune: an unreadable preview is read as an empty list and prunes on",
     "sweep",
     '    if preview is None or preview.returncode != 0:\n        return {"names": None,',
     '    if preview is None:\n        return {"names": None,',
     "test_an_unreadable_preview_prunes_nothing"),

    ("prune: the preview keeps a stale registration's branch checked out",
     "sweep",
     '        entries = [e for e in entries if not e["prunable"]]',
     '        pass',
     "test_preview_and_confirm_agree_on_a_branch_held_by_a_stale_registration"),

    ("prune: a failed real prune still drops the stale registrations from the verdict",
     "sweep",
     '    if result["pruned"] and result["pruned"]["names"] and not result["pruned"]["error"]:',
     '    if result["pruned"] and result["pruned"]["names"]:',
     "test_a_failed_prune_leaves_the_registration_and_its_branch_kept"),

    # ---- husks ----
    ("husks: a folder holding a file outside huskNames is listed as a husk",
     "sweep",
     '    if not contents or not set(contents) <= set(names):',
     '    if not contents:',
     "test_a_folder_holding_anything_else_is_not_a_husk"),

    ("husks: a registered worktree is listed as a husk",
     "sweep",
     '    if os.path.normcase(os.path.realpath(path)) in registered:\n        return None',
     '    if False:\n        return None',
     "test_a_registered_worktree_is_not_a_husk"),

    ("husks: a preview deletes the husk",
     "sweep",
     '    if confirm:\n        for decision in result["husks"] or []:',
     '    if True:\n        for decision in result["husks"] or []:',
     "test_preview_lists_a_husk_as_would_and_deletes_nothing",
     "posix"),

    ("husks: the delete skips the re-proof and trusts the preview",
     "sweep",
     '    again = husk_verdict(root, path, entries, names)',
     '    again = decision',
     "test_confirm_keeps_a_folder_that_gained_a_foreign_file_after_the_find",
     "posix"),

    ("husks: a folder that became a link is no longer refused",
     "sweep",
     '    if is_link(path) or not os.path.isdir(path):\n        return None\n    registered',
     '    if not os.path.isdir(path):\n        return None\n    registered',
     "test_confirm_refuses_a_folder_that_became_a_link",
     "posix"),

    ('husks: a worktrees folder that is a link out of the repository is walked',
     "sweep",
     '    if os.path.normcase(os.path.realpath(os.path.dirname(path))) != os.path.normcase(own_base):\n        return None\n',
     '',
     'test_a_symlinked_worktrees_base_is_never_walked_or_deleted',
     "posix"),

    ('husks: an empty process table reads as nobody inside',
     "sweep",
     '    return table or None\n',
     '    return table\n',
     'test_an_empty_table_is_unreadable'),

    ('husks: a husk whose delete failed prints REAP',
     "sweep",
     '            tag = "KEEP" if h.get("error") else {"husk"',
     '            tag = None if False else {"husk"',
     'test_a_failed_delete_prints_keep_with_the_error',
     "posix"),

    ('husks: a Windows junction is not seen as a link',
     "sweep",
     '    return bool(hasattr(st, "st_file_attributes")\n                and st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)\n',
     '    return False\n',
     'test_is_link_sees_a_junction_and_a_symlink_and_not_a_real_folder',
     "windows"),

    # ---- junction husk unlink: git leaves the folder a junction sat in (step sweep-unlinks-junction-husk) ----
    ('junction husk unlink: remove_worktree skips clearing the folder git leaves',
     "sweep",
     '        leftover = clear_tree_leftover(path)\n',
     '        leftover = None\n',
     'test_on_windows_a_removed_tree_holding_an_ignored_junction_leaves_its_target_intact',
     "windows"),

    ('junction husk unlink: an unreadable entry is judged an outside link',
     "sweep",
     '    except (OSError, ValueError):\n        return False\n\n\ndef _is_throwaway_ignored',
     '    except (OSError, ValueError):\n        return True\n\n\ndef _is_throwaway_ignored',
     'test_an_unreadable_entry_is_not_an_outside_link',
     "windows"),

    ('junction husk unlink: a failed leftover clear is recorded as an error',
     "sweep",
     '            decision["leftover"] = leftover\n',
     '            decision["error"] = leftover\n',
     'test_a_failed_leftover_clear_is_recorded_as_leftover_and_never_as_error',
     "windows"),

    ('junction husk unlink: a junction is not seen as a link, only a symlink is',
     "sweep",
     'or (getattr(st, "st_reparse_tag", 0) == MOUNT_POINT_TAG)\n',
     'or (False)\n',
     'test_a_junction_with_a_plain_name_to_an_outside_path_is_removed_and_its_target_intact',
     "windows"),

    # ---- build folders reaped at agent end (decisions/build-dirs-reaped-at-agent-end.md) ----
    ('build dirs: a link named as a build folder is renamed',
     'sweep',
     '            if d == ".git" or is_link(full):',
     '            if d == ".git":',
     'test_a_link_named_as_a_build_folder_is_kept_and_its_target_untouched',
     "posix"),

    ('build dirs: a bare name matches only at the worktree root',
     'sweep',
     '            elif d in names or os.path.relpath',
     '            elif os.path.relpath',
     'test_native_build_bare_build_at_depth_and_derived_data_are_reaped',
     "posix"),

    ('build dirs: a folder with a live process cwd inside is renamed',
     'agent_end_reap',
     '        if busy(folder):\n            continue\n        new',
     '        if False:\n            continue\n        new',
     'test_reap_build_dirs_skips_the_folder_that_holds_a_cwd',
     "posix"),

    ('build dirs: a trash name with a live process cwd inside is deleted by the reap',
     'agent_end_reap',
     'doomed = [t for t in trash if not busy(t)]',
     'doomed = list(trash)',
     'test_reap_build_dirs_keeps_a_trash_name_that_holds_a_cwd',
     "posix"),

    ('build dirs: a live session in another idle tree no longer keeps its folders',
     'agent_end_reap',
     '    if live:\n        return "live-session", None\n    edited = ',
     '    if False:\n        return "live-session", None\n    edited = ',
     'test_a_live_session_inside_the_worktree_keeps_everything'),

    # Linux only. On macOS the shared process table is on (sweep.table_is_shared), so the re-read before a
    # removal (agent_end_reap.py, the table_is_shared branch) repeats this check on a fresh read and still
    # keeps the folder: the mutant is equivalent there and survives. Where sharing is off, this is the only
    # read, and this case kills the mutant.
    ('build dirs: a live build run from another tree\'s root loses its folder',
     'agent_end_reap',
     '    if any(sweep._cwd_under_checkout(c, path) for c in cwds):\n        return "process-in-worktree"',
     '    if False:\n        return "process-in-worktree"',
     'test_a_live_build_with_its_cwd_at_the_worktree_root_keeps_every_build_folder',
     "linux"),

    ('build dirs: an uncommitted edit under 30 minutes old no longer keeps the folders',
     'agent_end_reap',
     '    if edited < sweep.AGENT_END_IDLE_SECONDS:\n        return "recently-edited',
     '    if False:\n        return "recently-edited',
     'test_an_uncommitted_edit_newer_than_30_minutes_keeps_the_build_folders'),

    # The re-read before a removal runs only where the shared table is on (macOS), so its case reads darwin.
    ('build dirs: the build pass uses no fresh process read',
     'agent_end_reap',
     '            again = all_cwds()',
     '            again = []',
     'test_a_build_started_during_the_hook_keeps_its_build_folders_on_macos',
     "posix"),
    # The first read is the only process read where sharing is off (Linux). Its case runs on this platform.
    ('build dirs: the first process read is skipped where sharing is off',
     'agent_end_reap',
     '    cwds = all_cwds()',
     '    cwds = []',
     'test_a_build_started_during_the_hook_keeps_its_build_folders',
     "linux"),

    ('build dirs: an unreadable stat or a spent deadline in the edit read reaps',
     'agent_end_reap',
     '    except OSError:\n        return None\n    return float("inf")',
     '    except OSError:\n        pass\n    return float("inf")',
     'test_edit_idle_keeps_on_an_unreadable_stat_or_a_spent_deadline'),

    ('build dirs: a deletion counts by the files under its parent, not the parent itself',
     'agent_end_reap',
     '                    return None\n                found = info.st_mtime',
     '                    return None\n                found = None',
     'test_a_tracked_file_deleted_5_minutes_ago_keeps_the_build_folders'),

    ('build dirs: the repository setting hides untracked files from the edit read',
     'agent_end_reap',
     '"--porcelain", "-z", "--untracked-files=normal")',
     '"--porcelain", "-z")',
     'test_show_untracked_files_no_cannot_hide_a_fresh_file'),

    ('build dirs: a tree idle under 30 minutes loses its folders',
     'agent_end_reap',
     '    if idle < sweep.AGENT_END_IDLE_SECONDS:\n        return "recently-active',
     '    if False:\n        return "recently-active',
     'test_a_build_folder_in_a_tree_idle_under_30_minutes_is_kept'),

    ('build dirs: an unreadable idle read reaps as idle',
     'agent_end_reap',
     '        return "unreadable-subject: idle", None',
     '        idle = float("inf")',
     'test_an_unreadable_idle_read_keeps_the_build_folders'),

    ('build dirs: a person\'s lock no longer keeps the folders',
     'agent_end_reap',
     '    if holder is not None and not sweep.AGENT_LOCK_RE.match(holder):',
     '    if False:',
     'test_a_live_host_agent_lock_does_not_keep_but_a_person_lock_does'),

    ('build dirs: a live host\'s agent lock keeps the folders',
     'agent_end_reap',
     '    if holder is not None and not sweep.AGENT_LOCK_RE.match(holder):',
     '    if holder is not None and sweep.stale_agent_lock_verdict(holder or "locked") is not True:',
     'test_a_live_host_agent_lock_does_not_keep_but_a_person_lock_does'),

    ('build dirs: a tree past the stage deadline still gets a build pass',
     'agent_end_reap',
     '            elif time.monotonic() > deadline:\n                decision["buildDirsKept"] = "budget"',
     '            elif False:\n                decision["buildDirsKept"] = "budget"',
     'test_a_tree_the_hook_budget_does_not_reach_keeps_its_build_folders'),

    ('build dirs: the ending agent\'s own tree is reaped at its own end',
     'agent_end_reap',
     '             "buildDirsKept": OWN_TREE_REASON}]',
     '             "buildDirsKept": OWN_TREE_REASON}]\n    reap_build_dirs(target, cwds or [])',
     'test_the_ending_agents_own_build_folders_are_kept_at_its_own_end'),

    ('build dirs: a mis-shaped buildDirs value is not validated',
     'sweep',
     '("protectedPrefixes", "huskNames", "buildDirs")',
     '("protectedPrefixes", "huskNames")',
     'test_a_bad_build_dirs_value_deletes_nothing',
     "posix"),

    ('build dirs: any folder name is a trash name',
     'sweep',
     'TRASH_RE = re.compile(r"^.+\\.reap-trash-[0-9a-f]{12}$")',
     'TRASH_RE = re.compile(r"^.+$")',
     'test_a_later_reap_deletes_a_leftover_trash_name_and_keeps_a_name_outside_the_pattern',
     "posix"),

    ('build dirs: the janitor deletes a trash name with a process inside',
     'sweep',
     '    if inside:\n        return False, process_inside_reason(inside)\n    return True, "leftover trash"',
     '    return True, "leftover trash"',
     'test_the_janitor_deletes_a_leftover_trash_name_and_keeps_one_with_a_live_process',
     "posix"),

    # The trash sweep's dirty check and its failed read (trash_verdict in janitor/sweep.py). A trash name holding
    # tracked or staged work must keep; a failed read of that work must keep too.
    ('build dirs trash dirty: the janitor deletes a trash name that holds moved tracked work',
     'sweep',
     '    if dirty:\n        return False, "dirty"',
     '    if False:\n        return False, "dirty"',
     'test_trash_folder_is_kept_for_uncommitted_work_beside_such_a_record'),
    ('build dirs trash failed read: a failed dirty read of a trash name reads as clean',
     'sweep',
     '    if dirty is None:\n        return False, "unreadable-subject: " + NO_UNCOMMITTED',
     '    if False:\n        return False, "unreadable-subject: " + NO_UNCOMMITTED',
     'test_trash_folder_is_kept_unreadable_when_the_dirty_read_returns_none'),

    # The trash sweep's nested-repo walk (has_nested_git) and the status-line placement (_own_trash_lines).
    ('build dirs trash nested git: has_nested_git never finds a .git, so a nested repo reads clean',
     'sweep',
     '            return True\n    return None if unreadable else False',
     '            pass\n    return None if unreadable else False',
     'test_trash_folder_is_kept_for_a_nested_repo_with_uncommitted_work_beside_such_a_record'),
    ('build dirs trash nested git: has_nested_git never finds a bare repo, so a bare repo reads clean',
     'sweep',
     '".git" in filenames\n                or ("HEAD" in filenames and "objects" in dirnames and "refs" in dirnames)):',
     '".git" in filenames):',
     'test_trash_folder_is_kept_as_dirty_for_a_bare_repo_directory_inside_it_beside_such_a_record'),
    ('build dirs trash nested git: the walk follows a symlink out of the folder',
     'sweep',
     'os.walk(path, followlinks=False, onerror=unreadable.append)',
     'os.walk(path, followlinks=True, onerror=unreadable.append)',
     'test_trash_folder_with_a_link_to_an_outside_repo_is_deleted_beside_such_a_record',
     "posix"),
    ('build dirs trash nested git: an unreadable folder in the walk reads as clean',
     'sweep',
     '    return None if unreadable else False',
     '    return False',
     'test_trash_folder_is_kept_unreadable_when_a_folder_under_it_cannot_be_read',
     "posix"),
    ('build dirs trash lines: a deletion at the original name that a sibling holds counts for this folder',
     'sweep',
     '        if not any(os.path.lexists(os.path.join(parent, n, rel)) for n in siblings):\n            mine.append(line)',
     '        if True:\n            mine.append(line)',
     'test_a_trash_folder_is_judged_on_its_own_lines_beside_a_sibling_from_the_same_name'),
    ('build dirs trash lines: a line that cannot be placed is skipped instead of kept',
     'sweep',
     '        text = line[3:]\n',
     '        text = line[3:]\n        if text.startswith(\'"\') or " -> " in text:\n            continue\n',
     'test_trash_folder_is_kept_for_a_quoted_path_it_cannot_place_beside_such_a_record'),

    ('build dirs: the hook deletes in its own process before it returns',
     'agent_end_reap',
     '            os.rename(folder, new)\n',
     '            os.rename(folder, new)\n            __import__("shutil").rmtree(new)\n',
     'test_the_hook_renames_the_build_folder_first_and_returns_before_the_delete',
     "posix"),

    ('macos cwd table: the pid and path lines are mis-parsed',
     "sweep",
     '            table.append((pid, line[1:]))',
     '            table.append((pid, line))',
     'test_parses_pid_and_cwd_lines'),

    ('macos cwd table: lsof exit 1 is read as unreadable',
     "sweep",
     '    if answer.returncode not in (0, 1):\n        return None\n    table = []',
     '    if answer.returncode not in (0,):\n        return None\n    table = []',
     'test_exit_1_is_readable_and_other_exits_are_not'),

    ('macos cwd table: any lsof exit code is read as readable',
     "sweep",
     '    if answer.returncode not in (0, 1):\n        return None\n    table = []',
     '    if False:\n        return None\n    table = []',
     'test_exit_1_is_readable_and_other_exits_are_not'),

    ('macos cwd table: a lsof timeout escapes instead of reading as unknown',
     "sweep",
     '                                timeout=timeout)\n    except Exception:',
     '                                timeout=timeout)\n    except OSError:',
     'test_a_timeout_is_unreadable'),

    ('macos cwd table: processes_in ignores the table',
     "sweep",
     '        return [pid for pid, cwd in table if _cwd_under_checkout(cwd, path)], []',
     '        return [], []',
     'test_darwin_processes_in_reads_one_table'),

    # only_on="posix": the sleep fixture is POSIX only.
    ("husks: a process inside no longer keeps the husk",
     "sweep",
     '    if inside:\n        return {"path": path, "action": "keep", "reason": process_inside_reason(inside)}\n'
     '    return {"path": path, "action": "husk"',
     '    if False:\n        return {"path": path, "action": "keep", "reason": process_inside_reason(inside)}\n'
     '    return {"path": path, "action": "husk"',
     "test_a_process_inside_keeps_the_husk",
     "posix"),

    # ---- the worktree pre-removal process check ----
    ("pre-check: a process sitting inside the worktree no longer keeps it",
     "sweep",
     '    if inside:\n'
     '        return {"path": path, "action": "keep", "reason": process_inside_reason(inside)}\n'
     '    if host_lock:\n',
     '    if False:\n'
     '        return {"path": path, "action": "keep", "reason": process_inside_reason(inside)}\n'
     '    if host_lock:\n',
     "test_a_process_inside_the_worktree_keeps_it_and_names_the_pid"),

    # ---- the stale agent lock (a dead or reused pid frees a clean, fully pushed worktree) ----
    ("stale lock: a dead agent's lock still keeps the worktree",
     "sweep",
     '        if stale_agent_lock is not True:\n',
     '        if True:\n',
     "test_dead_pid_lock_is_stale_and_pushed_worktree_is_removable"),
    ("stale lock: a running agent's lock no longer keeps",
     "sweep",
     '    return abs(actual - locked_ms) > git_reads.SESSION_LIVE_TOLERANCE_MS',
     '    return True',
     "test_running_agent_lock_keeps"),
    ("stale lock: an unreadable lock start counts as stale",
     "sweep",
     '        except Exception:\n'
     '            return None\n'
     '    actual = git_reads._process_start_ms(pid)',
     '        except Exception:\n'
     '            return True\n'
     '    actual = git_reads._process_start_ms(pid)',
     "test_unreadable_lock_start_keeps"),
    ("stale lock: a lock with no start time counts as stale, even when its host runs",
     "sweep",
     '    if locked_ms is None:\n'
     '        return False\n',
     '    if locked_ms is None:\n'
     '        return True\n',
     "test_a_sibling_agent_tree_locked_by_the_same_host_pid_is_kept"),
    ("stale lock: --confirm removes without unlocking first",
     "sweep",
     '        unlocked = git_reads._git(root, "worktree", "unlock", path)',
     '        unlocked = git_reads._git(root, "worktree", "list", path)',
     "test_remove_unlocks_then_removes_without_force"),
    ("pushed check: an unpushed commit no longer keeps an unlocked worktree",
     "sweep",
     '    if not pushed:\n'
     '        # Unpushed is only a loss',
     '    if False:\n'
     '        # Unpushed is only a loss',
     "test_unlocked_clean_detached_worktree_with_an_unpushed_commit_keeps"),
    # ---- merged counts as safe, strays listed, run log ----
    ("merged exemption: a squash-merged, never-pushed lane is kept as unpushed",
     "sweep",
     '        merged = _merged_read(where, path, batch) if has_remote else False\n',
     '        merged = False\n',
     "test_a_squash_merged_lane_never_pushed_is_removable"),
    ("merged exemption: every unpushed commit counts as merged",
     "sweep",
     '        merged = _merged_read(where, path, batch) if has_remote else False\n',
     '        merged = True\n',
     "test_a_truly_unpushed_unique_commit_is_still_kept"),
    ("merged exemption: the has-remote guard is dropped",
     "sweep",
     '        merged = _merged_read(where, path, batch) if has_remote else False\n',
     '        merged = _merged_read(where, path, batch)\n',
     "test_a_repository_with_no_remote_keeps_every_worktree"),
    ("strays: the sweep lists none",
     "sweep",
     '    result["strays"] = find_strays(root, entries)',
     '    result["strays"] = []',
     "test_preview_lists_both_strays_in_the_result_and_the_report"),
    ("run log: a preview run writes it too",
     "sweep",
     '        if args.confirm:  # one line per repository',
     '        if True:  # one line per repository',
     "test_preview_appends_no_run_line_and_the_confirm_after_it_does"),
    # ---- strict default: merged and idle 1 hour (decisions/when-a-worktree-may-be-removed.md) ----
    ("strict: the merged-and-idle check is skipped",
     "sweep",
     '    elif not attended:\n        kept = _strict_keep(where, path, idle, batch)',
     '    elif False:\n        kept = _strict_keep(where, path, idle, batch)',
     "test_strict_keeps_a_pushed_but_unmerged_tree"),
    ("strict: decide_worktree defaults to the permissive person's rules",
     "sweep",
     'def decide_worktree(where: str, entry: dict, attended: bool = False, agent_rule: bool = True,',
     'def decide_worktree(where: str, entry: dict, attended: bool = True, agent_rule: bool = True,',
     "test_strict_removes_a_detached_merged_tree_and_keeps_a_detached_unmerged_one"),
    ("strict: sweep_repo defaults to the permissive person's rules",
     "sweep",
     '               attended: bool = False, own_lock_rule: bool = True):',
     '               attended: bool = True, own_lock_rule: bool = True):',
     "test_the_attended_flag_reaches_the_sweep"),
    ("strict: the check applies to a person's run too",
     "sweep",
     '    elif not attended:\n        kept = _strict_keep(where, path, idle, batch)',
     '    elif True:\n        kept = _strict_keep(where, path, idle, batch)',
     "test_a_persons_run_removes_an_unmerged_active_tree_as_before"),
    ("strict: an unmerged tree no longer keeps",
     "sweep",
     '    if not merged:\n        if fast:',
     '    if False:\n        if fast:',
     "test_strict_keeps_a_pushed_but_unmerged_tree"),
    ("strict: a pushed unmerged tree idle 24 hours no longer reaps",
     "sweep",
     '        if idle >= STRICT_UNMERGED_IDLE_SECONDS:\n            return None\n',
     '        if False:\n            return None\n',
     "test_strict_removes_a_pushed_unmerged_tree_idle_25_hours"),
    ("strict: merged is tested by ancestry alone, not by patch",
     "sweep",
     '        merged = git_reads.branch_cherry_empty(path, base, "HEAD")',
     '        merged = False',
     "test_strict_removes_a_tree_merged_by_patch_idle_2_hours"),
    ("strict: merged is read in the root checkout, not the worktree",
     "sweep",
     '    merged = git_reads.branch_is_ancestor(path, base, "HEAD")',
     '    merged = git_reads.branch_is_ancestor(where, base, "HEAD")',
     "test_strict_keeps_a_pushed_but_unmerged_tree"),
    ("strict: a recently active tree no longer keeps",
     "sweep",
     '    if idle < STRICT_IDLE_SECONDS:',
     '    if False:',
     "test_strict_keeps_a_merged_tree_active_10_minutes_ago"),
    ("strict: the idle window shrinks to one minute",
     "sweep",
     'STRICT_IDLE_SECONDS = 60 * 60',
     'STRICT_IDLE_SECONDS = 60',
     "test_strict_keeps_a_merged_tree_active_10_minutes_ago"),
    ("fast: the idle hour no longer keeps a merged tree",
     "sweep",
     'kept = _strict_keep(where, path, float("inf") if attended else idle, batch, fast=True)',
     'kept = _strict_keep(where, path, float("inf"), batch, fast=True)',
     "test_keeps_a_merged_tree_idle_less_than_an_hour"),
    ("fast: a person's run still waits out the idle hour",
     "sweep",
     'kept = _strict_keep(where, path, float("inf") if attended else idle, batch, fast=True)',
     'kept = _strict_keep(where, path, idle, batch, fast=True)',
     "test_a_persons_run_removes_that_same_tree"),
    ("fast push: the one push-state read is dropped",
     "sweep",
     'live = _live_remote_heads(root) if agents else None',
     'live = None',
     "test_fast_removes_an_idle_pushed_unmerged_agent_and_wf_tree"),
    ("fast push: a failed read is treated as pushed",
     "sweep",
     'unpushed = None if live is None else _unpushed_among(root, [e["head"] for e in agents], live)',
     'unpushed = set() if live is None else _unpushed_among(root, [e["head"] for e in agents], live) or set()',
     "test_fast_keeps_and_says_unknown_when_ls_remote_fails"),
    ("fast push: the agent-only scope widens to every linked tree",
     "sweep",
     'and e.get("locked_reason") is None and _is_agent_worktree(home, e["path"])]',
     'and e.get("locked_reason") is None]',
     "test_keeps_a_pushed_tree_whose_branch_is_not_in_main"),
    ("fast push: the 4 hour floor is dropped",
     "sweep",
     'and (worktree_idle_seconds(e["path"]) or 0) >= AGENT_IDLE_SECONDS',
     'and (worktree_idle_seconds(e["path"]) or 0) >= 0',
     "test_fast_keeps_a_pushed_tree_idle_under_4h"),
    ("fast push: HEAD is not compared with the commit the read proved",
     "sweep",
     'if decision.get("pushed_head") and _head_of(path) != decision["pushed_head"]:',
     'if False:',
     "test_fast_keeps_a_tree_whose_head_moved_after_the_push_read"),
    ("fast push: strays that were not scanned print as 0",
     "sweep",
     'result["strays_unscanned"] = True',
     'result["strays_unscanned"] = False',
     "test_fast_run_says_the_strays_were_not_scanned"),
    ("fast: a fast run archives, so it pushes",
     "sweep",
     'archive_dirty = mode == "full" and',
     'archive_dirty = mode in ("full", "fast") and',
     "test_fast_keeps_a_locked_a_live_and_a_dirty_pushed_tree"),
    ("fast: a repository whose default branch is local only is swept",
     "sweep",
     '    if mode == "fast" and not base.startswith("origin/"):',
     '    if False:',
     "test_refuses_a_repository_whose_default_branch_is_local_only"),
    ("strict: an unreadable idle time reads as idle",
     "sweep",
     '    if idle is None:\n        return _blind(path, NO_IDLE)\n    if idle < STRICT',
     '    if idle is None:\n        idle = 10 ** 9\n    if idle < STRICT',
     "test_strict_keeps_a_tree_whose_idle_time_cannot_be_read"),
    ("strict: the index mtime is ignored",
     "sweep",
     '    for name in ("index", os.path.join("logs", "HEAD")):',
     '    for name in (os.path.join("logs", "HEAD"),):',
     "test_strict_activity_in_any_one_admin_file_keeps_the_tree"),
    ("strict: the reflog mtime is ignored",
     "sweep",
     '    for name in ("index", os.path.join("logs", "HEAD")):',
     '    for name in ("index",):',
     "test_strict_activity_in_any_one_admin_file_keeps_the_tree"),
    # The status read must not refresh (rewrite) the index: a rewrite moves the tree's idle clock, so a preview
    # pass would reorder the worktrees it lists.
    ("preview: the porcelain status read may rewrite the index",
     "git_reads",
     'args = ["--no-optional-locks", "status", "--porcelain"]',
     'args = ["status", "--porcelain"]',
     "test_a_preview_pass_leaves_a_racy_index_unwritten"),
    ("strict: sweep_repo drops the flag before it judges a worktree",
     "sweep",
     'return decide_worktree(root, entry, attended, agent_rule, batch, mode == "fast", own_lock_rule)',
     'return decide_worktree(root, entry, agent_rule=agent_rule, batch=batch, fast=mode == "fast", own_lock_rule=own_lock_rule)',
     "test_the_attended_flag_reaches_the_sweep"),
    ("strict: main drops the flag before it sweeps",
     "sweep",
     'mode, args.attended)',
     'mode, False)',
     "test_main_takes_the_attended_flag"),

    ("stale lock: a failed remove leaves the worktree unlocked",
     "sweep",
     '            relock = git_reads._git(root, "worktree", "lock", "--reason",',
     '            relock = git_reads._git(root, "worktree", "list", "--reason",',
     "test_failed_remove_restores_the_lock"),
    # only_on="posix": the case needs time.tzset, which Windows lacks.
    ("stale lock: the lock date is read as local time, not UTC",
     "sweep",
     '        locked_ms = calendar.timegm(time.strptime(',
     '        locked_ms = time.mktime(time.strptime(',
     "test_lock_date_is_read_as_utc_in_a_non_utc_zone",
     "posix"),
    ("pushed check: the live remote heads are ignored (local refs decide)",
     "sweep",
     '    live = _live_remote_heads(path)\n'
     '    if live is None:\n'
     '        return None\n',
     '    live = _live_remote_heads(path)\n'
     '    if live is None:\n'
     '        return None\n'
     '    answer = git_reads._git(path, "rev-list", "-n", "1", "HEAD", "--not", "--remotes")\n'
     '    return not answer.stdout.strip()\n',
     "test_a_branch_deleted_on_the_remote_is_not_pushed_so_its_tree_is_kept"),
    ("pushed check: an unreadable pushed read reaps instead of keeping",
     "sweep",
     '    pushed = True if fast else fully_pushed(path)\n'
     '    if pushed is None:',
     '    pushed = True if fast else fully_pushed(path)\n'
     '    if False:',
     "test_unreadable_pushed_check_keeps"),
    ("stale lock: an unreadable process start counts as stale",
     "sweep",
     '    if actual is git_reads.PROCESS_START_UNREADABLE:\n'
     '        return None',
     '    if actual is git_reads.PROCESS_START_UNREADABLE:\n'
     '        return True',
     "test_unreadable_process_start_is_unknown_not_stale"),
    ("stale lock: a lock reason of another form counts as stale",
     "sweep",
     '    if not found:\n'
     '        return False\n'
     '    pid, start = int(found.group(1)), found.group(2)',
     '    if not found:\n'
     '        return True\n'
     '    pid, start = int(found.group(1)), found.group(2)',
     "test_other_lock_reason_keeps"),
    ("stale lock: the decision no longer asks for an unlock",
     "sweep",
     '"unlock": True, "lock_reason": holder}',
     '"unlock": False, "lock_reason": holder}',
     "test_dead_pid_lock_is_stale_and_pushed_worktree_is_removable"),

    # The per-run read cache (PreviewCacheTests). Each mutant lets a stale or wrong read through.
    ("preview cache: a run with --confirm is cached too",
     "sweep",
     'if not args.confirm and mode != "tier1" else',
     'if mode != "tier1" else',
     "test_only_a_preview_caches_and_the_guard_reads_come_back_after"),
    ("preview cache: --tier1, which acts, is cached too",
     "sweep",
     'if not args.confirm and mode != "tier1" else',
     'if not args.confirm else',
     "test_only_a_preview_caches_and_the_guard_reads_come_back_after"),
    ("preview cache: the guard reads stay wrapped after the run",
     "sweep",
     '        git_reads._git, git_reads.session_records = real_git, real_records',
     '        pass',
     "test_only_a_preview_caches_and_the_guard_reads_come_back_after"),
    ("preview cache: a read is never stored",
     "sweep",
     '            _RUN[key] = compute()\n        return _RUN[key]',
     '            return compute()\n        return _RUN[key]',
     "test_cwd_table_is_read_once_per_preview_and_never_outside_one"),
    ("preview cache: the cache is not cleared after the run",
     "sweep",
     '        _RUN = None\n        git_reads._git, git_reads.session_records = real_git, real_records',
     '        pass\n        git_reads._git, git_reads.session_records = real_git, real_records',
     "test_cwd_table_is_read_once_per_preview_and_never_outside_one"),
    ("preview cache: every git read is cached, not only the worktree list",
     "sweep",
     '        if args == _WORKTREE_LIST_ARGS:',
     '        if True:',
     "test_worktree_list_is_read_once_per_repository_and_other_git_reads_are_not_cached"),
    ("preview cache: one repository answers for another",
     "sweep",
     '_memo(("git", where),',
     '_memo(("git",),',
     "test_worktree_list_is_read_once_per_repository_and_other_git_reads_are_not_cached"),
    ("preview cache: the session records are read every time",
     "sweep",
     '    git_reads.session_records = lambda: _memo("sessions", real_records)',
     '    git_reads.session_records = real_records',
     "test_session_records_are_read_once_per_preview"),
    ("preview cache: a failed ps table reads as an empty table",
     "sweep",
     '    return _NO_TABLE if table is None else table.get(pid)',
     '    return None if table is None else table.get(pid)',
     "test_a_failed_ps_table_falls_back_to_the_per_pid_read"),
    ("preview cache: an empty ps table reads as no process",
     "sweep",
     '    return table if table else None  # an empty',
     '    return table  # an empty',
     "test_an_empty_ps_table_falls_back_to_the_per_pid_read"),
    ("preview cache: Linux reads the ps table too",
     "sweep",
     '    if _RUN is None or sys.platform != "darwin":',
     '    if _RUN is None:',
     "test_without_a_preview_every_read_is_per_pid_and_linux_never_uses_the_table"),
    ("preview cache: the pid list comes from the table outside a preview",
     "sweep",
     '    if sys.platform == "darwin" and _RUN is not None:',
     '    if sys.platform == "darwin":',
     "test_without_a_preview_every_read_is_per_pid_and_linux_never_uses_the_table"),
    # only_on="posix": test_one_ps_table_... needs os.getuid and is skipped on Windows, so it
    # cannot kill the two table-read mutants below (the table path is macOS only).
    ("preview cache: the orphan read ignores the table",
     "sweep",
     '            return _ppid_is_init(row[0] if row else "")',
     '            return _ppid_is_init("1")',
     "test_one_ps_table_answers_command_orphan_owner_and_pid_list_on_macos",
     "posix"),
    ("preview cache: a pid with two cwd lines answers with the last",
     "sweep",
     '        found.setdefault(pid, cwd)',
     '        found[pid] = cwd',
     "test_one_cwd_table_answers_every_process_cwd_in_a_preview_on_macos"),
    ("preview cache: the cwd read ignores the table",
     "sweep",
     '    if _RUN is not None:\n        table = _all_cwds_macos()',
     '    if False:\n        table = _all_cwds_macos()',
     "test_one_cwd_table_answers_every_process_cwd_in_a_preview_on_macos"),
    ("preview cache: the owner read ignores the table",
     "sweep",
     '            return _uid_is_mine(row[1] if row else "")',
     '            return _uid_is_mine(str(os.getuid()))',
     "test_one_ps_table_answers_command_orphan_owner_and_pid_list_on_macos",
     "posix"),
    # One process-table read per run (OneLsofPerRunTests): the shared cwd table, the fresh read a
    # removal takes first, and one open-files read for the leftover folders. Each anchor is unique.
    ("one read: the shared cwd table is read again on every judgement",
     "sweep",
     '        if "table" not in share:',
     '        if True:',
     "test_one_agent_end_reap_reads_the_process_table_once_for_three_kept_trees",
     "posix"),
    ("one read: a removal skips its fresh process read before it is removed",
     "sweep",
     '    with fresh_process_reads():\n        return processes_in(path)',
     '    return processes_in(path)',
     "test_a_tree_the_run_removes_gets_a_fresh_read_before_its_removal",
     "posix"),
    ("one read: leftover temp folders read open files once per folder",
     "sweep",
     '        table = _open_files_under(waiting)',
     '        table = (lambda reads: None if None in reads else [row for read in reads for row in read])([_open_files_under([p]) for p in waiting])',
     "test_leftover_temp_reads_the_process_table_and_open_files_once_for_three_candidates",
     "posix"),
    ("one read: the batch open-files read drops its holders",
     "sweep",
     '            holders = None if table is None else [pid for pid, name in table if _cwd_under_checkout(name, path)]',
     '            holders = None if table is None else []',
     "test_a_holder_in_the_batch_read_keeps_its_folder_and_leaves_the_other_a_candidate",
     "posix"),
    # The two rules that hide each other: an open-files read that exits 1 with a message and lists
    # nothing is unknown (an existing folder reaches it only through this rule), and a folder that does
    # not exist stays out of the batch read (else its failed read makes every folder of the batch unknown).
    ("open files: an exit 1 with a message and no listing reads as clear",
     "sweep",
     '    if answer.returncode == 1 and answer.stderr.strip() and not answer.stdout.strip():\n        return None',
     '    if False:\n        return None',
     "test_an_unreadable_folder_is_kept_and_never_a_candidate",
     "posix"),
    ("open files: a folder that does not exist is sent to the batch read",
     "sweep",
     '        elif sys.platform == "darwin" and not os.path.exists(path):',
     '        elif False:',
     "test_a_missing_folder_in_the_batch_leaves_a_clear_folder_a_candidate",
     "posix"),
    # The parallel preview (ParallelPreviewTests). only_on="posix" on all but "all at once": a
    # Windows preview stays serial (PREVIEW_THREADS), so no test can see these there.
    ("parallel preview: confirm no longer forces the one-at-a-time map",
     "sweep",
     '    if acts or pool is None or len(items) < 2:',
     '    if pool is None or len(items) < 2:',
     "test_a_run_that_acts_gets_one_decision_at_a_time_even_with_the_pool_open",
     "posix"),
    ("parallel preview: the branch loop does not say it acts",
     "sweep",
     '            branches, confirm)):',
     '            branches, False)):',
     "test_confirm_never_runs_decisions_side_by_side_even_with_the_pool_open",
     "posix"),
    ("parallel preview: a run that acts gets its decisions all at once",
     "sweep",
     '    if acts or pool is None or len(items) < 2:\n        return map(fn, items)',
     '    if acts or pool is None or len(items) < 2:\n        return iter(list(map(fn, items)))',
     "test_pmap_is_lazy_and_in_order_outside_a_preview"),
    ("parallel preview: results come back in finishing order",
     "sweep",
     '    return pool.map(fn, items)',
     '    return reversed(list(pool.map(fn, items)))',
     "test_pmap_returns_results_in_input_order_when_the_second_finishes_first",
     "posix"),
    ("parallel preview: two workers run the same cached read",
     "sweep",
     '    with _RUN_LOCK:\n        if key not in _RUN:',
     '    if True:\n        if key not in _RUN:',
     "test_a_cached_read_runs_once_when_workers_ask_together",
     "posix"),
    ("parallel preview: the pools stay open after the run",
     "sweep",
     '        _POOL = _ROOT_POOL = None',
     '        pass',
     "test_only_a_preview_caches_and_the_guard_reads_come_back_after",
     "posix"),
    # ---- the agent worktree rule (decisions/when-a-worktree-may-be-removed.md) ----
    ("agent rule: a finished agent tree is never removed past the older keeps",
     "sweep",
     '        if kept and agent_rule and _is_agent_worktree(where, path):',
     '        if False:',
     "test_a_removes_a_clean_pushed_tree_idle_5h_with_its_local_branch"),
    ("agent rule: the path check is dropped, so any tree can go",
     "sweep",
     '        if kept and agent_rule and _is_agent_worktree(where, path):',
     '        if kept and agent_rule:',
     "test_f_keeps_a_tree_outside_agent_folders_and_the_main_checkout"),
    ("agent rule: any name under the worktrees folder counts as an agent tree",
     "sweep",
     'name.startswith("agent-")',
     'name.startswith("")',
     "test_f_keeps_a_tree_outside_agent_folders_and_the_main_checkout"),
    ("agent rule: the 4 hour floor is gone",
     "sweep",
     '    if idle < AGENT_IDLE_SECONDS:',
     '    if False:',
     "test_b_keeps_a_pushed_unmerged_tree_idle_under_4h"),
    ("agent rule: the floor shrinks to zero",
     "sweep",
     'AGENT_IDLE_SECONDS = 4 * 60 * 60',
     'AGENT_IDLE_SECONDS = 0',
     "test_b_keeps_a_pushed_unmerged_tree_idle_under_4h"),
    ("agent rule: an unreadable idle time passes the 4 hour floor (idle_none_ok)",
     "sweep",
     '    if _is_blind(kept["reason"]):\n        return kept\n    if idle < AGENT_IDLE_SECONDS:',
     '    if idle is not None and idle < AGENT_IDLE_SECONDS:',
     "test_j_keeps_a_tree_whose_idle_time_cannot_be_read"),
    ("agent rule: an empty remote-tracking read no longer keeps (contains_empty_ok)",
     "sweep",
     '    if not contains.stdout.strip():',
     '    if False:',
     "test_j_keeps_a_tree_the_remote_lists_when_no_tracking_ref_holds_its_head"),
    ("agent rule: a failed remote-tracking read no longer keeps",
     "sweep",
     '    if contains is None or contains.returncode != 0:',
     '    if False:',
     "test_h_keeps_a_tree_when_the_remote_reach_read_fails_and_logs_it"),
    ("agent rule: forced off, so no finished agent tree is removed by the rule in any repo",
     "sweep",
     '    agent_rule = mode == "full" and not attended\n',
     '    agent_rule = False\n',
     "test_g_the_agent_rule_removes_the_tree_despite_a_repo_package_json_script"),
    # ---- the simulator tier (decisions/sweep-shuts-down-idle-simulators.md) ----
    ("simulator: a device booted under an hour ago is shut down",
     "sweep",
     '        return "booted-recently"',
     '        return None',
     "test_booted_under_an_hour_is_kept",
     "posix"),
    ("simulator: a process outside the device tree naming it no longer holds it",
     "sweep",
     '            return "held-by-process"',
     '            return None',
     "test_a_process_outside_the_device_tree_naming_its_udid_keeps_it",
     "posix"),
    ("simulator: Simulator.app running no longer keeps a device",
     "sweep",
     '        return "simulator-app-running"',
     '        return None',
     "test_simulator_app_running_keeps_every_device",
     "posix"),
    ("simulator: Xcode.app running no longer keeps a device",
     "sweep",
     '        return "xcode-running"',
     '        return None',
     "test_xcode_running_keeps_every_device",
     "posix"),
    ("simulator: an unreadable device list no longer keeps a device",
     "sweep",
     '"simctl-unreadable" if devices is None else',
     'None if devices is None else',
     "test_a_failed_simctl_read_keeps_every_device",
     "posix"),
    ("simulator: an unreadable process table reads as an empty one",
     "sweep",
     'if table is None:\n        return "process-table-unreadable"',
     'table = {}',
     "test_a_failed_process_table_keeps_every_device",
     "posix"),
    ("simulator: an unreadable boot time no longer keeps a device",
     "sweep",
     '        return "start-time-unreadable"',
     '        return None',
     "test_an_unreadable_start_time_keeps_that_device",
     "posix"),

    # ---- the sweep finishes: the judge deadline, oldest first ----
    ("deadline: a pass past its budget still judges every tree",
     "sweep",
     '        if _past_deadline():\n'
     '            return {"path": entry["path"], "action": "keep", "reason": "not judged: deadline"}\n',
     '        if False:\n'
     '            return {"path": entry["path"], "action": "keep", "reason": "not judged: deadline"}\n',
     "test_a_pass_past_its_deadline_stops_judging_and_reports_the_rest_not_judged"),
    ("oldest first: the sweep judges the youngest idle tree first",
     "sweep",
     '-(idle[e["path"]] or 0)',
     '(idle[e["path"]] or 0)',
     "test_the_oldest_idle_tree_is_judged_first"),
    ("oldest first: equal idles come back in input order, no path tie-break",
     "sweep",
     ', -(idle[e["path"]] or 0), e["path"]))',
     ', -(idle[e["path"]] or 0)))',
     "test_equal_idle_trees_come_back_in_path_order_for_every_input_order"),
    ("oldest first: the clock is read per tree, not once per pass",
     "sweep",
     'worktree_idle_seconds(e["path"], now))',
     'worktree_idle_seconds(e["path"], time.time()))',
     "test_trees_less_than_a_second_apart_come_back_in_one_order"),
    ("oldest first: an unreadable idle no longer sorts last",
     "sweep",
     'key=lambda e: (idle[e["path"]] is None, ',
     'key=lambda e: (',
     "test_an_unreadable_idle_sorts_last_past_a_fresh_tree_with_a_smaller_path"),
    ("deadline budget: NaN is no deadline, so every tree is judged",
     "sweep",
     '    _DEADLINE = None if n is None else _now() + _judge_seconds(n)\n',
     '    _DEADLINE = None if n is None or n != n else _now() + _judge_seconds(n)\n',
     "test_a_nan_deadline_has_no_time_left_and_judges_no_tree"),
    ("deadline budget: N <= 0 is no deadline, so every tree is judged",
     "sweep",
     '    _DEADLINE = None if n is None else _now() + _judge_seconds(n)\n',
     '    _DEADLINE = None if n is None or n <= 0 else _now() + _judge_seconds(n)\n',
     "test_a_negative_deadline_has_no_time_left_and_judges_no_tree"),
    ("deadline budget: the tail row is ignored, so the whole N is the budget",
     "sweep",
     'else n - tail',
     'else n',
     "test_a_deadline_of_the_tail_row_has_no_time_left"),
    ("ignored-kept: a name that only contains a package folder name is judged by substring (substring match)",
     "sweep",
     "        elif name in parts:\n            return True",
     "        elif name in entry:\n            return True",
     "test_a_node_modules_lookalike_in_a_folder_keeps_its_tree"),
    # ---- archiving unpushed commits (when-a-worktree-may-be-removed, "Unpushed commits")
    ("unpushed archive: a host-locked own tree is not pushed at agent end",
     "sweep",
     '    if locked is not None and not AGENT_LOCK_RE.match(locked):\n',
     '    if locked is not None:\n',
     "test_own_tree_locked_by_its_host_pid_is_kept"),
    ("unpushed archive: a binary file in a merge commit is not a keep",
     "sweep",
     '            return "keep", "a binary file in a merge commit was not scanned"\n',
     '            continue\n',
     "test_secret_in_an_added_line_keeps_the_tree"),
    ("unpushed archive: the push overwrites an archive ref that is someone else's",
     "sweep",
     '"--force-with-lease=%s:" % ref',
     '"--force"',
     "test_agent_end_never_moves_an_unrelated_archive_ref"),
    ("dirty unpushed: the origin-branch check is skipped for a dirty tree",
     "sweep",
     '    if branch and "refs/heads/" + branch in heads:\n',
     '    if branch and "refs/heads/" + branch in heads and not git_reads.porcelain(path):\n',
     "test_what_keeps_a_dirty_unpushed_tree"),
    ("dirty unpushed: the unpushed archive excludes a dirty tree",
     "sweep",
     '            to_archive = bool(entry.get("archive_unpushed") and entry.get("locked_reason") is None\n',
     '            to_archive = bool(entry.get("archive_unpushed") and not dirty_tree and entry.get("locked_reason") is None\n',
     "test_dirty_unpushed_tree_is_archived_then_removed"),
    ("dirty unpushed: the second judgment drops archive_dirty",
     "sweep",
     'root, dict(entry, archive_dirty=True, archive_unpushed=True), attended',
     'root, dict(entry, archive_unpushed=True), attended',
     "test_dirty_unpushed_tree_is_archived_then_removed"),
    ("dirty unpushed: agent end refuses a dirty own tree",
     "sweep",
     '    if git_reads.porcelain(path) is None:\n',
     '    if git_reads.porcelain(path):\n'
     '        return {"notArchived": "unpushed: the tree has uncommitted changes"}\n'
     '    if git_reads.porcelain(path) is None:\n',
     "test_agent_end_dirty_unpushed_tree_pushes_its_commits_and_keeps_its_files"),
    ("dirty unpushed: a HEAD that moved after the archive is removed",
     "sweep",
     '    if decision.get("unpushed_head") and _head_of(path) != decision["unpushed_head"]:\n',
     '    if False:\n',
     "test_commit_after_the_dirty_archive_keeps_the_detached_tree"),

    # ---- the dead ref lock: each keep condition of hooks/git_reads.py, judged by hooks/test_git_reads.py ----
    ('dead lock: a young lock is cleared',
     'git_reads_locks',
     ' or time.time() - info.st_mtime <= REF_LOCK_DEAD_SECONDS:',
     ':',
     'test_only_an_old_empty_lock_under_refs_remotes_is_cleared'),
    ('dead lock: a lock that holds bytes is cleared',
     'git_reads_locks',
     'or info.st_size or time.time()',
     'or time.time()',
     'test_only_an_old_empty_lock_under_refs_remotes_is_cleared'),
    ('dead lock: a link on the way is followed',
     'git_reads_locks',
     '            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & _REPARSE_POINT:\n',
     '            if False:\n',
     'test_a_symlink_is_never_followed_to_clear_a_lock'),
    ('dead lock: a lock outside refs/remotes is cleared',
     'git_reads_locks',
     'if parts[:2] != ["refs", "remotes"] or ".." in parts:',
     'if ".." in parts:',
     'test_only_an_old_empty_lock_under_refs_remotes_is_cleared'),
    ('dead lock: an older live git of this clone does not keep it',
     'git_reads_locks',
     '            if _may_be_held(processes, [common, *checkouts], seen.st_mtime):\n',
     '            if False:\n',
     'test_a_live_git_process_of_this_clone_older_than_the_lock_keeps_it'),
    ('dead lock: an unread process list reads as no process',
     'git_reads_locks',
     '                processes = git_processes()\n',
     '                processes = git_processes() or []\n',
     'test_a_lock_is_cleared_only_when_no_read_leaves_it_possibly_live'),
    ('dead lock: a bound stops the clears of one call',
     'git_reads_locks',
     '            if seen is None:\n',
     '            if seen is None or len(tried) >= 8:\n',
     'test_one_call_clears_every_dead_lock_and_tries_each_once'),
    ('dead lock: a failed clear is tried again',
     'git_reads_locks',
     'None if path in tried else _dead_lock_stat(common, path)',
     '_dead_lock_stat(common, path)',
     'test_one_call_clears_every_dead_lock_and_tries_each_once'),
    ("dead lock: the sweep's fetch skips the shared retry",
     'sweep',
     '    code, said = git_reads.retry_lock_loss(("fetch",), once, root, time_left)\n',
     '    code, said = once()\n',
     'test_a_preview_and_a_confirm_run_clear_a_dead_ref_lock_and_name_it'),
    ("dead lock: a lock that took the first one's place is removed",
     'git_reads_locks',
     ' or (now.st_ino, now.st_mtime_ns) != (seen.st_ino, seen.st_mtime_ns):',
     ':',
     'test_a_lock_is_cleared_only_when_no_read_leaves_it_possibly_live'),
    ('dead lock: a git that names this clone by --git-dir does not keep it',
     'git_reads_locks',
     '            rows.append((named, start))\n',
     '            pass\n',
     'test_a_live_git_process_of_this_clone_older_than_the_lock_keeps_it',
     'posix'),
    ('dead lock: a clone of another layout is cleared',
     'git_reads_locks',
     '        if not common or checkouts is None or os.path.basename(common) != ".git":\n'
     '            return 0\n'
     '        parent = _path_identity(os.path.dirname(common))\n'
     '        if parent is None or parent not in map(_path_identity, checkouts):\n'
     '            return 0\n',
     '        if not common or checkouts is None:\n'
     '            return 0\n',
     'test_a_lock_is_cleared_only_when_no_read_leaves_it_possibly_live'),
    ("dead lock: a clone whose .git's parent is no listed checkout is cleared",
     'git_reads_locks',
     '        if parent is None or parent not in map(_path_identity, checkouts):\n',
     '        if parent is None:\n',
     'test_a_live_git_process_of_this_clone_older_than_the_lock_keeps_it'),
    ('dirty tree: staged rows carry short shas, so no staged blob is found',
     'sweep',
     '"--raw", "--no-abbrev", "-z"',
     '"--raw", "-z"',
     'test_21a_staged_blob_survives_when_the_worktree_is_back_at_head',
     'posix'),
    ('dirty tree: the state tree starts from HEAD, not the index tree',
     'sweep',
     '["read-tree", index_tree]',
     '["read-tree", "HEAD"]',
     'test_21a_staged_blob_survives_when_the_worktree_is_back_at_head',
     'posix'),
    ('dirty tree: an intent-to-add path is left out of the state tree',
     'sweep',
     '        if omitted and _git_ok(',
     '        if False and _git_ok(',
     'test_21a_staged_blob_survives_when_the_worktree_is_back_at_head',
     'posix'),
    ("dirty tree: the pushed trees' secrets do not keep the tree",
     'sweep',
     '    code, why = _tree_leaks(path, head_commit, (tree, index_tree))\n',
     '    code, why = "", ""\n',
     'test_8_token_shaped_tracked_diff_keeps_its_tree',
     'posix'),
    ('dirty tree: the state tree is not scanned',
     'sweep',
     '    for tree in trees:\n',
     '    for tree in trees[1:]:\n',
     'test_8_token_shaped_tracked_diff_keeps_its_tree',
     'posix'),
    ('dirty tree: the index tree is not scanned',
     'sweep',
     '    for tree in trees:\n',
     '    for tree in trees[:1]:\n',
     'test_8_token_shaped_tracked_diff_keeps_its_tree',
     'posix'),
    ('dirty tree: a failed diff-tree reads as clean',
     'sweep',
     '"--no-renames", head, tree])\n        if listed is None:\n',
     '"--no-renames", head, tree])\n        listed = listed or ""\n        if listed is None:\n',
     'test_8_token_shaped_tracked_diff_keeps_its_tree',
     'posix'),
    ('old shape: the lines after a match are not compared',
     'sweep',
     'ARCHIVE_HELD_LINES_AFTER = 5  #',
     'ARCHIVE_HELD_LINES_AFTER = 0  #',
     'test_an_old_token_beside_an_edit_is_archived',
     'posix'),
    ('old shape: a value below its name is not new',
     'sweep',
     'and not ARCHIVE_VALUE_BELOW_RE.search(line)\n',
     'and True\n',
     'test_a_changed_value_under_a_matched_name_line_keeps_the_tree',
     'posix'),
    ('old shape: an unclosed triple quote is not new',
     'sweep',
     'judged[pair] = (not any(line.count(quote) % 2 for quote in (\'"""\', "\'\'\'"))\n',
     'judged[pair] = (True\n',
     'test_a_changed_value_under_a_matched_name_line_keeps_the_tree',
     'posix'),
    ('old shape: a private key is not always new',
     'sweep',
     'ARCHIVE_ALWAYS_NEW_SHAPES = ("private-key",)',
     'ARCHIVE_ALWAYS_NEW_SHAPES = ()',
     'test_a_changed_private_key_body_keeps_the_tree',
     'posix'),
    ('old shape: an unread HEAD version reads as held',
     'sweep',
     '        return _token_kind(text, held_text(name))\n',
     '        version = held_text(name)\n        return "" if version is None and name in in_head else _token_kind(text, version)\n',
     'test_an_unreadable_head_version_keeps_the_tree',
     'posix'),
    ('old shape: the blob read follows git replace',
     'sweep',
     '["git", "--no-replace-objects", "-C", path, "cat-file", mode]',
     '["git", "-C", path, "cat-file", mode]',
     'test_a_replaced_head_blob_holding_the_new_token_keeps_the_tree',
     'posix'),
    ('old shape: the HEAD listing follows git replace',
     'sweep',
     '["--no-replace-objects", "ls-tree", "-r", "-z", "--full-tree", head]',
     '["ls-tree", "-r", "-z", "--full-tree", head]',
     'test_a_replaced_head_blob_holding_the_new_token_keeps_the_tree',
     'posix'),
    ('old shape: an untracked file is compared with HEAD',
     'sweep',
     'if not kind or not head or name in fresh:\n',
     'if not kind or not head:\n',
     'test_an_untracked_file_head_still_holds_keeps_the_tree',
     'posix'),
    ('old shape: CRLF does not read as LF',
     'sweep',
     'added_text, held = (text.replace("\\r\\n", "\\n") for text in (added_text, held))\n',
     'pass\n',
     'test_a_crlf_disk_file_over_an_lf_head_is_compared_by_its_lines',
     'posix'),
    ('old shape: a line pair is judged once a match',
     'sweep',
     '        if pair not in judged:\n',
     '        if True:\n',
     'test_old_matches_on_one_line_are_judged_once',
     'posix'),
    ('held cap: a path HEAD does not hold gets it too',
     'sweep',
     'return ARCHIVE_SCAN_HELD_FILE_BYTES if name in head_blobs() else ARCHIVE_SCAN_FILE_BYTES\n',
     'return ARCHIVE_SCAN_HELD_FILE_BYTES\n',
     'test_29_public_origin_untracked_file_over_the_scan_limit_keeps_its_tree',
     'posix'),
    ("held cap: HEAD's version is read under the cap for a new file",
     'sweep',
     '_blob_reads(path, [(name, sha)], cap)',
     '_blob_reads(path, [(name, sha)], lambda _name: ARCHIVE_SCAN_FILE_BYTES)',
     'test_an_old_token_beside_an_edit_is_archived',
     'posix'),
    ('held cap: the disk read stops at the cap for a new file',
     'sweep',
     'limit = ARCHIVE_SCAN_FILE_BYTES if info.st_size <= ARCHIVE_SCAN_FILE_BYTES else cap(name)\n',
     'limit = ARCHIVE_SCAN_FILE_BYTES\n',
     'test_an_old_token_beside_an_edit_is_archived',
     'posix'),
    ("held cap: a staged blob's cap goes by the blob, not the path",
     'sweep',
     'if content is None or over(name, len(content)) or total',
     'if content is None or total',
     'test_29_public_origin_untracked_file_over_the_scan_limit_keeps_its_tree',
     'posix'),
    ('held cap: a failed HEAD listing raises the cap',
     'sweep',
     'if name in head_blobs() else',
     'if name in head_blobs() or not head_blobs() else',
     'test_29_public_origin_untracked_file_over_the_scan_limit_keeps_its_tree',
     'posix'),
    ('held cap: a run past the set length counts as held',
     'sweep',
     'return "\\n" + run in padded\n',
     'return True\n',
     'test_a_changed_value_under_a_matched_name_line_keeps_the_tree',
     'posix'),
    ('held cap: a run past the set length never counts as held',
     'sweep',
     'return "\\n" + run in padded\n',
     'return False\n',
     'test_a_changed_value_under_a_matched_name_line_keeps_the_tree',
     'posix'),
    ('stopped merge: MERGE_HEAD need not be on origin',
     'sweep',
     '    if beyond.stdout.strip():\n        return "keep", "origin does not',
     '    if False:\n        return "keep", "origin does not',
     'test_a_stopped_merge_that_cannot_be_archived_keeps_the_tree'),
    ('stopped merge: a failed read of origin passes',
     'sweep',
     'if live is None:\n        return "keep", "origin\'s branches could not be read"',
     'if live is None:\n        return "", ""',
     'test_a_stopped_merge_is_kept_when_origin_cannot_be_read'),
    ('stopped merge: a conflict stage in neither parent passes',
     'sweep',
     'if at == stage and held.get(name) != sha:',
     'if False:',
     'test_a_stopped_merge_that_cannot_be_archived_keeps_the_tree'),
    ('stopped merge: the stage check runs before the gitlink check',
     'sweep',
     'if gitlinks or any(name.endswith("/") for name in untracked):\n',
     'if (gitlinks or any(name.endswith("/") for name in untracked)) and not _merge_keep(\n            path, _stopped_work(path)[1], stages)[0]:\n',
     'test_a_stopped_merge_that_cannot_be_archived_keeps_the_tree'),
    ('stopped merge: a rebase or an am passes',
     'sweep',
     'if names.intersection(git_reads.REBASE_STATE_DIRS):',
     'if False:',
     'test_stopped_work_keeps_the_tree_dirty_or_clean'),
    ('stopped merge: a cherry-pick passes',
     'sweep',
     'ref not in ("MERGE_HEAD", "REBASE_HEAD")]',
     'ref not in ("MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD")]',
     'test_stopped_work_keeps_the_tree_dirty_or_clean'),
    ('stopped merge: a revert passes',
     'sweep',
     'ref not in ("MERGE_HEAD", "REBASE_HEAD")]',
     'ref not in ("MERGE_HEAD", "REBASE_HEAD", "REVERT_HEAD")]',
     'test_stopped_work_keeps_the_tree_dirty_or_clean'),
    ('stopped merge: a series between two commits passes',
     'sweep',
     'elif "sequencer" in names:',
     'elif False:',
     'test_stopped_work_keeps_the_tree_dirty_or_clean'),
    ('stopped merge: a bisect passes',
     'sweep',
     'elif "BISECT_LOG" in names:',
     'elif False:',
     'test_stopped_work_keeps_the_tree_dirty_or_clean'),
    ('stopped merge: an autostash passes',
     'sweep',
     'elif "MERGE_AUTOSTASH" in names:',
     'elif False:',
     'test_stopped_work_keeps_the_tree_dirty_or_clean'),
    ('stopped merge: the clean tree skips the stopped-operation test',
     'sweep',
     '    if stopped and stopped[0]:\n',
     '    if stopped and stopped[0] and (dirty or dirty_tree):\n',
     'test_stopped_work_keeps_the_tree_dirty_or_clean'),
    ('stopped merge: an open merge with a clean status is not dirty',
     'sweep',
     'if stopped and stopped[1] and not dirty:',
     'if False:',
     'test_a_staged_uncommitted_merge_keeps_its_merge_parent'),
    ('stopped merge: MERGE_HEAD is no parent of a conflicted merge',
     'sweep',
     'for merged in merge_heads:\n',
     'for merged in ([] if stages else merge_heads):\n',
     'test_an_unmerged_path_is_archived_with_its_merge_parent_then_removed'),
    ('stopped merge: MERGE_HEAD is no parent of a staged merge',
     'sweep',
     'for merged in merge_heads:\n',
     'for merged in (merge_heads if stages else []):\n',
     'test_a_staged_uncommitted_merge_keeps_its_merge_parent'),
    ('stopped merge: a conflicted name is no new name',
     'sweep',
     ' + sorted(set(conflicted))',
     '',
     'test_a_stopped_merge_that_cannot_be_archived_keeps_the_tree'),
    ('stopped merge: no check between the archive and the removal',
     'sweep',
     'return decision.get("archive_state") is not None and _fingerprint(path, excludes) == decision["archive_state"]',
     'return True',
     'test_a_merge_that_changes_after_the_archive_keeps_the_tree'),
    ('stopped merge: an unreadable marker is no stopped operation',
     'sweep',
     '        return None\n    why = ""\n',
     '        return "", []\n    why = ""\n',
     'test_stopped_work_keeps_the_tree_dirty_or_clean'),
    ('stopped merge: a conflicted octopus is checked against one head',
     'sweep',
     'if len(merge_heads) != 1:',
     'if False:',
     'test_a_stopped_merge_that_cannot_be_archived_keeps_the_tree'),
    ('stopped merge: only the first merge head is a parent',
     'sweep',
     'for merged in merge_heads:\n',
     'for merged in merge_heads[:1]:\n',
     'test_a_staged_uncommitted_merge_keeps_its_merge_parent'),
    # ---- the archive of a free only-copy branch (--archive-branches) ----
    ('free branch: no idle test',
     'sweep',
     'if common is None or idle < STRICT_UNMERGED_IDLE_SECONDS:',
     'if common is None:',
     'test_a_branch_idle_under_24_hours_by_its_reflog_file_is_kept'),
    ('free branch: idle by the commit date',
     'sweep',
     'idle = time.time() - os.stat(os.path.join(common or "", "logs", "refs", "heads", *branch.split("/"))).st_mtime\n',
     'idle = time.time() - int(git_reads._git(root, "log", "-1", "--format=%ct", "refs/heads/" + branch).stdout)\n',
     'test_a_branch_idle_under_24_hours_by_its_reflog_file_is_kept'),
    ('free branch: no scan',
     'sweep',
     'code, why = _unpushed_leaks(root, sha, origin_heads().values())\n',
     'code, why = "", ""\n',
     'test_a_token_in_a_commit_a_message_or_a_file_name_keeps'),
    ('free branch: no same-name test',
     'sweep',
     '    if "refs/heads/" + branch in heads:\n',
     '    if False:\n',
     'test_names_origin_holds_and_live_upstreams_keep'),
    ('free branch: no upstream test',
     'sweep',
     'if remote == "origin" and ref != "refs/heads/" + default and ref in heads:',
     'if False:',
     'test_names_origin_holds_and_live_upstreams_keep'),
    ('free branch: the default branch goes',
     'sweep',
     'if branch == default:\n',
     'if False:\n',
     'test_the_resolved_default_branch_keeps_when_it_is_not_main'),
    ('free branch: an archive/ branch goes',
     'sweep',
     'if branch.startswith("archive/"):\n',
     'if False:\n',
     'test_names_that_never_go_and_checked_out_branches_keep'),
    ('free branch: the read-back is ignored',
     'sweep',
     'if _remote_ref(path, ref) != sha:\n',
     'if False:\n',
     'test_a_read_back_that_differs_keeps'),
    ('free branch: the expected tip is ignored',
     'sweep',
     'cut_at(root, branch, sha, decision, restore_log_path, "only-copy")',
     'reap_branch(root, branch, decision, restore_log_path)',
     'test_a_tip_that_moves_after_the_push_keeps'),
    ('free branch: cut_at compares nothing',
     'sweep',
     'if expected is None or (read is not None',
     'if True or (read is not None',
     'test_a_tip_that_moves_after_the_push_keeps'),
    ('free branch: delete before the push',
     'sweep',
     '        ref, why = _push_archive(root, branch, sha)\n',
     '        reap_branch(root, branch, decision, restore_log_path)\n        ref, why = _push_archive(root, branch, sha)\n',
     'test_a_refused_push_keeps'),
    ('free branch: a preview pushes',
     'sweep',
     '        if not confirm:\n            continue\n',
     '',
     'test_the_opt_out_and_a_narrower_run_push_and_delete_nothing'),
    ('free branch: a --branches run pushes',
     'sweep',
     'archiving = _ARCHIVE_BRANCHES and archive_dirty\n',
     'archiving = _ARCHIVE_BRANCHES and (archive_dirty or mode == "branches")\n',
     'test_the_opt_out_and_a_narrower_run_push_and_delete_nothing'),
    ('free branch: a deadline run pushes',
     'sweep',
     'archiving = _ARCHIVE_BRANCHES and archive_dirty\n',
     'archiving = _ARCHIVE_BRANCHES and mode == "full"\n',
     'test_the_opt_out_and_a_narrower_run_push_and_delete_nothing'),
    ('free branch: --no-archive-branches is ignored',
     'sweep',
     '_ARCHIVE_BRANCHES = args.archive_branches and not args.session_end',
     '_ARCHIVE_BRANCHES = not args.session_end',
     'test_the_opt_out_and_a_narrower_run_push_and_delete_nothing'),
    ('free branch: --session-end archives',
     'sweep',
     '_ARCHIVE_BRANCHES = args.archive_branches and not args.session_end',
     '_ARCHIVE_BRANCHES = args.archive_branches',
     'test_the_opt_out_and_a_narrower_run_push_and_delete_nothing'),
    ('free branch: noArchive is ignored',
     'sweep',
     '    if opted_out:\n        return keep(opted_out',
     '    if False:\n        return keep(opted_out',
     'test_noarchive_keeps'),
    ('free branch: pushes go on after no answer',
     'sweep',
     '        if silent:\n',
     '        if False:\n',
     'test_a_push_with_no_answer_stops_the_later_pushes_in_that_repo'),
    ('free branch: no cap',
     'sweep',
     'if confirm and archived >= ARCHIVE_BRANCH_CAP:',
     'if False:',
     'test_the_cap_takes_the_longest_idle_first_and_the_report_counts_the_rest'),
    ('free branch: the cap takes the youngest first',
     'sweep',
     'key=lambda d: (-d["idle_seconds"], d["name"])',
     'key=lambda d: (d["idle_seconds"], d["name"])',
     'test_the_cap_takes_the_longest_idle_first_and_the_report_counts_the_rest'),
    ('free branch: a refused push counts toward the cap',
     'sweep',
     '            silent = why.endswith(NO_ANSWER)\n',
     '            silent = why.endswith(NO_ANSWER)\n            archived += 1\n',
     'test_the_cap_takes_the_longest_idle_first_and_the_report_counts_the_rest'),
    ('free branch: no released-holder session read',
     'sweep',
     'decision = _free_branch_verdict(root, base, b, origin_heads)\n',
     'return _free_branch_verdict(root, base, b, origin_heads)\n',
     'test_the_branch_of_a_tree_removed_in_this_run_stays_while_its_holder_session_is_live'),
    ('free branch: no compare just before the delete',
     'sweep',
     'if expected is not None and moved(git_reads._git(root, "rev-parse", "refs/heads/" + branch)):',
     'if False:',
     'test_a_commit_made_just_before_the_delete_keeps_the_branch'),
    ('free branch: the tips .no-archive is ignored',
     'sweep',
     '        if marked.stdout.strip():\n',
     '        if False:\n',
     'test_a_no_archive_file_at_the_root_of_the_tip_commit_keeps'),
    ('free branch: a token-shaped name is pushed',
     'sweep',
     'return ("keep", "a %s shape in the branch name" % kind) if kind else ("", "")',
     'return "", ""',
     'test_a_branch_name_with_a_token_shape_keeps_and_is_not_printed_whole'),
    ('free branch: a token-shaped name is printed',
     'sweep',
     'print(_masked(line), file=out)\n        capped',
     'print(line, file=out)\n        capped',
     'test_a_branch_name_with_a_token_shape_keeps_and_is_not_printed_whole'),
    ('free branch: a stopped rebase holds no branch',
     'sweep',
     '("rebase-merge/head-name", "a stopped rebase"),',
     '("no-such-marker", "a stopped rebase"),',
     'test_a_branch_a_stopped_rebase_or_bisect_holds_stays_with_archiving_on_and_off'),
    ('free branch: a stopped bisect holds no branch',
     'sweep',
     '("BISECT_START", "a stopped bisect")',
     '("no-such-marker", "a stopped bisect")',
     'test_a_branch_a_stopped_rebase_or_bisect_holds_stays_with_archiving_on_and_off'),
    ('free branch: a held redundant branch is deleted',
     'sweep',
     'if not (decision["action"] == "reap" or (archiving and only_copy)):',
     'if not (archiving and only_copy):',
     'test_a_branch_a_stopped_rebase_or_bisect_holds_stays_with_archiving_on_and_off'),
    # ---- one answer to whether a pid is running, and the mail git tree stop (the platform adapters) ----
    ('one pid answer: sweep on Windows reads its own old probe, not the helper',
     'sweep',
     'return read(pid) if read else _process_running_windows(pid)',
     'return _process_running_windows(pid)',
     'test_on_windows_an_access_denied_process_reads_as_running'),
    ('one pid answer: sweep pid_alive reads unknown as running',
     'sweep',
     'return _pid_running_windows(pid) is True',
     'return _pid_running_windows(pid) is not False',
     'test_control_windows_reads_that_keep_their_answer'),
    ('one pid answer: sweep _owner_dead takes unknown as proof of death',
     'sweep',
     'return _pid_running_windows(pid) is False',
     'return _pid_running_windows(pid) is not True',
     'test_control_windows_reads_that_keep_their_answer'),
    ('one pid answer: the orphan read takes access denied as a running parent',
     'sweep',
     'running = _process_running_windows(parent_pid)',
     'running = _pid_running_windows(parent_pid)',
     'test_control_an_unreadable_parent_leaves_the_orphan_question_open'),
    ('one pid answer: Windows access denied reads unknown',
     'nowindow',
     '{87: False, 5: True}',
     '{87: False, 5: None}',
     'test_on_windows_an_access_denied_process_reads_as_running'),
    ('one pid answer: Windows error 87 proves nothing',
     'nowindow',
     '{87: False, 5: True}',
     '{87: None, 5: True}',
     'test_control_windows_reads_that_keep_their_answer'),
    ('one pid answer: Windows another open error reads gone',
     'nowindow',
     '.get(ctypes.get_last_error())',
     '.get(ctypes.get_last_error(), False)',
     'test_control_windows_reads_that_keep_their_answer'),
    ('one pid answer: Windows a failed exit-code read reads gone',
     'nowindow',
     'return code.value == 259 if ok else None',
     'return code.value == 259',
     'test_control_windows_reads_that_keep_their_answer'),
    ('one pid answer: POSIX signals a pid of 0',
     'nowindow_posix',
     'if pid <= 0:\n        return None\n    try:',
     'if pid < 0:\n        return None\n    try:',
     'test_a_pid_of_zero_or_less_is_unknown_and_never_signalled'),
    ("one pid answer: POSIX another user's process reads gone",
     'nowindow_posix',
     'except PermissionError:\n        return True\n    except (OSError, OverflowError):',
     'except PermissionError:\n        return False\n    except (OSError, OverflowError):',
     'test_on_posix_only_no_such_process_proves_a_pid_gone'),
    ('one pid answer: POSIX an odd signal error reads gone',
     'nowindow_posix',
     'except (OSError, OverflowError):\n        return None',
     'except (OSError, OverflowError):\n        return False',
     'test_on_posix_only_no_such_process_proves_a_pid_gone'),
    ('one pid answer: mail reads unknown as dead',
     'mail',
     'return _nowindow.pid_running(pid) is not False',
     'return _nowindow.pid_running(pid) is True',
     'test_a_denied_open_of_a_process_reads_as_alive'),
    ('mail tree stop: a timed-out mail git ends only git',
     'mail',
     'capture_output=True, tree=True, **stop)',
     'capture_output=True, **stop)',
     'test_on_windows_a_timed_out_git_ends_its_whole_process_tree'),
]


def mutation_parts(entry):
    """Return (label, target, old, new, required, only_on) for one mutation, enforcing the
    fifth field the same way hooks/mutate_guard.py's mutation_parts does: a mutation with no
    required case name is as unproven as one that dies wrong, so it is refused outright.

    `only_on` is a SIXTH, optional field: "posix", "windows" or "linux", for a mutation whose one
    proving case cannot be driven on the other platform. Absent on every other entry, which
    runs everywhere as before. Same shape as hooks/mutate_guard.py's own `only_on`."""
    if len(entry) not in (5, 6):
        raise ValueError("mutation carries the wrong number of fields: %r" % (entry,))
    label, target, old, new, required = entry[:5]
    only_on = entry[5] if len(entry) > 5 else None
    if target not in SOURCES:
        raise ValueError("mutation names an unknown target %r: %s" % (target, label))
    if not required:
        raise ValueError("mutation carries no required case name: %s" % label)
    return label, target, old, new, required, only_on


def build_scaffold(scaffold: str, sources: dict, mutated_target: str, mutated_text: str):
    """Lay out <scaffold>/hooks/guard*.py, <scaffold>/lint/ (every lint module and layout.json),
    <scaffold>/janitor/{sweep.py,test_sweep.py,
    session_end_sweep.py,test_session_end_sweep.py} and <scaffold>/settings.json so that running
    either suite from <scaffold>/janitor resolves `import guard`, `import sweep` and
    `import session_end_sweep` to the copies placed here (see the module docstring, "WHY A
    SCAFFOLD DIRECTORY"). Exactly one of guard.py / sweep.py / session_end_sweep.py carries
    `mutated_text`; the rest are the real sources, unchanged. Both suites, and settings.json, are
    always the real sources: this mutation test never edits a suite or the real settings.json."""
    hooks_dir = os.path.join(scaffold, "hooks")
    janitor_dir = os.path.join(scaffold, "janitor")
    os.makedirs(hooks_dir, exist_ok=True)
    os.makedirs(janitor_dir, exist_ok=True)
    lint_dir = os.path.join(scaffold, "lint")
    os.makedirs(lint_dir, exist_ok=True)
    # The scaffold carries every lint module (each lint/*.py but a test_ one) and lint/layout.json,
    # so a new import of any form needs no edit here. This also covers hooks/guard.py
    # `_layout_module`'s lazy read of lint/ at run time. Never mutated.
    for name in sorted(os.listdir(os.path.join(REPO_ROOT, "lint"))):
        if (name.endswith(".py") and not name.startswith("test_")) or name == "layout.json":
            shutil.copy(os.path.join(REPO_ROOT, "lint", name), lint_dir)
    # Every hooks module, so a new hooks module cannot be left out. The loop
    # below replaces the guard family and git_reads.py with the target's text (mutated or real).
    mutate_shared.guard_tree(hooks_dir)
    shutil.copy(os.path.join(HERE, "temp_sweep.py"), janitor_dir)  # sweep.py imports it; never mutated
    # What the suite reads outside the folders above, none of it mutated: testing/shards.py (its SWEEP_SHARD switch), the two silent-child stand-ins test_sweep.py
    # imports (hooks/test_nowindow.py, as guard_tree leaves test_ files out, and testing/silent_child.py), bin/verdict (without it _nowindow.run has no hang stop),
    # merge/merge.py (draft_idle_pass starts no child when it is absent), and export_page.py with the two modules
    # it imports (sweep.py loads its secret shapes; without them every dirty tree is kept).
    for rel in ("hooks/test_nowindow.py", "bin/verdict", "merge/merge.py", "skills/waiting-page/export_page.py",
                "skills/waiting-page/splice.py", "skills/waiting-page/page_check.py", "testing/shards.py", "testing/silent_child.py",
                # The stand-in for kernel32 that each pid suite imports, the mail suite with its fixtures, and the merge suite.
                "hooks/test_mail.py", "hooks/test_mail_wait.py", "bin/mail"):
        os.makedirs(os.path.join(scaffold, os.path.dirname(rel)), exist_ok=True)
        shutil.copy(os.path.join(REPO_ROOT, rel), os.path.join(scaffold, rel))

    # Every testing module, for the imports of the pid suites (fake_kernel32 among them, which test_sweep.py imports too).
    for name in sorted(os.listdir(os.path.join(REPO_ROOT, "testing"))):
        if name.endswith(".py") and not name.startswith("test_"):
            shutil.copy(os.path.join(REPO_ROOT, "testing", name), os.path.join(scaffold, "testing"))

    # What hooks/test_git_reads.py reads beyond the above: itself, every merge module and the alarm files.
    shutil.copy(os.path.join(REPO_ROOT, "hooks", "test_git_reads.py"), hooks_dir)
    merge_dir = os.path.dirname(os.path.join(REPO_ROOT, "merge/merge.py"))  # the form lint/test_check_landed_dirs.py accepts
    for name in sorted(os.listdir(merge_dir)):
        if name.endswith(".py") and not name.startswith("test_"):
            shutil.copy(os.path.join(merge_dir, name), os.path.join(scaffold, "merge"))
    alarm = os.path.join(scaffold, "actions", "ci-alarm")  # merge/merge_host.py reads both on import
    os.makedirs(alarm, exist_ok=True)
    for rel in ("actions/ci-alarm/events.json", "actions/ci-alarm/clear_rule.py"):
        shutil.copy(os.path.join(REPO_ROOT, rel), alarm)

    sweep_text = mutated_text if mutated_target == "sweep" else sources["sweep"]
    session_end_text = (
        mutated_text if mutated_target == "session_end_sweep" else sources["session_end_sweep"]
    )

    for name in sources:
        if is_guard_key(name):
            mutant = mutated_target == name or (name == "git_reads" and mutated_target == LOCK_READS)
            text = mutated_text if mutant else sources[name]
            with open(os.path.join(hooks_dir, name + ".py"), "w", encoding="utf-8",
                      newline="\n") as h:
                h.write(text)
    with open(os.path.join(janitor_dir, "sweep.py"), "w", encoding="utf-8", newline="\n") as h:
        h.write(sweep_text)
    with open(os.path.join(janitor_dir, "test_sweep.py"), "w", encoding="utf-8", newline="\n") as h:
        h.write(sources["test_sweep"])
    reap_text = mutated_text if mutated_target == "agent_end_reap" else sources["agent_end_reap"]
    with open(os.path.join(janitor_dir, "agent_end_reap.py"), "w", encoding="utf-8",
              newline="\n") as h:
        h.write(reap_text)
    with open(
        os.path.join(janitor_dir, "session_end_sweep.py"), "w", encoding="utf-8", newline="\n"
    ) as h:
        h.write(session_end_text)
    if mutated_target in PID_SOURCES:  # last, so no copy above overwrites the mutant
        rel = os.path.relpath(PID_SOURCES[mutated_target], REPO_ROOT)
        with open(os.path.join(scaffold, rel), "w", encoding="utf-8", newline="\n") as h:
            h.write(mutated_text)
    with open(
        os.path.join(janitor_dir, "test_session_end_sweep.py"),
        "w", encoding="utf-8", newline="\n",
    ) as h:
        h.write(sources["test_session_end_sweep"])
    with open(os.path.join(scaffold, "settings.json"), "w", encoding="utf-8", newline="\n") as h:
        h.write(sources["settings_json"])


# unittest's verbosity=2 line for one started test: `test_x (module.Class.test_x)`, then ` ... ok`
# on the same line, or on the next line after a docstring. The failure heading `FAIL: test_x (...)`
# does not match, so each case counts once.
CASE_LINE = re.compile(r"^\w+ \([\w.]+\)")


def run_suite(suite_path: str, config_dir: str, only=None):
    """Run one scaffold's test_sweep.py. Return (exit code, FAIL lines from stdout+stderr, case lines,
    ERROR lines from `mutate_shared.diagnostic_lines`).

    janitor/test_sweep.py is a plain `unittest.main(verbosity=2)`, which writes its per-case
    progress and its failure headings to STDERR by default -- unlike hooks/test_guard.py's own
    hand-rolled PASS/FAIL runner, which prints to stdout. Both streams are scanned here so a red
    line is never missed because of which stream unittest chose. `CLAUDE_CONFIG_DIR` is set only
    as a floor: setUpModule immediately overwrites it with its own fresh tempfile.mkdtemp()
    directory, so this value is never actually read once the suite is under way, and is set here
    only so nothing accidentally falls back to a real `~/.claude` before that line runs.

    The case lines are one per test started, read from unittest's `test_x (module.Class.test_x)`
    line. That line holds the method name even when a docstring pushes the `... ok` result to the
    next line. `mutate_shared.staged_suite` reads them to know whether stage 1 ran the required case."""
    env = dict(os.environ)
    env["CLAUDE_CONFIG_DIR"] = config_dir
    started = time.monotonic()
    # No time cap: only the hang stop ends a suite (mutate_shared.run_in_group). Its output holds stdout and stderr in order.
    code, output, stopped = mutate_shared.run_in_group([sys.executable, suite_path, "-v"] + (["-k", only] if only else []),
                                                       None, env=env)
    if stopped:
        # A suite the hang stop ended is its mutant's verdict, a timeout: the caller scores it and runs on.
        return mutate_shared.timed_out_run(time.monotonic() - started)
    lines = output.splitlines()
    red = [line for line in lines if "FAIL" in line]
    ran = [line for line in lines if CASE_LINE.match(line)]
    return code, red, ran, mutate_shared.diagnostic_lines("\n".join(lines))


def run_mutant(sources, work: str, index: int, entry):
    """Apply one mutation in its own scaffold, run the suite there, and return
    (label, code, FAIL lines, required, skip, ERROR lines).

    `skip`, when not None, is why this mutant did not run on this platform at all: its one
    proving case cannot be driven here (see `skip_reason`). The caller reports it and counts it
    as neither killed, survived, nor wrong cause."""
    label, target, old, new, required, only_on = mutation_parts(entry)
    skip = mutate_shared.skip_reason(only_on)
    if skip:
        return label, None, [], required, skip
    mutated_text = sources[target].replace(old, new, 1)
    scaffold = os.path.join(work, "m_%03d_%s" % (index, mutate_shared.safe_name(label)))
    config_dir = os.path.join(scaffold, "cfg")
    os.makedirs(config_dir, exist_ok=True)
    try:
        build_scaffold(scaffold, sources, target, mutated_text)
        suite_path = os.path.join(scaffold, "janitor", SUITE_FOR_TARGET[target])
        code, red, seen = mutate_shared.staged_suite_seen(
            lambda only: run_suite(suite_path, config_dir, only), required)
        return label, code, red, required, None, seen
    finally:
        shutil.rmtree(scaffold, ignore_errors=True)


def control_key(entry):
    """The suite whose clean-layout control judges `entry`'s mutant, or None when this platform skips the
    entry. A skipped entry asks for no control (see `mutate_shared.run_mutants`)."""
    _label, target, _old, _new, _required, only_on = mutation_parts(entry)
    if mutate_shared.skip_reason(only_on):
        return None
    return SUITE_FOR_TARGET[target]


def control_case(suite, entries):
    """The required case a suite's control runs: the first one among the chosen, unskipped entries of that suite."""
    for entry in entries:
        if control_key(entry) == suite:
            return mutation_parts(entry)[4]
    raise ValueError("no chosen mutation of suite %s runs on this platform" % suite)


def run_controls(sources, work: str, entries):
    """Return {suite: function} with one control per suite that a chosen, unskipped entry reads. `entries`
    are the chosen mutations, so a control runs a case of this run's own mutants, never MUTATIONS' first."""
    suites = []
    for entry in entries:
        suite = control_key(entry)
        if suite is not None and suite not in suites:
            suites.append(suite)
    return {suite: functools.partial(run_control, sources, work, suite, entries) for suite in suites}


def run_control(sources, work: str, suite: str, entries):
    """Run one filtered case of `suite` on an unmutated scaffold in its own folder under `work`, and return
    run_suite's (code, red, ran, seen). The folder is removed in `finally`, so it is gone before the next job
    starts even when the run raises. Naming `sweep` with its own text is an identity mutation: the scaffold
    holds the repository's files unchanged, so a red control means the layout itself, not a mutant."""
    only = control_case(suite, entries)
    scaffold = os.path.join(work, "c_%s" % mutate_shared.safe_name(suite))
    config_dir = os.path.join(scaffold, "cfg")
    try:
        os.makedirs(config_dir, exist_ok=True)
        build_scaffold(scaffold, sources, "sweep", sources["sweep"])
        return run_suite(os.path.join(scaffold, "janitor", suite), config_dir, only)
    finally:
        shutil.rmtree(scaffold, ignore_errors=True)


def main() -> int:
    sources = {}
    for name, path in SOURCES.items():
        with open(path, encoding="utf-8") as handle:
            sources[name] = handle.read()
    with open(SUITE, encoding="utf-8") as handle:
        sources["test_sweep"] = handle.read()
    with open(SESSION_END_SUITE, encoding="utf-8") as handle:
        sources["test_session_end_sweep"] = handle.read()
    with open(SETTINGS_JSON, encoding="utf-8") as handle:
        sources["settings_json"] = handle.read()

    # Every anchor is checked before any suite runs, so a stale mutation fails in the first
    # second, not after the mutants ahead of it in the list have spent their minutes.
    for entry in MUTATIONS:
        label, target, old, _new, required, _only_on = mutation_parts(entry)
        if old not in sources[target]:
            print("ERROR stale mutation, anchor text not found in %s: %s" % (target, label))
            return 1
        if not required:
            print("ERROR mutation carries no required case name: %s" % label)
            return 1

    # MUTATE_ONLY=<fragment>[,<fragment>...] runs only the mutants whose label holds a fragment.
    # Every anchor is still checked above. Unset, every mutant runs.
    wanted = [f for f in os.environ.get("MUTATE_ONLY", "").split(",") if f]
    chosen = [(i, entry) for i, entry in enumerate(MUTATIONS)
              if not wanted or any(f in entry[0] for f in wanted)]
    if not chosen:
        print("ERROR MUTATE_ONLY matches no mutation: %s" % ",".join(wanted))
        return 1

    work = tempfile.mkdtemp(prefix="mutate_sweep_")
    try:
        return mutate_shared.run_mutants(
            chosen,
            lambda item: run_mutant(sources, work, item[0], item[1]),
            controls=run_controls(sources, work, [entry for _i, entry in chosen]),
            control_of=lambda item: control_key(item[1]))
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
