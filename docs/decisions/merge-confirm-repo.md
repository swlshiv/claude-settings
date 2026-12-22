# A cloud merge confirm acts only from a checkout that proves the session

## The ruling

Orchestrator call (lane merge-repo-dir-flag); the owner may rule otherwise. Guard rule id `merge-confirm-repo`, verdict deny. It runs beside `merge-role-proof`, after the merge-checks guard.

The mistake: a session runs `merge <pr> --confirm` in a checkout it holds no right in. The cloud allow rule for `merge * --confirm` (`merge/cloud_allow.json`) takes any arguments. Once the merge tool takes `-C PATH` / `--repo-dir PATH`, only the runner's own care keeps the merge in its own repo. The role check proves the tier, not the repo.

The harm: an unreviewed merge to another repo's main. A build's reviews, lock and checks belong to one repo.

The incident, 2026-11-03 16:15 CST: a batch runner merged mailaudit PR #185 with `cd <mailaudit checkout> && merge 185 --confirm` from a session whose tags named claude-settings. The merge tool read the checkout from the process directory, so the `cd` was the only way to name another repo. A flag makes the same act shorter to type.

The rule:

- It judges a segment that runs the merge tool with `--confirm` or `--ready`, in a cloud session (`CLAUDE_CODE_REMOTE=true`). `--lane-lint` merges no pull request and is not judged.
- Outside the cloud the guard judges nothing here: the merge tool judges a local `--confirm` by the batch-runner lease the session holds (`merge.py` `local_batch_runner_record`, decision `lease`). A session with no such lease is not judged, so today's prompt stands.
- The checkout is the `-C` / `--repo-dir` value, read with the merge tool's own parser (`merge.build_parser`). A glued `-C`, the `=` form, the last of repeated flags and a flag after the PR number read as the tool reads them. With no flag, the checkout is the `cd X &&` directory of the command, else the working directory.
- A merge inside a subshell paren or a `bash -c`, `sh -c` or `eval` string is judged as a bare one is: the guard unwraps it (`inner_commands`) and carries the `cd` of its segment into the script.
- The merge tool takes no flag prefix (`allow_abbrev=False`): `--conf` or `--repo` is an error, never the flag it starts, so the guard and the tool read one spelling. Main accepted prefixes; this lane refuses them.
- The repo is `git_reads.github_repo` of that checkout, the one reading the roadmap build and `lane-repo-tag` share.
- The merge passes only on one of two arms, and no tag proves either (owner ruling 992a; ruling own-998-b-lane-branch-proof). The lane arm: the checkout's origin is `LANE_MERGE_REPO` and its branch is one of the lane branches of the lane's step (`_lane_branch_proves`; the step is the call's `--step` under `--role lane`, else the step in the lane role file, `lane_role_record`). The lease arm: the session holds a live hat lease on that checkout's origin (decision `session-tiers`, Cloud merge proof).
- It fails closed inside the clause: an unreadable checkout, an empty flag value, flags the parser refuses and any read error are each a refusal, as in `merge-role-proof`. No record is read, so a cloud session with no `get_session` record passes on either arm alone.
- The reason names the rule and the remedy (a lane checks out its lane branch; any other session takes a hat lease or hands the pull request to a batch runner). The reason text still names that role, which is retired (ruling `own-eliminate-batch-runner`). It never names the refused path or repo, so a session does not learn a retry target.

A session that merges a second checkout runs `~/.claude/bin/merge -C <checkout> <pr> --confirm`, never `cd X && merge`. In a cloud session it needs a merge role proved on that checkout: the step's lane branch, or a hat lease that the session holds on that checkout's origin (`hooks/guard_merge.py`, the lease arm). The batch runner role is retired (ruling `own-eliminate-batch-runner`), and its lease still counts in that arm. It runs in the foreground (Bash timeout up to 600000), never with `run_in_background`. Measured 2026-11-03 16:56 CST in a cloud auto-mode session: the foreground `merge N --confirm` matched the allow rule and ran. The same command with `run_in_background: true` went to the auto-mode classifier, which refused it. No code change follows from this.

Kind: build
Plan: docs/decisions/merge-confirm-repo.md#the-ruling (all)
Home: hooks/guard_merge.py
