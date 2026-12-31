# A cloud merge confirm acts only from a checkout that proves the session

## The ruling

Owner, 23:29 CST Dec 23 2026, relayed (ruling `own-cloud-merges-in-any-repo`): "Approved, just like claude-settings", to: "a) Yes, lift it (recommended). Gain: cloud work in banchi finishes without your computer. Lose: some protection against merging in the wrong repo, which happened once, on Nov 3."

In each repo of the owner's that the child list names, a cloud lane merges its own pull request and marks it ready, as it does in claude-settings. The rest of this record is an orchestrator call, which the owner may rule otherwise. Guard rule id `merge-confirm-repo`, verdict deny. It runs beside `merge-role-proof`, after the merge-checks guard.

The mistake: a session runs `merge <pr> --confirm` in a checkout it holds no right in. The harm: an unreviewed merge to another repo's main. The incident, 2026-11-03 16:15 CST: a batch runner in a claude-settings session merged mailaudit PR #185 with `cd <mailaudit checkout> && merge 185 --confirm`.

The rule:

- It judges a segment that runs the merge tool with `--confirm` or `--ready`, in a cloud session. `--lane-lint` merges no pull request and is not judged. A local session is not judged (decision `lease`).
- The checkout is the `-C` / `--repo-dir` value, else the `cd X &&` directory, else the working directory. The merge tool's own parser reads the flags, and it takes no flag prefix. A merge inside a paren, `bash -c`, `sh -c` or `eval` is judged as a bare one is.
- Two arms pass, and no tag proves either (rulings 992a and own-998-b-lane-branch-proof): the lane arm and the lease arm.
- The lane arm: the checkout's origin is a repo of the owner's, and its branch is one of the lane branches of the lane's step. The step is the call's `--step` under `--role lane`, else the step of the lane role file, else the slug of that checkout's `lane/<slug>` branch (owner, 00:26 CST Dec 28 2026: a lane whose brief omits the record command still merges). The merge tool reads it the same way (`merge/merge_role.py` `lane_record`).
- The repos are claude-settings and each repo of the child list (`lint/children.py` `merge_repos`) that decision `standing-merge-grant` counts as the owner's. A list that cannot be read leaves claude-settings alone. The guard reads the list from a claude-settings clone, never from the call's checkout. It reads the origin URL, never the layout extras.
- Outside claude-settings the checkout's branch is also the pull request's own head branch, and the head and base sit in the checkout's repo. A lane names its own step, so a check of the checkout's branch alone would let a lane pass from a checkout on `main`. In claude-settings a lane may confirm any ready pull request ("any PR, correct", decision `standing-merge-grant`).
- The merge tool holds a lane to the same repos and, outside claude-settings, the same head branch and repo (`merge/merge_role.py` `lane_own_pr_refusal`). It also refuses a claude-settings pull request from a checkout of another listed repo.
- The lease arm: the session holds a live hat lease on the checkout's origin (decision `session-tiers`, Cloud merge proof).
- Every merge check stays: review record, head binding, green run, role and step proof.
- It fails closed: an unreadable checkout, an empty flag value, flags the parser refuses and any read error are each a refusal.
- The reason names the rule and the remedy. It never names the refused path or repo.
- The reason also says which lane step is on record when that step is the cause (`_step_note` in `hooks/guard_merge.py`): the step, the checkout's branch and `~/.claude/bin/merge --role lane --step <step of that branch>` in its own call. It says so when the checkout is on no `lane/<slug>` branch. It prints the remedy only in a listed repo, and never changes the verdict.

A session that merges a second checkout runs `~/.claude/bin/merge -C <checkout> <pr> --confirm`, never `cd X && merge`. The merge runs in the foreground (Bash timeout up to 600000), never with `run_in_background`: measured 2026-11-03 16:56 CST, the auto-mode classifier refused the background form.

Kind: build
Plan: docs/decisions/merge-confirm-repo.md#the-ruling (all)
Home: hooks/guard_merge.py
