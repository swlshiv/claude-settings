# Only a reader grades a label shown twice on a child's screen

- **What.** The rule: A label or status word shows once on a screen (ux-label-once). A breach that passes today: A child screen shows `Blocking` twice and its screen check does not look for repeats.
- **Where.** lint/label_once.py; docs/design/checklist.md:19.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Name the label_once run in the screen-checks row itself. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 30
