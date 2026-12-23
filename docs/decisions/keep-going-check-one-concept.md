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
- The words replaced the log-only word list `keep-going-next-lines` in `lint/report_guard.py`, which could not tell a real stall from a real wait. It answered waiting-page item 1046 (option b, Dec 7, read Next lines with future verbs); the Dec 21 words replace that pick.
- A model reads meaning, so it judges "I start it next turn" against "waits for PR #N" where a word list cannot.
- One model call per Stop, the call the judge already makes. No new process, file or timer.
- The judge never refuses (decision `reply-judge-samples-never-refuses`). Waiting-page item 1045 (when a check refuses) asked about a refusing check. None is built. Item 1047 (a typed override lifts a refusal) applies only if one is built.
- The report guard's Unstarted check (`unstarted_problem` in `lint/report_guard.py`) stays. It refuses a missing `Unstarted:` line and a wait with no cause, which covers the report's shape. It does not judge a stall.

## Wake

A keep-going finding wakes an idle session. The judge's Stop entry is `asyncRewake`, so exit 2 wakes the session with the note on stderr. Every other finding stays a note. The wake is no refusal: the reply already stands, and the wake text says it is a model's note, not the owner's word, and that the report is not sent again.

A finding wakes only when all of these hold (`wake_hold` in `hooks/reply_judge.py`). Else it stays a note, and its guard.log line starts `held <why>:`. A wake's line starts `woke:`.

- The report names an unstarted item or a next step, so a bare "Waiting." never wakes.
- The Stop input's `background_tasks` and `session_crons` are both there and empty.
- No prompt or wake reached the transcript after the hook started.
- No wake has landed since the last prompt that a person or a peer session sent. A task notice, an app reminder and another hook's refusal are not such a prompt.

Limits:

- A Stop that follows another hook's refusal is not judged (`stop_hook_active`), so a turn with a refused report gets no wake.
- Any background task or check-in holds the wake, a `mail wait` included.
- Whether a running CI watcher is listed in `background_tasks` is unmeasured.
- A forced check-in on a timer is not built. It needs a new long-lived process, and the wake covers the named case.

Measured, Claude Code 2.1.351, Haiku probe, Dec 22 2026: an `asyncRewake` Stop hook's exit 0 JSON is dropped, where an `async` hook's is delivered; exit 2 wakes; `stop_hook_active` is true on the woken turn's Stop.

Cost: at most one wake for each prompt sent. A wake is one model turn. The judge logged 7 keep-going findings in 657 calls from 16:00 to 18:50 CST Dec 22, which bounds the wakes in that window. One transcript read on a Stop with a keep-going finding; no new process or timer.

## Sources

- `hooks/reply_judge.py`, `lint/report_guard.py`, `docs/decisions/reply-judge-samples-never-refuses.md`
- `roadmap/data/steps/keep-going-stop-check.json` and `roadmap/rulings/own-1046-b-also-next-lines.json` (ref roadmap)
