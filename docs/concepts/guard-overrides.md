# Concept: guard-overrides

Built from commit 33aee521c3c76ae188f05f211d813311aa202b4f

Guard overrides covers the overrides that lift a refusal or an ask, the false alarms that spend a guard, and the culls that delete one. This page is split: its sibling, guards, covers what a guard or check refuses and why, and how a guard is built from a named mistake and the harm it stops. Each ruling that governs that work is a member below, by its id in the ruled store or by its decision record. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: ask-commands-run-alone
- record: bare-merge-asks
- record: cull-guard-wrong-refusals
- record: cull-rules
- record: guard-log-read-weekly
- record: guard-remedy-not-to-owner
- record: guard-that-cries-wolf-is-spent
- record: guards-never-ask
- record: hold-unsafe-after-round-3
- record: owner-override
- record: plain-push-asks
- record: question-form
- record: refusals-reach-the-owner
- record: ste-guard-fixes-not-nags
- ruling: answers-guard-delete-passes
- ruling: no-guard-artifact-comment-tools
- ruling: override-lastline-gates-pick
- ruling: ow-15-q-max-past-rates-a
- ruling: own-778-a-reword-offer-for-lane
- ruling: own-cry-wolf-gate-waived
- ruling: own-goal-stale-guard-is-stale
- ruling: own-goal-dont-wait-on-me
- ruling: owner-haiku-word-no-floor
- ruling: r12
- ruling: r13
- ruling: r21
- ruling: r37
- ruling: r5
- ruling: refusing-session-id-recheck
- ruling: explore-veto-override
- ruling: override-status-block-320
- ruling: own-879-a-record-print-override
- record: in-service

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 071d2d65594cca67c3efb67e1dfcf3d485541552

Built from records commit 33aee521c3c76ae188f05f211d813311aa202b4f

- owner, 2026-11-18T19:03:00-06:00: `"if i say haiku it should work, there shouldnt be any guards on a FLOOR"` — store owner-haiku-word-no-floor, step owner-model-word-no-floor-guard
- owner, 2026-11-15T11:52:54-06:00: `"a"` — store own-879-a-record-print-override, step merge-role-raw-paths
- owner, 2026-11-14T20:18:00-06:00: `"Any sorta hook/rule/guardrail that goes against that is just plain stale"` — store own-goal-stale-guard-is-stale, step lift-stale-guard-ruling
- owner, 2026-11-14T20:18:00-06:00: `"Nothing can’t be undone don’t wait on me"` — store own-goal-dont-wait-on-me
- owner, 2026-11-13T22:25:52-06:00: `"A: Ship now, measure the false-alarm rate after (recommended by the lane)"` — store own-cry-wolf-gate-waived, step ci-wait-subscribes-first
- owner, 2026-11-13T18:24:00-06:00: `"a"` — store own-778-a-reword-offer-for-lane, step override-plain-ask
- owner, 2026-11-12T21:59:00-06:00: `"q3 A"` — store explore-veto-override, step role-model-explore-veto-offer
- owner, 2026-11-12T15:22:18-06:00: `"idk if refusing session id is correct either? message retrospective it has soem context on this"` — store refusing-session-id-recheck, step lane-finds-triage
- owner, 2026-11-12T13:44:00-06:00: `"No guard for the comment tools (coordinator ruling, 13:44 CST)."` — store no-guard-artifact-comment-tools, step artifact-guard-matcher-names
- owner, 2026-11-12T12:54:00-06:00: `"isn't all four parts overkill; you're taking my ruling no hard fixed numbers too broadly and seriously..."` — store ow-15-q-max-past-rates-a, steps time-limits-end-hangs-only, owner-override-one-route, ruling-challenge-passes
- owner, 2026-11-12T08:21:00-06:00: `` "Of the notice starts, only the status block (`STATUS_BLOCK_TAG`) may lead the prompt; any other notice start grants nothing, as on main (coordinator pick a, 2026-11-12 08:21 CST)." `` — store override-lastline-gates-pick, step override-strips-status-block
- owner, 2026-11-11T12:54:00-06:00: `"i thought i eliminated all STE requirements from everywhere in the repo weeks ago (along with hard limits like 30 vs 31 words etc ...) given my disdain for hard arbitrary static numeric limits; A -- and im sure this 30 word thing is only one of many stale digit level hooks; on fixed numbers A"` — store r37, step fixed-number-limits-census
- owner, 2026-11-10T19:01:00-06:00: `"ive found repos in cloud sessions of triage of repos requesting for me to permit this when it should just always be allowed this needs to be fixed too; Allow Claude to use db write (claude-artifacts)?; even this artifact write needed my permission; only allow once for these; always allow; so the triage session pulled it off [agents] which sskrf for permission on every repopulate and instead did it in batches of like hundred each but each batch still need my approvsl; thats still not optimal; claude also added new artifact commands that start with db (surf the web) that im guessing we need to a"` — store r21, step page-write-no-card
- owner, 2026-11-10T16:16:00-06:00: `"I need it to be that lanes that coordinator spawns are either A) banned from ever having any sort of popup / request that interrupts them, or B) in the artifact i get hyperlinks to those sessions that then show me their erequest and clear them -- I strongly lean towards A though; trying to make sure u dont misunderstand this into opening a large hole;  to the form. Outcome: a popup inside a lane is a stall the owner cannot see, which costs speed and buys no accuracy. Every popup becomes a refusal plus a routed question, never a silent allow, so safety stays the same or stricter. 1. A lane neve"` — store r13, step lane-no-popup
- owner, 2026-11-10T16:10:00-06:00: `"yes this statement of opus 4h etc also feels super arbitrary; i dont want to do such rigid word grants moreso like if i say send a swarm of opus agents that just works too yanno? A is good though but it should be override <anytime> or override not just override and override 4h; override 15m please; may an override travel by relay?; q1 -- yes; An override covers only the session where the owner typed it"` — store r12, step owner-override-one-route
- owner, 2026-11-10T15:04:00-06:00: `"i'd say option e works for now with a revisit maybe to threshold lanes if it turns out to be problematic; false alarm; b ... this is fine; A is fine -- but the coordinator probably has way more data on how hooks have been acting than your small sample size does"` — store r5
- owner, 2026-11-06T17:44:00-06:00: `"why do you need the text to fix this? the problem occurs in a uniform way and u dont need to see it for the fix do u"` — store override-status-block-320, step override-strips-status-block
- waiting/answers/answers-guard-allows-delete.json; outbox old line 969, 2026-11-12T15:46:25-06:00, store text: Owner page save, 15:46 CST Nov 12, item 635 (answers-guard-allows-delete), pick a: allow a delete. The guard refuses set, update and str_replace on the answers files; a delete passes. This is the widening option, which the owner picked over his earlier shared-tool ruling. PR 2971 still waits on item 636. — store answers-guard-delete-passes, step answers-session-write-guard
- record, 2026-10-14: A command that needs the owner's answer runs alone, ruling text: `An agent never chains a command that needs the owner's answer onto other commands in one shell call (owner, 2026-10-14).` — ask-commands-run-alone, no step
- record, 2026-11-23: A bare merge in a merge-tool repo is denied, ruling text: `` Orchestrator call (lane bare-gh-merge-ask), changed by the owner's sort of 2026-11-23 11:07 CST (decision `guards-never-ask`). `` — bare-merge-asks, no step
- record, 2026-10-17: Cull the guards with recorded wrong refusals, ruling text: `` It sits beside decision `cull-rules` (how a cull runs, owner ruling 2026-10-17). `` — cull-guard-wrong-refusals, no step
- record, 2026-10-17: How a cull runs, ruling text: `Owner ruling, 2026-10-17 11:56 CDT.` — cull-rules, no step
- record, 2026-10-13: guard.log is read daily, by a note, ruling text: `` Owner, 2026-10-13. `hooks/guard_core.py:record()` appends one line per refusal, ask or note to `~/.claude/guard.log`. `` — guard-log-read-weekly, no step
- record, 2026-11-07: A Stop refusal's steps live in this record, not in chat, ruling text: `Question: where does a Stop refusal's remedy live when the owner sees the refusal in chat?` — guard-remedy-not-to-owner, no step
- record, 2026-11-01: A guard that cries wolf is spent, ruling text: `` Rule `verification-trust-guard-after-red`: a guard is proven only after it goes red on the defect it guards. `` — guard-that-cries-wolf-is-spent, no step
- record, 2026-11-23: Hook guards never ask, ruling text: `Question: what does a hook guard do with an act it would have asked the owner about?` — guards-never-ask, no step
- record, 2026-12-22: A passing round or fix check ends the review, and after a failed round 3 what works lands and the rest goes in a new pull request, ruling text: `` owner, 2026-12-22 23:31 CST, relayed (ruling `own-no-fourth-review-round`, card 1256): "a) Remove them", to the option `a) Remove fourth rounds (my pick). Gain:… `` — hold-unsafe-after-round-3, no step
- record, 2026-10-18: An owner override lets a refused or asked act through, ruling text: `` The owner starts a prompt with the word `override`, or puts it alone on a line of a prose prompt. `` — owner-override, no step
- record, 2026-11-23: A plain push is refused for main, an agent branch or an every-branch push that would update main or send an agent branch, and allowed for a stray branch, ruling text: `No plain push asks.` — plain-push-asks, no step
- record, 2026-10-30: One question form, one guard, for the chat box and the waiting page, ruling text: `` Owner steer, 2026-10-30 12:50 CDT: a question to the owner has one form and one guard, for the chat question box (`AskUserQuestion`) and for a waiting-page item… `` — question-form, no step
- record, no date: A refused tool call reaches the owner, ruling text: `Owner-side goal: when the auto-mode classifier refuses a tool call, the owner hears of it in the session's reply.` — refusals-reach-the-owner, no step
- record, 2026-10-22: No STE hook runs on a write; CI carries the lint, ruling text: `` Owner, 2026-10-22 10:10 CDT: `settings.json` wires no STE write guard (`ste_gate.py`) and no markdown sweep (`md_sweep.py`). `` — ste-guard-fixes-not-nags, no step
- record, 2026-11-25: The in service state turns a stale hook off, ruling text: `` Owner, 2026-11-25 11:08 CST, question Q11 (second half; the first half is quoted in decision `owner-override`), on going 'in service':… `` — in-service, no step
<!-- concept-rulings:end -->
