# The guard reads the code inside python3 -c and node -e, and both run with no prompt

## Ruling

Owner, 2026-12-03 09:36 CST, item fb-0936-1, option a, "approved": build the guard fix first, so the guard reads the code inside `python3 -c` and `node -e`. Then allow both, in one pull request. The pull request merges only on the owner's typed yes.

Owner, 2026-12-03 12:19 CST, M3 option a, "approved" (relayed by the Windows session): fix the three misreads of the node reader with a real tokenizer pass, then review, then ask his yes.

Two entries in `settings.json` `permissions.allow`:

- `Bash(python3 -c ' *)`
- `Bash(node -e ' *)`

The allow skips the prompt. It does not skip the guard. Every command still runs through `hooks/guard.py` first.

## What the guard reads

Before this change the shell lines inside the code of a `-c` or `-e` call went to no rule: `python3 -c 'import os; os.system("pkill -f node")'` was allowed, and the typed `pkill -f node` is refused. Now `inline_code_lines` (`hooks/guard_frozen.py`) reads each such call and hands its shell lines to the rules that read the typed command (`judge_shell` in `hooks/guard.py`, `inner_commands` in `hooks/guard_core.py`). A rule judges them as it judges the typed form, so a `bash -c` or `sh -c` around the call is read too.

- Python is read with `ast`. A shell call (`os.system`, `os.popen`, `subprocess.*`, `asyncio` subprocess calls) gives the string it takes, or its argv list joined as words. `shutil.rmtree`, `os.remove`, `Path.unlink` and the like give `rm` lines, and `os.kill` of a literal pid gives `kill`. Code that does not parse gives no line, since python runs none of it.
- Node is read with one pass of the lexer that `mask_script` already holds (`js_views` in `hooks/guard_mask_script.py`). A call is found only in code: outside comments, outside regex literals, and outside the text of strings and templates. The code inside a template's `${}` is code. The string a call takes is still the command judged. `child_process` is read from `require`, a destructured `require` (renames too), and ES default, namespace and named imports.
- A part of a call it cannot tell (a name, `sys.argv`, an f-string field, a `+` join with a name, a `${}` field) is written as `$unread`, so `os.system(f"pkill -f {p}")` reads as `pkill -f $unread`, the line the rules already read for `pkill -f $NAME`.
- An error of the reader itself is a crash: the guard refuses the call under `guard-crash`. Only a failed parse reads as "does not parse".

## Known gaps

Each of these gives no line, so the call is allowed. The typed form is refused.

- A destructured `require` with a spread: `const {execSync, ...rest} = require("child_process")`.
- `require(m)` where `m` holds the module name.
- A bound call name used as a value, not called: `const {execSync} = require("child_process"); const f = execSync; f("pkill -f node")`. The same in python for a whole command held in a name the script does not bind once to a literal: `os.system(c)`. A name bound once to a literal resolves and is judged.
- A line whose first word is a part it cannot tell: `$unread -f node`. The program is unknown, so no rule judges the line.
- A comma-chained declaration: `const a = 1, {execSync} = require("child_process")`.
- A dynamic `import("child_process")`.
- Code reached another way: `eval`, `exec`, `__import__`, a local import, a network send, and a delete that no rule judges as a typed `rm` either.

`hooks/guard_frozen.py` `_js_hit` still reads node writes to test and protected paths with patterns. It has the same kind of misread and is not changed here.

## The allow rule

Never covers `python`, `python3.12` or another spelling of the program, `node --eval`, `node -p`, `node --input-type=module -e`, a body in double quotes, an environment variable before the program, or any other act.

The rule matcher is not measured. The repo holds no matcher for permission rules, and the harness is the only reader of `permissions.allow`. Whether `Bash(python3 -c ' *)` matches `python3 -c 'import os'`, whose body follows the quote with no space, is unmeasured. Whether it matches a command chained after the body is unmeasured too. The guard does not depend on the answer: a chained command is judged by the guard whatever the allow says. Measured with `hooks/probe.py` on this branch (2026-12-03), each of these is refused with the rule its typed form gets:

- `python3 -c 'print(1)' ; rm -rf ~`, `&&` and a newline in place of `;`: `destructive-delete`.
- `node -e 'console.log(1)' ; rm -rf ~`: `destructive-delete`.
- `python3 -c 'print(1)' ; pkill -f node` and the `node -e` form with `&&`: `machine-wide-kill`.
- `python3 -c 'import os; os.system("rm -rf ~")'` and `node -e 'require("child_process").execSync("pkill -f node")'`: `destructive-delete` and `machine-wide-kill`.

Why this option: the guard decides whether an inline call is safe, so the prompt added no check the guard lacks. Allowing before the guard read the code would have let a `pkill` through that the typed form never gets.

Cost: the guard parses the code inside the call in the process it already runs. No new process starts, and no file is written. Timing, measured on 21 runs of `hooks/guard.py` per command (not pinned): a median of 80 to 88 ms after this change, against 79 to 93 ms before it, so unchanged. A reading of one script is kept for the rest of the call, however many rules ask.

Kind: process
Home: hooks/guard_frozen.py
