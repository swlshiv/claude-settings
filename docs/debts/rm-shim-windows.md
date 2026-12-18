# No rm shim on Windows, and bin/rm is posix only

- **What.** install.sh lands no rm shim on Windows, and bin/rm is posix only.
- **Where.** install.sh (its bin loop skips bin/rm on Windows); bin/rm.
- **Decision.** none.
- **Retire.** Not stated. The old line gave no fix.
