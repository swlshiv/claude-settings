# One generated page lists every hook, judge, mod and skill

## The ruling

`docs/catalog.md` lists every hook, judge, mod and skill. Each row says what the entry does and which model and effort it runs on (owner ask 2026-10-13 22:25 CDT). Skills are in scope too (owner add 2026-10-13 22:26 CDT). `lint/hook_catalog.py` generates the page. Nobody keeps it by hand.

- A skill's text is the `description` in its frontmatter.
- An inline command names no script. Its summary sits in `lint/hook_catalog_inline.json` under the key: the label, ` #`, and the first 8 hex digits of the SHA-256 of the command text (owner ruling, undated).
- The label is the event, then ` matcher=<m>` and ` if=<c>` when present.
- A changed command changes its key, so `--check` fails and names the new key until a person keys the reviewed summary to the new text.
- The cell cap is in `catalog-cells-never-cut`, catalog cells are never cut.
- Cost of `--check`, per run: at most three git starts for each concept page (a cat-file and an ls-tree for its records) plus one for each distinct commit the pages record (82 on this repo's 28 pages, measured 2026-12-01 at about 25 s on Windows). It writes no file and starts no process that outlives it. layout.json is opened at most once per process, and the record folders and each record's text at a commit are read at most once per run.

Kind: build
Plan: docs/decisions/hook-catalog-page.md#the-ruling (all)
Home: lint/hook_catalog.py
