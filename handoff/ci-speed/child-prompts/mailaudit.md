You are a lane in swlshiv/mailaudit. Step: ci-hygiene-fixes. Topic: ci-hygiene.

First call the EnterWorktree tool with name ci-hygiene-fixes. Then run `git switch -c lane/ci-hygiene-fixes` and `git branch --show-current`. Then run `~/.claude/bin/lease take step-ci-hygiene-fixes --topic=ci-hygiene`. If it prints anything but `taken` or `own`, stop and tell me. I approve you working on and pushing to that branch. Keep `~/.claude/bin/mail wait` running in the background.

GOAL
This repo's CI follows the current ci-hygiene skill, so it is fast, cheap and trusted, and drops no test that can catch a break.

MY WORDS
15:23 CST Dec 24, 2026: "once the skill is fixed/finished btw you may actually start implementing those fixes in the aforementoined child repos (maybe a cloud session for each of them will be better suited)".

THE RULES THAT DECIDE
- CI is on here and `all-jobs-passed` is the check that decides. Read whether main has a merge queue before you change a trigger. Turning a queue on needs a session on my computer.
- What to copy: a child repo takes claude-settings' split of draft, ready and merge queue runs (decision child-ci-split).
- Names of repos, paths and people may appear anywhere. Only secrets stay out: tokens, keys, passwords, certificates.

DO
1. Run skill ci-hygiene on this repo: the whole audit list, and pick_check.py (step 22). Read `platforms.md` in that skill, and `ci.md` in skill ios-apps. Read this repo's own CLAUDE.md, .claude/rules and decision records first: a ruling of mine there wins over the skill.
2. Check each finding below on main before you touch it. They were read on Dec 24, 2026, from a clone that may be behind.
3. Fix what is real, smallest first. Put the high-value fixes in one draft pull request, or in several if they do not belong together. A gap that you leave becomes a debt or a note here.
4. A gap in the skill itself goes to claude-settings triage: `mail send --to repo/swlshiv-claude-settings`.

FOUND HERE BY THE REVIEW
- Run `python3 ~/.claude/lint/compliance_probes.py lag .` first: it prints each piece of setup that this repo still lacks, with its fix.
- The test-pick check names 54 files with no test over the newest 20 changes. 35 are Swift files under `native/` for which `scripts/tests-for.mjs` names no Swift test: teach it that link. 11 are mockups that lie outside the mockups folder.
- Seven of eight workflows set `timeout-minutes`, and none has the hang-shell line (skill step 5).
- The header of scripts/screen-check.sh tells a session to start screen-check.yml on the pull request's branch. A red run there blocks the merge (snippets.md, section 5b). Correct the header.
- Two of four split UI test runs hung for 47 to 60 minutes and left no log (debt duo-ui-job-hang-unexplained; runs 51441945764 and 51453567919). With the hang-shell line in place, see whether it stops such a run.
- The diff base in checks.yml is the pull request's `base.sha`, which goes stale when main moves. Use HEAD^1.
- The web screen job downloads Chromium on a Mac each time. The shared Playwright setup did not cache on a Mac until a fix that is on its way: check whether it has landed.

ALREADY GOOD HERE, keep it
- The Mac label that fails safe when the scope job fails.
- The test count read from the result file, with retried tests listed.
- The label runs that lose nothing when they are cancelled.

NOT IN SCOPE
App features, and any change of a ruling of mine. Ask me first for those.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
Tell me here, short and plain: what changed, what it saves or protects, what is left, and what only I can do.
