# A resume of a finished agent fails after its worktree is gone

- **What.** A resume of a finished agent fails once its worktree is gone, after the idle limit. The last agent's tree waits for the session-end sweep. On 2026-12-18, in one session working pull request 5035 (branch `gh-shim-windows`), five resumes failed or were refused: a builder (agent id ab8e76e26275d26fb) was refused by the worktree-home hook at 12:40 CST; two test-authors (agent ids adc7aafccbc3b9fda and aa8707f4f5069ed7c) and two record-writers (agent ids a1a5fb2966190f42f and afd21a87c13590bb4) also failed, and the last record-writer's resume was refused because its worktree was "unverifiable". The session replaced each agent with a fresh one, or pushed the stranded commit itself.
- **Where.** The worktree removal after the idle limit, and the session-end sweep that holds the last agent's tree.
- **Decision.** `when-a-worktree-may-be-removed` (when a worktree may be removed).
- **Retire.** Not built. It closes when a resume of a finished agent works after its worktree is gone, shown by a runnable test file. No runnable test file exists yet.

Seen: 2026-12-18 x2
