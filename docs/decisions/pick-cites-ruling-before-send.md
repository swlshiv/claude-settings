# A coordinator's pick cites a ruling before it is sent

## The ruling

A coordinator's message that states a labeled pick cites the ruling it rests on, or says `no ruling found:` and what it searched. Code refuses a message that does neither, before it is sent. Code makes no model call and never judges whether the cited ruling says what the pick claims.

- Rule `pick-cites-ruling`, in `hooks/guard_pick_cite.py` (`hit` for the send tools, `shell_hit` for a shell `mail send`).
- Scope: a call of `SendMessage`, `mcp__claude-code-remote__send_message`, `mcp__ccd_session_mgmt__send_message`, or a Bash or PowerShell command that runs `mail send`. `create_session` is outside it: its prompt starts a lane and is no message to a running session.
- The text is read only through `hooks/send_text.py` `send_texts`, the one reader of what a call sends. For `mail send` that is the heredoc, here-string, piped echo or `--body-file` body, never the `--to` address.
- The sender is a coordinator when its own id is a Coordinator row of the Standing sessions roster on the roadmap ref (`own_session.roster_rows`; decision `brief-ids-in-roster`). The own id is the `cse_` env value, read as `session_<x>` (`override.remote_session_id`), or, for a local desktop session, the `local_<uuid>` in `CLAUDE_CODE_HOST_SESSION_ID` (`own_session.local_session_id`; the app sets it on the CLI at launch, measured 2026-12-10 on the CLI's exec-time environment). The hook payload's `session_id` is another value (the CLI's own uuid) and names no row. A call an agent makes (the payload has an `agent_id`) shares its session's env and is no coordinator's pick, so it passes. A sender on no row, a triage or lane session, an unset own id, an unreadable roster and a cwd with no git all pass. An unreadable roster prints one stderr line.
- One statement test for every send tool, `PICK_STATEMENT`: only a labeled or first-person pick is judged. A label is `Pick:`, `Re-pick:`, `Hold:` or `Decision:` at a sentence start, or `Coordinator`, `Our` or `Recommended` before `pick` or `hold` and a colon. A first-person form is `I pick`, `we picked`, `I re-pick`, `my pick is`, `our pick is`, `recommended pick is` or `the pick is`. Not a statement: a bare noun ("No pick is needed", "The pick list is empty", "It does not match pick 9"), a question ("What is your pick?"), an unlabeled imperative ("Pick the next item from the queue"), `pick up`, and a bare `hold` ("Hold the lane until the CI passes", "PR 4601 is held by the red main"). The scope is the labeled pick, so chatter that uses the word is no false alarm.
- A pick is cleared by a cite in its own sentence, or by the first cite after it in a sentence that states no pick; reason lines may sit between (`Pick: B`, `Because the lane is red.`, `Per R51.` passes). A cite before the first pick clears that pick. A cite between two picks clears only the pick before it (`Pick: A. Pick: B, per R51.` and `Pick: A. Per R51. Pick: B.` both refuse). A `no ruling found:` line covers the whole message. A `Decision:` label is no cite of a decision.
- A cite is a plan R-number after a lead word (`plan`, `ruling`, `per`, `see`, `under`, `by`, `cf`, `rule`), in brackets, at a sentence start, or before `point` (`route R2` names a route and is no cite), `decision`, `debt` or `step` (a colon may follow) and a record id, `ruling own-<slug>` (an owner ruling's id), a `decisions/<slug>` or `debts/<slug>` path (`docs/decisions/<slug>.md` counts), or `page item <number>` with an optional letter after it (`556a`, `556 a`). A bare `item <number>` is no cite, and `3d-x` is no number. A `no ruling found:` line counts only with words after the colon; markdown may wrap the label.
- The remedy says to add the cite or the `no ruling found:` line. It calls a ruling a past ruling to weigh, never a law the sender is bound by. An owner override lifts the refusal (decision `owner-override`).

## No model judge

A model judge of a cited pick is not part of this rule. It would cost one model call per cited pick, and a model judge on send-time refusals has measured mostly false alarms (108 of 160, PR 4449; owner ruling `own-1070-a` dropped the sibling judge). The code half catches the slip that matters: a pick sent with no ruling looked up. Whether the cited ruling says what the pick claims is left to the reader.

## The mistake and the harm

Coordinator picks sent with no look at the rulings (2026-11-12 CST): a mailbox default held against page item 556 a and plan R49; plan R22 point 3 cited for something it does not say; a route offered against step `prose-tending-contract`. This rule stops a pick with no cite. It does not stop a wrong cite.

The harm: a lane builds to the wrong pick, the work is redone, and the owner is asked the same thing twice.

## Cost

A send with no pick statement stops at a regex and reads nothing. A send that states a pick with no cite reads the roster at most once: one local git process, no fetch. No model call, no file, no timer. The guard log line of a refusal is the only write.

## Known limits

- A local session's `local_<uuid>` is read from `CLAUDE_CODE_HOST_SESSION_ID`. A nested `claude` process that a session starts inherits that value and reads as the same session. A desktop build that stops setting it fails open.
- A cite is checked by form only. A pick that cites a ruling that says otherwise passes. No file lists the ruled R-numbers, so an R-number that names no ruling passes when a lead word precedes it. `decision: <hyphenated words>` passes as a cite.
- The roster is the roadmap ref as the last fetch left it. A coordinator whose row is newer than the fetch passes.
- An unlabeled pick passes: "going with", "my call is", "chose", "is on hold", "picks B", a bare `re-pick`, a bare `hold`, and "I'll pick B". A question is never judged, so "Should I pick B?" passes.

Kind: process
Home: rule:questions-go-to-owner
