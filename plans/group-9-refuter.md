HOLDS WITH CHANGES (revise). The plan reaches all three outcomes. Five changes alter its acts.

The plan's closing "Deviations" paragraph and "Files:" list are planner notes. I judged the plan without them.

**Premises**
- P1, P4, P5, P6 and P7 hold as stated.
  - P1: export_page.py:1046-1056.
  - P4: SKILL.md:373.
  - P5: page.html:2534-2548.
  - P6: no doctor on main outside impeccable.
  - P7: merge/merge.py:2940; PR 3863 is open and mergeable.
- P2 holds: no `updatedAt` in page.html:1073.
- P3 holds, but the cite is wrong. The "`--merge` loads open items only" sentence is docs/decisions/waiting-data-in-repo.md:23, not :22.
- **Fails: "`reranked` passes once added to itemFields."** docs/decisions/item-field-rendered.md (the ruling section) lists only fields the page draws, plus one named machine flag, `holdsLane`. An undrawn `reranked` breaks the ruling itself, not just the guard's reason text. The plan omits that record.
- **Partly fails: "batches already carry `update` entries (stale_pages.py:136)".** That line is the close-batch `{"writes": [...]}` payload. Export batch files hold `set` entries only (export_page.py:76, :115-116, `write_batches` at :949). The plan must name the `write_batches` change and its docstrings.

**Gaps**
1. export_page.py:1055-1056 exits 2 when the live page holds every copy doc. Under newer-wins that is the main case: the gripe's 30 docs are all shared. The plan names neither this stop nor a red test for it.
   - Add a red test: a copy holding only newer versions of live docs writes updates and exits 0.
   - test_export_page.py:2297 stays valid for identical docs.
2. Further live-wins text to re-point: export_page.py:116 and :1048, and test_export_page.py:43-44, :75 and the comment at :2346.
3. "A tie or a missing time keeps the live doc" leaves the main gripe case open: a copy answer with an `at`, against a live item with no answer and no `lastAnswer`. The ruling (owner-decisions:47) says that copy answer wins. Say so.
   - Tests :2321 and :2345 stay because their fixtures carry no times (`item()` :879, `answer_for` :1881). They are missing-time cases, not ties.
4. Lane order with group 1 lane 5 is unknown, not "disjoint". The plan checked only PR 3270's files. That lane also carries:
   - the stale-copy fix, which includes "a wake per owner answer" (gripes:55), next to page.html:2595-2597;
   - shared item numbers (gripes:59), near the merge renumber code.

**Simpler routes**
- **Stamp reminder.** PR 3863's patch to private-repos-no-ci.md already says the stamp change happens by hand and nothing does it today. The gripe (gripes:201) expects exactly that line. Once 3863 merges, close the gripe and cite the line; file no new note. This gives up nothing.
- **Rank time.** Put one `reranked` time on `meta/page`, not on each item.
  - It drops the edits to page.html:1073, hooks/question_form.py and its test, and the item-field-rendered decision.
  - It is small enough to fold into lane `merge-newer-wins`.
  - It gives up per-item wins: one side's whole order wins. That fits SKILL.md:266, where the writer ranks against every open item.
  - Whether any guard judges `meta` writes is unknown.
- **Wake retry.** Folding untold answers into the next Send's notice needs no new control and no designer. It gives up any notice until the next Send, so it fits the 14:20 ruling less well. I do not recommend it over the plan.

**Risk to add:** all accounts share one copy, and an export rewrites every doc whose bytes differ (export_page.py:16, :28-29). If the live account exports before the merge, the copy's newer docs are overwritten before newer-wins sees them.

Files: /Users/shivinate/Developer/claude-settings/skills/waiting-page/export_page.py, /Users/shivinate/Developer/claude-settings/skills/waiting-page/test_export_page.py, /Users/shivinate/Developer/claude-settings/docs/decisions/item-field-rendered.md, /Users/shivinate/Developer/claude-settings/docs/decisions/waiting-data-in-repo.md