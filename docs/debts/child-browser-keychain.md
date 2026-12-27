# Strict reads no browser launch in a child's scripts

- **What.** The rule: A browser script launches Chromium with --use-mock-keychain and --password-store=basic. A breach that passes today: A tracked tools/render.mjs with a bare `chromium.launch()`. Seen on 2026-12-26: mailaudit-scope docs/design/shots/panel-paper-fill/capture.mjs:31; mailaudit-scope extension/build-icons.mjs:25; mailaudit-scope test/screens.mjs:3115.
- **Where.** decision render-browser-no-keychain; guard browser-keychain.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** A `scripts` group calls `file_hits` of `hooks/guard_browser.py` over each tracked JS, TS and Python script, with the text of its relative imports added and shell files left out. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C9
