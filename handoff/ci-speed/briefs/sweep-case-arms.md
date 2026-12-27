# Lane `lane/sweep-case-arms`: three slow janitor cases become one test per arm

Read common.md in this folder for the repo, the commit form and the report. Its child-repo part and its list of ids do not apply here.

**Why.** In merge queue run 51997011276 (Dec 26, 2026) the job "Windows: janitor sweep mutation test (1 of 2)" took 24.5 minutes and held the whole queue. A planted fault runs the one test case that its row names. Seconds per case on Windows, from the shard logs of that run (`python3 /tmp/claude-0/s/536499221305/scratchpad/qs/sweepcases.py 51997011276 <a checkout of main>`):

| Case in janitor/test_sweep.py | Seconds | Faults that run it | Together |
|---|---|---|---|
| `test_a_half_removed_tree_is_not_written_back_beside_other_work_a_lock_a_user_or_a_failed_read` | 144 | 6 | 864 |
| `test_a_failed_read_keeps_the_tree_and_is_named` | 46 | 8 | 368 |
| `test_stopped_work_keeps_the_tree_dirty_or_clean` | 36 | 8 | 288 |

All faults together take 2,811 s, so these three are more than half. Each is a loop of arms in one test, in one repository: every arm adds a tree, and each later sweep judges all the earlier trees again.

**The change.** Tests only: janitor/test_sweep.py and the rows of janitor/mutate_sweep.py. No product code.
1. Each arm becomes a test method of its own, with its own repository from `setUp`, so that a sweep judges one tree. Make the methods from the arm tables, so the arms still have one home, and give each a name that says the arm. The suite is split over CI jobs by a rule in its load step: read it, and prove that each new method is found by plain unittest loading, by `-k`, and by the shard split.
2. Each row that names one of the three cases names the arm that kills it, in full. `-k <name>` matches by substring: an arm's name must not be the start of another arm's name, or a fault would run both.
3. Keep what an arm proves only because other trees stand beside it, if one does. Say so and leave that arm with its neighbours.
4. Every assertion, `require` and arm of today stays. No arm is dropped or merged.
5. Same file, one sentence: the docstring near line 18023 says how the suite is shared between CI jobs. Since pull request 5884 three jobs run a third each. Correct it.

If the other cases with the most cost (`test_a_stopped_merge_that_cannot_be_archived_keeps_the_tree`, 27 s by 6; `test_the_cap_takes_the_longest_idle_first_and_the_report_counts_the_rest`, 48 s by 3; `test_a_changed_value_under_a_matched_name_line_keeps_the_tree`, 21 s by 4) hold loops of the same kind, split them the same way. Leave a case alone whose arms need each other.

**Proof.**
- A count: the arms before and after are the same list. Print both lists in your report's log, and give the two numbers.
- `MUTATE_ONLY` runs of the touched rows: each is KILLED by its own arm (`python3 janitor/mutate_sweep.py`, in the background, through `~/.claude/bin/verdict`).
- The new methods pass by class. Time the first case's arms together before and after, on this machine: it took 33.6 s as one test.
- `python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)"` passes. No case is new, so the commit's Red-run line gives the reason and names a planted-fault run that went red.

**Failure classes.** A method made in a loop that closes over the loop's last value, so that all arms test one arm. An arm that never runs. A name that two rows share. A row whose arm passes with the fault in.
