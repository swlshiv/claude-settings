# Strict misses some cites of a child's file or heading that is gone

- **What.** The rule: No tracked Markdown line names a file or Python name that is gone (stale-cites-at-merge). Breaches that pass today. A file renamed to a new name, or moved, with so much new text that git sees no rename. A renamed heading that a cite names by `#anchor`. A moved top folder: a cite whose first folder is no longer tracked is not read. A file deleted with no new place. A file moved to notes.md or README.md. A move in two commits where two files share the name. A Python name that its file no longer binds.
- **Where.** lint/compliance_probes.py (probe_stale_cites); lint/stale_cites.py (scan_tree).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** The `stale-cites` group counts each breach above, with a case in `lint/test_compliance_probes.py` that shows it red, and still passes a record that says a file is gone.

Holes: 6, 49
