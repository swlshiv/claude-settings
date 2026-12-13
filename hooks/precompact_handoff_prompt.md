# Keep the handoff current

A Stop-hook checkpoint asks you to update the handoff while you still have full context.
After a compaction, the reorient message asks again. Each time, rewrite the whole file.
Never append to it.
Read each time you write from `~/.claude/bin/now-central --full`, never from memory.

## 1. Read the prior handoff first

Read the prior handoff (the file from step 2) before you write anything, when it exists.
It holds the last known state.

## 2. Use the session's own handoff

The reorient message names your handoff file:
`~/.claude/handoffs/<session_id>.md` (under `CLAUDE_CONFIG_DIR` when set).
Use that path. It is per session and
outside git, so sessions on other branches never collide on it. Never keep the handoff
in a scratchpad or a temp folder.

A session that continues an earlier session's work, such as one that shares its config dir, starts from a
copy of that session's handoff: run `~/.claude/bin/handoff-inherit <old_session_id>`. The command reads only
its own `CLAUDE_CONFIG_DIR`, so it finds only a handoff in that dir. The copy drops the old `Checked` stamps:
read the evidence again before you stamp. The two files stay separate, so each session writes only its own
and never the other's. Never link them: Write and Edit
refuse a symlink, and Write breaks a hard link. Keep the `Inherited` line the copy ends with.

A repo's own `HANDOFF.md` or `handoff.md` is a project document. Read it for context.
Change it only in a PR, never as this update.

## 3. Gather your sources

Use the compaction summary above. Read the digest file the reorient message named, when
it named one. Together they cover the work since the handoff's last write.

After a compaction, also send two Explore agents on Sonnet, in one message, to audit the handoff. Print both
briefs with the command that the guard's refusal and the Stop block print, which ends in
`--audit-brief --handoff <your handoff path>`. After you read the handoff, the guard refuses a
Bash call until the audits run, so a refusal gives you the command. It prints brief 1, a divider line, and brief 2.
Send each brief as it is, as its own spawn, with `model` set to `sonnet`. Set `effort` to `high` on the spawn of brief 2.
Each brief's first line is `Audit:`, and each names this session's transcript path: a spawn whose brief lacks the path
clears nothing.
- Agent 1 reads the session transcript from the previous "This session is being continued" marker to the end (with no
  earlier marker, from the start), and compares it with the handoff. A marker is a `compact_boundary` system record and
  the summary that follows it. A line that only quotes the text, such as this prompt in a tool result, is no marker. It
  reports three lists in 40 lines or fewer, one item per line, each with one backticked token: MISSING (rulings, facts
  and work in the transcript that the handoff lacks), STALE (handoff lines the transcript replaced) and DONE (handoff
  lines whose work landed on main, or whose question or feedback id is answered, closed or withdrawn). Its brief also
  points at the handoff lines dropped by earlier rewrites, and it lists each one that is still missing.
- Agent 2 covers the whole session. The helper first runs a script that writes every message the owner typed (mid-turn
  messages and question-box answers included) and every line an earlier handoff version had that this one lacks, and brief
  2 names that file. Agent 2 lists each ask or ruling of his that is not done, answered or withdrawn and is missing, with
  his words, the time and the transcript line, and each promise made to him that is not kept or carried. Same three lists,
  80 lines or fewer, one token per item: a verbatim fragment of his words, or an id.
The transcript is `<config dir>/projects/<project>/<session_id>.jsonl`; the session id is in the handoff's path. The
transcript path is the only one: brief 1 and brief 2 both name it. After the spawns, end your turn: the guard holds every
other call (a Read, the printed helper command, a disk cleanup and a further `Audit:` spawn still pass) until both agents
report or end, and each end wakes you. Send only one of the two and the guard asks for the other. Then rewrite the
handoff whole (step 4) from both reports. The rewrite owes no re-read: you wrote the text yourself (owner, 16:34 CST
Dec 6, 2026). Two agents per compaction, never per Stop checkpoint.

After that rewrite, the next Stop checks it. Keep each `#N`, `fb-`, `step:` and `lane:` id the old
handoff held, each token either audit lists MISSING, each double-quoted line of his words the old handoff held
(whole, never cut or reworded), and each job or agent that ran when you wrote the rewrite. A token may
go for three reasons only: an audit lists it DONE or STALE; GitHub shows its pull request merged or
closed (the guard reads that when you write the handoff); or the owner-feedback inbox marks its `fb-`
id closed. A token that none of these frees stays, even when the size limit is tight: summarize text
around it. When one audit lists a token MISSING and the other lists it DONE, it stays unless the DONE line names the
landing pull request, the closed item or the withdrawal. Name each step as `step:<slug>` and each lane as `lane:<slug>`, each with a description of
4 or more words or a pointer (a file path, `#N` or `page:N`): the guard refuses a line that holds only
the id. Each line needs words or a pointer of its own, or a lead-in line directly above it that ends with
a colon and says what the line lists. For a long list, put the ids on one line with one shared description.

## 4. Rewrite the whole file

Write the file again from the top, with one whole-file write. Never append a block, a
dated line, or a "CURRENT STATE" section below the old ones. Keep only what is true now,
in the fewest words. Drop work that landed on main and text that a later fact replaced.
Git and the transcript keep the history. Never make a dated copy.

The handoff holds these sections, in this order:

- Rulings with NO HOME YET, first: only a ruling whose record is being written now. Name
  the branch that writes it. File every other ruling and task at once, in a decision record,
  a rule, or the repo's todo or debt store. The handoff is never their home.
- Waiting on the owner, under the heading `## Waiting on the owner in this session`: one
  line per thing only the owner can clear in this session, with what it unblocks. List an
  open permission prompt (allow once or always allow) with the exact command or tool it
  holds, a refusal that printed an override line, and a grant that needs his typed words
  here. Name a page item by its number only (its home is the page), and write `none` when
  empty. A coordinator's Stop blocks until each unanswered refused act is named here. Put each
  refused or waiting act in backticks, one line per item, with what it unblocks.
- Goal: one line, the owner's goal in the owner's words, with its source (the owner
  message and its date).
- Working premises: the facts the next steps lean on, at most about 15, under the heading
  `## Working premises`. One line each, in this form:
  `- P1 [ruling|measured|read|notes|assumed] <statement>. Source: <where>. Checked <date or never>.`
  The kinds and what each means: docs/decisions/premise-format.md. A fact with no source is
  `assumed`. A premise about starting a lane names the helper `bin/lane-start` and holds no recipe: no
  field list and no tag list, which the helper prints.
- Where things stand: the branch, the head commit, and the GitHub query for its open PRs and their CI state.
- Work in flight: agents, workflow runs, lanes, steps and servers. Give each server its pid
  and its port. Name each step as `step:<slug>` and each lane as `lane:<slug>`, with a description
  of 4 or more words or a pointer (a file path, `#N` or `page:N`) on the same line.
- Next steps.
- Files and commands: the files and commands that matter.

The marker line below is the one list of the required sections. The guard refuses a write that
drops one, and the Stop hook names one that is missing. Each sits under its own `## ` heading.
"Rulings with NO HOME YET" is conditional and not in the list.

<!-- handoff-sections: Goal | Working premises | Where things stand | Work in flight | Next steps | Files and commands -->

Size. The whole handoff holds at most 10000 estimated tokens: ceil(UTF-8 bytes / 3.5). The
guard refuses a write over that limit, from any writer. Summarize all of the session's
context to fit. Never cut the text at the limit, and never leave out part of the session.
Write each item in the fewest words.

Always keep: the owner's open rulings, each with its home; the goal line above; the premises
above, each with its source; open questions; each open PR or branch, with its head and its
next act; the pid and port of each running server; each `## ` section the marker line above
names, and the owner section above; and each open `[standing]` item's `fb-` id, as a whole
token.

A line that quotes the owner stays in his words: never cut it, shorten it or reword it, until its work has landed or
he has withdrawn it (owner, 16:17 CST Dec 12, 2026). The handoff is the one place his quotes stay. Carry each item
agent 2 found, with his words, the time and the transcript line.

Cut in this order, and never a line that quotes him: the history of past review rounds; mid-run CI reads; pace numbers that
another file already holds; anything a tracked record on main already holds. A refused
write is fixed by summarizing more, never by dropping a ruling or an open id. A write that
leaves the file smaller than it is now passes, even while it is still over the limit, so
trim in steps.

Summary lines: a ruling is one line with its home. A PR is `#N`, its head, and its next
act. A server is its pid and port.

For a list that has a home (a page collection, a roadmap ref, a git ref or a GitHub query), name the home and never copy the list.
A batch runner's merge queue, folds, gos, holds and archive pass have one: `plans/runner-state.json` on the record branch. Write one line, `Runner state: origin/roadmap:plans/runner-state.json, last sent version <N>.`, and no list; the successor reads the file first.

## 5. Check premises

A premise is a statement, not a fact. After a compaction, a /clear or a fork, treat every
premise as a statement, and every fact in the compaction summary as `notes`. Before you act on a
weak or stale premise, check it. Then rewrite its line with the new source and date. The guard rule `handoff-checked-stamp` refuses a changed `Checked` value on a premise you have not read or run a check of since the last compaction, so check before you restamp. When
the check shows it wrong, delete the line or replace it with the true fact and its source.
Keep no "was wrong" note. Fix the wrong fact in any brief, decision or plan that holds it. If
work already rested on it, say so under Deviations in the next report. The way to check each
kind, and which kinds are weak: docs/decisions/premise-format.md. After a compaction, put two lines under Deviations: `Recovered: <each ruling or fact you recovered, with its source: git, page or digest; items split on ";" outside parentheses>` or `Recovered: none`, and `Handoff gave: <facts the handoff supplied that the summary did not>` or `Handoff gave: none`. Start each line with its label, at line start or after a report label. The report guard (`lint/report_guard.py`) accepts each line in the report and refuses until it lands after the compaction. Triage counts the `Handoff gave:` lines at each roadmap review.

## 6. Update the plan, only when it changed

Look for a named plan file, under `~/.claude/plans` or the repo's own `plans` folder.
Update that plan only when your sources name one, and its state changed since the
prior handoff. Otherwise leave the plan alone.

## 7. Confirm, then continue

Confirm your checkout and your branch before any git write. Then continue the last
task.
