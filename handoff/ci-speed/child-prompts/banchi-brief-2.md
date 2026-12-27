Prior work: #1340 (merged) | #1343 (merged) | #1344 (merged) | #1265 (its last part is step 5) | claude-settings pull request 5866 (open)
ultracode: use workflows for the substantive parts of this work.

FIRST
Attach the mailbox, since this session starts with its own repository only: call `add_repo` with owner `swlshiv`, repo `session-mailbox` and access `push`. No clone is needed. Then keep `~/.claude/bin/mail wait` running in the background.

GOAL
A local session powers through this repo's product bugs. This session takes everything about compliance-check, ci-hygiene and claude-settings off it, so that the product work never waits for CI, a guard or a scorecard.

THE OWNER'S WORDS
03:18 CST Dec 25, 2026: "there's one local session in banchi that's been absolutely powering through the repos bugs right now", "the preference is always to offer to take load off of it in regards to specifically compliance check / ci-hygiene / claude-setitngs related items to its repo banchi, while it continues to power through the banchi essenitlas/essence of the banchi product".

KEEP YOUR HANDS OFF, until the product branches are on main
`scripts/screen-freshness.mjs`, `scripts/serve.py`, `scripts/error-words-allow.json`, `scripts/machine-words-allow.json`, `scripts/docs_audit/games.py`, `scripts/docs_audit/code_invariants.py`, `.claude/rules/app.md`, and all product code and product tests. When a step needs one of them, send the change in words to the local session: `mail send --to pc/macbook-pro-2-local/swlshiv-banchi/9083f38a-e106-4ce8-bfe0-0e97fb1fe753 --kind request`. Write to it for nothing else.

DO, in this order. One draft pull request per step, small ones may share one. Read the notes docs/notes/ci-*.md first: the last CI pass left them.
1. The queue gate of job `design-check` in checks.yml. The gate must run every step on a merge queue run, whatever the scope script says: `github.event_name == 'merge_group' || (...)`. Prove it red first: a case with the scope answer "nothing to run" on a queue run.
2. The test picker: 85 changed paths that no rule names a test for, and 81 paths that pick more than half of the tests (docs/notes/ci-test-pick-gaps.md). Name tests for the files that change most often first; give a file that no test can cover its `no-test` reason. A wide file needs a split of its rule, never a cap. Count again with `skills/ci-hygiene/pick_check.py` of claude-settings, run from its clone.
3. `try.yml`: started by hand on a lane's own branch, it leaves a red check on the head, and the merge tool then refuses the pull request (seen on #1302). Find the smallest way that keeps its red visible to the person who started it and off the lane's head, such as a refusal that names a throwaway branch.
4. The strict compliance check, `python3 lint/compliance_probes.py strict <this repo>` from the claude-settings clone, and its hand rows (skill compliance-check, "Hand readings"). Then rewrite the scorecard docs/health/compliance.md in place. An `unknown` that no honest edit can clear is a fault of the shared check: mail it to the parent. Known already, and being fixed there: the `queue-ready` lines of `already-passed` and `design-check-passed`, and the `draft-skip` line of job `checks`.
5. The rest of #1265: this session is a real cloud session, so it can prove that the shared session setup of claude-settings works here (`.session-setup.json`). Write down what it did at the start of this session, and what is missing. Only when nothing is missing: remove the cloud block of `scripts/worktree-guard.sh`, `scripts/worktree-provision.sh` and their selftests, as the BANDAID comment there says.

THE RULES THAT DECIDE
- This repo's CLAUDE.md, .claude/rules and decision records first: an owner ruling there wins over a skill.
- No test that can catch a break is dropped. No cap on the time of a job or a step.
- The merge queue decides here, with the check `all-jobs-passed`. A change of the queue itself needs a session on the owner's computer.
- Change nothing in claude-settings from here. A gap there goes to the parent by mail.

NOT IN SCOPE
App features, and any change of an owner ruling: send the question to the parent session.

DONE WHEN
Each step has its merged pull request, or its note with the reason. Each new check was seen red once. Each pull request had CI, a fresh agent's review recorded with the merge tool, and was merged with the merge tool. Red on the queue that comes from this session's change is this session's to fix at once.

REPORT
In your chat, short and plain: what changed, what it saves, what is left. When you are done, send the same to the parent session, the CI speed lane of claude-settings, by `mail send` (get_session gives you the parent's id; the address is `cloud/<that id>`). After that, stay reachable: the local session's new CI and guard items may come to you.
