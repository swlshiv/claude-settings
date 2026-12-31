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

The audit brief names a facts file: what is true now for the PRs, page items, jobs and branches the
handoff names. The facts file outranks the compaction summary and the old handoff for what it lists.
Read it before you rewrite.

After a compaction, also send one Explore agent to audit the handoff, on the first model of the `Explore that audits or judges meaning` row
of decision `agent-model-cap`, with the `Audit:` marker. Print its
brief with the command that the guard's refusal and the Stop block print, which ends in
`--audit-brief --handoff <your handoff path>`. After you read the handoff, the guard refuses a
Bash call until the audit runs, so a refusal gives you the command. Send that brief as it is.
Its first line is `Audit:`, and it names this session's transcript path: a spawn whose brief
lacks the path clears nothing. It reads every message the owner typed since the session began,
from the extract the brief names, and the feedback log. It reads the session transcript from the previous
"This session is being continued" marker to the end (with no earlier marker, from the start),
and compares all of it with the handoff. The brief also points at the handoff lines dropped by earlier rewrites, and the audit lists each one that is still missing. A marker is a `compact_boundary` system record and the
summary that follows it. A line that only quotes the text, such as this prompt in a tool
result, is no marker. The transcript is
`<config dir>/projects/<project>/<session_id>.jsonl`; the session id is in the handoff's
path. It reports three lists with no line limit (owner, 11:20 CST Dec 13, 2026: "no fixed count or time limit may
change a run"), one item per line, each with one backticked
token: MISSING (rulings, facts, work and owner asks that the handoff lacks), STALE
(handoff lines the transcript replaced) and DONE (handoff lines whose work landed on main,
or whose question or feedback id is answered, closed or withdrawn). After the spawn, end your turn: the
guard holds every write, send and merge (a call it knows only reads, the printed helper command, a disk cleanup and a
second `Audit:` spawn still pass) until the agent reports or ends, and its end wakes you. Then rewrite the handoff whole (step 4) from
that report. The rewrite owes no re-read: you wrote the text yourself (owner, 16:34 CST Dec 6, 2026). One agent
per compaction, never per Stop checkpoint.

After that rewrite, the next Stop checks it. Keep each `#N`, `fb-`, `step:` and `lane:` id the old
handoff held, each token the audit lists MISSING, and each job or agent that still runs. A MISSING
token is met only inside a double-quoted span that the old handoff did not already hold when it holds
a space, such as a run of the owner's words, or when the old handoff held it and it is not an id (`#N`,
`fb-`, `step:`, `lane:`, `plan:`, a running job or an agent id). A MISSING id that the old handoff
already held is met only when the new one holds it more times than the old one did. A token may go for three reasons only: the audit lists it DONE or STALE; GitHub shows its pull request merged or
closed (the guard reads that when you write the handoff); or the owner-feedback inbox marks its `fb-`
id closed. A token that none of these frees stays, even when the size limit is tight: summarize text
around it. A pull request this session opened is the exception to the audit's list: only GitHub showing it merged or closed
frees it, and the Stop asks GitHub about each one the handoff does not name. Name one of another
repository as `owner/repo#N` or by its URL. Name each step as `step:<slug>` and each lane as `lane:<slug>`, each with a description of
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
  A rule stated as the owner's, here or in a brief that starts a new session on this work, carries his
  words in double quotes and the date and time he said them. Without both, do not state it as his.
  The kinds and what each means: decision `premise-format`. A fact with no source is
  `assumed`. A premise about starting a lane names the helper `bin/lane-start` and holds no recipe: no
  field list and no tag list, which the helper prints.
- Where things stand: the branch, and the GitHub query for its open PRs and their CI state.
- Work in flight: agents, workflow runs, lanes, steps and servers. Give each server its pid
  and its port. Name each step as `step:<slug>` and each lane as `lane:<slug>`, with a description
  of 4 or more words or a pointer (a file path, `#N` or `page:N`) on the same line. Name each plan
  you work from that sits on the record branch as `plan:<slug>`, with a description of 4 or more words,
  every time you write the handoff (decision `precompact-handoff`, item 20). The slug is the file name
  under `plans/` on that branch, without `.md` and without a slash. A plan only under `~/.claude/plans`
  gets no pointer.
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
above, each with its source; open questions; each open PR or branch, with its
next act; the pid and port of each running server; each `## ` section the marker line above
names, and the owner section above; and each open `[standing]` item's `fb-` id, as a whole
token.

Cut in this order: the history of past review rounds; mid-run CI reads; pace numbers that
another file already holds; anything a tracked record on main already holds. A refused
write is fixed by summarizing more, never by dropping a ruling or an open id. A write that
leaves the file smaller than it is now passes, even while it is still over the limit, so
trim in steps.

Quotes: keep the words token of each MISSING owner ask inside double quotes on its line, so the next
compaction stores it as a quote. Keep each quote of the owner word for word, inside double quotes. It may go only when a list item
under DONE says in words that its work landed, names no other PR number, and has as its first token one that
the old handoff held once, inside that quote. A prose line or a STALE line frees no quote.

Removed lines: a model reads each line your write removes. The guard refuses the write (`handoff-lost-ask`) when a line held an owner ask or ruling that the new text keeps in no wording. Keep what it says, write it as done with its proof, or point to the home that holds it.

Summary lines: a ruling is one line with its home. A PR is `#N` and its next act. A server is its pid and port.

Never copy a state that changes, such as draft, open, queued or green, beside a PR or card number, and never a
branch's current head: read it when you need it. Keep a head that was reviewed or approved, such as the one a
relayed merge yes named.

For a list that has a home (a page collection, a roadmap ref, a git ref or a GitHub query), name the home and never copy the list.

## 5. Check premises

A premise is a statement, not a fact. After a compaction, a /clear or a fork, treat every
premise as a statement, and every fact in the compaction summary as `notes`. Before you act on a
weak or stale premise, check it. Then rewrite its line with the new source and date. The guard rule `handoff-checked-stamp` refuses a changed `Checked` value on a premise you have not read or run a check of since the last compaction, so check before you restamp. When
the check shows it wrong, delete the line or replace it with the true fact and its source.
Keep no "was wrong" note. Fix the wrong fact in any brief, decision or plan that holds it. If
work already rested on it, say so under Deviations in the next report. The way to check each
kind, and which kinds are weak: decision `premise-format`. After a compaction, put two lines under Deviations: `Recovered: <each ruling or fact you recovered, with its source: git, page or digest; items split on ";" outside parentheses>` or `Recovered: none`, and `Handoff gave: <facts the handoff supplied that the summary did not>` or `Handoff gave: none`. Start each line with its label, at line start or after a report label. The report guard (`lint/report_guard.py`) accepts each line in the report and refuses until it lands after the compaction. Triage counts the `Handoff gave:` lines at each roadmap review.

## 6. Update the plan, only when it changed

Look for a named plan file, under `~/.claude/plans` or the repo's own `plans` folder.
Update that plan only when your sources name one, and its state changed since the
prior handoff. Otherwise leave the plan alone.

## 7. Confirm, then continue

Confirm your checkout and your branch before any git write. Then continue the last
task.
