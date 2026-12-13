# An owner override lets a refused or asked act through

## The ruling

The owner starts a prompt with the word `override`, or puts it alone on a line of a prose prompt. The guard then lets a refusal or an ask through, once or for a time. A grant names one rule, or none (blanket). The words after `override` are the reason, written to `guard.log` as one line.

Owner words, 2026-10-18 CDT:

- 15:27: `one act pass and time mode so if i just say override it's then but override <time> is length of pass`. A bare `override` is a one-act override. `override <time>` is a timed override of that length.
- 15:27: use the override to force through the removal of unrecognized worktrees and the stop of runaway processes.
- 15:30: the test cases also cover a worktree or branch that is in use or unpushed, `git checkout <path>`, and the stash help flag. A WSL node case is dropped, because `wsl-allow-list` already allows it.
- 15:34: a timed override reaches the agents the session starts.
- 15:34: `why cap it let me say`. A timed override has no cap. The owner picks the length.
- 15:34: an act that a typed override lets through is not a safety hole under `roles-review-cap-three` (a change gets three review rounds).

Owner, 2026-10-26 15:28 CDT, "Fix the hook": an active override lifts the SendMessage judges too. Both run in `hooks/sendmessage_state.py`, and its refusal goes through `refuse()`.

Step c80, option (a), Oct 26-27: a refusal names the override line. `refuse()` ends the printed reason with the line the owner types (`override.offer`, which names the refused rule), or with `override.NO_OVERRIDE` when the act is outside every override. Option (b), an AskUserQuestion answer that grants the override, stays deferred. Text from an agent grants nothing, so printing the line cannot let a session grant itself an override.

No Opus-only override word exists. The owner disliked that keyword (2026-11-25 14:12 CST), and a held model replaced it (The held model).

Owner, 2026-10-19 00:07 CDT, process-only: after round 3, a test-only re-point of mutation anchors lands with CI's mutation run as its proof, with no 4th review.

Owner, 2026-11-20 22:17 CST, chat, "A is good", answering option a: "add the additionalContext line and amend line 34. Gain: Claude sees each lifted refusal and can stop a bad act." The sentence on a valid override is that line. A lift now prints one context line, so Claude sees it.

Incident, 2026-11-20 14:55 CST: `override 4h` lifted `red-run-commit` silently. That rule refuses a commit that adds test lines with no valid Red-run trailer (decision `red-run-trailer-on-test-commits`, a commit that adds test lines carries the red run of those lines). Two commits with no Red-run trailer went in, in pull requests #3691 and #3749. The lift printed nothing, so Claude could not see it.

Incident, 2026-11-25 12:47 and 12:57 CST: the owner's typed `override` failed twice, because a desktop app block came before his words.

Owner, 2026-11-25 11:08 CST, question Q11 (grant design; the filed ruling is in the owner-decisions file, line 381):
"if the agent knows what was denied, it should be able to say, grant me override for <guard/rule/etc here> and it keeps narorw in that sense?"

The in service rulings, including the second half of question Q11, live in decision `in-service`.

Owner, 2026-12-03 20:28 CST, relayed by Mac mail 53c55a17f87f:
"override should moreso be scoped to the exact element its blocked and the override is offered for the targeted bypass of the specific blocker im encountering"

Owner, 2026-12-03 21:57 CST, Mac mail 6297b61d54e6, on question 82:
"why do i have to accept tradeoffs rather than better thought out solution?" That is a question. The design that answers it is in "The scope of a grant". It is not his ruling.

Owner, 2026-12-03 22:15 CST, typed on the Mac and relayed by Mac mail de3cb06585cd (inbox entry fb-2215-1), on option 85a, "let the one-use grant reach agents. Gain: an agent's blocker takes the same narrow lift as yours, with no 15-minute window over every rule. Lose: an agent act that main refuses passes on your typed word, for that one rule, once.":
"approved"

Orchestrator's call, not an owner grant:

- An override covers only the session where the owner typed it. The in service state is the one exception (decision `in-service`).
- A one-act override (blanket or for one rule) that nothing uses ends after 10 minutes (`ONCE_WINDOW`).
- A bare number is minutes: `override 15` is 15 minutes. The units are `m` and `h`.
- `override off` ends any override at once.
- The keyword counts as the first word of the owner prompt, after leading whitespace, in any case, or as a whole line of a prose prompt (owner, 2026-11-17 09:12 CST: an override line inside a prose message counts). A whole line that is `override`, `override <n>[m|h]`, `override off`, `override <rule-id>`, `override <rule-id> <n>[m|h]` or `override: <reason>` grants what that prompt would, only for an owner-typed prompt (a one-act rule id grants only after a refusal of that rule in the last 10 minutes; a timed one also on an older refusal or a listed id; see The scope of a grant): the gates of the plain asks refuse a notice, a fired task, an agent's `source`, and a cloud session's seed brief, so a brief or agent text grants nothing. A line inside a backtick or tilde fence, an indented code line (4 spaces or a tab), or a pasted or notice block grants nothing. `override` alone, or with a reason (`override: use opus for that one review agent`), is a one-act override. One punctuation mark may follow the word (`,` `.` `!` `;` `:` or a dash). It is dropped before the reason, so `override, yes` is `override yes`. All marks but `:` count only with whitespace or the end after them: `override.py is broken` and `override-15m` grant nothing. The reason keeps its case, folds newlines and tabs to spaces, and goes to `guard.log` through the guard's own locked log writer. `override <n>[m|h]` and `override off` keep their meaning only as the whole prompt after that mark: a word after a length or after `off` (`override 15m please`) grants nothing on this route, so an intended "off" never becomes a grant. A rest that holds a length goes to the plain override ask below. A word inside a sentence grants nothing. Neither does a word that only starts with it (`overrides`, `override15m`), a notice tag, tool output, or a file or text from an agent. The plain ask below grants nothing from a notice tag, tool output, a file, text from an agent, or a `<pasted_content>` block. The plain ask reads a later line with the whole word `override` outside code spans like any prompt. For example, `thanks`, then `override 15m` on the next line, grants 15m through the line route, with no judge call. Both routes read the prompt less its leading app blocks (`_typed`), so a desktop app block at the start blocks neither.
- An override file that is missing, unreadable, corrupt or of a kind this reader does not know is no override.
- `override` also lifts the Opus spawn refusal of `agent-model-cap`, and a refusal of a spawn above its role's row (`agent-role-model`; owner, 2026-11-01 17:25 CST, item 127, pick a, same for Sonnet and Opus). It never lifts that rule's settings-write ask, nor the no-model refusal of `agent-role-model`.
- The override take sits at the top of `refuse()` in `hooks/guard_core.py`, the one place that prints a deny or an ask. The veto runs first (see The scope of a grant).
- A valid override writes one guard log line, `override <rule>`. On a lift it also prints one stdout line: a PreToolUse `hookSpecificOutput` whose `additionalContext` is `override lifted: <rules>`, with no `permissionDecision`, so the normal permission flow still runs. It is stdout, not stderr, because Claude never sees stderr from a hook that exits 0. When a later rule of the same hook run refuses the call, the refusal reason carries `(override lifted: <rules>)` before the override offer line, and no second object prints.

## The scope of a grant

The owner's words at 21:57 CST on 2026-12-03 (Mac mail 6297b61d54e6, question 82, quoted above) are a question. They are not a design. The design below was worked out by the Sim Manager and a refuter, and relayed by the Sim Manager (2026-12-03). The owner did not type it. His own rulings on the design are his 20:28 CST words (above), option 85a, approved at 22:15 CST (above), and option 91a, which rules its binding (below).

The design, the lane's and the Sim Manager's, except the binding that option 91a rules (below): a one-use grant for one rule lifts only the next refusal of that rule, within the one-act window. `override <rule-id>` needs a recent refusal of that rule. The timed `override <rule-id> <n>[m|h]` does not (below, owner, 10:31 CST Dec 10 2026).

Owner, 2026-12-04 01:43 CST, typed on the Mac and relayed by Mac mail e0972f2f34e3 (inbox entry fb-0143-1), on question 90 (the Mac's key Q91), option 91a, as the Sim Manager's 01:27 CST text gave it:

- the session's own call was refused: a bare `override` lifts its own newest refusal;
- only an agent was refused: a bare `override` lifts the agent's newest;
- nothing refused yet: today's one-act grant;
- `override <rule-id>` lifts that rule, an agent's too.

"91a approved"

What is true now:

- Kinds. A grant is the file `state/override/<session_id>.json`. A blanket grant has kind `once` or `timed`. A scoped grant has kind `once-rule` or `timed-rule` and a `rule` field (`_write_override`). The held model keeps its own folder.
- Offer line. A refusal ends with `override.offer(rule)`: "To allow this act, type `override <rule>`: it lifts the next refusal of this rule, once." The blanket `override 15m` line is no longer offered. Typed blanket forms still work.
- Typed forms.
  - `override <rule-id>` is a one-act grant of that rule. `override <rule-id> <n>[m|h]` is a timed grant of that rule.
  - The one-act id is accepted only when this session's guard.log holds a refusal of that rule within `ONCE_WINDOW` before the prompt (`_recent_refusal`). The timed id is accepted on a refusal of that rule in the log's tail (the last 256 KiB, `LOG_TAIL_MAX`), else when `rule_audit.emitted_rule_ids` names it (`_known_rule`), so it may be typed in advance (owner, 2026-12-10 10:31 CST, typed in the consultant's chat and relayed word for word, "ah ok fix that then"). An unknown hyphenated id grants nothing, and no plain ask judges it. Known gap: six liftable ids are missing from that list (`prose-judge`, `spawn-judge`, `question-judge`, `blind-brief`, `parallelism-no-mid-task-talk`, `past-ruling`), so only a refusal of them lets the timed form grant.
  - A bare `override`, or `override <reason>`, binds to the rule of the session's own newest refusal in `ONCE_WINDOW`. If only an agent was refused, it binds to the agent's newest refusal. With no refusal in `ONCE_WINDOW`, it is the blanket one-act override (`_write_once`, `_recent_refusal`). The plain one-act ask binds the same way.
  - `override <n>[m|h]` writes a blanket timed grant. So does a plain timed ask (`grant_override_ask`).
- Lift. A scoped grant lifts only a refusal of its own rule (`_take_override`). A blanket grant lifts a refusal of any rule.
- CPU wait. `override load-brake` also lifts a `wait_for_cpu` wait of the machine-load brake, which makes no refusal: it binds to the wait's own `wait` row in guard.log (`_recent_refusal`, a named rule only), and the wait spends only a scoped grant (`scoped_only`); a blanket grant lifts it not. Its record is decision `machine-load-brake`.
- Brake mode. The owner's typed `brake light`, `brake turbo 8h` or `brake normal` line (`grant_mode`) shares the gates of `grant_service` (`_owner_ask`, `_keyword_line`) and the seed-turn gate (`_seed_turn`). It grants no override and lifts no refusal; it writes the mode file. Its record is decision `machine-load-brake`.
- Reach. A scoped one-act grant lifts its rule's next refusal in the session or in one of its agents (owner, 2026-12-03 22:15 CST, question 85a). A timed grant, blanket or scoped, reaches agents. The blanket one-act override never reaches an agent.
- Spend. A one-act grant is spent by its first lifted refusal (`_claim`). Within one call, a repeat refusal of its rule is lifted too (`take()`, `lifted`). A timed grant lifts every refusal of its rule until its end time. A grant is valid only before that end time.
- Older readers. An older reader knows only `once` and `timed`. It reads a scoped file as UNREAD, so the refusal stands. `timed_live(session_id, at, rule)` counts a live `timed-rule` file only when `rule` names its rule. The Opus-start audit passes `OPUS_RULE` (`agent-model-cap`), so a live timed grant scoped to that rule counts as the owner's grant. Without `rule`, it counts only the blanket `timed` kind. It only reads, and spends nothing.
- Vetoed rules. The veto runs before a grant is taken (`refuse()`, `set_override_veto`). A call that holds an act `never_lifted` names takes no grant, spends none, and prints `NO_OVERRIDE`. See "Outside every override".
- Known limit. A one-act grant that two sibling hooks both refuse is spent by the first lifted refusal, and the second refusal stands. A timed grant lifts both refusals it covers.

## The plain override ask

- Owner ask, 2026-11-07 12:44 CST (page ask `ask-mw6r5ldefg`): a plain typed override ask, such as `override that for 15 minutes please` or `yes override that`, lifts a refusal, as the plain model ask does. Departs from: main, keyword forms only for `override` — adds a judged plain-word route.
- `hooks/local_time.py` calls `override.grant_override_ask` after `grant()` and `grant_model_ask` granted nothing. It writes the same override file `grant()` writes: a blanket timed grant for a length in the words (`15m`, `15 minutes`, or a bare number right after a first word `override`, in minutes), else a one-act grant with the 10-minute window, bound as a bare `override` is (see Typed forms above).
- `grant()` defers to it only for a first word `override` whose rest is no whole keyword form and holds a length. A judge no or error keeps main's result: a reason form stays one-act, and `override 15m please` grants nothing. A judge error never widens one-act to timed.
- It shares the model ask's gates (`_owner_ask`, one helper): the `source` check, a notice start, cut pasted and notice blocks (a `<cross-session-message>` block too), a fired-task block, a `promptSource` `system` record, and the cloud seed check. Its judge is `call_judge.override_ask`, the same fail-closed call as `opus_ask` with its own prompt head.
- The prompt hook saves the owner's prompt to the inbox before any judge call, so a hook timeout during the call loses no capture. A capture error never stops a grant.
- A pasted refusal line from `override.offer` grants nothing: the word counts only outside backtick code spans.
- These get no judge call and no grant: no whole word `override` outside code spans, and a `NEGATIONS` word or `off` within `NEGATION_SPAN` words of it. So do a `?`, two lengths, a decimal or compound length, and the whole word `opus`, which the Opus route owns.
- Cost: at most one model call per owner prompt, only for a prompt that holds the whole word `override` and passes the gates. None for any other prompt.

## The owner's words only

An override or a held model comes only from words the owner typed. The ask (owner, relayed in the brief of the lane that added this section, night of 2026-12-12, time not given): a scheduled wake-up, a cron fire, a background-task or system prompt, a cross-session message, and app or CI event text grant nothing.

- Why it was open. On 2026-12-12 at 21:47 CST a session's own wake-up (its transcript record: `isMeta` true, `promptSource` `system`, `wakeupSource` `schedule_wakeup`) was granted a one-act override. About 15 of the 32 held-model grants since 2026-11-29 began with text a session wrote. The gates read the prompt's own transcript record. That record is not on disk when the hook runs (measured, Claude Code 2.1.345, a `claude -p` run: the transcript file did not exist for a first prompt, and the tail held only queue records for a later one), and the hook input carries no `source` (keys: `cwd`, `hook_event_name`, `permission_mode`, `prompt`, `prompt_id`, `scratchpad_dir`, `session_id`, `transcript_path`). So `isMeta`, `promptSource` and `wakeupSource` were never read in time, and the gate failed open. The feedback inbox saved the same 14 check-ins for the same reason (debt
  `inbox-saves-other-notices`). <!-- glossary-ok: existing debt id, not renamed here -->
- The gate (`override.session_wrote`), one home, run by `_owner_ask` (the model ask, the override ask, the prose line, the service and brake lines) and by the first-word `override` form, before any judge call. It reads what is on disk or in the environment, and grants nothing for: (1) a `claude -p` run, where `CLAUDE_CODE_SESSION_ATTENDED` is `0` (measured; not applied in a cloud lane, whose value is unmeasured); (2) a child session's first-prompt header `Background (from the session that started this one)` or `Task (from the session that started this one)`, and the loop wake-up's frame `# Autonomous loop` (a text prefix: a bandaid, since the hook sees no mark of them); (3) a prompt of 20 or more characters that, whitespace folded, equals the `prompt` of an earlier CronCreate or ScheduleWakeup call in the session's transcript (`shared_names.DESKTOP_CHECKIN_TOOLS`). In a count over the 250 newest local transcripts, test 3 matched 1,044 of 1,051 `schedule_wakeup` prompts and 339 of 359 `loop_wakeup` prompts; a bound of the last MiB would have missed 94 of the first group, so the read goes backward through the whole file and parses only lines that name those tools. An unreadable transcript, or no match, is not a refusal: the owner's words stand.
- Departs from: the first-word `override 15m` from a `system` source still grants (the decision text above, `FIRST_WORD_SOURCES`). The new gate refuses it only when the words equal text the session scheduled, so the system's blanket `override 15m` (under 20 characters) is unchanged.
- Not covered, unmeasured: a prompt that carries the owner's marks (`promptSource` `sdk`, `turnOrigin` `human`) but holds session text, such as a pasted brief; the marks are the same as his typed turns. A harness wake-up whose frame is not in the list above, and the CI text of the 2026-12-03 03:29 CST Opus hold (the record was not found by text). A stale or missing `shared_names` helper turns test 3 off.
- Every owner-word judge call (`call_judge.model_ask`, `override_ask`, `opus_scope`) now writes a `judge-call` line (label `UserPromptSubmit`), as the guard's judges do. The `opus-grant` line leads with `model <family>,` for every family, Opus too.

## The held model

- There is no keyword form for a model. `opus 2h` and `opus builders 2h` are plain words, read by the model judge like any other model ask. The one keyword left is an end word: `no <model>` or `<model> off`, such as `opus off`, ends a held model with no judge call (`_grant_end_word`).
- A held model lifts the spawn refusal of its own model only (`_take_opus`, given the spawn's model). A held Opus lifts an Opus spawn; a held Fable lifts a Fable spawn.
- The roles a hold names are `MODEL_ROLES`: `ASK_ROLES` plus Explore. Plan, the designer, the design reviewer and the refuter are not in it, because they run Opus by standing grant. An Explore on Opus with no `Audit:` marker is refused, and a held Opus that names Explore lifts it (owner, 2026-11-01 18:38 CST, item 137, pick a).
- It lifts nothing else: not the settings-write ask of `agent-model-cap`, and no other rule.
- It reaches agents, as a timed `override` does. It covers only the session where the owner typed it.
- The file is `state/override/opus/<session>.json` for every model. It has kind `opus`, `model`, `at`, `said`, `role` and, with no length stated, `end` `report`. It sits in its own folder, so a held model and an override do not replace each other, and `override off` leaves a held model in place. `state/` is frozen against Claude's writes, so a session cannot grant itself a hold.
- An Opus spawn that both a hold and an override cover uses the hold, so a one-act `override` stays unspent.
- `guard.log` gets `opus-grant` per hold written (its model, role, end and his words, cut), `opus-override` per lift, `opus-off` or `model-off` per end, and `opus-unread` per unreadable file.
- The plain ask (owner, 2026-11-03 19:47 CST, chat, "a read plain asks"): a plain ask in the owner's own typed prompt lifts the spawn refusal with no keyword. Fable takes the same route (owner, 2026-11-25 18:55 CST: "why are opus an fable not just getting the same treatment"). A step grant lifts the model its words name (owner, 2026-11-25 19:26 CST, relayed by Sim Manager).
- `hooks/local_time.py` calls `override.grant_model_ask` only when `grant()` granted nothing. It reads only the owner's typed words. First the leading app blocks are cut: a whole `<system-reminder>` block that a blank line closes, or that one newline separates from the block after it, repeated (`strip_app_notes`, `_typed`). Why: an app block sat ahead of the owner's words, so the gate read the block. Then a prompt that starts with a `shared_names.MACHINE_TAGS` or `NOTICE_FRAMES` notice grants nothing, an unclosed block included. So does a prompt that is only app blocks, or that holds a fired task's block. A `MACHINE_TAGS` or `NOTICE_FRAMES` block anywhere, a `<pasted_content>` block, and the text after an unclosed one are cut first. In a cloud session, a prompt with no earlier owner turn in the transcript is a seed prompt from another session, so it grants nothing. These records are never an owner turn: a `/effort` command record, an `isMeta` record, a record with `promptSource` `system`, and a record whose `origin.kind` is not human. A record with a fired-task block is never an owner turn either, and neither is the record of the current prompt itself. The plain ask grants only when the UserPromptSubmit payload's `source` is `user`, absent or null (`OPUS_ASK_SOURCES`). Any other value, such as `loop_wakeup`, `schedule_wakeup` or `system`, grants nothing. The first-word `override` forms read `source` too, for every rule (`FIRST_WORD_SOURCES`, `_grant_first_word`): they grant for an absent, null or `user` source (`OPUS_ASK_SOURCES`) and for `system`, so `override 15m` from a `system` prompt still grants; any other value, such as `agent`, `loop_wakeup`, `schedule_wakeup`, `poll_event` or `sdk`, writes no grant and removes none. When `source` is absent, the transcript reads below are the fallback. When the last user prompt record in the transcript tail is the prompt itself with `promptSource` `system`, the prompt grants nothing, in a local session too. Attachment and assistant records after it do not count. A prompt that carries a fired-task block (`<system-reminder>This task fired at`) grants nothing (owner, 2026-11-03 22:31 CST, cockpit item 225, pick a). The plain path skips a prompt whose first word is `override`.
- A model judge, `call_judge.model_ask` (haiku), answers one model of `MODEL_FAMILIES` or no. It reads only the prompt's own typed text. A question, a hedge, a negation, or quoted agent text answers no. Text that names two models as the choice answers no, and the code holds nothing for a sentence that names two models with no negation, even when a judge names one (`_names_two_models`; owner, 00:18 CST Nov 26, via Sim Manager, decision agent-model-cap). A judge error ends a held model (fails closed). Context never flips a no and never widens a hold. Latency, as `opus_ask` before the rename: 2.1 to 2.2 s per call, 3 runs, 2026-11-04.
- Roles the words name win: each `MODEL_ROLES` role the words name is held for it (`_ask_scope`). Two or more named roles hold all of them (coordinator, 2026-11-04 08:14 CST, under Cockpit item 226 b; this overturns the 2026-11-03 review-round refusal of two roles), but only when a plain list joins them: commas, `and`, `or`, `&`, `plus` (`PLAIN_LIST`). Any other words between two roles give no hold. `claude` is the addressee here, never a role. `NEGATIONS` holds the negation and exclusion words. A role with one of them within three words before or after it, two lengths, a decimal length or a compound length give no hold. `builders, no problem` gives no hold either: the rule fails closed. A length in the words (`30m`, `1 hour`) sets the hold's length. With none, the hold is for one flow: it ends at the owner's next typed prompt after the one that named it (owner, 23:10 CST Dec 5, 2026, waiting-page item 1000 a, "1000 a"; ruling `own-1000-a-held-model-ends-with-flow`) (`_typed_prompt_since`). A task-notification, a side-session or CI event, a peer message and an agent's own record are no typed prompt. It also ends at the next report (owner, 14:18 CST Dec 11, 2026, waiting-page item 1078 a; ruling `own-1078-a-held-model-ends-at-report-amended`, which amends the Dec 5 ruling), so a task notice after a report spawns nothing on the held model. Orchestrator's call, not an owner grant, and a departure from the Dec 5 words "not by a time window": `2h` (`DEFAULT_ASK_LENGTH`) stays only as a backstop that ends a hold sooner, never later. A prompt typed in the middle of the flow ends it, which fails closed: the owner names the model again to hold it. One reader tells whether a hold is live (`_hold_live`); `model_override` and `_take_opus` both call it.
- When the words name no role and the yes is for Opus or Fable, a second judge, `call_judge.opus_scope`, reads the newest 10 earlier owner prompts in the transcript tail. Only prompts before the ask count (owner, 2026-11-04 08:03 CST, Cockpit item 226 b: scope from context, fall back to every role; coordinator 08:14 CST: before the ask only). In a cloud session the first owner turn is the seed brief, and the read skips it (`_seed_record`, the seed check's one home). Each passes the seed check's owner-turn test (`isMeta`, `promptSource` `system`, non-human origin, command and fired-task records are out). Pasted and notice blocks are cut first, then each prompt is cut to 2000 characters. The judge returns the model's role strings as given. `override._scoped_roles` is the one filter: it ignores case and keeps only roles in ASK_ROLES (`ASK_ROLES`, so `claude` never counts). None, an unknown role, or any error: every role. With no earlier owner prompt, no scope call runs, and the hold covers every role. Whether it also reads prompts after the ask is an open owner question on the Cockpit.
- A plain-ask hold writes the same pass file. Its `role` is null for every role, one role, or a list of two or more roles. When a scope read runs, the every-role file (null) is written first. A valid answer narrows it, so a kill at the prompt hook's 30s timeout leaves the every-role file with no `opus-grant` line and no owner-visible line. That was accepted as rare and harmless. An interrupt or exit during the read logs the every-role line. One `opus-grant` line in `guard.log` logs the final scope and carries the owner's words.
- Cost: at most one model call per owner prompt with the word `opus` that takes the plain path. One scope call runs only for a judged-yes ask that names no role and has earlier owner prompts (unmeasured). None for any other prompt.

Orchestrator's call, not an owner grant: the required unit, the role list, and the `general-purpose` default.

## The step grant

- A grant on the lane's roadmap step lifts the spawn refusal of the model its words name, Opus or Fable, and nothing else (decision `agent-model-cap`; owner, 2026-11-25 19:26 CST, relayed by Sim Manager). Triage writes it. `role` is null for every role, or one role from `OPUS_ROLES`.
- `take()` reads the held model first, then the step grant, then the override. So a step-grant lift spends no one-act override, as a held model already does.
- The load brake runs before the Opus spawn refusal, so no lift of it skips a load-brake deny.
- The lane id is `session_<x>` when `CLAUDE_CODE_REMOTE_SESSION_ID` is `cse_<x>`, else the session id. Exactly one step must name the lane, and its status must not be `done`.
- A record that cannot be read, a grant of the wrong shape, an unknown role or a git error is no lift.
- `guard.log` gets one line per lift (`step-grant`, with the step) and per unreadable record (`step-grant-unread`).

## Outside every override

Vetoed rules stay never lifted. The veto is `never_lifted` in `hooks/guard.py`. No grant of any kind, blanket or for one rule, lifts these.

- Owner, 2026-10-18 15:34 CDT: a write to a frozen path, and a command that sets a git location variable (`git-env-set-refused`, a git-env-set command is refused).
- Owner, 2026-10-18 16:00 CDT, `Never pass them`: a kill of pid 0, 1 or -1 (`a-kill-by-pid-needs-an-owned-pid`, a kill by pid needs an owned pid).
- Owner, 2026-10-18 16:25 CDT: the role and model guards (the settings-write ask of `agent-model-cap`, the no-model refusal of `agent-role-model` (its above-row refusal is liftable, owner, 2026-11-01 17:25 CST, item 127, pick a), `roles-third-round-steps-up`, `builder-test-edit` and the other role guards). `agent-model-floor` is not an override matter: the owner's model name lifts it (owner, 2026-11-18 19:03 CST, "if i say haiku it should work, there shouldnt be any guards on a FLOOR"; decision `agent-model-cap`, the owner's model name). The owner's model word (decision `agent-model-cap`): a held haiku lifts the floor (`owner_names_model`), and a held model is the role row's ceiling (`role_hold_verdict`). `take()` lifts neither. A held model lifts the spawn refusal of its own model only (`_take_opus`, given the spawn's model).
- Owner, 2026-10-18 18:37 CDT, `Never lift it`: `worktree-home`, the guard that keeps an agent inside its own worktree (`an-agent-outside-its-home-tree-must-stop`, an agent outside its home tree must stop).
- Orchestrator's call, because no override check can reach them: the missing-module refusal in `hooks/guard.py`, the `bin/rm` shim and the `bin/merge` shim. The shims run inside the command, after the guard, and the failed guard cannot check the acts above. Each of these refusals says that no override lifts it.
- Step c85: the Agent spawn judge and the AskUserQuestion reviewer (`hooks/call_judge.py`) and the prose judge (`hooks/prose_judge.py`) refuse through `refuse()`, so an override lifts them. The `pkill` and `killall` deny entries left `settings.json`, because `hooks/guard_kill.py` refuses both through `refuse()`. An Explore spawn on a model that is neither Sonnet nor Opus is the Explore row of `agent-model-cap`, a model guard, so no override lifts it.

The in service state turns a rule or hook off only for a name the in-service veto allows. The veto is the `SERVICE_NEVER` constant in the override hook; decision `in-service` says what it covers.

Why: the owner needs a way to force through a refusal that stops real work. Two examples are the removal of an unrecognized worktree and the stop of a runaway process.

Kind: build
Plan: docs/decisions/owner-override.md#the-ruling (all)
