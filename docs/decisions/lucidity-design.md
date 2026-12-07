# Lucidity: the owner and the leader see what waits, how it relates, and what is stale

## Status

Design, filed before any build. Owner pick open: Q3 (page item 1021, where the handoff re-read rule lives). Ruled: Q1, Q4 (Coordinator's reading, in Triage's record own-fact-fix-needs-no-grant: no grant needed to rewrite a status line that is false against main, citing the proving commit; the owner's own words at 13:47 CST were a question: "u shudnt have needed to ask?"), Q6, Q7 (changed 18:07 CST), Q9, Q10, and "Ask to place" (not built, item 1037). Q2 (age threshold) is withdrawn: age is not the test. Q5 is filed with the page writer as step `held-picture-reaches-live-page`. Nothing here is built.

## The ruling

Owner words, 2026-12-06 CST, verbatim:

- 12:56: "i find it rare/hard-to-believe that triage is proactively always seieng how questions relate to other questions, how prioritization of this item falls under this, what questions should be grouped and why, it's part of my whole gripe on lucidity ... there's probs shared savings there"
- 13:06: "im pretty sure general lucidity fits our notions of enforcement and prior work and parallelism and im sure there's a concept that fits all of this after which it then mechanizes after?" He said "correct" to a check the page writer runs, requiring each open item to have a rank, a group or "stands alone", with a reason.
- 13:06: "parked/unparked items seem to have no date associated w them nor anything that kinda mentions if they grew stale while parked or are pressing and ought to be unparked?"
- 13:08: "that's just a rule so reality is it still needs mechanization does it not"

Earlier, same gripe: the leader staying lucid (owner, 18:12 Dec 3); a close needs proof (23:50 Dec 3); text a session keeps for itself stays current (09:33 Dec 2).

## The design

1. **One concept.** `docs/concepts/lucidity.md` holds the outcomes: the owner and the leading session can see what waits, how items relate, what comes first, what is already built or decided, and what has gone stale. It indexes records that stay in their own homes (decisions `gripe-loop`, `page-check-at-export`; the shared-savings decisions sit on the sibling shared-savings page). It is not a second home for any rule.
Q1 ruling (owner, 13:47 CST Dec 6, "correct" to a group also needing a ranked member, then: "the group itself can be ranked + sometimes i answer just some qeustions in a group at one go so the rank needs to be ath teinidvidual level but can share a group's priority yes"): rank sits on each open item, with a one-line reason; an item may take its group's priority as that reason. A group can carry a rank of its own. `alone` marks an item with no group. Session reading, confirmed by the Q10 ruling below: every open item needs its own rank and reason, so `item-placed` checks `rank` with `rankWhy` on the item, and group and `alone` only say how it relates.

2. **Placement is held at write time.** Rule `item-placed` in `hooks/question_form.py`, beside `stops_hit`, refuses an item write that is not closed and not a ruling and has no `rank` with `rankWhy` (the reason may name the group whose priority it shares). A group or `alone` is not needed for placement (the owner's Q1 words, confirmed by the Q10 ruling below). Why write time: it refuses at each write. A Stop hold can hold (`lint/report_guard.py` `triage_hold` does), but it fires only at turn end and only for that session; this is the stronger of the two (round 2 refute, 13:39 CST).
   - Cutoff: it judges a `set` only when its `added` is after a constant set at merge. `export_page.py --rebuild` and `--merge` send every open item as `set`, and the new fields exist on no stored item, so without a cutoff the guard would break page recovery on all five pages (`verification-recovery-independent-of-state`). A red-first row: a `set` from a rebuild batch of an old unplaced item passes.
   - It judges `update` writes as `stops_hit` does: an `update` that sets `rank` without `rankWhy`, or deletes the last of `rank`, `group`, `alone`, is refused. Arbiter rulings are exempt, with a test row.
   - One home for the forms: the page emits the allowed placement forms in a data block, and the guard reads it in Python, the way `_item_fields` reads `itemFields` (`question_form.py`). No Chromium: the Chromium route allows the write and logs a note when node is missing, the page predates the function, or the 45 s budget runs out (`guard.py` 3681-3714). One shared case file feeds both the Python rule and the page's `placementProblem`, so drift goes red. Cost: one parse per item-write call, 1.1 ms measured (20 runs), not pinned by a test; no process, no file. Plan agent, 13:50 CST; this is option 6c, ruled by the owner at 14:21 CST (Q6 ruling below).
   - Rank-only updates: decisions `owner-judge-test` and `task-names-its-check` already pass an update with only status or rank; `item-placed` judges an update that sets `rank` without `rankWhy`, and passes other rank-free updates.
   - Alternatives put to the owner (Q6): the Chromium write guard (6a), or remold `triage_hold` to hold on the newest export's `not placed <n>` line (6b). `triage_hold` fires only for a session that proves the triage role (`report_guard.py` 4008), and only at Stop.
3. **The page shows what is not placed.** `placementProblem` in `skills/waiting-page/page.html` is the one test. The card draws a "not placed" warning. Export runs it once and prints `not placed <n>` as a note.
4. **Placement stays current.** The writer stamps `meta/page.placed` when it judges the whole set. The page shows "N arrived since placed" and names "triage's order" in the tier key only when the tier holds a ranked item. This absorbs the roadmap step that says the key names the writer's order only when the group holds a ranked item (now folded into this record).
5. **Parked lines carry a date and a signal.** Each parked entry gets `at` and, when the writer finds the step file, `step`. `parked_mode` in `skills/waiting-page/stale_pages.py` already exists (PR #1260) and prints `parked-open <id>`, `park-answer-old <key>` and `parked: clean`, which SKILL.md acts on; the new signals extend it and keep those lines. It is the one judge: `parked-swallowed` (stale: other work covers the line, so it is no longer needed; the first test is its step done or gone), `parked-pressing` (the step changed after `at`), `parked-undated`. Age alone never makes a line stale (owner, 13:44 CST: "a line doesn't go stale from age it goes stale if other items kinda swallowed it"); age is shown as plain information only. Which signals show "swallowed" beyond a done or gone step is open and goes in the parked-lines slice plan. The page draws the age and the writer's `signal`, and judges nothing. The id guard (refuse a parked line with no id, a non-slug id or a repeated id) is built in the same slice. It needs its own filter on `meta/page` writes: `page_item_hit` passes the `items` collection only. This absorbs step `parked-line-id-guard`. The guard is already built on branch `parked-line-id-guard` (PR #1170, closed unmerged, tip 792cc44562); slice 4 revives that branch, and the page already refuses to act on a bad id (`page.html` `parkList`).
6. **The Windows ledger checks retire with their sheet.** Their outcomes move to the concept. `lint/check_ledger.py` and its CI step are deleted once step `group-plans-to-record-branch` lands and the archive branch is pushed fresh.

Deleting `check_ledger.py` also drops the only enforcement that a session re-reads the group plans its handoff names (rule HANDOFF). Q3 picks its new home (plan agent: extend `reread_check` with a pointer line). `gripe-loop`'s L1, L2 and HANDOFF text is rewritten in the same slice.

## Sort and filter by lane, concept and session (owner ask, relayed by the Coordinator from the message-guards lane, afternoon of Dec 6; his exact words are not in this lane's notes)

Data today (`skills/waiting-page/page.html`, `itemFields`; SKILL.md field list): `owner` is the asking session and is on every item; `lane` is the receiver's branch slug or tier, set when posted and dropped when the receiver reports its act done (SKILL.md line 159); `repo`, `group` and `home` exist, and `home` is free text in most items. No `concept` field exists, and no sort or filter by these. Design as first ruled (Q7, 7a, 14:14 CST): a filter and sort over `owner` (session), `lane` and `repo` now, with no data change. Superseded by "Q7 changed" below: Step (reading `home`) and Repo. A `concept` field, set by the page writer from the item's record slug read against the concept pages' member lists (`docs/concepts/*.md`), comes after, because `home` free text cannot be read reliably.

Owner, 14:14 CST, on `concept`: "shouldn't we just revise the hook that gets questions from sessions into the page writer to be fairly detailed so that stuff like cocnept and such is more often than not pre filled (and of course some reasoning is to be expected ...)". Variant 7c, from that: the asking session names the concept in a `Concept:` line of the question form, checked against the concept page names (`docs/concepts/*.md`, a closed list); the page writer corrects it with its own judgement; a one-time backfill covers the open items only. Pending the owner.

Q7 ruling (owner, 14:14 CST Dec 6, on 7a, filter by `owner`, `lane` and `repo` now, `concept` later): "i do agree with this breakout though". 7a is the pick. The `concept` field, and variant 7c, are a later step the owner has not ruled on.

Q6 ruling (owner, 14:21 CST Dec 6, on option 6c (page key a on item 1022), a Python presence rule and the page's `placementProblem`, two copies tied by one shared case file): "as long as they're paired together like two peas in a pod i dont see aporblem with it". 6c is the pick. The shared case file must run in both suites, so one drifting from the other goes red.

Screens (designer, opus, 14:39 CST; mockups in `docs/design/page-item-placed.html`, `page-rank-key.html`, `page-filter-bar.html`, `page-parked-dated.html`, each with notes): the card shows a dashed "Not placed" box that does not block Send; the tier key drops "triage's order" for an unranked tier and one line says what arrived since placing; the filter bar is native selects with counts (Asked by, Lane, Repo, Order as drawn; superseded by "Q7 changed" below: Step and Repo only); parked lines show "Parked N days" and the writer's signal, never an age-only "stale". Session picks, undoable: a group's own rank would be `rank` and `rankWhy` on `groups/<slug>`, deferred to a later slice; parked lines keep the writer's order; the page judges no act; filters last for one visit. The "Ask to place" button was ruled out (item 1037).

Report claims from unchecked premises (step `report-claim-from-unchecked-premise`, handed to this lane by the owner at 15:06 CST Dec 6). Plan: widen the reply judge (`hooks/reply_judge.py`, rule `verification-report-unknown-reads`) to note these claims; Q9 (page item 1038) ruled that the refusal also exists, in `lint/report_guard.py` (see the Q9 ruling below); the reply judge itself never refuses (`reply-judge-samples-never-refuses`). Added case (owner via the Coordinator, 16:39 CST Dec 6: "i think this fits in well with the lucidity lane's items i'd let it know to incorporate this into its plan"): a session tells the owner "filed" or "landed, commit X" after reading only a peer's report. The send tool's receipt proves delivery only; the proof is the record commit on origin/roadmap or main. Check to design: a report line that says filed, merged or landed must name a commit or PR the session read in the same turn (a tool call or result in this turn holds that hash); otherwise it says "asked". The report guard already requires a PR or commit on a BUILT or RECORDED line (`lint/report_guard.py`); the new part is that the named hash was read this turn. Example: the Coordinator said Triage had filed `coordinator-relay-only-landings` before reading commit a2194e13f3; it was true but unchecked.

Q10 ruling (owner, 17:27 CST Dec 6, page item 1036 option a; Triage's record own-1036-a-placed-rank-plus-reason): rank plus a one-line reason counts as placed; group and `alone` are optional. The Q1 reading above is now confirmed.

Q9 ruling (owner, 17:27 CST Dec 6, page item 1038 option b; Triage's record own-1038-b-claim-check-refuses): add the refusal in `lint/report_guard.py` on a cause sentence without `unchecked` or `(measured <date>, <check>)`. This departs from `reply-judge-samples-never-refuses`, which rules the reply judge never refuses; the refusal sits in the report guard, not the judge. Session readings, unconfirmed (the record calls the first "the lane's reading, not his words"): measure the false-alarm rate before it ships; extend the check to "filed or landed" claims that name no commit read this turn (case from the Coordinator, 16:39 CST, relayed).

Q7 changed (owner, 18:07 CST Dec 6, typed "ok works", to option a, relayed by the waiting-page lane from its return-path plan, which holds the words): the filter bar shows "Step", reading each item's `home` (a roadmap step), and drops "Asked by" (`owner`) and "Lane" (`lane`). The ruling covers the tests that expect the "Asked by" and "Lane" filters. Session readings, unconfirmed: the By session and By lane orders, the group-head logic and tests built for them on branch `lucidity-page-build` (`groupHead`, `laneShown`, the owner and lane marks), which that branch deletes, the Order select, that Repo stays, and that `concept` comes later.

Group-rank row ("Ranks as a group:" in the group head; mockup page-item-placed item 5): deferred to a later slice. A group's own rank has no data home yet (`rank` and `rankWhy` on `groups/<slug>`, a lane pick). Until then a member that shares its group's priority says so in its own reason line. Session pick, undoable, 19:01 CST.

"Ask to place" ruling (owner, 19:05 CST Dec 6, to option 8b, page item 1037): "approved". The button is not built. The guard covers new items; for an old unplaced item the owner asks the writer by hand (session reading, unconfirmed).

## Prior-work sweep

13:52 CST, five sources, 15 `gh` search terms: nothing else covers the placement rule, `rankWhy`, "arrived since placed" or "lucid". Precedent for a write-time item-field guard: PR #3543 (merged).

## Limits

- The guard proves a placement exists at write time, not that it is current or good. The page's "arrived since placed" line shows the gap.
- The guard cannot read the stored `groups/<slug>.why`; a blank one shows on the page only.
- Old unplaced items are shown, not refused, until they close.
- Owner, 13:47 CST: the pushed-copy hole is "a large gap". Triage confirmed it at 13:52 CST: a held picture can reach the live page, and decision `page-check-at-export` does not make it safe (`--check` is prose, no hook reads its verdict). It is filed as roadmap step `held-picture-reaches-live-page`, outside this lane. The refuter's 13:40 reading that it was already ruled safe was wrong.
- Unknown: whether an `update` to a missing doc creates an item.
- Slice 3 tests include a rebuild after the guard lands.

## Slices

1. Records: concept page, this decision's finished form. 2. Page screen (designer, builder, design reviewer). 3. Guard `item-placed` and export note (test-author, builder, reviewer); its case file also holds a `db_write` row (`{slug, ops}` shape), proven after the waiting-page lane's normalizer in `lint/_transcript.py` lands (branch `write-path-db-write-reads`; whichever lands second merges main). 4. Parked lines and id guard. 5. Ledger delete.

Same-day sibling: the lane on one shared-savings model for every check surface. The two lanes agree which concept page holds what before either page lands.

Cost (rule `outcomes-mechanize-rules`): the guard rule runs inside the guard process already running; the export note adds one Chromium start per export within `CHECK_BUDGET`; `parked_mode` adds one `git log` per wake while lines are parked. No timer, no new log, no new process kind. These counts are not pinned by a test.

Kind: process
Home: rule:outcomes-mechanize-rules
