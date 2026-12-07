# A run stops on time only on a hang, a named event, or a fixed limit

Question: when may a run stop, or be held, on time? A run is a hook, a tool call, a session hold, a CI step or a CI job.

## The answer

A run stops or waits on time in three cases only:

- **A hang.** Nothing new prints, and no process under the run uses CPU, for a set silence window. Decision `hang-stop` (the hang stop) holds the detector for CI and lane lint. Roadmap ruling R3 (the time-limits ruling) settles the split at 14:24 CST ("yes that's ok"): a verdict check stops on silence and reads "hung"; any other background command is only reported. Decision `stall-watch` says a stalled background command is reported and never stopped, and names `hang-stop` as the home of the stop on a hang in CI and lane lint. How a second hang reads is settled by item 557, option a (see Rulings). A first hang is a build item (see Build items).
- **A named event.** The run waits for one named outside event, such as a CI run or a reply. A check-in that a session sets for that event spaces its checks and limits no run (decision `ci-wait-reads-run-status`, bullet "The fallback").
- **A fixed limit.** An outsider imposes the number, or the owner picked it. Each one is a row in `hooks/limits.json`, read through `hooks/limits.py`. Decision `outsider-fixed-numbers` (the outsider fixed numbers) holds this rule.

Decision `outsider-fixed-numbers` says a number may stop, refuse, fail, cut, alter or affect a run only when an outsider imposes it or the owner picked it. A number that no outsider imposes and the owner did not pick does not stop a run. In that decision, a fixed number is a time or size number set in code outside the home, and a fixed limit is one in the home. A number the repo picks for itself is not a fixed limit. The table under "Surviving time limits" holds the time numbers the author sorted. The grep matched more names than that table holds. Those names are not sorted and not listed there.

Scope: this record answers the question for every run. It sets no number, changes no code, and changes no row of `hooks/limits.json`. It adds no limit and removes none.

## The goal in the owner's words

Each mark says how his words reached the record. TYPED means typed by him to the session that recorded them. RELAYED means another session carried them, and the carrier is named. PICK means he picked an option label on a page or in an inbox. The words then belong to the option, not to him. Unknown means the record names no channel.

- **Nov 10 14:09 CST, roadmap ruling R3 (time limits as a rule). RELAYED by the coordinator.** He typed it in the retrospective session. The time-limits step's why field says typed in the retrospective session and relayed by the coordinator at 14:10 and 14:12 CST. The no-time-caps step note says relayed by the retrospective session via the coordinator at 14:12 CST. The draft branch says he typed it there, and the coordinator relayed it at 14:12 CST. Carrier: the coordinator. His words: "time limits as a rule make little to no sense when they feel arbitrary and are not outcomes related ... I understand keeping time limits at some point for letting hung tests end". He accepted the three-part form at 14:10 CST: "yes, that three-part form matches what I meant". The three parts: stop on silence, not total time; a stop reads "hung", never "failed"; a total-time limit that must stay comes from measured green runs each time and is never stored as a number.
- **Nov 23 10:49 CST, no arbitrary time limits, only hangs. TYPED to the consultant, recorded by it** (decision `hang-stop`, section The ruling). This is not the roadmap ruling file dated Nov 10 14:07 CST, which is a different ruling.
- **Dec 2 10:27 CST. TYPED to the Sim Manager (a session).** Part of his words: "i never wanna be the imposer of any of them". Decision `outsider-fixed-numbers` quotes the full line.
- **Dec 5 00:28 CST, question 109 (the judge margin rows). TYPED on the Mac; carrier to this record unknown.** Decision `outsider-fixed-numbers` records it as typed on the Mac, and the ledger record names no channel. No source says a lane relayed it. His words: "i never recall saying these words - can you just do whatever's generous in making sure it works for rn with no time worry".
- **Dec 5 18:06 CST, the ledger push owed limit. RELAYED by the Mac lane** (Mac mail e2be407ca476, typed in the Mac lane's chat). His words: "3 hours for now but leave this as another stale manually set hand written time in that one table we keep of all the handwritten time limits".

The goal rests on the R3 answers, the Nov 23 10:49 words, the Dec 2 10:27 words, the Dec 4 11:46 words, and the rows under Rulings.

Paraphrase, not his words. The compaction-settings lane's record says the goal is "no time cap", which follows once hang detection exists (its precompact-handoff decision, audit hold cap item). Roadmap step `no-time-caps-one-home` and step `idle-lane-hold-ends-on-event` both say "no time caps anywhere" was that lane's paraphrase, not his words. Step `no-time-caps-one-home` also says the 16:26 and 16:34 wording was the lane's paraphrase, and step `idle-lane-hold-ends-on-event` says "no new time limit" was too. The 16:34 sentence that his words name is under Rulings. This record quotes no paraphrase as his words.

## Rulings the table rests on

- **Nov 1 18:44 CST, job caps stopgap. Channel unknown.** Decision `ci-job-caps` records it, unquoted: each owner repo raises its job caps generously, as a stopgap, until its time-pinned tests are gone.
- **Nov 10 12:11 CST, stopgap for CI job caps and local tool caps. Addressed to triage; channel unknown.** Decision `ci-job-caps` records it under "to triage" and says the stopgap covers both the CI job caps it raised and local tool caps. His words: "generously raise time limits in the interim so that tests dont fail off time". It names no figure. It ends with roadmap step `time-pinned-tests-go`. R3's 14:24 CST answer replaced the local part with the silence stop (next bullet).
- **Nov 10 14:24 CST and later, answers to R3. RELAYED by the coordinator at 14:24 CST.** The draft branch `origin/time-limits-end-hangs-only` (its record `docs/decisions/time-limits-end-hangs-only.md`, section "Owner's answers, 2026-11-10 14:24 CST") says he typed them in the retrospective session and the coordinator relayed them at 14:24 CST. The answers include: "Local tools use the silence stop only." R3's supersedes entry names the Retire, Python floor and mutation-run bounds that the Nov 10 stopgap covered for local tools. At 14:24 CST he answered the merge-deadline question: "this needs to be a moving target". The deadline is computed each time from the current job limits, and reaching it reads "CI still running", never a refusal. That answers the question, so it is not open. The same answer set gives "it should be generously large maybe" for job limits, and "+5m is not as generous as like +1.5x" for margins, which multiply and never add. R3 also records answers of Nov 10 at 14:36, 14:37 and 15:03 CST on a new CI job. A new job that fails in its first run or two is a sign its limit was misjudged.
- **Nov 12 11:51 CST, page item 557, option a (a second hang). PICK.** He picked option a on the owner's page: a second hang turns the run's rollup red, labelled "hung". The option text is the lane's proposal. Roadmap ruling `hung-job-twice` records it as open and says the lane writes it into its decision. This record states it as the settled answer for a second hang. It is narrower than R3, part 2, which says "never red" (see Build items).
- **Nov 12 12:24 CST, item 586, option a (a cut run counts as a sample). PICK.** Saved again at 12:54 CST. The option text is the lane's proposal. It says a cut run counts as a sample, and the job limit rises per cut run, up to GitHub's per-job maximum. Not built.
- **Nov 23 10:54 CST, ruling R6 (a red idle PR returns to draft). TYPED,** as decision `idle-red-pr-returns-to-draft` marks it ("Owner ruling R6, typed 2026-11-23 10:54 CST"). The decision gives the ruling as: "A non-draft PR whose CI is red, and that had no push for 2 hours, returns to draft." It adds: the merge tool drafts it on demand when it clashes with a PR going ready; the janitor's daily sweep drafts it too; a PR comment says why, and wakes the session that watches the PR; undo is `gh pr ready N`.
- **Dec 1 13:41 CST, question 29, option 29a (the 40-minute stop). Channel unknown.** His words, per the gripes record: "sure approved -- i also didn't know we're adding time limits since i thought the hang test solves these?". The option label is the proposal. The record gives words and time only. Target unknown.
- **Dec 2 20:56 CST, ruling 58b (the guard hook kill, raised to the app's limit). RELAYED** by the session that holds the gripe lists. Words: "approving this for now with follow ups/re-check as a debt".
- **Dec 4 01:38 CST, ruling 86e (judge hooks take the app's limit). RELAYED by Mac mail.** Words: "86e approved and we follow up later". Sources: `origin/ledger/sim-manager:ledger/group-plans/judge-hooks-app-limit-pr2-brief.md` line 6 and `origin/ledger/sim-manager:ledger/claude-settings-done-work.md` line 823, both "by Mac mail".
- **Dec 3 11:17 CST, inbox item fb-1117-3, owner's reply under the 11:17 heading. TYPED to the Sim Manager.** His words: "yes im 99% sure yesterday you created a table with every spot we have hand written times and we planned on running through all of them?" The answer under the same item names the census on the ledger branch, file `fixed-numbers-plan`, about 480 sites. That census is the existing list of hand-written times. This record does not say that his Dec 5 words name it (open question E).
- **Dec 4 11:46 CST, reply under the 11:46 heading in the Sim Manager's inbox. TYPED to the Sim Manager.** Words, on the touched-tests job's cap: "who allowed this cap ? i thought we lifted all caps on loads we know how to determine have hung?"
- **Dec 4 14:11 CST, option 99a (split the touched-tests job to three shards, and add it to the hang stop). TYPED to the Sim Manager** (inbox item fb-1411-1, question 99). His reply: "approved". The option text, "split to 3 shards now, and add this job to the hang stop as a second step", is the Sim Manager's proposal.
- **Dec 4 15:30 CST, option 102a (delete the touched-tests job's cap). TYPED to the Sim Manager** (inbox item fb-1530-3, question 102). His reply: "approved". The option text, "delete the cap in PR 4306", is the proposal.
- **Dec 6 00:51 CST, the lane lint bound (own-lint-bound-c-4115-first, a roadmap ruling). RELAYED by the Mac lane**, typed in the Mac lane's chat and relayed to triage at 00:51 CST. The record quotes as his relayed words: "c: merge PR 4115 (5400 s) first, then remove the bound under a. Gain: quick relief. Lose: one more hand-set number on the way out." and then "approved". The option list (a, b and c) and the Gain and Lose clauses are the question's option text, not his words. The record's own note says the Mac lane's reading of the effect is not his words. On 01:30 CST Dec 6 he picked option a's label on the owner's page (page item 1012). That pick is a label, not typed words.
- **Dec 6, 16:20 to 16:35 CST, item 19 of the compaction-settings lane's record (the audit hold cap). RELAYED by that lane.** The item's heading says its quoted words are the owner's own. The record says the cap stays at 20 minutes for now. It also says the owner approved a plan to remove the cap, with a safe exit that reads only the transcript and the clock, and gives that word as "approved". The approval is one of item 19's rulings, so it falls in that window. The plan is the lane's.
- **Dec 6, 16:34 CST, the idle-lane hold and a haiku audit instruction. RELAYED.** The compaction-settings lane's record (item 19) gives the words as: "let windows know that that arbitray limit isn't to be there and for it to send a haiku agent on its whole transcript". The record says they forbid a new time-only hold of 3300 seconds for idle lanes (the roles lane's), and they include an instruction to send a haiku agent on the whole transcript. It says they were relayed to Windows through the diplomat. The note `archive-may-drop-async-wake` says the Mac lane relayed them in mail 8f7fbf286be1. Two roadmap records agree on authorship. Step `no-time-caps-one-home`, corrected by Windows (mail bbbb06458c03), and step `idle-lane-hold-ends-on-event` both say the "let windows know" sentence is his words, relayed (precompact-handoff item 19). The mail is not read here.

## Surviving time limits

How this list was found: a grep of uppercase names that contain `TIMEOUT`, or end in `_SECONDS`, `_MINUTES`, `_DEADLINE` or `_WAIT`, in `hooks`, `lint`, `merge`, `skills`, `actions`, `bin` and `janitor`, outside test files. The grep also covered the `settings.json` hook timeouts and the `timeout-minutes` lines in the workflows. The roadmap record was read from its branch, not from a folder on main. Inline `timeout=` arguments, shell, PowerShell and JS were not searched. A follow-up grep found two inline mutation-run bounds, which are listed. The grep matched 101 distinct names, counted on 2026-12-06 over the code under those folders on main. The table holds the names the author sorted. The other names are not sorted and not listed here. The list may be incomplete. No value is copied here. Each value is read in the place named.

Basis kinds used in the table:

- OWNER: his ruling, named under Rulings.
- OWNER-DELEGATED: his grant of a setting. The numbers are another's pick.
- OWNER stopgap: the Nov 10 12:11 CST stopgap, for CI job caps and local tool caps. R3's 14:24 CST answer replaces its local part (Rulings).
- OUTSIDER: a number an outsider imposes.
- OUTSIDER-MEASURED: decision `outsider-fixed-numbers` kind `outside-measured`, a sample count and a date. The sample is our own timing on this PC, so no outside party imposed the number. Flagged.
- NONE: no owner or outsider basis was found. Flagged.
- UNKNOWN: no basis was read.

| Name | Where (file and symbol) | Basis | What the goal says |
|---|---|---|---|
| `command-hook-timeout` | `hooks/limits.json`, row `command-hook-timeout` | OUTSIDER (the app's hook doc) | Allowed. An outsider's number. |
| Command hook entries at the app limit | `settings.json`, the entries for `guard.py`, `call_judge.py`, `prose_judge.py`, `reply_judge.py`, `report_guard.py`, `feedback_guard.py` and `sendmessage_state.py` | OUTSIDER through the row above; OWNER rulings for the guard kill (RELAYED) and the judge hooks (RELAYED by Mac mail) | Allowed. These are literal copies. `settings.json` does not read the home. Step two of `outsider-fixed-numbers` moves them. The entry for `sim_boot_record.py` at this value is in this group too, but its basis is UNKNOWN (next row). |
| Sim boot hook entries | `settings.json`, two entries for `sim_boot_record.py`: the app-limit entry in the PostToolUse group, and the short entry in the PreToolUse group | UNKNOWN for the app-limit entry: no basis read. NONE for the short entry: flagged | Unknown for the app-limit entry. No basis found for the short entry. Both need a basis or a removal. |
| `bash-call-seconds` | `hooks/limits.json`, row `bash-call-seconds` | OUTSIDER (the app's Bash tool doc) | Allowed. |
| `prompt-hook-timeout` | `hooks/limits.json`, row `prompt-hook-timeout` | OUTSIDER (the app's hook doc) | Allowed. |
| `agent-hook-timeout` | `hooks/limits.json`, row `agent-hook-timeout` | OUTSIDER (the app's hook doc) | Allowed. |
| `github-job-minutes` | `hooks/limits.json`, row `github-job-minutes` | OUTSIDER (GitHub's runner doc) | Allowed. It is the last net for a busy loop in a job with no job cap. |
| `prompt-cache-ttl` | `hooks/limits.json`, row `prompt-cache-ttl` | OUTSIDER (the app's prompt cache doc) | Allowed. It sets the CI check-in spacing below. |
| `ready-hook-cleanup` | `hooks/limits.json`, row `ready-hook-cleanup` | OUTSIDER-MEASURED (decision `outsider-fixed-numbers`, kind `outside-measured`). Its sample is our own timing on this PC, so no outside party imposed it. Flagged | Allowed only as a measured figure. It sets part of the guard's ready budget. |
| `ready-mark-head-read` | `hooks/limits.json`, row `ready-mark-head-read` | OUTSIDER-MEASURED, as the row above. Flagged | Same as the row above. |
| `transcript-cleanup-days` | `hooks/limits.json`, row `transcript-cleanup-days` | OUTSIDER (the app's settings doc) | Allowed. It removes old transcripts and stops no run. |
| `judge-margin-question` | `hooks/limits.json` row; `hooks/call_judge.py` `main` and `call_timeout`, through `hooks/limits.py` `judge_seconds_left` | OWNER-DELEGATED: his "whatever's generous" words. The numbers are the Sim Manager's. The row marks `owner_picked` | The numbers are not his. Open questions B and C. |
| `judge-margin-past-ruling` | `hooks/limits.json` row; `lint/report_guard.py` `past_ruling_problem` | OWNER-DELEGATED, as above | Open questions B and C. |
| `judge-margin-repeat-check` | `hooks/limits.json` row; `hooks/feedback_guard.py` `judge` | OWNER-DELEGATED, as above | Open questions B and C. |
| `judge-margin-prose` | `hooks/limits.json` row; `hooks/prose_judge.py` `model_timeout` | OWNER-DELEGATED, as above | Open questions B and C. |
| `judge-margin-spawn-check` | `hooks/limits.json` row; `hooks/call_judge.py` `spawn_timeout` | OWNER-DELEGATED, as above | Open questions B and C. |
| `judge-margin-send-busy` | `hooks/limits.json` row; `hooks/sendmessage_state.py` `main` | OWNER-DELEGATED, as above | Open questions B and C. |
| `judge-margin-send-wording` | `hooks/limits.json` row; `hooks/sendmessage_state.py` `main` | OWNER-DELEGATED, as above | Open questions B and C. |
| Hang silence window | `hooks/_nowindow.py` `HANG_SECONDS_DEFAULT`; `bin/verdict` `hang_seconds`; the env `VERDICT_HANG_SECONDS` set as a literal in `.github/workflows/checks.yml` and `.github/workflows/lane-touched-tests.yml` | The detector is the kind his words allow. Its value is NONE, flagged: a multiple of one measured gap | The kind is allowed. The value has no owner or outsider basis. Its CPU half is unmeasured (decision `hang-stop`). |
| CI check-in spacing | `hooks/ci_wait_cap.json` key read by `hooks/ci_wait_cap.py` `cap_minutes` | OUTSIDER (the cache window, row `prompt-cache-ttl`). The margin is NONE, flagged | Spaces check-ins and limits no run (decision `ci-wait-reads-run-status`). |
| CI job caps raised by the stopgap | Job-level `timeout-minutes` in `.github/workflows/checks.yml`, for the jobs that decision `ci-job-caps` names | OWNER stopgap (Nov 10 12:11 CST), for CI job caps. Not step caps | Stopgap, until roadmap step `time-pinned-tests-go`. Open question A. |
| CI step caps with no owner basis | Step-level `timeout-minutes` in `.github/workflows/checks.yml`, including the six short step caps named in decision `hang-stop` (section Scope) | NONE: flagged (see the guard beat note) | No basis found. Open question G. |
| Lane-picked job caps | `timeout-minutes` of the `touched` job in `.github/workflows/lane-touched-tests.yml`; `.github/workflows/impeccable-sync.yml`; the scope job in `.github/workflows/checks.yml` | NONE: a lane pick, named in roadmap step `time-limits-end-hangs-only` as reversible. Flagged | No owner or outsider basis; a lane pick. Open question G. |
| Other workflow job caps | `timeout-minutes` in `.github/workflows/cancel-on-close.yml` and `.github/workflows/stable.yml` | NONE: no source found. Flagged | No basis found. Open question G. |
| Touched-tests run job, no cap | Job `run` in `.github/workflows/lane-touched-tests.yml` has no `timeout-minutes` | OWNER: his word "approved" on the touched-tests cap option (see Rulings) | Consistent with the goal. GitHub's job limit is the net (row `github-job-minutes`). |
| Combine estimate of lint time | `merge/combine_train.py` `LINT_SECONDS` | NONE: an estimate. Flagged | Not a stop, as far as the grep shows. No basis found. |
| Audit hold cap | `hooks/reread_check.py` `AUDIT_HOLD_CAP_SECONDS` | NONE: a Sim Manager pick, as its record says. The owner's "approved" on a removal plan is RELAYED by the compaction-settings lane (Rulings) | The lane's record says the goal follows once hang detection exists. The constant is still on main. The lane's branch still defines it at its tip. Its draft pull request is not read here. Open question F. |
| Idle pull request age | `merge/idle_prs.py` `IDLE_SECONDS`; its constant `RULING` names the owner ruling it cites | OWNER: ruling R6, TYPED (Rulings) | Ruling R6 sets the idle bound for a red non-draft PR. The row names the ruling; no value is copied. |
| Draft idle bound | `janitor/sweep.py` `DRAFT_IDLE_SECONDS`, the timeout of its `merge --draft-idle` run | NONE: flagged. Its comment states a bound, not a basis | No basis found. Open question G. |
| Debt retire bound | `lint/check_debt_retire.py` `TIMEOUT` | NONE. R3's 14:24 CST answer: local tools use the silence stop only (Rulings) | R3's supersedes entry names this bound as replaced. Still in the code on main. Whether the silence stop covers it: unknown. Build item. |
| Python floor bound | `lint/check_python_floor.py` `TIMEOUT` | NONE. As the row above | R3's supersedes entry names this bound as replaced. Still in the code on main. Build item. |
| Mutation-run bound, guard | `hooks/mutate_guard.py` `run_suite`, inline `timeout=` | NONE. As the row above | R3's supersedes entry names the mutation-run bounds as replaced. Still in the code on main. Found by a follow-up grep. Build item. |
| Mutation-run bound, sweep | `janitor/mutate_sweep.py` `run_suite`, inline `timeout=` | NONE. As the row above | As the row above. Found by a follow-up grep. Build item. |
| Mutation suite kill | `hooks/mutate_guard.py` `--suite-timeout` defaults in `replay_main`, `changed_main` and `known_defects_main` | NONE: flagged | No basis found. |
| Ledger push owed limit | Not built. No constant found by grep | OWNER, RELAYED by the Mac lane (Rulings) | His words name it as a hand-set time. Whether it stops a run is unknown: no code found. Which table it means is open question E. |
| The silence stop in the gripes record | Target UNKNOWN. No silence constant found in `hooks/stall_watch.py` or `bin/verdict` | Words: OWNER (Rulings; channel unknown). The option label is the proposal | Unknown. Open question D. |
| Watch deadline | `hooks/ci_wake.py` `DEFAULT_DEADLINE`, and the env override `CI_WAKE_DEADLINE` read in the same file | NONE: flagged. Decision `ci-wait-reads-run-status` names roadmap step `time-limits-end-hangs-only` as its owner | No basis found. Named here. |
| Watch hook timeouts | `settings.json`, the five entries for `hooks/ci_wake.py` | NONE: flagged | No basis found. Named here. |
| Merge deadline, stored | `.github/stamp.json` `merge.deadlineMinutes`, read by `merge/merge.py` `load_config`; the default when unset is `MERGE_DEFAULTS` in `merge/merge.py` | NONE: flagged. Decision `ci-job-caps` cites an interim ruling that names no figure | Answered by the time-limits ruling (Rulings): computed each time from the current job limits; a reached deadline reads "CI still running", never a refusal. The stored value is the gap. |
| Pushed-head wait | `merge/merge.py` `PUSHED_HEAD_WAIT_MINUTES`, used by `wait_pushed_head` | NONE: flagged. Decision `ci-job-caps` says it "stays" | It refuses the merge when the wait ends. Roadmap ruling R3, part 2, says a stop is never a merge refusal. Build item. |
| Merge lock lifetime | `merge/merge.py` `LOCK_TTL_SECONDS` | NONE: flagged. Its comment says unmeasured | A held lock frees after this time. Open question G. |
| Undo-check lock lifetime | `merge/merge.py` `UNDO_CHECK_LOCK_SECONDS` | NONE: flagged. Its comment says unmeasured | Same as the row above. Open question G. |
| Prose judge limit | `merge/merge.py` `PROSE_JUDGE_TIMEOUT` | NONE: flagged (see the prose judge note) | No basis found. Open question G. |
| Decision watch model limit | `hooks/decision_watch.py` `MODEL_TIMEOUT` | NONE: flagged | No basis found. Open question G. |
| Local time asks | `hooks/call_judge.py` `OPUS_ASK_TIMEOUT` and `OPUS_SCOPE_TIMEOUT` | NONE: the Mac lane's pick, not an owner ruling (decision `outsider-fixed-numbers`, section Judge limits) | No basis found. Open question G. |
| Local time hook entries | `settings.json`, two entries for `local_time.py`: the UserPromptSubmit entry, and the PostToolUse entry under the ArtifactData matcher (with `--page-note`) | UserPromptSubmit entry: NONE, the Mac lane's pick 93a, not an owner ruling. PostToolUse entry: NONE, flagged, no basis read | No basis found for either. Open question G. |
| Other short hook entries | `settings.json`, the entries not named above | NONE: flagged. No basis read | No basis found. Open question G. |
| Janitor idle ages | `janitor/sweep.py` `STRICT_IDLE_SECONDS`, `STRICT_UNMERGED_IDLE_SECONDS`, `AGENT_IDLE_SECONDS`, `AGENT_END_IDLE_SECONDS` and `SIM_IDLE_SECONDS`; `janitor/temp_sweep.py` `IDLE_SECONDS` | NONE: flagged | They decide when a tree is removed, not when a run stops. No basis found. |

Not sorted, examples. The author checked these five time names against the code with `git grep` on HEAD. They are examples of names the grep matched and the table does not hold. They are not the whole set. `hooks/mutate_shared.py` `INSTALL_TIMEOUT` and `JS_ENGINE_TIMEOUT`; `hooks/stale_install.py` `INSTALL_TIMEOUT`; `hooks/wait_common.py` `DEFAULT_TIMEOUTS`; `hooks/compile_queue.py` `DEFAULT_WAIT_S`.

Notes on the table:

- Lane lint note: `LINT_SECONDS` in `merge/merge.py` is gone from the file. Its removal rests on the own-lint ruling (Rulings).
- Values note: the table holds no value on purpose. Read each value in the place named.
- Follow-up note: the goal's owner-ready follow-up is a generated table in `hooks/limits.json` with a basis field. That is a code change. It is not in this record.
- Guard beat note: the guard progress beat step in `.github/workflows/checks.yml` (about line 2890) gives a measured basis: "Measured in CI over 10 runs", and "Own 8 min cap (1.5x the largest CI run)". That is a measure, not an owner or outsider basis, so its row stays flagged.
- Prose judge note: `PROSE_JUDGE_TIMEOUT` in `merge/merge.py` gives a measured basis: "one sample took 195 s for a 24 KB call, past MODEL_TIMEOUT; today's prompt is unmeasured". That is one sample, not an owner or outsider basis, so its row stays flagged.

## Open questions for the owner

Each question has options, the default in use, and a recommendation. The default in use is what the code does now, unless the question says otherwise.

- **A. Do computed job limits stay, and when does a step's own cap go?** Options: (1) keep each CI job's limit as a net, computed from measured green runs (R3, 14:24 CST answers, and part 3; item 586, option a), and remove a step's own cap when the hang stop covers that step; (2) drop a job's limit once every step in it is under the hang stop; (3) drop every computed job limit and keep only GitHub's job limit. Default in use: the job caps as they stand in the workflows, as static `timeout-minutes` values. No script on main computes a job cap from green runs, so option (1) is not built. The only computed bound on main is the mutation bound in `hooks/mutate_shared.py`, which comes from a clean-source control run in the same call, not from CI runs. Decision `hang-stop` keeps job caps as the last net for a busy loop (its job caps bullet). Its step reading, that a step's own cap goes when the hang stop covers it, is the consultant's reading of the Nov 23 words, not his words. Recommendation: (1), so he rules on the step-cap point in his own words.
- **B. Does the rule admit owner picks?** Options: (1) outsiders and owner picks, as decision `outsider-fixed-numbers` says; (2) outsiders only, as his Dec 2 words say. Default in use: (1). Recommendation: (2).
- **C. Who picked the seven judge margin numbers?** Options: (1) keep them as delegated: his Dec 5 words grant the setting, and the Sim Manager picked the numbers; (2) he names each number; (3) remove the rows, so the margins have no basis and may not stop a run. Default in use: (1), with the row's `owner_picked` flag as it stands. Recommendation: (1). The flag should read delegated, which is a code change, not here.
- **D. What does the 40-minute stop (question 29, option 29a) stop?** Options: (1) name the run it stops; (2) drop it, if the hang stop already covers the case. Default in use: none. No code found. Recommendation: (2), if he agrees the hang stop covers it.
- **E. Which table holds "every spot we have hand written times"?** His Dec 3 words describe a table, and the answer under that item names the census on the ledger branch. His Dec 5 words say "that one table we keep". Options: (1) the census; (2) the table in this record; (3) another table. Default in use: none. Recommendation: none. This record cannot say which table he means. He should confirm.
- **F. Is the audit hold cap removed now?** Options: (1) keep it until hang detection exists, as the compaction-settings lane's record says; (2) remove it with the lane's safe exit, as the lane records his "approved". Default in use: (1). Recommendation: (2), once the lane's draft pull request is read and matches its plan.
- **G. What happens to rows with no basis?** Options: (1) he gives a basis for each row that stops or holds a run, or the row goes; (2) each row goes when its file is next touched; (3) he rules on each row when it comes up. Default in use: the code still runs these rows. That conflicts with decision `outsider-fixed-numbers`, which says a number with no outsider or owner basis may not stop a run. The owner decides. Recommendation: (1).

## Build items

These are gaps between a ruling and the code. They are not owner questions.

- **First hang.** `hang-stop` reads a first hang as unknown, or as FAIL after an error line, and the step stays red (its HANG-line and exception bullets). Roadmap ruling R3, part 2, says a hang is "never red, never a merge refusal; retried once, then reported". Item 557, option a, makes a second hang red, which is narrower than "never red". Whether the retry is built is unknown from this record.
- **Pushed-head wait.** The merge tool refuses a merge when the pushed-head wait ends (row in the table). Roadmap ruling R3, part 2, says a stop is never a merge refusal.
- **Local bounds.** Roadmap ruling R3's 14:24 CST answer says local tools use the silence stop only, and its supersedes entry names the Retire, Python floor and mutation-run bounds as replaced. Those bounds are still in the code on main. Whether the silence stop covers them is unknown.

## Unknown in this record

- The target of the 40-minute stop (question 29, option 29a). No code hit.
- The basis of the `sim_boot_record.py` PostToolUse entry at the app limit.
- The channel of the Nov 1 job caps stopgap and the Dec 1 words for question 29, and the carrier of the Dec 5 00:28 words to this record.
- Whether the "let windows know" sentence of Dec 6 16:34 CST is his. The two roadmap records say it is, relayed. The mail 8f7fbf286be1 is not read here.
- The compaction-settings lane's draft pull request 4464 and mail 8f7fbf286be1. Neither is read here.
- The ledger push owed limit has no code.

## Not decided here

- The value of any row.
- Whether owner picks are in scope (open question B).
- Any change to code, to `hooks/limits.json`, or to any workflow.
- The first hang's reading and the pushed-head refusal. They are build items, not owner questions (Build items).

## Cost

Docs only. This record adds no process, file, timer or log. Each cost line in the decisions it cites stays as written.

Kind: process
Home: hooks/limits.json
