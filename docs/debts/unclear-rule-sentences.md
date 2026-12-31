# Sentences in governing text that read two ways

- **What.** The plain rewrite left these sentences as they were, because each has two readings. Each needs the code, a record or the owner to pick one. Delete a sentence from the list when it is fixed.
- **Where.** The files named in the list below.
- **Decision.** `speak-rule-reads-one-way` (a rule sentence reads one way).
- **Also not rewritten.** Main was changing these files while the rewrite waited to merge, so they keep main's text: `.claude/rules/hooks.md`, `agents/refuter.md`, `docs/decisions/ci-job-caps.md`, `docs/decisions/draft-until-reviewed.md`, `docs/decisions/lane-brief-from-step.md`, `docs/decisions/lease.md`, `docs/decisions/machine-load-brake.md`, `docs/decisions/page-moves-off-claude-artifacts.md`, `docs/decisions/plan-refuter.md`, `docs/decisions/precompact-handoff.md`, `docs/decisions/question-form.md`, `docs/decisions/session-messages.md`, `docs/decisions/session-tiers.md`, `docs/decisions/strict-run.md`, `skills/ci-hygiene/SKILL.md`, `skills/ios-apps/SKILL.md`, `skills/waiting-page/SKILL.md`, `skills/waiting-page/host/README.md`. Rewrite their hard sentences in a later pull request.
- **Retire.** The list is empty. No test reads what a sentence means, so the close needs a `Retire-run:` cite.

```text
## `.claude/rules/ci.md`

- Sentence: Not all their suites run there.
  - Reading A: "there" is both the pull request run and the merge queue run: in each, the two shard 1 jobs run only some of their suites.
  - Reading B: "there" is the pull request run of a base with a merge queue (where `pr_full` is `false`), the case the sentence before names.

## `docs/decisions/act-in-place.md`

- Sentence: A span with a chain, an operator or two lines, is a shell line when one segment plainly runs a command.
  - Reading A: A chain means an operator or two lines: the words after the comma define "chain".
  - Reading B: Three separate cases: a span with a chain, with an operator, or with two lines.

## `docs/decisions/answered-needs-source.md`

- Sentence: A rewrite with no refusal before it stays quiet too.
  - Reading A: A rewrite that some other Stop hook caused, with no refusal from this report check before it, is not checked.
  - Reading B: Any turn marked as a rewrite (`stop_hook_active`) is not checked when no refusal at all can be found before it, for example when the earlier refusal left no trace.

## `docs/decisions/lane-brief-from-step.md`

- Sentence: So the block's own listing can lift a spawn refusal.
  - Reading A: The refusal block's own list of accepted markers, if copied into a brief, satisfies the spawn guard.
  - Reading B: A listing of markers inside the brief's own block (such as the printed brief) satisfies the spawn guard.

## `docs/decisions/lanes-run-no-full-ci-job.md`

- Sentence: The CPU wait and the disk floor hold a lint back, and nothing else limits how many run.
  - Reading A: Only the CPU wait and the disk floor limit lints run by `merge --lane-lint` itself.
  - Reading B: Nothing else limits lints at all. This conflicts with the earlier statement that memory over 90% on Linux also refuses a background lint start.
- Sentence: Coordinator pick c, 08:30 CST Nov 12: the hand-off lint runs the mutation test, and the batch-ready lint (a call since removed from the merge tool) runs the hand-off lint only, so it skipped the mutation test.
  - Reading A: The batch-ready lint ran the same checks as a hand-off lint, without the mutation test.
  - Reading B: The batch-ready lint relied on the hand-off lints already run on each lane and ran nothing more of its own.
- Sentence: The agent run only moves the readers earlier, so a red from the change's own lines shows before the lane reports.
  - Reading A: "the readers" are the checks, which the agent run runs earlier than the ready pass.
  - Reading B: "the readers" are whoever reads the results, such as reviewers or tools, who see them earlier.

## `docs/decisions/main-branch-protection.md`

- Sentence: The preview and set below write the removed one-check form, which does not apply to this repo: do not run `--confirm` for it.
  - Reading A: The one-check form is not for this repo, so do not run `--confirm` for this repo.
  - Reading B: The removal of the one check does not apply to this repo (it keeps its check), and the commands write a form that was removed elsewhere, so do not run `--confirm`.

## `docs/decisions/merge-needs-current-base.md`

- Sentence: It is not the 360-minute check timeout above.
  - Reading A: The 500-job capacity (and the old 360 capacity) is not the same number as the 360-minute check timeout.
  - Reading B: The build limit of 6 set by this ruling is not the setting of the 360-minute check timeout, which it leaves unchanged.

## `docs/decisions/merge-union-reads-lost.md`

- Sentence: Both parents added entries to one statement that holds no test case, a case tuple in a function or a module-level table.
  - Reading A: The statement is not a test case; it is a case tuple inside a function, or a module-level table.
  - Reading B: The statement holds no test case and no case tuple (in a function or a module-level table).

## `docs/decisions/no-merge-onto-red-main.md`

- Sentence: A run with a red job and a re-run in flight get no remedy. It is never swapped for an older run: on the base, `judge_runs`'s twin rule would reach across commits.
  - Reading A: Two kinds of run get no remedy (one with a red job, one being re-run), and "It" is the re-run in flight.
  - Reading B: One run that has both a red job and a re-run in flight gets no remedy, or "It" is any run that gets no remedy.
- Sentence: A revert line of a later commit of that push counts, when the commit it reverts is neither that commit nor one after it.
  - Reading A: "That commit" is the commit being read: the reverted commit must be earlier than it.
  - Reading B: "That commit" is the later commit that holds the revert line: the reverted commit must be earlier than that one.

## `docs/decisions/open-work-to-roadmap.md`

- Sentence: Sim Manager's reading of 18:16, file not named by owner: every gripes file on the ledger, the open gripes.
  - Reading A: The scope is every gripes file on the ledger, and "the open gripes" says that only the open gripes in them are covered.
  - Reading B: The scope is every gripes file on the ledger, and also the open gripes (or a part of the sentence is missing).

## `docs/decisions/owner-override.md`

- Sentence: Limit: a frame that lost its own closing tag, with one in its body or in a later frame's, reads as a closed frame and then the owner's words, and so does a frame that opens inside a line; as the first thing in a prompt it grants nothing.
  - Reading A: Either kind of frame, when it is the first thing in a prompt, grants nothing.
  - Reading B: Only the last-named case ("it"), or only the lost-closing-tag case, grants nothing when it is first.

## `docs/decisions/plan-needs-refuter.md`

- Sentence: A run with one finish that gives a word is judged on date and word at each finish.
  - Reading A: A run with at least one finish that gives a word is judged on date and word against each of its finishes.
  - Reading B: A run with exactly one finish that gives a word is the case meant, and a run with several such finishes is judged some other way.

## `docs/decisions/pr-ledger.md`

- Sentence: A run's jobs are read only when that run did not succeed, plus, for each candidate run it examines, its jobs and, unless the red already stands, its workflow file.
  - Reading A: Jobs are read for each run that did not succeed. In addition, each candidate run that is examined has its jobs read (even if it succeeded), and its workflow file unless the red already stands.
  - Reading B: Jobs are read only for runs that did not succeed, and for each of those candidate runs the workflow file is also read unless the red already stands.

## `docs/decisions/pr-review-record.md`

- Sentence: It drops the review-log push check that he granted at 16:27 CST Dec 13 in the coordinator-role chat, and the one step `handed-in-push-needs-record` named.
  - Reading A: The ruling drops the granted check and also drops the single roadmap step that was named `handed-in-push-needs-record`.
  - Reading B: The ruling drops the check he granted, plus the one step that the item `handed-in-push-needs-record` had named.

## `docs/decisions/push-skip-on-proven-tree.md`

- Sentence: owner item 857 b (2026-11-15 19:48 CST, "Overrule: the ruling reopens") held it in full.
  - Reading A: Item 857 b upheld the records-only skip ruling in full.
  - Reading B: Item 857 b put the ruling on hold, or reopened it, in full.

## `docs/decisions/questions-go-to-owner.md`

- Sentence: Coordinator pick a, 2026-11-21 06:27 CST, taken under the past-ruling guard's cite of owner ruling own-goal-dont-wait-on-me, 20:18 CST Nov 14: do not wait on the owner for an act that can be undone.
  - Reading A: The coordinator's pick a is the rule in the sentence before it (a send on a `session_inactive` failure counts).
  - Reading B: The coordinator's pick a is the general ruling itself: do not wait on the owner for an act that can be undone.

## `docs/decisions/search-claim-matches-search.md`

- Sentence: The tool's three printed hits refuse a none of the same words.
  - Reading A: When item-search prints hits (in the incident or example, three) for some words, the guard refuses a none claim for those words.
  - Reading B: There are three specific kinds or instances of printed hit, defined elsewhere, that each block a none claim for the same words.

## `docs/decisions/session-messages.md`

- Sentence: Such a reply starts no new turn only at a `mail wait` notice whose turn-start listing shows the reply and no new request.
  - Reading A: The only case in which such a reply does not start a new turn (for the duty check) is a `mail wait` notice whose listing shows the reply and no new request.
  - Reading B: At a `mail wait` notice, such a reply fails to start a new turn only there, and the rule for other kinds of prompt is left unstated.

## `docs/decisions/shared-savings-every-surface.md`

- Sentence: The refuter found `citation_problem` reads only `path::name` and that the `past_rulings` index is filtered open entries only, so a valid id can fail it.
  - Reading A: The index is filtered to hold open entries only.
  - Reading B: The index has open entries filtered out, or is filtered only for open entries, so some other set of entries is missing.

## `docs/decisions/spawn-searches-existing-builds.md`

- Sentence: A call without `--prior-work` keeps through `tail -N` only.
  - Reading A: A search call without `--prior-work` still counts as a search only when its pipe is `tail -N`.
  - Reading B: A call without `--prior-work` keeps its output lines for the reader only through `tail -N`, with no statement on whether it backs a line.

## `docs/decisions/stale-cites-at-merge.md`

- Sentence: A lower-case `stale-cites: unknown, ...` line for untracked Markdown, which only part of the range read, keeps the exit as it was.
  - Reading A: The unknown line is about untracked Markdown that only part of the range check reads, and it does not change the exit code.
  - Reading B: The unknown line is about Markdown that the range check read only in part (for example not tracked at head), and it does not change the exit code.

## `docs/decisions/stalled-steps.md`

- Sentence: Owed, not built: the line's refusal, a caller for the close and the backlog pass, above.
  - Reading A: Three things are owed: the refusal, a caller for the close, and the backlog pass.
  - Reading B: Two things are owed: the refusal, and one caller that runs both the close and the backlog pass.

## `docs/decisions/waiting-data-in-repo.md`

- Sentence: It refuses a token, a key, a cookie or auth header, a named cookie set with `=`, a bare bearer or basic credential, a password or credentials in a URL.
  - Reading A: It refuses a password anywhere, and also refuses credentials in a URL.
  - Reading B: It refuses a password or credentials only when they sit in a URL.

## `docs/decisions/zero-cases-fail.md`

- Sentence: A file that `python`, `python -m` or `./` starts is a gap, also after `if`, `elif`, `while`, `until` or `!`.
  - Reading A: A file that has a checker finding and that one of these starts is a gap.
  - Reading B: Every file that one of these starts is a gap.

## `skills/ci-hygiene/SKILL.md`

- Sentence: so a red is blamed on a span of pull requests until the earlier run finishes.
  - Reading A: The replaced runs never ran, so a later red covers several pull requests.
  - Reading B: The blame on a span of pull requests lasts only until the earlier run finishes, and then it can be narrowed.
- Sentence: The rollup reads that all-skipped run as green on the output `true` alone, once it sets `scope-skips`
  - Reading A: Only the value `true` of the output makes the rollup read the run as green.
  - Reading B: The output being `true` is enough by itself to make the run green, once `scope-skips` is set.

## `skills/roadmap/SKILL.md`

- Sentence: A stale draft meets every test in this list.
  - Reading A: The sentences that follow (age, not held, no review log, head, branch, no doing step) define a stale draft.
  - Reading B: A stale draft must meet every test in the lanes-to-archive list above, and the following sentences add more tests.

## `skills/waiting-page/SKILL.md`

- Sentence: A pick's comment never takes this path: step 4's `--reply-batch` answers it.
  - Reading A: 'this path' is the busy-lane path: a follow-up is never routed to a busy lane.
  - Reading B: 'this path' is the steps 1 and 2 close: a follow-up is never closed this way.

## `docs/decisions/ci-wait-reads-run-status.md`

- Sentence: The stuck-job judge adds no read until the watched run is `HANG_SECONDS_DEFAULT` old, then at most one jobs read per poll (one request per 100 jobs): the watched run again only when a wake can next be due, one green run per poll while a CI step has no reference (the watched run again once per `HANG_SECONDS_DEFAULT` in that search, and a green run whose read failed after those tried less often), and one PR read for a wake about the entry ahead.
  - Reading A: The one jobs read per poll is either the watched run or one green run; the PR read is extra, outside that limit. A green run whose read failed is tried again only after the runs not yet tried.
  - Reading B: The list after the colon gives separate reads that can add up in one poll. 'A green run whose read failed after those tried less often' may also mean that runs which failed after earlier tries are retried at a lower rate.

## `docs/decisions/lanes-run-no-full-ci-job.md`

- Sentence: Still guarding main: after the ready mark CI runs each row whose flag is on, the same set the ready pass now runs, and Rules and records move together, Silent undo check and Code check always run here.
  - Reading A: "here" means the three checks always run in the local ready pass.
  - Reading B: "here" means the three checks always run in CI after the ready mark.

## `docs/decisions/lanes-run-no-full-ci-job.md`

- Sentence: That check adds no ci-job start on a pass (a fail adds one base run per failing check, below): its steps are at most three `bin/verdict` starts, one shell each, inside that run, plus one `git diff` and one GitHub read per `Facts:` claim, which reads unknown when it fails (unmeasured).
  - Reading A: "That check" is the `Rules and records move together` check, described several sentences earlier.
  - Reading B: "That check" is the `--scoped` scope-script read named in the sentence just before.

## `docs/decisions/machine-load-brake.md`

- Sentence: The lift is handed on, so a run lifted in its first wait still takes its slot more than 10 minutes later.
  - Reading A: An override given in the first wait still applies at the slot take, even when the take comes more than 10 minutes later.
  - Reading B: A run lifted in its first wait gets its slot only after a further 10 minutes or more.

## `docs/decisions/machine-load-brake.md`

- Sentence: The offer line for this rule reads "refusal or hold": a refusal reason never names the CPU or says wait, so the word is neither (`override.offer`).
  - Reading A: A refusal reason has neither mark (CPU or wait), so the offer cannot tell which case it is and uses the general words "refusal or hold".
  - Reading B: The offer uses a word that is neither "CPU" nor "wait", so that the offer line is not mistaken for a refusal reason.

## `docs/decisions/opus-grant-expires.md`

- Sentence: The grant is for several lanes in a row, and it needs a fresh session: a running session keeps the old value.
  - Reading A: The grant that raises the fallback is the route to use for several lanes in a row (one lane passes the model on the call instead).
  - Reading B: Each owner grant covers several lanes in a row.

## `docs/decisions/question-form.md`

- Sentence: Both get the eight items of its prompt (decision `question-reviewer-agent-hook`)
  - Reading A: The chat box and the page write both get the eight items of the judge prompt.
  - Reading B: `old_str` and `new_str`, or the code guard and the model, named in the sentences just before, both get them.

## `docs/decisions/restated-text-follows-home.md`

- Sentence: The debug log says Claude Code does not load a CLAUDE.md from a session scratchpad (debug3.txt, lines 45 and 169), so the retire case cannot run from one (debt `probe-runner-cannot-force-model`).
  - Reading A: The probe case that would justify deleting (retiring) the line from the agent files cannot run from a scratchpad folder.
  - Reading B: A separate test case named 'retire' in a probe runner cannot run from a scratchpad folder.
```
