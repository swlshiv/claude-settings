# Strict misses some deletes after a cd, and silent git writes, in a child's scripts

- **What.** The rule: A delete in a script names an absolute or quoted-variable path and never follows a cd, and a git write keeps its output. Breaches that pass today: a child script with `cd "$OUT" && git clean -fdx` (a delete by git); `cd x && make` with `rm -rf out` on the next line, in a workflow or action `run:` block or in a script under `set -e`, since `-e` does not stop on that failed cd; a `run:` block that turns `-e` off; `git push -q >/dev/null 2>&1`. Seen on 2026-12-26: claude-settings: merge/install_from_main.sh:279 (git write); claude-settings: merge/install_from_main.sh:285 (git write); claude-settings: merge/install_from_main.sh:298 (git write).
- **Where.** rules shared-trees-delete-names-absolute-path, git-never-discard-output (guards rm-after-cd, silent-write).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** `delete_after_cd` (lint/compliance_probes.py) names a delete by git (`git clean`, `git rm -r`) after a cd, and a relative delete after a `cd` whose failure `-e` does not stop, in scripts and in `run:` blocks. Silent git write: no row, and record why scripts are exempt. `silent_write_hit` (hooks/guard_write.py) is mostly false alarms on scripts. A case in `lint/test_compliance_probes.py` shows each breach red.

Holes: C15
