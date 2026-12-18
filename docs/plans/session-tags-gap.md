# Session tags: what was ever readable, and what depends on them

Lane `session-tags-unread` (topic session-tags), 2026-12-11. Report only. No guard, hook or rule is touched. Goal: the owner picks a fix (section 4). It is a record for the debt `session-tags-not-readable` (draft PR 4634, "a session cannot read a peer's tags").

Reads: `origin/main` at a1174a78167e for code (agent audits), and 4b0e2941bf for the decision lines re-checked by hand. Repo history counted by REST at a1174a78167e: 4635 PRs (93 open, 2891 merged, 1651 closed unmerged). Dates UTC unless a CST stamp is given. Three read-only agents ran the scans (Explore, sonnet): PR and branch check, transcript and log hunt, guard audit. A claim marked UNKNOWN could not be read.

## Verdict, in short

- **Desktop never had a tag read or write.** No transcript on this Mac shows a tag tool call or a `tags` key in a `list_sessions` or `get_session` result, from 2026-11-01 to 12-11 (section 2).
- **Tags exist on a second tool set**, the cloud server `claude-code-remote`: `set_session_tags`, a `tags` filter on `list_sessions`, a `tags` field on `create_session`. It appears in the tool list of 3 local sessions only (11-10 twice, 12-10 18:12 CST once). Nobody called it there (section 2).
- **The two dated claims came from cloud sessions, by commit trailer.** e9a60f133d (11-12, "add and remove both work") and 400fa66a92 (11-15, `tags` in rows) each carry `Claude-Session: https://claude.ai/code/session_...`, the web (cloud) session form. Their transcripts could not be read (`read_cloud_session`: "Session not found" for both). No repo text pastes a real result, so whether cloud tags work is UNKNOWN (section 2).
- **Owner's hypothesis** (tags were only a relabeling of names): not supported as stated. The cloud schema has a real `tags` parameter. But in Desktop, tags never existed, so the rules were written for a tool set a Desktop session does not have. Whether cloud tags work is UNKNOWN: no cloud transcript was scanned.
- **Today's effect**: most tag-reading guards never run in Desktop, so they cannot refuse. A few fail open (section 3). The text rules (find the writer by tag) cannot be followed.

## 1. Prior-work check (every PR state, branches, main)

Net: PR title, branch and body scanned for all 4635 PRs; `git log -S` over all branches (3734 remote, about 796 `archive/*`) for `set_session_tags`, `cs-step`, `cs-repo`, `cs-build`, `cs-topic`. Diffs and PR comments were mostly unread.

**Result: no PR or commit in history pastes a `tags` result from `list_sessions` or `get_session`.** Every read is a described report, or a hand-built test fixture.

| Kind | Item | Date | Source |
|---|---|---|---|
| Earliest first-hand claim (described) | c6456babe7, lane c201-L3 outbox file, on `roadmap` and `archive/*` only: "`list_sessions mine:true` rows carry `tags`. The `tags` filter errors for in-session callers" | 2026-10-28 | commit or PR named in the row |
| First tool-name use | 0b855041e1 in PR 729 names `mcp__claude-code-remote__set_session_tags` | 2026-10-28 | commit or PR named in the row |
| Tag tiers first written, no evidence cited | 017fae358b in PR 800 (merged) added "Tier tags" to `session-tiers` | 2026-10-29 | commit or PR named in the row |
| Fixture built to look like the real record | 58e93080f5; later PRs 878, 897, 1095 (1095 built `roadmap-one-writer`) | 2026-10-30 to 11-02 | commit or PR named in the row |
| Tested claim, the only verbatim text | e9a60f133d (PR 2848): "tested 2026-11-12: add and remove both work"; quotes the error "tags filter is not currently available" | 2026-11-12 | commit or PR named in the row |
| Shape claim | 400fa66a92 (PR 3560): `{"ccr":{"data":[{"id","title","session_status","tags"...` "(measured 2026-11-15)", source of `brief-ids-in-roster` line 26 | 2026-11-15 | commit or PR named in the row |
| Built on tags, fixtures only | PR 890 (merged 11-01), `lane-step-dup` PR 3285 (merged 11-15; cites a $37.51 duplicate lane on 11-08), PR 3310 (consultant tag), PR 3474 (merged 11-16; arbiter tag left open, debt `arbiter-merge-tag-unknown`) | Nov | commit or PR named in the row |
| Built on tags, closed | PR 3124 (closed unmerged 11-19): "result shape `{"sessions":[{"id","tags"}]}` is assumed, not measured". Seed commit c3066c7a56 (11-13) holds its tests. | 11-13 to 11-19 | commit or PR named in the row |
| Failed or empty reads | 85e563e00e and c6456babe7 (filter errors in-session); c601095393 and PR 1976 (closed): "`list_sessions` has no tag filter in cloud sessions", three sightings 11-08; PR 2572 (closed), f12c10942f, PR 3168: "`start_session` has no tags field" | 10-28 to 11-13 | commit or PR named in the row |
| Moves away from tags | PR 4335 (merged 12-05) and PR 4585 (open): role proof by lease or branch, not tag | Dec | commit or PR named in the row |
| This gap | PR 4634 (open): debt `session-tags-not-readable` | 12-11 | commit or PR named in the row |

Where each decision claim came from (`git log --follow`, agent 1):
- `session-tiers` line 56 (triage tag read): 7c383d55e2, 11-02, no result cited.
- `session-tiers` lines 104 and 106 (self-tag "tested 2026-11-12"; filter "errors"): e9a60f133d.
- `session-tiers` line 216 (tags each coordinator sets): 06d0efa2ca, 10-30, attribution only.
- `session-tiers` lines 280-281 (live-coordinator check): 017fae358b and 2c79cc30ff, 10-29, no evidence.
- `brief-ids-in-roster` line 26: created e5e9abd85c 11-14; the "measured 11-15" line came with 400fa66a92.
- Lines re-read by hand at 4b0e2941bf: the 11-12 "tested" text is at `session-tiers` line 104 and the filter error at line 106; `brief-ids-in-roster` line 26 holds the 11-15 shape claim. `session-tiers` lines 268-273 already say a local session has no tag and is proved by the lease or the roster.

## 2. When and where tags were readable or settable

Scan: every `*.jsonl` under `~/.claude/projects` (855 dirs, subagents included) with mtime from 2026-11-01, parsed per line; Desktop metadata `claude-code-sessions/*/*/local_*.json` (1,223 files); `~/Library/Logs/Claude`. Not scanned: cloud-session transcripts (not on this Mac), Desktop logs before 12-02 (none exist), IndexedDB and Local Storage.

- **0 tag-tool calls.** Zero `tool_use` of any tag tool in the transcripts, across 1,739 `start_session`, 881 `list_sessions` and 358 `get_session` calls checked.
- **0 `tags` keys.** About 3,000 parsed `list_sessions` and `get_session` results, 11-01 to 12-11, never carry `tags`. Row keys: `sessionId, title, cwd, branch, isArchived, isRunning, lastActivityAt, group, link, remoteControlActive, name, startedBy`, later `parentSessionId` and others.
- **No `ccr` envelope.** No MCP result contains `{"ccr":{"data":` or an `<other-session ... untrusted>` block. Every such string sits in a `Read` or `Bash` result of a decision doc or hook.
- **Desktop tool schema never changed on tags.** `ccd_session_mgmt__list_sessions` had only `group, include_archived, limit, linked` in 1,769 request shapes (CLI 2.1.308 on 10-23 to 2.1.341 on 12-11). `ccd_session__start_session` had no `tags` field in 1,202 shapes.
- **The error text.** "tags filter is not currently available" appears only in `Read` or `Bash` results (51 files, earliest 12-09), never in an MCP result.

Timeline (UTC; "none" = ToolSearch found no tag tool):

| Date | Evidence | Type | CLI |
|---|---|---|---|
| 11-06 01:53 | ToolSearch `set_session_tags`: no match | none | 2.1.317 |
| 11-09 00:21 | query "session tags set_session_tags": no tag tool | none | 2.1.317 |
| 11-10 01:39 and 01:40 | 34 `mcp__claude-code-remote__*` tools listed, incl. `set_session_tags` (add, remove, session_ids), `list_sessions` and `create_session` with `tags`. Prompt was "test"; no call. | present, tool list only | 2.1.317 |
| 11-12 01:31 | ToolSearch `set_session_tags`: no match (two sessions) | none | 2.1.321 |
| 11-14 02:00 | a model wrote: "No tool here can set session tags... only cloud sessions have" | prose | 2.1.325 |
| 11-16 01:20 | a model wrote: "desktop sessions have no tag tool" | prose | about 2.1.325 |
| 11-19, 11-21, 11-23 | ToolSearch: no match | none | 2.1.326 to .330 |
| 12-11 00:12 (12-10 18:12 CST) | 31 remote tools listed incl. `set_session_tags`, a `list_sessions` tags filter, `create_session` `tags` ("Editable later via set_session_tags"). No call. | present, tool list only | 2.1.341 |
| 12-11 21:14 and 22:13 | ToolSearch: no match, incl. this lane (measured by hand, plus `get_session self` and `list_sessions`: no `tags` key) | none | 2.1.341 |

- Oldest and newest tag-tool evidence: the 11-10 and 12-11 tool lists. Real calls or tag-bearing results: none on this Mac.
- The remote server's full tool set showed in only those 3 sessions, all in the `-Users-shivinate-Developer` project dir. From 10-26 to 11-09 the remote server showed only `send_message` (57 calls, results `{"status":"delivered"}`). Why only those 3: UNKNOWN.
- The two dated claims (11-12 tested, 11-15 shape) were committed 11-12 16:27 and 11-15 20:12 (e9a60f133d, 400fa66a92). No local transcript holds their source. Each commit carries a `Claude-Session: https://claude.ai/code/session_...` trailer (session_013NEJKzCV3NzW5wxzNQ6fWU and session_013NEJL1dWDwSfTGh5nHwsZp), so both were cloud sessions. Their PRs are 2848 (branch `archive-flow-prose`) and 3560 (branch `session-roster-at-start`). Reading those sessions with `read_cloud_session` returned "Session not found" for both, so the real call and result stay unread. The `ccr` shape also matches the remote server, whose `list_sessions` says "List Claude Code Remote sessions".
- App version: today 19.9903.0 (`/Applications/Claude.app/Contents/Info.plist`). Desktop logs show 18.19841.1 (12-02), 18.35363.x (12-04 to 12-10), 18.57950.x, then 19.9903.0 from 12-10 15:29 CST. November app version: UNKNOWN. The app UI bundle has a label "Updating session tags" for `set_session_tags`, next to the remote-server names `create_session`, `send_message`, `interrupt_session`: the label belongs to the remote tool set.
- **What Desktop rows already carry** (measured in this lane, 2026-12-11, `list_sessions` rows and `get_session self`). A `list_sessions` row: `cwd`, `branch`, `prNumber`, `prState`, `nestedUnder`, `state`, `title`; and, only for a session another session started, `name` and `startedBy`. `get_session` adds `originCwd`, `worktreePath`, `worktreeName` and `parentSessionId`. So a row carries `cwd`, not `originCwd`, and `name` and `startedBy` exist only on linked sessions. The tags tried to say repo, role, step and topic. Repo is `cwd` on a row (`originCwd` on `get_session`); step is `name` (linked sessions) or `branch`; the starter is `startedBy`.

## 3. What depends on a tag read, and what it does with no read

Gates, from agent 3: a guard on `mcp__claude-code-remote__*` tool names never matches Desktop's `mcp__ccd_session_mgmt__send_message` or `mcp__ccd_session__start_session` (G1; `start_session` has no PreToolUse hook, `settings.json` 458 is PostToolUse, `hooks/guard_rule9.py` 24-28); `is_cloud()` is false in Desktop (G2, `hooks/guard_core.py` 38); `remote_session_id()` (`hooks/override.py` 1480) is empty (G3, measured in one Bash process: `CLAUDE_CODE_REMOTE`, `CLAUDE_CODE_REMOTE_SESSION_ID`, `CLAUDE_CODE_SESSION_ID` unset; `machine-load-brake.md` 19 calls Desktop's value unmeasured). Desktop's real result shape (missing `tags` key or `[]`) is UNKNOWN, so cells give both where they differ. Lines are as read at a1174a78167e. Fallback: what the code does instead.

| Item | Where | Reads / writes | On no read | Fallback |
|---|---|---|---|---|
| Lane-start field rules (effort pin, repo tag, settings, title slug, one-topic start arm, step-dup create arms, model floor lane arm) | `hooks/guard_rule9.py` 312-359; `hooks/guard_merge.py` 3921-4060; `hooks/guard_lane_start.py` 63, 71 | Tags in a `create_session` input | **Never fires** (G1). `start_session` is unhooked and has no `tags` field (`start_session_audit.py` 65) | Audit reads the prompt's `Lane brief:` line; checks only unread handoff, no model, Opus. See note `desktop-lane-effort-unpinned` |
| lane-one-topic, lane-step-dup brief arms | `guard_merge.py` 3803, 3876-3914, 3972-4021 | Target's tags; `list_sessions` rows | Desktop: **never fires**. Cloud, no record: **fails closed** (3913, 3980). Cloud, empty tags: one-topic **fails open** (3914); step-dup refuses an empty-tag own record (4008); a tagless list finds no carrier: **fails open** (4021) | none. Note `step-dup-live-untagged-allows` puts a duplicate at about $37 |
| Merge role and confirm proofs | `guard_merge.py` 2545-2575, 2637-2715; `merge/merge.py` 9296 | Own record's cs-build, cs-step, cs-repo | `role_proof_hit`: **fails closed** (2575). `repo_proof_hit`: **never fires** in Desktop (G2, 2650). Cloud empty: **fails closed** unless a lease proves (2706-2709) | hat lease; `read_merge_record` |
| Lane ready mark | `guard_merge.py` 2718-2787 | Own record's lane tag | Desktop: **never fires** (G2). Cloud, none or `[]`: **fails open** (`_own_record_is_lane` returns False, docstring 2770-2772) | none |
| Roadmap record push (`roadmap-one-writer`), `_own_role_proved` | `guard_merge.py` 3166 (`_own_proved_tags`), 3218 (lease only, **no tag read**), 3298, 3353-3396 | Own tags for a cloud lane only | **Fails closed.** Desktop is `local` (3390): only the session's own handoff path passes, by branch name (3298). Triage proved by `lease/triage` | lease, branch slug |
| trust-card-in-build | `guard_merge.py` 3407-3422 | Own record, any cs-build tag | Desktop or no id: **fails closed** (3422), even for an untagged owner session. Cloud none: refuses. Cloud `[]`: allows | override only. Whether Desktop has these two tools: UNKNOWN |
| lane-closes-after-records | `guard_merge.py` 3725-3756 | Target's tags | Desktop: **never fires** (G1; Desktop archive tool name UNKNOWN). Cloud none: refuses (3755). Cloud `[]`: **fails open** (3756), so a lane with open records can be archived | none |
| target-id-in-roster | `guard_merge.py` 4391, 4406 | Own cs-repo tags | **Never fires** in Desktop (G1). With no tags every sighting counts (looser); any error passes (4415) | roster rows (4426) |
| Load brake, lane session | `hooks/guard_load_brake.py` 550-575; `hooks/guard.py` 2348 | Own lane tag | **Never fires** (G3, 559 behind `is_cloud()` at 554) | the brake still checks at lane start |
| `start_check` lane flag | `hooks/start_check.py` 57-61, 95 | Text to the model: "read get_session; if tags include cs-build:lane, do no work" | **Text only.** A Desktop model sees no tag, reads itself as an owner session, goes on: **fails open**, but only when the machine is full at startup. See `start-checks-after-call` line 79 (unmeasured) | none |
| Report guard | `lint/report_guard.py` 1901-1921, callers 1995, 3455, 3618 | Own lane, consultant, triage tags | **Never fires** (G3: `if own_id`). A Desktop lane is judged owner-facing (risk of a false alarm); the review-record PASS check (3618) is skipped: **fails open** | `triage_hold` (4103, 4113) reads the lease; its docstring (107-108) still says tag |
| owner_waits_gap | `hooks/swlshiv_precompaction.py` 1534-1586, 1636 | Own tags and `set_session_tags` calls in the transcript | **Never fires.** `COORDINATOR_TAG in tags` is false, so it returns "" (1636). Whether Desktop's record id equals the Stop payload's id: UNKNOWN (1632) | none |
| Roadmap build, `merge --idle-lanes` | `skills/roadmap/build.py` 325, 940-947, 2259-2262; `merge/merge.py` 9401-9440 | Tags in the live file's session rows | Every `doing` step with no open PR reads as stalled (false alarm); "lanes to archive" is empty, so no lane is archived: **never fires** | PR-head match (`lane_head_refs`). The `stalled step:` lines feed `triage_hold` |
| Auto-mode allow lines | `settings.json` 111, 114-121; `.claude/CLAUDE.md` "Relayed yes"; `auto-mode-owner-acts` 26-30 | Classifier text keyed on "a session tagged cs-build:*" | **Text only.** An untagged session matches no entry, so the merge asks: **fails closed**. Whether the classifier can see tags: UNKNOWN. Note `rekey-grant-lines-to-leases` | owner prompt |
| tier_line and templates | `hooks/session_start.sh` 46-49; `skills/project-ops/templates/operating-model.md` 18-21, 106, 118, 132-134; `brief*.md`; `own_session.py` 404, 411; `guard_merge.py` 4373 | Text tells the model to write tags (self-tag with `set_session_tags`, `cs-archive-ready:`) and read them | `tier_line` **never fires** in Desktop (47). A model cannot write tags (tool absent). The duplicate-coordinator check (132-134) finds none active and proceeds: **fails open**. The filter text errors (`session-tiers` 106) | `lease take`, roster |
| waiting-page, relayed-grant | `skills/waiting-page/SKILL.md` 481-483; `relayed-grant-read-from-page` 62 | Finds a receiver by tag | **Text only.** No match gives status `unknown`, never `ended`; a line says "act unconfirmed". Safe | |
| Coordinator brief and decisions: find the writer, triage, coordinator by tag | `session-tiers` 56, 66, 104, 106, 216, 280-281; `session-messages` 113 (doorbell picks target by tags), 177 (a hook cannot read session tags) | Text to models | **Text only; cannot be followed in Desktop.** The only working lookup is the standing-sessions roster printed at session start | roster |

Tag writes: no code calls `set_session_tags`. The scanners only read it back from the transcript (`own_session.py` 176, `swlshiv_precompaction.py` 1567). Writes happen through model text and `create_session` tags. Mentions only: `hooks/shared_names.py` 31, `hooks/mutate_guard.py` 3408-3444, `mods/session-board/hooks/lib.mjs` 388, `lint/ste_lint.py`, `lint/_transcript.py` 159, `bin/lane-start` 62-71, and the notes and debts that name tags.

Fixtures: all hand-built. `role_record` (`tests/guard/s13406-merge.py` 760) and `stepdup_row` (838) always write a `tags` list, copied from the 11-15 cloud shape. No own-record fixture has a missing or `[]` tags value and none models a Desktop result. Only `skills/roadmap/test_build.py` 1158 and 1756 cover empty or missing tags, and only for list rows.

Worst three, for the owner:
1. The whole lane-start family never runs on `start_session`. Nothing checks a Desktop lane's effort, repo tag or step-dup, so duplicate lanes (about $37 each, measured 11-08) are possible.
2. Checks keyed on `remote_session_id` silently skip a Desktop lane: the review-record PASS check, the lane arm of the question guard, the load brake at a full disk.
3. `owner_waits_gap` never recognises a Desktop coordinator, so its handoff can lose what waits on the owner; the duplicate-coordinator check proceeds on empty tags.

## 4. Proposed fix (owner picks; nothing built)

**A. Restore a tag read.** Not buildable by us. Desktop's `ccd_session_mgmt` and `ccd_session` tools have no `tags` field or filter in any version seen (CLI 2.1.308 to 2.1.341, app 18.x to 19.9903.0). The cloud tool set has tags, but it shows in a Desktop session only by chance (3 of the sessions scanned; cause UNKNOWN). It would need the app to add them. A feature request, not a repo change.

**B. Change the rules to the roster and the fields Desktop rows already carry. Recommended.** It matches what is true today and removes the split between local and cloud (decision `session-tiers` already moved merge proof to leases, PR 4335).
1. Find a peer by: the standing-sessions roster printed at session start (role, title, id); then `list_sessions` rows by `cwd` (repo), `name` (linked sessions only) or `branch` (lane step), `startedBy` (the starter, linked sessions only), `prNumber`. Roles by lease.
2. Rewrite each text claim in section 3's last row and the "text only" rows to name that lookup, and strike every `set_session_tags` and `tags` promise for Desktop. Cloud-only claims get the marker "cloud only".
3. Lane-start rules on Desktop: add a hook on `mcp__ccd_session__start_session` (it has none) that reads the prompt's `Lane brief:` line for the topic and the step slug, in place of tags. Same checks (one topic, step-dup, effort, repo), different carrier.
4. Show the owner the fails-open rows (lane ready mark, lane-closes-after-records, report-guard review-record check, duplicate-coordinator check) in their own list, because they are today silent.

**The guard that would have caught the drift** (queue as `step:` or debt; not built here; plan and refuter verdict in section 6): a lint that, for each line naming a session tool or field (`set_session_tags`, `tags` filter, `tags` row field), requires a stamp `(measured <date>, cloud)` or `(measured <date>, desktop)`. It fails on a line with no stamp, and on a `cloud` stamp in text every session follows (briefs, templates, `session-tiers`) unless the line says "cloud only". A second part: a fixture-origin check, so a test that builds `tags` rows must name the captured real result it was copied from, or be marked invented. This stops the pattern in section 1, where one cloud measurement became a rule for every session. Cost: one lint pass over the rule texts per CI run, no process, no log.

## 5. Refuter on Option A (restore a tag read)

Verdict: Option A is dominated; offer it as a feature request to the app, not as a pick. (refuter, read-only; read at `origin/main` b14e039ee6 and this record at adfeb313f6.)
- On Desktop nothing works until the app adds tags to its tools. The repo can only build a store keyed by session id, which is a lease or the roster, which is Option B.
- Every tag guard already never fires or falls back to a lease or the roster (section 3).
- The one case that reopens A, for cloud only: a captured cloud result shows tags work and cloud rows lack `originCwd` or `startedBy`. Then A for cloud plus B for Desktop wins, at the cost of two lookup paths.
- Gaps in B, to measure before it is applied: one real cloud `list_sessions` row (do cloud rows carry `originCwd` and `startedBy`?), and whether `start_session` can set a session's name or title (B step 1 assumes a step can ride in the name).

## 6. Drift-check plan (Plan agent, then refuter: revise)

Owner asked for a plan at 17:2x CST Dec 11. Plan read at `origin/main` 24123cb397. Term: a check passes or fails a change (GLOSSARY.md:42), so this is a drift check, and a `(measured <date>, <surface>)` line is a measured cite.

Plan:
1. Home: a new reader STALE011 in `lint/stale_cites.py` (the stale-cites check), not a new file. It reads only added lines, so day one fails 0 lines. Trigger: a tag-prefix constant, the tag tool name, or `tags` in the same sentence as `list_sessions`, `get_session`, `start_session` or `create_session`. Fences and HTML comments never trigger. Backing: a measured cite with a surface word, or `(route <id>)` whose row exists (STALE005 already checks route rows). In text every session follows, an unbacked line fails and a `cloud` surface fails unless the sentence says "cloud only". Notes, debts and plans: report only.
2. Constants: build the tag prefixes from `REPO_TAG`, `STEP_TAG`, `BUILD_TAG` and the tool name already in `hooks/shared_names.py` (lines 31, 142-147); add `SURFACES = ("local","cloud")` beside `route_match.surface()` (`hooks/route_match.py` 59-62).
3. Fixture-origin check: new `lint/check_fixture_origin.py --base`: an added `tags` dict or `tags=` argument in a test file needs `# fixture-origin: <route id | captured path | invented>`. Fixtures that need it today: `role_record` and `stepdup_row` (`tests/guard/s13406-merge.py` 760, 838).
4. Tests: red then green through `bin/red-run`; red on the real line `brief-ids-in-roster.md:26`, a bare tag-tool line, a cloud cite in a skill; green on "cloud only", a `local` cite, a disable marker, a fence.
5. Whole-tree grep, for scale only: 93 lines in 26 files of text every session follows; 1 carries a dated cite (`brief-ids-in-roster.md:26`) and it has no surface; 0 say "cloud only".
6. Cost per CI run: STALE011 adds no process start (it runs in the existing stale-cites run); the fixture check adds 1 python start and 2 git starts, only when a test file changed; no file, log or timer.

Refuter's verdict: revise.
- Holds: the owner's idea, the need for a check, new-lines-only scope, and the premise that no captured tags result exists to cite.
- Fails as written: Act 1 must build from the existing tag constants, not new literals; the retire test of the debt (roster or field lookup, or a measured Desktop read) does not match what STALE011 passes (`cloud only` lines and `local` cites), so pointing the debt at the check is wrong.
- Order against Option B: "merge the check first" stalls B, because a tag line B keeps can only carry the 11-15 cloud shape plus "cloud only", and the plan fails `(unmeasured, cloud only)`. Either get owner question 4 answered first, or merge B with its "cloud only" markers first, then the check.
- Do not red-case the surface word `desktop` before owner question 1 is answered: `route_match.surface()` cannot tell the Desktop app from the terminal CLI, and a Desktop result stamped `local` would let one surface's measurement govern another, which is the drift being stopped. Accepting `desktop` is recommended.
- Defer the fixture-origin check until owner question 5 names where captures live; until then it can only mint `invented` markers. The owner asked for it, so this is a deferral, not a drop.
- Simpler cite form (departs from the owner's stamp, needs his word): in text every session follows, accept `cloud only` or `(route <id>)` and drop the dated cite, since no Desktop tag read exists to measure.
- Gaps: no green case for a tag named as a label, not read (the `.claude/CLAUDE.md` grant bullets say "tag `cs-build:coordinator`"); `TOPIC_TAG` (`cs-topic:`) is in neither the owner's list nor the plan (scope question); how STALE011 picks its file set in other repos, where `landed-dirs.txt` does not exist, is unknown (`actions/ste-lint/run.sh:8`); `hooks/start_check.py` 57-61 and `hooks/session_start.sh` 46-49 send tag-read text to every session and fall to a second slice.

Owner questions (none blocking the record):
1. Surface word: `local` (what the code emits) or add `desktop`? Recommended: accept `desktop` and `local`.
2. Cite form: `(measured <date>, <surface>: <check and result>)`, which keeps what decision `claims-carry-backing` requires? Recommended: yes.
3. Also accept `(route <id>)`, the surface read from its row? Recommended: yes.
4. Unmeasured cloud lines: delete them, or write `(unmeasured, cloud only)`? This decides the order against Option B.
5. Where does a captured real result live: a route row's `evidence` or a folder such as `tests/captured/`?
6. Does `cs-topic:` count as a tag the check covers?

## 7. Prior ruling found on the record branch (added 17:55 CST Dec 11)

Source: `origin/roadmap` at 7401fa7796 (ruled store and roadmap steps). Not found in sections 1 to 6, which read `origin/main`, transcripts and the page database only.

- **Ruling `own-tags-retired-leases-only`** (filed 2026-12-07 17:38 CST, status open): "Owner, typed in the Windows Sim Manager's chat at 14:39 CST Dec 7 (relayed, mail ff2a940139e9): session tags are retired, a cloud concept; only leases remain." The relayer gave it as a paraphrase, not a verbatim quote. Home: step `consultant-tag-retired-readers`.
- **Step `consultant-tag-retired-readers`** (status todo, not started, 2026-12-07 17:47 CST): covers only the consultant tag. Build: make the report guard read the consultant lease, then drop `CONSULTANT_TAG`. It adds the owner's chat words of 17:47 CST Dec 7 (hedged, not a pick): tagging is deprecated, and he is "pretty sure" the role is sometimes a lease and sometimes a name only.
- **Other tag steps still open on the roadmap**: `lane-start-tags-cs-step` (todo; the coordinator sets `cs-step` with `set_session_tags` at lane start; written 11-13, last touched 12-06), `name-lane-by-tag` (blocked, later). Both assume a tag tool. A step `session-tiers-lines-26-178-stale` (todo, 16:31 CST Dec 11, from owner remarks in lane lease-verify's chat) already holds the question whether two `session-tiers` lines are stale against the hats and one-lease rulings.
- **What it changes here.**
  - Option B (roster and row fields, roles by lease) agrees with this ruling. Option A (restore a tag read) goes against it.
  - The ruling is the owner's word, relayed as a paraphrase, and no step or decision retires the rest of the tag readers. So decision text and guards in section 3 still say "find by tag". The gap: the retirement was ruled for the consultant tag, was built nowhere, and never reached `session-tiers`, `brief-ids-in-roster`, the briefs or the guards.
  - The ruling says "only leases remain". Leases prove a role. They do not find a lane by repo or step, so the row fields (`originCwd`, `name`, `branch`, `startedBy`) or the roster still do that work. This is a reading of mine, unchecked with the owner.
  - The prior-work check in section 1 was by agents over PRs, branches, main and transcripts. It did not read the record branch's rulings or step files at their tip. The repo's own `bin/item-search --prior-work` is a different tool: probe at 17:5x CST Dec 11, `bin/item-search --prior-work "session tags retired leases"` read 11/11 sources and hit the roadmap step file `consultant-tag-retired-readers`, but not the ruling file `roadmap/rulings/own-tags-retired-leases-only.json`, whose words match. So it reads roadmap steps and not the rulings folder (cause unchecked). Owner, 17:5x CST Dec 11: the roadmap is the perpetual store, so a prior-work search that misses it is worrying; he asked that the coordinator address it on verification.

Owner, 17:52 CST Dec 11, typed in this lane's chat, on "confirm the Dec 7 ruling covers all tags, not only the consultant's": "approved". Read as: session tags are retired everywhere; roles by lease; lanes and peers by roster and row fields. The ruling's home is `own-tags-retired-leases-only` (open); filing the approval is triage's job. The rule rewrite (section 4, Option B) is not built: his approval names the scope of the ruling, not a build.

Homes filed by triage at 17:56 CST Dec 11 (read at `origin/roadmap`, commit 4769993fbc, and PR 4645 by REST):
- The ruling `own-tags-retired-leases-only` is widened with his "approved".
- Step `session-tags-retired-readers-rest` (todo): moves the rest of the tag readers, beyond the consultant, to leases. It holds the rewrite of section 4 Option B and this record as its source.
- Step `prior-work-search-reads-rulings` (todo, phase now) and draft PR 4645 ("Read the ruled store in the prior-work search"): make `bin/item-search --prior-work` read `roadmap/rulings/`, so the probe above then hits the ruling file. The search gap is the coordinator's.
- The rule rewrite and the drift check still wait on the owner's picks. Nothing is built.

## 8. Slice 1 of the text rewrite: built, reviewed FAIL, held (added 18:4x CST Dec 11)

Built on the owner's "go" (18:16 CST Dec 11) after the coordinator answered that no lane had started: draft PR 4650, branch `retire-tag-readers-text`, 11 files of decision, skill and template text, no code (builder, sonnet). A test-author re-pointed three tests that pinned the old text (head c91b1c064a; `test_scaffold.py`, `test_brief_from_step.py`: red on the parent, green after; cheap-lints 4 of 4). A reviewer read the diff (round 1 of 3): **FAIL**.

Reviewer findings, all against `origin/main` d3b9996c93:
- F1: striking the coordinator's self-tag `cs-build:coordinator` (`brief-coordinator.md:5`, `operating-model.md:18-19`) opens a hole: guard `trust-card-in-build` (`hooks/guard.py` 212-214, 2253-2257) lets an untagged session pass.
- F2: striking the lane tags (`brief.md:4`, `brief-coordinator.md:15`, `operating-model.md:20`) leaves a cloud lane start with no tags to judge (`hooks/guard_rule9.py` 316, 351; `hooks/guard_merge.py` 3881, 3984; `bin/lane-start:62` still sends tags).
- F3: `brief-consultant.md:4` and `operating-model.md:117-118` drop "the guard reads the tag `cs-build:consultant`", still true (`lint/report_guard.py:1907`, `hooks/shared_names.py:154`, `docs/decisions/auto-mode-owner-acts.md:118`).
- F4: `brief-batch-runner.md:4,14` and `operating-model.md:63-64` strike batch-runner and `cs-repo` tags, still enforced (`auto-mode-owner-acts.md:26-30`; `hooks/guard.py:198-204`, a cloud `--confirm` is refused with no `cs-repo` tag); fails closed.
- F5: the rewritten lookups rely on `name`, `branch` and `originCwd` on a row. A row carries `cwd`; `name` and `startedBy` exist only on linked sessions; whether `start_session` can set a name is unmeasured. The builder's text says `originCwd` on rows, which is wrong (corrected in section 2 above).
- F6 (nit): `operating-model.md` lines 13, 29, 105 keep tag claims; line 105 ("tags itself archive-ready") is read by `hooks/guard_merge.py:3738`.
- F7 (nit): `session-messages.md:115` and `routing-and-sessions.md:62` mark the whole lane lookup "(cloud only, unmeasured)"; the marker belongs only on the cloud-row claim.

Why held: the relayed "lane tags work" (18:31 CST, a paraphrase; withdrawn as unmeasured by lane coordinator-role) and the cloud guards above mean "retired everywhere" cannot hold for cloud without changing those guards. The pick is page item 1163 (replaces 1162): a, Desktop only (triage recommends); b, keep tags everywhere; c, retire everywhere and change the cloud guards. PR 4650 stays a draft. If a is picked, slice 1 is redone to strike Desktop-facing lines only and keep the cloud tag lines marked; F1 to F4 then fall away, F5 to F7 remain to fix. If b or c, the PR is closed or rebuilt. These findings become a debt or note only if the PR is dropped.

## Unknown, stated as unknown

- Whether cloud tags work today. The two cloud sessions that claimed it are unreadable ("Session not found"); the only cloud-side text is repo prose and one quoted error.
- Why the cloud tool set showed in 3 Desktop sessions only.
- Desktop's own `get_session` and `list_sessions` result shape for a missing tags key (key absent or `[]`); the guard table gives both outcomes.
- The Desktop tool names for archive, trust and send beyond `send_message`.
- App version in November.
- PR comments and diffs were mostly unread in the PR scan.

## Retire this gap

Pair with debt `session-tags-not-readable` (its retire test): a lint that proves every "find by tag" text names the roster or field lookup, or a measured Desktop tag read.
