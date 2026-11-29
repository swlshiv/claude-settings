# Brief: which agent types lose the "never git reset" brief line (Sim Manager, 23:05 CST 2026-11-24)

Owner 23:04 CST: "i actually dont know, id have a blind opus agent decide and a refuter on it too".

Task: decide which agent types stop getting "git reset" in the standing brief line that hooks/agent_brief.py injects. Options include every agent type, writer types only, or another split you can defend. Decide; do not hedge. Read only. Edit nothing. Message no session.

Read:
- The owner's ruling and its reason: /Users/shivinate/Developer/claude-settings-gripes-owner-decisions.md, the section starting at line 13 ("Agents run `git reset --soft`...").
- Code at /Users/shivinate/Developer/claude-settings, origin/main (`git -C <path> show origin/main:<file>`): hooks/agent_brief.py, hooks/test_agent_brief.py, docs/decisions/agents-get-standing-rules.md, docs/decisions/agent-worktree-discard-is-noted.md, and where each agent type runs (agents/*.md, rule parallelism-each-own-checkout in ~/.claude/CLAUDE.md).
- What guards stop a reset per checkout kind: grep hooks/guard*.py for `reset`.
- Open draft PR 3879 (`gh api repos/shivinate7/claude-settings/pulls/3879`, and its diff with `gh api repos/shivinate7/claude-settings/pulls/3879/files`).

Weigh: the outcome the line protects (a person's or a caller's uncommitted work), where each agent type runs (own worktree or the caller's checkout), which guards already cover each case, and the cost of the line staying where it misleads (agents reporting a broken rule for a harmless unstage).

Output, at most 30 lines: the decision; per agent type, gets the line or not, with path:line for where it runs and what guard covers it; what PR 3879 must change, if anything; risks. Cite path:line for every code claim; say "unknown" for a read you could not run.
