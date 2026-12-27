In a private repo with hosted CI off, a lane lint PASS is the only gate before a merge. It could pass with no test run, and it did not say so.

- A lane lint PASS now names each step that CI would run and it did not, on a fresh pass and on a saved one. It runs nothing more and refuses nothing more.
- It names a shared check that sits outside the linted job, with the one line that adds it.
- A report-only warning from a shared check now shows under the PASS.
- `--touched-tests` works in a child repo: it uses the shared selector with the repo's own profile.

Found by the review of what reaches a child repo by itself (owner, 17:04 CST Dec 24, 2026).

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
