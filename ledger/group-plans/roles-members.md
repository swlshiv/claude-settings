# roles: members

Source: origin/main docs/decisions (281 records), origin/roadmap roadmap/rulings (471 ids), concept-census (99 roles rows), 04:3x CST Nov 29 2026. Test used: the ruling's subject is a session role (coordinator, triage, batch runner, consultant, lane, arbiter, the owner's own sessions): its powers and limits, who starts, archives or holds it, how it picks hats, how roles hand work or words to each other. Agent roles (builder, reviewer, test-author, refuter, designer, Explore) go to the agents page. Pick 3a: a ruling that also fits merging is listed here whole.

## Members

- record: session-tiers
- record: lanes-start-as-agents
- record: runner-state-on-record
- record: standing-merge-grant
- record: lease
- record: gripe-loop
- record: brief-ids-in-roster
- record: spawn-searches-existing-builds
- ruling: r30
- ruling: own-consultant-speaks-for-owner
- ruling: own-consultant-builder-hat
- ruling: own-consultant-relay-allow-a
- ruling: own-845-a-keep-3310-consultant-tag
- ruling: own-747-role-layout
- ruling: r33
- ruling: r52
- ruling: own-batch-runner-scales
- ruling: own-runner-workflow-optin
- ruling: own-runner-handoff-resilient
- ruling: own-runner-merges-plan-order
- ruling: own-rolling-combine-train
- ruling: own-never-idle-order-ranks
- ruling: own-plan-is-the-one-queue
- ruling: own-r12-standing-merge-authority
- ruling: own-3474-any-standing-merge-c
- ruling: own-everyone-merges
- ruling: own-lanes-merge-claude-settings-prs
- ruling: own-self-merge-and-combine
- ruling: own-merge-or-hand-off-by-speed
- ruling: own-806-d-handed-in-only
- ruling: runner-merge-main-grant
- ruling: own-overlaps-standing-grant
- ruling: own-draft-rebase-lanes
- ruling: lane-draft-pr-grant-owner
- ruling: pr-close-by-batch-runner
- ruling: own-triage-merges-page-prs
- ruling: triage-builds-via-agents
- ruling: own-subagents-allowed-triage
- ruling: own-tiny-fixes-b
- ruling: coordinator-spawns-refuter
- ruling: drain-first-hold
- ruling: lane-hold-new-lanes-384
- ruling: lane-hold-owner-asks-387
- ruling: lane-hold-gap-fixes-410
- ruling: hold-lets-gap-fix-lanes-start
- ruling: own-no-new-sessions-now
- ruling: own-search-before-spawn
- ruling: carry-base-pr-needing-lane
- ruling: own-local-autonomy-like-cloud
- ruling: r13
- ruling: own-819-b-slug-or-role
- ruling: own-ids-by-harness-roster
- ruling: r22
- ruling: r46
- ruling: ow-06-archiving-step-han
- ruling: ow-07-archiving-step-han
- ruling: r54
- ruling: r56
- ruling: r51
- ruling: ow-12-q-max-past-rates-a
- ruling: r53
- ruling: handoff-owner-waits-ask
- ruling: audit-reads-main-every-role

Counts: 8 records, 55 store ids (63 members).

## Left out

Records (census rows and title scan):
- agent-model-cap: agents page; its session-role rows are carried by own-747-role-layout, r33, r52.
- design-agents, lane-brief-from-step, plan-refuter, agents-get-standing-rules, resume-any-finished-409a: agent roles or brief templates, agents page.
- batch-freeze-lane-set: batch build mechanics, retired at the cutover; merging page.
- lane-by-slug, lanes-start-in-tool-worktrees, pr-create-session-link, sendmessage-session-id-refused, start-session-not-pretooluse, start-checks-after-call: a guard or hook's refusal; guards or hook-plumbing page.
- lanes-run-no-full-ci-job: CI scope for a lane; ci page.
- pr-ledger: PR next-act ledger; merging page.
- session-board-mod-limits: mod limits; mods page.
- skill-edits-follow-work: skill edit order; records-prose.
- stalled-steps: step status and stale drafts; roadmap upkeep, not a role power.
- session-messages, mailbox-replaces-send-message, own-local-session-ids-exist: how sessions talk; messaging page.
- precompact-handoff, own-810-subagent-writes-handoff: handoff and compaction page.
- questions-go-to-owner, own-goal-dont-wait-on-me: owner-questions page (r13 holds the lane-to-parent rule).
- grant-reaches-lanes, relayed-grant-read-from-page, auto-mode-owner-acts, owner-override: owner-grants and guards pages.
- usage-brake, session-record-gone-folder: not role rules.
Store, census rows:
- ow-14 (same as r51), ow-16 (r52 and r53), ow-18 (r54; R55 is merging), ow-25 (same as r56): duplicates of a listed id.
- ow-11, r50: CI red-job wake wiring; ci page (r53 holds the role routing).
- ow-32, c107-probe-done-no-report, own-744-b-start-both, prose-lane-builds-code-steps: one item's act or build order, no role rule.
- backlog-drain-plan, r23, r25, r42, r55, own-572-a-ledger-by-age-only, paused-session-prs-revived, coordinator-close-drafts-on-closed-bases, consultant-no-step-per-open-pr, roadmap-vs-landed-sweep: drains, ledger and queue acts; merging or roadmap.
- own-755-a-builder-by-kind, resume-any-finished-409a: agent role effort and resume; agents page.
- own-obey-consultant: superseded by own-consultant-speaks-for-owner (its own text says so).
- own-854-consultant-pick-keep: subject is send_later waits.
- own-809-let-go: superseded; hook card.
- own-841-degen-coordinator-spawned-only, r44-child-fix-lanes-scope: child-repos handover and scope.
- r6, r19, r47, r48: records, debts, roadmap order, step tagging; records-prose or roadmap.
Store, census missed (read, not added): own-merge-or-combine-by-speed, own-ready-gate-unrelated-prs (merging pilot, no role named); stale-draft-joint-pass, own-660-repos-allowed (act-specific); coord-836-b, coord-837-d, coord-* picks (guard details); own-777-a-lanes-stay-auto (auto-mode); r8 (model table home, agents); own-spawn-model-below-role-pick, own-761-d-task-scoped-opus (model floor, agents).

## Probes

- Who may merge a PR, and who hands off to the batch runner? own-everyone-merges (also own-merge-or-hand-off-by-speed).
- Whose word does the consultant carry, and what may it do? own-consultant-speaks-for-owner (also r30, own-consultant-builder-hat).
