# Strict asks no child scanner for the string and comment traps

- **What.** The rule: A scanner reads source with a parser and is tested on the string and comment traps (rule building-scanner-respects-strings). A breach that passes today: A child lint strips comments with `re.sub(r'//.*', '', line)` and has no trap case. Seen on 2026-12-26: mailaudit test/native-key-state.test.mjs:28 strips //.*$ by replace, blind to strings. Its trap cases were not checked.
- **Where.** lint/test_scanner_traps.mjs.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a hand row that lists each scanner of the child with its trap tests. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 63
