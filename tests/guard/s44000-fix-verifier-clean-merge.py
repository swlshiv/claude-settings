# section 44000
FAMILY = "role-model"
#
# A fix verifier after a clean merge of main (decision pr-review-record: "A clean merge of main takes none.").
# A reviewer spawn whose first non-blank line starts with the fix verifier marker, whose brief
# names two or more commits this checkout holds, by full or short id, is refused when the first-parent walk from the live
# head down reaches the reviewed commits through clean merges of origin's default branch alone. A commit a pass word
# labels is a reviewed commit, and reaching one is enough. An `Owed because:` line allows. Every other shape, and every
# git read that fails, is allowed.
#
# THE FIXTURE. One checkout, FCM_REPO. origin/main is FCM_M3: the root, then M1, M2 and M3, which each touch main.
# FCM_R is the reviewed head, one commit on the root. Every other commit sits above it, or above FCM_R2, which edits
# the line M3 edits. The identity and the dates are fixed, so the shas are fixed, and the build refuses any other set.

FCM_RULE = "fix-verifier-clean-merge"
FCM_REPO = os.path.join(ROOT, "fixcheck", "repo")
FCM_SHIM = os.path.join(ROOT, "fixcheck", "shim")  # a git whose merge-tree fails
FCM_LOG_SHIM = os.path.join(ROOT, "fixcheck", "shim-log")  # a git whose log fails
FCM_WHEN = "1762000000 +0000"

FCM_R = "a0a5c3a1794f564282c025fd73ff12bfdc328505"        # the reviewed head
FCM_R2 = "d794a02ac2c3990bf6b16723b3190823e5a4312a"       # a second reviewed head, whose edit M3 clashes with
FCM_M1 = "3f344428dacaec326d8fc4e32aa31a3c49f05da2"       # a commit of main
FCM_CLEAN1 = "8d4a0301f0b4e15e9dded5943b73ef283e7430d5"   # clean merge of M1 into R
FCM_CLEAN2 = "c29102b18e1459ff3bbc610e7cabc8d811fbc07c"   # clean merge of M2 into CLEAN1
FCM_PLAIN = "55a5179f3e4aea8cdf7026048b43ef5874b47c47"    # a plain commit on R, the first parent of LOW
FCM_TOP = "1e27793d2127ccb996f7f4a439d66eb2beaafc4f"      # a plain commit on CLEAN1
FCM_LOW = "fa589ccaeeedb27cf57a681df3420bb4a884a02c"      # clean merge of M1 into a plain commit on R
FCM_EDITED = "cca1e5af492ae64a60a2e8c50ee607ee4d8ee6bb"   # a merge of M1 into R with no clash and one file more than git's merge
FCM_CLASH = "c65015c65268b21136738cf7153dd7fc4df33a7e"    # a hand-resolved merge of M3 into R2
FCM_OTHER = "733cd158283ddd2f4045638e4d9bce694fcd0435"    # a clean merge, into R, of a branch that is not on origin/main
FCM_FROM_ROOT = "872996aa1f1623e195f163c4feaf5b433c977275"  # a clean merge of M1 into the root, so M1 is its second parent
FCM_UNHELD = "0" + "f" * 39  # a letter and a digit, so it reads as a commit id


def _fcm_commit(name, text, message):
    write(os.path.join(FCM_REPO, name), text)
    _rvw_git(FCM_REPO, "add", "-A")
    _rvw_git(FCM_REPO, "-c", "commit.gpgsign=false", "commit", "-q", "-m", message, when=FCM_WHEN)
    return _rvw_git(FCM_REPO, "rev-parse", "HEAD")


def _fcm_merge(branch, first, second, extra=None, clash=None):
    """A merge commit of `second` into `first` on a new branch. `extra` adds a file to it, `clash` writes the hand
    resolution of the one clash."""
    _rvw_git(FCM_REPO, "checkout", "-q", "-b", branch, first)
    done = _rvw_run(FCM_REPO, ("-c", "commit.gpgsign=false", "merge", "--no-ff", "--no-commit", second), when=FCM_WHEN)
    _rvw_need((done.returncode != 0) == (clash is not None),
              "the merge on %s clashed or not against what it is for: %s" % (branch, done.stdout + done.stderr))
    if clash is not None:
        write(os.path.join(FCM_REPO, "shared.txt"), clash)
    if extra is not None:
        write(os.path.join(FCM_REPO, "extra.txt"), extra)
    _rvw_git(FCM_REPO, "add", "-A")
    _rvw_git(FCM_REPO, "-c", "commit.gpgsign=false", "commit", "-q", "-m", branch, when=FCM_WHEN)
    return _rvw_git(FCM_REPO, "rev-parse", "HEAD")


def _fcm_branch(branch, start):
    _rvw_git(FCM_REPO, "checkout", "-q", "-b", branch, start)


def _fcm_build():
    os.makedirs(FCM_REPO, exist_ok=True)
    _rvw_git(FCM_REPO, "init", "-q", "-b", "main", ".")
    _rvw_git(FCM_REPO, "remote", "add", "origin", RVW_ORIGIN)
    root = _fcm_commit("shared.txt", "one\n", "root")
    _fcm_branch("reviewed", root)
    r = _fcm_commit("feat.txt", "feat\n", "reviewed")
    _fcm_branch("reviewed-2", root)
    r2 = _fcm_commit("shared.txt", "feat\n", "reviewed 2")
    _rvw_git(FCM_REPO, "checkout", "-q", "main")
    m1 = _fcm_commit("main1.txt", "1\n", "m1")
    m2 = _fcm_commit("main2.txt", "2\n", "m2")
    m3 = _fcm_commit("shared.txt", "main\n", "m3")
    _rvw_git(FCM_REPO, "update-ref", "refs/remotes/origin/main", m3)
    _rvw_git(FCM_REPO, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    clean1 = _fcm_merge("clean-1", r, m1)
    clean2 = _fcm_merge("clean-2", clean1, m2)
    _fcm_branch("top", clean1)
    top = _fcm_commit("top.txt", "top\n", "plain on top")
    _fcm_branch("low-plain", r)
    plain = _fcm_commit("low.txt", "low\n", "plain below")
    low = _fcm_merge("low", plain, m1)
    edited = _fcm_merge("edited", r, m1, extra="by hand\n")
    clash = _fcm_merge("clash", r2, m3, clash="both\n")
    _fcm_branch("side", root)
    side = _fcm_commit("side.txt", "side\n", "side")
    other = _fcm_merge("other", r, side)
    from_root = _fcm_merge("from-root", root, m1)
    got = (r, r2, m1, clean1, clean2, plain, top, low, edited, clash, other, from_root)
    want = (FCM_R, FCM_R2, FCM_M1, FCM_CLEAN1, FCM_CLEAN2, FCM_PLAIN, FCM_TOP, FCM_LOW, FCM_EDITED, FCM_CLASH, FCM_OTHER,
            FCM_FROM_ROOT)
    _rvw_need(got == want, "the commits are %r, not the shas the cases name" % (got,))
    # Scope before subject: git itself says which merges are its own, and which branch main holds.
    for merged, first, second, same in ((clean1, r, m1, True), (clean2, clean1, m2, True), (low, plain, m1, True),
                                        (other, r, side, True), (from_root, root, m1, True), (edited, r, m1, False)):
        tree = _rvw_git(FCM_REPO, "merge-tree", "--write-tree", first, second)
        _rvw_need((tree == _rvw_git(FCM_REPO, "rev-parse", merged + "^{tree}")) == same,
                  "the tree of %s is not what its case needs" % merged)
    _rvw_need(_rvw_run(FCM_REPO, ("merge-tree", "--write-tree", r2, m3)).returncode == 1, "R2 and M3 do not clash")
    _rvw_need(_rvw_run(FCM_REPO, ("merge-base", "--is-ancestor", side, "origin/main")).returncode == 1,
              "the side branch is on origin/main")
    _rvw_need(_rvw_run(FCM_REPO, ("cat-file", "-e", FCM_UNHELD + "^{commit}")).returncode != 0,
              "the checkout holds the unheld sha")
    make_git_stand_in(FCM_SHIM, fail_on="merge-tree")
    make_git_stand_in(FCM_LOG_SHIM, fail_on="log")


lazy_fixture([FCM_REPO, FCM_SHIM, FCM_LOG_SHIM], _fcm_build)


def _fcm_brief(*shas, lead="", marker=FIX_VERIFIER):
    return lead + marker + ". Re-check the fix.\nReviewed and live heads: %s\n" % " ".join(shas)


def fcm_case(name, expected, brief, role="reviewer", env_path=None):
    add("fix-verifier clean merge: " + name, expected, rule=FCM_RULE if expected == "deny" else None, tool="Agent",
        config=ROLE_REAL_CFG, cwd=FCM_REPO, env_path=env_path,
        carries=("pr-review-record", "no fix verifier is owed") if expected == "deny" else (),
        **role_input(role, "sonnet", brief))


fcm_case("two clean merges of main above the reviewed head are refused", "deny", _fcm_brief(FCM_R, FCM_CLEAN2))
fcm_case("one clean merge, the live head named first after blank lines, is refused", "deny",
         _fcm_brief(FCM_CLEAN1, FCM_R, lead="\n\n"))
fcm_case("a plain commit on top of a clean merge is allowed", "allow", _fcm_brief(FCM_R, FCM_TOP))
fcm_case("a plain commit under a clean merge is allowed", "allow",
         FIX_VERIFIER + ". Re-check the fix.\nReviewed head: %s\nThe live head is now %s.\n" % (FCM_R[:7], FCM_LOW[:7]))
fcm_case("a later pass on a plain commit under a clean merge, the live head short, is refused", "deny",
         FIX_VERIFIER + ". Re-check the fix.\nReviewed head: round 2 passed on %s; a later fix verifier passed on %s. "
         "The live head is now %s, whose only new commit is a merge of origin/main with no conflict.\n"
         % (FCM_R, FCM_PLAIN, FCM_LOW[:7]))
fcm_case("a named fix under a clean merge, with no pass word, is allowed", "allow", _fcm_brief(FCM_R, FCM_PLAIN, FCM_LOW))
fcm_case("a lint pass on a fix nobody verified, under a clean merge, is allowed", "allow",
         FIX_VERIFIER + " F1. Reviewed head: %s (round 1 FAIL). Fix: %s. Lint passed on %s. Live head: %s.\n"
         % (FCM_R[:9], FCM_PLAIN[:9], FCM_PLAIN[:9], FCM_LOW[:9]))
fcm_case("a brief that says no fix verifier passed on the fix is allowed", "allow",
         FIX_VERIFIER + ". Reviewed head: %s (round 1 FAIL). No fix verifier passed on %s. Live head: %s.\n"
         % (FCM_R[:9], FCM_PLAIN[:9], FCM_LOW[:9]))
fcm_case("an agent's worktree path and a session id beside the two heads do not lift the refusal", "deny",
         _fcm_brief(FCM_R, FCM_CLEAN2) + "Work in .claude/worktrees/agent-a381cce0374d6d97c. "
         "Session 79c7c475-3897-4880-8765-44f3c9660fcb.\n")
fcm_case("both heads named by short ids are refused", "deny", _fcm_brief(FCM_R[:7], FCM_CLEAN2[:7]))
fcm_case("a hand-resolved clash is allowed", "allow", _fcm_brief(FCM_R2, FCM_CLASH))
fcm_case("a merge edited with no clash is allowed", "allow", _fcm_brief(FCM_R, FCM_EDITED))
fcm_case("a clean merge of a branch main lacks is allowed", "allow", _fcm_brief(FCM_R, FCM_OTHER))
fcm_case("an ancestor off the first-parent line is allowed", "allow", _fcm_brief(FCM_M1, FCM_CLEAN1))
fcm_case("a clean merge whose second parent is the older commit is allowed", "allow", _fcm_brief(FCM_M1, FCM_FROM_ROOT))
fcm_case("a brief naming one commit is allowed", "allow", _fcm_brief(FCM_CLEAN1))
fcm_case("a brief naming three commits with only clean merges between them is refused", "deny",
         _fcm_brief(FCM_R, FCM_CLEAN1, FCM_CLEAN2))
fcm_case("a commit the checkout lacks is allowed", "allow", _fcm_brief(FCM_R, FCM_CLEAN2, FCM_UNHELD))
fcm_case("a builder with the same brief is allowed", "allow", _fcm_brief(FCM_R, FCM_CLEAN2), role="builder")
fcm_case("a reviewer with the marker on line two only is allowed", "allow",
         _fcm_brief(FCM_R, FCM_CLEAN2, lead="Review the whole diff.\n"))
fcm_case("an Owed because line lifts the refusal of two clean merges", "allow",
         _fcm_brief(FCM_R, FCM_CLEAN2) + "  Owed because: the log is a FAIL that main fixes\n")
if os.name == "nt":
    skip_case("fix-verifier clean merge: a merge-tree read that fails is allowed", NO_STAND_IN)
    skip_case("fix-verifier clean merge: a log read that fails is allowed", NO_STAND_IN)
else:
    fcm_case("a merge-tree read that fails is allowed", "allow", _fcm_brief(FCM_R, FCM_CLEAN2), env_path=FCM_SHIM)
    fcm_case("a log read that fails is allowed", "allow", _fcm_brief(FCM_R, FCM_CLEAN2), env_path=FCM_LOG_SHIM)
