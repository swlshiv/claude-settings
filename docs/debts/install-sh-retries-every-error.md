# install.sh retries every mv error

- **What.** mv_retry retries any mv error. A real failure costs about 9.5 s.
- **Where.** install.sh, `mv_retry`.
- **Decision.** none.
- **Retire.** none: rare and harmless. Until: 2026-11-22.
