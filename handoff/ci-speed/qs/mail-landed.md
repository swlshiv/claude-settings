@@NOW@@. Both are on main since 01:16 CST Dec 25:

- **PR 5835** (merge commit ca2a0b967d), the pick check that is fair to a child repo: your lane 4 of the shared picker can start. Measured on their main: degen 29 to 11 findings, mailaudit 84 to 54.
- **PR 5834** (merge commit a4fc8c6a61), the start line of a child repo and the joined compliance rows. A session that starts in a child repo now sees what that repo lacks. Run `python3 <claude-settings>/lint/compliance_probes.py lag .` in the repo first: each line names its own fix. The queue row reads a repo with no merge queue right, and the app rows read the project file.

Next from me, in this order: `lane/shared-row-by-path` (an exception row is judged by its own files, my mail ef02c1605190), then the small compliance findings. One of those changes how a private repo with its CI off reads: `queue-ready` and `ios: ci checks` become the known gap that `pull-request` already is. home, ios-adblock and degen are the real cases, so fix nothing there for those two lines.

Tell me when your pass has ended in each of ios-adblock, home, degen and mailaudit. I start in banchi and q_max now.
