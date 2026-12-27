The small findings of the compliance reviews of Dec 24. None of them let a gap pass; each made a line untrue, unhelpful or too strict.

**The start line that a child repo's session reads**
- **"No test on merge" now gives a fix that works.** It said "list the test steps", but the local gate (`bin/ci-job`) cannot run a step that takes its shard from a matrix, so listing it made every ready pass unknown. The line now says which kind of step to name, and says when a repo has none. It asks ci-job itself, not a copy of its rules.
- **The printed command works from a subfolder.**
- **One word of reason is enough** in a `# pinned: <reason>` comment.
- **The notice of a failed install** no longer says that no rule is active when the rules are loaded.

**The rows**
- **A private repo with its CI off on purpose** reads the known gap in all three rows that ask for a pull request or queue run, as decision `private-repos-no-ci` says. A repo with CI on keeps its gap.
- An `if:` over several lines, a computed `env:` value, a runner list over several lines and a Make rule for a file are read right, or as unread.
- The two iPhone Duo device ids have one home.
- "No longer copied from" is not read as a copy.

**Tried on six child repos** against the lane's base. `lag` changes one line in home, ios-adblock, degen and q_max: the new advice. The private repos' `queue-ready` line and `ios: ci checks` line turn into the known gap. Nothing else changes.

Cost: the start check loads ci-job only in a repo that has the item: 0.013 s in q_max, 0.028 s in home, at load 3.4.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
