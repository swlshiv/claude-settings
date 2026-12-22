# Keep-going check: one concept

## The ruling

There is one keep-going check: the reply judge, `hooks/reply_judge.py`, under its rule `parallelism-keep-going`. No word list runs beside it.

- Owner, typed in chat at about 23:39 CST Dec 21 2026: "i think skipping here is a mistake" (the judge was told to skip `Unstarted:` and Next lines).
- Owner, same time: "weird it sounds like we accidentally buitl two systmes in parallel first of all so id say step one is ensure a merge occurs i dont want two setups".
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
- The report guard's Unstarted check (`unstarted_problem` in `lint/report_guard.py`) stays. It refuses a missing `Unstarted:` line and a wait with no cause, which is the report's shape, not the judgment of a stall.

## Not built

Step two is a way to wake an idle session, such as the `asyncRewake` hook setting that `hooks/ci_wake.py` uses. Today the note lands on the session's next turn, so an idle session stays idle.

## Sources

- `hooks/reply_judge.py`, `lint/report_guard.py`, `docs/decisions/reply-judge-samples-never-refuses.md`
- `roadmap/data/steps/keep-going-stop-check.json` and `roadmap/rulings/own-1046-b-also-next-lines.json` (ref roadmap)
