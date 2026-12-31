# Plan: the hosted Status tab reads live work

Status: part 1 built and deployed 00:29 CST Dec 31, 2026 (its Worker version and commit: `skills/waiting-page/host/README.md`, "The live program is"). Part 2 is built. Part 3: its records are built, and the Worker's `list=sessions` is on main (commit 6b120ae4f2). Before PR 6235, main's page read no refs: its `sessionRows` needs `sessions.entries`, a file tree, but the Worker returns the refs as `pageInfo` and `nodes`, so the page showed "Sessions not read". It named the state `blocked`. lane/session-list-page (PR 6235) makes the page read every page of refs, name the state `waiting`, and draw the rows and folds of step 6. The writer (`hooks/session_state.py`) and the sweep are built on lane/session-state-save. Step: `status-tab-stale-on-step-write`. Base: origin/main a361f7a0ca, origin/roadmap 0979cbf757.

Refuter: refuter, 2026-12-30, revise (run a49581ac769f85256), on an earlier draft.

Owner, 2026-12-30 16:41 CST, about the hosted page's Status tab: "like the statuses will actually load the live litems which currently triage cna't do". The tab showed "Steps not read", "Recently landed: not read", "threads unknown" and a pull list three days old.

## Cause

The tab draws `waiting/status.json` on the record branch. A session builds that file by hand from a live file. The last build had no `sessions` and no `landedPulls` list. The page writer already has the duty to refresh it (`skills/roadmap/SKILL.md`, "On a moved repo"), and 27 page exports passed with no refresh. So a written duty is not the fix.

## Part 1: open pulls, merged pulls and step leases come live

Branch `lane/status-live`. Deployed by the owner at 00:29 CST Dec 31, 2026, with the files of commit 65b4569739cfdd26d817197bc35e6fe356c178cd. The page part also works on the file's rows alone.

**Worker** (`skills/waiting-page/host/core.mjs`, `core.test.mjs`, `host/README.md`): a new route `GET /live?addr=`, device key needed.

- One GraphQL query with three aliased fields, sent with the shared read App's token. The Worker passes the answer on unread, as `/status` does. An `after` cursor for one named list reads a list past 100.
- `pulls`: open pulls: number, title, url, branch, draft, `createdAt`, `updatedAt`, body.
- `landed`: the 100 merged pulls updated last: number, title, url, `mergedAt`, `updatedAt`, base branch; plus the default branch name.
- `leases`: refs under `refs/heads/lease/` with their commit message.
- Red: no key gets 401; a bad address, list name or cursor gets 400 with no GitHub call; the query names the address's own repo; the body is unread before the reply; a non-200 answer gets 502 with no token in the text.

**Page** (`skills/waiting-page/page.html`, `tests/page.test.mjs`): read `/live` at each opening of the tab, lay it over the file, and redraw in place (`renderWip`, `renderLanded`, the read-at line). `/status` stays one read per load.

- A list with a GraphQL error, a null, or an unfinished page is unread. It falls back to the file's rows, their old time, and the words "live read failed". The other lists stay live.
- Open pulls: live rows. The act joins by number, only when the pull's `updatedAt` is not later than the act's read time. Otherwise the row's `actWhy` says so. Leave the shared pull list script as it is: `skills/roadmap/page/index.html` holds a copy that a test keeps equal.
- The page reads the session id from a pull's body by `build.py`'s `SESSION_ID` rule, last match. A contract test holds the two equal.
- Recently landed: pulls merged to the default branch, newest merge first. Drop a row older than the oldest `updatedAt` fetched, since rows may be missing below it.
- Steps in progress: a step with a live lease, or a `doing` step whose open pull matches it by branch (`<id>` or `lane/<id>`), by its `pr` field, or by its `lane` session id. Show "lease held since <time>" for a lease.
- Other `doing` steps: a valid `paused` shows Paused. The rest fold into one line: "N marked in progress, with no live lease and no open pull request. Sessions are not read." Never call them stalled.
- A contract test holds the page's lease reader to `hooks/lease.py` on the same records.
- One plain line says that sessions are not read, in place of the "threads unknown" chip.

## Part 2: the steps in the file stay fresh by code

Branch `lane/status-file-build`. No deploy.

`build.py --status-json` with no `--live` reads every step from the record branch (measured 2026-12-30: 11.4 s, 6.27 MB). `export_page.py` (a repo not yet moved) and `store_write.py` (a moved repo) run it inside the commit they already make, only when the step files changed since the file's own build. The file records the tree id of `roadmap/data/steps` it was built from. No timer, no new long-lived process. An automatic build has no live file, so it carries over the old file's live data (open pulls, acts and owners, merged pulls, stalled items) with its old read times. Without that, a hosted repo would lose its pull list until part 1 is deployed.

- A step commit pushed with plain git passes through neither tool. The next export or store write picks it up. The page compares the tree id it reads live with the file's, so `/live` also returns that tree id. Under the read time, after the live read answers, one line says which holds:
  - Same tree: "No step file has changed since then."
  - Different tree: "Steps changed since <time>: Open items is older than the step files."
  - The status file has no tree id: it is not known if the list is current, because the file does not say which step files it was built from.
  - The live read gave no tree id: it is not known if the list is current, because of the live read.
- Red: a changed step file gives a new status file in the same commit; no change gives none; a failed build leaves the old file, commits the rest and says so.

## Part 3: sessions and threads

Owner, 2026-12-30 17:06 CST: session state is part of the fix, so the tab shows live sessions from every account.

The scope follows triage's reading of the owner's ruling of 2026-12-30 22:48 CST. A refuter read an earlier draft (run a75b05b01c9bb6cda). No refuter has read this text yet. It needs one before the build.

**Choice.** Each session saves a small state record to git at turn start and at turn end. `/live` reads every record. The design is in decision `session-state-ref`: the ref, the record, the states, the expiry, the limits and the cost. Its ruling is there too.

**Why not ask the sessions when the tab opens.** An idle cloud session's container is reclaimed, and its `mail wait` ends at the background time limit (measured 2026-12-30: stopped after 30 minutes). So a session that waits for the owner's answer, the row that matters most, could not reply. Leases and mail show activity, never "asking". A lister per account misses local sessions and freezes when he leaves the account. Session-board tracks these states already, on one computer only. On 2026-12-27 the owner said it is stretched past its intent (decision `session-messages`).

**Probes, before the build.** The builder runs probes 1 and 5 first. Then it runs the rest, and records each result in decision `session-state-ref`. The gates:

- Probe 1 fails: the cloud half stops.
- Probe 5 fails: the whole part stops, writer included.
- Probe 2 fails: the Stop save runs inline, under `_nowindow.run_until_hang` (decision `hang-stop`). The hang bounds it, not a total time. The no-wait claim and the test "A dead remote adds no wait to the hook" then hold for the detached route only. Probe 2 does not stop the cloud half.
- Probe 3: an event that does not fire loses its settings entry and its state row. The 2-hour "no word since" covers it.
- Probe 4 fails (the entrypoint does not mark a child run): the writer needs one more test before it ships. See the writer tests.
- Probe 7 fails (the test cannot tell a typed prompt from a mail wake): treat the prompt as not typed when the last state is `waiting`, and let the Stop settle the state.
- Probe 8 fails (a cloud hook cannot read the title): no cloud session ever reads `waiting`.

1. From a cloud session with the mailbox attached, push a new `refs/heads/state/probe-…`, then push again on top of it. A local session deletes it.
2. In a cloud container, does a detached push finish after the turn ends? If not, the Stop save runs inline, with a bound.
3. Does `StopFailure` fire at a usage limit? The docs list `rate_limit` but no usage value. Does `Interrupt` fire in the desktop app and in the cloud?
4. What is `CLAUDE_CODE_ENTRYPOINT` in a cloud session, and in a judge's `claude -p` child? The child may inherit the session id and overwrite its parent's state.
5. Does the GraphQL refs query return messages with the read App's token on this private repo, and at what CPU cost? The Worker reads with the read App: `readApp` in `skills/waiting-page/host/core.mjs`, used by `/live` since commit 6c73821fba2. Only when no read App is set does `readApp` fall back to the mail App. The Worker's median is 1.9 ms, but four measured minutes held a request over the 10 ms limit.
6. Does the mail cache survive when a cloud container is reclaimed? The design works either way. This probe only sets how often the fetch runs.
7. On `UserPromptSubmit`, which input tells a typed prompt from a mail wake or a notice? The build reuses the feedback capture's test in `hooks/local_time.py`. This probe checks that the test tells them apart.
8. Does `title_status.newest_title` in `hooks/title_status.py` (origin/main 04e856b4bf) return the current title in a cloud session and in the desktop app? The record's `code` comes from `title_status.code_of` on that title. Every `waiting` row depends on `code`.

A question box makes no save in this design, so its event is not probed.

**Build, in order.** Each PR goes on its own green run and its own review.

1. **Records.** Done in this change: decision `session-state-ref`, this part, the glossary row "session state", and the risk line in `docs/decisions/page-moves-off-claude-artifacts.md`.
2. **Tests first, red,** under decision `test-practices`. The test cases are below.
3. **Writer.** New `hooks/session_state.py`. It applies the States rules in decision `session-state-ref` at each call, and never replaces a newer record.
   - Callers: `hooks/local_time.py` at turn start; `hooks/stall_watch.py` `stop()` at each Stop, before its skip of `other_checks()` when `stop_hook_active` is true; new `settings.json` entries for `StopFailure` and `Interrupt`. No save runs at `SessionEnd`.
   - The hook stamps `at`, then calls `_nowindow.spawn_detached`, so no prompt or stop waits for it. The `typed` flag goes to that detached process, which applies the States rules to the tip. If probe 2 fails, the Stop save runs inline under `_nowindow.run_until_hang`, and the no-wait claim holds for the detached route only.
   - With no local ref, the writer fetches the ref first.
   - `hooks/mail.py` `push` takes a ref, with `REF` as the default. The retry loop in `bin/mail` does not move: each session writes only its own ref, so there is no shared race.
   - Skip agents (`agent_id`), headless `claude -p` runs and an unset `MAILBOX_REPO`.
   - No save at `mail wait`. A new cloud lane's first save can fail. The Stop save repairs it.
4. **Sweep.** In `janitor/sweep.py`, full run of the daily janitor run. Not in `hooks/daily_note.py`. Never in the cloud.
5. **Worker.** Built on main: `skills/waiting-page/host/core.mjs` and `host/README.md` (commit 6b120ae4f2), and the cases in `core.test.mjs` (commit 6fe8010acb). `list=sessions[&after=]` sends one GraphQL query to `MAILBOX_REPO` with the read App's token: `sessions: refs(refPrefix:"refs/heads/state/", first:100, after:…)`, with `pageInfo`, `name` and the commit `message`. The body passes on unread through `passOn`. Cost: one subrequest per page of 100, plus one token request when cold. Its deploy is not recorded in this plan.
6. **Page.** Built on lane/session-list-page (PR 6235): `skills/waiting-page/page.html`, `page.test.mjs`. `sessionRecord` reads each ref's commit message, and `liveSessions` follows every page through `liveList`, up to `LIVE_PAGES` (20 pages of 100). `leaseOf` reads the `local:` line, since the desktop app's session id differs from the CLI's uuid (`hooks/own_session.py` `local_session_id`). The page's state name is `waiting`, and `sessionRow` counts a question's age from `since`. The fold of questions older than 7 days is `ASKED_LONG_MS` (7 days), counted from `since`, and it sits above the steps. The name `BLOCKED_OLD_MS` is gone. The design-review verdict is not recorded in this plan.
7. **Merge and deploy.** Each PR on its own green run and review. The owner runs the deploy. After it, compare the tab with the live refs, and read Cloudflare's CPU figure for that minute.

**Test cases.**

- Writer:
  - Each state in decision `session-state-ref`, one case per row. Include a Stop with `!!` or `??` while an agent runs.
  - A Stop with `!!` or `??` while the last state is `waiting` writes again: it keeps `since` and refreshes `at` and `why`.
  - A `StopFailure` with the last state `waiting` writes nothing.
  - An `Interrupt` with the last state `waiting` writes nothing.
  - A turn start with the last state `waiting` and no typed prompt writes nothing. A typed prompt writes `working`.
  - No local ref, remote `waiting`, untyped prompt: nothing is written.
  - A Stop with `stop_hook_active` true writes the final state.
  - A Stop that `stall_watch` blocks writes nothing.
  - A late `working` push after `waiting` leaves `waiting`. A rejected push drops the save when the remote `at` is newer. Otherwise it applies the States rules to the remote tip again.
  - A lost local ref rebuilds on the remote tip.
  - A dead remote adds no wait to the detached hook. If probe 2 fails, a dead remote stops the inline save at the hang bound instead.
  - If probe 4 does not mark a child run, a child that carries the parent's session id writes nothing. This test lands before the writer ships.
  - An agent, a headless run and an unset `MAILBOX_REPO` write nothing.
  - A working directory in no checkout writes `repo` as `no-checkout`.
  - `refs/heads/mail` never moves.
  - The process starts and commits of one turn equal the count the test sets, and a tool call adds none.
- Sweep:
  - A `waiting` ref 29 days old stays. One 31 days old goes.
  - A stopped ref 8 days old goes.
  - A ref that moved after the read stays.
  - The cloud never sweeps.
- Worker:
  - No key gets 401.
  - The query goes to the mailbox repo with the read App's token.
  - The cursor is passed.
  - The body is unread.
  - A non-200 answer gets 502, with no token in the text.
  - Plain `/live` is unchanged.

**Unknown until probed:** all eight probes. The limits of the design are in decision `session-state-ref`.

## Order

Parts 1 and 2 are built at the same time, and share no file. Part 2 names the field `build.stepsTree`; part 1 reads it, and treats a missing one as unknown.

Before the merge: each screen gets a verdict at each size and theme (skill `design-review`). After the part 1 deploy, the CPU figure for its first minute is under "Risks". A comparison of the tab with GitHub, for claude-settings and one private repo, is not recorded here.

## What stays unknown

- Sessions and threads, until part 3 lands: only a Claude session can list them, and each account sees only its own.
- A lane with no lease and no pull, and a dead lane whose lease is still held (debt `lane-lease-never-given-back`).
- Next acts and owners stay as old as the last build that had a ledger, which part 2 carries over.

## Cost

Each opening of the tab: one Worker request, one GitHub call, and one token request on a cold start. Each export that follows a step change: one build, about 11 s, and one new file version. The growth of the record branch is unmeasured.

## Risks

- A leaked device key would also read pull titles and bodies of private repos. The page-move decision's risk line must say so.
- CPU against the free plan's 10 ms. In the first minute after the deploy of 00:29 CST Dec 31, 2026 (Worker version f7305fbc-480e-4a71-9789-ad1237690e9d), the Worker measured 14 requests and no errors. Processor time: median 2.5 ms, highest 14.3 ms, over the 10 ms limit. None was refused. Which request took 14.3 ms is unknown. One minute is one sample.

## Weakest premises

1. The shared read App reads pull requests on private repos through GraphQL. Implied by decision `gh-api-budget`, unread for this query. If the proof fails, the owner adds one permission.
2. GitHub's GraphQL lists refs under `refs/heads/lease/` with each commit message. Unread.
3. Lanes take and give back their step leases: 3 were live against 98 `doing` steps, so pull matches carry most of the list.
