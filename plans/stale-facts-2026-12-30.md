# stale-facts: design reports (2026-12-30)

Card 1471 options b, e and C as a flag, not a refusal (owner, 18:07 and 19:10 CST Dec 30).
Agent reports, not owner words.

## Report: planner (a4859afa5d4a0440c)

**C can be a mechanical check: a new guard rule that refuses a handoff line putting a changeable state word beside an id (`#6117 draft`, `card 1347, still open`).** The id is already the lookup, so the fix is to delete the word and add no command. Build it first, alone. Build b+e after PR 6117 merges.

Read at origin/main 5aa103e07 (origin/stable is the same commit) and PR 6117 head de172e604.

## Premises
- P1 [notes] The owner picked b and e, and asked for C to be more mechanical. Source: step `handoff-stale-guard`, 18:07 note. **Holds.** The answer file in this checkout still shows his earlier comment.
- P2 [read] The guard already judges every handoff write: Write, Edit, MultiEdit and readable Bash writes. Source: `hooks/guard_handoff.py:708-750`, `:1132`. **Holds.**
- P3 [notes] "Notes copy values because nothing stops them." **Fails in part.** The handoff prompt asks for copies: "the head commit" (`hooks/precompact_handoff_prompt.md:103`), "each open PR or branch, with its head" (`:126`), "A PR is `#N`, its head" (`:144`). The prompt must change in the same PR as the guard rule.
- P4 [notes] "The audit cannot read your page" (card text for b). **Fails in part.** The record branch holds each item's number and status in `waiting/items/*.json`, and one `git grep` reads them. They are only as fresh as the last export.
- P5 [read] PR 6117 changes the audit brief. **Holds.** It changes `audit_brief`, `run_audit_brief`, `sweep` and `run_session_end` in `hooks/swlshiv_precompaction.py`, plus `hooks/handoff_extract.py`. It does not touch `guard_handoff.py` or the prompt file.
- P6 [read] A flag instead of a refusal would work. **Doubtful.** The handoff warnings go out as a `systemMessage` (`guard_handoff.py:1241` on), not as `additionalContext`. Whether the model sees that message is unknown. A flag is also only advice, and the card says similar advice was ignored.
- P7 [notes] A session has acted on an old fact. **Unknown.** The refuter counted 31 old lines and found no act on one. The basis for the guard is the owner's ask (`building-guard-needs-mistake-or-grant`).

## False alarms, measured
I ran prototype patterns over 52 real notes files (2,772 lines). Only one is a live session handoff; the rest are record-branch notes, mostly older.

| Pattern | Lines hit | Reading |
|---|---|---|
| State word beside `#N` or a card number | 18 | 2 clearly wrong: "#745 green: merge" (a condition) and "Leave #68 unmerged" (option text) |
| `head <sha>` | about 30 | Many are fixed proof ("reviewed at head X") |

- **Do not refuse heads.** That rule would cry wolf. The prompt stops asking for them, and the facts file (PR 2) covers them.
- Drop "unmerged" from the word list, and pass "green" or "red" when a colon follows. Both known false alarms then pass.
- One false alarm costs one resend of the handoff, at most 10,000 tokens. So the refusal names every bad line at once, and runs before the `handoff-lost-ask` model call.
- An owner override lifts it, as for its sibling rules.

## PR 1: guard rule `handoff-state-copied` (can start now)
**Refuses:** a PR `#N`, `page:N`, `card N` or `item N` with a state word directly beside it.
- PR words: draft, open, ready, queued, pending, in review, green, red, running.
- Card words: open, unanswered, no answer.

**Passes:**
- final states (merged, closed, answered, withdrawn)
- text in double quotes (the owner's words) and closed code fences
- `P<n>` premise lines, which already carry a source and a check date
- any `#N` with no state word
- for an Edit, lines it did not add

**Not covered:** jobs, branch heads, free wording ("the lane is still building"), and Claude Code's own compaction summary, which no guard can edit.

Acts, in order:
1. The test-author writes `tests/guard/s<next free>-handoff-state-copied.py`, modelled on `s43870-handoff-item-desc.py`.
2. The builder adds the rule to `hooks/guard_handoff.py`: index entry, reason text, and a `handoff_state_hit` function next to `handoff_item_desc_hit` (`:470`). It is called in `judge_handoff_write` after the item-description check (`:739`).
3. Register it where its siblings are:
   - `hooks/guard.py:570`
   - `hooks/override.py:277`
   - `hooks/mutate_guard.py:4312`
   - `hooks/test_guard.py:274`
   - `tests/guard/s36421-override.py:2620`
4. Change `precompact_handoff_prompt.md:103`, `:126` and `:144` to say: write the id and the next act, never its state or head.
5. Add the rule and its table row to decision `precompact-handoff`.

**Cost:** 0 process starts, 0 files, 0 network reads. It scans text the guard already holds.

**Red-first tests** (`test-practices` P2, P3, P8, P9, P11). Each refusal case must print the rule's name.
- Refused: `#6117 ..., draft in review`; `draft #551`; `card 1347, still open`; a Bash heredoc write; an Edit that adds such a line; two bad lines, both named.
- Allowed, silently: the two false alarms above; `#6110 merged`; a quoted "draft"; a premise line; `reviewed at head 71d60b1`; an Edit elsewhere in a file that holds an old bad line; a file that is not a handoff.
- Fixtures use the real lines above.
- One mutant per exemption, and one with the call removed.
- One case pins zero process starts.
- Prompt check: a sample written as the new prompt says must pass the guard, so the two cannot drift.

## PR 2: b and e together (after PR 6117 merges)
1. **Facts script (e).** `run_audit_brief` also writes `state/handoff/<session>.facts`, inside the process that already runs. It holds:
   - each PR the handoff names or the session opened: draft, ready or not open, and its head
   - each named card's status, with the export commit's time
   - jobs still running, from `stall_watch.scan_jobs`
   - named branches' heads

   A failed read prints UNKNOWN, never "closed".
2. **Audit (b).** `audit_brief` names the file. Each handoff line it contradicts goes under STALE with the true value. For a changeable claim the file lacks (a CI run, a lease), the audit reads it now or says UNKNOWN.
3. **Prompt step 3.** The facts file outranks the compaction summary. This is the only cover for old values in the summary.
4. Add `.facts` to `sweep` and `run_session_end`, as PR 6117 does for its window files.

**Cost per compaction, 1 file and 3 or 4 process starts:**
- one open-PR list read per repo (more if it runs past 100)
- one `git fetch` of the record branch
- one `git grep`
- one `git ls-remote`, only when a named branch has no open PR

The card said "about three". One list read replaces one read per PR (`_goal_pr_state`, `hooks/swlshiv_precompaction.py:2126`).

**Red-first tests** in `hooks/test_precompact_handoff.py` and `test_handoff_wave2.py`:
- the PR was a draft and is now ready
- the card was answered since
- a job has ended
- `gh` fails, which gives UNKNOWN
- the brief names the file
- the process count is pinned
- the sweep removes the file

## How the three fit
The facts file says what is true now. The audit lists the lines that disagree. The guard then refuses the rewrite if it copies a PR or card state back in. That closes most of the gap the card named, "a session can still keep an old line", for PRs and cards. Jobs, heads and free wording still rest on the audit.

## Risks
- The first handoff write after PR 1 lands may be refused once per session for lines already there.
- Step `handoff-audit-prepared-list` plans a second PR that makes the transcript reader compulsory. It may touch the same audit code as PR 2, so build them in sequence.
- Merge each PR through the merge tool on its own green run (`merge-practices` M3).

## Deviations
- The prior-work search did not finish: this worktree has no record store, and the guard refused a run from the main checkout. Run `bin/item-search --prior-work` from a checkout of main before building.

## Input needed (not blocking)
- Refuse or only flag? I recommend refuse, with the narrow word list. Put this pick to the consultant or a refuter first, as `parallelism-keep-going` asks.

## Next
Refute this plan, then start PR 1. PR 2 waits for PR 6117.

## Report: refuter (ab07ae6c20384b126)

**Verdict: revise.** The direction holds: C can be a mechanical check, and b+e should wait for PR 6117 (the audit-brief change). Three things must change: the check should flag, not refuse; its word rule must be redefined; the heads edit must be narrowed.

Read at origin/main 5aa103e07 (origin/stable is the same commit) and PR 6117 at de172e604. I ran no builds or tests.

## Open pick: flag, not refuse
- **P6 (a flag only reaches a `systemMessage`) fails.** The same function that prints that message also prints `guard_core.CALL_CONTEXT` as `additionalContext` (`hooks/guard_handoff.py:1270`). `hooks/guard_run_cancel.py:294` already uses it. Decision `owner-override`, line 24, relies on that channel so that Claude sees the line.
- **The value is usually true when it is written.** It goes stale later. A refusal would block a correct line.
- **A flag costs less.** The fix is a one-line Edit. A refusal costs a whole resend, up to 10,000 tokens by the plan's own figure.
- **The harm is unproven.** Card 1471 (old facts after a summary) says no act on an old line was found.
- **What a flag gives up:** the session can ignore it. The card says similar advice was ignored, but that was general prompt text. Whether a flag that names the line gets ignored is unknown.
- **If flags are ignored,** add the lines to the existing Stop block, `rewrite_check` in `hooks/reread_check.py`. It blocks once per chain for the same text, and the fix is still a small Edit. It covers only the rewrite after a compaction.

## Premises
| Premise | Result |
|---|---|
| P1: the owner picked b and e, and asked about C | Holds. `waiting/answers/old-facts-after-summary.json` on `roadmap` has b, e and his note. The plan's remark that the file is out of date is itself now out of date. |
| P2: the guard judges every handoff write | Holds for Write, Edit, MultiEdit and readable Bash writes (`judge_handoff_write`, `handoff_shell_judge`). |
| P3: the prompt itself asks for copies | Holds (`hooks/precompact_handoff_prompt.md:103`, `:126`, `:144`). |
| P5: PR 6117 leaves the guard and the prompt alone | Holds. But it edits `docs/decisions/precompact-handoff.md`, which PR 1 also edits, so expect a possible merge clash there. |
| P6: a flag would not reach the model | Fails, see above. |
| P7: a session acted on an old fact | Unknown, as the plan says. |
| "`P<n>` lines already carry a source and a check date" | **Fails.** In the live triage handoff, P1 and P2 have no `Checked` date. P2 holds a stale-prone value: "card 1438 is answered yes; no answer". The exemption would pass it. |
| "Directly beside" defines the rule | **Fails.** The plan's own must-refuse cases, `#6117 ..., draft in review` and `card 1347, still open`, are not directly beside. |

## The word rule, tried on the live handoff
File: `/root/.claude/handoffs/b40c93ca-5216-548a-8fc0-a839141b3340.md`. I used my own approximate pattern, since the plan gives none.
- **It hit 3 lines.** Two were right: `#6122 draft` and `#6058 draft`.
- **One hit for the wrong reason:** `#6117 ready-made transcript reader`. "ready" matched inside "ready-made". The same line is stale-prone, but for "draft in review".
- **It missed the largest stale list:** `Page items (...), open: 1262, 1347, 1388, ...`, 14 open cards on one line. This is the card case the task brief names.
- The false-alarm figures come from tuning on the same 52 files, of which one is a live handoff. They do not support a refusal.

## Gaps
1. **Define the pattern.** State the allowed gap between id and word. Treat a hyphenated word such as "ready-made" as no match. Cover a list form such as `open: N, N, N`. Drop the `P<n>` exemption, or limit it to lines with a real `Checked` date.
2. **Do not ban all heads.** The planned prompt text says "never its state or head". A relayed merge yes binds to the head it named, passed as `--head` (`.claude/CLAUDE.md`, "Relayed yes"). Keep a head that was approved or reviewed. Drop only "current head".
3. **Rewrite one more sentence in decision `precompact-handoff`:** "for each `#N` to keep its head" (line 160). Adding a table row leaves the record contradicting the prompt.
4. **PR 2 needs one PR reader, not a second.** `reread_check.read_pr_states`, through `_goal_pr_state`, already reads PR states in parallel. `ci_wake.pr_fields` already returns `isDraft` and the head. Extend that path. If one list read is wanted for cost, put it in `ci_wake.py`.
5. **An open-PR list cannot say why a PR is absent.** Merged, closed and "not a PR" look the same. The audit needs the true value, so read each absent id once or print UNKNOWN.

## Simpler route
- **Keep PR 1 to three parts:** the prompt edit, one matcher in `hooks/guard_handoff.py`, and one `CALL_CONTEXT` line that names every hit. It needs no refusal text and no override entry. Check which of the other registrations a flag still needs.
- **It gives up** the hard stop.
- **b+e do the main work.** The audit hold already stops writes, sends and merges until the audit ends. So fresh facts reach the session at the moment stale lines matter. C adds cover mainly for a resume, a clear or a fork, where no audit runs.
- The order still works: PR 1 is cheap and can go first.
