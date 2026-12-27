# Strict reads no delete after a cd in a child's scripts

- **What.** The rule: A delete in a script names an absolute or quoted-variable path and never follows a cd, and a git write keeps its output. A breach that passes today: A child script with `cd "$OUT" && rm -rf *` or `git push -q >/dev/null 2>&1`. Seen on 2026-12-26: claude-settings: merge/install_from_main.sh:279 (git half); claude-settings: merge/install_from_main.sh:285 (git half); claude-settings: merge/install_from_main.sh:298 (git half).
- **Where.** rules shared-trees-delete-names-absolute-path, git-never-discard-output (guards rm-after-cd, silent-write).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Delete half only: call `rm_after_cd_hits` (hooks/guard_rm_var.py) after `strip_heredoc_bodies` (guard_core.py), on tracked shell scripts, Makefile recipe lines and `run:` blocks. Git half: no row, and record why scripts are exempt. `silent_write_hit` (hooks/guard_write.py) is mostly false alarms on scripts. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C15
