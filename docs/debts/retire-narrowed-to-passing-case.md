# A debt's Retire can be narrowed to a case that already passes

- **What.** A pull request can rewrite a debt's `Retire` to name a test case that already passes on main. The debt then reads as closable with the defect still there. It happened on PR 4690, caught by hand before it queued.
- **Where.** `lint/check_debt_retire.py`: it reads a rewritten `Retire` and does not run the named case against the base.
- **Decision.** `debt-close-runs-retire` (closing a debt runs its Retire).
- **Retire.** A case in `lint/test_check_debt_retire.py` shows that a rewritten `Retire` naming a case that passes on the base is refused.
