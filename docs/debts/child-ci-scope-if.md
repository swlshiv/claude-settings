# Strict reads no CI step that a failed scope job turns off

- **What.** The rule: A CI step's scope `if:` also runs on non-PR events, and a failed detect job runs the check (skip only on an exact 'false'). The `ci` probe item `scope-flag` reads it. Unread: a script that the scope step calls, a value set through GITHUB_ENV, and a failed scope job that the rollup needs.
- **Where.** ci-hygiene steps 3, 16 and 19.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** class `ChildCiScopeFlag` in `lint/test_compliance_probes.py`

Holes: 38
