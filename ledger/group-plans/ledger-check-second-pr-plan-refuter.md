# Refuter verdict: second PR of step open-sheet-stays-current

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ledger-check-second-pr-for-refuter.md

## Plan, word for word

**Verdict: revise.** Extra parts in the input: none. The file holds the planner's task brief and its plan, word for word. The plan's own "Brief, word for word" names a different file, `ledger-check-second-pr-brief.md`; that file is the planner's input and I treated it as such.

The plan reaches the outcome in outline. Two flaws change its steps: PR C's reminder only works once the session has already pushed, and the L5 path keeps an old weak proof.

**1. Premises**
- **P1 holds.** PR 4251 (the checked ledger push) is in origin/main (`git merge-base --is-ancestor` passed).
- **P2 holds.** `lint/check_ledger.py` `open_prs` returns only the set of open PRs. In `has_cite`, `any(n not in live ...)` lets a number that is no PR count as a cite. `hooks/reread_check.py` `read_pr_states` caps at `PROOF_MAX_IDS = 24`.
- **P3 holds.** In `problems`, the L5 done branch calls `has_cite(line, opened, decision_file)` with no owner sheet.
- **P4 holds.**
  - `feedback_guard.py` `_form_reason` refuses a ruling or task home outside `HOME_KINDS`.
  - Three readers go through `ruling_home.resolve_values` and its `_list_refs`: `_held` (closed notes), `ruling_home.run` (memory `home:` lines), and the step homes in `guard_handoff.py` (about line 354).
- **P5 holds.** `bin/push-ledger` `main` writes no local file.
- **P7 holds.** The preview shows 160 L2 in group-plans, 38 SHAPE and 3 L5, all on the open sheet. The done and owner-decisions sheets show none.
- **P8 holds.** `run_nudge` runs at Stop, from the hook entry that calls `precompact_handoff.py --nudge` in `settings.json`.
- **"B refuses 0 of today's inbox items" holds.** The inbox has no `[closed]` token, which is the only closed form `feedback_guard.item` reads. No memory `home:` line names `ledger`.
- **Unknown: the 18:12 cite for merging A first.** By date, "the staleness check" most likely meant PR 4251, which has merged. Merging A first still holds on L6 grounds alone: once a weak done line is pushed, it can never be removed.
- **Unknown: F11's exact ask.** I found no review text for F10 to F12 on main or in the plans folder.

**2. Simpler route**
- **PR C:** key the push marker on the ledger folder, in one machine-level file, not on the session id. Every accepted push writes it, with or without `--handoff`. The Stop check reads it only in a session whose handoff names the folder.
  - Cost: the same one file-exists check per Stop.
  - Q4 then matters only for the pointer check, not for the reminder.
  - What it gives up: a little more logic to tie the marker to the right session.

**3. Gaps (these change the acts)**
- **PR C depends on the state it is meant to recover** (rule `verification-recovery-independent-of-state`).
  - `~/.claude/state/handoff/&lt;session_id&gt;.ledger.json` exists only after a push with `--handoff` in the same session.
  - So a session that has not pushed yet gets no reminder. Neither does a new session id after `/clear`, a restart or a crash.
  - "Never pushing" is a hole already named in `ledger-push-rules-holes-plan.md`.
  - Add a test: no push yet, sheet stale, the Stop check blocks.
- **PR C may block when the session cannot obey.** It blocks once per new sheet time. Until the cleanup ends, every checked push is refused (201 problems today). Each sheet edit then brings a block the session cannot clear, so the reader learns to scroll past it. Arm the block only after the first clean push, or make it a notice until then.
- **PR A's L5 branch keeps the old proof.** An item that leaves the open sheet passes if any done line with its id has a cite. That includes old base lines and decision cites, because `done_bullets` covers the whole done sheet. Brief item 1 says the item "must land on the done sheet with that proof". Route this branch through the same merged-or-closed PR or owner-time test.
- **PR A's "each new line needs proof" will refuse continuation lines.** The done sheet has 28 lines that are neither bullets nor headings, in 781 lines. Wrapped text and sub-bullets would each need a cite. Define the unit as a new done bullet together with its continuation lines.
- **The 23:41 claim fails.** A Stop block goes to the Windows session, not to the owner on the Mac. His ask is met by one reply naming the branch `ledger/sim-manager` and the file path, plus pushes on time. Put that in the done condition, not in PR C.
- **The owner's 17:59 and 23:47 words have no measure.** The plan sets no size target for the cleanup; the open sheet is 162 KB now. The done condition should at least report the open sheet's bytes before and after, against `FILE_CAP`.
- **A possible fourth reader.** `hooks/question_form.py` `past_rulings`, about line 2235, treats `## Open gripes` bullets on the ledger sheets as past rulings. The question judge can refuse a question because of one. Under ruling 42d that may count as a ledger home. Name it for the owner; I make no claim either way.
- **PR B's ref filter may miss archive refs.** `refs/remotes/*/ledger/*` does not match `refs/remotes/origin/archive/ledger/...`, which rule `shared-trees-archive-then-delete` can create. Match on a path segment, or say why archive refs are left out.
- **Three lanes edit the same files.** A, B and C all edit decision `gripe-loop`, and B and C both edit `bin/push-ledger`. Name the merge order that clears the overlap; A first, as planned, is enough.
- **Risk, not a refutation.** The 159 plan drops by `--dropped &lt;path&gt;=&lt;cite&gt;` can all reuse one owner time. That is the "close everything it has forgotten" path the owner warned of at 23:50. Q1 leaves path drops on the old cites. Raise it as a question to the owner.

Files read:
- `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ledger-check-second-pr-for-refuter.md`
- origin/main: `lint/check_ledger.py`, `bin/push-ledger`, `hooks/ruling_home.py`, `hooks/feedback_guard.py`, `hooks/reread_check.py`, `hooks/precompact_handoff.py`, `hooks/question_form.py`
- `C:\Users\SHIVAM~1\AppData\Local\Temp\claude\650500ca57419506\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\scratchpad\preview.txt`

I started no background tasks.
