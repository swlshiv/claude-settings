# Plan: the hosted Status tab reads live work

Status: part 1 built and deployed 00:29 CST Dec 31, 2026 (its Worker version and commit: `skills/waiting-page/host/README.md`, "The live program is"). Part 2 is built. Part 3: its records, writer, sweep and the Worker's `list=sessions` are built. The Worker is not deployed. The page's session reader still reads a file tree, not refs (step 6 changes it, and is not built). Step: `status-tab-stale-on-step-write`. Base: origin/main a361f7a0ca, origin/roadmap 0979cbf757.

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

**Probes.** Decision `session-state-ref` holds each result. Probes 2, 3 and 6 have not run. Their questions and gates:

2. In a cloud container, does a detached push finish after the turn ends? If not, the Stop save runs inline, under `_nowindow.run_until_hang` (decision `hang-stop`), and the no-wait claim holds for the detached route only.
3. Does `StopFailure` fire at a usage limit? The docs list `rate_limit` but no usage value. Does `Interrupt` fire in the desktop app and in the cloud? An event that does not fire loses its settings entry.
6. Does the mail cache survive when a cloud container is reclaimed? The design works either way. This probe only sets how often the fetch runs.

A question box makes no save in this design, so its event is not probed.

**Build, in order.** Each PR goes on its own green run and its own review.

1. **Records.** Done in this change: decision `session-state-ref`, this part, the glossary row "session state", and the risk line in `docs/decisions/page-moves-off-claude-artifacts.md`.
2. **Tests.** Done: `hooks/test_session_state.py` and `janitor/test_session_state_sweep.py`.
3. **Writer.** Done: `hooks/session_state.py`. Decision `session-state-ref` holds its callers and rules.
4. **Sweep.** Done: `state_ref_pass` in `janitor/sweep.py`.
5. **Worker.** Done: `skills/waiting-page/host/core.mjs`, `core.test.mjs`, `host/README.md`. `list=sessions[&after=]` sends one GraphQL query to `MAILBOX_REPO` with the read App's token: `sessions: refs(refPrefix:"refs/heads/state/", first:100, after:…)`, with `pageInfo`, `name` and the commit `message`. The body passes on unread through `passOn`. Cost: one subrequest per page of 100, plus one token request when cold. Until the page reads these refs, it says "Sessions not read". Only the owner's deploy is left for this step.
6. **Page.** `skills/waiting-page/page.html`, `page.test.mjs`. `sessionRows` reads refs, and `liveSessions` follows every page through `liveList`. `leaseOf` reads the `local:` line, since the desktop app's session id differs from the CLI's uuid (`hooks/own_session.py` `local_session_id`). The page's `BLOCKED_OLD_MS` is 7 days. It becomes the waiting fold, counted from `since`. The page's state name `blocked` becomes `waiting`. Re-point `sessionsReply` in the tests, the one helper that knows the shape. Run skill `design-review`: a verdict at each size and theme.
7. **Merge and deploy.** Each PR on its own green run and review. The owner runs the deploy. After it, compare the tab with the live refs, and read Cloudflare's CPU figure for that minute.

**Worker test cases.** Written, in `skills/waiting-page/host/core.test.mjs`: no key gets 401 (the `/live` route loop); the query goes to the mailbox repo with the read App's token; the cursor is passed; the body is unread; a non-200 answer gets 502, with no token in the text; plain `/live` is unchanged.

**Page test cases** still to write, on a synthetic clock (`test-practices` P5):

- A `waiting` row whose `since` is 8 days old sits in its own named fold, with a count.
- A silent `working` row reads "no word since" after 2 hours, and leaves the count. The test at `skills/waiting-page/tests/page.test.mjs` (the hosted-page test on a blocked session) uses 3 hours.
- 101 refs are all read. A failed second page reads "not read".
- A desktop lease joins through `local:`.

**Unknown until probed:** probes 2, 3 and 6. The limits of the design are in decision `session-state-ref`.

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
