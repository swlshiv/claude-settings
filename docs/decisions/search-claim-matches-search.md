# A Sheet check line must rest on a search that ran

## Ruling

A reply line that starts `Sheet check: <words searched> -> <lines found or none>` claims a search ran. The Stop hook (`lint/report_guard.py`, rule id `search-claim-matches-search`) refuses the reply unless an earlier call of the same session backs it. Owner grant, 2026-11-30 14:00 CST: "approved", under the Sim Manager's line that the guard owed on the open sheet must make a search line match a search really run, after its second miss that day. The owner's first ask, 2026-11-29 02:39 CST, is the open sheet's top-section line 23 (each feed and pick carries a `Sheet check:` line, and lanes refuse a feed without it). That ask checks only that the line is there. This record adds the match. It extends line 23.

The rule has two sides. The Stop side judges lines in the reply. The send side judges lines in a send (`SendMessage`, `mcp__ccd_session_mgmt__send_message`, `mcp__claude-code-remote__send_message`) before it leaves, so a feed with an unbacked line is refused, not corrected after the fact. Both read a line with the one matcher, `lint/search_claims.py`.

What the check reads, in order:

- Each reply row that starts `Sheet check:` (a bullet, a list number or bold marks may come first, and the bold may close before the colon: `**Sheet check**:`) and holds an arrow (`->`, `→` or `=>`). A row with a `<placeholder>`, a blockquote with no report label, a row another writer's label opens, a fenced row, and a line that does not start the row are no claim (the form itself, a relayed line, an example).
- A term is a comma, semicolon, bar, "and" or "or" part of the words before the arrow. Each term needs a search that ran before the reply, whose pattern holds each word of the term (case ignored, a trailing `s` dropped, and `\s`, `\|`, a dot or `[ -]` between words read as a gap) and that reads the open sheet itself, judged per pipeline segment: its own path words name `ledger/<repo>-open-work.md` (or the `ledger` folder), or, for a grep with no path that reads a pipe, an earlier segment of the same pipeline does (`git show <ref>:ledger/<repo>-open-work.md | grep -n x`). A ledger word in another segment, in a `&&` or `;` neighbour or in another path (`hooks/ledger_writer.py`) covers nothing.
- A search is a Grep call, a whole Read (no offset, no limit), or a shell grep: `grep`, `egrep`, `fgrep`, `rg`, `ag`, `git grep`, `git log -S`, `-G` or `--grep`, `Select-String`, `findstr`. A compound command is cut into segments first, so `git show <ref>:<file> | grep -n x` counts, with the path in its first segment, and a `git grep` counts only when its own pathspec names the file. A grep that exits 1 found nothing: a valid none. Exit 2, a failed call, and output that says the file or ref is missing back nothing.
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

## Incident, risk and cost

The mistake: the Sim Manager's session on 2026-11-30. At 10:02 CST it wrote three `Sheet check:` lines before it ran any search (the open sheet's DEBT line). At 13:51 CST it told the owner the repo has no merge queue after it searched two files, GLOSSARY.md and one decision. The open sheet names the queue on four lines, the ledger holds three plans for it, and the owner had approved a one-day trial on 2026-11-28.

The harm: the owner gets a question that rests on a false "none", and work that is already planned is planned again.

Risk kind: named incident, two in one day.

The pick: the Sim Manager's own pick, 14:11 CST on 2026-11-30, undoable, and not the owner's words (it consulted a refuter). The pick is: judge replies at Stop and sends at send time, build only the `Sheet check:` form, and make a "none" in a question to the owner carry that line instead of reading every prose "none". The refuter's finding that a prose "none" has no defined search words is why. The Stop side landed first because it covers incident 2. The send side departs from the pick's home in one way: the pick put it beside `answered_claim_hit` in `hooks/guard.py`, and decision `guard-split-by-family` bars a new rule body there, so it sits in its own family module and `guard.py` takes only the module's name in `_FAMILY_MODULES`, its import and a rule index line.

Cost: no new read of the session transcript, since `main()` already holds the records. One regex pass per Stop over the reply. A reply with no `Sheet check:` line and no question that says none stops at the gate. A claim adds one pass over the records in hand and one quote-aware split per search command. Agent files are listed and read only for an unbacked line. No process, file, log or timer. Pinned by `lint/test_report_guard_sheet_check.py`: a reply with no line opens no agent file and the transcript no more often than main does.

Cost of the send side: at most one read of the session transcript per send that carries a `Sheet check` line, and none for any other send or call. Agent transcripts are listed and read only for a line the session's own searches leave unbacked. No process, file, log or timer. Pinned by the send-side cases of `hooks/test_guard.py` (section 43860): a send with no line opens no transcript, and the same probe sees the read on a send with the line.

False alarms the check can raise, and how each is handled:

- A search done by an agent the session spawned: counted (above).
- A compaction between the search and the claim: the transcript keeps the records before the boundary, and the check reads them all, so the search still counts.
- A relayed line (a blockquote, another writer's row), a fenced example, a template line and prose that names the guard: no claim.
- A search whose pattern is spelled another way (`merge\s+queue`, `merge.queue`, `merge-queue`): the same words. A pattern that holds a different form of the word ("queuing") is not the same word and is refused; the claim is then run with the words as written.
- A search of the sheet through a path that is not `ledger/<repo>-open-work.md` or the `ledger` folder is read as no cover. Name the sheet file in the call.
- A search a lane ran and relayed in a message: not counted. The session reruns it.
- Send side only: a Sheet check line that a send carries as a quote, a blockquote, a fenced example or a template is no claim. A send with the line when the session has no transcript path (a cloud call, a hook payload with none) passes with one stderr line, since the guard cannot say the search did not run.
- Send side only: a line backed only by a search that ran after the send is refused, and that is the point (incident 1). A send of a correction after the search passes.

Known gaps, named so they are not read as covered:

- F4: a correction posted on a Stop that follows a refusal (`stop_hook_active`) is not judged, since `main()` runs almost nothing there. The remedy asks for a correction, so a repost passes unchecked. A send is judged on every attempt, so this gap is the reply's alone.
- F5: a `-> none` line passes when its backing grep printed lines (the result's text is not read against the claim), and a whole Read of the sheet backs every term.
- F6: only the last reply text block of the turn is judged; a Sheet check line in an earlier text block is not read.
- A send through a tool outside `SendMessage`, the ccd send and the remote send (a `create_session` brief, a page write) is not judged. Leaving the `create_session` brief out is Sim Manager's pick (07:05 CST Dec 1, 2026); widening the guard to it needs the owner's grant. A message that quotes its own Sheet check line as a plain row, with no quote mark or blockquote, is judged as a claim.
- A line with no arrow is no claim, and a prose "none" with a Sheet check line that says none passes without a check that the line's term is the claimed thing.
- A claim that names a place other than the sheet (main, branches) is read against the sheet's cover only. Every-state PR claims are the one other place the check reads.

Build: `lint/search_claims.py` (the parser and matcher), `search_claim_problem` in `lint/report_guard.py`, called once in `main()`, and `hooks/guard_search_claim.py` (the send side). The remedy steps are under `Search-claim guard` in decision `guard-remedy-not-to-owner`.

Kind: process
Home: lint/report_guard.py
