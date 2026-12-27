# Guards that refuse too often: six rules, one new guard, one runner

Base: origin/main of swlshiv/claude-settings. Source: a mail of the local banchi session, 03:21 CST Dec 25, 2026. It counted its Mac's guard log over the last 24 hours: 1,859 refusals in 788 workflow helpers and 141 in the session itself. The owner's order of 03:18 CST: cloud sessions take this kind of work off that session. Its log is on the Mac; example lines are asked for and may arrive in /tmp/claude-0/s/536499221305/scratchpad/briefs/guard-friction-lines.md.

The goal for each: the wrong thing stays refused, the right thing passes the first time. A refusal that a session meets on normal work is a cost: each one is a lost turn, and a guard that cries wolf is scrolled past.

A. `waiter`, 602 times. Helpers wait for their own GitHub run with a sleep. "They need one allowed way to wait, named in the refusal." Seen here too: `sleep 20; grep ...` twice in one turn is refused.
B. `scratchpad-owner`, 228. All helpers of a workflow run share one scratchpad folder, so two that pick the same file name collide. "A folder for each helper would end it."
C. `archive-push-gates-delete`, 175. A helper may not delete the throwaway branch (`tmp-run-...`) that it made itself for a test run.
D. `builder-diff`, 18. A builder may not commit a join when a TypeScript test file clashed, also when it kept both sides. Each such join waits for the main session.
E. `fg-bash-while-bg`, 27. A short script is refused while any background task runs, and `mail wait` counts as one, which every cloud session must keep running. Seen here on Dec 25, 2026: a `git diff --stat` whose command line held the path of a file named `mailbox-tests.py`, and a heredoc that held the text `python3 hooks/test_mail.py`, both refused as long calls; the same work passed when the words were gone or `timeout` was 59000.
F. `compaction-audit`, 10. After a compaction every call waits for the audit helper, two to three minutes. At 03:15 CST Dec 25 it held up the owner's own request.
G. Wanted: a guard that refuses a `cd` out of the session's checkout while a workflow runs. Three incidents in banchi, the last at 03:15 CST Dec 25: the next helper's worktree is cut from the wrong repository. Rule `other-checkout` may already refuse a part of it: say what it misses.
H. The mutation runner for banchi, hooks/mutate_guard.py `BANCHI_MODULE_RUNNER` and the banchi py part, starts twelve suites wrongly: `PATH` lacks the tool's own Python, `BANCHI_HARNESS=1` is not set, and `demo-assets` is left out of the copy. A full note is asked for.

For each item, the plan says:
1. What the rule protects, from its decision record: the incident, and each owner ruling in his words with its time.
2. The root cause of the wrong refusals, from the code, with file and line.
3. The smallest change that keeps what the rule protects. Prefer, in this order: judge the real thing instead of a word in the text; name the allowed way in the refusal and make it work; give the helper what it needs by default (a folder, a name).
4. Whether the change goes against an owner ruling. If it does, stop there: write the question for him, with the options, and plan nothing more for that item.
5. The red cases, and the bypass that a reviewer will try first.
6. Files. Another session (cloud/session_01MVD32NLHAXBGF4Fui7Xisg) changes hooks/guard_core.py, guard_frozen.py, guard_readonly.py and guard_paths.py: name any overlap.
