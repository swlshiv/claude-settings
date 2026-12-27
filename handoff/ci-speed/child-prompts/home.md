You are a lane in swlshiv/home. Step: ci-hygiene-fixes. Topic: ci-hygiene.

First call the EnterWorktree tool with name ci-hygiene-fixes. Then run `git switch -c lane/ci-hygiene-fixes` and `git branch --show-current`. Then run `~/.claude/bin/lease take step-ci-hygiene-fixes --topic=ci-hygiene`. If it prints anything but `taken` or `own`, stop and tell me. I approve you working on and pushing to that branch. Keep `~/.claude/bin/mail wait` running in the background.

GOAL
This repo's CI follows the current ci-hygiene skill, so it is fast, cheap and trusted, and drops no test that can catch a break.

MY WORDS
15:23 CST Dec 24, 2026: "once the skill is fixed/finished btw you may actually start implementing those fixes in the aforementoined child repos (maybe a cloud session for each of them will be better suited)".

THE RULES THAT DECIDE
- This is a private repo and its CI is off on purpose: `merge.requiredChecks` is "none". Read decision private-repos-no-ci in claude-settings first. Turn no trigger on. When the repo passes a strict compliance-check and this skill, tell me and wait for my answer. Until then the gate is a lane-lint PASS, and `make native-check` on my Mac for the app.
- What to copy: a child repo takes claude-settings' split of draft, ready and merge queue runs (decision child-ci-split).
- Names of repos, paths and people may appear anywhere. Only secrets stay out: tokens, keys, passwords, certificates.

DO
1. Run skill ci-hygiene on this repo: the whole audit list, and pick_check.py (step 22). Read `platforms.md` in that skill, and `ci.md` in skill ios-apps. Read this repo's own CLAUDE.md, .claude/rules and decision records first: a ruling of mine there wins over the skill.
2. Check each finding below on main before you touch it. They were read on Dec 24, 2026, from a clone that may be behind.
3. Fix what is real, smallest first. Put the high-value fixes in one draft pull request, or in several if they do not belong together. A gap that you leave becomes a debt or a note here.
4. A gap in the skill itself goes to claude-settings triage: `mail send --to repo/swlshiv-claude-settings`.

FOUND HERE BY THE REVIEW
- Run `python3 ~/.claude/lint/compliance_probes.py lag .` first: it prints each piece of setup that this repo still lacks, with its fix.
- The start line says that a merge runs no test. The test steps of jobs `test` and `addon` have no name, so they cannot be listed: name them, then list them in `merge.readyChecks`.
- Four of five workflows are switched off on GitHub, the manual TestFlight and screen-check ones too. A switched-off workflow cannot be started by hand. Tell me which ones a session needs, and I will say yes or no.
- An app change merges with no iOS build at all (debt pr-gates-off-private-ci).
- In checks.yml the Mac job picks its label by `== 'true'`. When the scope job fails, it picks Linux and skips the tests green. It must pick Linux only on an exact 'false'.
- A manual run of checks.yml sets every flag true, so a web or records check starts a Mac.
- The two add-on images are never built in CI, and their base images hold digest placeholders that nobody filled in.
- The TestFlight job goes on with an empty certificate secret, and then makes a new Apple certificate on each run. It should stop there.

ALREADY GOOD HERE, keep it
- The scope script that is read from the base branch.
- The screen check with its identical-image test and its scan for the token.
- The stored signing identity with the count before and after.

NOT IN SCOPE
App features, and any change of a ruling of mine. Ask me first for those. Change nothing on the live Home Assistant box.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
Tell me here, short and plain: what changed, what it saves or protects, what is left, and what only I can do.
