# A long prior-work search can miss the note that already holds the finding

- **What.** `bin/item-search --prior-work` counts a hit only when one line holds every query word, and its closest list is short. On 2026-12-17 the query `guard beat step timeout limit minutes debt record` gave 0 hits. Its closest records named two decisions (`ci-job-caps`, `hang-stop`) and not the note `guard-beat-suite-ci-time`, which already held the finding. A second debt for it was written on a branch. Claude meets this in normal work: it writes long queries before it files a record.
- **Where.** `lint/search_claims.py`: `_closest`, `closest_records`.
- **Decision.** `check-before-add` (search once and remold the home that exists).
- **Retire.** Closes when a `--prior-work` run with 0 hits lists a matching note among its closest entries: a case in `lint/test_item_search.py`, red first, runs a query with one word that no line of the note holds.

Seen: 2026-12-17 x1
