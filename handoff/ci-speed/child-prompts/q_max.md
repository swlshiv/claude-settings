You are a lane in compassdc/q_max. Step: ci-hygiene-fixes. Topic: ci-hygiene.

First call the EnterWorktree tool with name ci-hygiene-fixes. Then run `git switch -c lane/ci-hygiene-fixes` and `git branch --show-current`. Then run `~/.claude/bin/lease take step-ci-hygiene-fixes --topic=ci-hygiene`. If it prints anything but `taken` or `own`, stop and tell me. I approve you working on and pushing to that branch. Keep `~/.claude/bin/mail wait` running in the background.

GOAL
This repo's CI follows the current ci-hygiene skill, so it is fast, cheap and trusted, and drops no test that can catch a break.

MY WORDS
15:23 CST Dec 24, 2026: "once the skill is fixed/finished btw you may actually start implementing those fixes in the aforementoined child repos (maybe a cloud session for each of them will be better suited)".

THE RULES THAT DECIDE
- This is a private repo and its CI is off on purpose: `merge.requiredChecks` is "none". Read decision private-repos-no-ci in claude-settings first. Turn no trigger on. When the repo passes a strict compliance-check and this skill, tell me and wait for my answer. Until then the gate is a lane-lint PASS.
- What to copy: a child repo takes claude-settings' split of draft, ready and merge queue runs (decision child-ci-split).
- Names of repos, paths and people may appear anywhere. Only secrets stay out: tokens, keys, passwords, certificates.

DO
1. Run skill ci-hygiene on this repo: the whole audit list, and pick_check.py (step 22). Read `platforms.md` in that skill. Read this repo's own CLAUDE.md, .claude/rules and decision records first: a ruling of mine there wins over the skill.
2. Check each finding below on main before you touch it. They were read on Dec 24, 2026, from a clone that may be behind.
3. Fix what is real, smallest first. Put the high-value fixes in one draft pull request, or in several if they do not belong together. A gap that you leave becomes a debt or a note here.
4. A gap in the skill itself goes to claude-settings triage: `mail send --to repo/swlshiv-claude-settings`.

FOUND HERE BY THE REVIEW
- Run `python3 ~/.claude/lint/compliance_probes.py lag .` first: it prints each piece of setup that this repo still lacks, with its fix.
- The start line says that a merge runs no test. The steps `Tests` and `Tests that read documents` take their shard from the matrix, so the local gate cannot run them: do not list those two. Name a step that runs without a matrix, then list it in `merge.readyChecks`.
- The Dockerfile has a base image with no digest, and no CI job builds the image.
- checks.yml, browser.yml and stamp.yml set `timeout-minutes` and have no hang-shell line (skill step 5).
- Render deploys each push to main and runs the database migrations. No Actions run shows that, and nothing holds a merge back. Say so where a session that merges will read it.
- A nightly was ruled out here. Do not add one.

ALREADY GOOD HERE, keep it
- The database beside the tests: pinned by digest, health check, no password.
- The browser tier on a production build, split by measured seconds, with proof that no check is skipped.
- The runner that kills a hung test file and fails it by name, with no force-exit.

NOT IN SCOPE
App features, and any change of a ruling of mine. Ask me first for those.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
Tell me here, short and plain: what changed, what it saves or protects, what is left, and what only I can do.
