# No rm shim on Windows, and bin/rm is posix only

- **What.** install.sh lands no rm shim on Windows: it skips bin/rm there. bin/rm is posix only.
- **Where.** install.sh (the bin loop in `land_dir` skips bin/rm on Windows); bin/rm.
- **Decision.** `rm-path-wrapper`, an rm shim on PATH, active only in Claude sessions.
- **Retire.** Not stated. The old line gave no fix.
