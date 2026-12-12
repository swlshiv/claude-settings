# Restart: lane "claude-settings guard split"

Written 14:06 CST Nov 29, 2026, at the owner's 95% weekly-usage hard stop. For a fresh session on Windows, under another account, started by the new Sim Manager session. Repo: swlshiv/claude-settings, which is public (no secrets or personal data). This lane reports to Sim Manager. Owner questions go to Sim Manager, never the question box.

## Goal

Split `hooks/guard.py` into family modules, so guard.py keeps only the loader, dispatch and a one-line-per-rule index; "fix the practice, not the size" (owner, 19:06 and 19:09 CST Nov 25, relayed). Land faster by fan-out (owner, 17:28 CST Nov 28, relayed). Phase 1 is pure moves; phase 2 (the `RULES` loop) goes last.

## Do first, on a fresh Windows checkout

1. Clone swlshiv/claude-settings, or fetch it, and check out `origin/main`. Confirm the checkout and branch before any git write.
2. Read: `.claude/rules/hooks.md` ("Adding a guard rule"); decision `guard-split-by-family`; decision `pr-review-record`; decision `hold-unsafe-after-round-3`; `merge/merge.py --help` for `--review-record`, `--ready` and `--confirm`.
3. Read each open PR's state by REST (`gh api repos/swlshiv/claude-settings/pulls/<n>`) and its review records (`gh pr view <n> --comments`).
4. Ask Sim Manager whether usage allows work, then go on with "Next acts" below.

## Landed this lane (all reported to Sim Manager)

- PRs 4025, 4031, 4036, 4026, 4027, 4030, 4051, 4055, 4050, 4056 and 4074 (paths move), and 4076 (scratchpad-owner move). PR 4016 was closed.
- PR 4101, rule9 move into `hooks/guard_rule9.py`: merge commit 8f4b11f25c, 12:01 CST Nov 29.
- PR 4105, load-brake move into `hooks/guard_load_brake.py`: merge commit b602d762ab, 13:37 CST Nov 29.

## Open PRs and branches

- **PR 4107**, two load-brake tests re-pointed to read `guard_load_brake` (not `guard`), and guard.py's unused `LANE_TAG` re-export dropped.
  - Draft, branch `lb-test-reach`, head df7f636da1.
  - Review so far: round 1 (reviewer haiku) PASS on ccdd0f21b9; fix check (reviewer sonnet) FAIL on b175e87b2b, because a comment named the wrong importer. df7f636da1 fixes that comment.
  - Next act: a round 2 review (reviewer sonnet) of the whole PR. Then merge `origin/main` in (it has PR 4105 now), run `merge 4107 --ready`, mark it ready, and merge on green.
- **PR 4073**, the stall hook sets only the janitor's agent marker (`export CLAUDE_AGENT_ID=<id>; <cmd>`) on a worktree agent's background call.
  - Draft, branch `stall-watch-worktree-marker`, head e2f3ca2c6f; its ready checks passed on 1da5d6472.
  - The owner "Approved" option (a) at 12:11 CST Nov 29 (quoted in the PR body), for this PR as reviewed.
  - **When on mac only.** Its post-merge measure needs a worktree-isolated agent on a Mac install, and Windows cannot prove the macOS marker read.
  - Next act, on a Mac: merge main, `merge 4073 --ready`, mark ready, merge on green, install. Then measure: a worktree agent's background command starts through the hook-written form, and `hooks/proc_env.py` `entry_value` sees the marker. If it fails, run `git revert -m 1 <merge commit>` on a branch from main at once, and report.

## Move order left

1. Spawn family (brief, role-model, opus), into `guard_spawn`. It goes last of the moves. `owner_names_model` and the lane_start group stay in guard.py until then. Before you start it, check open PRs 3974, 3924, 3339 and 3286 for clashes.
2. Pages, only after PR 2851 lands (it also needs PR 3770).
3. Leftovers (sendmessage, browser write) and the index sweep.
4. Phase 2: the `RULES` loop.

## Re-port list

Stale drafts to re-port onto the split modules as each family moves; close none without the owner's word: 3575, 3770, 3659, 3709, 3328, 3339, 3286, 3789 and 3952. PR 3962 also conflicts in guard.py and is not on the list. PRs 3339 and 3286 conflict next to the moved load-brake units; the move did not change that conflict.

## How each move PR runs (the recipe)

1. Free-range check: for each open PR that touches guard.py, run `git merge-tree` against the branch, and stop on a clash inside the units being moved.
2. Builder (sonnet, high effort): cut the units byte for byte into `hooks/guard_<family>.py`.
   - Add the `# INSTALL_ID = "uninstalled"` stamp line, a `_FAMILY_MODULES` entry (the new tail), a loader slot, and a `from guard_<family> import (` re-export with one name per line.
   - Never `import guard`. `_HERE` comes from `guard_core.HOOKS_HOME`.
3. Test-author (haiku): re-point the tests, red first, then green, with a `Red-run:` trailer. This covers the fail-closed tail check, the `test_guard.py` arm key, a `GUARD_MODULE_FAMILIES` row in `hooks/mutate_guard.py`, a pin test in `hooks/test_mutate_ci.py`, and any `patch.object(guard, ...)` on a moved name.
4. Local proofs, each through `verdict`, never piped:
   - `python3 lint/guard_move_proof.py origin/main HEAD --changed _FAMILY_MODULES`, on committed HEAD;
   - `python3 lint/check_mod_versions.py` (a changed mod needs a version bump);
   - `GUARD_FAMILY=<family> python3 hooks/test_guard.py`;
   - `python3 -m unittest test_mutate_ci` in `hooks/` (no pytest);
   - `cheap-lints main`.
5. Sweep the cites of moved names in records and comments: grep for every importer and definer, never guess. Then do round 1 (reviewer haiku) and fix checks (reviewer sonnet).
6. Make each record only with `merge <pr> --review-record --head $(git rev-parse ...)`, never by hand. A PR takes one round 3. A changed record needs a PR body line `Rules checked: <record> — no change`, with nothing after it.
7. Run `merge <pr> --ready` in the background, grep the whole "pass on <sha>" line from its output, then `gh pr ready <pr>`, then a one-time CI check-in. Merge on green with `merge <pr> --confirm`. PR checks run 40-60 min (9 runs).

## Waiting on the owner

- `question-25`, via Sim Manager: options (b) or (c) for PR 3991's exemption gaps. The lane builds neither.
- `R-ready-subagent`: unbuilt until the owner rules.

## Guards owed (mistakes this lane made)

- step:record-head-matches-live
- step:record-via-merge-tool
- step:ready-checks-in-local-proof (mod versions; rules and records move together)
- step:comment-importer-cites
- step:free-range-refs-cleanup (builders leave temp refs they cannot delete)
- step:resume-needs-live-worktree

## Notes sent to Sim Manager, not built

- Stale `HAIKU_ROLES` "home hooks/guard.py" cites in guard.py, mutate_guard.py and mods/session-board/hooks/lib.mjs.
- PR 4074 nits.
- `hooks/start_check.py` holds its own copy of the lane tag, beside `shared_names.LANE_TAG`.
