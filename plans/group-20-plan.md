**Group 20 (one session per PR): plan ready. The push-time guard can't fire on today's local sessions until the owner picks a local session key (Q1).** Work since Nov 23 is local: 0 of 230 commits on main carry the cloud session trailer. Local PR bodies carry no session link. So the guard as approved would almost never fire, the same flaw the refuter found in PR 3231.

**Premises** (source kind, verdict)
1. Drop PR 3231 (owner ruling, 18:50): holds. REST read shows #3231 open, draft, still on branch `lane/one-owner-per-pr`.
2. Reuse the PR read that `ready-pr-push` does (queue): holds in part. The read is `_ready_push_pulls` (hooks/guard_merge.py:616), and its rows carry `body` (merge/merge.py:1497, 1502). But it is skipped in CI-off repos (guard_merge.py:592), so the read must move above that skip.
3. Key on the PR body's session link, `LANE_SESSION` (queue, refuter): holds for cloud sessions only.
   - The pattern is at merge.py:3276. The cloud session id comes from `remote_session_id` (hooks/override.py:177, 779-783), which needs `CLAUDE_CODE_REMOTE_SESSION_ID`. That variable is unset in local sessions.
   - Decision `pr-create-session-link` says "A local `gh pr create` has no id to check".
   - Measured: 0 of 230 non-merge commits since Nov 23 carry the cloud trailer.
   - **Fails for local sessions.**
4. Lane lint's main-merge push and the merge tool's heal commits need exemptions (queue): **fails, no exemption code is needed.** Both push from inside the merge tool (merge.py:2546, 1047-1095). Those pushes run as subprocesses no hook sees (guard_merge.py:576-577), and merge-tool command segments are skipped (:586). A green test pins this.
5. Red test on the Nov 13 case, PRs 1166 and 2366 (queue): holds. REST reads show each body has one cloud link: `session_013NEJL19P...` and `session_013NEJKzvB...`.
6. Hooks can read the pushing session's id (queue, unverified): holds, in a different form. Every call's payload carries `session_id` (guard.py:7504, 8948). An agent's payload carries its parent session's id (guard.py:1485), so agents pass. `CLAUDE_CODE_SESSION_ID` is set in a local shell, but whose id it holds is unknown, so don't use it.
7. The commit trailer stopped after Nov 22, cause unknown (refuter): measured. The last trailer is on fde863fb0e. The inferred cause is the move to local sessions, whose attribution adds only Co-Authored-By.
8. A second session can still push to a draft PR (refuter): holds. `ready-pr-push` acts only on ready PRs (guard_merge.py:602).
9. Step `one-owner-per-pr` is blocked (record branch): holds. Its slug uses "owner" for a session, and GLOSSARY.md:52 says "owner" means the person. New name: rule and step `one-session-per-pr`.

**1. Items**
- **I1. Close PR 3231 and re-point its records.** Class: stale record to re-point. Still open on main (REST).
  - Fix: close #3231 as wontfix. Push its branch to `archive/lane/one-owner-per-pr`.
  - On the record branch: replace step `one-owner-per-pr` with `one-session-per-pr`, and rewrite the interim ruling `own-788-b-interim-review-later` (option b, "count only the PR's own commits") in place to cite the 18:50 ruling.
  - No test; it is a records change.
- **I2. Push-time guard `one-session-per-pr`.** Class: defect (the draft gap in premise 8). Still real: yes, guard_merge.py:602.
  - Fix: add `session_push_hit` beside `ready_push_hit` (guard_merge.py:579). Do one open-PR list read per folder per push, shared by both rules and placed above the CI-off skip.
  - Refuse when the branch's PR body names another session's link and not this session's. Reuse `own_session_link` (merge.py:8008), the one home for that test.
  - These pass: a body with no link, an archive push, a merge-tool call, an agent of the same session, and an owner override. A failed read passes with one stderr line, as `ready-pr-push` does under owner ruling `handed-in-push-fourth-way`.
  - Files: hooks/guard_merge.py, hooks/guard.py (rule text near :284, call near :6372), hooks/test_guard.py (catalogue line like :156), a new tests/guard/s<N>-one-session-per-pr.py built on the fixture of tests/guard/s43740-ready-pr-push.py, and docs/decisions/one-session-per-pr.md. The decision record names the mistake, the harm, the Nov 13 incident and the cost. How section numbers `<N>` are chosen: unknown.
  - Red test: a draft PR on feat-stale whose body carries #1166's link; env `cse_OTHER`; `git push origin feat-stale`. Expect a deny on main's code. This is test-practices P2, run through `bin/red-run`, and P3: the assert must fail on the verdict, not crash.
  - Green controls cover each allowed case (P11).
  - Cost pin: a draft push still makes 1 gh call and a ready push 2, from the call log. CI-off repos gain one list read per push, which the decision record must state.
- **I3. Local session key.** Class: owner question (Q1). Without it, I2 covers cloud sessions only.
- **I4. Trailer stopped.** Class: no defect. Record it as a note, `docs/notes/session-trailer-cloud-only.md`.

**2. Lanes**
- **Lane A (records):** I1 and I4. Can start now, in parallel with B. Record-branch writes need the triage lock (owner, 19:43).
- **Lane B (guard):** I2, plus I3 per Q1. Starts once Q1 is answered.
  - Order: test-author (red first) → builder → one fresh reviewer, because the lane changes a guard's verdict.
  - Merge on its own green run (merge-practices M3). The note is its own file (M7).
  - No designer: there is no screen.

**3. Owner questions** (none blocks Lane A)
- **Q1. Which session key do local sessions use?**
  - (a) **Recommended.** At PR creation, a local session writes a `Session:` line with its payload id. The rule `pr-create-session-link` widens to local `gh pr create` and the MCP create tool. One home, `override.session_key()`, returns the cloud `session_<x>` id or the local id.
    Departs from: decision `pr-create-session-link`, "Scope: the MCP create tool only".
  - (b) Key on who owns the branch's worktree, from the `.git/session-homes` records (guard.py:7446). The PR body doesn't change, but pushes from another clone, or after the worktree is gone, are missed.
  - (c) Cloud only for now. It fires on almost no push today.
- **Q2. What does the refusal tell a session that must legitimately take a PR over** (a handoff fork gets a new session id; a lane's session died)?
  - (a) **Recommended.** Send the change to the owning session. The owner or the coordinator hands the PR over by replacing its `Session:` line; an override also lifts it.
  - (b) The refused session replaces the line itself and says so in its report. Claude would follow that remedy by habit, so the guard would stop nothing.

**4. Drop or close**
- #3231: close as wontfix (owner, 18:50).
- Step `one-owner-per-pr`: replaced by `one-session-per-pr`.
- Interim ruling `own-788-b-interim-review-later`: superseded; rewrite in place.
- Four record-branch steps only mention the old slug in text: `combined-pr-recipe`, `file-clash-helper-gap`, `hand-made-worktree-vs-red-run`, `release-check-vs-batch-head`. None is `blockedBy` it, so no step state changes. Their text can be re-pointed.

**5. Risks**
- **Resumed or compacted sessions.** Whether a local session keeps its id after a resume or compaction is unknown. If it doesn't, the guard refuses its own PR: a false alarm.
- **Combined PRs.** `own_session_link` accepts any link in the body, so a member session listed in a combined PR's body may push to the combined branch. The other choice is `footer_session`, the last link only (merge.py:3278). This is surfaced, not chosen.
- **Push latency in CI-off repos.** Each push gains one GitHub read, up to a 10 s budget (guard_merge.py:556).
- **Merge clashes.** 11 open PRs touch merge/merge.py (facts file). Q1 (a) edits merge.py; the open PRs touching guard_merge.py were not counted.
- **Thin incident base.** The only incident is from Nov 13, and its actor role is gone (rule `building-guard-needs-incident`). The owner approved the guard anyway at 18:50.

**Deviation:** I wrote one read-only copy of main's guard.py, from `git show`, to `/private/tmp/claude-501/-Users-shivinate--claude-spares-spare-xrxXSi/a40b0243-42df-42c2-9e02-d139a24d9bf9/scratchpad/guard.py` to read it. Nothing else was written. The advisor was rate-limited, so the plan had no second read.

Files:
- /Users/shivinate/Developer/claude-settings/hooks/guard_merge.py
- /Users/shivinate/Developer/claude-settings/hooks/guard.py
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/hooks/override.py
- /Users/shivinate/Developer/claude-settings/tests/guard/s43740-ready-pr-push.py