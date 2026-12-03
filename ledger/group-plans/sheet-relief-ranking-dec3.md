# Audit: the open sheet ranked by relief (returned 12:42 CST, word for word)

**Verdicts**
- Owner words, plus a bite that sets a wait for every PR or session, put these at the top: ready-pass-all-17-steps (L143), keep-going-stop-check (L172), hang-stop-first (L353), A2.10 brief templates (L192), and the Stop-guard cluster (L420, L432).
- At least 9 lines show a stale state that a later line contradicts (Part 3).
- The sheet is clean of "done" items only partly. Two state clusters were not updated after owner rulings on Dec 3, and the cull (L392) is probably finished.
- I did not read the whole decisions file. I searched it only for priority and topic words.
- I did not run the advisor. The ranking is my own read.

**1. Top 8 per section, by relief.** Each line has the item, its sheet line, the reason, and whether owner words ask for it.

*Roles lane queue*
1. A2.10 brief templates (L192): every brief, about 15% of round-1 findings. Owner: "absolutely important" 15:14 Nov 25.
2. R-ready-subagent (L196): a subagent can never mark a PR ready. Owner: "approved" 11:01 Nov 30.
3. R-bd builder-diff (L195): false refusals of main merges; two builder runs lost. Owner: none.
4. R-remedy (L205): refused remedies loop after every compaction. Owner: "How does that make sense" 13:57 Nov 26.
5. builder-test-edit (L207): refuses a builder that only runs a test; marked READY. Owner: none.
6. N10 (L194): false refusal of a sonnet record-writer or test-author spawn. Owner: none.
7. E7 (L208): a read-only agent switched another session's checkout, and no guard stops it. Owner: none.
8. Owner-started resume has no forced handoff read (L188): owner asked 13:11 Nov 29 whether it is built. Twin: L201, owner 16:14 "ya def".

*Lane worker queue*
1. hang-stop-first (L353): steps run far past their measured time. Owner: "just need to be executed upon" (time not given; sheet cites 16:04).
2. shared-venv (L270): every worktree builds its own venv. Owner: "EXTREMELY frustrating"; re-raised 16:34 Nov 28.
3. L14 past-ruling check (L360): stops questions he has already answered being re-asked. Owner: "yeah good idea do so" 10:48 Nov 30.
4. C-ci reactivate private-repo CI (L342): private repos have no CI. Owner: Degen pilot already started; he typed "Yes" 16:21 Nov 28.
5. C-lag child-repo lag check (L276): children silently lag. Owner: "approved" 18:39 Nov 25.
6. Q18 reload the janitor (L271): one command; the sweep uses wrong roots until it runs. Owner: "Reload it" 14:49 Nov 25.
7. Guard suite in local lane lint (L263): guard PRs end "unknown" locally and wait on CI. Owner: "add it to open work if of value" 22:09 Nov 28.
8. Merge-queue one-day trial (L261): may shorten merge waits, which is unmeasured. Owner: "approved" 23:31 Nov 28.

*Guard split queue.* No owner words on any of these. The family moves (L369-371, L379-381, L385-387) give no direct relief, so they rank last.
1. scratchpad-owner refuses an agent's own result file (L372): false refusal on every Explore write.
2. zsh-colon-modifier-guard (L368): a silently wrong merge or push argument, twice on Nov 26.
3. drops-lines-trailer-at-push (L375): cost a fix-check round plus a ready run.
4. shared-tree guard reads the cwd repo, not `-C` (L377): wrong verdicts.
5. shared-tree guard reads quoted words as a removal (L376): false refusal.
6. K28 other-checkout read `cd` (L373): the refusal says nothing ran.
7. G10 D stale-safe-force-push (L374): the refusal lacks a decision cite. Small.
8. K23 guard suite: allow fails on crash (L382): a hole when the guard crashes.

*In the works*
1. ready-pass-all-17-steps (L143): about 1 hour per PR on Windows, every PR. Owner: "approved" (Nov 30, entry 13:39).
2. keep-going-stop-check (L172): a turn ended and nothing ran for two days. Owner: "its bad that its not mechanized" 12:23 Dec 3.
3. Ready-mark hook, PR 4180 then PR 4210 (L160; also L77, L78): fewer red or refused ready marks. Owner: 65a "ya" 11:17 Dec 3.
4. ci-wait-opens-on-draft-push (L168): PR 4194 idle 07:27 to 11:47. Owner: none.
5. Windows lane lint never passes (L89, L88, L162): every PR on the owner's current PC. Owner asked "why would lane lint never pass" (time not given).
6. Stable and the full run (L165): a red full run is hidden. Owner: 70a "approved" 11:46 Dec 3.
7. PR 4194 (L80) with L92 and L112: red after the ready mark, a known family. Owner: none.
8. model-override-line-cries-wolf (L149): noise on every reply under an override. Owner: "worth moving up in prio" 09:49 Dec 2.
- Next in line: L170 (a retire-run cite waits about 48 min per head; an unchecked claim) and L103 (build-adds-beyond-ruling; the L103 quote is not time-stamped).

*Defined, not yet placed*
1. relayed-owner-words-count (L391): ends false refusals of relayed yes. Owner: "something I approve of and can land" 21:30 Nov 28. It is his own edit.
2. guard-kill-family-red-on-main (L390): 4 of 373 cases red locally; CI status unknown. Owner: none.
3. K49 CI runners (L395): jobs wait up to 45 min for a runner. Owner: he does the org side himself.
4. round-3 outcomes tracked (L393): rare. Owner: "we need something addressed" 20:03 Nov 28.
5. MISSION split-method (L394): structural. Owner: asked 17:35 Nov 28.
6. concept-pages (L392): only phase 3 splits are left. Owner: "approved" 21:29 Nov 28.
7. step writes need the triage lease (L398): low relief.
8. fb-1529-1 (L399): low relief. L396 and L397 rank below it.

*Open gripes, not yet planned*
1. Stop guards refuse one gap per round (L420): nine refusals in 50 minutes; already marked MOVED UP. Owner: none.
2. feedback-inbox-stop-check (L432): hits every owner message; marked READY. Twins: L145 and L174. Owner: relayed 12:27 Dec 3 for L174.
3. readonly-shell-write refusals (L488): 22 overrides in 14 days. Owner: none.
4. Worktree guard refuses test-author `sim-test` and `red-run` (L477): blocks test-first work; "goes ahead of other gripes". Owner: none.
5. model-override line (L435): same item as L149. Owner: "worth moving up in prio" 09:49 Dec 2.
6. ready-mcp-mark-guard false refusal and remedy (L491): one owner round trip each. Owner: none.
7. waiter refuses a short pause (L494): a regression, marked READY. Owner: none.
8. sim-boot-cap-outlives-ruling (L499): a Mac-only lane waited 540 s and never ran. Owner: his Nov 12 21:59 ruling lifted the cap.
- Also check the OFCI Severity-1 data-loss rows 2, 3 and 4 (L520-522). They rank high if the unchecked claims hold.

**2. Done, duplicated, or folded**
- L63 Q65 and L77 are answered in L160. L160 repeats L77 and L78 (PR 4180, PR 4210).
- L64 Q68 is ruled 68b and fed (L175). L65 Q69 is ruled 69a (L166), and L95 follows it.
- L66 M1 is "replaced by M4" (L164). L69 stable-from-complete-run is folded into L165, ruled 70a.
- L149, L225 E8 and L435 are one model-override item. L168 and L423 are one stall_watch defect.
- L150 says 50a was built by PR 4171, and L62 says the same. L126 may be covered by PR 4175 (L75).
- L298 is "item a of" L353. L265 B14.5 is repeated inside L301. L303 K1 and L324 K19 both close PR 3319.
- L500 is the CPU-queue plan, now L7 (PR 4111, 4183 and 4192). Related: L272 K27, L306 K30, L34 Q13, L290.
- L12, L262 and L441 are one label cluster. L262 says K18 type labels merged as PR 4071.
- L22, L43, L59 and L475 are one fg-bash and PR 3991 cluster.
- L16 and L344 L13 are one DerivedData item. L385 and L386 are both the stale-drafts decision.
- L342 text says "hold stays", but Degen's CI pilot started (its own text, FOUND 13:24 Nov 29).
- L313 K41 says "nothing to build". It looks done.
- L82 is "unowned", but L163 puts PR 4211 under the Mac lane.
- L462 overlaps L112, a practice told to all lanes, not a built check. I am unsure they are the same.

**3. Stale state fields**
- L63 and L77 say "waiting on owner"; L160 says ruled "ya" 11:17 Dec 3, in its ready pass.
- L64 says "waiting on owner"; L175 says ruled 68b 12:27 Dec 3 and fed.
- L65 says "kept open"; L166 says ruled 69a "correct" 10:54 Dec 3.
- L69 says "waiting on owner"; L165 says ruled 70a.
- L66 M1 is open; L164 says M4 replaces it.
- L76 PR 4178 is "held"; L165 says no red job is under the hold. L76 itself says the lift is unconfirmed.
- L392 says "PHASE 2, the cull"; L6 says PR 4108 merged.
- L442 says "queued"; its own text says BUILDING, and L441's gate names the checks split (PR 4103, 4104).
- L475 says "fed"; its text says PR 4050 merged 05:00 and PR 4055 merged 04:32 (L448).
- L260 and L261 gates (PR 4046 merged 03:48 Nov 29; one day since) look met, but both still say "queued".
- L354 and L355 say "in build" with no sign since Nov 28. L354's PR 3968 and PR 3982 are not on the Dec 3 open-PR list.

**4. Unsure**
- L57: it says "likely these two paused lanes: verify", so I cannot tell whether it is the same as L357 or L299.
- L81 (PR 4199), L155 and L156: the sheet gives no title or state.
- L113 and L114 say "STATE UNCLEAR" themselves.
- L162 and L88 look like one Windows lint lane, but I cannot confirm it.
- Whether PR 4025 merged (L373's gate) and whether PR 4104 merged: not stated.
- L360 is tagged lane worker, but L360 says "guard split's next feed", so its lane is unsure.
- The decisions file does not date the L353 quote, and "high priority" there is the recorder's wording.

Files read:
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-open-work.md (all 625 lines)
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-gripes-owner-decisions.md (searched only)
