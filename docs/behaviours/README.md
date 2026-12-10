# Claude Code behaviour: measured and read

This folder holds what we measured or read about how Claude Code behaves. Some of our rules,
hooks and decisions rely on these facts. The Claude Code docs are not always complete, and the
tool changes between versions. So each entry names what was measured, what the docs state, and
what the docs leave silent.

Test and record, with its date, anything the Claude Code docs are silent on.

This folder is a second home beside decision `trust-error-docs-silent` (the trust-error record,
filed as docs silent), because the owner asked for a home specific to Claude Code behaviour, with
date-and-name files.

The folder is not yet a registered record kind under decision `one-layout-every-repo` (the one
layout that places each kind of file in every repo). So the slug check does not hold its
32-character limit here. That limit is held by hand. Registering the folder in the record layout
is a held step.

The owner set this folder up on 2026-12-10 (10:2x CST; the exact minute is not recorded).

## File names

`YYYY-MM-DD-<slug>.md`

- The date is the day the fact was measured or read.
- The slug is lowercase letters, digits and hyphens. It is 32 characters or fewer and is never
  digits only.
- One file holds one question. Rule `git-one-record-per-question` (one record per question)
  applies.

## Entry form

Each entry has these six headings, in this order.

## Claim

One sentence. The behaviour the entry reports or tests.

## Claude Code version

The version measured, from `claude --version` on the same machine. Write `none` when no run was
made. The desktop app has its own version, so give it only when it is known.

## How measured

The exact command or steps. A docs read names the page and the date read.

## Result

One line per fact. Start each line with one of these words:

- `measured`: a run showed it.
- `docs say`: the Claude Code docs state it. Name the page.
- `docs silent`: the docs do not state it.
- `unknown`: no run or read settles it. Use this for a cause nobody has found.

## Unknown

What is still untested. Name each untested part.

## Home

The decision or record that relies on the entry. Name it by its id, with a plain gloss. Write
`none` when nothing relies on it.

## Rewrites

Rewrite an entry in place when a newer measure replaces it. Keep only what is true now, rule
`speak-rewrite-superseded-in-place` (rewrite superseded text in place). Keep the old date in the
text, and give each later measure its own date in the text. The file name keeps the first day
measured.
