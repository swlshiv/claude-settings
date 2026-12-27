# Only a reader grades most CI audit rules in a child

- **What.** The rule: Third-party actions are pinned by SHA, checkouts set persist-credentials false, no check is piped into tail or head, and each fetch-depth 0 names its reader, in every workflow and action. A breach that passes today: A child actions/build/action.yml with `uses: foo/bar@v3` or `run: lint | tail -1`. Another: A reading quotes one good workflow line while a second workflow breaks the row. Another: A `pass` reading with a real quoted line that does not answer the row passes strict.
- **Where.** hand:ci-action-pins, ci-checkout-creds, ci-pipe-exit, ci-fetch-depth; hand rows of ci-hygiene 'Audit a repo' and probes.md; hand rows in skills/compliance-check/probes.md and ci-hygiene 'Audit a repo'.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Point each grep at every tracked action.yml and at the scripts that workflows call. Also: Move the rows with a fixed YAML shape (token scope, pr-target, persist-credentials) into the ci probe. Also: Turn the rows a script can decide into probes, starting with waiter-loops, own-ports-data and ci-action-pins. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 41, 53, 95
