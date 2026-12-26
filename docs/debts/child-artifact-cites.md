# Strict reads no artifact link in a child's records

- **What.** The rule: A record cites an artifact as artifact:<id>, never by its link (waiting-data-in-repo). A breach that passes today: A child docs/decisions/x.md with a bare https://claude.ai/artifact/abc link. Seen on 2026-12-26: degen-deploy/docs/decisions/thread-wide-media-viewer.md:17 (bare claude.ai artifact link).
- **Where.** lint/check_artifact_cites.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict row that runs check_artifact_cites.py --root <child> --steps list. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 10
