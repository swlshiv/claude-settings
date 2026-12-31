# Prior work: find what exists and remold it

Prior work is what already exists for a job: a test, record, debt, note, step, skill, guard or capability. This record is the concept's one home. The glossary row `prior work` holds the practice: find it with one search, then remold it (reshape, merge or replace it in place). Make a new one only when nothing fits. Say "remold", not "extend", for this idea (owner, 17:57 CST, Dec 5, 2026, below).

The guard covers new gripes only. The same one-search practice is also checked at commit time for a Case trailer `Case: new` by guard `case-new-searched` (decision `case-new-searched`), in addition to the sheet-gripe check. Notes, debts, decisions and steps are not gated (owner, 15:03 CST, Dec 2, 2026, and 18:16 and 18:17 CST, Dec 5, 2026, below). Notes get a duplicate list at each merge, once built; the rest stay ungated until each has an incident.

## Ruling

The owner's words, 18:16 and 18:17 CST, Dec 5, 2026, on notes and feedback: "feel like notes/feedback specifically are meant to be super fast, but we certainly need a way to aggregate them at a cadence and have them be read/deduplicated/moved" and "maybe per merge or whenever the same time that one ci job runs that generates/updates the pages it runs the deudps then?"

The rest is our reading, not the owner's words. No write-time gate on notes. A duplicate list is made at each merge, beside the merge tool's page step, and triage merges or moves the notes. Not built: roadmap step `notes-duplicate-list` (todo, on `origin/roadmap`). The kind table in the plan the owner passed at 17:57 CST, Dec 5 (below) is dropped for notes by this ruling. Debts, decisions and roadmap steps stay ungated until each has an incident.

The owner's words, 17:57 CST, Dec 5, 2026, on the concept's name, and "go" on the plan the same minute: "'extend' is a word to be cautious of, I'd say like remold is the right concept; extend feels more like append only".

The owner's words, 15:03 CST, Dec 2, 2026, "go", on the option: "53a (my pick): the revised route. One search tool that takes plain words, matches word forms (root of four letters or more), prints each hit and a "0 hits" line. The guard accepts a "none" only from that line, and also checks a "none" in a message to a lane and in the question box. Check-before-add covers gripes and rulings only: a new gripe line needs the search and one of new, fits, or changes; rulings get it by widening the existing past-rulings search to the ledger gripes, notes and todo list. No on-screen marking. Gain: both of today's misses are closed where you would be hurt by them. Lose: a "none" in a chat reply to you is still caught only at the end of the turn, and notes, debts and roadmap steps are not gated."

The owner's earlier words, 14:14 CST, Dec 2, 2026: "yeah shared savings gap good find agree, and agree on latter too but [...] plan yannoo" (a clause cut here, the owner's words otherwise as typed); and: "before someone decides a ruling, or like here for example before you decide to add a new gripe, did u check the list? does it fit in it? is it rly new? is it not?"

Status: the open sheet this check reads is to be ported to roadmap steps and archived (decision `open-work-to-roadmap`, ruling 18:04 CST Dec 5, 2026; not built). The check stays until the port lands.

## Picks (lane's, not owner rulings)

- Pick (lane's): the refusal is rule id `check-before-add` (deny, in `hooks/guard_search_claim.py`, `gripe_hit`). It stops an Edit, MultiEdit or Write of a sheet file (`ledger/<repo>-open-work.md`) that adds a top-level bullet (a line that starts `- `) under the sheet's `## Open gripes` section, unless the mark and the window below both hold.
- Pick (lane's): the mark. The bullet states one result: `Check: new`, `Check: fits <id>` or `Check: changes <id>`.
- Pick (lane's): the window. The search is an `item-search` call that ran earlier in this session, or in an agent this session spawned. Its printed last line names that sheet among its stores (`search_claims.covers_sheet_file`). A plain grep or a Read of the sheet is no item-search here: the tool matches word forms, a grep does not.
- Pick (lane's): `--in <path>` (repeatable) names the sheet in the stores line, so a session with no stores file can run the search in one call.
- Pick (lane's): built. The check requires that the search shares a word root with the gripe's first line, less its `Check:` mark (`search_claims.covers_sheet_file`, which reads the roots of the search the tool printed). Each added gripe needs its own such search.
- Pick (lane's): the gripe id is the words before the first colon of the bullet's first line, lower case, with bold marks cut (`search_claims.gripe_id`). A line with no colon has no id. A new first line is a reword, not an add, only when its id is the id of a bullet that the edit removes; every other new first line is an add, whether the edit is an Edit, a MultiEdit or a whole-sheet Write.
- Pick (lane's): the guard proves the search ran and a result is stated. It never judges whether the gripe is new, so a truly new gripe passes with its search, and a search that printed hits does not stop `Check: new`. The reader of the sheet's section and of the stated result is `lint/search_claims.py` (`gripe_bullets`, `added_gripes`, `CHECK_MARK_RE`).

## What it reads, in order

- The path. A path that does not hold `open-work` stops the check: no import, no read. A path that holds it must also match the sheet file name (`SHEET_FILE_RE`); `docs/open-work.md` outside a `ledger` folder is not a sheet.
- The section. The heading is a prefix match: `## Open gripes` and the real `## Open gripes, not yet planned` both open it, and it runs to the next `## ` line. A `###` heading stays inside. A heading or a bullet inside a code fence counts for nothing.
- The edit. The sheet is read from disk, and the text the call leaves is built from the call (`guard_paths.write_result_texts`, the one home of an edit's before and after text; a Write to a sheet that does not exist yet adds to an empty one). A bullet counts by its first line. A nested bullet, an edit of an old bullet, a reworded bullet (one gone, one added, with the same gripe id) and a bullet under another heading add no gripe. A bullet with a new or no id is an add even when another bullet goes in the same edit. An edit whose new text holds no line that starts `- ` reads nothing.
- The search. The session transcript is read once, when the edit adds a gripe, through `search_claims.searches`. The sheet's name must appear in the printed stores line (or the `ledger` folder that holds it), so a search of another repo's sheet or of `docs/notes` alone does not count. A search by an agent the session spawned counts, read only when the session's own searches do not cover the sheet, as the send side of decision `search-claim-matches-search` does (`search_claims.agent_searches`). A search a lane ran and relayed in a message does not.
- An unreadable or missing transcript allows with one stderr line when every added gripe states its result, as the send side does. A gripe with no stated result is refused whether or not the transcript can be read. An override lifts the refusal. A sheet that cannot be read allows with one stderr line, `the sheet could not be read`: unknown is not clear.

The refusal says what to run and what to add (`bin/item-search --in <the sheet being edited> <words of the gripe>`, then one of the three marks; `--in` names the sheet in the stores line, so a session with no stores file complies in one call), and names no refused path. It lists what is missing. The refusal's code is in `hooks/guard_search_claim.py`, the guard file of decision `search-claim-matches-search`. That decision holds the tool, the matcher and the send side. The owner's 15:03 ruling above also rewrote that decision.

## The words trigger the search

Owner, 21:00 CST Dec 27, 2026: "there's like a bin command we have bin prior work or something? Idk how to mechanically trigger u to use that command ideally if u could patch that gap so me saying prior work triggers the bin command i'd aprpeciate it". A typed owner message that says "prior work" or "prior-work" makes `hooks/local_time.py` print the `bin/item-search --prior-work` command (`PRIOR_WORK_LINE`). Quoted lines and a leading app block do not count. It blocks nothing. Cost, read from the code: one pattern match per owner message, no process and no file. Case `case_prior_work_words_name_the_search` (`hooks/test_local_time.py`) checks which messages print the line.

## Incident, risk and cost

Incident, Dec 2, 2026: a planning session queued a new gripe to the open sheet ("nothing checks at a resume that every lane has a next item") without searching the sheet first. A related item already stood there (the every-reply judge). Its search of the sheet the same day, for an item the owner remembered, read a part of the file only and missed the nearest match.

The mistake: adding to a list that other lanes work from without checking that the list already holds the item. The harm: the same work is queued twice or the new line splits an item it should remold, and the owner meets the duplicate later.

Risk kind: named incident, Dec 2, 2026.

Cost of the guard, per guarded act. It starts no new process and writes no file, log or timer: the guard's own process does all of it. Measured Dec 2, 2026 with the open counter of the `check-before-add` family in `hooks/test_guard.py`, which counts opens of the session transcript in one guard run: an Edit of a sheet that adds a gripe opens the transcript at most once (measured: once), and an Edit of a file that is not the sheet opens no transcript (pinned by that family's cost pin).

- An Edit, MultiEdit or Write of a path with no `open-work` in it stops at one string test and opens no transcript (pinned by `hooks/test_guard.py`).
- A sheet edit whose new text holds no line that starts `- ` stops before any read, by the code (`_gripe_texts`). Not pinned.
- A sheet edit that may add a gripe reads the sheet at most once, by the code, not pinned. It opens the session transcript at most once, when it adds a gripe (pinned by `hooks/test_guard.py`). The agent transcripts are listed and read only when the session's own searches leave the sheet uncovered, not pinned.
- The item-search tool costs at most one process per search, as in decision `search-claim-matches-search`.
- `bin/item-search --prior-work` costs 5 processes on a first run (itself, one `gh api` pull-request search, and one each of `git for-each-ref`, `git log` and `git grep` of the roadmap ref), with no network git verb, and only when a session runs it. It then saves an index in the git folder (S2b), so a run with no new commit costs 2 processes and writes no file. The spawn check that reads its output starts none (decision `spawn-searches-existing-builds`).

False alarms the check can raise, and how each is handled:

- A truly new gripe: allowed, with its search. The guard never judges "new".
- A gripe that fits: states `Check: fits <id>`, allowed. A search that printed hits and a `Check: new` also passes: judging that is the reader's job, not the guard's.
- A reword of an old bullet that keeps its id, a nested note under it, an edit elsewhere in the sheet: no new top-level gripe, allowed.
- A search that ran before a compaction: still in the transcript, so it counts.
- A gripe added by a lane that did not search, and whose session spawned no agent that searched the sheet: refused, and the search is run first.

Known gaps, named so they are not read as covered:

- A reword that changes the id counts as one gone and one added, so it owes the mark and the search. A bullet with no colon has no id, so a reword of it counts the same.
- A sheet edit made through a shell command (`sed`, a script, a redirect) is not read. Only the Edit, MultiEdit and Write tools are.
- The search may be a poor one: the guard checks that the sheet was searched and that the search shares one word root with the gripe's first line, not that it searched well.
- Notes, debts, decisions and roadmap steps are not guarded at write time (owner, 15:03 CST and 18:16 and 18:17 CST, Dec 5, 2026, above). Debts, decisions and steps stay that way until each has an incident. The notes duplicate list is not built (roadmap step `notes-duplicate-list`).

Build: `hooks/guard_search_claim.py` (`gripe_hit`, called first in `hit(call)`), `lint/search_claims.py` (`gripe_bullets`, `added_gripes`, `CHECK_MARK_RE`, `covers_sheet_file`, `user_store_paths`). Red cases: `tests/guard/s43882-check-before-add.py`, family `check-before-add` in `hooks/test_guard.py`.

Kind: process
Home: hooks/guard_search_claim.py
