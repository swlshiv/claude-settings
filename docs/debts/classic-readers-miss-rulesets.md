# Classic-only readers read a ruleset as no protection

**What.** Three prose and audit readers looked only at classic branch protection, so a repo whose `main` has a ruleset and no classic protection read as unprotected. All three texts now read the ruleset first. No test holds them there, so an edit can bring the old read back.

**Where.** `skills/ci-hygiene/SKILL.md` (audit item 3); `skills/compliance-check/probes.md` (the Git row, hand row `branch-protection`); `actions/stamp/README.md` (`merge.requiredChecks`, item 3). The `pinned_required` docstring in `hooks/guard_merge.py` is wording only: the guard's batch read already goes through `protection_names` to `ruleset_names` (`merge/merge_host.py`).

**Decision.** `main-branch-protection` (owner ruling r moves `main` to a ruleset, and the merge tool reads the ruleset first).

**Retire.** Write `test_ruleset_readers.py`: there is no such file yet. It fails while any of the three sites names classic protection without the ruleset before it, and passes on today's text. The `hooks/guard_merge.py` docstring needs wording only.
