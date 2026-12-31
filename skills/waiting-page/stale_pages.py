#!/usr/bin/env python3
"""Name each live waiting page that is behind skills/waiting-page/page.html (skill waiting-page).

    python3 ~/.claude/skills/waiting-page/stale_pages.py <fetched-dir> [<repo root> ...]

A script cannot call the Artifact tool, so the session fetches first. For each page in the list
(lint/layout.py `live_pages`: every link of the waiting-page entry in each repo's extras file, else its old
`waiting-page` key; with no root given, the claude-settings checkout and every sibling folder of it that has one), the session reads
the page with Artifact `read` and saves the text to <fetched-dir>/<artifact id>.html. A page it
could not read gets an empty file <artifact id>.unreadable instead. A page that Artifact read
reports as not found, and that this account's Artifact list (scope all) holds no id for, gets an empty
<artifact id>.notfound. A page with no file is unknown too.

Verdict, one line per page, then a total line:
  current  the fetched page holds page.html (white space, the designData mockups, the roadmap block and the document <title> text ignored)
  behind   the fetched page differs: republish it (skill waiting-page, "Update a repo's pages")
  unknown  the page was not read: another account, a missing file, an empty file, an .unreadable marker
  other-account  a link with no fetched .html (a marker or no file), while another link of the same repo has one (an empty
           file counts as fetched, so it stays unknown): the repo is judged by its read link, so this link is listed with its URL, gets no re-file line and does not count against the exit code
  not-found  the page has a .notfound marker: not found from this account (deleted, or another account's).
           The line says to re-file the repo's items on the claude-settings waiting page: the URL recorded in the
           extras file of the claude-settings checkout that holds this script, not fetched. That target reads
           "the claude-settings waiting page is unknown" when the checkout has no page, its extras file cannot be
           read, or its page has a .notfound or .unreadable marker in <fetched-dir> (so a not-found page that is
           the claude-settings page names no target). The check never repoints a page. The line and the target
           appear only for a repo none of whose links was read.
The total line reads `waiting pages: N current, N behind, N unknown, N not-found`, with `, N other-account` added when N is above 0.
A read page whose roadmap block holds only white space (no build baked it) gets one more line,
`roadmap block: empty on <owner> page (bake it: skill waiting-page, "Update the roadmap block")`, in both modes
(page mode says `this page`), and the run exits 1; the verdict word and the total line stay. A block baked with null data is not empty.
Exit 0 only when every page this run could read is current and holds no empty roadmap block. A behind, unknown or not-found page exits 1: an unread page is never
counted current. An other-account link is not one of them. A host wrapper is tolerated, in both modes: the template must appear inside the
page. The text before it may hold only a document skeleton (doctype, html, head, meta, title and
body tags, white space) and style elements inside the leading head, before body opens. The text
after it may hold only closing body and html tags and white space. Any other text or code around
it makes the page behind, a style or script after body opens too. Batch mode reads page.html
beside this script, and needs no hooks/ folder.

Single-page mode (the writer, at each wake and before each republish):

    python3 ~/.claude/skills/waiting-page/stale_pages.py --page <fetched.html> [--write <out.html>] [--main <page.html>] [--items <file|folder>] [--answers <file|folder>] [--asks <file|folder>]

One verdict line names the template source: `origin/main <short sha>` or the --main path. Exit 0
current, 1 behind, 2 unknown. Unknown: the file is missing or empty, it holds no designData block
or more than one, main's page.html cannot be read, or --write fails. --write, on current or behind,
saves main's page with the live designData and roadmap blocks kept (splice.carry); unknown writes nothing. The template is
--main; else page.html at origin/main of the checkout that holds this script, else of the checkout
the `@<path>` line in ~/.claude/CLAUDE.md names. With neither, or with no hooks/_nowindow.py to
start git, the verdict is unknown: the installed copy never stands in for main.
--items names the items the session saved with `ArtifactData list items`: a JSON list file (bare data objects, or {id, data} entries), or the folder of
<id>.json files that call saves. A folder without the .complete marker reads every wait `unknown`, with no gh call.
--items needs hooks/_nowindow.py to start gh; without it every wait reads `unknown`. A `run` or `pr` is a whole
number above zero, or a string of digits with no leading zero; anything else reads `unknown`. For each open item (status not `closed`) with a `waits` field, `{repo, run}`
or `{repo, pr}`, one gh call runs through the program named by WAITING_PAGE_GH (default `gh`):
`run view <id> --repo <repo> --json status,conclusion` or `pr view <n> --repo <repo> --json state,mergedAt`.
Each such item prints one line after the verdict line, `wait: item <n> (<what>): <word> (<detail>)`. An open item with a
non-empty string `lane` and a `lastAnswer` object but no `waits` prints `wait: item <n> (lane <slug>): waiting (answered <lastAnswer.at>)`
(`answered at unknown` when `at` is missing or not a string) instead: a routed answer whose receiver has not reported the act done. It starts no gh process and does not count against WAIT_CAP.
An item with `waits` keeps its one line. The word is
`ended` (the run completed with any conclusion; the PR merged; the PR closed unmerged, which its line says),
`waiting` (the run or PR is still going), or `unknown` (gh missing, non-zero, timed out, not JSON, or a
malformed `waits`; also an item past the WAIT_CAP-th call, which is not asked). The exit code stays the page verdict's.
--answers, with --items, names the answers the session saved with `ArtifactData list answers`, in the same two shapes, read by the same
loader (a list entry names its item in `item`, or is {"id", "data"}; a folder doc by its file name). After the wait and lane lines, one line per open or closed item,
in item order, whose answer is still kept: `kept-answer: item <n> (<id>) is closed and answers/<id> is kept`, then the remedy (delete
the answer; a routed item stays closed). A closed item with `waits` prints `kept-answer: item <n> (<id>) is closed with waits and
answers/<id> is kept`, then the remedy: when its wait has ended, drop `waits` and delete the answer; no gh call. An open item whose kept answer is older than its `added` (reopened or reworded, record left) prints `kept-answer: item <n> (<id>) is open and answers/<id> is older than its added`, then the remedy: re-read the answer, route it if new, then delete it. An open item with no `waits` key, not routed, whose saved answer asks something back (a `none` pick with a note, or a task note with `done` not true) and whose reply text is newer than the answer's `at` (or has no `replied`) prints `kept-answer: item <n> (<id>) is open and its reply is newer than answers/<id>`, then the remedy: delete it in the same batch as the reply. These lines come before the closed items' lines. Never named: an open item whose answer is not older than its `added` and whose reply is not newer (awaiting filing), an item with no status,
a closed item with a `lane` and a `lastAnswer` (routed: its answer stays until the done report), an item with `arbiter` true, a park answer (`park.<id>`, `parked: true` or `act: "park"`), an answer with no item. An unreadable file, a folder without the marker,
unreadable items, an items folder without the marker, or --answers without --items print one `kept-answer: unknown (...)` line, with no other kept-answer line.
The folder loader is export_page.docs_in, the one home of reading that folder.
Ask lines, one judge (ask_lines) for --asks, --unread and --store: one line per ask with no `reply` (a string with a
non-blank character), whatever else it holds, oldest `at` first: `ask-unread <id> (asked <at>)`, or
`ask-unanswered <id> (read <read>, asked <at>)` when it has a `read`. `?` stands for a missing `at`. The `text` is never
printed.
--asks, with --items, names the asks the session saved with `ArtifactData list asks`, in the same two shapes, read as
--answers is. Its ask lines come last and leave the exit code. An unreadable file, a folder without the marker or an ask
that is not an object prints an `ask: unknown (...)` line, as does --asks without --items. --answers with no --asks
prints `ask: unknown (--asks not given, so no ask was checked)`.
With --items and the env ROADMAP_STEPS_FOLDER naming the record's roadmap/data/steps folder (no CLI flag), an open item whose `home` reads `step <id>` (the keyword in any case) or is a bare <id>
names a step whose status is done, dropped or done-obsolete prints `found-false: item <n> (<id>): ...` after the other lines. A folded step waits on purpose, so it is never flagged.
A bare id may also be a decision or debt id, so its line adds "if <id> is a decision or debt id, leave it open". The line names the home, its
status and the close (status closed, closed, replied, reply); the item is moot, so the owner is never asked. Unset, the check does nothing; an unreadable folder prints
one `found-false: unknown (...)` line. The exit code stays the verdict's.
The same env gates `home-not-step item <n> (<id>): ...`, one line per open decision or task (an arbiter ruling and a closed item never) whose `home` names no step of the
folder: an empty or missing home, prose, a missing step, or a decision, debt or todo id; an item added before HOME_CUTOFF (hooks/question_form.py) is legacy and never flagged. A home names a step as `step <id>` (the keyword in any case) or a bare <id>, alone or as one
part of a home split on `;` or `,` (home_names_step). The line says to file the step first. An item whose `repo` is not the repo of the checkout that holds the folder (its origin, question_form._page_repo) names a step of that repo's roadmap and is judged by neither the found-false nor the home-not-step line; a checkout with no origin judges every item. Unset, no home is flagged: a repo with no roadmap homes an item on a record.
Session-start mode, run by hooks/session_start.sh in a repo whose extras name a waiting page:

    python3 ~/.claude/skills/waiting-page/stale_pages.py --session-line <repo toplevel> [--main-checkout <dir>]

Two stamps hold main's page.html blob sha at the last publish: the page-built stamp roadmap/data/meta/page-built.json on
the record branch of the repo (JSON {"blob", "at"}; triage writes it at each republish; the format is at RECORD_PATH below), and
the local stamp an allowed publish wrote (<git common dir>/waiting-page-built). It prints nothing when either stamp equals
main's blob sha, and the behind line when at least one stamp exists and none equals it. A missing or unreadable page-built
stamp (no branch, no file, no parse, no 40-hex blob) leaves the local stamp alone: behind when it differs from main's blob,
silent when equal. With no stamp at all and the page's url known, it prints the freshness-unknown line
(FRESHNESS_UNKNOWN_LINE: `waiting page <url>: freshness unknown, no page-built stamp`). With a stamp and main unreadable, or a repo
with no page in its extras, it prints nothing. It always exits 0. One python process and at most two read-only git
processes: `git show` of the record in the repo, and the read of main's page.html in the claude-settings clone (two repos, so
one process cannot read both).

Parked mode, run by the writer at each wake when meta/page.parked is not empty (SKILL.md, "Route and close"):

    python3 ~/.claude/skills/waiting-page/stale_pages.py --parked <dir> [--now <iso>]

<dir> holds three files the session saved from the store: meta.json (the data of meta/page), items.json and
answers.json (a list of {"id", "data"} entries each). One line per stale thing, then exit 1:
`parked-open <id>` for a parked entry whose item is open (status other than closed, as the page reads it),
and `park-answer-old <key>` for a park answer (answers/park.<id>, or answers/<item id> with act park) whose `at` is
more than 10 minutes before --now (default: the clock). With none, `parked: clean` and exit 0. A missing or unreadable
file, a file of the wrong shape (meta not an object, items or answers not a list), or a park answer with no readable
`at` prints an `unknown:` line and exits 2.
A park closes its item, so a parked entry whose item is closed or missing gets at most one signal line,
`parked-<signal> <id>` (decision lucidity-design); an entry whose item is open gets only `parked-open`:
`parked-swallowed`, its `step` is done, dropped, done-obsolete or has no file; else `parked-undated`, it has no `at`;
else `parked-pressing`, its step's `updatedAt` is later than `at`. Age alone gives no signal. The steps are read from
the env ROADMAP_STEPS_FOLDER. When it is unset, or the folder holds no step file, an entry that names a step prints
`parked-undated` with no `at`, else an `unknown:` line. A steps folder, step file or time that cannot be read prints an
`unknown:` line. So does a step folder reader (lint/ruled_store.py) that cannot be loaded, here and in --unread; --items says so on stderr.
Cost: one python process, reads 3 files (plus the step files with ROADMAP_STEPS_FOLDER), writes none, starts no git, no timer.

Store mode, for a repo whose page moved to the hosted page: its store is the folder waiting/ on the record branch.

    python3 ~/.claude/skills/waiting-page/stale_pages.py --store <waiting folder>

The folder holds bare docs at <collection>/<doc id>.json, with no .complete marker. One run prints the lines of --items
with --answers, of --unread (the ask lines included) and of --parked (the same judges, the same words, the env ROADMAP_STEPS_FOLDER included), with
no page verdict, then `next item number: <n>`, one above the highest `n` of items/. An item whose `n` is not a whole number
prints one `unknown:` line naming it, and no next number is printed. A `woke` in meta/page is ignored, so
it hides no answer: an answer is unread until a receipt reads it. A missing collection folder is empty. A missing store
folder, a folder with no meta/page.json, or a doc that is not one JSON object prints one `unknown:` line and exits 2, with no other line. Else exit 2 with any
`unknown:` line, 1 with any other line to act on, 0 with none. No git start and no network beyond the gh calls of `waits`,
except the origin read of a set step folder, as --items.

Unread mode, run by the writer at a comment wake, never at turn start (SKILL.md, "Read the answers").
The writer writes `woke` at the end of each turn start and each comment wake, as one `ArtifactData update meta/page`
per wake that carries only `woke` (ISO UTC with a trailing Z). It writes none while the stale-pages check prints
`unknown:`, and none until a `--unread` run has passed in its session.

    python3 ~/.claude/skills/waiting-page/stale_pages.py --unread <dir>

<dir> holds five files the session saved from the store: meta.json (the data of meta/page, an object), items.json,
answers.json, receipts.json and asks.json (a list of {"id", "data"} entries each). One line per item answer the writer has not
read back, in answers.json order, then exit 1:
`answer-unread <id> (item <n>, owner <owner>, answered <at>, before wake <woke>)`
(`?` for a missing n or owner). An answer is listed when it is an item answer (not `park.<id>`, `parked: true` or
act `park`), its item exists (open, or closed with the answer kept), its `at` is earlier than meta `woke` (the
writer's previous wake) and no receipt with the answer's id has a `read` at or after `at`. A receipt with only `filed`
does not clear it (the check reads `read` only, never `filed`). With no `woke` (absent or null) every answer with
no such receipt is listed, and the last field reads `before wake: none recorded`. With none listed,
`unread: clean` and exit 0. A missing or unreadable file, a file of the wrong shape (meta not an object, the others
not a list), an unreadable `woke`, an answer with no readable `at`
or a compared receipt with no readable `read` prints an `unknown:` line and exits 2.
The mode reads no clock and has no time bound: what it lists depends on the saved files alone. `woke` is the writer's
own optional field in meta/page. The incident: an answer that sat unread 10.5 h (owner's report).
When an item answer holds a written note (carries_note) or a follow-up's message, no receipt has a `read` at or after
the owner last wrote and the item has not settled it (settled_note), whatever the wake, the run prints one line, last before any unknown line: `fan-out: <count> unread written note(s), items <n>, ...`, then how to hand those notes to
agents (FAN_OUT_LINE). That line alone also exits 1.
A listed answer on an item with a non-empty `lane` ends its parentheses with `, lane <slug>`, so the wake can message that lane.
An answer already routed is not listed: its item has a non-empty `lane` and a `lastAnswer.at` equal to the answer's `at` (the busy-lane path), and a receipt with a `read` at or after the answer's `at` exists (the routing session writes it at routing time). A routed answer with no such receipt is listed as usual.
Two more lines, after the answer lines and before the delivery lines:
`answer-needs-reply <id> (item <n>, owner <owner>, answered <at>)` for an item answer that asks something back (asks_back: a decision's
`choice` `none`, a task note whose `done` is not true, or a follow-up (`followup` true), each with a `note` that is not blank), when
the item has no `reply` with text and a `replied` later than when the owner last asked: the answer's `at`, and for a follow-up the latest
of its `messages` (read or unread, whatever the wake). For a follow-up it also prints, whatever `replied` says, when a message is newer than
every time in the item's `lastAnswer` (its `at` and `messages`): that record holds what the writer read, so it replied without it. A `replied` that is
not an ISO time, with a `reply` text, is unknown. On an item with `waits`, `replied` is not trusted, since a wait moves it too: the line clears once a receipt for the answer has a `read` at or after the answer's `at`.
`lane-missing <id> (item <n>, owner <owner>)` for an open item with `holdsLane` true and no `lane` text, whatever its `waits` and with or without `holds` text.
An item with `holds` alone (a merge or PR wait) never gets it, and neither does a closed item.
Write `read` and `filed` as ISO UTC with a trailing Z: a time with no zone is read in the host's zone.
Delivery by step, only with the env ROADMAP_STEPS_FOLDER naming the record's roadmap/data/steps folder (no CLI flag). The receiver of
an answer is each step its item's `home` names (home_step_names), and the address is that step file's `lane`, never the item's `lane`.
An item whose `repo` is not the repo of the checkout that holds the folder gets neither line, and so does a step with no file or no `lane`.
`notify-step-lane <addr> (item <n>, <id>, step <step>)`: an item answer with no receipt `read` at or after its `at` and no recorded send
to <addr>, whatever the wake.
`answer-undelivered <id> (item <n>, step <step>, lane <addr>)`: a closed item whose `lastAnswer` (not a park) is after DELIVERY_CUTOFF,
compared as instants (an unreadable `at` is judged), is not routed (routed_answer) and has no recorded send to <addr>.
A recorded send is a receipt `delivered` entry {addr, msg, at} with that `addr` and an `at` at or after the answer's.
Neither line prints answer text. Both come after the other lines and before any unknown line, and each makes the exit 1.
The ask lines come after them, before any unknown line, and each makes the exit 1. An ask that is not an object prints an
`unknown:` line naming it. A step file that
cannot be read, or a folder that cannot be listed, prints an `unknown:` line and exits 2.
With the folder unset, an answer either line would judge, whose home has a step form (`step <id>`, or a bare id), adds one last line
`note: ROADMAP_STEPS_FOLDER is unset, so no step lane was checked`, once per run. It leaves the exit code as it is.
Cost: one python process, reads 5 files, and with the folder set lists it once, reads each step file and the checkout's git config;
writes none, starts no git, no timer.

Close-batch mode, run by the item's owner at step 1 and 2 of "Route and close" (SKILL.md):

    python3 ~/.claude/skills/waiting-page/stale_pages.py --close-batch --item <file> --answer <file> [--receipt <file>] [--reply <text>] [--now <iso>] [--done] [--delivered-to <addr> --msg <id>] [--item-version <n>] [--answer-version <n>] [--receipt-version <n>]

Each file is a doc `ArtifactData get` saved ({id, data, version}) or bare data. It prints one `ArtifactData batch` payload, {"writes": [...]}:
a `set` of receipts/<id> with `read` and `filed` at --now (default: the clock, ISO UTC with a Z), an `update` of items/<id> that closes it
(`status`, `closed`, `lastAnswer` from the answer's `choice`, `done`, `note`, `at`, `commentOnly`, `messages`; with --reply text also `reply` and `replied`), and a `delete` of
answers/<id>, with `"pinned"` true or false beside `writes`. A write carries `if_version` from --item-version, --answer-version or --receipt-version, else from
the fetched wrapper's `version`, else none (--receipt names the receipt already stored). With the item or answer (or a named receipt) unpinned, the first line
on stderr is `unpinned: <docs>` and `pinned` is false; the payload still prints. Exit 0.
Exit 2 with one `unknown:` line and no payload when the item is open and routed, awaiting a done report, and --done is not passed (`item waits for a done report`): it has `waits`, or a non-empty `lane` and a `lastAnswer.at` equal to the answer's `at`. An open item with `lane` and a plain pick (no matching `lastAnswer`) closes without --done, and the helper then prints `notify-lane <slug>` on stderr and `"notify": "<slug>"` in the payload: the closer messages that lane. Also when a file cannot be read, the ids differ, the answer has no readable `at`, or the answer holds a
note (not the legacy note, not a park or a close), whatever the pick and `done`, and --reply has no text. A reply already on the item does not count: pass it again. Also when the answer's `at` is before the item's `lastAnswer.at`: a later answer holds the item.
--delivered-to names the lane address a message went to, and --msg that message's id: the receipt gets a `delivered` entry
{addr, msg, at: --now} after the entries of the --receipt file, which are always kept (the write is a set, so without --receipt they are lost).
Exit 2 too when one of the two flags has no partner or no text, or the receipt's `delivered` is not a list. Cost: one python process, reads up to 3 files, writes none, starts no git, no timer.
A follow-up keeps its `at` while the owner adds to it, so a second reply to it appends the first to `earlier` as {reply, replied}: `lastAnswer` still holds every message.
When the item holds a `lastAnswer` of another answer (a different `at`), the update overwrites that exchange, so it appends it to `earlier` as {answer, reply, replied}, oldest
first. The old `reply` and `replied` are filed there only when not newer than the new answer (with no `lastAnswer`, as {reply, replied} alone), with or without --reply.
With --reply the item then holds the new reply, which also replaces a newer old one. A close with no --reply removes a filed `reply` and `replied` from the item
({"__delete__": true}), so the old reply never reads as the answer to the new message, and keeps a newer one.

Reply-batch mode, `--reply-batch` with the same flags, run for a written reply that leaves the item open (SKILL.md, "Route and close", step 4). --reply is needed. The same
files, versions and refusals apply. The receipt holds `read` and no `filed`, the update writes `lastAnswer`, `reply`, `replied` and `earlier` with no `status` or `closed`,
and the delete of answers/<id> is as above. It prints no `notify-lane`.

Awaiting mode, run by the writer at a comment wake (SKILL.md, "Read the answers"), after it saves its report.

    python3 ~/.claude/skills/waiting-page/stale_pages.py --awaiting <dir>

<dir> holds threads.txt, the output of `ArtifactComments read` (every page, in order, the first page first), and
report.md (the writer's report), read only when it is there.
- First page: a line reads `<N> comment thread(s)` or `No comment threads`, above the first `Thread` line. The tool's notice
  lines above it are skipped. Else the file is a later page alone: `unknown`, exit 2. A later page needs no header.
- A thread starts at a `Thread <uuid>` line; its next line begins `open` or `resolved`. A comment row is a line at
  exactly two spaces, `  [<who> - <ISO time>]` (with the tool's em dash). A text line carries a six-space `<token>| `
  prefix and never counts. A `  [location] <label>` row is the label. `[anchored at]`, `[region of]` and `[on text]`
  rows are known tool rows and are skipped.
- Awaiting: the thread is open and its last comment row is not exactly `Claude (via the user)`. A viewer named
  `Claude Reyes` is a viewer. The tool prints no "awaiting reply" marker.
- Cut line: a `[N more thread(s) not listed` line is read through when a `Thread` line follows it later in the file
  (the next page was appended). With no `Thread` line after it, the read is cut.
- Elided row: a `  [N comment(s) elided` row in an open thread is unknown, wherever it sits, since it may hide the
  last comment. In a resolved thread it is skipped: a resolved thread is never awaiting.
- Unknown row: any other two-space bracket row in an open thread is unknown.
- Duplicate: the same thread id on two `Thread` lines (a page appended twice) prints
  `unknown: thread <id8> appears twice`. The thread is listed once, from its first block.
- A cut read, an unknown row, a duplicate, a missing or empty threads.txt, an open thread with no comment rows, or a
  thread with no open or resolved status prints `unknown: <what>` and exits 2, with no report check.
Without report.md, one line per awaiting thread in file order, then exit 1:
`thread-awaiting <first 8 chars of id> (last comment <time>, <location or "no location">)`. With none,
`awaiting: clean` and exit 0 (a first page with no thread is clean).
With report.md the mode prints report lines only, never the thread-awaiting lines. The text between the bold
`Input Needed` label and the next bold Done, Deviations or Next label must hold each awaiting id8. An id that sits
only on the count line, as in `Awaiting reply: 1 (<id8>)`, counts as named, since that line is in the section.
A count line must give the count (also when N is 0): `Awaiting reply: N` at the line start, after an optional `> `,
`- ` and `**`, with an optional `**` after the colon and any text after N. So `> - Awaiting reply: 1`,
`**Awaiting reply:** 1` and `**Awaiting reply: 1**` all count; `Awaiting reply: none` is no count.
`report-missing <id8>` names each omitted thread; `report-count <found or none> expected <N>` names a wrong or absent
count; exit 1. All right: `awaiting-report: ok (N listed)`, exit 0. The incident: an owner thread waited 37 h for a
reply.
Cost: one python process, reads 2 files, writes none, starts no git, no timer.

Cost: one python process, at most one read-only git process (no fetch, no network, stopped only on a hang; --session-line at most two, see its mode), no
extra process for --answers or --asks (each reads one more file, a folder one per doc), no
file written without --write but the hang stop's temp files, no timer, thread or child left running. Single-page mode never imports `layout`; batch and session-line modes do.
Without --items: 0 gh processes. With it: one gh process per open item with a `waits` field, at most WAIT_CAP, each
run to its end, stopped only on a hang (its temp files are removed), before the next (a lane line starts none); no timer,
no process left running.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lint"))
sys.path.insert(1, os.path.join(os.path.expanduser("~"), ".claude", "lint"))
sys.path.insert(2, os.path.join(HERE, "..", "..", "hooks"))
sys.path.insert(3, os.path.join(os.path.expanduser("~"), ".claude", "hooks"))
import splice  # noqa: E402  the one home of the roadmap block's markers (beside this script)

TEMPLATE = os.path.join(HERE, "page.html")
DESIGN = re.compile(r'(<script type="application/json" id="designData">).*?(</script>)', re.S)
DESIGN_BODY = re.compile(r'(<script type="application/json" id="designData">)(.*?)(</script>)', re.S)
TEMPLATE_IN_GIT = "skills/waiting-page/page.html"
GIT_TIMEOUT = 30
WAIT_CAP = 50  # most gh calls one --items run makes
WORKFLOW_FROM = 4  # unread written notes from which the fan-out line asks for one Workflow, so many notes run as one job
FAN_OUT_LINE = ("fan-out: %d unread written note(s), items %s. A pick with no note gets no agent. A single quick look (one command, one known file): "
                "do it yourself. 1 to %d notes that need facts: one agent each, all in one turn. %d or more: one Workflow, one agent per note; "
                "if Workflow is refused, use agents.")
DELIVERY_CUTOFF = "2026-12-07T09:43:00Z"  # 03:43 CST Dec 7: an answer given at or before it had no way to record a send, so it never reads answer-undelivered
FOUND_BULLET = "- An item found false"  # the start of the SKILL.md bullet that holds the found-false rule; the printed cite names the section holding it
FOUND_DONE = ("done", "dropped", "done-obsolete")  # the step statuses that make an item's premise moot; a folded step waits on purpose, so it is not one
REPO_NAME = re.compile(r"[\w.-]+/[\w.-]+")
WAIT_NUMBER = re.compile(r"[1-9][0-9]*")  # a run id or PR number: a whole number above zero, with no leading zero (page.html waitsOf reads the same form)
# One piece of the text before the template: white space or a document skeleton tag (no event-handler
# attributes). A style piece counts only inside the leading head; skeleton_before() keeps that state.
ATTRS = r'(?:\s+(?!on)[a-z][\w:-]*(?:\s*=\s*(?:"[^"<>]*"|\'[^\'<>]*\'|[^\s"\'<>=]+))?)*'
PIECE = re.compile(r'\s+|<!doctype[^<>]*>|<(?P<close>/?)(?P<tag>html|head|body)%s\s*>|<meta%s\s*/?>'
                   r'|<title%s\s*>[^<>]*</title\s*>|(?P<style><style%s\s*>.*?</style\s*>)'
                   % (ATTRS, ATTRS, ATTRS, ATTRS), re.I | re.S)
# The text after the template: closing body and html tags and white space only.
TAIL = re.compile(r'(?:\s|</(?:body|html)\s*>)*', re.I)


def block_body(text):
    """(start, end) of the body of the one roadmap block in `text`, markers excluded; None when it has no one block."""
    found = splice.markers(text)
    if [m[0] for m in found] != [splice.OPEN, splice.CLOSE]:
        return None
    return found[0][2], found[1][1]


def empty_roadmap_block(text):
    """`text` with the body of its roadmap block cut out, markers kept; unchanged when it has no one block."""
    span = block_body(text)
    return text if span is None else text[:span[0]] + text[span[1]:]


def unbaked_line(text, owner):
    """The line for a page whose roadmap block holds only white space (no build baked it), else None. A block
    build.py baked with no record branch holds null data, so it is not empty."""
    span = block_body(text)
    if span is None or text[span[0]:span[1]].strip():
        return None
    return 'roadmap block: empty on %s page (bake it: skill waiting-page, "Update the roadmap block")' % owner


def empty_title(text):
    """`text` with the text of the page's own document title cut out; an svg title and a title in script text stay."""
    span = splice.title_span(text)
    return text[:span[0]] + text[span[1]:] if span else text


def normal(text):
    """The page text with every designData body, the roadmap block and the document title's text emptied, and white space collapsed."""
    return " ".join(empty_roadmap_block(DESIGN.sub(r"\1\2", empty_title(text))).split())


def skeleton_before(text):
    """True when `text` holds only PIECE pieces, with each style inside the first head, before body opens."""
    at, in_head, seen_head, seen_body = 0, False, False, False
    while at < len(text):
        piece = PIECE.match(text, at)
        if not piece:
            return False
        tag = (piece.group("tag") or "").lower()
        if piece.group("style") and not in_head:
            return False
        if tag == "body" or (tag == "head" and piece.group("close")):
            in_head, seen_body = False, seen_body or tag == "body"
        elif tag == "head":
            in_head, seen_head = not seen_head and not seen_body, True
        at = piece.end()
    return True


def matches(template, live):
    """True when the live text is the template, with only a document skeleton before it and closing tags after it."""
    want, got = normal(template), normal(live)
    at = got.find(want)
    return at >= 0 and skeleton_before(got[:at]) and TAIL.fullmatch(got[at + len(want):]) is not None


def carries_data(template, live):
    """True when the live page is not main's untouched template: its title text (read as splice.carry would
    rename it), its designData block or its roadmap block differs from the template's own (all white space ignored). A page that --write built
    from a live page has its own title, and carries the live blocks, so it is not untouched. Fails toward
    True: a page whose parts cannot be found is not judged untouched. A live page with no roadmap marker
    predates the block and counts as empty there, as splice.carry reads it."""
    def part(text, span, rename=False):
        if not span:
            return None
        text = text[span[0]:span[1]]
        return "".join((splice.renamed_title(text) if rename else text).split())
    try:
        # A live title of an old form carries as the page name, so it reads as that name here (splice.carry).
        if part(template, splice.title_span(template)) != part(live, splice.title_span(live), rename=True):
            return True
        if part(template, splice.design_span(template, "the template")) != part(live, splice.design_span(live, "the live page")):
            return True
        if splice.markers(live) and (part(template, splice.block_span(template, "the template"))
                                     != part(live, splice.block_span(live, "the live page"))):
            return True
    except SystemExit:
        return True
    return False


def hub_clone():
    """The claude-settings checkout that holds this script: the one home of the clone that default_roots() starts from."""
    return os.path.abspath(os.path.join(HERE, "..", ".."))


def marker(url, fetched):
    """"notfound" or "unreadable" when <fetched>/<artifact id> has that marker, else None. The file name is
    layout.artifact_id(url), the one home of "same artifact", so a query string names the same file."""
    import layout  # batch mode only
    name = os.path.join(fetched, layout.artifact_id(url))
    for kind in ("notfound", "unreadable"):
        if os.path.isfile(name + "." + kind):
            return kind
    return None


def refile_target(fetched):
    """The claude-settings waiting page URL, as its extras file records it, or "unknown" when that checkout has
    no page, its extras file cannot be read, or the page has a marker in `fetched`. A not-found page that is
    the claude-settings page has its own marker, so it never names itself."""
    import layout  # batch mode only
    try:
        url = layout.waiting_page(hub_clone())
    except layout.LayoutError:
        return "unknown"
    return "unknown" if url == "unknown" or marker(url, fetched) else url


def fetched_text(url, fetched):
    """The text saved for `url` in <fetched>/<artifact id>.html, or None when there is no such file."""
    import layout  # batch mode only
    name = os.path.join(fetched, layout.artifact_id(url)) + ".html"
    if not os.path.isfile(name):
        return None
    with open(name, encoding="utf-8", errors="replace") as f:
        return f.read()


def verdict(url, fetched, template):
    """(word, why) for one page: current, behind, unknown or not-found."""
    found = marker(url, fetched)
    if found == "notfound":
        target = refile_target(fetched)
        where = ("re-file its items on the claude-settings waiting page %s" % target if target != "unknown"
                 else "no place to re-file its items: the claude-settings waiting page is unknown")
        return "not-found", "not found from this account (deleted, or another account's); %s" % where
    if found == "unreadable":
        return "unknown", "the read failed"
    live = fetched_text(url, fetched)
    if live is None:
        return "unknown", "no fetched file"
    if not normal(live):
        return "unknown", "the fetched file is empty"
    return ("current", "") if matches(template, live) else ("behind", "differs from page.html")


def default_roots():
    import layout  # batch mode only: single-page mode must run without lint/
    clone = hub_clone()
    parent = os.path.dirname(clone)
    extras = layout.layout()["extras"]
    return [clone] + sorted(os.path.join(parent, d) for d in os.listdir(parent)
                            if os.path.join(parent, d) != clone and os.path.isfile(os.path.join(parent, d, extras)))


def checkout_of(folder):
    """The nearest folder at or above `folder` that holds a .git entry (a dir, or a worktree's file), or None."""
    folder = os.path.abspath(folder)
    while True:
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def pointer_checkout():
    """The checkout that an `@<path>` line in ~/.claude/CLAUDE.md names, or None. Reads one file, runs no git."""
    try:
        with open(os.path.join(os.path.expanduser("~"), ".claude", "CLAUDE.md"), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    for line in lines:
        if line.startswith("@") and line[1:].strip():
            target = os.path.realpath(os.path.expanduser(line[1:].strip()))
            found = checkout_of(os.path.dirname(target))
            if found:
                return found
    return None


def _silence():
    """The silence that ends a git read here: hooks/git_reads.py `silence_window`, the hook's window unless the caller set one."""
    import git_reads
    return git_reads.silence_window()


def read_origin_main(checkout, hang=None):
    """(page text, short commit sha, blob sha) of page.html at origin/main in `checkout`, or None. The blob
    sha is the full 40-hex id of main's page.html, the one name of "main's page version" (the guard's stamp
    and the session-start line compare it). One git process, read only, stopped on a hang: after `hang` seconds of silence,
    else _silence()."""
    want = ("origin/main\norigin/main:%s\n" % TEMPLATE_IN_GIT).encode()
    try:
        import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py); never a raw spawn
        done = _nowindow.run(["git", "-C", checkout, "cat-file", "--batch"], input=want,
                             capture_output=True, hang=_silence() if hang is None else hang)
    except (ImportError, OSError, subprocess.SubprocessError):
        return None
    out, objects = done.stdout, []
    for kind in (b"commit", b"blob"):  # each object: "<sha> <type> <size>\n<size bytes>\n"
        head, _, rest = out.partition(b"\n")
        parts = head.split()
        if len(parts) != 3 or parts[1] != kind or not parts[2].isdigit():
            return None
        size = int(parts[2])
        objects.append((parts[0].decode(), rest[:size]))
        out = rest[size + 1:]
    return objects[1][1].decode("utf-8", errors="replace"), objects[0][0][:8], objects[1][0]


def find_template(main_path, hang=None):
    """(text, source name, blob sha) of main's page.html for single-page mode, or None when main cannot be
    read. The blob sha is None for a --main file. Raises OSError when --main names a file that cannot be read.
    Single-page mode is no hook, so its read stops after the default silence; a hook passes its own `hang`."""
    if main_path:
        with open(main_path, encoding="utf-8", errors="replace", newline="") as f:
            return f.read(), main_path, None
    checkout = checkout_of(HERE) or pointer_checkout()
    if checkout:
        if hang is None:
            try:
                import _nowindow
                hang = _nowindow.hang_seconds_default()
            except ImportError:
                pass  # read_origin_main reads this as main not readable
        got = read_origin_main(checkout, hang=hang)
        if got:
            return got[0], "origin/main %s" % got[1], got[2]
        print("stale_pages: origin/main is not readable in %s" % checkout, file=sys.stderr)
    return None


def main_blob(checkout=None):
    """The full blob sha of page.html at origin/main, or None when main cannot be read. `checkout` is the
    clone to read; none reads the clone that holds this script, else the one the `@<path>` line names."""
    checkout = checkout or checkout_of(HERE) or pointer_checkout()
    got = read_origin_main(checkout) if checkout else None
    return got[2] if got else None


# The stamp: an allowed publish of main's page writes main's blob sha here, in the common git dir of the
# repo (file reads only, no child process). The session-start line reads it back (rule page-stale).
STAMP = "waiting-page-built"


def common_git_dir(root):
    """The common git dir of the checkout at `root`, read from files, or None. A primary checkout has a
    .git folder. A linked worktree has a .git file naming its own gitdir, whose `commondir` file names the
    common one."""
    dot = os.path.join(root, ".git")
    if os.path.isdir(dot):
        return dot
    try:
        with open(dot, encoding="utf-8") as f:
            line = f.read().strip()
        if not line.startswith("gitdir:"):
            return None
        own = os.path.normpath(os.path.join(root, line[len("gitdir:"):].strip()))
        with open(os.path.join(own, "commondir"), encoding="utf-8") as f:
            return os.path.normpath(os.path.join(own, f.read().strip()))
    except OSError:
        return None


def read_stamp(root):
    """The blob sha the last allowed publish stamped for the repo at `root`, or None."""
    common = common_git_dir(root)
    try:
        with open(os.path.join(common, STAMP), encoding="utf-8") as f:
            return f.read().strip() or None
    except (OSError, TypeError):
        return None


def write_common_file(root, name, text):
    """Write `text` to the file `name` in the repo's common git dir, the one home of these stamps. True when
    it wrote; a failure is False and never raises."""
    common = common_git_dir(root)
    try:
        with open(os.path.join(common, name), "w", encoding="utf-8") as f:
            f.write(text + "\n")
        return True
    except (OSError, TypeError):
        return False


def write_stamp(root, blob):
    """Write `blob` to the repo's stamp. True when it wrote; a failure is False and never raises."""
    return write_common_file(root, STAMP, blob)


# The published-path stamp: an allowed publish of the waiting page writes the absolute path of the file it
# published, so a later item write can load that exact page (rule page-item-design).
PUBLISHED = "waiting-page-published"


def write_published(root, path):
    """Stamp `path` as the file last published. True when it wrote; never raises."""
    return write_common_file(root, PUBLISHED, path)


def read_published(root):
    """The path the last allowed publish recorded for the repo at `root`, or None."""
    common = common_git_dir(root)
    try:
        with open(os.path.join(common, PUBLISHED), encoding="utf-8") as f:
            return f.read().strip() or None
    except (OSError, TypeError):
        return None


# The page-built stamp: hooks/page_built_write.py writes it on the record branch after each successful republish of the
# live page, so a fresh cloud container (no local stamp) can read it. JSON {"blob": ..., "at": ...}.
#   blob: the 40-hex git blob sha of skills/waiting-page/page.html at origin/main at the republish (what read_origin_main
#         returns as its sha; `git rev-parse origin/main:skills/waiting-page/page.html`). Written only from a real
#         republish: a stamp for a build that did not happen would hide a stale page.
#   at:   the republish time, ISO 8601 with the US Central offset, e.g. 2026-11-15T01:23:00-06:00. Informational: no reader reads it.
RECORD_PATH = "roadmap/data/meta/page-built.json"
# The one home of the session line for a page with neither stamp (decision page-stale-publish: an unread state is named, never silent).
# `%s` is the page's url. The tests read this constant.
FRESHNESS_UNKNOWN_LINE = "waiting page %s: freshness unknown, no page-built stamp"


def record_ref(root):
    """The remote ref of the record branch of `root` ("refs/remotes/origin/<branch>", from lint/ruled_store.py record_refs,
    which reads the key through lint/layout.py), or None when lint/ cannot be loaded or the key is unreadable. Lazy: single-page
    mode must run without lint/. Starts no git."""
    try:
        import ruled_store
        refs, why = ruled_store.record_refs(root)
    except (ImportError, AttributeError, OSError, ValueError):
        return None
    return None if why or not refs else refs[0]


def read_record_stamp(root):
    """The blob sha in the page-built stamp on the record branch of `root` (record_ref), or None: no ref (key or lint/ unreadable),
    no branch, no file, unparseable text and a missing or non-hex `blob` all read as missing. One git process, read only."""
    ref = record_ref(root)
    if ref is None:
        return None
    try:
        import _nowindow  # the one home of a no-window child start, as read_origin_main
        done = _nowindow.run(["git", "-C", root, "show", "%s:%s" % (ref, RECORD_PATH)],
                             capture_output=True, hang=_silence(), stdin=subprocess.DEVNULL)
        if done.returncode != 0:
            return None
        blob = json.loads(done.stdout.decode("utf-8", errors="replace")).get("blob")
    except (ImportError, OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return None
    return blob.strip() if isinstance(blob, str) and re.fullmatch(r"[0-9a-f]{40}", blob.strip()) else None


def session_line(root, main_checkout=None, blob=None, url=None):
    """One line about the repo's page, or "". A repo with no page in its extras gives "", and so does a hosted one
    (lint/layout.py hosted_page): its frozen claude.ai page is never republished. The page mark is read only when a line is
    about to print. No stamp at all gives the freshness-unknown
    line (FRESHNESS_UNKNOWN_LINE): an unread state is named, never reported as behind and never silent. Either stamp (the page-built stamp on the record branch, the local stamp) equal to main's blob gives
    "". Otherwise the behind line. A missing or unreadable page-built stamp leaves the local stamp alone (decision
    page-stale-publish). With stamps but main unreadable, "" too. `blob` is main's blob sha when the caller already read it
    ("" for unreadable); None reads it here. `url` is layout.waiting_page(root, hosted=False) when the caller already
    read it."""
    import layout
    url = url or layout.waiting_page(root, hosted=False)
    if url == "unknown":
        return ""
    stamps = [x for x in (read_record_stamp(root), read_stamp(root)) if x]
    if not stamps:
        return "" if layout.hosted_page(root) else FRESHNESS_UNKNOWN_LINE % url
    if blob is None:
        blob = main_blob(main_checkout)
    if not blob or blob in stamps:
        return ""
    if layout.hosted_page(root):
        return ""
    return ("waiting page %s is behind main's page.html: it was last published from another version. "
            "The writer runs stale_pages.py --page <file> --write <out> and publishes <out> "
            "(skill waiting-page, \"Keep the page on main's code\")." % url)


# Added to the session line at turn start (hooks/local_time.py): the owner wakes a page writer, and it republishes before other work.
TURN_ORDER = " The page writer republishes this page first, before other work. Any other session tells the page writer."


def turn_line(root, url, base):
    """session_line plus TURN_ORDER, once per session per version of main's page.html, else "". `url` is the page's
    claude.ai link, or None to read it here: from the root's own extras file on each call, and a root whose file names no
    page gets ""; a root with no extras file reads the default branch's, after the cache check. `base` is the session's
    file stem. git runs only when `url` or a file in `watched` changed since this session's last check,
    which <base>.pagecheck records. <base>.pageshown is the mark: one line per version already printed. packed-refs is
    watched because a packed ref has no file of its own. Each prompt, before the cache check, it reads the extras file and imports
    ruled_store (record_ref) to name the record branch's ref file; with no lint/ or an unreadable key that ref is left out."""
    if url is None and os.path.isfile(os.path.join(root, ".claude", "layout-extras.json")):
        import layout
        url = layout.waiting_page(root, hosted=False)
        if url == "unknown":
            return ""
    checkout = checkout_of(HERE) or pointer_checkout()
    watched = [url]
    record = record_ref(root)
    for top, names in ((checkout, ("refs/remotes/origin/main", "packed-refs", "FETCH_HEAD")),
                       (root, ((record,) if record else ()) + ("refs/remotes/origin/HEAD", "refs/remotes/origin/main",
                               "packed-refs", STAMP))):  # glossary-ok: STAMP is this file's constant for the page stamp
        common = common_git_dir(top) if top else None
        for name in names if common else ():
            try:
                found = os.stat(os.path.join(common, name))
                watched.append([common, name, found.st_mtime_ns, found.st_size, found.st_ino])
            except OSError:
                watched.append([common, name])
    state = json.dumps(watched)
    try:
        with open(base + ".pagecheck", encoding="utf-8") as f:
            if f.read() == state:
                return ""
    except OSError:
        pass
    if url is None:
        import layout
        url = layout.waiting_page(root, hosted=False)
    line = version = ""
    if url != "unknown":
        blob = main_blob(checkout) or ""
        version = "%s %s" % (url, blob)
        try:
            with open(base + ".pageshown", encoding="utf-8") as f:
                shown = version in f.read().splitlines()
        except OSError:
            shown = False  # an unread mark file: the line is judged again
        if not shown:  # a shown version prints nothing more, so it reads no stamp and no page mark
            line = session_line(root, checkout, blob=blob, url=url)
    os.makedirs(os.path.dirname(base), exist_ok=True)
    if line:
        try:
            with open(base + ".pageshown", "a", encoding="utf-8") as f:
                f.write(version + "\n")
        except OSError:
            return line + TURN_ORDER  # no mark, so no check file either: the next turn reads again
    try:
        with open(base + ".pagecheck", "w", encoding="utf-8") as f:
            f.write(state)
    except OSError:
        pass  # the next turn reads again; the line above is not lost
    return line + TURN_ORDER if line else ""


def load_docs(path, what="items", keyed=False):
    """(docs, complete): the saved `what` ("items", "answers" or "asks") as a list from a JSON list file, or the folder `ArtifactData list` saves. `complete` is False
    for a folder without the marker the session leaves after the last list page, since a stopped fetch may lack docs. With `keyed`, each doc is
    (doc id, data): the file name of a folder doc, None for a bare list entry, whose data alone says which item it answers. A list entry shaped
    {"id": str, "data": dict} (what `ArtifactData list` returns) unwraps to (id, data), as a folder doc does, with or without `keyed`; so `--items`
    reads that shape's data, where it once read the wrapper. Raises ValueError with the cause."""
    from export_page import MARKER, Stop, docs_in, load_json  # lazy: only --items, --answers and --asks read a folder
    try:
        if os.path.isdir(path):
            found = docs_in(path, path)
            data = list(found.items()) if keyed else list(found.values())
        else:
            data = load_json(path, path)
            if isinstance(data, list):
                wrapped = [isinstance(doc, dict) and isinstance(doc.get("id"), str) and isinstance(doc.get("data"), dict) for doc in data]
                if keyed:
                    data = [(doc["id"], doc["data"]) if w else (None, doc) for doc, w in zip(data, wrapped)]
                else:
                    data = [doc["data"] if w else doc for doc, w in zip(data, wrapped)]
    except Stop as err:
        raise ValueError(str(err))
    except OSError as err:
        raise ValueError(err.strerror or str(err))
    if not isinstance(data, list):
        raise ValueError("%s is not a JSON list of %s" % (path, what))
    return data, not os.path.isdir(path) or os.path.isfile(os.path.join(path, MARKER))


def parse_waits(waits):
    """(gh argv, label) for a `waits` of {repo, run} or {repo, pr}; ValueError when it is anything else."""
    if not isinstance(waits, dict) or set(waits) not in ({"repo", "run"}, {"repo", "pr"}):
        raise ValueError("waits is not {repo, run} or {repo, pr}")
    repo, kind = waits["repo"], "run" if "run" in waits else "pr"
    number = waits[kind]
    if isinstance(number, int) and not isinstance(number, bool):
        number = str(number)
    if not (isinstance(repo, str) and REPO_NAME.fullmatch(repo) and isinstance(number, str) and WAIT_NUMBER.fullmatch(number)):
        raise ValueError("waits names a repo or %s that is not valid" % kind)
    fields = "status,conclusion" if kind == "run" else "state,mergedAt"
    return [kind, "view", number, "--repo", repo, "--json", fields], "%s %s in %s" % (kind, number, repo)


def ask_gh(argv):
    """The parsed JSON gh prints for `argv`, or ValueError with the cause. One gh process, with no time limit, stopped only on a hang."""
    gh = os.environ.get("WAITING_PAGE_GH") or "gh"
    try:
        import _nowindow  # the one home of a no-window child start, as read_origin_main
        done = _nowindow.run([_nowindow.resolve_program(gh)] + argv, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                             hang=_nowindow.hang_seconds_default())
    except (ImportError, OSError, subprocess.SubprocessError) as err:
        raise ValueError("gh did not run (%s)" % type(err).__name__)
    if done.returncode != 0:
        raise ValueError("gh exited %d" % done.returncode)
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        raise ValueError("gh did not answer JSON")
    if not isinstance(answer, dict):
        raise ValueError("gh did not answer a JSON object")
    return answer


def wait_word(argv, answer):
    """(word, detail) for gh's answer to a run or pr view; ValueError when the answer holds neither."""
    if argv[0] == "run":
        status = answer.get("status")
        if not isinstance(status, str) or not status:
            raise ValueError("gh gave no run status")
        if status != "completed":
            return "waiting", status
        conclusion = answer.get("conclusion")
        return "ended", "completed, %s" % conclusion if isinstance(conclusion, str) and conclusion else "completed"
    state = answer.get("state")
    if answer.get("mergedAt") or state == "MERGED":
        return "ended", "merged"
    if state == "CLOSED":
        return "ended", "closed unmerged"
    if state == "OPEN":
        return "waiting", "open"
    raise ValueError("gh gave no pr state")


def wait_lines(items, complete=True):
    """One line per open item with a `waits` field, in order; at most WAIT_CAP gh calls. With complete False, none: every wait reads unknown.
    An open item with a `lane` and a `lastAnswer` and no `waits` gets one lane line, built from the item: no gh call, not counted in WAIT_CAP."""
    lines, calls = [], 0
    for item in items:
        if not isinstance(item, dict):
            lines.append("wait: an items entry is not an object: unknown")
            continue
        if item.get("status") == "closed":
            continue
        if "waits" not in item:
            answer, lane = item.get("lastAnswer"), item.get("lane")
            if isinstance(answer, dict) and isinstance(lane, str) and lane:
                at = answer.get("at")
                lines.append("wait: item %s (lane %s): waiting (answered %s)" % (item.get("n", item.get("id", "?")), lane,
                                                                                at if isinstance(at, str) and at else "at unknown"))
            continue
        name, label = "item %s" % item.get("n", item.get("id", "?")), json.dumps(item["waits"])
        try:
            argv, label = parse_waits(item["waits"])
            if not complete:
                raise ValueError("not asked: the items folder has no .complete marker, so its list may be cut short")
            if calls >= WAIT_CAP:
                raise ValueError("not asked: more than %d gh calls" % WAIT_CAP)
            calls += 1
            word, detail = wait_word(argv, ask_gh(argv))
        except ValueError as err:
            word, detail = "unknown", str(err)
        lines.append("wait: %s (%s): %s (%s)" % (name, label, word, detail))
    return lines


def kept_answer_lines(items, answers, complete=True, answers_complete=True):
    """One line per open or closed item, in item order within each group, whose answer is still kept: the writer re-reads answers/<id>, routes it if new, then deletes it
    (SKILL.md, "Route and close"). `items` and `answers` are (doc id, data) pairs from load_docs. A closed item with `waits` and a kept answer (a chat
    answer can close an item during a wait) gets its own line, "is closed with waits", whose remedy waits for the wait to end; no gh call. An open
    item gets a line, "is open", only when its kept answer is older than its `added` (a reopened item the writer left a stale record on); an open item
    with a newer record is awaiting filing and is never named, unless the record asks back (a `none` pick with a note, or a task note with `done` not true; never a follow-up, whose record holds the pick the page draws until it is closed), the item's reply is newer than it (or has text and no `replied`) and no `waits`
    or routing holds it: the line then says "its reply is newer", since the page would sink the card. The "is open" lines come first, then the closed lines; each group is in item order.
    Never an arbiter ruling (its overturn answer is read by its own route), a park answer, an answer with no item, or a routed closed item (a
    non-empty string `lane` and a `lastAnswer` object: its answer stays until the done report).
    With `complete` or `answers_complete` False (that folder may be cut short), one unknown line naming it."""
    if not (complete and answers_complete):
        return ["kept-answer: unknown (the %s folder has no .complete marker, so its list may be cut short)"
                % ("items" if not complete else "answers")]
    kept = {}
    for doc_id, data in answers:
        if not isinstance(data, dict):
            continue
        doc_id = doc_id if doc_id is not None else data.get("item")  # a list entry has no file name
        if (isinstance(doc_id, str) and not doc_id.startswith("park.") and data.get("parked") is not True
                and data.get("act") != "park"):
            kept[doc_id] = data
    lines, reopened = [], []
    for doc_id, item in items:
        if not isinstance(item, dict):
            continue
        item_id = doc_id if doc_id is not None else item.get("id")  # the file name is the doc id, as for the answers
        if item.get("arbiter") is True or item_id not in kept:
            continue
        if item.get("status") != "closed":
            # An open item is named only when its kept answer is older than its `added`: the writer reopened or reworded it and left the record.
            # A newer record is the owner's answer awaiting filing. An unreadable time names nothing.
            answered, added = parse_utc(kept[item_id].get("at")), parse_utc(item.get("added"))
            if item.get("status") == "open" and answered is not None and added is not None and answered < added:
                reopened.append('kept-answer: item %s (%s) is open and answers/%s is older than its added; re-read answers/%s, route it if new, then delete it '
                             '(SKILL.md, "Route and close")' % (item.get("n", item_id), item_id, item_id, item_id))
            elif (item.get("status") == "open" and answered is not None and asks_back(item, kept[item_id]) and reply_newer_than(item, answered)
                  and kept[item_id].get("followup") is not True and "waits" not in item and not routed_answer(item, answered)):
                # The writer's reply came after the kept answer and nothing holds the item, so the page reads the answer as the owner's and sinks the card.
                reopened.append('kept-answer: item %s (%s) is open and its reply is newer than answers/%s; delete answers/%s in the same batch as the reply '
                                '(SKILL.md, "Route and close")' % (item.get("n", item_id), item_id, item_id, item_id))
            continue
        if isinstance(item.get("lane"), str) and item["lane"] and isinstance(item.get("lastAnswer"), dict):
            continue  # routed: closed at routing, answer kept until the receiver's done report
        if "waits" in item:
            lines.append('kept-answer: item %s (%s) is closed with waits and answers/%s is kept; when its wait has ended, drop waits and delete '
                         'answers/%s (SKILL.md, "Route and close")' % (item.get("n", item_id), item_id, item_id, item_id))
        else:
            lines.append('kept-answer: item %s (%s) is closed and answers/%s is kept; re-read answers/%s, then delete it '
                         '(SKILL.md, "Route and close")' % (item.get("n", item_id), item_id, item_id, item_id))
    return reopened + lines  # the stale open items lead, as they hold the page's wrong state


def step_reader():
    """lint/ruled_store.py, the one home of the step folder. Lazy: a run that reads no step folder must run without lint/.
    Raises ValueError with the cause when it cannot be loaded."""
    try:
        import ruled_store
    except ImportError as err:
        raise ValueError("the step folder reader lint/ruled_store.py could not be loaded (%s)" % err)
    return ruled_store


def listed_step_files(folder):
    """ruled_store.folder_step_files(folder): the step files of the folder ruled_store.step_folder() names. --items reads them for
    found-false and home-not-step, --parked for the parked signals, --unread for notify-step-lane and answer-undelivered; with no
    folder, none of these runs. A listing that fails raises ValueError with the cause."""
    reader = step_reader()
    try:
        return reader.folder_step_files(folder)
    except OSError as err:
        raise ValueError("%s cannot be read (%s)" % (reader.STEP_FOLDER_ENV, err.strerror or err))


def statuses_of_files(files, updated=False):
    """{step id: status}, or with `updated` {step id: (status, updatedAt)}, from listed_step_files. A step's id is its file name; an `id` field,
    when present, names it too. A file that is not a JSON object with a string status reads as no status."""
    steps = {}
    for slug, data, _error in files:
        status = data.get("status") if isinstance(data, dict) else None
        if not isinstance(status, str):
            continue
        value = (status, data.get("updatedAt")) if updated else status
        steps[slug] = value
        if isinstance(data.get("id"), str):
            steps.setdefault(data["id"], value)
    return steps


def found_false_cite():
    """`SKILL.md, "<section>"`, where <section> is the SKILL.md `## ` section that holds the found-false bullet, so a cite follows the bullet when it moves."""
    try:
        with open(os.path.join(HERE, "SKILL.md"), encoding="utf-8") as f:
            sections = re.split(r"(?m)^## ", f.read())
    except OSError:
        return "SKILL.md"
    for section in sections:
        if FOUND_BULLET in section:
            return 'SKILL.md, "%s"' % section.split("\n", 1)[0]
    return "SKILL.md"


def home_names_step(home, step_ids):
    """True when `home` names a step in `step_ids`. A home is one or more parts split on `;` or `,`; a part names a step as `step <id>` (the keyword in any
    case) or as a bare <id>, and the whole id must match (`step live` names no step `live-step`). One part that names a step is enough, so a mixed home
    (`decision X; step Y`) passes. The one reader of a home's step form: hooks/question_form.py rule item-home-step calls it too."""
    return any(name in step_ids for name in home_step_names(home))


def home_step_names(home):
    """The name each part of `home` gives, in order: the text after `step`, else the whole part. A home that is no string gives none."""
    names = []
    for part in re.split(r"[;,]", home) if isinstance(home, str) else []:
        part = part.strip()
        keyword = re.match(r"step\s+(\S.*)$", part, re.IGNORECASE)
        names.append(keyword.group(1).strip() if keyword else part)
    return names


def home_lanes(home, files, unknown):
    """[(step id, lane address)] for each step of `home` whose file has a `lane`. `files` is {step id: (parsed value, error text)} from
    listed_step_files, so a name with no step file there is silent and a home's text is never joined to a path. A step file that cannot
    be read adds one `unknown:` line to `unknown`: its lane is not known to be absent."""
    found = []
    for step in dict.fromkeys(home_step_names(home)):
        if step not in files:
            continue
        data, error = files[step]
        if error is None and not isinstance(data, dict):
            error = "not a JSON object"
        if error is not None:
            line = "unknown: the step file of %s cannot be read (%s)" % (step, error)
            if line not in unknown:
                unknown.append(line)
            continue
        if has_text(data.get("lane")):
            found.append((step, data["lane"].strip()))
    return found


def delivered_to(receipts, lane, answered):
    """True when a `delivered` entry of `receipts` records a send to `lane` at or after the answer (`answered`, epoch seconds). A receipt
    keeps its earlier entries, so an older send to the same lane is no send of a newer answer. With `answered` None (unreadable), any
    send to the lane counts."""
    for receipt in receipts:
        sends = receipt.get("delivered")
        for send in sends if isinstance(sends, list) else []:
            if isinstance(send, dict) and send.get("addr") == lane:
                sent = parse_utc(send.get("at"))
                if answered is None or (sent is not None and sent >= answered):
                    return True
    return False


def home_not_step_line(item, cite):
    """The `home-not-step` line of one open decision or task whose home names no step."""
    return ("home-not-step item %s (%s): its home %r names no roadmap step; file the step first, then set home to `step <id>` and the item stays open "
            "(%s)" % (item.get("n", item.get("id", "?")), item.get("id", "?"), item.get("home") if isinstance(item.get("home"), str) else "", cite))


def found_false_lines(items, steps, page_repo=None):
    """The lines the --items run prints for the roadmap step folder, one per open item, in `n` order. `steps` is {step id: status} from statuses_of_files.
    `found-false:` for an item whose `home` names a step that is done, dropped or done-obsolete: its premise is moot, so the
    writer closes it the same turn (SKILL.md, "Chat first", an item found false). `home` reads as `step <id>` (the keyword in any case) or as a bare <id>, the form
    SKILL.md "The database" tells writers to use. A bare id may also be a decision or debt id, so its line says to leave the item open then. Any other home (a record path,
    a pointer to a live or folded step) is never flagged as found false.
    `home-not-step` for an open decision or task (a missing kind is a decision, an arbiter ruling is not judged) whose home names no step in `steps` (home_names_step):
    an empty or missing home, prose, or a decision, debt or todo id. An item `added` before question_form.HOME_CUTOFF is legacy and not flagged; one with no readable `added` is
    (question_form.home_judged). The caller runs this only with the step folder set, so a repo with no roadmap is never flagged.
    An item whose `repo` is not `page_repo` (the origin of the checkout that holds the steps) names a step of that repo's roadmap, so neither line judges it;
    with `page_repo` None (no origin) every item is judged."""
    lines = []
    cite = found_false_cite()
    # The folder lists docs by file name ("10" before "2"), so order by `n`, which is the order the page shows; an item with no whole `n` goes last.
    ordered = sorted((i for i in items if isinstance(i, dict)), key=lambda i: (not isinstance(i.get("n"), int), i.get("n") if isinstance(i.get("n"), int) else 0))
    from question_form import home_judged, off_page_repo  # the one home of the cutoff test and of the repo compare; hooks/ is on sys.path above
    for item in ordered:
        if off_page_repo(item.get("repo"), page_repo):
            continue
        if item.get("status") != "closed" and item.get("arbiter") is not True and item.get("kind", "decision") in ("decision", "task") \
                and home_judged(item.get("added")) and not home_names_step(item.get("home"), steps):
            lines.append(home_not_step_line(item, cite))
        if item.get("status") == "closed" or not isinstance(item.get("home"), str):
            continue
        home = item["home"].strip()
        keyword = re.match(r"step\s+(\S.*)$", home, re.IGNORECASE)
        if keyword:
            home = keyword.group(1).strip()
        status = steps.get(home)
        if status in FOUND_DONE:
            caveat = "" if keyword else "; if %s is a decision or debt id, leave it open" % home
            lines.append("found-false: item %s (%s): its home step %s is %s, so the item is moot%s; close it this turn: write status closed, closed, replied, reply "
                         "(the reply names the record that shows it false) (%s)"
                         % (item.get("n", item.get("id", "?")), item.get("id", "?"), home, status, caveat, cite))
    return lines


def step_folder_lines(items):
    """The found-false and home-not-step lines of `items` against the env's step folder; [] with no folder set."""
    # Only the home names the step folder's variable, so with no reader a set folder cannot be told from an unset one: stdout stays
    # that of an unset run, and stderr says no folder was checked.
    try:
        reader = step_reader()
    except ValueError as err:
        print("stale_pages: no step folder was checked: %s" % err, file=sys.stderr)
        return []
    folder = reader.step_folder()
    if not folder:
        return []
    try:
        from question_form import _page_repo  # the one reader of a checkout's origin: the page's repo is the checkout that holds the steps
        return found_false_lines(items, statuses_of_files(listed_step_files(folder)), _page_repo(folder))
    except ValueError as err:
        return ["found-false: unknown (%s)" % err]


def single_page(argv):
    """Exit 0 current, 1 behind, 2 unknown for one fetched page. Writes a file only with --write, never on unknown.
    With --items, prints after the verdict line one wait line per open item with a `waits` field, and one lane line per open
    item with a `lane` and a `lastAnswer` and no `waits`. With --answers too, one kept-answer line per closed item whose answer is kept, and per open item whose answer is older than its `added`.
    With --items and the env ROADMAP_STEPS_FOLDER (the record's roadmap/data/steps), one found-false line per open item whose home (`step <id>` or a bare id) is done, dropped
    or done-obsolete, and one home-not-step line per open decision or task whose home names no step of that folder; unset, none of either.
    With --asks too, the ask lines come last (ask_lines).
    The exit code stays the verdict's."""
    ap = argparse.ArgumentParser(prog="stale_pages.py", allow_abbrev=False)
    ap.add_argument("--page", required=True)
    ap.add_argument("--write")
    ap.add_argument("--main")
    ap.add_argument("--items")
    ap.add_argument("--answers")
    ap.add_argument("--asks")
    args = ap.parse_args(argv)
    code = page_verdict(args)
    if args.items is not None:
        try:
            items, complete = load_docs(args.items, keyed=True)
            named = [dict(d, id=k) if k and isinstance(d, dict) else d for k, d in items]
            lines = wait_lines(named, complete)
        except ValueError as err:
            items, named, lines = None, [], ["wait: the items cannot be read: unknown (%s)" % err]
        if args.answers is not None:
            try:
                if items is None:
                    raise ValueError("the items cannot be read")
                answers, answers_complete = load_docs(args.answers, "answers", keyed=True)
                lines += kept_answer_lines(items, answers, complete, answers_complete)
            except ValueError as err:
                lines.append("kept-answer: unknown (%s)" % err)
        lines += step_folder_lines(named)
        if args.asks is not None:
            try:
                asks, asks_complete = load_docs(args.asks, "asks", keyed=True)
                if not asks_complete:
                    raise ValueError("the asks folder may be cut short: it has no .complete marker")
                found, bad = ask_lines(asks)
                lines += found + ["ask: unknown (ask %s is not an object)" % k for k in bad]
            except ValueError as err:
                lines.append("ask: unknown (%s)" % err)
        elif args.answers is not None:
            lines.append("ask: unknown (--asks not given, so no ask was checked)")
        for line in lines:
            print(line)
    else:
        if args.answers is not None:
            print("kept-answer: unknown (--answers needs --items)")
        if args.asks is not None:
            print("ask: unknown (--asks needs --items)")
    return code


def ask_lines(asks):
    """(the ask-unread and ask-unanswered lines, oldest first, the ids of asks that are not objects) for (doc id, data)
    pairs: the one judge of an ask. A None id is a bare list entry, named by its own `id`."""
    found, bad = [], []
    for doc_id, ask in asks:
        name = doc_id if doc_id is not None else ask.get("id", "?") if isinstance(ask, dict) else "?"
        if not isinstance(ask, dict) or "data" in ask:  # "data": a wrapper load_docs could not open
            bad.append(name)
            continue
        if has_text(ask.get("reply")):
            continue
        at, read = ask.get("at", "?"), ask.get("read")
        line = ("ask-unanswered %s (read %s, asked %s)" % (name, read, at) if has_text(read)
                else "ask-unread %s (asked %s)" % (name, at))
        found.append((parse_utc(at) or 0, str(name), line))
    return [line for _, _, line in sorted(found)], bad


def page_verdict(args):
    """The verdict of one fetched page: prints its line and returns the exit code."""
    try:
        with open(args.page, encoding="utf-8", errors="replace", newline="") as f:
            live = f.read()
    except OSError as err:
        print("unknown: the fetched page cannot be read (%s)" % (err.strerror or err))
        return 2
    if not normal(live):
        print("unknown: the fetched file is empty")
        return 2
    live_blocks = DESIGN_BODY.findall(live)
    if len(live_blocks) != 1:
        print("unknown: the fetched page has %d designData blocks, want 1" % len(live_blocks))
        return 2
    try:
        found = find_template(args.main)
    except OSError as err:
        print("unknown: main unreadable: the --main file cannot be read (%s)" % (err.strerror or err))
        return 2
    if not found:
        print("unknown: main unreadable: no origin/main page.html reached, and the installed copy is not used")
        return 2
    template, source, _blob = found
    spot = DESIGN_BODY.search(template)
    if not spot or len(DESIGN_BODY.findall(template)) != 1:
        print("unknown: the template has no single designData block (%s)" % source)
        return 2
    current = matches(template, live)
    unbaked = unbaked_line(live, "this")
    if args.write:
        try:
            text = splice.carry(template, live)  # the one carry home: live designData and roadmap blocks, byte for byte
        except SystemExit as err:  # a template or live page whose roadmap markers carry cannot place
            print("unknown: the --write file cannot be built (%s)" % err)
            return 2
        try:
            with open(args.write, "w", encoding="utf-8", newline="") as f:
                f.write(text)
        except OSError as err:
            print("unknown: the --write file cannot be written (%s)" % (err.strerror or err))
            return 2
        print("stale_pages: wrote %s" % args.write, file=sys.stderr)
    print(("current: matches the template (%s)" if current else "behind: differs from the template (%s)") % source)
    if unbaked:
        print(unbaked)
    return 0 if current and not unbaked else 1


def session_mode(argv):
    """`--session-line <toplevel> [--main-checkout <dir>]`: print the behind line, or nothing. Always exit 0."""
    ap = argparse.ArgumentParser(prog="stale_pages.py", allow_abbrev=False)
    ap.add_argument("--session-line", required=True)
    ap.add_argument("--main-checkout")
    args = ap.parse_args(argv)
    try:
        line = session_line(args.session_line, args.main_checkout)
    except Exception:  # a line at session start never fails the start
        line = ""
    if line:
        print(line)
    return 0


PARK_ANSWER_MAX_AGE = 600  # seconds: a park answer the writer has not closed in 10 minutes is stale


def parse_utc(text):
    """An ISO time with a Z (as the store writes it) as epoch seconds, or None when it cannot be read."""
    try:
        return datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def parked_signal(entry, steps, folder):
    """(line, unknown) for one parked entry: its `parked-<signal> <id>` line, or an `unknown:` line, or ("", "").
    `steps` is statuses_of_files(files, updated=True) of `folder`, or None when no step file could be listed. A line goes stale only when
    other work swallows it, never by age."""
    step = entry.get("step")
    step = step if isinstance(step, str) and step else None
    found = steps.get(step) if step and steps is not None else None
    if step and steps is not None and (found[0] in FOUND_DONE if found else not step_reader().has_step(folder, step)):
        return "parked-swallowed %s" % entry["id"], ""
    if step and steps is not None and not found:  # the file is there but gave no status
        return "", "unknown: the step %s of parked line %s cannot be read" % (step, entry["id"])
    if not entry.get("at"):
        return "parked-undated %s" % entry["id"], ""
    if not step:
        return "", ""
    if steps is None:  # nothing says whether the step is done, gone or changed
        return "", "unknown: the step %s of parked line %s cannot be read" % (step, entry["id"])
    parked_at, changed = parse_utc(entry["at"]), parse_utc(found[1])
    if parked_at is None or changed is None:
        return "", "unknown: parked line %s or its step %s has no readable time" % (entry["id"], step)
    return ("parked-pressing %s" % entry["id"] if changed > parked_at else ""), ""


def parked_mode(argv):
    """`--parked <dir> [--now <iso>]`: name each parked entry whose item is open, each other entry's signal, and each park answer older than 10 minutes."""
    ap = argparse.ArgumentParser(prog="stale_pages.py", allow_abbrev=False)
    ap.add_argument("--parked", required=True)
    ap.add_argument("--now")
    args = ap.parse_args(argv)
    now = parse_utc(args.now) if args.now else datetime.datetime.now(datetime.timezone.utc).timestamp()
    if now is None:
        print("unknown: --now is not an ISO time (%s)" % args.now)
        return 2
    try:
        loaded = {}
        for name in ("meta", "items", "answers"):
            with open(os.path.join(args.parked, name + ".json"), encoding="utf-8") as f:
                loaded[name] = json.load(f)
    except (OSError, ValueError) as err:
        print("unknown: cannot read %s.json in %s (%s)" % (name, args.parked, err))
        return 2
    meta, items, answers = loaded["meta"], loaded["items"], loaded["answers"]
    for name, ok in (("meta", isinstance(meta, dict)), ("items", isinstance(items, list)), ("answers", isinstance(answers, list))):
        if not ok:  # a file of the wrong shape is never read as clean or stale
            print("unknown: %s.json is not %s" % (name, "an object" if name == "meta" else "a list"))
            return 2
    lines, unknown = judge_parked(meta, items, answers, now)
    out = lines + unknown
    print("\n".join(out) if out else "parked: clean")
    return 2 if unknown else 1 if lines else 0


def judge_parked(meta, items, answers, now):
    """(the parked and park-answer lines, the `unknown:` lines) for docs in memory: the one judge of --parked and --store.
    `meta` is meta/page's data, `items` and `answers` lists of {"id", "data"}, `now` epoch seconds."""
    entries = lambda rows: [r for r in rows if isinstance(r, dict)]
    data = lambda r: r.get("data") if isinstance(r.get("data"), dict) else {}
    open_ids = {r.get("id") for r in entries(items) if data(r).get("status") != "closed"}
    parked = meta.get("parked") if isinstance(meta.get("parked"), list) else []
    lines = ["parked-open %s" % p["id"] for p in parked if isinstance(p, dict) and p.get("id") in open_ids]
    unknown = []
    waiting = [p for p in parked if isinstance(p, dict) and isinstance(p.get("id"), str) and p["id"] not in open_ids]
    folder, steps = None, None
    if waiting:
        try:
            folder = step_reader().step_folder()
            files = listed_step_files(folder) if folder else []
            if files:  # an empty folder says nothing about any step, so none reads as gone
                steps = statuses_of_files(files, updated=True)
        except ValueError as err:
            unknown.append("unknown: %s" % err)
    for p in waiting:
        line, why = parked_signal(p, steps, folder)
        lines += [line] if line else []
        unknown += [why] if why else []
    for r in entries(answers):
        key = str(r.get("id", ""))
        # A parked line's answer is keyed park.<id>. An item's answer is a park answer only with act park; any other act is never read.
        if not (key.startswith("park.") or data(r).get("act") == "park"):
            continue
        at = parse_utc(data(r).get("at"))
        if at is None:  # an unreadable time is never counted fresh or old
            unknown.append("unknown: the park answer %s has no readable at" % key)
        elif now - at > PARK_ANSWER_MAX_AGE:
            lines.append("park-answer-old %s" % key)
    return lines, unknown


def unread_mode(argv):
    """`--unread <dir>`: name each item answer the writer has not read back, and with the step folder set, each lane to tell of an answer
    and each answered item whose step's lane has no recorded send. Five saved files, the step files and no clock."""
    ap = argparse.ArgumentParser(prog="stale_pages.py", allow_abbrev=False)
    ap.add_argument("--unread", required=True)
    args = ap.parse_args(argv)
    try:
        loaded = {}
        for name in ("meta", "items", "answers", "receipts", "asks"):
            with open(os.path.join(args.unread, name + ".json"), encoding="utf-8") as f:
                loaded[name] = json.load(f)
    except (OSError, ValueError) as err:
        print("unknown: cannot read %s.json in %s (%s)" % (name, args.unread, err))
        return 2
    meta, items, answers, receipts, asks = (loaded[k] for k in ("meta", "items", "answers", "receipts", "asks"))
    for name, ok in (("meta", isinstance(meta, dict)), ("items", isinstance(items, list)),
                     ("answers", isinstance(answers, list)), ("receipts", isinstance(receipts, list)),
                     ("asks", isinstance(asks, list))):
        if not ok:  # a file of the wrong shape is never read as clean or listed
            print("unknown: %s.json is not %s" % (name, "an object" if name == "meta" else "a list"))
            return 2
    woke_text = meta.get("woke")
    woke = parse_utc(woke_text) if woke_text is not None else None
    if woke_text is not None and woke is None:  # an unreadable wake is never read as "no wake"
        print("unknown: meta woke is not an ISO time (%s)" % woke_text)
        return 2
    lines, unknown, note = pass_on_lines(items, answers, receipts, asks, woke, woke_text)
    out = lines + unknown
    print("\n".join(out) if out else "unread: clean")
    if note:
        print(note)
    return 2 if unknown else 1 if lines else 0


def pass_on_lines(items, answers, receipts, asks, woke, woke_text):
    """(the lines of what is left to pass on, the `unknown:` lines, the unchecked-lane note or "") for docs in memory, with
    the env's step folder: what --unread and --store print. `asks` is a list of {"id", "data"}; the other arguments are
    judge_answers' own."""
    entries = lambda rows: [r for r in rows if isinstance(r, dict)]
    data = lambda r: r.get("data") if isinstance(r.get("data"), dict) else {}
    unknown = []
    reader, files, page_repo = None, None, None
    try:
        reader = step_reader()
        folder = reader.step_folder()
    except ValueError as err:
        folder = None
        unknown.append("unknown: %s" % err)
    if folder:
        from question_form import _page_repo  # the one reader of a checkout's origin, as --items uses it
        files = {}
        try:
            files = {slug: (value, error) for slug, value, error in listed_step_files(folder)}
        except ValueError as err:
            unknown.append("unknown: %s" % err)
        page_repo = _page_repo(folder)
    lines, notify, undelivered, unchecked = judge_answers(items, answers, receipts, woke, woke_text, files, page_repo, unknown)
    # An open item whose lane wait is flagged (`holdsLane` true) names its lane, whatever its `waits`. `holds` alone is a merge or PR wait: no lane to name.
    for r in entries(items):
        item = data(r)
        if item.get("status") != "closed" and item.get("holdsLane") is True and not has_text(item.get("lane")):
            lines.append("lane-missing %s (item %s, owner %s)" % (r.get("id"), item.get("n", "?"), item.get("owner", "?")))
    found, bad = ask_lines([(r.get("id"), r.get("data")) if isinstance(r, dict) else (None, r) for r in asks])
    lines += notify + undelivered + found
    noted = noted_answers(items, answers, receipts)
    if noted:
        lines.append(fan_out_line(noted))
    unknown += ["unknown: ask %s is not an object" % k for k in bad]
    note = ""
    if unchecked and reader:  # with no reader, the unknown line above says why nothing was checked
        note = "note: %s is unset, so no step lane was checked" % reader.STEP_FOLDER_ENV
    return lines, unknown, note


def store_mode(argv):
    """`--store <waiting folder>`: every line of --items, --answers, --unread and --parked, from the store on the record
    branch, then the next free item number. Exit 2 unknown, else 1 with a line to act on, else 0."""
    ap = argparse.ArgumentParser(prog="stale_pages.py", allow_abbrev=False)
    ap.add_argument("--store", required=True, metavar="FOLDER",
                    help="the `waiting` folder of the record branch (<collection>/<id>.json): print its wait, kept-answer, "
                         "found-false, home-not-step, unread, delivery and parked lines and the next free item number. A folder "
                         "with no meta/page.json, or an item whose `n` is not a whole number, is unknown (exit 2)")
    args = ap.parse_args(argv)
    from export_page import Stop, store_docs  # lazy, as load_docs: only a folder read needs it
    try:
        docs = {name: store_docs(args.store, name) for name in ("items", "answers", "receipts", "meta", "asks")}
    except Stop as err:
        print("unknown: %s" % str(err).replace("unknown - ", "", 1))
        return 2
    items, answers, receipts, asks = ([{"id": k, "data": v} for k, v in docs[name].items()]
                                      for name in ("items", "answers", "receipts", "asks"))
    named = [dict(v, id=k) for k, v in docs["items"].items()]
    lines = wait_lines(named) + kept_answer_lines(list(docs["items"].items()), list(docs["answers"].items()))
    lines += step_folder_lines(named)
    # No `woke`: a store answer is unread until a receipt reads it, so a wake written there hides none.
    passed, unknown, note = pass_on_lines(items, answers, receipts, asks, None, None)
    parked, parked_unknown = judge_parked(docs["meta"].get("page", {}), items, answers,
                                          datetime.datetime.now(datetime.timezone.utc).timestamp())
    lines += passed + parked
    unknown += [line for line in parked_unknown if line not in unknown]
    for line in lines + unknown:
        print(line)
    if note:
        print(note)
    unnumbered = ["unknown: the n of item %s is not a whole number" % k for k, v in docs["items"].items() if type(v.get("n")) is not int]
    for line in unnumbered:
        print(line)
    if not unnumbered:  # a number skipped over could be handed out again, so none is named
        print("next item number: %d" % (max((v["n"] for v in docs["items"].values()), default=0) + 1))
    if unknown or unnumbered or any(line.startswith(("found-false: unknown", "kept-answer: unknown")) for line in lines):
        return 2
    return 1 if lines else 0


def fan_out_line(noted):
    """The fan-out line for `noted`, the (answer id, item number) pairs of noted_answers."""
    return FAN_OUT_LINE % (len(noted), ", ".join(str(n) for _, n in noted), WORKFLOW_FROM - 1, WORKFLOW_FROM)


def settled_note(item, asked):
    """True when the item already answers what the owner wrote last, at `asked` (a parsed time). A closed item does unless
    he wrote after both its `replied` and its `closed`; with neither time to compare, it does. An open item does when its
    reply is at or after `asked`; with `waits`, `replied` is not trusted, since a wait moves it too."""
    if item.get("status") == "closed":
        ended = [t for t in map(parse_utc, (item.get("replied"), item.get("closed"))) if t is not None]
        return not ended or asked <= max(ended)
    if "waits" in item:
        return False
    return reply_newer_than(item, asked) or (has_text(item.get("reply")) and parse_utc(item.get("replied")) == asked)


def noted_answers(items, answers, receipts):
    """(answer id, item number) for each item answer that holds the owner's written words (a note, or a follow-up's message),
    has no receipt `read` at or after he last wrote (asked_at) and is not settled by its item (settled_note), whatever the wake: the save that wakes a writer is newer
    than `woke`. The arguments are lists of {"id", "data"}, as judge_answers takes them, which names an unreadable `at`."""
    entries = lambda rows: [r for r in rows if isinstance(r, dict)]
    data = lambda r: r.get("data") if isinstance(r.get("data"), dict) else {}
    item_data, reads, found = {}, {}, []
    for r in entries(items):
        item_data.setdefault(r.get("id"), data(r))
    for r in entries(receipts):
        reads.setdefault(r.get("id"), []).append(parse_utc(data(r).get("read")))
    for r in entries(answers):
        key, answer = r.get("id"), data(r)
        if not isinstance(key, str) or key.startswith("park.") or answer.get("parked") is True or key not in item_data:
            continue
        message = answer.get("followup") is True and holds_message(answer)
        if answer.get("act") in ("park", "close") or not (carries_note(answer) or message):
            continue
        asked = asked_at(answer)
        if asked is None or settled_note(item_data[key], asked):
            continue
        if not any(t is not None and t >= asked for t in reads.get(key, [])):
            found.append((key, item_data[key].get("n", "?")))
    return found


def judge_answers(items, answers, receipts, woke, woke_text, files, page_repo, unknown):
    """What is left to pass on, for docs in memory: the one judge of --unread and of the store writer (store_write.pass_on).
    `items`, `answers` and `receipts` are lists of {"id", "data"}. `woke` is the parsed time of `woke_text`, or None.
    `files` is {step id: (parsed value, error text)}, or None when no step folder can be read. `page_repo` is the repo of
    those steps. -> (the answer-unread and answer-needs-reply lines, the notify-step-lane lines, the answer-undelivered
    lines, the homes whose step lane went unchecked). Each thing that cannot be read adds an `unknown:` line to `unknown`."""
    entries = lambda rows: [r for r in rows if isinstance(r, dict)]
    data = lambda r: r.get("data") if isinstance(r.get("data"), dict) else {}
    item_data = {}
    for r in entries(items):
        item_data.setdefault(r.get("id"), data(r))
    reads, receipt_docs = {}, {}
    for r in entries(receipts):
        reads.setdefault(r.get("id"), []).append(data(r).get("read"))
        receipt_docs.setdefault(r.get("id"), []).append(data(r))
    lines, notify, undelivered = [], [], []
    unchecked = []  # the homes a run with no step folder could not check, so its silence is not read as delivered

    def lanes_of(item):
        """The (step, lane) pairs of the item's home. None with no step folder, or for another repo's item, whose step is on that roadmap."""
        if files is None:
            # With no folder a step cannot be looked up, so any one-word name counts as one; `decision <slug>` and prose do not.
            if any(name and not any(c.isspace() for c in name) for name in home_step_names(item.get("home"))):
                unchecked.append(item.get("home"))
            return []
        from question_form import off_page_repo  # the one repo compare, as --items uses it; here, so no step folder needs no hooks/
        if off_page_repo(item.get("repo"), page_repo):
            return []
        return home_lanes(item.get("home"), files, unknown)

    for r in entries(answers):
        key = r.get("id")
        # A park answer is read by the --parked mode, never here: keyed park.<id>, parked: true, or act park.
        if not isinstance(key, str) or key.startswith("park.") or data(r).get("parked") is True or data(r).get("act") == "park":
            continue
        if key not in item_data:
            continue
        at = parse_utc(data(r).get("at"))
        if at is None:  # an unreadable time is never counted read or unread
            unknown.append("unknown: the answer %s has no readable at" % key)
            continue
        item = item_data[key]
        read_back = any(t is not None and t >= at for t in map(parse_utc, reads.get(key, [])))
        # Whatever the wake: the answer that caused this wake is newer than `woke`, and its lane is told now.
        if not read_back:
            notify += ["notify-step-lane %s (item %s, %s, step %s)" % (lane, item.get("n", "?"), key, step)
                       for step, lane in lanes_of(item) if not delivered_to(receipt_docs.get(key, []), lane, at)]
        if routed_answer(item, at) and read_back:
            pass  # sent to the lane already, and the routing receipt says so: listing it again would re-message the lane
        elif woke is None or at < woke:
            times = [parse_utc(read) for read in reads.get(key, []) if read is not None]
            if any(t is not None and t >= at for t in times):
                pass
            elif any(t is None for t in times):
                unknown.append("unknown: the receipt of answer %s has no readable read" % key)
            else:
                lane = item.get("lane")
                lines.append("answer-unread %s (item %s, owner %s, answered %s, %s%s)" % (
                    key, item.get("n", "?"), item.get("owner", "?"), data(r)["at"],
                    "before wake %s" % woke_text if woke is not None else "before wake: none recorded",
                    ", lane %s" % lane if isinstance(lane, str) and lane else ""))
        if asks_back(item, data(r)):
            reply_at = parse_utc(item.get("replied")) if item.get("replied") is not None else None
            if item.get("replied") is not None and reply_at is None and has_text(item.get("reply")):
                unknown.append("unknown: the reply on item %s has no readable replied" % key)
            # With `waits` set, `replied` may be only the wait's own change, so a receipt with `read` at or after the answer clears the line instead:
            # the writer's reply and that receipt come in one wake, and the answer is kept during the wait.
            elif unread_by_writer(item, data(r)) or ("waits" in item and not any(parse_utc(read) is not None and parse_utc(read) >= at for read in reads.get(key, []) if read is not None)) or (
                    "waits" not in item and not (has_text(item.get("reply")) and reply_at is not None and reply_at > asked_at(data(r)))):
                lines.append("answer-needs-reply %s (item %s, owner %s, answered %s)" % (
                    key, item.get("n", "?"), item.get("owner", "?"), data(r)["at"]))
    # A closed item's answer has left answers/, so it is read from `lastAnswer`. An unreadable `at` is judged as new, as home_judged does.
    cutoff = parse_utc(DELIVERY_CUTOFF)
    for r in entries(items):
        item = data(r)
        last = item.get("lastAnswer")
        if item.get("status") != "closed" or not isinstance(last, dict) or last.get("act") == "park":
            continue
        at = parse_utc(last.get("at"))
        if (at is not None and at <= cutoff) or routed_answer(item, at):
            continue
        undelivered += ["answer-undelivered %s (item %s, step %s, lane %s)" % (r.get("id"), item.get("n", "?"), step, lane)
                        for step, lane in lanes_of(item) if not delivered_to(receipt_docs.get(r.get("id"), []), lane, at)]
    return lines, notify, undelivered, unchecked


def routed_answer(item, at):
    """True when the item has a `lane` and a `lastAnswer` whose `at` is the answer's `at` (parsed time `at`): the busy-lane path routed it (SKILL.md, "Already routed")."""
    last = item.get("lastAnswer")
    return has_text(item.get("lane")) and isinstance(last, dict) and at is not None and parse_utc(last.get("at")) == at


def reply_newer_than(item, answered):
    """True when the item has reply text and its `replied` time is after `answered` (a parsed time), or it has reply text and no `replied` key.
    A `replied` that cannot be read is no reply to the answer."""
    if not has_text(item.get("reply")):
        return False
    if "replied" not in item or item["replied"] is None:
        return True
    replied = parse_utc(item["replied"])
    return replied is not None and replied > answered


def has_text(value):
    """True for a string with a non-blank character."""
    return isinstance(value, str) and bool(value.strip())


LEGACY_NOTE = "accepted pick"  # page.html LEGACY_NOTE: the note an old pick carried; it says nothing


def carries_note(answer):
    """True when the saved answer holds the owner's own words that need a written reply: a note with text, not the legacy one, on an answer that is not
    a park or a close (`act`: "That answers it"). A --close-batch of such an answer needs a written reply on the close, and is refused outright when the
    answer asks something back (the refusal in close_batch_mode): the writer answers that with --reply-batch, and only That answers it, or a park, closes it
    (SKILL.md, "Route and close")."""
    note = answer.get("note")
    return has_text(note) and note != LEGACY_NOTE and answer.get("act") not in ("park", "close")


def holds_message(answer):
    """True when the answer's `messages` list holds an entry with text."""
    messages = answer.get("messages")
    return isinstance(messages, list) and any(isinstance(m, dict) and has_text(m.get("text")) for m in messages)


def asks_back(item, answer):
    """True when the saved answer asked something back, as page.html asksBack reads it: a note (carries_note), and a follow-up (a pick or a done task
    sent with text, marked `followup`), a decision's `none` pick or a task whose `done` is not true. A plain pick, and a task note marked done with no
    mark, ask nothing."""
    if answer.get("followup") is True and answer.get("act") not in ("park", "close") and holds_message(answer):
        return True  # a note box cleared on Change leaves no note, but the messages he sent still ask
    if not carries_note(answer):
        return False
    if answer.get("followup") is True:
        return True
    return answer.get("done") is not True if item.get("kind") == "task" else answer.get("choice") == "none"


def asked_at(answer):
    """When the owner last asked (parsed), or None: the answer's `at`, and for a follow-up the latest of its `messages` too, as page.html askedAt reads
    it, so a reply older than a later message has not answered it."""
    at = parse_utc(answer.get("at"))
    messages = answer.get("messages")
    if at is None or answer.get("followup") is not True or not isinstance(messages, list):
        return at
    return max([at] + [t for t in (parse_utc(m.get("at")) for m in messages if isinstance(m, dict)) if t is not None])


def unanswered_message(item, answer):
    """True when the answer holds an owner message (`messages` entry with text) that has no reply covering it (a follow-up's message is refused on a close
    even when a reply covers it: see the refusal in close_batch_mode): the item has no reply text, or its `replied` is
    before that message's time. A reply at the message's time or after covers it. A message with no readable time is not covered."""
    messages = answer.get("messages")
    if not isinstance(messages, list):
        return False
    sent = [m for m in messages if isinstance(m, dict) and has_text(m.get("text"))]
    if not sent:
        return False
    if not has_text(item.get("reply")):
        return True
    if item.get("replied") is None:  # a reply with no time counts as newer, as reply_newer_than reads it
        return False
    replied = parse_utc(item["replied"])
    return replied is None or any(parse_utc(m.get("at")) is None or parse_utc(m.get("at")) > replied for m in sent)


def unread_by_writer(item, answer):
    """True when a follow-up holds a message newer than every time in the item's `lastAnswer`, the record of what the writer read when it
    replied (page.html unreadByWriter reads it the same way). With no `lastAnswer` time, False: `replied` alone then says what was answered."""
    last = item.get("lastAnswer")
    if answer.get("followup") is not True or not isinstance(last, dict):
        return False
    messages = last.get("messages") if isinstance(last.get("messages"), list) else []
    read = [t for t in [parse_utc(last.get("at"))] + [parse_utc(m.get("at")) for m in messages if isinstance(m, dict)] if t is not None]
    asked = asked_at(answer)
    return bool(read) and asked is not None and asked > max(read)


def read_doc(path):
    """(id, data, version) of one fetched document: {id, data, version} as ArtifactData get saves it, or bare data. The id and
    version are None when the file does not say. ValueError with the cause when the file cannot be read as an object."""
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as err:
        raise ValueError("cannot read %s (%s)" % (path, getattr(err, "strerror", None) or err))
    if not isinstance(doc, dict):
        raise ValueError("%s is not a JSON object" % path)
    if isinstance(doc.get("data"), dict) and ("id" in doc or "version" in doc):
        doc_id, version, doc = doc.get("id"), doc.get("version"), doc["data"]
    else:
        doc_id, version = doc.get("id"), None
    if version is not None and not (isinstance(version, int) and not isinstance(version, bool) and version >= 1):
        raise ValueError("%s has a version that is not a whole number above zero" % path)
    return (doc_id if isinstance(doc_id, str) and doc_id else None), doc, version


def overwritten_round(item, answer, reply):
    """The item fields an update adds when it overwrites an exchange: `earlier` with the old one after the ones there. `answer` is the answer being
    written back, `reply` the new reply text or None.
    When `lastAnswer` is another answer (a different `at`): the old `reply` and `replied` join its exchange when they are not newer than the new
    answer, with or without a new reply; with no new reply they are also removed from the item. A newer reply answers the new answer, so it is not
    filed: it stays on the item, or the new reply replaces it. With no `lastAnswer`, a filed `reply` is an exchange of its own.
    When `lastAnswer` is this answer: only a follow-up takes a second reply to it, and a new text files the old one with no answer, since
    `lastAnswer` keeps every message. {} when there is nothing to file."""
    old, answered = item.get("lastAnswer"), parse_utc(answer.get("at"))
    same = isinstance(old, dict) and parse_utc(old.get("at")) == answered
    if same and not (answer.get("followup") is True and has_text(reply) and reply != item.get("reply")):
        return {}
    newer = not same and reply_newer_than(item, answered)
    kept = {"answer": old} if isinstance(old, dict) and not same else {}
    if not newer and has_text(item.get("reply")):
        kept["reply"] = item["reply"]
        if "replied" in item:
            kept["replied"] = item["replied"]
    if not kept:
        return {}
    past = item.get("earlier")
    fields = {"earlier": (past if isinstance(past, list) else []) + [kept]}
    if not newer and not has_text(reply):  # a new reply is already set on the update, so a delete would remove it
        fields.update({k: {"__delete__": True} for k in ("reply", "replied") if k in item})
    return fields


MAIL_ID = re.compile(r"[0-9a-f]{12}")  # the id `mail send` prints; a desktop message_id is longer


def mail_state(mid):
    """The mailbox's word on one sent message: open, taken or unknown, and "unknown: <reason>" when it cannot be read."""
    import mail  # hooks/mail.py; loaded only for a mail id, the one read that starts git
    if not os.environ.get("MAILBOX_REPO"):
        return "unknown: MAILBOX_REPO is not set"
    try:
        return mail.message_status(dict(os.environ), mid)[0]
    except mail.MailError as error:
        return "unknown: %s" % error


def close_batch_mode(argv):
    """`--close-batch|--reply-batch --item <file> --answer <file> [--receipt <file>] [--reply <text>] [--now <iso>] [--done] [--delivered-to <addr> --msg <id>]
    [--item-version <n>] [--answer-version <n>] [--receipt-version <n>]`: print the one ArtifactData batch payload, {"writes": [...], "pinned": bool}: the receipt set, the item
    update and the answer delete (no delete in a reply batch of a follow-up answer, whose reply also keeps its `filed`). --close-batch closes the item (receipt read and filed; status, closed, lastAnswer, and reply with replied).
    --reply-batch leaves it open (receipt read; lastAnswer, reply, replied) and needs --reply. Either keeps an overwritten exchange in `earlier`.
    A version flag, else the fetched wrapper's version, pins its write. With a doc unpinned, stderr
    starts with `unpinned: <docs>` and `pinned` is false. An open item with `waits`, or with `lane` and a `lastAnswer.at` equal to the answer's `at`, is refused unless --done, except a --reply-batch to a follow-up, which leaves the item open, and an answer the owner closed (`act` "close", That answers it). A --close-batch is refused for a note on an answer that asks something back (a follow-up, a task, a comment-only mark), except a decision's plain pick or `none` answer
    with a note and no follow-up, which needs --reply instead, and for an answer whose `messages` hold an owner message that no reply covers (unanswered_message), or any
    owner message of a follow-up, covered or not, whether or not --reply is passed, unless it is a park or That answers it (`act`): a reply never closes a follow-up.
    An item already closed is never refused for either. An answer older than the item's `lastAnswer.at` is refused."""
    ap = argparse.ArgumentParser(prog="stale_pages.py", allow_abbrev=False)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--close-batch", action="store_true")
    mode.add_argument("--reply-batch", action="store_true")
    ap.add_argument("--item", required=True)
    ap.add_argument("--answer", required=True)
    ap.add_argument("--receipt")
    ap.add_argument("--reply")
    ap.add_argument("--now")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--delivered-to")
    ap.add_argument("--msg")
    for name in ("item", "answer", "receipt"):
        ap.add_argument("--%s-version" % name, type=int)
    args = ap.parse_args(argv)
    docs, ids, errors = {}, set(), []
    for name in ("item", "answer", "receipt"):
        path = getattr(args, name)
        if path is None:
            continue
        try:
            doc_id, body, version = read_doc(path)
        except ValueError as err:
            errors.append("the %s: %s" % (name, err))
            continue
        docs[name] = (body, version)
        ids.add(doc_id or (body.get("item") if name == "answer" else None))
    ids = {i for i in ids if isinstance(i, str) and i}
    if errors:  # name the id when any readable doc gives it, so the refusal says which close failed
        print("unknown: close of %s refused: %s" % (", ".join(sorted(ids)) or "the item", "; ".join(errors)))
        return 2
    if len(ids) != 1:
        print("unknown: the item, answer and receipt do not name one id (%s)" % (", ".join(sorted(ids)) or "none named"))
        return 2
    doc_id = next(iter(ids))
    answer, answer_version = docs["answer"]
    item, item_version = docs["item"]
    for name in ("item", "answer", "receipt"):
        given = getattr(args, name + "_version")
        if given is not None and given < 1:
            print("unknown: --%s-version of %s is not a whole number above zero" % (name, doc_id))
            return 2
    # A flag version wins over the wrapper's.
    versions = {"item": args.item_version or item_version, "answer": args.answer_version or answer_version,
                "receipt": args.receipt_version or (docs["receipt"][1] if "receipt" in docs else None)}
    # An item with a wait, or one routed to its lane, stays open until the receiver reports the act done (SKILL.md, "Route and close").
    # A lane with a plain pick (no matching lastAnswer) is not routed, so it closes.
    # A reply batch to a follow-up leaves the item open, so no done report is owed first. That answers it is the owner's own close, so none is owed either.
    reply_only = args.reply_batch and answer.get("followup") is True
    if ("waits" in item or routed_answer(item, parse_utc(answer.get("at")))) and item.get("status") != "closed" and not args.done and not reply_only and answer.get("act") != "close":
        print("unknown: item waits for a done report (%s has waits or is routed to its lane; pass --done once the act is done)" % doc_id)
        return 2
    if answer.get("unacted") and item.get("status") != "closed" and not args.done:
        print("unknown: item waits for a done report (%s was closed over a %s no session has acted on; act on it, then pass --done)" % (doc_id, answer["unacted"]))
        return 2
    if parse_utc(answer.get("at")) is None:
        print("unknown: the answer of %s has no readable at" % doc_id)
        return 2
    last_at = parse_utc(item["lastAnswer"].get("at")) if isinstance(item.get("lastAnswer"), dict) else None
    if last_at is not None and parse_utc(answer.get("at")) < last_at:
        print("unknown: the answer of %s is older than the item's lastAnswer: a later answer holds the item" % doc_id)
        return 2
    now = args.now if args.now else datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if parse_utc(now) is None:
        print("unknown: --now is not an ISO time (%s)" % now)
        return 2
    reply = args.reply
    if args.reply_batch and not has_text(reply):
        print("unknown: the reply batch of %s needs a written reply (--reply <text>)" % doc_id)
        return 2
    # A close never answers a pick's comment: the card leaves the page on That answers it (act close) or a park, and the writer answers a comment with --reply-batch. Neither
    # refusal covers an item already closed (a chat answer closed it): that close only writes the receipt and deletes the answer. A decision's pick with a note and no follow-up,
    # no comment-only mark and no uncovered message asks nothing back: a "None of these" closes with a written reply (decision rework-leaves-page), and so does a pick saved
    # before the follow-up mark, whose note keeps its old reading (decision answered-returns-waiting).
    live = args.close_batch and item.get("status") != "closed"
    plain_note = (item.get("kind") != "task" and answer.get("followup") is not True and answer.get("commentOnly") is not True
                  and not unanswered_message(item, answer))
    if live and carries_note(answer):
        if not plain_note:
            print("unknown: the answer of %s carries a note: a close does not answer it. Answer it with --reply-batch (a written reply that keeps the item open); "
                  "only the owner's That answers it closes it" % doc_id)
            return 2
        if not has_text(reply):
            print("unknown: the answer of %s carries a note: it needs a written reply (--reply <text>)" % doc_id)
            return 2
    # A message he sent with no note (a cleared box) still waits: a follow-up's message is never answered by a close, even with a reply at or after it, because a reply never
    # closes a follow-up (owner, 20:18 CST Dec 16). Another answer's message is refused until the item's reply covers it. A --reply on the close covers neither: the writer
    # answers with --reply-batch.
    if live and answer.get("act") not in ("park", "close") and (unanswered_message(item, answer) or (answer.get("followup") is True and holds_message(answer))):
        print("unknown: the answer of %s holds an owner message that a close does not answer, with or without a reply. Answer it with --reply-batch (a written reply that keeps the item open); "
              "only the owner's That answers it closes it" % doc_id)
        return 2
    sending = args.delivered_to is not None or args.msg is not None
    if sending and not (has_text(args.delivered_to) and has_text(args.msg)):
        print("unknown: close of %s refused: --delivered-to and --msg go together, each with text" % doc_id)
        return 2
    sends = docs["receipt"][0].get("delivered", []) if "receipt" in docs else []
    if not isinstance(sends, list):  # the receipt write is a set, so a record it cannot carry would be lost
        print("unknown: close of %s refused: the receipt's delivered is not a list" % doc_id)
        return 2
    if sending and MAIL_ID.fullmatch(args.msg.strip()):
        state = mail_state(args.msg.strip())
        if state != "taken":  # a `sent` line proves a push only (decision session-messages, "Receipt")
            print("unknown: close of %s refused: mail %s is not taken (%s), so it is not recorded as delivered. Close with no "
                  "--delivered-to, and record the send once `mail status %s` prints taken"
                  % (doc_id, args.msg.strip(), state, args.msg.strip()))
            return 2
    if sending:
        sends = sends + [{"addr": args.delivered_to.strip(), "msg": args.msg.strip(), "at": now}]
    last = {k: answer[k] for k in ("choice", "done", "note", "at", "commentOnly", "messages", "followup") if k in answer}
    fields = {} if args.reply_batch else {"status": "closed", "closed": now}
    fields["lastAnswer"] = last
    if has_text(reply):
        fields.update(reply=reply, replied=now)
    fields.update(overwritten_round(item, answer, reply))
    receipt = {"op": "set", "collection": "receipts", "doc_id": doc_id, "data": {"read": now} if args.reply_batch else {"read": now, "filed": now}}
    if args.reply_batch and answer.get("followup") is True:  # its pick is acted on at once, so the reply keeps the filing the page shows
        receipt["data"]["filed"] = (docs["receipt"][0].get("filed") if "receipt" in docs else None) or now
    if sends:
        receipt["data"]["delivered"] = sends
    update = {"op": "update", "collection": "items", "doc_id": doc_id, "data": fields}
    delete = {"op": "delete", "collection": "answers", "doc_id": doc_id}
    unpinned = [name for name in ("item", "answer", "receipt") if versions[name] is None and (name != "receipt" or "receipt" in docs)]
    for name, write in (("receipt", receipt), ("item", update), ("answer", delete)):
        if versions[name] is not None:
            write["if_version"] = versions[name]
    if unpinned:  # the live get shape is unverified, so an unpinned close is printed, never refused
        print("unpinned: %s" % ", ".join(unpinned), file=sys.stderr)
    # A reply to a follow-up keeps its record: it holds the pick the page draws until That answers it.
    kept = args.reply_batch and answer.get("followup") is True
    payload = {"writes": [receipt, update] + ([] if kept else [delete]), "pinned": not unpinned}
    # A plain pick on an item with a lane was never relayed: the closer tells that lane (SKILL.md, step 1 of "Route and close").
    if not args.reply_batch and has_text(item.get("lane")) and item.get("status") != "closed" and not routed_answer(item, parse_utc(answer.get("at"))):
        payload["notify"] = item["lane"].strip()
        print("notify-lane %s" % payload["notify"], file=sys.stderr)
    print(json.dumps(payload, indent=1))
    return 0


AWAITING_ROW = re.compile(r"  \[(?P<who>.+) — (?P<at>\d{4}-\d\d-\d\dT\S+)\]")  # exactly two spaces: a text line has six
AWAITING_ELIDED = re.compile(r"  \[\d+ comments? elided")
AWAITING_BRACKET = re.compile(r"  \[")  # any two-space bracket row; a shape that is not a comment row or a known header row is unknown
AWAITING_HEADER_ROW = re.compile(r"  \[(?:location|anchored at|region of|on text)\]")
AWAITING_CUT = re.compile(r"\[\d+ more threads? not listed")
AWAITING_FIRST_PAGE = re.compile(r"(?:\d+|No) comment threads?\b")
AWAITING_CLAUDE = "Claude (via the user)"  # the tool's one label for Claude's comment; a viewer named Claude Reyes is not it
AWAITING_END_LABELS = ("Done", "Deviations", "Next")  # the bold labels that end the Input Needed section
AWAITING_LABEL = re.compile(r"\*\*(?P<name>Input Needed|%s):?\*\*:?" % "|".join(AWAITING_END_LABELS))
AWAITING_COUNT = re.compile(r"(?:> )?(?:- )?(?:\*\*)?Awaiting reply:(?:\*\*)? (\d+)\b")


def awaiting_threads(text):
    """Parses threads.txt. Returns (threads, unknown): each thread is a dict of id, status, rows (who, at) and location."""
    threads, unknown, cur, cuts, last_head, seen = [], [], None, [], -1, set()
    lines = [line.rstrip() for line in text.splitlines()]  # a trailing space must not hide a header or a row
    for i, line in enumerate(lines):
        head = re.fullmatch(r"Thread (\S+)", line)
        if head:
            last_head = i
            status = lines[i + 1].strip() if i + 1 < len(lines) else ""
            cur = {"id": head.group(1), "rows": [], "location": None,
                   "status": "open" if status.startswith("open") else "resolved" if status.startswith("resolved") else None}
            if cur["id"] in seen:
                # A page appended twice: its rows go to a copy that is never listed, so no thread is named twice.
                unknown.append("unknown: thread %s appears twice" % cur["id"][:8])
                continue
            seen.add(cur["id"])
            threads.append(cur)
            if cur["status"] is None:
                unknown.append("unknown: thread %s has no open or resolved status line" % cur["id"][:8])
        elif AWAITING_CUT.match(line):
            cuts.append((i, line))
            cur = None
        elif cur is not None:
            row = AWAITING_ROW.fullmatch(line)
            if line.startswith("  [location] "):
                cur["location"] = line[len("  [location] "):].strip()
            elif row:
                cur["rows"].append((row.group("who"), row.group("at")))
            elif AWAITING_BRACKET.match(line) and not AWAITING_HEADER_ROW.match(line) and cur["status"] != "resolved":
                # A resolved thread cannot be awaiting, so a row it hides is no cut. An open thread's elided row may hide the last comment.
                what = "has elided comments" if AWAITING_ELIDED.match(line) else "has a row of an unknown shape (%s)" % line[:40]
                unknown.append("unknown: thread %s %s" % (cur["id"][:8], what))
    # A cut line is read through when a later page's thread block follows it; with none after it, the list is cut.
    unknown += ["unknown: the read is cut (%s)" % line[:60] for i, line in cuts if i > last_head]
    for t in threads:
        if t["status"] == "open" and not t["rows"] and not any(t["id"][:8] in u for u in unknown):
            unknown.append("unknown: open thread %s has no comment rows" % t["id"][:8])
    return threads, unknown


def awaiting_input_needed(lines):
    """The text after the first bold Input Needed label, up to the next bold Done, Deviations or Next label, else ''.
    This is a second parser of the report form beside lint/report_guard.py report_section. It stays because that one reads
    only a blockquoted block (report.md may carry unquoted lines) and its module loads the whole hook layer. It must accept
    the same label forms: a colon inside or after the bold, a blockquote, and text on the label line."""
    body, inside = [], False
    for line in lines:
        label = AWAITING_LABEL.match(line)
        if label and label.group("name") in AWAITING_END_LABELS:
            if inside:
                break
        elif label and not inside:
            inside = True
            body.append(line[label.end():])
            continue
        if inside:
            body.append(line)
    return "\n".join(body)


def awaiting_report(report, waiting):
    """The report-missing and report-count lines for the awaiting id8s `waiting`: none when the report is right."""
    lines = [re.sub(r"^\s*>[ \t]?", "", line).rstrip() for line in report.splitlines()]  # a blockquote marker and trailing space are no part of a line
    body = awaiting_input_needed(lines)
    out = ["report-missing " + t for t in waiting if not re.search(r"(?<![0-9a-f])%s(?![0-9a-f])" % t, body)]
    counts = [m.group(1) for m in map(AWAITING_COUNT.match, lines) if m]
    wrong = [c for c in counts if int(c) != len(waiting)]
    if not counts or wrong:
        out.append("report-count %s expected %d" % (wrong[0] if wrong else "none", len(waiting)))
    return out


def awaiting_mode(argv):
    """`--awaiting <dir>`: name each open thread whose last comment is not Claude's, from threads.txt, and check report.md lists them."""
    ap = argparse.ArgumentParser(prog="stale_pages.py", allow_abbrev=False)
    ap.add_argument("--awaiting", required=True)
    args = ap.parse_args(argv)
    try:
        with open(os.path.join(args.awaiting, "threads.txt"), encoding="utf-8") as f:
            text = f.read()
    except (OSError, ValueError) as err:
        print("unknown: cannot read threads.txt in %s (%s)" % (args.awaiting, err))
        return 2
    if not text.strip():
        print("unknown: threads.txt in %s is empty" % args.awaiting)
        return 2
    # The header is the first line before any Thread line; the tool's notice lines above it are skipped.
    # A file that reaches a Thread line first is a continuation page, which lists only some of the threads.
    above = []
    for line in text.splitlines():
        if re.fullmatch(r"Thread \S+\s*", line):
            break
        above.append(line.strip())
    if not any(AWAITING_FIRST_PAGE.match(line) for line in above):
        print("unknown: threads.txt does not start with the first page")
        return 2
    threads, unknown = awaiting_threads(text)
    waiting = [t for t in threads if t["status"] == "open" and t["rows"] and t["rows"][-1][0] != AWAITING_CLAUDE]
    lines = ["thread-awaiting %s (last comment %s, %s)" % (t["id"][:8], t["rows"][-1][1], t["location"] or "no location") for t in waiting]
    if unknown:
        print("\n".join(lines + unknown))
        return 2
    try:
        with open(os.path.join(args.awaiting, "report.md"), encoding="utf-8") as f:
            report = f.read()
    except FileNotFoundError:
        report = None
    except (OSError, ValueError) as err:  # a report that is there and cannot be read is never read as absent
        print("unknown: cannot read report.md in %s (%s)" % (args.awaiting, err))
        return 2
    if report is not None:
        bad = awaiting_report(report, [t["id"][:8] for t in waiting])
        print("\n".join(bad) if bad else "awaiting-report: ok (%d listed)" % len(waiting))
        return 1 if bad else 0
    print("\n".join(lines) if lines else "awaiting: clean")
    return 1 if lines else 0


def main(argv):
    if "--close-batch" in argv or "--reply-batch" in argv:
        return close_batch_mode(argv)
    if "--store" in argv:
        return store_mode(argv)
    if "--unread" in argv:
        return unread_mode(argv)
    if "--awaiting" in argv:
        return awaiting_mode(argv)
    if "--parked" in argv:
        return parked_mode(argv)
    if "--session-line" in argv:
        return session_mode(argv)
    if "--page" in argv:
        return single_page(argv)
    if not argv:
        sys.exit("usage: stale_pages.py <fetched-dir> [<repo root> ...]\n"
                 "       stale_pages.py --page <fetched.html> [--write <out.html>] [--main <page.html>]\n"
                 "       stale_pages.py --parked <dir> [--now <iso>]\n"
                 "       stale_pages.py --unread <dir>\n"
                 "       stale_pages.py --store <waiting folder>  (every line of the store, and the next free item number)\n"
                 "       stale_pages.py --close-batch|--reply-batch --item <file> --answer <file> [--receipt <file>] [--reply <text>] [--now <iso>] [--done]\n"
                 "                      [--delivered-to <addr> --msg <id>] [--item-version <n>] [--answer-version <n>] [--receipt-version <n>]\n"
                 "       stale_pages.py --awaiting <dir>")
    import layout  # batch mode only
    fetched, roots = argv[0], argv[1:] or default_roots()
    with open(TEMPLATE, encoding="utf-8") as f:
        template = f.read()
    try:
        repos = [layout.live_pages([root]) for root in roots]  # one list per root: two roots with one folder name stay two repos
    except layout.LayoutError as err:
        sys.exit("stale_pages: %s" % err)
    counts = {"current": 0, "behind": 0, "unknown": 0, "not-found": 0, "other-account": 0}
    unbaked = 0
    for pages in repos:
        judged = [(owner, url) + verdict(url, fetched, template) for owner, url in pages]
        # A fetched .html file, even an empty one, is a read. A link with none, beside a read link, is another account's.
        read = any(fetched_text(url, fetched) is not None for _, url, _, _ in judged)
        for owner, url, word, why in judged:
            if read and fetched_text(url, fetched) is None:
                word, why = "other-account", "not read from this account; another link of the repo was"
            counts[word] += 1
            print("%s: %s%s (%s)" % (word, owner, " - " + why if why else "", url))
            if word in ("current", "behind"):  # the page was read, so the fetched file exists
                line = unbaked_line(fetched_text(url, fetched), owner)
                if line:
                    unbaked += 1
                    print(line)
    print("waiting pages: %d current, %d behind, %d unknown, %d not-found%s"
          % (counts["current"], counts["behind"], counts["unknown"], counts["not-found"],
             ", %d other-account" % counts["other-account"] if counts["other-account"] else ""))
    return 0 if counts["current"] == sum(map(len, repos)) - counts["other-account"] and not unbaked else 1


if __name__ == "__main__":
    try:  # the script needs no hooks/ folder (see its docstring): with none reachable it runs with the stream's own encoding
        import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    except ImportError:
        pass
    else:
        utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
