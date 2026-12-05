# section 43886
FAMILY = "push-delete"
#
# Step delete-needs-archive-copy: a push that deletes a remote branch X is refused when nothing keeps X's head at delete
# time. Covered: the head is contained in refs/remotes/origin/<default> or in any refs/remotes/origin/archive/*. The same
# command may cover X by pushing X to archive/X joined by `&&` before the delete, since that archive ref does not exist
# yet when the guard runs. A delete ahead of its archive push, or after an archive push of another branch, leaves X
# uncovered, so it is refused. X with no local tracking ref is allowed: its head cannot be read, and the guard makes no
# network read.
DELARC_RULE = "archive-push-gates-delete"  # glossary-ok: the pinned rule id, the step slug
DELARC_REMEDY = "&&"
DELARC_REMOTE = os.path.join(ROOT, "delarc-remote.git")  # a bare remote: real remote-tracking refs for the guard to read
DELARC_REPO = os.path.join(ROOT, "delarc-repo")          # the checkout the cases run from, on main


def _delarc_git(*args):
    """One git call in the delete checkout. A failure stops the suite: a case would judge a fixture that is not built."""
    done = run_vcs(DELARC_REPO, *args)
    if done.returncode != 0:
        sys.exit("fixture setup failed in build_fixtures: git %s in the delete checkout failed. stderr: %s"
                 % (" ".join(args), done.stderr.strip()))


def build_delarc():
    """A bare remote and a checkout on main, pushed. open-work has one commit on no default and no archive ref.
    parked-work has one commit, on archive/shelved (a name other than its own). Then main moves past parked-work's base,
    and merged-work sits at main's new head: origin/main covers it, and no archive branch does, since archive/shelved
    stops at parked-work. ghost-work has no ref at all, locally or on the remote."""
    os.makedirs(DELARC_REMOTE, exist_ok=True)
    run_vcs(DELARC_REMOTE, "init", "-q", "--bare")
    make_repo(DELARC_REPO, {"base.txt": "base\n"})
    _delarc_git("remote", "add", "origin", slash(DELARC_REMOTE))
    _delarc_git("push", "-q", "origin", "main")
    _delarc_git("remote", "set-head", "origin", "main")
    _delarc_git("checkout", "-q", "-b", "open-work")
    write(os.path.join(DELARC_REPO, "open.txt"), "found on no default and no archive ref\n")
    _delarc_git("add", "open.txt")
    _delarc_git(*IDENT, "commit", "-q", "-m", "open-work's only copy")
    _delarc_git("push", "-q", "origin", "open-work")
    _delarc_git("checkout", "-q", "main")
    _delarc_git("checkout", "-q", "-b", "parked-work")
    write(os.path.join(DELARC_REPO, "parked.txt"), "kept on archive/shelved\n")
    _delarc_git("add", "parked.txt")
    _delarc_git(*IDENT, "commit", "-q", "-m", "parked-work's commit")
    _delarc_git("push", "-q", "origin", "parked-work")
    _delarc_git("push", "-q", "origin", "parked-work:refs/heads/archive/shelved")
    _delarc_git("checkout", "-q", "main")
    # main moves past parked-work's base, so merged-work's head is on origin/main and on no archive branch.
    write(os.path.join(DELARC_REPO, "main.txt"), "main's second commit\n")
    _delarc_git("add", "main.txt")
    _delarc_git(*IDENT, "commit", "-q", "-m", "main's second commit")
    _delarc_git("push", "-q", "origin", "main")
    _delarc_git("checkout", "-q", "-b", "merged-work")
    _delarc_git("push", "-q", "origin", "merged-work")
    _delarc_git("checkout", "-q", "main")
    # Read back what each case judges (P7): the four refs that exist, and no ref for ghost-work.
    for ref in ("refs/remotes/origin/merged-work", "refs/remotes/origin/open-work",
                "refs/remotes/origin/parked-work", "refs/remotes/origin/archive/shelved"):
        if run_vcs(DELARC_REPO, "rev-parse", "--verify", "-q", ref).returncode != 0:
            sys.exit("fixture setup failed in build_fixtures: %s must exist in the delete checkout" % ref)
    if run_vcs(DELARC_REPO, "rev-parse", "--verify", "-q", "refs/remotes/origin/ghost-work").returncode == 0:
        sys.exit("fixture setup failed in build_fixtures: ghost-work must have no ref in the delete checkout")
    # origin/main covers merged-work and archive/shelved does not, and origin/main does not cover open-work. A case
    # judges the default arm and the archive arm apart only if these hold.
    for head, ancestor, holds in (("refs/remotes/origin/merged-work", "refs/remotes/origin/main", True),
                                  ("refs/remotes/origin/merged-work", "refs/remotes/origin/archive/shelved", False),
                                  ("refs/remotes/origin/open-work", "refs/remotes/origin/main", False)):
        if (run_vcs(DELARC_REPO, "merge-base", "--is-ancestor", head, ancestor).returncode == 0) != holds:
            sys.exit("fixture setup failed in build_fixtures: %s must %s %s in the delete checkout"
                     % (head, "be contained in" if holds else "not be contained in", ancestor))


lazy_fixture([DELARC_REMOTE, DELARC_REPO], build_delarc)


def delarc_refused(name, command, lacks=()):
    """One refusal, judged on the rule, the remedy's `&&` and the uncovered branch's name. `lacks` names fragments the
    reason must not carry."""
    sh("delete-archive: " + name, command, "deny", DELARC_RULE, cwd=DELARC_REPO,
       carries=("open-work", DELARC_REMEDY), lacks=lacks)


def delarc_allowed(name, command):
    """One control: an allow that must print nothing."""
    sh("delete-archive: " + name, command, "allow", cwd=DELARC_REPO, silent=True)


# REFUSED. open-work's head is on no default and no archive ref, so no copy survives the delete.
delarc_refused("--delete of an uncovered head is denied", VCS + " push --delete origin open-work")
delarc_refused("colon delete of an uncovered head is denied", VCS + " push origin :open-work")
# The delete runs before the archive push that would keep the head, so nothing covers it when the delete runs.
delarc_refused("--delete of open-work before its archive push, joined by && is denied",
               VCS + " push --delete origin open-work && " + VCS + " push origin open-work:refs/heads/archive/open-work")
delarc_refused("--delete of open-work before its archive push, joined by ; is denied",
               VCS + " push --delete origin open-work; " + VCS + " push origin open-work:refs/heads/archive/open-work")
# An archive push of another branch covers that branch, not open-work.
delarc_refused("archive push of merged-work, then --delete of open-work joined by && is denied",
               VCS + " push origin merged-work:refs/heads/archive/merged-work && " + VCS + " push --delete origin open-work")
# One uncovered branch in a delete of several: the deny names that branch and no other.
delarc_refused("several branches, merged-work first and open-work uncovered, names open-work only",
               VCS + " push --delete origin merged-work open-work", lacks=("merged-work",))
delarc_refused("several branches, open-work uncovered first and merged-work second, names open-work only",
               VCS + " push --delete origin open-work merged-work", lacks=("merged-work",))

# ALLOWED. Each is a control that holds on main today and must hold after the rule lands.
# merged-work's head is contained in origin/main.
delarc_allowed("--delete of a head merged into the default branch is allowed", VCS + " push --delete origin merged-work")
# parked-work's head is on origin/archive/shelved, an archive name other than its own.
delarc_allowed("--delete of a head on origin/archive/<another name> is allowed", VCS + " push --delete origin parked-work")
# ghost-work has no local tracking ref, so its head cannot be read and the guard allows.
delarc_allowed("--delete of a branch with no local tracking ref is allowed", VCS + " push --delete origin ghost-work")
# The archive push of X joined by && before X's delete covers X, as archive-push-gates-delete already reads it.
delarc_allowed("archive push of open-work, then --delete of open-work joined by && is allowed",
               VCS + " push origin open-work:refs/heads/archive/open-work && " + VCS + " push --delete origin open-work")
# The same pair joined by ; stays refused by archive-push-gates-delete, as it is today: the rule name does not change.
sh("delete-archive: archive push of open-work, then --delete joined by ; keeps the archive-push-gates-delete deny",
   VCS + " push origin open-work:refs/heads/archive/open-work; " + VCS + " push --delete origin open-work",
   "deny", DELARC_RULE, cwd=DELARC_REPO, carries=(DELARC_REMEDY,))
