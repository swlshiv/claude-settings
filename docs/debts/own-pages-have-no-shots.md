# Our own pages have no screenshot config

- **What.** `python3 lint/compliance_probes.py design .` gives 4 gaps and 1 partial on claude-settings: no `.claude/shoot.json` (screens, sizes and themes named), no shared `shoot` command (partial: a command of our own), and no token file. So the waiting page, the map page and the roadmap block are checked at no named size or theme. The `parent` run leaves out these five items of `design` for this; its `ui copy` item runs.
- **Where.** `PARENT_ITEM_SKIPS` in lint/compliance_probes.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add `.claude/shoot.json` and a token file for our own pages, then take `design` out of `PARENT_ITEM_SKIPS`.
