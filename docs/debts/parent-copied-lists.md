# Our own tree holds old copied lists

- **What.** `python3 lint/compliance_probes.py lists .` gives 78 old copies on claude-settings: lists and values typed a second time. An edit of the home leaves the copy behind, and a guard or check that reads the copy then judges by the old list. The checks.yml step `Copied lists check` fails a pull request that adds a copy, changes the strings of a copied list, or touches the line of a copied value; it passes an old list whose strings stay as they were. The `parent` run leaves out `lists` for this. This is no rule for a child, whose old copies count: ours differ for now because they sit mostly in `hooks/` and `lint/`, in guards that other lanes hold.
- **Where.** `PARENT_SKIPS` in lint/compliance_probes.py.
- **Decision.** `copied-lists-fail` (what a change may do to a copied list or value).
- **Retire.** The group `lists` runs on our own tree with no skip: give each copy its home, then take `lists` out of `PARENT_SKIPS`.
