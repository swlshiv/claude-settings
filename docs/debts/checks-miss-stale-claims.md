# The prose checks never judge a claim about code

**What.** A decision sentence about what code does can go stale, and no check flags it. The checks confirm that a cite resolves. They never check a claim against the code. Answer, from the code: the check confirms only that a cite resolves (`dead_name_cites`, on added lines only). It asks for a cite only as a report (`CodeClaimReader`, STALE009, which never fails). It never requires a claim to carry a cite as a failure, and it never checks a cited claim against its code. Two stale sentences in `pr-review-record` passed every check.

**Where.** `lint/stale_cites.py`. `find_stale` judges added lines and removed or renamed names only. `scan_tree` (tree mode) reads path cites and line anchors only. `CODE_CLAIM` matches a few subject nouns and the verbs in `PRESENT_VERBS`, so "pushes", "makes" and "adds" match nothing. `CodeClaimReader.judge` returns no finding for any Python cite, live or dead. `actions/ste-lint/run.sh` makes a finding on an untouched line report-only. `lint/check_record_slugs.py` reads slugs, note lines and debt `Seen:`, `Feel` and device lines, no prose claim. `lint/ste_lint.py` judges style only.

**Decision.** `record-cites-live-code`, a sentence about code cites a live name. Truth stays with the reviewer by that record.

**Retire.** Closed when the owner rules whether a sweep of untouched decision-record lines must judge code claims, and `lint/test_stale_cites.py` pins the ruled rule.
