# A list that a tool cuts short does not end with its total

**What.** Some tools print part of a list, then stop, or print "and N more". A reader who sees only the end of the output takes it for the whole list. On 2026-12-12 a session read the last lines of the merge tool's output and told the owner five findings. There were 20.

**Where.** The places that cut a list by hand: `hooks/guard_merge.py`, `hooks/hook_text.py`, `hooks/mutate_shared.py`, `hooks/reread_check.py`, `janitor/sweep.py`, `lint/check_red_run.py`, `lint/guard_log_report.py` and `merge/merge.py`.

**Decision.** None yet. The owner asked at 14:02 CST Dec 12, 2026, for a widespread rule that fails on what does not comply, with the old places fixed in place.

**Retire.** One shared helper cuts a list and ends with its total. A check fails on a list cut by hand, red first, in a new suite `lint/test_check_cut_lists.py`. Each place above uses the helper.
