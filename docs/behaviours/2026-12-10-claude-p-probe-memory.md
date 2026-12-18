# claude -p with a scratch CLAUDE.md: no marker line reported

## Claim

In two `claude -p` runs with Haiku and an empty plugin, the model reported no instruction line
that held the probe marker, though `probe\CLAUDE.md` held one and the scratch folder's CLAUDE.md imported it.

## Claude Code version

2.1.334.

## How measured

Measured on 2026-12-10 under the Haiku measurement probes grant (owner, 2026-12-04 23:12 CST).

1. Make a scratch folder under the Windows temp folder, `%TEMP%\<scratch folder>`.
2. In `probe\`, write a CLAUDE.md with one marker line.
3. In the scratch folder, write a CLAUDE.md that imports it: `@probe/CLAUDE.md`.
4. Make an empty plugin folder.
5. In the scratch folder, run `claude -p --model haiku --plugin-dir <empty plugin folder>`. Ask
   the model to list every instruction line that contains the marker. End the run within 2
   minutes.
6. Repeat step 5 once more.

Both runs answered `NONE` and `COUNT=0`. The exact prompt text was not recorded.

## Result

- measured: two `claude -p` runs with Haiku answered `NONE` and `COUNT=0`.
- unknown: why. The file may not load under `-p`, may not load from a temp-folder path, or may
  not load outside a git repo. None of these is tested.

## Unknown

- The cause, as above. Untested.
- Whether the same folder behaves the same outside a temp folder, or inside a git repo. Untested.
- This entry draws no inference about deduplication or `claudeMdExcludes`. The answer shows only
  that the model did not report the marker line.

## Home

None yet.
