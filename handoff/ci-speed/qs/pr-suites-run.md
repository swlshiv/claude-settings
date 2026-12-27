A test file can sit in a child repo, look fine, and never run a single case: Python starts it, no runner is called, and it exits 0. This repo already refuses that in its own files. The strict compliance check did not look for it in the child repos.

- **New strict group `suites`:** it reads each Python test file of the child, and how the child's own commands start it. A file that a command starts directly and that calls no runner is a gap.
- **It also finds flags that let zero cases pass**, such as `--pass-with-no-tests`, and a runner whose result is thrown away.
- **What it cannot tell reads "unknown"**, with the edit that would clear it. It never guesses.
- **Same reader, one home:** the parent's own check, `lint/check_suites_have_main.py`, now serves both.

**Today's result on the six child repos:** no gap and no unknown. home is in shape with 17 files and degen with 317. The other four read "not applicable": they hold no such Python test file. So the group is there to keep it that way.

**Limits, in decision zero-cases-fail:** it reads code, it runs no test. A start inside another script's quoted text is not seen, and `node --test` with a pattern that matches nothing still passes.

**Tests:** each point is red before and green after. This is the lane's second review round: the first fix check found that a `--grep` option could hide the flag, and that is fixed.

Debt `child-zero-cases` stays until this is on main. A later records pull request deletes it.

Rules checked: zero-cases-fail — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
