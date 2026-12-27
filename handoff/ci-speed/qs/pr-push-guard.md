The push guard could not read a commit whose message came from a file in the same call. A bad test commit then went up and could not be repaired: on Dec 24 that cost pull request 5806, which a new one had to replace.

- **A message file is read.** For `git commit -F <file> && git push`, the guard reads the file and judges its `Red-run:` and `Case:` lines, as it does for `-m`. The exact call of pull request 5806 is refused now, with the missing line named.
- **`--trailer` values count.** `git commit -m m --trailer "Red-run: none: x" && git push` was refused although the line was there. It passes now.
- **One reader.** The rules on how a record is cited read the same file through the same function.

The limit: the guard still judges nothing when it cannot trust the file. That is a file that is missing, over 1 MiB, not text, or that an earlier step of the same call may write. The CI check catches those, as before.

Two debts close with this. A new one keeps what the first also held: a `Verified:` line written before its run has ended.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

Retire-run: red-run-trailer-flag-skipped -- https://github.com/swlshiv/claude-settings/actions/runs/51729623747
Retire-run: push-chain-misses-file-message -- https://github.com/swlshiv/claude-settings/actions/runs/51729623747
