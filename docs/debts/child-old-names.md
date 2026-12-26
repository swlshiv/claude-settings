# Strict reads a child's retired names on added lines only

- **What.** The rule: Use the one glossary name in code; never a retired 'not' name (speak-one-name-per-thing). A breach that passes today: A child file hooks/handover_note.py already on main ('handover' is a 'not' name in GLOSSARY.md:36, read in the worktree copy) passes words as 'in shape'. Another: A child CLAUDE.md says `override pass`, or a child script names `merge_gate`. Another: A retired name already on the child's main, as an identifier or in a README. Seen on 2026-12-26: Retired name 'gate', by word match (sense not judged): home-912/addon/adlist-publish/tests/test_run_sh.py:293; mailaudit-duo/extension/core.mjs:6; path degen-deploy/tests/server/test_tg_bookmark_delete_gate.py. home-912/records/smart-home-design.md:3 and home-912/records/ha-mcp.md:38 use the retired name "owner's word".
- **Where.** lint/check_glossary.py; strict group words; lint/check_retired_names.py; GLOSSARY.md table `Retired names`; probe words (lint/compliance_probes.py probe_words).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Read the whole tree for the names that have one sense only: the `Retired names` table, `owner word`, `waiting page` and `handover`. The everyday words stay on added lines: read over the whole tree, they gave 2165 lines in four repos on 2026-12-26, nearly all in another sense (a postage stamp, AdBlock, a thread gate). A hand row reads them in records and rule files. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 2, 22, 56
