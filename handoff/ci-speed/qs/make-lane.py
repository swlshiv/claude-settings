"""Fills lane-template.js for one lane of LANES and writes qs/lane-<name>.js. Use: make-lane.py <lane>..."""
import sys

Q = "/tmp/claude-0/s/536499221305/scratchpad/qs/"
LANES = {
    "guard-wait-rules": {
        "WORDS": "pause outside its loop with monitor payload",
        "SUITES": "tests/guard/s06590-stream.py, tests/guard/s43502-fg-bash-while-bg.py, the mutant files under hooks/mutants/, and the precompaction suite only for the reminder that now shows",
        "PRIOR": "decision agents-wait-with-monitor | decision fg-bash-while-bg | decision session-messages | step fg-bash-reason-counts-mail-wait",
        "HUNT": "Hunt first for a bypass: a real polling loop that now passes (a nested or commented done, a done in a string or a heredoc, a loop in a function, a loop joined by a backslash line, a brace group), long work hidden in the background command of the mail waiter, and a test run hidden in a heredoc that a shell runs.",
    },
    "builder-js-merge": {
        "WORDS": "keep both added blocks in typescript test conflict",
        "SUITES": "tests/guard/s23300-builder-test-merge.py, the mutant files under hooks/mutants/, and GUARD_MODULE_FAMILIES in hooks/mutate_guard.py if a new module is needed",
        "PRIOR": "decision builders-cannot-edit-tests | decision mutants-one-file-per-rule | debt builder-diff-auto-merge-reflog",
        "HUNT": "Hunt first for a lost or changed test that passes: a block that a side cuts in two (a template literal or a comment open at column 0), an added block that ends up inside the other one, a second change outside the conflict, a result with a third test, a file with two conflicts where one is no pure addition, a path that is renamed on one side, a git that ignores the diff3 setting.",
    },
    "banchi-mutation-runner": {
        "WORDS": "runner puts own interpreter first and sets harness variable",
        "SUITES": "hooks/test_mutate_replay.py, and, as test content that you edit yourself, hooks/mutate_guard.py (BANCHI_MODULE_RUNNER, the banchi parts and their comments). The whole code change of this brief is yours; the builder writes the records only",
        "PRIOR": "decision mutation-report-scores-suites | note banchi-cli-identify-red-clean | decision mutation-ci-report-and-replay",
        "HUNT": "Hunt first for a false green: a suite that reads usable because it skipped itself, a planted edit killed by a crash of the start and not by an assert, a PATH that picks the machine's own Python, a pick_only part that runs in the replay or grows the totals of shared and skip-any, a part whose pattern matches a file that is no test. Then for another caller of the runner that the new variable changes (actions/touched-tests, run_shared_touched in merge/merge_lane_lint.py).",
    },
    "ready-checks-at-merge": {
        "WORDS": "lane lint posts no pass while a ready row fails without ci",
        "SUITES": "merge/test_merge_lane_lint.py, merge/test_merge_lane_pass.py, merge/test_merge_lane_ready_checks.py, the suites of merge/merge_pr_ledger.py and merge/merge_audit_prs.py, and lint/test_compliance_probes.py for the silent-undo row if its probe reads the place",
        "PRIOR": "decision private-repos-no-ci | decision lanes-run-no-full-ci-job | step ready-step-hang-no-timeout | note changed-check-skips-siblings",
        "HUNT": "Hunt first for a merge with no test: a PASS without the new line that still counts for one reader, a carried or replaced head, a row that reads unknown or did not run and is written as passed, a config read from the head that drops the rows, a flag that lifts the refusal, an exception between the lint and the comment. Then for a repo with CI on whose lane lint or comment changed at all, a line that the ready guard reads as a whole ready pass, and a row that runs twice.",
    },
    "guard-remedies": {
        "WORDS": "shared scratchpad folder named by agent id at start",
        "SUITES": "hooks/test_agent_brief.py, tests/guard/s34371-scratchpad-owner.py, tests/guard/s43886-delete-needs-archive-copy.py, tests/guard/s43741-compaction-audit-hold.py, and the mutant files under hooks/mutants/",
        "PRIOR": "decision scratchpad-owner | decision agents-get-standing-rules | decision archive-then-delete-join | decision precompact-handoff",
        "HUNT": "Hunt first for an act that is refused on main and passes now: there must be none. Then for a start text that a repo with a cite line pushes over the line limit, an agent id that is a path, a refusal text that is false in one of its states (a foreground audit agent, a Stop), and a remedy line that names a real branch.",
    },
}
text = open(Q + "lane-template.js").read()
for name in sys.argv[1:]:
    out = text.replace("%%LANE%%", name)
    for key, value in LANES[name].items():
        assert "`" not in value and "${" not in value
        out = out.replace("%%" + key + "%%", value)
    assert "%%" not in out
    open(Q + "lane-%s.js" % name, "w").write(out)
    print(Q + "lane-%s.js" % name)
