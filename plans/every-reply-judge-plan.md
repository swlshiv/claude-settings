**Verdict:** build it, but fold it into `hooks/reply_judge.py` instead of making a new hook. Code reads every reply for a trigger and checks the turn for a home. Haiku runs only on a triggered reply that has no home. The result is a note on the next turn, never a refusal. Glossary terms used: reply judge, finding, note, debt.

**Premises**
- P1 [read] The judge runs on 1 Stop in 5. Source: `hooks/reply_judge.py:76`, `:371` @1300887c70. Holds.
- P2 [read] A Stop hook that runs once per reply and exits already exists, and it is async. Source: `reply_judge.py:362-390`, `settings.json:128-130`. Holds. Only the rules and triggers are new.
- P3 [ruling] No new long-lived process. Source: `CLAUDE.md:11` (rule outcomes-mechanize-rules). Holds.
- P4 [notes] The fix in gripes:83 "refuses unless the turn holds a home". **Fails:** decision `reply-judge-samples-never-refuses` says a finding never refuses (owner 2026-10-13 11:33 CDT). Changing that needs the stale-decision protocol.
- P5 [notes] gripes:83 says the owner wants an interview on scope before this is queued. **Unknown** whether the 11:08 "send an opus plan" covers it. I did not decide this.
- P6 [read] The judge works in cloud. **Unknown, likely fails.** `invoke_model` logs in from a token file kept per machine (`hooks/decision_watch.py:593-617`), and `install.sh` on main never mentions it. I could read no cloud `guard.log`.
- P7 [ruling] It must work local and cloud, with a recourse (owner 10:48). This is a constraint. P6 means a design that relies on the model alone breaks it.
- P8 [notes] Open PRs 3751 and 3888 already try this (gripes:83). **Unknown:** the brief allows no `gh` call. Read both before building.

**Cost** (measured 11:2x CST)
- **Stops:** at most 5,350 in the 41 sessions active in the last 24 h, and 13,381 over 7 days. These are upper bounds, because each counter file under `~/.claude/state/reply-judge` holds the session's lifetime total.
- **Haiku calls per day:** unmeasured, because no log records calls. `guard.log` shows 13-71 findings per day from Nov 18 to Nov 25.
- **Time:** each call takes 6.6-8.0 s (3 runs, per the decision record). The owner feels no delay, because the hook is async.
- **Trigger rate:** over 9,310 assistant texts in the 60 newest transcripts, finding words hit 1,276 (14%) and wait words hit 2,018 (22%). The trigger alone passes about 1 text in 3 before the code check for a home. Judging every Stop would cost about 3x that. Money is unmeasured.

**Shape**
- **Reads:** the reply (`last_assistant_message`, `:367`), plus the turn's acts from `transcript_path` through `lint/_transcript.py` `read_transcript`. That is the one transcript reader, already used at `hooks/feedback_guard.py:1499`.
- **Finding not acted on:** the reply says false alarm, bug, defect, gap or remaining work, and there is no home. A home is either:
  - in the reply: a debt or note slug, `step:<slug>`, a PR or commit, a page item, or a gripe relay; or
  - in the turn: a Write or Edit under `docs/notes/` or `docs/debts/`, a `guard-outcome` command, or a gripes write or relay.
- **Weak wait:** a wait or hold verb whose object names no event. An event is a PR number, run id, page item, lane slug, time, grant or owner question.
- **Returns:** `{"ok": false, "reason": "<rule id>: <fix>"}`. The rule id is `roles-findings-are-debts-or-notes` or `parallelism-keep-going`. It goes out as a note on the next turn plus one `guard.log` line (read by the advisor at each cull), through the existing path at `:384-389`.
- **Platforms:** desktop and terminal use the same Stop entry and the `claude -p` child with the token file. Cloud uses the same entry, since there is no cloud exit at `:128`, but its login is unknown (P6).
- **Recourse:** if `invoke_model` errors on a triggered reply with no home, emit a note from the code check alone, saying the model did not run. The mod model call cannot be the home, because mods run only in the desktop app (decision `mods-no-cli-key-headless`).

**Acts, in order**
1. **Measure.** Run one cloud Stop with a trigger and read stderr for "reply judge failed open". Have an Audit Explore agent sample 100 triggered replies to measure precision. Check: both numbers are recorded in the decision.
2. **Test-author.** Add cases to `hooks/test_reply_judge.py` and show them red on 1300887c70 through `bin/red-run` (test-practices P2).
3. **Builder.** Change `hooks/reply_judge.py:1-51`, `:120-125` and `:362-390`: the two trigger regexes, the turn-acts reader, the code-only fallback note, and a second short prompt that holds only the two new rules. The short prompt keeps the 11 existing rules from seeing more replies and raising more false alarms.
4. **Records, rewritten in place:** decision `reply-judge-samples-never-refuses`, the reply_judge cost row in `haiku-prompt-hooks.md`, and `lint/rule_mechanisms.json:811-815`. Check: the `CostTests` class is green. This changes a check's verdict, so a fresh reviewer reads the diff.

**Red tests** (test-practices P3 named cause, P8 real fixtures, P11 allowed cases)
- The 09:59 incident reply, "Possible false alarm; I reworded the brief", on Stop 2 with no home in the turn: the model is called and the reason names the rule. Today this Stop is sampled out.
- The same reply plus a Write to `docs/notes/x.md` in the turn: no model call.
- A wait that names nothing (the 10:47 case) is judged. "waits on CI run 123" is not flagged.
- Model stub fails, trigger present, no home: the code-only note is emitted. With a home: nothing is emitted.
- No trigger on Stop 2: no model call, and nothing written except the counter (`CostTests`).

**Risks**
- **False alarms.** Is a `Next:` or `Unstarted:` line a home? This is open. Without an answer, every report risks a flag.
- **The wait regex is wide** (22% of texts), so the model has to carry the precision.
- **Overlap.** The report guard already refuses an Unstarted wait that names no shared file (`lint/report_guard.py:416-417`), and the consultant's lane `hold-on-clash-not-file` is changing that check. The judge should exempt Unstarted lines.
- **Load.** More `claude` children start at once.
- **Timing.** The note arrives on the next turn, possibly after the owner has already read the reply.

**Departs from:** the owner's "haiku agent for every one of my messages" (10:59). Code reads every reply, and Haiku runs only on a trigger with no home. Two alternatives: judge every Stop (about 3x the calls), or judge only turns that answer the owner, read through `_transcript.owner_text`. Not blocking.

**Deviations:** I wrote one scratch file listing the transcripts, in the scratchpad only. I started no background tasks.