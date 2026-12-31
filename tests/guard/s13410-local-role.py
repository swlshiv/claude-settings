# section 13410
# Local tier (decision lease). A local session has no cloud remote id, so its roadmap-one-writer proof is the lease it holds on
# the checkout's origin (lease/triage), and no file. The cases pin that proof, and the rule that
# keeps Claude out of the launcher's state folder: a write, edit, delete or shell redirect into it is refused, while a read of it,
# or a write beside it, passes.
_LT_PREV_FAMILY = FAMILY
FAMILY = "merge"

LT_SID = "session_LTTRIAGE01"     # the session the files below are written for
LT_OTHER = "session_LTOTHER01"    # another session's id
LT_REPO = "o/r"                   # PUSHSSH's origin is git@github.com:o/r.git


def lt_role(session, role, repo=LT_REPO):
    return json.dumps({"session": session, "role": role, "repo": repo})


def lt_config(name, files, sub=os.path.join("state", "session-roles")):
    """A config directory for one case: its `sub` folder (state/session-roles by default) holds `files` ({file name: text}).
    Built on first use. A merge role file is written to `state` (merge/merge_role.py role_path)."""
    path = os.path.join(ROOT, "lt-cfg-" + name)

    def build():
        folder = os.path.join(path, sub)
        os.makedirs(folder, exist_ok=True)
        for fname, text in files.items():
            with open(os.path.join(folder, fname), "w", encoding="utf-8") as handle:
                handle.write(text)
    lazy_fixture([path], build)
    return path


LT_TRIAGE = lt_config("triage", {LT_SID + ".json": lt_role(LT_SID, "triage")})
LT_EMPTY = lt_config("empty", {})
LT_ROLEFILE = os.path.join(LT_TRIAGE, "state", "session-roles", LT_SID + ".json")
LT_FOLDER = os.path.join(LT_TRIAGE, "state", "session-roles")
LT_PUSH = VCS + " push origin roadmap"
LT_LACKS = ("origin roadmap", "HEAD:roadmap")

# The triage-lease fixtures (rule roadmap-one-writer, decision lease). Each lease state is built with hooks/lease.py, the one
# home of a lease record, in a clone whose origin is a local bare repo of this run, so no read leaves this machine. The bare
# sits at <run>/lt-origin-<state>/o/r.git: the guard names the clone's repo from that path, o/r, the repo the role files name.
# The local-tier push cases below read their lease from the `free` clone.
LT_HOOKS = os.path.dirname(GUARD)
LT_LEASE_NAME = "triage"
LT_LEASE_AGENT = "a1b2c3d4e5f607189"  # an agent's id: 17 hex characters, as its hook payload carries it
LT_REMEDY = ("lease take",)


def lt_lease():
    """hooks/lease.py, the one home of a lease record, imported where a state or a case that names it is built."""
    if LT_HOOKS not in sys.path:
        sys.path.insert(0, LT_HOOKS)
    import lease as lease_home
    return lease_home


LT_CLOUD_HOLDER = lt_lease().holder_id(ROLE_ENV)  # the cloud id cse_ROLEOWN01 as a lease holder: session_ROLEOWN01


def lt_take(home, clone, lease, holder, local=None, topic=None):
    """`home.take` with CLAUDE_CODE_HOST_SESSION_ID set to `local` for the take, or cleared when `local` is None, so the
    record's `local:` line is what the case names and never the run's own host id. The variable is put back after."""
    key = home.HOST_ID_ENV
    saved = os.environ.pop(key, None)
    if local:
        os.environ[key] = local
    try:
        return home.take(clone, "origin", lease, holder, topic=topic)
    finally:
        os.environ.pop(key, None)
        if saved is not None:
            os.environ[key] = saved


def _lt_clear_read_only(func, path, _exc):
    """rmtree's error handler: git's object files are read-only on Windows, so the unlink fails. Clear the read-only bit and run the
    failed call again."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def lt_rm_tree(folder):
    """shutil.rmtree that clears read-only files on the way (Python 3.12 renamed the handler's keyword to onexc)."""
    if sys.version_info >= (3, 12):
        shutil.rmtree(folder, onexc=_lt_clear_read_only)
    else:
        shutil.rmtree(folder, onerror=_lt_clear_read_only)


def lt_lease_clone(name, holder=None, given=False, missing=False, lease=LT_LEASE_NAME, repo="r", lifted=False, page=None,
                   artifacts=None, local=None, topic=None, owner="o", branch=None, also=(), act_elsewhere=None):
    """A checkout of this run named `name`, with origin set to its own bare repo at <run>/lt-origin-<name>/o/<repo>.git. The bare
    holds lease `lease` (lease/triage by default) taken by `holder`, then given back when `given` or lifted when `lifted`, or no
    ref when `holder` is None. `local` (a `local_<uuid>`) is the host id the take runs under, so the record names it on its `local:`
    line; None takes under no host id. `topic` is the take's topic, the record's `topic:` line. `missing` leaves the origin path
    absent, so the lease read fails: the bare is built and the lease taken, then its folder is removed. `repo` names the bare, so a
    lease can sit in another repo's checkout, and `owner` names the folder above it, so the origin reads as <owner>/<repo>
    (the claude-settings repo's own name needs the owner of SETTINGS_REPO). `branch` checks out that branch after the take. The state `held-self` also gets an agent worktree, the way an agent of the holder runs.
    `page`, a waiting-page URL, writes the checkout's layout extras (`.claude/layout-extras.json`, untracked), so an ArtifactData
    write to that page is judged as this repo's item write (rule page-writer-only). `artifacts`, a list of registry entries,
    joins those layout extras, so a registered artifact of the page's repo is named there too. `also`, (lease, topic) pairs, are
    further leases that `holder` takes. `act_elsewhere` names a lease that an act on another host takes, which `lease.tips` cannot
    tell free, so a listing of its prefix fails while a read of any other lease name succeeds."""
    clone = os.path.join(ROOT, "lt-lease-" + name)
    bare = os.path.join(ROOT, "lt-origin-" + name, owner, repo + ".git")
    agent = os.path.join(clone, ".claude", "worktrees", "agent-" + LT_LEASE_AGENT)

    def build():
        if not missing or holder:
            os.makedirs(bare, exist_ok=True)
            run_vcs(bare, "init", "-q", "--bare")
        make_repo(clone, {"README.md": "triage lease fixture\n"})
        run_vcs(clone, "remote", "add", "origin", bare)
        if branch:
            run_vcs(clone, "checkout", "-q", "-B", branch)
        if holder:
            home = lt_lease()
            lt_take(home, clone, lease, holder, local=local, topic=topic)
            if given:
                home.give(clone, "origin", lease, holder)
            if lifted:
                home.lift(clone, "origin", lease)
            for extra, extra_topic in also:
                lt_take(home, clone, extra, holder, local=local, topic=extra_topic)
        if act_elsewhere:
            home = lt_lease()
            own_host, home._host = home._host, lambda: "another-host"
            try:
                home.take(clone, "origin", act_elsewhere, "session_1ELSEWHERE01", pid=1)
            finally:
                home._host = own_host
        if missing and holder:
            lt_rm_tree(bare)  # the origin path is gone: the lease read of this checkout fails
        if page:
            extras = {"kinds": {}, "waiting-page": page}
            if artifacts:
                extras["artifacts"] = artifacts
            os.makedirs(os.path.join(clone, ".claude"), exist_ok=True)
            with open(os.path.join(clone, ".claude", "layout-extras.json"), "w", encoding="utf-8") as handle:
                json.dump(extras, handle)
        if name == "held-self":
            run_vcs(clone, "worktree", "add", "-q", "-b", "worktree-agent-" + LT_LEASE_AGENT, agent)
    paths = [clone, agent] if name == "held-self" else [clone]
    lazy_fixture(paths, build)
    return clone


LT_HELD_SELF = lt_lease_clone("held-self", holder=LT_SID)
LT_HELD_OTHER = lt_lease_clone("held-other", holder=LT_OTHER)
LT_FREE = lt_lease_clone("free")
LT_GIVEN = lt_lease_clone("given", holder=LT_SID, given=True)
LT_MISSING = lt_lease_clone("missing", missing=True)
LT_HELD_CLOUD = lt_lease_clone("held-cloud", holder=LT_CLOUD_HOLDER)
LT_AGENT_WT = os.path.join(LT_HELD_SELF, ".claude", "worktrees", "agent-" + LT_LEASE_AGENT)
# The holder that is a lane wearing the hat: on its lane/ branch, or holding a step lease on the default branch.
LT_HAT_LANE = lt_lease_clone("held-lane", holder=LT_SID, branch="lane/a-step")
LT_HAT_STEP = lt_lease_clone("held-step", holder=LT_SID, also=(("step-a-step", None),))
LT_HAT_LANE_CLOUD = lt_lease_clone("held-lane-cloud", holder=LT_CLOUD_HOLDER, branch="lane/a-step")
LT_HAT_STEP_CLOUD = lt_lease_clone("held-step-cloud", holder=LT_CLOUD_HOLDER, also=(("step-a-step", None),))


# CONTROLS, green on the old code. Each is a refusal the old guard already gives, which the build must keep.
add("local-tier: a local push to roadmap with no role file is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_EMPTY, lacks=LT_LACKS, windows=True)
# frozen-path refuses each form below: the role folder is a frozen path, so Claude's own write into it is refused.
add("local-tier: a Write of a role file by Claude is refused", "deny", rule="frozen-path", tool="Write", cwd=PUSHSSH,
    session=LT_SID, config=LT_TRIAGE, file_path=LT_ROLEFILE, content=lt_role(LT_SID, "triage"))
add("local-tier: an Edit of a role file by Claude is refused", "deny", rule="frozen-path", tool="Edit", cwd=PUSHSSH,
    session=LT_SID, config=LT_TRIAGE, file_path=LT_ROLEFILE, old_string="triage", new_string="coordinator")
add("local-tier: a MultiEdit of a role file by Claude is refused", "deny", rule="frozen-path", tool="MultiEdit", cwd=PUSHSSH,
    session=LT_SID, config=LT_TRIAGE, file_path=LT_ROLEFILE,
    edits=[{"old_string": "triage", "new_string": "batch-runner"}])
sh("local-tier: a shell redirect into a role file is refused",
   "echo '" + lt_role(LT_SID, "triage") + "' > " + LT_ROLEFILE, "deny", rule="frozen-path", cwd=PUSHSSH,
   session=LT_SID, config=LT_TRIAGE)
sh("local-tier: a tee into a role file is refused",
   "printf '{}' | tee " + LT_ROLEFILE, "deny", rule="frozen-path", cwd=PUSHSSH, session=LT_SID, config=LT_TRIAGE)
sh("local-tier: a delete of a role file is refused", "rm -f " + LT_ROLEFILE, "deny", rule="frozen-path", cwd=PUSHSSH,
   session=LT_SID, config=LT_TRIAGE)
add("local-tier: a PowerShell write of a role file is refused", "deny", rule="frozen-path", tool="PowerShell", cwd=PUSHSSH,
    session=LT_SID, config=LT_TRIAGE, windows=True,
    command="Set-Content -Path '" + LT_ROLEFILE + "' -Value '{}'")

# CONTROLS, green on the old code: reads of the folder pass. A path inside a string, after a comment, or in text with a
# lone quote is not a write into the folder. The old configuration rule already refuses every write under the config
# directory, so a write beside the folder there is refused on the old code too; no control is kept for it.
add("local-tier: a Read of a role file passes", "allow", tool="Read", cwd=PUSHSSH, session=LT_SID,
    config=LT_TRIAGE, file_path=LT_ROLEFILE, silent=True)
sh("local-tier: a cat of a role file passes", "cat " + LT_ROLEFILE, "allow", cwd=PUSHSSH,
   session=LT_SID, config=LT_TRIAGE, silent=True)
sh("local-tier: an ls of the role folder passes", "ls " + LT_FOLDER, "allow", cwd=PUSHSSH,
   session=LT_SID, config=LT_TRIAGE, silent=True)
sh("local-tier: the folder's path inside an echo string passes",
   'echo "state/session-roles is the folder"', "allow", cwd=PUSHSSH, session=LT_SID, config=LT_TRIAGE, silent=True)
sh("local-tier: the folder's path after a comment passes",
   "echo ok # state/session-roles/x.json is written later", "allow", cwd=PUSHSSH, session=LT_SID,
   config=LT_TRIAGE, silent=True)
sh("local-tier: the folder's path in text with a lone quote passes",
   "echo \"it's state/session-roles\"", "allow", cwd=PUSHSSH, session=LT_SID, config=LT_TRIAGE, silent=True)
LT_HEAD = "1234567890abcdef1234567890abcdef12345678"  # a lowercase full sha, as the merge tool's parser takes it

# The guard denies a detached start by detached-launch, so `Start-Process claude` is pinned as that deny, not as an allow.
add("local-role: a session is denied a detached Start-Process claude by detached-launch", "deny",
    rule="detached-launch", tool="PowerShell", command="Start-Process claude", cwd=PUSHSSH, session=LT_SID, windows=True)

# =========================================================================== the push folder (rule roadmap-one-writer)
#
# A `git -C <folder> push` takes its folder from the command text. When the command assigns that folder first
# (`W=<folder>; git -C $W push ...`), the folder is the assigned path. `_absolute` expands only the guard's own
# environment, so an assigned `$W` stays literal and joins onto the cwd, which is no checkout. Then the push's repo
# and record branch are unknown, and a local triage session is refused although its role is proved. A folder that
# nothing assigns (`$X`) is unreadable: its refusal names that folder, never the triage proof.
# These cases sit here, not in s13406-merge.py, because the local triage cases need the LT_* fixtures this section
# builds. The cloud cases sit beside them, so the push-folder capability keeps one home.
# Each case unsets W and X in the guard's environment (a None value unsets a variable), so the runner's shell never
# decides. The CONTROLS are green on the old code: the literal folder, a cloud triage proof, and a push to a branch
# that no record names.
FOLDER_NAME = "$X"                              # the fragment an unreadable folder's refusal must name
FOLDER_LACKS = ("does not prove it is triage",)  # the triage proof's words, which that refusal never carries
LT_FOLDER_ENV = {"CLAUDE_CODE_SESSION_ID": LT_SID, "W": None, "X": None}
CLOUD_FOLDER_ENV = dict(ROLE_ENV, W=None, X=None)
ASSIGN_LEASE = "W=" + slash(LT_HAT_STEP) + "; " + VCS + " -C $W push origin HEAD:roadmap"
ASSIGN_PUSHFEAT = "W=" + slash(PUSHFEAT) + "; " + VCS + " -C $W push origin HEAD:roadmap"

# RED. Cause: `$W` stays literal, so the folder is no checkout, its repo is unknown, and the local role is not proved.
add("local-tier folder: a triage session's push through an assigned folder is allowed", "allow",
    tool="Bash", command=ASSIGN_LEASE, cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_EMPTY, silent=True)
# CONTROL, green on the old code: the same push through the literal folder.
add("local-tier folder: a triage session's push through the literal folder is allowed", "allow",
    tool="Bash", command=VCS + " -C " + slash(LT_HAT_STEP) + " push origin HEAD:roadmap", cwd=NOGIT, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_EMPTY, silent=True)
# RED. Cause: `$X` is never assigned, so the folder is unreadable. The old reason names the triage proof, which this session holds.
add("local-tier folder: a triage session's push through an unassigned folder is refused, naming the folder", "deny",
    rule=RECORD_RULE, tool="Bash", command=VCS + " -C $X push origin HEAD:roadmap", cwd=NOGIT, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_EMPTY, carries=(FOLDER_NAME,), lacks=FOLDER_LACKS)
# RED. Scanner cases (building-scanner-respects-strings): the assignment is read past a comment opener in a string, a
# multi-line quoted string and a lone quote. The old guard reads no assignment at all, so each one is refused.
for _text, _label in (
    ('echo "# note" && ', "a comment opener in a string"),
    ('echo "first\nline" && ', "a multi-line quoted string"),
    ('echo "it\'s" && ', "a lone quote in text"),
):
    add("local-tier folder: an assignment after " + _label + " is read as the assigned folder", "allow",
        tool="Bash", command=_text + ASSIGN_LEASE, cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_EMPTY,
        silent=True)
# RED. A `W=` named only in quotes or in a comment is text, not an assignment: `$W` is unassigned and the folder is named.
add("local-tier folder: a W= named only in quotes is no assignment, so the folder is refused, naming $W", "deny",
    rule=RECORD_RULE, tool="Bash", command='echo "W=' + slash(LT_HAT_STEP) + '"; ' + VCS + " -C $W push origin HEAD:roadmap",
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_EMPTY, carries=("$W",), lacks=FOLDER_LACKS)
add("local-tier folder: a W= named only in a comment is no assignment, so the folder is refused, naming $W", "deny",
    rule=RECORD_RULE, tool="Bash", command="echo done # W=" + slash(LT_HAT_STEP) + "\n" + VCS + " -C $W push origin HEAD:roadmap",
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_EMPTY, carries=("$W",), lacks=FOLDER_LACKS)

PUSH_TWICE = VCS + ' -C "$W" push origin roadmap'
# RED. Cause: both pushes read the same text, so the old guard stops at the first and never reads the second `W=`. It judges the
# second push at LT_HAT_STEP, a triage repo. The shell runs the second push at PUSHFEAT, which is not this session's repo.
add("local-tier folder: a push after W is reassigned is judged at the new folder, so the second push is refused", "deny",
    rule=RECORD_RULE, tool="Bash", command="W=" + slash(LT_HAT_STEP) + "; " + PUSH_TWICE + "; W=" + slash(PUSHFEAT) + "; " + PUSH_TWICE,
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_EMPTY)
# CONTROL, green on the old code: the new folder alone is refused, so the refusal above belongs to the second push.
add("local-tier folder: a triage session's push through the reassigned folder alone is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command="W=" + slash(PUSHFEAT) + "; " + PUSH_TWICE, cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV,
    config=LT_EMPTY)
# A `$(pwd)` or backtick folder names the shell's own folder, LT_HAT_STEP, a triage repo, so the push is allowed. The guard
# must run the substitution to find that folder. Read as text, the folder is no checkout, and the triage proof refuses.
add("local-tier folder: a triage session's push through a $(pwd) folder is allowed", "allow",
    tool="Bash", command=VCS + ' -C "$(pwd)" push origin HEAD:roadmap', cwd=LT_HAT_STEP, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_EMPTY, silent=True)
add("local-tier folder: a triage session's push through a backtick pwd folder is allowed", "allow",
    tool="Bash", command=VCS + " -C `pwd` push origin HEAD:roadmap", cwd=LT_HAT_STEP, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_EMPTY, silent=True)
# RED. Cause: `cd "$W"` runs before `W=` and reads W unset, so the shell stays in the session's folder, PUSHFEAT, which is not
# this triage session's repo. The old guard reads the later assignment into the cd and judges the push at LT_HAT_STEP.
add("local-tier folder: a cd to W before W is assigned does not reach the push, which is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command='cd "$W"; W=' + slash(LT_HAT_STEP) + "; " + LT_PUSH, cwd=PUSHFEAT, session=LT_SID, env=LT_FOLDER_ENV,
    config=LT_EMPTY)
# CONTROL, green on the old code: an assignment before the cd reaches it, so the push runs at LT_HAT_STEP and is allowed.
add("local-tier folder: a cd to W after W is assigned reaches the push, which is allowed", "allow", tool="Bash",
    command="W=" + slash(LT_HAT_STEP) + '; cd "$W"; ' + LT_PUSH, cwd=PUSHFEAT, session=LT_SID, env=LT_FOLDER_ENV,
    config=LT_EMPTY, silent=True)
# RED. Cause: a pipeline runs each element in its own shell, so the assignment before `|` never reaches the push after it.
# The old guard reads that assignment as set and judges the push at LT_HAT_STEP.
add("local-tier folder: an assignment before a pipe does not reach the push after it, so the folder is refused, naming $W",
    "deny", rule=RECORD_RULE, tool="Bash", command="W=" + slash(LT_HAT_STEP) + " | " + VCS + ' -C "$W" push origin HEAD:roadmap',
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_EMPTY, carries=("$W",), lacks=FOLDER_LACKS)
# CONTROL, green on the old code: a `|` inside quotes starts no pipe, so the W= after it is text and $W stays unassigned.
add("local-tier folder: a pipe character inside quotes starts no pipe, so the W= after it is text and the folder is refused",
    "deny", rule=RECORD_RULE, tool="Bash", command='echo "x | W=' + slash(LT_HAT_STEP) + '"; ' + VCS + ' -C "$W" push origin HEAD:roadmap',
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_EMPTY, carries=("$W",), lacks=FOLDER_LACKS)
# RED. Cause: the old guard does not read `W+=` as an assignment, so it keeps the value W had and judges the push at LT_HAT_STEP.
# The shell appends, so the folder is LT_HAT_STEP/b, which is no checkout, and the push is refused.
add("local-tier folder: an append to W (W+=) changes the folder, so the push through it is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command="W=" + slash(LT_HAT_STEP) + "; W+=/b; " + VCS + ' -C "$W" push origin HEAD:roadmap',
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_EMPTY)
# RED. Cause: the lease is read at the folder the push acts in. An unassigned `$W` is no checkout, so the head reads no lease there
# and refuses, naming $W. The mutant `if True` falls back to the session's own checkout, LT_HAT_STEP, which this local session's
# lease/triage covers, and allows the push. The same push at NOGIT, with no lease at cwd, is refused by the cases above.
add("local-tier folder: a local session holding lease/triage on cwd is refused a push through an unassigned $W, naming $W", "deny",
    rule=RECORD_RULE, tool="Bash", command=VCS + ' -C "$W" push origin roadmap', cwd=LT_HAT_STEP, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_EMPTY, carries=("$W",), lacks=FOLDER_LACKS)

# The folder cases below prove the push by the cloud lease the session holds (ruling 992a: a tag is no proof), so they name the
# held checkout LT_HAT_STEP_CLOUD. The folder logic is the subject, not the proof. CONTROL, green on the old code and after: an assigned
# folder that the lease holder names is read, and the lease at that checkout proves the push.
sh("roadmap-one-writer folder: a cloud lease holder's push through an assigned folder is allowed",
   "W=" + slash(LT_HAT_STEP_CLOUD) + "; " + VCS + " -C $W push origin HEAD:roadmap", "allow", silent=True,
   transcript=role_path("no-record"), env=CLOUD_FOLDER_ENV, session=LT_CLOUD_HOLDER, cwd=PUSHFEAT)
# RED. Cause: the folder refusal runs before the cloud proof, so an unreadable folder refuses a push that the lease covers.
sh("roadmap-one-writer folder: a cloud lease holder's push through an unassigned folder is allowed",
   VCS + " -C $X push origin HEAD:roadmap", "allow", silent=True,
   transcript=role_path("no-record"), env=CLOUD_FOLDER_ENV, session=LT_CLOUD_HOLDER, cwd=LT_HAT_STEP_CLOUD)
# RED. Same cause, with the folder named by a command substitution. `$(pwd)` is the session's own folder, so the push is its own.
sh("roadmap-one-writer folder: a cloud lease holder's push through a command-substitution folder is allowed",
   VCS + ' -C "$(pwd)" push origin HEAD:roadmap', "allow", silent=True,
   transcript=role_path("no-record"), env=CLOUD_FOLDER_ENV, session=LT_CLOUD_HOLDER, cwd=LT_HAT_STEP_CLOUD)
# RED. The same push from a coordinator, which holds no triage proof. The record rule
# refuses every non-triage session, so the coordinator reaches it.
sh("roadmap-one-writer folder: a cloud coordinator's push through an unassigned folder is refused, naming the folder",
   VCS + " -C $X push origin HEAD:roadmap", "deny", rule=RECORD_RULE, carries=(FOLDER_NAME,), lacks=FOLDER_LACKS,
   transcript=role_path("coordinator"), env=CLOUD_FOLDER_ENV, cwd=PUSHFEAT)
# RED. Cause: `W` names the fork checkout, whose record branch is roadmap-fork. The old guard reads `$W` as no checkout,
# judges the default name `roadmap`, and allows the push.
record_refuse("a cloud coordinator's push through an assigned folder is judged by that folder's record branch",
              "W=" + slash(RECFORK) + "; " + VCS + " -C $W push origin roadmap-fork", role_path("coordinator"),
              env=CLOUD_FOLDER_ENV)
# RED. Cause: the old guard judges this push at the session's cwd, PUSHFEAT, where roadmap-fork is no record, so it allows the
# push. The folder is RECFORK, whose record branch is roadmap-fork, so the coordinator's push is refused.
record_refuse("a cloud coordinator's push through a command-substitution folder is judged by that folder's record branch",
              VCS + ' -C "$(echo ' + slash(RECFORK) + ')" push origin roadmap-fork', role_path("coordinator"),
              env=CLOUD_FOLDER_ENV)
# CONTROL, green on the old code: a push to a branch that no record names stays allowed through an assigned folder.
sh("roadmap-one-writer folder: a cloud coordinator's push to lane/foo through an assigned folder is allowed",
   "W=" + slash(PUSHFEAT) + "; " + VCS + " -C $W push origin lane/foo", "allow", silent=True,
   transcript=role_path("coordinator"), env=CLOUD_FOLDER_ENV, cwd=PUSHFEAT)

# =========================================================================== the triage lease (rule roadmap-one-writer)
#
# Decision session-tiers: the triage hat is held per repo by one holder, and the holder's own agents work under it.
# Decision lease: the holder is the lease `lease/triage` on the checkout's remote. A push to the record branch is allowed
# when that lease holds the hook payload's session id (guard_merge._own_role_proved, through lease.holds). No role file and
# no triage tag is needed for that proof. Each lease state below is built with hooks/lease.py, the one home of a lease record,
# in a clone whose origin is a local bare repo of this run (see the fixtures above the local-tier cases).
# The refusal cases below name `lease take` in their text: the remedy must carry it.

# RED. Cause: the old guard reads no lease, so the holder's push with no role file is refused under roadmap-one-writer.
# Ruling own-record-writes-and-long-jobs-leave-triage (owner, 02:13 CST Dec 31, 2026): the holder's main session does not push by hand.
# The refusal names the roadmap-write script and the agent route, so the lone triage session keeps a way for every write.
add("triage-lease: the holder's own hand push to roadmap with no agent_id is refused, and names roadmap-write and an agent", "deny",
    rule=RECORD_RULE, tool="Bash", command=LT_PUSH, cwd=LT_HELD_SELF, session=LT_SID, env={"CLAUDE_CODE_SESSION_ID": LT_SID},
    config=LT_EMPTY, carries=("roadmap-write", "start an agent"), lacks=LT_LACKS)
# The roadmap-write script is one command: its push runs inside the script, so the guard sees no push.
add("triage-lease: the holder runs the roadmap-write script, and is allowed", "allow", tool="Bash",
    command="~/.claude/bin/roadmap-write close a-step --proof 'PR 1'", cwd=LT_HELD_SELF, session=LT_SID, config=LT_EMPTY, silent=True)
add("triage-lease: the holder pushes an export's commits by the roadmap-write script, and is allowed", "allow", tool="Bash",
    command="~/.claude/bin/roadmap-write push-export", cwd=LT_HELD_SELF, session=LT_SID, config=LT_EMPTY, silent=True)
# A lane that wears the triage hat keeps its hand push, by its lane branch or by a step lease it holds.
add("triage-lease: a lane on its lane/ branch that wears the triage hat pushes to roadmap, and is allowed", "allow",
    tool="Bash", command=LT_PUSH, cwd=LT_HAT_LANE, session=LT_SID, config=LT_EMPTY, silent=True)
add("triage-lease: a lane that holds a step lease and wears the triage hat pushes to roadmap from any branch, and is allowed",
    "allow", tool="Bash", command=LT_PUSH, cwd=LT_HAT_STEP, session=LT_SID, config=LT_EMPTY, silent=True)
# RED on the text. Cause: the verdict (deny, roadmap-one-writer) already holds on origin/main, but its remedy names no `lease take`
# and no `lease show triage`, the two steps that send the session to the hat and to its holder.
add("triage-lease: a push when another session holds lease/triage is refused, and the refusal names lease take and lease show", "deny",
    rule=RECORD_RULE, tool="Bash", command=LT_PUSH, cwd=LT_HELD_OTHER, session=LT_SID, config=LT_EMPTY,
    carries=LT_REMEDY + ("lease show triage",), lacks=LT_LACKS)
# A session with no role tag is told the full step to take the hat, `lease take triage`. This is the control for the lane
# refusal in s40806, which names no hat to take.
add("triage-lease: a push when lease/triage is free is refused, and the refusal names lease take", "deny",
    rule=RECORD_RULE, tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_EMPTY,
    carries=LT_REMEDY + ("lease take triage",), lacks=LT_LACKS)
# RED on the text. Cause: the lease was given back, so it reads as free. origin/main refuses it, and its remedy names no `lease take`.
add("triage-lease: a push after the holder gives lease/triage back is refused, and the refusal names lease take", "deny",
    rule=RECORD_RULE, tool="Bash", command=LT_PUSH, cwd=LT_GIVEN, session=LT_SID, config=LT_EMPTY,
    carries=LT_REMEDY, lacks=LT_LACKS)
# RED on the text. Cause: the lease cannot be read (its origin is a path that is not there), so the verdict is a refusal, and the
# remedy names no `lease take`. A failed read is never a pass.
add("triage-lease: a push when the lease cannot be read is refused, and the refusal names lease take", "deny",
    rule=RECORD_RULE, tool="Bash", command=LT_PUSH, cwd=LT_MISSING, session=LT_SID, config=LT_EMPTY,
    carries=LT_REMEDY, lacks=LT_LACKS)
# The lease is held under the env id, LT_OTHER, and the hook payload's id is LT_SID. The proof reads the payload's id, so a
# lease held under the env id alone does not prove the push, and the push is refused.
add("triage-lease: a lease held under the env id alone does not prove a push whose hook id differs, and it is refused", "deny",
    rule=RECORD_RULE, tool="Bash", command=LT_PUSH, cwd=LT_HELD_OTHER, session=LT_SID, env={"CLAUDE_CODE_SESSION_ID": LT_OTHER},
    config=LT_EMPTY)
# An agent of the holder proves the push through the holder's lease. Its payload carries the holder's session id and an
# agent_id (decision session-tiers; guard_checkout.py).
add("triage-lease: an agent of the holder pushes to roadmap from its own worktree, and is allowed", "allow",
    tool="Bash", command=LT_PUSH, cwd=LT_AGENT_WT, session=LT_SID, agent_id=LT_LEASE_AGENT, config=LT_EMPTY, silent=True)
# The same agent under another session's id is not the holder's agent, so it is refused.
add("triage-lease: an agent whose session is not the holder is refused a push to roadmap", "deny",
    rule=RECORD_RULE, tool="Bash", command=LT_PUSH, cwd=LT_AGENT_WT, session=LT_OTHER, agent_id=LT_LEASE_AGENT, config=LT_EMPTY)
# RED. Cause: the old guard reads no lease for a cloud session with no triage tag, so its push is refused. The cloud holder's id
# is the one lease.holder_id gives for its cloud id (LT_CLOUD_HOLDER); the hook payload's id is taken to equal it (unmeasured on cloud).
sh("triage-lease: a cloud session that holds lease/triage with no triage tag pushes to roadmap, and is allowed", LT_PUSH, "allow",
   silent=True, agent_id=LT_LEASE_AGENT, transcript=LANE_TRANSCRIPT, env=ROLE_ENV, session=LT_CLOUD_HOLDER, cwd=LT_HELD_CLOUD)
# RED, ruling 992a (00:53 CST Dec 6, the coordinator's word on the tag-after question): a set_session_tags call after the triage record
# no longer voids a lease proof. Cause: _own_role_proved returns False at the tag-after check before it reads the lease, so the push is refused.
sh("triage-lease: a cloud session that holds lease/triage, whose tags were set after its triage record, is allowed a push to roadmap",
   LT_PUSH, "allow", silent=True, agent_id=LT_LEASE_AGENT, transcript=role_path("triage-then-tags"), env=ROLE_ENV,
   session=LT_CLOUD_HOLDER, cwd=LT_HELD_CLOUD)

# RED, ruling 992a (22:16 CST, Dec 5, 2026): a cloud triage tag is no proof of the push. Cause: _own_role_proved's triage tag arm
# allows it. Only a lease the session holds proves the push.
sh("triage-lease: a cloud session tagged cs-build:triage, with no lease, is refused a push to roadmap (ruling 992a)", LT_PUSH, "deny",
   rule=RECORD_RULE, lacks=LT_LACKS, transcript=role_path("triage"), env=ROLE_ENV, session=LT_CLOUD_HOLDER, cwd=LT_FREE)
# RED, ruling 992a: a cloud session's lease is judged by its remote id (cse_<x> as session_<x>), not by the hook payload's id. Cause:
# _own_role_proved compares the lease holder with the payload id, which differs here, so the push is refused.
sh("triage-lease: a cloud session whose remote id holds lease/triage is allowed a push when the hook id differs (ruling 992a)", LT_PUSH,
   "allow", silent=True, agent_id=LT_LEASE_AGENT, transcript=role_path("no-record"), env=ROLE_ENV, session=LT_SID, cwd=LT_HELD_CLOUD)

# =========================================================================== the role lease proves the cloud merge role (decision lease)
#
# Decision lease and decision session-tiers: in a cloud session, a standing hat's lease (coordinator, triage, consultant)
# proves a cloud `merge <pr> --confirm`. lease/batch-runner is a removed hat and proves nothing. The lease
# is read only in a cloud session (guard_core.is_cloud), at the checkout the call acts in: the hook's cwd for `--role`, the
# target of -C or --repo-dir for `--confirm`. A lease another session holds, a free, given-back or lifted lease, and an
# unreadable remote each prove nothing. Each RED case below is refused on origin/main, where no cs-build tag and no cs-repo
# tag proves the call.
HAT_CLOUD_ENV = dict(ROLE_ENV, CLAUDE_CODE_REMOTE="true")  # s29942's CLOUD_ENV, built here because s29942 loads after this section
HAT_BATCH = "batch-runner"  # a removed hat (ruling own-eliminate-batch-runner): its lease proves nothing
HAT_STANDING = "coordinator"  # a standing hat's lease: STANDING_HOLDERS names it
HAT_RUNNER_CMD = MERGE_SHIM + " --role batch-runner"
HAT_STANDING_CMD = MERGE_SHIM + " --role standing"
HAT_CONFIRM = MERGE_SHIM + " 12 --confirm --head " + LT_HEAD
HAT_CONFIRM_RULE = "merge-confirm-repo"
HAT_NO_RECORD = role_path("no-record")  # no get_session result: a lease-only cloud session
HAT_RUNNER_TAG = role_path("runner")  # a batch runner whose own record carries cs-build:batch-runner and cs-repo:o/r
HAT_LANE = role_path("lane")  # a lane whose own record carries cs-build:lane and cs-repo:o/r
HAT_TAGS_AFTER = role_path("untagged-then-tags")  # a record that names cs-repo:o/r, then a set_session_tags call on the own session
HAT_TAGS_ONLY = role_path("tags-no-record")  # a set_session_tags call on the own session, and no get_session record before it
HAT_RUNNER_A = role_path("repo-runner-o-a")  # a batch runner whose record names cs-repo:o/a only
# The merge tool's record of a cloud role: `session` is the raw CLAUDE_CODE_REMOTE_SESSION_ID value (merge/merge_role.py write_merge_role).
HAT_ROLE_FILE = lt_config("recorded", {"merge-role.json": json.dumps({"session": ROLE_ENV["CLAUDE_CODE_REMOTE_SESSION_ID"],
                                                                      "role": "standing"})}, sub="state")
HB_HELD = lt_lease_clone("bat-held-cloud", holder=LT_CLOUD_HOLDER, lease=HAT_BATCH)  # held by this cloud session
HB_OTHER = lt_lease_clone("bat-held-other", holder=ROLE_OTHER, lease=HAT_BATCH)  # held by another session
HB_FREE = lt_lease_clone("bat-free", lease=HAT_BATCH)
HB_GIVEN = lt_lease_clone("bat-given", holder=LT_CLOUD_HOLDER, given=True, lease=HAT_BATCH)
HB_LIFTED = lt_lease_clone("bat-lifted", holder=LT_CLOUD_HOLDER, lifted=True, lease=HAT_BATCH)
HB_MISSING = lt_lease_clone("bat-missing", missing=True, lease=HAT_BATCH)

# Slice 4 (decision session-tiers): a session judges itself a lane by its branch or its own step lease, with no tag. Each checkout's
# origin reads as claude-settings (the owner of SETTINGS_REPO) or as o/a, a repo that holds no lane. The cloud holder is the session
# the cases run as. None holds a role file, so a lane's checkout proves itself only by its branch name or its lease.
SL_OWNER, SL_REPO = ARCH_REPO_SETTINGS.split("/")
SL_STEP = "step-" + ARCHIVE_SLUG   # the lease a lane takes for its step
SL_LANE_BRANCH = "lane/" + ARCHIVE_SLUG
SL_STEP_CS = lt_lease_clone("sl-step-cs", holder=LT_CLOUD_HOLDER, lease=SL_STEP, repo=SL_REPO, owner=SL_OWNER)   # own step lease, claude-settings
SL_STEP_A = lt_lease_clone("sl-step-a", holder=LT_CLOUD_HOLDER, lease=SL_STEP, repo="a")                         # the same lease, repo o/a
SL_STEP_OTHER = lt_lease_clone("sl-step-other", holder=ROLE_OTHER, lease=SL_STEP, repo=SL_REPO, owner=SL_OWNER)  # another session's step lease
SL_STEP_BROKEN = lt_lease_clone("sl-step-broken", holder=LT_CLOUD_HOLDER, lease=SL_STEP, repo=SL_REPO, owner=SL_OWNER,
                                missing=True)                                                                   # own lease, origin gone
SL_BATCH_CS = lt_lease_clone("sl-batch-cs", holder=LT_CLOUD_HOLDER, lease=HAT_BATCH, repo=SL_REPO, owner=SL_OWNER)  # a batch runner, no step lease
SL_BATCH_LANE_CS = lt_lease_clone("sl-batch-lane-cs", holder=LT_CLOUD_HOLDER, lease=HAT_BATCH, repo=SL_REPO, owner=SL_OWNER,
                                  branch=SL_LANE_BRANCH)                                                        # a batch runner on lane/<step>
SL_MAIN_CS = lt_lease_clone("sl-main-cs", repo=SL_REPO, owner=SL_OWNER)                                          # on main, no lease
SL_LANE_CS = lt_lease_clone("sl-lane-cs", repo=SL_REPO, owner=SL_OWNER, branch=SL_LANE_BRANCH)                   # on lane/<step>, no lease
SL_LANE_A = lt_lease_clone("sl-lane-a", repo="a", branch=SL_LANE_BRANCH)                                         # lane/<step> in repo o/a
SL_SLUG_CS = lt_lease_clone("sl-slug-cs", repo=SL_REPO, owner=SL_OWNER, branch=ARCHIVE_SLUG)                     # the bare slug, no lane/ prefix
HS_HELD = lt_lease_clone("stand-held-cloud", holder=LT_CLOUD_HOLDER, lease=HAT_STANDING)
STAND_LEASE_OTHER = lt_lease_clone("stand-held-other", holder=ROLE_OTHER, lease=HAT_STANDING)
HS_GIVEN = lt_lease_clone("stand-given", holder=LT_CLOUD_HOLDER, given=True, lease=HAT_STANDING)
HS_LIFTED = lt_lease_clone("stand-lifted", holder=LT_CLOUD_HOLDER, lifted=True, lease=HAT_STANDING)
HS_FREE = lt_lease_clone("stand-free", lease=HAT_STANDING)
HS_MISSING = lt_lease_clone("stand-missing", missing=True, lease=HAT_STANDING)
HS_OTHER_REPO = lt_lease_clone("stand-held-in-x", holder=LT_CLOUD_HOLDER, lease=HAT_STANDING, repo="x")  # the lease sits in repo o/x
SL_STAND_CS = lt_lease_clone("sl-stand-cs", holder=LT_CLOUD_HOLDER, lease=HAT_STANDING, repo=SL_REPO, owner=SL_OWNER)  # a standing session, no step lease
SL_STAND_LANE_CS = lt_lease_clone("sl-stand-lane-cs", holder=LT_CLOUD_HOLDER, lease=HAT_STANDING, repo=SL_REPO, owner=SL_OWNER,
                                  branch=SL_LANE_BRANCH)                                                        # that session's hat, on lane/<step>
SL_STAND_STEP_CS = lt_lease_clone("sl-stand-step-cs", holder=LT_CLOUD_HOLDER, lease=HAT_STANDING, repo=SL_REPO, owner=SL_OWNER,
                                  branch=SL_LANE_BRANCH, also=((SL_STEP, None),))                               # the same, holding the step lease too


def hat_case(name, expected, command, cwd, rule=None, transcript=HAT_NO_RECORD, env=HAT_CLOUD_ENV, session=LT_CLOUD_HOLDER, **kw):
    """One merge call judged in `cwd`. A deny names `rule`, and its reason never names `lease take` or `--role`: that is the
    forbidden act's remedy (rule git-remedy-never-names-target)."""
    refused = expected == "deny"
    sh("hat-lease: " + name, command, expected, rule=rule if refused else None, cwd=cwd, session=session, transcript=transcript,
       env=env, lacks=("lease take", "--role") if refused else (), silent=not refused, **kw)


# RED. Ruling 992a (22:16 CST, Dec 5, 2026): the role flag is refused for batch-runner and standing in every cloud session. The lease
# proves the confirm (merge.py reads it), not the flag. Cause: the old batch and standing arms prove the role flag from the lease.
hat_case("a cloud holder of lease/batch-runner runs merge --role batch-runner with no tag, and is refused (ruling 992a)", "deny",
         HAT_RUNNER_CMD, HB_HELD, rule=ROLE_RULE)
# RED. Ruling 992a: the standing flag is refused too, so a coordinator's lease proves nothing for it.
hat_case("a cloud holder of lease/coordinator runs merge --role standing with no tag, and is refused (ruling 992a)", "deny",
         HAT_STANDING_CMD, HS_HELD, rule=ROLE_RULE)
hat_case("a cloud holder of lease/batch-runner runs merge --role standing with no tag, and is refused (ruling 992a)", "deny",
         HAT_STANDING_CMD, HB_HELD, rule=ROLE_RULE)
# A lease of the removed batch-runner hat proves no confirm (ruling own-eliminate-batch-runner), though this session holds it.
hat_case("a cloud holder of lease/batch-runner confirms in its own checkout with no cs-repo tag, and is refused", "deny",
         HAT_CONFIRM, HB_HELD, rule=HAT_CONFIRM_RULE)
hat_case("a cloud holder of lease/coordinator confirms with -C into its held checkout with no cs-repo tag, and is allowed", "allow",
         MERGE_SHIM + " -C '" + HS_HELD + "' 12 --confirm --head " + LT_HEAD, HS_FREE)
# RED. Ruling 992a and the Sim Manager's pick (00:53 CST Dec 6): the confirm lease arm reads the standing role's lease names, so a
# coordinator's lease proves the confirm with no cs-repo tag.
hat_case("a cloud holder of lease/coordinator confirms in its own checkout with no cs-repo tag, and is allowed (ruling 992a)", "allow",
         HAT_CONFIRM, HS_HELD)
# CONTROL, green on the old code and after: a standing lease given back no longer proves the confirm.
hat_case("a cloud session that gave lease/coordinator back is refused merge 12 --confirm (ruling 992a)", "deny",
         HAT_CONFIRM, HS_GIVEN, rule=HAT_CONFIRM_RULE)
# A lane-tagged holder: ruling 104b accepted the role flag until part 3. Part 3 (ruling 992a) removes the flag proof for every holder.
hat_case("a lane-tagged cloud session that holds lease/batch-runner runs merge --role batch-runner, and is refused (ruling 104b, 992a)",
         "deny", HAT_RUNNER_CMD, HB_HELD, rule=ROLE_RULE, transcript=HAT_LANE)

# REFUSED on both. A lease proves nothing when another session holds it, or it is free, given back, lifted or unreadable.
hat_case("merge --role batch-runner is refused when another session holds lease/batch-runner", "deny",
         HAT_RUNNER_CMD, HB_OTHER, rule=ROLE_RULE)
hat_case("merge --role batch-runner is refused when lease/batch-runner is free", "deny", HAT_RUNNER_CMD, HB_FREE, rule=ROLE_RULE)
hat_case("merge --role batch-runner is refused after the holder gives lease/batch-runner back", "deny",
         HAT_RUNNER_CMD, HB_GIVEN, rule=ROLE_RULE)
hat_case("merge --role batch-runner is refused after lease/batch-runner is lifted", "deny", HAT_RUNNER_CMD, HB_LIFTED, rule=ROLE_RULE)
hat_case("merge --role batch-runner is refused when lease/batch-runner cannot be read", "deny",
         HAT_RUNNER_CMD, HB_MISSING, rule=ROLE_RULE)
# A non-matching hat proves nothing for the batch merge: this session holds lease/triage in o/r, not lease/batch-runner.
hat_case("merge --role batch-runner is refused to a session that holds only lease/triage", "deny",
         HAT_RUNNER_CMD, LT_HELD_CLOUD, rule=ROLE_RULE)
hat_case("merge --role standing is refused when another session holds lease/coordinator", "deny",
         HAT_STANDING_CMD, STAND_LEASE_OTHER, rule=ROLE_RULE)
# A standing holder's lease given back or lifted proves nothing: the record is released, so no holder is named in it.
hat_case("merge --role standing is refused after the coordinator lease is given back", "deny",
         HAT_STANDING_CMD, HS_GIVEN, rule=ROLE_RULE)
hat_case("merge --role standing is refused after the coordinator lease is lifted", "deny",
         HAT_STANDING_CMD, HS_LIFTED, rule=ROLE_RULE)
# The standing read fails closed: a remote that cannot be read proves no lease, as for the batch role.
hat_case("merge --role standing is refused when the remote cannot be read", "deny", HAT_STANDING_CMD, HB_MISSING, rule=ROLE_RULE)
# The role flag is refused for batch-runner whatever the lease and the tags (ruling 992a: the flag is no proof; the lease proves the
# confirm). A tag after the record does not change that refusal, so these two stay deny: the flag, not the tag, is the cause.
hat_case("merge --role batch-runner is refused after a set_session_tags call, with the lease held (the flag, ruling 992a)", "deny",
         HAT_RUNNER_CMD, HB_HELD, rule=ROLE_RULE, transcript=HAT_TAGS_AFTER)
hat_case("merge --role batch-runner is refused to a session tagged with no record, with the lease held (the flag, ruling 992a)", "deny",
         HAT_RUNNER_CMD, HB_HELD, rule=ROLE_RULE, transcript=HAT_TAGS_ONLY)
# RED, ruling 992a (00:53 CST Dec 6): a tag with no get_session record before it no longer vetoes the lease. Cause: _unproved_confirm
# skips the lease arm when a tag is set after the record, so this confirm is refused.
hat_case("merge 12 --confirm is allowed to a session tagged with no record, with the lease held (ruling 992a)", "allow",
         HAT_CONFIRM, HS_HELD, transcript=HAT_TAGS_ONLY)
# A local session is judged by its own role file. The remote id alone does not make it a cloud session, so no lease is read.
hat_case("a local session with the remote id set is refused merge --role batch-runner, with the lease held", "deny",
         HAT_RUNNER_CMD, HB_HELD, rule=ROLE_RULE, env=ROLE_ENV)
hat_case("merge 12 --confirm is refused when another session holds lease/coordinator", "deny",
         HAT_CONFIRM, STAND_LEASE_OTHER, rule=HAT_CONFIRM_RULE)
hat_case("merge 12 --confirm is refused when lease/coordinator is free", "deny", HAT_CONFIRM, HS_FREE, rule=HAT_CONFIRM_RULE)
# Windows runs the merge tool as merge.cmd: it is judged as merge is.
hat_case("merge.cmd 12 --confirm is refused when lease/coordinator is free", "deny",
         "merge.cmd 12 --confirm --head " + LT_HEAD, HS_FREE, rule=HAT_CONFIRM_RULE)
hat_case("merge 12 --confirm is refused when lease/coordinator cannot be read", "deny",
         HAT_CONFIRM, HS_MISSING, rule=HAT_CONFIRM_RULE)
# Revoke: the merge tool's role file names standing, so the guard reads the lease again at confirm.
# A give-back or a lift refuses that confirm, though the file says standing.
hat_case("a cloud session that recorded standing, then gave lease/coordinator back, is refused merge 12 --confirm", "deny",
         HAT_CONFIRM, HS_GIVEN, rule=HAT_CONFIRM_RULE, config=HAT_ROLE_FILE)
hat_case("a cloud session that recorded standing, then had lease/coordinator lifted, is refused merge 12 --confirm", "deny",
         HAT_CONFIRM, HS_LIFTED, rule=HAT_CONFIRM_RULE, config=HAT_ROLE_FILE)
# The lease sits in repo o/x, the call acts in free o/r through -C. Judged at the hook's cwd, the held lease would prove it.
hat_case("merge 12 --confirm -C a free checkout is refused when the lease sits in another repo's checkout", "deny",
         MERGE_SHIM + " -C '" + HS_FREE + "' 12 --confirm --head " + LT_HEAD, HS_OTHER_REPO, rule=HAT_CONFIRM_RULE)
# RED, ruling 992a (00:53 CST Dec 6): a set_session_tags call after the record no longer voids the lease. Cause: _unproved_confirm
# skips the lease arm when a tag is set after the record, so this confirm is refused.
hat_case("merge 12 --confirm is allowed after a set_session_tags call, with the lease held (ruling 992a)", "allow",
         HAT_CONFIRM, HS_HELD, transcript=HAT_TAGS_AFTER)
# Pick (a) of the 3b-1 plan: the confirm lease arm reads the standing role's lease names, so a standing lease held in the checkout
# proves the confirm there, whatever tag names another checkout. The session holds lease/triage in o/r and its tag names o/a: allowed.
hat_case("a batch runner whose tag names o/a confirms in o/r, where it holds lease/triage, and is allowed (pick a)", "allow",
         HAT_CONFIRM, LT_HELD_CLOUD, transcript=HAT_RUNNER_A)

# RED, ruling 992a: a cs-build tag is no proof of the batch flag any more. Cause: the batch arm of role_proof_hit reads the tag.
hat_case("a cloud batch runner whose tag names batch-runner is refused the role flag with no lease (ruling 992a)", "deny",
         HAT_RUNNER_CMD, HB_FREE, rule=ROLE_RULE, transcript=HAT_RUNNER_TAG)
hat_case("a cloud batch runner whose tag names batch-runner is refused the role flag with another session's lease (ruling 992a)", "deny",
         HAT_RUNNER_CMD, HB_OTHER, rule=ROLE_RULE, transcript=HAT_RUNNER_TAG)
# RED on the old code, ruling 992a: a cs-repo tag that names the checkout proves no confirm. The tag arm is gone (part 3b-2), so with no lease
# held on the checkout's origin the confirm is refused. Cause: the confirm's proof reads no tag.
hat_case("a cloud batch runner whose cs-repo tag names the checkout is refused the confirm with no lease (ruling 992a)", "deny",
         HAT_CONFIRM, HS_FREE, rule=HAT_CONFIRM_RULE, transcript=HAT_RUNNER_TAG)
# The same tag, with a coordinator lease held on the checkout's origin, is allowed: the lease proves the confirm, not the tag.
hat_case("a cloud batch runner whose cs-repo tag names the checkout is allowed to confirm while it holds lease/coordinator (ruling 992a)",
         "allow", HAT_CONFIRM, HS_HELD, transcript=HAT_RUNNER_TAG)

# =========================================================================== the lease read's git starts (decision lease)
#
# hooks/lease.py states the cost of one lease read: at most 4 git starts on git 2.41 or newer (ls-remote, the fetch and its
# one retry, and the log), and none when the role file or the tag already proves triage. Every git start of a lease read
# goes through lease._git. The probe wraps that one seam in the guard's own process, runs the guard there and counts. It
# counts the git starts of the whole push too, which the case reports and does not bound.
LT_COST_LABEL = ("triage-lease cost: a holder's push starts at most 4 lease git processes with no tag and no role file, "
                 "and none when a role file or a tag proves triage")
LT_COST_BOUND = 4  # hooks/lease.py: ls-remote, the fetch and its one retry, and the log
LT_COST_PROBE = r'''
import json, os, runpy, subprocess, sys
hooks, guard = sys.argv[1], sys.argv[2]
sys.path.insert(0, hooks)
import lease
lease_starts, push_starts = [], []
real_git, real_popen = lease._git, subprocess.Popen


def counted_git(repo, args, *rest, **kwargs):
    lease_starts.append(list(args))
    return real_git(repo, args, *rest, **kwargs)


class CountingPopen(real_popen):
    def __init__(self, args, *rest, **kwargs):
        argv = args if isinstance(args, (list, tuple)) else [args]
        if os.path.basename(str(argv[0])).lower() in ("git", "git.exe"):
            push_starts.append([str(part) for part in argv])
        real_popen.__init__(self, args, *rest, **kwargs)


lease._git = counted_git
subprocess.Popen = CountingPopen
sys.argv = [guard]
code = 0
try:
    runpy.run_path(guard, run_name="__main__")
except SystemExit as done:
    code = done.code
finally:
    sys.stderr.write("LEASE_COST " + json.dumps({"lease": lease_starts, "push": push_starts}) + "\n")
sys.exit(code)
'''


def _lt_git_version():
    """The (major, minor) of the git this run calls, read from `git --version`."""
    text = subprocess.run([VCS, "--version"], capture_output=True, text=True).stdout
    found = re.search(r"(\d+)\.(\d+)", text)
    return (int(found.group(1)), int(found.group(2))) if found else (0, 0)


def lt_cost_run(cwd, session, config, env, transcript, command=LT_PUSH):
    """One call (`command`, default a push to roadmap), judged by the guard under the probe in its own process. -> (decision, reason,
    lease starts, push starts), or None when the probe printed no count."""
    for path in (cwd, config, transcript):
        if path:
            materialize(path)
    run_env = dict(os.environ)
    for name in ("CLAUDE_CODE_SESSION_ID", "CS_SESSION_ROLE", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_REMOTE",
                 "CLAUDE_PROJECT_DIR", "CLAUDE_SCRATCHPAD_BASE"):
        run_env.pop(name, None)
    run_env.update(CLAUDE_CONFIG_DIR=config, CLAUDE_GUARD_ROOT_PID=str(os.getpid()), PYTHONDONTWRITEBYTECODE="1")
    for name, value in (env or {}).items():
        if value is None:
            run_env.pop(name, None)
        else:
            run_env[name] = value
    body = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd, "session_id": session}
    if transcript:
        body["transcript_path"] = transcript
    run = subprocess.run([sys.executable, "-c", LT_COST_PROBE, LT_HOOKS, GUARD], input=json.dumps(body),
                         capture_output=True, text=True, encoding="utf-8", errors="replace", env=run_env, timeout=120)
    counts = None
    for line in run.stderr.splitlines():
        if line.startswith("LEASE_COST "):
            counts = json.loads(line[len("LEASE_COST "):])
    if counts is None:
        return None
    decision, reason = read_decision(run.stdout)
    return decision, reason, counts["lease"], counts["push"]


def lt_cost_rows(scenarios):
    """Run each scenario (label, cwd, session, config, env, transcript, bound, command). Each call must be allowed. Its lease git
    starts are none when bound is 0, else at least one ls-remote and at most bound. -> (ok, note)."""
    notes = []
    for label, cwd, session, config, env, transcript, bound, command in scenarios:
        got = lt_cost_run(cwd, session, config, env, transcript, command)
        if got is None:
            return False, "%s: the probe printed no count" % label
        decision, reason, lease_starts, push_starts = got
        if decision != "allow":
            return False, "%s: the call was %s, want allow: %s" % (label, decision, reason[:120])
        if bound == 0 and lease_starts:
            return False, "%s: the lease made %d git starts, want none" % (label, len(lease_starts))
        if bound and not any(argv[:1] == ["ls-remote"] for argv in lease_starts):
            return False, "%s: the lease was not read, so the call was proved some other way" % label
        if bound and len(lease_starts) > bound:
            return False, "%s: the lease read made %d git starts, want at most %d" % (label, len(lease_starts), bound)
        notes.append("%s: %d lease, %d on the call" % (label, len(lease_starts), len(push_starts)))
    return True, "; ".join(notes)


def lt_cost_check():
    """The lease read's git starts on a holder's push. A holder with no tag starts at most LT_COST_BOUND,
    and the lease is read at all, so a zero count is not a push proved some other way. A push that the tag
    already proves starts no lease git process. A tag proves nothing (ruling 992a), so the triage push reads its lease, at most LT_COST_BOUND.
    Each push is allowed, so each count comes from an allowed push."""
    if _lt_git_version() < (2, 41):
        return SKIP, "git older than 2.41: the lease read's bound is stated for 2.41 or newer"
    local = {"CLAUDE_CODE_SESSION_ID": LT_SID}
    scenarios = (
        ("no tag and no role file, local holder", LT_HAT_LANE, LT_SID, LT_EMPTY, local, None, LT_COST_BOUND),
        ("no tag and no role file, cloud holder", LT_HAT_LANE_CLOUD, LT_CLOUD_HOLDER, LT_EMPTY, ROLE_ENV, LANE_TRANSCRIPT,
         LT_COST_BOUND),
        ("triage lease proves the push, its tag does not", LT_HAT_LANE_CLOUD, LT_CLOUD_HOLDER, LT_EMPTY, ROLE_ENV, TRIAGE_TRANSCRIPT,
         LT_COST_BOUND),
    )
    return lt_cost_rows(tuple(row + (LT_PUSH,) for row in scenarios))


LOG_FAMILY[LT_COST_LABEL] = FAMILY
# LOG_CHECKS is first built in section 33355 and LOG_CHECKS_EXTRA in section 21304, both after this section, so a check
# here cannot join either. SKIP_ROWS is read once, after every section loads, and joins LOG_CHECKS: this check joins there.
SKIP_ROWS.append((LT_COST_LABEL, lt_cost_check))
FIXTURELESS_CHECKS.add(lt_cost_check)  # it builds only the clones it reads, through materialize

# The role lease's git starts (decision lease), modelled on lt_cost_check: a cloud holder of lease/coordinator with no tag starts
# at most HAT_STANDING_BOUND lease git processes on a `--confirm`, and a cs-build or cs-repo tag proves nothing, so
# its call reads the lease too (ruling 992a). Each call is allowed, so each count comes from an allowed call.
HAT_COST_LABEL = ("hat-lease cost: a cloud holder's `--confirm` starts at most 10 lease git processes for a coordinator's lease (the "
                  "standing read of three leases), and a cs-repo tag proves nothing, so its call reads the lease too")
HAT_REFUSAL_COST_LABEL = ("hat-lease cost: a `--role batch-runner` call is refused before any lease read, whatever lease is held "
                          "(ruling 992a: the flag is no proof)")
HAT_STANDING_BOUND = 10  # the standing read: one ls-remote, then three git starts for each present lease of the three


def hat_cost_check():
    """The lease git starts of a cloud `--confirm` (ruling 992a, the confirm lease arm stays in 3b-1). See HAT_COST_LABEL."""
    if _lt_git_version() < (2, 41):
        return SKIP, "git older than 2.41: the lease read's bound is stated for 2.41 or newer"
    return lt_cost_rows((
        ("--confirm, coordinator lease held, no cs-repo tag", HS_HELD, LT_CLOUD_HOLDER, LT_EMPTY, HAT_CLOUD_ENV, HAT_NO_RECORD,
         HAT_STANDING_BOUND, HAT_CONFIRM),
        ("--confirm, cs-repo tag proves nothing: the lease is read", HS_HELD, LT_CLOUD_HOLDER, LT_EMPTY, HAT_CLOUD_ENV, HAT_RUNNER_TAG,
         HAT_STANDING_BOUND, HAT_CONFIRM),
    ))


def hat_refusal_cost_check():
    """A `--role batch-runner` call with lease/batch-runner held is refused by the guard, and reads no lease: zero lease git starts."""
    if _lt_git_version() < (2, 41):
        return SKIP, "git older than 2.41: the lease read's bound is stated for 2.41 or newer"
    got = lt_cost_run(HB_HELD, LT_CLOUD_HOLDER, LT_EMPTY, HAT_CLOUD_ENV, HAT_NO_RECORD, HAT_RUNNER_CMD)
    if got is None:
        return False, "the probe printed no count"
    decision, reason, lease_starts, _push = got
    if decision != "deny":
        return False, "the role flag was %s, want deny: %s" % (decision, reason[:120])
    if lease_starts:
        return False, "the refused role flag made %d lease git starts, want none" % len(lease_starts)
    return True, "the role flag is refused with no lease read"


LOG_FAMILY[HAT_COST_LABEL] = FAMILY
SKIP_ROWS.append((HAT_COST_LABEL, hat_cost_check))
FIXTURELESS_CHECKS.add(hat_cost_check)  # it builds only the clones it reads, through materialize
LOG_FAMILY[HAT_REFUSAL_COST_LABEL] = FAMILY
SKIP_ROWS.append((HAT_REFUSAL_COST_LABEL, hat_refusal_cost_check))
FIXTURELESS_CHECKS.add(hat_refusal_cost_check)

FAMILY = _LT_PREV_FAMILY
