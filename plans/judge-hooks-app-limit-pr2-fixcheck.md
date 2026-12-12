# Judge hooks app limit, second PR: fix check report

## Brief, word for word

Fix check
Verify the fixes to round 1's findings on draft PR 4326 in swlshiv/claude-settings (branch judge-hooks-app-limit-2, head 033e8a5126d966e21605a391f2e1de47f16432a7; confirm by REST). Guard or check: yes. Round 1 FAILED on head 910e0c8c84aee094b4995d76ff2cf548fb2e2b42. Fetch the branch; read `git diff 910e0c8c84aee094b4995d76ff2cf548fb2e2b42..FETCH_HEAD` for the fixes (it also holds a clean merge of the default branch: judge only what is this PR's) and `git diff origin/main...FETCH_HEAD` where you need the whole change; switch no branch; edit nothing; write scratch only under your own subfolder of the scratchpad.
Read whole first: the round 1 report, C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-pr2-round1.md (findings F1 to F11).
Owner rulings since round 1, word for word:
- 107a, owner 23:12 CST Dec 4, 2026, quoting option 107a ("yes, one line per judge call, written after the verdict; reader: step judge-limits-drawn-down-to-measure..."): "approved". So F5 (tests pin the judge-call line) is closed by ruling.
- Question 109 (the seven margin rows), owner 00:28 CST Dec 5, 2026: "i never recall saying these words - can you just do whatever's generous in making sure it works for rn with no  time worry". Under it the Sim Manager set 30 s for five margins and 90 s for the past-ruling and repeat-check margins, as owner-ruling rows whose source text quotes those words and says the value is unmeasured.
Judge each blocking finding as fixed or not, with file and line:
- F1: the prose judge and the Agent spawn check now take their model timeout from the row less a margin row (judge-margin-prose, judge-margin-spawn-check), so their own timeout comes before the app's 600 s cut and a timeout line is written.
- F2: an unimportable hooks/limits.py or an unreadable limits file makes the question and page reviewers refuse as Unvetted, and makes hooks/sendmessage_state.py refuse with its RULE and exit 0, never crash. (The spawn check's answer on a broken limits file was found unchanged against the default branch by a test-author; confirm or refute.)
- F3: judge-margin-repeat-check (now 90) covers the git reads that run after the judge at Stop (hooks/ruling_home.py GIT_TIMEOUT and SLOW_BATCH_TIMEOUT_CAP); a second repo root is a filed note.
- F4: no record attributes the margins to ruling 92; the records state the 109 ruling and that the numbers are the Sim Manager's under it; no "n = 67" claim remains in code, JSON or records (the generated catalog page is rebuilt at the ready pass: ignore it).
- F5: closed by 107a; confirm the records cite 107a and no record still calls the line the pick 94b.
New points the fixes raise, judge each:
a. Do the seven rows honestly meet the limits file's own rule for an owner-ruling row (hooks/limits.py KIND_EVIDENCE, and the scope test in decision outsider-fixed-numbers), given the owner named no number? Say whether this is a safety hole, a false statement, or acceptable as written, and what the smallest honest fix is if not.
b. Did a larger margin anywhere make a judge's time left zero or negative in normal work (a hook that starts its judge late), turning a pass into a refusal or the reverse?
c. The five re-pointed tests at 25cbae801b and the kind-map case at 82ecf2d6c2: can each go red for its named cause?
d. One review gap was left open on purpose (no case pins that the past-ruling vetter's limit sits below its hook's limit; filed as a note): must it land now?
You may run single cases through `verdict` where a point needs it. Do not run whole hooks/test_guard.py, hooks/test_feedback_inbox.py, hooks/test_handoff_wave2.py, the scope detector suite, merge/test_merge.py, or the full cheap-lints run in any form: the owner's rule for every agent; it wins over a general contract line and over your own definition's line.
Report in 20 lines or fewer: PASS or FAIL first; the full head sha; F1 to F5 each fixed or not with file and line; points a to d; any new finding marked blocking or nit with a slug of 32 characters or fewer.

## Plan, word for word

Done
PASS, fix check, claude-sonnet-5-5. Head 033e8a5126d966e21605a391f2e1de47f16432a7 (REST: open draft). The delta is no wider than F1–F11: the margin raises are ruling 109's. Merge d75dc746c7 is a clean union. Parent 1 changed only docs and parent 2 only `limits.json`. The PR-only diffs of `lint/report_guard.py` and `hooks/test_sendmessage_state.py` hold no main hunks. The record's `Guard or check: yes` matches the diff.
- **F1 fixed.** `hooks/prose_judge.py:42-46` and `hooks/call_judge.py:254-272` read the row less `judge-margin-prose` or `judge-margin-spawn-check` (30 s each). A mutant that takes the whole row went red in 3 tests. After a kill, Windows can still wait without bound (debt `model-reap-unbounded`, not re-raised).
- **F2 fixed.** `call_judge.py:262-272, 541-550` and `sendmessage_state.py:347-358`. The question and page cases are green on head, and mutants that drop the guards are red (fail open, and a SendMessage crash). The spawn verdict is unchanged against main: allow on both. A broken JSON file now costs one zero-limit model start and an `outcome=timeout` line, where main skipped the call.
- **F3 fixed for one repo root.** Row 90 s against the 54 s of reads; the matcher pin goes red when `GIT_TIMEOUT` is raised. The remainder is F14.
- **F4 fixed.** `git grep` finds no "n = 67" (the generated catalog excluded). `owner-feedback-inbox.md:168`, `question-reviewer-agent-hook.md:27` and the "Judge limits" section of `outsider-fixed-numbers.md` state ruling 109 and that the numbers are the Sim Manager's. The 109 quote is exact.
- **F5 closed.** 107a is cited at `outsider-fixed-numbers.md:27,140,154,156,187`. The one 94b mention (:141) says 107a replaced it. Test labels are F13.
- **a. Acceptable as written, not a safety hole.** A bigger margin only shortens judge waits. The three fields (`imposer: owner`, `owner_picked: true`, kind `owner-ruling`) overstate: the owner named no number. Each source quotes his word and says "unmeasured", and the decision's "Open:" line leaves admission to the owner. Smallest honest fix: add "the number is the Sim Manager's" to the seven sources, with no code change.
- **b. No.** Work before each judge is file reads and git reads capped at 10 s each. Zero left would need 570 s of earlier work (510 s for the past-ruling vetter and the repeat check). A zero would refuse the question and past-ruling calls and pass the other four, as any timeout does on main.
- **c. All class (a).** The five re-points are 5e40cc37e6, d468f2ddb2, 568382f004, 394fa59599 and 25cbae801b. Each went red under a product mutant of mine for its named cause. The kind-map case (82ecf2d6c2) has a recorded red on a6778c24b7 and went red under my test-side map mutant. It pins the label that (a) leaves open, so it moves with that ruling.
- **d. Need not land now.** `lint/test_report_guard.py:6439-6452` pins the vetter at the row less margin less time spent, and the Stop entry (`settings.json:145`) is 600. No test pins that entry, and a margin edited to 0 would slip through. Only a `limits.json` edit moves it.
- **F12 [Nit] other, `margin-rows-name-no-chooser`:** the seven sources in `hooks/limits.json` say "set generously under that word" and never name who chose 30 or 90 (point a).
- **F13 [Nit] other, `test-stale-94b-and-timeout`:** `hooks/test_prose_judge.py:20-22,41` still names `MODEL_TIMEOUT` and "no margin". About 24 test comments and messages in 7 files still say "pick 94b".
- **F14 [Nit] other, `repeat-margin-uncounted-reads`:** the "54 s" budget counts only the prefetch. `problems()` also runs `filed_numbers` (`feedback_guard.py:776`, on a proved page send with no read-back), `step_names_template` (:697, per step) and the `_cwd_root` rev-parse (:478). The pin sums constants and cannot go red on a new read. Note `repeat-margin-second-root` still says `ruling_home.py:92-93` names a 60 s limit, but this PR rewrote that comment.
- **F15 [Nit] silent failure, `sendmessage-limits-refuse-cite`:** the limits-read refusal (`sendmessage_state.py:355-358`) goes through `refuse()` with the mid-task-talk rule and the wording-judge cite. The module docstring still says "Fail open. Any judge error allows".
- **F16 [Nit] dropped steps, `judge-vetter-limit-unpinned`:** the note for (d) is not on the branch. `docs/notes` holds four notes and none names it.
- **Checks.** 10 mutants through `verdict` and `red-run` on the head sha, each red for its named cause, and healthy head green on the same cases. No suite, no edit, no branch switch.

Deviations: none beyond the single cases above; I fetched the branch and main read-only.

Input Needed: owner, do the seven margin rows stand as owner-picked under "whatever's generous"? (a) Yes, with the F12 clause; I recommend this. (b) No, measure first. The merge waits on nothing here.

Next: file F12–F16 as one `docs/notes/&lt;slug&gt;.md` each. The test-author re-labels F13. The merge proceeds on green.
