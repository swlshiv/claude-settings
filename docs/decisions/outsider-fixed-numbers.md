# Only an outsider's or the owner's number may stop or alter a run

## The ruling

A fixed number may stop, refuse, fail, cut, alter or affect a run only when an outsider imposes it or the
owner picked it. Each such number is one row in `hooks/limits.json`, the one home. Step one lists the
numbers there, with a reader, `hooks/limits.py`. Only the catalog generator reads the home today. Step two
moves each reader to the home and deletes the copies. Copies stand until then. `hooks/precompact_handoff.py`
holds 0.2 (`DEFAULT_SUMMARY_FRACTION`). `hooks/ci_wait_cap.json` holds 3600 (`cache_lifetime_seconds`).
`hooks/cc_compaction_baseline.json` holds 0.2, 13000 and 20000. A number that no outsider imposes and the
owner did not pick does not stop a run.

The owner's own words, with their times:

- Owner, 2026-12-02 10:27 CST: "the only fixed nubmers i want anywhere like time/size/etc are for outsiders enforcement on us, for example the amount of tokens a sesison will read in a handoff, the duration a check needs to be to not time out on another platform, etc, i never wanna be the imposer of any of them, and i only want to oblige to the ones that need them and i want them clearly noted in one referenceable area so they can be changed in one spot and others just point to it yanno? (ig glossary?)"
- Owner, 2026-12-02 11:25 CST, on option 45a (this record's build): "ok 45a is approved then"
- Owner, 2026-12-02 12:06 CST, on option 46a ("only numbers that stop, refuse, fail or cut a run"): "id use/include the words alter/affect a run too ? but yea prose numbers were a bit too broad i remember last time u thought a number couldn't eixst anywhere  even if it wa slike the page telling me this question is 5 days old -- if u need a planner to set this delineation more clearly for  u to then execute on that is allowed"
- Owner, 2026-12-02 12:59 CST, on "three review rounds per change. Round 4 needs your grant.": "keep"
- Owner, 2026-12-02 13:25 CST, on the 10,000-character hook cap: "ah i see -- this is probably still a worthwhile number to keep tucked away somehwere cuz im sure its applicable somewhere of ours?"
- Owner, 2026-12-02 13:25 CST, on changing the handoff's 10,000 tokens: "wait on changing this for now"
- Owner, 2026-12-02 15:23 CST, on the one local test of the hook cap (plan 52a): "approved, but note i don't mind an immediatel paid lkocal test now, it's just 12k tokens"
- Owner, 2026-12-02 15:40 CST, on plan 54d ("build the safe part, test the rest, then flip a row"): "go"
- Owner, 2026-12-02 20:07 CST, on QUESTION 55 (option 55a: "one more one-cent test of plain output, then cut it at prompt and session start if the test shows the cap"): "55 a is approved"
- Owner, 2026-12-02 20:56 CST, relayed by the session that holds the gripe lists, on 58b (the guard hook's kill goes from 60 s to the app's 600 s): "approving this for now with follow ups/re-check as a debt".
- Owner, 2026-12-03 09:24 CST, on adding `source_kind` to each row of the home (feedback fb-0924-2): "ah understood add iii". The four kinds and their evidence are in the step-one list below.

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

## Scope test

- IN: our code uses the number to stop, refuse, fail, cut, alter or affect a run.
- OUT: the number only changes what a person reads, and nothing downstream reads it to stop, refuse or hold
  a run. Example: a page line that says a question is 5 days old.
- An IN number is one of two kinds. An outsider imposes it: its row names the imposer, a source, a date and a `source_kind`.
  Or the owner picked it: its row is marked `owner_picked: true`.
- An OUT number stays where it is. It keeps the existing keep marker, `time-pinned-ok: <reason>`, in a comment
  on its line.
- The reader cannot check a `time-pinned-ok:` reason, so a marker on an IN number is caught only by review.

This scope replaces the broader one in restart plan item R37, whose home is decision `plain-prose-lint` (the plain-prose lint).

Two terms, one meaning each. A fixed limit is an IN number in the home. A fixed number is a time or size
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
  added lines of non-test `.py` files. It flags a number bound to a name of any case that a time or size word
  matches (plain, `self.x`, local, or a function default), including a literal default in an env read and both
  arms of a conditional. It also flags a call with `timeout=<number>` and a bare number given to `.wait(`,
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

The app's limit for a command hook is the `command-hook-timeout` row in `hooks/limits.json`, 600 s. Nine
model-judge calls carried an inner limit of their own. Six now take the row less a margin row. Three keep their own
limit (pick 93a, below).

The six:

- Past-ruling vetter (`lint/report_guard.py`, `past_ruling_problem`): `judge-margin-past-ruling`, 60 s.
- Question reviewer and page-item reviewer (`hooks/call_judge.py`, AskUserQuestion and ArtifactData): `judge-margin-question`, 5 s.
- Feedback repeat check (`hooks/feedback_guard.py`, `judge`): `judge-margin-repeat-check`, 5 s.
- SendMessage busy call and wording call (`hooks/sendmessage_state.py`): `judge-margin-send-busy`, 5 s, and `judge-margin-send-wording`, 5 s.

The three: `local_time`'s model ask and override ask (`hooks/call_judge.py`, `model_ask` and `override_ask`, 20 s) and its
scope read (`opus_scope`, 8 s). The typed-prompt hook keeps its 30 s limit. This is the Mac lane's pick 93a, not an owner ruling.

Each of the six takes the row less its margin row, less the seconds since its hook started (`limits.judge_seconds_left`). The SendMessage wording call ends a further 5 s before that, by its own margin row.
The spawn check, the reply judge and the prose judge take the row whole.

Pick 92b (the Sim Manager's pick, not an owner ruling): a flat 600 s. No limit goes above the row, because the app's
hook docs name no maximum above 600 s, so a higher value is unmeasured.

Margin rows. A margin row covers the work after its call and the guard.log writes. The time since the hook started is
subtracted separately.

- `judge-margin-question`, 5 s: one override read and two guard.log lines, after the question or page-item call.
- `judge-margin-past-ruling`, 60 s: the Stop checks after the past-ruling call, and up to five guard.log lines. The row's
  stated budget for those checks is 50 s of git reads and 10 s of lock waits. That budget is unmeasured. The margin keeps
  the vetter's own Unvetted block ahead of the app's cut.
- `judge-margin-repeat-check`, 5 s: the item marks and the Stop's output, after the repeat check.
- `judge-margin-send-busy`, 5 s: the deadline. The busy call, the wording call and the join all end by it.
- `judge-margin-send-wording`, 5 s: how far the wording call ends before the deadline, so its answer is stored before the join ends.

Measured: the work after each call, timed over the existing fixture cases (n = 67, 2026-12-04): median 0.0001 s,
max 0.0025 s. Not measured: the guard.log lock wait, at most 2.0 s per line (`LOG_LOCK_WAIT`), which the rows count as a
bound; and the past-ruling Stop checks' budget.

A judge that the app cuts first lets its act go on (decision `guard-hooks-fail-closed`). Each margin keeps the judge's own
answer ahead of the app's cut: an Unvetted refusal from the past-ruling, question or page-item call prints, and the repeat
check's note prints. The SendMessage calls fail open. A wording refusal already held prints before the deadline.

Pick 94b (the Mac lane's pick, not an owner ruling): one guard.log line per judge call, written after the verdict.
Its home is `decision_watch.log_judge_call`, which `invoke_model` calls when a judge passes `log_as`. The fields are the
tool (the judge's label: Agent, AskUserQuestion, ArtifactData, Edit, Write, SendMessage, or Stop for a Stop hook), decision
`noted`, rule `judge-call`, and a matched field of `duration_ms=<n> duration_api_ms=<n> limit=<s> outcome=<verdict|timeout|error>
model=<m>`. The durations come first and are left out when the call has none, as on a timeout or an error. The `local_time`
calls pass no `log_as`, so they write no line.

Reader: step `judge-limits-drawn-down-to-measure`, through `lint/guard_log_report.py --between START END --rule judge-call`.

Cost: one appended guard.log line per judge call (pinned by `hooks/test_decision_watch.py`, case `case_judge_call_line_per_call_after_the_verdict`). A refused call writes two lines (pinned by `hooks/test_call_judge.py`, case `test_a_refused_page_write_adds_the_guard_log_line_and_no_other_file`). No new file, process or timer.

Window: a session started before the 600 s settings landed may hold an older, shorter kill until it reloads settings. No
merge waits on the hook-changes-live step (PR 4310). Ruling 64c (owner, 2026-12-03 09:47 CST, decision `guard-hooks-fail-closed`)
accepted the same window for the guard's kill.

## Not decided here

Each of these waits for its own record or for the owner:

- Pacing waits that never end a run. The scope test points at them, but step one does not sort them.
- Safety margins under an outsider number, such as 540 s under the 600 s Bash call limit. The guard's ready budget is one. It derives from the `command-hook-timeout` row less the `ready-hook-cleanup` row (ruling 59a, "approved", owner, 2026-12-02 20:56 CST, relayed by the session that holds the gripe lists). The judges' margins are set by ruling 92 (section Judge limits). Other margins still wait.
- Measured floors and ratchets, such as `RULE_FLOOR`. Other floors still wait.
- The handoff's 10,000 tokens. Owner, 2026-12-02 13:25 CST: "wait on changing this for now".
- Hook timeouts other than the guard's and the judge hooks', and CI job caps. They wait on decision `hang-stop` (the CI and lint hang stop), whose owner ruling reads "no arbitrary
  time limits, only hangs" (owner, 2026-11-23 10:49 CST). The guard's PreToolUse timeout is settled for now by 58b (2026-12-02 20:56 CST): 600 s, the `command-hook-timeout` row in `hooks/limits.json`. The re-check it owes is debt `guard-hook-600s-recheck`. The judge hooks are settled by ruling 86e (owner, 01:38 CST Dec 4, 2026, "86e approved and we follow up later"): each command hook that makes a model-judge call takes the same row. The judges that fail open on a timeout take it whole: the prose judge, the spawn check of the call judge and the reply judge. The six calls that can hold a refusal take it less their margin rows: the past-ruling vetter, the question and page-item reviewers, the feedback repeat check, and the SendMessage busy and wording calls (section Judge limits). The `local_time` hook on UserPromptSubmit keeps its present 30 s: the Mac lane's pick 93a of 02:57 CST Dec 4, 2026, not an owner ruling; the owner was told and may overrule. Owner, 09:26 CST Dec 4, 2026, on options 92b (a flat 600 s) and 92c (raise those hooks above 600 s): "one of these, the goal is that ok first let's just ensure they're not timing out as in bandaid for now and then we measure and cut as we can" (ruling 92). The option taken is pick 92b, the Sim Manager's pick, not an owner ruling (section Judge limits). Cost of ruling 86e for the judges that run in the turn: a stuck judge call can hold a Stop or a tool call for up to the row's limit, 10 minutes, until the measured cuts land (the owner's approved text said so). The judges with margin rows end sooner (section Judge limits).

## Why and harm

Mistake: we set time, size and count numbers ourselves, and spread them across files. Each one stops or
refuses a run that no outsider asked us to stop. Restart plan item R37 (no fixed word cap) lists about 45 of them. Two contradict
their own decisions: `merge/merge.py` warns at 70% of a job cap where decision `ci-job-caps` (the CI job caps) says 80%, and
`bin/sim-lease` refuses on load average, which decision `machine-load-brake` (the machine load brake) forbids.

Harm: a run stops or refuses on a number we chose, and the owner did not pick it. He said he does not want to
be the one who imposes them: "i never wanna be the imposer of any of them" (owner, 2026-12-02 10:27 CST). A
change to one number means finding every copy, and a copy that drifts makes two rules disagree. Unmeasured:
how often a run stopped on one of these numbers.

Cost: no new process and no long-lived one. The lint adds one pass over the added lines of a check that
already runs (unmeasured). The reader reads `hooks/limits.json` in the process that imports it (unmeasured;
no test counts it). No file is written.

Kind: process
Home: lint/find_time_pinned.py
