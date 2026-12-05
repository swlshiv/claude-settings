# Generated pages off PR branches (111c): the refuter's verdict

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-move-build-plan.md

## Plan, word for word

**Verdict: revise.** The plan reaches the outcome, but one ordering premise fails and E is missing several files.

Extra parts in the input: none. The file holds only the brief and the plan, word for word.

**Premises** (read at origin/main 5a47ca99a4)
- P1: unknown. It is relayed, and I cannot read the mail.
- P2: unknown. I did not open the three ledger files.
- P3, P5: hold.
- P4 holds: `rebuild_pages` is at `merge/merge.py:2869-2907` and `page_only` at :2603.
- P6 holds. Every add in the tool is `add -A` (`merge.py:2814`, :2832, :2880). There is no explicit `git add &lt;page&gt;`. The stamp action does not write the page either.
- P7 holds (`hooks/guard_merge.py:1179-1182`). Also, `:1172` gives no hit once the base has no page, so the guard does nothing after E lands.
- **P8 fails on its order claim.** The stable-readers step runs only on `pull_request` (`checks.yml:404`). On that run, stable's generator waives a missing records page (`lint/hook_catalog.py:1361-1362`, `pull_request_run` :1309-1315). `--records-only` checks the records page alone (:1349). `page_is_generated` is skipped when the tree has no page (`lint/check_stable_readers.py:79`). The stable records step adds nothing once the page is ignored (P6).
  - So of the three "runs from stable" traps, only the `records-page` guard is real. E's start condition should be "C on stable, A on main". A must be on main because the head's own `checks.yml:572` run uses it.
  - Unknown: whether any other path runs stable's generator with `--check`. I found none in `merge.py`.
- P9 holds (`lint/check_silent_undo.py:970-983`).
- P12 holds (`stable.yml`).
- P10, P11: unknown, not read.
- The confirmed cites hold: `heal_page` 6910, `rebuild_records` 2828, `clash_verdict` 6213, `take_base_page` 6900-6902, `check_stable_readers` :137.

**Simpler route**
- **Slice A, narrower.** Keep the refusal for a stale page that is present. Let only a missing page pass, and treat an ignored local copy as missing.
  - `merge/test_lane_lint.py` :5183 and :5207 then need no change.
  - The "Hook catalog check" verdict does not change before E. Only the source-page pass for concept pages remains as a verdict change.
  - Cost: nothing after E, because checkouts hold no page.
- **Slice C, narrower.** Allow the delete only when the same commit's `.gitignore` lists the page. This keeps protection against an accidental delete before the cutover. After E the guard does nothing anyway (:1172).

**Gaps** (acts the plan omits)
1. **Layout kind.** `lint/layout.json:50-52` holds kind `records-index` (`docs/records.md`, `set: core`). `probe_layout` lists tracked files (`lint/compliance_probes.py:271`). It would print "missing core kind records-index" in every rolled-out repo after E and G, this repo too. E needs `lint/layout.json`, `lint/test_layout.py:111`, and possibly `lint/test_compliance_probes.py`. This reaches child repos through the compliance-check skill.
2. **Child-repo template.** `skills/project-ops/templates/operating-model.md:69` tells child batch runners that the draft step "rebuilds the records page and pushes it". The brief named child-repo templates, and the plan lists none.
3. **Pages branch shape.** The plan never sets it. The generated pages use relative links such as `../docs/decisions/x.md` (asserted at `test_layout.py:1638`). On an orphan branch that holds only `docs/` pages, those links 404 in the GitHub UI. D must pick one:
   - an orphan branch, with links made absolute to main;
   - main's tip plus one pages commit. This does not fit D's "retry on non-fast-forward" append model.
4. **The concept split goes against the owner's words.** The owner's option was "move all three". Q3 is marked not blocking, but it is a departure from his ruling. Split E into E1 (records page and catalog) and E2 (concept pages), so Q3 gates only E2.
5. **F's start condition.**
   - It cannot be proven while the set of child repos is unknown (P5). It needs one REST listing of the repos the tool serves.
   - It is stricter than needed. A page commit matters only when it sits above a relayed or reviewed head. A page commit lower in a PR's history does not need `page_only`.
6. **Cost until F.** Concept source pages stay tracked, so after E `tracked_pages` (`merge.py:2838-2844`) still starts the concept write on every ready pass. That is one fetch of `origin/roadmap` plus about 14 s (:2893-2898), and it writes nothing. State this in the risks, or have `tracked_pages` skip source pages.

**Deviations**
- I copied main's `merge.py`, `guard_merge.py`, `hook_catalog.py`, `check_stable_readers.py`, `check_silent_undo.py` and `.gitignore` into the shared session scratchpad, `C:\Users\SHIVAM~1\AppData\Local\Temp\claude\650500ca57419506\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\scratchpad\`. Files with those names were there after the write. I cannot tell whether the parent had its own copies there before, so I may have overwritten them. They now hold main 5a47ca99a4.
- Guard that would have stopped it: a read-only agent writes only under its own subfolder of the scratchpad. It should be queued as `step:refuter-scratch-subfolder`.

**Next**
- Revise the plan with the order change, then add gaps 1 to 3 to slices D and E.
- Q3 goes to the owner.

Key files:
- `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-move-build-plan.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\hook_catalog.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\layout.json`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\compliance_probes.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\skills\project-ops\templates\operating-model.md`

No background task was started.
