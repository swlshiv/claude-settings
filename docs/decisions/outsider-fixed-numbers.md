# Only an outsider's or the owner's number may stop or alter a run, or a self-set size limit with his cited approval

## The ruling

owner, 2026-12-12 14:10 CST: Static counts that cut a run are banned. A static size limit is file size or token based.

owner, 2026-12-13 11:15 CST: "Size limits we set ourselves that have a specific citation showing they're approved specifically after the changes to numbers can be allowed too, but no we're not grandfathering in every static number if that's what you are asking"

owner, 2026-12-13 11:27 CST: A tagged limit is not permitted. Its flag is mandatory and stays until the owner resolves all of the size limit stuff. The flag is not a red build: main does not go red. The four in the 12:07 CST pick below may merge, tagged.

owner, 2026-12-13 12:07 CST, picking "Only #4748's four" over A (every uncited limit may merge tagged): "this for now, i'll reconsider A someday maybe if i end up getting frustrated"

Reading of the 11:27 and 12:07 CST words (not his words): The four reply-judge limits of PR 4748 (`READS_MAX`, `READ_ITEM_MAX`, `AGENT_FILES_BYTES_MAX`, `MAIN_TRANSCRIPT_BYTES_MAX`) are not permitted. They may merge, tagged. A check flags them until the owner resolves all of the size limit stuff. Any other uncited self-set size limit waits for the owner's grant. The wider option, A, is not granted.

A fixed number may stop, refuse, fail, cut, alter or affect a run only when an outsider imposes it, the owner picked it, or it is a self-set size limit that the 11:15 CST ruling above allows. The four tagged limits are not permitted; they may merge, tagged. Each outsider or owner number is one row in `hooks/limits.json`, the one home. Step one lists the
numbers there, with a reader, `hooks/limits.py`. Only the catalog generator reads the home today. Step two
moves each reader to the home and deletes the copies. Copies stand until then. `hooks/swlshiv_precompaction.py`
holds 0.2 (`DEFAULT_SUMMARY_FRACTION`). `hooks/ci_wait_cap.json` holds 3600 (`cache_lifetime_seconds`).
`hooks/cc_compaction_baseline.json` holds 0.2, 13000 and 20000. A number that no outsider imposes and the
owner did not pick does not stop a run, unless it is a self-set size limit with the cited approval the 11:15 CST ruling requires. The four tagged limits are not permitted; they may merge, tagged.

The owner's own words, with their times:

- Owner, 2026-12-02 10:27 CST: "the only fixed nubmers i want anywhere like time/size/etc are for outsiders enforcement on us, for example the amount of tokens a sesison will read in a handoff, the duration a check needs to be to not time out on another platform, etc, i never wanna be the imposer of any of them, and i only want to oblige to the ones that need them and i want them clearly noted in one referenceable area so they can be changed in one spot and others just point to it yanno? (ig glossary?)"
- Owner, 2026-12-02 11:25 CST, on option 45a (this record's build): "ok 45a is approved then"
- Owner, 2026-12-02 12:06 CST, on option 46a ("only numbers that stop, refuse, fail or cut a run"): "id use/include the words alter/affect a run too ? but yea prose numbers were a bit too broad i remember last time u thought a number couldn't eixst anywhere  even if it wa slike the page telling me this question is 5 days old -- if u need a planner to set this delineation more clearly for  u to then execute on that is allowed"
- Owner, 2026-12-02 12:59 CST, on "three review rounds per change. Round 4 needs your grant.": "keep". The round 4 part is overridden: there is no round 4 (ruling `own-no-fourth-review-round`, owner, 2026-12-22 23:31 CST)
- Owner, 2026-12-02 13:25 CST, on the 10,000-character hook cap: "ah i see -- this is probably still a worthwhile number to keep tucked away somehwere cuz im sure its applicable somewhere of ours?"
- Owner, 2026-12-02 13:25 CST, on changing the handoff's 10,000 tokens: "wait on changing this for now"
- Owner, 2026-12-02 15:23 CST, on the one local test of the hook cap (plan 52a): "approved, but note i don't mind an immediatel paid lkocal test now, it's just 12k tokens"
- Owner, 2026-12-02 15:40 CST, on plan 54d ("build the safe part, test the rest, then flip a row"): "go"
- Owner, 2026-12-02 20:07 CST, on QUESTION 55 (option 55a: "one more one-cent test of plain output, then cut it at prompt and session start if the test shows the cap"): "55 a is approved"
- Owner, 2026-12-02 20:56 CST, relayed by the session that holds the gripe lists, on 58b (the guard hook's kill goes from 60 s to the app's 600 s): "approving this for now with follow ups/re-check as a debt".
- Owner, 2026-12-03 09:24 CST, on adding `source_kind` to each row of the home (feedback fb-0924-2): "ah understood add iii". The four kinds and their evidence are in the step-one list below.
- Owner, 2026-12-04 09:26 CST, answering question 92 in the Sim Manager's chat (ruling 92), on options 92b (a flat 600 s) and 92c (raise those hooks above 600 s): "one of these, the goal is that ok first let's just ensure they're not timing out as in bandaid for now and then we measure and cut as we can". The option taken is pick 92b, the Sim Manager's pick (section Judge limits), not an owner ruling.
- Owner, 2026-12-04 23:12 CST, by Mac mail, quoting option 107a ("107a (Windows' pick): yes, one line per judge call, written after the verdict; reader: step judge-limits-drawn-down-to-measure. Gain: the later cut of each limit rests on every call's real time, timeouts included. Lose: one more appended log line per judge call (each Stop, each question, each agent spawn, each message send); a refused call writes two lines; about ten tests change what they pin."): "approved". Ruling 107a replaces pick 94b (section Judge limits).
- Owner, 2026-12-05 00:28 CST, on question 109 (the seven margin rows of `hooks/limits.json`), typed on the Mac: "i never recall saying these words - can you just do whatever's generous in making sure it works for rn with no  time worry".
- owner, 2026-12-11 14:00 CST (about; relayed by the Coordinator at 14:07 CST from the waiting-page lane, not read from the page): going forward, a fixed number is banned unless it is specifically highlighted as an exception that cites why.
  Ideally no fixed number remains anywhere, such as on word counts.
  Ruling `own-static-numbers-banned-unless-exception` (the Dec 11 ruling on fixed numbers) says it rewrites this record in place.

- Owner, 2026-12-13 11:27 CST: "yeah let it merge, but just know they're not part of the approved citations so they're technically not permitted, so once that size limits pr lands it'll be flagged until I resolve all of the size limit stuff (but obviously im not saying like main goes red or whatever just that there'll be a table of mandatory flagging of these does that make sense think of it like cattle tagging?"

Sim Manager's reading, 2026-12-02 22:49 CST. Not an owner ruling.

- The cut at session start runs at the source of each part that can grow: the roster rows in `hooks/own_session.py`, and the caution facts in `lint/layout.py`. Each goes through `hook_text.fit`. No new process starts.
- A CI worst-case test proves the whole session-start output stays under `field_cap("stdout")`.
- Measured size: 2,278 characters, the largest across 34 local transcripts. In a cloud session it is about 5K characters (an estimate, not measured).
- The fixed parts are not cut: the checkout, tier, main-ref and grant lines. They are bounded.
- The exact size where the app's cut starts is untested.

Reading of the 13:25 CST words: the hook-cap number stays in the home, as an outsider row. Its imposer is
Claude Code hooks, and its row names the hooks page as source. It is not owner-picked: its row has no
`owner_picked`. The handoff's 10,000 tokens do not change in step one. The three-round cap (rule
`roles-review-cap-three`) is an owner-picked row too, from the 12:59 CST word; its row has `owner_picked: true`.

## Self-set size caps

A self-set size limit is a size the code sets for itself. No `source_kind` fits it, so it has no row in
`hooks/limits.json`. The 2026-12-12 ruling (above) gives the form of a static size limit: file size or token based.
The 11:15 CST ruling (above) is the one route for a self-set size limit to stop or alter a run. The four tagged limits are not permitted; they may merge, tagged. The route needs a
specific citation that shows the owner approved that number specifically after the changes to numbers. A marker that cites this
decision by id claims only the form, unless it carries that citation. The reply judge's four markers in
`hooks/reply_judge.py` cite this decision and carry no such citation, so they claim only the form. They are tagged:
the table below lists them.

## Tag table: uncited self-set size limits

Each row is one of the four self-set size limits of PR 4748, the reply-judge read-list PR. The 11:27 CST ruling tags
each row. The 12:07 CST ruling lets each one merge, tagged. The table is closed: a new uncited limit gets no row
without the owner's grant. A row stays in the table until the owner resolves all of the size limit stuff. Approving one limit does not remove its row. A row also leaves the table when its limit is removed from the code.

| File | Constant | Value | What it limits |
|---|---|---|---|
| `hooks/reply_judge.py` | `READS_MAX` | 3000 characters | The read list's total size in the reply judge's prompt. Entries fill in rank order until the total reaches this size. |
| `hooks/reply_judge.py` | `READ_ITEM_MAX` | 200 characters | One read-list entry. A longer entry is cut to this size. |
| `hooks/reply_judge.py` | `AGENT_FILES_BYTES_MAX` | 20 MiB (20 × 1024 × 1024 bytes) | Bytes of agent transcript files read, newest file first. A file left out makes the list partial. |
| `hooks/reply_judge.py` | `MAIN_TRANSCRIPT_BYTES_MAX` | 8 MiB (8 × 1024 × 1024 bytes) | Bytes read from the end of the main transcript, back to its last compaction. A cut makes the list partial. |

Step `size-limit-tag-flag` is a roadmap step, not built yet. It is the check that reads this table. It flags the four rows. The flag is mandatory. It is not a red build: main does not go red. It lasts until the owner resolves all of the size limit stuff. Its cost is
unmeasured until it is built. The build states the cost, and a test proves it.

## Scope test

- IN: our code uses the number to stop, refuse, fail, cut, alter or affect a run.
- OUT: the number only changes what a person reads, and nothing downstream reads it to stop, refuse or hold
  a run. Example: a page line that says a question is 5 days old.
- An IN number is one of three kinds. An outsider imposes it: its row names the imposer, a source, a date and a `source_kind`.
  Or the owner picked it: its row is marked `owner_picked: true`. Or it is a self-set size limit with the owner's cited
  approval (see Self-set size caps). The four tagged limits are IN but not permitted; they may merge, tagged.
- An OUT number stays where it is. It keeps the existing keep marker, `time-pinned-ok: <reason>`, in a comment
  on its line.
- The reader cannot check a `time-pinned-ok:` reason, so a marker on an IN number is caught only by review.
- An on-screen number chosen to give the best view is approved when the code names it so: a comment by the number
  says what it keeps in view and how it was chosen. A random one falls under the rule. Owner, 2026-12-13 12:15 CST:
  "if they were just random the rule holds on them, if its to give us the best product then they're named as such
  and are approved".

This scope replaces the broader one in restart plan item R37, whose home is decision `plain-prose-lint` (the plain-prose lint).

Two terms, one meaning each. A fixed limit is an outsider's or the owner's number in the home. A fixed number is a time or size
number set in code outside the home. The lint flags a fixed number. The glossary row defines the fixed limit.

## What step one builds

- The home, `hooks/limits.json`: `{"rows": [...]}`. Each row has `id`, `value`, `unit`, `imposer`, `source`,
  `date` and `source_kind`, and may have `owner_picked`, `note`, and the hook text fields `fields`, `enforced`
  and `verified` (see the section on hook text rows below).
- `source_kind` is where the number came from. It is one of four kinds, and the `source` text must hold that
  kind's evidence:
  - `owner-ruling`: `owner_picked` is true, and the source holds a clock time, H:MM or HH:MM.
  - `outside-doc`: the source holds an http or https URL and a quoted passage in double quotes of at least 3
    words, with no space at either end of the quote. A field label is not a quote.
  - `outside-code`: the source holds a dotted app version, N.N.N, of the outside app the number was read from.
  - `outside-measured`: the source holds a sample count written `n = N` and a date written YYYY-MM-DD.
- The reader, `hooks/limits.py`, standard library only. `rows()` returns the validated rows. `limit(id)`
  returns the value. An unknown id raises `KeyError`. A row with no imposer, source or date raises
  `LimitsError`, as does an owner row without `owner_picked`, and as does a duplicate id.
  It also refuses a row with no `source_kind`, an unknown kind, or a source that lacks its kind's evidence
  (`hooks/limits.py` `KIND_EVIDENCE`). It still refuses a row whose source or imposer names a self-pick
  (`NAMES_SELF_PICK`), as the backstop for a wording the kind check cannot see.
- The table: `docs/catalog.md` gets an "Outsider fixed numbers" section, rendered by `lint/hook_catalog.py`
  from the rows.
- The lint: `lint/find_time_pinned.py` gets the category `fixed-number`. Under `--check --base REF` it reads
  added lines of non-test `.py` files and `bin/` Python scripts. It flags a number bound to a name of any case that a time or size word
  matches (plain, `self.x`, local, or a function default), including a literal default in an env read and both
  arms of a conditional. It also flags a call with `timeout=<number>`, or with `timeout=<name>` where the module binds that name to a number and no inner scope shadows it, and a bare number given to `.wait(`,
  `.settimeout(` or `sleep(`. It passes a line that calls `limits.limit("<id>")` or holds the
  keep marker. A full-tree `--check` does not fail on it. YAML and JSON timeouts and shell constants are out
  of step one.
- The glossary row for `fixed limit`.

Step one deletes and moves no existing number.

## Hook text rows

A row may cap the text of hook output fields. The owner's 15:40 CST "go" on plan 54d set the order: build the
safe part, test the rest, then flip a row.

- `fields`: a list of hook output field names that the row caps, such as `additionalContext`. It may name
  `stdout`, meaning a hook's plain stdout, not a JSON field. A row with no `fields` caps no field.
- `enforced`: true or false. A row with `enforced: false` cuts nothing. It stays in the home as a reference
  for a later flip. Switching a row on needs no code change.
- `verified`: true only when a test has confirmed the row's value on the Claude Code version the row names.
  A read of the code is not a test.
- An unverified row is never enforced.
- For a field, the cap is the smallest enforced row that names it. The smallest enforced row for a field wins.

## Judge limits

The app's limit for a command hook is the `command-hook-timeout` row in `hooks/limits.json`, 600 s. Every judge hook's model call takes that row (ruling 86e). Eight calls take the row less a margin row and less the time since their hook started. The reply judge takes the row whole. The three `local_time` asks keep their own limits (pick 93a, below).

The eight calls, as the code has them:

- Question box and page-item write (`hooks/call_judge.py`, `main` and `call_timeout`): `judge-margin-question`, 30 s. Fails closed: an error or a timeout refuses the question as Unvetted.
- Past-ruling vetter (`lint/report_guard.py`, `past_ruling_problem`, line 3825): `judge-margin-past-ruling`, 90 s. Fails closed: an error refuses as Unvetted.
- Lost-ask judge (`hooks/guard_handoff.py`, `handoff_lost_lines`): `judge-margin-past-ruling`, 90 s. It reuses the past-ruling vetter's row. Fails open: no time left, an error or an unreadable reply allows the write (the first writes one `noted` `guard.log` line).
- Feedback repeat check (`hooks/feedback_guard.py`, `judge`, line 1494): `judge-margin-repeat-check`, 90 s. Fails open: an error prints its note and refuses nothing.
- SendMessage wording call (`hooks/sendmessage_state.py`, `main`): `judge-margin-send-busy` (name kept; the busy judge is off), 30 s, sets one deadline, the row less 30 s, counted from the hook's start (570 s). The wording call ends `judge-margin-send-wording`, 30 s, before that deadline. The call fails open. A row that cannot be read refuses the send before any call.
- Prose judge (`hooks/prose_judge.py`, `model_timeout`, line 46): `judge-margin-prose`, 30 s. Fails open.
- Agent spawn check (`hooks/call_judge.py`, `spawn_timeout`, line 258): `judge-margin-spawn-check`, 30 s. Fails open.
- Reply judge (`hooks/reply_judge.py`, `main`, line 695): no margin. Fails open. Its Stop entry in `settings.json` is async, with timeout 600 (lines 180-182).

The three: `local_time`'s model ask and override ask (`hooks/call_judge.py`, `_ask_verdict`, 20 s) and its scope read (`opus_scope`, 8 s). They pass no `log_as`, so they write no judge-call line. The typed-prompt hook (`local_time` on UserPromptSubmit) takes 600 s: owner, page save, 20:12 CST Dec 7 2026, typed "i think i told windows alrdy to raise it to 600s for now" (row `local-time-hook-timeout`). Triage read his save as settling question Q122 (60 s or 600 s) at 600 s; the page item invites him to say so if he meant 60 s.

A call's time left is `limits.judge_seconds_left` (`hooks/limits.py`, line 186): the row less the margin row, less the seconds since the hook's `started` reading, never below 0. Before any time has passed, that ceiling is 570 s with a 30 s margin and 510 s with a 90 s margin. `started` is read at the top of each hook's `main()`, so the time before `main()` runs (interpreter start and module imports) is in no row (note `pre-main-time-uncounted`). A row that cannot be read leaves 0. The call then runs with a 0 limit and ends as a timeout (`hooks/decision_watch.py`, `_run_model`, lines 786-800). The question and past-ruling calls refuse as Unvetted, and the repeat check prints its note.

Pick 92b (the Sim Manager's pick, not an owner ruling): a flat 600 s. No limit goes above the row, because the app's
hook docs name no maximum above 600 s, so a higher value is unmeasured.

Margin rows. A margin row is the seconds the hook keeps back for the work after its call, which the time left does not count. As the code has it:

- `judge-margin-question`, 30 s: after the question or page-item call, its judge-call line and its refusal line. Each log line waits at most 2.0 s for the lock (`LOG_LOCK_WAIT`, `hooks/guard_core.py`). One override read follows (unmeasured).
- `judge-margin-prose`, 30 s, and `judge-margin-spawn-check`, 30 s: the same two lines and one override read, after the prose judge's call and after the spawn check's call.
- `judge-margin-past-ruling`, 90 s: after the vetter's call, its judge-call line and its refusal line, then the Stop checks that run after the call in `relay_reasons` (`lint/report_guard.py`, line 3906). Its budget is 50 s of git reads (five reads at 10 s each) and 10 s of up to five log lines at 2.0 s, 60 s in all, so the 90 s margin keeps 30 s past it. Both budgets are unmeasured.
- `judge-margin-repeat-check`, 90 s: after the repeat check's call, the Stop's git prefetch for one repo root in `problems()` (`hooks/feedback_guard.py`, line 1888, and `homes.prefetch`, line 1190). That is a fast read, a for-each-ref and a slow read, each at its own limit (`hooks/ruling_home.py`, lines 91-94: 10 s, 10 s and a 30 s cap, 50 s). Then come up to two log lines at 2.0 s each, then the item marks and the output. The budget is 54 s, so the 90 s margin keeps 36 s past it. Unmeasured. Not covered: a second repo root, and one rev-parse per absolute home folder (`hooks/feedback_guard.py`, lines 607-625; note `repeat-margin-second-root`).
- `judge-margin-send-busy`, 30 s: the deadline. The wording call's judge-call line can land at the deadline, and a refusal adds its own line: up to 4 s of lock waits, then one override read (unmeasured).
- `judge-margin-send-wording`, 30 s: how far the wording call ends before the deadline. Its judge-call line is written before its answer is stored, so the answer is held before the join ends.

Measured: none. The post-call work is not timed on this branch. Each lock wait is a bound (2.0 s per line, `LOG_LOCK_WAIT`), not a measure. The owner ruled that these margins be generous (question 109, above) and named no number. The numbers, 30 s and 90 s, are the Sim Manager's under that grant. They are unmeasured. Step `judge-limits-drawn-down-to-measure` replaces them with measured values. Open: the scope test above admits an IN number only when an outsider imposes it, the owner picks it, or it is a self-set size limit with the cited approval. The cited route does not reach time limits. The owner's grant picks no number, so whether it admits these seven rows is not decided here.

A judge that the app cuts first lets its act go on (decision `guard-hooks-fail-closed`). When a margin holds, the judge's own
answer prints before the app's cut: an Unvetted refusal from the past-ruling, question or page-item call, and the repeat
check's note. The SendMessage calls fail open. A wording refusal already held prints before the deadline.

Ruling 107a (owner, 2026-12-04 23:12 CST, by Mac mail, "approved"; the words are in the list above) sets one guard.log line
per judge call. It replaces pick 94b, which no owner ruling covered. Its home is `decision_watch.log_judge_call`, which
`invoke_model` calls when a judge passes `log_as`, on every return from the model call, after the verdict is out. The
fields are the tool (the judge's label: Agent, AskUserQuestion, ArtifactData, Edit, Write, SendMessage, or Stop for a Stop
hook), decision `noted`, rule `judge-call`, and a matched field of `duration_ms=<n> duration_api_ms=<n> limit=<s>
outcome=<verdict|timeout|error> model=<m>`. The durations come first and are left out when the call has none, as on a
timeout or an error. Calls that write one: the spawn check, the question and page-item reviewer, the prose judge, the
SendMessage busy and wording calls, the reply judge, the past-ruling vetter and the feedback repeat check. The
`local_time` calls pass no `log_as`, so they write no line. A refused call writes two lines: its judge-call line, then its
refusal line. A line that cannot be written is dropped, never raised. A raise that escapes `_run_model` writes no
judge-call line (note `judge-line-raise-path`).

Reader: step `judge-limits-drawn-down-to-measure`, through `lint/guard_log_report.py --between START END --rule judge-call`.

Cost: one appended guard.log line per judge call (`hooks/test_decision_watch.py`, case `case_judge_call_line_per_call_after_the_verdict`). Two lines for a refused call (`hooks/test_call_judge.py`, test `test_a_refused_page_write_adds_the_guard_log_line_and_no_other_file`). No new file, process or timer. The 107a words name the test change: about ten tests change what they pin.

Deleted note: `sendmessage-wording-judge-unrun` leaves `docs/debts/notes.md`. Ruling 107a answers its question in form. Each SendMessage wording call writes its judge-call line with the call's real duration and outcome (`hooks/sendmessage_state.py`, `log_as`), so a logged call can show whether it answered inside its limit. No such line is logged yet, and the note's 30 s limit no longer applies.

Window: a session started before the 600 s settings landed may hold an older, shorter kill until it reloads settings. No
merge waits on the hook-changes-live step (PR 4310). Ruling 64c (owner, 2026-12-03 09:47 CST, decision `guard-hooks-fail-closed`)
accepted the same window for the guard's kill.

## Not decided here

Each of these waits for its own record or for the owner:

- Pacing waits that never end a run. The scope test points at them, but step one does not sort them.
- Whether a cited self-set size limit gets a row in `hooks/limits.json`, and how `lint/find_time_pinned.py` passes its line. Not decided here.
- What "the changes to numbers" in the 11:15 CST words dates from. The citation test needs that date, and the owner has not named it.
- Whether the count ban reaches an owner-picked count, such as the `review-rounds` row (3 rounds, 2026-12-02 12:59 CST).
  This record reads the ban as reaching only a count we set. The owner has not confirmed that reading.
- Safety margins under an outsider number, such as the guard's ready budget under the 600 s Bash call limit (the compile queue's old 540 s default is gone, decision `machine-load-brake`). The guard's ready budget is one. It derives from the `command-hook-timeout` row less the `ready-hook-cleanup` row (ruling 59a, "approved", owner, 2026-12-02 20:56 CST, relayed by the session that holds the gripe lists). The judges' margins are generous under the owner's grant of 2026-12-05 00:28 CST (question 109). The numbers are the Sim Manager's under that grant, and ruling 92 does not set them (section Judge limits). Other margins still wait.
- Measured floors and ratchets, such as `RULE_FLOOR`. Other floors still wait.
- The handoff's 10,000 tokens. Owner, 2026-12-02 13:25 CST: "wait on changing this for now".
- CI job caps are gone (decision `hang-stop`, the CI and lint hang stop; PR 5121, merge fe5e75508). Hook timeouts other than the guard's and the judge hooks' wait on decision `hang-stop` too, whose owner ruling reads "no arbitrary
  time limits, only hangs" (owner, 2026-11-23 10:49 CST). The guard's PreToolUse timeout is settled for now by 58b (2026-12-02 20:56 CST): 600 s, the `command-hook-timeout` row in `hooks/limits.json`. The re-check it owes is debt `guard-hook-600s-recheck`. The judge hooks are settled by ruling 86e (owner, 01:38 CST Dec 4, 2026, "86e approved and we follow up later"): each command hook that makes a model-judge call, except `local_time`, takes the same row. The reply judge takes it whole, as its Stop entry is async. The eight calls in section Judge limits take it less their margin rows. The `local_time` hook on UserPromptSubmit takes 600 s: owner, page save, 20:12 CST Dec 7 2026, typed "i think i told windows alrdy to raise it to 600s for now" (row `local-time-hook-timeout`). Triage read his save as settling question Q122 (60 s or 600 s) at 600 s; the page item invites him to say so if he meant 60 s. Ruling 92 (quoted in the list above) does not set the margins. The option taken is pick 92b, the Sim Manager's pick, not an owner ruling (section Judge limits). Cost of ruling 86e for the judges that run in the turn: a stuck judge call can hold a Stop or a tool call for up to the row's limit, 10 minutes, until the measured cuts land (the owner's approved text said so). The judges with margin rows end sooner (section Judge limits).
- Open with the owner: whether "anywhere" in ruling `own-static-numbers-banned-unless-exception` covers on-screen numbers. The OUT bullet in Scope test still excludes them, the Dec 2 12:06 CST carve-out.
  The owner's 12:15 CST Dec 13 words in Scope test answer part of it: a random on-screen number falls under the rule.
- Step `fixed-number-limits-census` (the census of fixed numbers) takes the sweep list in ruling `own-static-numbers-banned-unless-exception`. Items this record already names, the handoff's 10,000 tokens and the review-round cap of 3, keep this record's wording.

## Why and harm

Mistake: we set time, size and count numbers ourselves, and spread them across files. Each one stops or
refuses a run that no outsider asked us to stop. Restart plan item R37 (no fixed word cap) lists about 45 of them. Two contradict
their own decisions: `merge/merge.py` warns at 70% of a job cap, in a repo that sets one, where decision `ci-job-caps` (the CI job caps) says 80%, and
`bin/sim-lease` refuses on load average, which decision `machine-load-brake` (the machine load brake) forbids.

Harm: a run stops or refuses on a number we chose, and the owner did not pick it. He said he does not want to
be the one who imposes them: "i never wanna be the imposer of any of them" (owner, 2026-12-02 10:27 CST). A
change to one number means finding every copy, and a copy that drifts makes two rules disagree. Unmeasured:
how often a run stopped on one of these numbers.

Cost: no new process and no long-lived one. The lint adds one pass over the added lines of a check that
already runs (unmeasured). The reader reads `hooks/limits.json` in the process that imports it (unmeasured;
no test counts it). No file is written, except that each judge call appends its judge-call line to guard.log (ruling 107a).

Kind: process
Home: lint/find_time_pinned.py
