Prior work: #23 (open) | #24 (merged) | claude-settings pull requests 5748, 5752 and 5834 (merged)
GOAL
This repo's CI follows the current ci-hygiene skill, so it is fast, cheap and trusted, and drops no test that can catch a break. The repo also passes a strict compliance check, apart from the lines that this brief leaves out.

THE OWNER'S WORDS
15:23 CST Dec 24, 2026: "once the skill is fixed/finished btw you may actually start implementing those fixes in the aforementoined child repos (maybe a cloud session for each of them will be better suited)".

THE RULES THAT DECIDE
- This is a private repo and its CI is off on purpose: `merge.requiredChecks` is "none". Read decision private-repos-no-ci in claude-settings first. Turn no trigger on. When the repo passes a strict compliance-check and this skill, tell your parent session, which asks the owner, and wait for the answer. Until then the gate is a lane-lint PASS.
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
  - `lag`: a merge runs no test, as told below.
  - `ci: hang-stop`: 24 jobs or steps in browser.yml, checks.yml and stamp.yml set `timeout-minutes`, and no `run:` step has a hang-shell line. The owner's ruling of 23:30 CST Dec 13, 2026: no job cap and no step cap, a hang stop on each run step (decision hang-stop; skill snippets, "Hang stop in a child repo").
  - `ci: queue-ready` and `pull-request`: the known gap of a private repo with its CI off. Fix nothing for these two.
  - `supersede`: docs/decisions/d-289-entry-is-revisable-for-accuracy-and-fixed.md line 14 cites a rule anchor that is gone (`rule:git-one-entry-per-question`, now `rule:git-one-record-per-question`).
  An `unknown` line that no honest edit can clear is a fault of the shared check: mail it, and change nothing here for it.
- The start line says that a merge runs no test. The steps `Tests` and `Tests that read documents` take their shard from the matrix, so the local gate cannot run them: do not list those two. The local gate can run none of today's test steps, so add a named step that it can run (no matrix, strategy or needs value in its env or script, in a job with no job-level env: or defaults:), and list that one in `merge.readyChecks`.
- The Dockerfile has a base image with no digest, and no CI job builds the image.
- checks.yml, browser.yml and stamp.yml set `timeout-minutes` and have no hang-shell line (skill step 5).
- Render deploys each push to main and runs the database migrations. No Actions run shows that, and nothing holds a merge back. Say so where a session that merges will read it.
- A nightly was ruled out here. Do not add one.

ALREADY GOOD HERE, keep it
- The database beside the tests: pinned by digest, health check, no password.
- The browser tier on a production build, split by measured seconds, with proof that no check is skipped.
- The runner that kills a hung test file and fails it by name, with no force-exit.

NOT IN SCOPE
App features, and any change of an owner ruling. Those need the owner's yes: send the question to your parent session.

DONE WHEN
Each audit item reads yes, n/a, or has its debt or note. Each new check was seen red once. Time figures come from real runs, never guesses. Each pull request had CI or this repo's own local gate, a fresh agent's review recorded with the merge tool, and then merged with the merge tool.

REPORT
In your chat, short and plain: what changed, what it saves or protects, what is left, and what only the owner can do. When you are done, send the same to your parent session, the CI speed lane of claude-settings, by `mail send` (get_session gives you the parent's id; the address is `cloud/<that id>`). A gap in the skill or in a shared check goes there too.
