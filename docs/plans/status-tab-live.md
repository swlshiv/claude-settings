# Plan: the hosted Status tab reads live work

Status: not built. Step: `status-tab-stale-on-step-write`. Base: origin/main a361f7a0ca, origin/roadmap 0979cbf757.

Refuter: refuter, 2026-12-30, revise (run a49581ac769f85256). It read the first draft, not this text; its changes are in this text.

Owner, 2026-12-30 16:41 CST, about the hosted page's Status tab: "like the statuses will actually load the live litems which currently triage cna't do". The tab showed "Steps not read", "Recently landed: not read", "threads unknown" and a pull list three days old.

## Cause

The tab draws `waiting/status.json` on the record branch. A session builds that file by hand from a live file. The last build had no `sessions` and no `landedPulls` list. The page writer already has the duty to refresh it (`skills/roadmap/SKILL.md`, "On a moved repo"), and 27 page exports passed with no refresh. So a written duty is not the fix.

## Part 1: open pulls, merged pulls and step leases come live

Branch `lane/status-live`. Needs one deploy, which only the owner runs. The page part works before the deploy, on the file's rows.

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

- A step commit pushed with plain git passes through neither tool. The next export or store write picks it up. The page says "steps changed since <time>" when the tree id it reads live differs from the file's. So `/live` also returns that tree id.
- Red: a changed step file gives a new status file in the same commit; no change gives none; a failed build leaves the old file, commits the rest and says so.

## Part 3: sessions and threads

Owner, 2026-12-30 17:06 CST, to this session's line that sessions may stay unknown because each account sees only its own: "well that's gotta be thought about and part of the fix, no?" So the tab shows live sessions from every account.

Refuter: refuter, 2026-12-30, revise (run a75b05b01c9bb6cda). It read the plan agent's draft, not this text; its changes are in this text.

**Choice.** Each session saves one small state file to git when its state changes, and `/live` reads them all. The writer (below) needs the owner's yes first: it is an exception to rule `outcomes-mechanize-rules`, since it runs on a change and not on an ask.

**Why not ask the sessions when the tab opens.** An idle cloud session's container is reclaimed, and its `mail wait` ends at the background time limit (measured 2026-12-30: stopped after 30 minutes). So a session that waits for the owner's answer, the row that matters most, could not reply. Leases and mail show activity, never "asking". A lister per account misses local sessions and freezes when he leaves the account. Session-board tracks these states already, on one computer only, and the owner said on Dec 27 that it is stretched past its intent (decision `session-messages`).

**State file.** Branch `sessions` of `swlshiv/session-mailbox`, `s/<session id>.json`: `id`, `hostId`, `host`, `repo`, `title`, `code`, `state`, `why`, `since`, `at`. The step and the pull are not in it: the page joins them by session id from the lease and the pull body.

**States**, the first row that fits wins:

1. A Stop with code `!!` or `??`: blocked ("asking in its chat"), also while an agent runs, since `bz` never hides a question.
2. A question box or a permission prompt in mid-turn: blocked. The next tool result or prompt sets working again.
3. `StopFailure`: failed, with its reason.
4. A prompt, or a Stop with an agent or workflow still open: working.
5. A Stop with `rev`: in review; `fin`: done; any other: stopped, with the code in words. `Interrupt`: stopped. A local `SessionEnd`: done, unless blocked.

**A dead session leaves the list**, worked out by the page as it draws: working with no write for 2 hours reads "no word since <time>" and leaves the count. Any state but blocked with no write for 24 hours goes to a closed fold. A blocked row stays in view with its age. The next writer drops files older than 7 days once the branch holds over 200.

**Worker** (part 1's deploy): `/live` also reads the `sessions` branch, in a second GitHub call with the mail App's token, which already reads that repo through GraphQL (`queryRepo`). The body passes on unread. A missing branch is a state, not a failure. Red: a mailbox error leaves the other lists intact.

**Page**: the thread list and counts from the files of this repo; other repos in one fold. A failed read says "Sessions not read", never zero. One line counts sessions that a live lease or an open pull names but that have no file.

**Writer** (branch `lane/session-state-file`, waits for his yes): `hooks/session_state.py`, called by hooks that already run. The push runs detached, so no prompt or stop waits for it. It writes only on a change, never replaces a newer file, and skips agents and headless runs. `mail wait` writes the state again at its start, because a new cloud lane gets the mailbox only during its first turn. The retry loop that `bin/mail` holds twice moves into `hooks/mail.py` first, so that no third copy is made. Red: each state above; a dead remote adds no wait; a lost race lands; the `mail` branch never moves; and a count of process starts and commits for one turn.

**Unknown until measured:** whether `StopFailure` fires at a subscription limit; whether a detached push finishes in a cloud container after the turn ends; which event a question box fires. The builder measures each first. An idle session whose account dies shows its last state until the 24 hours pass. Another Stop hook that blocks can show "stopped" while the turn goes on, until its next stop.

## Order

Parts 1 and 2 are built at the same time, and share no file. Part 2 names the field `build.stepsTree`; part 1 reads it, and treats a missing one as unknown.

Before the merge: each screen gets a verdict at each size and theme (skill `design-review`). After the deploy: the owner opens the tab for claude-settings and for one private repo, and a session compares both with GitHub and reads Cloudflare's CPU figure for that minute.

## What stays unknown

- Sessions and threads, until part 3 lands: only a Claude session can list them, and each account sees only its own.
- A lane with no lease and no pull, and a dead lane whose lease is still held (debt `lane-lease-never-given-back`).
- Next acts and owners stay as old as the last build that had a ledger, which part 2 carries over.

## Cost

Each opening of the tab: one Worker request, one GitHub call, and one token request on a cold start. Each export that follows a step change: one build, about 11 s, and one new file version. The growth of the record branch is unmeasured.

## Risks

- A leaked device key would also read pull titles and bodies of private repos. The page-move decision's risk line must say so.
- The CPU cost of `/live` is unmeasured, against the free plan's 10 ms.

## Weakest premises

1. The shared read App reads pull requests on private repos through GraphQL. Implied by decision `gh-api-budget`, unread for this query. If the proof fails, the owner adds one permission.
2. GitHub's GraphQL lists refs under `refs/heads/lease/` with each commit message. Unread.
3. Lanes take and give back their step leases: 3 were live against 98 `doing` steps, so pull matches carry most of the list.
