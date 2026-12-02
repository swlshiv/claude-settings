# In a cloud session the drop check's repo-names read is refused, so no merged `#N` leaves a handoff

- **What.** `repo_names` reads the owner's repo names with `gh repo list OWNER --limit 1000 --json name`, which is a GraphQL read. The cloud refuses GraphQL (route row `graphql-gh-api-cloud` in `hooks/route_rows.json`), so in a cloud session the read returns None. A `#N` then stays UNKNOWN and stays in the handoff. The check fails safe, but the owner's ruling (17:19 CST Nov 26, 2026: merged or closed ids may leave) is inert there.
- **Measured.** Not for `gh repo list`. The route row measures `gh api graphql` only (HTTP 403). The cloud refusal of `gh repo list` is inferred from its GraphQL read: unmeasured.
- **Where.** `repo_names` in `hooks/reread_check.py`, called by `gather_proofs` beside the PR reads.
- **Decision.** `precompact-handoff`, rule 4 (drop proofs).
- **Retire.** Read the owner's repo names by REST (`gh api --paginate users/OWNER/repos`, or `orgs/OWNER/repos` for an org), and add a case to `hooks/test_handoff_wave2.py` that a dropped merged `#N` is freed when the names read succeeds. Paginate: a list cut short would free an id that names another repo.

Seen: 2026-12-02 x1
