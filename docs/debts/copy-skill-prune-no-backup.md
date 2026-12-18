# Copy-mode installs may prune an owner's file in a skill

- **What.** In copy mode, install.sh's land_refresh removes paths under a copied folder that the shipped copy lacks, and a repeat copy run takes no backup. The copy-mode refresh and the copy-to-link swap also delete an owner's file added inside a shipped skill folder. Unmeasured: the old line said install.sh backs the copy up first.
- **Where.** install.sh, `land_refresh`, `land_link`, `backup_skill`.
- **Decision.** `copy-mode-overwrites-no-backup`, copy mode overwrites and keeps no backup.
- **Retire.** Not stated. The old line gave no fix.
