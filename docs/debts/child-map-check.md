# Strict does not run the map check of a child

- **What.** The rule: A repo with a plain-English map keeps it true to the code. A breach that passes today: A child has docs/map/ and no CI step that runs map-check.mjs; its map names deleted files.
- **Where.** rule tokens-read-map-first (mechanism 'Map check'); skill plain-english-map.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** New probe in lint/compliance_probes.py. With no tracked map.config.json: n/a. Else run `node skills/plain-english-map/scripts/map-check.mjs` from claude-settings with the child root as cwd, and take its exit code. Unknown when node or typescript is missing. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C8
