# section 43886
FAMILY = "push-delete"
#
# Step delete-needs-archive-copy: a push that deletes a remote branch X is refused when nothing keeps X's head at delete
# time. Covered: the head is contained in refs/remotes/origin/<default> or in any refs/remotes/origin/archive/* ref other
# than those the delete removes, since those refs go with the delete. So refs that one command deletes are no copy of
# each other. The same command may cover X by pushing X to archive/X joined by `&&` before the delete, since that archive
# ref does not exist yet when the guard runs. A delete ahead of its archive push, or after an archive push of another
# branch, leaves X uncovered, so it is refused. X with no local tracking ref is allowed: its head cannot be read, and the
# guard makes no network read. A PowerShell call gets the same copy check.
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
    stops at parked-work. ghost-work has no ref at all, locally or on the remote. archive/merged-work holds merged-work's
    head, which origin/main holds too. archive/shelved-copy holds parked-work's head, as archive/shelved does.
    lone-archived's one commit goes to archive/lone-archived and to no other ref. twin-work's one commit goes to
    archive/twin-a and to archive/twin-b, two names that share one head and no other ref."""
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
    _delarc_git("push", "-q", "origin", "merged-work:refs/heads/archive/merged-work")
    _delarc_git("push", "-q", "origin", "parked-work:refs/heads/archive/shelved-copy")
    _delarc_git("checkout", "-q", "-b", "lone-archived")
    write(os.path.join(DELARC_REPO, "lone.txt"), "kept on archive/lone-archived and nowhere else\n")
    _delarc_git("add", "lone.txt")
    _delarc_git(*IDENT, "commit", "-q", "-m", "lone-archived's only copy")
    _delarc_git("push", "-q", "origin", "lone-archived:refs/heads/archive/lone-archived")
    _delarc_git("checkout", "-q", "main")
    _delarc_git("checkout", "-q", "-b", "twin-work")
    write(os.path.join(DELARC_REPO, "twin.txt"), "kept on archive/twin-a and archive/twin-b and nowhere else\n")
    _delarc_git("add", "twin.txt")
    _delarc_git(*IDENT, "commit", "-q", "-m", "twin-work's only copy")
    _delarc_git("push", "-q", "origin", "twin-work:refs/heads/archive/twin-a")
    _delarc_git("push", "-q", "origin", "twin-work:refs/heads/archive/twin-b")
    _delarc_git("checkout", "-q", "main")
    # Read back what each case judges (P7): the refs that exist, and no ref for ghost-work.
    for ref in ("refs/remotes/origin/merged-work", "refs/remotes/origin/open-work",
                "refs/remotes/origin/parked-work", "refs/remotes/origin/archive/shelved",
                "refs/remotes/origin/archive/merged-work", "refs/remotes/origin/archive/shelved-copy",
                "refs/remotes/origin/archive/lone-archived",
                "refs/remotes/origin/archive/twin-a", "refs/remotes/origin/archive/twin-b"):
        if run_vcs(DELARC_REPO, "rev-parse", "--verify", "-q", ref).returncode != 0:
            sys.exit("fixture setup failed in build_fixtures: %s must exist in the delete checkout" % ref)
    if run_vcs(DELARC_REPO, "rev-parse", "--verify", "-q", "refs/remotes/origin/ghost-work").returncode == 0:
        sys.exit("fixture setup failed in build_fixtures: ghost-work must have no ref in the delete checkout")
    # origin/main covers merged-work and archive/shelved does not, and origin/main does not cover open-work. A case
    # judges the default arm and the archive arm apart only if these hold. lone-archived's head sits on no other ref,
    # so its own archive ref is its only copy, and archive/shelved covers the head of archive/shelved-copy alone.
    for head, ancestor, holds in (("refs/remotes/origin/merged-work", "refs/remotes/origin/main", True),
                                  ("refs/remotes/origin/merged-work", "refs/remotes/origin/archive/shelved", False),
                                  ("refs/remotes/origin/open-work", "refs/remotes/origin/main", False),
                                  ("refs/remotes/origin/archive/merged-work", "refs/remotes/origin/main", True),
                                  ("refs/remotes/origin/archive/shelved", "refs/remotes/origin/archive/shelved-copy", True),
                                  ("refs/remotes/origin/archive/lone-archived", "refs/remotes/origin/main", False),
                                  ("refs/remotes/origin/archive/lone-archived", "refs/remotes/origin/archive/shelved", False),
                                  ("refs/remotes/origin/archive/lone-archived", "refs/remotes/origin/archive/shelved-copy", False),
                                  ("refs/remotes/origin/archive/lone-archived", "refs/remotes/origin/archive/merged-work", False),
                                  ("refs/remotes/origin/archive/twin-a", "refs/remotes/origin/main", False),
                                  ("refs/remotes/origin/archive/twin-a", "refs/remotes/origin/archive/shelved", False),
                                  ("refs/remotes/origin/archive/twin-a", "refs/remotes/origin/archive/twin-b", True)):
        if (run_vcs(DELARC_REPO, "merge-base", "--is-ancestor", head, ancestor).returncode == 0) != holds:
            sys.exit("fixture setup failed in build_fixtures: %s must %s %s in the delete checkout"
                     % (head, "be contained in" if holds else "not be contained in", ancestor))


lazy_fixture([DELARC_REMOTE, DELARC_REPO], build_delarc)


def delarc_refused(name, command, lacks=(), names=("open-work",), tool="Bash"):
    """One refusal, judged on the rule, the remedy's `&&` and the uncovered branch's name. `lacks` names fragments the
    reason must not carry, `names` the branches the reason must name, and `tool` the tool that sent the call."""
    sh("delete-archive: " + name, command, "deny", DELARC_RULE, tool=tool, cwd=DELARC_REPO,
       carries=tuple(names) + (DELARC_REMEDY,), lacks=lacks)


def delarc_allowed(name, command, tool="Bash"):
    """One control: an allow that must print nothing."""
    sh("delete-archive: " + name, command, "allow", tool=tool, cwd=DELARC_REPO, silent=True)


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
# The deleted ref is no copy of its own head. archive/lone-archived holds the only copy of lone-archived's head, and the
# delete removes that ref, so the deny holds although the ref itself sits under archive/.
delarc_refused("--delete of archive/lone-archived, whose head is on no other ref, is denied",
               VCS + " push origin --delete archive/lone-archived", names=("archive/lone-archived",))
# twin-work's one head sits on archive/twin-a and archive/twin-b and on no other ref. Each name's only other copy is
# the other name's ref, which the same command removes, so the delete leaves both with no copy and is refused.
delarc_refused("--delete of archive/twin-a and archive/twin-b, one head on no other ref, is denied",
               VCS + " push origin --delete archive/twin-a archive/twin-b", names=("archive/twin-a", "archive/twin-b"))
delarc_refused("--delete of archive/twin-a, then of archive/twin-b, joined by && is denied",
               VCS + " push origin --delete archive/twin-a && " + VCS + " push origin --delete archive/twin-b",
               names=("archive/twin-a", "archive/twin-b"))
# The same copy check runs for a PowerShell call: open-work's head is on no default and no archive ref.
delarc_refused("PowerShell --delete of open-work, whose head is uncovered, is denied",
               VCS + " push --delete origin open-work", tool="PowerShell")

# ALLOWED. Each is a control that holds on main today and must hold after the rule lands.
# merged-work's head is contained in origin/main.
delarc_allowed("--delete of a head merged into the default branch is allowed", VCS + " push --delete origin merged-work")
# parked-work's head is on origin/archive/shelved, an archive name other than its own.
delarc_allowed("--delete of a head on origin/archive/<another name> is allowed", VCS + " push --delete origin parked-work")
# archive/merged-work's head is on origin/main, which the delete leaves in place.
delarc_allowed("--delete of archive/merged-work, whose head is on the default branch, is allowed",
               VCS + " push origin --delete archive/merged-work")
# archive/shelved's head is also on archive/shelved-copy, another archive ref that the delete leaves in place.
delarc_allowed("--delete of archive/shelved, whose head is on another archive ref, is allowed",
               VCS + " push origin --delete archive/shelved")
# Only one of the two names is deleted: archive/twin-b keeps the head, so the copy check allows the delete.
delarc_allowed("--delete of archive/twin-a alone, with archive/twin-b kept, is allowed",
               VCS + " push origin --delete archive/twin-a")
# The PowerShell call is covered: parked-work's head is on origin/archive/shelved, an archive name other than its own.
delarc_allowed("PowerShell --delete of parked-work, whose head is on an archive ref, is allowed",
               VCS + " push --delete origin parked-work", tool="PowerShell")
# ghost-work has no local tracking ref, so its head cannot be read and the guard allows.
delarc_allowed("--delete of a branch with no local tracking ref is allowed", VCS + " push --delete origin ghost-work")
# The archive push of X joined by && before X's delete covers X, as archive-push-gates-delete already reads it.
delarc_allowed("archive push of open-work, then --delete of open-work joined by && is allowed",
               VCS + " push origin open-work:refs/heads/archive/open-work && " + VCS + " push --delete origin open-work")
# The same pair joined by ; stays refused by archive-push-gates-delete, as it is today: the rule name does not change.
sh("delete-archive: archive push of open-work, then --delete joined by ; keeps the archive-push-gates-delete deny",
   VCS + " push origin open-work:refs/heads/archive/open-work; " + VCS + " push --delete origin open-work",
   "deny", DELARC_RULE, cwd=DELARC_REPO, carries=(DELARC_REMEDY,))


# The refusal prints the whole line to run, with <name> as its placeholder. The case fills that line, as an agent would,
# and the guard allows it.
DELARC_LINE = ("git fetch origin +<name>:refs/remotes/origin/<name> && "
               "git push origin origin/<name>:refs/heads/archive/<name> "
               "&& git push origin --delete <name>")


def delarc_printed_line():
    materialize(DELARC_REPO)
    got, reason = _decide_full("Bash", DELARC_REPO, command=VCS + " push --delete origin open-work")
    if got != "deny" or DELARC_RULE not in reason:
        return False, "setup: the delete of open-work is %s, want a deny by the rule (%s)" % (got, reason[:100])
    if "`%s`" % DELARC_LINE not in reason:
        return False, "the refusal does not print the line to run, %r (%s)" % (DELARC_LINE, reason[:300])
    got, reason = _decide_full("Bash", DELARC_REPO, command=DELARC_LINE.replace("<name>", "open-work"))
    if got != "allow":
        return False, "the printed line, filled in, is %s, want allow (%s)" % (got, reason[:200])
    return True, "the refusal prints the line to run, and that line passes"


DELARC_PRINTED = "delete-archive: the line the refusal prints, filled in, passes the guard"
# Joined like section 43741's log checks: LOG_CHECKS directly, the label's family set on LOG_FAMILY.
LOG_CHECKS = LOG_CHECKS + ((DELARC_PRINTED, delarc_printed_line),)
LOG_FAMILY[DELARC_PRINTED] = FAMILY
