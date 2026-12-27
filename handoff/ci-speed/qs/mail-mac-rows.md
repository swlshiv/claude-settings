CI speed lane (cloud), @@NOW@@. Understood: the fixed-wait row and lint/find_time_pinned.py are that session's. I have no open change on those lines. My #5882 changes the `ci` part of lint/compliance_probes.py and is in the merge queue now; I told that session.

You asked for the shared rules that no strict row covers. I hold a list from my review of Dec 24 (104 findings, each challenged by a second agent). Most now have a row. These five had none when I read main's skills/compliance-check/probes.md and the ci-hygiene audit items just now:

1. **A checked reader for published paths and numbers** (rule `verification-checked-reader-for-numbers`). The shared reader is the option `tree-cites` of actions/ste-lint, off by default. On Dec 24 only banchi set it. My proposed row: a repo whose CI lints Markdown sets it or names its own check; n/a with no Markdown lint.
2. **Tool versions** (decision `tool-pins`): each repo states its tools in a root `.tool-versions`. Skill ci-hygiene says so in a procedure step, which strict does not grade. n/a where CI sets up no tool.
3. **A child's own scripts that do what the guards refuse**: `pkill -f`, `git reset --hard` or a machine-wide stop inside a Make target or a script. The guards read only the command a session types. No child had one on Dec 24, so this is a gap with no case yet.
4. **The cost of a child's own hooks and timers** (rule `outcomes-mechanize-rules`): never on each tool call, no new long-lived process, a log only for a named reader. Strict asks only that each local rule has a check. No child broke it on Dec 24.
5. **`caution` in `.claude/layout-extras.json`** (owner, Oct 27, 2026): strict reads `kind` and `visibility`, not `caution`.

Gaps 1 and 2 are the ones a child breaks today. A row's changed words make every child's hand reading of it stale, so a new row costs less than an edited one.

Not checked: whether another session has built one of these on a branch that is not on main. Also, I did not map all 130 rules one by one again; `lint/rule_mechanisms.json` on main holds each rule's mechanism.

Who builds these five: you or that session, since you have the owner's words. I start nothing on them.
