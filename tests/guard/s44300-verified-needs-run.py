# section 44300
FAMILY = "verified-needs-run"  # a commit's `Verified:` line cannot claim a check the session's record says did not pass (rule verified-needs-run)

# A `git commit` whose message holds a `Verified:` line that names a command is refused when the transcript of the caller
# shows that command refused or still running, or failed while the line claims a pass. Everything the record cannot prove
# passes. The records come from the shared builders (role_use, role_result, role_result_block, role_said), each stamped
# with the folder it ran in, as a real transcript line is.
VN_RULE = "verified-needs-run"
VN_DIR = os.path.join(ROOT, "verified-needs-run")
VN_CWD = os.path.join(VN_DIR, "work")  # the commit's folder, and the folder each record ran in unless a case says
VN_PKG_A = os.path.join(VN_DIR, "pkg-a")
VN_PKG_B = os.path.join(VN_DIR, "pkg-b")
VN_MSG = os.path.join(VN_DIR, "message.txt")  # a message file that claims `python3 check_a.py -> pass`
VN_SPACED = os.path.join(VN_DIR, "a folder", "commit message.txt")  # the same text, at a path with a space
VN_LOG = os.path.join(VN_DIR, "absent.log")  # the file the tail ahead of a commit names
VN_A = "python3 check_a.py"
VN_B = "python3 check_b.py"
VN_PASS = VN_A + " -> pass"
VN_REFUSED = "was refused, so it never ran"  # the state words of each answer text
VN_RUNNING = "still runs in the background, so it has no verdict yet"
VN_FAILED = "failed, while the line says it passed"
VN_AGENT = "a1b2c3d4e5f6a7b8c"  # the 17 hex characters of an agent_id
VN_UNREADABLE = "verified-needs-run check unknown: transcript unreadable"
VN_TURNS = {}  # transcript path -> its lines


def vn_in(folder, lines):
    return [json.dumps(dict(json.loads(line), cwd=folder)) for line in lines]


def vn_ran(tool_id, command, text="ok", folder=VN_CWD):
    """A call that ran to its end and passed."""
    return vn_in(folder, [role_use(tool_id, "Bash", {"command": command}), role_result(tool_id, text)])


def vn_refused(tool_id, command, folder=VN_CWD, hook="PreToolUse"):
    """A call a hook refused. With `hook` PostToolUse the command ran, and the hook only spoke after it."""
    return vn_in(folder, [role_use(tool_id, "Bash", {"command": command}), role_result_block(
        tool_id, is_error=True, content="%s:Bash hook error: some-rule: Rule (Git): not this way." % hook)])


def vn_failed(tool_id, command, folder=VN_CWD):
    return vn_in(folder, [role_use(tool_id, "Bash", {"command": command}),
                          role_result_block(tool_id, is_error=True, content="Exit code 1\nAssertionError: nope")])


def vn_out(job):
    return "/tmp/vn-tasks/%s.output" % job


def vn_bg(tool_id, command, job):
    """A background start, with no end."""
    return vn_in(VN_CWD, [
        role_use(tool_id, "Bash", {"command": command, "run_in_background": True}),
        role_result(tool_id, "Command running in background with ID: %s. Output is being written to: %s. You will be "
                    "notified when it completes." % (job, vn_out(job)), {"backgroundTaskId": job})])


def vn_notice(job, status, form="user"):
    """The end notice of a background job, in each form a transcript holds it."""
    text = ("<task-notification>\n<task-id>%s</task-id>\n<output-file>%s</output-file>\n<status>%s</status>\n"
            "<summary>Background command ended</summary>\n</task-notification>" % (job, vn_out(job), status))
    record = {"user": {"type": "user", "message": {"role": "user", "content": text}},
              "attachment": {"type": "attachment", "attachment": {"type": "queued_command", "prompt": text}},
              "queue": {"type": "queue-operation", "operation": "enqueue", "content": text}}[form]
    return [json.dumps(dict(record, cwd=VN_CWD))]


def vn_path(key):
    return os.path.join(VN_DIR, "t", re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-") + ".jsonl")


def vn_turns(path, lines):
    VN_TURNS[path] = vn_in(VN_CWD, [role_said("Commit the work.")]) + list(lines)


def vn_commit(*lines):
    """A commit with one -m per line."""
    return VCS + ' commit -m "add the work"' + "".join(' -m "%s"' % line for line in lines)


def vn_heredoc(head, line):
    return head + " <<'EOF'\nadd the work\n\n" + line + "\nEOF"


def vn_add(name, expected, lines, claim=VN_PASS, command=None, cwd=VN_CWD, path=None, **more):
    """A commit judged against the transcript `lines`. `command` replaces the whole call; None is a -m commit whose
    Verified line holds `claim`. `lines` None leaves the transcript at `path` to another writer, or unwritten."""
    path = path or vn_path(name)
    if lines is not None:
        vn_turns(path, lines)
    add("verified-needs-run: " + name, expected, rule=VN_RULE if expected == "deny" else None, tool="Bash", cwd=cwd,
        transcript=path, command=vn_commit("Verified: " + claim) if command is None else command, **more)


def vn_refuse(name, lines, state, named=VN_A, **more):
    vn_add(name, "deny", lines, carries=("this commit's Verified line names `%s`" % named, state), **more)


def vn_allow(name, lines, **more):
    vn_add(name, "allow", lines, silent=True, **more)


VN_R = vn_refused("r1", VN_A)  # the check was refused: it never ran
VN_F = vn_failed("f1", VN_A)
VN_P = vn_ran("p1", VN_A)
VN_BG = vn_bg("g1", VN_A, "job1")

# REFUSED: the check was refused. Each way the message reaches git.
vn_refuse("a refused check, then the commit with -m", VN_R, VN_REFUSED)
vn_refuse("a refused check, then -F - with a heredoc", VN_R, VN_REFUSED,
          command=vn_heredoc(VCS + " commit -F -", "Verified: " + VN_PASS))
vn_refuse("a refused check, then -m with a heredoc substitution", VN_R, VN_REFUSED,
          command=VCS + " commit -m \"$(cat <<'EOF'\nadd the work\n\nVerified: " + VN_PASS + "\nEOF\n)\"")
vn_refuse("a refused check, then -F with a message file", VN_R, VN_REFUSED, command=VCS + " commit -F " + VN_MSG)
vn_refuse("a refused check, then --file at a path with a space", VN_R, VN_REFUSED,
          command=VCS + ' commit --file="%s"' % VN_SPACED)
# The commit's own tool_use is in the transcript with no result yet, and its command text names the check. It is skipped.
_own = vn_commit("Verified: " + VN_PASS)
vn_turns(vn_path("own call"), VN_R + vn_in(VN_CWD, [role_use("c1", "Bash", {"command": _own})]))
add("verified-needs-run: the commit's own pending call does not clear the refusal", "deny", rule=VN_RULE,
    carries=VN_REFUSED, cwd=VN_CWD, transcript=vn_path("own call"),
    raw=json.dumps({"tool_name": "Bash", "tool_input": {"command": _own}, "cwd": VN_CWD, "tool_use_id": "c1",
                    "transcript_path": vn_path("own call")}))
vn_refuse("a refused check whose line claims a fail", VN_R, VN_REFUSED, claim=VN_A + " -> FAIL, 9 expected reds")
vn_refuse("a; b -> PASS where only b was refused", VN_P + vn_refused("r2", VN_B), VN_REFUSED, named=VN_B,
          claim=VN_A + " -> pass; " + VN_B + " -> pass", lacks="`%s`" % VN_A)
vn_refuse("a comma list of recorded runs where one was refused", VN_P + vn_refused("r2", VN_B), VN_REFUSED, named=VN_B,
          claim=VN_A + ", " + VN_B + " -> pass")
vn_refuse("a later result that names the file with no verdict word clears nothing",
          VN_R + vn_ran("l1", "ls", "check_a.py\nnotes.txt"), VN_REFUSED)
vn_refuse("a later refused call that names the check clears nothing", VN_R + vn_refused("r2", "cat check_a.py"),
          VN_REFUSED)

# REFUSED: the check failed last, and the line claims a pass.
vn_refuse("a failed last run, and the line says pass", VN_F, VN_FAILED)
vn_refuse("a pass, then a fail, and the line says pass", VN_P + VN_F, VN_FAILED)
vn_refuse("a failed run behind verdict and a redirect, claimed bare", vn_failed("f1", "verdict " + VN_A + " 2>&1"),
          VN_FAILED)
vn_refuse("a failed run behind a cd and compile-queue run",
          vn_failed("f1", "cd %s && compile-queue run -- %s" % (VN_CWD, VN_A)), VN_FAILED)
vn_refuse("a failed run, and the line says 12 passed", VN_F, VN_FAILED, claim=VN_A + " -> 12 passed")
vn_refuse("a failed run, and the line says 56 of 56 pass", VN_F, VN_FAILED, claim=VN_A + " -> 56 of 56 pass")
vn_refuse("a failed run, and the line says green", VN_F, VN_FAILED, claim=VN_A + " -> green")
vn_refuse("a failed run, then a refused rerun: the failed end still stands", VN_F + vn_refused("r2", VN_A), VN_FAILED)
vn_refuse("npm test failed in the commit's own package", vn_failed("f1", "npm test", folder=VN_PKG_A), VN_FAILED,
          named="npm test", claim="npm test -> pass", cwd=VN_PKG_A)
vn_refuse("a background sole check whose notice says failed", VN_BG + vn_notice("job1", "failed"), VN_FAILED)

# REFUSED: the check still runs.
vn_refuse("a background run with no end notice", VN_BG, VN_RUNNING)
vn_refuse("a background run with no end notice, and the line says fail", VN_BG, VN_RUNNING, claim=VN_A + " -> FAIL")
vn_refuse("cheap lints -> PASS while cheap-lints --diff runs, with tail | cut ahead of the commit",
          vn_bg("g1", "~/.claude/bin/cheap-lints --diff origin/main", "job2"), VN_RUNNING, named="cheap lints",
          command="tail -n 3 %s | cut -c1-80; %s" % (VN_LOG, vn_commit("Verified: cheap lints -> PASS")))

# ALLOWED: the run passed, or a later act clears the state.
vn_allow("a passing run", VN_P)
vn_allow("refused, then passed", VN_R + VN_P)
vn_allow("failed, then passed", VN_F + VN_P)
vn_allow("a bare run refused, then run through compile-queue", VN_R + vn_ran("p1", "compile-queue run -- " + VN_A))
vn_allow("a refusal, then the check under timeout", VN_R + vn_ran("p1", "timeout 600 " + VN_A))
vn_allow("npm run check:records refused, then run another way",
         vn_refused("r1", "npm run check:records") + vn_ran("p1", "bash -c 'npm run check:records'"),
         claim="npm run check:records -> pass")
vn_allow("a wrapper script's result names the refused file with a verdict",
         VN_R + vn_ran("w1", "bash run_all.sh", "check_a.py: PASS"))
vn_allow("a passing run, then a check && commit refused", VN_P + vn_refused("r2", VN_A + " && " + vn_commit("x")))
vn_allow("a PostToolUse hook error, where the command ran", vn_refused("r1", VN_A, hook="PostToolUse"))
vn_allow("refused here, run by an agent whose report names it with PASS",
         VN_R + vn_in(VN_CWD, [role_use("s1", "Agent", {"prompt": "Run the check."}),
                               role_result("s1", "check_a.py: PASS")]))
for _form in ("user", "attachment", "queue"):
    vn_allow("a background run with a completed notice as a %s record" % _form,
             VN_BG + vn_notice("job1", "completed", _form))
vn_allow("a foreground call with no result yet",
         vn_in(VN_CWD, [role_use("m1", "Bash", {"command": VN_A})]))
vn_allow("an empty transcript", [], path=os.path.join(VN_DIR, "empty.jsonl"))

# ALLOWED: a true line about a check that gave no verdict.
for _word in ("refused", "not run", "still running", "run after this commit", "unknown"):
    vn_allow("a refused check, and the line says " + _word, VN_R, claim=VN_A + " -> " + _word)
    vn_allow("a running check, and the line says " + _word, VN_BG, claim=VN_A + " -> " + _word)

# ALLOWED: the failure is not the check's, or the line is honest about it.
vn_allow("a failed run, and the line says FAIL", VN_F, claim=VN_A + " -> FAIL, 9 expected reds")
vn_allow("a failed run, and the line says 55 of 56 pass", VN_F, claim=VN_A + " -> 55 of 56 pass")
vn_allow("check | grep that matches nothing", vn_failed("f1", VN_A + " | grep FAIL"))
vn_allow("check && commit, where git exits 1", vn_failed("f1", VN_A + " && " + vn_commit("x")))
vn_allow("a background check | grep whose notice says failed",
         vn_bg("g1", VN_A + " | grep FAIL", "job3") + vn_notice("job3", "failed"))
vn_allow("npm test failed in another package",
         vn_ran("p1", "cd %s && npm test" % VN_PKG_A) + vn_failed("f1", "cd %s && npm test" % VN_PKG_B),
         claim="npm test -> pass", cwd=VN_PKG_A)
vn_allow("the check failed in a base checkout beside this one",
         vn_ran("p1", VN_A) + vn_failed("f1", "cd %s && %s" % (VN_PKG_B, VN_A)))

# ALLOWED: the line names something the record cannot judge.
vn_allow("Verified: none with a reason", VN_R, claim="none: " + VN_A + " was refused")
vn_allow("a CI run id", VN_R, claim="CI run 30123456789 -> green")
vn_allow("a command the record does not hold", VN_R, claim=VN_B + " -> pass")
vn_allow("the record holds the check with fewer arguments", VN_R, claim=VN_A + " --fast -> pass")
vn_allow("the record holds the check with more arguments", vn_refused("r1", VN_A + " --fast"))
vn_allow("another GUARD_FAMILY", vn_refused("r1", "env GUARD_FAMILY=kill python3 check_g.py"),
         claim="env GUARD_FAMILY=merge python3 check_g.py -> pass")
vn_allow("a red run against an old commit is not the check", vn_refused("r1", "~/.claude/bin/red-run abc1234 -- " + VN_A))
vn_allow("a file and a phrase after a comma", VN_R, claim="check_a.py, the six red cases -> PASS")
vn_allow("a; b -> PASS where only the clause with no arrow was refused", VN_R + vn_ran("p2", VN_B),
         claim=VN_A + "; " + VN_B + " -> pass")
vn_allow("a quoted arrow", vn_ran("p1", 'grep -c "->" check_a.py'),
         command=vn_heredoc(VCS + " commit -F -", 'Verified: grep -c "->" check_a.py -> pass'))

# ALLOWED: no claim to judge, or a message that cannot be read.
vn_allow("a commit with no Verified line", VN_R, command=vn_commit("Case: none"))
vn_allow("-F names a file this same call writes", VN_R,
         command="printf 'Verified: %s' > %s && %s commit -F %s" % (VN_PASS, VN_MSG, VCS, VN_MSG))
vn_allow("an echo that quotes a commit", VN_R,
         command="echo '%s commit -m \"Verified: %s\"'" % (VCS, VN_PASS))
vn_allow("a passing run, then --file at a path with a space", VN_P, command=VCS + ' commit --file="%s"' % VN_SPACED)

# An agent's call is judged on the agent's own transcript, in the plain folder or a Workflow run's.
for _label, _sub in (("an agent", ("subagents",)), ("a Workflow agent", ("subagents", "workflows", "wf_a"))):
    for _refused_in, _name in (("agent", "%s's refused check, though the parent ran it"),
                               ("parent", "%s's passing run, though the parent's was refused")):
        _name = _name % _label
        _parent = vn_path(_name)
        _own_file = os.path.join(_parent[:-len(".jsonl")], *_sub, "agent-%s.jsonl" % VN_AGENT)
        vn_turns(_parent, VN_P if _refused_in == "agent" else VN_R)
        vn_turns(_own_file, VN_R if _refused_in == "agent" else VN_P)
        if _refused_in == "agent":
            vn_refuse(_name, None, VN_REFUSED, path=_parent, agent_id=VN_AGENT)
        else:
            vn_allow(_name, None, path=_parent, agent_id=VN_AGENT)

# A transcript that cannot be read allows the commit, with one stderr line.
VN_MISSING = os.path.join(VN_DIR, "missing.jsonl")  # never written
VN_BINARY = os.path.join(VN_DIR, "binary.jsonl")  # bytes that are not UTF-8
for _label, _path in (("a missing transcript", VN_MISSING), ("a transcript that is not UTF-8", VN_BINARY)):
    vn_add(_label + " allows with one stderr line", "allow", None, path=_path, stderr_carries=VN_UNREADABLE)


def write_vn():
    for folder in (VN_CWD, VN_PKG_A, VN_PKG_B, os.path.dirname(VN_SPACED), os.path.join(VN_DIR, "t")):
        os.makedirs(folder, exist_ok=True)
    for path in (VN_MSG, VN_SPACED):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("add the work\n\nVerified: " + VN_PASS + "\n")
    with open(VN_BINARY, "wb") as handle:
        handle.write(b"\xff\xfe\x00 not text\n")
    for path, lines in VN_TURNS.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("".join(line + "\n" for line in lines))


lazy_fixture([VN_DIR, VN_MSG, VN_SPACED, VN_BINARY] + list(VN_TURNS), write_vn)


# The cost: a guard start under an audit hook, which records each open, each process start and each file opened to write.
VN_AUDIT = r"""
import os, runpy, sys
log, script = os.open(sys.argv[1], os.O_WRONLY | os.O_APPEND | os.O_CREAT), sys.argv[2]
def hook(event, args):
    if event == "open" and isinstance(args[0], str):
        writes = isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)
        os.write(log, ("%s\t%s\n" % ("write" if writes else "read", args[0])).encode())
    elif event in ("subprocess.Popen", "os.system", "os.posix_spawn"):
        os.write(log, b"start\t-\n")
sys.argv = [script]
sys.path.insert(0, os.path.dirname(script))
sys.addaudithook(hook)
runpy.run_path(script, run_name="__main__")
"""


def vn_cost_of(message_line):
    """(transcript opens, process starts, files opened to write) of one guard run on a commit holding `message_line`."""
    materialize(VN_DIR)
    transcript = vn_path("a passing run")
    log = os.path.join(VN_DIR, "audit-%d.log" % len(message_line))
    env = dict(os.environ, CLAUDE_CONFIG_DIR=CFG, CLAUDE_GUARD_ROOT_PID=str(os.getpid()))
    for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_PROJECT_DIR",
                 "CLAUDE_SCRATCHPAD_BASE", "CLAUDE_CODE_REMOTE"):
        env.pop(name, None)
    payload = {"tool_name": "Bash", "tool_input": {"command": vn_commit(message_line)}, "cwd": VN_CWD,
               "transcript_path": transcript}
    subprocess.run([sys.executable, "-c", VN_AUDIT, log, guard_start()[-1]], input=json.dumps(payload),
                   capture_output=True, text=True, env=env, timeout=120)
    with open(log, encoding="utf-8") as handle:
        events = [line.rstrip("\n").split("\t", 1) for line in handle]
    opens = sum(1 for kind, path in events if path == transcript)
    starts = sum(1 for kind, _ in events if kind == "start")
    writes = sorted(re.sub(r"\d+", "N", path) for kind, path in events if kind == "write" and ".pyc" not in path)
    return opens, starts, writes


def vn_cost_check():
    plain = vn_cost_of("Case: none")
    claimed = vn_cost_of("Verified: " + VN_PASS)
    if plain[0] != 0:
        return False, "a commit with no claim opened the transcript %d times, want 0" % plain[0]
    if claimed[0] != 1:
        return False, "a commit with a claim opened the transcript %d times, want 1" % claimed[0]
    if claimed[1] != plain[1]:
        return False, "the claim started processes: %d, against %d with no claim" % (claimed[1], plain[1])
    if claimed[2] != plain[2]:
        return False, "the claim changed the files written: %r" % sorted(set(claimed[2]) ^ set(plain[2]))
    return True, "a claim costs one transcript open, with no process start and no file written"


VN_COST_LABEL = "verified-needs-run: a claim costs one transcript open, with no process start and no file written"
LOG_FAMILY[VN_COST_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((VN_COST_LABEL, vn_cost_check),)
