# section 13410
# Local tier file (lane local-tier-file, step local-autonomy-equals-cloud). A local session has no cloud remote id, so the
# roadmap-one-writer proof cannot read its tags from the cloud. The launcher's session start writes the session's role to
# <CLAUDE_CONFIG_DIR>/state/session-roles/<session id>.json, {"session", "role", "repo"}, and the guard reads that file for the
# same proof. A file for another session, a role that is not triage, another repo, bad JSON or a session id that fails the id
# shape proves nothing, so the push stays refused. The cases also pin the rule that keeps Claude out of that folder: a write,
# edit, delete or shell redirect into it is refused, while a read of it, or a write beside it, passes.
# The controls are green on the old code too: the old guard refuses every local push to roadmap and reads no role file.
_LT_PREV_FAMILY = FAMILY
FAMILY = "merge"

LT_SID = "session_LTTRIAGE01"     # the session the files below are written for
LT_OTHER = "session_LTOTHER01"    # another session's id
LT_NEW = "session_LTCLEAR02"      # a /clear gives a new id; no file is written for it
LT_REPO = "o/r"                   # PUSHSSH's origin is git@github.com:o/r.git


def lt_role(session, role, repo=LT_REPO):
    return json.dumps({"session": session, "role": role, "repo": repo})


def lt_config(name, files, sub=os.path.join("state", "session-roles")):
    """A config directory for one case: its `sub` folder (state/session-roles by default) holds `files` ({file name: text}).
    Built on first use. A merge role file is written to `state` (merge/merge.py role_path)."""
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
LT_LANE = lt_config("lane", {LT_SID + ".json": lt_role(LT_SID, "lane")})
LT_COORD = lt_config("coord", {LT_SID + ".json": lt_role(LT_SID, "coordinator")})
LT_BATCH = lt_config("batch", {LT_SID + ".json": lt_role(LT_SID, "batch-runner")})
LT_OTHERID = lt_config("otherid", {LT_SID + ".json": lt_role(LT_OTHER, "triage")})
LT_BADJSON = lt_config("badjson", {LT_SID + ".json": '{"session": '})
LT_WRONGREPO = lt_config("wrongrepo", {LT_SID + ".json": lt_role(LT_SID, "triage", repo="x/y")})
LT_BADSID = lt_config("badsid", {"ltbad.json": lt_role("ltbad", "triage")})
LT_CLEAR = lt_config("clear", {LT_SID + ".json": lt_role(LT_SID, "triage")})
LT_OTHERENV = lt_config("otherenv", {LT_OTHER + ".json": lt_role(LT_OTHER, "triage")})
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


def lt_lease_clone(name, holder=None, given=False, missing=False, lease=LT_LEASE_NAME, repo="r", lifted=False):
    """A checkout of this run named `name`, with origin set to its own bare repo at <run>/lt-origin-<name>/o/<repo>.git. The bare
    holds lease `lease` (lease/triage by default) taken by `holder`, then given back when `given` or lifted when `lifted`, or no
    ref when `holder` is None. `missing` sets an origin path that is not there, so the lease read fails. `repo` names the bare, so a
    lease can sit in another repo's checkout. The state `held-self` also gets an agent worktree, the way an agent of the holder runs."""
    clone = os.path.join(ROOT, "lt-lease-" + name)
    bare = os.path.join(ROOT, "lt-origin-" + name, "o", repo + ".git")
    origin = os.path.join(ROOT, "lt-no-such-remote.git") if missing else bare
    agent = os.path.join(clone, ".claude", "worktrees", "agent-" + LT_LEASE_AGENT)

    def build():
        if not missing:
            os.makedirs(bare, exist_ok=True)
            run_vcs(bare, "init", "-q", "--bare")
        make_repo(clone, {"README.md": "triage lease fixture\n"})
        run_vcs(clone, "remote", "add", "origin", origin)
        if holder:
            home = lt_lease()
            home.take(clone, "origin", lease, holder)
            if given:
                home.give(clone, "origin", lease, holder)
            if lifted:
                home.lift(clone, "origin", lease)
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


# RED. Cause: the old guard reads no role file for a local session, so a local triage push to roadmap is refused.
# The hook's session_id names the file. The Bash env CLAUDE_CODE_SESSION_ID is set to the same id, as in a usual local session.
add("local-tier: a triage file for this session and repo lets a local push to roadmap through", "allow",
    tool="Bash", command=LT_PUSH, cwd=PUSHSSH, session=LT_SID, env={"CLAUDE_CODE_SESSION_ID": LT_SID},
    config=LT_TRIAGE, silent=True, windows=True)

# CONTROL, green on the old code: with no hook session_id, no file is read, so a guess about who is asking reads nothing.
add("local-tier: a triage file is not read when neither the hook id nor the env id is set", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, config=LT_TRIAGE, env={"CLAUDE_CODE_SESSION_ID": None}, lacks=LT_LACKS,
    windows=True)
# The guard reads the role file the hook's session_id names, not one the env id names, so a differing env id does not refuse this push.
add("local-tier: a triage file for the hook's session id lets a roadmap push through when the env id differs", "allow",
    tool="Bash", command=LT_PUSH, cwd=PUSHSSH, session=LT_SID, env={"CLAUDE_CODE_SESSION_ID": LT_OTHER},
    config=LT_TRIAGE, silent=True, windows=True)
# A role file named for the env id alone is not this session's, so the push stays refused.
add("local-tier: a triage file for the env id alone does not prove a roadmap push for the hook's session", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, env={"CLAUDE_CODE_SESSION_ID": LT_OTHER},
    config=LT_OTHERENV, lacks=LT_LACKS, windows=True)

# CONTROLS, green on the old code. Each is a refusal the old guard already gives, which the build must keep.
add("local-tier: a local push to roadmap with no role file is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_EMPTY, lacks=LT_LACKS, windows=True)
add("local-tier: a lane's role file does not prove triage, the push is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_LANE, lacks=LT_LACKS)
add("local-tier: a coordinator's role file does not prove triage, the push is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_COORD, lacks=LT_LACKS)
add("local-tier: a batch runner's role file does not prove triage, the push is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_BATCH, lacks=LT_LACKS)
add("local-tier: a role file that names another session is refused, the push stays refused", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_OTHERID, lacks=LT_LACKS)
add("local-tier: a role file that is bad JSON is refused, the push stays refused", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_BADJSON, lacks=LT_LACKS)
add("local-tier: a triage file for another repo is refused, the push stays refused", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_SID, config=LT_WRONGREPO, lacks=LT_LACKS)
add("local-tier: a session id that fails the id shape is refused, even with a file of that id", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session="ltbad", config=LT_BADSID, lacks=LT_LACKS)
add("local-tier: a /clear's new session id gets no stale role from the old id's file", "deny", rule=RECORD_RULE,
    tool="Bash", command=LT_PUSH, cwd=LT_FREE, session=LT_NEW, config=LT_CLEAR, lacks=LT_LACKS)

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
# A local `merge <pr> --confirm` is judged by the session's OWN role file, and by CS_SESSION_ROLE when the launcher started it.
# An own file must name batch-runner and the merge's repo (a null repo refuses). No own file is today's behaviour, even with other
# sessions' files in the folder, and the same when the session has no id. Rule (c): CS_SESSION_ROLE set with no own file, or an own
# file whose role differs, refuses: the hook failed to bind the session. The rule (c) cases below pin it.
LT_HEAD = "1234567890abcdef1234567890abcdef12345678"  # a lowercase full sha, as the merge tool's parser takes it
LT_CONFIRM = "~/.claude/bin/merge 7 --confirm --head " + LT_HEAD
LT_LINGER = lt_config("linger", {LT_OTHER + ".json": lt_role(LT_OTHER, "triage")})
LT_BATCH_WRONG = lt_config("batchwrong", {LT_SID + ".json": lt_role(LT_SID, "batch-runner", repo="x/y")})
LT_BATCH_NULL = lt_config("batchnull", {LT_SID + ".json": json.dumps({"session": LT_SID, "role": "batch-runner", "repo": None})})
LT_IDS = {"CLAUDE_CODE_SESSION_ID": LT_SID}

# CONTROLS, green on the builder's head: an own triage or coordinator file refuses, an own batch-runner file for this repo passes.
add("local-tier: a local confirm with an own triage file is refused", "deny", rule="merge-confirm-repo",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env=LT_IDS, config=LT_TRIAGE)
add("local-tier: a local confirm with an own coordinator file is refused", "deny", rule="merge-confirm-repo",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env=LT_IDS, config=LT_COORD)
add("local-tier: a local confirm with an own batch-runner file for this repo is allowed", "allow",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env=LT_IDS, config=LT_BATCH, silent=True)
add("local-tier: an own batch-runner file that names another repo refuses the confirm", "deny", rule="merge-confirm-repo",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env=LT_IDS, config=LT_BATCH_WRONG)
add("local-tier: an own batch-runner file with a null repo refuses the confirm", "deny", rule="merge-confirm-repo",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env=LT_IDS, config=LT_BATCH_NULL)
# CONTROL, green on the old code: the lane tier is a cloud tier only, so an own lane file for this repo refuses a local confirm.
add("local-tier: an own lane file for this repo refuses a local confirm", "deny", rule="merge-confirm-repo",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env=LT_IDS, config=LT_LANE)

# RED on the builder's head: no own file, so the confirm is today's behaviour and is allowed, though another session's file lingers.
add("local-tier: another session's lingering file does not refuse a session with no own file", "allow",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env=LT_IDS, config=LT_LINGER, silent=True)
# RED: the session has no id (hook id and env id both absent), so it has no own file, and the confirm is allowed.
add("local-tier: a session with no id and a triage file in the folder is allowed to confirm as today", "allow",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=None, env={"CLAUDE_CODE_SESSION_ID": None},
    config=LT_TRIAGE, silent=True)
# RED: the hook id and the env id are unequal, so the session has no id and no own file; the file is named for the env id.
add("local-tier: unequal ids leave the session with no own file, so its confirm is allowed", "allow",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env={"CLAUDE_CODE_SESSION_ID": LT_OTHER},
    config=LT_OTHERENV, silent=True)

# The hook's session_id names the own file, so an env id that differs does not lift the refusal.
add("local-tier: a triage file for the hook's session id refuses a confirm when the env id differs", "deny", rule="merge-confirm-repo",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID, env={"CLAUDE_CODE_SESSION_ID": LT_OTHER}, config=LT_TRIAGE)
# Rule (c): CS_SESSION_ROLE is set and the session has no id at all, so the hook could not bind it, and the confirm refuses.
add("local-tier: a launcher session with CS_SESSION_ROLE and no id at all refuses the confirm", "deny", rule="merge-confirm-repo",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=None,
    env={"CLAUDE_CODE_SESSION_ID": None, "CS_SESSION_ROLE": "batch-runner"}, config=LT_EMPTY)
# RED, rule (c): the launcher set CS_SESSION_ROLE, and no own file exists, so the hook failed to bind and the confirm refuses.
add("local-tier: a launcher session with CS_SESSION_ROLE and no own file refuses the confirm", "deny",
    rule="merge-confirm-repo", tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID,
    env={"CLAUDE_CODE_SESSION_ID": LT_SID, "CS_SESSION_ROLE": "batch-runner"}, config=LT_EMPTY)
# RED, rule (c): the launcher set CS_SESSION_ROLE to coordinator, and the own file says batch-runner, so the two differ and it refuses.
add("local-tier: a launcher session whose own file differs from CS_SESSION_ROLE refuses the confirm", "deny",
    rule="merge-confirm-repo", tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID,
    env={"CLAUDE_CODE_SESSION_ID": LT_SID, "CS_SESSION_ROLE": "coordinator"}, config=LT_BATCH)
# CONTROL, green on the builder's head: CS_SESSION_ROLE agrees with the own batch-runner file, so the confirm is allowed.
add("local-tier: a launcher session whose own batch-runner file agrees with CS_SESSION_ROLE is allowed", "allow",
    tool="Bash", command=LT_CONFIRM, cwd=PUSHSSH, session=LT_SID,
    env={"CLAUDE_CODE_SESSION_ID": LT_SID, "CS_SESSION_ROLE": "batch-runner"}, config=LT_BATCH, silent=True)

# A session may not give a role to a child session. The launcher runs from a terminal outside Claude's tools.
# Each form below sets a role for a child session or runs the launcher, so each must stop at a deny.
for _cmd in (
    "CS_SESSION_ROLE=batch-runner claude -p x",
    "env CS_SESSION_ROLE=triage claude",
    "bash -c \"CS_SESSION_ROLE=triage claude\"",
    "bin/claude-role batch-runner",
    "~/.claude/bin/claude-role triage",
    "bin/claude-role.cmd triage",
):
    add("local-role: a Bash call that starts a child session with a role is denied: " + _cmd, "deny", rule="self-role-claim",
        tool="Bash", command=_cmd, cwd=PUSHSSH, session=LT_SID)
add("local-role: a PowerShell call that sets CS_SESSION_ROLE and starts claude is denied", "deny", rule="self-role-claim",
    tool="PowerShell", command="$env:CS_SESSION_ROLE='x'; claude", cwd=PUSHSSH, session=LT_SID, windows=True)
# Reading the variable, grepping for the launcher's name and reading its file are allowed, since none of them gives a role.
add("local-role: echo of CS_SESSION_ROLE is allowed", "allow", tool="Bash", command="echo $CS_SESSION_ROLE",
    cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: a grep for the launcher's name is allowed", "allow", tool="Bash",
    command="grep -rn claude-role hooks/", cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: reading bin/claude-role with cat is allowed", "allow", tool="Bash",
    command="cat bin/claude-role", cwd=PUSHSSH, session=LT_SID, silent=True)

# Forms that give a role to a child session: a subshell, a command substitution, a brace group, and a PowerShell
# SetEnvironmentVariable. Each must be denied.
for _cmd in (
    "(CS_SESSION_ROLE=batch-runner claude -p hi)",
    "echo $(CS_SESSION_ROLE=batch-runner claude -p hi)",
    "{ CS_SESSION_ROLE=triage claude; }",
):
    add("local-role: a Bash call that starts a child session with a role in a group or substitution is denied: " + _cmd, "deny", rule="self-role-claim",
        tool="Bash", command=_cmd, cwd=PUSHSSH, session=LT_SID)
add("local-role: a PowerShell call that sets CS_SESSION_ROLE with SetEnvironmentVariable and starts claude is denied", "deny", rule="self-role-claim",
    tool="PowerShell", command="[Environment]::SetEnvironmentVariable('CS_SESSION_ROLE', 'batch-runner', 'Process'); claude -p hi",
    cwd=PUSHSSH, session=LT_SID, windows=True)
# Text that names the variable or the launcher is not a claim, and a shell that reads or unsets the variable is not one either.
add("local-role: a commit message that quotes CS_SESSION_ROLE and claude-role is allowed", "allow", tool="Bash",
    command="git commit -m \"CS_SESSION_ROLE comes from bin/claude-role\"", cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: a heredoc that names CS_SESSION_ROLE is allowed", "allow", tool="Bash",
    command="cat <<'EOF'\nCS_SESSION_ROLE=batch-runner claude -p hi\nEOF", cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: a comment that names CS_SESSION_ROLE is allowed", "allow", tool="Bash",
    command="echo ok # it's CS_SESSION_ROLE", cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: env | grep CS_SESSION_ROLE is allowed", "allow", tool="Bash",
    command="env | grep CS_SESSION_ROLE", cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: env -u CS_SESSION_ROLE is allowed", "allow", tool="Bash",
    command="env -u CS_SESSION_ROLE true", cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: unset CS_SESSION_ROLE is allowed", "allow", tool="Bash",
    command="unset CS_SESSION_ROLE", cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: python3 -m pytest -k CS_SESSION_ROLE is allowed", "allow", tool="Bash",
    command="python3 -m pytest -k CS_SESSION_ROLE", cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: python3 lint/test_claude_role.py is allowed", "allow", tool="Bash",
    command="python3 lint/test_claude_role.py", cwd=PUSHSSH, session=LT_SID, silent=True)
# PowerShell reads of the variable are not judged, so each of these is allowed.
for _cmd in (
    "Test-Path Env:CS_SESSION_ROLE",
    "Get-Item Env:CS_SESSION_ROLE",
    "Remove-Item Env:CS_SESSION_ROLE",
):
    add("local-role: a PowerShell read of the launcher's variable is allowed: " + _cmd, "allow",
        tool="PowerShell", command=_cmd, cwd=PUSHSSH, session=LT_SID, silent=True, windows=True)

# A launcher session starts a child `claude` (self-role-claim, decision session-tiers). The guard's own environment holds
# CS_SESSION_ROLE, the launcher's role, and the child inherits it, so its SessionStart hook would give the child that role.
# While the variable is set, a call that starts claude is denied in every form below. The text of these calls names neither
# the variable nor the launcher, so a guard that reads only the text allows each one; each case fails until the deny covers its form. Each form takes
# one role, cycled over all three, so a fix that keys on two of them is caught.
SELF_START_BASH = (
    'claude -p "x"',
    "claude",
    "env X=1 claude -p x",
    "nohup claude -p x",
    'bash -c "claude -p x"',
    "sh -c 'claude'",
    "(claude -p x)",
    "echo $(claude -p x)",
    "cd d && claude -p x",
    "timeout 5 claude -p x",
    "claude.exe -p x",
)
SELF_START_PS = ("& claude -p x", "Start-Process claude")
SELF_ROLES = ("triage", "batch-runner", "coordinator")
for _i, _cmd in enumerate(SELF_START_BASH):
    _role = SELF_ROLES[_i % len(SELF_ROLES)]
    add("local-role: a launcher session (CS_SESSION_ROLE=%s) that starts claude is denied: %s" % (_role, _cmd), "deny",
        rule="self-role-claim", tool="Bash", command=_cmd, cwd=PUSHSSH, session=LT_SID, env={"CS_SESSION_ROLE": _role})
for _j, _cmd in enumerate(SELF_START_PS):
    _role = SELF_ROLES[(len(SELF_START_BASH) + _j) % len(SELF_ROLES)]
    add("local-role: a launcher session (CS_SESSION_ROLE=%s) that starts claude in PowerShell is denied: %s" % (_role, _cmd), "deny",
        rule="self-role-claim", tool="PowerShell", command=_cmd, cwd=PUSHSSH, session=LT_SID,
        env={"CS_SESSION_ROLE": _role}, windows=True)

# CONTROLS, with the variable set: text that names claude, and a call that reads or checks it, starts no session, so each stays
# allowed. `claude --version` only prints the version and starts no session, so it stays allowed. The last three are the scanner controls: a comment,
# a `#` inside a quoted string, and a lone quote in text.
for _cmd in (
    "echo claude",
    "grep -r claude README.md",
    "git -C ~/.claude status",
    "cat ~/.claude/settings.json",
    "ls .claude",
    "which claude",
    "claude --version",
    'git commit -m "Document how claude starts"',
    "echo ok # claude -p x",
    'echo "# claude -p x"',
    "echo \"it's claude -p x\"",
):
    add("local-role: a launcher session (CS_SESSION_ROLE=triage) that only names or reads claude is allowed: " + _cmd, "allow",
        tool="Bash", command=_cmd, cwd=PUSHSSH, session=LT_SID, env={"CS_SESSION_ROLE": "triage"}, silent=True)
add("local-role: a launcher session (CS_SESSION_ROLE=triage) with claude in a heredoc body is allowed", "allow", tool="Bash",
    command="cat <<'EOF'\nclaude -p x\nEOF", cwd=PUSHSSH, session=LT_SID, env={"CS_SESSION_ROLE": "triage"}, silent=True)
add("local-role: a launcher session (CS_SESSION_ROLE=triage) that reads claude in PowerShell is allowed", "allow",
    tool="PowerShell", command="Get-Command claude", cwd=PUSHSSH, session=LT_SID, env={"CS_SESSION_ROLE": "triage"},
    silent=True, windows=True)

# CONTROL: an empty CS_SESSION_ROLE is no role. The session-start hook writes no role file for an empty value, so the child
# gets no role and the start is allowed (session_role.py write, and local_judgement's `or ""`).
add("local-role: a launcher session with CS_SESSION_ROLE empty may start claude, since an empty value is no role", "allow",
    tool="Bash", command="claude -p x", cwd=PUSHSSH, session=LT_SID, env={"CS_SESSION_ROLE": ""}, silent=True)

# CONTROLS, with the variable UNSET: a lane that starts a child claude is normal, so every form above stays allowed.
for _cmd in SELF_START_BASH:
    add("local-role: a session with CS_SESSION_ROLE unset may start claude: " + _cmd, "allow", tool="Bash", command=_cmd,
        cwd=PUSHSSH, session=LT_SID, silent=True)
add("local-role: a session with CS_SESSION_ROLE unset may start claude in PowerShell: & claude -p x", "allow", tool="PowerShell",
    command="& claude -p x", cwd=PUSHSSH, session=LT_SID, silent=True, windows=True)
# The old guard denies a detached start by detached-launch, with or without the variable, so the unset form of
# `Start-Process claude` is pinned as that deny, not as an allow. The variable changes nothing for it while unset.
add("local-role: a session with CS_SESSION_ROLE unset is denied a detached Start-Process claude by detached-launch", "deny",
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
ASSIGN_PUSHSSH = "W=" + slash(PUSHSSH) + "; " + VCS + " -C $W push origin HEAD:roadmap"
ASSIGN_PUSHFEAT = "W=" + slash(PUSHFEAT) + "; " + VCS + " -C $W push origin HEAD:roadmap"

# RED. Cause: `$W` stays literal, so the folder is no checkout, its repo is unknown, and the local role is not proved.
add("local-tier folder: a triage session's push through an assigned folder is allowed", "allow",
    tool="Bash", command=ASSIGN_PUSHSSH, cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_TRIAGE, silent=True)
# CONTROL, green on the old code: the same push through the literal folder.
add("local-tier folder: a triage session's push through the literal folder is allowed", "allow",
    tool="Bash", command=VCS + " -C " + slash(PUSHSSH) + " push origin HEAD:roadmap", cwd=NOGIT, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_TRIAGE, silent=True)
# RED. Cause: `$X` is never assigned, so the folder is unreadable. The old reason names the triage proof, which this session holds.
add("local-tier folder: a triage session's push through an unassigned folder is refused, naming the folder", "deny",
    rule=RECORD_RULE, tool="Bash", command=VCS + " -C $X push origin HEAD:roadmap", cwd=NOGIT, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_TRIAGE, carries=(FOLDER_NAME,), lacks=FOLDER_LACKS)
# RED. Scanner cases (building-scanner-respects-strings): the assignment is read past a comment opener in a string, a
# multi-line quoted string and a lone quote. The old guard reads no assignment at all, so each one is refused.
for _text, _label in (
    ('echo "# note" && ', "a comment opener in a string"),
    ('echo "first\nline" && ', "a multi-line quoted string"),
    ('echo "it\'s" && ', "a lone quote in text"),
):
    add("local-tier folder: an assignment after " + _label + " is read as the assigned folder", "allow",
        tool="Bash", command=_text + ASSIGN_PUSHSSH, cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_TRIAGE,
        silent=True)
# RED. A `W=` named only in quotes or in a comment is text, not an assignment: `$W` is unassigned and the folder is named.
add("local-tier folder: a W= named only in quotes is no assignment, so the folder is refused, naming $W", "deny",
    rule=RECORD_RULE, tool="Bash", command='echo "W=' + slash(PUSHSSH) + '"; ' + VCS + " -C $W push origin HEAD:roadmap",
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_TRIAGE, carries=("$W",), lacks=FOLDER_LACKS)
add("local-tier folder: a W= named only in a comment is no assignment, so the folder is refused, naming $W", "deny",
    rule=RECORD_RULE, tool="Bash", command="echo done # W=" + slash(PUSHSSH) + "\n" + VCS + " -C $W push origin HEAD:roadmap",
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_TRIAGE, carries=("$W",), lacks=FOLDER_LACKS)

PUSH_TWICE = VCS + ' -C "$W" push origin roadmap'
# RED. Cause: both pushes read the same text, so the old guard stops at the first and never reads the second `W=`. It judges the
# second push at PUSHSSH, a triage repo. The shell runs the second push at PUSHFEAT, which is not this session's repo.
add("local-tier folder: a push after W is reassigned is judged at the new folder, so the second push is refused", "deny",
    rule=RECORD_RULE, tool="Bash", command="W=" + slash(PUSHSSH) + "; " + PUSH_TWICE + "; W=" + slash(PUSHFEAT) + "; " + PUSH_TWICE,
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_TRIAGE)
# CONTROL, green on the old code: the new folder alone is refused, so the refusal above belongs to the second push.
add("local-tier folder: a triage session's push through the reassigned folder alone is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command="W=" + slash(PUSHFEAT) + "; " + PUSH_TWICE, cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV,
    config=LT_TRIAGE)
# A `$(pwd)` or backtick folder names the shell's own folder, PUSHSSH, a triage repo, so the push is allowed. The guard
# must run the substitution to find that folder. Read as text, the folder is no checkout, and the triage proof refuses.
add("local-tier folder: a triage session's push through a $(pwd) folder is allowed", "allow",
    tool="Bash", command=VCS + ' -C "$(pwd)" push origin HEAD:roadmap', cwd=PUSHSSH, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_TRIAGE, silent=True)
add("local-tier folder: a triage session's push through a backtick pwd folder is allowed", "allow",
    tool="Bash", command=VCS + " -C `pwd` push origin HEAD:roadmap", cwd=PUSHSSH, session=LT_SID,
    env=LT_FOLDER_ENV, config=LT_TRIAGE, silent=True)
# RED. Cause: `cd "$W"` runs before `W=` and reads W unset, so the shell stays in the session's folder, PUSHFEAT, which is not
# this triage session's repo. The old guard reads the later assignment into the cd and judges the push at PUSHSSH.
add("local-tier folder: a cd to W before W is assigned does not reach the push, which is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command='cd "$W"; W=' + slash(PUSHSSH) + "; " + LT_PUSH, cwd=PUSHFEAT, session=LT_SID, env=LT_FOLDER_ENV,
    config=LT_TRIAGE)
# CONTROL, green on the old code: an assignment before the cd reaches it, so the push runs at PUSHSSH and is allowed.
add("local-tier folder: a cd to W after W is assigned reaches the push, which is allowed", "allow", tool="Bash",
    command="W=" + slash(PUSHSSH) + '; cd "$W"; ' + LT_PUSH, cwd=PUSHFEAT, session=LT_SID, env=LT_FOLDER_ENV,
    config=LT_TRIAGE, silent=True)
# RED. Cause: a pipeline runs each element in its own shell, so the assignment before `|` never reaches the push after it.
# The old guard reads that assignment as set and judges the push at PUSHSSH.
add("local-tier folder: an assignment before a pipe does not reach the push after it, so the folder is refused, naming $W",
    "deny", rule=RECORD_RULE, tool="Bash", command="W=" + slash(PUSHSSH) + " | " + VCS + ' -C "$W" push origin HEAD:roadmap',
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_TRIAGE, carries=("$W",), lacks=FOLDER_LACKS)
# CONTROL, green on the old code: a `|` inside quotes starts no pipe, so the W= after it is text and $W stays unassigned.
add("local-tier folder: a pipe character inside quotes starts no pipe, so the W= after it is text and the folder is refused",
    "deny", rule=RECORD_RULE, tool="Bash", command='echo "x | W=' + slash(PUSHSSH) + '"; ' + VCS + ' -C "$W" push origin HEAD:roadmap',
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_TRIAGE, carries=("$W",), lacks=FOLDER_LACKS)
# RED. Cause: the old guard does not read `W+=` as an assignment, so it keeps the value W had and judges the push at PUSHSSH.
# The shell appends, so the folder is PUSHSSH/b, which is no checkout, and the push is refused.
add("local-tier folder: an append to W (W+=) changes the folder, so the push through it is refused", "deny", rule=RECORD_RULE,
    tool="Bash", command="W=" + slash(PUSHSSH) + "; W+=/b; " + VCS + ' -C "$W" push origin HEAD:roadmap',
    cwd=NOGIT, session=LT_SID, env=LT_FOLDER_ENV, config=LT_TRIAGE)

# CONTROL, green on the old code: a cloud triage proof is read from the transcript, never from the folder.
sh("roadmap-one-writer folder: a cloud triage session's push through an assigned folder is allowed", ASSIGN_PUSHFEAT,
   "allow", silent=True, transcript=TRIAGE_TRANSCRIPT, env=CLOUD_FOLDER_ENV, cwd=PUSHFEAT)
# RED. Cause: the folder refusal runs before the cloud proof, so an unreadable folder refuses a push that the cloud triage
# proof covers. origin/main allows this push.
sh("roadmap-one-writer folder: a cloud triage session's push through an unassigned folder is allowed",
   VCS + " -C $X push origin HEAD:roadmap", "allow", silent=True,
   transcript=TRIAGE_TRANSCRIPT, env=CLOUD_FOLDER_ENV, cwd=PUSHFEAT)
# RED. Same cause, with the folder named by a command substitution. `$(pwd)` is the session's own folder, so the push is its own.
# origin/main allows it.
sh("roadmap-one-writer folder: a cloud triage session's push through a command-substitution folder is allowed",
   VCS + ' -C "$(pwd)" push origin HEAD:roadmap', "allow", silent=True,
   transcript=TRIAGE_TRANSCRIPT, env=CLOUD_FOLDER_ENV, cwd=PUSHFEAT)
# RED. The same push from a coordinator, which holds no triage proof. A pure lane is not used here: on a machine with under
# 5 GB free the load brake stops a pure lane's shell before the rule runs (guard_load_brake.py lane_session_hit). The record rule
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
add("triage-lease: a session that holds lease/triage pushes to roadmap with no role file, and is allowed", "allow",
    tool="Bash", command=LT_PUSH, cwd=LT_HELD_SELF, session=LT_SID, env={"CLAUDE_CODE_SESSION_ID": LT_SID},
    config=LT_EMPTY, silent=True)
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
   silent=True, transcript=LANE_TRANSCRIPT, env=ROLE_ENV, session=LT_CLOUD_HOLDER, cwd=LT_HELD_CLOUD)
# RED. Cause: a set_session_tags call after the triage record voids that record (tagged_after), and _own_role_proved then falls
# through to the lease, which holds, so the push is allowed. Tags set after the record are no proof, lease held or not.
sh("triage-lease: a cloud session that holds lease/triage, whose tags were set after its triage record, is refused a push to roadmap",
   LT_PUSH, "deny", rule=RECORD_RULE, lacks=LT_LACKS, transcript=role_path("triage-then-tags"), env=ROLE_ENV,
   session=LT_CLOUD_HOLDER, cwd=LT_HELD_CLOUD)

# =========================================================================== the hat lease proves the cloud merge role (decision lease)
#
# Decision lease and decision session-tiers: in a cloud session, a hat lease proves the merge role its hat names where a
# cs-build tag proves it today. lease/batch-runner proves `merge --role batch-runner` and a cloud `merge <pr> --confirm`;
# a coordinator, triage or consultant lease proves `--role standing`. The tag stays a second proof in this part. The lease
# is read only in a cloud session (guard_core.is_cloud), at the checkout the call acts in: the hook's cwd for `--role`, the
# target of -C or --repo-dir for `--confirm`. A lease another session holds, a free, given-back or lifted lease, and an
# unreadable remote each prove nothing. Each RED case below is refused on origin/main, where no cs-build tag and no cs-repo
# tag proves the call.
HAT_CLOUD_ENV = dict(ROLE_ENV, CLAUDE_CODE_REMOTE="true")  # s29942's CLOUD_ENV, built here because s29942 loads after this section
HAT_BATCH = "batch-runner"  # the hat whose lease proves the batch merge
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
# The merge tool's record of a cloud role: `session` is the raw CLAUDE_CODE_REMOTE_SESSION_ID value (merge/merge.py write_merge_role).
HAT_ROLE_FILE = lt_config("recorded", {"merge-role.json": json.dumps({"session": ROLE_ENV["CLAUDE_CODE_REMOTE_SESSION_ID"],
                                                                      "role": HAT_BATCH})}, sub="state")
HB_HELD = lt_lease_clone("bat-held-cloud", holder=LT_CLOUD_HOLDER, lease=HAT_BATCH)  # held by this cloud session
HB_OTHER = lt_lease_clone("bat-held-other", holder=ROLE_OTHER, lease=HAT_BATCH)  # held by another session
HB_FREE = lt_lease_clone("bat-free", lease=HAT_BATCH)
HB_GIVEN = lt_lease_clone("bat-given", holder=LT_CLOUD_HOLDER, given=True, lease=HAT_BATCH)
HB_LIFTED = lt_lease_clone("bat-lifted", holder=LT_CLOUD_HOLDER, lifted=True, lease=HAT_BATCH)
HB_MISSING = lt_lease_clone("bat-missing", missing=True, lease=HAT_BATCH)
HB_OTHER_REPO = lt_lease_clone("bat-held-in-x", holder=LT_CLOUD_HOLDER, lease=HAT_BATCH, repo="x")  # the lease sits in repo o/x
HS_HELD = lt_lease_clone("stand-held-cloud", holder=LT_CLOUD_HOLDER, lease=HAT_STANDING)
HS_OTHER = lt_lease_clone("stand-held-other", holder=ROLE_OTHER, lease=HAT_STANDING)
HS_GIVEN = lt_lease_clone("stand-given", holder=LT_CLOUD_HOLDER, given=True, lease=HAT_STANDING)
HS_LIFTED = lt_lease_clone("stand-lifted", holder=LT_CLOUD_HOLDER, lifted=True, lease=HAT_STANDING)


def hat_case(name, expected, command, cwd, rule=None, transcript=HAT_NO_RECORD, env=HAT_CLOUD_ENV, session=LT_CLOUD_HOLDER, **kw):
    """One merge call judged in `cwd`. A deny names `rule`, and its reason never names `lease take` or `--role`: that is the
    forbidden act's remedy (rule git-remedy-never-names-target)."""
    refused = expected == "deny"
    sh("hat-lease: " + name, command, expected, rule=rule if refused else None, cwd=cwd, session=session, transcript=transcript,
       env=env, lacks=("lease take", "--role") if refused else (), silent=not refused, **kw)


# RED. Cause: the merge-role proof reads the cs-build tag only, so a cloud holder of lease/batch-runner with no tag is refused.
hat_case("a cloud holder of lease/batch-runner runs merge --role batch-runner with no tag, and is allowed", "allow",
         HAT_RUNNER_CMD, HB_HELD)
# RED. Cause: the standing proof reads the cs-build tags only, so a cloud holder of lease/coordinator with no tag is refused.
hat_case("a cloud holder of lease/coordinator runs merge --role standing with no tag, and is allowed", "allow",
         HAT_STANDING_CMD, HS_HELD)
# RED. Cause: the standing arm reads the STANDING_HOLDERS leases only, so a batch-runner lease this session holds proves nothing for
# the standing role. Any role lease proves a standing session (ruling 96b, 09:26 CST, Dec 4, 2026).
hat_case("a cloud holder of lease/batch-runner runs merge --role standing with no tag, and is allowed", "allow",
         HAT_STANDING_CMD, HB_HELD)
# RED. Cause: the confirm needs a cs-repo tag that names the checkout, and this session has no record to read one from.
hat_case("a cloud holder of lease/batch-runner confirms in its own checkout with no cs-repo tag, and is allowed", "allow",
         HAT_CONFIRM, HB_HELD)
# RED. Cause: the confirm judges the checkout that -C names, which holds the lease, and the hook's cwd is a free checkout.
hat_case("a cloud holder of lease/batch-runner confirms with -C into its held checkout, and is allowed", "allow",
         MERGE_SHIM + " -C '" + HB_HELD + "' 12 --confirm --head " + LT_HEAD, HB_FREE)
# RED. Ruling 104b (22:33 CST, Dec 4, 2026) accepts this until part 3: a lane-tagged holder is proved like any other holder,
# and the tag proof is removed in part 3. The record names this hole. Cause: the lane's record has no cs-build:batch-runner.
hat_case("a lane-tagged cloud session that holds lease/batch-runner runs merge --role batch-runner, and is allowed (ruling 104b)",
         "allow", HAT_RUNNER_CMD, HB_HELD, transcript=HAT_LANE)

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
         HAT_STANDING_CMD, HS_OTHER, rule=ROLE_RULE)
# A standing holder's lease given back or lifted proves nothing: the record is released, so no holder is named in it.
hat_case("merge --role standing is refused after the coordinator lease is given back", "deny",
         HAT_STANDING_CMD, HS_GIVEN, rule=ROLE_RULE)
hat_case("merge --role standing is refused after the coordinator lease is lifted", "deny",
         HAT_STANDING_CMD, HS_LIFTED, rule=ROLE_RULE)
# The standing read fails closed: a remote that cannot be read proves no lease, as for the batch role.
hat_case("merge --role standing is refused when the remote cannot be read", "deny", HAT_STANDING_CMD, HB_MISSING, rule=ROLE_RULE)
# A set_session_tags call after the record voids the record, so a lease this session holds does not revive it.
hat_case("merge --role batch-runner is refused after a set_session_tags call, with the lease held", "deny",
         HAT_RUNNER_CMD, HB_HELD, rule=ROLE_RULE, transcript=HAT_TAGS_AFTER)
# A tag call with no get_session record before it: the tags sit on no record, so the lease alone must not prove the role.
hat_case("merge --role batch-runner is refused to a session tagged with no record, with the lease held", "deny",
         HAT_RUNNER_CMD, HB_HELD, rule=ROLE_RULE, transcript=HAT_TAGS_ONLY)
hat_case("merge 12 --confirm is refused to a session tagged with no record, with the lease held", "deny",
         HAT_CONFIRM, HB_HELD, rule=HAT_CONFIRM_RULE, transcript=HAT_TAGS_ONLY)
# A local session is judged by its own role file. The remote id alone does not make it a cloud session, so no lease is read.
hat_case("a local session with the remote id set is refused merge --role batch-runner, with the lease held", "deny",
         HAT_RUNNER_CMD, HB_HELD, rule=ROLE_RULE, env=ROLE_ENV)
hat_case("merge 12 --confirm is refused when another session holds lease/batch-runner", "deny",
         HAT_CONFIRM, HB_OTHER, rule=HAT_CONFIRM_RULE)
hat_case("merge 12 --confirm is refused when lease/batch-runner is free", "deny", HAT_CONFIRM, HB_FREE, rule=HAT_CONFIRM_RULE)
hat_case("merge 12 --confirm is refused when lease/batch-runner cannot be read", "deny",
         HAT_CONFIRM, HB_MISSING, rule=HAT_CONFIRM_RULE)
# Revoke (Sim Manager's pick 2): the merge tool's role file names batch-runner, so the guard reads the lease again at confirm.
# A give-back or a lift refuses that confirm, though the file says batch-runner.
hat_case("a cloud session that recorded batch-runner, then gave lease/batch-runner back, is refused merge 12 --confirm", "deny",
         HAT_CONFIRM, HB_GIVEN, rule=HAT_CONFIRM_RULE, config=HAT_ROLE_FILE)
hat_case("a cloud session that recorded batch-runner, then had lease/batch-runner lifted, is refused merge 12 --confirm", "deny",
         HAT_CONFIRM, HB_LIFTED, rule=HAT_CONFIRM_RULE, config=HAT_ROLE_FILE)
# The lease sits in repo o/x, the call acts in free o/r through -C. Judged at the hook's cwd, the held lease would prove it.
hat_case("merge 12 --confirm -C a free checkout is refused when the lease sits in another repo's checkout", "deny",
         MERGE_SHIM + " -C '" + HB_FREE + "' 12 --confirm --head " + LT_HEAD, HB_OTHER_REPO, rule=HAT_CONFIRM_RULE)
hat_case("merge 12 --confirm is refused after a set_session_tags call, with the lease held", "deny",
         HAT_CONFIRM, HB_HELD, rule=HAT_CONFIRM_RULE, transcript=HAT_TAGS_AFTER)
hat_case("a local session with the remote id and CS_SESSION_ROLE is refused merge 12 --confirm, with the lease held", "deny",
         HAT_CONFIRM, HB_HELD, rule=HAT_CONFIRM_RULE, env=dict(ROLE_ENV, CS_SESSION_ROLE="batch-runner"), config=LT_EMPTY)
# Picks 4 (Sim Manager, Dec 4, 2026): a batch-runner confirm reads lease/batch-runner only. A build that reads any hat lease in
# the checkout would allow this: the session holds lease/triage in o/r, and its tag proves batch-runner in o/a only.
hat_case("a batch runner whose tag names o/a is refused a confirm in o/r, where it holds only lease/triage", "deny",
         HAT_CONFIRM, LT_HELD_CLOUD, rule=HAT_CONFIRM_RULE, transcript=HAT_RUNNER_A)

# CONTROLS, allowed by the tag proof alone. A tag still proves the role with no lease, or with another session's lease.
hat_case("a cloud batch runner whose tag proves the role is allowed with no lease", "allow", HAT_RUNNER_CMD, HB_FREE,
         transcript=HAT_RUNNER_TAG)
hat_case("a cloud batch runner whose tag proves the role is allowed with another session's lease", "allow", HAT_RUNNER_CMD,
         HB_OTHER, transcript=HAT_RUNNER_TAG)
hat_case("a cloud batch runner whose cs-repo tag names the checkout is allowed to confirm with no lease", "allow",
         HAT_CONFIRM, HB_FREE, transcript=HAT_RUNNER_TAG)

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


def counted_git(repo, args, timeout, input=None):
    lease_starts.append(list(args))
    return real_git(repo, args, timeout, input=input)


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
    """The lease read's git starts on a holder's push. A holder with no tag and no role file starts at most LT_COST_BOUND,
    and the lease is read at all, so a zero count is not a push proved some other way. A push that the role file or the tag
    already proves starts no lease git process. Each push is allowed, so each count comes from an allowed push."""
    if _lt_git_version() < (2, 41):
        return SKIP, "git older than 2.41: the lease read's bound is stated for 2.41 or newer"
    local = {"CLAUDE_CODE_SESSION_ID": LT_SID}
    scenarios = (
        ("no tag and no role file, local holder", LT_HELD_SELF, LT_SID, LT_EMPTY, local, None, LT_COST_BOUND),
        ("no tag and no role file, cloud holder", LT_HELD_CLOUD, LT_CLOUD_HOLDER, LT_EMPTY, ROLE_ENV, LANE_TRANSCRIPT,
         LT_COST_BOUND),
        ("role file proves triage", LT_HELD_SELF, LT_SID, LT_TRIAGE, local, None, 0),
        ("tag proves triage", LT_HELD_CLOUD, LT_CLOUD_HOLDER, LT_EMPTY, ROLE_ENV, TRIAGE_TRANSCRIPT, 0),
    )
    return lt_cost_rows(tuple(row + (LT_PUSH,) for row in scenarios))


LOG_FAMILY[LT_COST_LABEL] = FAMILY
# LOG_CHECKS is first built in section 33355 and LOG_CHECKS_EXTRA in section 21304, both after this section, so a check
# here cannot join either. SKIP_ROWS is read once, after every section loads, and joins LOG_CHECKS: this check joins there.
SKIP_ROWS.append((LT_COST_LABEL, lt_cost_check))
FIXTURELESS_CHECKS.add(lt_cost_check)  # it builds only the clones it reads, through materialize

# The hat lease's git starts (decision lease), modelled on lt_cost_check: a cloud holder of lease/batch-runner with no tag starts
# at most LT_COST_BOUND lease git processes on `--role batch-runner` and on a `--confirm`, and a cs-build or cs-repo tag that
# proves the call starts none. Each call is allowed, so each count comes from an allowed call.
HAT_COST_LABEL = ("hat-lease cost: a cloud holder of lease/batch-runner starts at most 4 lease git processes on `--role batch-runner` "
                  "and on `--confirm`, and a tag that proves the call starts none")


def hat_cost_check():
    """The hat lease's git starts on a cloud batch-runner call. See HAT_COST_LABEL."""
    if _lt_git_version() < (2, 41):
        return SKIP, "git older than 2.41: the lease read's bound is stated for 2.41 or newer"
    return lt_cost_rows((
        ("--role batch-runner, lease held, no tag", HB_HELD, LT_CLOUD_HOLDER, LT_EMPTY, HAT_CLOUD_ENV, HAT_NO_RECORD,
         LT_COST_BOUND, HAT_RUNNER_CMD),
        ("--confirm, lease held, no cs-repo tag", HB_HELD, LT_CLOUD_HOLDER, LT_EMPTY, HAT_CLOUD_ENV, HAT_NO_RECORD,
         LT_COST_BOUND, HAT_CONFIRM),
        ("--role batch-runner, tag proves it", HB_HELD, LT_CLOUD_HOLDER, LT_EMPTY, HAT_CLOUD_ENV, HAT_RUNNER_TAG, 0,
         HAT_RUNNER_CMD),
        ("--confirm, cs-repo tag proves it", HB_HELD, LT_CLOUD_HOLDER, LT_EMPTY, HAT_CLOUD_ENV, HAT_RUNNER_TAG, 0,
         HAT_CONFIRM),
    ))


LOG_FAMILY[HAT_COST_LABEL] = FAMILY
SKIP_ROWS.append((HAT_COST_LABEL, hat_cost_check))
FIXTURELESS_CHECKS.add(hat_cost_check)  # it builds only the clones it reads, through materialize

FAMILY = _LT_PREV_FAMILY
