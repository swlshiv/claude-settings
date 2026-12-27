You are a lane in swlshiv/banchi. Step: ci-hygiene-fixes. Topic: ci-hygiene.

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
1. Run skill ci-hygiene on this repo: the whole audit list, and pick_check.py (step 22). Read `platforms.md` in that skill. Read this repo's own CLAUDE.md, .claude/rules and decision records first: a ruling of mine there wins over the skill.
2. Check each finding below on main before you touch it. They were read on Dec 24, 2026, from a clone that may be behind.
3. Fix what is real, smallest first. Put the high-value fixes in one draft pull request, or in several if they do not belong together. A gap that you leave becomes a debt or a note here.
4. A gap in the skill itself goes to claude-settings triage: `mail send --to repo/swlshiv-claude-settings`.

FOUND HERE BY THE REVIEW
- Run `python3 ~/.claude/lint/compliance_probes.py lag .` first: it prints each piece of setup that this repo still lacks, with its fix.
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
App features, and any change of a ruling of mine. Ask me first for those.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
Tell me here, short and plain: what changed, what it saves or protects, what is left, and what only I can do.
