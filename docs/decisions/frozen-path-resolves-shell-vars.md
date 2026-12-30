# Rule 7 resolves shell variables before it matches a write target

## The ruling

owner, 2026-12-30 16:52 CST (waiting page card 1446): the guard stays as it is. It does not refuse the other commands that can still change live files after a `cd` into the live copy. The forms listed below as allowed stay allowed.

## The rule

Before rule 7 (frozen-path) matches the target of a shell write, it reads the command left to right. It keeps a table of variable assignments: POSIX `VAR=value` (also after `export`, `declare`, `typeset`, `readonly` or `local`) and PowerShell `$VAR = value`.

- The last assignment wins. `unset` clears. A value it cannot resolve clears the older one.
- `$HOME` reads as `~`, also where the guard runs with no `HOME` set.

Each `$VAR` or `${VAR}` reads as its value at that point. Inside single quotes nothing expands. A write whose resolved target is frozen is refused. A variable with no known value at its use stays unresolved, and rule 7 allows it.

Why this option: it refuses only when the resolved target is frozen, so ordinary commands that write to `$OUT` stay allowed. Refusing any write to an unresolved variable when a frozen path is mentioned would fire on a read that writes nowhere frozen, and a guard that cries wolf is spent.

## Allowed forms

The shell-write scan reads the `--command` value of the guard's own probe as data (owner, 2026-12-19 18:12 CST, approximate). The guard's own probe is a `probe.py` whose `hooks/` folder also holds `guard.py` and `guard_core.py`. A relative script path after a `cd` is judged as before. Accepted loss: a `probe.py` edited to run its argument could hide a write.

Two safe writes pass (owner, 2026-12-26 13:53 CST: approved):

- A command that opens with its one `cd <folder>` passes a redirect onto a plain relative name when that folder accepts it. It only removes a refusal. The `cd` joins what follows by `&&`, `;` or a newline, and no word is `.`, `source` or `eval`. The redirect is one the scan reads as the shell's own, and its segment names the file nowhere else (edges: note `frozen-safe-write-edges`). The command runs nothing in the background, sets no `trap` or `coproc`, makes no link with `ln`, `mklink` or `cp -s`, holds no text the scan cannot read (`$(`, a backtick, a function), and is not PowerShell. A name with `~`, `$` or a backtick, and a command's operand, are judged in the session's folder. A folder that exists when the command is checked is trusted.
- The quoted text of a printer, a commit message or the guard's probe in the last segment is data, also when the command does more than print. A command with a background job, `trap` or `coproc` is read as before. This holds for every rule that uses the shell-write scan.
- A script file behind a wrapper (`timeout 5 python3 f`) reads as it does with no wrapper (decision `env-file-stays-unread`, the heredoc bullet).

## Measured forms after a `cd` into the live pin

Measured 2026-12-28 through the whole guard (fixture live pin, commit 3619b1e7c378, session outside any checkout, no command run). Not measured on current main: `hooks/guard.py` and `hooks/guard_core.py` changed after that commit. `hooks/guard_frozen.py` did not.

- After `cd <live pin>`, a redirect, `tee`, `sed -i`, `cp`, `mv` or `rm` into the pin is refused, and no override lifts it.
- `dd of=`, `touch`, `rsync`, `perl -pi`, `sort -o`, `unlink` and inline `python3 -c` are allowed on the pin's CLAUDE.md (`dd`, `touch` and `perl` also on settings.json, bin/merge, a skill and merge/merge.py). Those are pin files that no installed name links to (`pin_hit` and `_opened_link_target` in `hooks/guard_frozen.py`). On a linked hook they are refused, and a typed `override frozen-path` lifts them.

Rule 7 is a fence, not a wall. A direct Write or Edit into a frozen path is refused by the frozen-path rule of `hooks/guard.py`. The `settings.json` deny list names only `.env` files. A `cp` with a frozen source is refused (`MUTATING_COMMAND` over-refuses `cp` and `mv` on purpose). owner, 2026-10-07 (no time recorded): a value built from another env var, as `D="$CLAUDE_CONFIG_DIR/state/x"`, stays open.

Kind: process
Home: hooks/guard_frozen.py
