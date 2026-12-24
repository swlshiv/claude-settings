# TASK BRIEF (word for word)

Task: plan how three guards in swlshiv/claude-settings recognise a lane once session tags are gone, so their tag reads can be removed without loosening them. Owner, 16:04 CST Dec 12: "I said everywhere" (tags retired everywhere). Work follows docs/plans/step-lease-readers.md, slice 7, on origin/main.

The three reads, in hooks/guard_merge.py:
1. `archive_hit`: the archive of a lane that still has an open pull request or a stranded branch. Today's gap: a lane that closed normally gave its lease back, so neither its lease nor (once tags go) its tag marks it as a lane.
2. `step_dup_hit`, the list arm: a second lane on a step that a live lane holds. The gap: a live lane that never took its lease or gave it back, and a checkout of another repo.
3. `_own_record_is_lane`: a session judging itself a lane. The gap: a lane with no `lane/` branch, no role file and no step lease, or a call that names no folder.

Leads from an earlier plan and its refuter (check each, do not trust it):
- `archive_hit`: a target whose own record names a `lane/` branch (`current_branches`, or `branch` in a desktop row) is a lane. A released lease record keeps no holder (docs/notes/idle-lanes-need-another-key.md).
- The step-dup arm that reads `created_sessions` works from the Lane brief line already and stays.
- Debt docs/debts/session-tags-not-readable.md: no session record scanned carried a tag; a desktop `list_sessions` row has cwd, branch, prNumber, prState, title; `get_session` adds originCwd, worktreePath and parentSessionId.
- `_archive_tags` returns None when the record has no `tags` key, so a cloud archive may be refused always. Check it.
- docs/decisions/lease.md holds the measured cloud id form.

Rulings: "Rule for every slice" in the plan: a new key refuses at least what the tag read refuses. Fixed numbers: no new count or time limit. Local lanes get no new brake. Do not plan trust_card_hit (page item 1260 waits on the owner), the idle-lanes list (parked), or the tag writers and shared plumbing (last).

Overlap: PR 5488 (batch runner removal, branch claude/retire-batch-runner-clean) edits hooks/guard_merge.py; name each act that touches the same lines. PRs 5490, 5504 and 5518 are mine and do not touch these functions.

Read code from origin/main with `git show origin/main:<path>` and name the SHA. The Mac is overloaded: run no test; use Read when the shell is refused.

Report: per guard, the key, why it refuses at least what the tag refuses (or the exact state it would let through and how likely that is), the cost, the red cases by file and existing case name, the files and records to change, and the order. Name each premise with its source. Say plainly when a guard is dead today because no record carries a tag, and whether removing the read alone is then right. Keep it to what a builder needs.

# PLAN (word for word)

# Plan: three lane guards without session tags

Read at origin/main `cf1ae7cc842`. No test was run and no file was changed.

**The point**
- One new key closes most of the gap in guards 1 and 2: `lease give` writes the last holder into the released record, on a new `last:` line.
- Guard 3 needs a different key: the `Lane brief:` line in the session's own first prompt.
- The tag reads do nothing on desktop today. In cloud that is unproven, so removing the reads alone is not safe there.
- Some rare states still get through. They are listed per guard, and the owner's "refuses at least" rule applies to them.

## Premises

| Premise | Source | Verdict |
|---|---|---|
| Tags retired everywhere | owner, 16:04 CST Dec 12; debt `session-tags-not-readable` | Holds |
| No record carries a tag | same debt | **Fails for cloud.** Its scan is desktop only and it lists cloud tags as unknown. `brief-ids-in-roster` measured a cloud `list_sessions` row with `tags` on 2026-11-15. |
| A cloud lane start needs no tag | plan slice 2 | **Fails.** `topic_hit` refuses a brief-line start with no topic or step tag (`guard_merge.py:4591-4594`, called at 4656). |
| `_archive_tags` returns None with no `tags` key, so a cloud archive is always refused | lead | Holds in code (4342-4346, 4461). The cause is earlier: `_scan` drops a cloud record with no `tags` list (`own_session.py:274`). Whether cloud leaves the key out is unknown. |
| A target whose `current_branches` names `lane/` is a lane | lead | True, but not enough alone. A lane may sit on a `claude/...` branch. I found no measurement of `current_branches` in a real cloud record. |
| A released lease keeps no holder | note `idle-lanes-need-another-key` | Holds (`lease.py:400`), but it can change: `give_result` already has the old record in hand (485-490). |
| The `created_sessions` arm needs no tags and can stay as it is | lead | **Fails.** Line 4810 drops a created session once any list row shows it. If that row has no tags, the lane is lost. This is a hole today wherever rows carry no tags. |
| The cloud holder equals the id in `list_sessions` | decision `lease`, measured 2026-12-22 | Holds |
| PRs 5490 and 5504 do not touch these functions | brief | **Fails as stated.** Both carry PR 5488 (batch runner removal), so they carry its hunks. 5490 also shows an older `_archive_lease_lanes` and `_brief_lease_hit`, so it needs a merge of main. PR 5518 does not touch them. |

**Dead today?**
- **Desktop:** yes. Guard 3 needs a cloud id (3252), guard 2 reads only the cloud tools, and desktop archives use the desktop record (4457-4460). Removing the reads changes nothing there.
- **Cloud:** unproven.

## Guard 1: `archive_hit`

**Key.** The target is a lane if any of these holds:
1. A step lease names it as the live holder or the `last:` holder.
2. Its record names a `lane/&lt;slug&gt;` branch.
3. This transcript started it with a brief line.
4. Its record has a `parent_session_id`. The desktop arm already uses this test (4385).

**What it then checks**
- Slugs come from 1 to 3. Repos come from the lease, the start call and `_branch_repos(ccr, [])`.
- Every branch the record names still goes through `_stranded_branch`, whatever its name.
- With no slug, an open pull request on a named branch refuses, as on desktop.
- With a slug or a named branch but no repo, it refuses.
- With no slug and no branch, it passes with no `gh` call.

**Traps**
- `_scan` must return a cloud record that has no `tags`. Only `archive_hit` uses `own_session_ccr`, so nothing else moves. Leave the tag results of `_scan` unchanged.
- `created_sessions` drops a session once any `archive_session` call names it, even a refused one (`own_session.py:240-247`). Key 3 must also read the archived set, or a retry passes.

**What gets through.** A lane that none of keys 1 to 3 finds:
- It never took its lease, the owner lifted it, a later lane retook the step, it gave the lease back before act 1, or the archive runs from another repo's checkout.
- With a parent, only a branch its record does not name is missed. With no parent, it passes.
- I expect this to be rare; it is unmeasured.

**New refusal.** A child session that is not a lane, such as triage, is refused if its branch is stranded. An archive copy clears it.

**Cost.** No new git start, because `tips` already fetches released records and then filters them (`lease.py:264-272`). It adds one transcript pass, and one open-list read for each extra source repo.

**Red cases,** `tests/guard/s14736-lane-closes-after-records.py`:
- Twin of "a target with no lane tag whose step lease was given back is allowed when its step's pull request is closed", with the pull request open: refuse. The original stays as the green control.
- "a lane whose open head is exactly its slug is refused", with an untagged record and a start call in the transcript. Add a second row with an earlier refused archive.
- "an incident lane: its branch is ahead of main in q_max…", untagged, with its parent.
- A record with no `tags` key and no parent: allow. It is refused today.
- Keep green: "a target tagged cs-build:triage is allowed, though a slug pull request is open".

## Guard 2: `step_dup_hit`, list arm

**Key**
1. The step lease is live (exists today).
2. The step lease is released, and its `last:` holder is a list row that is not archived. This is what the tag read catches after a normal give back.
3. A session this transcript started, dropped only when its row reads archived.
4. An open pull request on the step (`step_pr_hit`, any repo, unchanged).

**Other repo.** When the checkout is not the subject's repo, `_step_lease_hit` reads nothing (4761). Read `lease/step-&lt;slug&gt;` with the merge tool's `Host` instead: the ref, then the commit message through `lease._parse`. A 404 means free. Any other failure refuses. `step_pr_hit` already refuses on an unreadable repo, so this adds no new kind of refusal.

**Keep the whole-list rule** (4817). Key 2 needs the rows, and the unknown refusals then stay exactly as they are.

**Briefs must change first.** `_step_subject` raises when the target's record has no tags (4744), and 4804 refuses when there is no repo. Without a new source, every brief to an untagged lane is refused. Take the repo from the start call, the lease or the record's sources. Take the steps from the start call or the lease. `step_pr_hit` shares this function.

**What gets through.** A lane that another session started, with no open pull request, and that never took its lease, had it lifted, or gave it back before act 1. The start prompt tells a lane to stop unless the take succeeds, so this needs a hand-written start or the short time before the take.

**Cost.** No new read in the same repo. Two `gh` calls per step for another repo.

**Red cases,** `tests/guard/s42900-lane-step-dup.py`:
- "a second create_session tagged cs-step:dup-step-a is refused while the session an earlier create started carries the step…", plus a later list row for that session with no tags. The current code should allow this.
- "…is allowed when the step's lease was given back and the whole read holds no carrier", plus an untagged live row for the last holder: refuse. The same row archived: allow. The holder id needs a digit after `session_`.
- "a brief to a non-holder of a live step lease, sent from another repo's checkout, is allowed": add a twin where the subject's own repo holds the lease: refuse. The original stays green.
- "a brief to the step lease's own holder, whose tags name no step, is allowed", with an untagged target.

Whether the fake `gh` answers 404 for a lease ref is unknown. Many allow cases run from no checkout, so check that first.

## Guard 3: `_own_record_is_lane`

**Key.** Keep the checkout reads. Add the brief line of the session's first prompt, using `lane_brief_first_line` on the seed turn. `override._seed_record` already finds that turn, and its text says it is the cloud seed brief. Share its loop; do not write a second reader.

**Repo test**
- A claude-settings checkout, no checkout, or an unreadable origin counts as a lane.
- Another repo's checkout does not, unless the MCP call itself names claude-settings.

**What backs it up if the read simply goes**
- **`merge --ready`:** `_unproved_confirm` (3136-3144) already refuses it in cloud without a lane branch or a hat lease.
- **MCP ready mark:** `ready_mark_hit` needs a ready run that passed. It does not judge when the folder is not a merge-tool repo (3578) or the transcript is unreadable (3600).
- **`SendMessage` to a bare agent id:** nothing else refuses it.

So removing the read alone would loosen the last two.

**What gets through**
- A lane started with a tag but no brief line. `bin/lane-start` always writes the line.
- A claude-settings lane that sends to a bare agent id, or marks another repo's pull request ready, from another repo's checkout. The harm is low.

**Cost.** One read from the top of the transcript, stopping at the first owner turn. No git start.

**Red cases**
- `tests/guard/s29943-lane-may-mark-ready.py`: "an untagged record on main with no lease: an MCP ready mark is allowed", with a brief-line first prompt: refuse. The original stays green.
- `tests/guard/s15866-sendmessage-session-id.py`: "a lane's send to the bare agent id of a named spawn is refused" runs from no checkout. Drop its tags and add the brief line.
- Keep green: "a coordinator's send to a named spawn's bare id is allowed: only a lane is judged".

## Order

| Act | Files | Same lines as PR 5488 |
|---|---|---|
| 0. Measure one raw cloud `get_session`, one `list_sessions` row and one cloud lane's first record. Look for `tags`, `current_branches`, `parent_session_id` and the raw prompt. | none | no |
| 1. `give_result` writes `last:` (the send id, else the holder), and a reader returns released step leases. A lift writes none, because it reads only the sha. | `hooks/lease.py`, `hooks/test_lease.py`, `testing/lease_fixture.py` | same file, other lines |
| 2. Guard 3: add the key, then remove the tag read, `_tags_name_lane_merge_repo` and `_own_get_session_tags`. | `hooks/guard_merge.py`, `hooks/override.py`, `hooks/mutants/merge-role-proof.py`, s29943, s15866, s13406 | **yes:** 3159, 3215-3230, 3256, the mutant rows |
| 3. Guard 2: fix 4810, `_step_subject`, the last-holder arm and the other-repo read, then remove the row tag read. | `hooks/guard_merge.py`, s42900, s42910, s43932 | no |
| 4. Guard 1: `_scan`, then the new keys, then remove `_archive_tags` and reword `ARCHIVE_TAGS_REASON`. | `hooks/own_session.py`, `hooks/guard_merge.py`, s14736, s22192, s22669, s13406 | **yes:** 4039 and 4357, only if those texts change |

- Start act 2 after PR 5488 merges. Act 1 can start now and should land early, because only later give backs carry `last:`.
- Act 0 blocks the removals in acts 2 and 4, not their new keys.
- In each act, land the key with red cases first, then remove the read.

**Records to change**
- Decision `session-tiers`: the archive, step-dup and lane-proof bullets.
- Decision `lease`: record form, step lease, give back.
- `docs/plans/step-lease-readers.md` slice 7, and the rule index in `hooks/guard.py`.
- Debt `session-tags-not-readable`.
- Notes `lane-ready-claim-overstates`, `step-dup-live-untagged-allows` and `idle-lanes-need-another-key`. The last one's "no earlier holder survives" becomes false.

**Proof per act**
- `test-practices` P2 and P3: red on a named old commit, for the named cause.
- P9: one mutant for each tagged case removed or re-pointed.
- P12: re-point the cases above before writing new ones.
- `merge-practices` M3: a clean merge with the base tip and a green own run. M6: a fix check on review fixes.

## Risks
- Most archive fixtures get their slug from tags. Give them a start call in the transcript, not a `lane/` branch, so the pinned `gh` call counts hold.
- Three reads outside this task will break when the tag writers go:
  - `brief_hit` refuses a target with no tags list (4663).
  - `topic_hit` refuses an untagged start.
  - `_listed_rows` skips rows with no tags list (`own_session.py:430`), so a send to such a lane is refused.

## Input needed
- **Are the listed let-through states acceptable?** Strictly, each is looser than a working cloud tag. I recommend yes: closing them would need a new record of every lane, and act 0 may show the cloud tag read is dead too.
- **May the archive guard judge any child session, not only lanes?** Decision `machine-load-brake` says a parent id alone makes no lane. I recommend yes for this guard only, because desktop already does it. If not, drop key 4 and accept that a `claude/...` lane with no other key passes.
