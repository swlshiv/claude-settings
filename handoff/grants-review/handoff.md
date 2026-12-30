# Handoff: claude-settings grants and fences review

Final handoff of cloud session session_017No8scLxuhdPuf1ohSEEPn, 14:54 CST Dec 30, 2026. The owner is switching accounts, so a new session takes over. Session and agent ids of the old account are dead there. Check each fact before you act on it.

## Waiting on the owner in this session
- His ask, 14:48 CST Dec 30: "please commit your handoff and any other unsaved work and provide me the prompt that will be able to resume you from somewhere else". Prompt given in chat. This file, the feedback log and the sweep plan go to branch archive/grants-review-handoff.
- He typed "override usage-brake 15m" at 14:50 CST Dec 30 (good until 15:05 CST). The timed form works. "override compaction-audit 30m" was asked for and is no longer needed: the audit ran.
- 14:50 CST Dec 30, a message that starts "You are taking over triage and the waiting-page writer role" was typed here and its turn was interrupted; he then typed the override. It is the triage start prompt in handoffs/port-2026-12-30/README.md (branch roadmap). Not acted on. He was asked whether it was meant for the new triage session.
- Safe stop (last sent 14:49 CST Dec 30 by the session-board plugin in his place): no new work until he says go.
- Usage: 96% of the weekly limit at 14:48 CST Dec 30 on the old account; reset 09:00 CST Jan 3, 2027.

## Goal
- fb-1357-1 standing. Owner, Dec 21: "i ... need to see every grant and every not-granted", "every single item interviewed through to get my say so on". Rule item by item, a small PR per ruling.

## Working premises
- P1 [read] The override build is merged: #5999, 4af257e5ff, 05:54 CST Dec 28 (fb-1357-2). He approved it: "yes approved go" (page:1423 option a, 14:14 CST Dec 27). Scope is page:1409 option a, "Lift two, keep the Never ones" (14:34 CST Dec 26): his typed override lifts the git location variable limit and the role and model guards; the kill of pid 0, 1 or -1 and worktree-home stay never lifted. Source: GitHub REST; decision owner-override; ruling own-override-lifts-two-never-stay. Checked 2026-12-28.
- P2 [read] The used-up grants are cleared: #6070 merged as a7cc0c4b88, 06:29 CST Dec 28 (fb-1429-1, fb-1429-2, fb-1357-3). He approved the 23 deletes, "yes these shoudl be mechanically swept out as they go stale fast", and the 43 trims, "gotcha do so" (14:29 CST Dec 27). Source: GitHub REST; the feedback log. Checked 2026-12-28.
- P3 [read] On page:1427 he picked option b, "Move and refuse" (16:11 CST Dec 27), after his comment "Fix this mechanically, keep them in one area, if we don't have an area for it, we need to set up an area." (15:46 CST). My design: the area is roadmap/rulings/ on the record branch, where an entry leaves once its step is done or dropped; a yes only one session uses stays in its feedback log as `once:<act>`. Triage said at 19:25 CST that it files each new one-time yes there. Source: step used-up-grants-sweep on origin/roadmap; ruling own-one-time-yes-one-area. Checked 2026-12-27.
- P4 [measured] Auto mode refused a builder start for guard code twice, and a local run of the guard suites. Test-authors and reviewers ran single guard cases with MUTATE_ONLY in auto mode. Ask him on a refusal, never route around it. Source: this session. Checked 2026-12-27.
- P5 [measured] merge-role-proof refuses `--ready` from claude/exciting-faraday-grnoi9: the merge tool takes a cloud session only on a `lane/<slug>` branch. Triage marked PRs ready. The old triage session is gone; find the new one with `lease show triage`. Source: the refusal. Checked 2026-12-27.
- P6 [read] The old session pushed work to claude/exciting-faraday-grnoi9 only. His rule shared-trees-archive-then-delete allows archive/ branches for saving. Source: the session's git rules; CLAUDE.md. Checked 2026-12-27.
- P7 [measured] The merge queue runs more than a PR's own run: the guard mutation test in 8 parts, and tests that landed on main meanwhile. A red there is read from the queue run's jobs. Source: queue runs 52208712998, 52245168824, 52280159470. Checked 2026-12-28.
- P8 [measured] A ready PR takes no push (rule ready-pr-push): return it to draft with `gh api -X POST repos/swlshiv/claude-settings/pulls/N/ccr/convert_to_draft`, push, and have it marked ready again. Source: the refusal, 20:46 CST. Checked 2026-12-27.
- P9 [measured] The merge tool takes a review round only at the PR's live head, a fix check only from a head that a posted log names, and not `--kind docs-only` for agent-model-cap.md, which #6073 will edit. Source: three refusals on #6070, 05:57 to 05:58 CST Dec 28. Checked 2026-12-28.
- P10 [measured] A "queued" message can be wrong. GitHub's timeline (`issues/N/timeline`, added_to_merge_queue) decides. Source: #5999 at 05:18 CST Dec 28. Checked 2026-12-28.
- P11 [measured] After a compaction, the usage brake refused the handoff audit's command, while the compaction-audit guard refused handoff edits and git status until that audit ran. Each blocked the other from 07:21 CST Dec 28 until his timed override. No record holds this yet. Source: the refusals in this session. Checked 2026-12-30.

## Where things stand
- Checkout: branch claude/exciting-faraday-grnoi9, head 82402c3cd2, pushed, tree clean, no local branch with unpushed commits (checked 14:52 CST Dec 30). The two side checkouts have no unsaved files.
- swlshiv/claude-settings#6073 (open draft, no conflicts at 14:52 CST Dec 30), the one-time yes rule, head 82402c3cd2, base main a7cc0c4b88. All green at 06:48 CST Dec 28. Reviews: round 1 FAIL at c0fa3bd2dc, fix check PASS at 00650470e6, round 2 started at the PR's head and was cut off. No review record posted.
  - Live trial twice: 6 of 7 refused, 19 of 19 allowed; the seventh, R03, was mislabelled and is now an allow case. test_feedback_inbox.py was never run whole locally.
- The grants list: commit 16fcaed3b8, handoff/grants-review/used-up-grants.md. Five grants stay: Opus for the child clean-up (two lines), guard-split-by-family.md:14, shared-savings-mandate.md:13 and 25, docs/plans/switch-this-repo-page.md:13. Seven of the 43 trims in auto-mode-owner-acts.md were not made, since each quote is the only source of a live allow entry; he was told they stay.
- He was told that no override moves the model limit in his live settings.json, and that during an audit hold one single-use override does not pass a git location command (a timed one does).
- The old waiting page (MVCD3K3cQUZFi4g5VBAbYS) stays on the old account; the new triage session rebuilds it from git.
- Triage saved an earlier copy of this handoff on branch roadmap: handoffs/port-2026-12-30/grants-review.md. This file is newer.

## Work in flight
- step:used-up-grants-sweep, a one-time yes has one area and is refused in records: #6073, waits on three record fixes, round 2 and the merge.
- step:grants-list-rulings-dec21, delete and trim the used-up grants: done, #6070 merged; triage was not yet told that it closes the step.
- step:typed-override-lifts-hard-limits: done, #5999 merged; triage was told.
- No agents, servers, mail wait or check-ins run.

## Next steps
1. In #6073 fix three lines triage named from #6070's prose judge: docs/decisions/agent-model-cap.md:178 names hooks/guard.py as the home of `LANE_EFFORT`, triage says it is hooks/shared_names.py (check it); docs/decisions/auto-mode-owner-acts.md:142 and docs/decisions/claims-carry-backing.md:141 are unbacked.
2. Push, then round 2 with a fresh reviewer at the new head. It checks clean merges and no clash with #6070, that the `statuses` case goes red when that field is ignored, the "no new model call" cost claim, and false refusals.
3. On a pass, post the review record (command below). On green, have it marked ready and merged.
4. On a queue drop, read the queue run's failed job, then fix or re-queue (the waiting page layout-reads test is a known flake, step receipt-reads-clock, held by the CI speed lane).
5. After it merges: tell triage that both steps are done, tell him the used-up grants work is finished, and offer the clean-up command of rule reports-offer-sweep-after-merge.
6. File a debt for P11.
7. "I want consultant rulings shown apart from my own rulings in backlog checks." (12:06 CST Dec 24): docs/decisions/session-tiers.md line 14 states it. Whether a check does it is unknown.
8. Unsettled: which grant covers the trial's model calls (hooks/test_prose_judge.py --live). The Haiku probe grant names `claude -p` runs with a throwaway plugin.

## Files and commands
- hooks/prose_judge.py, hooks/feedback_guard.py, lint/ruled_store.py, hooks/test_prose_judge_labelled.json, CLAUDE.md, docs/decisions/cull-rules.md, docs/decisions/questions-go-to-owner.md, docs/notes/one-time-yes-judge-nits.md.
- Override spec: origin/claude/compassionate-wright-b5t3dx, handoff/grants-review/override-spec.md. Keep handoff/ out of any PR.
- Saved branches: archive/one-time-yes, archive/grants-cleanup, archive/typed-override-nested-case.
- Suites run through `verdict` with CLAUDE_CODE_SESSION_ID unset, and each CLAUDE_CODE_REMOTE* unset by name.
- Review record: `merge N --review-record --head <40-hex live head> --round 1:reviewer:sonnet:FAIL --round 2:reviewer:sonnet:PASS --net-value "not owed" --post`, in the background.
- `verdict cheap-lints --diff origin/main` in the background; `~/.claude/bin/mail read`.
- A changed PR description needs a new commit before the lint job reads it.
- His Dec 21 list, grants-and-fences.md, is on his Mac only.
