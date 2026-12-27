# Only a reader sees superseded text in a child's records

- **What.** The rule: Superseded text is rewritten in place (rule speak-rewrite-superseded-in-place). A breach that passes today: A child record keeps the old design above an `Update:` paragraph, or a README names a removed command.
- **Where.** hand:readme-serves-person.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a hand row that reads the child's records and README for text the code no longer matches. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 67
