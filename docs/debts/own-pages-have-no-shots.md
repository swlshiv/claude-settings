# Our own pages have no screenshot config

- **What.** The `design` group of `lint/compliance_probes.py` gives 5 gaps on claude-settings: no `.claude/shoot.json` (screens, sizes and themes named), no shared `shoot` command, and no token file. So the waiting page, the map page and the roadmap block are checked at no named size or theme. The `parent` run skips `design` for this.
- **Where.** `PARENT_SKIPS` in lint/compliance_probes.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add `.claude/shoot.json` and a token file for our own pages, then take `design` out of `PARENT_SKIPS`.
