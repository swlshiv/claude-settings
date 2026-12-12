# One pick for a refuter: the seconds threshold of the run-cancel guard

Step `step:cancel-reads-step-times` (repo swlshiv/claude-settings; a guard for every repo's sessions; whether the guard is built at all is with the owner as question 95, not part of this pick).

## The question

The planned guard refuses a session's cancel of a CI run when a job that is still in progress finished one of its steps within the last N seconds (such a job is moving, not hung). It costs one REST jobs read per cancel (the steps come in the same response). The owner's typed `override` lifts the refusal. What is N?

## Measured (REST, read only, two incidents on one pull request of another repo, Dec 4, 2026)

- Incident 1: a job's long step ran 05:46:25Z to 06:49:05Z (63 min). The next step started 06:49:18Z. A session cancelled the run at 06:49:42Z: 37 s after the long step ended, 24 s into the next step. The job was still in progress. Cost: one rerun of about 63 min.
- Incident 2 (not a cancel by a session: a label add started a run whose concurrency group cancelled the old one): the long step had ended 65 s before the cancel landed. Cost: about 62 min. The guard does not cover this one; it is fixed in the workflow file.
- No other samples. The spread of step lengths in other repos is unmeasured.

## Options

- 60 s. Gain: fewer refused cancels. Lose: 37 s is covered with a small margin only; closer to the lag between a session's read of a run and its cancel.
- 120 s (the lane's proposal and the session's lean). Gain: about three times the measured 37 s gap. Lose: rests on one sample; refuses a cancel of a run whose job finished a short step within 2 minutes and then truly hung in the next one, until 2 minutes pass.
- 300 s. Gain: catches more. Lose: refuses a cancel for 5 minutes after any step ends, so a real hang right after a step costs up to 5 minutes more before a cancel passes.

## The session's lean

120 s, recorded in hooks/limits.json with its source (one incident, n=1, measured gap 37 s) and marked to be cut or raised from later incidents. The pick is reversible (one row). The governing rule: a fixed number that is ours needs a source (decision outsider-fixed-numbers); guards stop Claude's mistakes, not an attacker (a session in a hurry cancelling a moving run is the mistake).

Try to refute the lean: is there a simpler rule that needs no number (for example: refuse whenever any step of an in-progress job ended after the session last read the run; or refuse when the job's current step has run less time than that step took on the last green run), and is 120 s defensible against 60 and 300 on the evidence above? Give one verdict.
