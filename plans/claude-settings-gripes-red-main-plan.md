# TASK BRIEF (word for word, as given to the Plan agent)

Plan one change in repo /Users/shivinate/Developer/claude-settings (read origin/main after `git fetch origin`; read-only; no session tools; no edits).
Task: carry out an existing owner ruling that nothing carries out today. Decision docs/decisions/no-merge-onto-red-main.md (read whole; owner ruling Q5 v, 10:42 CST Nov 20 2026): a PR may merge onto a red main; "The red becomes the top lane at once": a revert of the breaking merge, or a fix. Measure (an audit of the last 100 push runs of `checks` on main, Nov 21-24 2026; full text: /private/tmp/claude-501/-Users-shivinate--claude-spares-spare-N9O9vy/9723d02a-0483-4c9a-9208-d965ebb2f955/scratchpad/audit-red-main.md, read it): 5 real breaks made 33 red runs; 24 only inherited a break; the longest red stretch was 28 runs over 12 h 40 min; the first fix came 11 h 53 min after the first red; 38 merges landed on a red main, 2 of them new breaks. None of the five breaking merges had a completed CI run on its head.
Wanted outcome: when a merge breaks main, a session knows within one push run and starts the revert-or-fix lane at once; a carried red is not mistaken for a new break.
Prior work (a haiku search; verify what you lean on): nothing watches main today. merge/merge.py `red_line` (:5020), `red_base` (:5049), breaking-merge text (:2036-2055) run only when someone merges. actions/ci-alarm/alarm.sh (:113 opens or comments an issue "CI red on main") exists and is tested (checks.yml :796-797) but NO workflow calls it; its action.yml :12 says a merge-triggered failure "shows on no PR, so main can sit red unnoticed". hooks/ci_wake.py wakes a session on a PR head's run only (:2-9: after `gh pr ready`; "A push starts none"); settings.json :430-433. The decision's line :64 says no automatic revert PR is added. Closed unmerged designs (context, not rulings against the work): PRs 2920 (every cap end on main wakes the runner), 2875 (one wake on a push to main), 2745; 3273, 3284, 3294 (alarm ignores a failed run under a live revert). Hand-made reverts: PRs 3555, 3607. Open: PR 3304, PR 3478.
Hard constraints from the owner's rules (root CLAUDE.md, rule outcomes-mechanize-rules): tracking or monitoring reads on demand inside a process already running, never on every tool call; no new long-lived process; a timer only when its record shows it costs less than it saves; a log needs a named reader; each mechanism states its cost in its record and a test proves it. A one-time check-in that a session sets to wait for one named outside event (a CI run) is allowed (rule git-ci-wait-checks-in; decision ci-wait-reads-run-status). Main moves only by PR, merged by the merge tool; never a GitHub admin bypass. A guard or check is built against a mistake Claude makes in normal work, not an attacker. The merge is done by whichever session ran `~/.claude/bin/merge N --confirm`.
Questions the plan must answer: (1) who is told: the session that merged (it is live at merge time), and by what existing channel (the merge tool's own output telling it to set one check-in on main's push run; the CI wake watcher extended from PR heads to the merge commit's push run; a workflow step on main that calls the existing ci-alarm action); pick the cheapest that works when the merging session has ended; (2) how a new break is told from a carried red (the merge tool's breaking-merge read) and from a step timeout or runner fault; (3) what the session does: the exact acts (name the breaking merge; open a revert PR through the normal draft, ready and merge-tool path, or start a fix lane), and what stays the owner's (the decision's :64); whether a revert PR may merge on its own green run under the standing grants in .claude/CLAUDE.md ("Merge in any repo"); (4) a main run skipped whole by push-skip, or scoped: what the watcher reads then.
Failure classes: a wake storm (38 merges on a red main: one wake per break, not per merge); a wake that reaches no live session; a revert of the wrong merge; a revert that itself lands on a red main and is read as the break; a mechanism that runs on every tool call or starts a process.
Deliver: the smallest ordered list of lanes (each one PR): files, the red cases a test-author writes first (named class or family), the product change, records to rewrite in place, the one bounded check, and its stated cost (process starts, API calls, how often). Name each premise with file:line; mark any you did not read. Name any question only the owner can answer, with options and a recommendation; a question that decision no-merge-onto-red-main already answers is not asked. Report cap 60 lines.

# PLAN (word for word, as the Plan agent returned it)

PARTIAL is not needed. The plan fits in four lanes, one PR each. The core finding: "watch main" cannot reuse `ci_wake`'s PR settle rule, and it cannot reuse `breaking_run` blame either. A new one-home verdict in `merge.py` must come first.

**Premises** (on origin/main 235cb6e933):
- (read) Nothing watches main: holds. `ci_wake.py:8-9` says a push starts no watch. `ci-alarm` is called only by tests (`checks.yml:796-797`; grep found no other caller).
- (read) `red_line` is at :5020, `red_base` at :5049, the breaking-merge text at :2036-2055: holds. `breaking_line` starts at :2035.
- (read) `settings.json:430-433`: holds, approximately. The `ci_wake` row is at about :428-437.
- (read) Decision :64 says "no automatic revert PR is added": **fails**. :64 bars only a `merge --revert` flag. The plan builds neither.
- (read) The decision says push runs are never scoped (:72): **fails, stale**. `ci-scope.sh:41` scopes a push from push-skip's proven base (`push-skip.py` header).
- (measured) The audit's figures (33 red runs, 5 breaks, 24 carried, 11h53m): taken from the audit file, not re-measured.
- (read) No main run gets cancelled: holds. `checks.yml:27-29` cancels only `pull_request` runs, and the push group key is `run_id`.
- (assumed) An asyncRewake wake still reaches a session after it is archived: **unknown**. Lane 3 removes the need for it.
- Simpler route: none. The `ci-alarm` issue has no session reader (`issue.sh` comments on every red, so it is the wake storm), so it fails the "log needs a named reader" rule.

**Lane 1, `main-run-verdict`** (`merge/merge.py`, `merge/test_merge.py`, `GLOSSARY.md`):
- Product: one home, `main_run_verdict(host, sha)`, plus a read-only CLI `merge --main-run <sha>`. It judges the push run of `sha` against the previous push-group run, using `base_state`'s job rules and `clear_rule`. It has five outcomes:
  - `green`;
  - `no verdict` (whole-skipped, push-skip evidence);
  - `carried`, when there is no new red job or test name. Names come from `Host.failed_lines` + `failing_line`, the `red_line` home;
  - `new break`, with the new names, blaming this merge;
  - `first red`, with `gh run rerun <id> --failed` (the `RERUN_REMEDY` text). A red job with no named test (a step timeout or runner fault) also lands here. Blame comes only when it is red again on the re-run (`blames()`).
- It also spots a revert merge, with one regex constant shared by :2766 and :4967. A revert is then judged `cleared` or `did not clear`.
- Why not `breaking_run`: it walks past every red to the first green run, so on a red main it names the old break. It would revert the wrong merge in the audit's stacked breaks 14734 and 14745.
- Red cases first (P2 via `bin/red-run`; P3, the assert names the cause; P8, fixtures shaped on the audit's runs). New class `MainRunVerdict`:
  - green push run with the rollup skipped;
  - whole-skipped run (shape of 14774);
  - carried red;
  - stacked break (shape of 14745);
  - first red, then red again;
  - step timeout (shape of 14673);
  - previous run still going reads `unknown`;
  - revert that does not clear;
  - failed read reads `unknown`.
- Records to rewrite: `no-merge-onto-red-main`. Add the stacked-break reading: R2 gives no lift, so the red clears only on the revert's own green push run (:42). Fix the stale :72 sentence. Add a GLOSSARY row for "carried red".
- Check: `verdict python3 -m unittest merge.test_merge.MainRunVerdict`. The exact runner form is unknown; use the file's own.
- Cost per call: one runs read (one page of 50); a jobs read for the run and for the previous run; on red only, one log read per failed job. No file, no timer.

**Lane 2, `ci-wake-merge-commit`** (`hooks/ci_wake.py`, `settings.json`, `hooks/test_ci_wake.py`). Needs Lane 1.
- Trigger: `bin/merge N --confirm` or `merge N --confirm`, parsed by `stall_watch`'s existing parser (:1053), not a second regex.
- One PR read confirms the merge (`merged`, `mergeCommit`). It does not parse the 9-character `say` at :6016, because a `--confirm` can exit 0 with "Nothing was merged".
- It watches the push run with its own end rule: the run completed, or a job failed. It must **not** use `settled()`. That rule waits for `all-jobs-passed`, which is skipped on every push run (audit :47), so every watch would end `unknown` at 3300 s. This is the first red case.
- At the end it calls `main_run_verdict`. It wakes only on `new break`, `first red`, `unknown` and any revert outcome. Green, `no verdict` and `carried` exit 0 silently.
- Red cases also include:
  - 38 merges onto a red main give 1 wake per break, not 38;
  - an ordinary Bash call starts no python;
  - a `--confirm` that did not merge starts no watch.
- Records to rewrite: `ci-wait-reads-run-status` :19, and the `ci_wake.py` docstring :2-9. Add the session's acts to `no-merge-onto-red-main` :9 and to skill `ci-hygiene`:
  1. On `first red`: rerun failed jobs, set one check-in at the rerun's end (`git-ci-wait-checks-in`), then run `merge --main-run`.
  2. On a named break: run `merge --touches --run <id>` to find an open fix.
  3. Else open a revert PR: branch `revert-<sha9>` from `origin/main`, `git revert -m 1 <merge>` (the method is `merge`, `MERGE_DEFAULTS` :2816), as a draft, with ordinary review, marked ready and merged by the merge tool on its own green run.
  - This is legal under the "Merge in any repo" and "Lane draft PR" grants, and decision :63 (ordinary lane PR). Revert or fix stays the session's pick, as :9 allows.
- Check: `verdict python3 hooks/test_ci_wake.py`.
- Cost per merge on main: one python start (the shell grep already runs on every Bash call), one PR read, and status polls on the `pauses()` schedule. That is about 18 short `gh` starts for a 20-minute run; run length is unmeasured. The watch is capped at 3300 s, uses no timer, and writes only its existing lock file.

**Lane 3, `idle-lanes-hold-unjudged`** (`merge/merge.py` `--idle-lanes`, `merge/test_merge.py`):
- Holds a lane until its merge commit's push run has a verdict. Without this, the batch runner can archive the merging lane before its wake fires.
- Red case: a lane whose merge's run is still going is listed today.
- Records to rewrite: the `session-tiers` archive bullet.
- Check: `verdict` on that test class.
- Cost: one runs read per listed lane, inside a call that already runs.

**Lane 4, `red-line-names-revert`** (backstop; may be cut): `red_line` adds whether a `revert-<sha9>` PR is open. That is one REST `pulls?head=` read, on a red base only. Every later merger, and the batch runner (`session-tiers` :82 already owns the revert PR), then sees an unowned break. It dedups duplicate reverts.

**Practices cited:** `test-practices` P2, P3, P4 (one cause per failure message), P8 and P11 (the silent carried case is a case the rule allows). `merge-practices` M2 (judge main per event group).

**Owner question** (not blocking; lanes proceed): wire `ci-alarm` on a `workflow_run` of `checks` as a mail-only backstop?
- (a) No. Recommended: it has no session reader and it storms.
- (b) Yes, gated to `new break` only.

Revert-first as the default (audit change 2) is already pending with the owner. This plan neither asks it again nor builds it.

**Order and risks:**
- Lane 1, then Lanes 2, 3 and 4 in parallel.
- A whole-skipped push hides a break that a narrowed PR run missed (debt `push-skip-narrowed-clears-red-main`). The watcher reads that run as `no verdict` and cannot see it.
- Schedule runs are never watched, and `blames()` never blames them.

Files: `/Users/shivinate/Developer/claude-settings/merge/merge.py`, `/Users/shivinate/Developer/claude-settings/hooks/ci_wake.py`, `/Users/shivinate/Developer/claude-settings/settings.json`, `/Users/shivinate/Developer/claude-settings/docs/decisions/no-merge-onto-red-main.md`, `/Users/shivinate/Developer/claude-settings/docs/decisions/ci-wait-reads-run-status.md`, `/Users/shivinate/Developer/claude-settings/docs/decisions/session-tiers.md`.
