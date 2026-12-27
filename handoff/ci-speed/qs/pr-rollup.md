In a repo with a merge queue, one job, `all-jobs-passed`, decides whether a change may land. A job that is left out of its `needs:` list can be red, and the change lands all the same. The strict run read that wiring by a person's quote only.

**What the strict run now does.** A new item `rollup` in the `ci` group reads the child's workflow with the rules that our own rollup already meets:

- Each job that runs on a ready pull request is in `needs:`.
- The rollup uses the shared action at `@stable`. One written by hand is a gap.
- The action's step sets `workflow:`. The child's own CI then checks its wiring on every change, not only on the day of a compliance check.

**What it found.** On the six child repos: banchi passes. home, ios-adblock, degen and q_max each lack only the `workflow:` line. mailaudit has three gaps. Each was read by hand and is a true hit.

**Faults fixed in the rules on the way:** a job line with a comment or quotes was not seen, an `if:` over two lines was judged by its first line, and an `if:` that cannot be read was reported as a missing job.

**Also changed:** the two snippets in skill ci-hygiene and the iOS starter now carry the `workflow:` line and the checkout it needs. A form in `platforms.md` that the action refuses is gone.

**Limits, named in the docstring:** four rare ways to write a job that the rules do not see.

**Cost:** one checkout in each rollup run of a child that sets `workflow:`. The strict run reads no new file.

Rules checked: strict-run — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
