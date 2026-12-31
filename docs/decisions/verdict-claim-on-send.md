# A send that forecasts a check's verdict carries its run or cite

## The ruling

Coordinator pick, 2026-12-17 05:27 CST, process-only, reversible: the send rule for a verdict forecast has its own record, this one, and cites `claims-carry-backing`. This record does not change the backing form in `claims-carry-backing`.

## The rule

Guard rule `verdict-claim-needs-run` refuses a send whose text forecasts a check's verdict, unless the claim is backed. The guard file is `hooks/guard_send_verdict.py`, wired in `hooks/guard.py`. The rules below match its header and the send rows of `tests/guard/s43896-verdict-claim-send.py`. See Status.

- Sends: SendMessage, `mcp__ccd_session_mgmt__send_message`, `mcp__claude-code-remote__send_message`, and a Bash or PowerShell `mail send`. The text comes from `send_texts` in `hooks/send_text.py` (read hooks/send_text.py:1-3), the one reader of what a call sends.
- Forecast: a forecast word (will, would, should, won't, 'll) and then a verdict verb with a check as the actor. Still a forecast: a passive ("The change will be refused by the check."), an adverb between the two ("The check will probably refuse it."), a bullet line, a code span around the subject ("`CI` will pass."), and a curly apostrophe ("CI won’t pass.").
- Not a claim: a question; an ask word before the forecast ("Verify the check will pass it."); the sender's own act ("I will block it until the check is green."); a past report; a forecast inside a fence, in double quotes, or in a blockquote; a code span that quotes the whole forecast; a subject that is no check ("The owner will pass it along."); a bare verb followed by a word ("The hook will catch OSError."); a directive ("Add a test so that the guard will refuse it.", "Please make sure CI will pass."); a spec sentence with "should" and "when". A send with no forecast word reads no transcript.
- Backing: a cite, or a run.
  - `(test path::name)` backs the claim when the file at head defines `name`. A cite to an absent file backs nothing. In a text that parses as Python, `name` must be a def or class at any depth, or a module-level assignment, read from the AST, so a comment does not count. In any text that does not parse as Python, `name` backs the claim when it appears as a whole word anywhere in the text, comments and strings included. The port keeps this old behaviour. Main's stale-cites reader also falls back to a whole-word match for a test cite whose text does not parse as Python, to pick the row it shows (`excerpt_rows` in lint/stale_cites.py). The row "a test cite to a non-Python file that holds its name backs the forecast" in tests/guard/s43896-verdict-claim-send.py pins it.
  - `(read path)` backs the claim only when the file is at head and the claim names that file outside the cite, because a read cite that named no file would let any existing file back any forecast. The row "a read cite the claim does not name backs nothing" in tests/guard/s43896-verdict-claim-send.py pins it.
  - A run backs the claim when a Bash call of this turn runs the file the claim names. Runs wrapped by `verdict` or `compile-queue run --` count, and so do `python3 -m unittest`, `pytest path::node` and `python3 -m pytest`. A run in an earlier turn, or of another file, backs nothing. A read, a `cat` and `py_compile` are no run.
  - A claim that names no file, such as one about a pull request number, is refused unless it has a cite.
- Cites differ from main. The Backing form in decision `claims-carry-backing` backs a `(read path:line)` cite when its file is at head, and `RouteClaimReader.judge` in lint/stale_cites.py does the same for a `(test path::name)` cite. Neither checks that a read cite's claim names the file, or that a test cite's file defines the name. The guard checks both, so it cannot call the judge unchanged. Changing the judge would also change record lint, which this record does not do. The parity check `vc_parity_check` in tests/guard/s43896-verdict-claim-send.py pins the file-at-head rule of the two: the send guard and RouteClaimReader.judge agree on four read and test cite fixtures.
- An unreadable transcript: the forecast is allowed, with one stderr line and no printed verdict.
- Scope: this record covers a send only. The same guard rule also reads a commit's `Verified:` line: decision `verified-trailer`, item 7. Prose in a record follows `claims-carry-backing`.
- Named limits are in note `verdict-claim-limits`. Forecasts that the rule does not pin are in note `verdict-claim-f2-phrasings`.

## Status

Built on this branch: guard rule `verdict-claim-needs-run` in `hooks/guard_send_verdict.py`, wired in `hooks/guard.py`. The family run passes with `GUARD_FAMILY=verdict-claim-needs-run GUARD_SECTIONS=tests/guard/s43896-verdict-claim-send.py` through `hooks/test_guard.py`. The guard file's header says there is no model call, and that an override lifts a refusal. No send row pins the override.

Kind: build
Plan: docs/decisions/claims-carry-backing.md#backing-form (all)
Home: hooks/guard_send_verdict.py
