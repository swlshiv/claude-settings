**Group 21 plan (repos get claude-settings automatically): ready.** Four lanes change only claude-settings and can run in parallel. One lane waits on role-plan lane 3a. Item 4 should be dropped.

**Premises** (source → status)
- All of ~/.claude reaches every repo on this Mac (Opus audit, facts:912) → holds on this Mac. Cloud is unknown.
- The hooks ignore the CI-off flag (audit) → holds. `hooks/ci_wake.py:625` checks only `no_workflows`. `hooks/stall_watch.py:1060-1121` reads only the transcript.
- About 40 Stop blocks per merged PR (gripe) → holds as a chain. In a repo with dispatch-only workflows, the wake ends "CI unknown … no run yet" (`ci_wake.py:441`), and an unknown verdict keeps the wait open (`stall_watch.py:1118-1119`).
- `readyChecks` is missing in home, degen, banchi and mailaudit (sweep) → holds (their stamps on origin/main).
- "cheap-lints and lane lint" print unknown (queue) → **partly fails**. cheap-lints does (`bin/cheap-lints:60-62`). Lane lint never reads readyChecks. The other reader is `--fast-checks` (`merge/merge.py:5620-5622`, exits 1). The draft step already prints a plain line and goes on (`merge.py:5290`, `:5662-5664`).
- A default ready list is workable (queue) → **fails**. Child repos call the shared checks as remote `uses:` steps, and the ready run skips those (`docs/decisions/draft-until-reviewed.md:11`).
- The mailaudit page check is silent (audit) → holds. `stale_pages.py:550-553` returns "" with no stamp, and mailaudit's extras name a page.
- `merge --ready` should check the PR body for the template's two lines (queue) → **fails**. Both lines are optional; the template says to delete each unused line (`skills/project-ops/templates/pull_request_template.md`). The checks' remedies already name the form (`lint/check_silent_undo.py:46`, `lint/check_debt_retire.py:13`).
- `scaffold.py` writing `## Standing sessions` gives a working roster (queue) → **fails for local sessions**. The reader matches only `session_[0-9]…` ids (`hooks/own_session.py:211`). Degen's page writer is `local_…` (gripe "Spawned sessions do not know who the page writer is").
- "Defaults live in claude-settings" (queue, "owner question 19:22") → **unknown**. The owner-decisions file holds no ruling on it, and it has no decision record.
- ci-hygiene says to pin to a full SHA (queue, :285) → holds, at `skills/ci-hygiene/SKILL.md:284`.

**1. Per item**
- **Item 1, CI-off flag: defect, still real.** Fix: in `watch_pr` (`ci_wake.py:614-636`), read origin/<base>'s stamp through merge `base_config` (`merge.py:2888`). It is already loaded via `merge_module` (`ci_wake.py:658`). Wrap stdout as `merge.py:4163` does. Add the base ref to `pr_fields` (`:557-562`). Under requiredChecks "none", return `CI none on <sha7>: merge.requiredChecks "none"` and list no runs. The Stop check already closes on a "CI none" line (`stall_watch.py:902`, case CI101 at `hooks/test_stall_watch_stop.py:3198`), so `stall_watch.py` needs no change.
  - Files: `hooks/ci_wake.py`, `hooks/test_ci_wake.py`, plus one line each in `docs/decisions/ci-wait-reads-run-status.md` and `private-repos-no-ci.md`.
  - Red test: a fake gh shows an active workflow and the origin/main stamp says "none". Expect exit 2, that line, and zero `run list` calls. On 6ada05f809 it lists runs and ends unknown. Controls: a list stamp still watches; an unreadable stamp still watches (it is unknown, not CI-off).
- **Item 2, no-readyChecks line: defect, plus a stale test, plus owner question Q1.** Fix: cheap-lints and `--fast-checks` print `merge.READY_NO_CHECKS_LINE`, the one home of that line (`merge.py:5290`). Do not add a default list.
  - Files: `bin/cheap-lints`, `merge/merge.py` (around :5620), `lint/test_cheap_lints.py`, `merge/test_merge.py` (case name unknown; grep "unknown pre-ready").
  - Stale test to re-point: `lint/test_cheap_lints.py:162` and its docstring at :6.
  - Red test: assert the printed line equals the constant, and the exit code Q1 picks.
- **Item 3, page freshness: stale record and tests, needs a grant (Q2).** Fix: `session_line` returns `waiting page <url>: freshness unknown, no page-built stamp`, with a remedy that names the republish (`stale_pages.py:550-553`).
  - Re-point tests `skills/waiting-page/test_stale_pages.py:3812`, `:3837`, `:3852`.
  - Rewrite `docs/decisions/page-stale-publish.md:18` and `:35`. Both rule "prints nothing" today.
  - Red test: the re-pointed :3812 expects the unknown line.
- **Item 4, PR body check: drop** (premise fails, see section 4).
- **Item 5, roster: defect, but it overlaps the role plan.** Fix: `skills/project-ops/templates/record-branch/CLAUDE.md.tmpl` gets the `## Standing sessions` section from `templates/roster.md`, and `_ROSTER_ID` also accepts `local_<uuid>`.
  - Red test: a `local_…` bullet yields a row in `roster_rows`.
  - Back-filling existing repos needs a triage push per repo (owner grant).
- **Also: `ci-hygiene/SKILL.md:284` → `@stable`: stale record.** Docs only, so it merges on green. It needs Q3's home first, because no decision I found rules `@stable` pins.

**2. Lanes** (no guessed lane cap)
- In parallel now; the files do not overlap:
  - A `ci-off-wake` (item 1). It changes a check's verdict, so a reviewer reads the diff.
  - B `no-ready-checks-line` (item 2, after Q1).
  - C `page-no-stamp-line` (item 3, after Q2).
  - D `ci-hygiene-stable-pin` (after Q3).
- Later: E `roster-local-ids`, after role-plan lane 3a (`claude-settings-role-definitions-plan.md:9`, which touches the roster and page writer).
- Other-repo lanes, each needing an owner grant for that repo (rule parallelism-keep-going):
  - Home triage renames `## Standing threads (roster)` (home roadmap CLAUDE.md:17).
  - Delete the copies `home tools/duo-fold.sh`, `degen scripts/duo-fold.sh`, `degen tests/scripts/test_notes_union_merge.py` and `banchi scripts/ste/ste_lint.py`, and call the shared ones.
  - Bump the frozen pins in home, degen, mailaudit and ios-adblock (rule action-pins-follow-sessions).
  - ios-adblock extras:12 says `"visibility": "public"`. GitHub visibility is unknown: I made no gh call.
- Test practices used:
  - P2: each red run goes through `bin/red-run` on 6ada05f809, with a green control.
  - P1: assert the line the session reads, not a proxy.
  - P4: each failure names one cause.
- Merge practices used: M3 (merge on a green run or a lane-lint PASS on a clean head) and M6 (a small fix to a finding gets a fix check).

**3. Owner questions** (each lane can be built meanwhile up to its question)
- **Q1. What should cheap-lints and `--fast-checks` exit with when no readyChecks are set?**
  - (a) The draft step's line, exit 0, matching `merge --ready`. **Recommended.**
  - (b) The same line, keep exit 2.
  - (c) A default list (its premise fails).
  - Departs from: `bin/cheap-lints:15`, "no list is no proof, never a pass".
- **Q2. May page-stale-publish:18 change from "prints nothing" to an unknown line?** Recommended: yes. Cost: one line per session start in home, degen, banchi and mailaudit until a republish writes the stamp.
- **Q3. Confirm the 19:22 principle (defaults in claude-settings, repo files only override) and give it a decision record?** Suggested slug: `repo-files-override-defaults`. Recommended: yes. Lane D and the copy deletions cite it.
- **Q4. How should the main-ref git hook reach each clone?**
  - (a) Session start prints one line from the read-only `githooks/main-ref/install.sh --check` (:3). **Recommended.**
  - (b) Session start installs the hook itself.
  - (c) One `core.hooksPath` pointing at claude-settings.
  - Risks of b and c: a write into another repo's `.git`, and banchi's own hooks folder.
- **Q5. Which of the other 10 repos should adopt claude-settings?** Recommended: none now.

**4. Drop or close**
- Item 4: the lines are optional and the refusals already name the form. Whether GitHub honours an org-wide template is unknown.
- The folded case "CI wake fires with no news (still running)" is the deadline path (`ci_wake.py:441`), not the CI-off read. It belongs in group 4 (CI truth).
- The Home case under ready-mcp-mark-guard: its cause is unknown. Under "none" a draft run is not needed (`merge.py:4158-4164`), so it is not this flag. It stays with its own gripe.

**5. Risks**
- **Lane A:**
  - A `-R` or URL that names another repo must not read the cwd's stamp.
  - It reads the local `origin/<base>` without a fetch, so a repo that just turned CI back on reads as off until the next fetch. This links to the gripe "Nothing reminds a private repo's stamp to change when CI returns".
  - Only an exact "none" means CI off. Unmerged branch `confirm-needs-proof` (0722f73403) adds a "first-proof" value, which means CI is on.
- **Lane B:** both B and `confirm-needs-proof` edit `merge.py`, so a textual conflict is possible.
- **Lane E:** it edits the same roster files as role-plan lane 3a.

Files: /Users/shivinate/Developer/claude-settings/hooks/ci_wake.py, /Users/shivinate/Developer/claude-settings/hooks/stall_watch.py, /Users/shivinate/Developer/claude-settings/bin/cheap-lints, /Users/shivinate/Developer/claude-settings/merge/merge.py, /Users/shivinate/Developer/claude-settings/skills/waiting-page/stale_pages.py, /Users/shivinate/Developer/claude-settings/hooks/own_session.py, /Users/shivinate/Developer/claude-settings/skills/ci-hygiene/SKILL.md