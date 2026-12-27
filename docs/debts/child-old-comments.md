# Strict reads no comment that tells history in a child repo

- **What.** The rule: A comment says what and why, never history or review rounds (building-comments-say-why). A breach that passes today: An old child .py comment '# added after review', a new one in a .ps1 or .jsx file, or '# this used to retry'. Another: A comment older than the adoption of code-check: `# Round 2 review: this was 5 s before`. Another: An old `# round 2: changed after review` line, a YAML workflow comment that narrates a fix, or `# fixed in PR #42`. Another: An old `# changed after review round 2` comment, or any such comment in a .ps1 or workflow file. Seen on 2026-12-26: home-912/web/thermostat.test.js:30 and :460 ('rewritten after review round 1'); home-912/ios/HomeAppTests/tests/LiveActivityWritePlanScanTests.swift:18 ('round 1, review LOW').
- **Where.** lint/check_comment_narration.py; actions/code-check; rule building-comments-say-why; code-check comment check.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict row that runs the narration reader over whole tracked files, and add the missing languages. Also: Give the lint a whole-tree mode and run it as a strict group. Also: Give the check a whole-tree mode, add the missing languages, and call it from strict. Also: Add a whole-tree mode to the checker and run it in strict. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 4, 35, 61, 91
