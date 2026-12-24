# section 43851
FAMILY = "dispatch-pr-head"
#
# `dispatch-pr-head`. A `gh workflow run <workflow> --ref X` is refused when X, or a local branch at X's commit, is the head of an
# open pull request whose head already shows a run: in progress, queued or completed. A manual run on that commit attaches its check runs to the pull request's
# head, so a red job in it blocks the merge until the head moves. The refusal names the way out: a new branch with one empty commit
# on top, run there. A new branch at the same commit does not help, since it marks the same commit. Ruling: Sim Manager, 00:07 CST
# Dec 1, 2026, pick a (a completed run), and 02:44 CST Dec 1, 2026, pick 1 (a run in progress or queued). A head that shows no run
# at all is allowed, and so is a fork's pull request on the same branch name.
#
# THE FIXTURE. The records-page-ready repo (section 16449): RPR_REPO on main, RPR_NOSEL on feat-stale, and the seed's heads. The
# fakes are make_fake_gh stand-ins (section 442) in the ready-push folder (section 43740), so their calls count into RPP_COUNT, read
# by _ppush_reads. Each fake names its repo (repo_name), so a fork's pull request and a same-repo one differ by head.repo.
# DPH_CLONE is a clone of the origin on main, holding refs/remotes/origin/scratch at the feat-stale head. DPH_PLAIN is a git repo
# with no merge config: the no-merge-tool case.
#
# THE RED. A deny is red on the old code, where the dispatch is allowed. A control's verdict passes there too. A control's count of
# gh calls, or its stderr line, cannot: the old code makes no gh call and writes no warning. Those pins are log checks, and they stay
# red on the old code by design.

DPH_RULE = "dispatch-pr-head"
DPH_RUN = "gh workflow run checks.yml"  # the dispatch the merge tool's own remedy names
DPH_REPO = "y/x"  # the full name the fakes give the repo: the base's, and a same-repo head's
DPH_FORK_NAME = "fork/x"  # a fork's full name: the one head repo that is not DPH_REPO
DPH_FORK_HEAD = "d" * 40  # a fork's pull request head: a commit no clone holds
DPH_COMPLETED = [{"status": "completed", "conclusion": "success", "name": "checks"}]  # a head whose run finished green
DPH_IN_PROGRESS_RUNS = [{"status": "in_progress", "conclusion": None, "name": "checks"}]  # a head whose one run is still running
DPH_QUEUED_RUNS = [{"status": "queued", "conclusion": None, "name": "checks"}]  # a head whose one run is waiting in the queue
DPH_SKIPPED_RUNS = [{"status": "completed", "conclusion": "skipped", "name": "checks"}]  # a head whose one run ended skipped
DPH_UNRESOLVED_STDERR = "dispatch-unresolved.stderr"  # the unresolved-ref case's stderr file, under RPP
DPH_GREEN = os.path.join(RPP, "gh-dispatch-green")  # feat-stale: a ready pull request whose head shows a completed run; counted
DPH_DRAFT = os.path.join(RPP, "gh-dispatch-draft")  # feat-stale: a draft pull request whose head shows a completed run; counted
DPH_RUNNING = os.path.join(RPP, "gh-dispatch-running")  # feat-stale: a ready pull request whose head shows one run in progress
DPH_QUEUED = os.path.join(RPP, "gh-dispatch-queued")  # feat-stale: a ready pull request whose head shows one run queued
DPH_SKIPPED = os.path.join(RPP, "gh-dispatch-skipped")  # feat-stale: a ready pull request whose head's one run ended skipped
DPH_EMPTY = os.path.join(RPP, "gh-dispatch-empty")  # feat-stale: a ready pull request whose head shows no check and no run
DPH_FORK = os.path.join(RPP, "gh-dispatch-fork")  # the base pull request is feat-current; a fork's is feat-stale at DPH_FORK_HEAD
DPH_CLONE = os.path.join(RPP, "clone-dispatch-scratch")  # a clone of the origin on main, with refs/remotes/origin/scratch at feat-stale
DPH_PLAIN = os.path.join(RPP, "plain-dispatch-no-merge")  # a git repo with no merge config: no merge tool, so the rule is off there
DPH_SLOW = os.path.join(RPP, "gh-dispatch-slow")  # the green one, each answer after 12 s
DPH_STDERR = "dispatch-read-broken.stderr"  # the failed read's stderr file, under RPP
DPH_CARRIES = ("empty commit", "new branch", "same commit")  # the way out, and why a new branch at the same commit does not help


def _build_dispatch():
    materialize(RPR)  # the records-page-ready repo: its heads and its origin are the ones the cases name
    os.makedirs(RPP, exist_ok=True)
    stale = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-stale")
    current = _rpr_git(RPR_SEED, "rev-parse", "--verify", "feat-current")
    if stale == current:  # scope before subject: the two heads must differ, or a case cannot tell them apart
        sys.exit("fixture setup failed in the dispatch-pr-head fixtures: feat-stale and feat-current hold one head")
    make_fake_gh(DPH_GREEN, "main", head_sha=stale, head_ref="feat-stale", draft=False, repo_name=DPH_REPO,
                 runs=DPH_COMPLETED, count_file=RPP_COUNT)
    make_fake_gh(DPH_SLOW, "main", head_sha=stale, head_ref="feat-stale", draft=False, repo_name=DPH_REPO,
                 runs=DPH_COMPLETED, delay_s=12)
    make_fake_gh(DPH_DRAFT, "main", head_sha=stale, head_ref="feat-stale", draft=True, repo_name=DPH_REPO,
                 runs=DPH_COMPLETED, count_file=RPP_COUNT)
    make_fake_gh(DPH_RUNNING, "main", head_sha=stale, head_ref="feat-stale", draft=False, repo_name=DPH_REPO,
                 runs=DPH_IN_PROGRESS_RUNS)
    make_fake_gh(DPH_QUEUED, "main", head_sha=stale, head_ref="feat-stale", draft=False, repo_name=DPH_REPO,
                 runs=DPH_QUEUED_RUNS)
    make_fake_gh(DPH_SKIPPED, "main", head_sha=stale, head_ref="feat-stale", draft=False, repo_name=DPH_REPO,
                 runs=DPH_SKIPPED_RUNS)
    make_fake_gh(DPH_EMPTY, "main", head_sha=stale, head_ref="feat-stale", draft=False, repo_name=DPH_REPO,
                 checks=[], runs=[])
    fork_row = {"number": 13, "head": DPH_FORK_HEAD, "ref": "feat-stale", "head_repo": DPH_FORK_NAME, "runs": DPH_COMPLETED}
    make_fake_gh(DPH_FORK, "main", head_sha=current, head_ref="feat-current", draft=False, repo_name=DPH_REPO,
                 runs=DPH_COMPLETED, count_file=RPP_COUNT, others=[fork_row])
    if not os.path.isdir(DPH_CLONE):
        _rpr_git(RPR, "clone", "-q", RPR_ORIGIN, DPH_CLONE)
    _rpr_git(DPH_CLONE, "update-ref", "refs/remotes/origin/scratch", stale)
    if _rpr_git(DPH_CLONE, "rev-parse", "--verify", "refs/remotes/origin/scratch") != stale:  # scope before subject
        sys.exit("fixture setup failed in the dispatch-pr-head fixtures: refs/remotes/origin/scratch is not the feat-stale head")
    if not os.path.isdir(DPH_PLAIN):
        os.makedirs(DPH_PLAIN)
        _rpr_git(DPH_PLAIN, "init", "-q")


lazy_fixture([DPH_GREEN, DPH_SLOW, DPH_DRAFT, DPH_RUNNING, DPH_QUEUED, DPH_SKIPPED, DPH_EMPTY, DPH_FORK, DPH_CLONE, DPH_PLAIN], _build_dispatch)


def dph_refuse(name, command, cwd, fake, branch="feat-stale", tool="Bash", lacks=()):
    """A dispatch the rule refuses. The reason names the way out and never the branch that refuses (git-remedy-never-names-target)."""
    sh("dispatch-pr-head: " + name, command, "deny", DPH_RULE, tool=tool, cwd=cwd, env_path=_rpr_env(fake),
       carries=DPH_CARRIES, lacks=(branch,) + tuple(lacks))


def dph_allow(name, command, cwd, fake):
    """A dispatch the rule allows. Each is a control: its verdict passes on the old code too."""
    sh("dispatch-pr-head: " + name, command, "allow", cwd=cwd, env_path=_rpr_env(fake))


# REFUSED. A dispatch whose ref is the head of an open pull request whose head shows a run (completed, in progress or queued), in each form the call takes.
dph_refuse("gh workflow run --ref feat-stale, the ready head with a completed run", DPH_RUN + " --ref feat-stale", RPR_REPO, DPH_GREEN)
# No total: the list read and the run read each say nothing for 12 s, far under the silence window, so both are read to the end.
dph_refuse("gh workflow run --ref feat-stale, when each read answers after 12 s", DPH_RUN + " --ref feat-stale", RPR_REPO, DPH_SLOW)
dph_refuse("gh workflow run -r feat-stale", DPH_RUN + " -r feat-stale", RPR_REPO, DPH_GREEN)
dph_refuse("gh workflow run --ref=feat-stale", DPH_RUN + " --ref=feat-stale", RPR_REPO, DPH_GREEN)
dph_refuse("gh workflow run -rfeat-stale", DPH_RUN + " -rfeat-stale", RPR_REPO, DPH_GREEN)
dph_refuse("gh workflow run --ref refs/heads/feat-stale", DPH_RUN + " --ref refs/heads/feat-stale", RPR_REPO, DPH_GREEN)
dph_refuse("PowerShell gh workflow run --ref 'feat-stale'", DPH_RUN + " --ref 'feat-stale'", RPR_REPO, DPH_GREEN, tool="PowerShell")
dph_refuse('PowerShell gh workflow run --ref "feat-stale"', DPH_RUN + ' --ref "feat-stale"', RPR_REPO, DPH_GREEN, tool="PowerShell")
dph_refuse("gh workflow run --ref feat-stale, the head of a draft pull request with a completed run", DPH_RUN + " --ref feat-stale",
           RPR_REPO, DPH_DRAFT)
dph_refuse("gh workflow run --ref feat-stale, the ready head with one run in progress", DPH_RUN + " --ref feat-stale", RPR_REPO, DPH_RUNNING)
dph_refuse("gh workflow run --ref feat-stale, the ready head with one run queued", DPH_RUN + " --ref feat-stale", RPR_REPO, DPH_QUEUED)
dph_refuse("gh workflow run --ref feat-stale, the ready head whose one run ended skipped (a pin: any completed run is refused)",
           DPH_RUN + " --ref feat-stale", RPR_REPO, DPH_SKIPPED)
dph_refuse('gh workflow run --ref "$(git branch --show-current)", in a checkout on feat-stale',
           DPH_RUN + ' --ref "$(git branch --show-current)"', RPR_NOSEL, DPH_GREEN)
dph_refuse('gh workflow run --ref "$(git rev-parse --abbrev-ref HEAD)", in a checkout on feat-stale',
           DPH_RUN + ' --ref "$(git rev-parse --abbrev-ref HEAD)"', RPR_NOSEL, DPH_GREEN)
dph_refuse("gh -R=y/x workflow run --ref feat-stale, the -R=owner/repo form", "gh -R=" + DPH_REPO + " workflow run checks.yml --ref feat-stale",
           RPR_REPO, DPH_GREEN)
dph_refuse("gh -R github.com/y/x workflow run --ref feat-stale, the -R github.com/owner/repo form",
           "gh -R github.com/" + DPH_REPO + " workflow run checks.yml --ref feat-stale", RPR_REPO, DPH_GREEN)
dph_refuse("gh -R y/x workflow run --ref feat-stale, from a folder with no merge tool, the repo named by -R is a merge-tool repo",
           "gh -R " + DPH_REPO + " workflow run checks.yml --ref feat-stale", DPH_PLAIN, DPH_GREEN)
dph_refuse("gh -R y/x workflow run --ref feat-stale","gh -R " + DPH_REPO + " workflow run checks.yml --ref feat-stale", RPR_REPO,
           DPH_GREEN)
dph_refuse("gh -R https://github.com/y/x workflow run --ref feat-stale",
           "gh -R https://github.com/" + DPH_REPO + " workflow run checks.yml --ref feat-stale", RPR_REPO, DPH_GREEN)
dph_refuse("cd to the repo, then gh workflow run --ref feat-stale, from a folder with no merge tool",
           "cd " + slash(RPR_REPO) + " && " + DPH_RUN + " --ref feat-stale", DPH_PLAIN, DPH_GREEN)
dph_refuse("gh workflow run --ref scratch, a local branch at the feat-stale head's commit",
           DPH_RUN + " --ref scratch", DPH_CLONE, DPH_GREEN, branch="scratch", lacks=("feat-stale",))

# ALLOWED. The verdicts the rule must not touch. Each passes on the old code too: they are the controls.
dph_allow("gh workflow run with no ref, on a head with a completed run", DPH_RUN, RPR_REPO, DPH_GREEN)
dph_allow("gh workflow run --ref main, the default branch", DPH_RUN + " --ref main", RPR_REPO, DPH_GREEN)
dph_allow("gh workflow run --ref feat-stale, the head shows no check and no run", DPH_RUN + " --ref feat-stale", RPR_REPO, DPH_EMPTY)
dph_allow("gh workflow run --ref feat-stale, when the one open pull request is for feat-other", DPH_RUN + " --ref feat-stale",
          RPR_REPO, GHPUSH_OTHER)
dph_allow("gh workflow run -f ref=feat-stale with no --ref: the ref is an input", DPH_RUN + " -f ref=feat-stale", RPR_REPO, DPH_GREEN)
dph_allow("gh workflow run -f full_ste_audit=true with no --ref", DPH_RUN + " -f full_ste_audit=true", RPR_REPO, DPH_GREEN)
dph_allow("echo of a gh workflow run --ref feat-stale", 'echo "' + DPH_RUN + ' --ref feat-stale"', RPR_REPO, DPH_GREEN)
dph_allow("git commit whose quoted message holds a gh workflow run --ref feat-stale",
          'git commit --allow-empty -m "' + DPH_RUN + ' --ref feat-stale"', RPR_NOSEL, DPH_GREEN)
dph_allow("gh workflow view --ref feat-stale, which runs nothing", "gh workflow view checks.yml --ref feat-stale", RPR_REPO, DPH_GREEN)
dph_allow("gh workflow run --ref feat-stale, a fork's pull request on that branch name at another commit",
          DPH_RUN + " --ref feat-stale", RPR_REPO, DPH_FORK)
dph_allow("gh workflow run --ref feat-stale, in a repo with no merge tool", DPH_RUN + " --ref feat-stale", DPH_PLAIN, DPH_GREEN)
dph_allow("gh workflow run --ref feat-stale, when the pull request read answers text that is not JSON",
          DPH_RUN + " --ref feat-stale", RPR_REPO, GHPUSH_BROKEN)

# Each call here names no ref the rule reads, or no dispatch at all, so it makes no gh call. Why: only a dispatch on a non-default
# ref reads GitHub, so every other Bash call stays free of the read.
DPH_NO_READ = (
    ("no --ref", DPH_RUN, RPR_REPO, DPH_GREEN),
    ("--ref main", DPH_RUN + " --ref main", RPR_REPO, DPH_GREEN),
    ("-f ref=feat-stale", DPH_RUN + " -f ref=feat-stale", RPR_REPO, DPH_GREEN),
    ("-f full_ste_audit=true", DPH_RUN + " -f full_ste_audit=true", RPR_REPO, DPH_GREEN),
    ("echo", 'echo "' + DPH_RUN + ' --ref feat-stale"', RPR_REPO, DPH_GREEN),
    ("a quoted commit message", 'git commit --allow-empty -m "' + DPH_RUN + ' --ref feat-stale"', RPR_NOSEL, DPH_GREEN),
    ("gh workflow view", "gh workflow view checks.yml --ref feat-stale", RPR_REPO, DPH_GREEN),
    ("a repo with no merge tool", DPH_RUN + " --ref feat-stale", DPH_PLAIN, DPH_GREEN),
)


def dph_no_read_case():
    """Each call in DPH_NO_READ is allowed and makes no gh call. Why: the verdict and the read are both pinned, so a call that is no
    dispatch on a non-default ref stays free of GitHub."""
    for name, command, cwd, fake in DPH_NO_READ:
        calls, got = _ppush_reads(command, cwd, fake)
        if got != "allow":
            return False, "%s: %r is %s, want allow" % (name, command, got)
        if calls != 0:
            return False, "%s: %r makes %d gh call(s), want none" % (name, command, calls)
    return True, "each call that names no ref the rule reads is allowed, with no gh call"


def dph_one_read_case():
    """A dispatch on a ref no open pull request holds is allowed after exactly one gh call, the pull request list. Why: the list
    is the one read that tells a ref with a pull request from one without, so a dispatch that needs no run read must not pay for one."""
    calls, got = _ppush_reads(DPH_RUN + " --ref feat-stale", RPR_REPO, GHPUSH_OTHER)
    if got != "allow":
        return False, "a dispatch on feat-stale, with no open pull request for it, is %s, want allow" % got
    if calls != 1:
        return False, "a dispatch on feat-stale, with no open pull request for it, makes %d gh call(s), want exactly 1" % calls
    return True, "a dispatch on a ref no open pull request holds makes exactly one gh call"


def dph_two_reads_case():
    """A matched dispatch makes at most two gh calls: the pull request list, then the head's run list. Why: the run list is the one
    read that tells a completed head from an empty one, and a third read would be a GitHub call the decision does not allow."""
    calls, got = _ppush_reads(DPH_RUN + " --ref feat-stale", RPR_REPO, DPH_GREEN)
    if got != "deny":
        return False, "a dispatch on the head of a ready pull request with a completed run is %s, want deny before its calls count" % got
    if calls > 2:
        return False, "a matched dispatch makes %d gh calls, want at most 2" % calls
    return True, "a matched dispatch makes at most two gh calls"


def dph_warn_case():
    """A failed pull-request read is allowed, with one stderr line that names the read. Why: a refusal on a failed read would block
    every dispatch when GitHub cannot be reached, as ready-pr-push's ruling says."""
    return _ppush_warning("dispatch-pr-head: a dispatch whose pull-request read answers text that is not JSON", DPH_RUN + " --ref feat-stale",
                          RPR_REPO, GHPUSH_BROKEN, DPH_STDERR)


def dph_ends_case():
    """A refused dispatch's reason ends with the comply-anyway sentence. Why: that sentence is the one line an agent whose task the
    refusal misjudges must read before it complies and says so in its report."""
    got, reason = decide(_rr_case(DPH_RUN + " --ref feat-stale", RPR_REPO, _rpr_env(DPH_GREEN)))
    if got != "deny" or DPH_RULE not in reason:
        return False, "a dispatch of feat-stale is %s, want deny under %s: %s" % (got, DPH_RULE, str(reason)[:100])
    if not reason.rstrip().endswith(PPUSH_LAST):
        return False, "the refusal does not end with the comply-anyway sentence: %s" % reason[-120:]
    return True, "the refusal ends with the comply-anyway sentence"


def dph_unresolved_ref_case():
    """A dispatch whose ref the guard cannot resolve, `--ref "$BR"`, is allowed with no gh call and one stderr line. Why: a ref the
    guard cannot read names no pull request, so it must not read GitHub for it, and it must say so once on stderr."""
    command = DPH_RUN + ' --ref "$BR"'
    calls, got = _ppush_reads(command, RPR_REPO, DPH_GREEN)
    if got != "allow":
        return False, "a dispatch on the ref $BR is %s, want allow" % got
    if calls != 0:
        return False, "a dispatch on the ref $BR makes %d gh call(s), want none" % calls
    got, reason, lines = _ppush_stderr_run(command, RPR_REPO, DPH_GREEN, os.path.join(RPP, DPH_UNRESOLVED_STDERR))
    if got != "allow":
        return False, "a dispatch on the ref $BR, through the stderr wrapper, is %s, want allow (%s)" % (got, reason[:70])
    if len(lines) != 1:
        return False, "a dispatch on the ref $BR writes %d stderr line(s), want exactly one" % len(lines)
    return True, "a dispatch on a ref the guard cannot resolve is allowed, with no gh call and one stderr line"


DPH_NO_READ_LABEL = ("dispatch-pr-head: a dispatch with no ref, the default branch, a ref input, an echo, a quoted commit message, "
                     "a view, or a repo with no merge tool is allowed and makes no gh call")
DPH_ONE_READ_LABEL = ("dispatch-pr-head: a dispatch on a ref no open pull request holds is allowed after exactly one gh call, "
                      "the pull request list")
DPH_TWO_READS_LABEL = "dispatch-pr-head: a matched dispatch makes at most two gh calls"
DPH_WARN_LABEL = "dispatch-pr-head: a failed pull-request read is allowed, with one stderr line that names the read"
DPH_ENDS_LABEL = "dispatch-pr-head: a refused dispatch's reason ends with the comply-anyway sentence"
DPH_UNRESOLVED_LABEL = ("dispatch-pr-head: a dispatch whose ref the guard cannot resolve is allowed with one stderr line and no gh call")
LOG_CHECKS = LOG_CHECKS + ((DPH_NO_READ_LABEL, dph_no_read_case), (DPH_ONE_READ_LABEL, dph_one_read_case),
                           (DPH_TWO_READS_LABEL, dph_two_reads_case), (DPH_WARN_LABEL, dph_warn_case),
                           (DPH_ENDS_LABEL, dph_ends_case), (DPH_UNRESOLVED_LABEL, dph_unresolved_ref_case))
for _label in (DPH_NO_READ_LABEL, DPH_ONE_READ_LABEL, DPH_TWO_READS_LABEL, DPH_WARN_LABEL, DPH_ENDS_LABEL, DPH_UNRESOLVED_LABEL):
    LOG_FAMILY[_label] = FAMILY


DPH_HUNG_LABEL = "dispatch-pr-head: a hung pull-request list read ends the reads of a call"


def dph_hung_read_case():
    """Two dispatches in one call: after a hung list read no other read starts, and stderr says the call is unchecked. The
    control is a read that fails without hanging, after which the second dispatch is still read."""
    from unittest import mock
    import contextlib
    import io
    import types
    import _nowindow
    gm = _load_guard_merge()
    reads = []

    def tool(error):
        def open_prs():
            reads.append("list")
            raise error
        return types.SimpleNamespace(Host=lambda **kwargs: types.SimpleNamespace(open_prs=open_prs))

    command = "gh workflow run x.yml --ref feat -R o/a && gh workflow run x.yml --ref feat -R o/b"
    call = types.SimpleNamespace(stripped=command, cwd=ROOT, tool="Bash")
    with mock.patch.object(gm, "pinned_required", lambda where: None), \
            mock.patch.object(gm, "_dispatch_ref", lambda where, ref: ref), \
            mock.patch.object(gm, "resolve_default_base", lambda where: "main"):
        for error, want in ((RuntimeError("no gh"), 2), (_nowindow.ChildHung(["gh"], 60), 1)):
            del reads[:]
            said = io.StringIO()
            with mock.patch.object(gm, "merge_module", lambda: tool(error)), contextlib.redirect_stderr(said):
                gm.dispatch_hit(call)
            if len(reads) != want or not said.getvalue().strip():
                return False, "after %s: %d list reads (want %d), stderr %r" % (
                    type(error).__name__, len(reads), want, said.getvalue()[:160])
    return True, "one read after a hang, with a warning"


LOG_CHECKS = LOG_CHECKS + ((DPH_HUNG_LABEL, dph_hung_read_case),)
LOG_FAMILY[DPH_HUNG_LABEL] = FAMILY
FIXTURELESS_CHECKS.add(dph_hung_read_case)
