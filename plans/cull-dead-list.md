# Cull dead list (origin/main 8dc2126d70, cull-rules.md, Sonnet audits 10:3x CST Nov 29)

Form: slug | concept | s/f/c | live home | reason

## Open question for the plan
Rule building-guard-needs-incident says a guard's record names the mistake and the harm it stops. A (c) delete of a guard record therefore loses that record, unless the guard's own code or refusal text holds the mistake and the harm. Chunk aa kept guard records whose incident lives only in the record. The other chunks did not test this. Each (c) guard record below must pass that test before it is deleted.

## Chunk aa (72 judged; 5 dead, all c; 17 unsure and kept)
- cite-by-id-refuses-unread-file | guards | c | hooks/guard_cite.py UNREAD_REASON (:165), tests/guard/s15918-cite.py:30 | the refusal text (:170) and lint/test_retired_names.py:50 cite the slug, so re-point both
- catalog-cells-never-cut | hook-plumbing | c | lint/hook_catalog.py:76 CELL_CAP, test_hook_catalog.py:1894 | the record's remedy conflicts with the test comment at :1751
- default-branch-read-order | git-shared-trees | c | hooks/git_reads.py read_default_base, resolve_default_base; guard_push_delete.py:70 | the order and the fallback are both pinned by tests
- bare-merge-asks | merging, guards | c (s overlap with guards-never-ask) | hooks/guard.py:3697 rule bare-merge; guard_merge.py uses_merge_tool | the refusal text at guard_merge.py:354 cites the slug
- ci-wait-cap-guard | background-waits, ci, guards | c | hooks/guard.py:4441 rule ci-wait-cap; guard_ci_wait.py ci_wait_hit; ci_wait_cap.py | the mistake and the harm already sit in guard_ci_wait.py
- Kept: archive-then-delete-join, brief-destructive-git, commit-hook-bypass-refused, commit-refuses-conflict-markers (each kept because its incident lives only in the record); agent-no-remote-tools, a-branch-is-redundant-by-patch-not-by-ancestry, all-repos-switch-together, batch-freeze-lane-set, ci-unknown-is-red, claude-md-shrink, claude-md-change-is-flagged, config-watch-fast-exit, dependabot-security-only, detached-launch-refused, agents-wait-with-monitor, cost-line-pinned, duo-fold-tool
- Stale outside this list: skills/ci-hygiene/SKILL.md:59-63 still says repos other than degen and home batch.

## Chunk ab (72 judged; 5 dead: s 1, c 4; 23 unsure and kept)
- express-batch-per-act | merging | s | store r65 + record express-batch | r65 replaces r55 part 1; the owner words are in store r55
- hook-catalog-page | hook-plumbing | c | lint/hook_catalog.py:render, checks.yml:588, lint/test_hook_catalog.py | every ruling sentence has a case; no owner quote
- lane-by-slug | roles | c | hooks/guard_cite.py:lane_number_named, tests/guard/s15918-cite.py | the refusal text at guard_cite.py:316 cites the slug, so re-point it
- map-tested-by-line | map | c | skills/plain-english-map/scripts/map-check.mjs MAP11, tests/tested-by.test.mjs | 4 open debts name it as their decision, so re-point them
- mockup-home | design-ui, owner-questions | c | hooks/guard.py:mockup_home_hit, lint/layout.py:mockup_home_problem, skills/roadmap/build.py:mockup_misses | the owner ruling is word for word in store page-git-is-home
- Kept: guards-never-ask, guard-hooks-fail-closed, guard-command-position, guard-linked-node-modules, frozen-path-resolves-shell-vars, git-env-set-refused, guard-reads-wrapped-commands, guard-that-cries-wolf-is-spent, item-field-rendered, install-refuses-linked-tree, install-manifest-prunes, mods-install-via-marketplace, merge-confirm-repo, merge-union-reads-lost, merge-phase-timing (stale phase list), merge-lock, merge-deletes-batch-lanes, hook-inputs-carry-token-counts, feel-fix-waits-device-check, leftover-temp-reap, gh-api-budget, lane-brief-from-step, mistake-means-missing-guard

## Chunk ac (72 judged; 4 dead, all c; 23 unsure and kept)
- playwright-browsers-path | guards | c | hooks/guard_kill.py:playwright_path_hit, PLAYWRIGHT_PATH_REASON (hooks/guard.py:3578) | refusal text holds the causes and the remedy; re-point the cite in debt playwright-rows-measure.md:7
- rm-after-cd-names-absolute-path | git-shared-trees, guards | c | hooks/guard_rm_var.py:rm_after_cd_hits, rm_after_cd_reason; CLAUDE.md rule shared-trees-delete-names-absolute-path | the guard does what the record says; its cites are comments only
- mutant-anchor-census | testing | c | lint/check_mutant_anchors.py, checks.yml:616-622, stamp.json readyChecks | the check and its CI wiring carry every ruling sentence
- plan-needs-refuter | agents, review, records-prose | c | lint/check_plan_refuter.py, checks.yml:640 | least certain: the check does not read the model, date or verdict parts; a frozen note cites it at docs/debts/notes.md:1445
- Kept because a refusal text cites them: pipe-hides-git-failure, process-args-guard, octopus-push-refused, pointer-edit, protected-path, pr-create-session-link, ready-mcp-mark-guard, render-browser-no-keychain, recovery-independent-of-state, red-run-trailer-on-test-commits, refusals-reach-the-owner, rulings-declare-kind, review-log-hand-form, plain-push-asks
- Kept for other reasons (chunk ac): rewrite-cite-predates-ruling, rm-on-a-variable-needs-a-guard, playwright-install-once, red-run-copies-in-temp, one-browser-setup-no-apt, plain-diff-mod-limits (stale: the record says 20 s, the code uses 25 s), mutants-one-file-per-rule, notes-merge-union, opus-grant-expires (line 12 is superseded by ow-15)

## Chunk ad (66 judged; 11 dead, all c; 26 unsure and kept)
- scratchpad-commit-msg-owner | agents | c | hooks/guard_cite.py:scratchpad_commit_file; tests/guard/s16334-scratchpad-message.py | reason text cites it: re-point
- section-number-clash-ready | guards | c | lint/check_record_slugs.py:section_faults; stamp.json merge.readyChecks | step and CI env exist
- sendmessage-session-id-refused | messaging | c | hooks/guard.py:4419 rule sendmessage-session-id; lint/test_settings_matcher.py:309 | reason text cites it: re-point
- sim-boot-is-verified | ios-sims | c | hooks/sim_boot_record.py; hooks/test_sim_boot_record.py | reason text cites it: re-point
- stable-fallback-warn | install-stable | c | merge/launch.py; merge/install_from_main.sh:324; merge/test_launch.py:186 | WARN and fallback both tested
- stale-safe-force-push | git-shared-trees | c | hooks/guard_push_delete.py:push_verdict; tests/guard/s08727-push-delete.py | table, deny and remedy pinned
- stash-stack-is-a-shared-subject | git-shared-trees | c | hooks/guard_shared_tree.py:stash_takes_the_stack; tests/guard/s30130-rule9.py | remedy wording pinned
- two-worktrees-one-branch | git-shared-trees | c | hooks/guard_branch_worktree.py; tests/guard/s04342-two-worktrees-one-branch.py | reason text cites it: re-point
- verdict-pipe-refused | guards | c | hooks/guard_stream.py:verdict_pipe_hit; tests/guard/s06590-stream.py | every verdict pipe refused
- workflow-args-shape-check | agents | c | hooks/guard_workflow_args.py:workflow_args_hit; tests/guard/s29483-workflow-args.py | docstring holds the rule; reason cites it: re-point
- wsl-allow-list | windows | c | hooks/guard_wsl.py:_allowed; tests/guard/s06578-wsl.py | reason text cites it: re-point
- Kept (code or test cites it): windows-temp-sweep, session-end-sweep-is-disarmed-until-liveness-is-proven, source-prose-lint-ships-dark
- Kept (a sentence no check covers): tests-set-config, stale-cites-whole-tree, shell-scripts-check-out-lf, ste-guard-fixes-not-nags, zero-cases-fail, verified-trailer, stop-guardrail-became-a-command-hook, spawns-use-no-window, spawn-searches-existing-builds, sim-test-stops-a-crash-loop
- Kept (process rules or large specs): runner-state-on-record, safe-stop-queues-one-prompt, session-board-mod-limits, shared-resource-owner, shoot-is-one-shared-command, silent-undo-check-design, sim-test-is-the-one-boot-path, stale-install-cost, task-names-its-check, test-practices, unattended-sweep-stops-proven-orphans, where-else-judge-prints-places, worktree-setup-is-per-repo

## Totals
282 records at 8dc2126d70. 25 dead (s 1, f 0, c 24). 89 unsure and kept. The rest are clearly kept.
- All 25 are candidates only. The Plan's no-loss check (scratchpad cull-plan.md) drops any whose owner quote has no surviving home, and any whose path non-test code names.
- Chunks ab, ac and ad did not run the guard-incident test above. Their 19 (c) guard records each owe it before delete.

## Child-repo cites (Haiku grep 10:46 CST, local clones, 18 repos; read only)
- degen: mockup-home in 12 README.md files under docs/design/ideas-2026-11-21/screens/*/ (line 5 each).
- home and home-live: CLAUDE.md:40 cites bare-merge-asks; records/duo-simulator.md:77 cites sim-boot-is-verified.
- The other 15 repos have no hits. Not re-pointed: that is work in other repos, parked for the owner.

## Guard-incident test (Sonnet audit 10:48 CST, text read of origin/main 8dc2126d70)
- FAIL, so kept (the mistake or harm lives only in the record): map-tested-by-line, mutant-anchor-census, plan-needs-refuter, section-number-clash-ready, sim-boot-is-verified, wsl-allow-list, catalog-cells-never-cut (borderline), default-branch-read-order (its Home names guard_core.py, but the resolver is git_reads.py).
- PASS (14): lane-by-slug, mockup-home, playwright-browsers-path, rm-after-cd-names-absolute-path, scratchpad-commit-msg-owner, sendmessage-session-id-refused, stale-safe-force-push, stash-stack-is-a-shared-subject, two-worktrees-one-branch, verdict-pipe-refused, workflow-args-shape-check, cite-by-id-refuses-unread-file (borderline), bare-merge-asks, ci-wait-cap-guard.
- N/A, not a guard (3): express-batch-per-act, hook-catalog-page, stable-fallback-warn.
- Candidates left: 17. The draft then drops any whose slug or path non-test code names (refuter finding 2), and any the lost-quote check reds.

## Code-cite filter (refuter finding 2; git grep at origin/main, 11:2x CST)
- 13 of the 17 are cited by slug in non-test code (mostly refusal remedies), so they are kept: lane-by-slug, mockup-home, playwright-browsers-path, rm-after-cd-names-absolute-path, scratchpad-commit-msg-owner, sendmessage-session-id-refused, stale-safe-force-push, stash-stack-is-a-shared-subject, two-worktrees-one-branch, workflow-args-shape-check, cite-by-id-refuses-unread-file, bare-merge-asks, ci-wait-cap-guard.
- **Cull set (4):** express-batch-per-act (no cites), hook-catalog-page (cited in concept page hook-plumbing and docs/plans/restart-plan.md:415), verdict-pipe-refused (guards page, background-check-through-verdict.md:16, pipe-hides-git-failure.md:15, refusal-vs-rule.md:72, a test comment at tests/guard/s06590-stream.py:262), stable-fallback-warn (install-stable page, all-repos-switch-together.md:15, facts-line-checks-state.md:9, merge-reinstalls-from-main.md:13, stable-branch.md:13; test fixture keys in lint/test_compliance_probes.py).
- Each goes only if the lost-quote check (#4106) passes on the draft.
- Check simulation on #4106 at 85fe111b65 (all 24 c-rows deleted together): 7 red, among them verdict-pipe-refused. So the cull set is 3: express-batch-per-act, hook-catalog-page, stable-fallback-warn. Each must pass the check on the draft.
