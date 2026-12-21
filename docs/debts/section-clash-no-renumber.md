# A PR queued when a same-numbered guard section lands goes red and is renumbered by hand

**What.** Two PRs that take the same guard test section number clash. The ready run and `merge --confirm` refuse a clash (decision `section-number-clash-ready`). A PR already in the merge queue when a same-numbered sibling lands goes red, and someone renumbers it by hand. Reported, not measured here. The decision's limit names two PRs that are both marked ready before either lands. It does not name a PR already queued. Read on origin/main f0dee96f34. Harm: each such clash costs a hand renumber.

**Where.** `merge/merge.py` `section_clash`, which reads the base tip's section files through `lint/_guard_sections.py` and runs at confirm. The ready step `Record slug length` in `.github/stamp.json`. A guard section is a `tests/guard` file named `s<n>-<slug>.py` with a `# section <n>` header.

**Decision.** `section-number-clash-ready` (the ready run and the confirm refuse a clash; its limit covers two PRs both ready, not a queued PR).

**Candidate fixes.** Unsized in the report. Three candidates: a renumber helper; the merge tool claiming section numbers, which the decision says is not done; slug-keyed sections. Sizing: plan-and-refute session local_1dd61211-a3b2-4a48-bb8d-5a3f06cca906 is sizing them. No size is recorded here until its result is read.

**Retire.** A renumber helper or a claim step, with red cases in `lint/test_check_record_slugs.py` and `merge/test_merge.py`. Written at close, the red cases fail on the current code, which has no renumber and no claim.

Seen: 2026-12-16 x1
