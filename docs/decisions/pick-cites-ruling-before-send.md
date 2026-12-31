# A coordinator's pick cites a ruling before it is sent

## The ruling

A coordinator's message that states a labeled pick cites the ruling it rests on, or says `no ruling found:` and what it searched. Code refuses a message that does neither, before it is sent. Code makes no model call and never judges whether the cited ruling says what the pick claims.

- Rule `pick-cites-ruling` (the pick-cite rule), in `hooks/guard_pick_cite.py`.
- Scope: the sends that `hooks/send_text.py` reads, as its `SEND_FIELDS` lists them: the send tools and their text fields. A Bash or PowerShell command that runs `mail send` is in scope too. `create_session` is outside it: its prompt starts a lane, and no message goes to a running session.
- The text comes only from `send_texts` in `hooks/send_text.py`, the one reader of what a call sends. For `mail send`, that is the heredoc, here-string, piped echo or `--body-file` body. Never the `--to` address.
- Sender: a coordinator is a sender whose own id is the id of a live coordinator lease in its checkout (`own_session.lease_rows_read` in `hooks/own_session.py`; decision `lease`, the lease records). A session on no lease row, a triage session and a lane are not judged.
- Own id: the `cse_` env value, read as `session_<x>` (`override.remote_session_id` in `hooks/override.py`). For a local desktop session, the id is the `local_<uuid>` in `CLAUDE_CODE_HOST_SESSION_ID` (`own_session.local_session_id`, which reads `HOST_ID_ENV` in `hooks/lease.py`).
- Not judged, so each passes: a call an agent makes (its payload has an `agent_id`), an unset or odd own id, a sender on no lease row, and a cwd with no git.
- A lease ref that cannot be read prints one stderr line and passes.
- Statement: only a labeled or first-person pick is judged. A label is `Pick:`, `Re-pick:`, `Hold:` or `Decision:` at a sentence start, or `Coordinator`, `Our` or `Recommended` before `pick` or `hold` and a colon. A first-person form is `I pick`, `we picked`, `I re-pick`, `my pick is`, `our pick is`, `recommended pick is` or `the pick is`. The `I` and `we` forms must start a sentence, so `If we pick B` and `when I pick` state no pick. `I picked it up` and `the pick is up to` state no pick.
- Not a pick: a bare noun ("No pick is needed"), a question ("What is your pick?"), an unlabeled imperative ("Pick the next item from the queue"), `pick up`, a bare `hold` ("Hold the lane until the CI passes") and a clock-time hold ("Hold the call at 3pm"). Chatter that uses the word is no false alarm.
- Cite: (a) a plan rule number, `R` and digits (plan rules are in `docs/plans/restart-plan.md`), after a lead word (`plan`, `ruling`, `per`, `see`, `under`, `by`, `cf`, `rule`), in brackets, at a sentence start, or before `point`; `route R2` is no cite. (b) `decision`, `debt` or `step` followed by a hyphenated record id (a colon may follow). A one-word slug after `decision` is no cite (`decision lease`). (c) `ruling own-<slug>`. (d) a `decisions/<slug>` or `debts/<slug>` path. (e) `page item <number>`, with an optional letter after it. A bare `item <number>` is no cite.
- Clearing: a pick is cleared by a cite in its own sentence, or by the first cite after it in a sentence that states no pick. Reason lines may sit between. A cite before the first pick clears that pick. A cite between two picks clears only the pick before it. A `no ruling found:` line covers the whole message, if words follow its colon.
- The refusal says to add the cite or the `no ruling found:` line. It calls the ruling a past ruling to weigh.
- An owner override lifts the refusal (decision `owner-override`).

## No model judge

A model judge of a cited pick is not part of this rule. It would cost one model call per cited pick. A model judge of send wording measured mostly false alarms: 108 of 160 refusals (decision `haiku-prompt-hooks`). Owner ruling `own-1070-a` dropped the sibling judge (cite unverified: the nearest roadmap record, `own-1070-a-drop-all-ten-tag-closes`, names no judge). The code half catches the slip that matters: a pick sent with no ruling looked up. Whether the cited ruling says what the pick claims is left to the reader.

## The mistake and the harm

Coordinator picks went out with no look at the rulings (2026-11-12 CST). A coordinator kept a mailbox default on hold. This went against an owner page item and a plan rule. Plan rule R22 point 3 (in `docs/plans/restart-plan.md`) was cited for something it does not say. A route was offered against a roadmap step. The roadmap step `past-ruling-on-send` (dropped) records a related send with a standing ruling unread.

The harm: a lane builds to the wrong pick, the work is redone, and the owner is asked the same thing twice.

This rule stops a pick with no cite. It does not stop a wrong cite.

## Cost

Every judged call runs `send_texts` in `hooks/send_text.py` first (unmeasured). For a Bash or PowerShell command, that step first searches for the word `send`. If the word is there, it parses the command with shlex. A `mail send --body-file` also reads its body file. Then the guard runs regex passes over the text (unmeasured): one search for `no ruling found:`, and, for each sentence, up to five cite patterns and one pick pattern. An agent's call pays the parse only, and reads no lease ref. A call with no readable text that names no agent parses the command a second time in `body_unreadable`. A send with no uncited pick reads none, except a mail send whose body the reader cannot give and that has no other readable text: that send asks whether the sender is a coordinator, which reads the lease refs (unmeasured). A send with an uncited pick reads the lease refs once (unmeasured), through a local `git for-each-ref` run by the lease reader `_lease_rows` in the own-session module. It needs no network access and leaves the disk alone. The model is not called, and the guard sets no timer. A refusal writes a guard log line, which is its only write.

## Known limits

- A cite is checked by form only. A pick that cites a ruling that says otherwise passes.
- An R-number that names no ruling passes when a lead word precedes it. The test cites `R51`, which no file under `docs/` names.
- `decision: <hyphenated words>` passes as a cite.
- An unlabeled pick passes: "going with", "my call is", "chose", "is on hold", "picks B", a bare `re-pick`, a bare `hold`, and "I'll pick B". A question is never judged, so "Should I pick B?" passes.
- A missing or unreadable `--body-file` gives no text, so its pick passes. When a call has no readable text and a mail send body is unreadable, a coordinator's call prints one stderr line and its pick passes. When a call has one readable mail send and one unreadable, the unreadable send prints nothing and its pick is not judged.
- A body that the same command writes (a heredoc, `printf` or `echo`) and then sends is read, also through a `VAR=literal` path, so its pick is judged. A shell `mail send` whose body stays unreadable is refused by rule `relay-grant-words` (decision `relayed-grant-read-from-page`, what a relay message carries).
- `OK, I pick B` and `Given X, I pick B` pass, because the `I` or `we` form must start a sentence. The rate of coordinator picks lost this way is unmeasured.
- `the pick is` and `my pick is` match mid-sentence, so `If the pick is B` and `If my pick is wrong` are refused. That is a false alarm (debt `pick-cite-form-gaps`).
- The local id is read from `CLAUDE_CODE_HOST_SESSION_ID`. Decision `lease`, limit (d): it is measured on the Mac desktop app only (roster plan, 14:44 CST Dec 11, 2026). Cloud, Windows and terminal are unmeasured. A desktop build that stops setting it fails open.
- A nested `claude` process that a session starts inherits the host id and reads as the same session (unmeasured).
- The lease roster reads the lease refs as the checkout last fetched them (`refs/remotes/origin/lease/`, `hooks/own_session.py`). The lease command fetches a hat's ref after its own take, give back or lift (decision `lease`). A coordinator whose lease no fetch brought in, such as one taken from another clone, passes.
- A local coordinator's uncited pick is refused when `CLAUDE_CODE_HOST_SESSION_ID` holds its id, on purpose: commit 60840c4707 reversed the earlier passing test (archived as `archive/msg-pick-cite-tests`). Plan rule R51 (owner rulings of 2026-11-12, roadmap branch, line 53) says a coordinator's pick cites a ruling or says `no ruling found: <search>`.

Kind: process
Home: rule:questions-go-to-owner
