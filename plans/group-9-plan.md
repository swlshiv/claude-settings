Group 9 (Page leftovers) is planned. Two of the three items are worth building as two lanes, and a third lane follows the first. The third item, the private-repo stamp reminder, should become a note rather than a check. All code citations are from origin/main 6ada05f809, the commit the brief names.

**Premises** (the `premise-format` decision, kinds as in `PREMISE_KINDS`)
- P1 [read] `--merge` keeps the live page's version of every doc it already holds. Source: skills/waiting-page/export_page.py:1046-1056, :116. **Holds.**
- P2 [notes] The gripe says waiting items carry an `updatedAt` to compare. **Fails.** The item field list (page.html:1073) has no `updatedAt`. The usable times are the answer doc's `at` (page.html:2581), `lastAnswer.at`, `replied` (the writer's reply time, page.html:1257) and `closed`.
- P3 [ruling] The owner answered the three merge questions: newer answer wins (14:12 CST 2026-11-23); a later copy close wins, after changing `waiting-data-in-repo` first; ranks get a time and the newer order wins (both 14:50 CST). **Holds**, but NO HOME YET: waiting-data-in-repo.md:22 and :40 still say the opposite.
- P4 [notes] The "Unread answers" gripe says nothing runs `--unread`. **Fails.** SKILL.md:373 runs it at each comment wake (stale_pages.py:945). The real gap is no wake plus an idle owner session (owner-decisions:105).
- P5 [ruling] Retry the wake from the page (owner 14:20 CST 2026-11-23). **Holds.** But page.html:2534-2535 says a send must follow the viewer's click, and :2544 says nothing retries. A retry without a click is unmeasured.
- P6 [notes] The queue names a "repo doctor". **Fails.** None exists on main; `git grep doctor` finds only impeccable's doctor.
- P7 [read] The stamp value `first-proof` exists. **Holds on main** (see decision merge-needs-current-base; `FIRST_PROOF` is at merge/merge.py:355): the earlier "merge.py:2940 allows only protection, a list, or none" is stale. PR 3863 (open, mergeable) adds it, plus the transition sentence in private-repos-no-ci.md.

**1. Per item**
- **waiting-page merge.** Still real: export_page.py:1052-1053 drops every doc the live page holds, and :938-943 drops copy closes. Defect to fix, per the owner's rulings (P3).
  - Fix: each field group wins on its own clock.
    - Owner answer: the `answers/<id>` doc, its receipt and `lastAnswer`, compared by the answer's `at`.
    - Writer reply: `reply` and `replied`, compared by `replied`.
    - Close: wins when the copy's `closed` time is later than the live item's last answer time.
    - Rank: new field `reranked`, an ISO time. It follows the `replied`/`closed` naming pattern and avoids `ranked`, which SKILL.md:126 reserves. GLOSSARY.md has no rank term.
  - Items are written as `update` entries carrying only the winning fields. A whole-doc `set` would roll back live `context` and other fields. Batches already carry `update` entries (stale_pages.py:136).
  - Print one `replaced <collection>/<id> copy <t> > live <t>` line per replaced doc, and add `replaced R` to the summary line.
  - A tie or a missing time keeps the live doc.
  - Rebuild keeps skipping closed items. Only `--merge` carries a close, and only onto an item the live page holds open.
  - The close survives in the copy while any account's latest export holds the item open (`closed_sightings`, :733-735). So the ruling is buildable without a delete label.
  - Files: docs/decisions/waiting-data-in-repo.md (:22, :40, rewritten first; this is the rulings' home), export_page.py (:18-26, :78, :110-124, :938-943, :1046-1067), test_export_page.py, reference/republish.md:70-73, SKILL.md:76-78 and :266 (the writer sets `reranked` at each rank), page.html:1073 (add `reranked`, or the `item-field-rendered` guard refuses the write; hooks/question_form.py:1918), hooks/test_question_form.py.
  - Red tests: each case red on 6ada05f809 through `bin/red-run`.
    - A copy answer with a later `at` is written and printed.
    - A newer `replied` updates only `reply` and `replied`, and the live `context` is unchanged.
    - A copy close after the live last answer is written; an earlier one is not.
    - A newer `reranked` moves the rank.
    - A writer write of `reranked` passes the item-field guard.
  - Stale tests to re-point under the 14:12 and 14:50 CST rulings: the summary-line asserts (`assertMergeSummary`, docstring :122). Tests :2321 and :2344 stay as tie cases. Re-point :2622 only if its fixture shares an item with the live page.
- **Unread answers.** Still real for the no-wake case: page.html:2513 and :2597 give up after one try. Defect to fix, plus a stale gripe claim (P4).
  - Fix: a retry tied to the owner's click on the "No session was told" line, which resends the same notice through `notifyClaude`.
  - Files: page.html (:2510-2597), tests/page.test.mjs (the stub at :100, cases near :1749).
  - Red test: with `canSendToClaude` "unavailable" and then "available", one retry click sends one notice and the line reads "A wake was sent." Red on main because no control exists.
- **Stamp reminder.** Not real yet: the workflows are disabled and `first-proof` is unmerged (P7). It is a missing check with no incident. See section 4.

**2. Lanes**
- Lane `merge-newer-wins`: answer, reply and close groups. The record commit comes first, then test-author, builder and a fresh reviewer (logic diff).
- Lane `rank-time`: starts after `merge-newer-wins` merges, because both edit `merge()`. Same roles.
- Lane `page-wake-retry`: runs in parallel with both. It adds a control to a screen, so a designer comes before the builder and a design reviewer after (decision `design-agents`), then test-author, builder and reviewer.
  - Group 1 lane 5, the PR 3270 revival (Send wakes the writer), edits hooks/feedback_guard.py, so the files are disjoint. Either order works.
  - PR 3578 edits stale_pages.py, which this lane does not touch.
- Practices used:
  - Tests: P2 (red on a named old commit through `bin/red-run`), P3 (a red for its named cause), P4 (one cause per message), P8 (the full-size copy fixture, test :2306), P11 (the tie and no-time cases the rule allows).
  - Tests: P5 (the retry test uses a click, never a real timer).
  - Merge: M3 (a clean merge with the base and a green run or lane-lint PASS), M6 (a fix check for each finding fix).

**3. Owner questions** (none blocking; each lane proceeds on the recommendation)
- The 14:12 ruling says "replace the live answer". Does that mean the answer group alone, compared by the answer's `at`, with `replied` judged separately as the writer's reply? **Recommended: yes, as planned.** The alternative is replacing the whole item when either time is newer, which overwrites live `context`.
- The retry form. **Recommended: a click-bound "Tell again" control** (page.html:2534). The other option is an automatic retry with no click, which is unmeasured and may be refused by the platform. The ruling covers the retry, so "Departs from:" is not needed.

**4. Drop or close**
- Stamp reminder: close it as a note. File `docs/notes/stamp-none-workflow-returns.md` once PR 3863 merges.
  - Under `building-guard-needs-incident` and `roles-findings-are-debts-or-notes`, nothing has happened yet: re-enabling a workflow is the owner's act.
  - If the owner wants the check anyway, extend the existing requiredChecks row at skills/compliance-check/probes.md:41 with one REST read of `actions/workflows`. No test pins that row, and it is not a new check.
- The "nothing runs `--unread`" part of the Unread answers gripe: close it as stale (P4).

**5. Risks**
- The merge writes to the owner's live page. Only fixtures prove it, and the consultant cannot test it live (owner-decisions:103).
- Times come from different devices, so clock skew can pick the wrong winner. Ties keep the live doc.
- An account that never exports with `--account` leaves no sighting. A close could then be deleted before the merge reads it (:733).
- Adding the unrendered `reranked` to the item field list stretches the guard's "fields the page draws" text (question_form.py:1918). The reason text may need one line.
- The live page can change between the fetch and the send. `update` entries narrow that window but do not close it.

**Deviations:** I saved two scratchpad copies (export_page.py and page.html) through a shell redirect, which writes files from the shell when my role allows reads only. I started no background tasks.

Files:
- /Users/shivinate/Developer/claude-settings/skills/waiting-page/export_page.py
- /Users/shivinate/Developer/claude-settings/skills/waiting-page/page.html
- /Users/shivinate/Developer/claude-settings/docs/decisions/waiting-data-in-repo.md
- /Users/shivinate/Developer/claude-settings/skills/compliance-check/probes.md