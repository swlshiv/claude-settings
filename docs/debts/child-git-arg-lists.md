# Strict reads no git call that grows with a child repo

- **What.** The rule: A git call's argument list must not grow with the repo (shared-savings-every-surface, ruling 1c). A breach that passes today: A child scripts/x.py running ['git','log',*heads]. Not settled: whether the rule binds a child repo in this form.
- **Where.** lint/check_git_arg_lists.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict row with --root <child> that reads every tracked Python file. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 14
