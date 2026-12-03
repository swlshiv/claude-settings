# Audit of the 54 Mac gripes against the Windows sheets and main (returned 21:29 CST, word for word)

**Point:** I read all 54 gripes (file lines 7–60). 7 are NEW, 3 more are NEW in part, 4 have no home on main, and the rest FIT existing items. None is DONE outright; piped fetch, dirty worktrees and escape-sequence logs have no fix on main.

Notes:
- "open", "done" and "gripes" below mean the three ledger files.
- The open-work file is live. Its line numbers moved by 1 to 3 between my reads, so use the phrase if a number is off.
- I read main at origin/main 7184ea6b5c.

**1. GROUPS**
- **Piped fetch refused by pipe-hides-git-failure** (file lines 10, 12, 14, 15, 16, 18, 19, 24; also 35 and 31 in part). FITS: decision `pipe-hides-git-failure`, merged as PR 4056 (done:613), and debt `pipe-later-read-refused`. valid? unclear: `git fetch` is not in `GIT_WRITE_VERBS` (guard_stream.py:819 on main), so a bare piped fetch passes. The refusals probably came from a piped checkout or commit, or from an older Mac install.
- **Whole call refused, and the refusal does not say nothing ran** (14, 15, 22). FITS: open:796/799 "Refusal costs on one-line changes" and open:679 K28 "refusal says nothing ran". valid? yes: sheet already asks for it.
- **silent-write remedy `| tail -1` clashes with pipe-hides-git-failure** (31, 51). FITS in part: open:796/799 ("allow -q when exit kept"). The opposite-remedy clash is not named there. valid? yes: guard_write.py:420 gives the `| tail -1` remedy that the pipe rule then refuses when a command follows.
- **Role-model refusals on sonnet spawns** (13, 17, 21, 29). FITS: open:487 N10, open:521 E8, open:741 model-override line cries wolf, open:830 OFCI row 9 (reviewer case not covered), and done:397 (refusal is by design). valid? partly: since Nov 8–9 the reviewer refusal text on main already names the Fix check marker (guard.py ROLE_REVIEWER_FIX_CHECK_REMEDY). Mac text may be stale.
- **`gh run watch` or a lane's own CI wait refused** (8, 11, 49). FITS: open:19 and done:615 (PR 4067 R-ciw part 2). It was built narrower than planned: only set_monitor with Auto-fix on counts as watched, and `bind_pr` alone still asks for a timer. valid? yes: that is the exact gap in 11 and 49. `gh run watch` refusal itself is ruled (decision `agents-wait-with-monitor`, ci-wait-reads-run-status).
- **Waiter refuses Monitor until-loop, sleep-then-cat, or a short pause** (27, 33). FITS: open:800 (short bounded pause, "looks like a regression") and open:754 (worktree agents refused Monitor and sleep). valid? yes: the decision says Monitor is allowed, yet the loop is refused.
- **Sim-test lock held long, no holder named** (20, 39). FITS in part: open:532 N22 (richer sim-lease status) and open:7 (CPU queue). Main's bin/sim-test:18 names the holder's pid only, not its session. valid? yes.
- **Sim lock hold past 900 s, no warning or reclaim** (40). NEW. I searched "hold max", "900 s", "reclaim", "holder". The 900 s cap is only the `--for` hold (bin/sim-test:37,120), not a test run. valid? unclear: that is the existing design.
- **other-checkout / worktree-home refuses a lane's own sibling or agent worktree** (30, 34 part 2, 35, 41, 43; 18 in part). FITS: open:668 G10 B (parked "hold until a measured case"; these are now measured), open:679 K28, done:537 (dropped as duplicate). Also main note `resume-needs-live-worktree`, debt `other-checkout-cwd-outside`, decision `readonly-agent-moves-no-checkout`. valid? yes: about six cases in one hour. Gripe 41 is a builder resume, where the note covers read-only agents only.
- **process-args and verdict-pipe refuse read-only pgrep, ps or `verdict … | tail`** (26, 32; 18 in part). FITS: decisions `process-args-guard` and `verdict-pipe-refused`. valid? no: the decision lines 8 and 13 refuse `pgrep -l -f` but allow `pgrep -f <pat>` (pids only), so `| wc -l` works. The missing compile-count tool in 32 FITS open:7/24 (CPU queue, compile queue home).
- **Spawn-searches-existing-builds wants a `Prior work:` line** (13 in part, 25). FITS: decision `spawn-searches-existing-builds`. It covers builder and test-author by design, and `Prior work: <branch>` passes. valid? no.
- **claude-md-cites "aligned" red until a `Rules checked:` body line plus a push** (57; 55 in part). FITS: decision `child-cites-not-copies:35-43` (by design, owner-asked 2026-11-15) and open:659 (PR body lines probe). valid? unclear.
- **Child CLAUDE.md restates records** (44, 45). FITS: decision `child-cites-not-copies` (ruling fb-1041-2), skill compliance-check `restates` probe (probes.md:193). The paraphrase gap is listed at decision line 55. valid? unclear: the probe only flags copies of 12 words or more, so Degen's paraphrase may pass.
- **Start-session / open-file allow cards** (56, 58). FITS: open:73 "Session-start card is back" and open:499. Both say the settings.json:283 matcher is a suspect. The decision `browser-prompts-are-the-apps` was not found on main, so unknown. valid? yes.

**2. Single gripes**
- 7 Retire-run takes only a green Actions run URL: NEW (searched "Retire-run", "check_debt_retire", "native-check", "commit status"). valid? yes: check_debt_retire.py:46,165 take run URLs only.
- 9 page writer gone, no fallback: NEW in part. gripes:195 records a send to a dead writer ("Session not found"), but not the SessionStart check. valid? yes.
- 23 Stop pick guard wants a page-writer send for a lane-to-parent question: FITS main debt `lane-no-own-record-owner-facing` (docs/debts/notes.md:1298). valid? yes.
- 28 Red-run trailer form up front: FITS in part: main agents/test-author.md:19-33 states it. valid? no.
- 34 part 1, a second ruling section refused by `rulings-declare-kind`: NEW (searched "rulings-declare-kind", "brief template"). valid? unclear.
- 36 waiting-page rebuild loaded a stale copy: NEW (searched "republish.md", "Rebuild a page", "--rebuild"). valid? yes: republish.md:44 says "no fetch".
- 37 roadmap-one-writer refuses a triage push: FITS open:773 (the Nov 29 report) and open:248. Also main debt `local-triage-tier-proof`. valid? yes.
- 38 export_page.py `--out` writes into the main checkout: NEW (searched "--out", "stray"). valid? unclear.
- 42 ci_wake log read, superseded head, merge on a pending run: the escape-sequences part FITS open:763 (main lacks `--allow-escape-sequences`). The other two are NEW; related debt `ci-wait-checkin-wrong-pr`. valid? yes.
- 46 owner-named haiku refused by spawn-judge: FITS main ruling `owner-haiku-word-no-floor` (docs/concepts/agents.md:42,65, step `owner-model-word-no-floor-guard`). No sheet line holds it, and I did not check whether the step is built. valid? yes: the guard quotes "No override lifts this refusal".
- 47 shared Playwright home: FITS open:809 "One shared Playwright package for every repo". Dropping the borrowed NODE_PATH from handoffs is extra. valid? yes.
- 48 `mail take` then `mail read` finds nothing: NEW (searched "mail take", "mail read", "no open message"). valid? yes: bin/mail:59.
- 50 records PR conflicts an open reviewed PR: FITS main decision `session-tiers:88` ("no coded guard" for lanes on one file). Pre-ready `clash_verdict` exists. valid? yes.
- 52 agent scratch left in worktrees: NEW (searched "agent-tree-scratch", "pr-body", "tmp/cut"). Related open:27 (Q27 dirty worktrees, PR 4057) covers the sweep, not the write guard. valid? yes.
- 53 standing-merge-grant line 7 stale: FITS open:34 (`allow-entry-lane-own-merge-hold`, same sentence in the allow entry). Main `standing-merge-grant.md:7` still says "hold until a setup PR". valid? yes.
- 54 org-move leftovers: FITS done:285 and open:701 (K49). valid? unclear: not read live.
- 59 written launcher spawns Chrome headed, keychain prompt: NEW as a gap. PR 3799 (done:136, decision `render-browser-no-keychain`) fixed the earlier launcher case only. valid? yes.
- 60 78 local allow rules: FITS open:400/418 (the owner's relay, sheet only).

**3. Five NEW with the highest recorded cost**
1. Line 7, Retire-run takes no commit status: a lane held about 5 h, plus an owner question.
2. Line 52, agent scratch in worktrees: PR 4057 sweep held, 6 deletes need an owner override.
3. Line 59, headed Chrome launcher: a keychain prompt on the owner's screen and 4 headed runs.
4. Line 36, stale waiting-page rebuild: 20 closed items showed open and 137 were missing, so the owner could answer twice.
5. Line 34 part 1, record-writer brief clashing with `rulings-declare-kind`: about 12 min and one agent round (part 2 of that gripe is in the other-checkout group).

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\handoff\mac-gripes-dec2.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-open-work.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-gripes-owner-decisions.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-done-work.md
