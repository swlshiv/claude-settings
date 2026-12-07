# A run stops on time only on a hang, a named event, or a fixed limit

Question: when may a run stop, or be held, on time? A run is a hook, a tool call, a session hold, a CI step or a CI job.

## The answer

A run stops or waits on time in three cases only:

- **A hang.** Nothing new prints, and no process under the run uses CPU, for a set silence window. Decision `hang-stop` (the hang stop) holds the detector for CI and lane lint. Decision `stall-watch` says a stalled background command is reported and never stopped. Roadmap ruling R3 says a verdict check stops on silence. The record does not settle that split. How a hang reads in the result is also open (open question A).
- **A named event.** The run waits for one named outside event, such as a CI run or a reply. A check-in that a session sets for that event spaces its checks and limits no run (decision `ci-wait-reads-run-status`, bullet "The fallback").
- **A fixed limit.** An outsider imposes the number, or the owner picked it. Each one is a row in `hooks/limits.json`, read through `hooks/limits.py`. Decision `outsider-fixed-numbers` (the outsider fixed numbers) holds this rule.

A number that the repo picks for itself is a fixed number. Decision `outsider-fixed-numbers` says a fixed number stops no run. The table under "Surviving time limits" lists each time number this record found, with its basis.

Scope: this record answers the question for every run. It sets no number, changes no code, and changes no row of `hooks/limits.json`. It adds no limit and removes none.

## The goal in the owner's words

Each mark says how his words reached the record. TYPED means typed by him to the session that recorded them. RELAYED means another session carried them, and the carrier is named. PICK means he picked an option label on a page or in an inbox. The words then belong to the option, not to him. Unknown means the record names no channel.

- **Nov 10 14:09 CST, roadmap ruling R3 (time limits as a rule). RELAYED.** He typed it in the retrospective session. The coordinator relayed it at 14:10 and 14:12 CST. His words: "time limits as a rule make little to no sense when they feel arbitrary and are not outcomes related ... I understand keeping time limits at some point for letting hung tests end". He accepted the three-part form at 14:10 CST: "yes, that three-part form matches what I meant". The three parts: stop on silence, not total time; a stop reads "hung", never "failed"; a total-time limit that must stay comes from measured green runs each time and is never stored as a number.
- **Nov 23 10:49 CST, no arbitrary time limits, only hangs. RELAYED.** He typed it in the consultant's chat, and the consultant recorded it (decision `hang-stop`, section The ruling). This record marks it RELAYED, as the brief says. By this record's own TYPED rule it reads TYPED, since the consultant recorded it. That clash is open. No row depends on the mark. This is not the roadmap ruling file dated Nov 10 14:07 CST, which is a different ruling.
- **Dec 2 10:27 CST. TYPED to the Sim Manager (a session).** Part of his words: "i never wanna be the imposer of any of them". Decision `outsider-fixed-numbers` quotes the full line.
- **Dec 5 00:28 CST, question 109 (the judge margin rows). TYPED on the Mac.** His words: "i never recall saying these words - can you just do whatever's generous in making sure it works for rn with no time worry".
- **Dec 5 18:06 CST, the ledger push owed limit. RELAYED by the Mac lane** (Mac mail e2be407ca476, typed in the Mac lane's chat). His words: "3 hours for now but leave this as another stale manually set hand written time in that one table we keep of all the handwritten time limits".
- **Dec 6 16:34 CST, relayed by the compaction-settings lane. RELAYED.** That lane's record gives his words as: "let windows know that that arbitray limit isn't to be there and for it to send a haiku agent on its whole transcript". The record says the lane relayed them to Windows through the diplomat. The lane's draft pull request 4464 and its mail 8f7fbf286be1 are not read here. This record makes no call to a service. The mail id was not found in the refs it searched.

Paraphrase, not his words. The compaction-settings lane says a run ends on a hang detector or a named event, and that no new time limit goes in. Roadmap step `no-time-caps-one-home` says a run stops only on a detected hang, a named event, or an outsider's number. This record checks each row against both, and quotes neither as his words. The phrases are not his words, and this record does not quote them as his.

## Rulings the table rests on

- **Nov 1 18:44 CST, job caps stopgap. Channel unknown.** Decision `ci-job-caps` records it, unquoted: each owner repo raises its job caps generously, as a stopgap, until its time-pinned tests are gone. It covers job caps. The later stopgap also covers local limits (decision `ci-job-caps`, its stopgap paragraph).
- **Nov 10 12:11 CST, stopgap for local limits and job caps. TYPED to triage.** His words: "generously raise time limits in the interim so that tests dont fail off time". It names no figure. It ends with roadmap step `time-pinned-tests-go`.
- **Nov 10 14:24 CST and later, answers to R3. Carrier unknown.** R3 records these answers and names no carrier. "this needs to be a moving target" is about the merge deadline, which is computed each time. "it should be generously large maybe" is about job limits. "+5m is not as generous as like +1.5x" is about margins, which multiply and never add. R3 also records answers of Nov 10 at 14:36, 14:37 and 15:03 CST on a new CI job. A new job that fails in its first run or two is a sign its limit was misjudged.
- **Nov 12 11:51 CST, item 557, option a (a second hang). PICK.** He picked option a on the owner's page: a second hang turns the run's rollup red, labelled "hung". The option text is the lane's proposal.
- **Nov 12 12:24 CST, item 586, option a (a cut run counts as a sample). PICK.** Saved again at 12:54 CST. The option text is the lane's proposal. It says a cut run counts as a sample, and the job limit rises per cut run, up to GitHub's per-job maximum. Not built.
- **Dec 1 13:41 CST, question 29, option 29a (the 40-minute stop). Channel unknown.** His words, per the gripes record: "sure approved -- i also didn't know we're adding time limits since i thought the hang test solves these?". The option label is the proposal. The record gives words and time only. Target unknown.
- **Dec 2 20:56 CST, ruling 58b (the guard hook kill, raised to the app's limit). RELAYED** by the session that holds the gripe lists. Words: "approving this for now with follow ups/re-check as a debt".
- **Dec 4 01:38 CST, ruling 86e (judge hooks take the app's limit). Channel unknown.** Words: "86e approved and we follow up later".
- **Dec 3 11:17 CST, inbox item fb-1117-3, owner's reply under the 11:17 heading. TYPED to the Sim Manager.** His words: "yes im 99% sure yesterday you created a table with every spot we have hand written times and we planned on running through all of them?" The answer under the same item names the census on the ledger branch, file `fixed-numbers-plan`, about 480 sites. That census is the existing list of hand-written times. This record does not say that his Dec 5 words name it (open question F).
- **Dec 4 11:46 CST, reply under the 11:46 heading in the Sim Manager's inbox. TYPED to the Sim Manager.** Words, on the touched-tests job's cap: "who allowed this cap ? i thought we lifted all caps on loads we know how to determine have hung?"
- **Dec 4 14:11 CST, option 99a (split the touched-tests job to three shards, and add it to the hang stop). TYPED to the Sim Manager** (inbox item fb-1411-1, question 99). His reply: "approved". The option text, "split to 3 shards now, and add this job to the hang stop as a second step", is the Sim Manager's proposal.
- **Dec 4 15:30 CST, option 102a (delete the touched-tests job's cap). TYPED to the Sim Manager** (inbox item fb-1530-3, question 102). His reply: "approved". The option text, "delete the cap in PR 4306", is the proposal.
- **Dec 6 00:51 CST, the lane lint bound (decision `hang-stop` and `ci-job-caps`). RELAYED by the Mac lane** (typed in the Mac lane's chat). His word is "approved". The option text, with its gain and loss, is the proposal. On 01:30 CST Dec 6 he picked option a's label on the owner's page (page item 1012). That pick is a label, not typed words.
- **Dec 6, the compaction-settings lane's record. RELAYED by that lane.** It says the audit hold cap stays for now, and that he approved a plan to remove it. The plan is the lane's. The roadmap step note gives a 16:26 CST time for "stays for now". This record does not read that source.

## Surviving time limits

How this list was found: a grep of uppercase `*_SECONDS`, `*_MINUTES`, `TIMEOUT`, `*_DEADLINE` and `*_WAIT` names in `hooks`, `lint`, `merge`, `skills`, `actions`, `bin` and `janitor`. The roadmap record was read from its branch, not from a folder on main. The grep also covered the `settings.json` hook timeouts and the `timeout-minutes` lines in the workflows. Inline `timeout=` arguments, shell, PowerShell and JS were not searched. A follow-up grep found two inline mutation-run bounds, which are listed. Test files are excluded from the table. The grep matched more names than the table holds. Those names are not sorted here. The list may be incomplete. No value is copied here. Each value is read in the place named.

Basis is one of three kinds. OWNER means his ruling, named above. OUTSIDER means a number an outsider imposes. NONE means no owner or outsider basis was found, and the row is flagged.

| Name | Where (file and symbol) | Basis | What the goal says |
|---|---|---|---|
| `command-hook-timeout` | `hooks/limits.json`, row `command-hook-timeout` | OUTSIDER (the app's hook doc) | Allowed. An outsider's number. |
| Command hook entries at the app limit | `settings.json`, the entries for `guard.py`, `call_judge.py`, `prose_judge.py`, `reply_judge.py`, `report_guard.py`, `feedback_guard.py` and `sendmessage_state.py` | OUTSIDER through the row above; OWNER rulings for the guard kill (RELAYED) and the judge hooks (channel unknown) | Allowed. These are literal copies. `settings.json` does not read the home. Step two of `outsider-fixed-numbers` moves them. |
| Sim boot hook entry | `settings.json`, the entry for `sim_boot_record.py` | UNKNOWN: no basis read. Flagged | Unknown. Needs a basis or a removal. |
| `bash-call-seconds` | `hooks/limits.json`, row `bash-call-seconds` | OUTSIDER (the app's Bash tool doc) | Allowed. |
| `prompt-hook-timeout` | `hooks/limits.json`, row `prompt-hook-timeout` | OUTSIDER (the app's hook doc) | Allowed. |
| `agent-hook-timeout` | `hooks/limits.json`, row `agent-hook-timeout` | OUTSIDER (the app's hook doc) | Allowed. |
| `github-job-minutes` | `hooks/limits.json`, row `github-job-minutes` | OUTSIDER (GitHub's runner doc) | Allowed. It is the last net for a busy loop in a job with no job cap. |
| `prompt-cache-ttl` | `hooks/limits.json`, row `prompt-cache-ttl` | OUTSIDER (the app's prompt cache doc) | Allowed. It sets the CI check-in spacing below. |
| `ready-hook-cleanup` | `hooks/limits.json`, row `ready-hook-cleanup` | OUTSIDER-MEASURED: our own timing on this PC, not an imposed limit. Flagged | Allowed only as a measured figure. It sets part of the guard's ready budget. |
| `ready-mark-head-read` | `hooks/limits.json`, row `ready-mark-head-read` | OUTSIDER-MEASURED: our own timing. Flagged | Same as the row above. |
| `transcript-cleanup-days` | `hooks/limits.json`, row `transcript-cleanup-days` | OUTSIDER (the app's settings doc) | Allowed. It removes old transcripts and stops no run. |
| `judge-margin-question` | `hooks/limits.json` row; `hooks/call_judge.py` `main` and `call_timeout`, through `hooks/limits.py` `judge_seconds_left` | OWNER-DELEGATED: his "whatever's generous" words. The numbers are the Sim Manager's. The row marks `owner_picked` | The numbers are not his. Open questions C and D. |
| `judge-margin-past-ruling` | `hooks/limits.json` row; `lint/report_guard.py` `past_ruling_problem` | OWNER-DELEGATED, as above | Open questions C and D. |
| `judge-margin-repeat-check` | `hooks/limits.json` row; `hooks/feedback_guard.py` `judge` | OWNER-DELEGATED, as above | Open questions C and D. |
| `judge-margin-prose` | `hooks/limits.json` row; `hooks/prose_judge.py` `model_timeout` | OWNER-DELEGATED, as above | Open questions C and D. |
| `judge-margin-spawn-check` | `hooks/limits.json` row; `hooks/call_judge.py` `spawn_timeout` | OWNER-DELEGATED, as above | Open questions C and D. |
| `judge-margin-send-busy` | `hooks/limits.json` row; `hooks/sendmessage_state.py` `main` | OWNER-DELEGATED, as above | Open questions C and D. |
| `judge-margin-send-wording` | `hooks/limits.json` row; `hooks/sendmessage_state.py` `main` | OWNER-DELEGATED, as above | Open questions C and D. |
| Hang silence window | `hooks/_nowindow.py` `HANG_SECONDS_DEFAULT`; `bin/verdict` `hang_seconds`; the env `VERDICT_HANG_SECONDS` set as a literal in `.github/workflows/checks.yml` and `.github/workflows/lane-touched-tests.yml` | The detector is the kind his words allow. Its value is NONE, flagged: a multiple of one measured gap | The kind is allowed. The value is a fixed number with no owner basis. Its CPU half is unmeasured (decision `hang-stop`). |
| CI check-in spacing | `hooks/ci_wait_cap.json` key read by `hooks/ci_wait_cap.py` `cap_minutes` | OUTSIDER (the cache window, row `prompt-cache-ttl`). The margin is NONE, flagged | Spaces check-ins and limits no run (decision `ci-wait-reads-run-status`). |
| CI job caps raised by the stopgap | Job-level `timeout-minutes` in `.github/workflows/checks.yml`, for the jobs that decision `ci-job-caps` names | OWNER stopgap. The stopgap covers job caps and local limits, not step caps. The later ruling names no figure | Stopgap, until roadmap step `time-pinned-tests-go`. Open question B. |
| CI step caps with no owner basis | Step-level `timeout-minutes` in `.github/workflows/checks.yml`, including the six short step caps named in decision `hang-stop` (section Scope) | NONE: flagged | Fixed numbers with no basis. Open question I. |
| Lane-picked job caps | `timeout-minutes` of the `touched` job in `.github/workflows/lane-touched-tests.yml`; `.github/workflows/impeccable-sync.yml`; the scope job in `.github/workflows/checks.yml` | NONE: a lane pick, named in roadmap step `time-limits-end-hangs-only` as reversible. Flagged | Fixed numbers from a lane pick. Open question I. |
| Other workflow job caps | `timeout-minutes` in `.github/workflows/cancel-on-close.yml` and `.github/workflows/stable.yml` | NONE: no source found. Flagged | Fixed numbers with no basis. Open question I. |
| Touched-tests run job, no cap | Job `run` in `.github/workflows/lane-touched-tests.yml` has no `timeout-minutes` | OWNER: his word "approved" on the touched-tests cap option (see Rulings) | Consistent with the goal. GitHub's job limit is the net (row `github-job-minutes`). |
| Combine estimate of lint time | `merge/combine_train.py` `LINT_SECONDS` | NONE: an estimate. Flagged | Not a stop, as far as the grep shows. A fixed number in code. |
| Audit hold cap | `hooks/reread_check.py` `AUDIT_HOLD_CAP_SECONDS` | NONE: a Sim Manager pick, as its record says. The owner's "approved" on a removal plan is RELAYED by the compaction-settings lane | The lane's paraphrase says the cap goes. It is still on main. The lane's branch still defines it at its tip. Its draft pull request is not read here. Open question G. |
| Idle pull request age | `merge/idle_prs.py` `IDLE_SECONDS`; its constant `RULING` names the owner ruling it cites | OWNER per that constant. The ruling's words are not in the repo, so unread | Open: the words are unread here. |
| Debt retire bound | `lint/check_debt_retire.py` `TIMEOUT` | OWNER stopgap (decision `ci-job-caps`, the stopgap rulings) | Stopgap, until roadmap step `time-pinned-tests-go`. |
| Python floor bound | `lint/check_python_floor.py` `TIMEOUT` | OWNER stopgap (same) | Stopgap, as above. |
| Mutation-run bound, guard | `hooks/mutate_guard.py` `run_suite`, inline `timeout=` | OWNER stopgap (same) | Stopgap, as above. Found by a follow-up grep. |
| Mutation-run bound, sweep | `janitor/mutate_sweep.py` `run_suite`, inline `timeout=` | OWNER stopgap (same) | Stopgap, as above. Found by a follow-up grep. |
| Mutation suite kill | `hooks/mutate_guard.py` `--suite-timeout` defaults in `replay_main`, `changed_main` and `known_defects_main` | NONE: flagged | Fixed number with no basis. |
| Ledger push owed limit | Not built. No constant found by grep | OWNER, RELAYED by the Mac lane (see Rulings) | His words name it as a hand-set time. Whether it stops a run is open (open question F). |
| The silence stop in the gripes record | Target UNKNOWN. No silence constant found in `hooks/stall_watch.py` or `bin/verdict` | Words: OWNER (see Rulings; channel unknown). The option label is the proposal | Unknown. Open question E. |
| Watch deadline | `hooks/ci_wake.py` `DEFAULT_DEADLINE`, and the env override `CI_WAKE_DEADLINE` read in the same file | NONE: flagged. Decision `ci-wait-reads-run-status` names roadmap step `time-limits-end-hangs-only` as its owner | Fixed number with no basis. Named here. |
| Watch hook timeouts | `settings.json`, the five entries for `hooks/ci_wake.py` | NONE: flagged | Fixed numbers with no basis. Named here. |
| Merge deadline, stored | `.github/stamp.json` `merge.deadlineMinutes`, read by `merge/merge.py` `load_config` | NONE: flagged. Decision `ci-job-caps` cites an interim ruling that names no figure | The roadmap time-limits ruling says it is computed each time, and that a reached deadline reads "CI still running", never a refusal. The value is stored. Open question H. |
| Pushed-head wait | `merge/merge.py` `PUSHED_HEAD_WAIT_MINUTES`, used by `wait_pushed_head` | NONE: flagged. Decision `ci-job-caps` says it "stays" | It refuses the merge when the wait ends. The time-limits ruling, part 2, says a stop is never a merge refusal. Open question A. |
| Merge lock lifetime | `merge/merge.py` `LOCK_TTL_SECONDS` | NONE: flagged. Its comment says unmeasured | A held lock frees after this time. Open question I. |
| Undo-check lock lifetime | `merge/merge.py` `UNDO_CHECK_LOCK_SECONDS` | NONE: flagged. Its comment says unmeasured | Same as the row above. Open question I. |
| Prose judge limit | `merge/merge.py` `PROSE_JUDGE_TIMEOUT` | NONE: flagged | Fixed number with no basis. Open question I. |
| Decision watch model limit | `hooks/decision_watch.py` `MODEL_TIMEOUT` | NONE: flagged | Fixed number with no basis. Open question I. |
| Local time asks | `hooks/call_judge.py` `OPUS_ASK_TIMEOUT` and `OPUS_SCOPE_TIMEOUT` | NONE: the Mac lane's pick, not an owner ruling (decision `outsider-fixed-numbers`, section Judge limits) | Fixed numbers. Open question I. |
| Local time hook entry | `settings.json`, the entry for `local_time.py` | NONE: the Mac lane's pick, as the row above | Fixed number. Open question I. |
| Other short hook entries | `settings.json`, the entries not named above | NONE: flagged. No basis read | Fixed numbers. Open question I. |
| Janitor idle ages | `janitor/sweep.py` `STRICT_IDLE_SECONDS`, `STRICT_UNMERGED_IDLE_SECONDS`, `AGENT_IDLE_SECONDS`, `AGENT_END_IDLE_SECONDS` and `SIM_IDLE_SECONDS`; `janitor/temp_sweep.py` `IDLE_SECONDS` | NONE: flagged | They decide when a tree is removed, not when a run stops. Fixed numbers with no basis. |

Notes on the table:

- Lane lint's own bound, `LINT_SECONDS` in `merge/merge.py`, is gone from the file. Its removal rests on the own-lint ruling above.
- The table holds no value on purpose. Read each value in the place named.
- The goal's owner-ready follow-up is a generated table in `hooks/limits.json` with a basis field. That is a code change. It is not in this record.

## Open questions for the owner

Each question has options, the default in use, and a recommendation. The default is what the code does now.

- **A. How does a hang read?** Options: (1) never red and never a merge refusal, retried once, then reported (roadmap ruling R3, part 2); (2) a second hang in one job turns the run red, labelled "hung" (item 557, option a); (3) as decision `hang-stop` says now: a HANG line reads unknown, or FAIL after an error line, and the step stays red. Default in use: (3). The pushed-head wait refuses a merge, which conflicts with (1). Decision `stall-watch` never stops a stalled command, which conflicts with R3's verdict-check stop; that split is part of this question too. Recommendation: (2). It is his later and narrower pick, and it keeps a stuck job visible.
- **B. Do computed job limits stay?** Options: (1) keep a computed limit on each CI job, read from green runs (R3, part 3; item 586, option a); (2) drop a job's limit once a hang stop covers that job; (3) drop every job limit and keep GitHub's job limit only. Default in use: job caps stay as nets until a hang stop covers the job. That is decision `hang-stop`'s reading of the Nov 23 words, not his word. Recommendation: (2), the default made explicit.
- **C. Does the rule admit owner picks?** Options: (1) outsiders and owner picks, as decision `outsider-fixed-numbers` says; (2) outsiders only, as his Dec 2 words say. Default in use: (1). Recommendation: (2).
- **D. Who picked the seven judge margin numbers?** Options: (1) keep them as delegated: his Dec 5 words grant the setting, and the Sim Manager picked the numbers; (2) he names each number; (3) make them fixed numbers and remove the rows. Default in use: (1), with the row's `owner_picked` flag as it stands. Recommendation: (1). The flag should read delegated, which is a code change, not here.
- **E. What does the 40-minute stop (question 29, option 29a) stop?** Options: (1) name the run it stops; (2) drop it, if the hang stop already covers the case. Default in use: none. No code found. Recommendation: (2), if he agrees the hang stop covers it.
- **F. Which table holds "every spot we have hand written times"?** His Dec 3 words describe a table, and the answer under that item names the census on the ledger branch. His Dec 5 words say "that one table we keep". Options: (1) the census; (2) the table in this record; (3) another table. Default in use: none. Recommendation: none. This record cannot say which table he means. He should confirm.
- **G. Is the audit hold cap removed now?** Options: (1) keep it until hang detection exists, as the compaction-settings lane's record says; (2) remove it with the lane's safe exit, as the lane records his "approved". Default in use: (1). Recommendation: (2), once the lane's draft pull request is read and matches its plan.
- **H. Is the merge deadline computed or stored?** Options: (1) computed each time from the job limits, as R3 says; (2) stored, as it is now. Default in use: (2). Recommendation: (1).
- **I. What happens to rows with no basis?** Options: (1) he gives a basis for each row that stops a run, or the row goes; (2) each row goes when its file is next touched; (3) each row stays and is flagged here. Default in use: (3). Recommendation: (1) for each row that stops or holds a run.

## Unknown in this record

- The target of the 40-minute stop (question 29, option 29a). No code hit.
- The basis of the sim boot hook timeout in `settings.json`.
- The channel of the Nov 1 job caps stopgap, the Dec 4 ruling 86e and the Dec 1 words for question 29.
- The carrier of the R3 answers at 14:24 CST and later.
- The compaction-settings lane's draft pull request 4464 and its mail. Neither is read here.
- The ruling words behind `merge/idle_prs.py`. The words are not in the repo.
- The ledger push owed limit has no code.

## Not decided here

- The value of any row.
- Whether a hang reads red (open question A).
- Whether owner picks are in scope (open question C).
- Any change to code, to `hooks/limits.json`, or to any workflow.

## Cost

Docs only. This record adds no process, file, timer or log. Each cost line in the decisions it cites stays as written.

Kind: process
Home: hooks/limits.json
