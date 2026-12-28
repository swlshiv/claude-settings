# section 44401
FAMILY = "verdict-claim-needs-run"  # a commit's passing `Verified:` line needs its command's latest run to have passed
# The commit side of rule verdict-claim-needs-run (a commit whose proof line names a
# refused, failed or still running check is stopped). Only a `Verified:` verdict that opens with a pass word is judged. The
# command it names is matched, less wrappers, a leading `cd x &&`, pipes, redirects and the runner word, with its
# `VAR=x` assignments kept, against the
# session's shell calls (an agent's own transcript), and the latest match decides. No match allows. Each payload is the
# whole PreToolUse payload, and each transcript ends with the commit's own call, which has no result yet, as the harness
# has it. The record builders (role_said, role_use, role_result) are the shared ones; vc_guard_run is section 43896's.
PL_RULE = "verdict-claim-needs-run"
PL_REPO = os.path.join(ROOT, "proof-line-repo")  # a real checkout that holds the message file of the `-F file` cases
PL_TDIR = os.path.join(ROOT, "proof-line-transcripts")
PL_AGENT = "a1b2c3proofline"
PL_CHECK = "python3 lint/x.py"
PL_NOW = "toolu_plcommit"  # the id of the commit call under judgement
PL_MESSAGE_FILE = "commit-message.txt"
PL_PASS_LINE = "Verified: %s -> PASS" % PL_CHECK
PL_TRANSCRIPTS = {}  # file path -> its lines; written by one lazy fixture


def pl_write_transcripts():
    for path, lines in PL_TRANSCRIPTS.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("".join(line + "\n" for line in lines))


lazy_fixture([PL_TDIR], pl_write_transcripts)
lazy_fixture([PL_REPO], lambda: make_repo(PL_REPO, {PL_MESSAGE_FILE: "Subject\n\n" + PL_PASS_LINE + "\n"}))


def pl_call(command, result="ok", error=False, tool="Bash", background=False, extra=None):
    """One shell call of the transcript and its result. `result` None leaves the call with no result."""
    pl_call.count = getattr(pl_call, "count", 0) + 1
    use = "toolu_pl%d" % pl_call.count
    args = {"command": command}
    if background:
        args["run_in_background"] = True
    lines = [role_use(use, tool, args)]
    if result is not None:
        lines.append(role_result(use, result, tool_use_result=extra, is_error=error))
    return lines


def pl_passed(command=PL_CHECK):
    return pl_call(command, "PASS")


def pl_failed(command=PL_CHECK):
    return pl_call(command, "Exit code 1\nFAIL: 1 case", error=True)


def pl_hook_refused(command=PL_CHECK, tool="Bash"):
    return pl_call(command, "PreToolUse:%s hook error: some-rule: refused. Remedy: fix it." % tool, error=True, tool=tool)


def pl_running(command=PL_CHECK, task="bplrun1", asked=True):
    """A call that started in the background: asked for, or moved there by the harness (`asked` False)."""
    return pl_call(command, "Command running in background with ID: %s. You will be notified when it completes." % task,
                   background=asked, extra={"stdout": "", "stderr": "", "backgroundTaskId": task})


PL_MOVED = (  # the harness's two texts for a call it moved to the background
    ("timeout", "Command did not complete within its 120s timeout and was moved to the background (ID: %s). "
                "Output is being written to: /tmp/out. You will be notified when it finishes."),
    ("moved", "Command was moved to the background (ID: %s) after running for 180s. Output is being written to: "
              "/tmp/out. You will be notified when it completes. It is running now."))


def pl_moved(command=PL_CHECK, form="timeout", task="bplrun1", tool="Bash"):
    """A moved call as an agent's transcript often records it: the text alone, with no `toolUseResult`."""
    return pl_call(command, dict(PL_MOVED)[form] % task, tool=tool)


def pl_notice(form, code=0, task="bplrun1"):
    """The harness's notice that background job `task` ended, in one of the three record forms it takes."""
    status = "completed" if code == 0 else "failed"
    summary = ('Background command "x" completed (exit code 0)' if code == 0
               else 'Background command "x" failed with exit code %d' % code)
    text = ("<task-notification>\n<task-id>%s</task-id>\n<status>%s</status>\n<summary>%s</summary>\n"
            "</task-notification>" % (task, status, summary))
    if form == "queue":
        return [json.dumps({"type": "queue-operation", "operation": "enqueue", "content": text})]
    if form == "attachment":
        return [json.dumps({"type": "attachment", "attachment": {"type": "queued_command", "prompt": text}})]
    return [role_said(text)]


def pl_commit_command(*lines):
    """A commit whose second paragraph holds `lines`."""
    return 'git commit -m "Subject" -m "%s"' % "\n".join(lines)


def pl_case(name, records, command=None, expected="deny", line=PL_PASS_LINE, tool="Bash", agent=None,
            own=True, transcript=True, agent_records=None):
    """Register one commit. `records` are the main transcript's calls; `agent` makes the payload an agent's, whose own
    transcript holds `agent_records` (None writes no file). `own` ends the judged transcript with the commit call."""
    command = command or pl_commit_command(line)
    label = "verdict-claim-commit: " + name
    path = os.path.join(PL_TDIR, "%03d.jsonl" % (len(PL_TRANSCRIPTS) + 1))
    mine = [role_use(PL_NOW, tool, {"command": command})] if own else []
    PL_TRANSCRIPTS[path] = [role_said("Fix it.")] + list(records) + ([] if agent else mine)
    if agent and agent_records is not None:
        rows = [json.loads(row) for row in list(agent_records) + mine]
        PL_TRANSCRIPTS[own_session_path(path, agent)] = [
            json.dumps(dict(row, isSidechain=True, agentId=agent)) for row in rows]
    body = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_use_id": PL_NOW, "cwd": PL_REPO,
            "tool_input": {"command": command}}
    if transcript:
        body["transcript_path"] = path
    if agent:
        body["agent_id"] = agent
    add(label, expected, rule=PL_RULE if expected == "deny" else None, tool=tool, raw=json.dumps(body),
        silent=expected == "allow")


def own_session_path(path, agent):
    import own_session
    return own_session.agent_transcript_path(path, agent)


def pl_allow(name, records, **kw):
    pl_case(name, records, expected="allow", **kw)


# The debt's Retire pair (act-beside-its-refused-check): refused behind a refused run, and allowed once a pass is there.
pl_case("a PASS line whose only run was refused by a hook is refused", pl_hook_refused())
pl_allow("the same commit passes once the check has run and passed", pl_hook_refused() + pl_passed())

# REFUSED: the latest matching run did not pass.
pl_case("a run with no result yet, the check sent beside its commit", pl_call(PL_CHECK, result=None))
pl_case("a failed run of the one command", pl_failed())
pl_case("a failure after an earlier pass decides", pl_passed() + pl_failed())
pl_case("a failed run in an earlier turn still decides", pl_failed() + [role_said("Now commit.")])
pl_case("a failed run behind a leading cd is still the call's one command", pl_failed("cd /repo && " + PL_CHECK))
pl_case("a permission refusal, beside another command",
        pl_call(PL_CHECK + " && ls", "Permission to use Bash with command %s has been denied." % PL_CHECK, error=True))
pl_case("an auto mode denial, beside another command",
        pl_call(PL_CHECK + " && ls", "Permission for this action was denied by the Claude Code auto mode classifier.",
                error=True))
pl_case("the user's rejection, beside another command",
        pl_call(PL_CHECK + "; ls", "The user doesn't want to proceed with this tool use. The tool use was rejected.",
                error=True))
pl_case("a hook refusal of a chain that holds the check", pl_hook_refused(PL_CHECK + " && git status"))
pl_case("a refused PowerShell run", pl_hook_refused(tool="PowerShell"))
pl_case("a background run with no completion seen", pl_running())
pl_case("a run the harness moved to the background, with no completion", pl_running(asked=False))
pl_case("a background run that ended failed", pl_running() + pl_notice("attachment", code=1))
pl_case("a background run whose only notice is another job's", pl_running() + pl_notice("queue", task="bother9"))

# ALLOWED: a background run that is seen to end with exit 0, in each record form.
for _form in ("queue", "attachment", "said"):
    pl_allow("a background run with its completion as a %s record" % _form, pl_running() + pl_notice(_form))

# A moved run known only by its result text: refused until it is seen to end with exit 0, or a rerun passes.
for _form, _ in PL_MOVED:
    pl_case("a run with only the %r moved text has not passed" % _form, pl_moved(form=_form))
    pl_allow("a run with only the %r moved text, then its completion notice" % _form,
             pl_moved(form=_form) + pl_notice("attachment"))
    pl_allow("a run with only the %r moved text, then a passing rerun" % _form, pl_moved(form=_form) + pl_passed())
    pl_case("an agent's run with only the %r moved text has not passed" % _form, [], agent=PL_AGENT,
            agent_records=pl_moved(form=_form))
    pl_allow("an agent's run with only the %r moved text, then its completion notice" % _form, [], agent=PL_AGENT,
             agent_records=pl_moved(form=_form) + pl_notice("queue"))
pl_case("a moved PowerShell run has not passed", pl_moved(tool="PowerShell"))
pl_case("a moved run that ended failed", pl_moved() + pl_notice("attachment", code=1))
pl_case("a moved run whose only notice is another job's", pl_moved() + pl_notice("queue", task="bother9"))
pl_case("a failed run, then a rerun by another spelling that is moved, stays refused",
        pl_failed() + pl_moved('bash -c "%s"' % PL_CHECK))
pl_allow("a failed run, then a moved rerun by another spelling that ends with exit 0",
         pl_failed() + pl_moved('bash -c "%s"' % PL_CHECK) + pl_notice("said"))
_QUOTE = PL_MOVED[0][1] % "bquoted1"
pl_allow("a passing run whose output quotes the moved text", pl_call(PL_CHECK, "PASS\n%s\n12 cases" % _QUOTE))
pl_allow("a finished run by its toolUseResult, whose output ends with the moved text",
         pl_call(PL_CHECK, "PASS\n" + _QUOTE, extra={"stdout": "PASS\n" + _QUOTE, "stderr": "", "interrupted": False}))
# A moved call that printed first: the harness puts its text after the output, with no `toolUseResult`.
for _form, _text in PL_MOVED + (("running", "Command running in background with ID: %s."),):
    _printed = "collected 12 cases\n" + _text % "bplrun1"
    pl_case("a run that printed, then the %r moved text, has not passed" % _form, pl_call(PL_CHECK, _printed))
    pl_case("an agent's run that printed, then the %r moved text, has not passed" % _form, [], agent=PL_AGENT,
            agent_records=pl_call(PL_CHECK, _printed))
pl_allow("a moved run of another check leaves the passed one", pl_passed() + pl_moved("python3 lint/y.py"))

# The pass words, each in any case, each behind a refused run.
for _verdict in ("pass", "passed", "passes", "ok", "OK", "green", "Green, 12 cases", "exit 0", "Exited 0", "PASS (3 cases)"):
    pl_case("the verdict %r claims a pass" % _verdict, pl_hook_refused(), line="Verified: %s -> %s" % (PL_CHECK, _verdict))
for _name, _line in (
        ("FAIL", "Verified: %s -> FAIL" % PL_CHECK),
        ("a red-run count", "Verified: %s -> 4 failed, as expected before the build" % PL_CHECK),
        ("a prose verdict", "Verified: %s -> the new rows are red on main" % PL_CHECK),
        ("exit 1", "Verified: %s -> exit 1, as expected" % PL_CHECK),
        ("a none line", "Verified: none: %s could not run here -> PASS is not claimed" % PL_CHECK),
        ("no Verified line", "Red-run: %s -> 4 failed on 1234567" % PL_CHECK)):
    pl_allow("%s is never refused" % _name, pl_hook_refused(), line=_line)

# REFUSED: the named command matches the run through wrappers, a cd, a pipe, a redirect and the runner word.
for _ran in ("verdict " + PL_CHECK, "~/.claude/bin/verdict " + PL_CHECK, "compile-queue run -- " + PL_CHECK,
             "compile-queue run " + PL_CHECK,
             "cd /repo && " + PL_CHECK, PL_CHECK + " 2>&1 | tail -5", PL_CHECK + " > out.log", "lint/x.py"):
    pl_case("a refused run written %r matches the line" % _ran, pl_hook_refused(_ran))
for _ran in ("env MODE=full " + PL_CHECK, "MODE=full " + PL_CHECK, "compile-queue run -- env MODE=full " + PL_CHECK):
    pl_case("a refused run written %r matches a line with the same assignment" % _ran, pl_hook_refused(_ran),
            line="Verified: MODE=full %s -> PASS" % PL_CHECK)
pl_case("a line that names the bare script matches the runner's run", pl_hook_refused(), line="Verified: lint/x.py -> PASS")
pl_case("a wrapped line matches the bare run", pl_hook_refused(),
        line="Verified: compile-queue run -- verdict %s -> PASS" % PL_CHECK)
for _runner in ("bash t.sh", "sh t.sh", "node t.js"):
    pl_case("the runner word of %r is dropped" % _runner, pl_hook_refused(_runner),
            line="Verified: %s -> PASS" % _runner.split()[1])
pl_case("the first of two named commands was refused", pl_hook_refused() + pl_passed("python3 lint/y.py"),
        line="Verified: %s; python3 lint/y.py -> PASS" % PL_CHECK)
pl_case("the second of two named commands failed", pl_passed() + pl_failed("python3 lint/y.py"),
        line="Verified: %s; python3 lint/y.py -> PASS" % PL_CHECK)

# REFUSED: the message forms the commit reader takes.
pl_case("a heredoc message with a lone apostrophe", pl_hook_refused(),
        command="git commit -m \"$(cat <<'EOF'\nSubject\n\nIt wasn't # a /* comment.\n\n%s\nEOF\n)\"" % PL_PASS_LINE)
pl_case("-F - with a heredoc", pl_hook_refused(),
        command="git commit -F - <<'EOF'\nSubject\n\n%s\nEOF" % PL_PASS_LINE)
pl_case("-F with a message file", pl_hook_refused(), command="git commit -F " + PL_MESSAGE_FILE)
pl_case("a transcript that does not yet hold the commit call", pl_hook_refused(), own=False)

# ALLOWED: no matching run, a run that passed, and a failure that cannot be pinned on the check.
pl_allow("a passing run", pl_passed())
pl_allow("no run of the command at all", [])
pl_allow("a later pass clears an earlier failure", pl_failed() + pl_passed())
# A later successful call whose text names the script, outside a read, clears the failure, however it is written.
for _ran in ("~/.claude/bin/red-run HEAD -- " + PL_CHECK, "cd lint && python3 x.py", 'bash -c "%s"' % PL_CHECK,
             "(cd /r && %s)" % PL_CHECK, "python3 -X utf8 lint/x.py", 'python3 "$PWD/lint/x.py"',
             "python3 ~/claude-settings/lint/x.py", "verdict --tail 5 " + PL_CHECK,
             "out=$(%s); echo $out" % PL_CHECK):
    pl_allow("a later successful %r clears the failure" % _ran, pl_failed() + pl_passed(_ran))
for _ran in ("cat lint/x.py", "head lint/x.py", "grep main lint/x.py", "python3 -m py_compile lint/x.py"):
    pl_case("a later successful %r only reads the script and clears nothing" % _ran, pl_failed() + pl_passed(_ran))
pl_case("a later errored call that names the script clears nothing", pl_failed() + pl_failed('bash -c "%s"' % PL_CHECK))
pl_case("a later pass under an assignment the line does not name clears nothing",
        pl_failed() + pl_passed("MODE=full " + PL_CHECK))

# A proof command that is a bare name matches runs of that name at any path.
_BARE_LINE = "Verified: cheap-lints -> PASS"
_BARE_PATH = "~/.claude/bin/cheap-lints"
pl_case("a bare name matches a failed run of it by path", pl_failed(_BARE_PATH), line=_BARE_LINE)
pl_case("a bare name matches a refused verdict run of it by path", pl_hook_refused("verdict " + _BARE_PATH),
        line=_BARE_LINE)
pl_allow("a later pass by path clears a bare name's failure", pl_failed("cheap-lints") + pl_passed(_BARE_PATH),
         line=_BARE_LINE)

# A module run is the same check with a flag added or by the module's own command; another module's pass is not.
for _first, _second in (("python3 -m pytest tests/a.py", "python3 -m pytest -q tests/a.py"),
                        ("python3 -m pytest tests/a.py", "pytest tests/a.py"),
                        ("python3 -m unittest tests.test_a", "python3 -m unittest -v tests.test_a")):
    pl_allow("a failed %r, then a passing %r, clears the failure" % (_first, _second),
             pl_failed(_first) + pl_passed(_second), line="Verified: %s -> passed" % _first)
for _first, _second in (("python3 -m pytest tests/a.py", "python3 -m pytest tests/b.py"),
                        ("python3 -m unittest tests.test_a", "python3 -m unittest tests.test_b")):
    pl_case("a later pass of %r does not clear a failed %r" % (_second, _first),
            pl_failed(_first) + pl_passed(_second), line="Verified: %s -> passed" % _first)

# A script by its path under the commit's folder and by its relative path is one script; under another folder it is not.
_REL = "python3 hooks/x.py"
_ABS = "python3 %s/hooks/x.py" % PL_REPO
pl_case("a failed run by the absolute path denies the relative claim", pl_failed(_ABS),
        line="Verified: %s -> passed" % _REL)
pl_case("a failed run by the relative path denies the absolute claim", pl_failed(_REL),
        line="Verified: %s -> passed" % _ABS)
pl_allow("a failed run under another folder does not deny the relative claim",
         pl_failed("python3 /elsewhere/hooks/x.py"), line="Verified: %s -> passed" % _REL)

# An absolute path under the commit's folder, in an argument or an assignment, still matches its own run and the
# relative one.
_SHAPES = ("python3 lint/x.py %stests/a.py", "python3 -m pytest %stests/a.py", "pytest %stests/a.py",
           "DATA=%sd python3 lint/x.py", "python3 lint/x.py --root=%ssub")
for _shape in _SHAPES:
    _abs, _rel = _shape % (PL_REPO + "/"), _shape % ""
    _line, _as = "Verified: %s -> passed" % _abs, _shape % "<cwd>/"
    pl_case("a failed identical run of %r denies it" % _as, pl_failed(_abs), line=_line)
    pl_case("a failed relative run of %r denies it" % _as, pl_failed(_rel), line=_line)
    pl_allow("a passing identical run of %r allows it" % _as, pl_passed(_abs), line=_line)
pl_case("a refused identical run of an absolute argument denies it",
        pl_hook_refused(_SHAPES[0] % (PL_REPO + "/")), line="Verified: %s -> passed" % (_SHAPES[0] % (PL_REPO + "/")))

pl_allow("a failure of the same script with other arguments", pl_failed(PL_CHECK + " SomeCase"))
pl_allow("a failure of a script of the same name elsewhere", pl_failed("python3 merge/x.py"))
pl_allow("a failed cat of the script", pl_failed("cat lint/x.py"))
pl_allow("a refused write whose heredoc only quotes the command",
         pl_hook_refused("cat > notes.txt <<'EOF'\n%s\nEOF" % PL_CHECK))
pl_allow("a refused echo that quotes the command", pl_hook_refused("echo \"%s\"" % PL_CHECK))
for _ran in (PL_CHECK + " && ls missing", PL_CHECK + "; git diff --exit-code", "git fetch && " + PL_CHECK):
    pl_allow("an error of %r cannot be pinned on the check" % _ran, pl_failed(_ran))
pl_allow("both of two named commands passed", pl_passed() + pl_passed("python3 lint/y.py"),
         line="Verified: %s; python3 lint/y.py -> PASS" % PL_CHECK)

# An assignment is part of the command: a run under another value, or under none, is another command.
_FAMILY_A = "GUARD_FAMILY=a python3 hooks/test_guard.py"
_FAMILY_B = "GUARD_FAMILY=b python3 hooks/test_guard.py"
pl_allow("a later failure under another assignment does not block the pass claim",
         pl_passed(_FAMILY_A) + pl_failed(_FAMILY_B), line="Verified: %s -> PASS" % _FAMILY_A)
pl_allow("a failed run under an assignment the line does not name", pl_failed("MODE=full " + PL_CHECK))

# A refused call that also holds a `git commit` says nothing about the check: the refusal is about the commit.
for _git in ("git commit -m x", "git -C /repo commit -m x"):
    pl_allow("after a pass, a refused chain with %r is ignored" % _git,
             pl_passed() + pl_hook_refused(PL_CHECK + " && " + _git))
pl_case("an ignored commit chain leaves the earlier failure deciding",
        pl_failed() + pl_hook_refused(PL_CHECK + " && git commit -m x"))
pl_case("a refused chain that only quotes git commit is not ignored",
        pl_passed() + pl_hook_refused(PL_CHECK + " && echo 'git commit'"))

# ALLOWED: the commit's own call is never counted.
pl_allow("a check chained before its own commit", [],
         command="%s && %s" % (PL_CHECK, pl_commit_command(PL_PASS_LINE)))
pl_allow("a failed run, then the check chained before its own commit", pl_failed(),
         command="%s && %s" % (PL_CHECK, pl_commit_command(PL_PASS_LINE)))

# An agent is judged on its own transcript.
pl_case("an agent's own refused run", pl_passed(), agent=PL_AGENT, agent_records=pl_hook_refused())
pl_allow("an agent's own pass, whatever the main session's run did", pl_hook_refused(), agent=PL_AGENT,
         agent_records=pl_passed())
pl_allow("an agent whose own transcript cannot be read", pl_hook_refused(), agent=PL_AGENT, agent_records=None)
# An agent's own transcript records a background job's completion notice, so a run with none is refused there too.
pl_case("an agent's background run with no completion", [], agent=PL_AGENT, agent_records=pl_running())
pl_allow("an agent's background run with its completion notice", [], agent=PL_AGENT,
         agent_records=pl_running() + pl_notice("attachment"))
pl_allow("a main session commit, whatever an agent's run did", pl_passed(), agent_records=pl_hook_refused())
pl_allow("a payload with no transcript path", pl_hook_refused(), transcript=False)


def pl_unreadable_check():
    """A passing line whose transcript cannot be read is allowed, with one stderr line and no printed verdict."""
    out, err = vc_guard_run({"tool_name": "Bash", "tool_input": {"command": pl_commit_command(PL_PASS_LINE)},
                             "cwd": NOGIT, "transcript_path": os.path.join(PL_TDIR, "missing.jsonl")})
    if out:
        return False, "the commit printed %r; an unreadable transcript allows it with no printed verdict" % out[:80]
    if len(err) != 1:
        return False, "want one stderr line for an unreadable transcript, got %d: %r" % (len(err), err[:2])
    return True, "an unreadable transcript allows the commit and prints one stderr line"


PL_LOG_LABEL = "verdict-claim-commit: an unreadable transcript allows the commit and prints one stderr line"
LOG_FAMILY[PL_LOG_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((PL_LOG_LABEL, pl_unreadable_check),)
