# Each session saves its state to git at turn start and turn end

Question: how does the page show each session's state, from every account, without asking the session?

Outcome: the owner sees which sessions wait on him, and which work or have stopped, from every account. No session is asked to answer.

Kind: build
Plan: docs/plans/status-tab-live.md#part-3-sessions-and-threads (all)

## Status

Ruled. The state save is not built on main; lane/session-state-save holds it. The page and the Worker's session read are partly built. The Worker's `list=sessions` is on main (commit 6b120ae4f2). The page's rows and folds are on lane/session-list-page (PR 6235). The probes in the plan run before the save is built, and the save waits for their results. The plan, part 3, says what each failed probe drops.

## The ruling

- owner, 2026-12-30 22:48 CST: go ahead with the state save, with its two flaws planned first. His words: "alright go". Triage reads this as option c: a save when a turn starts or ends, and no other save. That reading is triage's, not his words. Home: `roadmap/rulings/own-session-state-saves-go.json` on branch `roadmap`.

## Ref and record

- One ref per session: `refs/heads/state/<session id>` in `swlshiv/session-mailbox`. The name has no day. A day in the name leaves one ref per active day. A cloud session cannot delete a ref. The cloud git proxy refuses a ref delete (read `hooks/lease.py`).
- The ref is a chain of commits. Each commit has an empty tree. Each commit's parent is the session's previous save. A push never forces.
- Line 1 of a commit message is `state <id>`. Line 2 is JSON with `id`, `host`, `repo`, `title`, `code`, `state`, `why`, `since` and `at`.
- `id` comes from `own_session.own_body_id()`. Without it, `id` is `local_` plus the CLI uuid.
- `repo` comes from `mail.page_addr`. When the working directory is in no checkout, `repo` is `no-checkout`.
- `since` is when the state began. `at` is when the record was last written. A Stop that keeps `waiting` writes again: it keeps `since`, and refreshes `at` and `why`.
- `title` is the newest title in the transcript, from `title_status.newest_title`. `code` is `title_status.code_of(title)`. Both read `hooks/title_status.py` on origin/main 04e856b4bf.
- With no local ref, the writer fetches the ref first. It applies the States rules to the tip its commit will sit on.
- A push that is rejected: fetch the ref once and compare `at`. If the remote `at` is newer, drop the save. Otherwise apply the States rules to the remote tip again. If they still write, rebuild the commit on that tip and push once more. This covers a turn-start push that lands first, and a container that freezes after a push and before `update-ref`.

## States

The first row that fits wins. Saves run at turn start (`hooks/local_time.py`), at each Stop (`hooks/stall_watch.py`), and at `StopFailure` and `Interrupt` if those two events fire in the desktop app and in the cloud (plan, part 3, probe 3).

1. A Stop with code `!!` or `??`: `waiting`, with the code in words in `why`. It also holds while an agent runs. It always writes. When the last saved state is already `waiting`, it keeps `since` and refreshes `at` and `why`.
2. `StopFailure`: `failed`, with its reason. When the last saved state is `waiting`, it saves nothing.
3. A turn start, or a Stop with an agent or workflow still open: `working`. A turn start saves nothing when the last saved state is `waiting` and the owner did not type the prompt. A mail wake is not typed. The typed test is the feedback capture's test in `hooks/local_time.py`. If that test cannot tell a typed prompt from a mail wake (plan, part 3, probe 7), a prompt counts as untyped while the last saved state is `waiting`.
4. A Stop with `rev`: `review`. With `fin`: `done`. With any other code: `stopped`, with the code in words. `Interrupt`: `stopped`. When the last saved state is `waiting`, `Interrupt` saves nothing.

Codes `!!`, `??`, `rev` and `fin` come from decision `session-title-status`.

A Stop that `stall_watch.py` blocks saves nothing. The next Stop, which arrives with `stop_hook_active` true, saves the state the turn ended in. The save runs on that Stop too, before `stall_watch.py` skips its other checks.

Only the owner's typed prompt or a Stop with no `!!` or `??` clears `waiting`.

## Limits

- A question box or a permission prompt mid-turn saves nothing. The row reads `working` until the turn ends. Such a row leaves the count after 2 hours with no write, and leaves the open list after 24 hours.
- A terminal session with no rename tool cannot set `!!` or `??`, so it never reads `waiting`.
- An archived session whose last state is `waiting` keeps a false `waiting` row until the 30 days expire.
- A crash or a reclaimed container writes nothing. A real turn longer than 2 hours reads the same way. A heartbeat would fix it, but tracking that runs on a timer is barred (rule `outcomes-mechanize-rules`).
- Another Stop hook can block after the save. The row then reads `stopped` until the next Stop.
- If `StopFailure` or `Interrupt` does not fire in a session (plan, part 3, probe 3), that event's States row and settings entry are dropped. The 2-hour "no word since" covers it.

## Expiry and the page

- The page folds a `waiting` row on `since`. After 7 days the page puts it in its own fold: "N waiting on you for more than 7 days".
- The sweep deletes a `waiting` ref 30 days after its last write, so after its `at`. The 30 days is triage's pick.
- The sweep deletes any other ref with no write for 7 days.
- A `working` row with no write for 2 hours reads "no word since <time>" and leaves the count. Any state but `waiting` with no write for 24 hours goes to the closed fold.
- The sweep runs in the daily janitor run, `janitor/sweep.py` full run, on a local machine only. Each delete is a push with `--force-with-lease` on the sha it read, so a ref that moved after the read stays.

## Cost

- Process starts per save: unmeasured until the writer PR. That PR's tests set the count for the normal save and for the rejected-push route. The PR writes both numbers into this section before it merges. The save runs git commands and a Python script, and the lease code also runs `mktree` as a command.
- Commits: one per save, on the session's own ref.
- Files: none written on disk, except the local ref update. No log file.
- How often: up to two saves per turn, one at turn start and one at each Stop. A save may write nothing (see States).
- A tool call adds no save. No long-lived process starts.
- The save runs at a turn boundary, not on an ask. It is tracking under rule `outcomes-mechanize-rules`. Under triage's reading, the owner's ruling above covers it.

## Risks

- The titles and repo names of sessions in private repos go into the mailbox repo and onto the page. A page read key reads them too. The page-move decision's risk line says so (`docs/decisions/page-moves-off-claude-artifacts.md`).
- A new cloud lane has no mailbox in its first moments, so its first save can fail. The Stop save repairs it. A session that never saves shows only in the page's "no saved state" count, and only when a lease or a pull names it.
- If no local session starts for weeks, refs pile up. The page reads at most 2,000 refs, then says "not read".
