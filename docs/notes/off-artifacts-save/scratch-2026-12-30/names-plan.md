# Task brief

Task: plan one pull request in swlshiv/claude-settings: git mail to a short name, mail to whoever holds a roadmap step, and a refusal of an address nobody reads.

Ruling: the owner picked option b on page item 1415 at 15:50 CST Dec 27, 2026. Its label is "Short names and step mail". Its text: "Option A, and mail can also be sent to whoever holds a roadmap step." Option A's text: "Sending to "triage" works, and an address nobody reads is refused." The gain he was shown: "Mail about one job reaches its current session" and "A wrong address fails at once instead of being lost." His note: "Yes have this built as part of the session that's taking on the other question I just answered about git messaging include this".

Read from origin/main (fetch first, name the SHA): bin/mail, hooks/mail.py (role_addrs, bad_role, _holds_role, keep_own_roles, own_addrs, listing and wait), hooks/lease.py (standing hats and the step lease), hooks/own_session.py, docs/decisions/session-messages.md (sections One route, Receipt, the role address section near line 110, Addresses near line 211), docs/decisions/lease.md (step lease), docs/decisions/mailbox-core-waits.md, hooks/test_mail.py. Another branch, lane/mail-counts-as-sent, changes lint/_transcript.py, lint/report_guard.py and hooks/feedback_guard.py at the same time: do not plan changes there.

Settle from the code: how a step's holder is known (which lease or record), what happens to mail for a step nobody holds yet or whose holder changed, how another repo's role or step is named, how a step slug that does not exist is refused, which addresses can be shown unread and which can only be unknown (an unknown read is never called wrong), and the cost per turn start in process starts. Reuse the role-address path; add no second mechanism. Smallest change that meets the ruling.

Give: the premises, each marked holds, fails or unknown with its file and symbol; the behaviour in a short list; the files; the red tests first and the controls; the records to change; the risks; and what only the owner can settle, or none. Keep it under 900 words.

# Plan

Plan against origin/main 5a7865b93d (fetched 2026-12-27). One pull request is enough. Step mail reuses the role-address path, but one piece is missing today: a step lease writes no local tracking ref.
  
  ## Premises
  - P1 [notes] Owner picked option b, item 1415, 15:50 CST Dec 27. **Unknown**: only the brief shows it. Write it into the record.
  - P2 [read] `mailbox-core-waits` holds the rest of the mailbox work. **Holds**, so P1 must be recorded as the newer ruling for this part.
  - P3 [read] "Sending to `triage` works." **Fails** today: `mail send --to triage` pushes `mail/triage/`, which no session lists (`bin/mail:285` calls only `bad_role`).
  - P4 [read] A step's holder is the live lease `step-<slug>` on that repo's origin. **Holds** (`step_lease_name`, `hooks/shared_names.py:434`).
  - P5 [read] The role path already judges a step holder. **Fails**. `_holds_role` (`hooks/mail.py:364`) first reads a local tracking ref. `_refresh_hat_ref` (`hooks/lease.py:603`) writes one for hats only.
  - P6 [read] Role addresses are a fixed list. **Holds** (`role_addrs`, `hooks/mail.py:350`). Steps need a pattern.
  - P7 [measured] `git grep <tree>` and `git log` accept wildcard paths. **Holds**. `ls-tree` does not match them, so patterns must never reach it.
  - P8 [measured] `lane/mail-counts-as-sent` is on origin. **Fails**: no such ref there. Its overlap is unknown.
  
  **Simpler route:** none. Listing step leases from origin each turn needs no tracking ref, but every session in the repo would pay for network reads.
  
  ## Behaviour
  1. **Short names.** `triage`, `coordinator`, `consultant` and `step-<slug>` expand to `repo/<owner>-<repo>/<name>` for the checkout's repo. `sent` prints the full address. With no origin, the send is refused.
  2. **Another repo.** Use the full address, as today. No new form.
  3. **Step reader.** Whoever holds `lease/step-<slug>` now sees the mail at turn start, `mail wait`, `peek`, and `read` or `take` with no `--addr`.
  4. **No holder, or a changed holder.** The mail stays open until a session takes the lease. The new holder sees it; the old one does not.
  5. **Refused, exit 1, nothing pushed:**
     - a one-part name that is no hat or step
     - an unknown last part under `repo/`
     - `cloud/cse_…` (`own_addrs` reads `session_…`)
     - a `cloud/` or `pc/` address with the wrong number of parts
     - an upper-case `pc` host
     - a step with no file after a good fetch of the record branch
     - a closed step (`override.STEP_CLOSED`) whose lease reads free
  6. **Sent, with "reader not checked: <why>":** another repo's step, a failed fetch, an unreadable step file or lease, or a repo with no step files.
  7. **Sent as today:** a well-formed session address. Whether that session still exists is unknown.
  8. **Must stay accepted:** `chat/<label>`. The owner's chat view reads it (`skills/waiting-page/host/README.md:146`). An unknown first part such as `page/` is sent with the "not checked" line.
  
  ## Acts, in order
  1. **Red tests** (below).
  2. **`hooks/lease.py`**
     - `_refresh_hat_ref` also accepts `step-` names.
     - The "mail to this role" line (line 791) also prints for a step.
  3. **`hooks/mail.py`**
     - `role_addrs` adds the pattern `<page>/step-*`.
     - One `is_role(cwd, addr)` test replaces list membership in `keep_own_roles`.
     - `open_messages` matches the pattern but never lists steps under the bare page address.
     - `wait` adds each real step address to `known` and `watched`. Otherwise `_write_seen` raises KeyError and waiting step mail becomes a quiet baseline.
     - `keep_own_roles` asks `lease_held_by` once with all names when more than one has mail.
     - `bad_role` becomes the one address judge: refused, unknown or fine.
  4. **`bin/mail`**
     - Expand and judge before `send`.
     - `take` uses `is_role`, so `Taken-by` names the session.
     - `show` keeps patterns out of `ls-tree`.
     - The step check fetches with `git_reads.fetch_remote` and an explicit refspec, then reads with `ruled_store.step_files_at` from the repo root.
  5. **Records.**
  
  ## Cost
  - **Turn start, no role or step mail open:** no added process.
  - **Non-holder with such mail open:** one local git start in all.
  - **Holder:** that start, plus one local start and at most four for the origin read, per held name with mail.
  - **`lease take`, `give` or `lift` of a step:** one more fetch.
  - **Send to an own-repo step:** one fetch, one `ls-tree`, one `cat-file`, plus a lease read for a closed step. No prompt waits on it.
  
  ## Tests (`test-practices` P2, P3, P4, P8)
  **Red first**, each failing on an assert:
  - `RoleMail`: `--to triage` lands at the role address; `--to triag` and `cloud/cse_x` are refused and the store is unchanged; a step holder lists mail sent before its take; a later holder gets it and the old one does not; a missing step is refused; a step added on origin after the last fetch is accepted; a closed step with a free lease is refused; `Taken-by` names the session.
  - `RoleWait`: open step mail wakes a new holder.
  - `test_lease.py`: a step take writes its tracking ref.
  - A process-start count for the non-holder with mail for three steps.
  
  **Controls:**
  - existing hat cases
  - `test_a_name_that_is_no_hat_writes_no_tracking_ref` (it uses `merge`)
  - `chat/<label>` and `cloud/sess-b` accepted
  - an unreachable origin sends with "not checked"
  - a closed step with a live lease is accepted
  - page mail unlisted by a plain session
  
  **Done check:** `test_mail.py`, `test_mail_wait.py` and `test_lease.py` pass through `verdict`. Merge only on a clean head with its own green run (`merge-practices` M3).
  
  ## Records
  - `session-messages.md`: "Mail to a role" (ruling, step address, refusals, gaps, cost) and "Addresses".
  - `mailbox-core-waits.md`: this part is released.
  - `lease.md`: the step tracking ref and its cost.
  - Docstrings of `mail.py`, `lease.py` and `bin/mail`. No new glossary term.
  
  ## Risks
  - A lease taken from another clone, or before this lands, has no tracking ref here, so step mail stays hidden until the holder runs `lease take` again. Session start refreshes hats only. Record it as a gap.
  - Lanes often never give a step lease back (debt `lane-lease-never-given-back`). Mail then waits on a dead holder until the owner lifts it.
  - A taken step message is shown by id only with `--addr`.
  
  ## Only the owner can settle
  None.


# Changes to the plan (refuter run a34184a3f188f2f3d, revise). These win over the plan above.

1. The step path in `open_messages` is `mail/<page>/step-*/*`, for both `grep` and `log`. Keep the exact-folder filter on the results. A pattern that ends in a slash matches nothing.
2. An unknown first part (`clod/`, `repos/`, `page/`) is refused: no session reads it. Accepted first parts: `cloud`, `pc`, `repo` and `chat`.
3. "reader not checked: <why>" also prints for another repo's hat address and for another repo's bare `repo/` address.
4. `skills/waiting-page/reference/routing-and-sessions.md`, near line 74, names the short names and step mail.
5. The first risk is smaller: a plain `git fetch origin` in a clone with the default refspec also writes the step tracking refs.
6. Dropped as past the ruling: the refusal of a closed step whose lease is free, and the one batched `lease_held_by` call. A closed step's mail is sent like any other step's.
7. Route considered and not taken: resolve the holder at send time and mail that session's own address. It loses mail for a later holder or for a step with no holder.
8. The records in `mailbox-core-waits.md` belong to branch lane/mail-counts-as-sent, not to this one.
