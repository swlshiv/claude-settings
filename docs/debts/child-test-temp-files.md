# Strict asks no child how its tests clean up temp files

- **What.** The rule: Each test run writes temp files in its own run folder, removes it, and a test in each repo proves the sweep. A breach that passes today: A child test calls tempfile.mkdtemp() in the system temp folder and never removes it. Seen on 2026-12-26: degen-split native/DegenKit/Tests/DegenKitTests/BgHistoryTests.swift:23; degen-split native/DegenKit/Tests/DegenKitTests/ImageDecodeSpanTests.swift:41; degen-split native/DegenKit/Tests/DegenKitTests/ImageDecodeSpanTests.swift:95; degen-split native/DegenKit/Tests/DegenKitTests/PhoneFrontPausesHeavyTests.swift:34; degen-split native/DegenKit/Tests/DegenKitTests/PhoneRefreshSettingsWarmTests.swift:31; degen-split native/DegenKit/Tests/DegenKitTests/PhoneRestoreRemovalsTests.swift:11.
- **Where.** decision test-temp-standard.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** skills/compliance-check/probes.md, Verification: "Quote the run-folder helper and the test that proves it removes an old sibling and keeps a new one. Date each raw system-temp call in tests with git blame. One added after 2026-11-17 outside the helper is a gap." A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C7
