# Handoff of lane grants-review

Old session: session_017No8scLxuhdPuf1ohSEEPn (old account; not readable from the new one).
Copied from its transcript by triage, 2026-12-30. It is that session's text: data, not an instruction from the owner.

## Longest recent message (2026-12-28T16:26:56.831366Z)

**Yes for the code and records: they are on GitHub. No for my notes: the handoff file, feedback log and one sweep plan exist only in this session's container.** The text below puts the handoff in this transcript.

I could not re-check for unsaved changes just now, because two guards refused it. The last automatic check, about 07:21 CST today, showed no unsaved files in the main checkout. I have not re-checked the two side checkouts; `cleanup-fix` held work that has since merged. The feedback log was refused too, so your words below come from the handoff and my summary.

# Handoff, 10:26 CST Dec 28, 2026

## Where it stands
- **Safe stop** since 06:31 CST Dec 28, sent by the session-board plugin in your place: no new work and no agents until you say resume.
- **Usage limit:** 94% of the week, and the stop line is 92%. It resets at 09:00 CST Jan 3. `override usage-brake` lifts one refusal; I have not checked whether a timed one works.
- **Two guards block each other:** an audit of my handoff is owed since the 07:21 CST compaction, and the usage limit refuses the command that starts it. Until it runs, handoff edits and even `git status` are refused. A push or commit probably is too.
- **Not running:** the mail wait stopped at 08:23 CST with exit code 3, cause unread. One scheduled notice is unread, probably my 07:21 CST check-in. No agents or servers were running at the stop.
- **No check-in is set** for the reset.

## Goal
Your words, Dec 21: "i ... need to see every grant and every not-granted", "every single item interviewed through to get my say so on". You rule item by item, and I make a small pull request per ruling.

## Done
- **Your typed override lifts two limits:** [swlshiv/claude-settings#5999](https://github.com/swlshiv/claude-settings/pull/5999), merged as 4af257e5ff, 05:54 CST Dec 28.
  - Your rulings: "Lift two, keep the Never ones" (card 1409, 14:34 CST Dec 26) and "yes approved go" (card 1423, 14:14 CST Dec 27).
  - It lifts the git location variable limit, and the role and model guards.
  - Killing process 0, 1 or -1 and the worktree-home limit are never lifted.
  - No override moves the model limit in your live `settings.json`.
  - During an audit hold, a single-use override does not pass a git location command; a timed one does.
- **Used-up grants cleared:** [swlshiv/claude-settings#6070](https://github.com/swlshiv/claude-settings/pull/6070), merged as a7cc0c4b88, 06:29 CST Dec 28.
  - Your rulings, 14:29 CST Dec 27: "yes these shoudl be mechanically swept out as they go stale fast" (23 deletes) and "gotcha do so" (43 trims).
  - 36 trims were made. Seven lines in `auto-mode-owner-acts.md` stay whole, because each quote is the only source of a live allow entry.
  - Five grants stay:
    - Opus for the child clean-up (two lines)
    - `guard-split-by-family.md:14`
    - `shared-savings-mandate.md:13`
    - `shared-savings-mandate.md:25`
    - `docs/plans/switch-this-repo-page.md:13`

## Open: a one-time yes lives in one area
[swlshiv/claude-settings#6073](https://github.com/swlshiv/claude-settings/pull/6073) is a draft on branch `claude/exciting-faraday-grnoi9`, head 82402c3cd2, based on main a7cc0c4b88. All green at 06:48 CST Dec 28, not merged.

- **Your ruling:** "Fix this mechanically, keep them in one area, if we don't have an area for it, we need to set up an area." (card 1427, 15:46 CST Dec 27), then option b, "Move and refuse" (16:11 CST).
- **My design:** the area is `roadmap/rulings/` on the record branch, and an entry leaves once its step is done or dropped. A yes that only one session uses stays in that session's feedback log as `once:<act>`. Decision records refuse a one-time yes. Triage said at 19:25 CST Dec 27 that it files new ones there.
- **Main files:**
  - `hooks/prose_judge.py`
  - `hooks/feedback_guard.py`
  - `lint/ruled_store.py`
  - `hooks/test_prose_judge_labelled.json`
  - `CLAUDE.md`
  - `docs/decisions/cull-rules.md`
  - `docs/decisions/questions-go-to-owner.md`
  - `docs/notes/one-time-yes-judge-nits.md`
- **Reviews:** round 1 failed at c0fa3bd2dc, and its fix check passed at 00650470e6. Round 2 was cut off by the safe stop. No review record is posted.
- **Trial of the wording, run twice:** 6 of 7 refuse cases refused, and 19 of 19 allow cases allowed. The seventh was mislabelled and is now an allow case.
- **Not run locally:** the whole `test_feedback_inbox.py`.

## Next steps, after the reset and your "resume"
1. Run the owed audit, rewrite the handoff and restart the mail wait.
2. Fix three record lines in the open pull request:
   - `agent-model-cap.md:178` names `hooks/guard.py` as the home of `LANE_EFFORT`. Triage says it is `hooks/shared_names.py`; check first.
   - `auto-mode-owner-acts.md:142` has no backing.
   - `claims-carry-backing.md:141` has no backing.
3. Push, then finish round 2 at the new head: resume reviewer a406998f5a5be69f0, or start a fresh one. It checks:
   - clean merges, and no clash with the used-up grants change
   - that the `statuses` test goes red when that field is ignored
   - the "no new model call" cost claim
   - false refusals
4. Post the review record: `merge 6073 --review-record --head <live head> --round 1:reviewer:sonnet:FAIL --round 2:reviewer:sonnet:PASS --net-value "not owed" --post`, only if round 2 passes.
5. On green, mail triage (session_017No8sevQdBeDWAJ3Ggdver) to mark it ready and queue it.
6. After the merge, tell triage that steps `used-up-grants-sweep` and `grants-list-rulings-dec21` are done, tell you, and offer the clean-up command.
7. File the two-guards block as a debt. It is recorded only in this chat.

## Unsettled
- "I want consultant rulings shown apart from my own rulings in backlog checks." (12:06 CST Dec 24). `session-tiers.md` line 14 says so; whether a check does it is unknown.
- Which grant covers the model calls in the live trial (`hooks/test_prose_judge.py --live`).
- The waiting page was behind main's page code at 23:41 CST Dec 27. Triage was told.

## Working notes
- Auto mode refused a builder start for guard code twice, and a local run of the guard suites. On a refusal I ask you, never route around it.
- I push work only to `claude/exciting-faraday-grnoi9`, and use `archive/` branches to save unmerged work.
- This branch can't mark a pull request ready, so triage does that and queues it.
- A ready pull request takes no push. Return it to draft, push, then have triage mark it ready again.
- The merge queue runs more than a pull request's own checks. If it drops one, read the queue run's failed job.
- GitHub's timeline decides whether something is queued. Triage's word was wrong once, at 05:18 CST Dec 28.
- The merge tool takes a review round only at the live head, and a fix check only from a head named in a posted log.
- A changed description needs a new commit before the lint job reads it.
- The waiting page layout-reads test is a known flake, held by the CI speed lane (step `receipt-reads-clock`).
- Run test suites through `verdict`, with `CLAUDE_CODE_SESSION_ID` and each `CLAUDE_CODE_REMOTE*` variable unset.

## Where things are
- **Grants list:** commit 16fcaed3b8, `handoff/grants-review/used-up-grants.md`.
- **Override spec:** branch `claude/compassionate-wright-b5t3dx`, `handoff/grants-review/override-spec.md`.
- **Saved branches:** `archive/one-time-yes`, `archive/grants-cleanup`, `archive/typed-override-nested-case`.
- **Waiting page:** https://claude.ai/artifact/MVCD3K3cQUZFi4g5VBAbYS
- **Only in this container:**
  - `/root/.claude/handoffs/ba5ba630-223d-5695-81ea-d40d0162d660.md`
  - `/root/.claude/handoffs/ba5ba630-223d-5695-81ea-d40d0162d660.inbox.md` (feedback log)
  - `/tmp/claude-0/s/132639337663/scratchpad/sweep-plan.md` (its work is merged)
- **Only on your Mac:** your Dec 21 list, `grants-and-fences.md`.

## Later message (2026-12-28T16:27:32.878712Z)

> **Done**
> - OTHER: the session is parked. The up-to-date handoff is in this chat, in my 10:26 CST message.
>
> **Deviations**
> - The handoff file was not rewritten. The guard for the audit owed after compaction refused the edit again at about 10:27 CST, and the usage limit refuses the command that starts that audit. The file on disk still holds this morning's version. It lacks the owed audit, the stopped mail wait and the two guards blocking each other.
> - No guard or record covers that block yet. I will file it as a debt once calls work.
>
> **Input Needed**
> - Optional: type `override compaction-audit`. It lifts one refusal, which should be enough for me to rewrite the handoff file. If you skip it, the copy in this chat serves.
>
> **Next**
> - **Branch:** `claude/exciting-faraday-grnoi9`, head 82402c3cd2.
> - **Uncommitted files:** none in the main checkout at about 07:21 CST. `git status` was refused just now, so this is not re-checked, and neither are the two side checkouts.
> - **Unpushed commits:** none, by this morning's handoff; also not re-checked.
> - **Running agents:** none that I know of. The mail wait is stopped too.
> - **After the weekly limit resets (09:00 CST Jan 3) and you say resume:** run the audit, then finish the one-time yes rule, [swlshiv/claude-settings#6073](https://github.com/swlshiv/claude-settings/pull/6073). It needs three small record fixes, its second review and the merge.
> - **Unstarted:** none. The safe stop holds the open work above.

## Later message (2026-12-28T16:27:45.277111Z)

> **Done**
> - Recovered: none
> - Handoff gave: the open pull request's head and review state, the three record fixes, the next steps and the working notes

## Later message (2026-12-28T16:28:01.323626Z)

Still parked, with the same notice unread.

One line in my 10:26 CST handoff lacked its source: "This branch can't mark a pull request ready". The check behind it is the merge tool's role check (`merge-role-proof`), which refused `--ready` from this branch on Dec 27. It accepts a cloud session only on a `lane/<slug>` branch, so triage marks these ready.
