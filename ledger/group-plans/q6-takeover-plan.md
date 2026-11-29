**Decision: the refusal never offers a self-serve takeover.** It names #N and the PR's session X, then gives three routes in which someone else acts: send the change to X if X is live, resume X by name, or ask whoever started you, or the owner, to move the PR. An override line is added to the refusal through `refuse()` (hooks/guard_core.py:2370). Neither the refusal nor the decision record mentions the refused session editing the `Session:` line.

**Premises**
- P1, "a push to a ready PR" (brief): fails as scope. The guard must also cover drafts, as plan I2 does. Otherwise the ready remedy `gh pr ready --undo` (hooks/guard_merge.py:563) becomes a takeover route.
- P2, a local session's id goes on a `Session:` line (owner 10:38, owner-decisions.md:350): holds.
- P3, the account switch gave every session a new id (owner-decisions.md:287): holds as relayed, unmeasured.
- P4, a hook can read its own session's id: holds on desktop and terminal (lease.md:28 in PR 3883, measured Nov 24). It is unknown in cloud. Cloud keys on the `cse_` env value (override.py:177, :779-783).
  - So plan premise 6, "don't use `CLAUDE_CODE_SESSION_ID`", fails.
- P5, the Nov 13 incident on #1166 and #2366: holds (plan, REST). Its shape is unknown (refuter G3).
- P6, the "speaks for me" ruling: unknown. Grep found it neither in owner-decisions.md nor in claude-settings main's .md and .py files.
- P7, a handoff or fork gets a new id: holds. Whether a compaction or `--resume` keeps the id is unknown.

**Per case.** A move appends a new `Session: <id>` line, and the last line wins.
- **Handoff or fork:** on its way out, the PR's session appends `Session: none` (a "give back", the lease word). Add this to the handoff prompt's PR list. If it skipped that, the successor asks its starter.
- **Lane died:** the refused session asks the lane's parent. The parent reads liveness and moves the PR. A lane started in a terminal has no parent, so the owner moves it.
- **Coordinator fixing a lane's PR:** if the lane is live, send it the change. If the lane ended and this coordinator is its parent, it moves the PR to itself and says so in its report. A consultant asks the parent or the owner.
- **Account switch:** every old id is dead at once. Each session gives back before the move. If it did not, each moved session costs one owner act, or the new coordinator moves its children's PRs in one pass.

**Liveness and who moves the PR.** The guard reads neither, because no read I found runs on all three platforms. The session that moves the PR judges.
- **Desktop app:** session-management `get_session` and `list_sessions` (status). Not run here. Whether they list terminal sessions is unknown.
- **Terminal:** no session tool is known. The transcript file's age (`projects/<project>/<id>.jsonl`, precompact_handoff_prompt.md:38) works on the same Mac only, and is unproven as a liveness signal.
- **Cloud:** get_session records (own_session.py:97 parent id, :115). A cloud session cannot read a local one.
- **Any platform:** a PR comment to X wakes X if it watches the PR. These are hints, not proof.
- **Recourse when any read fails:** the owner's typed override, or the owner editing the PR body on GitHub web. Neither depends on session state (`verification-recovery-independent-of-state`), like the plain branch delete in lease.md:11.

**What the guard checks.** It runs inside `ready_push_hit`'s row loop (guard_merge.py:599-610), before the ready verdict and above the no-CI skip (:592), for drafts and ready PRs alike.
1. Own id comes from `lease.holder_id(os.environ, payload id)` (PR 3883, lease.py:76-81). The PR-create line must use the same function. No id: pass, read nothing.
2. The PR's session is the last id in the body, as a claude.ai URL or a `Session: <id>` line. Widen `LANE_SESSION` and `footer_session` (merge.py:3276-3281); add no second pattern. `none` or no id: pass.
3. Same id: pass. Another id: refuse. A failed list read passes with one stderr line, as ready-pr-push does.
4. Because the last line wins, an old link stops passing after a move. A combined PR belongs to its last-named session, and member sessions are refused.

**Red tests** (test-practices P2 through `bin/red-run`, P3 assert on the verdict, P11 the allowed cases)
- Draft PR whose last line names A, local env B: refused. Red on main.
- Ready, green PR, pusher B: the session reason prints, not `READY_PUSH_REASON`.
- Cloud env `cse_B` against a `session_A` link: refused. `cse_A`: passes.
- Body has A then `Session: B`: A is refused, B passes. `Session: none`: passes.
- The reason constant names no body edit.
- Green controls: no own id (0 gh calls), an agent of A, an archive push, a merge-tool segment, a failed read, an override.

**Risks**
- If a resumed or compacted local session gets a new id, sessions are refused on their own PRs. Measure once on desktop and terminal before merge.
- Nothing stops a refused session from editing the line itself. Out of scope: no incident yet (`guard-guards-mistakes-only`). File it as a note.
- Order: PR 3883 must merge first. Group 21 item 1 edits the same no-CI skip (refuter G2). The cloud value of `CLAUDE_CODE_SESSION_ID` is unmeasured.

**Deviations:** two `git fetch` calls in /Users/shivinate/Developer/claude-settings wrote FETCH_HEAD and moved the origin/main ref. Nothing else was written, and no session was messaged.

Files:
- /Users/shivinate/Developer/claude-settings/hooks/guard_merge.py
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/hooks/lease.py (PR 3883)
- /Users/shivinate/Developer/claude-settings/hooks/override.py
- /Users/shivinate/Developer/claude-settings/hooks/own_session.py