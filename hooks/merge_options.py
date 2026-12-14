"""The one home of the merge tool's long option names, in the order its parser adds them.

build_parser() in merge/merge.py builds the parser, and a test compares its long options with MERGE_OPTIONS. The guard
(hooks/guard_stream.py) reads it to tell which option a prefix names, as `--lane` for
`--lane-lint`, without importing the merge tool. The tool itself accepts no prefix. Standard library only, no side effect.
The CI wait (hooks/stall_watch.py ci_events) reads MERGE_OPTIONS to see an unknown flag, which errors and merges
nothing, and MERGE_CHECK_MODES to see a call that reads or marks but merges no pull request.
"""

MERGE_OPTIONS = (
    "--help", "--repo-dir", "--confirm", "--express", "--lane-lint", "--base", "--lint-unknown-ok", "--with",
    "--touched-tests", "--role", "--step", "--ready", "--fast-checks", "--take-out", "--unlock", "--undo-check-unknown-ok",
    "--base-red-ok", "--session", "--config", "--idle-lanes", "--draft-idle", "--live", "--reviewed", "--json", "--ledger", "--out",
    "--verdicts", "--subsumed", "--review-tally", "--since", "--split", "--audit-prs", "--labels", "--status", "--write", "--root", "--release-check",
    "--lint", "--review-record", "--post", "--head", "--kind", "--guard", "--round", "--fix-check", "--grant", "--accepted",
    "--net-value", "--touches", "--run", "--main-run", "--case", "--file",
)

# The modes that merge no pull request: each reads, lints, lists or marks ready, takes a queue entry out, or drops a lock (main() in merge/merge.py
# gives each its own branch before the merge path). `-h` is the short form of --help.
MERGE_CHECK_MODES = (
    "--help", "--lane-lint", "--ready", "--fast-checks", "--take-out", "--unlock", "--idle-lanes", "--draft-idle", "--reviewed",
    "--ledger", "--review-tally", "--audit-prs", "--release-check", "--review-record", "--touches", "--main-run",
)
assert set(MERGE_CHECK_MODES) <= set(MERGE_OPTIONS)

# The check modes that merge nothing and push nothing, and write no ready mark, lock, draft, file or label, so the repo's settings.json may allow them with no ask. The
# ones left out of MERGE_CHECK_MODES write a ready mark, a lock, a draft, a file, a label or the merge queue: --ready, --take-out, --unlock, --draft-idle, --ledger,
# --audit-prs (its --write sets labels) and --help (no call to allow). --lane-lint posts one comment and pushes nothing, and --review-record posts one only with --post. A rule for a mode
# here admits that mode with any trailing flag, so the tool's own parse-time refusal of --confirm beside it is what stops a merge.
MERGE_READ_ONLY_MODES = (
    "--fast-checks", "--idle-lanes", "--review-tally", "--release-check", "--touches", "--main-run", "--reviewed", "--review-record",
    "--lane-lint",
)
assert set(MERGE_READ_ONLY_MODES) <= set(MERGE_CHECK_MODES)
