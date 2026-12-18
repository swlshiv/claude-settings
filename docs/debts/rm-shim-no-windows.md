# No rm shim on Windows

- **What.** No shim on Windows: install.sh skips bin/rm.
- **Where.** bin/rm.
- **Decision.** `rm-path-wrapper`, an rm shim on PATH, active only in Claude sessions.
- **Retire.** Not stated. The old line gave no fix.
