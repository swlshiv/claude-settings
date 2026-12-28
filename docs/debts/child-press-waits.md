# Only a reader sees a screen that waits for a save

- **What.** The rule: An act shows its result at once and saves behind the person (house rule ux-act-shows-at-once). A breach that passes today: A new press that waits for the server passes until a reader follows it. Seen on 2026-12-27: banchi `app/src/ReviewQueue.tsx:1389` drops the next answer while one saves, on a screen that has a line of saves.
- **Where.** hand:presses-never-wait, save-tests, route-trips and screen-requests.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** A probe that follows each write to its press, and tells a press that waits from one that saves behind. A case in `lint/test_compliance_probes.py` shows the breach red.
