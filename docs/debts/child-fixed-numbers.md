# Strict reads no fixed number that stops a run in a child repo

- **What.** The rule: A run is stopped or cut only by an outsider's or the owner's number (outsider-fixed-numbers). A breach that passes today: Child code subprocess.run(cmd, timeout=30). Another: A child tool with `requests.get(url, timeout=30)`. Seen on 2026-12-26: Only if the rule binds children: home-912/tools/asc-certs.py:135; degen-deploy/ops/lan-check.py:21. Not settled: whether the rule binds a child repo in this form.
- **Where.** lint/find_time_pinned.py fixed-number; decision outsider-fixed-numbers; find_time_pinned fixed-number.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Ask whether the rule binds children; if it does, add a whole-tree strict row for fixed numbers. Also: Once child scope is ruled, run the fixed-number read over the child's whole tree for all languages. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 11, 89
