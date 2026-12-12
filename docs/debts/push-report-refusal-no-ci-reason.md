# A refusal without the CI reason leaves its rewrite unchecked for the CI line

- **What.** The push-CI guard writes its marker only for a refusal that holds the CI reason, a format fault or a wrong model name. A report refused for another reason alone (for example a cite-gloss fault) writes none, so its rewrite can drop a correct CI line and pass.
- **Where.** `lint/report_guard.py`, the marker write in `main` and `rewrite_problems`.
- **Decision.** `push-report-names-ci` (a report after a push names the head's CI state). Found in review round 3 of the revival PR; round 3 net safety value was positive, so the PR merged with this open.
- **Retire.** The marker holds each pushed head's pending, red or unknown state for every refusal, whatever else it refused. A test refuses a rewrite that drops the CI line after a cite-gloss refusal, and after a wrong-name refusal that named the CI line.
