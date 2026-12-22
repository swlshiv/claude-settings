# The ci probe grades ordinary workflows unknown

**What.** The compliance `ci` probe in PR #5353 (open) reads a detect step as unknown when the step uses `set -euo pipefail`, `|| true` or `while read`. So an ordinary workflow gets no verdict. On claude-settings, the reported run read 46 needed jobs as unknown for draft-skip and queue-ready. The scope job's output guesses disagree, and each job that needs scope inherits the unknown.

**Where.** PR #5353, branch `child-ci-probe`, which is not on main yet: the `ci` probe in `lint/compliance_probes.py`. Its detect-step rule leaves a step unexcused when the step uses a command the probe does not know as light, such as `set`. The job then reads unknown. Its `if:` rule reads an answer that changes with the guessed output values as unknown.

**Decision.** `none`

**Retire.** Closed when the `ci` probe gives a verdict for a workflow whose detect step uses `set -euo pipefail`, `|| true` or `while read`, and when no needed job on claude-settings reads unknown for draft-skip or queue-ready because of scope output guesses. The closing PR adds one case to `lint/test_compliance_probes.py` for each symptom, and the file must run green with both. No such case is written yet.
