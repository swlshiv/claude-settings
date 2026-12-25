# A bare `$NAME:` that zsh reads as a modifier is refused

## The question

In a zsh session, should a command that holds an unbraced `$NAME:` before a modifier letter run?

## The ruling

No. Guard rule `zsh-var-modifier` in `hooks/guard_zsh_var.py` refuses it and prints the braced form of each word. A deliberate modifier goes inside the braces, as in `${file:t}`.

## The mistake and the harm

Mistake: a command writes `$NAME:` before a letter, and zsh reads the letter as a modifier. `V=refs/heads/x; echo $V:refs/y` prints `refs/heads/xefs/y`.

Incident: on 2026-12-23 this broke three commands, a git push refspec and a `merge --fix-check` argument among them. The tools refused each one. In the Degen repo the same form let a branch delete run after its archive push failed, and six branches went with no copy (decision `archive-then-delete-join`).

Harm: the word that runs is not the word that was typed.

## What it reads

- The session's shell is `CLAUDE_CODE_SHELL`, else `SHELL`. A PowerShell call is never zsh.
- A typed command and each substitution in it, double-quoted text included.
- The modifier letters are `a c e h l q r s t u A P Q`, and `f`, `g` or `w` before one of them. `hooks/test_guard_zsh_var.py` holds the measurement.

## What it passes

Single quotes, `$'...'`, an escaped `$`, a comment, `${NAME}:`, a colon before any other character, and a call that an owner override lifts.

## Named limits

- Not read: the plain text of a heredoc body, although zsh expands a bare `$NAME:` there under an unquoted delimiter. A `$( )` or backtick substitution in that body is read.
- A delimiter quoted only after its first character, such as `E'OF'`, counts as unquoted, so a substitution in its body is read although zsh leaves it as it is (`heredoc_delimiter`).
- Not read: the script of `bash -c`, `zsh -c` or `eval`, inline `python -c` code, and script files.
- Not read: the delimiter forms of `F` and `W`.

## Cost

It runs inside the guard process on each typed shell call. It starts no process, reads no file and writes none, except the guard's usual log line on a refusal. A command with no `$` followed later by `:` returns at once.

Kind: process
Home: hooks/guard_zsh_var.py
