# A replay can pass while it judged no name

- **What.** A replay gate can pass while it judged nothing. On pull request 6234 the replay reported 16 step or ruling names judged. It had counted prompts that only held the text, and it judged 0. The count was wrong, and the gate still passed. The corrected line is in that pull request's body (relayed by the coordinator; not read at origin/main).
- **Where.** The replay that reports "step or ruling names judged". The script is not named in the report.
- **Decision.** none.
- **Retire.** A check that fails when the replay's judged count is 0 while its prompts hold step or ruling names. Not yet written.

Seen: 2026-12-31 x1
