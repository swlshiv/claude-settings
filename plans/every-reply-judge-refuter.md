**STANDS WITH CHANGES** (that is `revise`). The brief holds only the instructions and the two file paths, with no planner reasoning, so I judged the plan as written. Main is at e4118d2a. The plan cites 1300887c70, and none of the cited files differ between the two.

**Premises**
- P1 holds: `hooks/reply_judge.py:76` sets the sample, and `:371-375` skips any Stop that is not sampled or triggered.
- P2 holds: `settings.json:128-130` runs the hook async with a 25 s timeout, and `reply_judge.py:362-390` handles one Stop and exits.
- P3 holds: rule `outcomes-mechanize-rules`.
- P4 holds as the plan states it: the gripe's "refuses" clashes with decision `reply-judge-samples-never-refuses` (line 14, findings never refuse).
- P5 is unknown, as the plan says. The owner's scope interview (gripes:83) still gates the build.
- P6 is unknown, and the code points to fails. The model child gets only the token file or a copy of `.credentials.json` (`hooks/decision_watch.py:597`, `:651-660`). It never gets the parent session's own token. Nothing on main sets up `state/hook-token` in cloud: `install.sh` has no token step, and decision line 13 says the file is made by hand on each machine.
- P8 fails. Neither PR is an attempt at this judge. PR 3751 is a draft that files 24 review nits as notes, all under `docs/notes/`. PR 3888 is merged and adds a handoff rewrite check. Drop the "read both before building" step. The gripe's other prior attempts, PRs 2070 and 2104, are unknown, because my brief did not allow reading them.

**Gaps**
1. **Two model calls on one Stop.** The plan adds "a second short prompt". A Stop that is sampled and also triggered would make two calls of up to 20 s each (`:75`), inside the 25 s entry timeout (`settings.json:129`). If the hook is killed, the note is lost. The fix is one call per Stop: a sampled Stop judges 11 + 2 rules, and a Stop reached only by the new trigger judges the 2 new rules.
2. **Wrong transcript reader.** The plan reads the whole transcript with `read_transcript`. Use `_transcript.read_turn` instead (`lint/_transcript.py:217`). It reads only the current turn from the end of the file and is already used at `hooks/decision_watch.py:1163` and `hooks/ruling_home.py:484`.
3. **The fallback note cries wolf in cloud.** If P6 fails, every cloud reply that triggers and has no home gets a note written by code alone. The wait trigger hits 22% of texts, so that is a lot of notes, and a guard that cries wolf is spent. Limit the code-only note to the narrow finding words. On a failed model call for a wait, emit nothing, or one line per session saying the judge cannot run here.
4. **Measure cloud with one direct call.** Act 1 reads stderr from an async hook, and it is unknown whether that stderr can be seen in cloud. In one cloud session, call `decision_watch.invoke_model` once directly and check whether `state/hook-token` and `.credentials.json` exist. If the call fails there, the cause to fix is the cloud login, and the code-only note is a bandaid.
5. **The departure is an owner decision.** The plan marks "every message" versus "only on a trigger" as not blocking. That is the core of the owner's 10:59 idea, so bring it as a question with options and a recommendation.

**Simpler route:** add the two rules to `JUDGED_RULES` (`:120-125`) and the existing prompt. Add the two triggers to the condition at `:371-374`, and do the home check on the reply only. That needs no turn reader and no second prompt. It gives up two things: the 11 existing rules would judge about a third more Stops, and homes made in the turn (a `docs/notes/` write or a `guard-outcome` command) would be missed, which is the 09:59 incident case. With gap 1 applied, the plan's split keeps its value, so I do not recommend this route.

**Holds as written:** the note only and never a refusal, folding into `reply_judge.py`, exempting `Unstarted:` lines (overlap with `lint/report_guard.py:416-417`), and the `CostTests` class at `hooks/test_reply_judge.py:2656`.

I made no writes and started no background tasks.