# Strict reads no row for part of the iPhone standard

- **What.** The rule: An iOS app targets iOS 26, checks that generated tokens are current, uses Swift Testing, taps through one helper and renders every shipped size. A breach that passes today: Tokens.swift edited by hand with no tokens-check step in CI.
- **Where.** skill ios-apps, rows marked `by hand`, and Test shapes.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Give these rows a hand marker in probes.md, or an ios item each. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 84
