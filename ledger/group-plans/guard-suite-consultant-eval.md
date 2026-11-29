# Consultant's evaluation of the guard-suite audit (22:58 CST Nov 24 2026)

Not shown to the blind reviewer. The refuter gets it beside the plan.

## Where I agree
- Gap 1, no pinned case count, is the top quality gap. A section that stops registering cases passes today. Fix: a tracked per-family count file that an unfiltered run and each shard's sum compare against; a count that drops fails, a count that rises asks for the file to be updated in the same change.
- Gap 4, silent conditional registration: turn each into `skip_case` rows. Small and clear.
- Gap 5 is half closed by PR 3876 (CI on Python 3.15) and its fixture fix. The rest: a fixture that leans on an interpreter limit asserts its own premise or skips with a note.

## Where I differ or add
- Gap 3 (allows pass on empty stdout; 41% of cases set no rule) matters more than gap 2 (hand mutants per module). One deny-all control per family proves every allow case can go red, and costs one run per family, not 928 hand rows. I would rank it second.
- Gap 2: more hand-written mutants is the costly route (mutant shards already run 906 to 1,016 s). Cheaper first step: a lint that each `guard_*.py` module has one mutant or a recorded exemption, then sampled mutants (the report mode already exists in hooks/mutate_shared.py) on the six modules with none.
- The audit says little on SPEED, which the owner asked for. Measured: Linux shard 1,332 to 1,551 s, Windows shard up to 2,278 s, import of the runner alone over 2 minutes on the audit's host. Levers I see, unmeasured:
  1. Each case starts a new Python process for hooks/guard.py: about 10,586 starts plus 1,356 log checks. A worker pool inside one shard (cases are independent by design) or more shards cut wall time; an in-process call cuts CPU but risks state leaking between cases, so keep the subprocess for a sampled share.
  2. Registration by import takes minutes: loops expand 4,203 calls into 10,586 cases at import. Lazy registration per family would let a family filter skip the rest.
  3. The per-case times lane (branch per-case-times) will show which cases and fixtures cost the most; cut on data, not on guess.
  4. `GUARD_FAMILY` already gives a touched-family run; lane lint could run only families whose section files or guard modules a diff touches.
- USE OF ITEMS: 4,391 cases set no `rule`, so a deny for the wrong reason passes. For deny cases with no rule, require the rule id; the count is checkable by a lint.
- The audit did not run the suite, did not check root, and sampled 40 of 10,586 cases (0.4%). Its "40 of 40 real" is a small sample; the deny-all control is the cheap way to check the other 99.6%.

## Fix lanes I would cut (each its own PR, tests first)
A. pinned-case-count: count file + runner compare. Quality.
B. skip rows for conditional registration (s25798 and any other `if` around registration). Quality.
C. deny-all control per family + rule id required on deny cases. Quality.
D. guard-modules-have-mutants lint + sampled mutants on the six bare modules. Quality.
E. speed: measure first (per-case times), then a worker pool or lazy registration, whichever the measure favours. Speed.
F. touched-family selection for lane lint. Speed.
Order: A, B first (small, no dependency); C next; E after per-case-times lands; D and F last.
