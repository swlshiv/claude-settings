# Text files check out with LF line endings

## The ruling

Owner, 10:34 CST Dec 7, 2026 (question 118 on the Sim Manager's list, option g, which keeps `*.cmd` and `*.bat` CRLF; typed in the Sim Manager's chat, relayed word for word; "oh is this only a positive with no negatives? if so, approved?", then, told that the old record's premise was stale, "ah  then ya absolutely man"; 10:44 CST, on the one re-checkout each old checkout needs: "that's completely fine isn't it? that's a one time thing, just do so"; 11:20 CST, question 119, to merging it with the PR and record saying only what LF fixes: "approved"): every text file except `*.cmd` and `*.bat` checks out with LF on every platform. `.gitattributes` holds `* text=auto eol=lf` as its first line, so Git's text detection sets LF for each file it reads as text, whatever the extension or the folder. The folder and shell lines after it stay (`bin/**`, `githooks/**`, `*.sh`, `skills/impeccable/scripts/impeccable`), and `*.cmd` and `*.bat` come last and force CRLF. No `*.bat` is tracked.

- A CR breaks a shell script: `#!/bin/sh\r` names no interpreter, and each line ends in a stray `\r`. A data file breaks the same way when a shell reads it line by line, and a text match on a multi-line marker misses a CRLF file.
- `*.cmd` and `*.bat` stay CRLF. `cmd.exe` reads batch files with CRLF, and a batch file with LF can misread labels and `goto`. They come last so they win over `bin/**` and the first line.
- The folder rules cover new scripts without a new line. `githooks/**` crosses folders; `githooks/*` would not.

Why: on Windows, `core.autocrlf=true` checked out the pin's `bin/rm` with CRLF, and `install.sh` copied it into `~/.claude/bin` byte for byte (3,012 bytes, 79 CR). Protected by the Windows CI test in #558. It fails on any CR in a tracked `*.sh` file, or in a file whose `#!` line names `sh`, `bash` or `zsh`, directly or through `env`. It also fails when a landed `~/.claude/bin` entry is neither a link to the pin nor byte-equal to it. The first ruling, 2026-10-21, stopped at shell scripts because a rule for the rest would, it said, show over 100 files as modified in every Windows checkout. Measured 2026-12-07 with `git ls-files --eol` on origin/main: the index holds LF for 3,558 of 3,561 paths and CRLF for none (the other three are a symlink, a binary and a file with no line ending), so the rule rewrites no tracked file's bytes in the index; that premise was stale. Measured on a Windows PC with `core.autocrlf=true`, in a fresh clone of the change: `lint/test_check_guardset_lists.py` fails 6 cases on a CRLF tree and 3 in the LF clone; the three that LF fixes read `install.ps1`, whose here-string marker matched zero times on CRLF. Those three cases were deleted with install.ps1's old body. LF does not fix `guardset4`, `guardset7` and `guardset8` of `lint/check_guardset_lists.py`: they fail on a CR that Python writes into a shell pipe on Windows (step `win-guardset-module-cr`, asked of Triage).

## Limits

- A checkout made before the rule keeps its CRLF files until it is checked out again. Each old checkout, the main checkout and `claude-settings-live` among them, needs one re-checkout. The Sim Manager's session makes it, on the owner's 10:44 CST words above; a worktree made after the rule lands checks out LF.
- Windows CI on an LF checkout is unmeasured until this change's own Windows run.
- A binary file is untouched: `text=auto` leaves a file Git reads as binary as it is.

Kind: build
Plan: docs/decisions/shell-scripts-check-out-lf.md#the-ruling (all)
Home: .gitattributes
