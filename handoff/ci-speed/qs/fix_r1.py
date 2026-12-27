def sub(p, a, b):
    s = open(p).read()
    assert s.count(a) == 1, (p, s.count(a), a[:90])
    open(p, 'w').write(s.replace(a, b))


D = 'docs/debts/classic-readers-miss-rulesets.md'
sub(D, '**Retire.** `test_ruleset_readers.py` is written. It fails while', '**Retire.** Write `test_ruleset_readers.py`: there is no such file yet. It fails while')

A = 'skills/compliance-check/arrives.md'
sub(A, "| Deletion and force-push blocks on `main` | `protect.py` of skill `project-ops`, from the owner's computer | only Claude's own guard protects `main` |",
    "| Merge queue on `main`, with `all-jobs-passed` required | `protect.py --queue` of skill `project-ops`, from the owner's computer | a pull request merges on the merge tool's own proof |")
sub(A, "- Actions secrets and repo settings on GitHub.\n",
    "- a ruleset that blocks deletion and force-push of `main`, from the owner's computer. No tool writes this form for a repo\n"
    "  with no queue: `protect.py` also requires a check (decision `main-branch-protection`). With no ruleset, only Claude's\n"
    "  own guard protects `main`;\n"
    "- Actions secrets and repo settings on GitHub.\n")
sub(A, '2. In claude-settings, by one pull request: `python3 lint/children.py add`, and a `REPLAY_PROFILES` entry.',
    '2. In claude-settings, by one pull request: `python3 lint/children.py add <owner>/<name> <YYYY-MM-DD>`, and a\n'
    '   `REPLAY_PROFILES` entry in `hooks/mutate_guard.py`.')
sub(A, '4. Add the workflows of skill `ci-hygiene` and `.github/stamp.json`. An iPhone app starts from skill `ios-apps`.\n'
       '5. Block deletion and force-push of `main`, and add the merge queue (decision `main-branch-protection`).\n',
    '4. Add the workflows of skill `ci-hygiene` and `.github/stamp.json`. An iPhone app starts from skill `ios-apps`. In a\n'
    '   private repo the workflows start by hand only, and `merge.requiredChecks` is `"none"`, until the repo passes step 6\n'
    '   and the owner is told (decision `private-repos-no-ci`).\n'
    "5. From the owner's computer: block deletion and force-push of `main`. A public repo also gets its merge queue, once a\n"
    '   workflow has a `merge_group` trigger. A private repo gets no queue yet (debt `private-repo-queue-clash`).\n')

P = 'skills/compliance-check/probes.md'
sub(P, "Neither one is a gap, and a 403 is unknown. The fix is `protect.py`, from the owner's computer.",
    "A `main` that lacks either block is a gap. A 404 on the second read means that there is no classic protection. A 403 is unknown. "
    "The fix is made on the owner's computer, and `arrives.md` says how.")
sub(P, 'says that this clone has no such branch: fetch it.', 'says that this clone has no such branch: run the check in a clone that holds every branch.')
sub(P, "| Roles | `git log --oneline -40 origin/main`, and the commits of its last few pull requests |",
    "| Roles | `git log -40 --format='%h %s%n%(trailers:key=Red-run)' origin/main` |")
sub(P, "| Roles | `grep -nE -e 'SUBAGENT_MODEL'", "| Roles | `grep -snE -e 'SUBAGENT_MODEL'")
sub(P, '| no hit; or a raise of the agent model', '| no hit, read as `pass - n/a: no raise`; or a raise of the agent model')
sub(P, '| `check_silent_undo.py --history --window 0` | no unjudged hit. Run it with no range:', '| `check_silent_undo.py --history --window 0`, in the background: it can take over 10 minutes on a long history, and a run that does not end is unknown | no unjudged hit. Run it with no range:')

S = 'skills/compliance-check/SKILL.md'
sub(S, '''The one file you write in the
child is the scorecard of step 4, committed on a branch, never on its `main`. Never fetch or run a `--fix` there, and
edit no other file.''', '''You write one file in the
child, the scorecard of step 4. Commit it in a worktree of its own, on a new branch, and open a draft pull request. The
strict command names the one other commit, for a private repo. Never fetch or run a `--fix` there, and edit nothing else.''')
sub(S, '''   `building-comments-say-why`, and `actions/stamp` holds `git-slug-then-claim-number`. Any other''', '''   `building-comments-say-why`, `actions/stamp` holds `git-slug-then-claim-number`, and `actions/ste-lint` holds
   `output-write-in-ste`. Any other''')
sub(S, '''Make the commit that turns CI on in the local clone,
read the hand rows and run strict on that commit (decision `strict-run`). On a pass, tell the owner, and push it on his
word (decision `private-repos-no-ci`).''', '''In a separate local
clone, make the commit that turns CI on: the pull request and `merge_group` triggers, and `requiredChecks` `"first-proof"`.
Read the hand rows and run strict on that commit (decision `strict-run`). Do not push it. On a pass, tell the owner, and
push it on his word (decision `private-repos-no-ci`).''')
