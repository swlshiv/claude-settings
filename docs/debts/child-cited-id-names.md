# Only a reader sees an id with no name in a child's text

- **What.** The rule: Each cited id has a short plain name (rule speak-cite-id-plus-gloss). A breach that passes today: A bare `# see D-570` in a code or workflow comment.
- **Where.** hand:cited-id-names.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Drop the Markdown-only filter from the row's greps. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 74
