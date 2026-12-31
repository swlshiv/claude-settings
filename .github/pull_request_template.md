## Summary

<!-- What changed and why, in two or three lines. Name the step or debt it closes. -->

## Test plan

<!-- The checks you ran, each with its verdict. -->

<!--
Delete each line you do not use. Each line is for one named case:
- Retire-run: this PR closes a debt whose Retire names no runnable check, or one that cannot run here.
  The slug is the debt file's name without .md. The run URL is a green run on this PR's head or a later commit.
- Drops-lines: this PR removes lines from a path on purpose. The reason says why.
- Rules checked: a rule sentence and the record it cites changed apart. One line per record, the rule's own wording.
  `python3 lint/compliance_probes.py lines . --base origin/main` prints the lines this PR owes; paste them.
- Step: in a repo with a roadmap, each PR body carries one line or more, outside any comment, above the last paragraph.
  The ready step refuses a body without one (decision `stalled-steps`). The forms:
  `Step: <id> done: <check that proves it>` (add `covers #N` where PR N left the step's wait),
  `Step: <id> left <session, owner or trial>: <what remains>`, `Step: none: <why>`.
  A `lane/` branch writes `none` only as `Step: none: <id> in <owner>/<repo>`: a step of another repo, which closes by hand there.
Keep the other lines together as the last paragraph. Put nothing after them but the Claude Code attribution line.
A line with a real path and any reason excuses that path, so fill both parts or delete the line.
The untouched placeholders, `<path> -- <reason>` and `<slug> -- <run URL>`, name nothing real.
Comments and code blocks are not read.
Read as decision `debt-close-runs-retire` (the Retire-run line) and decision `silent-undo-check-design` (the Drops-lines line) say.
-->

Retire-run: <slug> -- <run URL>
Drops-lines: <path> -- <reason>
Rules checked: <record> — no change
