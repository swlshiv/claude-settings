# Only the page writer writes a waiting-page item

## The ruling

Rule `page-writer-only` refuses an item write of this repo's waiting page unless the session holds `lease/triage` under its own id. The page writer is whoever holds `lease/triage` (decision `lease`, decision `session-tiers`).

- owner, 2026-12-05 22:28 CST: the page writer holds the triage lease (waiting-page item 997, pick a).
- owner, 2026-11-24 11:16 CST: the holder's own agents may write the page too, and an agent may take the hat when the lock is free.
- owner, 2026-12-13 00:28 CST: keep the waiting-page guard as a code check, with no model cost.

## What it covers

- `hooks/guard.py` `judge` calls `page_writer_hit` (`hooks/guard_pages.py`) only for an `ArtifactData` call that `question_form.writer_item_writes` returns for this repo's waiting page: a set, update, str_replace or delete of an item (`WRITER_OPS`), alone, in a batch, or as a claude-artifacts `db_write` or `db_delete` (`lint/_transcript.py` `as_artifact_data`).
- It passes a session that holds `lease/triage` under its own id (`_own_role_proved`). It passes the holder's agents too, because an agent's hook payload carries its parent's session id.
- It refuses any other session. An unreadable lease refuses, so the check fails closed. The reason names `lease take triage` and `lease show triage`, and names no forbidden target.
- It does not cover a read, a list, a write to another collection, a write to another page, or an `Artifact` publish of the page. The publish is judged by rule `page-stale`.

## Premise not yet measured

- The holder's agents pass only if an agent's hook payload carries its parent's session id. That is measured on macOS only (`hooks/guard_checkout.py`, 2026-09-27). Windows and the cloud are unmeasured (decision `session-tiers`, Not built).

## Mistake, harm and incident

- Mistake it stops: an agent, or a session that does not hold `lease/triage`, writes an item of this repo's waiting page.
- Harm: a second writer changes the one page the owner reads, against the one-holder lock.
- Incident class: owner ask (rule `building-guard-needs-mistake-or-grant`: his ask is its record). No incident is cited.

## Cost

- No model call.
- Per item write of the waiting page only: one checkout read (`git rev-parse --show-toplevel`, `_checkout_top`), then one lease read (`_own_role_proved`, at most 4 git starts, decision `lease`). At most 5 git starts in all.
- The check writes no file, starts no timer and starts no long-lived process.
- Unmeasured at this head: no test pins the count.

## Built and not built

- Built in the page-writer check (PR 4765): `hooks/guard.py` (`judge`), `hooks/guard_pages.py` (`page_writer_hit`, `PAGE_WRITER_SESSION_REASON`).
- Built after PR 4765: the Stop-side page right reads the lease beside the tag. `_is_page_writer(path, root)` in `lint/report_guard.py` is true for a session whose record carries `cs-build:triage`, or that holds the live `lease/triage` of the checkout `root` under its own id (`own_session.lease_held_by`, the `holder:` line). Departs from "refuse at least what the tag refuses" (decision `hold-unsafe-after-round-3`): a session that holds `lease/triage` and has no tag newly passes. It is the real page writer. A lease read that fails, or no `root`, leaves the tag read alone to decide, so the session is not a page writer when the tag is absent. Cost: the tag read, then one local `git for-each-ref` when the tag is absent; unmeasured. Known gap, for slice 7 of plan `step-lease-readers`: a coordinator's or triage session's own first run is invisible to the local lease refs until a resume (`lease take` and `lease give` delete the tracking refs they wrote), so the tag covers it until slice 7.
- Out of scope: the other `_is_page_writer`, in `hooks/feedback_guard.py`, which reads no tag.

Kind: build
Plan: docs/decisions/page-writer-only.md#the-ruling (all)
