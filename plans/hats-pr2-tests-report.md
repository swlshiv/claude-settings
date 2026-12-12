# Hats part 2: the test author's brief and report

## Brief, word for word

Task: write the failing tests first for hats part 2 in swlshiv/claude-settings: in the cloud, a hat lease proves the merge role where today only a session tag does. Tests only; no product code.

Read whole, in this order (the last wins where they differ):
1. C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-pr2-brief.md
2. C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-pr2-plan.md (act 1 lists the cases R1 to R3, the refused-on-both cases, the controls and the cost pin, with file anchors)
3. C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-pr2-refuter.md
4. C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hats-pr2-picks.md (the owner's rulings 96b and 104b, and the Sim Manager's picks)

Probe: the plan's anchors were read at an older main. Fetch origin main and re-find each by name: in tests/guard/s13410-local-role.py the lease helper `lt_lease_clone`, `LT_LEASE_NAME`, `lt_cost_check`, the triage-proof cases PR 4256 added; in tests/guard/s13406-merge.py `ROLE_ENV`, `role_path`, `role_allow`; in hooks/guard_merge.py `_lease_proves`, `_own_role_proved`, `role_proof_hit`, `_unproved_confirm`, `STANDING_HOLDERS`, `ROLE_REASON`; hooks/lease.py and hooks/override.py `session_id_in`. If the code on main contradicts the plan, follow the code and say so.

Cases (decision test-practices: P2 red first through `bin/red-run` with a control that passes; P3 red for the NAMED cause; P12 extend before add, so add a lease-name parameter to `lt_lease_clone` rather than copying it; each fixture origin a real bare repo):
- Red on main, allowed after the build, each with NO `cs-build` tag and with CLAUDE_CODE_REMOTE set: R1 a cloud holder of lease/batch-runner runs `merge --role batch-runner` (its fixture transcript has NO get_session result, picks 5); R2 a cloud holder of lease/coordinator runs `merge --role standing`; R3 a cloud holder of lease/batch-runner runs `merge 12 --confirm --head <sha>` in the lease's checkout with no `cs-repo` tag naming that repo.
- Under 104b: a lane-tagged cloud session that holds lease/batch-runner is ALLOWED `merge --role batch-runner` after the build (red on main). Say in the case's comment that the owner accepted this until part 3, with the ruling's time.
- Picks 2, the revoke: a cloud session that recorded its role by lease and then gave the lease back (and one whose lease was lifted, held by nobody) is REFUSED at `merge 12 --confirm` when no role tag proves it. State in your report whether this is red on main or already refused there, by running it.
- Picks 4: a session whose role a tag proved in repo A and that holds only lease/triage in repo B is refused a batch-runner confirm in B (a non-matching hat lease proves nothing for the batch merge).
- Refused on main and after: the lease held by another session, free, or unreadable; R3 with the lease held in another repo's checkout; a `set_session_tags` call after the record with the lease held; a local session (no CLAUDE_CODE_REMOTE) with the remote id variable set. Each refusal's text names neither `lease take` nor `--role` (rule git-remedy-never-names-target).
- Controls that must stay as on main: the existing "a batch runner records batch-runner" case and the other tag-proved cases.
- Cost pin, modelled on `lt_cost_check`: at most 4 lease git starts for R1 and for a batch-runner confirm; none when a tag proves the role.
Tag each case `extended <file>::<case>` or `new: none covers <behaviour>` in a `Case:` trailer, with a `Red-run:` trailer per commit.

Prior work: PR 4256 (merged) built the triage lease proof and its cases in tests/guard/s13410-local-role.py; no open PR builds the merge-role lease proof (the plan's read of the open PRs' files).

Limits: run only the guard family or families that hold your cases, one at a time with GUARD_FAMILY=<name> through `verdict` in the background (wait for the notice; no sleep loop); never the whole hooks/test_guard.py, hooks/test_feedback_inbox.py, hooks/test_handoff_wave2.py, the scope detector suite, merge/test_merge.py, or the full `cheap-lints main`: the owner's rule for every agent; it wins over a general contract line and over your own definition's line about cheap-lints. Before the push run only the Code check (ruff) on your changed files and the Comment narration check on your diff.

Branch `hats-lease-merge-role` from origin/main in your worktree; plain push; open NO PR. Commit messages end with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`. Public repo: no secrets, no private repo names.

Report in 15 lines or fewer: head sha (full); each case with its tag, and red-on-main or refused-on-both as measured; the names the builder must provide or change (functions, parameters); each plan claim the code contradicted; anything red by surprise.

## Plan, word for word

**Done**
BUILT (tests only). Worktree: `C:\Users\ShivamSemwal\Clones\claude-settings\.claude\worktrees\agent-aa512b6e9822eea68`. Pushed to `hats-lease-merge-role`, no PR. Head: `7b2b7adea3e637567c136651b2a26212d72d093d`.
Files: `tests/guard/s13410-local-role.py` only. Helpers at 22-33 (`lt_config` takes `sub`), 74-101 (`lt_lease_clone` takes `lease`, `repo`, `lifted`), 716-793 (`lt_cost_run` takes `command`; `lt_cost_rows` shared loop). New cases at 553-663. Hat cost check at 794-814.
Checks: `GUARD_FAMILY=merge` red run on 34b6da0, 6 wrong of 935 (verdict `assert`). Ruff clean. Narration check clean. `check_red_run.py` clean.
Case tags, all `new: none covers …`:
- Red on main, allowed after build (cloud, no cs-build tag): R1 `--role batch-runner` (merge-role-proof), R2 `--role standing` (merge-role-proof), R3 `--confirm` (merge-confirm-repo), `-C` into held checkout (merge-confirm-repo), 104b lane `--role batch-runner` (merge-role-proof).
- Cost pin red on main: "call was deny, want allow" (named cause merge-role-proof).
- Refused on main and after: other holder, free, given back, lifted, unreadable, triage-only holder, standing other holder, set_session_tags after record, local remote-id, local CS_SESSION_ROLE confirm, lease in another repo via -C, picks 4 (cs-repo o/a tag, triage lease in o/r), revoke (recorded role file, given back or lifted).
- Controls, allowed on main: tag-only runner with no lease, with another's lease, and tag-proved confirm.
- Picks 2 revoke: refused on main (no tag). Measured, not red.

Builder must provide:
- `_lease_proves` widened to hat roles, with the lease read outside `if own_id and transcript`.
- `role_proof_hit` gated on `is_cloud()`, reads lease at cwd toplevel; batch-runner reads `lease/batch-runner`; standing reads `STANDING_HOLDERS`.
- `_unproved_confirm` cloud arm reads `lease/batch-runner` at the -C or cwd checkout, after the tag check.
- Respect `tagged_after` on the lease arm.
- No refusal may name `lease take` or `--role`.

Plan claims the code contradicts: none on anchors. Anchors moved as the brief said (`lt_lease_clone` now 74, triage section 541-548). Picks 2 contradicts s29942 TX_A (below).

Red by surprise: none beyond the expected six.

**Input Needed**
- Picks 2, read literally, turns a main allow into a refuse. s29942 TX_A (lane tagged `cs-build:lane`, `cs-repo:o/a`) confirm is allowed on main, and a no-cs-build-tag re-read would refuse it. I did not encode the conflicting variant. Owner or Sim Manager to choose a narrower rule.

**Deviations**
- Co-Authored-By is Haiku 5.5, the true model, not the brief's Fable 5.2.
- Comment-only edits came after the red run (narration fixes). Logic unchanged.
- No mutant: no build this round. Post-build mutant still owed.
- `lease show batch-runner` in ROLE_REASON is not pinned by any case; no case was in the brief.

**Next**
- Builder on the named symbols, then the `red-run --replace` mutant for R3 and the revoke cases.
- Measure the `lease take batch-runner` classifier verdict in a cloud session.
