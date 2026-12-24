# The ci probe grades ordinary workflows unknown

**What.** The compliance `ci` probe, as merged in PR #5353 (commit 4849b180bc7), reads a detect step as unknown when the step uses `set -euo pipefail`, `|| true` or `while read`. So an ordinary workflow gets no verdict. On claude-settings, the reported run read 46 needed jobs as unknown for draft-skip and queue-ready. The scope job's output guesses disagree, and each job that needs scope inherits the unknown. The probe also reads a merge_group diff base as unknown when a script reads `GITHUB_BASE_REF` or the base is empty unless a script guards it, so queue-ready inherits the unknown. Read at origin/main e79ef8e91d, not run.

**Where.** PR #5353, branch `child-ci-probe`, merged as 4849b180bc7: the `ci` probe in `lint/compliance_probes.py`. Its detect-step rule leaves a step unexcused when the step uses a command the probe does not know as light, such as `set`. The job then reads unknown. Its `if:` rule reads an answer that changes with the guessed output values as unknown (`ci_items`, the draft-skip item). Its diff-base rule (`queue_bases` and `ci_base_values`) reads a base that a script reads, or that is empty on merge_group unless a script guards it, as unknown.

**Decision.** `none`

**Retire.** Closed when the `ci` probe gives a verdict for a workflow whose detect step uses `set -euo pipefail`, `|| true` or `while read`, when no needed job on claude-settings reads unknown for draft-skip or queue-ready because of scope output guesses, and when a merge_group diff base that a script guards reads pass. The closing PR adds one case to `lint/test_compliance_probes.py` for each symptom, and the file must run green with all of them. No such case is written yet.
