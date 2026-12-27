# The rules lines helper prints nothing for a change that is not committed

- **What.** `python3 lint/compliance_probes.py lines . --base origin/main` prints the `Rules checked:` lines that a pull request text needs. It reads commits only. With a changed rule file that is not committed, it prints nothing and exits 0. That reads as "no line is needed".
- **Where.** `main_lines` in `lint/compliance_probes.py`.
- **Decision.** `strict-run` (what a strict run checks).
- **Harm.** Incident 20:54 CST Dec 26, 2026, pull request 5979: a session ran it before the commit, opened the pull request with no line, and the first draft run was red.
- **Retire.** With a changed rule file that is not committed, the helper prints a line that says so and exits non-zero. Class `LinesUncommitted` in `lint/test_compliance_probes.py` shows the breach red.
