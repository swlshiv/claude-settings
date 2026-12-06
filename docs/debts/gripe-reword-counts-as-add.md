# Gripe reword counts as a new add

- **What.** The check-before-add guard takes a gripe's id as the words before the first colon of its bullet (`gripe_id` in `lint/search_claims.py`). On the live sheet, 145 of 154 gripe first lines are sentences, not short ids (the PR 4175 review's count). So rewording the text before the colon gives a new id. The guard refuses that gripe until it has a search and a `Check:` mark, though the gripe is not new. Also, ids such as `[needs plan] 01` repeat. A new gripe that reuses a removed gripe's truncated id matches the old id, so the guard reads it as a reword and passes it with no search.
- **Where.** `gripe_id` in `lint/search_claims.py` (~:549).
- **Decision.** `check-before-add` (a new gripe line needs the search and one of new, fits, or changes).
- **Harm.** A reworded gripe is refused for a search it does not need. A new gripe that reuses a removed id passes with no search.
- **Retire.** Closes when the id rule is fixed and `lint/test_item_search.py` has a case for each form: a reworded gripe, and a new gripe that reuses a removed truncated id.
