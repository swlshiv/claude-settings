# Strict reads part of a child's screen text

- **What.** The rule: App screen text has no STE error. A breach that passes today: A child adds `src/**` to .ste-lint-exclude, or builds its UI text in plain .js, and `ui copy` reads pass or n/a. Seen on 2026-12-26: ios-adblock chrome/src/zap-picker.js:307 sets screen text in .js that no reader sees (not shown to be an STE error). No clone has .ste.json. degen's .ste-lint-exclude transfer/ hides no screen file.
- **Where.** lint/ste_lint.py and lint/ui_suffixes.py, read by probe:design item `ui copy`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Make strict count a child's ungranted .ste-lint-exclude entry, .ste disable and ste-disable comment as a miss, then add a reader for .js/.ts screen strings. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 15
