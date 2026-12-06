# The guard reads the code inside python3 -c and node -e, and a call with a single-quoted body runs with no prompt

## Ruling

Owner, 2026-12-03 09:36 CST, item fb-0936-1, option a, "approved": build the guard fix first, so the guard reads the code inside `python3 -c` and `node -e`. Then allow both, in one pull request. The pull request merges only on the owner's typed yes.

Owner, 2026-12-03 12:19 CST, M3 option a, "approved" (relayed by the Windows session, mail 4be03b4b4e4e): fix the three misreads of the node reader with a real tokenizer pass, then review, then ask his yes. The three misreads: a call after a `//` comment, a call inside a `/* */` comment, and a printed multi-line template.

Owner, 2026-12-03 14:39 CST, M5 option b, "approved" (relayed by the Windows session, mail 4e19f3e2c4c0): teach the guard three more forms first, then ship the allow entries in the no-space form. The three forms: a node command held in a variable, a node recursive file delete, and a python `os.exec*` or `os.spawn*` call.

Owner, 16:56 CST Dec 3, typed in the Mac lane's chat: "yes approved". This is his merge yes for PR 4211 after the round 2 fix check. It covers that merge only: on a fix check PASS and green CI, with the merge tool.

Two entries in `settings.json` `permissions.allow`:

- `Bash(python3 -c '*)`
- `Bash(node -e '*)`

The allow skips the prompt for a call whose text starts with the program, the flag and the opening quote. It does not skip the guard. Every command still runs through `hooks/guard.py` first.

## What the guard reads

Before this change the shell lines inside the code of a `-c` or `-e` call went to no rule: `python3 -c 'import os; os.system("pkill -f node")'` was allowed, and the typed `pkill -f node` is refused. Now `inline_code_lines` (`hooks/guard_frozen.py`) reads each such call, and `judge_inline_lines` (`hooks/guard.py`) judges each line it gives as a command of its own. `judge_shell` runs every rule that reads a typed command over the line, the family `shell_hit` hooks too, so a rule added later reads inline code with no change here. A `bash -c` or `sh -c` around the call is read, and so is a `python -c` or `node -e` call held inside a line, three levels deep (a fourth level refuses the call under `guard-crash`). `judge_inline_calls` does the same for two rules `judge` runs on the whole call outside `judge_shell`: other-checkout and session-home. A rule that reads the call's own fields (`timeout`, `run_in_background`, `description`) reads them as the typed call holds them, so a line is judged with the call's timeout. Seven rules judge the typed call and not its lines. Four read no command text: worktree-home (the folder the call runs in), the override veto (`never_lifted`), handoff-unread and compaction-audit (the session's state). Three read the command and are not routed: the simulator boot rules, agent-tree-scratch and scratchpad-owner. They run in one block of `judge` after `judge_shell`, and the mutant rows of `hooks/mutate_guard.py` anchor that block's text, so a second block would copy it. They judge the typed text of the call, as before.

- Python is read with `ast`. A shell call (`os.system`, `os.popen`, `subprocess.*`, `asyncio` subprocess calls) gives the string it takes, or its argv list joined as words. `shutil.rmtree`, `os.remove`, `Path.unlink` and the like give `rm` lines, and `os.kill` of a literal pid gives `kill`. An `os.exec*` or `os.spawn*` call gives its argv as one command: `os.execvp("pkill", ["pkill","-f","node"])` reads as `pkill -f node`, as typed, and an argv of `sh -c "<s>"` (or bash, zsh, dash, ksh) also gives `<s>` as a line of its own. Code that does not parse gives no line, since python runs none of it.
- Node is read with one pass of the lexer that `mask_script` already holds (`js_views` in `hooks/guard_mask_script.py`). A call is found only in code: outside comments, outside regex literals, and outside the text of strings and templates. The code inside a template's `${}` is code. The string a call takes is still the command judged. `child_process` is read from `require`, a destructured `require` (renames too), and ES default, namespace and named imports.
- `node -e` holds `fs`, `os` and `child_process` as globals, so they are read as modules with no `require`: `child_process.execSync("pkill -f node")` reads as `pkill -f node`, and `fs.rmSync(os.homedir(), {recursive:true})` as `rm -rf ~`. A call that only reads, as `fs.existsSync("x")`, gives no line.
- The home read from the environment is `$HOME`, as typed: `process.env.HOME` and `process.env["HOME"]` in node, `os.environ["HOME"]` and `os.environ.get("HOME")` in python (through the names the imports bind). `rm -rf $HOME` is refused. Any other environment name stays `$unread`.
- A node name bound once to a string literal (`const|let|var cmd = "pkill -f node"; ...execSync(cmd)`) is that string, as in python. A name declared twice or assigned again resolves to nothing.
- A node recursive delete gives `rm -rf <path>`: `fs.rmSync`, `fs.rmdirSync`, `fs.promises.rm` and `fs.promises.rmdir`, with `recursive` in the options and no `recursive: false`, on the module read as `require("fs")`, a name bound to it, an `import`, or a destructured member. The path is a literal or a bound literal as it stands; `os.homedir()` (the same forms) is `~`; anything else is `$unread`. The rules that read a typed `rm -rf` judge the line: `rm -rf ~` and `rm -rf /` are refused, `rm -rf /tmp/x` and `rm -rf x` are not.
- A file read gives `cat <path>` when the path is known: python `open(path)` with no write mode and `Path(path).read_text()` or `.read_bytes()`, node `fs.readFileSync`, `fs.readFile` and `fs.createReadStream` (the module read as the delete forms read it). `open(".env").read()` reads as `cat .env` and is refused under `env-file`; `open("README.md")` reads as `cat README.md` and is allowed.
- `Path.home()` (and `pathlib.Path.home()`) is `~`, as `os.path.expanduser("~")` is, so `shutil.rmtree(pathlib.Path.home())` reads as `rm -rf ~`. A python name bound once to a literal, an f-string, a `+` join, a `%` or `.format` fill, a list or the home is that value; a name that `+=` changes is no value. A node name declared once to strings, templates and names joined with `+` is that text: a pkill text joined with a name, then run, reads as `pkill -f $unread`.
- A part of a call it cannot tell (a name, `sys.argv`, an f-string field, a `+` join with a name, a `${}` field) is written as `$unread`, so `os.system(f"pkill -f {p}")` reads as `pkill -f $unread`, the line the rules already read for `pkill -f $NAME`.
- An error of the reader itself is a crash: the guard refuses the call under `guard-crash`. Only a failed parse reads as "does not parse".

## Known gaps

Each of these gives no line, so no rule judges the call. Before the allow, main asked about every `python3 -c` and `node -e` call; with the allow, a call that holds one of these runs with no prompt. The typed command that each one hides, such as `pkill -f node`, is refused; the pipe to a shell is the one exception, and its bullet says so. Each code form below was probed on 2026-12-03 with `hooks/probe.py` and read `allow`.

- A destructured `require` with a spread: `const {execSync, ...rest} = require("child_process")`.
- `require(m)` where `m` holds the module name.
- A bound call name used as a value, not called: `const {execSync} = require("child_process"); const f = execSync; f("pkill -f node")`. The same in python for a whole command held in a name that the script binds twice, changes with `+=`, or binds to a call it cannot tell (`c = build()`): `os.system(c)`. A name bound once to a literal, an f-string, a `+` join, a `%` or `.format` fill or a list resolves and is judged, each part it cannot tell as `$unread`. A node name bound once by `const|let|var` to strings, templates and names joined with `+` resolves the same way.
- A line whose first word is a part it cannot tell: `$unread -f node`. The program is unknown, so no rule judges the line.
- A comma-chained declaration: `const a = 1, {execSync} = require("child_process")`.
- A dynamic `import("child_process")`.
- Code reached another way: `eval`, `exec`, `__import__`. (An import inside a function is read: probed 2026-12-03, refused.)
- A call of the three forms the guard reads (a held name, a node delete, an `os.exec*` call) that it cannot tell: a name declared twice, a node delete with no `recursive` option or with the options held in a name, a node delete through a name bound another way, `os.posix_spawn`, and an argv held in a name that is not bound once to a list.
- The home read another way than the four forms above: `os.getenv("HOME")` in python, a `${process.env.HOME}` field of a template in node. It reads `$unread`, and the typed `rm -rf $HOME` is refused. Probed 2026-12-03 for `os.getenv`.
- A name bound once to a text and then bound again by a form the reader does not count: a `for` target, a `with ... as` name or a function argument. `c = "ls"`, then `for c in ["pkill -f node"]: os.system(c)` reads as `ls` and is allowed (probed 2026-12-03). The same hole held for a literal before this change.
- A form that the three rules not routed to the lines (the simulator boot rules, agent-tree-scratch, scratchpad-owner) would refuse when typed, and the typed text of the call does not show: a path or a program name that the code builds. They read the call outside `judge_shell`, so the lines of the code never reach them. A boot written whole in a string, `os.system("xcrun simctl boot <device>")`, is still refused, since the boot rule reads the call's text with the string in it (probed 2026-12-03).
- The pipe to a shell: `python3 -c 'print("pkill -f node")' | sh`. The code prints text that `sh` runs, and no line of the code is a command. The typed `echo 'pkill -f node' | sh` is allowed too (probed 2026-12-03).

These run with no prompt as well, but the typed form is not refused either, so the allow adds no act the guard stops when typed: a network send (`requests.post(...)`, typed `curl -X POST`), a delete of a path held in a name the script binds to no literal (the line reads `rm -rf $unread`, and typed `rm -rf $NAME` is allowed), a file read whose path holds a part the reader cannot tell (`open(sys.argv[1])`, `Path(p).open()`, `os.open`, `fs.openSync`; the line would be `cat $unread`, and typed `cat $NAME` is allowed), and a delete under the home that `Path.home() / ".ssh"` or `.joinpath(...)` builds (only the home itself reads as `~`; typed `rm -rf ~/.ssh` is allowed). Each was probed on 2026-12-03.

`hooks/guard_frozen.py` `_js_hit` still reads node writes to test and protected paths with patterns. It has the same kind of misread and is not changed here.

## The allow rule

Never covers `python`, `python3.12` or another spelling of the program, `node --eval`, `node -p`, `node --input-type=module -e`, a body in double quotes, an environment variable before the program, or any other act.

The entries have no space before the trailing `*`. The space before a trailing `*` is part of the rule (Claude Code's permissions page, https://code.claude.com/docs/en/permissions, read 2026-12-03: "`Bash(ls *)` requires a space after `ls`, so `lsof` doesn't match. `Bash(ls*)` has no space, so it matches `lsof` too."). The body of an inline call follows the opening quote with no space, so the earlier entries `Bash(python3 -c ' *)` and `Bash(node -e ' *)` would not match `python3 -c 'import os'`. `lint/test_settings_matcher.py` `PermissionsAllow` pins the two no-space entries and no other `python` or `node` entry.

The rule matcher is not measured. The repo holds no matcher for permission rules, and the harness is the only reader of `permissions.allow`. That a no-space `*` matches `python3 -c 'import os'` and a command chained after the body is unmeasured here; the page above is the only source read. The guard does not depend on the answer: a chained command is judged by the guard whatever the allow says. Measured with `hooks/probe.py` on this branch (2026-12-03), each of these is refused with the rule its typed form gets:

- `python3 -c 'print(1)' ; rm -rf ~`, `&&` and a newline in place of `;`: `destructive-delete`.
- `node -e 'console.log(1)' ; rm -rf ~`: `destructive-delete`.
- `python3 -c 'print(1)' ; pkill -f node` and the `node -e` form with `&&`: `machine-wide-kill`.
- `python3 -c 'import os; os.system("rm -rf ~")'` and `node -e 'require("child_process").execSync("pkill -f node")'`: `destructive-delete` and `machine-wide-kill`.

Why this option: the guard decides whether an inline call is safe, so the prompt added no check the guard lacks. Allowing before the guard read the code would have let a `pkill` through that the typed form never gets.

Cost: the guard parses the code inside the call in the process it already runs. No new process starts, and no file is written. Each shell line the code gives costs an extra pass of the rules in that process (`judge_inline_lines`), not pinned by a test, so a call whose code gives no line pays no more than the read. A file read gives a line (`cat <path>`), so a call that only reads a file pays that pass too, not pinned. Timing, measured 2026-12-03 on Darwin 27.3.0 arm64 (Mac), 21 runs of `hooks/guard.py` per command after one warm-up, each tree exported with `git archive` (not pinned, one host, and the host was loaded: load average 16 to 19 from other agents, so the spread is wide): main (2b30960310) against this branch's code (6058439b9c), median, min to max, two passes. `node -e 'console.log(JSON.parse(require("fs").readFileSync("package.json","utf8")).version)'` (its read gives `cat package.json`): 344 ms (269 to 399) against 374 ms (300 to 444), then 410 ms (287 to 1007) against 458 ms (366 to 1408). `python3 -c 'import os; print(os.getcwd())'` (no line): 325 ms (271 to 364) against 376 ms (344 to 468), then 376 ms (332 to 418) against 367 ms (330 to 392). `python3 -c 'print(open("README.md").read())'` (gives `cat README.md`): 402 ms (316 to 655) against 488 ms (405 to 635), then 633 ms (419 to 1947) against 392 ms (341 to 1280). The node call costs about 30 to 50 ms more, which is that extra pass; the python commands are within the spread of the host's load. No command that runs a delete or a held name was timed. A reading of one script is kept for the rest of the call, however many rules ask.

Kind: process
Home: hooks/guard_frozen.py
