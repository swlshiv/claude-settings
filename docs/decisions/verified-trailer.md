---
id: pending
slug: verified-trailer
---

# A commit says how it was verified, in a Verified line

## The ruling

Each non-merge, non-revert commit on a lane carries a Verified line in its message. The line takes one of two forms:

- `Verified: <command> -> <verdict>`. The command proved the commit. The verdict is free text, so `-> PASS` and `-> FAIL` both pass.
- `Verified: none: <reason>`. No command ran. The reason is not empty.

1. `lint/check_red_run.py` reads the lines in observe mode. Its `main()` calls `verified_gaps()` on the rows that `commits()` already read. A commit with no valid line prints `check_red_run: OBSERVE: <sha> <subject>: no valid Verified line`. The exit code stays 0, because only a Red-run gap sets exit 1. A line counts wherever it sits in the message (`has_verified()`). A Verified read that git cannot finish prints one line, `check_red_run: OBSERVE: the Verified line read could not run, so it is unknown: <reason>`, and the exit code stays what the Red-run read gave (observe mode fails nothing). A Red-run read that git cannot finish still exits 2.
2. The read starts at a rollout. `verified_gaps()` judges a commit only when the check file at HEAD holds `VERIFIED_ROLLOUT` (`verified-trailer-rollout-1`), and the commit's parent holds it too. `rollout_landed()` reads git's trees with `git grep`, never the disk. A repo whose check file lacks the marker judges nothing, so child repos stay off. A commit from before the marker landed is not judged. Renaming the check file turns the read off.
3. Not judged: a merge (`commits()` reads non-merge commits only), a revert (the `REVERT` line), and a root commit.
4. `gaps()` and `judge()` never read a Verified line. The push guard calls them in every repo, so a push is never refused on a Verified line.
5. `merge/merge_records.py` `commit_claim()` writes the line on the claim commit. That commit carries `VERIFIED_CLAIM`: the stamp's `--claim` run, with the verdict `exited 0`, never `none`. The merge tool writes no page commit (decision `records-index-at-merge`).
6. CI runs the read in the step "Red-run trailer" of `.github/workflows/checks.yml`. That step runs only when `lint_red_run` is set. `.github/scripts/ci-scope.sh` sets it for a non-.md path, or for a .md path under a test folder. A docs-only pull request reads no Verified line.
7. One refusal is built, at commit time. Owner, 2026-12-27 15:57 CST (waiting-page item 1420, option a, "Yes, refuse it"): "A commit whose proof line names a refused, failed or still running check is stopped." Guard rule `verdict-claim-needs-run` in `hooks/guard_send_verdict.py` does it; its header says what it reads and what it lets through. It refuses only on positive evidence, so a command with no run in the session is allowed.
8. No check refuses a commit for a missing line, and no push-time or merge-time check reads the line to refuse. Either needs its own ruling.

## Known limits

- The check in `lint/check_red_run.py` reads that a valid line is present, not that it is true. The guard of item 7 reads one kind of false line only. A reviewer reads each line.
- The guard of item 7 reads the judged session's own shell calls. It does not see another agent's run or a run on CI. So a pass on CI or by another agent does not clear a failure the session itself saw.
- It matches a command by its text. A later successful call that names the script outside a read clears a failure, whatever its arguments, if it carries each assignment that the claim names and adds no other ahead of the command word. So, for a claim with no assignment, a call that only names the script (a `chmod`, say) clears it too. A `python3 -m <module>` claim is cleared only by a run of that module with the same arguments, flags aside.
- For a shell result with no `toolUseResult`, only the last line can show that the run moved to the background. The harness's cwd lines are skipped to find that line. So a finished run whose output ends with that text reads as running, and a moved run whose text is followed by any other line reads as finished.
- It refuses some true lines, each only after an earlier failure the session saw:
  - The commit call runs the check ahead of its commit with other flags or arguments (`python3 x.py -v && git commit` for a claim of `python3 x.py`).
  - A `python3 -m <module>` claim passed since only through `bash -c` or a red-run.
  - The check passed since only with an assignment that the claim lacks, such as `PYTHONPATH=`.
  - The failure ran in another checkout with the same command text (behind a `cd`, say). It counts as this one's.
- It reads a sibling call of the same message only once the harness has written it to the transcript. Measured in headless runs on 2026-12-27 (Claude Code 2.1.358): a second call that runs after the first sees both calls; calls that run side by side start before either is written.
- Observe mode fails nothing. A commit with no line stays as it is.
- A gap prints no remedy. The check prints `REMEDY` only for a Red-run gap.
- Item 6 holds. A docs-only pull request is never read.

## Mistake, harm and why

Mistake (unmeasured): a lane commit lands with no record of the command that proved it, or of whether one ran.

Harm: a reviewer cannot tell a checked commit from an unchecked one without a re-run.

Why: the Red-run line records the proof of a test commit. The Verified line covers each other lane commit, so every lane commit states its proof. Observe mode shows each gap in the CI log and blocks no lane.

Source: the coordinator's brief for the verified-trailer lane, 2026-11-18.

Mistake of item 7 (debt `act-beside-its-refused-check`): a session sent a check and its commit together, the check was refused or still running, and the line said it passed. Harm: a reader trusts a proof that did not exist.

## Cost

No long-lived process, log file or timer. The guard of item 7 starts no process and reads the transcript only for a commit with a pass-claim line. The Verified read starts no process for an empty range. Otherwise it starts one `git grep -q` on HEAD's check file, and, only when that finds the marker, one on the parent of each commit with no valid Verified line that is not a revert. The one `git log --numstat` for the range is shared with the Red-run read and is not the Verified read's. Each is a short child process (unmeasured).

Kind: process
Home: lint/check_red_run.py
