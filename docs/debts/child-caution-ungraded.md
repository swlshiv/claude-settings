# The caution listing of a child has no grade

- **What.** The compliance check lists the caution texts of a child for the owner to prune. The listing has no grade, so an old or doubled caution text never shows in a strict run.
- **Where.** `lint/layout.py caution`; skill `compliance-check`, line `Caution`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** A hand row quotes the listing and names each text that a shared rule already holds, or the table says why no row reads it. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: M4
