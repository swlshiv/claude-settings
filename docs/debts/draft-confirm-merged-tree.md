# A draft's --confirm and --ready check the head, not the merged tree

**What.** `merge <pr> --confirm` on a draft, and `merge <pr> --ready`, keep the head when it lacks main's tip but merges cleanly, and run the ready checks on the head alone. Neither builds the merge with main and checks that tree. So a lint that fails only on the merged tree passes both and is caught only by main's run after the merge. The ruff errors of pull request 3856 (Nov 24 2026, a function defined twice after a merge of main) are that kind of failure. `merge --lane-lint` is the step the decision names as linting the merged tree.

**Where.** `merge/merge.py`, `draft_step()` (the confirm path and the ready path, which passes `merge_main`; both keep the head when `holds_base` reads a clean merge), and `holds_base()`, the clean-merge proof (rule M3).

**Decision.** `merge-needs-current-base` (rule M3: a clean merge proves the tip adds no clash; it does not run the ready checks on the merged tree). That decision's "Accepted gap" paragraph records this gap as accepted (owner ruling 18:23 CST Nov 25, 2026, "approved").

**Retire.** Not closed. The retire test would be a red case in merge/test_merge.py (not named as a runnable check, since a whole-file run would pass without the case): a draft's `--confirm` whose head merges cleanly with main, and fails a lint only on the merged tree, is refused before the mark. That refusal reverses the accepted gap, so the case cannot be added without the owner's grant. Owner's call: retire this debt as an accepted gap (the decision holds it), or reverse the ruling and add the case.
