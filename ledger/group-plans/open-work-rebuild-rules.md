# Open-work rebuild rules (Sim Manager, 16:52 CST Nov 28)

Source: /Users/shivinate/Developer/claude-settings-open-work.md. Backup: /Users/shivinate/Developer/claude-settings-queue-cleanup/open-work-backup-nov28-1652.md.

## Target shape (owner 16:32 Nov 28), in this order
1. `## Questions for the owner` (includes the old "Parked for owner" lines and every line whose status says owner answer, interview, or needs owner test).
2. `## In the works` (only PRs open on GitHub now, one line each: PR, title, lane, state).
3. `## Roles lane queue`
4. `## Lane worker queue` (the old "Consultant" section; write "lane worker", never "Consultant", except inside quoted owner words and item ids).
5. `## Guard split queue`
6. `## Defined, not yet placed` (old "Unowned" items and "Added ..." items with no lane; each says what would place it).
7. `## Open gripes, not yet planned` (old "Open gripes not on a list" and "Added from gripes sort").
Delete the sections "Removed in the cleanup" and "Cross-check 21:51": they are history. Keep only its "Id clash: G4" sentence, as a note under section 3.

## Line form
`- <id or short title>: <what, plain> | <lane or unowned> | <state> | <gate or none> | <source>`
Keep every item id (N7, K27, R0b, L12, E3a, B21.2, G4, Q5, P5, 14.Q2, fb-..., PR numbers) exactly. Keep owner quotes and their times word for word. Keep "+ case" notes.

## Edits to apply
- Strip every `fed: <time> <session>` mark: none of those feeds reached a lane. State becomes "queued".
- Remove "(pause lifted 20:51)" everywhere; such a gate becomes "none". Remove "after the reset" gates (the reset happened); keep any other gate.
- Line-number cites: replace `gripes.md lNNN` / `gripes.md:NNN` / `gripes:NNN` with the gripe's bold title, found by matching the item's words against /Users/shivinate/Developer/claude-settings-gripes.md bold bullet titles; with no confident match write `gripes (title unmatched)`. Replace `decisions:NNN` with `owner-decisions file` (the owner time is already on the line). For code cites like `guard.py:6191`, keep the file and drop the line number when a symbol or rule name is on the line; else leave as is.
- Dedupe: when two lines are the same work, keep one line, merge their notes, and keep both ids (`N15 (= A4.9)`). When they overlap but differ, keep both and add `overlaps <id>`. Known pairs: R-ready-subagent and "R-ready-subagent widened" and "Ready-mark remedy names only merge --ready"; R0b and "PR 3892 desktop sends" (Unowned) and the In-the-works note; N36 and PR 3967 and "Every-reply judge note"; E3 and PR 3933; N12 and PR 3924; zsh-colon-modifier-guard and gripe "zsh reads $var:r"; shared-venv; handoff-labels-and-backup and "Feedback inbox has no named reader"; "Handoff drop check" question (answered a) and "Lanes hold non-live content"; "Resume-audit guard" and "Owner-started resume has no forced handoff read"; N3 part and "Roster local ids" and the local-hats line; K49/C-org/Org move lines (org move is done: keep only what is still open); Q13 and K27; "Merge queue" lines.
- Facts to apply (REST, 16:41 Nov 28): merged: PR 3934, 3940, 3945, 4011, 3930, 3872, 3950, 4017, 4018, 4019, 4020, 4022. Ready, not draft: PR 3933, 3907, 3987, 4016, 4021. Closed unmerged: 3354, 3944, 3942, 3092, 3201, 3771, 3137, 3211. Gates now met: PR 3988 "after 4011"; PR 3987 "after PR 3930"; K14 "after PR 3872". A line whose only content is a merged PR goes to the report's "moved to done" list, not into the file.
- Roles' old handoff lists N22, N26, N30, N33 as merged; N26 is not on main. Keep all four queued, with `check: handoff says merged`.
- Add to Roles queue: `R-ownpid own-pid kill proof survives re-parenting (from Roles' handoff; = Q-K1 (a) in the owner questions; needs the owner's Opus word)`.
- Add to "Defined, not yet placed", source "old inbox": fb-1606-1 Sim Manager plans the ci-hygiene overhaul; fb-1529-1 parked items return to the gripes pool, and items without builder answers go to the owner for a plan; fb-1859-1 Haiku check whether rulings moved to a less-protected branch; fb-0023-6 relayed question options keep their letters and text; fb-0116-1 Sonnet audit of the Opus-grant "review" wording gripe; fb-1608-6 cross-check the role plan against what landed.
- C-ci: add "decision private-repos-no-ci may be stale: the org gives private repos 50,000 Actions minutes a month".
- install-refuses-temp-clone: cut the fix to one refusal: refuse any clone other than the one the live link already names (owner 16:46 doubted the two-part form).
- Collision order note at the top of sections 3-5: guard files (hooks/guard.py, hooks/mutate_guard.py): PR 4016, PR 3981, PR 3924, then queued guard items, guard split phase 2 last. checks.yml: PR 3968, 3982, 3986, 3987. question_form.py: PR 3967, PR 3920, N18, E6, K26. lint/report_guard.py: PR 3892, R0b, step-word-needs-a-step-file. hooks/shared_names.py: PR 3892 vs PR 4021.
- Do not reorder items inside a lane queue beyond grouping "ungated" before "gated": an Opus agent sets the order later.
