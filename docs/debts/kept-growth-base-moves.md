# The KEPT growth check compares with main's tip, not the merge base

- **What.** The `Kept growth suite` step reads `origin/$BASE_REF`, main's tip, as the base of the KEPT growth check. Once main drops a KEPT pair, every branch cut before that drop reads the pair as added and fails with no defect. Measured: batch-ci-top5 (head 795f243bbd5, merge base 37f25f750c) fails with `--base origin/main` on `hooks/sendmessage_state.py` pairs, and passes with `--base 37f25f750c`. Local macOS runs fail the same way on `lint/check_artifact_cites.py` pairs, which main dropped in 6703863e58. PR 5078's CI went red the same way (relayed, log not read). CI runs the merge commit, so it passes once main holds the drop.
- **Where.** `lint/test_ruled_store.py`: `growth_check`. `.github/workflows/checks.yml`: step `Kept growth suite` (`BASE_REF`).
- **Decision.** `none`
- **Retire.** Closed when `lint/test_ruled_store.py` holds a case where a branch cut before a KEPT drop on main passes, read against its merge base.

Seen: 2026-12-19 x2
