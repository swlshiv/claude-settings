# Strict reads no cite of a child's file that is gone for good

- **What.** The rule: No tracked Markdown line names a file or Python name that is gone (stale-cites-at-merge). A breach that passes today: A child README that cites src/old.py, deleted with no new place, or moved with no rename git can see into a folder of another name. Another: A child doc names a Python function that its file no longer binds.
- **Where.** lint/compliance_probes.py (probe_stale_cites); lint/stale_cites.py (scan_tree).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** The `stale-cites` group counts each breach above, with a case in `lint/test_compliance_probes.py` that shows it red, and still passes a record that says a file is gone.

Holes: 6, 49
