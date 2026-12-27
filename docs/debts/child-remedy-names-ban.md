# Strict reads no child refusal that names the forbidden target

- **What.** The rule: A printed refusal remedy never names the forbidden target (rule git-remedy-never-names-target). A breach that passes today: A child hook refuses a push to main and prints `run git push origin main --force-with-lease`.
- **Where.** hooks/test_guard.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a hand row, n/a allowed, for a child that has its own guards. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 68
