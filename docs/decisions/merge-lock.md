# The merge lock

## The ruling

One lock holds each base branch while a merge run works on it. Without a merge queue, the run takes the lock before it claims record numbers, waits on checks, or merges. It releases the lock when it ends. Two runs cannot hold the lock for one base at once. Code: `confirm` in `merge/merge_confirm.py`. Under a merge queue the lock covers only the queue-entry read, the merge-trees against entries ahead and the enqueue call (see the queue bullet below). The after-merge run of a pull request that the merge queue already merged takes no merge lock (see the two queue bullets below).

- **Holder.** The lock is the ref `refs/heads/merge-lock/<base>`. Its commit message holds `expires`, an
  `owner` id, and the holder: `pr`, `branch`, `host`, `platform`, `pid`, `started`, `boot` (only when
  readable) and `session` (80 characters at most). A Mac also writes `machine` (a short hash of the hardware
  id, `compile_queue.host_hash`) and `start` (the start time of the process, only when readable). `confirm`
  sets the holder before the take. Code: `lock_message`.
- **Time limit.** The take sets the expiry to 20 minutes after the take (`LOCK_TTL_SECONDS`, 1200 s),
  at every `merge.deadlineMinutes`. The value is unmeasured. A lock past its expiry is free. Another
  run may take it. `LOCK_MAX_HOLD` (6 h from the take) bounds the extensions only.
- **Extend.** Before each rate-limit wait, `Lock.extend_for` moves the expiry to now + wait + 300 s
  (`retry_net` calls it through `before_wait`). `confirm` also calls it before each undo check (3600 s,
  `UNDO_CHECK_LOCK_SECONDS`). One undo check runs before the claim. The other runs inside the fresh-base proof. `confirm` runs no debt check, so no
  debt extension exists: the Retire suite's wall `TIMEOUT` is deleted (decision `debt-close-runs-retire`). A lock with no `extend_for` is left
  alone. No lint or suite run extends the lock: they run before the take. On a queue run no lock is held at the undo check before the claim or in the fresh-base proof, so the calls do nothing there. It does nothing when the expiry already covers that time. It stops (`NetStop`) when
  the lock has expired, when the new expiry passes 6 h from the take, or when the push fails.
- **Take over.** A live lock stops the run (`Held`). The exception is a holder whose pid is gone on the
  same host, platform and boot. On a Mac, a lock with a `machine` line is judged by that line in place of the
  host name: its holder is dead when its pid is gone, after a reboot too. It is also dead when its pid names a
  process with another start time. A start time that cannot be read counts as alive. Then one line says the take goes on. A holder that cannot be checked reads
  as unknown. Its lock stops the run, and the message says to ask the owner before `merge --unlock`. A live
  lock under the old name `refs/merge-lock/<base>` always stops the run on `GitLock`. `GhLock` does not
  read the old name. Code: `holder_state`,
  `refuse_or_take_over`, `refuse_old_lock`.
- **Lost lock.** Before the claim push, in the fresh-base proof, before the merge call and before the
  enqueue call, the run reads that the ref still holds its last commit (`Lock.check_held`). If it does not,
  the run stops as a network stop, and a pushed claim stays.
- **Backends.** `GitLock` runs when `CLAUDE_CODE_REMOTE` is `true`. It takes and swaps the lock with leased
  pushes. `GhLock` runs otherwise. It takes and swaps the lock with the GitHub API. Code: `default_lock`.
- **Under a merge queue (2026-12-12).** owner, 2026-12-12 17:00 CST: the only merge lock is the second or two it takes to enqueue. The rule that follows:
  - The run takes no lock for its record-number claim or the claim's push.
  - Branch heads are fetched before the lock is taken.
  - The run takes the merge lock only around two steps: `queue_clash` and the enqueue call. `queue_clash` reads the queue entries, the merge-tree of the head against the head of each queue entry ahead, whether the head holds an entry's commits, and the guard section numbers each entry adds (decision `section-number-clash-ready`).
  - Prove and every wait run unlocked.
  - Before it takes the lock, the run waits for a live lock at most `ENQUEUE_LOCK_WAIT_SECONDS` (60 s), in tries of `ENQUEUE_LOCK_POLL_SECONDS` (5 s, through the lock's own pause). The wait ends at a monotonic deadline of 60 s from its first try, or after 12 tries (60 divided by 5), whichever comes first. Each try makes two remote reads, so tries alone would run past the minute. The try limit also ends the wait on a test lock whose pause sleeps nothing. A live lock still held then stops the run with `Held`, as before.
  - A clash refuses the enqueue, and the message names the entry and its files. A conflict only in generated pages still refuses, and the message says those pages are rebuilt.
  - Every unreadable clash read refuses with `Stop`. No claim is reverted for it. An unreadable clash read is one of: the queue cannot be read; a head is missing after one fetch; a merge-tree gives no answer; a carried-entry read gives no answer (a git error or a shallow clone); a section-number read of the head or of an entry fails (a diff, a blob read, or the guard runner).
  - A refusal reverts a claim only when one was pushed.
  - A PUT run (no queue rule) takes the lock at its start and holds it through the merge, for minutes. It never waits.
  - Code: `take_merge_lock` with `patient`, which `confirm` sets from the base's merge_queue rule, read before the take.
  - Before this change, an enqueue held the lock 15 to 21 s by its phase lines (five runs of 2026-12-12: take 3 to 4 s, main-run 0 s, head-checks 4 to 6 s, prove 6 to 12 s).
  - Open question: owner, 2026-12-12 21:00 CST: asked whether to drop the lock concept in general. No ruling yet.
- **A pull request the queue already merged (2026-12-12).** `confirm_merged` takes no merge lock. It claims and
  pushes nothing and reads no record of the base, and the queue orders the merges. Two such runs must not move
  this clone's local base and run afterMerge at once, so `after_landed` holds the clone's after-merge lock around
  both (`after_merge_lock`: the file `merge-after-merge.lock` in the clone's git common dir, taken with the flock
  of `_log_lock` in `janitor/agent_end_reap.py`). The PUT path takes the same lock inside its merge lock, and extends the merge lock
  to cover the wait first (a merge lock that cannot be extended leaves the run one try, no wait). A run
  that finds it held waits `AFTER_MERGE_LOCK_WAIT_SECONDS` (300 s, `merge/merge_after_land.py` `after_merge_lock`). The second run then finds the local base at or
  past its commit (its line says "already holds") and the install current, because `merge/install_from_main.sh`
  reads main only once it holds its own install lock. A run still locked out after the wait skips both steps, says
  so, names the one command that finishes it (the configured afterMerge, run from the clone root; `merge/install_from_main.sh` fast-forwards main itself) and exits 1. The merge stays landed. Before this change a confirm on a queue-merged pull request took the
  merge lock through the whole after-merge run, install included (the install ran 13 s at the median and 62 s at
  the 95th percentile over 531 runs since 2026-12-01), so a second enqueue was refused for that long.
- **Release.** The run's `finally` releases its lock. The release removes the ref only while the ref holds
  one of this run's commits. Both backends retry a release that meets a network error. After each wait, a
  rate limit's included, `GhLock` reads the ref again and resends its delete only while the ref holds one of
  this run's commits. An HTTP 403 answer to a git push (`error: RPC failed; HTTP 403`, the cloud proxy's refusal of a ref delete) is no network
  error: it is not retried. Code: `is_net`. A release that fails prints one line. It stops nothing.
- **Unlock.** `merge --unlock [branch]` removes the lock for the branch, or for the default branch when no
  branch is named. It removes the lock whether its holder is live or not. It leaves a lock that another run
  took after its read: `GitLock` leases the delete to the commit it read, and `GhLock` reads the ref again
  just before the delete and before each resend of it (a take between such a read and its delete is still
  removed). It prints "removed", or "nothing to remove" when no lock is there.

Stops, by name. Each name is a row label of the refusal-vs-rule sweep, a plan record. The code
carries no such label. The code raises the exception named in each item.

- `Held` (sweep row `lock-held`): a live lock whose holder is not dead, a live lock under the old name
  (`GitLock` only), or a lost take race.
- Lock unreadable (sweep row `lock-acquire-unreadable`; `Stop`, or `NetStop` on a network error): the ref,
  the lock commit or the base branch cannot be read, or the lock commit or the take cannot be made.
- Extend failed (sweep row `lock-extend-failed`; `NetStop`): the lock expired before the wait, the
  extension would pass 6 h, or the push failed.
- Rate wait unextendable (sweep row `rate-wait-unextendable`; `NetStop`): a GitHub rate-limit wait needs
  the lock extended first, and the extension fails. Code: `retry_net`.
- Lock lost (`NetStop`): the ref no longer holds this run's last commit.
- Unlock failed (sweep row `unlock-failed`; `NetStop` or `Stop`): the delete fails. On `GitLock`, this refusal also needs the
  released-commit push to fail. An unlock also refuses when another run took the lock after its read.

Why: a claim, a check wait and a merge must not race another run on the same base. Without a queue, the claim runs under the lock (`records-index-at-merge`, record numbers are claimed at merge and CI writes the index page). Under a queue, the queue serializes the merges, and the entry-clash read keeps queued pull requests from merge conflicts with each other. The entry-clash read does not cover record-number claims. Under a queue the claim runs unlocked, so two queued runs can claim one number (known gap below).

Known gaps. Four are in `docs/debts/notes.md`:

- `merge-lock-expired-delete-race`: `GhLock` deletes an expired lock with no compare-and-swap, so a live
  lock taken in the gap can be removed.
- `ghlock-no-compare-and-swap`: the API ref update has no compare-and-swap, so an expiring lock can be
  overwritten between the read and the write.
- `expired-delete-net-error-stops`: the delete of an expired lock runs once, so a network error stops the run.
- `lock-read-error-never-expires`: `GhLock.read` gives an infinite expiry when the lock commit cannot be
  read for a reason other than the network, so that lock never expires.

Known gap under a queue: two queued runs can claim one record number, because the claim reads main's tip and runs unlocked. Debt `queue-claim-dup-record-number` holds the detail. This is a known gap, not a protection.

Risk: likely risk (`building-guard-needs-mistake-or-grant`: a guard or check needs a mistake Claude has made or is
likely to make in normal work). Two runs on one base would race, and batches often run while another batch merges
(`merge-needs-current-base`). The entry-clash read guards queued pull requests against merge conflicts with each other. It does not guard record-number claims (known gap above). An enqueue refuses when the queue cannot be read (rule in the queue bullet). A cloud session has no GraphQL (route graphql-gh-api-cloud), so it reads the entries by REST, from their queue branches and from the newest 100 issue events of the repo (`Host.cloud_queue_entries`). GitHub makes a branch only for an entry in the build window, and a new branch can lag. An entry that only its event shows is read too, and one line names it. A cloud session cannot see an entry with no branch that an older event added. Only a full build window holds one, and one line says when the window is full. Landed 2026-09-30, the first merge lock in `merge/merge.py`.

Kind: process
Home: merge/merge.py
