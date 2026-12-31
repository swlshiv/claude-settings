#!/usr/bin/env bash
# Decides which checks jobs and suites a run needs. Writes name=<bool> lines to $GITHUB_OUTPUT:
#   per job: checks_guard (set when code and guard are both set, or directly by a path the checks-guard job installs from: actions/playwright-setup, .github/shoot, or by a close of a debt whose Retire names all of hooks/test_guard.py, which also stops the records-only skip), checks_windows checks_windows_merge checks_windows_rest checks_windows_sweep (the janitor sweep suites, set with checks_windows_rest, except for the waiting-page files that only a rest suite reads and the .py files whose one source of checks_windows_rest is the whole-tree case below) checks_macos shell_macos pointer_windows, and shoot (below)
#   per suite: code (any non-docs file changed), mods (a path under mods/, or a .md path under skills/plain-english-map/: the mod tests and the
#   map skill tests, one CI step in each of the `checks`, `checks-windows` and `checks-macos` jobs), guard (guard mutation test), sweep (janitor mutation test), shoot (the checks-shoot and checks-waiting-page jobs: the bin/shoot suite and the page suites, which install a browser).
#   The `checks` lint job and the checks-merge-install, checks-install-checkout and checks-merge-git jobs have no flag of their own (their suites carry `code`; checks-install-checkout and -2 to -4 also read install_pr, below). A records-only run skips their suites with the rest (records_only_skip, below); the `checks` job still starts on a comment-only delta, for its lints.
#   pr_full (the fast-PR form): false on a draft pull request (env DRAFT=true: its run keeps the lint family, so the ready checks run on GitHub), on a pull request whose base has a merge_queue rule, true on any other event and on a failed rules read. In the base-rule case the queue's run runs the heavy jobs, with the flags of its own diff. checks.yml reads it in each heavy job's if and in the rollup's scope-skips.
#   install_pr: true only on a ready pull request whose `code` flag is on, or that deletes a file under a landed dir (or whose diff is unreadable or empty); false on a draft, a push and a merge group. The suite tars every tracked file, so no path list is complete. checks.yml reads it in the if of the four checks-install-checkout jobs.
#   draft_unqueued: true only on a draft pull request whose base is not known to have a merge_queue rule; checks.yml reads it in the if of all-jobs-passed, queue-deferred and ci-done.
#   checks_macos gates checks-macos, checks-macos-b and checks-macos-sweep.
#   suites (not a flag): the padded list of test suites this run runs (" a/test_x.py b/test_y.py "), or `all`. Each suite step of the split jobs names its own suite in its if: (decision push-skip-on-proven-tree). The comment above the `suites=all` line says when it picks.
#   per lint step (the four pull-request steps of the `checks` job; each runs only when a file its lint reads changed):
#     lint_red_run (Red-run trailer: any non-.md path, and a .md path under a test folder, since lint/check_red_run.py asks hooks/guard.py is_test_rel. Kept growth suite shares it: it reads lint/test_ruled_store.py and the commit messages through check_red_run.py. Pending red run check shares it too: it reads the range's commit messages),
#     lint_plan_refuter (Plan refuter line: a path under docs/plans/, and the files lint/check_plan_refuter.py imports),
#     lint_ruling_kind (Ruling kind check: a path under docs/decisions/, and the rule files CLAUDE.md and output-styles/shiv-stylisms.md),
#     lint_comment_narration (Comment narration check: any non-.md path; the checker reads no .md file. Time-pinned new-finding check and Copied lists check share it: each reads only non-.md paths).
#   lint/layout.py, lint/layout.json and .claude/layout-extras.json set all four: each lint finds its record folders through them.
#   per doc group (DOCS; the steps that read a .md file take the scope condition of the groups they read, and no doc flag turns a job on):
#     doc_decisions (docs/decisions/), doc_rules (CLAUDE.md, .claude/CLAUDE.md, output-styles/), doc_skills (skills/), doc_agents (agents/*.md),
#     doc_glossary (GLOSSARY.md, README.md), doc_map (docs/map/), doc_other (the rest of docs/, and mods/<mod>/README.md),
#     doc_any (every .md path, so a path in no group sets this flag only). A deleted or moved .md path counts through its old name (--no-renames).
#   checks_windows_rest_2 repeats checks_windows_rest's value (R62). checks-windows-rest-2, -3, -5, -6 and -7 read it in their suite steps; checks-windows-rest, -4, -8 and -9 read checks_windows_rest, as do two steps of -7; the merge jobs read checks_windows_merge. A ready pull request and a merge queue run run a merge or rest suite step only with its flag set; the scheduled and dispatched runs run them all (a push skips every Windows shard).
#   windows_guard (the checks-windows-guard shards): a path that matches a glob of .github/guard-inputs.txt, an added file under a landed dir, or a change to that list, green-head.sh, actions/queue-scope/queue-scope.sh or .gitattributes, or to this script or the workflow outside a narrowed run; read in its own pass over the diff, so a .md input counts, and a path the table names nowhere does not set it.
# On a run that picks suites (the comment above the `suites=all` line), a picked suite that no step of checks.yml would run on the table's
# flags also gets the flags that start one such step. A failed or hung picker turns every flag on. A diff whose every path is under docs/
# gets no added flag.
# mutation_report is set apart (the end of this file): true on a pull request whose HEAD_REF starts with `batch-`, and on any other event; false on a records-only skip.
# Everything is true on schedule and dispatch, on a push or merge_group with no proven base, on an unreadable diff, on a change to
# green-head.sh, queue-scope.sh or .gitattributes, on a pull request or SCOPE_FILES run that changes this script or the workflow, and on any path the
# table below does not name. A push or merge_group with a proven base narrows those two files. This
# script sets `code` (owner, "APPROVED": path-scope the scope script). The workflow sets `code`, the guard group and the flags of
# the steps it touches (owner, 21:10 CST Dec 16 2026; lint/workflow_steps.py touched_step_flags).
# Every flag stays on when that run also changes the selector or its imports, or the workflow and that reader, or the reader fails.
# A push or a merge_group with a proven base (BASE_SHA: a full sha
# that is an ancestor of HEAD, not HEAD) reads base..HEAD like a pull request (decision push-skip-on-proven-tree): main runs what is
# touched plus the mandatory gates, and a nightly full run feeds stable (owner, 01:18 CST Dec 14 2026). Inputs (env): EVENT,
# BASE_SHA (a pull request's base, a push's proven base, or a merge queue group's base_sha), HEAD_REF, GREEN_HEAD (optional: the sha green-head.sh prints, the pull request's newest earlier fully green head; a push may carry one too), PR_HEAD
# (optional: the pull request's head sha; HEAD when unset). GREEN_HEAD turns the 14 job and suite flags off on a pull request or a push when it is an
# ancestor of PR_HEAD and every path of the delta from it to PR_HEAD is a .py or .sh file that lint/comment_only.py reads as a change to comments only (a docstring is code); the lint flags keep their whole-PR values and
# mutation_report is false. The delta needs one path at least. Any unreadable read: no skip.
# The last output lines are records_only_skip=true|false (true exactly in that case, and it stops every suite job), then skip_comment_delta:
# true only on such a skip, when the delta holds a comment-only code file. The `checks` job still starts on it (checks.yml job-level if), since a lint reads the changed text.
# SCOPE_FILES (optional, newline-separated paths): read these paths in place of the pull request diff, through the same case table. bin/ci-job gives the
# paths that differ between two lint trees, to see whether a delta sets every flag (an unmapped path does). It reads the landed-dir rule (and the windows_guard
# flag it sets) from the added files of the BASE_SHA range (install_del, from its deleted ones), not the guard-inputs.txt pass; a records-only skip never applies.
set -u
JOBS="checks_windows checks_windows_merge checks_windows_rest checks_windows_sweep checks_macos shell_macos pointer_windows"
LINTS="lint_red_run lint_plan_refuter lint_ruling_kind lint_comment_narration"
DOCS="doc_decisions doc_rules doc_skills doc_agents doc_glossary doc_map doc_other doc_any"
ALL="$JOBS checks_guard code mods guard sweep shoot $LINTS $DOCS"
# The test flags: the job and suite flags. A run with none of them on is a records-only short run (records_only_short_run, below).
TESTS="$JOBS checks_guard code mods guard sweep shoot windows_guard"
range=""
[ "${EVENT:-}" = pull_request ] && [ -n "${BASE_SHA:-}" ] && range="$BASE_SHA...HEAD"
# A push scopes only from a proven base (push-skip's base output), a merge queue run from its group's base_sha: a full 40-hex sha that names
# a commit, is an ancestor of HEAD and is not HEAD. Any other BASE_SHA (empty, short, symbolic, not an ancestor, HEAD itself) leaves the
# range empty, so every flag stays on. A group's base_sha is, for a later queue entry, the head of the group ahead of it, so its diff leaves
# out the entries ahead. That is safe only while the queue ruleset groups ALLGREEN (each group's own run must pass). This base is a diff base only: it is never GREEN_HEAD, so it cannot set the records-only skip.
# A schedule and a dispatch never scope.
if { [ "${EVENT:-}" = push ] || [ "${EVENT:-}" = merge_group ]; } && [[ "${BASE_SHA:-}" =~ ^[0-9a-f]{40}$ ]] && git cat-file -e "$BASE_SHA^{commit}" 2>/dev/null &&
   git merge-base --is-ancestor "$BASE_SHA" HEAD 2>/dev/null && [ "$(git rev-parse "$BASE_SHA^{commit}" 2>/dev/null)" != "$(git rev-parse HEAD 2>/dev/null)" ]; then
  range="$BASE_SHA...HEAD"
fi
on=" "
whole_read=0
selector_changed=0
unmapped=0
# narrowed: the diff holds this script or the workflow, on a run that may narrow them (narrow_ok: a queue or push run with a proven base).
narrow_ok=0
narrowed=0
workflow_changed=0
[ -z "${SCOPE_FILES:-}" ] && [ -n "$range" ] && { [ "${EVENT:-}" = push ] || [ "${EVENT:-}" = merge_group ]; } && narrow_ok=1
root="$(dirname "${BASH_SOURCE[0]}")/../.."
# --no-renames lists the old path of a rename too, so a move out of a mapped path counts.
if [ -n "${SCOPE_FILES:-}" ]; then
  files=$SCOPE_FILES
elif { [ "${EVENT:-}" = pull_request ] || [ "${EVENT:-}" = push ] || [ "${EVENT:-}" = merge_group ]; } && [ -n "$range" ] && files=$(git diff --name-only --no-renames "$range" 2>/dev/null) && [ -n "$files" ]; then
  :
else
  files=""
fi
install_del=0
if [ -n "$files" ]; then
  W=checks_windows M=checks_windows_merge R=checks_windows_rest Z=checks_windows_sweep X=checks_macos S=shell_macos P=pointer_windows
  # The guard set's files come from hooks/guard-set.txt, one name per line (the one list: install.sh reads it too). An
  # unreadable or empty list turns everything on, as landed-dirs.txt does below.
  gset=$(tr -d '\r' < hooks/guard-set.txt 2>/dev/null | sed 's/#.*//; s/[[:space:]]//g' | grep -v '^$')
  [ -n "$gset" ] || on="$on $ALL "
  while IFS= read -r f; do
    # gk is the path the first case reads: a file the list names reads as hooks/guard.py, so it takes the guard arm's flags.
    gk=$f
    while IFS= read -r g; do
      # shellcheck disable=SC2254  # the list's names are the case patterns
      case "$f" in hooks/$g) gk=hooks/guard.py; break ;; esac
    done <<< "$gset"
    # The old-path shim stays in the list for the installers. No sim-test module reads it, so its own arm below sets no $S.
    [ "$f" != hooks/precompact_handoff.py ] || gk=$f
    # The alert's home: mods/git-mail holds a tested copy of its text, so its mod test runs too. The guard set names this file,
    # so its arm below is the guard's.
    [ "$f" != hooks/decision_watch.py ] || on="$on mods "
    case "$gk" in
      # Fail safe: green-head.sh (its line is GREEN_HEAD), queue-scope.sh (its answer turns heavy jobs off) and git settings that change every checkout.
      .github/scripts/green-head.sh|actions/queue-scope/queue-scope.sh|.gitattributes) on="$on $ALL " ;;
      # This script and the workflow: every flag, but on a narrowed run `code`, and for the workflow `guard` and its touched steps (after the loop).
      .github/scripts/ci-scope.sh|.github/workflows/checks.yml)
        if [ "$narrow_ok" = 1 ]; then
          on="$on code "
          narrowed=1
          # The guard suite reads the real workflow (tests/guard), which the selector does not see, so the Linux guard group stays on.
          [ "$f" != .github/workflows/checks.yml ] || { on="$on guard "; workflow_changed=1; }
        else
          on="$on $ALL "
        fi ;;
      # Guard and its installers' inputs: test_guard, the janitor suites and config_watch run guard.py. The guard set's other files
      # are read as hooks/guard.py (gk, from hooks/guard-set.txt, the one list); an edit to that list sets the same flags.
      # guard_<family>.py modules are guard.py; guard_test_* is not (it falls to hooks/* below).
      hooks/guard_test_*) on="$on $R $Z $X code guard " ;;
      # The sim-test suite imports the guard family through bin/sim-lease (hooks/guard_load_brake.py and what it imports), so each
      # guard_*.py edit also sets $S: shell_macos names every edit that can change that suite's result.
      hooks/guard.py|hooks/guard_*.py|hooks/guard-set.txt) on="$on $W $R $Z $X $S code guard sweep " ;;
      # No sim-test module reads these files, so $S stays off. janitor/mutate_sweep.py imports mutate_shared.py, which imports select_words.py, so sweep stays on.
      hooks/mutate_shared.py|hooks/select_words.py|hooks/precompact_handoff.py) on="$on $W $R $Z $X code guard sweep " ;;
      # settings.json: the same jobs, plus merge/test_cloud_allow.py (RepoMergeRules reads it).
      settings.json) on="$on $M $W $R $Z $X code guard sweep " ;;
      landed-dirs.txt) on="$on $W $R $Z $X $S code guard " ;;
      # tests/guard/*: section files of hooks/test_guard.py, so the same flags (not under hooks/, so no shell_macos).
      hooks/test_guard.py|hooks/mutate_guard.py|tests/guard/*) on="$on $W $X code guard " ;;
      # The run-folder helper: hooks/test_guard.py imports it, so the same flags.
      lint/_test_temp.py) on="$on $W $X code guard " ;;
      # install.sh and session_start.sh: the checkout-detection suite and test_guard read them.
      hooks/test_install_src.sh|hooks/test_install_windows.sh) on="$on $W $X $S code guard " ;;
      # install.sh: also read by merge/test_cloud_allow.py (CloudAllow reads its settings step).
      install.sh) on="$on $M $W $X $S code guard " ;;
      hooks/session_start.sh) on="$on $W $R $Z $X $S code guard " ;;
      hooks/test_mutate_shared.py|hooks/test_mutate_report.py|hooks/test_mutate_js.py|hooks/test_mutate_replay.py|hooks/test_mutate_ci.py|hooks/mutate_js.mjs) on="$on code guard " ;;
      # Hook modules and suites that run on the rest and macOS jobs.
      # guard_log_report.py: decision_watch imports it at run time, as it does _transcript.py.
      # _clause.py and search_claims.py: report_guard.py imports them, and test_clause.py is _clause.py's suite.
      hooks/*|lint/_transcript.py|lint/_clause.py|lint/search_claims.py|lint/test_clause.py|lint/guard_log_report.py|lint/ste_lint.py|lint/swift_scan.py|lint/ui_suffixes.py|lint/label_once.py|lint/report_guard.py|lint/ruling_census.py|lint/test_report_guard.py|lint/test_report_guard_route.py|lint/test_report_guard_stamped.py|lint/test_report_guard_landing.py|lint/test_report_guard_notification.py|lint/test_report_guard_remedy.py|lint/test_report_guard_refusal.py|lint/test_report_guard_handoff.py|lint/test_report_guard_cannot.py|lint/test_report_guard_review.py|lint/test_ruling_census.py|lint/check_unknown_reads_contract.py)
        on="$on $R $Z $X code guard "; case "$f" in lint/_transcript.py|lint/guard_log_report.py) on="$on $M " ;; esac ;;
      # hooks/ci_wake.py imports the workflow reader, so the guard suite reads it.
      lint/workflow_steps.py) on="$on code guard " ;;
      # bin/claude-janitor: test_install_src reads it.
      bin/claude-janitor) on="$on $W $S $R $Z $X code guard sweep " ;;
      janitor/*) on="$on $R $Z $X code sweep " ;;
      # bin/verdict: the guard suite's copied tree holds it (hooks/mutate_shared.py guard_tree).
      bin/verdict) on="$on $R $Z $X code guard " ;;
      bin/verdict.cmd|lint/test_verdict.py) on="$on $R $Z $X code " ;;
      # The fixture copy helpers: suites in every job copy the repo's modules through them.
      testing/tracked_tree.py|testing/tracked_tree.sh|testing/TrackedTree.ps1|testing/SharedRead.ps1) on="$on $ALL " ;;
      # The shard switch: janitor/test_sweep.py, the merge/ shard suites, lint/test_report_guard.py, hooks/test_guard.py and hooks/test_session_start.py import it.
      testing/shards.py) on="$on $M $R $Z $X code guard sweep " ;;
      # The test-run signing opt-out helper: suites in every job import it.
      lint/_test_git.py|lint/_test_git.sh|lint/_test_git.mjs) on="$on $ALL " ;;
      bin/ci-job) on="$on code " ;;
      # The forked-child harness that both lint/test_ios_ship.sh and lint/test_sim_test.sh source, so it takes the flags of both suites
      # (one line: the two arms below set the same ones).
      lint/_test_forked.sh) on="$on $S code " ;;
      # bin/ios-ship: macOS only. Its suite runs in the shell-macos job under /bin/bash 3.2 and in shell-macos-2 under bash on PATH.
      bin/ios-ship|lint/test_ios_ship.sh) on="$on $S code " ;;
      # bin/sim-test: the script is macOS only, like bin/ios-ship, but its suite fakes every macOS tool. The suite runs in the shell-macos and
      # shell-macos-2 jobs, and in the ubuntu job checks-rest on a pull request (checks.yml, "sim-test fixture suite"). It runs the real bin/sim-lease
      # beside the script, so an edit to bin/sim-lease turns the same jobs on. bin/sim-lease is also a guard-suite read file
      # (GUARD_READ_FILES in hooks/mutate_guard.py), so it sets `guard` too.
      bin/sim-test|lint/test_sim_test.sh) on="$on $S code " ;;
      bin/sim-lease) on="$on $S code guard " ;;
      # bin/duo-fold: macOS only (bash 3.2 script for the iPhone Duo). Its suite runs in the shell-macos and shell-macos-2 jobs.
      bin/duo-fold|lint/test_duo_fold.sh) on="$on $S code " ;;
      # bin/compile-queue: the compile queue's launcher; macOS only, and sim-test and ios-ship call it, so their job runs too.
      bin/compile-queue) on="$on $S code " ;;
      # bin/shoot: its suite installs Playwright and Chromium, so only these paths run it.
      bin/shoot|lint/test_shoot.mjs|testing/skip-locally-fail-in-ci.mjs|testing/shards.mjs|testing/page_session_role_sort.test.mjs) on="$on code shoot " ;;
      # actions/playwright-setup has eight callers: checks-shoot (shoot or checks_guard), the two page suite jobs (shoot), checks-guard, its shards 2 to 4 and checks-fixtureless (checks_guard). Each guard job also
      # install the Playwright that .github/shoot pins (package-dir), so that dir takes this arm too. Set checks_guard
      # directly: the guard flag would also start the guard suites, which this action does not touch. A .md edit runs none of these jobs.
      actions/playwright-setup/*.md) ;;
      actions/playwright-setup/*|.github/shoot/*) on="$on code shoot checks_guard " ;;
      # merge.py: guard.py loads it; so does each merge/merge_<family>.py, which merge.py loads at its end (decision merge-split-by-family). layout.json: guard.py reads it; layout.py: ste_lint.py and hook_catalog.py (merge.py) import it.
      # check_silent_undo.py: merge.py imports it.
      merge/merge.py|merge/merge_*.py) on="$on $M $W $X code guard " ;;
      lint/layout.json|lint/layout.py) on="$on $M $R $Z $W $X code guard " ;;
      lint/check_silent_undo.py) on="$on $M code " ;;
      # children.py: the guard and merge/merge_role.py import it. One arm sets every flag of a guard import, so the long lists below do not name it.
      lint/children.py) on="$on $M $S code guard checks_guard shoot " ;;
      merge/*|bin/merge|bin/merge.cmd|.github/stamp.json) on="$on $M $S code " ;;
      actions/stamp/*.md) ;;
      actions/stamp/*) on="$on $R $Z $X $M code " ;;
      # Mod tests: the mod-tests.sh step in checks, checks-windows and checks-macos reads mods/.
      # A non-.md path also sets `code`: the whole-tree readers (retired names, retired repo, glossary, hook catalog) run on `code` or a doc flag.
      mods/*) on="$on $W $X mods "; case "$f" in *.md) ;; *) on="$on code " ;; esac ;;
      install.ps1|install-bin-eol.test.ps1|install-set.test.ps1|install-thin-start.test.ps1) on="$on $P code " ;;
      # The selector picks lint/test_hook_platform_exit.py for this file, and that suite runs in checks-macos, so
      # lint/test_scope_differential.py refuses a drop of checks_macos here.
      lint/test_scanner_traps.mjs) on="$on $W $X mods code " ;;
      # .gitignore: skills/plain-english-map/tests/typescript-home.test.mjs reads it, so it runs the mod step. `code` stays for the lints.
      .gitignore) on="$on $W $X mods code " ;;
      # bin/rm: the shim imports hooks/guard_rm_var.py (hooks/* above); it runs on posix jobs.
      # bin/gh: the shim runs hooks/gh_app.py (hooks/* above) on posix jobs; its suite takes the stub helpers of lint/test_rm_shim.py.
      bin/rm|lint/test_rm_shim.py|bin/gh|lint/test_gh_shim.py) on="$on $X code " ;;
      # The CI alarm's events and clear rule: GUARD_READ_FILES (hooks/mutate_guard.py) lists them, so the guard suite reads them;
      # merge/merge.py reads both, and merge/test_merge.py imports it, so it sets checks_windows_merge, which runs that suite.
      actions/ci-alarm/events.json|actions/ci-alarm/clear_rule.py) on="$on $M code guard " ;;
      # The alarm's own workflow: the checks job runs actions/ci-alarm/test_action.sh under `code`, and that suite reads this file.
      .github/workflows/full-run-alarm.yml) on="$on code " ;;
      # actions/touched-tests: its suite has Windows-only cases, run in checks-windows-rest-2.
      actions/touched-tests/action.yml|actions/touched-tests/*.py) on="$on $R $Z code " ;;
      # Linux `checks` job only: the lints and opt-in templates.
      actions/*|githooks/*|testing/*|lint/*|.github/dependabot.yml) on="$on code " ;;
      # Map skill .md files: its tests read them, so this arm turns on `mods` before the *.md arm.
      skills/plain-english-map/*.md) on="$on $W $X mods " ;;
      # Docs: nothing runs on them but the lints in `checks`. (hooks/*.md, the precompact prompt, matches hooks/* above.)
      *.md) ;;
      # The lane touched-tests timing list: the guard suite reads it (GUARD_READ_FILES, hooks/mutate_guard.py). The runner,
      # touched-tests.py, takes no arm: product code loads it by path, which the selector cannot see, so it falls to `*)`.
      .github/scripts/suite-seconds.json) on="$on code guard " ;;
      # tests/guard reads the workflow; merge/test_merge.py reads the guard inputs list.
      .github/workflows/lane-touched-tests.yml|.github/guard-inputs.txt) on="$on $M code guard " ;;
      # Read in the Linux jobs only: lint/test_cancel_on_close.py. nightly-skip.py takes no arm: actions/push-skip/push-skip.py
      # loads it by path, which the selector cannot see, so it falls to `*)`.
      .github/workflows/cancel-on-close.yml) on="$on code " ;;
      # hooks/test_nowindow.py names it.
      .github/scripts/cancel_closed_pr_runs.py) on="$on $R $Z code " ;;
      # Run by the checks job's "Pending red run check"; lint/test_check_red_run.py reads it. doc_glossary stays on: no step is gated
      # on it, so no Scope-narrow trailer could prove its drop (lint/test_scope_differential.py). The sweep flag stays on: the trailer
      # that declares its drop names a step checks.yml lacks, and each covering trailer is proven, so a second one cannot replace it.
      .github/scripts/pending-red-runs.py) on="$on $Z code doc_glossary " ;;
      # The hooks suites and tests/guard import it.
      tests/lift_line.py) on="$on $W $R $Z $X code guard " ;;
      # Its own suites, in skills/project-ops/tests/.
      skills/project-ops/*) on="$on code " ;;
      # The page suites run in the browser jobs (shoot), and tests/guard copies page files.
      # These also have readers in the checks-windows-rest suites (hooks/ tests load or read them).
      skills/waiting-page/page.html|skills/waiting-page/tests/placement_cases.json) on="$on $R code shoot guard " ;;
      # These also reach janitor/sweep.py's suites: sweep.py loads export_page.py, which imports splice.py and page_check.py. export_page.py also loads stale_pages.py lazily (its parse_utc import) and view.py lazily (the view it writes).
      skills/waiting-page/splice.py|skills/waiting-page/export_page.py|skills/waiting-page/session_lists.py|skills/waiting-page/page_check.py|skills/waiting-page/stale_pages.py|skills/waiting-page/view.py) on="$on $R $Z code shoot guard sweep " ;;
      skills/waiting-page/*) on="$on code shoot guard " ;;
      # actions/ste-lint/test_action.py runs the shim.
      bin/ste-changed|bin/ste-changed.cmd) on="$on code " ;;
      *) on="$on $ALL " ;;
    esac
    # The sim-test suite runs bin/sim-lease, which loads hooks/guard_load_brake.py and so some hooks modules (the closure
    # lint/test_ci_scope.py walks as SIM_SUITE_ROOTS, plus config_watch.py and launch_guard.py, SHELL_MACOS_SUITE_FILES). It runs in
    # checks-rest on pull requests (step "sim-test fixture suite") and in shell-macos and shell-macos-2. Each hooks/ file it reads sets $S,
    # in the list below, not by a hooks/* arm: that would start the suite for modules it never reads. cc_compaction_baseline.json is read at run
    # time by a module the suite reads. The guard family (hooks/guard.py, guard_*.py, guard-set.txt) and every file hooks/guard-set.txt
    # names, except the old-path shim, take $S in the guard arm above, so the list holds only the files outside that manifest. The walk fails on a file missing
    # here or in the manifest, and on a module outside both that sets $S.
    case "$f" in
      hooks/compile_queue.py|hooks/config_watch.py|hooks/launch_guard.py|hooks/sim_boot_record.py|hooks/cc_compaction_baseline.json) on="$on $S " ;;
    esac
    # The sim-test suite also reads these lint/, janitor/ and skills/waiting-page/ files (the closure lint/test_ci_scope.py walks as
    # SIM_SUITE_ROOTS follows those folders too), so each also sets $S. A second case, so the flags each path sets above stay as they
    # are. An explicit list, not a folder glob: those folders hold files the suite never reads. The walk fails on a file missing here.
    case "$f" in
      skills/waiting-page/export_page.py|skills/waiting-page/session_lists.py|skills/waiting-page/page_check.py|skills/waiting-page/splice.py|skills/waiting-page/stale_pages.py|skills/waiting-page/view.py) on="$on $S " ;;
      janitor/sweep.py|janitor/temp_sweep.py|lint/_clause.py|lint/_guard_sections.py|lint/_transcript.py|lint/stale_cites.py|lint/check_debt_retire.py|lint/check_record_slugs.py|lint/check_plan_refuter.py|lint/check_red_run.py|lint/check_comment_narration.py|lint/swift_scan.py|lint/comment_only.py|lint/diff_moves.py|lint/check_silent_undo.py|lint/check_skill_model_rows.py|lint/guard_log_report.py|lint/hook_catalog.py|lint/layout.py|lint/pace_numbers.py|lint/report_guard.py|lint/rule_audit.py|lint/ruled_store.py|lint/search_claims.py|lint/workflow_steps.py) on="$on $S " ;;
    esac
    # Bandaid: the long row's flags in its own case, because an edit in or beside that row clashes with other open PRs.
    case "$f" in
      .github/scripts/pending-red-runs.py) on="$on $M $R guard windows_guard " ;;
    esac
    # Some suites read every non-test .py file of the checkout, so a .py file the table above takes off `*)` also sets the flags
    # that start their steps. A case of its own: the flags each path sets above stay as they are, and a non-.py path of a shared
    # arm gains nothing. lint/test_ci_scope.py (DerivedRows) fails on a file missing here.
    case "$f" in
      .github/scripts/cancel_closed_pr_runs.py|skills/project-ops/scripts/brief_from_step.py|skills/project-ops/scripts/check_handoff.py|skills/project-ops/scripts/count_handoffs.py|skills/project-ops/scripts/protect.py|skills/project-ops/scripts/scaffold.py|skills/waiting-page/export_page.py|skills/waiting-page/session_lists.py|skills/waiting-page/page_check.py|skills/waiting-page/page_grant.py|skills/waiting-page/question_source.py|skills/waiting-page/splice.py|skills/waiting-page/stale_pages.py|skills/waiting-page/store_write.py|skills/waiting-page/view.py) on="$on $M $R guard windows_guard " ;;
    esac
    # shoot also covers the files the waiting page export suite (skills/waiting-page/test_export_page.py) imports, lazy
    # imports included: page_check.py reaches the guard family (guard_merge.py imports ci_wake.py, which lazy-imports lint/workflow_steps.py; lint/check_red_run.py, which imports lint/comment_only.py, which imports lint/check_comment_narration.py and lint/diff_moves.py, and, lazily, lint/check_silent_undo.py, which lazy-imports lint/check_debt_retire.py; guard_stream.py imports merge_options.py; guard_search_claim.py lazy-imports lint/check_plan_refuter.py and lint/pace_numbers.py; guard_merge.py lazy-imports lint/hook_catalog.py, which imports lint/check_skill_model_rows.py; stall_watch.py lazy-imports session_state.py), question_form.py, _nowindow.py, report_guard.py and its lint/_clause.py and lint/search_claims.py;
    # the suite's run folder is lint/_test_temp.py; layout.artifacts reads lint/layout.json at run time; SKILL.md and every file in reference/ hold the steps it and the page suite read. This is a second case, so the
    # flags each path sets above stay as they are, and guard_test_* (not imported) stays out. Chosen over one arm
    # (hooks/*.py, lint/*.py): that would start the browser job on every hook and lint edit, 88 + 94 files, most of
    # which the suite never reads, and the control cases pin hooks/mutate_shared.py and hooks/config_watch.py off.
    # The list cannot drift silently: lint/test_ci_scope.py walks the suite's imports and fails on a file missing here.
    # The cost per start: the suite ran 57 s, the browser install adds to it, and the job
    # runs beside the others on its own runner, so it adds billed minutes and no wall time (the job has no time cap).
    case "$f" in
      # The message hook loads title_status.py, so the export suite reaches it.
      hooks/title_status.py) on="$on shoot " ;;
      # The guard loads compile_queue.py, so the export suite reaches it.
      hooks/compile_queue.py) on="$on shoot " ;;
      # The message hook loads clean_forward.py, so the export suite reaches it.
      hooks/clean_forward.py) on="$on shoot " ;;
      # The message hook loads follow_main.py, so the export suite reaches it.
      hooks/follow_main.py) on="$on shoot " ;;
      hooks/guard_test_*) ;;
      hooks/guard.py|hooks/guard_*.py|hooks/git_reads.py|hooks/cmdline_chunks.py|hooks/own_session.py|hooks/swlshiv_precompaction.py|hooks/handoff_extract.py|hooks/handoff_facts.py|hooks/shared_names.py|hooks/question_form.py|hooks/_nowindow.py|lint/report_guard.py|lint/_clause.py|lint/search_claims.py|lint/check_red_run.py|lint/check_comment_narration.py|lint/swift_scan.py|lint/comment_only.py|lint/diff_moves.py|lint/check_plan_refuter.py|lint/pace_numbers.py|lint/check_silent_undo.py|lint/check_debt_retire.py|lint/layout.py|lint/layout.json|lint/_test_temp.py|skills/waiting-page/SKILL.md|skills/waiting-page/reference/*|skills/waiting-page/export_page.py|skills/waiting-page/session_lists.py|hooks/answered_claims.py|hooks/call_judge.py|hooks/ci_wake.py|hooks/file_lock.py|hooks/required_check.py|hooks/decision_watch.py|hooks/feedback_guard.py|hooks/local_time.py|hooks/cap_deadline.py|hooks/override.py|hooks/proc_env.py|hooks/privacy_stance.py|hooks/reply_judge.py|hooks/reread_check.py|hooks/route_match.py|hooks/ruling_home.py|janitor/sweep.py|janitor/temp_sweep.py|lint/_transcript.py|lint/guard_log_report.py|lint/rule_audit.py|lint/ruled_store.py|hooks/mail.py|hooks/merge_options.py|hooks/agent_brief.py|lint/check_record_slugs.py|lint/_guard_sections.py|lint/hook_catalog.py|lint/check_skill_model_rows.py|hooks/stall_watch.py|hooks/session_state.py|hooks/git_bash.py|hooks/stale_install.py|hooks/ci_wait_cap.py|hooks/ci_wait_cap.json|hooks/wait_common.py|hooks/utf8_streams.py|hooks/hook_text.py|hooks/cut_list.py|hooks/limits.py|hooks/limits.json|hooks/lease.py|hooks/blind_brief.py|hooks/send_text.py|lint/stale_cites.py|hooks/tree_export.py|lint/workflow_steps.py) on="$on shoot " ;;
    esac
    # The four pull-request lint steps of the `checks` job. This is a third case, so the flags each path sets above stay as
    # they are. A path the table above does not name has set every flag already (the `*)` arm).
    case "$f" in
      *.md)
        # check_red_run.py judges a .md under a test folder as a test path (hooks/guard.py is_test_rel: TEST_DIRS, an Xcode `*Tests`
        # folder, a `.spec.` name). nocasematch: is_test_rel lowercases a name before it compares.
        shopt -s nocasematch
        case "/$f" in */tests/*|*/test/*|*/__tests__/*|*/testdata/*|*/__snapshots__/*|*/test_support/*|*/testing/*|*.spec.*) on="$on lint_red_run " ;; esac
        shopt -u nocasematch
        case "/$f" in */[A-Z]*Tests/*) on="$on lint_red_run " ;; esac
        case "$f" in
          docs/decisions/*) on="$on lint_ruling_kind " ;;
          docs/plans/*) on="$on lint_plan_refuter " ;;
          CLAUDE.md|output-styles/shiv-stylisms.md) on="$on lint_ruling_kind " ;;
        esac ;;
      # The lints find the plans and decisions folders through layout.py, layout.json and the extras file.
      lint/layout.py|lint/layout.json|.claude/layout-extras.json) on="$on $LINTS " ;;
      # check_plan_refuter.py imports guard_core.py (REFUTER_ROLE), which imports git_reads.py and shared_names.py; _nowindow.py runs its git.
      # The guard family and its two shared modules take one flag set (the guard-sibling cases pin it), so hooks/guard.py and every guard_<family>.py carry it too.
      hooks/guard_test_*) on="$on lint_red_run lint_comment_narration " ;;
      hooks/guard.py|hooks/guard_*.py|hooks/git_reads.py|hooks/shared_names.py|hooks/_nowindow.py|hooks/utf8_streams.py) on="$on lint_red_run lint_comment_narration lint_plan_refuter " ;;
      lint/check_plan_refuter.py) on="$on lint_red_run lint_comment_narration lint_plan_refuter " ;;
      lint/check_ruling_kind.py) on="$on lint_red_run lint_comment_narration lint_ruling_kind " ;;
      # Every other path that is not .md: the red-run check and the narration check read it.
      *) on="$on lint_red_run lint_comment_narration " ;;
    esac
    # The doc groups: one doc_<group> flag per group of .md paths, read by the steps that read a .md file (lint/test_checks_step_scope.py
    # DOC_STEPS). This is a fourth case, so the flags each path sets above stay as they are. No doc flag turns a job on. Every .md sets
    # doc_any; a path no group arm names sets doc_any only. An empty arm keeps a nested path out of its parent's group (bash's `*` matches `/`).
    # A name in upper-case .MD takes the catch-all arm above, which sets every flag. A path that is not .md sets no doc flag.
    case "$f" in
      *.md)
        on="$on doc_any "
        case "$f" in
          docs/decisions/*) on="$on doc_decisions " ;;
          CLAUDE.md|.claude/CLAUDE.md|output-styles/*) on="$on doc_rules " ;;
          skills/*) on="$on doc_skills " ;;
          agents/*/*.md) ;;
          agents/*.md) on="$on doc_agents " ;;
          GLOSSARY.md|README.md) on="$on doc_glossary " ;;
          docs/map/*) on="$on doc_map " ;;
          docs/*) on="$on doc_other " ;;
          mods/*/*/*.md) ;;
          mods/*/README.md) on="$on doc_other " ;;
        esac ;;
    esac
    # The files the guard suite reads under the GUARD_READ_FOLDERS folders (hooks/mutate_guard.py): the import closure of its entry points
    # plus TRACED_READS. Each sets `guard` and `checks_guard` (a .md file sets no `code`, which the checks_guard line below needs) and keeps the flags the table above gave it, so this is a fifth case, not a rule for the folders:
    # a folder rule would start the guard suite on files it never opens. The GUARD_READ_FILES entries set `guard` in their own arms above.
    # The list cannot drift silently: lint/test_guard_inputs.py (guard_read_paths) computes it and fails on a file missing here.
    case "$f" in
      # The guard suite reads the real agents folder (hooks/guard.py role_agent_keys): a top-level agents file turns the guard on, so a new one needs no edit here. The empty nested arm comes first because bash's `*` matches `/`.
      agents/*/*.md) ;;
      agents/*.md) on="$on guard checks_guard " ;;
      bin/sim-test|docs/children.txt|docs/decisions/agent-model-cap.md|merge/install_from_main.sh|janitor/sweep.py|janitor/temp_sweep.py|lint/_guard_sections.py|lint/check_debt_retire.py|lint/check_record_slugs.py|lint/check_plan_refuter.py|lint/check_red_run.py|lint/check_comment_narration.py|lint/swift_scan.py|lint/comment_only.py|lint/diff_moves.py|lint/check_silent_undo.py|lint/check_skill_model_rows.py|lint/hook_catalog.py|lint/pace_numbers.py|lint/rule_audit.py|lint/ruled_store.py|lint/stale_cites.py|skills/impeccable/SKILL.md|testing/shallow_clone.py) on="$on guard checks_guard " ;;
    esac
    # The selector (hooks/mutate_guard.py, which the suites output below runs) and the files it loads at import time, at any depth. A change to one can change
    # what the selector picks, so the run trusts none of its picks (suites=all). A sixth case: the flags each path sets above stay as they are.
    # The list cannot drift silently: lint/test_ci_scope.py (SuitesOutput) walks the selector's import-time imports and fails on a file missing here.
    # Not walked: a lazy (function-level) import in a closure module other than hooks/mutate_guard.py, whose own lazy imports are walked.
    # None is on the path of lint_suites_main today. hooks/cut_list.py (lazy in hooks/mutate_shared.py) and hooks/git_bash.py (lazy in hooks/_nowindow.py)
    # are two such files: they stay as extras, outside the walk. Each still forces all suites.
    case "$f" in
      hooks/mutate_guard.py|hooks/mutate_shared.py|hooks/select_words.py|hooks/_nowindow.py|hooks/cut_list.py|hooks/git_bash.py|hooks/tree_export.py|hooks/utf8_streams.py|lint/rule_audit.py|testing/tracked_tree.py|hooks/pin_files.py) selector_changed=1 ;;
    esac
    # The selector maps a .py path to the suites that test it. It also picks a suite that names a changed file's basename in a path it opens,
    # copies or runs, or that matches it by a glob read. It can miss a data file that product code reads and no suite names, so a code run that
    # changes any other path runs every suite, but for a .md record under docs/: a suite that lists a folder is in WHOLE_TREE_SUITES (a records-only
    # queue run keeps each one that a record can turn red, see the suites block below), and a doc step also runs on its doc flag, unless the suites list leaves its record-free suite out. The first arm (this script and the workflow) runs every suite. The second arm's records run every suite too: a suite reads each under a name it builds at run time, or
    # product code reads it with no proof that each reader is picked.
    case "$f" in
      .github/scripts/ci-scope.sh|.github/workflows/checks.yml) unmapped=1 ;;
      docs/decisions/agent-model-cap.md|docs/decisions/session-tiers.md|docs/decisions/standing-merge-grant.md|docs/decisions/auto-mode-owner-acts.md|docs/debts/windows-merge-dead-pid-trees.md) unmapped=1 ;; # glossary-ok: the records' file names
      *.py|docs/*.md) ;;
      *) unmapped=1 ;;
    esac
  done <<< "$files"
  # SCOPE_FILES (the header) skips the guard-inputs pass below, which reads every changed path of the range, and keeps the landed-dir read.
  if [ -z "${SCOPE_FILES:-}" ]; then
  # windows_guard has its own pass: the case table above skips a .md path, and an input such as agents/builder.md is one. The list is
  # .github/guard-inputs.txt (the one list); an unreadable or empty list turns the flag on.
  globs=$(sed 's/#.*//; s/[[:space:]]//g' .github/guard-inputs.txt 2>/dev/null | grep -v '^$')
  # The pass reads the diff NUL-separated: git quotes a non-ASCII name in the newline form, and the quoted text matches no glob.
  # A second read that gives no path (a failed read) turns the flag on.
  if [ -z "$globs" ]; then
    on="$on windows_guard "
  else
    n=0
    while IFS= read -r -d '' f; do
      n=$((n + 1))
      case "$f" in
        .github/guard-inputs.txt|.github/scripts/green-head.sh|actions/queue-scope/queue-scope.sh|.gitattributes) on="$on windows_guard "; continue ;;
        .github/scripts/ci-scope.sh|.github/workflows/checks.yml) [ "$narrow_ok" = 1 ] || { on="$on windows_guard "; continue; } ;;
      esac
      while IFS= read -r g; do
        # shellcheck disable=SC2254  # the list's globs are the case patterns
        case "$f" in $g) on="$on windows_guard "; break ;; esac
      done <<< "$globs"
    done < <(git diff --name-only --no-renames -z "$range" 2>/dev/null)
    [ "$n" -gt 0 ] || on="$on windows_guard "
  fi
  fi
  # A new file under a landed dir (landed-dirs.txt, the one list) changes what test_install_src and
  # the guard suite see. A deleted one changes only what test_install_src tars, so it sets install_del, which the install_pr rule reads and no other flag does.
  # An unreadable or empty list turns everything on. In SCOPE_FILES mode the added names come from the same range read
  # (the delta's commits: bin/ci-job passes EVENT and BASE_SHA); a range that does not read turns everything on, and whole_read stays 0,
  # since the records-only skip never applies there.
  dirs=$(sed 's/#.*//; s/[[:space:]]//g; s#/$##' landed-dirs.txt 2>/dev/null | grep -v '^$' | paste -sd'|' -)
  if [ -z "$dirs" ]; then
    on="$on $ALL windows_guard "
  else
    if [ -n "${SCOPE_FILES:-}" ]; then
      # One NUL-separated read serves the add flags and install_del, so the carry adds one git start. --name-status gives each name its letter:
      # the output alternates letter and name, and awk splits it by that.
      if ad=$(set -o pipefail; git diff --name-status --diff-filter=AD --no-renames -z "$range" 2>/dev/null | tr '\0' '\n'); then
        added=$(awk 'NR % 2 { s = $0; next } s == "A"' <<< "$ad")
        deleted=$(awk 'NR % 2 { s = $0; next } s == "D"' <<< "$ad")
        grep -Eq "^($dirs)/" <<< "$added" && on="$on $W $S code guard windows_guard "
        grep -Eq "^($dirs)/" <<< "$deleted" && install_del=1
      else
        on="$on $ALL windows_guard "
        install_del=1
      fi
    elif added=$(git diff --name-only --diff-filter=A --no-renames "$range" 2>/dev/null); then
      whole_read=1
      grep -Eq "^($dirs)/" <<< "$added" && on="$on $W $S code guard windows_guard "
      # windows_guard and install_del read the names NUL-separated, in one read: the newline form quotes a non-ASCII name, which matches no
      # landed dir. A failed read turns both on.
      if ad=$(set -o pipefail; git diff --name-status --diff-filter=AD --no-renames -z "$range" 2>/dev/null | tr '\0' '\n'); then
        added_z=$(awk 'NR % 2 { s = $0; next } s == "A"' <<< "$ad")
        deleted=$(awk 'NR % 2 { s = $0; next } s == "D"' <<< "$ad")
        grep -Eq "^($dirs)/" <<< "$added_z" && on="$on windows_guard "
        grep -Eq "^($dirs)/" <<< "$deleted" && install_del=1
      else
        on="$on windows_guard "
        install_del=1
      fi
    else
      on="$on $ALL windows_guard "
      install_del=1
    fi
  fi
else
  on=" $ALL windows_guard "
fi
# A narrowed run. A changed selector judges its own picks, and a changed reader its own reading of the workflow: every flag then.
if [ "$narrowed" = 1 ]; then
  if [ "$selector_changed" = 1 ] || { [ "$workflow_changed" = 1 ] && grep -qx 'lint/workflow_steps.py' <<< "$files"; }; then
    on="$on $ALL windows_guard "
  elif [ "$workflow_changed" = 1 ]; then
    # The reader runs under the hang stop. A failed or hung reader turns every flag on.
    if touched=$(python3 -I -c '
import os, subprocess, sys
root, base, event, names, on = sys.argv[1:]
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(root, "hooks"))
import _nowindow
reader = os.path.join(root, "lint", "workflow_steps.py")
code, found, stopped = _nowindow.run_until_hang([sys.executable, "-I", reader, "touched", base, event, names, on],
                                                _nowindow.hang_seconds_default(), stdin=subprocess.DEVNULL)
if stopped or code != 0:
    sys.exit(3)
sys.stdout.reconfigure(newline=chr(10))
print(" ".join(found.split()))
' "$root" "$BASE_SHA" "${EVENT:-}" "$ALL windows_guard" "$on" 2>/dev/null); then
      echo "CI scope: the touched workflow steps add: ${touched:-nothing}"
      on="$on $touched "
    else
      echo "CI scope: the touched workflow steps cannot be read, so every flag is on"
      on="$on $ALL windows_guard "
    fi
  fi
fi
# A close of a debt whose Retire names the whole guard suite starts the guard shards: the Debt retire check takes their result as its proof,
# and runs the suite itself with no proof (lint/check_debt_retire.py closes_guard_suite; decision debt-close-runs-retire).
# Python starts only when the diff deletes, renames or edits a path under docs/debts/. A read that fails counts as such a close.
suite_close=0
case $'\n'"$files" in
  *$'\n'docs/debts/*)
    if [ -z "${SCOPE_FILES:-}" ] && [ -n "$range" ] && [ -n "$(git diff --name-only --no-renames --diff-filter=MDT "$range" -- docs/debts 2>/dev/null)" ]; then
      read_rc=0
      python3 -I -c '
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import check_debt_retire
sys.exit(10 if check_debt_retire.closes_guard_suite(".", sys.argv[2]) else 0)
' "$root/lint" "$BASE_SHA" || read_rc=$?
      if [ "$read_rc" != 0 ]; then
        suite_close=1
        on="$on checks_guard "
        if [ "$read_rc" = 10 ]; then
          echo "CI scope: a debt close names the whole guard suite, so the guard shards run"
        else
          echo "CI scope: the debt closes cannot be read, so the guard shards run"
        fi
      fi
    fi ;;
esac
# checks_guard: the checks-guard job runs the guard suite, which needs both flags (the old step if). The playwright-setup arm above and a
# debt close (above) also set it directly.
checks_guard_rule() {
  case "$on" in *" code "*) case "$on" in *" guard "*) on="$on checks_guard " ;; esac ;; esac
}
checks_guard_rule
# suites: the test suites this run runs, as a space-padded list (" a b "), or `all`. Each suite step of the split jobs reads it in its if:
# (checks.yml: the term names the step's own suite). A push or a merge queue run with a proven base picks, and so does a draft pull request
# (DRAFT=true, whose diff is BASE_SHA...HEAD): the selector (hooks/mutate_guard.py --lint-suites, found by this script's own path) lists the
# suites that test the changed paths (on a push or merge queue run with --queue, which also follows a Python tool with no extension), and the list adds WHOLE_TREE_SUITES, the suites that list the repo's own files (tree and folder
# readers). A push or merge queue run whose every changed path is a record (a .md under docs/decisions/, docs/debts/, docs/notes/ or
# docs/plans/), none of them a record the last case above names, leaves out of those the suites of RECORD_FREE_SUITES, which no record
# can turn red (testing/record_free.py). A pick stays in. Every other case is `all`: a code run whose diff holds a path the selector cannot map (the last case above), a ready pull request, a schedule, a dispatch, SCOPE_FILES mode
# (bin/ci-job makes no picks of its own for this), a run with no readable range, a run whose every flag is on (a path the table does not name, green-head.sh, queue-scope.sh,
# .gitattributes), a change to this script or the workflow (a narrowed run still adds the flags its picks need), a change to the selector or its imports, and a selector that exits non-zero or is ended by the hang stop
# (decision hang-stop; no time limit). A push or merge queue run is also `all`, with every flag on, when a changed .py path has no
# suite (the selector then prints `all`; the guard's section files under tests/guard do not count). The wrapper's own python reads both tuples by `ast`, so it runs no code of the selector.
suites=all
code_unmapped=0
[ "$unmapped" = 0 ] || case "$on" in *" code "*) code_unmapped=1 ;; esac
if [ -z "${SCOPE_FILES:-}" ] && [ -n "$range" ] && [ -n "$files" ] && [ "$selector_changed" = 0 ] && { [ "$code_unmapped" = 0 ] || [ "$narrowed" = 1 ]; } &&
   { [ "${EVENT:-}" = push ] || [ "${EVENT:-}" = merge_group ] || { [ "${EVENT:-}" = pull_request ] && [ "${DRAFT:-}" = true ]; }; }; then
  all_on=1
  for n in $ALL; do case "$on" in *" $n "*) ;; *) all_on=0 ;; esac; done
  if [ "$all_on" = 0 ]; then
    # records_only: 1 when this run may leave the record-free suites out of the whole-tree ones.
    records_only=0
    if [ "$unmapped" = 0 ] && { [ "${EVENT:-}" = push ] || [ "${EVENT:-}" = merge_group ]; }; then
      records_only=1
      while IFS= read -r f; do
        case "$f" in docs/decisions/*.md|docs/debts/*.md|docs/notes/*.md|docs/plans/*.md) ;; *) records_only=0 ;; esac
      done <<< "$files"
    fi
    # The wrapper prints three lines: the flags the picks add, the count of suites left out, then the padded list. It exits 3 when the selector fails (an unreadable
    # selector, a non-zero exit, a hang): then `added=all` turns every flag on, with no suite list printed. On a docs-only diff the deriver
    # does not run, so a selector failure adds no flag and `suites` stays `all` (decision push-skip-on-proven-tree). It runs the selector and the deriver under the hang stop
    # (hooks/_nowindow.py run_until_hang), as bin/ci-job select_suites does.
    # The added flags give each picked suite that no CI step of checks.yml would run one CI step that runs it (lint/workflow_steps.py
    # picked_flags), so a picked suite is not skipped for a flag the table above left off. Only picks count, not the whole-tree suites.
    # They are only added. A deriver that fails or hangs prints `all`: every flag is on, and the list stays as picked. SCOPE_FILES mode
    # makes no picks, so it adds none.
    # No deriver for a diff whose every path is under docs/, so it keeps the table's flags: the selector picks each suite that reads this
    # script for any added file (hooks/mutate_guard.py lint_suites_main), so such a diff would get flags for suites it did not touch.
    deriver="$root/lint/workflow_steps.py"
    grep -qv '^docs/' <<< "$files" || deriver=""
    if picked=$(python3 -I -c '
import ast, os, subprocess, sys
hooks, base, deriver, workflow, event, names, on, records_only = sys.argv[1:]
selector = os.path.join(hooks, "mutate_guard.py")
try:
    sys.dont_write_bytecode = True
    sys.path.insert(0, hooks)
    import _nowindow
    with open(selector, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    whole, free = [], ()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "WHOLE_TREE_SUITES" for t in node.targets):
            whole = list(ast.literal_eval(node.value))
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "RECORD_FREE_SUITES" for t in node.targets):
            # Anything but a plain tuple of strings leaves no suite out.
            try:
                free = ast.literal_eval(node.value)
            except Exception:
                free = ()
            if not (isinstance(free, tuple) and all(isinstance(s, str) for s in free)):
                free = ()
    queue = ["--queue"] if event in ("push", "merge_group") else []
    code, picks, stopped = _nowindow.run_until_hang([sys.executable, selector, "--lint-suites", base] + queue,
                                                    _nowindow.hang_seconds_default(), stdin=subprocess.DEVNULL)
except Exception:
    sys.exit(3)
if stopped or code != 0:
    sys.exit(3)
if picks.split() == ["all"]:
    sys.stdout.reconfigure(newline=chr(10))
    print("every"); print(0); print("all")
    sys.exit(0)
added = ""
if deriver and picks.split():
    try:
        code, found, stopped = _nowindow.run_until_hang([sys.executable, "-I", deriver, workflow, event, names, on, picks],
                                                        _nowindow.hang_seconds_default(), stdin=subprocess.DEVNULL)
    except Exception:
        code, stopped = 1, False
    if stopped or code != 0:
        added = "all"
    else:
        added = " ".join(found.split())
sys.stdout.reconfigure(newline=chr(10))
left = set(free) if records_only == "1" else set()
print(added)
print(len((set(whole) & left) - set(picks.split())))
print(" " + " ".join(sorted(set(picks.split()) | (set(whole) - left))) + " ")
' "$root/hooks" "$BASE_SHA" "$deriver" "$root/.github/workflows/checks.yml" "${EVENT:-}" "$ALL windows_guard" "$on" "$records_only" 2>/dev/null); then
      added=${picked%%$'\n'*}
      rest=${picked#*$'\n'}
      left=${rest%%$'\n'*}
      [ "$code_unmapped" = 1 ] || suites=${rest#*$'\n'}
      [ "$left" = 0 ] || echo "CI scope: a records-only change, so $left record-free suites are left out"
    else
      added=all
    fi
    [ -n "$deriver" ] || [ "$added" = every ] || added=""
    if [ "$added" = every ]; then
      echo "CI scope: no suite covers a changed .py path, so every suite runs"
      added="$ALL windows_guard"
    elif [ "$added" = all ]; then
      echo "CI scope: the picks or their flags cannot be read, so every flag is on"
      added="$ALL windows_guard"
    fi
    if [ -n "$added" ]; then
      echo "CI scope: the picked suites add: $added"
      on="$on $added "
      checks_guard_rule
    fi
  fi
fi
# A records-only change after a fully green head: the earlier head's run proved everything but the lints and the mutation report,
# so only comments moved since. On a pull request the whole PR diff was read above (whole_read). A push has no PR diff to read:
# its GREEN_HEAD is the caller's word, and the ancestor and delta reads below hold it. A schedule, a dispatch and every other case keep
# their flags.
# The delta must hold a path, and each path must be a comment-only .py or .sh file (lint/comment_only.py; never this script, green-head.sh, queue-scope.sh or the files that judge it, listed in the case below: lint/comment_only.py,
# lint/check_comment_narration.py and hooks/_nowindow.py, which would vouch for their own change; the judge also imports
# lint/_guard_sections.py for the section header, and that file is not in the list). An empty delta, any other path,
# an unreadable one or a head that is not an ancestor keeps `on`. A SCOPE_FILES run never skips: it reads no earlier head.
# The delta runs to PR_HEAD, the pull request's own head: HEAD in CI is the merge commit, which also holds every base change since.
# PR_HEAD counts only when it is a full hex sha, a commit, and an ancestor of HEAD; otherwise the delta runs to HEAD.
skip=false
skip_comment=false
delta_ok=false
end=HEAD
if [[ "${PR_HEAD:-}" =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]] && git cat-file -e "$PR_HEAD^{commit}" 2>/dev/null &&
   git merge-base --is-ancestor "$PR_HEAD" HEAD 2>/dev/null; then
  end=$PR_HEAD
fi
if [ -z "${SCOPE_FILES:-}" ] && { [ "$whole_read" = 1 ] || [ "${EVENT:-}" = push ]; } && [[ "${GREEN_HEAD:-}" =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]] &&
   git merge-base --is-ancestor "$GREEN_HEAD" "$end" 2>/dev/null &&
   delta=$(git diff --name-only --no-renames "$GREEN_HEAD" "$end" 2>/dev/null) && [ -n "$delta" ]; then
  delta_ok=true
  set --
  while IFS= read -r f; do
    case "$f" in
      .github/scripts/ci-scope.sh|.github/scripts/green-head.sh|actions/queue-scope/queue-scope.sh|lint/comment_only.py|lint/check_comment_narration.py|lint/swift_scan.py|hooks/_nowindow.py) delta_ok=false ;;
      *.py|*.sh) set -- "$@" "$f"; skip_comment=true ;;
      *) delta_ok=false ;;
    esac
  done <<< "$delta"
  # One read of every code file in the delta: a path that is not comment-only, or a read that fails, keeps `on`.
  if [ "$delta_ok" = true ] && [ "$skip_comment" = true ] && ! python3 "$(dirname "${BASH_SOURCE[0]}")/../../lint/comment_only.py" "$GREEN_HEAD" "$end" "$@" 2>/dev/null; then
    delta_ok=false
  fi
fi
# A debt close that started the guard shards takes no skip: the shards must run.
[ "$suite_close" = 0 ] || delta_ok=false
if [ "$delta_ok" = true ]; then
  kept=" "
  for t in $on; do
    case " $TESTS " in *" $t "*) ;; *) kept="$kept$t " ;; esac
  done
  on="$kept"
  skip=true
  echo "CI scope: records-only or comment-only push after green head $GREEN_HEAD"
else
  skip_comment=false
fi
# records_only_short_run: true when no test flag is on and every changed file sits in a records folder, docs/debts/ or docs/notes/ (ruling
# MQa; owner pick RS, 20:43 CST Dec 3, 2026: folders, so CLAUDE.md, docs/map/, docs/decisions/ and any other path take the
# full run). Only a pull request gets it, so a push keeps every job it ran before. The folder names come from lint/layout.json (kinds
# debts and notes); an unreadable layout or diff leaves short=false.
short=true
[ -n "${on// /}" ] || short=false
for t in $on; do case " $TESTS " in *" $t "*) short=false ;; esac; done
if [ "$short" = true ]; then
  # newline=chr(10): Python on Windows prints "\r\n", and the first folder name would keep a "\r" (command substitution strips the last) and match no path.
  rec_dirs=$(python3 -I -c 'import json,sys; sys.stdout.reconfigure(newline=chr(10)); k=json.load(open(sys.argv[1]))["kinds"]; print(k["debts"]["path"]); print(k["notes"]["path"])' "$(dirname "${BASH_SOURCE[0]}")/../../lint/layout.json" 2>/dev/null) || rec_dirs=""
  rec_debts=${rec_dirs%%$'\n'*}
  rec_notes=${rec_dirs##*$'\n'}
  if [ -z "$files" ] || [ -z "$rec_debts" ] || [ -z "$rec_notes" ] || [ "$rec_debts" = "$rec_notes" ]; then
    short=false
  else
    while IFS= read -r f; do
      case "$f" in
        "$rec_debts"/*|"$rec_notes"/*) ;;
        *) short=false ;;
      esac
    done <<< "$files"
  fi
fi
[ "${EVENT:-}" = pull_request ] || short=false
echo "CI scope: event=${EVENT:-} range=${range:-none} on=$on"
for n in $ALL windows_guard; do
  case "$on" in *" $n "*) v=true ;; *) v=false ;; esac
  echo "$n=$v" >> "$GITHUB_OUTPUT"
  # checks-windows-rest-2, -3, -5, -6 and -7 read the rest suites' second flag (R62). Its output repeats the rest flag.
  [ "$n" = checks_windows_rest ] && echo "checks_windows_rest_2=$v" >> "$GITHUB_OUTPUT"
done
# mutation_report: the mutation-report job runs on a pull request whose HEAD_REF starts with `batch-`, and on any other event, where the action skips a push or a schedule
# itself and a merge queue run only replays the known defects. It is outside ALL: a change to this script or the workflow must not start it on any other PR.
case "${EVENT:-}" in
  pull_request) case "${HEAD_REF:-}" in batch-*) v=true ;; *) v=false ;; esac ;;
  *) v=true ;;
esac
[ "$skip" = true ] && v=false
echo "mutation_report=$v" >> "$GITHUB_OUTPUT"
echo "suites=$suites" >> "$GITHUB_OUTPUT"
# pr_full and draft_unqueued, then queued_ready and draft_proven below: the rules are actions/queue-scope/queue-scope.sh, which child repos run
# through that action. checks.yml reads pr_full in each heavy job's if and in the rollup's scope-skips, and passes the rollup, the queue-deferred
# marker and ci-done on a draft only when draft_unqueued is "false": on a queued base the draft run is the one run before the queue (owner, 18:49 CST
# Dec 13, 2026). The daily skips nothing on a queue run's pass: it is the full run that feeds stable (owner, 01:18 CST Dec 14 2026).
# A lone copy of this script (merge/combine_train.py) has no sibling file, and the case below answers for no queue.
if ! stage=$(BASE_REF="${BASE_REF:-main}" bash "$root/actions/queue-scope/queue-scope.sh" stage 2>/dev/null); then
  case "${EVENT:-}:${DRAFT:-}" in
    pull_request:true) stage=$'pr_full=false\ndraft_unqueued=true' ;;
    *) stage=$'pr_full=true\ndraft_unqueued=false' ;;
  esac
  stage+=$'\nqueued_ready=false\ndraft_proven=false'
fi
# `queued` is the action's own output, not one of this script's.
grep -v '^queued=' <<< "$stage" >> "$GITHUB_OUTPUT"
# install_pr: true only on a ready pull_request whose `code` flag is in the on set, or that deletes a file under a landed dir (install_del) (or whose diff is unreadable or empty), so a failure in the install.sh checkout-detection suite shows on the pull request's own run, before
# the queue's run. No path list: the suite tars every tracked file (hooks/test_install_src.sh), so no list of its inputs is complete, and a code change is the cheap stand-in for "may change what it reads".
# checks.yml reads it in the if of checks-install-checkout and -2 to -4, beside pr_full. It reads no queue rule: on a base with no queue pr_full is true
# and the jobs run anyway. False on a draft and on any other event. An unreadable or empty diff writes true: a heavy job is never skipped on a diff this script could not read.
install_pr=false
if [ "${EVENT:-}" = pull_request ] && [ "${DRAFT:-}" != true ]; then
  if [ -z "$files" ]; then
    install_pr=true
  else
    case "$on" in *" code "*) install_pr=true ;; esac
    [ "$install_del" = 1 ] && install_pr=true
  fi
fi
echo "install_pr=$install_pr" >> "$GITHUB_OUTPUT"
# records_only_skip: true exactly when the skip above forced the 14 flags off; checks.yml reads it in job-level `if:` to skip the test jobs themselves.
echo "records_only_skip=$skip" >> "$GITHUB_OUTPUT"
# skip_comment_delta: a skip whose delta holds a comment-only code file. Its changed text is what the lint steps read, so the `checks` job starts on it.
echo "skip_comment_delta=$skip_comment" >> "$GITHUB_OUTPUT"
# records_only_short_run: true when no test flag is on (see short above). checks.yml reads it in the heavy jobs' job-level `if:`; the lint jobs do not.
echo "records_only_short_run=$short" >> "$GITHUB_OUTPUT"
