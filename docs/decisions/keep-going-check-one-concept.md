# Keep-going check: one concept

## The ruling

The keep-going check is one concept: a Stop check that reads a session's report and acts when the report leaves queued work unstarted. Waiting-page item 1046 (what text it reads), waiting-page item 1045 (when it acts) and the build step `keep-going-stop-check` are combined and remolded as one concept (owner's words in the consultant's chat on Windows, relayed by the consultant at 10:16 CST Dec 10: 09:15 CST, "feel like all of this should combine and be remolded as one concept"; 09:44 CST, "you could've started ubilding it and ask later if its enforced vs log after the fact no?"; earlier, "I have more or less granted agreeing have't I?").

Kind: process
Home: lint/report_guard.py

## 1. Rule served and incidents

- The keep-going rule, `parallelism-keep-going` (CLAUDE.md): a session does not end its turn with queued work it could start. `lint/rule_mechanisms.json` lists it `unmechanized`, with the reason that the owner deferred a Stop check until the gap repeated (step c59, the keep-going rule's first build step, Oct 26).
- Incident, Dec 1 09:11 CST: the report's Next and Unstarted lines promised queued work. The turn ended with no agent or job, and nothing ran for two days.
- Incident, Dec 3 to Dec 5: the Sim Manager session left PR C, an owner-asked build, unstarted for 32 hours behind its own builds (owner, 02:02 CST Dec 5). The repeat of the gap is what the deferral waited for.
- Owner, 12:23 CST Dec 3: "the rule exists but its bad that its not mechanized".
- Sources: `roadmap/data/steps/keep-going-stop-check.json` (ref roadmap); `lint/rule_mechanisms.json` (ref main).

## 2. Chosen design

- Waiting-page item 1046 closed on option b, saved 20:05 CST Dec 7: "Also read Next lines that use future verbs." The options were a (read only the Unstarted line), b, and c (a model reads the report at Stop).
- The item names b's cost: "False alarms on almost every report."
- The existing Unstarted check (`unstarted_problem` in `lint/report_guard.py` on main) reads the Unstarted line, but only on a turn where a builder spawned. The new check adds a word list over the Next item. The draft exempts a Next line that names an allowed wait; that exemption is not ruled (below).
- The word list is built on the draft branch only, not on main (section 7).
- Open, not ruled: which future verbs count, and whether a Next line that names its wait is exempt. The owner said he decides later (Dec 8, 17:50 CST).
- Sources: `roadmap/rulings/own-1046-b-also-next-lines.json` (ref roadmap); `waiting/items/keep-going-text-read.json` and `waiting/answers/keep-going-text-read.json` (ref roadmap).

## 3. Why not a model judge

- The reply judge, `hooks/reply_judge.py` (decision `reply-judge-samples-never-refuses`), makes one call per reply, on its row (`agent-model-cap`). It prints a note for each finding and never refuses (owner ruling 2026-10-13 11:33 CDT; decision `reply-judge-samples-never-refuses`). Its waiting rule, `parallelism-keep-going`, reads a different thing from this check: whether a reply says it waits and names no event, not whether the report leaves queued work unstarted. The two stay separate checks (the Dec 10 ruling above covers the Stop report check in `lint/report_guard.py` only); each record points to the other.
- Its newer-rules prompt, `INSTRUCTIONS_NEW`, says: "Never flag a finding or a wait that an Unstarted or Next line lists, since that line is its home." A Next line that promises future work is such a line, so the judge is told never to flag this gap (`hooks/reply_judge.py:235`).
- A model check that refuses would hold each Stop. Item 1046 reports 4,450 Haiku judge calls at Stop, Dec 5 15:44 to Dec 6 20:50 CST: median 3.4 s, p90 10.8 s, max 57.3 s. The dollar cost per call is unmeasured.
- The reply judge timed out 16 times in 6 hours on Dec 3, on the owner's Windows PC. The count is not kept in the repo.
- The word list is code: one pattern pass over the reply the report guard already holds. It makes no model call.
- Word lists fail both ways (item 1046 note). Item 1046's examples for the existing Unstarted parser: "starts after the load brake clears and then lands" is refused wrongly, since "lands" reads as a wait on a merge; "is ready and will start next turn" passes. The draft's phrase list ("will start", "next turn") would log the second one. The check logs only, so nothing is refused today.

## 4. Now: log only

- The roles lane started the text reading as logging only. It writes one guard.log line per Stop with a hit, and never changes the Stop verdict.
- Owner words, relayed by the Windows consultant on Dec 8: "leave it log only for now maybe?" (13:50 CST) and "i mean it could've started on it right the question was just enforcing or logging?" (14:51 CST).
- Log only is not an owner ruling. The ruling `own-keep-going-one-concept` (roadmap, 09:25 CST Dec 10) says log only is the consultant's pick, not the owner's (option e of item 1045). The interim basis is the owner's Dec 8 words above; he decides later (Dec 8, 17:50 CST). Waiting-page item 1045 (when the check acts) is open. Its recommendation is c.
- Option e, log only, was added to item 1045 in its reply of Dec 9 (15:24 CST), in case it is the owner's pick. Section 5 lists the options.
- Sources: `roadmap/data/steps/keep-going-stop-check.json`, `roadmap/rulings/own-keep-going-one-concept.json` and `waiting/items/keep-going-refuse-unstarted.json` (ref roadmap).

## 5. Later: the options of waiting-page item 1045

The owner picks later (his words, Dec 8: he decides later). The log's counts would inform it; the count that would inform it is how often the rule's lines appear: the `keep-going-next-lines` noted count in the plain summary.

- a. Refuse only when nothing of the session runs. Gain: fewer refusals during a batch. Lose: the idle coordinator may pass at every Stop while builds run.
- b. Refuse any Unstarted item with no allowed reason, running work or not. Gain: catches the idle coordinator at its first Stop; simpler and cheaper. Lose: more refusals in the middle of a batch.
- c. Refuse only a repeat: the same item with no allowed reason at two Stops in a row. Gain: no false alarm for an item that is simply next in line; the idle session is caught at its second Stop. Lose: one idle turn passes first, and a session that rewords the item slips through. Recommended.
- d. Remind, never refuse: one line in the session's next prompt. Gain: no refusal and no stuck session; the cheapest. Lose: the session can ignore the line, and the rule stays unmechanized.
- e. Log only: count it and change nothing at Stop. Gain: no refusal, and the counts come before a rule. Lose: sessions can still end with queued work, and the count must be asked for.
- Waiting-page item 1047 (whether a typed owner override lifts the refusal) is answered b, saved 20:40 CST Dec 6: a typed override lifts it. That applies once the check refuses.

## 6. Log line and reader

- Rule `keep-going-next-lines`: one guard.log line per Stop with a hit, decision `noted`, matched field = the first hit line. Written with `guard_core.log_line` and appended with `guard_core.append_log_line`. No new file and no process. Cost: at most one line per Stop.
- The draft's reader line is wrong. It says `lint/guard_log_report.py --rule keep-going-next-lines`. On main, `--rule` narrows only with `--between START END` or `--outcomes`. Alone, it is ignored, and the plain summary prints every rule.
- What is true on main:
  - `python3 lint/guard_log_report.py --between START END --rule keep-going-next-lines` prints the rule's lines in a window. Times need a UTC offset.
  - `python3 lint/guard_log_report.py --days all` prints one row per rule with its noted count.
  - `--outcomes` does not count noted lines. It counts refusals and outcome claims only.

## 7. The draft

- Draft branch `keep-going-next-lines-log`, head `ad6e5d776f`: 2 commits ahead of main, 283 behind at the first read (the count moves). Files: `lint/report_guard.py` (+49), `lint/test_report_guard.py` (+140, -3).
- Merge: the REST compare gives no merge verdict. A local `git merge-tree` of the draft into main is clean.
- Flaw (a): only the first hit is logged (`hits[0]`). A second future-verb line in the same Next item writes no line.
- Flaw (b): the tests replay no real incident. They use made-up Next lines, such as "will start the merge pass next turn". Neither Dec 1 nor Dec 3 to Dec 5 is replayed.
- Flaw (c): the reader line is wrong (section 6).
- Flaw (d): the draft fixes two points the owner has not decided: the verb list (`KEEP_GOING_PHRASES`) and the wait exemption. Both are provisional.
- Flaw (e): the test file changes the helper `verdict()` of the `UnstartedItemsTests` class: it gains a `config` argument and now calls the new `run_stop()`, which also returns stderr. It still returns the same decision value. Every existing test in that class runs through the change.
- Behaviour, not a defect: the log call runs after the `stop_hook_active` return. A Stop that re-enters after a block writes no line.

## 8. The lane that holds the step

- The step note and the open-work ledger row (commit `fa06ae28cc`) name the lane: "Roles lane (moved from the busy lane worker by the Sim Manager, 10:11 CST Dec 5)".
- The Roles lane acted on the step after that move. Its Dec 6 18:32 CST mail, forwarded by the Windows Sim Manager, opened waiting-page items 1045 to 1047. It started the logging build on Dec 8 (section 4).
- The sources conflict. The step note's lane line says Roles lane. The same note's later text (Windows' audit, Dec 10) says the Roles lane never held the step. The note also shows the Roles lane sending the Dec 6 mail and starting the Dec 8 logging build.
- The owner granted that the wrong roadmap lane is corrected (ruling `own-keep-going-one-concept`, roadmap). This record does not choose the right name. This record proposes that the roadmap's owner session applies it; this record does not edit the roadmap branch.
- This lane wrote this record on Dec 10. The step note (roadmap, updated 16:28 CST Dec 10) says draft PR 4591, branch `keep-going-log-final`, builds log only.

## Sources

- `docs/decisions/reply-judge-samples-never-refuses.md`, `hooks/reply_judge.py`, `lint/rule_mechanisms.json`, `lint/guard_log_report.py`, `lint/report_guard.py` (ref main)
- `roadmap/data/steps/keep-going-stop-check.json`, `roadmap/rulings/own-1046-b-also-next-lines.json`, `waiting/items/` and `waiting/answers/` files for `keep-going-refuse-unstarted`, `keep-going-text-read` and `keep-going-no-override` (ref roadmap)
- `lint/report_guard.py`, `lint/test_report_guard.py` (ref keep-going-next-lines-log, the draft)
- `ledger/claude-settings-open-work.md` (commit fa06ae28cc)
