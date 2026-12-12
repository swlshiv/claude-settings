# Keeping session-kept files current: brief and plan (Plan opus, 09:43 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `git show origin/main:<path>`). Read docs/map/ first.

Outcome: text that a long-running session keeps for itself outside main stays current the way records on main must, and a whole file that has gone stale stops being something a session can lean on. The owner's words (09:33 CST Dec 2, 2026), on a proposal to cap the size of the session's ledger sheet: "the size is A problem but just if u cut space doesn't mean u stay current, i thought i have very strong enfroced ruligns that all prose needs to always be rewritten/kept current, now, it's fair that if the entire file is like stale and shd just not be referenced that maybe thats a gap in my planning? a one time cleanup for now is for sure approved tho btw, i'd send a planner to determine a route though". Earlier (08:52 CST): "isn't the fault here basically something about keeping old history rather than rewriting/ignoring/deleting what's no longer relevant?" and (09:17 CST) "I thought this is why we prefer byte limits over "line limits" because sessions/agents were gaming the line limits".

Read first, whole: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\stale-notes-plan.md. It holds an earlier plan on this and its refuter's verdict (HOLDS WITH CHANGES: the one-time cleanup carries most of the gain; a new claim line and a phrase check fail; a line cap misses the real write path). Do not repeat it. The one-time cleanup is now approved and is not your question.

The files in question (a planner session called the Sim Manager keeps them; plain files in C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger, pushed by its own script push-ledger.py to branch `ledger/sim-manager` of the repo, never merged into main): claude-settings-open-work.md (430,100 bytes; one line is a 126,399-byte event log), claude-settings-done-work.md, claude-settings-gripes-owner-decisions.md (the owner's words by time), handoff/sim-manager-handoff.md (an old handoff from another machine with a correction section stacked on top), group-plans/ (about 149 plan files, 1.3 MB; some paraphrase rules on main and were wrong).

Task, three questions:
1. Which of the owner's rewrite-in-place and keep-current rulings are actually ENFORCED by a check today, on what files, and by which check (file:symbol)? Start from root CLAUDE.md rules speak-rewrite-superseded-in-place, git-one-record-per-question, building-memory-is-short-term, building-land-design-or-abandon, verification-checked-reader-for-numbers, and skill fresh-prose (skills/fresh-prose), the handoff's size and rewrite guards (hooks/guard_handoff.py, hooks/precompact_handoff_prompt.md), the cull rules (docs/decisions/cull-rules.md), stale-cite and prose-judge checks under lint/. Say plainly where enforcement stops: which of these reach a file outside main or on a non-main branch.
2. The gap he names: a whole file that is stale and should no longer be referenced. What marks a file as live or dead, who retires it, and what stops a session from reading a dead one as truth? Weigh at least: (a) the ledger stops being a private store: its open items move onto the repo's existing record machinery that already has checks (the record branch and roadmap steps, the waiting page, docs/debts, docs/notes; skills project-ops, roadmap, waiting-page; decision session-tiers), so the Sim Manager keeps only pointers; (b) the ledger stays, with a small manifest that lists each live file with its owner and a last-rewritten date, checked in push-ledger.py at each push (a file not in the manifest, or a plan whose PR merged, is deleted in that push; a whole-file byte limit per file, since the owner prefers byte limits); (c) plan files become single-use: a plan is deleted when its work merges, with its rulings moved to the decision record first; (d) something better.
3. For the route you pick: each change with its home, its cost (process starts, files read, how often; rule outcomes-mechanize-rules bars work on every tool call and new long-lived processes; a check inside the one push script costs one run per push), the red test or measure that proves it, and what the Sim Manager must do differently day to day.
Rulings to weigh as arguments, not walls: the owner's instruction to the Sim Manager "You keep the two sheets" (two files only: open work and done work; plan files "are fine to keep", 20:08 and 20:14 CST Nov 28); building-one-home-per-capability; the rule that a design living only in chat is not done; guard-guards-mistakes-only.
Failure classes: a limit that is met by deleting true open items; a check that only moves the stale text somewhere unchecked; a rule with no check.

Report, at most 40 lines: the answer to question 1 as a short table of rule, check, reach; the route you pick and why the others lose; changes with home, cost and proof; risks; open questions for the owner as options with a recommendation.

## Plan, word for word

**Q1. What is enforced today, and where it stops**

| Ruling | Check (file:symbol) | Reach |
|---|---|---|
| `speak-rewrite-superseded-in-place` | `hooks/prose_judge.py` (one haiku call, fails open); `lint/stale_cites.py` STALE001/002/008 | Edit/Write on a path with a `decisions` folder, not shell writes; tracked Markdown in a PR to main. `lint/rule_mechanisms.json` calls the rule "unmechanized". |
| Handoff size and whole rewrite | `hooks/guard_handoff.py` `handoff-too-big` (`reread_check.HANDOFF_MAX_TOKENS = 10000`, bytes / 3.5), `handoff-sections`, `handoff-checked-stamp`, `handoff-shell-write` | Only `<config>/handoffs/<session id>.md` (`session_handoff_path`). "Never append" in `precompact_handoff_prompt.md` is prose. `ledger/handoff/*.md` is not matched. |
| `building-memory-is-short-term`, `building-land-design-or-abandon` | `hooks/ruling_home.py` (Stop; each memory section needs a `home:` line) | The memory folder only. A `home:` resolves on any branch's tree, so a `ledger/...` path should pass as a tracked home (read from its docstring, not run). |
| `git-one-record-per-question`, `verification-checked-reader-for-numbers`, skill `fresh-prose` | None ("judgment" and "unmechanized" rows); the skill's rungs are the stale-cites codes | PR to main. |
| `cull-rules`; plan records | `lint/check_debt_retire.py` for debt closes; `lint/check_plan_refuter.py` for `docs/plans` adds | PR to main. `group-plans/` is not judged. |

- **Where it stops:** `checks.yml` runs on a push to main, a PR, the daily run and a manual run, so no lint ever sees `ledger/sim-manager`.
- **The one hook that names the ledger:** `lint/search_claims.py` `SHEET_FILE_RE` proves a search of the open sheet ran, not that the sheet is current.
- **The push script:** `push-ledger.py` has no check and is itself untracked; it pushes only `README.md` and `ledger/`.
- **So:** the owner's "very strong enforced rulings" hold on two surfaces, decision-folder edits and the session handoff. Nothing reaches the ledger.

**Q2. Route: (d), which is (b) without the manifest plus (c) by reference, checked at the push**

- **Live or dead:** a ledger file is live only if it is one of the three named sheets, or a plan that an item line of the open sheet names. A dead file is deleted, and git on the branch keeps it. A session cannot read as truth a file that is not on disk.
- **Who retires:** the Sim Manager, forced by a refused push.
- **(a) loses as the main route, kept for rulings only:**
  - Record-branch writes need the triage hat (guard rule `roadmap-one-writer`).
  - `origin/roadmap` was last written Nov 26.
  - Decision `gripe-loop` rules that gripe questions never go to the page (owner, Nov 22: no claude-settings page on this account).
  - Those stores check shape, not currency, so 559 lines of stale text would only move.
- **(b)'s manifest loses:** an owner and a hand-written date per file are stamps. The earlier plan found 12 of 22 handoff stamps read `Checked never` and still pass. A reference from an open item needs no stamp.
- **(c) is taken, by reference:** when the item moves to done, its plan has no reference and the next push refuses. Of the 153 plan files, about 62 are named in the sheet today.
- **Why the push:** it is the one path every write takes, so it also covers the 274 shell writes the earlier line cap missed.

**Q3. Changes**

1. **`lint/check_ledger.py` `problems(folder, base_tree)`, new on main, with `lint/test_check_ledger.py`.** Promote `push-ledger.py` to `bin/push-ledger`, which calls it before `commit-tree`. Five rules:
   - L1: a file outside the allowed set refuses (`ledger/handoff/` included).
   - L2: a plan that no open item line names refuses; `--prune` deletes it.
   - L3: an open item whose PR field names a PR that main merged refuses (subjects read `Merge pull request #N`).
   - L4: a byte ratchet. A line over 2,000 bytes, or a file over one Read (`READ_CAP_TOKENS` 25,000 x 3.5 = 87,500 bytes), may not grow against the base tree; a shrink passes.
   - L5: every item id open at base is at head in the open or done sheet, or named in `--dropped id=reason`, which goes into the commit message.
   - Cost: one run per push, about 2.7 pushes an hour (173 commits in 64 hours). It reads three sheets and one folder listing and starts 2 more git processes (the base sheets, main's merge subjects). No hook, timer or new process.
2. **Red tests, written by a test-author:**
   - A push with `handoff/x.md` is refused.
   - A plan with no reference is refused, and passes once an item names it.
   - An append to a 126 KB line is refused and a shrink passes.
   - A push that drops an open id is refused, and passes with `--dropped`.
   - An item with a merged PR is refused.
   - Cost pin: a clean push starts exactly N git processes.
3. **`hooks/ruling_home.py`:** a `home:` that resolves only on a `ledger/*` ref no longer counts. Red test in `hooks/test_ruling_home.py`.
4. **Records:** rewrite `docs/decisions/gripe-loop.md` in place. It still says the lists are "not in git", at Mac paths. Put the five rules there.
5. **The approved cleanup must leave:**
   - a leading id and a fixed `| lane | state | PR n` tail on each item line (L3 and L5 need them; items have no ids today);
   - no "Side files" section, which names every plan and would defeat L2;
   - no `ledger/handoff/`, folded into the guarded session handoff and its inbox.

**Day to day for the Sim Manager:** rewrite an item's line, never append to it. Move an item to done when its PR merges. Before pruning a plan, move its unlanded rulings to a decision or debt on main. State what a rule does only from main.

**Risks**
- L2's "rulings moved first" is meaning, so it stays prose. The branch history is the recovery.
- A session that stops pushing escapes every rule. Nothing watches push age.
- The 2,000-byte line limit is a guess; set it from the cleaned sheet. The ratchet lets dense old lines stand.
- L5 stops id loss, not a true item squeezed to nonsense.

**Open questions for the owner**
1. **Done sheet (214 KB) and owner-decisions file (117 KB), both history by design.**
   - (a) Recommended: the done sheet keeps one line per item under the line limit, and an owner-decisions entry leaves once a decision on main quotes it.
   - (b) Exempt both from L4.
2. **Decision `memory-is-never-a-rulings-only-home` says "No standing `records/<session>` branch", and `ledger/sim-manager` is one.**
   - (a) Recommended: rule the ledger a named exception, in the rewritten `gripe-loop`.
   - (b) Plan route (a) as the end state once a claude-settings page and triage exist.
3. **L2 on a dead plan.**
   - (a) Recommended: refuse, and the session runs `--prune`.
   - (b) The push deletes it itself.

## Refuter verdict (opus, 09:50 CST Dec 2, 2026): HOLDS WITH CHANGES. No simpler route keeps the outcome.

- Premises hold (CI reaches main only; prose_judge judges decision folders only; rule speak-rewrite-superseded-in-place is listed unmechanized; push-ledger.py is untracked and unchecked). Counts re-measured: 156 plan files, 57 named outside "Side files"; 30 lines over 2,000 bytes across the three sheets.
- Corrections: items already have a line form with ids (open-work.md:129; N3, K18, G20): make it uniform, add a PR field. The push is a snapshot, not every write: a dead file stays readable on disk until a refused push and its prune.
- Changes: (1) L2 would kill the ten standing restart files in group-plans/restart/: allow `restart/` in L1 or move them to main. (2) L1 bans ledger/handoff/, the only carrier between machines, and the inbox copy holds standing feedback ids: name where they go first. (3) Delete the old untracked push-ledger.py when bin/push-ledger lands, or a refused push is skipped by rerunning the old script. (4) The ruling_home change also changes hooks/feedback_guard.py:187 (inbox-close-needs-home): name it, add a red test, and first list live homes that point at ledger paths. (5) L3 reuses the merge tool's PR-number parse (merge/merge.py:2122; merge and squash forms) and ties the PR field to this repo.
