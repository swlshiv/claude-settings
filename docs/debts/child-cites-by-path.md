# Strict reads no record that a child cites by its path

- **What.** The rule: Cite a record by its id, never by its path or link (rule git-cite-by-id). A breach that passes today: A child record says `see docs/decisions/sync-model.md`, or holds a claude.ai artifact link. Seen on 2026-12-26: Artifact links: degen-deploy/docs/decisions/thread-wide-media-viewer.md:17, home-912/docs/specs/SPEC.md:621. Path cites: home-912/CLAUDE.md:17, degen-deploy/CLAUDE.md:7.
- **Where.** rule git-cite-by-id (guard cite-by-id); lint/check_artifact_cites.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict row that reads tracked Markdown and comments for record paths and artifact links. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 59
