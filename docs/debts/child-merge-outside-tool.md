# Strict reads no merge outside the merge tool in a child's files

- **What.** The rule: No workflow or script arms auto-merge or merges a PR outside the merge tool. A breach that passes today: A step `uses: peter-evans/enable-pull-request-automerge@<sha>`. Seen on 2026-12-26: iosad-218/.github/workflows/pin-bump.yml:48 `gh pr merge` (the row's grep does find this one).
- **Where.** hand:main-by-pr (probes.md:41).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add third-party auto-merge actions and `mergePullRequest` to the grep. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 52
