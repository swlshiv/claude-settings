# An agent commits the message it wrote itself, never a file from the shared scratchpad

## The ruling

The guard refuses a `git commit` from an agent's call when its message file resolves, by real path, into any session's scratchpad. The message file is a `-F` or `--file` file, or a file that feeds stdin of `-F -`.

- The agents of one session share its scratchpad folder, and an agent's session id is its parent's. A file there may hold another agent's message.
- The path alone decides. The file's text, the session id in the path and a missing session id on the call change nothing. A link is judged by the file it resolves to.
- `hooks/guard_cite.py` `scratchpad_commit_file` reads the files `message_sources` names, so every flag form is covered: `-F x`, `-Fx`, `-aF x`, `--file x`, `--file=x`, and `--amend`.
- Stdin is `-F -` or `-F /dev/stdin`. `stdin_message_files` names the files that feed it, for this rule and for cite-by-id:
  - the last stdin redirect on the commit (`< x`, `0< x`), which overrides a pipe;
  - a pipe whose first stage is `cat x` or `cat < x`, through later filters;
  - `$(cat x)` or `$(< x)` in an unquoted heredoc or a here-string.
- A relative `-F` path is read from the directory the shell is in when the commit runs: `dir_before_segment` (cd, pushd), then the call's own `-C`. A relative stdin file is read from the shell's directory, never from `-C`. When that directory cannot be told, only an absolute path is judged.
- A variable that the same command binds to literals (`S=<path>; ... -F $S/msg`) is expanded with `_rm_values`. Any other variable, such as `$HOME/x`, stays as the environment gives it.
- The gate is the guard's agent flag: a truthy `agent_id` or `agent_type`. An orchestrator's payload (both null) passes. A main session started with `--agent` that carries `agent_type` alone is refused too (unmeasured); its cost is one retry with `-F -` or `-m`. Same widening as debt note `kill-tag-agent-flag-widened`.
- Allowed: `-F -` with a heredoc, `-m`, a file outside every scratchpad, and a `gh pr create --body-file`. The remedy names `-F -` and `-m`.
- Named gaps, not refused:
  - a glob in the file name;
  - `$(cat <file>)` in a `-m` value or in a file name;
  - a substitution whose first command is not the reader (`$(echo x; cat <file>)`);
  - literal text in a here-string (`<<< "text"`), which cite-by-id does not read either;
  - stdin with no named file: `printf`, `echo`, a generator's output, or `sed` or `awk` with its own file operand, because the file is not handed on as it stands;
  - stdin from a form the guard does not read, because it reads no shell structure beyond those above: a `head`, `tail` or `envsubst` stage that opens the file, a `< <(...)` process substitution, a redirect glued to the flag (`-F -<x`), a `{ ...; }` group in a pipe, a heredoc piped from `cat`, a filter with its own `<`, and `Get-Content` in PowerShell;
  - a variable the command binds in a way `_rm_values` cannot read, and a relative path after a `cd` the guard cannot follow.
- The check runs inside the existing guard call: no process start, no file written.

Mistake it stops: an agent committed another agent's message file from the shared scratchpad.
Harm: the commit carries a message that describes another agent's work.

Protected by the `scratchpad-message` family in `hooks/test_guard.py`.

Kind: process
Home: hooks/guard.py
