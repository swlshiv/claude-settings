# Installers and the merge tool fall back to main when stable is missing

## The ruling

Orchestrator pick, not an owner ruling, recorded 2026-11-12 15:27 CST under R42 part 2. Installers and the merge tool run from `origin/stable` (decision `stable-branch`). When `origin/stable` is missing, they fall back to `origin/main` and print one WARN line.

State: live. The installers' fallback is `merge/install_from_main.sh` (pull request 2819, merged 2026-11-13): with no `origin/stable` the pin goes to local main and the run prints one WARN line. The stable mover is `.github/workflows/stable.yml` with `actions/stable-mover` (pull request 2793, merged 2026-11-13). The merge tool's code is `merge/launch.py`, which runs from `origin/stable` (decision `stable-branch`), and from `origin/main` with one WARN line when `origin/stable` is missing.

- One WARN line per run, not one per call.
- The owner may overturn this pick. It is not a ruling.

Reason: a repo with no `stable` branch yet would otherwise fail to install or merge.

Kind: process
Home: docs/plans/restart-plan.md
