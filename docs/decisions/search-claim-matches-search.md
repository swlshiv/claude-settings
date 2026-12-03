# A Sheet check line must rest on a search that ran

## Ruling

A reply line that starts `Sheet check: <words searched> -> <lines found or none>` claims a search ran. The Stop hook (`lint/report_guard.py`, rule id `search-claim-matches-search`) refuses the reply unless an earlier call of the same session backs it. Owner grant, 2026-11-30 14:00 CST: "approved", under the Sim Manager's line that the guard owed on the open sheet must make a search line match a search really run, after its second miss that day. The owner's first ask, 2026-11-29 02:39 CST, is the open sheet's top-section line 23 (each feed and pick carries a `Sheet check:` line, and lanes refuse a feed without it). That ask checks only that the line is there. This record adds the match. It extends line 23.

The rule has two sides. The Stop side judges lines in the reply. The send side judges lines in a send (`SendMessage`, `mcp__ccd_session_mgmt__send_message`, `mcp__claude-code-remote__send_message`) before it leaves, so a feed with an unbacked line is refused, not corrected after the fact. Both read a line with the one matcher, `lint/search_claims.py`.

What the check reads, in order:

- Each reply row that starts `Sheet check:` (a bullet, a list number or bold marks may come first, and the bold may close before the colon: `**Sheet check**:`) and holds an arrow (`->`, `→` or `=>`). A row with a `<placeholder>`, a blockquote with no report label, a row another writer's label opens, a fenced row, and a line that does not start the row are no claim (the form itself, a relayed line, an example).
- A term is a comma, semicolon, bar, "and" or "or" part of the words before the arrow. Each term needs a search that ran before the reply, whose pattern holds each word of the term (case ignored, a trailing `s` dropped, and `\s`, `\|`, a dot or `[ -]` between words read as a gap) and that reads the open sheet itself, judged per pipeline segment: its own path words name `ledger/<repo>-open-work.md` (or the `ledger` folder), or, for a grep with no path that reads a pipe, an earlier segment of the same pipeline does (`git show <ref>:ledger/<repo>-open-work.md | grep -n x`). A ledger word in another segment, in a `&&` or `;` neighbour or in another path (`hooks/ledger_writer.py`) covers nothing.
- A search is a Grep call, a whole Read (no offset, no limit), a shell grep (`grep`, `egrep`, `fgrep`, `rg`, `ag`, `git grep`, `git log -S`, `-G` or `--grep`, `Select-String`, `findstr`), or an `item-search` call (below). A compound command is cut into segments first, so `git show <ref>:<file> | grep -n x` counts, with the path in its first segment, and a `git grep` counts only when its own pathspec names the file. Exit 2, a failed call, and output that says the file or ref is missing back nothing.
- A line that says none (`NONE_RESULT_RE`) is backed only by an `item-search` call whose printed last line is `0 hits in <stores> for <words>`, whose stores name the open sheet (or the ledger folder) and whose words hold the term's word forms (`search_claims.backed`, the one test). A grep that exits 1 backs no none: it matches the word as written, and the Dec 2, 2026 incident was a `grep prune` that exited 1 on a sheet line that says "pruning". A whole Read backs no none. The tool's three printed hits refuse a none of the same words. A line that names found lines (`-> 75`) still rests on any search of the sheet, as before.
- An agent the session spawned counts when its own search covers the sheet. Its transcript is read only for a line that the session's own searches leave unbacked.
- A reply that asks a question and says none of the open sheet, the ledger or open work, or says "the repo has no", must carry a `Sheet check: <term> -> none` line. A sentence says none when an existence verb meets "no" or "none" ("has no", "adds no", "there is no", a sentence that opens "No ... adds"), names a place (the sheet, the ledger, the repo, PRs, branches, main), and is no question, negation, modal, condition, quote or code span. Only a none that names the sheet, the ledger, open work or "the repo has no" arms the demand: a bare question mark never does, so "The PR has no conflicts. Want me to merge it?" passes. The line is then judged as above.
- A none "in any state" of PRs also needs a PR search over every state with the words of a Sheet check term: `gh pr list --state all`, `gh search prs`, or `gh api` with `state=all`. A plain `gh pr list` shows open PRs only and backs nothing.

## The send side

Rule id `search-claim-matches-search`, deny, in `hooks/guard_search_claim.py` (`hit(call)`, family `search-claim-matches-search`, decision `guard-split-by-family`). It runs on every judged call, and a call that is not a send, or whose message holds no `Sheet check` text, stops at one test.

- The message's rows are read as the Stop side reads a reply (`search_claim_rows` in `lint/report_guard.py`): fenced rows, a blockquote with no report label, a quoted line, a line that does not start its row and a template line with `<placeholders>` are no claim. A bold label (`**Sheet check**:`) counts.
- Each line is judged by `search_claims.backed` against the searches in the session transcript that came back before the send. No order rule is needed: a search that is not in the transcript yet did not run. A search by an agent the session spawned counts, read only for a line the session's own searches leave unbacked (`search_claims.agent_searches`, shared with the Stop side).
- An unreadable or missing transcript allows with one stderr line: unknown is not clear. An override lifts the refusal.
- The reason says how to pass: run the search over the sheet file, then send again. Steps are under `Search-claim guard (a send)` in decision `guard-remedy-not-to-owner`.
- Only the `Sheet check:` form is judged, as in the pick below. The text field of the `mcp__ccd_session_mgmt__send_message` tool joined `TEXT_FIELDS` in `hooks/answered_claims.py`, so the answered-claim guard now reads that send too.

## The search tool, `bin/item-search`

`bin/item-search <words...>` (Windows `bin\item-search.cmd`) searches the stores that hold a repo's items. Its body is `search_claims.main` in `lint/search_claims.py`, the one home; the launcher is thin. It runs in a repo: the folder that holds `.git` at or above the working directory.

- Words are plain: case ignored, stop words dropped. A word matches any word that starts with its root. The root is the word with one of `ing`, `ed`, `es`, `er`, `s` or `e` cut, and only when four letters or more remain (`search_claims.root`). So "prune", "pruned", "pruning" and "prunes" meet; "need" stays whole and never matches "new". A shorter word matches itself, with an `s` or `es`.
- Pick (the builder's): a hit is a line that holds a form of every word, not of any word. A search for "merge queue" finds the lines that hold both. A none of one word is a search of that word alone.
- Output: `path:line: text` per hit (at most 40, then `(N more hits not shown)`), then always `N hits in <stores> for <words>`, `0 hits in ...` for none. Exit 0 on hits and on none, so the exit code never tells one from the other. Exit 2: no word, or no store.
- `--in <path>` (repeatable): searches that file or folder after the stores and names it in the stores line, so a session with no stores file can name the sheet it needs (decision `check-before-add`). A path that does not exist prints `absent: <path>` and is left out of the stores line: no count covers a place that was not read. The words of a call exclude each `--in` value.
- Stores. Picks (the builder's, not owner rulings): the default stores are `docs/decisions`, `docs/debts`, `docs/notes`, `docs/todo.md`. A per-repo file `.claude/item-stores.txt`, one repo-relative path per line, replaces the defaults when it exists. A user-level file `item-stores.txt` in `CLAUDE_CONFIG_DIR` (else `~/.claude`), one absolute path per line, adds stores after the repo's: this is how the ledger sheet gets in. A store that does not exist is left out of the stores line, so the line names only what was read. `search_claims.item_stores(repo)` is the one reader of the list.
- What the guard reads of a call: the words from the command, and from the printed last line the count and the stores. A store that is the open sheet (or the ledger folder) covers the sheet. The calls of a command and its printed last lines pair in order; a call whose output goes into a pipe, or a count that does not pair, backs nothing. Freshness stays this session.

## The question box

An `AskUserQuestion` box reaches `hooks/call_judge.py`, not `guard.py`. After the form check and before the model call, `guard_search_claim.box_refusal` reads the box's text (every string of each question with two options or more): a `Sheet check:` line is judged as a send's is, and a none of the open sheet, the ledger, open work or "the repo has no" (`report_guard.armed_none_sentences`, the Stop side's own arm) with no `Sheet check` line that says none is refused. A box with no `Sheet check` text and no "no" or "none" stops at one regex. The refusal names rule `search-claim-matches-search`.

## Incident, risk and cost

The Dec 2, 2026 incident: a planning session told the owner "no inbox cleanup item found" after one `grep prune`. The sheet line says "pruning" (line 75). The grep exited 1, and the none passed, since a grep that exits 1 was a valid none. The Stop check refused it only at the end of the turn, after the text had reached the owner.

The Nov 30 incident: the Sim Manager's session on 2026-11-30. At 10:02 CST it wrote three `Sheet check:` lines before it ran any search (the open sheet's DEBT line). At 13:51 CST it told the owner the repo has no merge queue after it searched two files, GLOSSARY.md and one decision. The open sheet names the queue on four lines, the ledger holds three plans for it, and the owner had approved a one-day trial on 2026-11-28.

The harm: the owner gets a question that rests on a false "none", and work that is already planned is planned again.

Risk kind: named incident: two on Nov 30, one on Dec 2, 2026.

The ruling (owner, 15:03 CST, Dec 2, 2026): "go", on the option: "53a (my pick): the revised route. One search tool that takes plain words, matches word forms (root of four letters or more), prints each hit and a "0 hits" line. The guard accepts a "none" only from that line, and also checks a "none" in a message to a lane and in the question box. Check-before-add covers gripes and rulings only: a new gripe line needs the search and one of new, fits, or changes; rulings get it by widening the existing past-rulings search to the ledger gripes, notes and todo list. No on-screen marking. Gain: both of today's misses are closed where you would be hurt by them. Lose: a "none" in a chat reply to you is still caught only at the end of the turn, and notes, debts and roadmap steps are not gated."

Not built here: the prose-none check on the send side, parked on the replay counts in the false-alarm section, pending the owner's ruling (asked through Sim Manager at 18:08 CST Dec 2, 2026).

The send side sits in its own family module, `hooks/guard_search_claim.py`, since decision `guard-split-by-family` bars a new rule body in `hooks/guard.py`; `guard.py` takes only the module's name in `_FAMILY_MODULES`, its import and a rule index line.

Cost: no new read of the session transcript, since `main()` already holds the records. One regex pass per Stop over the reply. A reply with no `Sheet check:` line and no question that says none stops at its first test. A claim adds one pass over the records in hand and one quote-aware split per search command. Agent files are listed and read only for an unbacked line. No process, file, log or timer. Pinned by `lint/test_report_guard_sheet_check.py`: a reply with no line opens no agent file and the transcript no more often than main does.

Cost of the send side: at most one read of the session transcript per send that carries a `Sheet check` line, and none for any other send or call. Agent transcripts are listed and read only for a line the session's own searches leave unbacked. No process, file, log or timer. Pinned by the send-side cases of `hooks/test_guard.py` (section 43860): a send with no line opens no transcript, and the same probe sees the read on a send with the line.

Cost of the tool, measured on this repo on Dec 2, 2026 and not pinned by a test: at most one process per search, the tool's own. It starts no child process, writes no file and keeps no log. It reads each file of the stores at most once: 1906 files and 3.46 MB in the four default stores, about 2.3 s when the files are in the cache. The guard side adds no process: a command that holds `item-search` is cut into segments at most once more (a quote-aware split) when a claim is judged.

Cost of the box: a box with no `Sheet check` text and no "no" or "none" costs one regex. A box with the cue imports `guard_search_claim` (0.07 s) and `report_guard` (0.15 s) in the judge's own process, and reads the session transcript at most once, when it holds a Sheet check line. No new process, file, log or timer. Pinned by the box cases of `hooks/test_call_judge.py`.

False alarms the check can raise, and how each is handled:

- Replay of a send's prose none, Dec 2, 2026 (the lane that built the tool read every `SendMessage`, ccd send and remote send in the 731 session transcripts changed that day: 853 sends from 06:00 UTC, 660 distinct texts). Three forms of a none sentence, each outside quotes and code, with no question, negation, modal or condition: (a) any none sentence, with no place named: 49 hits; (b) the Stop side's sentence reader, an existence verb that meets "no" or "none" and a place named (sheet, ledger, repo, PRs, branches, main): 10 hits; (c) the Stop side's arm (`SEARCH_ARM_RE`: the open sheet, the ledger, open work, "the repo has no"): 4 hits. By hand, a true claim is a none that says an item, line or record is absent from a store or the repo. (a): 2 clear, 3 borderline, 44 false ("Add no dollar figures", "No hold is in force", "58 min had no agent running"). (b): 1 clear, 1 borderline, 8 false (an instruction, a quoted refusal, "there is no conflict with main"). (c): 1 true ("The ledger has no 437 or R31 line"), 3 false (`pr-ledger.md` matches the word ledger across a hyphen; an instruction that quotes "open sheet line 90"; "You have no open work: start nothing"); (c) missed "no gripe holds those words". Per hit, (b) is 80 percent false and (c) 75 percent; per send, (c) refuses 3 of 660 and (b) 8 of 660. No form is near zero, so the send side's prose-none check is not built, and the places (a gripe list, notes, a lane's queue) are not widened, since that only widens a form that already fails. Box sample: 4 boxes that day, 2 distinct texts; (b) and (c) 0 hits, (a) 2 hits, the same false one ("test runs show no window"). That sample is too small to show a problem; the box uses form (c), the Stop side's own arm, imported from `report_guard`, not copied.
- A search done by an agent the session spawned: counted (above).
- A compaction between the search and the claim: the transcript keeps the records before the boundary, and the check reads them all, so the search still counts.
- A relayed line (a blockquote, another writer's row), a fenced example, a template line and prose that names the guard: no claim.
- A search whose pattern is spelled another way (`merge\s+queue`, `merge.queue`, `merge-queue`): the same words. A grep pattern that holds a different form of the word ("queuing") is not the same word and backs no found-line claim; it never backed a none. The tool matches word forms, so its search of "queuing" holds "queue" (`search_claims.roots_of`).
- A search of the sheet through a path that is not `ledger/<repo>-open-work.md` or the `ledger` folder is read as no cover. Name the sheet file in the call.
- A search a lane ran and relayed in a message: not counted. The session reruns it.
- Send side only: a Sheet check line that a send carries as a quote, a blockquote, a fenced example or a template is no claim. A send with the line when the session has no transcript path (a cloud call, a hook payload with none) passes with one stderr line, since the guard cannot say the search did not run.
- Send side only: a line backed only by a search that ran after the send is refused, and that is the point (incident 1). A send of a correction after the search passes.

Known gaps, named so they are not read as covered:

- F4: a correction posted on a Stop that follows a refusal (`stop_hook_active`) is not judged, since `main()` runs almost nothing there. The remedy asks for a correction, so a repost passes unchecked. A send is judged on every attempt, so this gap is the reply's alone.
- F5: closed for a none, which only the tool's `0 hits` line backs. Still open for a line that names found lines: it passes on any search of the sheet whose pattern holds the words, and the search's output is not read against the claim.
- A prose none in a send to a lane is not checked, and a prose none in a Stop reply is armed only when it names the sheet, the ledger, open work or "the repo has no", and the reply asks a question. The replay above is why. A none in a chat reply to the owner is still caught only at the end of the turn.
- A box with one option is not read (the judge answers it at once); a box's none that the arm does not name (a gripe list, notes, a lane's queue) passes.
- F6: only the last reply text block of the turn is judged; a Sheet check line in an earlier text block is not read.
- A send through a tool outside `SendMessage`, the ccd send and the remote send (a `create_session` brief, a page write) is not judged. Leaving the `create_session` brief out is Sim Manager's pick (07:05 CST Dec 1, 2026); widening the guard to it needs the owner's grant. A message that quotes its own Sheet check line as a plain row, with no quote mark or blockquote, is judged as a claim.
- A line with no arrow is no claim, and a prose "none" with a Sheet check line that says none passes without a check that the line's term is the claimed thing.
- A claim that names a place other than the sheet (main, branches) is read against the sheet's cover only. Every-state PR claims are the one other place the check reads.

Build: `lint/search_claims.py` (the parser, the matcher and the tool's body), `bin/item-search` (the launcher), `search_claim_problem` in `lint/report_guard.py`, called once in `main()`, `hooks/guard_search_claim.py` (the send side, and `box_refusal` for the box) and `hooks/call_judge.py` (which calls `box_refusal`). The remedy steps are under `Search-claim guard` in decision `guard-remedy-not-to-owner`.

Kind: process
Home: lint/report_guard.py
