You are a lane in swlshiv/ios-adblock. Step: ci-hygiene-fixes. Topic: ci-hygiene.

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
- Pull request 217 (Dec 24) already fixed pin-bump.yml: it now starts CI on its branch, waits for it, then merges. No live run has proved it, because the workflow is switched off on GitHub, and so are checks.yml, doc-links.yml and export-lists.yml. A switched-off workflow cannot be started by hand or by another workflow. Tell me which ones a session needs, and I will say yes or no.
- Decision ci-push-skips-macos says a nightly Mac run is the backstop. checks.yml has only a manual trigger now, so no backstop runs and its alarm job is dead.
- The Mac job also runs shell, Node and rule-limit suites that need no Mac. Move them to Linux (ubuntu-24.04 has no zsh).
- Live feeds are downloaded in the build, so a change upstream can turn an unrelated pull request red.
- The real-browser extension runs work only on my Mac: the browser path is typed by hand and no lockfile pins Playwright.

ALREADY GOOD HERE, keep it
- The Mac starts only when the scope asks for it.
- The check that a test really ran, and the list of skipped tests.
- The publish job that is apart from the build and holds the key alone.

NOT IN SCOPE
App features, and any change of a ruling of mine. Ask me first for those.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
Tell me here, short and plain: what changed, what it saves or protects, what is left, and what only I can do.
