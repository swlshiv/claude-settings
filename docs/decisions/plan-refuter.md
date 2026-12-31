# A plan gets a refuter

## The ruling

Owner, 2026-11-06 12:43 CST, waiting-page item 279, pick d. Audit finding: the reviewer reviews
"against the brief you were given" (`agents/reviewer.md`), so a wrong plan passes every review round.
Nothing argued back against a Plan agent.

- After a Plan agent returns, the orchestrator spawns one refuter (`agents/refuter.md`). The
  refuter is a read-only agent on Opus.
- Its brief holds the task brief the planner got and the plan the planner returned, word for word,
  and nothing else. It never holds the planner's reasoning or the orchestrator's view.
- The brief is printed (Mechanism). Owner, 2026-12-11 20:57 CST, waiting-page item 1117, pick b (ruling
  own-1117-b-print-refuter-brief-amend-plan-refuter): "Also print a refuter brief and amend the plan-refuter decision."
- It tries to refute the plan's premises (`premise-format`) and to find a simpler route. It gives one
  verdict: `holds`, `revise` or `refuted`.
- A clash is a `revise` or `refuted` verdict that the orchestrator does not take. A clash goes to the orchestrator first.
  When the clash stakes a rule, money or an act that cannot be undone, it goes to the owner as a question
  (rule `questions-go-to-owner`).
- The verdict goes on the plan record's `Refuter:` line, which names the run: `Refuter: refuter <model>, <date>, <verdict> (run <agent id>)` (decision `plan-needs-refuter`). Lane step-done-needs-check, pending, adds that line.
  This record adds no second line.

## A question gets a refuter

Rule `consult-before-ask`. Before a session asks the owner a question, or takes a pick it would otherwise bring to him, it
asks the consultant when one is reachable, else a refuter (decision `questions-go-to-owner`).

The ask. Owner, 2026-11-25 10:02 CST: that rule, as prose. Owner, 2026-12-07 18:55 CST, to a lane: "did these go through a
pland refute round before being asked to me?" They had not. Owner, 2026-12-17 10:14 CST: "wait this hasn't been landed yet?
land it then?" The last ask is the go for the guard below.

Owner, 2026-12-30 19:48 CST: he wants the whole process done before he sees a question, so his time goes to his pick and
not to finding options. His words: "that whole process done ahead of time" (ruling `own-question-process-done-ahead`,
waiting-page card 1478). The ruling covers every question to him, in the question box and on the page. It rules five points:

- Count real cases before he sees a question.
- Refute and work through every question before he sees it.
- Offer only strong, well thought out options. No options for the sake of options.
- Make what he must decide very clear. Ask far more yes/no questions and combination (multi-tick) questions.
- Split a complex question into several yes/no questions.

Not ruled: the mechanics a session uses to meet the ruling. In this order:

1. Count. When the question rests on how things behave, count real cases (the ruled bullet sets no such limit: counting
   only those questions is this record's pick). A count from a command goes on the card as
   `Based on (measured): <the count, the command it ran, its time and its commit>`. A count read from a file goes on the card as
   `Based on (read): <the count, at path:line, and the commit>`.
2. Keep only options that could be the pick.
3. Shape the question. The form of each card is decision `question-form`.
4. The reader reads the finished question, its options and its lean, word for word, and nothing else, before he sees
   it. The reader is the consultant when one is reachable, else one refuter (rule `consult-before-ask`, first paragraph
   of this section). A refuter runs the model that decision `agent-model-cap` sets. The guard below checks for that run or send.
5. On a `revise` or `refuted` verdict, or a consultant's objection, the session fixes the question or drops it. The
   reader then reads the fixed question before he sees it. A clash goes to the orchestrator, and to the owner when it
   stakes a rule, money or an act that cannot be undone (section "The ruling"). A session that does not take a `revise`
   states the objection on the card as `Refuter objects: <objection>`, inside a labelled line; a question that stakes
   money, a rule or an act that cannot be undone is never dropped on a verdict.
6. Weak options. The reader names each option that could not be the pick and whether a stronger one is missing; either is
   `refuted`. The session then runs planners from opposite ends, a refuter on their plans, blends them, and the reader
   reads the final card. A weak option never reaches him: another round fixes it or it is cut. With one strong option left,
   he gets a yes or no on it, or the session takes it where rule `parallelism-keep-going` allows. Steps 6 and the reader's
   two names are a session pick (triage, 23:39 and 23:45 CST Dec 30, under ruling `own-question-process-done-ahead`), not
   his ruling, save one part: asked about sending him a card with what is still weak stated, he typed "why allow a "what
   is still weak"?" (relayed by triage, 23:45 CST). Cost: all rounds on card 1467 together wrote about 924,000 tokens
   and read about 12 million (waiting-page card 1478, Dec 30); one round is unmeasured.

The lean is the session's recommendation. His pick is his answer.

Practice, not ruled (Sim Manager's pick, not an owner ruling; roadmap step `refuter-runs-guard-on-main`, filed by Triage): a refuter or reviewer runs the guard on main for any premise about that guard's verdict, before it agrees.
Cause: pull request 4394 (closed, archived as `archive/review-record-foreground-ok`) was built on the premise that main refuses a plain `merge --review-record`; nobody ran the guard, and main never did.

The guard. A question with two or more options, asked through the question box, as an Input Needed pick, or written to
the waiting page, reaches the owner only when the session holds one of these. A refuter run counts only when it read this
card: its brief holds the card's Problem sentence (read hooks/question_form.py read_by). The newest run that read the card decides: it backs the card
when its report opens with `holds`, or with `revise` when the card holds a `Refuter objects:` line; never with `refuted` or no
verdict word (read hooks/guard_search_claim.py consult_gap).

- A finished refuter run of the session whose whole brief holds every option label as a phrase, compared folded; a background
  run counts once it has finished. A `Refuter: <agent id>` line names it on the card; in the chat question box the cite sits on
  a labelled line, because the form check refuses a bare line. A cite excuses no option the run never read, and a brief that
  only points at a file backs nothing. A question with no option label rests on its cite.
  A label stands as a phrase when it is set off by punctuation, a line end, `or`, `and`, `vs` (and `either` before it), or an option key (`a)`, `1.`) at a line start: `Yes` is not in "the yes path". A label's own option key is no part of it. (read hooks/question_form.py folded_in)
- A delivered send to the consultant's lease id (`own_session.lease_send_id`), or a mail to it, at that id or at `repo/<owner>-<repo>/consultant`, that `mail status` shows taken (the sender's own take at the role address prints `self-taken` and does not count), which backs every later question of the session (read hooks/guard_search_claim.py consultant_sent).

Exempt: a question with the line `Owner-only: meaning` (what he means) or `Owner-only: test` (a test only he can
run). The reason comes from that list, in `question_form.CONSULT_EXEMPT_REASONS`; a grant is no reason, and free text does
not pass. A write of a waiting-page pick is judged on the writing session's own runs: the page writer's card is the one he reads, so a
lane that relays needs no run of its own (read hooks/call_judge.py review_page_writes, hooks/question_form.py
page_consult_units). A task, a closed item, a `set` of an item added before `CONSULT_FROM`, and a write that leaves the
card's option labels and Problem sentence as origin's record branch holds them are not judged, so a restore or a design
added needs no new run. An update that changes options sends `context` with them. The reply is an ask: a Stop check judges every Input Needed pick (read lint/report_guard.py consult_problem, reply_offers_a_pick), with a box call in its
turn or none, in a repo with a waiting page or with none. It skips a pick its turn relays: a send to the page writer or the parent (read lint/report_guard.py consult_problem)
or a write of the waiting page's items (a repo with no waiting page has no relay by items write). The recipient's ack of that send starts no new turn (read lint/report_guard.py _turn_acks).

The question box refusal tells the session to spawn a refuter, or send to the consultant, with the question, its options and its lean,
word for word, to read the report, to cite the refuter's agent id on a `Refuter:` line, and to ask again. The Stop refusal states facts only
(decision `guard-remedy-not-to-owner`): a run counts when its brief holds the question's Problem sentence and every option label; a question that declares `Owner-only: meaning` or `Owner-only: test` is exempt (read hooks/guard_search_claim.py CONSULT_REMEDY, CONSULT_STOP_FACTS).

Where. The box check is `guard_search_claim.consult_refusal`, called from `hooks/call_judge.py` after the prior-work check.
The Stop check is `report_guard.consult_problem`, beside the Based-on check (read lint/report_guard.py consult_problem). Both read `guard_search_claim.consult_gap` (read hooks/guard_search_claim.py consult_gap), the one
reader of the evidence. The question's own lines (cite, exempt line, option labels) are read in `hooks/question_form.py` (read hooks/question_form.py owner_only_reason, refuter_cites, consult_units).
The box check allows when the transcript is missing or unreadable, with one stderr line: unknown is not clear (read hooks/guard_search_claim.py consult_refusal).

Cost. No long-lived process, file, log or timer. A judged page write of a pick starts one `git show` of its stored copy. Transcript reads: at most one per AskUserQuestion call (read hooks/guard_search_claim.py consult_refusal). A Stop makes at most one shared read for all its checks (read lint/report_guard.py _stop_hook).
Own-record reads: `_turn_acks` reads it in a turn with a peer message and a send to a parent, whatever the refuter check says (read lint/report_guard.py _turn_acks). Lease reads, only when no refuter run backs the question: at most one git read of the consultant lease (read hooks/guard_search_claim.py consult_gap).
In a turn with a send and an unbacked pick, also at most one own-record read for the parent id (read hooks/own_session.py own_parent), one triage lease read (read lint/report_guard.py _triage_send_id), and one read of the extras file for the page writer key (read lint/layout.py page_writer_key). Each git read starts at most one short process (read hooks/own_session.py _lease_rows).

Known gaps. The exempt line is declared by the session; no code checks that the question is the owner's alone (read hooks/question_form.py owner_only_reason). A run
is tied to its card by the Problem sentence and the option labels, so a changed gain or loss passes (read hooks/guard_search_claim.py consult_gap). A card changed by
a `str_replace` or an update of `context` alone is not judged again (read hooks/question_form.py page_consult_units).
A send to the consultant backs every later question of the session, whatever its text: the same weakness (read hooks/guard_search_claim.py consultant_sent). In a repo
with no consultant lease, a refuter counts, and so does a taken mail to the consultant role address (read hooks/guard_search_claim.py consultant_sent). A pick relayed through the page writer is not judged here (read lint/report_guard.py consult_problem). A pick split into
one-option questions, or listed in a one-option box, passes (read hooks/question_form.py consult_units). A write to the waiting page is a relay and skips the Stop check; a repo with no waiting page has no relay by items write (read lint/report_guard.py consult_problem).

## Mechanism

- Role file: `agents/refuter.md`.
- Printer: `skills/project-ops/scripts/brief_from_step.py --role refuter --task-file <task> --plan-file <plan>`.
  It reads no step, so it takes no step slug (a slug given changes nothing), and it refuses the step flags, `--repo`,
  `--ref` and `--topic` among them, with exit 2. It prints `## Task brief` and the task file word for word, `## Plan`
  and the plan file word for word, then the report-cap line and the verdict instruction, and nothing else. A missing
  or empty file exits 1 and prints nothing. No guard judges the printed brief.
- Rule line: `roles-plan-gets-refuter` in the `shiv-stylisms` output style. The role is also in the role list of
  `roles-one-role-per-agent` and the Opus list of `roles-sonnet-is-the-ceiling`.
- Model: the refuter row of decision `agent-model-cap`, the model-per-role table.
- Guard: the Opus spawn guard (`hooks/guard.py`, the standing Opus roles) lets a refuter spawn on its row's model.
  The role name has one home in code, `REFUTER_ROLE` in `hooks/guard_core.py`.
- Check: pending in lane step-done-needs-check. It fails a plan record with no `Refuter:` line.
- Question guard: rule `consult-before-ask`, above.

## Term

Owner, 2026-11-06, waiting-page item 282, pick b (step `debate-glossary-word`, one word for the agent
that argues back): the word is "refuter".

## Known gaps

- The check sees only plan records added in the plans home. Most Plan agent output never becomes a
  record. The rule line covers those, by instruction only.
- Blindness: the printer adds nothing beyond its two files, but it cannot check what they hold. The rest
  is by instruction only: the agent file and the rule line. No hook reads the refuter's brief. Unmeasured.
- The pending check accepts any role on the `Refuter:` line, so an orchestrator's own read would pass.
  Coordinator, 2026-11-06 12:56 CST, pick a: lane step-done-needs-check lands after this one and makes
  the check require the role in `REFUTER_ROLE`.

## Why

Protects: a wrong premise in a plan is caught before a builder builds on it. The reviewer judges the
build against the brief and cannot catch it.

## Cost

One refuter call per plan, on its row's model and effort (unmeasured). The printer starts at most one `python3` process
per refuter, which reads its two files and writes none. No timer, long-lived process or log.

## Done check

`hooks/test_guard.py` and `hooks/test_agent_brief.py` hold the refuter cases, red on the old code.
`skills/project-ops/tests/test_brief_from_step.py` holds the printer's refuter cases.
A refuter runs its row. A reviewer above its row is still refused. The agent brief treats the
refuter as read-only.

The concept of prior work has one home: decision `check-before-add`.

Kind: process
Home: rule:roles-plan-gets-refuter
