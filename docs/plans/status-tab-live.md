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

`build.py --status-json` with no `--live` reads every step from the record branch (measured 2026-12-30: 11.4 s, 6.27 MB). `export_page.py` (a repo not yet moved) and `store_write.py` (a moved repo) run it inside the commit they already make, only when the step files changed since the file's own build. The file records the tree id of `roadmap/data/steps` it was built from. No timer, no new long-lived process.

- A step commit pushed with plain git passes through neither tool. The next export or store write picks it up. The page says "steps changed since <time>" when the tree id it reads live differs from the file's. So `/live` also returns that tree id.
- Red: a changed step file gives a new status file in the same commit; no change gives none; a failed build leaves the old file, commits the rest and says so.

## Part 3: sessions and threads

Not designed yet. Owner, 2026-12-30 17:06 CST, to this session's line that sessions may stay unknown because each account sees only its own: "well that's gotta be thought about and part of the fix, no?" So the tab shows live sessions from every account. A Plan agent and a refuter design it, and it goes into the same deploy as part 1.

## Order

Parts 1 and 2 are built at the same time, and share no file. Part 2 names the field `build.stepsTree`; part 1 reads it, and treats a missing one as unknown.

Before the merge: each screen gets a verdict at each size and theme (skill `design-review`). After the deploy: the owner opens the tab for claude-settings and for one private repo, and a session compares both with GitHub and reads Cloudflare's CPU figure for that minute.

## What stays unknown

- Sessions and threads, until part 3 lands: only a Claude session can list them, and each account sees only its own.
- A lane with no lease and no pull, and a dead lane whose lease is still held (debt `lane-lease-never-given-back`).
- Next acts and owners stay as old as the last build that had a ledger.

## Cost

Each opening of the tab: one Worker request, one GitHub call, and one token request on a cold start. Each export that follows a step change: one build, about 11 s, and one new file version. The growth of the record branch is unmeasured.

## Risks

- A leaked device key would also read pull titles and bodies of private repos. The page-move decision's risk line must say so.
- The CPU cost of `/live` is unmeasured, against the free plan's 10 ms.

## Weakest premises

1. The shared read App reads pull requests on private repos through GraphQL. Implied by decision `gh-api-budget`, unread for this query. If the proof fails, the owner adds one permission.
2. GitHub's GraphQL lists refs under `refs/heads/lease/` with each commit message. Unread.
3. Lanes take and give back their step leases: 3 were live against 98 `doing` steps, so pull matches carry most of the list.
