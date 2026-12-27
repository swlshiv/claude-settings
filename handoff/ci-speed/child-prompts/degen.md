You are a lane in swlshiv/degen. Step: ci-hygiene-fixes. Topic: ci-hygiene.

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
- Two groups of tests run in no CI job: `native/DegenTests/` and `tools/fetch-blocklists_test.sh`. Give each a job, or say in a note why it runs by hand.
- The test-pick check names 11 files with no test over the newest 20 changes. Nine are workflow files: degen runs zizmor its own way, so the check cannot see it. Call the shared `zizmor` action.
- phone.yml installs with its own tools/phone_install.py. The shared action is swlshiv/claude-settings/actions/phone-install@stable.
- With CI on manual, native_run_check.py exits 0 without judging anything (debt native-gate-no-pr-run). Check what guards a native change today.
- A comment in milestone.yml says the account has 5 Mac slots. Another repo's record says 50. Read the real plan before anyone sizes a job by it.
- No CI job builds the add-on image when its Dockerfile changes: addon-image.yml starts by hand only.

ALREADY GOOD HERE, keep it
- The matrix that a cheap Linux job builds, so an unwanted Mac never starts.
- The shard script that fails on an empty list or on zero tests.
- The image built on native arm, with a registry cache, and a smoke run that waits for real behaviour.

NOT IN SCOPE
App features, and any change of a ruling of mine. Ask me first for those.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
Tell me here, short and plain: what changed, what it saves or protects, what is left, and what only I can do.
