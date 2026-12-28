# section 32594
FAMILY = "worktree-home"
XCL_ORIGIN = "https://github.com/example-owner/claude-settings.git"  # the own clone's origin
XCL_PRIMARY = os.path.join(ROOT, "xcl_primary")                     # the own clone, with that origin
XCL_LANE = os.path.join(XCL_PRIMARY, ".claude", "worktrees", "lane-a")  # its own linked worktree
XCL_NESTED = os.path.join(XCL_PRIMARY, "vendor", "nested")          # a repo inside the own checkout
XCL_SEP = os.path.join(ROOT, "xcl_sep")                             # a separate clone, same origin
XCL_SEP_SSH = os.path.join(ROOT, "xcl_sep_ssh")                     # the same repo, ssh origin
XCL_SEP_PROXY = os.path.join(ROOT, "xcl_sep_proxy")                 # the same repo, proxy URL origin
XCL_SEP_LOCAL = os.path.join(ROOT, "xcl_sep_local")                 # cloned from the own clone's path
XCL_SEP_LINKED = os.path.join(ROOT, "xcl_sep_linked")               # a linked worktree of XCL_THIRD
XCL_THIRD = os.path.join(ROOT, "xcl_third")                         # a third clone of the same repo
XCL_SEP_NOORIGIN = os.path.join(ROOT, "xcl_sep_noorigin")           # a clone with no origin at all
XCL_SEP_BADCONF = os.path.join(ROOT, "xcl_sep_badconf")             # a config file that is no config
XCL_SEP_EMPTY = os.path.join(ROOT, "xcl_sep_empty")                 # the same origin, no commit yet
XCL_DIFF = os.path.join(ROOT, "xcl_other")                          # a different repo
XCL_NEAR = os.path.join(ROOT, "xcl_near")                           # a repo name that only starts the same
XCL_PLAIN = os.path.join(ROOT, "xcl_sep_like")                      # no .git anywhere above it
XCL_TEMP = os.path.join(ROOT, "tmp")                                # the guard's temp folder for this block
XCL_TMP = os.path.join(XCL_TEMP, "xcl_tmp_clone")                   # the same repo, under the temp folder
XCL_SCRATCH = os.path.join(XCL_TEMP, FAKE_SESSION, "scratchpad", "xcl_clone")  # the session's scratchpad
XCL_BASE_SCRATCH = os.path.join(SCRATCH_BASE, "xcl-proj", OTHER_SESSION, "scratchpad", "xcl_clone")  # another session's, under the scratchpad base
XCL_KEYS = (XCL_PRIMARY, XCL_NESTED, XCL_SEP, XCL_SEP_SSH, XCL_SEP_PROXY, XCL_SEP_LOCAL, XCL_SEP_LINKED,
            XCL_SEP_NOORIGIN, XCL_SEP_BADCONF, XCL_SEP_EMPTY, XCL_DIFF, XCL_NEAR, XCL_PLAIN, XCL_TMP,
            XCL_SCRATCH, XCL_BASE_SCRATCH)


def _xcl_clone(where, origin=None, commit=True):
    """A clone of its own, with one commit unless `commit` is False, and the origin the case names."""
    if commit:
        make_repo(where, {"src/app.py": "print(1)\n"})
    else:
        os.makedirs(where, exist_ok=True)
        init = run_vcs(where, "init", "-q", "-b", "main", ".")
        if init.returncode != 0:
            sys.exit("fixture setup failed: the init in %r: %s" % (where, init.stderr.strip()))
    if origin:
        added = run_vcs(where, "remote", "add", "origin", origin)
        if added.returncode != 0:
            sys.exit("fixture setup failed: the origin add in %r: %s" % (where, added.stderr.strip()))


def _build_separate_clones():
    """The own clone and the clones around it. Each one is named by a case; none is copied from another."""
    primary = _cross_checkout_fixture("xcl", origin=XCL_ORIGIN)[0]
    _xcl_clone(XCL_NESTED, XCL_ORIGIN)
    _xcl_clone(XCL_SEP, XCL_ORIGIN)
    _xcl_clone(XCL_SEP_SSH, "git@github.com:example-owner/claude-settings.git")
    _xcl_clone(XCL_SEP_PROXY, "http://proxy@127.0.0.1:8080/git/example-owner/claude-settings")
    _xcl_clone(XCL_SEP_NOORIGIN)
    _xcl_clone(XCL_SEP_BADCONF, XCL_ORIGIN)
    write(os.path.join(XCL_SEP_BADCONF, ".git", "config"), "this is not a git config\n")
    _xcl_clone(XCL_SEP_EMPTY, XCL_ORIGIN, commit=False)
    _xcl_clone(XCL_DIFF, "https://github.com/example-owner/other-repo.git")
    _xcl_clone(XCL_NEAR, "https://github.com/example-owner/claude-settings-old.git")
    _xcl_clone(XCL_TMP, XCL_ORIGIN)
    _xcl_clone(XCL_SCRATCH, XCL_ORIGIN)
    _xcl_clone(XCL_BASE_SCRATCH, XCL_ORIGIN)
    _xcl_clone(XCL_THIRD, XCL_ORIGIN)
    made = run_vcs(XCL_THIRD, "worktree", "add", "-q", XCL_SEP_LINKED, "-b", "xcl-linked")
    if made.returncode != 0:
        sys.exit("fixture setup failed: the worktree add at %r: %s" % (XCL_SEP_LINKED, made.stderr.strip()))
    cloned = run_vcs(ROOT, "clone", "-q", primary, XCL_SEP_LOCAL)  # its origin is the own clone's path
    if cloned.returncode != 0:
        sys.exit("fixture setup failed: the clone to %r: %s" % (XCL_SEP_LOCAL, cloned.stderr.strip()))
    write(os.path.join(XCL_PLAIN, "src", "app.py"), "print(1)\n")
    # A missing clone would also read as an allow, so a refusal row could go red for the wrong cause. Stop here.
    for where in (XCL_LANE, XCL_SEP, XCL_SEP_SSH, XCL_SEP_PROXY, XCL_SEP_LOCAL, XCL_SEP_LINKED, XCL_SEP_EMPTY):
        if not os.path.exists(os.path.join(where, ".git")):
            sys.exit("fixture setup failed: no .git at %r" % where)


lazy_fixture(XCL_KEYS, _build_separate_clones)

# The guard reads XCL_TEMP as its temp folder for every row here, so a clone under ROOT is outside it.
# Left at the system temp, the clones would sit inside it and read as throwaways.
TEMP_DIR = XCL_TEMP

# Refused: a separate clone of this repo, from the own lane, the own checkout, or a stranded cwd.
sh("other-checkout: a bare cd into a separate clone of the same repo is refused",
   "cd " + slash(XCL_SEP), "deny", "other-checkout", cwd=XCL_LANE)
sh("other-checkout: a cd into a separate clone, chained to a build, is refused",
   "cd " + slash(XCL_SEP) + " && make", "deny", "other-checkout", cwd=XCL_LANE)
sh("other-checkout: a cd into a separate clone by a relative climb is refused",
   "cd ../" + os.path.basename(XCL_SEP), "deny", "other-checkout", cwd=XCL_PRIMARY)
sh("other-checkout: a cd into a separate clone in a subshell is refused",
   "(cd %s && touch x)" % slash(XCL_SEP), "deny", "other-checkout", cwd=XCL_PRIMARY)
sh("other-checkout: a pushd into a separate clone is refused",
   "pushd " + slash(XCL_SEP), "deny", "other-checkout", cwd=XCL_PRIMARY)
sh("other-checkout: an absolute shell redirect into a separate clone, with no cd, is refused",
   "echo x > " + slash(os.path.join(XCL_SEP, "note.txt")), "deny", "other-checkout", cwd=XCL_PRIMARY)
add("other-checkout: a Write into a separate clone of the same repo is refused",
    "deny", "other-checkout", tool="Write", cwd=XCL_LANE,
    file_path=os.path.join(XCL_SEP, "note.txt"), content="x")
add("other-checkout: an Edit into a separate clone of the same repo is refused",
    "deny", "other-checkout", tool="Edit", cwd=XCL_LANE,
    file_path=os.path.join(XCL_SEP, "src", "app.py"), old_string="print(1)", new_string="print(2)")
add("other-checkout: a Write under folders that do not exist yet in a separate clone is refused",
    "deny", "other-checkout", tool="Write", cwd=XCL_PRIMARY,
    file_path=os.path.join(XCL_SEP, "new", "dir", "note.txt"), content="x")
add("other-checkout: a Write into an empty same-repo clone, with no commit yet, is refused",
    "deny", "other-checkout", tool="Write", cwd=XCL_PRIMARY,
    file_path=os.path.join(XCL_SEP_EMPTY, "note.txt"), content="x")
add("other-checkout: a Write into a linked worktree of a third clone of the same repo is refused",
    "deny", "other-checkout", tool="Write", cwd=XCL_PRIMARY,
    file_path=os.path.join(XCL_SEP_LINKED, "note.txt"), content="x")
add("other-checkout: a Write into a same-repo clone with an ssh origin is refused",
    "deny", "other-checkout", tool="Write", cwd=XCL_PRIMARY,
    file_path=os.path.join(XCL_SEP_SSH, "note.txt"), content="x")
add("other-checkout: a Write into a same-repo clone with a proxy URL origin is refused",
    "deny", "other-checkout", tool="Write", cwd=XCL_PRIMARY,
    file_path=os.path.join(XCL_SEP_PROXY, "note.txt"), content="x")
add("other-checkout: a Write into a clone cloned from the own clone's path is refused",
    "deny", "other-checkout", tool="Write", cwd=XCL_PRIMARY,
    file_path=os.path.join(XCL_SEP_LOCAL, "note.txt"), content="x")
sh("other-checkout: a cwd stranded in a separate clone refuses a relative shell write when CLAUDE_PROJECT_DIR "
   "names the home clone",
   "echo x > note.txt", "deny", "other-checkout", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
add("other-checkout: a cwd stranded in a separate clone refuses a relative Write when CLAUDE_PROJECT_DIR "
    "names the home clone",
    "deny", "other-checkout", tool="Write", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY},
    file_path="note.txt", content="x")
add("other-checkout: a cwd stranded in a separate clone refuses an absolute Write into that clone when "
    "CLAUDE_PROJECT_DIR names the home clone",
    "deny", "other-checkout", tool="Write", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY},
    file_path=os.path.join(XCL_SEP, "src", "app.py"), content="x")

# Allowed: the own checkout, a repo inside it, a different repo, the temp folder, a clone that cannot be
# read, and a plain folder. Each one is a false alarm the act must not raise.
add("other-checkout: a Write within its own linked worktree is allowed",
    "allow", tool="Write", cwd=XCL_LANE, file_path=os.path.join(XCL_LANE, "src", "new.txt"), content="x")
sh("other-checkout: a cd to a folder inside the own checkout is allowed",
   "cd %s && ls" % slash(os.path.join(XCL_PRIMARY, "src")), "allow", cwd=XCL_PRIMARY)
add("other-checkout: a Write into a nested repo inside the own checkout is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_NESTED, "note.txt"), content="x")
sh("other-checkout: a cd into a nested repo inside the own checkout is allowed",
   "cd %s && ls" % slash(XCL_NESTED), "allow", cwd=XCL_PRIMARY)
add("other-checkout: a Write into a clone of a different repo is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_DIFF, "note.txt"), content="x")
sh("other-checkout: a cd into a clone of a different repo is allowed",
   "cd %s && make" % slash(XCL_DIFF), "allow", cwd=XCL_PRIMARY)
add("other-checkout: a Write into a clone whose repo name only starts with this one's is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_NEAR, "note.txt"), content="x")
add("other-checkout: a Write into a separate clone with no origin is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_SEP_NOORIGIN, "note.txt"), content="x")
add("other-checkout: a Write into a separate clone whose config is unreadable is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_SEP_BADCONF, "note.txt"), content="x")
add("other-checkout: a Write into a folder with no .git, named like a clone, is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_PLAIN, "src", "new.txt"), content="x")
add("other-checkout: a Write into a same-repo clone under the temp folder is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_TMP, "note.txt"), content="x")
add("other-checkout: a Write into a same-repo clone in this session's scratchpad is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, session=FAKE_SESSION,
    file_path=os.path.join(XCL_SCRATCH, "note.txt"), content="x")
# The scratchpad base (s00442 SCRATCH_BASE): another session's scratchpad under it is one, so its clone is no
# separate clone. This is the caller that asks whether a path is in any session's scratchpad.
add("other-checkout: a Write into a same-repo clone in another session's scratchpad under the scratchpad base is allowed",
    "allow", tool="Write", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_BASE_SCRATCH, "note.txt"), content="x",
    env=SCRATCH_BASE_ENV)
add("other-checkout: a Read of a separate clone is allowed",
    "allow", tool="Read", cwd=XCL_PRIMARY, file_path=os.path.join(XCL_SEP, "src", "app.py"))
sh("other-checkout: a shell read of a separate clone is allowed",
   "cat " + slash(os.path.join(XCL_SEP, "src", "app.py")), "allow", cwd=XCL_PRIMARY)
sh("other-checkout: a git read run with -C into a separate clone is allowed",
   VCS + " -C " + slash(XCL_SEP) + " log --oneline -1", "allow", cwd=XCL_PRIMARY)
add("other-checkout: a Grep into a separate clone is allowed",
    "allow", tool="Grep", cwd=XCL_PRIMARY, pattern="print", path=XCL_SEP)
sh("other-checkout: a cd word in quotes names no move into a separate clone",
   'echo "cd %s && make"' % slash(XCL_SEP), "allow", cwd=XCL_PRIMARY)
sh("other-checkout: a cd word in a comment names no move into a separate clone",
   "# cd %s\nls" % slash(XCL_SEP), "allow", cwd=XCL_PRIMARY)
sh("other-checkout: a stranded cwd with CLAUDE_PROJECT_DIR unset writes its own files",
   "echo x > note.txt", "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": None})
add("other-checkout: a stranded cwd with CLAUDE_PROJECT_DIR unset takes a relative Write",
    "allow", tool="Write", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": None}, file_path="note.txt", content="x")
add("other-checkout: a cwd in a separate clone with CLAUDE_PROJECT_DIR unset takes an absolute Write into it",
    "allow", tool="Write", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": None},
    file_path=os.path.join(XCL_SEP, "src", "app.py"), content="x")
sh("other-checkout: a cwd in a separate clone, with CLAUDE_PROJECT_DIR naming that clone, is not stranded",
   "echo x > note.txt", "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_SEP})
sh("other-checkout: a cwd in a separate clone, with CLAUDE_PROJECT_DIR naming a different repo, is not stranded",
   "echo x > note.txt", "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_DIFF})
sh("other-checkout: a cwd in a separate clone, with CLAUDE_PROJECT_DIR naming a folder with no .git, is not "
   "stranded",
   "echo x > note.txt", "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PLAIN})
sh("other-checkout: a stranded cwd's cd back into the home clone is allowed",
   "cd " + slash(XCL_PRIMARY), "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
sh("other-checkout: a stranded cwd's cd into a checkout of the home clone, then a command, is allowed",
   "cd %s && ls" % slash(XCL_LANE), "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
sh("other-checkout: a stranded cwd's shell read of its own clone is allowed",
   "cat " + slash(os.path.join(XCL_SEP, "src", "app.py")), "allow", cwd=XCL_SEP,
   env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})

# Git writes from a stranded cwd, and into a separate clone from the own checkout. The verbs are
# SESSION_HOME_GIT_VERBS. The stranded refusal's reason must not read as the own checkout's.
sh("other-checkout: a git commit from a cwd stranded in a separate clone is refused when CLAUDE_PROJECT_DIR "
   "names the home clone",
   VCS + " commit -m x", "deny", "other-checkout", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
sh("other-checkout: a git reset --hard from a cwd stranded in a separate clone is refused when "
   "CLAUDE_PROJECT_DIR names the home clone",
   VCS + " reset --hard", "deny", "other-checkout", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
sh("other-checkout: a git checkout main from a cwd stranded in a separate clone is refused when "
   "CLAUDE_PROJECT_DIR names the home clone",
   VCS + " checkout main", "deny", "other-checkout", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
sh("other-checkout: a stranded refusal's reason does not name the checkout this session stands in",
   VCS + " commit -m x", "deny", "other-checkout", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY},
   lacks="the checkout this session stands in")
sh("other-checkout: a git -C commit into a separate clone of the same repo is refused",
   VCS + " -C " + slash(XCL_SEP) + " commit -m x", "deny", "other-checkout", cwd=XCL_PRIMARY)
sh("other-checkout: a git -C reset --hard into a separate clone of the same repo is refused",
   VCS + " -C " + slash(XCL_SEP) + " reset --hard", "deny", "other-checkout", cwd=XCL_PRIMARY)
sh("other-checkout: a stranded cwd's git status is allowed",
   VCS + " status", "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
sh("other-checkout: a stranded cwd's git log is allowed",
   VCS + " log --oneline -1", "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
sh("other-checkout: a stranded cwd's git fetch is allowed",
   VCS + " fetch origin", "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY})
sh("other-checkout: a git -C log into a separate clone of the same repo is allowed",
   VCS + " -C " + slash(XCL_SEP) + " log --oneline -1", "allow", cwd=XCL_PRIMARY)
sh("other-checkout: a git -C show HEAD into a separate clone of the same repo is allowed",
   VCS + " -C " + slash(XCL_SEP) + " show HEAD", "allow", cwd=XCL_PRIMARY)
# `git stash create` writes a stash commit object and takes no entry, so it is a read through `git -C`
# as well. The clone's stack is judged as its own: a pop and a drop stay refused.
sh("other-checkout: a git -C stash create into a separate clone of the same repo is allowed",
   VCS + " -C " + slash(XCL_SEP) + " stash create", "allow", cwd=XCL_PRIMARY)
sh("other-checkout: a git -C stash pop into a separate clone of the same repo is refused",
   VCS + " -C " + slash(XCL_SEP) + " stash pop", "deny", "other-checkout", cwd=XCL_PRIMARY)
sh("other-checkout: a git -C stash drop into a separate clone of the same repo is refused",
   VCS + " -C " + slash(XCL_SEP) + " stash drop", "deny", "other-checkout", cwd=XCL_PRIMARY)
sh("other-checkout: a git -C commit into a clone of a different repo is allowed",
   VCS + " -C " + slash(XCL_DIFF) + " commit -m x", "allow", cwd=XCL_PRIMARY)
sh("other-checkout: a stranded cwd with CLAUDE_PROJECT_DIR unset takes a git commit",
   VCS + " commit -m x", "allow", cwd=XCL_SEP, env={"CLAUDE_PROJECT_DIR": None})

# A commit message is text. From a lane's own worktree, `../docs` resolves into the primary's
# `.claude/worktrees` folder, a folder that holds no `docs` checkout. The write scan reads the message's
# words as paths only when the scan fails closed on the text (an escaped quote, a curly quote, a line break
# or a hash inside the quotes) and the text also holds a `->` or a move-type word. The rows below are red
# on a guard that refuses that text as another checkout. A plain message and a quoted heredoc body pass
# already, so they are green controls for the same path.
UP_SEP = slash(os.path.relpath(XCL_SEP, XCL_LANE))   # the separate clone, as a path from the lane
BACKTICK = chr(96)
sh("other-checkout: a commit message naming ../docs, with an escaped quote and a move word, is allowed",
   VCS + ' commit -m "move \\"pins\\" to ../docs"', "allow", cwd=XCL_LANE)
sh("other-checkout: a commit message naming ../docs, with an escaped quote and an arrow, is allowed",
   VCS + ' commit -m "re-point \\"pins\\" -> ../docs"', "allow", cwd=XCL_LANE)
sh("other-checkout: a commit message naming ../docs, with a curly apostrophe and an arrow, is allowed",
   VCS + ' commit -m "re-point pins -> ../docs don’t"', "allow", cwd=XCL_LANE)
sh("other-checkout: a multi-line commit message naming ../docs, with an escaped quote and an arrow, is allowed",
   VCS + ' commit -m "re-point \\"pins\\" -> ../docs\n\nsee \\"walk\\""', "allow", cwd=XCL_LANE)
sh("other-checkout: a commit message naming ../docs, with an escaped quote, an arrow and a hash, is allowed",
   VCS + ' commit -m "re-point \\"pins\\" -> ../docs # not a comment"', "allow", cwd=XCL_LANE)
sh("other-checkout: a commit message naming ../docs, with no write word, is allowed",
   VCS + ' commit -m "re-point pins to ../docs"', "allow", cwd=XCL_LANE)
sh("other-checkout: a quoted heredoc commit body naming ../docs is allowed",
   VCS + " commit -F - <<'EOF'\nre-point \"pins\" -> ../docs\nEOF", "allow", cwd=XCL_LANE)
sh("other-checkout: a quoted heredoc in a substitution, naming ../docs in a commit message, is allowed",
   VCS + " commit -m \"$(cat <<'EOF'\nfix: walk ../docs\nEOF\n)\"", "allow", cwd=XCL_LANE)
sh("other-checkout: a commit message with a lone apostrophe, naming ../docs, is allowed",
   VCS + ' commit -m "re-point pins -> ../docs, don\'t"', "allow", cwd=XCL_LANE)

# Still refused: a real move into a separate clone, from the lane. A relative path to a clone is judged too,
# and so is a backtick in a message, which the shell runs as a command.
sh("other-checkout: a cd into a separate clone by a relative path, chained to a commit, is refused",
   "cd " + UP_SEP + " && " + VCS + ' commit -m "msg"', "deny", "other-checkout", cwd=XCL_LANE)
sh("other-checkout: a git -C commit into a separate clone by a relative path is refused",
   VCS + " -C " + UP_SEP + ' commit -m "msg"', "deny", "other-checkout", cwd=XCL_LANE)
sh("other-checkout: a backtick copy into a separate clone, inside a commit message, is refused",
   VCS + ' commit -m "' + BACKTICK + "cp note.txt " + UP_SEP + "/note.txt" + BACKTICK + '"',
   "deny", "other-checkout", cwd=XCL_LANE)

# Two clones whose origin is one local bare repository. A local-path origin names no owner and repo, so the
# same-repo test must read the two clones as one repo by the bare path they share.
XCL_REMOTE = os.path.join(ROOT, "xcl_remote.git")  # the bare repository both clones name as origin
XCL_BARE_A = os.path.join(ROOT, "xcl_bare_a")      # a clone whose origin is XCL_REMOTE
XCL_BARE_B = os.path.join(ROOT, "xcl_bare_b")      # a second clone whose origin is XCL_REMOTE


def _build_shared_bare_origin():
    """A bare repository, and two clones each with it as origin."""
    os.makedirs(XCL_REMOTE, exist_ok=True)
    made = run_vcs(XCL_REMOTE, "init", "-q", "--bare", ".")
    if made.returncode != 0:
        sys.exit("fixture setup failed: the bare init at %r: %s" % (XCL_REMOTE, made.stderr.strip()))
    _xcl_clone(XCL_BARE_A, XCL_REMOTE)
    _xcl_clone(XCL_BARE_B, XCL_REMOTE)


lazy_fixture((XCL_REMOTE, XCL_BARE_A, XCL_BARE_B), _build_shared_bare_origin)
add("other-checkout: a Write into a clone that shares a local bare origin with this clone is refused",
    "deny", "other-checkout", tool="Write", cwd=XCL_BARE_A,
    file_path=os.path.join(XCL_BARE_B, "note.txt"), content="x")
# A `cp` whose source stands in another checkout or clone, in a loop or beside a second one. The written path is
# the destination. A `for` loop over literal words is judged by each of its passes; an unknown value or list
# keeps the refusal.
XCL_LANE_B = os.path.join(XCL_PRIMARY, ".claude", "worktrees", "lane-b")  # a second checkout of the own clone
XCL_OUT = slash(os.path.join(XCL_PLAIN, "saved"))                         # a folder in no checkout
XCL_A = slash(XCL_SEP)                                                    # a source in a separate clone
XCL_B = slash(XCL_LANE_B)
UP_SEP_CP = slash(os.path.relpath(XCL_SEP, XCL_LANE))  # the clone from the lane: short, so the log does not cut it

sh("other-checkout: a cp from a separate clone to a variable target outside every checkout is allowed",
   "V=%s; mkdir -p $V/handoffs; cp %s/docs/pricing.md $V/pricing.md" % (XCL_OUT, XCL_A), "allow", cwd=XCL_LANE)
sh("other-checkout: a loop that copies from a separate clone to a variable target outside every checkout is allowed",
   'V=%s; for i in a b; do cp %s/$i.md "$V/$i.md"; done' % (XCL_OUT, XCL_A), "allow", cwd=XCL_LANE)
sh("other-checkout: a nested loop that copies from another checkout to a variable target outside is allowed",
   'V=%s; for d in x y; do for i in a b; do cp %s/$d/$i.md "$V/$d-$i.md"; done; done' % (XCL_OUT, XCL_B),
   "allow", cwd=XCL_LANE)
sh("other-checkout: a loop copy from a separate clone to a target whose variable is never set is refused",
   'for i in a b; do cp %s/$i.md "$V/$i.md"; done' % XCL_A, "deny", "other-checkout", cwd=XCL_LANE)
sh("other-checkout: a loop copy from a separate clone over a glob list is refused",
   'V=%s; for i in *.md; do cp %s/$i "$V/$i"; done' % (XCL_OUT, XCL_A), "deny", "other-checkout", cwd=XCL_LANE)
sh("other-checkout: a loop copy into another checkout is refused",
   "for i in a b; do cp src/app.py %s/$i.py; done" % XCL_B, "deny", "other-checkout", cwd=XCL_LANE)
for _order, _words in (("first", "%s %s" % (XCL_B, XCL_OUT)), ("last", "%s %s" % (XCL_OUT, XCL_B))):
    sh("other-checkout: a loop over target folders with another checkout %s is refused" % _order,
       "for d in %s; do cp src/app.py $d/; done" % _words, "deny", "other-checkout", cwd=XCL_LANE)
# A shell expands `~` where it opens a word, so a `~` inside a word is literal: a Windows 8.3 short name holds one.
sh("other-checkout: a loop over a target folder in another checkout whose name holds ~1 is refused",
   "for d in %s/RUNNER~1; do cp src/app.py $d/; done" % XCL_B, "deny", "other-checkout", cwd=XCL_LANE)
sh("other-checkout: a loop over a target folder that opens with ~, copying from a separate clone, is refused",
   "for d in ~/saved; do cp %s/docs/pricing.md $d/pricing.md; done" % XCL_A, "deny", "other-checkout", cwd=XCL_LANE)
# Windows reads a quoted drive path with backslashes as that folder; elsewhere it is a file name in this checkout.
add("other-checkout: a loop over a quoted drive-path target folder in another checkout is refused on Windows",
    "deny" if os.name == "nt" else "allow", "other-checkout" if os.name == "nt" else None, cwd=XCL_LANE, windows=True,
    command='for d in "%s"; do cp src/app.py "$d/new.py"; done' % XCL_LANE_B.replace("/", "\\"))
# The remedy follows the destination: the clone text for a clone, the checkout text for a checkout.
sh("other-checkout: a cp from a separate clone into another checkout takes the checkout remedy",
   "cp %s/src/app.py %s/new.py" % (XCL_A, XCL_B), "deny", "other-checkout", cwd=XCL_LANE,
   carries="another checkout of this clone")
sh("other-checkout: a cp from another checkout into a separate clone takes the clone remedy",
   "cp %s/src/app.py %s/new.py" % (XCL_B, XCL_A), "deny", "other-checkout", cwd=XCL_LANE,
   carries="separate clone")


def xcl_cp_detail_case():
    """The log detail of a refused `cp` names the path it writes, never the source it reads."""
    materialize(XCL_PRIMARY)
    materialize(XCL_SEP)
    problems = []
    for label, source, dest, kind in (
            ("checkout to checkout", "../lane-b", "../../..", "checkout"),
            ("clone to checkout", UP_SEP_CP, "../lane-b", "checkout"),
            ("checkout to clone", "../lane-b", UP_SEP_CP, "clone")):
        config = os.path.join(ROOT, "xcl-detail-" + label.replace(" ", "-"))
        os.makedirs(config, exist_ok=True)
        got, _ = _decide_full("Bash", XCL_LANE, temp=XCL_TEMP, env={"CLAUDE_CONFIG_DIR": config},
                              command="cp %s/src/app.py %s/detail.py" % (source, dest))
        log = os.path.join(config, "guard.log")
        text = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
        want = "shell write into another %s: %s/detail.py" % (kind, dest)
        if got != "deny" or want not in text:
            problems.append("%s: want a deny logged as %r, got %s, log %r" % (label, want, got, text[-200:]))
    if problems:
        return False, "; ".join(problems)
    return True, "each refused cp is logged with its destination"


LOG_CHECKS_EXTRA.append(("other-checkout: the logged detail of a refused cp names the destination", xcl_cp_detail_case))


TEMP_DIR = None  # back to the system temp for the sections below


def xcl_override_write_case():
    """The separate-clone act is liftable: under a timed owner override a Write into a separate clone
    passes, because the owner may mean the write. Refused before the override."""
    config = ov_config("xcl-write")
    session = "ov-xcl-write"
    target = os.path.join(XCL_SEP, "note.txt")
    call = lambda s: ov_call("Write", {"file_path": target, "content": "x"}, XCL_LANE, config, session, s,
                             temp=XCL_TEMP)
    problem = ov_want(*call(0), "deny", "other-checkout")
    if problem:
        return False, "before the override: " + problem
    note = ov_type(config, session, "override 15m", 30)
    ok, why = ov_story([("under a timed override", lambda: call(60), "allow", "other-checkout")], note)
    return ok, why or "refused before the override, lifted under it"


def xcl_override_cd_case():
    """The separate-clone cd act is liftable: under a timed owner override a bare cd into a separate
    clone passes. Refused before the override."""
    config = ov_config("xcl-cd")
    session = "ov-xcl-cd"
    call = lambda s: ov_call("Bash", {"command": "cd " + slash(XCL_SEP)}, XCL_LANE, config, session, s,
                             temp=XCL_TEMP)
    problem = ov_want(*call(0), "deny", "other-checkout")
    if problem:
        return False, "before the override: " + problem
    note = ov_type(config, session, "override 15m", 30)
    ok, why = ov_story([("under a timed override", lambda: call(60), "allow", "other-checkout")], note)
    return ok, why or "refused before the override, lifted under it"


def xcl_override_stranded_case():
    """The stranded-cwd act is liftable too: under a timed owner override a relative write from a cwd
    stranded in a separate clone passes. Refused before the override."""
    config = ov_config("xcl-stranded")
    session = "ov-xcl-stranded"
    call = lambda s: ov_call("Bash", {"command": "echo x > note.txt"}, XCL_SEP, config, session, s,
                             env={"CLAUDE_PROJECT_DIR": XCL_PRIMARY}, temp=XCL_TEMP)
    problem = ov_want(*call(0), "deny", "other-checkout")
    if problem:
        return False, "before the override: " + problem
    note = ov_type(config, session, "override 15m", 30)
    ok, why = ov_story([("under a timed override", lambda: call(60), "allow", "other-checkout")], note)
    return ok, why or "refused before the override, lifted under it"


LOG_CHECKS_EXTRA.append(("other-checkout: an owner override lifts a Write into a separate clone",
                         xcl_override_write_case))
LOG_CHECKS_EXTRA.append(("other-checkout: an owner override lifts a cd into a separate clone",
                         xcl_override_cd_case))
LOG_CHECKS_EXTRA.append(("other-checkout: an owner override lifts a stranded cwd's relative write",
                         xcl_override_stranded_case))


# ------------------------------------------------------------------ other-checkout: git -C into a checkout
#
# `git -C <path>` names the folder a git verb runs in, so a verb that changes files there changes that
# checkout as `cd <path> && git <verb>` would. The cd act refuses that move; the -C form must be refused
# the same way. The -C target is read by the same resolver (`_segment_git_c_target`, through
# session_home_git_hit) and judged by the same exemptions as elsewhere() gives a cd: the agent's own
# checkout, its own red-run folder, a scratch clone under the temp folder, and for a top-level call its
# own scratchpad worktree (an agent call gets no scratchpad exemption). Each row is one registered case,
# so a failure names one form. An agent row first asserts its scope: the recording call from its own
# lane is allowed and writes its home record, so the verdict read is the agent rule's, not a missing home.
# Decision: agent-outside-home-tree-stops (other-checkout).
GCX_HOME = "gcxhome01"                 # the agent whose worktree is the recorded home
GCX_SIB = "gcxsib02"                   # a sibling agent's worktree: another checkout of the same clone
GCX_SESSION = "gcx-session-0001"       # a session id in the shape SESSION_ID_RE accepts
GCX_OTHER_SESSION = "gcx-session-0002"  # a second session, whose scratchpad holds none of the fixture
GCX_ORIGIN = XCL_ORIGIN                # names the scratch clones' repo, the same one as the separate-clone rows
GCX_TEMP = os.path.join(ROOT, "gcx_tmp")  # the temp folder the guard reads for these rows
GCX_FIX = {}                           # the fixture's paths, built once by _gcx_fixture
# Each @NAME in a command becomes the folder it names, so a command reads as the shell would type it.
GCX_TOKENS = (("@SCRATCH_WT", "scratch_wt"), ("@SCRATCH_CLONE", "scratch_clone"), ("@TMP_CLONE", "tmp_clone"),
              ("@PRIMARY", "primary"), ("@HOME", "home"), ("@SIB", "sib"), ("@RED", "red"), ("@EMPTY", "empty"))


def _gcx_fixture():
    """The primary checkout with the agent's lane, a sibling lane, the agent's red-run folder, a scratchpad
    worktree of the primary, a scratchpad clone of the same repo, a same-repo clone under the temp folder
    and a linked worktree on an orphan branch, which has no commit yet. Built once. Returns the paths by name."""
    if GCX_FIX:
        return GCX_FIX
    primary, home, sib, _ = _cross_checkout_fixture(
        "gcx", lanes=("agent-" + GCX_HOME, "agent-" + GCX_SIB), origin=GCX_ORIGIN)
    red = sh_add_lane(primary, "agent-" + GCX_HOME + "-red")[0]
    # A session's own lane, not an agent's: a top-level call records it as the session's home, and a session
    # record never names an agent-shaped tree (session_home_agent_tree).
    lane = sh_add_lane(primary, "lane-gcx")[0]
    pad = os.path.join(GCX_TEMP, "-home-user-claude-settings", GCX_SESSION, "scratchpad")
    scratch_wt = os.path.join(pad, "wt-notes")
    scratch_clone = os.path.join(pad, "clone")
    tmp_clone = os.path.join(GCX_TEMP, "tmp-clone")
    empty = os.path.join(primary, ".claude", "worktrees", "gcx-empty")
    os.makedirs(pad, exist_ok=True)
    added = run_vcs(primary, "worktree", "add", "-q", scratch_wt, "-b", "gcx-scratch-notes")
    if added.returncode != 0:
        sys.exit("fixture setup failed: the scratchpad worktree at %r: %s" % (scratch_wt, added.stderr.strip()))
    orphaned = run_vcs(primary, "worktree", "add", "-q", "--orphan", "-b", "gcx-empty-notes", empty)
    if orphaned.returncode != 0 or not os.path.exists(os.path.join(empty, ".git")):
        sys.exit("fixture setup failed: the orphan worktree at %r: %s" % (empty, orphaned.stderr.strip()))
    _xcl_clone(scratch_clone, GCX_ORIGIN)
    _xcl_clone(tmp_clone, GCX_ORIGIN)
    GCX_FIX.update(primary=primary, home=home, sib=sib, red=red, lane=lane, scratch_wt=scratch_wt,
                   scratch_clone=scratch_clone, tmp_clone=tmp_clone, empty=empty)
    return GCX_FIX


def _gcx_command(template):
    """TEMPLATE with each @NAME token replaced by its folder, slashed."""
    fix = _gcx_fixture()
    text = template
    for token, key in GCX_TOKENS:
        text = text.replace(token, slash(fix[key]))
    return text


def _gcx_listed(fix):
    """'' when `git worktree list` names every checkout of the fixture, else the key of the first it does not."""
    listed = run_vcs(fix["primary"], "worktree", "list", "--porcelain")
    if listed.returncode != 0:
        return "git worktree list failed: %s" % listed.stderr.strip()
    named = {os.path.realpath(line[len("worktree "):]) for line in listed.stdout.splitlines()
             if line.startswith("worktree ")}
    for key in ("primary", "home", "sib", "red", "lane", "scratch_wt", "empty"):
        if os.path.realpath(fix[key]) not in named:
            return "git worktree list does not name the %s checkout" % key
    return ""


def _gcx_scope_problem(fix):
    """'' when the agent's recording call from its own lane is allowed and writes its home record, and git
    lists every fixture checkout. A -C row reads its target as a checkout only when git lists it."""
    got, reason = _decide_full("Bash", fix["home"], agent_id=GCX_HOME, temp=GCX_TEMP, command="echo hi")
    if got != "allow":
        return "the agent's recording call: want allow, got %s (%s)" % (got, reason[:120])
    if not os.path.isfile(os.path.join(fix["primary"], ".git", "agent-homes", GCX_HOME)):
        return "the agent's recording call wrote no home record"
    return _gcx_listed(fix)


def _gcx_row(expect, cwd_key, template, agent=GCX_HOME, session=None, scope=None):
    """One case: the verdict on the command TEMPLATE from the folder named CWD_KEY ("home" or "primary"),
    as the agent GCX_HOME, or as a top-level call when AGENT is None. A deny must name other-checkout and
    no path. An allow must pass. SCOPE is the scope check of a top-level row, run where an agent row
    runs `_gcx_scope_problem`."""
    def check():
        fix = _gcx_fixture()
        if agent:
            problem = _gcx_scope_problem(fix)
            if problem:
                return False, problem
        elif scope:
            problem = scope(fix)
            if problem:
                return False, problem
        command = _gcx_command(template)
        got, reason = _decide_full("Bash", fix[cwd_key], agent_id=agent, session=session,
                                   temp=GCX_TEMP, command=command)
        if got != expect:
            return False, "%s: want %s, got %s (%s)" % (command, expect, got, reason[:120])
        if expect == "allow":
            return True, "allowed"
        names = [ROOT, slash(ROOT), GCX_TEMP, slash(GCX_TEMP)]
        names += list(fix.values()) + [slash(path) for path in fix.values()]
        problems = _other_checkout_problems(command, got, reason, names)
        return (False, "; ".join(problems)) if problems else (True, "refused as other-checkout, no path named")
    return check


def gcx_scope_case():
    """The scope the agent rows read: the agent's recording call from its own lane is allowed, writes its
    home record, and git lists every fixture checkout. A row below is read only once this holds."""
    problem = _gcx_scope_problem(_gcx_fixture())
    return (False, problem) if problem else (True, "the agent's recording call is allowed, writes its home "
                                                   "record, and git lists every checkout")


LOG_CHECKS_EXTRA.append(("other-checkout: an agent's own lane call is judged as its own checkout and records its "
                         "home", gcx_scope_case))
# Refused: an agent's git -C that changes files in another checkout of the clone, whatever form names it.
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit into the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C @PRIMARY commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C add into the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C @PRIMARY add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's cd into its own lane, then git -C commit into the primary "
                         "checkout, is refused",
                         _gcx_row("deny", "home", "cd @HOME && git -C @PRIMARY commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit by a relative path that resolves to the "
                         "primary checkout is refused",
                         _gcx_row("deny", "home", "git -C ../../.. commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit chained to -C the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C @HOME -C @PRIMARY commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit whose relative -C chain ends at the primary "
                         "checkout is refused",
                         _gcx_row("deny", "home", "git -C @PRIMARY/.claude -C .. commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit after && into the primary checkout is refused",
                         _gcx_row("deny", "home", "true && git -C @PRIMARY commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit into a sibling agent's worktree is refused",
                         _gcx_row("deny", "home", "git -C @SIB commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit into a linked worktree in its own scratchpad "
                         "is refused",
                         _gcx_row("deny", "home", "git -C @SCRATCH_WT commit -m x", session=GCX_SESSION)))
LOG_CHECKS_EXTRA.append(("other-checkout: a top-level git -C commit into a linked worktree in another session's "
                         "scratchpad is refused",
                         _gcx_row("deny", "primary", "git -C @SCRATCH_WT commit -m x", agent=None,
                                  session=GCX_OTHER_SESSION)))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit into a checkout with no commit yet is refused",
                         _gcx_row("deny", "home", "git -C @EMPTY commit -m x")))
# A quote, a `#` or an apostrophe inside a string is text, and the real call beside it still counts.
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit after an echo whose quoted text holds a # is refused",
                         _gcx_row("deny", "home", 'echo "# note" && git -C @PRIMARY commit -m x')))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit whose message holds a quoted apostrophe is refused",
                         _gcx_row("deny", "home", 'git -C @PRIMARY commit -m "pins, don\'t"')))
# A walk through the agent's own red-run folder name is judged on the folder it resolves to, as a cd form is:
# the `..` after the name climbs out of it. The name alone must not pass the walk.
GCX_RED_WALK = "../agent-" + GCX_HOME + "-red"
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C add by a relative walk through its own red-run folder "
                         "name to the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C " + GCX_RED_WALK + "/../../.. add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit by the same walk to the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C " + GCX_RED_WALK + "/../../.. commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C add by the same walk ending at a sibling agent's worktree "
                         "is refused",
                         _gcx_row("deny", "home", "git -C " + GCX_RED_WALK + "/../agent-" + GCX_SIB + " add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C add by an absolute walk through its own red-run folder "
                         "to the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C @RED/../../.. add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's cd by the same walk into the primary checkout, then git add, is "
                         "refused",
                         _gcx_row("deny", "home", "cd " + GCX_RED_WALK + "/../../.. && git add f")))
# Allowed: the agent's own checkout and red-run folder, the reads, a folder no word names, a text-only
# git -C, a scratch clone, and a -C chain whose last folder is the agent's own.
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit in its own worktree is allowed",
                         _gcx_row("allow", "home", "git -C @HOME commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C status of the primary checkout is allowed",
                         _gcx_row("allow", "home", "git -C @PRIMARY status")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C log of the primary checkout is allowed",
                         _gcx_row("allow", "home", "git -C @PRIMARY log --oneline -1")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C diff of the primary checkout is allowed",
                         _gcx_row("allow", "home", "git -C @PRIMARY diff")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C add in its own red-run folder is allowed",
                         _gcx_row("allow", "home", "git -C @RED add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C add in a folder under its own red-run folder is allowed",
                         _gcx_row("allow", "home", "git -C @RED/src add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit into a folder named by an unset variable is "
                         "allowed",
                         _gcx_row("allow", "home", "git -C $GCX_TARGET commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: a git -C commit into the primary checkout, quoted as an echo argument, "
                         "is allowed",
                         _gcx_row("allow", "home", 'echo "git -C @PRIMARY commit -m x"')))
LOG_CHECKS_EXTRA.append(("other-checkout: a git -C commit into the primary checkout, in a comment, is allowed",
                         _gcx_row("allow", "home", "# git -C @PRIMARY commit -m x\nls")))
# A multi-line quoted string and a quoted heredoc body are text across lines, as a template literal is.
LOG_CHECKS_EXTRA.append(("other-checkout: a git -C commit into the primary checkout, in a multi-line quoted string, "
                         "is allowed",
                         _gcx_row("allow", "home", 'echo "first line\ngit -C @PRIMARY commit -m x"')))
LOG_CHECKS_EXTRA.append(("other-checkout: a git -C commit into the primary checkout, in a quoted heredoc body, is "
                         "allowed",
                         _gcx_row("allow", "home", "cat <<'EOF'\ngit -C @PRIMARY commit -m x\nEOF")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit into a scratch clone in its scratchpad is allowed",
                         _gcx_row("allow", "home", "git -C @SCRATCH_CLONE commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C add into a scratch clone in its scratchpad is allowed",
                         _gcx_row("allow", "home", "git -C @SCRATCH_CLONE add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C commit into a same-repo clone under the temp folder is "
                         "allowed",
                         _gcx_row("allow", "home", "git -C @TMP_CLONE commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: a git -C chain that ends at the agent's own lane is allowed after a -C "
                         "into the primary checkout",
                         _gcx_row("allow", "home", "git -C @PRIMARY -C @HOME commit -m x")))
# A top-level call (no agent_id) passes its own scratchpad worktree and clone, as elsewhere() gives it.
LOG_CHECKS_EXTRA.append(("other-checkout: a top-level git -C commit into a linked worktree in its own scratchpad is "
                         "allowed",
                         _gcx_row("allow", "primary", "git -C @SCRATCH_WT commit -m x", agent=None,
                                  session=GCX_SESSION)))
LOG_CHECKS_EXTRA.append(("other-checkout: a top-level git -C commit into a clone in its own scratchpad is allowed",
                         _gcx_row("allow", "primary", "git -C @SCRATCH_CLONE commit -m x", agent=None,
                                  session=GCX_SESSION)))

# ------------------------------------------------------------------ other-checkout: git -C verbs
#
# The rows pin other_checkout_hit's `git -C` judgment. It judges `git -C <other checkout>` for every verb in
# OTHER_CHECKOUT_GIT_VERBS, including the verbs that change a checkout's files or index without moving a branch
# (`rm`, `mv`, `update-index`, `read-tree`, `checkout-index`), and passes the reads. The -C form gets the verdict
# the cd form gets: `git -C <primary> rm f` is refused as `cd <primary> && git rm f` is. A `git -C` into a
# session's recorded lane is refused as its `cd && git` form is, so no row asks it to pass.
GCX_TOP_SESSION = "gcx-session-0003"  # a session whose top-level call from its own lane records that lane


def _gcx_top_lane_scope(fix):
    """'' when a top-level call from the session's lane is allowed and records that lane as the session's
    home, else the problem. A top-level row reads its verdict only once this holds."""
    got, reason = _decide_full("Bash", fix["lane"], session=GCX_TOP_SESSION, temp=GCX_TEMP, command="echo hi")
    if got != "allow":
        return "the session's recording call: want allow, got %s (%s)" % (got, reason[:120])
    if not sh_holds(fix["primary"], GCX_TOP_SESSION, fix["lane"]):
        return "the session's recording call wrote no session record naming its lane"
    return ""


# Refused: a git verb that changes a checkout's files or index, run by `git -C` into the primary checkout,
# by an absolute path or a relative one that resolves there.
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C rm in the primary checkout, by a relative path that "
                         "resolves there, is refused",
                         _gcx_row("deny", "home", "git -C ../../.. rm f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C mv in the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C @PRIMARY mv a b")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C update-index in the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C @PRIMARY update-index --add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C read-tree in the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C @PRIMARY read-tree HEAD")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C checkout-index in the primary checkout is refused",
                         _gcx_row("deny", "home", "git -C @PRIMARY checkout-index -a")))
# The cd form of the rm row is refused, and the git -C rm above is refused the same way.
LOG_CHECKS_EXTRA.append(("the cd form of the git -C rm row: an agent's cd into the primary checkout, then git rm, is "
                         "refused",
                         _gcx_row("deny", "home", "cd @PRIMARY && git rm f")))
# Allowed: the reads of the primary checkout, by an absolute path and by a relative one.
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C ls-files of the primary checkout is allowed",
                         _gcx_row("allow", "home", "git -C @PRIMARY ls-files")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C ls-files by a relative path to the primary checkout "
                         "is allowed",
                         _gcx_row("allow", "home", "git -C ../../.. ls-files")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C status by a relative path to the primary checkout "
                         "is allowed",
                         _gcx_row("allow", "home", "git -C ../../.. status")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C rev-parse of the primary checkout is allowed",
                         _gcx_row("allow", "home", "git -C @PRIMARY rev-parse HEAD")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's git -C show of the primary checkout is allowed",
                         _gcx_row("allow", "home", "git -C @PRIMARY show HEAD")))
# A top-level call whose session record names its own lane still gets no exemption for a sibling agent's
# home: the git -C commit is refused. Scope first: the session's recording call from its lane writes the record.
LOG_CHECKS_EXTRA.append(("other-checkout: a top-level git -C commit into a sibling agent's home, with a session record "
                         "naming another lane, is refused",
                         _gcx_row("deny", "primary", "git -C @SIB commit -m x", agent=None,
                                  session=GCX_TOP_SESSION, scope=_gcx_top_lane_scope)))

# env -C and env --chdir set the folder the git after them runs in, so a git verb that env moves into a
# checkout is judged there, as the git -C form is. Each row is one spelling, so a failure names one form.
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's env -C commit into the primary checkout is refused",
                         _gcx_row("deny", "home", "env -C @PRIMARY git commit -m x")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's env --chdir add in the primary checkout is refused",
                         _gcx_row("deny", "home", "env --chdir @PRIMARY git add f")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's env --chdir=<path> add in the primary checkout is refused",
                         _gcx_row("deny", "home", "env --chdir=@PRIMARY git add f")))
# Read from the agent's home, the git -C part alone stays inside the home, so only the env -C climb reaches
# the primary checkout.
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's env -C then git -C, two relative folders that together reach "
                         "the primary checkout, is refused",
                         _gcx_row("deny", "home", "env -C ../../.. git -C . rm f")))
# These rows pin the allows the guard must keep, so each is a guard, not a red case.
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's env -C status of the primary checkout is allowed",
                         _gcx_row("allow", "home", "env -C @PRIMARY git status")))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's env -C commit into a variable folder is allowed",
                         _gcx_row("allow", "home", 'env -C "$WT" git commit -m x')))
LOG_CHECKS_EXTRA.append(("other-checkout: an agent's env -C commit into its own home is allowed",
                         _gcx_row("allow", "home", "env -C @HOME git commit -m x")))
def _guard_core_under_test():
    """The guard_core module the run-folder rows read: the folder of GUARD, loaded fresh on each call, so a
    GUARD_UNDER_TEST copy is the one read."""
    import importlib.util
    folder = os.path.dirname(GUARD)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    spec = importlib.util.spec_from_file_location("guard_core_under_test", os.path.join(folder, "guard_core.py"))
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    return core


def run_dir_env_c_case():
    """_run_dir returns the folder an `env -C <dir>` names, as it returns the folder a `git -C <dir>` names.
    The git -C form is the control and pins the reader's answer; the env -C form must match it, not the cwd.
    guard_core loads from the folder of GUARD, so a GUARD_UNDER_TEST copy is the one read. Both folders are
    named under ROOT, the run folder, and nothing is read or written on disk."""
    core = _guard_core_under_test()
    target = os.path.join(ROOT, "run-dir-target")
    cwd = os.path.join(ROOT, "run-dir-cwd")
    control = core._run_dir("git -C \"%s\" status" % slash(target), cwd)
    if os.path.normpath(control) != os.path.normpath(target):
        return False, "control: git -C reads %s, want %s" % (control, target)
    got = core._run_dir("env -C \"%s\" git status" % slash(target), cwd)
    if os.path.normpath(got) != os.path.normpath(target):
        return False, "env -C reads %s, want %s (the cwd is %s)" % (got, target, cwd)
    return True, "env -C and git -C both read the named folder"


LOG_CHECKS_EXTRA.append(("other-checkout: _run_dir reads the folder an env -C names, as it reads a git -C",
                         run_dir_env_c_case))


# THE RUN FOLDER OF A COMMAND TYPED FROM A LINKED LANE. _run_dir names the folder each spelling runs in: a
# relative env -C joins onto the folder the earlier cd left, not the shell cwd, and a cd after an env -C sets
# the folder over it. Each row is one spelling, so a failure names one form. Scope before subject (P7): the
# plain cd into the primary is read first, and a row reports on its own spelling only when that cd reads right.
RUN_DIR_PRIM = os.path.join(ROOT, "run-dir-prim")   # the primary checkout
RUN_DIR_LANE = os.path.join(ROOT, "run-dir-lane")   # the linked lane the command is typed from
RUN_DIR_CLEAN = os.path.join(ROOT, "run-dir-clean")  # another folder, neither the primary nor the lane


def _run_dir_names(command, want, cause):
    """_run_dir of `command`, typed from RUN_DIR_LANE, names `want`. `cause` is the one misreading a miss shows."""
    core = _guard_core_under_test()
    scope = core._run_dir("cd %s && git status" % slash(RUN_DIR_PRIM), RUN_DIR_LANE)
    if os.path.normpath(scope) != os.path.normpath(RUN_DIR_PRIM):
        return False, "scope: a plain cd into the primary checkout reads %s, want %s" % (scope, RUN_DIR_PRIM)
    got = core._run_dir(command, RUN_DIR_LANE)
    if os.path.normpath(got) != os.path.normpath(want):
        return False, "%s: _run_dir reads %s, want %s" % (cause, got, want)
    return True, "_run_dir reads %s for: %s" % (want, command)


def _run_dir_row(command, want, cause):
    """One row: a zero-argument case that runs _run_dir_names on one spelling."""
    return lambda: _run_dir_names(command, want, cause)


_RELATIVE_ENV_C = "a relative env -C joined onto the shell cwd, not onto the folder the earlier cd left"
LOG_CHECKS_EXTRA.append(("other-checkout: _run_dir joins a relative env -C onto the folder an earlier cd left",
                         _run_dir_row("cd %s && env -C . git status" % slash(RUN_DIR_PRIM), RUN_DIR_PRIM,
                                      _RELATIVE_ENV_C)))
LOG_CHECKS_EXTRA.append(("other-checkout: _run_dir joins a relative env -C sub onto the folder an earlier cd left",
                         _run_dir_row("cd %s && env -C sub git status" % slash(RUN_DIR_PRIM),
                                      os.path.join(RUN_DIR_PRIM, "sub"), _RELATIVE_ENV_C)))
LOG_CHECKS_EXTRA.append(("other-checkout: _run_dir lets a cd after an env -C decide the folder over the env -C",
                         _run_dir_row("env -C %s git status && cd %s && git status"
                                      % (slash(RUN_DIR_LANE), slash(RUN_DIR_PRIM)),
                                      RUN_DIR_PRIM, "an env -C folder beat the cd after it")))
# A guard row: an env -C of the primary checkout alone must be read as the primary, or the guard judges the wrong checkout.
LOG_CHECKS_EXTRA.append(("other-checkout guard: _run_dir reads an env -C of the primary checkout as the primary",
                         _run_dir_row("env -C %s git status" % slash(RUN_DIR_PRIM), RUN_DIR_PRIM,
                                      "an env -C of the primary checkout was read as something else")))

# An env -C moves only the program it runs. Its folder reaches a bare git that follows it only when EVERY git
# segment of the command carries an env -C folder. Otherwise a bare git runs in the shell's folder: the cwd,
# or the folder the last cd left. The three red rows are the three places a bare git can sit beside an env -C
# into another folder: after it, after a cd and it, and ahead of it. Each row is one spelling, so a failure
# names one form.
LOG_CHECKS_EXTRA.append(("other-checkout: _run_dir reads a bare git after an env -C into another folder in the shell's folder",
                         _run_dir_row("env -C %s git status && git log" % slash(RUN_DIR_CLEAN), RUN_DIR_LANE,
                                      "a bare git after an env -C reads the env folder, as if the env -C moved the shell")))
LOG_CHECKS_EXTRA.append(("other-checkout: _run_dir reads a bare git after a cd and an env -C in the cd's folder",
                         _run_dir_row("cd %s && env -C %s git status && git log" % (slash(RUN_DIR_PRIM), slash(RUN_DIR_CLEAN)),
                                      RUN_DIR_PRIM,
                                      "a bare git after a cd and an env -C reads the env folder, as if the env -C moved the shell past the cd")))
LOG_CHECKS_EXTRA.append(("other-checkout: _run_dir reads a bare git ahead of an env -C into another folder in the shell's folder",
                         _run_dir_row("git status && env -C %s git log" % slash(RUN_DIR_CLEAN), RUN_DIR_LANE,
                                      "a bare git ahead of an env -C reads the env folder, as if the env -C moved the shell for it")))
# The guards below pin what each red row must keep. A git -C under an env -C joins onto that env folder, and a
# relative one chains onto it. A non-git env -C moves nothing. A relative git -C after a cd reads the shell's
# folder, and a git -C ahead of a cd keeps its folder over the cd. With an env -C on every git segment, the last
# env -C folder is read.
LOG_CHECKS_EXTRA.append(("other-checkout guard: _run_dir joins a git -C onto the env -C folder of its own segment",
                         _run_dir_row("env -C a git -C b status", os.path.join(RUN_DIR_LANE, "a", "b"),
                                      "a git -C under an env -C was not joined onto that env folder")))
LOG_CHECKS_EXTRA.append(("other-checkout guard: _run_dir reads a git after an env -C of a non-git program as the shell's folder",
                         _run_dir_row("env -C %s true && git status" % slash(RUN_DIR_PRIM), RUN_DIR_LANE,
                                      "an env -C of a non-git program moved the shell's folder")))
LOG_CHECKS_EXTRA.append(("other-checkout guard: _run_dir reads a relative git -C after a cd in the shell's folder",
                         _run_dir_row("cd %s && git -C . status" % slash(RUN_DIR_PRIM), RUN_DIR_LANE,
                                      "a relative git -C after a cd joined onto the cd folder, not the shell's folder")))
LOG_CHECKS_EXTRA.append(("other-checkout guard: _run_dir reads a git -C ahead of a cd in its own folder, not the cd's",
                         _run_dir_row("git -C %s status && cd %s && git status" % (slash(RUN_DIR_LANE), slash(RUN_DIR_PRIM)),
                                      RUN_DIR_LANE,
                                      "a cd after a git -C decided the folder over the git -C")))
LOG_CHECKS_EXTRA.append(("other-checkout guard: _run_dir reads the last env -C folder when every git segment carries one",
                         _run_dir_row("env -C %s git status && env -C %s git log" % (slash(RUN_DIR_PRIM), slash(RUN_DIR_CLEAN)),
                                      RUN_DIR_CLEAN,
                                      "with an env -C on every git segment, the first env -C folder was read, not the last")))


# =========================================================================== refusal names home
#
# The other-checkout cd refusal names the session's recorded home. A read-only command gets `git -C <dir>`
# or Read/Grep, and no EnterWorktree. The worktree-home refusal names the agent's recorded home, and says to
# spawn a fresh agent when that home is gone. These rows are functions registered with LOG_CHECKS_EXTRA, not
# sh/add rows: a printed home sits under the test root and `.claude`, which FORBIDDEN_IN_A_REASON forbids to
# every rule. Each function names the fragments it checks, and the config-file names stay forbidden.
RNH_SESSION = "rnh-session-0001"        # a session whose record names lane-a
RNH_EMPTY = "rnh-session-0002"          # a session whose record file is empty
RNH_NONE = "rnh-session-0003"           # a session with no record file
RNH_AGENT = "rnhagent01"                # an isolated agent whose home is present
RNH_GONE = "rnhagent02"                 # an isolated agent whose home was removed
RNH_FREE = "rnhagent03"                 # an agent with no record at all
RNH_SWITCH = "rnh-session-0004"         # a session whose record names lane-a, then calls from lane-b
RNH_ENV = {"CLAUDE_PROJECT_DIR": None}  # unset, so a lane cwd never reads as stranded
_RNH = {}


def _rnh_checkout():
    """hooks/guard_checkout.py, loaded fresh, for its record path helpers. The record layout is the guard's."""
    import importlib.util
    folder = os.path.dirname(GUARD)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    spec = importlib.util.spec_from_file_location("guard_checkout_rnh", os.path.join(folder, "guard_checkout.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _rnh_setup_allow(tool, cwd, **kw):
    """A setup call that the guard must allow. It writes a home record as a side effect."""
    got, reason = _decide_full(tool, cwd, env=RNH_ENV, **kw)
    if got != "allow":
        sys.exit("fixture setup failed: the setup call %r from %r was %s: %s" % (kw, cwd, got, reason[:160]))


def _rnh_fixture():
    """One primary with lane-a and lane-b, and a clone of another repo. Records: a session that names lane-a
    (the guard writes it on a top-level call from lane-a), an empty record, no record for a third session; an
    agent whose home is present, and one whose home was removed. Built once."""
    if _RNH:
        return _RNH
    primary, lane_a, lane_b, _ = _cross_checkout_fixture("rnh")
    other = os.path.join(ROOT, "rnh_other")
    _xcl_clone(other, "https://github.com/example-owner/other-repo.git")
    agent_a = os.path.join(primary, ".claude", "worktrees", "agent-" + RNH_AGENT)
    agent_g = os.path.join(primary, ".claude", "worktrees", "agent-" + RNH_GONE)
    for folder, name in ((agent_a, RNH_AGENT), (agent_g, RNH_GONE)):
        made = run_vcs(primary, "worktree", "add", "-q", folder, "-b", "rnh-" + name)
        if made.returncode != 0:
            sys.exit("fixture setup failed: the worktree add at %r: %s" % (folder, made.stderr.strip()))
    core = _rnh_checkout()
    session_record = core.session_home_record({"session_id": RNH_SESSION}, primary)
    _rnh_setup_allow("Bash", lane_a, session=RNH_SESSION, command="echo hi")
    if not os.path.isfile(session_record):
        sys.exit("fixture setup failed: no session record at %r after a top-level call from lane-a" % session_record)
    empty_record = core.session_home_record({"session_id": RNH_EMPTY}, primary)
    os.makedirs(os.path.dirname(empty_record), exist_ok=True)
    write(empty_record, "")
    _rnh_setup_allow("Bash", agent_a, agent_id=RNH_AGENT, command="echo hi")
    agent_record = core.agent_home_record_path(primary, RNH_AGENT)
    if not agent_record or not os.path.isfile(agent_record):
        sys.exit("fixture setup failed: no agent home record at %r" % agent_record)
    _rnh_setup_allow("Bash", agent_g, agent_id=RNH_GONE, command="echo hi")
    gone_record = core.agent_home_record_path(primary, RNH_GONE)
    run_vcs(primary, "worktree", "remove", "--force", agent_g)
    run_vcs(primary, "branch", "-D", "rnh-" + RNH_GONE)
    if not gone_record or not os.path.isfile(gone_record) or os.path.exists(agent_g):
        sys.exit("fixture setup failed: the removed home of %r is not as the row needs" % RNH_GONE)
    _RNH.update(primary=primary, lane_a=lane_a, lane_b=lane_b, other=other, agent_a=agent_a,
                agent_g=agent_g, target=os.path.join(primary, "src", "app.py"))
    return _RNH


def _rnh_forms(path):
    """The spellings a printed path can take: as given, realpath'd (macOS maps /var to /private/var), slash form."""
    return (path, os.path.realpath(path), slash(path))


def _rnh_names(reason, path):
    return any(form in reason for form in _rnh_forms(path))


def _rnh_leaks(label, reason):
    """The reason names no config file, whatever home it names."""
    return ["%s: the refusal names %r" % (label, word)
            for word in ("settings.json", "CLAUDE.md", "guard.py") if word in reason]


def _rnh_refused(label, got, reason, rule):
    if got != "deny":
        return ["%s: want deny, got %s (%s)" % (label, got, reason[:120])]
    if rule not in reason:
        return ["%s: the refusal does not name %s: %s" % (label, rule, reason[:160])]
    return []


def _rnh_result(problems, ok_text):
    return (False, "; ".join(problems)) if problems else (True, ok_text)


def rnh_cd_read_only_case():
    """Rule other-checkout, a cd into the sibling lane-b chained to a read-only command, from a session whose
    record names lane-a: refused, names lane-a as the recorded home, says git -C or Read or Grep already pass,
    names no EnterWorktree, names neither the refused checkout nor `cd` as a route."""
    fix = _rnh_fixture()
    problems = []
    for words in ("git status", "ls"):
        label = "cd into a sibling, then %s, from a session with a recorded home" % words
        got, reason = _decide_full("Bash", fix["lane_a"], session=RNH_SESSION, env=RNH_ENV,
                                   command="cd %s && %s" % (slash(fix["lane_b"]), words))
        problems += _rnh_refused(label, got, reason, "other-checkout")
        if got != "deny":
            continue
        if not _rnh_names(reason, fix["lane_a"]):
            problems.append("%s: the refusal does not name the recorded home: %s" % (label, reason[:160]))
        if "EnterWorktree" in reason:
            problems.append("%s: a read-only refusal names EnterWorktree" % label)
        if "git -C" not in reason:
            problems.append("%s: the refusal does not say git -C" % label)
        if not re.search(r"\b(Read|Grep)\b", reason):
            problems.append("%s: the refusal does not say Read or Grep already pass" % label)
        if "`cd`" in reason:
            problems.append("%s: the refusal names `cd` as a route" % label)
        if _rnh_names(reason, fix["lane_b"]):
            problems.append("%s: the refusal names the refused checkout" % label)
        problems += _rnh_leaks(label, reason)
    return _rnh_result(problems, "read-only cd refusals name the recorded home, say git -C or Read or Grep, and name no EnterWorktree")


def _rnh_write_cd_problems(label, fix, command):
    """The problems with a refusal of a cd into lane-b chained to COMMAND, from a session whose record names
    lane-a. A write refusal names the recorded home, keeps the EnterWorktree call, and takes no read-only
    clause: that clause says `git -C` and Read already pass, which a write does not get."""
    got, reason = _decide_full("Bash", fix["lane_a"], session=RNH_SESSION, env=RNH_ENV, command=command)
    problems = _rnh_refused(label, got, reason, "other-checkout")
    if got == "deny":
        if not _rnh_names(reason, fix["lane_a"]):
            problems.append("%s: the refusal does not name the recorded home: %s" % (label, reason))
        if "EnterWorktree" not in reason or "needs no change of directory" in reason:
            problems.append("%s: a write refusal gets the read-only text, not the EnterWorktree advice: %s"
                            % (label, reason))
        problems += _rnh_leaks(label, reason)
    return problems


def rnh_cd_write_case():
    """Rule other-checkout, a cd into lane-b chained to a redirect write, from a session whose record names
    lane-a: refused, names the recorded home, and keeps the EnterWorktree call for a write. Not a control for
    shell_may_write: `echo` is no read word, so shell_reads_only sends it to the write text as well. The gate
    alone is pinned by rnh_cd_may_write_case."""
    fix = _rnh_fixture()
    label = "cd into a sibling, then a redirect write, from a session with a recorded home"
    problems = _rnh_write_cd_problems(label, fix, "cd %s && echo x > note.txt" % slash(fix["lane_b"]))
    return _rnh_result(problems, "the write refusal names the recorded home and keeps EnterWorktree")


# Writes that a cd-chained call must get the write text for. shell_may_write misses the first four (no mutating
# word, no redirect). It sees tee and rm, which are mutating words. Find's -fprint is a write flag that only
# shell_reads_only reads.
RNH_CHAINED_WRITES = (
    ("git commit", "git commit -m x"),
    ("git push", "git push origin HEAD"),
    ("git reset --hard", "git reset --hard HEAD"),
    ("make test", "make test"),
    ("find -fprint", "find . -fprint f"),
    ("tee", "tee f"),
    ("xargs rm", "xargs rm"),
)


def rnh_cd_chained_write_case():
    """Rule other-checkout, a cd into lane-b chained to a git commit, a git push, a git reset --hard, make test,
    find -fprint, tee or xargs rm, from a session whose record names lane-a: each is refused with the write text,
    which keeps EnterWorktree and takes no read-only clause."""
    fix = _rnh_fixture()
    problems = []
    for name, words in RNH_CHAINED_WRITES:
        label = "cd into a sibling, then %s, from a session with a recorded home" % name
        problems += _rnh_write_cd_problems(label, fix, "cd %s && %s" % (slash(fix["lane_b"]), words))
    return _rnh_result(problems, "a cd chained to a write, a find -fprint, tee or xargs rm takes the write text")


# Git's read verbs that write a file under --output. shell_reads_only takes each verb for a read.
RNH_OUTPUT_WRITES = (
    ("git log --output", "git log --output=o"),
    ("git diff --output", "git diff --output=o"),
    ("git show --output", "git show --output=o"),
)


def rnh_cd_output_write_case():
    """Rule other-checkout, a cd into lane-b chained to git log, git diff or git show with --output, from a session
    whose record names lane-a: each writes a file, so each is refused with the write text, which keeps EnterWorktree
    and takes no read-only clause. shell_reads_only takes each verb for a read, so the write text must come from
    the --output flag."""
    fix = _rnh_fixture()
    problems = []
    for name, words in RNH_OUTPUT_WRITES:
        label = "cd into a sibling, then %s, from a session with a recorded home" % name
        problems += _rnh_write_cd_problems(label, fix, "cd %s && %s" % (slash(fix["lane_b"]), words))
    return _rnh_result(problems, "a cd chained to git log, git diff or git show with --output takes the write text")


def rnh_cd_may_write_case():
    """Rule other-checkout, the shell_may_write gate alone: a cd into lane-b chained to `cat a > b`, from a session
    whose record names lane-a. shell_reads_only takes cat for a read, so only the gate sends the redirect to the
    write text. Kills a mutant that turns the gate off (`if False:`)."""
    fix = _rnh_fixture()
    label = "cd into a sibling, then cat with a redirect, from a session with a recorded home"
    problems = _rnh_write_cd_problems(label, fix, "cd %s && cat a > b" % slash(fix["lane_b"]))
    return _rnh_result(problems, "a cd chained to a cat redirect takes the write text")


def rnh_cd_switched_lane_case():
    """Rule other-checkout, after a lane switch: a session whose record names lane-a calls from lane-b, and a
    chained cd into the primary is refused. The refusal names lane-b, the tree the call runs in, and never
    lane-a, the record read before the call. The record is seeded here and read back before the probe."""
    fix = _rnh_fixture()
    label = "a cd from lane-b, by a session whose record names lane-a"
    _rnh_setup_allow("Bash", fix["lane_a"], session=RNH_SWITCH, command="echo hi")
    record = _rnh_checkout().session_home_record({"session_id": RNH_SWITCH}, fix["primary"])
    try:
        with open(record, encoding="utf-8") as handle:
            held = handle.read().strip()
    except OSError:
        held = ""
    if held not in _rnh_forms(fix["lane_a"]):
        return False, "fixture setup failed: the record holds %r, not lane-a, before the lane-b call" % held
    got, reason = _decide_full("Bash", fix["lane_b"], session=RNH_SWITCH, env=RNH_ENV,
                               command="cd %s && ls" % slash(fix["primary"]))
    problems = _rnh_refused(label, got, reason, "other-checkout")
    if got == "deny":
        if _rnh_names(reason, fix["lane_a"]) or not _rnh_names(reason, fix["lane_b"]):
            problems.append("%s: the refusal names the record read before the call, not the tree the call runs in: %s"
                            % (label, reason))
        problems += _rnh_leaks(label, reason)
    return _rnh_result(problems, "a refusal after a lane switch names the lane the call runs in, never the stale record")


def rnh_cd_no_record_case():
    """Control: a session with no record file gets the old text, with no path. The old text is the
    stay-in-your-own-checkout line with the EnterWorktree call, for a write."""
    fix = _rnh_fixture()
    label = "cd into a sibling, then a redirect write, from a session with no record"
    got, reason = _decide_full("Bash", fix["lane_a"], session=RNH_NONE, env=RNH_ENV,
                               command="cd %s && echo x > note.txt" % slash(fix["lane_b"]))
    problems = _rnh_refused(label, got, reason, "other-checkout")
    if got == "deny":
        if "stay in your own checkout" not in reason:
            problems.append("%s: the old text is not printed: %s" % (label, reason[:160]))
        if "EnterWorktree" not in reason:
            problems.append("%s: the old EnterWorktree call is missing" % label)
        if _rnh_names(reason, fix["lane_a"]) or ".claude" in reason:
            problems.append("%s: the refusal names a home with no record" % label)
    return _rnh_result(problems, "a session with no record gets the old text and no path")


def rnh_cd_empty_record_case():
    """Control: a session whose record file is empty is refused with no home path and no crash."""
    fix = _rnh_fixture()
    label = "cd into a sibling, then a read, from a session with an empty record"
    got, reason = _decide_full("Bash", fix["lane_a"], session=RNH_EMPTY, env=RNH_ENV,
                               command="cd %s && ls" % slash(fix["lane_b"]))
    problems = _rnh_refused(label, got, reason, "other-checkout")
    if got == "deny" and _rnh_names(reason, fix["lane_a"]):
        problems.append("%s: the refusal names a home from an empty record: %s" % (label, reason[:160]))
    if got == "deny" and "which is" in reason:
        problems.append("%s: the refusal prints a home clause from an empty record: %s" % (label, reason[:160]))
    return _rnh_result(problems, "an empty record gives no home path and no crash")


def rnh_cd_bare_case():
    """Control: a bare `cd` into lane-b, from a session whose record names lane-a, keeps the old text. It names
    no home and keeps the EnterWorktree call. Only a chained cd takes the home clause."""
    fix = _rnh_fixture()
    label = "a bare cd into a sibling, from a session with a recorded home"
    got, reason = _decide_full("Bash", fix["lane_a"], session=RNH_SESSION, env=RNH_ENV,
                               command="cd %s" % slash(fix["lane_b"]))
    problems = _rnh_refused(label, got, reason, "other-checkout")
    if got == "deny" and _rnh_names(reason, fix["lane_a"]):
        problems.append("%s: the bare cd refusal names the recorded home: %s" % (label, reason[:160]))
    if got == "deny" and "EnterWorktree" not in reason:
        problems.append("%s: the old EnterWorktree call is missing: %s" % (label, reason[:160]))
    return _rnh_result(problems, "a bare cd keeps the old text, with no home path, from a session with a recorded home")


def rnh_cd_other_repo_case():
    """Control: a cd into a clone of a different repo from a session with a recorded home is allowed."""
    fix = _rnh_fixture()
    got, reason = _decide_full("Bash", fix["lane_a"], session=RNH_SESSION, env=RNH_ENV,
                               command="cd %s && ls" % slash(fix["other"]))
    problems = []
    if got != "allow":
        problems.append("a cd into a clone of another repo is %s: %s" % (got, reason[:160]))
    return _rnh_result(problems, "a cd into another repo's clone, from a session with a recorded home, is allowed")


def rnh_agent_home_case():
    """Rule worktree-home, an agent whose home is present writes into the primary's source: refused, names the
    recorded home, and does not name the refused target."""
    fix = _rnh_fixture()
    label = "an agent's Write into the primary, from its own worktree, with its home present"
    got, reason = _decide_full("Write", fix["agent_a"], agent_id=RNH_AGENT, env=RNH_ENV,
                               file_path=fix["target"], content="x")
    problems = _rnh_refused(label, got, reason, "worktree-home")
    if got == "deny":
        if not _rnh_names(reason, fix["agent_a"]):
            problems.append("%s: the refusal does not name the recorded home: %s" % (label, reason[:160]))
        if _rnh_names(reason, fix["target"]):
            problems.append("%s: the refusal names the refused target" % label)
        problems += _rnh_leaks(label, reason)
    return _rnh_result(problems, "the agent refusal names its recorded home and not the target")


def rnh_agent_gone_case():
    """Rule worktree-home, an agent whose home was removed is refused from the primary: names the recorded
    home, and says to spawn a fresh agent."""
    fix = _rnh_fixture()
    label = "an agent whose home was removed, from the primary"
    got, reason = _decide_full("Bash", fix["primary"], agent_id=RNH_GONE, env=RNH_ENV, command="echo hi")
    problems = _rnh_refused(label, got, reason, "worktree-home")
    if got == "deny":
        if not _rnh_names(reason, fix["agent_g"]):
            problems.append("%s: the refusal does not name the recorded home: %s" % (label, reason[:160]))
        if "fresh agent" not in reason:
            problems.append("%s: the refusal does not say to spawn a fresh agent: %s" % (label, reason[:160]))
        problems += _rnh_leaks(label, reason)
    return _rnh_result(problems, "a removed home names its recorded path and says to spawn a fresh agent")


def rnh_agent_free_case():
    """Control: an agent with no record at all, from the primary, is allowed."""
    fix = _rnh_fixture()
    got, reason = _decide_full("Bash", fix["primary"], agent_id=RNH_FREE, env=RNH_ENV, command="echo hi")
    problems = []
    if got != "allow":
        problems.append("an agent with no record is %s: %s" % (got, reason[:160]))
    return _rnh_result(problems, "an agent with no record is allowed")


LOG_CHECKS_EXTRA.append(("worktree-home: a read-only cd refusal from a session with a recorded home names the home, "
                         "says git -C or Read or Grep, and names no EnterWorktree", rnh_cd_read_only_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a cd refusal of a redirect write from a session with a recorded home names "
                         "the home and keeps EnterWorktree", rnh_cd_write_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a cd refusal of a git commit, git push, git reset --hard, make test, find -fprint, "
                         "tee or xargs rm from a session with a recorded home keeps EnterWorktree and takes no read-only "
                         "clause", rnh_cd_chained_write_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a cd refusal of git log, git diff or git show with --output from a session with a "
                         "recorded home keeps EnterWorktree and takes no read-only clause", rnh_cd_output_write_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a cd refusal of a cat redirect, where only the shell_may_write gate sends it to the "
                         "write text, keeps EnterWorktree", rnh_cd_may_write_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a cd refusal after a lane switch names the lane the call runs in, never the "
                         "record the session held before it", rnh_cd_switched_lane_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a cd refusal from a session with no record keeps the old text and names no path",
                         rnh_cd_no_record_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a cd refusal from a session with an empty record names no home path",
                         rnh_cd_empty_record_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a bare cd refusal from a session with a recorded home keeps the old text "
                         "and names no path", rnh_cd_bare_case))
LOG_CHECKS_EXTRA.append(("worktree-home: a cd into a clone of another repo from a session with a recorded home is allowed",
                         rnh_cd_other_repo_case))
LOG_CHECKS_EXTRA.append(("worktree-home: an agent's write outside its present home names the home and not the target",
                         rnh_agent_home_case))
LOG_CHECKS_EXTRA.append(("worktree-home: an agent whose home was removed is refused from the primary, names the home, "
                         "and says to spawn a fresh agent", rnh_agent_gone_case))
LOG_CHECKS_EXTRA.append(("worktree-home: an agent with no record is allowed from the primary", rnh_agent_free_case))


# The process starts of a guard call. The probe (s43811's probe_run, event "subprocess.Popen") runs the guard in its own
# process under an audit hook, so every git start the guard makes is recorded, whichever reader makes it.
def _starts_git(argv):
    """True when a recorded process start runs git. The audit event carries the command as a list on POSIX and as one
    string on Windows, where a quoted program path may hold spaces, so the first word is read with shlex."""
    import shlex
    if isinstance(argv, list):
        first = str(argv[0]) if argv else ""
    else:
        try:
            words = shlex.split(str(argv), posix=False)
        except ValueError:
            words = str(argv).split()
        first = words[0].strip('"') if words else ""
    return re.split(r"[\\/]", first)[-1].lower() in ("git", "git.exe")


def _git_starts(probe):
    """The argv of each git process start a probe recorded."""
    _stdout, starts, _log = probe
    return [item[0] for item in starts if _starts_git(item[0])]


def rnh_agent_home_git_starts_case():
    """Cost of rule worktree-home on an agent's own Bash call from its recorded home, a linked worktree. The call is allowed
    first (scope), then it must start no git process: the clone's common directory is read from files
    (git_reads._read_common_dir), so the call starts no `git rev-parse`."""
    fix = _rnh_fixture()
    label = "an agent's own Bash call from its recorded home"
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo hi"}, "cwd": fix["agent_a"],
                          "agent_id": RNH_AGENT})
    probe = probe_run("rnh-agent-git-starts", GUARD, payload, event="subprocess.Popen")
    if probe is None:
        return False, "%s: the audit probe did not finish" % label
    if probe[0].strip():
        return False, "%s: the call is not allowed, so its starts are not counted: %s" % (label, probe[0].strip()[:160])
    starts = _git_starts(probe)
    problems = []
    if starts:
        problems.append("%s: %d git processes started, want 0: %s"
                        % (label, len(starts), " ; ".join(str(argv) for argv in starts)[:400]))
    return _rnh_result(problems, "an agent's own call from its recorded home starts no git process")


def rnh_orchestrator_git_starts_case():
    """Control for rnh_agent_home_git_starts_case: the same Bash call with no agent_id starts no git process, so the starts
    that case counts belong to the agent's home check, and no other rule reads git for this payload."""
    fix = _rnh_fixture()
    label = "the same Bash call with no agent_id"
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo hi"}, "cwd": fix["agent_a"]})
    probe = probe_run("rnh-orchestrator-git-starts", GUARD, payload, event="subprocess.Popen")
    if probe is None:
        return False, "%s: the audit probe did not finish" % label
    starts = _git_starts(probe)
    problems = []
    if starts:
        problems.append("%s: %d git processes started, want 0: %s"
                        % (label, len(starts), " ; ".join(str(argv) for argv in starts)[:400]))
    return _rnh_result(problems, "the same call with no agent_id starts no git process")


LOG_CHECKS_EXTRA.append(("worktree-home: an agent's own Bash call from its recorded home starts no git process",
                         rnh_agent_home_git_starts_case))
LOG_CHECKS_EXTRA.append(("worktree-home: the same Bash call with no agent_id starts no git process",
                         rnh_orchestrator_git_starts_case))


# The checkers that read the log. THE COUNT IS READ FROM THIS LIST, never written beside it: a
# literal count drifts the moment a case is added, and a suite that miscounts its own cases is a
# suite a reader stops trusting.
