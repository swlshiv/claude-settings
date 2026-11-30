# A Sheet check line must rest on a search that ran

## Ruling

A reply line that starts `Sheet check: <words searched> -> <lines found or none>` claims a search ran. The Stop hook (`lint/report_guard.py`, rule id `search-claim-matches-search`) refuses the reply unless an earlier call of the same session backs it. Owner grant, 2026-11-30 14:00 CST: "approved", under the Sim Manager's line that the guard owed on the open sheet must make a search line match a search really run, after its second miss that day. The owner's first ask, 2026-11-29 02:39 CST, is the open sheet's top-section line 23 (each feed and pick carries a `Sheet check:` line, and lanes refuse a feed without it). That ask checks only that the line is there. This record adds the match. It extends line 23.

The check is the Stop side only. It judges lines in the reply. The send-time side, which judges lines in a send beside `answered_claim_hit` in `hooks/guard.py`, is a later change, and this record covers none of it yet.

What the check reads, in order:

- Each reply row that starts `Sheet check:` (a bullet or bold marks may come first) and holds an arrow (`->`, `→` or `=>`). A row with a `<placeholder>`, a blockquote with no report label, a row another writer's label opens, a fenced row, and a line that does not start the row are no claim (the form itself, a relayed line, an example).
- A term is a comma, semicolon, bar, "and" or "or" part of the words before the arrow. Each term needs a search that ran before the reply, whose pattern holds each word of the term (case ignored, a trailing `s` dropped, and `\s`, `\|`, a dot or `[ -]` between words read as a gap) and whose path covers the open sheet (a path, a ref or an earlier pipeline segment that holds `open-work`, `sheet` or `ledger`).
- A search is a Grep call, a whole Read (no offset, no limit), or a shell grep: `grep`, `egrep`, `fgrep`, `rg`, `ag`, `git grep`, `git log -S`, `-G` or `--grep`, `Select-String`, `findstr`. A compound command is cut into segments first, so `git show <ref>:<file> | grep -n x` counts, with the path in its first segment. A grep that exits 1 found nothing: a valid none. Exit 2, a failed call, and output that says the file or ref is missing back nothing.
- An agent the session spawned counts when its own search covers the sheet. Its transcript is read only for a line that the session's own searches leave unbacked.
- A question to the owner that says none of a place ("the repo has no merge queue") must carry a `Sheet check: <term> -> none` line. A sentence says none when an existence verb meets "no" or "none" ("has no", "adds no", "there is no", a sentence that opens "No ... adds"), names a place (the sheet, the ledger, the repo, PRs, branches, main), and is no question, negation, modal, condition, quote or code span. The line is then judged as above.
- A none "in any state" of PRs also needs a PR search over every state with the words of a Sheet check term: `gh pr list --state all`, `gh search prs`, or `gh api` with `state=all`. A plain `gh pr list` shows open PRs only and backs nothing.

## Incident, risk and cost

The mistake: the Sim Manager's session on 2026-11-30. At 10:02 CST it wrote three `Sheet check:` lines before it ran any search (the open sheet's DEBT line). At 13:51 CST it told the owner the repo has no merge queue after it searched two files, GLOSSARY.md and one decision. The open sheet names the queue on four lines, the ledger holds three plans for it, and the owner had approved a one-day trial on 2026-11-28.

The harm: the owner gets a question that rests on a false "none", and work that is already planned is planned again.

Risk kind: named incident, two in one day.

The pick: the Sim Manager's own pick, 14:11 CST on 2026-11-30, undoable, and not the owner's words (it consulted a refuter). The pick is: judge replies at Stop and sends at send time, build only the `Sheet check:` form, and make a "none" in a question to the owner carry that line instead of reading every prose "none". The refuter's finding that a prose "none" has no defined search words is why. The Stop side lands first because it covers incident 2.

Cost: no new read of the session transcript, since `main()` already holds the records. One regex pass per Stop over the reply. A reply with no `Sheet check:` line and no question that says none stops at the gate. A claim adds one pass over the records in hand and one quote-aware split per search command. Agent files are listed and read only for an unbacked line. No process, file, log or timer. Pinned by `lint/test_report_guard_sheet_check.py`: a reply with no line opens no agent file and the transcript no more often than main does.

False alarms the check can raise, and how each is handled:

- A search done by an agent the session spawned: counted (above).
- A compaction between the search and the claim: the transcript keeps the records before the boundary, and the check reads them all, so the search still counts.
- A relayed line (a blockquote, another writer's row), a fenced example, a template line and prose that names the guard: no claim.
- A search whose pattern is spelled another way (`merge\s+queue`, `merge.queue`, `merge-queue`): the same words. A pattern that holds a different form of the word ("queuing") is not the same word and is refused; the claim is then run with the words as written.
- A search of the sheet through a path that names none of `open-work`, `sheet` or `ledger` is read as no cover. Name the sheet path in the call.
- A search a lane ran and relayed in a message: not counted. The session reruns it.

Known gaps, named so they are not read as covered:

- A correction posted on a Stop that follows a refusal (`stop_hook_active`) is not judged, since `main()` runs almost nothing there. The remedy asks for a correction, so a repost passes unchecked.
- The send-time side is not built. A feed sent to a lane is not judged until that change lands.
- A line with no arrow is no claim, and a prose "none" with a Sheet check line that says none passes without a check that the line's term is the claimed thing.
- A claim that names a place other than the sheet (main, branches) is read against the sheet's cover only. Every-state PR claims are the one other place the check reads.

Build: `lint/search_claims.py` (the parser and matcher) and `search_claim_problem` in `lint/report_guard.py`, called once in `main()`. The remedy steps are under `Search-claim guard` in decision `guard-remedy-not-to-owner`.

Kind: process
Home: lint/report_guard.py
