# Two open pull requests that rebuild one concept page refuse each other

- **What.** Two open pull requests that each rebuild the same concept page refuse each other at `--ready`. On 2026-12-17, pull request 4965 was refused against pull requests 4958 and 4973. All three touched `docs/concepts/guards.md`, and the conflict sat only inside the page's generated block. The cost of a two-pull-request run is unmeasured.
- **Where.** `merge/merge.py`: `clash_verdict` runs a cross measure against every other open pull request. The skip of generated pages in the same file covers the records page and the catalog only. Its docstring says a concept page is never skipped, because its hand text outside the generated block is real.
- **Decision.** `records-index-at-merge` (the records index is built at merge, and concept pages follow it).
- **Retire.** Closed when two open pull requests that each rebuild the same concept page both pass `--ready`, shown by a test. The test file is `merge/test_merge.py`. The case is not written yet.

Seen: 2026-12-17 x2
