More rows of the compliance check judged a repo wrongly, or left a reading to a person that a check can make.

- **`draft-skip`.** A command on a draft passes only when every command it resolves to is a known light one. The check now follows Make targets and npm scripts. banchi's draft job starts a browser suite through `make unit`: that was `unknown` and is now a gap. A condition such as `!draft && startsWith(github.head_ref, 'x')` reads as false on a draft, which q_max needed.
- **`shared-checks`, new.** It names each shared action that a repo of its kind should call at `@stable` and does not: `ste-lint`, `claude-md-cites`, `zizmor`, `code-check`.
- **Agent files.** Strict now runs the agent lint on a child's own `.claude/agents/*.md`. A repo with none is n/a.
- **Dead rule cites.** A child that cites a `rule:<id>` that no longer exists is told the file, the line and the new id.
- **Copies.** A file that says it was copied from claude-settings counts as a copy, also when it has drifted. The helper that is meant to be copied does not.
- **`supersede`** reads the same child files as its two neighbours, and **`scorecard`** refuses an empty pipe before it writes.

Tried on six child repos, before and after. No true gap became a pass. What changed:

| Repo | Change |
| --- | --- |
| banchi | draft gap found; `zizmor` missing |
| q_max | 16 unread lines gone; one dead cite; one copied hook file |
| degen, home, ios-adblock | one shared check missing in each |
| mailaudit | two shared checks missing |

Rules checked: compliance-defined — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
