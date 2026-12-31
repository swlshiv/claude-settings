# A Stop refusal's steps live in this record, not in chat

## The ruling

Question: where does a Stop refusal's remedy live when the owner sees the refusal in chat? Ruling: coordinator, 2026-11-07 12:26 CST, option 1a, answering owner ask `ask-mw6pwif5wv` (a past-ruling refusal that reached the owner).

- Each refusal from `lint/report_guard.py` (the Stop hook that checks each reply) opens with one owner line. The owner line is one plain sentence that names the check and cites this record, `guard-remedy-not-to-owner`. A notes fix is the exception (R14; not built; step `notes-fix-no-owner-line`).
- The steps live under that check's heading in `## Steps per check`.
- The 2026-11-07 ruling changes no verdict. Only the text moves.
- Owner, 2026-12-22, 15:10 CST "why is it not? this is worth fixing" and 15:15 CST "address these gaps?": a refusal's closing tag names each check's id, text after a report does not reopen it, and a refused report the session answered counts as given.
- Each Stop refusal is logged. Each check that refuses appends one guard.log line, decision `block`, with its fixed rule id, what it stopped (`stopped_text`, cut to the log's field limit) and the session (`log_blocks`, `lint/report_guard.py`). `check_id` there gives the id: the `rule x` the check's name cites, else the name without the word guard (`report-shape`, `page-path`); Based-on is `based-on` and the model line is `agent-model-cap`. The lines exist so that claimed false alarms can be counted against refusals (`guard_log_report.py --outcomes`). `block` is no `deny` and no `ask`, so a bare `override` never binds to it. The past-ruling refusal and the triage hold keep their own `deny` line and add no `block` line. Ruling: owner, 23:28 CST Dec 21, 2026: "and then yeah just get more report logging/guarding".
- Scope: Stop refusals only. Hook-guard verdicts are in decision `guards-never-ask`. `hooks/question_form.py` keeps its own text, `DEPARTS_REASON` included. A Stop refusal shows only the miss that `departs_hit` names.
- R14, the owner's ruling on notes fixes (2026-11-10 16:22 CST, "fixed my notes question: yes"): a Stop refusal about a session's own notes (feedback log, handoff) is fixed with no line to the owner, since the reply did not change. guard.log still records it. Not built yet. Step `notes-fix-no-owner-line` builds it. Its builder first confirms that a Stop can end with no text.

## Incident, risk and cost

Incident: owner ask `ask-mw6pwif5wv`, 2026-11-07 12:09 CST. A past-ruling model call timed out. The Unvetted refusal reached the owner in chat, though its steps were for the session. Risk kind: named incident.

Build: done in `lint/report_guard.py`. `owner_line()` is the one home of the owner line and the cite. The suite `lint/test_report_guard_remedy.py` checks each block path it has a fixture for. Its docstring lists the rest. Each refusal text holds facts only: which check, what is wrong, which Done line, which model.

Cost: at most one appended guard.log line per refusing check, on a refusing Stop only; none on an allow. No process starts, no other file is written and no timer runs (`lint/test_report_guard_log.py`). The cost lines of the single checks, here and in their own records, leave this line out. Unmeasured: how often a session reads this record before it acts on a refusal.

## Steps per check

Each heading names the check, then its text. Landed turns: the check runs only on a turn that landed a commit, push or merge. Any reply: the check runs on every Stop. Each refusal also carries the shared tails below, with the exceptions they name. Find the heading that matches the owner line.

### Report-shape guard: no report (landed turns)

Text: `BLOCK_REASON`.

- Send the report now, as the next thing you write.
- The report is one blockquote. Its bold labels are Done, Deviations, Input Needed and Next, in that order. Drop a label that does not apply.
- No code fence. Nothing after the report.
- Prose may sit above the report. Keep the reply above it as it stands. Do not write it again.
- No correction tail here, because the report is missing.

What owes no report:

- A call that a hook or a permission refused, which never ran (`_refused_call_ids`). A call that ran and failed still counts.
- `git merge --ff-only origin/main` or `origin/master` with no other flag than a quiet one. The default branch is not read.
- A landing that an accepted report of the same turn already followed. A report-shaped text is not accepted if a tool call follows it before the next incoming message (`_ended_turn`). Text alone after it changes nothing, as after another Stop hook's added context. A refused report is accepted once the session answered the refusal with text before the next incoming message (`_answered_refusal`). The model-name window still skips a refused report. The other checks of the landed turn still run.

### Report-shape guard: Done kind (landed turns)

Text: inline, in the landed-turn checks.

- Give each Done line its kind: BUILT, RECORDED or OTHER. The refusal quotes the line.
- A BUILT or RECORDED line also names a PR or commit.

### Model-name guard (landed turns)

Text: `MODELS_REASON`, with two detail forms in its brackets.

- A Done item that agents built or reviewed names each one's role and model, like "(builder sonnet, reviewer sonnet)".
- A round or an agent id may stand between the role and its model, and the model may be a full `claude-` id. After a comma, if a role follows a model, the model belongs to that role.
- For "no model named for <role>": name that role's model in the Done item.
- For "'<role> <model>' matches no <role> spawn, which ran <models>": name a model that the spawn ran on.

What the check reads (`done_models_problem`, `lint/report_guard.py`):

- A spawn's model is the served model its result records (`resolvedModel`), else its `model`, else its agent file's pin, else `CLAUDE_CODE_SUBAGENT_MODEL` (`spawn_models`). `''` means unresolved, not running: `spawn_models` keeps running spawns apart in `finished`. A `<plugin>:` prefix on a role is dropped first, so `cs-build:builder` counts as a builder.
- The "no model named" check reads this turn's spawns (`spawned`, from `spawn_models(after)`). A role with a finished spawn this turn, or one Done mentions, must have a model named in Done.
- A model Done names for a role must be one that role ran in the turn or anywhere in the transcript (`every`, a compaction included).
- When every window spawn of a role has a model, at least one model Done names for that role must be one of them. The window is the spawns since the session's last report, else the whole transcript (`records_since_report`). A role with a window spawn also counts each of its agents whose completion notice lands after that report, a resumed agent's later one included (`report_window_models`). Such a late notice adds no role. A notice whose text already appeared before the report counts for nothing, and so does a peer session's record. A role with no window spawn skips this check. In a turn with a spawn, the transcript check still applies to it. In a turn with no spawn, Done's roles are first cut to those with a window spawn, so a role without one skips both checks.
- An unresolved spawn never refuses a name. In the turn it lets any name pass for its role, in the window it skips that role's check, and earlier it is dropped.
- A compaction is no cut: `read_transcript` in `lint/_transcript.py` reads the whole file, and `records_since_report` cuts only at a report that `_refused` does not mark.
- A report the Stop hook refused does not cut the window. `_refused` in `lint/report_guard.py` walks forward. The first Stop feedback record (`is_stop_feedback` in `lint/_transcript.py`) means refused. The first assistant reply or incoming message (`is_incoming`) means not refused. It skips every other record. That includes a user record with `isMeta` and string content, which `is_incoming` would otherwise count.
- After a wrong-name refusal, `main` writes `NAMES_MARKER` (`write_marker`), and `rewrite_problems` judges the correction for the wrong name alone (`WRONG_NAME_MARK`). After "no model named", no marker is written, so the correction is not judged for models.

Mistake it stops: a Done item names a model no agent of that role ran, or names only an old run's model for work this window's agents did. Harm: the owner reads a wrong model for work he pays for.

Limit: a transcript with only peer messages and no human record skips the model check. `main` takes its unlanded-turn branch when `last_human_idx` is None (`is_last_human` skips peer records), and that branch runs no model check. Note `done-models-peer-only-skip` holds the fixture.

### Unstarted guard (landed turns)

Text: `UNSTARTED_REASON`. It applies when the turn ran a builder and Next holds no "Unstarted:" line. A turn with no builder owes no such line.

- Next holds an "Unstarted:" line. Name each queued item with every question answered that you left unstarted, with its reason.
- If none, write "Unstarted: none".

Text: `UNSTARTED_FILE_REASON`. It applies in every landed turn, builder or not, that has an "Unstarted:" line. The owner check below runs in every reporting turn. It applies when an Unstarted item waits on another lane's merge, PR or landing and names neither a code need nor a measured conflict. A shared file alone is no reason to wait.

- Start the lane now. It settles a conflict at its merge of main. This is the consultant's reading, not the owner's words (see Source below).
- A bare "Unstarted:" line owns the bullets under it, and each top-level bullet is one item.
- Otherwise the item is the rest of its "Unstarted:" line, its wrapped lines and its indented sub-bullets, up to a blank line, a bold report label or a sibling bullet.
- Within an item, a comma, a semicolon or a sentence end starts a new item only when the clause has a waiting word with one to three words before it. The first of those words must not be a pronoun (it, its, they, their, them, which, both, he, she, these, those).
- A leading also, and, plus, then, that or this is skipped before that test.
- Any other clause joins the item before it.
- An item that begins with "none" or "nothing" takes no clause, so each later clause starts its own item.
- The waiting words are wait and await (any ending), need or needs, blocked, block or blocks, until, till, after, once, when, behind, before, first, follow or follows, pending, depend, depends or dependent, hold, holds, holding or held, gated, stuck, "stacked on", "based on", and "start" or "starts" before at, on or with.
- A PR is named by its number ("PR #<n>", "PR <n>", "pull request <n>" or "#<n>"), or by a definite noun: "the PR", "that PR", "the stamp lane's PR". "a PR" and "its own PR" name no PR.
- The merge words are merge, merges, merged, merging, land, lands, landed and landing, each as a whole word that is no part of a name, and not followed by a noun such as tool, rules, queue, policy or page (the list is in `_MERGE_WORD_RE`).
- A hyphen joins a word here, so "pr-reader" and "checkin-cancel-on-merge" hold no PR word.
- A PR word is judged only beside a waiting word in the same clause. A clause ends at a comma, a semicolon or a line end.
- An item with no PR word passes, whatever it waits on: the owner's grant or ruling, a test only the owner can run, the load brake, or a lane not briefed yet.
- A PR word with no waiting word passes, unless the clause orders the item: "PR #<n> must merge", "PR #<n> blocks", or "first", "before", "ahead" or "prior" after the PR with no review word between, or "merges first" or "lands before". "PR #<n> awaits review" passes.
- An item with a PR word and a waiting word passes only when the item holds one of the two accepted wordings. A code need covers only a wait on the PR it names. A wait that names no PR is covered by any code need. A code need that names no PR covers any wait.
- An owner word (owner, grant, ruling, pick and the like) also passes when it is about a PR, as in "waits on the owner's grant on PR #<n>", or when it names a merge with no PR number, as in "waits on the owner's pick for the merge". No "and", "or", "then" or "plus" may stand between them. A PR already merged, with its time after it, passes too. The load brake does not exempt a wait on a PR. A test only the owner can run does exempt it, when a preposition such as "for" or "on" stands between "owner" and the PR: "waits on a test only the owner can run for PR #<n>" passes; "before PR #<n>" does not.
- Accepted wording one: "needs PR #<n>'s code: `symbol`"; "needs PR #<n>'s" followed by a noun from the code's list (`_CODE_NEED_RE`) and then `symbol`; or "needs `symbol` from PR #<n>", where "in", "of" or "out of" may stand for "from". The symbol is in backticks.
- No backtick or semicolon may stand between "needs" and the symbol.
- The name is no symbol when it is a common word, a build file name such as Makefile, or a name with a source suffix from the code's short list (such as .py or .md).
- Accepted wording two: "measured conflict in", "measured conflicts in", "measured a conflict in", "conflict measured in", "conflicts measured in" or "merge-tree shows a conflict in", then a file name in the same item.
- No other phrasing of a measured conflict counts.
- A code need with no symbol, a measured conflict with no file, and a wait that names only a shared file are refused.
- Owner check (owner, 16:21 CST Dec 12, 2026, who found that a session could write that it waits on him when he was never asked): text `UNSTARTED_OWNER_REASON`. A wait on the owner passes only when the report shows he was asked. Each item runs the PR check first, then this one. This check runs in every reply with the report shape, landed or not, with or without a builder or a git or gh write (owner, 14:43 CST Dec 12, 2026: it runs in every turn that reports). The PR check and the missing-line check stay on landed turns. A one-line reply with no report shape is not judged.
- A wait on the owner is a waiting word followed, in the same clause, by "owner", "you", "your", "he", "his", or a noun that is his to give: yes, pick, answer, ruling, go-ahead, sign-off or choice.
- A bare noun counts only right after a determiner or a number ("the pick", "those answers", "4 answers"); "pick" and "choice" may have one word between ("a design pick"). Any other noun with a word between it and its determiner ("the triage answer", "the coordinator answer") is someone else's and passes. A verb form ("until the reviewer answers", "until the batch picks it up") is also someone else's and passes.
- He is no waited-on party when another party acts and he only receives: "waits for the H3 batch to reach your phone" passes. So does a later hand-off to him: words after "go", "get", "hand", "send", "sent", "pass", "move", "come", "route" or "forward" and "to you", "to him" or "to the owner" are not read ("needs mockups before it can go to you as a look pick" passes). "waits for the owner to merge" does not, since he is the one who acts.
- Words he already gave are no wait for an ask: his pause, order, freeze, standing word, brake, usage or override ("the owner's pause"); "held by", "under", "per" or "since" his ruling or word; a past verb after him ("because you said", "the owner ruled"); and a stamp after him, on any owner word in the clause ("your word (owner, 14:28 CST)", "your 14:28 CST word", "the owner's 14:28 CST answer", "(owner, 20:48 CST)"). A present verb is a wait: "until you set the device up", "until he runs the device test", "as the owner decides". So is a pick or decision he has not given: "held by your pick", "blocked by the owner's decision", "because your pick is needed". "A test only the owner can run", "the owner's next device log" and "waits for the owner to merge" are owner waits. A given noun is no wait only when no pick, answer, decision, ruling, yes, go-ahead, sign-off or choice noun stands within two words after it: "waits on your brake" passes; "the brake builder, which waits on your brake-cap answer" is a wait.
- The report shows he was asked when the item's own line names where: a page item, card, question, pick or answer number, "Q4", an fb id, an ask id, a time or date beside an asking word ("asked at 14:05 CST"), or an ask sent to triage, the coordinator or the page ("queued with Triage").
- It shows he was asked when the report's Input Needed holds an item that is not none. It also shows this when a reply that this one corrects (the refused reply, in the rewrite after a refusal) holds such an item. A none ("None now", "Nothing from you", "No input needed", "Not needed from you", "No decisions, blockers or picks") is no ask, but still counts when it holds the ask: a question mark, a `Say "..."` or `Send "..."` line, "needs a ruling", an open question, or the ask sent up to the coordinator, triage or the page. A `Say "..."` or `Send "..."` line to him counts as the ask wherever it stands in the reply, Input Needed or not.
- A negated wait is no wait: "no lane waits on him", "does not need your pick", "needs no answer from you". The negator stands at most one word before the waiting word, or between the waiting word and him, and only a verb-type waiting word is negated (wait, await, need, depend, block, hold, held, pending): "can't start until you pick" still waits, and so does "is not started and waits on your pick".
- The refusal says one thing: start the work now, or ask him in Input Needed (or name where you asked him). When he gave the hold, write his word with its time ("owner, 14:28 CST"). It ends with the refused item, so a correction can find it.
- Not required: that Input Needed names the same item. The measure below found that a test for a shared id or word refuses most honest reports, because an honest Input Needed asks "the pick" in other words. The cost is a hole: an Input Needed about another matter lets an unasked wait pass.
- Measure, 2026-12-12 (the final replies of turns in the transcripts under `~/.claude/projects` from 2026-11-29 that hold an `Unstarted:` line: 4,267 distinct replies, 3,931 with the report shape: 1,279 in a landed turn, 2,652 in a turn with no git or gh write), run as the Stop hook calls the checks, with the spawns the turn really made. The Unstarted checks before this fix (head daae8b6dc7, owner check on landed turns only) refuse 156 of them: 117 PR or file waits, 32 owner waits and 7 with no `Unstarted:` line read after a builder ran. This fix refuses 265: the same 156 plus 109 owner waits, of which 107 sit in a turn with no git or gh write and 2 in a landed turn (one brake-cap compound item in two replies). It drops none. Of 22 new owner refusals read at random, 20 were real owner waits and 2 unclear ("so it starts on your next message"; "needs a turn you type"). Not measured: an ask that reached him another way (his page, a parent session), and the owner waits that pass.
- "Unstarted: none" passes, even when it adds "all merged". "none" in bold or in parentheses, and "nothing", read the same way.
- Open false alarms and holes in this check are the notes `unstarted-code-need-split`, `unstarted-code-need-bare-symbol`, `unstarted-review-wait-refused`, `unstarted-pr-wait-no-word-passes`, `unstarted-joined-wait-passes`, `unstarted-phrase-and-suffix-gaps` and `unstarted-file-alarms-misses`.
- Source: owner, 2026-11-25 10:47 CST, "fix this", on the guard accepting a wait on PR N whenever an item named a shared file.
- On 2026-11-23 11:40 CST the owner asked whether such waits went against the parallelism mandate. That was a question, not a ruling.
- On 2026-11-24 10:30 CST the owner asked why only two check-in waits ran. (Reported, not quoted.)
- Reading, not the owner's words (consultant, 2026-11-25): a lane starts at once and settles a conflict at its merge of main, and it waits on a PR only when it needs that PR's code or a measured conflict.
- "A shared file blocks two writers" was the consultant's own summary.
- Lanes bring main in only on conflict (decision `merge-needs-current-base`, rule d; owner, 2026-11-17 14:20 CST).
- Mistake it stops: the consultant held about fifteen items behind open PRs for a day on a file-only wait that no owner ruling states.
- Harm: lanes that could start did not.
- Risk kind: named incident. A plan agent measured 18 to 22 percent of merges of main since 2026-11-18 as conflicted, on 2026-11-25 (reported, unchecked here).

### Answered guard (any reply)

Text: `ANSWERED_REASON`, rule `answered-needs-source` (a claim of "answered" needs its source).

- On each listed line, add where the answer came from: a link, `#<n>`, a commit, a file path, `item <n>`, a session or inbox id, or the time. Put it on the same line.
- Or say what is meant, in other words.
- A mention of the word, not a claim, can go in an inline code span.
- Lines inside a code fence, and lines that end in a question mark, are not checked.

### Test-churn guard (any reply)

Text: `TEST_CHURN_REASON` (read lint/report_guard.py TEST_CHURN_REASON), rule `outcomes-tests-are-statements` with `outcomes-judge-by-outcome` (a red test is re-pointed, never a reason to keep a worse outcome for the person served).

- On each listed line, change the outcome and re-point the tests, red then green. Or give the real reason to keep it: an owner ruling, with its time.
- One sentence trips it when, in this order, it holds a keep act (kept, left, unchanged, "did not change"), a causal word (because, so, to avoid, to keep) and test churn ("test churn", "turn tests red", "tests would fail", "so the suite stays green"). A pick line whose `Gain:` says no test churn, or says tests stay green, trips it alone (test lint/test_report_guard.py::TestChurnGuardTests.test_test_churn_red_incident_wording_blocks) (read lint/report_guard.py test_churn_problem).
- Skipped: a negated rule ("never a reason"), inline code spans, fenced code, links, the guard's own printed name, and a sentence that holds re-point, ruling, mutant, red run, "red then green", "as intended", test-author, flag or refuse. The exemption reads the sentence, never the whole line (test lint/test_report_guard.py::TestChurnGuardTests.test_test_churn_green_honest_text_passes) (read lint/report_guard.py test_churn_problem, TEST_CHURN_EXEMPT_RE).
- Not read, by design: a keep act, a cause and churn spread over different sentences, since reading across sentences would refuse honest text (lane spawner's ruling, 2026-12-21; the owner has not ruled on it). "Kept the PR small so the suite stays green." is refused, because no pattern tells it from the incident's own wording (test lint/test_report_guard.py::TestChurnGuardTests.test_test_churn_red_near_wordings_block).
- Read: the session's reply and pick at Stop (read lint/report_guard.py _stop_hook, its test_churn_problem call). Not read: spawn briefs (read hooks/guard_brief.py, which never calls the check) and a builder's own report (report_guard runs at Stop only, read settings.json:143, not at SubagentStop); the reviewer line in `agents/reviewer.md` covers the builder report.
- Cost: one regex pass over the reply the Stop hook already holds; no file, process, log, timer or model call. It fails open (read lint/report_guard.py _stop_hook, its test_churn_problem call).

### Notification-markup guard (any reply)

Text: `NOTIFICATION_REASON`, rule `no-self-written-notification` (a reply holds no notification markup as an opening tag).

- On each listed line, say the event in plain words instead of writing the tag. A tag you wrote in your own reply is not an agent, a result or an owner event.
- Or put a mention of the tag in an inline code span or a code fence, which are not checked.
- A closing tag alone is not markup.

### Recovered guard (any reply whose report shape holds)

Text: two inline facts in `recovered_problem`. The two line forms below live here only. The refusal states each form with its `none` variant. It adds that a label counts where it starts an item in the report blockquote, also after a bullet and a Done-item tag.

- If a compaction came before this report, and the report has no carry line since, add the missing line under Deviations, inside the report's blockquote:
  - `Recovered: <each fact, with its source: git, page or digest>`, or `Recovered: none`.
  - `Handoff gave: <facts the handoff supplied that the summary did not>`, or `Handoff gave: none`.
- If a Recovered item names no source, end it with git, page or digest. Items split on ";" outside parentheses. An item that starts with "none" or "nothing" needs no source.

### Consult guard (any reply with a pick)

Text: `CONSULT_FACT` and `CONSULT_STOP_FACTS` in `hooks/guard_search_claim.py`, in the owner line. The question box refusal keeps `CONSULT_REMEDY`. Rule `consult-before-ask` (a question with options reaches the owner after a refuter run or a send to the consultant read it; decision `plan-refuter`).

- A run counts when the question cites its agent id on a `Refuter: <agent id>` line, or when the run's brief holds every option label of the question.
- A question that declares `Owner-only: meaning` or `Owner-only: test` is exempt. A grant is no reason.

### Departs-from guard (any reply with a pick)

Text: the miss from `departs_hit` in `hooks/question_form.py`, in the owner line. `DEPARTS_REASON` is not shown here; it stays for the page and the question box. Rule `question-departs` (a pick says how it departs from main).

- Write one line: "Departs from: <what on main> — <what changes>". Fill both sides. The change must differ from main.
- If the change is new, write "Departs from: main — adds <X>".
- If the change only restates what main does, do not ask. Act on main's behaviour.
- The refusal names the miss. It may be: no Departs from line; no separator (an em dash, " - " or " -- ") between the two sides; an empty side; a placeholder side; or a change side that says no change. It names the word that says so.

### Question-form guard (any reply with a pick)

Text: the miss from `reply_form_hit` in `hooks/question_form.py`, in the owner line. Rules `question-form` and `owner-judge` (a pick states Goal, Problem and Based on).

- Write the lines in order: "Goal: <the goal>", "Problem (<stake>): <the problem>", then one to three "Based on (<kind>): <premise>".
- A "Based on (read)" line names path:line. The kind is one of `PREMISE_KINDS`.
- The refusal names the miss: a missing line, lines out of order, a count outside one to three, a kind outside the set, or a placeholder.

### Based-on guard (any reply with a Based on read or measured line)

Text: the miss from `based_source_hit` in `hooks/question_form.py`, in the owner line. Rule `question-form` (a premise marked read or measured names a source the session read).

- Read the source the line names, then repeat the reply.
- Or change the kind to `notes` (an agent report not yet checked, decision premise-format) or `assumed`, which names no source.
- A source is a path, a URL, a command in backticks, a run or job id (six digits or more), a hash of seven or more hex characters with a digit, a record slug after a record word (decision, debt, rule, step, lane, item), or a PR or issue number (`PR 4744`). The refusal names the line, and says whether it names no source or names one this session has not read since its last compaction.

### Mistake guard (landed turns with a valid report)

Text: `MISTAKE_REASON`. Rule `building-mistake-names-its-guard` (a mistake names the guard that would have stopped it).

- A mistake is a strong sign that a guard or check is missing. Name that guard in Deviations, in one of three ways:
  - `step:<slug>`, a roadmap step that will build it;
  - the word "debt" in Deviations;
  - a guard, check or hook, with a PR or commit reference, in the same sentence.
- The refusal quotes the clause that admits the mistake.

### Pick guard: owner route (any reply with a question)

Text: `OWNER_REFUSAL`. Owner ruling, 2026-11-01 23:31 CST.

- Send the question to the page writer in the same turn it is asked.
- The route: `mail send` to `repo/<owner>-<repo>/triage`, or else `send_message` to the page writer by its session id. The refusal names the mail address when it can be read, and the writer's id when it is known. If the writer is unknown, the refusal names the page: read it with `ArtifactData` get.
- A queued desktop send (result text `(delivery: queued;`) counts only once `queued_send_cleared` is true: the writer replied, or a one-time check-in has fired and a later send to another session names the writer. A same-turn check-in alone does not count. Rule home: decision `questions-go-to-owner`, which holds the check-in tools and the failed-send cases. At the check-in, the session reads the writer's session to verify the message reached it: that verify is practice, and no check reads it.
- In a repo with no page, this check does not refuse. The question box counts instead.

### Pick guard: chat form (any reply whose question is on the page)

Text: `ON_PAGE_FORM_REASON`. Owner ruling own-713-a, 2026-11-15 11:57 CST (page item plus option lines), for a reply with options; the wording for a reply with no options is a lane pick of 17:26 CST Dec 10, 2026, as decision `questions-go-to-owner` says.

- Once the question is on the page (a counted send, or an items write), the reply takes the chat form. `on_page_form_problem` reads two line shapes and refuses no other line. A reply with options holds `Page item: <id>` and one `a) <label>` line per option. The reply's side sets which option lines a cite owns. Cites above their options own the lines after them, up to the next cite. Cites below their options own the lines before them, back to the cite before. The reply counts as one with cites below their options when an option line comes before the first cite and the last option line comes before the last cite. So two questions, each with its cite below its own options, pass. An option line after the last cite is refused when an option line also comes before the first cite. A letter in the `a)` or `a.` list form that repeats under one cite is refused: it is a second block with no cite. A reply with no options holds one cite line, `Page item: <id>`. The Goal, Problem, Based on, Departs from and Unvetted lines are judged by `form_problem` and the past-ruling check, so this check keeps no list of allowed lines. No code check stops a long evidence paragraph in chat: that rests on the one-sentence rule (ruling own-1122-c) as prose. Ruling for the lines a pick keeps: owner, Dec 12, 2026 21:56 CST (the Goal, Problem and Based on lines on every reply with a pick), in decision `question-form`.
- The refusal names the form and what was sent, never an item number, which only the page writer knows. A lane keeps its own route.

### Lane pick guard (a `lane/` branch with a parent id, not holding `lease/triage`)

Text: `LANE_REFUSAL`, or `LANE_QUEUED_REFUSAL` when the lane's send to its parent is queued and not cleared.

- A lane's own chat does not reach the owner. Send the question to your parent now: `mail send` to `cloud/<parent id>` for a `session_` parent, or else `send_message` with session_id `@parent`. A lane's page writer also counts, and so does a mail to `repo/<owner>-<repo>/triage`.
- A queued send to the parent (result text `(delivery: queued;`) counts by the same test as the page writer's (`queued_send_cleared`), for the parent's id and for `@parent`. While it is not cleared, the lane text says the send was made and only queued. Those words come from the first clause of `QUEUED_FACT`. The text also says that the send clears once the parent replies, or once a fired one-time check-in is followed by a send to a different session that names the parent. It never says "not sent to its parent", since a lane that read that would resend and double-message the parent. A lane that sent nothing to its parent keeps the "not sent to its parent" text.

### Rewrite-stamp guard (landed turns)

Text: inline, in `rewrite_stamp_problem`, from `owner_line()`. Rule `rewrite-cite-predates-ruling` (a rewrite claimed for a ruling must be committed after that ruling).

- The refusal names the decision, its last commit date, and the ruling it is said to be rewritten for.
- Rewrite the record, fetch the branch that holds the rewrite, or say it is not rewritten yet.

### Hand-off guard (any reply with a "Why yours" line)

Text: `HAND_OFF_NO_CITE`, `HAND_OFF_NO_DATE`, two inline forms, and `HAND_OFF_TAIL`. Rule `output-never-hand-off-doable-step` (a step the session can do is not handed to the owner).

- A "Why yours" line gives a capability reason with no cite. End the line with one of:
  - `(route <id>)`, where the id is in the route rows file and its outcome on this surface is refused or asks;
  - a tool that the auto-mode classifier refused this session, named in backticks;
  - `(measured <YYYY-MM-DD>, <check and result>)`.
  A check name is no cite. If no row, refusal or measurement fits, the act may be one this session can do. Do it.
- A measurement with no date, or no check and result: write `(measured <YYYY-MM-DD>, <check and result>)`.
- The route row says the act works on this surface, so it is not the owner's. The refusal names the row and the route. Do the act through that route.
- The route id is in no row of the route rows file (the refusal names the id): cite an id the file holds, or name a tool refused this session in backticks.

### Refusal guard (any reply)

Text: `refusal_reason`. Decision `refusals-reach-the-owner` (a refused tool reaches the owner).

- Add an Input Needed line "allow `<tool_name>`?" for each tool. Put the tool's name in place of `<tool_name>`.
- Add one file in the repo's notes folder (`docs/notes/` here) that names the tool.
- Or, if the refusal was right, write "`<tool_name>`: refusal was right" on one line, with the tool's full name in place of the placeholder.
- A built-in tool, such as Edit or Bash, goes in backticks. An MCP tool goes by its full name.

### Past-ruling guard (any reply with a question)

Text: `past_ruling_text` in `hooks/question_form.py`, wrapped by `RELAY_RULE_REASON` on the Stop path. Rule `past-ruling` (a question that a past ruling may decide).

- The refusal never says a ruling settles a question. It gives the ruling id, its time (the ruling's own date from the listed line; `time unknown` when there is none), one quoted sentence of what the ruling decides (read by code from the listed line, cut at 240 characters; left out when the line has none), the words "may be stale", and the remedy line. None of the judge's words reach a past-ruling refusal that cites a listed ruling; the judge's reason is read only for the ids it cites. A judge reply that is not JSON gives a code-written error with none of its words; an item-8 answer that names no listed ruling and marks item 8 (an `item` of 8, `"8"` or 8.0, or, with no `item` from 1 to 8, a reason that opens with `8.`, `8:`, `8)` or `Item 8`) gives a code-written refusal that tells the session to name the ruling or send the question again as it is. Debt `judge-dash-order-passes` holds the one path that still carries them. Each question is judged on its own `Based on (ruling)` lines, so a question that names the cited ruling passes and its neighbours do not. The code labels the question units Q1, Q2, ... in the text the judge reads. The judge's answer lists the labels a ruling covers (`questions`) and the item it judges (`item`). A valid list narrows the refusal to the units it names; a unit a valid list omits passes, so the judge's recall decides which covered units are caught. A missing, empty or bad list narrows nothing (a bad list is one that is not a list, or holds a label that names no unit): every unit that lacks the ruling is refused, and the text says "one of the questions". With a list, the refusal names the one refused unit by its label and first eight words, as `Q2 ("first eight words...")`, or says "one of the questions" when more than one is refused. A reply with one question says "this question".
- The refusal never tells the session to take a pick or to drop the question.
- A question passes when its `Based on (ruling): <id>` line names the ruling the refusal cites, by its full id or its bare slug (the id's last part, after the last `/` or after `ruled:`). A Based on (ruling) line passes only its own question, also when that question has no question mark. Code reads that line (`question_form.named_rulings`) on both paths: the Stop check (`lint/report_guard.py`) and the check before a question box or page write (`hooks/call_judge.py`). The model judges first; the code allow then overrides its refusal. The judge's list only narrows which unnamed units are refused; a unit whose own Based on (ruling) line names the ruling passes whatever the list says. A mention of the id anywhere else in the text does not pass.
- The remedy line reads `Based on (ruling): <id> (<time>), may be stale: <why>`.
- The Stop-path refusal appends one `guard.log` line, rule `past-ruling`, with the session id. Cost: at most one line per refusal, no new file, no process. Reader: the guard cull (the `guard_log_report` script in `lint/`).
- Control: a question with no `Based on (ruling)` line that names the cited ruling is refused when the judge cites the ruling and its list is missing, empty, bad or names the question; a rewrite that keeps it is refused again.
- Owner, 10:36 and 10:42 CST 2026-11-24, on the refusal's wording: "forbids is too strong a word". The refusal says the ruling may be stale, and gives the way to ask anyway: a `Based on (ruling)` line that names the ruling.
- Incident, 22:31 CST 2026-11-24: a session dropped five owner questions after a refusal that gave only a ruling id.
- Owner, 2026-11-25 10:02 CST, on the merged change that makes it refuse with "may be stale" and a remedy line: "perfect yes the goal was to get the model to just ponder for a moment longer this is great". The guard stays a refusal, and refuses again on a rewrite that keeps the question. The option "note only" is closed.

### Unvetted guard (any reply with a question)

Text: `UNVETTED_REASON`. Rule `past-ruling`, when the check cannot run.

- Add the line `Unvetted: <why it could not be checked>` to the question, in the reply, and send it again.
- The refusal gives the why. It may name unreadable sources, a model error or timeout, a cited record that was not in the list, or an error in the check.
- The check runs first every time. The Unvetted line decides only when the check cannot run.

### Question-keys guard (two questions in one reply, or since the owner's last message)

Text: `KEYS_REASON`. Rule `question-keys` (two questions cannot share an option key).

- Give each question its own keys. For example, 1a and 1b for the first question, 2a and 2b for the second.
- Send the questions again.
- The same key, the same option text and the same question, reworded or not, is one question sent again. It is not a clash.

### Triage hold (triage sessions, any reply)

Text: `HOLD_REASON`. Decision `session-tiers` (the duties of the triage session, the standing session that writes the roadmap).

- Dispose of each stalled step that the refusal names: resume it, pause it, or mark it done.
- Rebuild the roadmap. Then end.
- Or name the steps under Input Needed to escalate them to the owner.
- A Stop after this refusal is released once Input Needed names every stalled step. An owner override also lifts it.

### Cite-gloss guard (landed turns)

Text: inline, in `plain_form_reasons`. Rule `speak-cite-id-plus-gloss` (an id carries a plain name on first use).

- An id appears with no short gloss: a record id like `D12`, a `#N` of 3 to 5 digits, or a session ref like `s02747:941`. Write the id, then a few plain words that say what it is, like "D12, short titles for records" or "#2015, check-tail filter".
- For a `#N` or a session ref, two words that start with a letter must follow the id. "(env -vC, want ask)" is no gloss, and neither is "#2015's own rows".
- A `#N` needs no gloss right after "PR", "PRs", "pull request", "issue", "commit", "by" or "via", or anywhere in the Done item, where a PR is cited as `#N`.
- "in #N" passes only after a listed past participle, like "built in #1300", which the mistake guard asks for. "Rows in #1300" still needs a gloss. `PR_WORD_BEFORE_RE` holds the list.

### Time guard (landed turns)

Text: `PLAIN_TIME_REASON`. Rule `style-time-central-24h` (times are US Central, 24-hour, with the zone).

- A clock time carries UTC, GMT or a trailing Z, like "20:34:33 UTC". Give the time in US Central on the 24-hour clock with CST or CDT, like "14:34 CST". Read it with `~/.claude/bin/now-central`.
- Times in code spans, fences and URLs are not checked. "UTC-06:00", an offset, is no time.

### Contradiction guard (landed turns)

Text: `PLAIN_CONTRADICTION_REASON`. Rule `output-bring-decisions-as-question` (a choice for the owner is a question with options).

- Deviations says "Contradiction:", "Contradiction —" (a dash), or "pick neither" or "choose neither" in any tense, like "picked neither" or "chose neither". Input Needed holds no question: no sentence ending in "?" and no pick with options.
- "Contradiction: resolved", "Contradiction: settled", "Contradiction: none" and "No contradiction:" claim no open choice, so they pass. "Contradiction: none of" is still a claim.
- Add the question to Input Needed, with options and a recommendation, or drop the Contradiction line from Deviations.

### Page-path guard (any reply)

Text: `HASSIO_REASON`. Home Assistant app pages are `/<app slug>` now, so a `/hassio/...` page path opens nothing the owner reaches.

- The reply names `/hassio/...`, bare or inside a URL, like `/hassio/ingress/core_configurator` or `/hassio/addon/core_configurator`. Name the page as `/<app slug>` instead.
- `/api/hassio/...` is the supervisor API and passes. Paths in code spans, fences and question lines are not checked.

### Hand-off placeholder guard (any reply)

Text: `PLACEHOLDER_REASON`. Rule `style-hand-off-runs-as-is` (a handed block runs as it stands). The detector is `question_form.command_placeholder`, the one home the page's `command` also reads.

- A fenced bash, sh, zsh, powershell, pwsh, ps1 or shell block outside the report blockquote holds an unfilled token: `/dev/sdX` with an optional digit, an angle-bracket word like `<branch>`, a word starting `YOUR_` or `your-`, `REPLACE_ME`, `CHANGEME`, or a standalone `xxx` or `XXX`. Look the value up and put it in the block, or ask the owner for it in Input Needed.
- A heredoc body that is data (a file written with `cat > f <<'EOF'`) is not read; a body that a shell runs is. An angle-bracket word passes when its name is a known HTML or XML tag (`KNOWN_MARKUP_TAGS`: `br`, `title`, `div`, `html`, `body`, `head`, `p`, `b`, `i`, `a`, `span`, `dict`, `key`, `string`, `array`, `plist`, `true`, `false`, `integer`, `real`, `data`, `date`) or is a closing tag like `</b>`, so `sed 's/<br>//g'` passes; any other angle word counts, quoted or not (`cd "<repo>"` is refused). A comment (`#` to the end of its line, outside quotes, at line start or after whitespace) is not read. Redirects, `$VAR` and `${VAR}`, all-caps env vars, `/dev/sda1`, regex alternation, URL queries, git ranges and `xxx` inside a longer word pass.

### Search-claim guard (any reply)

Text: `SEARCH_CLAIM_REASON`. Decision `search-claim-matches-search` (a Sheet check line must rest on a search that ran). The reason lists each line that rests on no search.

- Run the search over the places the line names: a Grep or a shell grep whose pattern holds each word of the line's terms, over the open sheet file itself: `git show <ref>:ledger/<repo>-open-work.md | grep -n <words>`, a `git grep` with that file as its pathspec, or a Grep or Read of that file. A ledger word in another path or another segment of the command does not count. Then post the line again in a correction. A line that says none needs `bin/item-search <words>` instead: its last line `0 hits in <stores> for <words>`, with the sheet among the stores, backs the none. A grep that exits 1 backs no none.
- For a none asked of the owner, such as "the repo has no merge queue", the correction carries a `Sheet check: <term> -> none` line that rests on that search. For a none "in any state" of PRs, also run the PR search over every state (`gh api -X GET search/issues` with `is:pr` and no state term).
- A line inside a fence, a blockquote with no report label, a template line with `<placeholders>` and a line that does not start its row are not checked.

### Search-claim guard (a send)

Text: `SEARCH_CLAIM_REASON` in `hooks/guard_search_claim.py`. Decision `search-claim-matches-search`. The reason lists each Sheet check line that rests on no search. It is a send-time refusal, so it names no reply and no correction.

- Run the search first, as under the reply form above: a Grep or a shell grep whose pattern holds each word of the line's terms, over the open sheet file itself. Then send the message again. A line that says none needs `bin/item-search <words>` instead: its last line `0 hits in <stores> for <words>`, with the sheet among the stores, backs the none. A grep that exits 1 backs no none. A search a lane ran and relayed does not count.
- The reason names no branch to check out and no target of the refused act.

### Check-before-add guard (a gripe)

Text: `GRIPE_REASON` in `hooks/guard_search_claim.py`. Decision `check-before-add`. The reason lists what is missing: a stated `Check: new`, `Check: fits <id>` or `Check: changes <id>` on the added gripe, or an item-search this session whose stores line names the sheet.

- Run `bin/item-search --in <the sheet being edited> <words of the gripe>`, read the hits, add one of the three marks to the gripe's line, and make the edit again.
- The reason names no path and no target of the refused act.

### One-line relay guard (rule `output-tracking-turn-one-line`; an unlanded turn that began with a relay frame)

Text: `RELAY_ONE_LINE_REASON`. The turn landed nothing, and the reply runs more than one non-blank line. A relay frame is a peer note, or a frame from `MACHINE_TAGS` or `NOTICE_FRAMES` (`hooks/shared_names.py`) that `NOT_ONE_LINE_HEADS` (`lint/report_guard.py`) does not name. A tag added to either list counts with no edit to the check.

- Reply with one line. The check passes a reply that holds a question for the owner (an Input Needed item or a line ending in `?`) or a word that reports something broken (`RELAY_BROKEN_RE`). It also passes a turn that landed something. The report rules judge that turn instead.
- The reason names no act and no target. A message the owner typed is never judged.
- Out of scope, never judged: a turn that a `<ci-monitor-event>` frame or a `<system-reminder>` block with no frame after it began (`NOT_ONE_LINE_HEADS`, lint/report_guard.py). A ci-monitor-event stays free (owner, 2026-12-17 13:43 CST); it asks for a fix. The ci-monitor case is pinned by `test_rl_green_ci_monitor_event_turn_long_reply_passes` (lint/test_report_guard_relay.py); no test pins the `<system-reminder>` case. A `<system-reminder>` is the harness's wrapper and no notice.
- "Broken" is the word list `RELAY_BROKEN_RE`, not a reading of the reply: a miss lets a long reply through.
- An AskUserQuestion box does not exempt the turn. Only the reply's own text counts (an Input Needed item or a line ending in `?`). Making the box exempt would be a new check on the turn's tool calls; the owner has not asked for it.
- A message queued while the session ran (a `queued_command` attachment) counts as a message here. The owner's queued prompt makes the turn the owner's. A queued peer note or notice whose frame the check judges begins a relay turn. A queued notice or peer note begins a turn only when it follows an assistant's closing reply. One that arrives between two tool calls (the last assistant or user record before it holds a tool call or a tool result) joins the turn it arrives in, so a merge shown before it is not lost. The owner's queued prompt always begins a turn. A Stop hook's feedback record (`is_stop_feedback`, lint/_transcript.py) begins no turn, in the Stop hook's landing read too: a merge shown before a refused reply still lands the turn its corrected reply answers. The merge tool's call is read as the launcher reads it: its `--dev` flag (`MERGE_DEV_FLAG`, hooks/shared_names.py) is stripped first, as `_merge_tool_pr` does (lint/report_guard.py). Only this check and the merge read below count a queued message; the other turn readers keep their reading (`last_incoming_index` in lint/_transcript.py, parameters `queued` and `after_reply`; only `_stop_hook` in lint/report_guard.py passes them).
- A pure lane (a transcript whose input is peer messages alone) is judged like any relay turn.
- When a tool result shows a merge, the merge lands the turn that first shows it. This holds for a turn the owner started as well as a relay turn: a turn that lands a merge ends with the report whoever started it (rule `output-landing-turn-ends-with-report`; `turn_landed`, `_merge_firsts`). The turn is the one the last message began, an owner's queued prompt included. A result shows this session's own pull request merged when it holds the merge tool's merged-by-the-queue or merged-as line for the pull request the call named: a foreground run, or a Bash read of the output file of a run that went to the background. A read through the Read tool is not seen. A run went to the background when its start result says `Output is being written to: <file>`, whether the call typed `run_in_background` or the app moved it there when a message arrived. The read names the file by its whole path, or by its bare name with its whole folder named too, or by the task id of the output file as a word of its own (a loop over ids, or a brace list, with the result showing the merged line); a longer path or folder that starts or ends with the name is another file. The pull request of a merge call is the one the merge tool's own parser reads, so the value of a flag (`--session 7`) is no pull request, and a call the parser refuses merges nothing. A call that names the pull request by a shell variable (`merge $N --confirm`) lands the pull request that its own merged line names. That merged line starts a line, after at most what a read tool adds: the Read tool's line number and tab, `grep`'s `file:` and `N:` (`SHOWN_LINE_PREFIX`). A `gh pr view` or `gh api .../pulls/N` read of a pull request this session ran the merge tool on or created (the `gh` create, or the GitHub MCP tool) that says it is merged counts too. An error result still counts. The first turn that shows a pull request merged lands; a later showing of the same number lands nothing. An enqueue line, another session's pull request, and an agent's report show no landing. Not read: a `gh pr view` printed as text, a merge shown only through the TaskOutput tool, a Monitor event, a shell redirect of the merge run (`> file`), a read that names the file by its bare name after a `cd` that is relative or does not name its whole folder, a read of a file by a path built from a variable that names no task id, and a read of the output of a background command that is not the merge run (a `grep` of another run's output file).

### Quiet-report guard (rule `output-quiet-report-mark`; any reply that opens with the quiet-report mark)

Text: `QUIET_MARK_REASON`. The reply opens with `QUIET_REPORT_MARK` (`hooks/shared_names.py`), and the turn landed something, the reply holds a broken word (`RELAY_BROKEN_RE`), a question or an Input Needed item, or it runs past one non-blank line. The parent's hook drops a wake whose every report opens with the mark, so a marked reply that needs the parent would be lost (decision `start-checks-after-call`, "Quiet child reports").

- Reply without the mark, or cut the reply to one clean line. A rewrite (`stop_hook_active`) is checked again.
- The reason names no act and no target. The mark is no proof that the parent has nothing to do: no check judges that, and a miss in the broken-word list lets a marked reply through.

### page-call-unlisted (any reply, a rewrite too)

Text: the `owner_line` in `unlisted_page_call_problem`. A page database write ran under a tool name that `settings.json` does not list, so no check judged it before the call (decision `page-call-one-form`).

- Send the same write again with `db_write`, which every page check judges. A write of the same documents by a listed name clears the refusal.
- Then add the tool's name to `PAGE_HOOK_TOOLS` (`hooks/shared_names.py`) and to the matchers in `settings.json`, or report the name to the claude-settings repo.
- Each write is refused once: the next Stop reads only the calls made after the refusal.

### Mail receipt guard (every turn that sent a mail)

Text: inline, in `mail_claim_problem`. Rule: decision `session-messages`, "Receipt".

- Run `mail status <id>` and claim the mail arrived only when it prints `taken`; else say `sent, not yet received` in that sentence.

### Mail answer guard (every turn that took a mail request)

Text: inline, in `mail_answer_problem`. Rule: decision `session-messages`, "An owed answer".

- Send `mail send --kind reply --re <id>` to the request's Reply-to. "Not done yet, waiting on X" is an answer.

## Shared tails

- Every refusal, except a notes fix (R14; not built; step `notes-fix-no-owner-line`), opens with the owner line from `owner_line()`, which cites this record, and ends with a closing tag. A refusal from a reply guard then adds the correction line below. The tag names the guard.log rule id of each check that refused, in reason order, each once. This includes a past-ruling refusal and a triage hold (`emit_stop`). So a `guard-outcome` claim typed from it lands in the refusals' own row.
- Correction rule: every refusal of a reply but a missing report ends with one shared line, "Post only the missing or corrected lines. Do not resend the reply." (owner, 2026-11-17 09:30 CST). `report_guard.emit_stop` writes it, so each reply guard that prints through it carries the line, and a new guard needs no work. The correction line is not the owner line, so a session's own notes refusal still carries it, and the notes fix (not built; step `notes-fix-no-owner-line`; see the ruling) drops only the owner line. The owner has read the report before a refusal lands, so a resent report doubles it. A missing report asks for the report itself, and its reply carries every other fix too, so it gets no line.
- The system message notes (`NO_PAGE_NOTE`, the hand-off guard's UNKNOWN lines and the route flags) and the stderr lines are not refusals. They never stop a reply, and they fall outside this record.

Kind: process
Home: lint/report_guard.py
