# Strict reads three one-sense old names on added lines only

- **What.** The rule: Use the one glossary name in code; never a retired 'not' name (speak-one-name-per-thing). Strict reads the `Retired names` table over a child's whole tree, in code files and rule files. It still reads `owner word`, `waiting page` and `handover` on added lines only. A breach that passes today: a child file hooks/handover_note.py that is on main already. No one reads the everyday words in a child's records and rule files. Seen on 2026-12-26: two of home's records use the retired name of an owner's grant. Also passes: an old name in a README, or in a code file of a tool's copy such as `.claude/skills/`. A retired name that runs on with a hyphen passes. Still counts, though it should not: a quoted ruling whose cite stands on the line above, and a test that asserts an old name is absent and has no `glossary-ok`.
- **Where.** strict group words (lint/compliance_probes.py probe_words); lint/check_glossary.py; skills/compliance-check/probes.md, the hand rows.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Read the whole tree for `owner word`, `waiting page` and `handover` too. The everyday words stay on added lines: read over the whole tree, they gave 2165 lines in four repos on 2026-12-26, nearly all in another sense (a postage stamp, AdBlock, a thread gate). A hand row reads them in records and rule files. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 2, 22, 56
