# A declared code narrowing on a ready pull request never passes its proof

- **What.** A `code` narrowing also drops `install_pr`, which the scope script sets from `code` on a ready pull request. The proof for `install_pr` needs each trailer step gated on `install_pr` in the step's own `if:`. The checks-install-checkout jobs gate on `install_pr` at job level only, so no step passes. The narrowing fails however true its trailer is.
- **Where.** `lint/test_scope_differential.py` (from #5084, the scope-differential tests PR): `runs_on_flag` reads the step's `if:` only, and `proof_problems` reports F3.
- **Decision.** `none`
- **Retire.** Closed when `lint/test_scope_differential.py` holds a case where a declared `code` narrowing on a ready pull request passes its proof, with the install jobs' job-level gate read.
