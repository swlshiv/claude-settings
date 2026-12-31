# A probe run with an exported Git Bash setting gives a false verdict

- **What.** A session ran `claude -p` probes in one command that also exported `MSYS_NO_PATHCONV=1`, to read a `.claude` path with git. The variable reached the probe's hooks and broke their paths, so a UserPromptSubmit hook blocked the prompt at once. The fast exit read as "this setup starts fine", and the session wrongly concluded that a `claudeMdExcludes` entry hung the start (2026-12-28, lane ref-reads-one-home).
- **Where.** Any Bash command that runs `claude -p` after an `export` meant for another call in the same command. Nothing checks the probe's environment.
- **Decision.** None. The grant is "Haiku measurement probes" in this repo's `.claude/CLAUDE.md`.
- **Retire.** Not built. A guard refuses a Bash command that runs `claude -p` in the same shell after an `export MSYS_NO_PATHCONV`; or the probe reads its own transcript and fails when a hook blocked the prompt.

Seen: 2026-12-28 x1
