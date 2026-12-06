# section 4342
FAMILY = "two-worktrees-one-branch"
#
# Rule two-worktrees-one-branch (the decision of the same name): the guard refuses a git command that
# checks out a branch another worktree of the clone already holds. The forms are `checkout -B` and
# `switch -C`, `checkout` and `switch` with --ignore-other-worktrees, and `worktree add -f` or `--force`.
# Git 2.43 lets the first two through with no warning. That is the incident: a lane session re-pointed
# a branch that a builder's worktree held, and a commit there would have undone the builder's fix.
#
# BOTH DIRECTIONS ARE PINNED. A checkout that takes a branch no other worktree holds, a switch that
# creates one, a plain checkout that git refuses itself, and the holder's own checkout all stay
# allowed. The worktree list is read only for the forms above.
TWO_RULE = "two-worktrees-one-branch"


def _sh_quote(text):
    return "'" + text.replace("'", "'\\''") + "'"


def make_git_stand_in(folder, log=None, fail_on=None):
    """Put a `git` on PATH that hands each call to the real git.

    With `log`, each call's argv is appended to that file, one line a call, before the hand-off. With
    `fail_on`, a call whose argv holds that text is answered with an error and the real git never runs
    for it. The real git is named by its absolute path, so the stand-in never calls itself. This is a
    POSIX script: Windows does not run it, so each case that uses one is skipped there.
    """
    os.makedirs(folder, exist_ok=True)
    lines = ["#!/bin/sh"]
    if log:
        lines.append("printf '%s\\n' \"$*\" >> " + _sh_quote(log))
    if fail_on:
        lines.append("case \"$*\" in *" + _sh_quote(fail_on)
                     + "*) echo 'stand-in: read failed' >&2; exit 128;; esac")
    lines.append("exec " + _sh_quote(os.path.join(GIT_PATH, VCS)) + " \"$@\"")
    script = os.path.join(folder, VCS)
    write(script, "\n".join(lines) + "\n")
    os.chmod(script, 0o755)


def _worktree_branches(where):
    """{real path: branch ref, or None when detached} for each worktree `where` lists, read with git itself."""
    listing = run_vcs(where, "worktree", "list", "--porcelain")
    if listing.returncode != 0:
        sys.exit("fixture setup failed in build_fixtures: git worktree list --porcelain failed in %r. "
                 "stderr: %s" % (where, listing.stderr.strip()))
    held = {}
    path = None
    for line in listing.stdout.splitlines():
        if line.startswith("worktree "):
            path = os.path.realpath(line[len("worktree "):].strip())
            held[path] = None
        elif line.startswith("branch ") and path:
            held[path] = line[len("branch "):].strip()
    return held


def _build_two_worktrees():
    """The two-worktrees-one-branch repos: a base on main, a linked worktree holding x, a linked worktree
    that acts on its own branch, and the two stand-ins. The scope is read back with git before a case
    relies on it, so a broken build stops the run instead of passing for the wrong reason."""
    make_repo(TWBASE, {"f.txt": "one\n"})
    for where, branch in ((TWHOLD, "x"), (TWACT, "actor-lane")):
        added = run_vcs(TWBASE, "worktree", "add", "-q", where, "-b", branch)
        if added.returncode != 0:
            sys.exit("fixture setup failed in build_fixtures: worktree add %r failed. stderr: %s"
                     % (where, added.stderr.strip()))
    held = _worktree_branches(TWBASE)
    for where, ref in ((TWBASE, "refs/heads/main"), (TWHOLD, "refs/heads/x"),
                       (TWACT, "refs/heads/actor-lane")):
        if held.get(os.path.realpath(where)) != ref:
            sys.exit("fixture setup failed in build_fixtures: %r should hold %s, worktree list reads %r"
                     % (where, ref, held))
    make_git_stand_in(TWLOGSHIM, log=os.path.join(TWLOGSHIM, "calls.log"))
    make_git_stand_in(TWFAILSHIM, fail_on="worktree list")


lazy_fixture([TWBASE, TWHOLD, TWACT, TWLOGSHIM, TWFAILSHIM], _build_two_worktrees)


def stand_in_sh(name, command, expected, rule=None, **kw):
    """sh() with a stand-in git on PATH. Windows does not run a POSIX stand-in, so the case is skipped there."""
    if os.name == "nt":
        skip_case(name, NO_STAND_IN)
    else:
        sh(name, command, expected, rule, **kw)


# THE REFUSED FORMS. Each runs from TWACT, a linked worktree on its own branch, while TWHOLD holds x.
sh("two-worktrees: checkout -B of a branch another worktree holds is refused",
   VCS + " checkout -B x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: switch -C of a branch another worktree holds is refused",
   VCS + " switch -C x", "deny", TWO_RULE, cwd=TWACT)
# THE INCIDENT SHAPE. The lane session ran `checkout -B <branch> origin/<branch>`: a start point after the name.
sh("two-worktrees: the incident shape, checkout -B with a start point, is refused",
   VCS + " checkout -B x origin/x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: switch -C with a start point is refused",
   VCS + " switch -C x origin/x", "deny", TWO_RULE, cwd=TWACT)
# THE LONG SPELLING. `--force-create` is `switch -C` written out: a value after it, or after `=`. Git 2.43
# takes all three forms, and the guard reads each as the same branch, so each is refused.
sh("two-worktrees: switch --force-create of a branch another worktree holds is refused",
   VCS + " switch --force-create x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: switch --force-create with a start point is refused",
   VCS + " switch --force-create x origin/x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: switch --force-create=x, the equals spelling, is refused",
   VCS + " switch --force-create=x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: checkout --ignore-other-worktrees of a held branch is refused",
   VCS + " checkout --ignore-other-worktrees x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: switch --ignore-other-worktrees of a held branch is refused",
   VCS + " switch --ignore-other-worktrees x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: worktree add -f of a held branch is refused",
   VCS + " worktree add -f ../w2 x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: worktree add --force of a held branch is refused",
   VCS + " worktree add --force ../w2 x", "deny", TWO_RULE, cwd=TWACT)
# A QUOTED NAME is still the held branch once the shell strips the quotes.
sh("two-worktrees: a quoted branch name is the held branch, and is refused",
   VCS + ' checkout -B "x"', "deny", TWO_RULE, cwd=TWACT)
# THE IGNORE FLAG REFUSES ANY BRANCH, even one no worktree holds (the ruling, settled in its record).
sh("two-worktrees: checkout --ignore-other-worktrees of a branch no worktree holds is refused",
   VCS + " checkout --ignore-other-worktrees y", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: switch --ignore-other-worktrees of a branch no worktree holds is refused",
   VCS + " switch --ignore-other-worktrees y", "deny", TWO_RULE, cwd=TWACT)
# THE -C TREE. The tree a command runs in is the one `git -C` names, else the cwd. A -C naming another
# tree that lacks x is refused while the holder holds x.
sh("two-worktrees: git -C <other> checkout -B x, where the holder holds x, is refused",
   VCS + " -C " + slash(TWACT) + " checkout -B x", "deny", TWO_RULE, cwd=TWACT)
# A READ THAT FAILS REFUSES. The stand-in fails only the worktree list read, and `-B y` names no held
# branch, so the refusal can only come from the failed read. GIT_COMMON_DIR is a git location variable, so route D2
# gives no answer from files and the guard asks git: the failed read is then the list read. Without the variable the
# files answer and the read never happens; that plain arm is the next case, and runs on every platform.
stand_in_sh("two-worktrees: a failed worktree list read refuses, even for a branch no worktree holds",
            VCS + " checkout -B y", "deny", TWO_RULE, cwd=TWACT, env_path=TWFAILSHIM + os.pathsep + GIT_PATH,
            env={"GIT_COMMON_DIR": os.path.join(TWBASE, ".git")})

# THE CONTROLS. Each must pass now, before the rule is built, and after it.
sh("two-worktrees: checkout -B of a branch no other worktree holds is allowed",
   VCS + " checkout -B y", "allow", cwd=TWACT)
sh("two-worktrees: switch -c of a new branch is allowed",
   VCS + " switch -c z", "allow", cwd=TWACT)
sh("two-worktrees: a plain checkout of a held branch is git's own refusal, not this rule's",
   VCS + " checkout x", "allow", cwd=TWACT)
sh("two-worktrees: checkout -B of x in the worktree that already holds x is allowed",
   VCS + " checkout -B x", "allow", cwd=TWHOLD)
sh("two-worktrees: a plain status is allowed", VCS + " status", "allow", cwd=TWACT)
sh("two-worktrees: the form inside an echo's quotes is text, not a checkout",
   "echo 'git switch -C x'", "allow", cwd=TWACT)
sh("two-worktrees: a commit message that quotes the form is text, not a checkout",
   VCS + " commit -m 'git checkout -B x'", "allow", cwd=TWACT)
sh("two-worktrees: worktree add of a new branch, with no force, is allowed",
   VCS + " worktree add -b w3-new ../w3", "allow", cwd=TWACT)
sh("two-worktrees: worktree add of a held branch, with no force, is git's own refusal, not this rule's",
   VCS + " worktree add ../w4 x", "allow", cwd=TWACT)
sh("two-worktrees: git -C <holder> checkout -B x, run in the holder's own tree, is allowed",
   VCS + " -C " + slash(TWHOLD) + " checkout -B x", "allow", cwd=TWHOLD)

# THE TREE PER SEGMENT. A `git -C` moves only the call it heads, and the next call runs in the cwd again.
# One command can therefore run calls in several trees, and each call is judged in the tree it runs in.
# W is the holder (TWHOLD, holds x). The cwd is TWACT (holds no x) for the first two cases, and the primary
# checkout TWBASE (on main, holds no x) for the third. A `cd` is not used: other-checkout refuses a cd into
# another checkout of the clone before this rule runs, unless the session has a recorded home there. A write
# that a `git -C` sends into another checkout is refused by other-checkout too, so the third case writes in its cwd.
sh("two-worktrees: checkout -B x after a git -C that names the holder is refused, the checkout runs in the cwd",
   VCS + " -C ../twobr-holder status && " + VCS + " checkout -B x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: checkout -B x before a git -C that names the holder is refused, the checkout runs in the cwd",
   VCS + " checkout -B x && " + VCS + " -C ../twobr-holder status", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: checkout -B x in the primary checkout is refused while the holder holds x, after a git -C to the holder",
   VCS + " -C ../twobr-holder status && " + VCS + " checkout -B x", "deny", TWO_RULE, cwd=TWBASE)
# THE OWN TREE, FUNCTION LEVEL. From another cwd the hook never reaches the holder's own tree: a write that a
# `git -C` sends into the holder is refused by other-checkout first, and that rule runs before this one. So the
# own-tree exclusion is checked on the function, in two_worktrees_own_tree_case.
# THE -C WRITE, REFUSED BY OTHER-CHECKOUT. From the primary checkout, the holder's `checkout -B x` is a write into
# another checkout, so the deny names other-checkout, not this rule.
sh("two-worktrees: git -C <holder> checkout -B x, from the primary checkout, is refused by other-checkout",
   VCS + " -C ../twobr-holder checkout -B x", "deny", "other-checkout", cwd=TWBASE)
# A `cd` inside quotes is text, so the checkout still runs in the cwd.
sh("two-worktrees: a cd inside an echo's quotes moves no tree, so checkout -B x runs in the cwd and is refused",
   "echo 'cd ../twobr-holder' && " + VCS + " checkout -B x", "deny", TWO_RULE, cwd=TWACT)

# THE CLUSTERED FLAGS. A short flag can share a cluster with -B or -C (`-fB`, `-qC`), and git reads the
# letter as its own option. Each clustered form is refused the same as its plain spelling.
sh("two-worktrees: checkout -fB of a branch another worktree holds is refused",
   VCS + " checkout -fB x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: checkout -qB of a branch another worktree holds is refused",
   VCS + " checkout -qB x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: switch -fC of a branch another worktree holds is refused",
   VCS + " switch -fC x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: switch -qC of a branch another worktree holds is refused",
   VCS + " switch -qC x", "deny", TWO_RULE, cwd=TWACT)
sh("two-worktrees: checkout -fB of a branch no worktree holds is allowed",
   VCS + " checkout -fB y", "allow", cwd=TWACT)
sh("two-worktrees: switch -fC of a branch no worktree holds is allowed",
   VCS + " switch -fC y", "allow", cwd=TWACT)
# THE LONG SPELLING, ALLOWED. A new-branch name that no worktree holds passes, so the refused cases above
# are the held branch and not the spelling.
sh("two-worktrees: switch --force-create of a branch no worktree holds is allowed",
   VCS + " switch --force-create y", "allow", cwd=TWACT)

# THE FALSE ALARM. `-d` is --detach for worktree add (git 2.43 reads it), so a forced add with -d takes
# no branch, and the guard must not read the held name `x` as one. The long spelling is the control.
sh("two-worktrees: worktree add -f -d, a forced detached add that takes no branch, is allowed",
   VCS + " worktree add -f -d ../n x", "allow", cwd=TWACT)
sh("two-worktrees: worktree add -f --detach, a forced detached add that takes no branch, is allowed",
   VCS + " worktree add -f --detach ../n2 x", "allow", cwd=TWACT)


def _two_worktrees_starts(command, cwd, location=None):
    """Run `command` through the guard with GIT_TRACE on, so each git start the guard makes is written to a trace
    file. The count comes from the trace on every platform: no stand-in on PATH, so Windows runs it too. `location`
    names the git location variables the run gets, as a case's env does; every other location variable is unset (None),
    so the runner's own values never reach the run. Returns (decision, reason, the git subcommand of each start)."""
    trace = os.path.join(ROOT, "two-trace-%s.log" % uuid.uuid4().hex)
    env = {name: None for name in GIT_ENV_NAMES}
    env.update(location or {})
    env["GIT_TRACE"] = trace
    decision, reason = decide({"raw": None, "tool": "Bash", "cwd": cwd, "session": None, "env_path": None,
                               "tool_input": {"command": command}, "env": env})
    return decision, reason, _rolemark_git_calls(trace)


def _list_starts(starts):
    """The git starts that read the worktree list."""
    return [call for call in starts if call.startswith("worktree list")]


def two_worktrees_reads_list_once_case():
    """The refused form reads the worktree list exactly once when a git location variable (GIT_COMMON_DIR) makes the
    files give no answer, and never from files (route D2). Both arms are refused, so the rule holds either way. The
    located arm fails if a mutant drops the one read, and the plain arm fails if a mutant adds one."""
    common = os.path.join(TWBASE, ".git")
    decision, _reason, starts = _two_worktrees_starts(VCS + " checkout -B x", TWACT, {"GIT_COMMON_DIR": common})
    listed = _list_starts(starts)
    if decision != "deny" or len(listed) != 1:
        return False, "located arm: checkout -B x (a held branch) gave %s with %d worktree list read(s), want deny and 1 (calls %r)" % (
            decision, len(listed), starts[:4])
    decision, _reason, starts = _two_worktrees_starts(VCS + " checkout -B x", TWACT)
    listed = _list_starts(starts)
    if decision != "deny" or listed:
        return False, "plain arm: checkout -B x (a held branch) gave %s with %d worktree list read(s), want deny and 0 (calls %r)" % (
            decision, len(listed), starts[:4])
    return True, "checkout -B of a held branch reads the worktree list once with GIT_COMMON_DIR set, and never from files"


def two_worktrees_observer_case():
    """The trace sees the worktree list read that `worktree remove` makes. The read is git's own (the lock check in
    guard_core reads the list with git, not through clone_worktrees), so it shows with no location variable and with
    GIT_COMMON_DIR set alike: one start each. Green there, so an empty trace of an unrelated command means no read, not a
    blind sensor."""
    common = os.path.join(TWBASE, ".git")
    _decision, _reason, starts = _two_worktrees_starts(VCS + " worktree remove " + slash(TWHOLD), TWBASE,
                                                       {"GIT_COMMON_DIR": common})
    listed = _list_starts(starts)
    if len(listed) != 1:
        return False, "located arm: worktree remove read the worktree list %d time(s), want 1 (calls %r)" % (
            len(listed), starts[:4])
    _decision, _reason, starts = _two_worktrees_starts(VCS + " worktree remove " + slash(TWHOLD), TWBASE)
    listed = _list_starts(starts)
    if len(listed) != 1:
        return False, "plain arm: worktree remove read the worktree list %d time(s), want 1 (calls %r)" % (
            len(listed), starts[:4])
    return True, "the trace sees the one worktree list read worktree remove makes, with and without GIT_COMMON_DIR"


def two_worktrees_unrelated_no_list_case():
    """An unrelated git command reads no worktree list, with or without a location variable. The located arm is the
    one that shows a read: with GIT_COMMON_DIR set, a read the files would have hidden becomes a git start."""
    common = os.path.join(TWBASE, ".git")
    for command in (VCS + " status", VCS + " switch -c z"):
        for location in ({"GIT_COMMON_DIR": common}, None):
            _decision, _reason, starts = _two_worktrees_starts(command, TWACT, location)
            listed = _list_starts(starts)
            if listed:
                return False, "%s (location %s) read the worktree list: %s" % (
                    command, "GIT_COMMON_DIR" if location else "none", listed[0])
    return True, "a plain status and a new-branch switch read no worktree list, with or without GIT_COMMON_DIR"


def two_worktrees_plain_list_case():
    """A checkout -B of a branch no worktree holds, with no location variable: the files give the list, so the call
    reads no worktree list, and the rule allows it. This is the plain arm of the failed-read case above. It runs on
    every platform, since its count comes from the trace."""
    decision, _reason, starts = _two_worktrees_starts(VCS + " checkout -B y", TWACT)
    listed = _list_starts(starts)
    if decision != "allow" or listed:
        return False, "checkout -B y (no branch held) gave %s with %d worktree list read(s), want allow and 0 (calls %r)" % (
            decision, len(listed), starts[:4])
    return True, "checkout -B of a branch no worktree holds is allowed with no worktree list read (%d git start(s) in all)" % (
        len(starts),)


def two_worktrees_own_tree_case():
    """The own-tree exclusion, read on the function. Scope first: the holder's own worktree list holds x on the
    holder, and from the actor's tree the same `checkout -B x` is a hit. Then the subject: from the holder's own
    tree the same call is no hit, since x there is the holder's own. The hook cannot reach this from another cwd,
    because other-checkout refuses the write first. GUARD may be a mutated copy, so the module loads from its folder."""
    import importlib.util
    materialize(TWHOLD)
    spec = importlib.util.spec_from_file_location(
        "guard_branch_worktree_under_test", os.path.join(os.path.dirname(GUARD), "guard_branch_worktree.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    holder = os.path.realpath(TWHOLD)
    actor = os.path.realpath(TWACT)
    segment = VCS + " checkout -B x"
    held = dict(module.clone_worktrees(holder) or [])
    if held.get(holder) != "refs/heads/x":
        return False, "scope: the holder's worktree list reads %r for the holder, want refs/heads/x" % (held.get(holder),)
    if not module.two_worktrees_hit(segment, actor):
        return False, "scope: from the actor's tree, %r is no hit on the holder's x" % segment
    own = module.two_worktrees_hit(segment, holder)
    if own:
        return False, "own tree: from the holder's own tree, %r is a hit (%r), want no hit" % (segment, own)
    return True, "from the holder's own tree, checkout -B x is no hit; from the actor's tree it is a hit"


# =========================================================================== route D2: the worktree list from files
# hooks/git_reads.py clone_worktrees answers `git worktree list` from files: `<common>/HEAD` for the primary, and each
# `<common>/worktrees/<name>/gitdir` and `HEAD` for a linked worktree. It asks git only where the files do not give the
# answer. The rows below read the list through a fresh load of git_reads, with GIT_TRACE on, so every git start the read
# makes is counted. git's own answer is read with git, under the same environment. Each row builds its own clones under
# WTF and is FIXTURELESS (registered in s21304, beside the TWO_* checks), so a family run builds no lazy fixture.
WTF = os.path.join(ROOT, "wtf")
_WTF = {}  # the clones the rows read, built once by _wtf_build


class _WtfRaised:
    """The reader's answer when clone_worktrees raised. It is no list: a row fails on it by name, and no run crashes."""

    def __init__(self, exc):
        self.text = "%s: %s" % (type(exc).__name__, exc)


def _wtf_remove(path):
    """Delete a folder git wrote, with its read-only files cleared first (this host's remove cannot delete them otherwise).
    A directory gets the owner's full mode, not read-write: without the search bit the walk cannot reach the files inside
    it. Each directory is changed in its parent's pass, before os.walk lists it, so the walk enters it already searchable."""
    for folder, dirs, files in os.walk(path):
        for name in dirs:
            os.chmod(os.path.join(folder, name), stat.S_IRWXU)
        for name in files:
            os.chmod(os.path.join(folder, name), stat.S_IREAD | stat.S_IWRITE)
    shutil.rmtree(path)


def _wtf_rewrite(path, text):
    """Replace a file git wrote under a checkout's admin folder, clearing its read-only bit first."""
    if os.path.lexists(path):
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        os.remove(path)
    write(path, text)


def _wtf_add(primary, folder, branch):
    """A linked worktree of `primary` at `folder`, on `branch`, or detached when `branch` is None."""
    args = ["worktree", "add", "-q", folder] + (["--detach"] if branch is None else ["-b", branch])
    made = run_vcs(primary, *args)
    if made.returncode != 0:
        sys.exit("fixture setup failed in _wtf_build: worktree add %r failed. stderr: %s" % (folder, made.stderr.strip()))
    return folder


def _wtf_admin(folder):
    """git's own admin folder of the checkout at `folder` (`<common>/worktrees/<name>` for a linked worktree)."""
    got = run_vcs(folder, "rev-parse", "--absolute-git-dir")
    if got.returncode != 0 or not got.stdout.strip():
        sys.exit("fixture setup failed in _wtf_build: --absolute-git-dir failed in %r. stderr: %s" % (folder, got.stderr.strip()))
    return got.stdout.strip()


def _wtf_pair(name):
    """A primary `name` on main with one linked worktree `<name>-wa` on branch wa. Returns (primary, linked)."""
    primary = os.path.join(WTF, name)
    make_repo(primary, {"f.txt": name + "\n"})
    linked = _wtf_add(primary, os.path.join(WTF, name + "-wa"), "wa")
    return primary, linked


def _wtf_write_lf(path, text):
    """Write a file git reads with LF endings whatever the host, after clearing its read-only bit. A HEAD with CRLF
    endings is not the file a row names."""
    if os.path.lexists(path):
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        os.remove(path)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _wtf_git_file(path, what):
    """Read one file git wrote, for a row that rewrites it. A read that fails stops the run: the row would prove nothing."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError as exc:
        sys.exit("fixture setup failed in _wtf_build: cannot read %s %r: %s" % (what, path, exc))


def _wtf_build():
    """The clones the rows read, built once under WTF. git confirms each layout it needs, so a row never passes on a
    clone that is not what its name says. Keys: the checkouts by name, and `rt` (None when git takes no reftable)."""
    if _WTF:
        return _WTF
    os.makedirs(WTF, exist_ok=True)
    dfx = os.path.join(WTF, "dfx")  # one primary on main, with four linked worktrees and one prunable
    make_repo(dfx, {"f.txt": "one\n"})
    layouts = {"dfx": dfx}
    layouts["wt1"] = _wtf_add(dfx, os.path.join(WTF, "dfx-wt1"), "wt1")
    layouts["sp ace"] = _wtf_add(dfx, os.path.join(WTF, "dfx sp ace"), "sp")
    layouts["wtd"] = _wtf_add(dfx, os.path.join(WTF, "dfx-wtd"), None)
    gone = _wtf_add(dfx, os.path.join(WTF, "dfx-gone"), "gone")
    _wtf_remove(gone)  # git keeps the admin folder, so the entry stays in the list as prunable
    layouts["gone"] = gone
    pdet = os.path.join(WTF, "pdet")  # a primary with its HEAD detached, and one linked worktree on a branch
    make_repo(pdet, {"f.txt": "two\n"})
    if run_vcs(pdet, "checkout", "-q", "--detach").returncode != 0:
        sys.exit("fixture setup failed in _wtf_build: git checkout --detach failed in %r" % pdet)
    layouts["pdet"] = pdet
    layouts["pdet-wt"] = _wtf_add(pdet, os.path.join(WTF, "pdet-wt"), "pb")
    seed = os.path.join(WTF, "bare-seed")  # a bare primary with one linked worktree: git's list drops the bare entry
    make_repo(seed, {"f.txt": "three\n"})
    bare = os.path.join(WTF, "bare.git")
    if run_vcs(WTF, "clone", "-q", "--bare", seed, bare).returncode != 0:
        sys.exit("fixture setup failed in _wtf_build: git clone --bare failed into %r" % bare)
    layouts["bare"] = bare
    layouts["bwt"] = _wtf_add(bare, os.path.join(WTF, "bare-wt"), "bwt")
    gdm = os.path.join(WTF, "gdm")  # two linked worktrees, one of whose gitdir files is removed
    make_repo(gdm, {"f.txt": "g\n"})
    _wtf_add(gdm, os.path.join(WTF, "gdm-a"), "ga")
    _wtf_add(gdm, os.path.join(WTF, "gdm-b"), "gb")
    layouts["gdm"] = gdm
    gitdir_file = os.path.join(_wtf_admin(os.path.join(WTF, "gdm-a")), "gitdir")
    os.chmod(gitdir_file, stat.S_IREAD | stat.S_IWRITE)
    os.remove(gitdir_file)
    hs = os.path.join(WTF, "hs")  # one linked worktree whose HEAD names a ref outside refs/heads/
    make_repo(hs, {"f.txt": "h\n"})
    hs_wt = _wtf_add(hs, os.path.join(WTF, "hs-h"), "hb")
    _wtf_rewrite(os.path.join(_wtf_admin(hs_wt), "HEAD"), "ref: refs/remotes/origin/x\n")
    layouts["hs-h"] = hs_wt
    rt = os.path.join(WTF, "rt")  # a reftable repository: its HEAD file is a stub, ref: refs/heads/.invalid
    os.makedirs(rt, exist_ok=True)
    if run_vcs(rt, "init", "-q", "-b", "main", "--ref-format=reftable", ".").returncode == 0:
        write(os.path.join(rt, "f.txt"), "r\n")
        run_vcs(rt, "add", "-A")
        if run_vcs(rt, *IDENT, "commit", "-q", "-m", "first").returncode != 0:
            sys.exit("fixture setup failed in _wtf_build: the first commit in %r failed" % rt)
        layouts["rt"] = rt
        layouts["rtwt"] = _wtf_add(rt, os.path.join(WTF, "rt-wt"), "rtwt")
    else:
        layouts["rt"] = None
    # The layouts below each name one guard of the list fallback, and no other. Each is built here, so a row reads
    # what its name says, and git confirms the state the row needs (scope) when the row runs.
    bflag = os.path.join(WTF, "bflag")  # a primary whose own config sets core.bare true, and no other bare key
    make_repo(bflag, {"f.txt": "b\n"})
    cfg_path = os.path.join(bflag, ".git", "config")
    _wtf_rewrite(cfg_path, _wtf_git_file(cfg_path, "config").replace("[core]\n", "[core]\n\tbare = true\n", 1)
                 .replace("\tbare = false\n", ""))
    layouts["bflag"] = bflag
    layouts["bflag-wt"] = _wtf_add(bflag, os.path.join(WTF, "bflag-wt"), "bw")
    sepwt = os.path.join(WTF, "sepgit-wt")  # a checkout whose git directory sits beside it, named not .git
    sepdir = os.path.join(WTF, "sepgit.gitdir")
    os.makedirs(sepwt, exist_ok=True)
    if run_vcs(sepwt, "init", "-q", "-b", "main", "--separate-git-dir", sepdir, ".").returncode != 0:
        sys.exit("fixture setup failed in _wtf_build: git init --separate-git-dir failed in %r" % sepwt)
    write(os.path.join(sepwt, "f.txt"), "s\n")
    run_vcs(sepwt, "add", "-A")
    if run_vcs(sepwt, *IDENT, "commit", "-q", "-m", "first").returncode != 0:
        sys.exit("fixture setup failed in _wtf_build: the first commit in %r failed" % sepwt)
    layouts["sepgit-wt"] = sepwt
    layouts["sepgit"] = sepdir
    cfgwt = os.path.join(WTF, "cfgwt")  # extensions.worktreeConfig on; cfgwt-b's config.worktree sets core.worktree
    make_repo(cfgwt, {"f.txt": "c\n"})
    layouts["cfgwt"] = cfgwt
    layouts["cfgwt-a"] = _wtf_add(cfgwt, os.path.join(WTF, "cfgwt-a"), "ca")
    layouts["cfgwt-b"] = _wtf_add(cfgwt, os.path.join(WTF, "cfgwt-b"), "cb")
    if run_vcs(cfgwt, "config", "extensions.worktreeConfig", "true").returncode != 0:
        sys.exit("fixture setup failed in _wtf_build: git config extensions.worktreeConfig failed in %r" % cfgwt)
    elsewhere = os.path.join(WTF, "cfgwt-elsewhere").replace("\\", "/")
    write(os.path.join(_wtf_admin(layouts["cfgwt-b"]), "config.worktree"), "[core]\n\tworktree = %s\n" % elsewhere)
    rtv = os.path.join(WTF, "rtv")  # a reftable repository whose HEAD files are rewritten to name valid branches
    os.makedirs(rtv, exist_ok=True)
    if run_vcs(rtv, "init", "-q", "-b", "main", "--ref-format=reftable", ".").returncode == 0:
        write(os.path.join(rtv, "f.txt"), "v\n")
        run_vcs(rtv, "add", "-A")
        if run_vcs(rtv, *IDENT, "commit", "-q", "-m", "first").returncode != 0:
            sys.exit("fixture setup failed in _wtf_build: the first commit in %r failed" % rtv)
        layouts["rtv"] = rtv
        layouts["rtvwt"] = _wtf_add(rtv, os.path.join(WTF, "rtv-wt"), "rtvwt")
        _wtf_rewrite(os.path.join(rtv, ".git", "HEAD"), "ref: refs/heads/main\n")
        _wtf_rewrite(os.path.join(_wtf_admin(layouts["rtvwt"]), "HEAD"), "ref: refs/heads/rtvwt\n")
    else:
        layouts["rtv"] = None
    for name in ("gdfno", "gdfrel", "gdfmulti"):  # a linked worktree whose gitdir file is rewritten, one form each
        primary, linked = _wtf_pair(name)
        layouts[name], layouts[name + "-wa"] = primary, linked
    gdfno_gd = os.path.join(_wtf_admin(layouts["gdfno-wa"]), "gitdir")
    original = _wtf_git_file(gdfno_gd, "gitdir").strip()
    _wtf_rewrite(gdfno_gd, original[:-len("/.git")] + "\n")  # the path without its /.git
    gdfrel_gd = os.path.join(_wtf_admin(layouts["gdfrel-wa"]), "gitdir")
    relative = os.path.relpath(os.path.join(layouts["gdfrel-wa"], ".git"), _wtf_admin(layouts["gdfrel-wa"]))
    _wtf_rewrite(gdfrel_gd, relative.replace("\\", "/") + "\n")  # relative to the admin folder, as git reads it
    gdfmulti_gd = os.path.join(_wtf_admin(layouts["gdfmulti-wa"]), "gitdir")
    once = _wtf_git_file(gdfmulti_gd, "gitdir").strip()
    _wtf_rewrite(gdfmulti_gd, once + "\n" + once + "\n")  # two lines, the second ending /.git: the reader's "\n" check
    for name in ("hdbad", "hdname", "hdremote"):  # a linked worktree or a primary whose HEAD names no valid branch
        primary, linked = _wtf_pair(name)
        layouts[name], layouts[name + "-wa"] = primary, linked
    _wtf_rewrite(os.path.join(_wtf_admin(layouts["hdbad-wa"]), "HEAD"), "garbage\n")
    _wtf_rewrite(os.path.join(_wtf_admin(layouts["hdname-wa"]), "HEAD"), "ref: refs/heads/a..b\n")
    _wtf_rewrite(os.path.join(layouts["hdremote"], ".git", "HEAD"), "ref: refs/remotes/origin/x\n")
    sym = os.path.join(WTF, "sym")  # a primary whose HEAD names alias, a loose ref that is a symref to main: git says main
    make_repo(sym, {"f.txt": "y\n"})
    if run_vcs(sym, "symbolic-ref", "refs/heads/alias", "refs/heads/main").returncode != 0:
        sys.exit("fixture setup failed in _wtf_build: git symbolic-ref refs/heads/alias failed in %r" % sym)
    if run_vcs(sym, "symbolic-ref", "HEAD", "refs/heads/alias").returncode != 0:
        sys.exit("fixture setup failed in _wtf_build: git symbolic-ref HEAD failed in %r" % sym)
    layouts["sym"] = sym
    twl, twl_wa = _wtf_pair("twl")  # a primary whose HEAD has a second line after its ref: git lists no branch for it
    layouts["twl"], layouts["twl-wa"] = twl, twl_wa
    _wtf_write_lf(os.path.join(twl, ".git", "HEAD"), "ref: refs/heads/main\nextra\n")
    noobj = os.path.join(WTF, "noobj")  # a repository whose object store is gone: git lists nothing
    make_repo(noobj, {"f.txt": "n\n"})
    _wtf_remove(os.path.join(noobj, ".git", "objects"))
    layouts["noobj"] = noobj
    layouts["cw"] = _cdf_build()["core-worktree"]  # D1's layout: core.worktree set on a primary
    _WTF.update(layouts)
    return _WTF


def _wtf_read(where):
    """clone_worktrees(where) through a fresh load of git_reads.py, with GIT_TRACE on, so each git start the read makes is
    written to a trace file. Returns (the answer, the git subcommand of each start)."""
    trace = os.path.join(WTF, "trace-%s.log" % uuid.uuid4().hex)
    module = _load_git_reads()
    saved = os.environ.get("GIT_TRACE")
    os.environ["GIT_TRACE"] = trace
    try:
        answer = module.clone_worktrees(where)
    except Exception as exc:
        answer = _WtfRaised(exc)
    finally:
        if saved is None:
            os.environ.pop("GIT_TRACE", None)
        else:
            os.environ["GIT_TRACE"] = saved
    return answer, _rolemark_git_calls(trace)


def _wtf_git_list(where):
    """git's own answer for `where`: [(root, branch ref or None)] from `worktree list --porcelain -z`, the bare entry left
    out, or None when git gives no list. Read under the environment the caller set."""
    listing = run_vcs(where, "worktree", "list", "--porcelain", "-z")
    if listing.returncode != 0:
        return None
    entries = []
    for field in listing.stdout.split("\0"):
        if field.startswith("worktree "):
            entries.append([field[len("worktree "):], None])
        elif field.startswith("branch ") and entries:
            entries[-1][1] = field[len("branch "):]
        elif field == "bare" and entries:
            entries.pop()
    return [(root, ref) for root, ref in entries] or None


def _wtf_pairs(entries):
    """The set of (normcased realpath, branch ref) of a list of (root, ref) pairs."""
    return {(os.path.normcase(os.path.realpath(root)), ref) for root, ref in entries}


def _wtf_holds(want, path, ref):
    """True when git's list `want` names `path` on `ref` (None for a detached HEAD), compared normcased after realpath."""
    return (os.path.normcase(os.path.realpath(path)), ref) in _wtf_pairs(want)


def _wtf_show(answer):
    """A list, None, or the raise the reader made, for a message."""
    if isinstance(answer, _WtfRaised):
        return "a raise (%s)" % answer.text
    return "none" if answer is None else repr(sorted(answer))


def _wtf_same(answer, want):
    """True when the reader's list `answer` is git's list `want`. None is git's answer for no list."""
    if isinstance(answer, _WtfRaised):
        return False
    if answer is None or want is None:
        return answer is None and want is None
    return _wtf_pairs(answer) == _wtf_pairs(want)


def _wtf_scope(row, where, want, holds):
    """Scope first: git must give a list for `where`, and that list must name each (path, ref) the row claims.
    Returns a failure message, or None when the fixture is what the row names."""
    if want is None:
        return "%s: scope: git gives no worktree list for %r, so the row proves nothing" % (row, where)
    for path, ref in holds:
        if not _wtf_holds(want, path, ref):
            return "%s: scope: git's list does not name %r on %s: %s" % (row, path, ref, _wtf_show(want))
    return None


def _wtf_differential(row, where, holds):
    """A row the files cover: the reader's list is git's list, and the read makes no git start."""
    with _cdf_env():
        want = _wtf_git_list(where)
        answer, starts = _wtf_read(where)
    scope = _wtf_scope(row, where, want, holds)
    if scope:
        return False, scope
    if not _wtf_same(answer, want):
        return False, "%s: the reader gave %s, git gives %s" % (row, _wtf_show(answer), _wtf_show(want))
    if starts:
        return False, "%s: the reader made %d git start(s), want 0, the list is read from files: %s" % (
            row, len(starts), ", ".join(starts))
    return True, "%s: the reader gives git's list and makes no git start" % row


def _wtf_fallback(row, where, holds, env=None):
    """A row the files do not cover: the reader asks git, so at least one start is counted, and the list is git's list,
    read under the same environment."""
    with _cdf_env(**(env or {})):
        want = _wtf_git_list(where)
        answer, starts = _wtf_read(where)
    scope = _wtf_scope(row, where, want, holds)
    if scope:
        return False, scope
    if not starts:
        return False, "%s: the reader made no git start, want at least 1 (the fallback to git)" % row
    if not _wtf_same(answer, want):
        return False, "%s: the reader gave %s, git gives %s" % (row, _wtf_show(answer), _wtf_show(want))
    return True, "%s: the reader falls back to git (%d start(s)) and gives git's list" % (row, len(starts))


# THE DIFFERENTIAL TABLE. Each row is (label, where, holds): `where` is a checkout key of _wtf_build, and `holds` are the
# (checkout key, branch ref or None) pairs git's list must name, which is the scope.
WTF_DIFFERENTIAL = (
    ("primary on a branch", "dfx", [("dfx", "refs/heads/main")]),
    ("primary detached", "pdet", [("pdet", None)]),
    ("one linked worktree on a branch", "wt1", [("wt1", "refs/heads/wt1")]),
    ("a linked worktree detached", "wtd", [("wtd", None)]),
    ("two linked worktrees, the list holds both", "dfx", [("wt1", "refs/heads/wt1"), ("sp ace", "refs/heads/sp")]),
    ("a prunable worktree, its folder gone", "dfx", [("gone", "refs/heads/gone")]),
    ("a worktree path with a space", "sp ace", [("sp ace", "refs/heads/sp")]),
)
# THE FALLBACK ROWS. Each is (label, where, holds, env): `env` maps a git location variable to the checkout key whose
# `.git` folder it names, or is None. Each names a layout the files do not give, so git must be asked.
WTF_FALLBACK = (
    ("GIT_DIR set", "wt1", [("wt1", "refs/heads/wt1")], {"GIT_DIR": "dfx"}),
    ("GIT_COMMON_DIR set", "wt1", [("wt1", "refs/heads/wt1")], {"GIT_COMMON_DIR": "dfx"}),
    ("a bare primary, read from its linked worktree", "bwt", [("bwt", "refs/heads/bwt")], None),
    ("core.worktree set", "cw", [("cw", "refs/heads/main")], None),
    ("a linked worktree whose gitdir file is removed, so git drops it", "gdm", [("gdm", "refs/heads/main")], None),
    ("a linked worktree whose HEAD names refs/remotes, not refs/heads", "hs-h", [("hs-h", "refs/remotes/origin/x")], None),
    # A SYMREF HEAD. HEAD names alias, and the loose ref file refs/heads/alias is a symref to main. git names main for the
    # primary; a reader that follows one file hop names alias, so it must ask git.
    ("a primary whose HEAD names alias, a loose ref that is a symref to main", "sym", [("sym", "refs/heads/main")], None),
    # A HEAD WITH A SECOND LINE. The first line names main, but git reads the whole file as no ref: the primary is listed
    # with no branch, so the holds name the primary on no branch (None), and a reader that takes the first line must ask git.
    ("a primary whose HEAD has a second line after its ref, so git lists it with no branch", "twl", [("twl", None)], None),
    ("a checkout whose own config sets core.bare true, read from its linked worktree", "bflag-wt",
     [("bflag-wt", "refs/heads/bw")], None),
    ("a separate git directory not named .git, the checkout beside it", "sepgit-wt", [("sepgit", "refs/heads/main")], None),
    ("a config.worktree that sets core.worktree in a sibling worktree", "cfgwt-a",
     [("cfgwt-a", "refs/heads/ca"), ("cfgwt-b", "refs/heads/cb")], None),
    ("a linked worktree whose gitdir file has no /.git suffix", "gdfno",
     [("gdfno", "refs/heads/main"), ("gdfno-wa", "refs/heads/wa")], None),
    ("a linked worktree whose gitdir file is relative to its admin folder", "gdfrel",
     [("gdfrel", "refs/heads/main"), ("gdfrel-wa", "refs/heads/wa")], None),
    ("a linked worktree whose gitdir file has two lines, the second ending /.git", "gdfmulti",
     [("gdfmulti", "refs/heads/main")], None),
    ("a linked worktree whose HEAD is neither a ref nor an id", "hdbad",
     [("hdbad", "refs/heads/main"), ("hdbad-wa", None)], None),
    ("a linked worktree whose HEAD names a branch git refuses", "hdname",
     [("hdname", "refs/heads/main"), ("hdname-wa", None)], None),
    ("a primary whose HEAD names refs/remotes", "hdremote",
     [("hdremote", "refs/remotes/origin/x"), ("hdremote-wa", "refs/heads/wa")], None),
)
# THE REFUSED ROWS. Git gives no list for the checkout (its object store is gone), so the reader must give none as well,
# and must ask git to find that out. A reader that answers from files would name a list git does not give.
WTF_REFUSED = (
    ("a repository whose object store is gone, git gives no list", "noobj"),
)


def _wtf_fall_check(row, where, holds, env_keys):
    """The check of one fallback row. Each env variable names the `.git` folder of its checkout key."""
    def check():
        build = _wtf_build()
        env = {name: os.path.join(build[key], ".git") for name, key in (env_keys or {}).items()}
        return _wtf_fallback(row, build[where], [(build[key], ref) for key, ref in holds], env=env)
    return check


def _wtf_diff_check(row, where, holds):
    """The check of one differential row."""
    def check():
        build = _wtf_build()
        return _wtf_differential(row, build[where], [(build[key], ref) for key, ref in holds])
    return check


def wtf_reftable_fallback_case():
    """A reftable repository keeps HEAD out of its HEAD file: the stub holds `ref: refs/heads/.invalid`, which a reader
    taking the file at its word would answer. The row checks the config names reftable, then that git's list is the
    answer, with a git start counted."""
    build = _wtf_build()
    if build["rt"] is None:
        return SKIP, "git does not take --ref-format=reftable here, so the reftable row cannot be built"
    with _cdf_env():
        storage = run_vcs(build["rt"], "config", "--get", "extensions.refstorage").stdout.strip()
    if storage != "reftable":
        return False, "scope: extensions.refstorage reads %r in the reftable repository, want reftable" % storage
    return _wtf_fallback("a reftable repository, whose HEAD file is a stub", build["rt"],
                         [(build["rt"], "refs/heads/main"), (build["rtwt"], "refs/heads/rtwt")])


def _wtf_refused_check(row, where):
    """The check of one refused row: git gives no list for `where`, and the reader gives none too. git dies in its
    repository setup here, before its trace line, so no start is counted; the answer is the evidence."""
    def check():
        build = _wtf_build()
        with _cdf_env():
            want = _wtf_git_list(build[where])
            answer, _starts = _wtf_read(build[where])
        if want is not None:
            return False, "%s: scope: git gives a list for %r, want none, so the row proves nothing" % (row, where)
        if answer is not None:
            return False, "%s: the reader gave %s, git gives none" % (row, _wtf_show(answer))
        return True, "%s: the reader gives none, as git does" % row
    return check


def wtf_reftable_valid_case():
    """A reftable repository whose HEAD files are rewritten to name valid branches. git ignores those files, so the
    reader would answer from them unless the refstorage check sends it to git. The row checks the config names
    reftable, then that git's list is the answer, with a git start counted."""
    build = _wtf_build()
    if build["rtv"] is None:
        return SKIP, "git does not take --ref-format=reftable here, so the reftable row cannot be built"
    with _cdf_env():
        storage = run_vcs(build["rtv"], "config", "--get", "extensions.refstorage").stdout.strip()
    if storage != "reftable":
        return False, "scope: extensions.refstorage reads %r in the reftable repository, want reftable" % storage
    return _wtf_fallback("a reftable repository whose HEAD files name valid branches", build["rtv"],
                         [(build["rtv"], "refs/heads/main"), (build["rtvwt"], "refs/heads/rtvwt")])


# THE REGISTRY. s21304 appends each (label, check) beside the TWO_* checks, sets its family and marks it fixtureless.
WTF_LOG_CHECKS = (
    tuple(("two-worktrees: list from files, %s, the reader gives git's list and makes no git start" % row,
           _wtf_diff_check(row, where, holds)) for row, where, holds in WTF_DIFFERENTIAL)
    + tuple(("two-worktrees: list fallback to git, %s, the reader asks git and gives git's list" % row,
             _wtf_fall_check(row, where, holds, env)) for row, where, holds, env in WTF_FALLBACK)
    + (("two-worktrees: list fallback to git, a reftable repository, the reader asks git and gives git's list",
        wtf_reftable_fallback_case),)
    + (("two-worktrees: list fallback to git, a reftable repository whose HEAD files name valid branches, the reader asks git",
        wtf_reftable_valid_case),)
    + tuple(("two-worktrees: list refused as git refuses, %s, the reader gives none" % row,
             _wtf_refused_check(row, where)) for row, where in WTF_REFUSED)
)

# =========================================================================== 1b. the pointer HEAD
