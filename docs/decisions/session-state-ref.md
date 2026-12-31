# Each session saves its state to git at turn start and turn end

Question: how does the page show each session's state, from every account, without asking the session?

Outcome: the owner sees which sessions wait on him, and which work or have stopped, from every account. No session is asked to answer.

Kind: build
Plan: docs/plans/status-tab-live.md#part-3-sessions-and-threads (all)

## Status

Ruled. The writer (`hooks/session_state.py`), the sweep (`state_ref_pass` in `janitor/sweep.py`) and the Worker's `list=sessions` (`skills/waiting-page/host/core.mjs`) are built. The Worker is not deployed. The page is not built; its change is in PR #6235, the page reader. Probes 2, 3 and 6 have not run.

## The ruling

- owner, 2026-12-30 22:48 CST: go ahead with the state save, with its two flaws planned first. His words: "alright go". Triage reads this as option c: a save when a turn starts or ends, and no other save. That reading is triage's, not his words. Home: `roadmap/rulings/own-session-state-saves-go.json` on branch `roadmap`.

## Probes

Run 2026-12-30 and 2026-12-31. The questions and their gates are in the plan, part 3.

- Probe 1 passed: a cloud session pushed a new ref under `refs/heads/state/`, and pushed again on top of it.
- Probe 2 has not run: it needs a turn end. The Stop save runs detached.
- Probe 3 has not run: it needs a usage limit or an interrupt. Both events keep their settings entries.
- Probe 4 failed. A `claude -p` child reads `CLAUDE_CODE_ENTRYPOINT=remote_desktop` like its parent. It has its own `CLAUDE_CODE_SESSION_ID`, but inherits `CLAUDE_CODE_REMOTE_SESSION_ID` and `MAILBOX_REPO`, so it would write its parent's ref. `CLAUDE_CODE_SESSION_ATTENDED` was 1 in the parent and 0 in the child, and unchecked on other kinds of cloud lane. So a run with 0 writes nothing (`hooks/test_session_state.py` `test_a_child_run_writes_nothing`). `CLAUDE_CODE_CHILD_SESSION` is 1 in both, so it tells them apart in no way. A judge child cannot write: its env comes from `JUDGE_ENV_ALLOWLIST` and it runs `--safe-mode`.
- Probe 5 passed with the shared read App, not the mail App: the GraphQL refs query under `refs/heads/state/` on `swlshiv/session-mailbox` returns each tip's message. The Worker reads with the shared read App, and the mail App stays write-only. The Worker's CPU cost is unmeasured until a deploy.
- Probe 6 has not run: no container reclaim was observed.
- Probe 7 passed on what was seen: task notifications, peer messages and `send_later` fires read as untyped. `capture()` returns None, not False, for a notice, so None counts as untyped. A plain-text `<wake>`, a webhook and another session's `send_later` were not observed.
- Probe 8 passed in the cloud: the newest title is readable, but only from the session's own `set_session_title` calls, so before its first own rename there is none. A refused or failed rename call also carries a title, so the writer leaves those out. The desktop app has not run.

## Ref and record

- One ref per session: `refs/heads/state/<session id>` in `swlshiv/session-mailbox`. The name has no day. A day in the name leaves one ref per active day. A cloud session cannot delete a ref. The cloud git proxy refuses a ref delete (read `hooks/lease.py`).
- The ref is a chain of commits. Each commit has an empty tree. Each commit's parent is the session's previous save. Each push names the sha the ref must still hold (`--force-with-lease`), and its commit is a child of that sha, so no push overwrites a commit. A ref the sweep deleted starts a new chain.
- Line 1 of a commit message is `state <id>`. Line 2 is JSON with `id`, `host`, `repo`, `title`, `code`, `state`, `why`, `since` and `at`.
- `id` comes from `own_session.own_body_id()`. Without it, `id` is `local_` plus the CLI uuid.
- `repo` comes from `mail.page_addr`. When the working directory is in no checkout, `repo` is `no-checkout`.
- `since` is when the state began. `at` is when the record was last written. A Stop that keeps `waiting` writes again: it keeps `since`, and refreshes `at` and `why`.
- `title` is the newest title in the transcript, from `title_status.applied_title`, which leaves out a rename call that was refused or failed. `code` is `title_status.code_of(title)`.
- `since` and `at` are ISO 8601 with an offset.
- An agent, a run with `CLAUDE_CODE_SESSION_ATTENDED=0` and an unset `MAILBOX_REPO` write nothing.
- With no local ref, the writer fetches the ref first. It applies the States rules to the tip its commit will sit on. When the rules say to save nothing on a local tip, it fetches and applies them again.
- A push that is rejected: fetch the ref once and compare `at`. If the remote `at` is newer, drop the save. Otherwise apply the States rules to the remote tip again. If they still write, rebuild the commit on that tip and push once more. This covers a turn-start push that lands first, and a container that freezes after a push and before `update-ref`.

## States

The first row that fits wins. Saves run at turn start (`hooks/local_time.py`), at each Stop (`hooks/stall_watch.py`), and at `StopFailure` and `Interrupt`, whose `settings.json` entries run `hooks/session_state.py`.

1. A Stop with code `!!` or `??`: `waiting`, with the code in words in `why`. It also holds while an agent runs. It always writes. When the last saved state is already `waiting`, it keeps `since` and refreshes `at` and `why`.
2. `StopFailure`: `failed`, with its reason. When the last saved state is `waiting`, it saves nothing.
3. A turn start, or a Stop with an agent or workflow still open: `working`. A turn start saves nothing when the last saved state is `waiting` and the owner did not type the prompt. A mail wake is not typed. The typed test is the feedback capture's test in `hooks/local_time.py`. A prompt the test does not call typed counts as untyped.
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
- If `StopFailure` or `Interrupt` does not fire (plan, part 3, probe 3), that event's settings entry is dropped. `StopFailure` takes States row 2 with it. `Interrupt` has no row of its own, so the `review`, `done` and `stopped` states stay. The 2-hour "no word since" covers it.

## Expiry and the page

- The page folds a `waiting` row on `since`. After 7 days the page puts it in its own fold: "N waiting on you for more than 7 days".
- The sweep deletes a `waiting` ref 30 days after its last write, so after its `at`. The 30 days is triage's pick.
- The sweep deletes any other ref with no write for 7 days.
- A ref with no readable record counts as any other ref, from its commit date. The probe left one: `refs/heads/state/probe-off-artifacts-1`.
- A `working` row with no write for 2 hours reads "no word since <time>" and leaves the count. Any state but `waiting` with no write for 24 hours goes to the closed fold.
- The sweep takes `MAILBOX_REPO` from its environment. When it is unset, as in the daily job, it reads `env.MAILBOX_REPO` from `settings.json`. Set and empty turns the pass off.
- The sweep runs in the daily janitor run, `janitor/sweep.py` full run, on a local machine only. Each delete is a push with `--force-with-lease` on the sha it read, so a ref that moved after the read stays.

## Cost

Each number counts the hook's detached start and the writer's git commands. A test sets both (`hooks/test_session_state.py`).

- Process starts per save: 6
- Process starts per rejected push: 10
- Commits: one per save, on the session's own ref.
- Files: none outside the mailbox cache, where a save writes git objects and the ref. No log file.
- Sweep: one fetch, one `for-each-ref`, and one push for each 50 old refs, in the daily janitor run.
- How often: up to two saves per turn, one at turn start and one at each Stop. A save may write nothing (see States).
- A tool call adds no save. No long-lived process starts.
- The save runs at a turn boundary, not on an ask. It is tracking under rule `outcomes-mechanize-rules`. Under triage's reading, the owner's ruling above covers it.

## Risks

- The titles and repo names of sessions in private repos go into the mailbox repo and onto the page. The page-move decision's risk line says so (`docs/decisions/page-moves-off-claude-artifacts.md`).
- A new cloud lane has no mailbox in its first moments, so its first save can fail. The Stop save repairs it. A session that never saves shows only in the page's "reported no state" count, and only when a lease or a pull names it.
- If no local session starts for weeks, refs pile up. The page reads at most 2,000 refs, then says "not read".
