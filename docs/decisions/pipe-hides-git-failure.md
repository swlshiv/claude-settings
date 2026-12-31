# The guard refuses a piped git write with a command after it

## The ruling

The `pipe-hides-git-failure` rule in `hooks/guard_stream.py` refuses a shell command (Bash or PowerShell) where a git write has its output piped into another command, and a later command runs after that pipeline. The git writes it reads are `switch`, `checkout`, `merge`, `commit`, `push`, `pull`, `rebase`, `reset`, `cherry-pick`, `revert`, `tag`, `branch`, `stash` and `worktree add` or `remove`.

- Refused: `git switch x 2>&1 | tail -3; git merge y`, and the same with `&&`, a newline, or `|| true` after the pipe. These do not cover it: `set -o pipefail` after the pipeline, and `pipefail` alone or `-e` alone set earlier and joined by `;`.
- Passes: `pipefail` set earlier with every join from the pipeline to the end of the call `&&`; `-e` and `pipefail` both set earlier (`set -euo pipefail`, `set -e -o pipefail`, `set -o errexit -o pipefail`) with no `&&` or `||` right after the pipeline (either one disarms `-e` for it); the piped write as the last command of the call; a piped git read such as `git log | head`; a write that is not piped; text that only names the form (quotes, a quoted heredoc, a multi-line string).
- The listing forms of `branch` and `tag` (`-l`, `--list`, `-a`, `--show-current` and the like, or no argument), `stash list`, `stash show` and `worktree list` read only; a bare `stash`, `stash push` and `stash save` are writes, so a piped one is refused when a command follows it.
- A shell's script (`bash -c '...'`) and each command substitution is read as its own text, and starts with no option set. A substitution can pipe a git write, such as `X=$(git merge o | tail -3) && git push`. It is judged as the pipeline is when an assignment it feeds has a later command after it. A substitution with only git reads passes.
- The remedy: run the git write alone, then the next command. To keep the pipe, set `pipefail` first and join every later command with `&&`.

## The mistake and the harm

On 2026-11-28, a lane session ran a piped branch switch, then a merge, in one call. The switch failed, the pipe returned the filter's exit status 0, and the merge ran on the wrong checkout. It made a stray merge commit (`aedcaa384d`), which was never pushed. This is the same shape as the verdict-pipe rule (decision `verdict-pipe-refused`): a pipeline's exit is its last stage's, so a failed command reads as success. Rule `git-never-discard-output` (keep git write output; discarded output hides failures) is the CLAUDE.md rule behind it.

Harm: a git write lands on the wrong branch or tree, and the next command builds on it.

Why deny and not ask: a git write rarely needs a filter on its output, and the remedy costs one extra call or one `set` line. No normal work needs the refused form.

Kind: process
Home: hooks/guard_stream.py
Check: hooks/test_guard.py
