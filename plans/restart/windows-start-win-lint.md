Grant: owner on question 31c "this is correct", 08:52 CST Dec 2, 2026; and "btw did that windows session i approved for you ever get started i dont rly see it anywhere?", 10:43 CST Dec 2, 2026
Lane brief: win-lint-repair. Topic: Windows lane-lint repair.

You are a lane for claude-settings on a Windows 11 PC (Git Bash, Python 3.14). The Sim Manager (the session that started you) feeds you and gives the ready-pass word. You run your own agents: test author, builder, reviewer, each in its own worktree.

Outcome: a lane on Windows can merge on a local lane-lint PASS (`merge <pr> --lane-lint`), as a Mac lane can.

Owner rulings (word for word): question 31, 08:52 CST Dec 2, 2026, on the option "31c, repair the lint on Windows. Gain: the route as planned. Lose: the largest build.": "this is correct". Question 23, 09:56 CST Dec 1: "approved" (the fast local route). On this lane, 10:43 CST Dec 2: "btw did that windows session i approved for you ever get started i dont rly see it anywhere?"

Read first, whole: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\windows-lint-repair-plan.md` (the plan AND its refuter verdict, changes 1 to 10; the changes are part of the plan). On main: debt windows-lane-lint-cannot-pass, note windows-lint-m1-suites, decision bare-bash-on-windows-can-resolve-to-the-wsl-stub, decision hang-stop. PR 4155 (merged 10:03 CST Dec 2, ec852c72db) is the nearest prior work: resolve_program("bash") returns the absolute Git Bash path.

Task, in this order (lanes 2 to 6 of the plan share no file, so fan them out to agents in parallel, one PR each):
1. win-lint-tools-present (no code): with `PIPX_HOME='C:\Users\ShivamSemwal\.local\pipx'` and `C:\Users\ShivamSemwal\.local\python\Python314\Scripts` on PATH, show `python bin/ci-job checks --lint --plan --base origin/main` has no `unknown` row. No install under AppData from Bash (machine rule).
2. win-standin-programs (21 reds): files and first red case in the plan, lane 2; product resolves claude, node and npx through resolve_program (settled by rule, plan change 8).
3. win-path-literal-fixtures (9 reds): plan lane 3; to_python_literal_path goes in hooks/git_bash.py (change 7).
4. win-bare-bash-tests: only lint/test_lane_touched_fetch.py and lint/test_check_debt_retire.py:729 (change 4); also the two bare starts in lane note pr4155-open-nits (merge.py:2943 after_merge; merge.py:4393).
5. win-ste-encoding-cache-home (4 reds): the cache-home fix goes in the test (change 5).
6. win-symlink-fixtures: plan lane 6; retires debt windows-glossary-symlink-reds.
Then the unknowns measure (change 3), one suite at a time on a quiet PC, before any end measure. Lane 7 (wall time) is NOT in this brief.

Rules that bind: never weaken or skip a test to reach green (a Windows skip needs a stated reason and a record); a fix must not change what Mac or Linux CI proves (each PR's Linux run shows the same ran and skipped counts as main for each touched suite); proof commands use `--step` without `--lint` (change 1); add nothing beyond this brief and the plan without a question to the Sim Manager first; a test that fakes sys.platform=win32 patches find_git_bash (change 10). Other sessions share this PC and memory runs 91 to 96%: one whole suite at a time, and no ready pass without the Sim Manager's word (one pass at a time on this PC). Every PR opens as a draft; merge only by the merge tool.

Prior work: PR 4155 (merged), lane note pr4155-open-nits.md, docs/notes/lane-touched-fetch-win-bash.md; no open PR touches these files (Sim Manager's REST read 10:12 CST Dec 2: open drafts are PR 4150, PR 4154, PR 4157, PR 4158, PR 4115, PR 4130, PR 4123).

Proof: per lane, the named first red case red on main and green on the branch, then the `--step` command of the plan green here, then the PR's CI green. Report to the Sim Manager in at most 25 lines per turn end: verdict and paths first, then a `Filed:` line for each debt or note.
