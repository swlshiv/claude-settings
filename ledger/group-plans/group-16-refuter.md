HOLDS WITH CHANGES. In my own scale that is `revise`.

**Extra parts.** The launch message adds its own verdict words, a 30-line cap and a read scope. These are process instructions, not reasons for the plan, so I set them aside. The brief names the queue file as the task, so I read only its group 16 section (queue file, lines 86-87) to check for gaps.

**Premises that hold** (checked at 6ada05f809): P1, P2, P3, P5, P6, P7, P8, P9 and P11.
- #3262 needs only helpers that main already has: `question_form.candidates_block` (:2531), `ruling_cite` (:2541), `call_judge.invoke_model` (:263), `ruled_store.read_store` (:192) and `guard_merge._BRIEF_LINE` (:3121).
- #3319 conflicts with main (merge-tree exit 1). No step on origin/roadmap carries `done_check` or `ci_only`.
- The #3415 heartbeat loop drains its pipes with `communicate(timeout=…)`, so it cannot deadlock.
- P10's counts are unknown. I did not run the finder.
- Wrong line numbers, none of which change an act: `waiting_copy` is at `hooks/feedback_guard.py:414`, `_nowindow.run` is at `lint/check_debt_retire.py:139`, and the s25798 sleep is at :351. There are 67 open PRs now, not 68.

**Changes that alter the plan's acts:**
1. **Q1's recommendation contradicts the plan's own P4.** The `Waits on:` hold has no users, and the step's one incident never went through a `Waits on:` line. That incident was a step note citing page items that were never posted (step hold-cites-live-item, `source` and `note` on origin/roadmap). Option A builds a check on a path with no incident, against rule `building-guard-needs-incident`. Either point A at the path the incident used (step notes and handoff holds that cite page items), or recommend B. The owner still picks.
2. **Moving `waiting_copy` into `lint/layout.py` is not needed.** merge.py already has hooks/ on its import path (`merge/merge.py:287`, `:305`). `hooks/answered_claims.py:157` already imports `feedback_guard.waiting_copy`, and `answered_claims.read_page` (:150) already reads the waiting copy from git.
   - Simpler: import the function where it lives. Check first that items can be looked up by key, since `read_page` matches by item number.
   - The move would not create one home anyway. `lint/compliance_probes.py:228` has its own `waiting_copy`, and the plan does not mention it.
3. **Item D rebuilds a check that nothing calls.** On 0492e30b5e, the only references to `brief_rulings` are its own CI test steps (checks.yml:217, :1156, :1908). On main it appears only in records. The plan names no caller, so the check cannot reach a user (`building-land-design-or-abandon`). Either add where it runs, or record it as abandoned.
   - The plan's red test is the model probes at `docs/decisions/lane-brief-from-step.md:31-35`, and :31 marks those counts unverified. The real proof is the PR's existing 450-line `hooks/test_brief_rulings.py`.
   - Simpler: one builder ports the 3 files from the 30b41d6008..0492e30b5e diff. A test-author step adds nothing.
4. **L1 leaves other mentions of the closed #3262 stale.** These are `lane-brief-from-step.md:31` and :47, and `docs/debts/notes.md:2152`, :2153 and :2156. notes.md takes deletes only, so those lines move to their own `docs/notes/<slug>.md` files or are deleted.
5. **H says "the rest belongs to group 1 lane 6", but group 1 does not say so.** The queue text for lane 6 names shared-file waiting, peer push wait and resume after worktree gone (queue file line 12). It never mentions idle minutes or the `Unstarted:` check. Group 16 ties those to pr-ledger part 4 (line 87). Mark the handoff unknown, or the item is dropped without saying so.
6. **C leaves the closed status for L2 to pick.** `GLOSSARY.md:99` allows only `folded` or `done` as closed statuses, so the plan should name one now.

**Simpler route overall:** A becomes an import of the existing function, with no move. D becomes a 3-file port plus one named caller. Either one, or both, drops a lane and the layout.py edit. Giving these up costs nothing, as long as the plan does not need the single-home cleanup of `compliance_probes`.

I started no Monitor or background task.