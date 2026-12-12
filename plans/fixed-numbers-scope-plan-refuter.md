# Fixed-numbers scope plan: refuter verdict (opus, Dec 2, 2026): REVISE

The brief and plan are in fixed-numbers-scope-plan.md. Read on origin/main ec852c72db.

Holds: P2, P3, P5, P6 (restart-plan.md:815-816; guard-overrides.md:56; merge.py:7512-7513 and :7782 park a draft "red until it gets one"; find_time_pinned.py:22 scans test files only, `--check --base` at :68). The test itself (IN when code uses the number to stop, refuse, fail, cut, alter or affect a run; OUT when only a person reads it) is not refuted.

Changes:
1. Missing premise. Owner ruling R2 (Nov 23, 10:49): "no arbitrary time limits, only hangs"; its home is decision hang-stop. hang-stop.md:22 keeps six short step caps "in force"; line 25 keeps a step's cap until the hang stop covers it; the "Job caps stay as the last net" bullet keeps the job caps (decision ci-job-caps). The plan counts "62 CI caps" as "IN, certain" to be removed. They need their own borderline row or a stale-decision note. (45a as approved already says each CI cap waits until the hang stop covers its step.)
2. B2 has a false fact: the owner did not pick the 600 s hang window (HANG_SECONDS_DEFAULT). hang-stop.md:17: N is twice the longest measured silent gap (291.1 s), "the first value". The counts also list the hang window both as "IN, certain" and as B2.
3. LOAD_LIMIT may be the owner's pick (unknown): combine_train.py:78 cites "ruling Q2"; the 4-per-CPU figure sits in the ruling paragraph at draft-until-reviewed.md:9. Check before sorting it.
4. Handoff: the owner chose 10,000 (precompact-handoff.md:83, "Owner, 2026-11-23 19:07 CST, chose 10000 tokens"). His Dec 2 example fits READ_CAP_TOKENS 25000 (reread_check.py:110, the Read tool's own cap) better. The question should say the 25000 is the outsider's and the 10,000 is his.
5. Simpler lint: no branch analysis. The approved 45a rule (fixed-numbers-plan.md:60) already fails an added line that binds a number to a time or size name, or passes one as `timeout=`, unless the value comes from the one home. An OUT number takes the keep marker with the reason "display only". One rule, no flow analysis; costs some markers on display cuts (BODY_LIMIT, MAX_DETAIL).
6. No act lands the test and the Dec 2 words in a record before the lane builds. Name the record.
7. B1 (pacing that never ends a wait): "alter/affect a run" literally covers timing. The narrowing to "whether, never when" is the plan's, not his. Say the words do not decide; ask, or say why no goal is at stake.
8. Missing class: ratchets and expected-count pins that fail a run (rule_audit.py:105 RULE_FLOOR 98; UNMECHANIZED_EXPECTED 61). Measured snapshots, not imposed limits. Borderline; his words do not decide.
