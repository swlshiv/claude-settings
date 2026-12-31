# Agent model cap

## The ruling

Each agent role runs the model and effort of its row in the table below. Sonnet is the ceiling. A model the owner names is the ceiling for the roles he names (`The owner's model word`, below).
Opus runs only for Plan and the designer (owner, 2026-10-26, waiting-page item 15, "b"; decision `design-agents`; the design reviewer moved to Sonnet high at his items 756 and 776 a, Nov 13, 2026, and at 15:49 CST Dec 12, 2026 he called "The design reviewer runs Opus" stale, coordinator-relayed), and the owner watches that cost. The refuter runs Opus too (owner, 2026-11-06 12:43 CST, waiting-page item 279, pick d; decision `plan-refuter`). An Explore may run Sonnet when its brief's first non-blank line carries the `Audit:` marker
(owner, 2026-11-01 18:38 CST, waiting-page item 137, pick a; narrowed from Sonnet or Opus, owner typed 22:29 CST Dec 13, 2026: "just keep it to sonnet, i can always raise it just by asking anyways rihgt"). An Explore on Opus is refused with or without the marker; his words or an override lift that refusal, and his words can hold Opus for Explore alone (`MODEL_ROLES`).
The question reviewer agent hook keeps its class-level grant of 2026-10-21 (see its row). Any other spawn above its role's model, or any Fable spawn, is refused. A reviewer's round 3 runs Sonnet at high effort. owner, 2026-12-24 18:28 CST: sessions never ask for an Opus third review, and the typed override still lifts the refusal. A refused spawn runs only when the owner's typed override or grant names it
(owner, 2026-11-01 17:25 CST, item 127, pick a: the same for Sonnet and Opus). A lane, an arbiter, a consultant, a coordinator or a triage is a session, not an agent: it runs the model of its row below. A review round runs the model of its round row (see the round rows). Haiku runs only in Explore
and record-writer. The guard enforces the ceiling and the role rows. An Agent
or Task spawn that sets model opus is refused, unless Plan, designer or refuter covers it.
The general override lifts any refusal of a spawn above its role's row. A spawn refusal on Opus or Fable is also lifted by a held model that his own typed words name for that spawn's model (`The owner's model word`, below; the override decision `owner-override`, The held model), or by a step grant that names it. The plain-words route began as the plain Opus ask (owner, 2026-11-03 19:47 CST, chat).
`CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is dropped and stays dropped.

Fable needs the owner's grant, as Opus does (owner, 2026-11-25 16:17 CST, to the question whether Fable should need his grant like Opus: "absolutely lol"). He said Fable had been treated as banned or never in use, and that he now uses it. Owner ruling, 2026-11-25 18:55 CST: "why are opus an fable not just getting the same treatment". So Fable takes the same route as Opus (`The owner's model word`, below). A Fable spawn with no grant is refused (`opus_without_grant`).

The default: `env.CLAUDE_CODE_SUBAGENT_MODEL` is `sonnet` in `settings.json`,
`env.CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` equals it, and `env.CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` is 1.
The ask on a settings write and the expiry of a grant are in `opus-grant-expires` (an Opus grant expires).

**The model per role.** Reason: Haiku is cheap enough for read-only work and
record-writing, and the owner will measure cost and quality. Writing prose and records is not building.
A row names a model by its family alias (`haiku`, `sonnet`, `opus`), so it runs the newest model of that family; no row names a version. Ruling: owner, 2026-12-21 16:55 CST, typed: `i thought it just says "sonnet" or "opus" with the intent of being the highest possible modle at all times?`, with "wait fix this".

| Point | Model | Effort | What its answer does | Record that set it, with its date |
|---|---|---|---|---|
| `CLAUDE_CODE_SUBAGENT_MODEL` | sonnet | n/a |
| Explore | haiku | xhigh |
| claude-code-guide | sonnet | low |
| Explore that audits or judges meaning, not a plain search | sonnet, when its brief's first non-blank line carries the `Audit:` marker (owner, 2026-11-01 18:38 CST, item 137, pick a; Sonnet only, typed 22:29 CST Dec 13, 2026); set per spawn, which overrides the frontmatter `haiku` | high |
| test-author | sonnet | low |
| reviewer | sonnet | medium |
| reviewer, per round (the round rows below) | the round rows: sonnet at medium on round 1 of every change, a guard or check change included, sonnet from round 2, on a fix verifier and on round 3; set per spawn | the round rows |
| record-writer (`agents/record-writer.md`) | haiku | high |
| builder | sonnet | medium |
| builder, try 3 after a FAIL at review round 2 | the round rows: sonnet, high effort (owner item 893) | the round rows |
| Plan (`agents/plan.md`) | opus | medium |
| designer (`agents/designer.md`) | opus, the owner's standing grant of 2026-10-26 | high |
| design-reviewer (`agents/design-reviewer.md`) | sonnet, the owner's items 756 and 776 a (Nov 13, 2026: "for design reviewer move it to sonnet high"); at 15:49 CST Dec 12, 2026 he called the line "The design reviewer runs Opus" stale (coordinator-relayed) | high |
| refuter (`agents/refuter.md`) | opus, the owner's ruling of 2026-11-06 12:43 CST, waiting-page item 279, pick d (decision `plan-refuter`) | high |
| general-purpose, `claude` | sonnet, pinned in its agent file | model default |
| measurement probe (a short `claude -p` run under the standing grant in `.claude/CLAUDE.md`) | haiku, set in the call | none set: the call passes no effort |
| main session | unset, account default | model default |
| `fallbackModel` | sonnet | n/a |
| fast mode | opt-in per session | n/a |
| `haiku`, `opus`, `sonnet`, `fable` aliases; `availableModels`; the `/model` picker | not pinned; no `availableModels`; built-in list | n/a |
| skills | no `model:` pin | none |
| skill `ci-hygiene` | no model pin; runs on the caller's model | none |
| skill `compliance-check` | no model pin; runs on the caller's model | none |
| skill `design-review` | no model pin; runs on the caller's model | none |
| skill `design-explore` | no model pin; runs on the caller's model | none |
| skill `fresh-prose` | no model pin; runs on the caller's model | none |
| skill `impeccable` | no model pin; runs on the caller's model | none |
| skill `plain-english-map` | no model pin; runs on the caller's model | none |
| skill `project-ops` | no model pin; runs on the caller's model | none |
| skill `ios-apps` | no model pin; runs on the caller's model | none |
| skill `roadmap` | no model pin; runs on the caller's model | none |
| skill `waiting-page` | no model pin; runs on the caller's model | none |
| cloud routines | sonnet | default |
| Claude GitHub Action, if added | haiku | xhigh |
| teammates, Workflow `agent()` | the role table, by `agentType` | the role table |
| coordinator, standing session (decision `session-tiers`; overrides the separate-sessions row below) | sonnet, the owner's role-layout ruling of 2026-11-13 13:51 CST (`own-747-role-layout`, page item 747) | high, the same ruling |
| triage, standing session (decision `session-tiers`; overrides the separate-sessions row below) | sonnet, the owner's role-layout ruling of 2026-11-13 13:51 CST (`own-747-role-layout`, page item 747) | high, the same ruling |
| consultant, owner-started session (decision `session-tiers`; overrides the separate-sessions row below) | opus, the owner's role-layout ruling of 2026-11-13 13:51 CST (`own-747-role-layout`, page item 747) | medium, the same ruling |
| separate sessions (`start_session`, `create_session`) | main model unless the owner names one. A `start_session` with no `model` runs the caller's model or the user's cheaper agent model; the first-prompt check blocks a started session above Sonnet unless a model was named (decision `start-checks-after-call`) | default |
| lane (decision `session-tiers`) | sonnet (temporary), the owner's ruling of 2026-11-08 12:21 CST, waiting-page item 439 (lane-model-sonnet), pick none; debt `lane-model-recheck` rechecks it | medium, the owner's ruling of 2026-12-21 20:00 CST; set by the start's effort field, below |
| arbiter session (decision `session-tiers`) | opus, the owner's role-layout ruling of 2026-11-13 13:51 CST (`own-747-role-layout`, page item 747) | medium, the same ruling |
| child clean-up session: a cloud session that the CI speed lane (cloud) starts to clean up a child repo (q_max, ios-adblock, degen, banchi, mailaudit, home); overrides the lane row above, ends with that job, and covers no other session | opus, the owner's grant of 2026-12-25 03:03 CST, typed in that lane's chat: "you're granted for the sessions you spawn to be Opus 5.6 Medium with Ultracode on for each of the child ones that you end up spawning (if ure able to do so)", and 03:04 CST: "(for the purposes of this job/request of cleaning up the kids)" | medium, the same grant, with Ultracode on where the start can set it |
| safety-classifier fallback | on, the default | n/a |
| Agent spawn judge (`hooks/call_judge.py`, PreToolUse on Agent and Workflow, so an override can lift it; one call for a brief or script that may set a privacy limit, decision `public-paths-no-scrub`; else one call only for an Explore spawn whose model is haiku, or none on a brief with no `Audit:` first-line marker, or a brief that names the page (788 of 4,810 real Agent calls since Dec 6, 2026, 16%, measured by the round-3 reviewer of PR 4752 on Dec 13, 2026; with the Explore spawns, 906, 19%, reach the model), none for any other spawn: owner, 23:58 CST Dec 12, 2026, from 7.3 days of the log: 4,713 calls, 64 refusals, about 57 of them this Explore rule, about 2 catches of brief contents in 3,104 builder, reviewer and test-author spawns, and about 138 calls in those 7.3 days, about 132 a week, that still run) | sonnet, through `decision_watch.invoke_model` | model default: the call passes no effort | refuses the spawn on a no; an override lifts it, and on an Explore spawn whose model is neither sonnet nor opus only one the owner typed does, never a grant of another rule (decision `owner-override`); the reply-only page check runs on this row too (`SPAWN_ROW` in `hooks/call_judge.py`), for a store write by `skills/waiting-page/store_write.py` as well, and refuses a page reply write that is out of proportion | `haiku-prompt-hooks`, owner ruling 2026-10-07; owner, 2026-12-12 23:58 CST, which limited the calls; `page-reply-in-proportion`, owner, 2026-12-11 21:31 CST (the reply check) |
| prose judge (`hooks/prose_judge.py`, PreToolUse on Edit and Write; a model call only for a path with a `decisions` folder segment) | haiku, through `decision_watch.invoke_model` | xhigh | refuses an edit under a `decisions` path on a no; an override lifts it; a model error lets the edit through | `haiku-prompt-hooks`, owner ruling 2026-10-07 |
| lost-ask judge (`hooks/guard_handoff.py`, rule `handoff-lost-ask`, inside the guard; one call for a session-handoff write that removes a line, or a Bash `rm`, `unlink` or `mv` of a handoff, none otherwise: owner, 19:45 CST Dec 13, 2026) | haiku, through `decision_watch.invoke_model` | xhigh | refuses the write, move or delete when a removed line reads as lost; an override lifts it; a failed or timed-out call lets it through | `precompact-handoff`, rule 5; owner ruling 2026-12-13 19:45 CST |
| reply judge (`hooks/reply_judge.py`, Stop) | haiku, through `decision_watch.invoke_model` | xhigh | never refuses; each no, on an older or a newer rule, writes one guard.log line and prints the finding in a note at the next prompt; a keep-going finding can wake the session | `reply-judge-never-refuses`, owner ruling 2026-10-13 11:33 CDT (never refuses); owner ruling 2026-11-25 12:11 CST (every reply is judged); the owner's plan pasted 2026-12-13 00:22 CST, rulings 1 and 3 (a finding becomes a note; the newer rules' log-only trial is over) |
| report guard past-ruling check (`lint/report_guard.py`, Stop) | sonnet, through `decision_watch.invoke_model` | model default: the call passes no effort | refuses the turn's end on a no; no override lifts it | `question-form`, item 8; owner rulings 2026-11-01 18:48 CST and 18:55 CST |
| feedback guard (`hooks/feedback_guard.py`, Stop; one call per Stop that has a new inbox item and an older item to compare with) | haiku, through `decision_watch.invoke_model` | model default: the call passes no effort | a repeat mark on the item and one systemMessage line; never refuses the turn | the feedback log, its Repeats bullet; ruling 2026-11-01 17:57 CST (a model's meaning match, no glossary) |
| question reviewer (the same script, on AskUserQuestion and on an ArtifactData write of a waiting-page item, and `skills/waiting-page/store_write.py` calls its review on a store write of a question, with any reply to an item or an ask in the same write; a write of replies alone runs on the agent spawn judge row (owner, 16:56 CST Dec 24, 2026: "yes", to the ask whether the new page may run the same Opus check on replies to his cards); a bare `item N` or `feature N` pointer, and a chat box with no recommended option, are refused by code with no call: owner, 23:58 CST Dec 12, 2026) | opus, through `decision_watch.invoke_model`, by the owner's standing grant of 2026-10-21, given at class level for this hook (decision `question-reviewer-agent-hook`) | model default: the call passes no effort | refuses the question box or the waiting-page item write on a no; an override lifts it | `question-reviewer-agent-hook`, owner rulings 2026-10-22 10:18 CDT |
| SendMessage wording judge (`hooks/sendmessage_state.py`, PreToolUse; one call on every send except a reply to a peer, a send to a standing session, a send to an agent's id and a message whose first line starts `Act:`; it leaves a message and never refuses: owner, 23:58 CST Dec 12, 2026, from 7.3 days of the log: 50 refusals, 4 real, 5 false alarms on `Act:` lane instructions) | sonnet, through `decision_watch.invoke_model` | model default: the call passes no effort | never refuses the send; on a no it prints one message the session reads, and the send goes through | `haiku-prompt-hooks`, owner, 2026-12-12 23:58 CST (its line on this judge: never refuses, as the reply judge does) |
| merge prose judge (`merge/merge_prose_judge.py`, `prose_judge_calls`: one call per prompt of a merged PR's claim lines, after the lock is released) | haiku, through `decision_watch.invoke_model` | xhigh | after the merge lands, prints report lines for each stale, unbacked or unknown line; refuses no merge | `claims-carry-backing`, Model judge at merge section; no ruling date sets it. Its dates are the consultant's pick of 2026-11-24 04:00 CST (packing, not an owner ruling) and a lane pick of 2026-11-07 02:46 CST (a scoring rule, process-only) |
| merge where-else judge (`merge/merge_prose_judge.py`, `where_else_run`: one call per job of the plan, after the lock is released) | haiku, through `decision_watch.invoke_model` | xhigh | prints one candidate line per place the model names, in the merge report; refuses no merge | `where-else-judge-prints-places`; no ruling date in the record |
| prove route judge (`lint/prove_route_judge.py`, one call per file) | haiku, through `decision_watch.invoke_model` | xhigh | prints one score line when a person runs it; judges no edit, refuses nothing, writes no file | `claims-carry-backing`, Scored section, measured 2026-11-07 |
| judge fallback (`hooks/guard_agent_spawn.py`, `JUDGE_FALLBACK_MODEL` and `JUDGE_FALLBACK_EFFORT`, read only when neither the pointer's record nor the record beside the code can be read) | haiku, set in code, never above a row's model | xhigh | sets no verdict of its own: the judge it stands in for sets it; prints one stderr line that says `fallback` the first time it runs | `agent-model-cap`, the one-spot paragraph below, owner, 2026-12-12 14:43 CST |
| hook cap test (`bin/hook-cap-test`, one `claude -p` run per test) | haiku, set in the call, as `--model` | none set: the run passes no effort flag |
| plain-diff mod note (`mods/plain-diff/hooks/register.mjs`, `$.model.complete`, one call per file with no note) | haiku, set in the call | none set: the call passes no effort field |
| decision watch (`hooks/decision_watch.py`) | haiku | xhigh | the judge's answer on a change to a protected file: FLAG prints one systemMessage line, ALLOW prints nothing, and a model error prints UNKNOWN; nothing here refuses the turn. | `stop-guardrail-is-command-hook` |
| every other hook and guard | no model; plain code | n/a |
| local_time (`hooks/call_judge.py`, the plain asks `_ask_verdict` and `opus_scope`, which `hooks/local_time.py` reaches on a plain owner prompt only; a model call only for a plain owner prompt that names a model of `MODEL_FAMILIES` and passes its gates, plus one scope read after a yes for Opus or Fable that names no role and has an earlier prompt; one call for a prompt with the whole word `override`; a judge error ends a held model; a first-word `override` with a reason still grants a one-act override and no model) | haiku, through `decision_watch.invoke_model` | low | a yes grants a one-act override, a timed override (`hooks/override.py`:1133), or a held model; a judge error on a model ask ends a held model; a judge error on a plain ask grants nothing (`hooks/override.py`:1125); a failed scope read keeps the every-role hold (`hooks/override.py`:959); refuses no prompt | `owner-override`, owner ask 2026-11-07 12:44 CST; `agent-model-cap`, owner's model word, 22:35 CST Nov 24 (the record gives no year) |

**The judge rows: one spot** (owner, 14:43 CST Dec 12, 2026, on the model table: "All should be in one spot only"). The table above holds the model and effort of every judge and model call, and no code types a second copy. owner, 2026-12-12 23:33 CST: the table also says what each judge's answer does and which record set it. A row's key is its first cell before the `(`, lowercase (`prose judge`). Each Python call of `decision_watch.invoke_model` passes `row='<its key>'` and passes no model or effort; the call reads both from its row when it runs (`judge_model_effort` in `hooks/guard_agent_spawn.py`, beside `role_model_table`, on the same record text). A call with no row takes the `decision watch` row. A copy that cannot read the table (a mod's `$.model.complete`, a `--model` argument, `settings.json` env) is compared with the row that names its file in backticks in the first cell. `lint/check_agent_models.py` fails a call with no row, a row the table lacks, a typed model or effort, a copy that differs from its row, and a row whose file is gone, each as file:line; a row or model that is no literal makes it exit 2. A call reads the record of the pointer checkout. When that has no record or no such row, it reads the record of the clone that holds the file (`hooks/` and `docs/decisions/` sit in one clone, also when `~/.claude/hooks` holds symlinks). It reads one file per source, and none on a path that makes no call. Only when both fail does it run on `JUDGE_FALLBACK_MODEL` (haiku, at `JUDGE_FALLBACK_EFFORT`, xhigh) and say `fallback` once on stderr; Haiku is the lowest model of the table, so the fallback is never above a row's model. **Named exceptions** (owner, 15:39 CST Dec 12, 2026: "I understand sometimes a pointer doesn't work, but those need to be named exceptions with a test/check that keeps them tightly in line"). A model or effort that code must hold because no pointer can work there is one entry of `NO_POINTER_EXCEPTIONS` in `lint/check_agent_models.py`: its file, its name, why no pointer works, and the row it is kept equal to. The `judge fallback` row holds the fallback's model and effort. A family word that code only compares or ranks (it selects no model for a role or judge) is an entry scoped to the constant or function that holds it, written `scope:word`; the same word in any other scope of the file is red. A typed `--model haiku` or `model: opus` in a shell, YAML, PowerShell or TOML file is a model name too. So is a live sentence whose subject is a role, a judge or a session and that says which model it runs. A bare word given by a plain assignment to a name with no model hint (`POEM = "haiku"`) is not a model name. The check fails an entry whose file, name, scope or row is gone, and a value that differs from its row, each as file:line. **The line reader** (owner, typed 14:28 CST Dec 21, 2026, spawn-model-pick lane chat: "approved" to "Build both now"). `python3 lint/check_agent_models.py --base REF` runs on a pull request only, in the checks job (step "Model row restated check", no scope flag). It reads each line the range REF..HEAD adds or edits (a moved line is no added line) and is red when the line holds a model word (`haiku`, `sonnet`, `opus`, `fable` or a `claude-<family>-` id) within 3 words of a role or round word (a role of the table or of `agents/`, `round`, `round N`, `tier`, `fix verifier`), in either order, or when one table row holds both. Exit 1 names each red line as `path:line: restated model row`; exit 2 is an unreadable base or file, and CI reads exit 2 as red. A line passes with `model-row-ok: <reason>` and a non-empty reason, in any file kind. Four paths and shapes pass with no marker. First, the files that are the table or read it themselves: this record, `agents/`, `skills/`, `settings.json`, test files, lane records and generated pages. Second, a line that starts with `Refuter:` in a plan (the refuter's own line). Third, a model word inside a quote that has a date, time or ruling cite before it. Fourth, a line that a prose or held entry of `NO_POINTER_EXCEPTIONS` covers. Two departures from reading every line, named: files of the notes and debts layout kinds are not read (0 of 18 hits there were a live row; they hold incident history), and a markdown line under a history heading (`history`, `incident`, `measure`, `quote`, `observed`, `trial`, `evidence`) passes. A plan is read in full: a snapshot that restates a row as history takes the marker. Measured over the lines added by the last 300 merges to main (origin/main a74c61b8cf7d, each merge against its first parent): 26 hits in 10 red merges, 0 unknown. By file kind: 13 in `hooks/*.py` comments, 11 in `docs/decisions`, 2 in `docs/plans`, 0 elsewhere. A hand read of all 26 found 8 real restatements of a row (3 hooks, 3 decisions, 2 plans) and 18 false (69%); 3 of the hits depend on the broad subject nouns `call` and `agent` that the prose reader also takes as roles, and most of the false ones describe a refusal rule or a spawn's model value, not a row. Over every line of origin/main as one range (the first commit as base) it names 292 lines: 129 in `docs/plans`, 62 in `docs/decisions`, 56 in `hooks`, 32 in `lint`, 5 in `merge`, 4 in other `docs`, 3 at the root, 1 in `mods`; those are old lines, no debt, since the check reads only added ones. Cost: at most six git processes (three each in `added_lines` and `unseen_files`) and at most one read of each changed file, no process that outlives the run, no file written, once per pull request run.

**The fill** (owner, 12:00 CST Dec 17, 2026, page item 1180 a: "The spawn hook picks the model from the role and the review round"; ruling own-spawn-guard-fills-effort, 00:11 CST Dec 14, 2026). The spawn hook (`spawn_fill` in `hooks/guard_agent_spawn.py`) sets the `model` and the `effort` that an `Agent` or `Task` call does not name. A session names neither. It names a model only to use an owner grant: an override, a held model or a step grant. The row, in order (`spawn_row`): the marked round row (a reviewer's `Fix check`, else the highest `Round N of 3`), the audit Explore row for an Explore on an `Audit:` brief, then the role row. The model is the first word of the Model cell; the effort is the first word of the Effort cell when it is a level. The fill runs before the checks, so they judge the filled call. The filled input goes out as `updatedInput`, with no `permissionDecision`. This happens when the call is allowed or an override lifts the refusal. A refusal or an ask carries no `updatedInput`. Nothing is filled for a spawn with no `subagent_type`, a role with no row, an unreadable record, or a model the floor or the Opus ceiling would refuse under the call's own spelling of the role. The hook does not fill a held model: under a hold below the row, the refusal says which model to name. Cost per `Agent` or `Task` spawn: a few reads of this record, no process, no file. Exception: a Workflow `agent()` call is not filled, since its input is a script; it names its model, and its no-model refusal stands.

**The round rows.** The one home of the model and effort of each review round and of the builder's third try. The guard (`role_round_table` in `hooks/guard_agent_spawn.py`, beside `role_model_table`) and the merge tool (`--round`, `--fix-check`) read these rows, so a changed row changes their verdicts with no code edit. A `Round` cell is a round number or `fix verifier`. Every round 1 brief takes the one round 1 row. A reviewer brief for round 2 or 3 opens its first line with `Round N of 3`; a fix verifier's first non-blank line starts with `Fix check`. A round with no row, or a row naming a model the guard cannot rank, falls back to `ROLE_ROUND_FALLBACK` in `hooks/guard_agent_spawn.py`. That table gives sonnet for a reviewer's round 2, round 3 and `fix verifier`, and gives no row to the builder's round 3, whose role row (sonnet) applies. It has no row for a reviewer's round 1, whose brief takes the round 1 row above. There is no round 4 row. The merge tool reads each round's row (`review_round_model`). `lint/check_agent_models.py` fails a row whose model the guard cannot rank.

| Role | Round | Model | Effort |
|---|---|---|---|
| reviewer | 1 | sonnet | medium |
| reviewer | 2 | sonnet | medium |
| reviewer | 3 | sonnet | high |
| reviewer | fix verifier | sonnet | xhigh |
| builder | 3 | sonnet | high |

The review rows. A second table gives the one review policy, the same for every change. The merge tool's `review_state` and `--review-record` read it through `review_policy_table` in `hooks/guard_review_policy.py`, beside the round reader, so a changed row changes their verdicts with no code edit. `Rounds owed after a pass` is the round a PASS must reach to end the review (0: a change with no round recorded is done). `Last round` is the final round, 1 to 3 (rule `roles-review-cap-three`). A `yes` in the `Net value owed after a failed last round` cell keeps the review open after a failed final round until the net value is zero or positive (negative reads open and does not land; record `hold-unsafe-after-round-3`). A row that is missing or malformed falls back to `REVIEW_POLICY_FALLBACK` in `hooks/guard_review_policy.py`, which equals the row below. `lint/check_agent_models.py` fails a malformed row and a record with no review row (a missing table or a renamed header). Owner item 741 (2026-11-13 13:29 CST): every change is done at the first round or fix verifier that passes. Round 3 follows only a failed round 2 (rule `roles-review-cap-three`). After a failed final round, every change owes its net value (owner, 2026-12-06 21:08 CST). The docs-only exemption, which owes no round, lives in the merge tool (`--kind docs-only`), not in this table. It is its own ruling (owner, 2026-12-11 13:27 CST, page item 1065, ruling `own-1065-a-docs-only-own-ruling`; decision `docs-only-prs-skip-review`).

| Rounds owed after a pass | Last round | Net value owed after a failed last round |
|---|---|---|
| 1 | 3 | yes |

Reasons and rulings. Round 1 reviewers run Sonnet at medium on every change, guard or check changes included (owner, typed 22:18 CST Dec 13, 2026: "reviewer sonnet medium 500k"). The reviewer file pins Sonnet at medium. A fix verifier runs Sonnet on every PR (owner item 444 a, 2026-11-08 15:04 CST); the merge tool refuses a record that names another model. Round 2 on opus: the step-up refuses it, and only an override the owner typed lifts that (decision `owner-override`, "Only a typed override"). Round 3 on opus: the Opus ceiling refuses it, and the typed override lifts that refusal (see The ruling, above). Round 1 takes the frontmatter's medium; each later reviewer row's effort is set per spawn. Round 2 is medium and round 3 is high (owner, typed 22:39 CST Dec 13, 2026: "sonnet reviewer round 3 high / sonnet reviewer round 2 medium"). The fix verifier stays on Sonnet at xhigh (owner, typed 22:42 CST the same day: "then just keep it to sonnet, xhigh please / 500k"). There is no round 4 (ruling `own-no-fourth-review-round`, owner, 2026-12-22 23:31 CST): a reviewer spawn whose brief names a round above 3 is refused (`step_up_reason` in `hooks/guard_agent_spawn.py`). The builder's third try runs Sonnet at high effort (owner item 893; rulings `own-758-b-third-try-builder-row`, owner pick "758 b" at 14:24 CST Nov 13, and `own-round3-builder-sonnet`, owner pick "B" at 00:04 CST Nov 16). Its row is its role row, so the guard holds no step-up for it and no fallback row. A builder on Opus, on any try, needs a held Opus that his words name for builders, a step grant that names Opus, or his `override`.

The Agent prompt judge refuses an audit Explore (a brief that asks it to audit, review, judge, rate or
compare meaning) when the call sets haiku, or sets no model and its brief has no `Audit:` first-line marker. A marked one with no model passes, and the spawn hook fills it. Explore stays a
Haiku role. So only the judge requires Sonnet for an audit Explore. The floor guard does not. An audit Explore on Sonnet also carries the `Audit:` first-line marker, or guard rule `agent-role-model` refuses it. Guard rule `agent-model-cap` refuses an audit Explore on Opus as it does any Explore on Opus, and his words or an override lift that; the judge passes it. A plain search passes on the Haiku default. The caller
spot-checks findings before it acts on an audit.

`lint/check_skill_model_rows.py` fails CI when a skill under `skills/` has no row, or a row names a
missing skill. A skill's model is the model of the session that calls it.

Reason the ceiling is a refusal and no ask (owner, 2026-11-01 17:25 CST, item 127, pick a): Claude Code emits no rank over models, and a permission prompt cannot time out, so an ask stalled a fan-out. A refusal names the owner's typed override, which lifts it. An agent's write of the cap into a settings file is denied, never asked (guard `cap_verdict`, payload `agent_id`); only an override the owner typed lifts that deny (decision `owner-override`, "Only a typed override"). The owner's own write still asks, except in auto mode, where it is refused (decision `auto-mode-owner-acts`, "No prompt in auto mode"). The role row below refuses a rank above the row. It ranks the three aliases `haiku`, `sonnet` and `opus` by substring, as the floor does. It reads each row live from this record, so it holds no copy of the table.

**The floor.** Every role but the two Haiku roles has Sonnet as the floor. `HAIKU_ROLES` in
`hooks/guard_rule9.py` is the one list. Guard rule `agent-model-floor` refuses an `Agent`, `Task`, `Workflow`
`agent()` or `create_session` call whose `model` holds "haiku" (`FLOOR_WORD`, read by `below_the_floor`), unless the role is a Haiku role or the owner named the model.

**The owner's model name** (owner, 2026-11-18 19:03 CST: "if i say haiku it should work, there shouldnt be any guards on a FLOOR"; consultant pick, same time). A spawn or lane start the floor would refuse passes when the owner's last typed turn names Haiku, or a live hold names Haiku (`owner_names_model` in `hooks/guard_lane_start.py`, which calls `owner_names_family`, the one family-general reader of the owner's model word; the hold is in `The owner's model word`, below). The turn is the one `override.latest_owner_text` reads, with pasted and machine blocks stripped. A mention is any word that holds "haiku", so `claude-haiku-4-5` and `haiku-4.5` count. A mention is negated only in two ways. The first is a word of `MODEL_NEGATIONS` (not, no, never, stop, skip, without, except, a word ending n't, and the like) in its own span: between the mention and the clause start or the nearest "and" or "but" (`MODEL_SPAN_BREAKS`). The second is the pair "instead of" or "rather than" just before the mention. Known trade: "Never use opus and haiku" names Haiku, because "and" ends the span. Trade F11 (owner-word trade): a question also lifts the floor, and so does a phrase that negates with a word outside `MODEL_NEGATIONS`. "avoid haiku" lifts it, because "avoid" is not in that list. So does "why did the haiku spawn get refused?" The harm is low: the owner typed the word. The Opus-grant `NEGATIONS` are not read. So "Instead use haiku", "Not sonnet but haiku", "Do not overthink it: use haiku" and "Skip the checks and run it on haiku" name the model, and "do not use haiku" and "use haiku. No, not haiku" do not. This is a ruling about the floor only. The text match lifts no Opus ceiling and no other role guard, and it is no override (decision `owner-override`). Neither `hooks/start_check.py` nor `hooks/start_session_audit.py` flags a Haiku start: the first-prompt check acts only above Sonnet, and the audit has no Haiku reason (decision `start-checks-after-call`). A `start_session` call is not refused: no PreToolUse hook sees it (decision `start-session-not-pretooluse`).
`lint/check_agent_models.py` fails a Haiku `model:` in `agents/*.md` or `skills/*/SKILL.md` frontmatter,
unless the file is a Haiku role. It also fails an `agents/*.md` body that states the agent's own model in fixed text, or whose report header has a `<model>` slot and no `powered by the model named` line. The spawn's model reaches the agent through its system prompt, so a body names that line as the source. `agents/plan.md` pins Plan. An agent file's `effort:` must equal the first word of its role's Effort cell; a row whose cell names no level (such as `model default`) is not compared; a file with no `effort:` where the row names a level fails.

**The owner's model word.** A model he names in his own typed words holds for the session he typed it in and its agents, and for a session that receives a relay of his words (see Relays below). One rule covers Opus and Fable: a spawn above its role's model runs only on a held model that his words name for that spawn, on a step grant that names it, or on his `override`. There is no keyword form. `opus 2h` and `opus builders 2h` are plain words, and the judge reads the model, the length and the roles from them. Owner rulings: 13:27 CST Nov 23 (sticky per task), 22:35 CST Nov 24 (every model, Opus too), 10:02 CST Nov 25 (a turn-end line), 11:03 CST Nov 25 (a named model is a wish to follow), 14:12 CST Nov 25 ("I just dislike having "opus 2h" being a thing.. similar to how override is becoming more prose friednly, saying opus 2h just feels dumb?"), 18:55 CST Nov 25 ("why are opus an fable not just getting the same treatment"), and 19:26 CST Nov 25, relayed by Sim Manager: a step grant lifts the model its words name, Opus or Fable alike ("approved"). Built:
- A prompt that names a model of `MODEL_FAMILIES` (`hooks/shared_names.py`) goes once to a Haiku judge (`call_judge.model_ask`), after the plain-ask gates (`_owner_ask`) and reply quotes are cut (`override.grant_model_ask`, `_strip_quotes`). The judge answers the one model he chose, or no. A yes writes the session's pass file with `model`, `at` and `said`. Opus and Fable take this route alike. A first-word `override` grants no model.
- The hold covers the session he typed in (or that receives a relay of his words) and its agents, for the roles he names, else every role (`hold_covers_role`). Only a judged hold, a file that names its model, is a ceiling: its model is the ceiling for those roles and replaces their rows (`role_hold_verdict`). With no role named, the exempt rows stay (`hold_exempt`). A Workflow `agent()` call with no `model` is judged on `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` first.
- A held haiku lifts the floor for the roles it covers (`owner_names_model`, `hold_covers_role`). A lane start names no role, so a haiku hold that names roles lifts no lane start. A held model is the ceiling of the roles it covers: a spawn on it or below passes, even where its row would refuse it (`role_hold_verdict`). `take()` lifts neither the model floor refusal nor the role row refusal. Those refusals pass no spawn model, so `_take_opus` finds no match. The guard judges the hold itself. A held Opus lifts the Opus ceiling (`_take_opus`); a held Fable lifts a Fable spawn only; a held sonnet lifts none.
- It ends on `no <model>` or `<model> off` (`_grant_end_word`, no judge call), on a judge yes for another model (the file is replaced), or on a judge error (the file is deleted). A later model word ends the earlier one (owner, 2026-11-25 10:25 CST). A judge no keeps it, unless his latest typed turn negates the held model with no un-negated mention of it (`_turn_negates_hold`, `grant_model_ask`). With no length stated, the hold is for one flow: it ends at the owner's next typed prompt after the one that named it (owner, 23:10 CST Dec 5, 2026, waiting-page item 1000 a, "1000 a"; ruling `own-1000-a-held-model-ends-with-flow`); a notice or peer message is no typed prompt (`_typed_prompt_since`). It also ends at the next report (owner, 14:18 CST Dec 11, 2026, waiting-page item 1078 a; ruling `own-1078-a-held-model-ends-at-report-amended`, which amends the Dec 5 ruling): a reply with a `>` block counts as a report when it passes the shape test. It also counts when that test cannot load or run (`_report_since`). So a task notice after a report spawns nothing on the held model. Orchestrator's call, not an owner grant, and a departure from the Dec 5 words "not by a time window": `until` (2 h) stays as a backstop that may end it sooner, never later. With a length, it ends at that length; neither a report nor a typed prompt ends it (`_hold_live`, read by `model_override` and `_take_opus`).
- A yes for Opus or Fable that names no role reads his earlier typed prompts for the roles they name (`opus_scope`, `_context_prompts`): the newest 10, each cut to 2000 characters, all before the ask. The every-role file is written first, so a kill in that read leaves every role held. No role named, or any error, keeps every role.
- A refused spawn's reason tells the session to run the spawn on the role's model now, and to say in its report that his word did not hold (`MODEL_SPAWN_TAIL`). It does not ask him for the model. The offer names no model: he lifts the refusal by naming the model for this work in his own words, or by typing `override`.
- Lane picks, not his words, that he may reverse: (1) standing Opus roles get no Fable, so Plan, the designer and the refuter lift Opus only. (2) A hold scoped to roles other than general-purpose does not lift a lane start (`lane_opus_without_grant` reads a hold for general-purpose). (3) A question mark refuses no hold; the judge still answers no to a question.
- Two models in one sentence hold nothing (owner, 00:18 CST Nov 26, via Sim Manager, "probs this", on the option "Grant neither, as the PR head does"). A sentence that names two models of `MODEL_FAMILIES`, neither negated (`just use sonnet agents throughout or even opus`, `use sonnet, opus is too expensive`), writes no hold, and the agents run their role's model. The judge answers no for two models (`MODEL_ASK_PROMPT`), and the code holds nothing when a judge names one anyway (`_names_two_models`). An ask that negates one of the two (`use sonnet, not opus`) holds the model it does not negate. Another sentence's mention counts for nothing (`use sonnet. The opus run was fine.` holds sonnet).
- Which roles a sentence excludes is read by the judge in a later change; until then a sentence that names a role under a negation is read as on main.
- Not built: an automatic switch that rewrites a refused spawn onto the role's model. In a Workflow script the app runs every agent on the one model that `settings.json` sets, so a model named there is not followed.
- The turn-end check asks for one line when a judged hold is live, the reply is no report and the current turn spawned an agent. A spawn here is a call of `guard.SPAWN_TOOLS` or `guard.WORKFLOW_TOOL` by the session, since the last incoming message. An incoming message is a typed prompt, a machine notice or a peer message, but not a peer's ack of a send of the turn. The line is: `Model <m> is on for <why>; say "no <m>" to end it.` A turn that spawned nothing asks for none (owner-ruled flow, step `held-model-reminder-only-on-spawn-turns`; `model_line_problem`, `lint/report_guard.py`).
- Not his typed turn: a seed brief with a non-human `turnOrigin`, and a compaction summary (`_owner_text`). A prompt whose own record has a non-human `turnOrigin` writes no hold: `grant_model_ask` returns early on it (`_seed_turn`).
- The Haiku floor's plain text match stays (owner, 2026-11-18 19:03 CST; `owner_names_model`).

Cost, as the builder measured it: with no model named, no model call and no file read. With a named model: a tail read, a Haiku call, and a write or a delete. Per spawn: an open of the pass file (`held_model`); for a live judged hold, also a backward read of his last typed turn, to see whether it negates the model (`_turn_negates_hold`: one chunk of at most 1 MiB, one more per MiB of reply after it, the whole file when it holds no owner turn), and for a hold that ends at the report, the replies since it (`_report_since`). Per Stop: the same reads (`model_line_problem`).

Not built:
- A judge at each new owner message and each report, and the non-blocking fallback: a spawn after a hold ends is rewritten to its role's row, not paused. Owner approval 12:18 CST Nov 25.
- Relays are built (`grant_relayed` in `hooks/override.py`). A hold covers only the session he typed in. A relay is the one exception. Its quote must equal one whole record he typed in the sender's chat. The quote must also sit on an open roadmap step (decision `owner-override`). The session that receives that relay holds the model his words name (owner, ruling `own-relayed-override-checked-quote`, 21:35 CST Dec 16, 2026, and his 08:58 CST Dec 17 pick "Whole-record quote"; decision `owner-override`, section "The owner's words only"). The model judge still reads his words. A relayed hold is the same pass file as a typed one, so it lifts what that hold lifts: a relayed Haiku hold lifts the Haiku floor for the roles it covers (`owner_names_family`, `hold_covers_role`), as the owner's 10:41 CST Nov 25 ruling asks ("any word relayed from me anywhere counts as mine"; decision `session-tiers`). A relayed Opus hold is the ceiling of its roles like a typed one (a spawn on it or below passes where its row would refuse it, `role_hold_verdict`), and it leaves the Haiku floor refused.
- An `Agent` spawn with no model is not judged against a hold (`role_hold_verdict`).
- The Opus plain ask's seed check (`_seed_record`) runs only in a cloud session. A local started session's seed brief is not checked for it.

**The role row.** Guard rule `agent-role-model` reads this table at each `Agent` or `Task` spawn, from the pointer checkout (the one `~/.claude/CLAUDE.md` names; `role_model_table` in `hooks/guard_agent_spawn.py` is the one reader). A row names a role in its first cell and a model in the first word of its second cell. A first cell that holds more than role words (a qualifier such as `reviewer, rounds 2 and 3`, a skill, a hook) names no role, and the first row for a role wins.
- A spawn that names a model above its row is refused, with the remedy "drop the model field". An `Agent` or `Task` spawn that names a model below its row is refused too, with that remedy (owner, 12:00 CST Dec 17, 2026, item 1180 a); a Workflow `agent()` call is not. The row is the one the fill picks (The fill, above). A reviewer's refusal names the brief forms that lift a reviewer above its row (the `Round N of 3` marker, the fix verifier marker) only for a round whose row is above the reviewer's row. Every round row is Sonnet now, so none is, and the refusal names none. The general override lifts this refusal (owner, 2026-11-01 17:25 CST, item 127, pick a). Ranks run haiku, sonnet, opus, fable (`ROLE_MODEL_RANK`). A model with no rank counts as above every row below opus, so it is refused there; Fable ranks above opus, so its spawn needs the owner's grant (The ruling). The merge tool's `--review-record` refuses a reviewer round 2 or 3 (`--round N:..`) whose model is not its round row's. It refuses opus at round 3 (ruling own-r3-reviewer-sonnet-high, 14:05 CST Nov 13): the row resolves to sonnet. The record takes no override. A reviewer's round 1 is not refused for its model: it is read against the one round 1 row. A model below that row prints one stderr line, and the record still prints. Round 1 may name `unknown`, which the record prints as typed. The tool cannot see what a reviewer ran, so the lane copies the model from the reviewer's report. A role with no row passes. A role matches its row without case and without surrounding space.
- No refusal tells a session to name or set a model that the fill sets, except the floor refusal (`agent-model-floor`), whose text still names a model. Two more named exceptions keep their text: the Workflow `agent()` no-model refusal (`ROLE_WORKFLOW_NO_MODEL_REASON`; the call is not filled) and the owner's held-model refusal (`ROLE_HOLD_REASON`; the hold is not filled). A refusal also names the model where nothing can fill it: a spawn with no role row and no model (`ROLE_NO_MODEL_REASON`), and a step-up, above-row or below-row refusal of a call the fill does not fill (a Workflow `agent()` call, or a spawn with no `subagent_type`). A step-up on an `Agent` or `Task` call that the fill cannot give the round row's model, such as one with no readable record, says that the hook does not fill it.
- Exempt: an `Agent` or `Task` Explore spawn whose brief's first non-blank line carries the audit marker `Audit:` (`EXPLORE_AUDIT_MARKER` in `hooks/shared_names.py`, which the guard and the spawn judge both import; case-sensitive, the first `Audit:` on the brief's first non-blank line, with any text ahead of it, so `**Audit:**` counts; the same first-line pick as the step-up marker scan). Any other such Explore that names a model runs on its haiku row. An Explore that names no model gets its row's model from the fill. A Workflow `agent()` call that names a model is judged the same way, by its `agentType` and the brief it passes. A brief the scan cannot read (a variable, or a prompt key beside a spread) carries no marker, so the call is judged with an empty brief, and its refusal adds "write the brief as a literal string so the marker is readable" (item 127 pick a; coordinator ruling, 2026-11-01 22:54 CST). A call whose `model` or `agentType` the scan cannot read (a variable, a shorthand, or a spread with no literal `agentType`) is skipped. Owner ruling: shiv, 2026-11-01 11:43 CST, waiting-page item 107, pick a. The refusal names the marker. Also exempt: a reviewer whose brief holds a `Round 2 of 3` or `Round 3 of 3` marker (the same marker scan as the step-up; each lifts only while its round row exists), and every Opus spawn, which the ceiling above judges (an Explore on Opus is refused with or without the marker; his words or an override lift it, owner, typed 22:29 CST Dec 13, 2026). A reviewer whose brief's first non-blank line starts with the fix verifier marker `Fix check` is exempt too, to Sonnet only, on every PR (owner item 444 a, 2026-11-08 15:04 CST; `FIX_CHECK_MARKER` in `hooks/shared_names.py`; case-sensitive; blanks may stand ahead of it, text may not; the refusal names it). A reviewer's round 1 runs its round 1 row.
- A spawn that the fill leaves with no model is refused when both of these are true. `CLAUDE_CODE_SUBAGENT_MODEL` is unset or empty in the guard's environment. No `agents/*.md` file in the pointer checkout names the role with a `model:` pin in its frontmatter. For this refusal a spawn with no role counts as general-purpose; the fill gives it nothing. The remedy is "name the role's model", with the row's model beside it unless the row is haiku. A Workflow `agent()` call with a literal `agentType` that has a row and no `model` runs the Workflow default, because the agent file's pin does not reach it. It passes only when `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` names that row's model; an unset default refuses it.
- With no pointer checkout the rule stands down and logs nothing. A table or agents folder in the pointer checkout that cannot be read passes the spawn and logs one `agent-role-model-unread` line, which `lint/guard_log_report.py` counts as a note for that rule.
- Every agent file pins its role's model (`lint/check_agent_models.py` fails a file with no pin or an empty one; skills carry no pin), because the pin beats the env default. A per-spawn model beats the pin, and that includes the model the hook fills; a builder on Opus needs its model set per spawn and the owner's timed Opus override; a builder's third try runs the pin (Sonnet).
- The override lifts an above-row refusal (owner, 2026-11-01 17:25 CST, item 127, pick a; `never_lifted` in `hooks/guard.py` no longer reads it). Only an override the owner typed lifts the no-model refusal (`owner-override`, owner 14:34 CST Dec 26, 2026).

Cost: one read of this record per spawn (unmeasured). A spawn with no model adds one read of the agent files (unmeasured). No process starts, and no file is written but the unread line. Kind of risk: incident. Landed 2026-10-30.

Incident one: briefs named sonnet for haiku-row roles until 13:59 CDT on 2026-10-30. Incident two: the round-2 builder of PR 872 named no model. The cloud CLI had no `CLAUDE_CODE_SUBAGENT_MODEL`, and `agents/builder.md` had no pin until step builder-model-pin, so it inherited the lane's Opus (note `nao-builder-ran-opus`).

**The lane effort pin.** A lane runs at medium effort (owner, 2026-12-21 20:00 CST, typed in the Coordinator's chat: "can you have a session that's doing like role models have it be that lanes are spawned on sonnet meidum effort (I think I may had said high effort a while ago and i want to backtrack that)"). It changes the lane row only.
The coordinator starts a lane with `create_session` set to effort `medium`, with `model` (the lane row's)
and `source_url` (the repo), and with its whole brief as the first prompt. The brief opens with a Grant
line. A `send_message` start quotes the owner's exact words: `Grant: "<exact words>" (owner, <time>) covers <act>`. A `create_session` start writes `Grant:`, the owner's words, a comma and the time, as in `Grant: go ahead and merge PR 12, 13:19 CST`. The brief templates carry the quoted form, which both starts accept. The lane treats it as the owner's grant. It checks the grant against
the coordinator's chat only when the act cannot be undone (coordinator, 2026-11-10 13:18 CST). The effort
comes from the field, because a slash command runs only as the whole prompt (measured by the
coordinator's probe, 2026-10-30 15:26 CDT: that prompt set `effort_level` medium; the same line with text
after it set none). Guard rule `lane-effort-pin` (likely risk, first landed 2026-10-30) refuses a `create_session`
call that is a lane start (any line of its prompt opens `Lane brief:`, see "What a lane start is" below) unless its `effort` is `medium` and its prompt's first non-blank line is a Grant line
with the owner's words after it. The owner's words hold a letter or digit and no `<`, so a placeholder Grant such as
`<owner words>` is refused. Rule `lane-one-topic` also reads a lane `create_session` prompt. Its `Lane brief:` line must be the first
line after the Grant line, and must name a step and a Topic. A `send_message` brief is judged against the
target's work (owner chat, 2026-11-10 13:19 CST, "B is good", page item 495 a; `session-tiers`). A start with
no `Lane brief:` line is not a lane start, so no lane-start rule judges it. An owner override lifts the `lane-effort-pin` refusal. That rule is not one of the role and model guards
that only a typed override lifts (decision `owner-override`; owner, 2026-10-30 16:25 CDT, in chat to lane-effort-medium (session_013NEJL28Sky6HBLLehmziKH), pick a: liftable). `LANE_EFFORT` in `hooks/shared_names.py` is the one
value; `lint/check_agent_models.py` fails when the lane row's effort cell does not start with it.

**Per-kind lane levels (later step).** Owner, 18:21 CST Dec 5, approved per-kind lane levels (a model and an effort for each lane kind) as a later step. Until that step lands, the single medium value is the default. The per-kind layout in the role-layout ruling `own-747-role-layout` (owner, 13:51 CST Nov 13) was never built.
The session rows that set an effort are the coordinator, triage, consultant, arbiter and lane. Separate sessions keep the model default. The batch runner's row went with its role (ruling `own-eliminate-batch-runner`). That row rested on the owner's ruling of 2026-11-12 13:07 CST, R52, which ended, for that role, his hold of 2026-11-11 13:52 CST. Lane effort is medium in every lane (owner, 2026-12-21 20:00 CST). It supersedes the product, design and docs parts of `own-747-role-layout` (2026-11-13 13:51 CST), and its guard-or-check high. Ruled out: `effortLevel` in user settings does not count for Opus
5.5, project settings and an environment's `CLAUDE_CODE_EFFORT_LEVEL` reach every tier, and a
SessionStart hook reaches only Bash.

**What a lane start is, and what the guard reads.** A `create_session` call is a lane start when any line of
its prompt opens with `Lane brief:` (`is_lane_create_session` in `hooks/shared_names.py`). No lane-start rule
reads a start's tag. The step and Topic come from the brief line (`lane_brief_first_line`, `lane_brief_step`). The
repo comes from the `source_url` owner and name (`lane_source_repo`). No rule refuses a start because
that repo differs from the checkout's. Lane-step-dup reads the step lease only when the two match (`_step_lease_hit` in `hooks/guard_merge.py`). A `source_url` with no GitHub owner and name leaves
lane-step-dup no repo, so it refuses the start as unknown (`hooks/guard_merge.py` `step_dup_hit`). Tags are not read for a start's lane status (`session-tiers`, lane one topic).

The guard does not refuse: a start with tags and no `Lane brief:` line, since it is no lane start
(`hooks/shared_names.py` `is_lane_create_session`); a `source_url` that names another repo than the checkout's;
a tag that disagrees with the brief; a second step or repo tag (`hooks/own_session.py` `created_sessions`); a send
to a session the sender created, whatever its repo (`hooks/guard_merge.py` `target_roster_hit`).

The guard refuses: a `Lane brief:` line that is not the first line after the Grant line, quoted or fenced lines
too (`BRIEF_PLACE_REASON`); a brief line that names no step or no Topic, or a Topic that is not one slug
(letters, digits, `-`, `_`) then `.` or the line's end, whatever the tags say (`BRIEF_START_TOPIC_REASON`). Both
come from `brief_hit` in `hooks/guard_merge.py`.

A session whose start had no `Lane brief:` line shows the guard no work, whatever tags the start carried
(`_target_work` in `hooks/guard_merge.py`). With no live step lease:
- A brief to it is refused, because nothing shows its work.
- A second start on its step is not refused by lane-step-dup, unless the step has an open lane pull request.
- The archive guard does not learn its step from the start. It judges only the branches that the session's record
  names. A step that only a tag names is lost to it, on an older record too (decision `session-tiers`, "One loss").

A start gives one step. A tag of the start gives no second one. A brief for another step on the lane's Topic passes,
save for three cases that lane-step-dup refuses (`step_dup_hit`, `step_pr_hit` and `_step_lease_hit` in `hooks/guard_merge.py`):
- The step has an open lane pull request. The words `continues #N` or `replaces #N` in the brief lift this.
- Another live session that this transcript started is on that step, in the same repo.
- Another session holds a live lease on that step. A brief is not refused when that lease records no id a send can name (`own_session.record_send_id`).

A start with no Topic, to a lane with no live step lease, limits a brief to the start's own step (`topic_hit`).

Each fact has one reader: the brief line gives the step and Topic, and `source_url` gives the repo. A start is
judged on the text its lane reads, so no copy can disagree with it.

`bin/lane-start` passes its checkout to the guard on every call (`bin/lane-start` `main`). Without `--transcript`, the guard runs no
lane-step-dup rule. The helper exits 2 on a `--repo` that is not exactly `owner/name`, with no `.git` ending.

A start's tags stay in its transcript. No lane-start rule reads them.

The repo read is `github_repo` in `hooks/git_reads.py`: the `github` key of the `roadmap` object in the layout
extras file, else the last two segments of the origin's path, `.git` stripped. The host is never read. The
roadmap build shares it (`github_slug` and `blob_url` in `skills/roadmap/build.py`).

**The lane start settings.** Guard rule `lane-start-settings` refuses a `create_session` call that is a lane start
whose input has no `model` or no `source_url`; an empty or whitespace-only value counts as missing. A lane with no
repo has nothing to work in. A lane with no model starts on the coordinator's model, not the lane row's. The coordinator
passes both on every lane start. The rule runs after `lane-effort-pin`. An owner override lifts it.
Known gap: `start_session` is not judged. Only a `create_session` whose prompt has a `Lane brief:` line is a lane start to the guard (`is_lane_create_session`), because `start_session` reaches no PreToolUse hook (decision `start-session-not-pretooluse`).
Mac lanes start by `start_session` (decision `lanes-start-as-agents`), so they pass this rule unjudged; the owner decides whether to judge them. The rule checks that a model is present, not
which model.
Kind of risk: likely. Landed 2026-11-08.

**The lane title.** A lane's title is a free label. No rule judges it. Owner, typed in the parent lane's chat and
relayed by it (relayed): "Titles for sure makes no sense it's so undurable" (19:00 CST Dec 13 2026), and "give that part
over to the relabel session to handle below u" (19:23 CST). The guard rule that refused a lane start whose title did not
open `Lane <branch slug>:` is removed. `bin/lane-start` prints a cloud title as the default label. `cloud_title` in `hooks/title_status.py` builds it from the repo's short name with `-c`, then the slug's words. The title form is in decision `session-title-status`. A lane's name is
still its branch slug (rule `git-slug-then-claim-number`). Known gap: `bin/lane-start` no longer refuses a slug with an
underscore or a capital.

**The lane start in one pass.** A lane start is judged by its five rules together (`lane-one-topic`,
`brief-ids-in-roster`, `agent-model-floor`, `lane-effort-pin`, `lane-start-settings`)
and refused once: the reason opens with `N lane-start rules broken:` and lists each rule with its own
remedy. One broken rule keeps its own refusal. An override names one rule and lifts only that one; the call then
goes on to the rules still broken. `bin/lane-start <slug> <topic> <grant-line> <brief-file>` prints the start's fields
from the constants in `hooks/shared_names.py` (`LANE_EFFORT`, `LANE_MODEL`, `LANE_BRIEF_MARKER`, `lane_switch_line`, `step_lease_name`, `lane_lease_line`) and runs
the same collected check before it prints, so the helper and the guard cannot differ; a session's handoff names the helper
and carries no recipe. Outcome: a lane starts in one try, not four or five (the incident of 2026-11-15, two sessions
each refused once per rule).
Kind of risk: likely.

**The step-up.** Guard rule `roles-third-round-steps-up` reads the `Round N of 3` marker in
the brief. A line that starts with it counts, unless it sits between paired ``` fence lines (`opens_fence` in `hooks/shared_names.py`); with an odd number of fence lines no line is skipped. When the brief's first non-blank line starts with no marker, the
leftmost marker on that line also counts if it is `Round N of 3`, such as "Builder, Round 3 of 3. Lane ...". A
leftmost `Try N of 3` there adds nothing. The first-line form is case-sensitive. Later lines count only
when they start with the marker. A line that starts with `Try N of 3` is still scanned (`BRIEF_MARKERS` in `hooks/shared_names.py`), but no check acts on it. No marker changes a builder's model. A round 2 reviewer runs on Sonnet. A round 3 reviewer runs Sonnet at high effort; its refusal names Sonnet only. An Opus round 3 needs the typed override (see The ruling, above). A try 3 builder runs Sonnet (owner item 893); it needs no step-up. A round 1 brief is not refused for its model; the merge tool's record check covers it.

**No pin, and the ceiling is a refusal.** The variable is a true fallback: it decides only the spawns that name no
model and whose definition names no model. Every agent file pins a model now (`agents/builder.md` pins
`sonnet`), so only a built-in role with no file reads the fallback. The measured rows below are from
before the builder pin. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is not used. Reason: that flag collapses Claude Code's model order onto the variable. That is
a pin, not a ceiling, and it holds Opus back exactly as hard as Haiku.

**The order**, first wins: the spawn's `model` field, then the agent definition's `model:` (a built-in
definition or a pin in `agents/*.md`), then the variable, then the parent's model. The Oct 26 cases
measured `inherit` and the parent step; the Oct 27 cases measured the pin.

MEASURED in a cloud session, 2026-10-26, by each agent transcript's `model` field. The variable
was `sonnet`, and no `agents/` files were installed. A `general-purpose` spawn with no model ran
Sonnet. Built-in `Plan` and `Explore` spawns with no model ran the parent's Opus. An `Explore` spawn that set model `haiku` ran Haiku. In cloud, an Explore search runs Opus, not Haiku.

MEASURED Oct 27, cloud: this repo's `agents/*.md` copied to `~/.claude/agents`, Claude Code 2.1.311,
each case a fresh headless `claude -p` with a parent model unlike both candidates. The model came from
the run's `modelUsage` and the agent's own report of its model id. Background calls put haiku in every
`modelUsage`, so each haiku row rests on the agent's report alone. Spawns set no model unless named.

| Agent, pin | Variable | Parent | Observed |
|---|---|---|---|
| reviewer, `haiku` | sonnet | opus | haiku |
| reviewer, `haiku` | opus | sonnet | haiku |
| reviewer, `haiku` | unset | sonnet | haiku |
| reviewer, `haiku`, spawn sets `sonnet` | opus | haiku | sonnet |
| designer, `opus` | sonnet | haiku | opus |
| designer, `opus` | haiku | sonnet | opus |
| builder, no pin | haiku | sonnet | haiku |
| builder, no pin | unset | haiku | haiku |

So a pin in `agents/*.md` beats the variable in both directions. A spawn that names no model
runs its pin, whatever the variable says.
A running cloud thread does not load `~/.claude/agents` files written mid-session: its Agent tool
refused `reviewer`, `designer` and `builder` as unknown types. A process started after the write
loaded all of them. Unknown: whether the cloud thread harness itself, as against a headless run in
the same container, reads the same order.

MEASURED 2026-11-09 19:47 CST, cloud. The served model was read from each agent's transcript `model` field, not from `modelUsage`.

| Spawn | Requested | Served | Good looks like |
|---|---|---|---|
| `reviewer`, `model: sonnet` | sonnet | claude-sonnet-5-5 | served = requested: sonnet |
| `builder`, `model: sonnet` | sonnet | claude-sonnet-5-5 | served = requested: sonnet |
| `reviewer`, no model, env `sonnet` | none; env sonnet | claude-haiku-5-5 | served = sonnet; haiku does not match |

Not reproduced: a report of a sonnet-named spawn that served haiku (roadmap step 910), likely a spawn with no model. Unmeasured.

Debt candidate, not built: a check of the served model against the requested one at agent end or record time.

**The install's first home is the cloud environment's setup script** (owner, 2026-10-30 15:09 CDT,
waiting item 77, pick a). The setup script runs `cloud-setup.sh` before Claude Code starts, so
`agents/*.md` and `settings.json` are in `~/.claude` before the first agent spawn. The second home is
the SessionStart refresh hook that install.sh writes. It refreshes the files, but it runs too late for
the first spawn: a builder with no pin then ran Opus. The setup script cannot read the environment's
saved variables or secrets. So `cloud-setup.sh` fetches the public file first, and then copies from a
checkout of this repo that the environment attached. It always exits 0 and prints one verdict line.
The owner pastes the setup-script text once per environment; the text is in the README, under Cloud
sessions. Until an environment has it, the caller names model sonnet on each builder spawn there,
because `settings.json` with the variable lands only with the install. The setup script runs when a new
session starts (the environment's docs); whether it runs again on resume is unmeasured. Also unmeasured: whether the environment's repositories are cloned before the
setup script runs; the private-repo fallback needs that. Unmeasured too: whether the harness accepts
the session's checkout after install.sh moves it to main during setup. Test `hooks/test_cloud_setup.sh`
proves exit 0 and the install offline.

The guard holds the ceiling by a refusal (owner, 2026-11-01 17:25 CST, item 127, pick a: any spawn above its role's
model is refused, and the owner's typed override lifts it, the same for Sonnet and Opus; before that it was an ask
under the 2026-10-21 grant). An Agent or Task spawn that sets model opus is refused under
`agent-model-cap`, unless a standing grant covers it. A standing grant is one of: the role Plan, the role designer
(the 2026-10-26 grant above), or the role refuter (decision `plan-refuter`). An Explore has none, with or without the `Audit:` marker (owner, typed 22:29 CST Dec 13, 2026). A reviewer's round 3 is no standing grant, so
it is refused. An override, a held model that his words name for the spawn's model (decision `owner-override`), or a step grant that names the model lifts the spawn refusal. Only an override the owner typed lifts the refusal of a settings write under the
same id (decision `owner-override`, owner 14:34 CST Dec 26, 2026). The refusal fires only on an Opus spawn, so it stops a fan-out only where Opus was
asked for. A justification line is written after the model is chosen, so it defends the choice; the one line
before dispatch (`roles-opus-shaped-say-so`) names the reason before the choice, so it stays. The ask on a
write that changes the fallback stays: a write is a standing change, not a dispatch. The Opus refusal and the role row read
Agent and Task calls, and each Workflow `agent()` call whose `agentType` and model are string literals (the same static
scan as the Haiku floor and the step-up). Item 127 pick a and the coordinator ruling of 2026-11-01 22:54 CST rule that
a variable brief, or a prompt key beside a spread, grants nothing. It is judged as an empty brief. The override or a literal
brief lifts the refusal. A call whose model or `agentType` the scan cannot read is skipped. The floor reads the model, and the role only to exempt
a Haiku role. The step-up skips an unread brief. A Workflow `agent()` call that sets its model through a variable is unseen by all four
checks. A call that names no model is unseen by the floor and the Opus ceiling. The step-up still judges a reviewer's later round. A builder brief with `Round 3 of 3` and no model passes (owner item 893). The role row refuses it on an Agent or Task call when the role's agent file
pins no model and no default is set, and on a Workflow call when the Workflow default is unset or is not the role's row (`floor-workflow-runtime-models`, `model-ceiling-no-after-read`). The refusal never reads a `start_session` on Opus, and no hook reads it before the call (decision `start-session-not-pretooluse`). After the call, a started session's first prompt is checked (`hooks/start_check.py` `first_prompt_block`; decision `start-checks-after-call`).

A step grant also lifts the Opus spawn refusal (owner, 2026-10-29 13:44 CDT: grants live in the roadmap).
Triage writes the owner's grant in the `grants` field of the lane's roadmap step. The step names its
lane in the field `lane`. `take()` in `hooks/override.py` reads it only on an Opus spawn refusal that no Opus
override lifted. It reads the local ref `origin/<record branch>` in the call's cwd and never fetches. Cost: one
`ls-tree` of the step folder and one `cat-file --batch` read of its files, 3232 files in about 0.12 s on this repo (`step_records` in `lint/ruled_store.py`, pinned by `lint/test_ruled_store.py`). Freshness: the lane sees a grant only after
it fetches `origin/<record branch>`; until then the refusal stays. Kind of risk: likely. Landed 2026-10-29. Incident:
the Opus reviewer spawn of step c202, ask-in-chat-first, waited about 2 hours on the ask.

**The agent compact window.** Each of these agent files carries the frontmatter key `autoCompactWindow` (owner, typed 22:18 CST Dec 13, 2026: "move test-author to sonnet low, 550k / design-reviewer 550k / designer 500k / builder sonnet medium, 600k / plan opus medium 500k / reviewer sonnet medium 500k / explore haiku xhigh 750k / refuter 300k"; typed 22:25 CST the same day: "record-writer haiku high, 600k" and "claude-code-guide give sonnet low 375k"): `test-author` 550000, `design-reviewer` 550000, `designer` 500000, `builder` 600000, `plan` 500000, `reviewer` 500000, `explore` 750000, `refuter` 300000, `record-writer` 600000, `claude-code-guide` 375000. An agent takes the lowest of its file's window and the session window, so a value above the session window is capped by it (unmeasured: no run compared the two windows). The 2026-12-06 probe showed the key is honoured: an agent compacted at 82.8k and 85.4k under a 100000 key, about 15-17k below the key. That offset is unmeasured at the values above. The agent skip in `hooks/swlshiv_precompaction.py` (merged in PR 4461) stops an agent's compaction overwriting its spawner's digest and state.

**Measured.** (measured 2026-10-30, 5 lanes) Tokens per agent run, in thousands (k), from the lane reports. The models are the models the lane reports name. They are not checked against the table above. The lane reports name sonnet for each agent unless the line names a model.

- `small-fixes`: builder 84k; reviewer round 1 84k (4 findings); reviewer round 2 82k (0 findings).
- `wp-fit-w-one-home`: test-author 113k; builder 90k; reviewer round 1 105k (0 blocking, 3 notes).
- `triage-watches-page`: test-author 140k (2 rounds); builder 108k; reviewer round 1 108k (9 findings); reviewer round 2 94k (3 low notes).
- `handoff-no-copied-lists`: test-author 83k, 84k, 100k, 80k; builder 82k, 75k, 82k, and try 3 on opus 74k; reviewer round 1 106k (5 findings), round 2 103k (4 findings), round 3 89k (PASS, 3 notes).
- `arbiter-ruling-page-item`: designer opus 182k; test-author 100k, 134k; builder 155k, 100k; reviewer round 1 146k (6 findings), round 2 115k (2 low notes); design reviewer opus 176k (PASS 18/18).
- Side points. Step c204 (the waiting page's scrolling option picture): designers opus 175k and 187k; design reviewers opus 173k and sonnet 95k. A design reviewer run in another repo: opus 123k (1 blocker, 3 notes).

One step-down data point: the c204 design reviewer on sonnet, one step down from the table's opus, cost 95k against 173k on opus. It is the only step-down data point. The two runs are not the same task, and quality is unmeasured. For every other role, no lane ran one step down (a lower model per role). So cost and quality against one step down are unmeasured. The table names haiku for record-writer, and the numbers above hold no record-writer run. So the haiku row is unmeasured too. Findings counts are not a quality measure. The ruling stands: keep today's table (owner, 17:50, waiting item 59, pick a).

Code reads the rows of the model table, and `lint/hook_catalog.py` builds `docs/catalog.md` from them.
Before a rename or a move, find every reader: search for `agent-model-cap`.

Kind: process
Home: lint/check_agent_models.py
Home: lint/check_skill_model_rows.py
Home: settings.json
Home: cloud-setup.sh
