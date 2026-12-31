# Keep-going check: one concept

## The ruling

There is one keep-going check: the reply judge, `hooks/reply_judge.py`, under its rule `parallelism-keep-going`. No word list runs beside it.

- Owner, typed in chat at about 23:39 CST Dec 21 2026: "i think skipping here is a mistake" (the judge was told to skip `Unstarted:` and Next lines).
- Owner, same time: "weird it sounds like we accidentally buitl two systmes in parallel", and "step one is ensure a merge occurs i dont want two setups".
- Owner, same time: "ya true that + forced check ins etc" (the check needs a way to wake an idle session).
- Owner, 09:15 CST Dec 10 2026, in the consultant's chat, relayed: "feel like all of this should combine and be remolded as one concept".

Kind: process
Home: hooks/reply_judge.py

## Rule served and incidents

- The keep-going rule, `parallelism-keep-going` (CLAUDE.md): a session does not end its turn with queued work it could start.
- Dec 1 09:11 CST: a report's Next and Unstarted lines promised queued work. The turn ended with no agent or job, and nothing ran for two days.
- Dec 3 to Dec 5: the Sim Manager session left an owner-asked build unstarted for 32 hours behind its own builds (owner, 02:02 CST Dec 5).
- Owner, 12:23 CST Dec 3: "the rule exists but its bad that its not mechanized".

## Design

- The judge reads each `Next` and `Unstarted:` line and judges each item on its own. It flags a session that ends its turn with work it could start now and no real wait. It also flags a wait that names nothing. The wording is `INSTRUCTIONS_NEW`.
- The words replaced the log-only word list `keep-going-next-lines` in `lint/report_guard.py`, which could not tell a real stall from a real wait. That word list answered waiting-page item 1046 (option b, Dec 7, read Next lines with future verbs). The Dec 21 words replace that pick.
- A model reads meaning, so it judges "I start it next turn" against "waits for PR #N" where a word list cannot.
- One model call per Stop, the call the judge already makes. No new process, file or timer.
- The judge never refuses (decision `reply-judge-never-refuses`). Waiting-page item 1045 (when a check refuses) asked about a refusing check. None is built. Item 1047 (a typed override lifts a refusal) applies only if one is built.
- The report guard's Unstarted check (`unstarted_problem` in `lint/report_guard.py`) stays. It refuses a missing `Unstarted:` line and a wait with no cause, which covers the report's shape. It does not judge a stall.

## Wake

A keep-going finding wakes an idle session. The judge's Stop entry is `asyncRewake`, so exit 2 wakes the session with the note on stderr. Every other finding stays a note. The wake is no refusal: the reply already stands, and the wake text says it is a model's note, not from the owner, and that the report is not sent again.

The wake text also asks for a check-in. A session whose wait is not for the owner, with nothing set to wake it, first sets one one-time check-in. This answers "forced check ins" in the owner's words above. He did not say what he meant, so the reading is the session's pick after a refuter, Dec 23 2026. The Stop check `hooks/stall_watch.py --stop` already forces one for an unwatched CI run and a long agent. For a wait that only the reply's prose names, a check-in that code forces needs a new long-lived process, a word list beside the judge, or a second wake path. The session counted its own Mac's transcripts, 04:20 to about 09:00 CST Dec 23 2026, about 1,500 stops of 37 sessions. At most 28 waits had nothing set to end them, and none stayed stuck. With no stall seen, nothing larger than this sentence is built.

A finding wakes only when all of these hold (`wake_hold` in `hooks/reply_judge.py`). Else it stays a note, and its guard.log line starts `held <why>:`. A wake's line starts `woke:`.

- The report names an unstarted item or a next step, so a bare "Waiting." never wakes.
- The Stop input's `session_crons` is there and empty.
- No prompt reached the transcript after the hook started, except a task notice or another hook's refusal. A notice of queued cloud messages counts as a prompt.
- No wake has landed since the last prompt that a person or a peer session sent. A task notice, a fired check-in, an app event or reminder, a compaction summary and another hook's refusal are not such a prompt. With no such prompt in the transcript, the session gets one wake in all.

A running job or `mail wait` holds nothing. On Dec 26 2026 the owner asked why no hook fired on a triage session's unstarted items (step `keep-going-hook-did-not-fire`). Every cloud session with a mailbox keeps `mail wait` running, so the old hold on any background task stopped every cloud wake. At that session's two Stops, a running export, a queued task notice and another hook's refusal also held the wake. A session with no sent prompt, such as a cloud session that another session started and no one typed into, could never wake. The session's pick after a refuter, Dec 26 2026.

Limits:

- A second wake needs a prompt the app marks as typed or sent by a session. A cloud `send_message` carries no such mark.
- A Stop that follows another hook's refusal is not judged (`stop_hook_active`), so a turn with a refused report gets no wake.
- A pending check-in holds the wake. Whether a cloud `send_later` check-in is listed in `session_crons` is unmeasured.
- Whether an `asyncRewake` exit 2 wakes a cloud session is unmeasured.
- The check-in is asked for, not forced. Only the session can set one, and no code checks that it did. A session that the judge does not flag is not asked.

Measured, Claude Code 2.1.351, Haiku probe, Dec 22 2026: an `asyncRewake` Stop hook's exit 0 JSON is dropped, where an `async` hook's is delivered; exit 2 wakes; `stop_hook_active` is true on the woken turn's Stop.

Cost: a wake is a model turn, and no new prompt frees a second one. A check-in that the wake asks for is one more turn when it fires. A Stop with a keep-going finding reads the transcript; a Stop with any finding writes a note file that the next prompt reads and removes. No new process or timer.

In the guard.log, keep-going findings were about one judge call in a hundred on the afternoon of Dec 22 2026, which bounds how often a session is woken.

Review, the session's pick after a refuter: after ten `woke:` lines in the guard.log, judge each by hand. Four or more wrong turns the wake back into a note. Step `keep-going-wake-review` holds it. The reader is the owner, who asks a session for that review. Each line names the long or short prompt.

Known before the merge: on past stops, about two flags in five were wrong, before any hold. No hold reads an owner's pause, so only the wake text covers a paused session.

## Sources

- `hooks/reply_judge.py`, `lint/report_guard.py`, `docs/decisions/reply-judge-never-refuses.md`
- `roadmap/data/steps/keep-going-stop-check.json` and `roadmap/rulings/own-1046-b-also-next-lines.json` (ref roadmap)
