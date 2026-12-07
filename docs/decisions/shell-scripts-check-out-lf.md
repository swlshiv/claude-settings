# Text files check out with LF line endings

## The ruling

Owner, 2026-10-21: `.gitattributes` forces LF on checkout for every file under `bin/` and `githooks/`, every `*.sh`, and `skills/impeccable/scripts/impeccable`. `*.cmd` comes last and forces CRLF.

Owner, 10:34 CST Dec 7, 2026 (Q118, option g; typed in the Sim Manager's chat, relayed word for word; to the line that this record's old premise was stale he wrote "ah  then ya absolutely man"): the ruling now covers every text file. `* text=auto eol=lf` is the first `.gitattributes` line, so Git's text detection checks out LF for each file it reads as text, whatever the extension or the folder, on every platform, and the shell and folder lines below it stay. `*.cmd text eol=crlf` stays last and keeps CRLF. No `*.bat` is tracked.

- A CR breaks a shell script: `#!/bin/sh\r` names no interpreter, and each line ends in a stray `\r`. A data file breaks the same way when a shell reads it a line at a time: on a CRLF Windows checkout `hooks/guard-set.txt` gave each name a trailing CR, so `lint/check_guardset_lists.py` and the guardset4, guardset7 and guardset8 cases failed every name (measured 2026-12-07: the step fails alone in 100.7 s on a CRLF tree). `install.ps1` read as CRLF, so its here-string marker matched zero times.
- The first line sets the default and the later lines are kept as they were: a later `.gitattributes` line wins over an earlier one. `*.cmd` stays CRLF because `cmd.exe` reads batch files with CRLF, and a `.cmd` with LF can misread labels and `goto`. It comes last so it wins over `bin/**`.
- The folder rules cover new scripts without a new line. `githooks/**` crosses folders; `githooks/*` would not.

Why: on Windows, `core.autocrlf=true` checked out the pin's `bin/rm` with CRLF, and `install.sh` copied it into `~/.claude/bin` byte for byte (3,012 bytes, 79 CR). Protected by the Windows CI test in #558. It fails on any CR in a tracked `*.sh` file, or in a file whose `#!` line names `sh`, `bash` or `zsh`, directly or through `env`. It also fails when a landed `~/.claude/bin` entry is neither a link to the pin nor byte-equal to it. The 2026-10-21 ruling stopped at shell scripts because a rule for `*.py` and the rest would, it said, show over 100 files as modified in every Windows checkout. Measured 2026-12-07 with `git ls-files --eol`: the index holds LF for 3,556 of the 3,560 tracked paths and CRLF for none, so the rule changes no tracked file and a checkout shows nothing as modified; that premise was stale.

## Limits

- A checkout made before the rule keeps its CRLF files until it is checked out again. Each old checkout (the main checkout and `claude-settings-live` on the owner's PC) needs one re-checkout, the owner's act; a worktree made after this rule lands checks out LF.
- Windows CI on an LF checkout is unmeasured until this change's own Windows run.
- A binary file is untouched: `text=auto` leaves a file Git reads as binary as it is.

Kind: build
Plan: docs/decisions/shell-scripts-check-out-lf.md#the-ruling (all)
Home: .gitattributes
