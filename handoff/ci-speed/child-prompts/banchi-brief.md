Prior work: #1249 (merged) | #1286 (merged) | #1302 (merged) | claude-settings pull requests 5748, 5752 and 5834 (merged)
GOAL
This repo's CI follows the current ci-hygiene skill, so it is fast, cheap and trusted, and drops no test that can catch a break. The repo also passes a strict compliance check, apart from the lines that this brief leaves out.

THE OWNER'S WORDS
15:23 CST Dec 24, 2026: "once the skill is fixed/finished btw you may actually start implementing those fixes in the aforementoined child repos (maybe a cloud session for each of them will be better suited)".

THE RULES THAT DECIDE
- CI is on here and `all-jobs-passed` is the check that decides. Pull request 1249 put the checks on the merge queue, 1286 split them into draft, ready and queue runs, and 1302 replaced the time caps by a hang stop: read all three first, and keep what they decided. A change of the queue itself needs a session on the owner's computer.
- What to copy: a child repo takes claude-settings' split of draft, ready and merge queue runs (decision child-ci-split).
- Names of repos, paths and people may appear anywhere. Only secrets stay out: tokens, keys, passwords, certificates.

DO
0. Keep `~/.claude/bin/mail wait` running in the background.
1. Run skill ci-hygiene on this repo: the whole audit list, and pick_check.py (step 22). Read `platforms.md` in that skill. Read this repo's own CLAUDE.md, .claude/rules and decision records first: an owner ruling there wins over the skill.
2. Check each finding below on main before you touch it. They were read on Dec 24, 2026, from a clone that may be behind.
3. Fix what is real, smallest first. Put the high-value fixes in one draft pull request, or in several if they do not belong together. A gap that you leave becomes a debt or a note here.
4. A gap in the skill itself, or in a shared check, goes to your parent session by mail (see REPORT). Change nothing in claude-settings from here.

FOUND HERE BY THE REVIEW
- What the strict check of claude-settings main (ee3a592c02) reads on this repo's main, 01:19 CST Dec 25, 2026. Run it again first: `python3 ~/.claude/lint/compliance_probes.py strict .`
  - `lag`: `.claude/layout-extras.json` names no `kind`; this repo's is "web".
  - `hookpaths`: ten hook commands run a script by a relative path (worktree-guard.sh, decision-context.py, guard-opsec.sh, silent-write-guard.py, guard-shell.py, typecheck-hook.py, session-teardown.sh). A session that stands in a subfolder then runs none of them. Anchor each with "$CLAUDE_PROJECT_DIR". In compassdc/q_max a worktree hook once got that name unexpanded (its pull requests 23 and 24), so prove one hook from a worktree.
  - `ci: draft-skip`: the job `checks` runs `Unit tests` on a draft. Four more jobs (ci-static, revert-guard, records, zizmor) read as unknown.
  - `ci: queue-ready`: in four jobs (zizmor, already-passed, design-check, design-check-passed) a step may not run in a merge queue run. A step that is skipped there lets a queued merge pass unproven.
  - `ci: shared-checks`: no step calls `swlshiv/claude-settings/actions/zizmor@stable`. If your own zizmor job does more than the shared one, say what, and mail it.
  An `unknown` line that no honest edit can clear is a fault of the shared check: mail it, and change nothing here for it.
- The picker is slow: `scripts/tests-for.py` reads the whole repository again for each path, about 24 s of CPU per ask (3 changes: 215 s side by side, measured at load 7.6). The test-pick check over 20 changes did not end in 28 minutes for that reason. Make the picker keep its reads, or take several paths in one call, unless the shared picker (claude-settings plan shared-test-picker) has replaced it by then.
- The design-check job runs in a container, and whether that saves time was never measured. Decision ci-container-earns-its-pull asks for 10 or more runs of each way, back to back. Measure it, or say why not.
- A pull request event that GitHub dropped cost 1,309 s and 4,141 s of waiting. Your own alarm workflow covers that. The shared `ci-alarm` action now has the same as `dropped-start`: use the shared one if it fits.
- mac.yml runs on macos-latest, which changes with no commit of ours.

ALREADY GOOD HERE, keep it
- The container pinned by digest, with the test that it matches the lockfile.
- The trace kept on a red browser run.
- The secret scan that looks for values, not names.
- The path list that is checked against what the suite loads.

NOT IN SCOPE
App features, and any change of an owner ruling. Those need the owner's yes: send the question to your parent session.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
In your chat, short and plain: what changed, what it saves or protects, what is left, and what only the owner can do. When you are done, send the same to your parent session, the CI speed lane of claude-settings, by `mail send` (get_session gives you the parent's id; the address is `cloud/<that id>`). A gap in the skill or in a shared check goes there too.
