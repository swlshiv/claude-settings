**PLAN, group 4 (CI truth).** Most of this group is already on main at 6ada05f809. One item gets a measurement and then maybe a small lane. One item has an owner question. One item closes.

**Premises** (format: `premise-format`)
- P1 [notes] An all-skipped draft run makes the wake say green. Source: gripes:17. **Fails** on claude-settings: fe92fc7e8c, 0d0dba6eeb and 5f15d11b63 (11-23) settle only on a passed rollup job (`hooks/ci_wake.py:374-393`). **Unknown** on a repo with no rollup job: there, `:388-389` returns `bool(runs)`, and `GOOD` counts "skipped" as good (`:66`).
- P2 [notes] The gripe's "SORTED 11-24" says decision `ci-wait-reads-run-status` does not cover this case. **Fails**: `docs/decisions/ci-wait-reads-run-status.md:20` covers it.
- P3 [notes] Proposed fix: cheap-lints prints whether a failing check also fails on the base. **Fails, already built**: 084facee68 and 01b9b983ba, `merge/merge.py:5387`, header of `bin/cheap-lints`. "Silent undo check" is one of the ready checks in `.github/stamp.json`.
- P4 [ruling] The stacked-merge item is settled. Source: owner-decisions:99-100 (decisions `private-repos-no-ci` and `swift-tests-at-milestones`). **Holds.**
- P5 [notes] The queue says the group touches `hooks/ci_wake.py`, `bin/ci-job` and `bin/cheap-lints`. **Partly fails**: `bin/ci-job` and `bin/cheap-lints` need no change. The item 2 residue lives in `hooks/guard.py`.
- P6 [measured] origin/main is 6ada05f809 and the checkout is on main. **Holds.** PRs 3815, 3820 and 3856 are merged (REST).

**1. Per item**
- **A. All-skipped draft run read as green.** Still real on claude-settings: no. The fix and its tests are on main (`hooks/test_ci_wake.py:1028`, `:1145`, `:1156`, `:1226`).
  - Residue: unknown. It hits only a repo with no rollup job whose draft run ends `success` with every job skipped. q_max is the one local repo like that: `gate.yml:113` and `:206` and `tiers.yml:112` skip every job on a draft.
  - Whether GitHub reports such a run as `skipped` (already filtered at `ci_wake.py:420` and `:436`) or as `success` is unmeasured. The test fixture assumes `skipped` (`test_ci_wake.py:621-622`).
  - Class: re-point a stale record (gripe:17's SORTED tag), plus a possible defect.
  - Step A0, measure: one REST read of a q_max draft-era run's `conclusion` and its jobs. If it is `skipped`, close A.
  - If it is `success`, fix: one helper "every job skipped means no run", used in both filters at `ci_wake.py:420` and `:436`. Files: `hooks/ci_wake.py`, `hooks/test_ci_wake.py`, and the decision's line 20 rewritten in place.
  - Red test: a new case beside `:1181`. It uses `run(…, "success", [all jobs skipped])` on `CHECKOUT_NO_JOB`, and the line must not start "CI green". The control `NO_ROLLUP_GREEN` stays green. Run it through `bin/red-run` on 6ada05f809 on a fake clock (test-practices P2, P3, P4, P5).
- **B. "Known red on main" travels unproven.** The agent-side half is fixed (P3): a failing ready check now prints `(passes on <sha9>: this change broke it)`. That would have stopped the original guess.
  - The brief-side half is still real: `brief_claim_gaps` (`hooks/guard.py:4602`) does not read "fails" or other wordings, an accepted limit at `docs/decisions/brief-claim-has-probe.md:26`.
  - Class: owner question Q1 (whether a second guard is worth building).
  - If built, it extends that one home; no new guard. Files: `hooks/guard.py` (verbs around `:4391-4419`), `hooks/test_guard.py` (new `brief-claim:` deny and allow cases), `hooks/mutate_guard.py` (one mutant per new case), and `brief-claim-has-probe.md:26` rewritten in place.
  - Red test: a deny case such as "`Silent undo check` is red on main" with no probe, shown red on 6ada05f809 through `bin/red-run`. An allow case carries a probe and its result line, for example `verdict bin/cheap-lints main` followed by `(also fails on <sha9>)`.
  - Snags to settle in the brief, not silently:
    - "The known red" often has no input. The rule judges no sentence without an input, so the named check must count as the input.
    - The probe prefixes do not list `bin/` or `cheap-lints`. Only the `verdict` prefix covers them.
    - Scope is builder and test-author only (`guard.py:4390`).
    - The report side would sit in a separate home, `lint/report_guard.py`. File it as a note, not built here.
- **C. Stacked merge drops a test-only parameter.** Close it under owner ruling P4. Degen debt `milestone-red-no-enforcer` holds what is left. Nothing is built, and `bin/ci-job` stays untouched.

**2. Lanes**
- Lane `ci-wake-all-skipped`: only if A0 measures `success`. It changes the wake's verdict, so a reviewer reads it.
- Lane `brief-red-claim-probe`: only if Q1 is (b). It is a guard change, so it needs a reviewer and the guard marker. Its record names the mistake (the consultant copied an unproven "known red" into four briefs) and the harm (one failed ready run and one extra agent round).
- The two lanes share no files, so they can run in parallel. A0 can run now, since it is one read and builds nothing. No merge-flow change is planned (merge-practices M3 only, at merge).

**3. Owner questions**
- **Q1.** The base read now tells each agent whether a failing check also fails on the base. Should briefs also be refused when they say "red on main" with no proof?
  - (a) Close B. The base read fixes the cause; file a note for the brief side.
  - (b) Extend `brief_claim_gaps` narrowly: the named check is the input, and the proof is a command plus its result line.
  - (c) Option (b), and also accept a debt slug as proof. **Departs from:** the probe rule in `brief-claim-has-probe`, which accepts only a command and its result.
  - Recommend (a). A brief guard on top of the fixed cause risks false alarms on true "main is red, see revert PR" lines. The consultant does not need the answer meanwhile, since A0 does not depend on it.

**4. Drop or close**
- C: closed by owner ruling (owner-decisions:99-100).
- A on claude-settings: fixed by fe92fc7e8c, 0d0dba6eeb and 5f15d11b63. Re-point gripe:17's SORTED tag to `ci-wait-reads-run-status.md:20`. Close the rest of A if A0 measures `skipped`.
- B's cheap-lints half: built (084facee68, 01b9b983ba).
- Gripe:251 (the colour-code log read) is not in this group. Leave it.

**5. Risks**
- Lane A: a legitimate ready run that skips every job (for example under a paths filter) would read unknown at the deadline. Unknown does not close the Stop check's CI wait (`ci-wait-reads-run-status.md:38`), so that session would be held.
- Lane B: false alarms on true red-on-main lines that already carry a run id. Each new case needs its mutant (decision `brief-claim-has-probe`).
- A0 needs a `gh api .../actions/runs` read, which this brief did not let me run. That is why the conclusion is unknown.
- Debt `ci-wake-lists-runs-once` (a run that first shows after the re-list is not judged) stays open and is not in this group.

Files: /Users/shivinate/Developer/claude-settings/hooks/ci_wake.py, /Users/shivinate/Developer/claude-settings/hooks/test_ci_wake.py, /Users/shivinate/Developer/claude-settings/hooks/guard.py, /Users/shivinate/Developer/claude-settings/docs/decisions/brief-claim-has-probe.md, /Users/shivinate/Developer/claude-settings/docs/decisions/ci-wait-reads-run-status.md, /Users/shivinate/Developer/q_max/.github/workflows/gate.yml