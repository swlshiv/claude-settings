# install.sh writes some files in place

- **What.** Still written in place: the install log append, the skills copy in copy mode (`land_refresh`) and the marker. Non-guard hooks import guard modules with no reload. The marker and the import part are unchecked. The CLAUDE.md pointer is fixed: it is kept when already right, else written through a temp file and `mv`. The settings.json write in place is an owner ruling (owner go 02:05 CST Dec 4).
- **Where.** install.sh.
- **Decision.** none.
- **Retire.** none: rare and harmless. Until: 2026-11-25.
