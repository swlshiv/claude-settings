# section 43502
FAMILY = "fg-bash-while-bg"
#
# A foreground Bash call that can run long is refused while background work runs in this session. The owner's
# decision fg-bash-while-bg, verbatim: "refuse only commands that can run long, such as tests, lint, merges,
# builds and installs, or anything asking a time limit over 60 s. Quick reads stay in the foreground."
#
# Background work is a background command or a background agent of this session, read from the session's own
# transcript (the payload's transcript_path). A background command is one started with run_in_background, or one
# that its own timeout moved to the background. A background agent is one launched async. Each keeps running until
# its terminal task notice arrives, or a TaskStop call stops it. A call is foreground when run_in_background is
# absent or false. Its limit is the tool input's `timeout`, in milliseconds.
#
# The refusal names the rule and says: refused in the foreground while background work runs; rerun it with
# run_in_background and it is allowed. The transcripts are fixed records with fixed stamps, so no clock is read.

FG_RULE = "fg-bash-while-bg"
FG_CARRIES = ("refused in the foreground while background work runs", "run_in_background")
FG_CWD = NOGIT  # an ordinary folder, not a git tree, as the other Bash cases use
FG_DIR = os.path.join(ROOT, "fg-bash-while-bg")
FG_OUT = os.path.join(FG_DIR, "job.output")  # the output file a launch names
FG_LAUNCHED = "2026-11-16T13:00:00.000Z"
FG_LATER = "2026-11-16T13:05:00.000Z"


def fg_path(name):
    return os.path.join(FG_DIR, name + ".jsonl")


def fg_use(call_id, name, tool_input):
    """An assistant record that calls a tool."""
    return {"type": "assistant", "timestamp": FG_LAUNCHED, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": name, "input": tool_input}]}}


def fg_result(call_id, text, tur, stamp=FG_LATER):
    """The user record that answers a call, with its structured toolUseResult."""
    return {"type": "user", "timestamp": stamp, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": text, "is_error": False}]},
        "toolUseResult": tur}


def fg_bash(call_id, command, background=False):
    """A Bash call. background sets run_in_background, as the harness records it."""
    tool_input = {"command": command, "description": "fg-bash-while-bg test"}
    if background:
        tool_input["run_in_background"] = True
    return fg_use(call_id, "Bash", tool_input)


def fg_plain(call_id, command):
    """A foreground call that ends with no background id."""
    return [fg_bash(call_id, command),
            fg_result(call_id, "notes.txt", {"stdout": "notes.txt", "stderr": "", "interrupted": False})]


def fg_launch(call_id, job_id, moved=False):
    """A shell that runs in the background. moved: the call's own timeout moved it there, and the result says so."""
    tur = {"stdout": "", "stderr": "", "interrupted": False, "backgroundTaskId": job_id}
    if moved:
        tur["timedOutAfterMs"] = 120000
        text = ("Command did not complete within its 120s timeout and was moved to the background (ID: %s). "
                "Output is being written to: %s. You will be notified when it finishes." % (job_id, FG_OUT))
    else:
        text = "Command running in background with ID: %s. Output is being written to: %s" % (job_id, FG_OUT)
    return fg_result(call_id, text, tur)


def fg_notice(job_id, status):
    """The completion notice of a background task, as the transcript holds it: a user message with a string."""
    text = ("<task-notification>\n<task-id>%s</task-id>\n<tool-use-id>toolu_%s</tool-use-id>\n"
            "<output-file>%s</output-file>\n<status>%s</status>\n"
            "<summary>fg-bash-while-bg test</summary>\n</task-notification>" % (job_id, job_id, FG_OUT, status))
    return {"type": "user", "timestamp": FG_LATER, "message": {"role": "user", "content": text}}


def fg_stop(call_id, job_id):
    """A TaskStop call that stops the task job_id, and its result."""
    body = {"message": "Successfully stopped task: %s (sleep 600)" % job_id, "task_id": job_id,
            "task_type": "local_bash", "command": "sleep 600"}
    return [fg_use(call_id, "TaskStop", {"task_id": job_id}),
            fg_result(call_id, json.dumps(body), {"message": body["message"], "task_id": job_id})]


def fg_agent(call_id, agent_id):
    """A background agent launched async, and its launch result."""
    tur = {"isAsync": True, "status": "async_launched", "agentId": agent_id, "outputFile": FG_OUT}
    return [fg_use(call_id, "Agent", {"description": "fg-bash-while-bg test", "prompt": "fg-bash-while-bg test",
                                      "subagent_type": "general-purpose", "run_in_background": True}),
            fg_result(call_id, "Async agent launched successfully.\nagentId: %s" % agent_id, tur)]


def fg_launched(*job_ids):
    """Background commands this session launched, one call each, in the order given."""
    records = []
    for job_id in job_ids:
        call_id = "call-" + job_id
        records += [fg_bash(call_id, "sleep 600", background=True), fg_launch(call_id, job_id)]
    return records


# The harness's worktree refusals, as its records hold them: the text names the worktree and the command's form.
FG_TOO_COMPLEX = ("This agent is isolated in the worktree /work/agent-tree, but this command is too complex to verify "
                  "that it stays inside the worktree. Refusing to run it; a worktree-isolated agent's git operations "
                  "must target its own worktree.")
FG_NAMES_GIT = ("This agent is isolated in the worktree /work/agent-tree, but this command names git in a form too "
                "complex to verify that it stays inside the worktree. Refusing to run it; a worktree-isolated agent's "
                "git operations must target its own worktree.")


FG_QUOTED = ("Exit code 1\nthe run printed: this command is too complex to verify that it stays inside the worktree")
# The main session's wording, measured in transcripts: the opening names the session, not an agent.
FG_SESSION_TOO_COMPLEX = ("This session is isolated in the worktree /x, but this command is too complex to verify that it stays "
                          "inside the worktree. Refusing to run it; the session's git operations must target its own worktree.")
FG_SESSION_NAMES_GIT = ("This session is isolated in the worktree /x, but this command names git in a form too complex to verify "
                        "that it stays inside the worktree. Refusing to run it.")


def fg_refusal(call_id, command, text, background=True):
    """A Bash call the harness refused before it ran: its result is an error that holds the refusal, and no job starts.
    background sets run_in_background on the call. The toolUseResult is the error string, as the transcript holds it."""
    return [fg_bash(call_id, command, background=background),
            {"type": "user", "timestamp": FG_LATER, "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": call_id, "content": text, "is_error": True}]},
             "toolUseResult": "Error: " + text}]


def fg_queue(content):
    """A queued notice as the transcript holds it: a queue-operation enqueue record whose content is the text."""
    return {"type": "queue-operation", "operation": "enqueue", "timestamp": FG_LATER,
            "sessionId": "fg-bash-while-bg", "content": content}


def fg_restart_queue(job_ids, status="stopped"):
    """The restart notice that a container restart leaves, as a queue-operation record. It has no task-id tag: its
    summary names each task as '(task <id>)'."""
    named = ", ".join('"sleep 600" (task %s)' % job_id for job_id in job_ids)
    return fg_queue("<task-notification>\n<status>%s</status>\n<summary>The container running this session was "
                    "restarted before background work reported back: %s. That work is lost; no result or further "
                    "notification will arrive for it.</summary>\n</task-notification>" % (status, named))


def fg_restart_reminder(job_ids):
    """The same restart text, as a user system-reminder record."""
    named = ", ".join('"sleep 600" (task %s)' % job_id for job_id in job_ids)
    return {"type": "user", "timestamp": FG_LATER, "message": {"role": "user", "content": (
        "<system-reminder>\nThe following background tasks were running and are now stopped: %s.\n</system-reminder>"
        % named)}}


def fg_task_queue(job_id, status):
    """A completion notice with a task id, recorded only as a queue-operation enqueue record."""
    return fg_queue("<task-notification>\n<task-id>%s</task-id>\n<tool-use-id>toolu_%s</tool-use-id>\n"
                    "<output-file>%s</output-file>\n<status>%s</status>\n"
                    "<summary>fg-bash-while-bg test</summary>\n</task-notification>" % (job_id, job_id, FG_OUT, status))


# One transcript per state of this session's work. Each is a fixture, built once when a case names its path.
FG_LINES = {
    "idle": fg_plain("idle1", "ls -la"),
    "bg-running": [fg_bash("bg1", "sleep 600", background=True), fg_launch("bg1", "bgjob1")],
    "bg-moved": [fg_bash("mv1", "sleep 600"), fg_launch("mv1", "mvjob1", moved=True)],
    "bg-done": [fg_bash("done1", "sleep 600", background=True), fg_launch("done1", "donejob1"),
                fg_notice("donejob1", "completed")],
    "bg-stopped": [fg_bash("stop1", "sleep 600", background=True), fg_launch("stop1", "stopjob1")]
                  + fg_stop("stop2", "stopjob1"),
    "agent-running": fg_agent("agent1", "agentrun1"),
    "agent-done": fg_agent("agent2", "agentdone1") + [fg_notice("agentdone1", "completed")],
    # Restart and queued notices. Each restart names three tasks, the one under test in the middle or the last, so a
    # fix that reads only the first name would fail.
    "restart-queue": fg_launched("bgrsta", "bgrst1", "bgrstc") + [fg_restart_queue(["bgrsta", "bgrst1", "bgrstc"])],
    "restart-reminder": fg_launched("bgrma", "bgrmb", "bgrmc") + [fg_restart_reminder(["bgrma", "bgrmb", "bgrmc"])],
    "restart-agent": fg_launched("bgrsa1") + fg_agent("agent-rst", "agentrst1")
                     + [fg_restart_queue(["bgrsa1", "agentrst1"])],
    "restart-other": fg_launched("bgrot1") + [fg_restart_queue(["bgrot10", "bgrot2"])],
    "reminder-other": fg_launched("bgrmo1") + [fg_restart_reminder(["bgrmo10"])],
    "queue-done": fg_launched("bgqd1") + [fg_task_queue("bgqd1", "completed")],
    "queue-running": fg_launched("bgqr1") + [fg_task_queue("bgqr1", "running")],
    "restart-running": fg_launched("bgrr1") + [fg_restart_queue(["bgrr1"], status="running")],
    # A background command runs, and a background retry of the same text was refused by the harness before it ran.
    "bg-refused": fg_launched("bgrf1") + fg_refusal("refuse-npm", "npm test", FG_TOO_COMPLEX),
    "bg-refused-git": fg_launched("bgrg1") + fg_refusal("refuse-git", "git log --oneline -1 && npm test", FG_NAMES_GIT),
    # The same text ran in the background, with no refusal before it.
    "bg-ran-same": fg_launched("bgsm1") + [fg_bash("same-ran", "npm test", background=True),
                                          fg_launch("same-ran", "samejob1")],
    # The text was refused, then a later background call of the same text ran: the refusal is no longer the latest.
    "bg-refused-then-ran": fg_launched("bgrt1") + fg_refusal("refuse-then", "npm test", FG_TOO_COMPLEX)
                           + [fg_bash("then-ran", "npm test", background=True), fg_launch("then-ran", "thenjob1")],
    # A foreground call of the same text was refused as too complex: the exemption covers only a background refusal.
    "fg-refused": fg_launched("fgrq1") + fg_refusal("refuse-fg", "npm test", FG_TOO_COMPLEX, background=False),
    # A background run failed and its output quotes the worktree phrase, after an exit code. The harness's refusal opens
    # with the isolation sentence, so this result is no refusal; no job starts.
    "bg-quoted": fg_launched("bgqt1") + fg_refusal("quote-bg", "python3 hooks/test_guard.py", FG_QUOTED),
    "bg-refused-session": fg_launched("bgrs1") + fg_refusal("refuse-session", "npm test", FG_SESSION_TOO_COMPLEX),
    "bg-refused-session-git": fg_launched("bgrsg1") + fg_refusal("refuse-session-git", "git log --oneline -1 && npm test",
                                                                 FG_SESSION_NAMES_GIT),
}


def write_fg_transcripts():
    for name, records in FG_LINES.items():
        write(fg_path(name), "\n".join(json.dumps(record) for record in records) + "\n")
    # The output file every launch in FG_LINES names. It exists and holds no end line, so each of those jobs is live:
    # a liveness reader that treats a missing file as not running must still refuse them.
    write(FG_OUT, "fg-bash-while-bg test: still running\n")


lazy_fixture([fg_path(name) for name in FG_LINES], write_fg_transcripts)


def fg_refuse(name, command, transcript, **fields):
    """A foreground call the rule refuses: the reason names the rule and says to rerun it with run_in_background."""
    add(name, "deny", rule=FG_RULE, carries=FG_CARRIES, cwd=FG_CWD, transcript=transcript, command=command,
        **fields)


def fg_allow(name, command, transcript, silent=False, **fields):
    """A call the rule lets through. silent: the allow must print nothing."""
    add(name, "allow", cwd=FG_CWD, transcript=transcript, command=command, silent=silent, **fields)


# The long forms. A foreground run of each is refused while background work runs. The lane lint's bound comes from
# section 6590, the one home of it. A backgrounded lane lint needs a limit above that bound (rule check-timeout).
# A foreground lane lint is refused by check-timeout at any limit, with or without background work, so the
# foreground allow cases below leave it out.
FG_LONG = (
    ("verdict", "verdict python3 hooks/test_guard.py"),
    ("pytest", "pytest hooks/test_stall_watch.py"),
    ("npm test", "npm test"),
    ("npm run build", "npm run build"),
    ("npm run lint", "npm run lint"),
    ("make", "make check"),
    ("xcodebuild", "xcodebuild -scheme Degen build"),
    ("pip install", "pip install -r requirements.txt"),
    ("npm install", "npm install"),
)
# The roster additions of decision fg-bash-while-bg, and the shapes the roster must read through: a grouped command and a
# wrapper (`timeout`, `nice`, `ionice`). The three loops below run each form in every state that FG_LONG forms run in.
FG_LONG_ROSTER = (
    ("grouped npm test", "(npm test)"),
    ("grouped pytest", "(pytest)"),
    ("grouped cd and npm test", "(cd x && npm test)"),
    ("timeout 120 npm test", "timeout 120 npm test"),
    ("nice and ionice pytest", "nice -n 19 ionice -c3 pytest"),
    ("ruff check", "ruff check ."),
    ("pre-commit run", "pre-commit run --all-files"),
    ("black --check", "black --check ."),
    ("rspec", "rspec spec/"),
    ("deno test", "deno test"),
    ("docker build", "docker build -t app ."),
    ("git clone", "git clone https://example.invalid/repo.git"),
)
FG_LONG_ALL = FG_LONG + FG_LONG_ROSTER
FG_LONG_LIMIT = {}  # no lane lint sets a time limit: check-timeout refuses any limit, so the background lint runs with none
FG_LONG_FOREGROUND_ALLOWED = tuple(item for item in FG_LONG_ALL if item[0] not in FG_LONG_LIMIT)
# THE MERGE TOOL. Its short sub-commands are exempt from this rule: the preview (`merge N`), `--ready`, `--confirm`,
# `--confirm --head`, `-C <checkout>` (decision merge-confirm-repo), `--session NAME`, and `--express` (decision
# no-merge-during-batch-ci), each also behind `env`. A foreground Bash call stops at 120 s by default (decision stall-watch).
# The merge tool's own reader decides which segment runs the merge tool, so a git merge or a word inside a
# string is not one. A lane lint is not exempt: decision fg-bash-while-bg names lint as a command the rule refuses, and a
# lane lint is a long local test run. It is in FG_MERGE_TOOL only for the background cases, which set no time limit
# (FG_LONG_LIMIT is empty).
FG_MERGE_TOOL_EXEMPT = (
    ("merge N --ready", "merge 12 --ready"),
    ("merge N --confirm", "merge 3270 --confirm"),
    ("merge N --confirm --head", "merge 12 --confirm --head " + LT_HEAD),
    ("merge -C checkout N --confirm", "~/.claude/bin/merge -C ~/Developer/example-repo 12 --confirm"),
    ("merge N --confirm --session NAME", "merge 12 --confirm --session lane-x"),
    ("merge N --confirm --express", "merge 12 --confirm --express"),
    ("merge N preview", "merge 12"),
    ("env-prefixed merge N --ready", "env -u AI_AGENT -u CLAUDECODE ~/.claude/bin/merge 12 --ready"),
    ("env-prefixed merge N --confirm --head",
     "env -u AI_AGENT -u CLAUDECODE ~/.claude/bin/merge 12 --confirm --head " + LT_HEAD),
)
FG_MERGE_TOOL = FG_MERGE_TOOL_EXEMPT + (("merge --lane-lint", CHECK_TIMEOUT_LINT),)
FG_QUICK = (
    ("git status", "git status"),
    ("cat", "cat notes.txt"),
    ("grep", "grep -n needle notes.txt"),
    ("ls", "ls -la"),
    ("now-central", "~/.claude/bin/now-central"),
)

# DENY: a foreground long form while a background command runs.
for fg_label, fg_command in FG_LONG_ALL:
    fg_refuse("fg-bash-while-bg: a foreground %s is refused while a background command runs" % fg_label,
            fg_command, fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground pytest is refused while a command its timeout moved to the background runs",
        "pytest hooks/test_stall_watch.py", fg_path("bg-moved"))
fg_refuse("fg-bash-while-bg: a foreground npm test with run_in_background false is refused while a background command runs",
        "npm test", fg_path("bg-running"), run_in_background=False)
# DENY: a foreground long form while a background agent runs.
fg_refuse("fg-bash-while-bg: a foreground verdict is refused while a background agent runs",
        "verdict python3 hooks/test_guard.py", fg_path("agent-running"))
fg_refuse("fg-bash-while-bg: a foreground npm test is refused while a background agent runs",
        "npm test", fg_path("agent-running"))
fg_refuse("fg-bash-while-bg: a foreground pytest is refused while a background agent runs",
        "pytest hooks/test_stall_watch.py", fg_path("agent-running"))
# DENY: any foreground call whose time limit is over 60000 ms, even a quick read, while a background command runs.
fg_refuse("fg-bash-while-bg: a foreground ls with a 60001 ms limit is refused while a background command runs",
        "ls -la", fg_path("bg-running"), timeout=60001)
fg_refuse("fg-bash-while-bg: a foreground git status with a 120000 ms limit is refused while a background command runs",
        "git status", fg_path("bg-running"), timeout=120000)
fg_refuse("fg-bash-while-bg: a foreground cat with the 600000 ms foreground maximum is refused while a background command runs",
        "cat notes.txt", fg_path("bg-running"), timeout=600000)
# DENY: the time limit arm reads a merge tool call too. An exempt sub-command with a limit over 60000 ms is refused.
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm with a 600000 ms limit is refused while a background command runs",
        "merge 12 --confirm", fg_path("bg-running"), timeout=600000)

# ALLOW: the same long forms with run_in_background true while a background command runs.
for fg_label, fg_command in FG_LONG_ALL + FG_MERGE_TOOL:
    fg_allow("fg-bash-while-bg: a %s with run_in_background true is allowed while a background command runs" % fg_label,
             fg_command, fg_path("bg-running"), run_in_background=True, **FG_LONG_LIMIT.get(fg_label, {}))

# ALLOW: a merge tool sub-command in the foreground, with background work and with none. Each is exempt, so none of
# them is refused here. A background agent is no exception.
for fg_label, fg_command in FG_MERGE_TOOL_EXEMPT:
    fg_allow("fg-bash-while-bg: a foreground %s is allowed while a background command runs" % fg_label,
             fg_command, fg_path("bg-running"))
    fg_allow("fg-bash-while-bg: a foreground %s is allowed with no background work" % fg_label,
             fg_command, fg_path("idle"))
fg_allow("fg-bash-while-bg: a foreground merge N --ready is allowed while a background agent runs",
         "merge 12 --ready", fg_path("agent-running"))
# One cheap case for the --head=SHA arm: the head comes as one token, and the form is exempt.
fg_allow("fg-bash-while-bg: a foreground merge N --confirm --head=SHA is allowed while a background command runs",
         "merge 12 --confirm --head=" + LT_HEAD, fg_path("bg-running"))
# The lane lint is not exempt: refused in the foreground while background work runs. With none, it is allowed: check-timeout
# judges a lane lint only when its call sets a limit, and this call sets none.
fg_refuse("fg-bash-while-bg: a foreground merge --lane-lint is refused while a background command runs",
          CHECK_TIMEOUT_LINT, fg_path("bg-running"))
fg_allow("fg-bash-while-bg: a foreground merge --lane-lint is allowed with no background work",
         CHECK_TIMEOUT_LINT, fg_path("idle"))

# CONTROLS. A merge tool segment is exempt, but the other segments of the same call are still judged. A word that only
# names merge, a git merge or text in a string or heredoc, is no merge tool run, and it stays judged as its own command.
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm chained with a test run is refused while a background command runs",
          "merge 12 --confirm && python3 hooks/test_guard.py", fg_path("bg-running"))
# DENY: a long part INSIDE a merge tool segment is judged too: a command substitution, backticks, a process substitution,
# or the text of a `bash -c` line. The segment's own words stay exempt; the long part does not.
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm with a command substitution running a test run is refused while a background command runs",
          "merge 12 --confirm $(python3 hooks/test_guard.py)", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm with backticks running a test run is refused while a background command runs",
          "merge 12 --confirm `python3 hooks/test_guard.py`", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm with a process substitution running pytest is refused while a background command runs",
          "merge 12 --confirm <(pytest)", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground bash -c line with merge N --confirm and a substitution running pytest is refused while a background command runs",
          'bash -c "merge 12 --confirm $(pytest)"', fg_path("bg-running"))
# ALLOW: a short command substitution inside a merge tool segment is quick, so it stays allowed.
fg_allow("fg-bash-while-bg: a foreground merge N --confirm --head with a short command substitution is allowed while a background command runs",
         "merge 12 --confirm --head $(git rev-parse HEAD)", fg_path("bg-running"))
# The merge tool's other short forms, each with a long command riding it: a chained test run, and a command substitution as
# an argument. The merge segment is exempt, but the long part is still judged, so each form stays refused.
fg_refuse("fg-bash-while-bg: a foreground merge -C checkout N --confirm chained with a test run is refused while a background command runs",
          "~/.claude/bin/merge -C ~/Developer/example-repo 12 --confirm && pytest hooks/test_stall_watch.py", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground merge -C checkout N --confirm with a command substitution running pytest is refused while a background command runs",
          "~/.claude/bin/merge -C ~/Developer/example-repo 12 --confirm $(pytest hooks/test_stall_watch.py)", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm --session chained with a test run is refused while a background command runs",
          "merge 12 --confirm --session lane-x && pytest hooks/test_stall_watch.py", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm --session with a command substitution running pytest is refused while a background command runs",
          "merge 12 --confirm --session lane-x $(pytest hooks/test_stall_watch.py)", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm --express chained with a test run is refused while a background command runs",
          "merge 12 --confirm --express && pytest hooks/test_stall_watch.py", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm --express with a command substitution running pytest is refused while a background command runs",
          "merge 12 --confirm --express $(pytest hooks/test_stall_watch.py)", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground merge N --confirm --lane-lint is refused while a background command runs",
          "merge 12 --confirm --lane-lint", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground test run is refused while a background command runs",
          "python3 hooks/test_guard.py", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground lint run is refused while a background command runs",
          "flake8 hooks", fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground npm test after merge text in an echo string is refused while a background command runs",
          'echo "merge 12 --confirm" && npm test', fg_path("bg-running"))
fg_refuse("fg-bash-while-bg: a foreground npm test after merge text in a heredoc is refused while a background command runs",
          "cat <<'EOF'\nmerge 12 --confirm\nEOF\nnpm test", fg_path("bg-running"))
fg_allow("fg-bash-while-bg: a foreground git merge is allowed while a background command runs, since git merge is quick",
         "git merge origin/main", fg_path("bg-running"))

# ALLOW: a long form in the foreground with no background work: an idle session, and work that has ended.
for fg_label, fg_command in FG_LONG_FOREGROUND_ALLOWED:
    fg_allow("fg-bash-while-bg: a foreground %s is allowed with no background work" % fg_label,
             fg_command, fg_path("idle"))
fg_allow("fg-bash-while-bg: npm test is allowed once its background command has its completion notice",
         "npm test", fg_path("bg-done"))
fg_allow("fg-bash-while-bg: npm test is allowed once TaskStop has stopped its background command",
         "npm test", fg_path("bg-stopped"))
fg_allow("fg-bash-while-bg: npm test is allowed once its background agent has its completion notice",
         "npm test", fg_path("agent-done"))

# RESTART AND QUEUED NOTICES. A restart notice names each task the restart stopped, as '(task <id>)'. Such a task gets no
# result and no notice, so it is not running. A notice recorded as a queue-operation holds a completion too. A notice that
# names another id, or whose status is not terminal, closes nothing.
fg_allow("fg-bash-while-bg: npm test is allowed once a restart notice in queue-operation form has stopped each of its three background commands",
         "npm test", fg_path("restart-queue"))
fg_allow("fg-bash-while-bg: npm test is allowed once a restart notice in user reminder form has stopped each of its three background commands",
         "npm test", fg_path("restart-reminder"))
fg_allow("fg-bash-while-bg: npm test is allowed once a restart notice has stopped a background command and a background agent",
         "npm test", fg_path("restart-agent"))
fg_allow("fg-bash-while-bg: npm test is allowed once a completed notice recorded as a queue-operation has finished its background command",
         "npm test", fg_path("queue-done"))
fg_refuse("fg-bash-while-bg: a foreground npm test is refused while a restart notice names only a longer id that begins with its background command's id",
          "npm test", fg_path("restart-other"))
fg_refuse("fg-bash-while-bg: a foreground npm test is refused while a reminder names only a longer id that begins with its background command's id",
          "npm test", fg_path("reminder-other"))
fg_refuse("fg-bash-while-bg: a foreground npm test is refused while a running notice recorded as a queue-operation names its background command",
          "npm test", fg_path("queue-running"))
fg_refuse("fg-bash-while-bg: a foreground npm test is refused while a restart-shaped notice with running status names its background command",
          "npm test", fg_path("restart-running"))
fg_allow("fg-bash-while-bg: a foreground ls with a 120000 ms limit is allowed with no background work",
         "ls -la", fg_path("idle"), timeout=120000)

# ALLOW: quick reads in the foreground while background work runs.
for fg_label, fg_command in FG_QUICK:
    fg_allow("fg-bash-while-bg: a quick read, %s, is allowed in the foreground while a background command runs" % fg_label,
             fg_command, fg_path("bg-running"), silent=True)
fg_allow("fg-bash-while-bg: a quick read, git status, is allowed in the foreground while a background agent runs",
         "git status", fg_path("agent-running"), silent=True)
fg_allow("fg-bash-while-bg: a quick read with a 60000 ms limit, the boundary, is allowed in the foreground while background work runs",
         "ls -la", fg_path("bg-running"), timeout=60000, silent=True)
fg_allow("fg-bash-while-bg: a quick read with a 120000 ms limit under run_in_background is allowed while background work runs",
         "ls -la", fg_path("bg-running"), run_in_background=True, timeout=120000)

# ALLOW: a version or help read, and a git network call, stay in the foreground while background work runs. A version
# or help flag runs no test, lint or build. A git fetch or push is a network call, not a long run.
FG_NOT_LONG = (
    ("pytest --version", "pytest --version", True),
    ("tsc -v", "tsc -v", True),
    ("make --help", "make --help", True),
    ("mypy --version", "mypy --version", True),
    ("git fetch", "git fetch origin", False),
    ("git push", "git push origin HEAD:example-branch", False),
)
for fg_label, fg_command, fg_silent in FG_NOT_LONG:
    fg_allow("fg-bash-while-bg: a %s is allowed in the foreground while a background command runs" % fg_label,
             fg_command, fg_path("bg-running"), silent=fg_silent)

# SHAPES. A test tool's verbose flag runs its tests, so `pytest -v` and `flake8 -v` are long. A dry run, a help flag and
# a `command -v` lookup run nothing, so they stay quick. A flag that takes a value, such as `npm -w web test`, does not
# end the command: the test or build script after it still counts. A test file named by a plain word, `test.py`, counts.
FG_SHAPE_LONG = (
    "pytest -v", "flake8 -v", "pytest -v tests", "python3 test.py", "python3 tests/run.py", "bash test.sh",
    "./test.sh", "node test.js", "node --test", "bash tests/run.sh", "npm --prefix web test", "npm -w web test",
    "pnpm --filter x build", "yarn --cwd web test",
)
for fg_command in FG_SHAPE_LONG:
    fg_refuse("fg-bash-while-bg: a foreground %s is refused while a background command runs" % fg_command,
              fg_command, fg_path("bg-running"))
FG_SHAPE_QUICK = (
    "command -v pytest", "command -v make", "xcodebuild -version", "xcodebuild -showsdks", "make -n", "pytest -h",
)
for fg_command in FG_SHAPE_QUICK:
    fg_allow("fg-bash-while-bg: a foreground %s is allowed in the foreground while a background command runs" % fg_command,
             fg_command, fg_path("bg-running"), silent=True)

# AGENT AND TRANSCRIPT PINS. A call from an agent is not judged: its payload carries agent_id and agent_type, and the
# transcript is its parent's. The bg-running transcript holds a background command, so only the agent fields exempt
# this call.
fg_allow("fg-bash-while-bg: a foreground npm test from an agent, with agent_id and agent_type, is not judged while a background command runs",
         "npm test", fg_path("bg-running"), agent_id="agentpin1", agent_type="general-purpose")
fg_allow("fg-bash-while-bg: a foreground npm test from an agent, with agent_type and no agent_id, is not judged while a background command runs",
         "npm test", fg_path("bg-running"), agent_type="general-purpose")
# A missing transcript allows: the rule fails open. A payload with no transcript_path at all allows the same way.
fg_allow("fg-bash-while-bg: a foreground npm test is allowed when its transcript file is missing",
         "npm test", fg_path("missing"))
fg_allow("fg-bash-while-bg: a foreground npm test is allowed when the payload names no transcript",
         "npm test", None)

# A REFUSED BACKGROUND RETRY. The harness refuses a background Bash call as too complex to verify its worktree, and no job
# starts. A foreground call of the exact same text then passes, since the harness already refused that text in the
# background. Only the most recent background call of that text decides: a refusal that a later background run of the
# text supersedes, a run with no refusal, and a different text all stay refused. The transcript is the source.
fg_allow("fg-bash-while-bg: a foreground npm test is allowed after a background npm test was refused as too complex to verify the worktree",
         "npm test", fg_path("bg-refused"))
fg_refuse("fg-bash-while-bg: a foreground npm test is refused after a background npm test ran with no refusal before it",
          "npm test", fg_path("bg-ran-same"))
fg_refuse("fg-bash-while-bg: a foreground pytest is refused after a background npm test was refused as too complex",
          "pytest hooks/test_stall_watch.py", fg_path("bg-refused"))
fg_refuse("fg-bash-while-bg: a foreground npm test is refused after a later background npm test ran past its refusal",
          "npm test", fg_path("bg-refused-then-ran"))
fg_allow("fg-bash-while-bg: a foreground git log and npm test chain is allowed after the same chain was refused as naming git in a form too complex",
         "git log --oneline -1 && npm test", fg_path("bg-refused-git"))
# A foreground refusal of the same text is not a background refusal, so the exemption does not reach it: refused stays refused.
fg_refuse("fg-bash-while-bg: a foreground npm test is refused after a foreground npm test was refused as too complex",
          "npm test", fg_path("fg-refused"))
# A background run that failed with its output quoting the worktree phrase is no harness refusal, since the refusal opens
# with the isolation sentence. A foreground retry of its text is still refused.
fg_refuse("fg-bash-while-bg: a foreground python3 hooks/test_guard.py is refused after a background run failed quoting the too-complex phrase",
          "python3 hooks/test_guard.py", fg_path("bg-quoted"))
# The main session's opening, not the agent's: a foreground retry of a background refusal's text is allowed, for the
# too-complex sentence and for the names-git sentence. Both are the anchor the exemption must accept.
fg_allow("fg-bash-while-bg: a foreground npm test is allowed after a background npm test was refused as too complex in the main session's wording",
         "npm test", fg_path("bg-refused-session"))
fg_allow("fg-bash-while-bg: a foreground git log and npm test chain is allowed after the same chain was refused as naming git in the main session's wording",
         "git log --oneline -1 && npm test", fg_path("bg-refused-session-git"))

# POWERSHELL PINS. The PowerShell tool is judged the same as Bash: a long form with no background flag is refused
# while background work runs, and the same form with run_in_background is allowed.
fg_refuse("fg-bash-while-bg: a foreground Invoke-Pester on the PowerShell tool is refused while a background command runs",
          "Invoke-Pester -Path tests", fg_path("bg-running"), tool="PowerShell")
fg_refuse("fg-bash-while-bg: a foreground npm test on the PowerShell tool is refused while a background command runs",
          "npm test", fg_path("bg-running"), tool="PowerShell")
fg_allow("fg-bash-while-bg: a foreground Invoke-Pester on the PowerShell tool is allowed with no background work",
         "Invoke-Pester -Path tests", fg_path("idle"), tool="PowerShell")
fg_allow("fg-bash-while-bg: an Invoke-Pester on the PowerShell tool with run_in_background true is allowed while background work runs",
         "Invoke-Pester -Path tests", fg_path("bg-running"), run_in_background=True, tool="PowerShell")

# SCOPE. Each transcript holds the state its name says, so a case that branches on that state reads what it means.
# A fixture that lost its launch or its notice would turn a deny red for the wrong reason, so each state is checked
# on its own: the needles it must hold, and the ones its state must not hold.
def fg_scope_check(name, holds, lacks):
    def check():
        with open(fg_path(name), encoding="utf-8") as handle:
            text = handle.read()
        for needle in holds:
            if needle not in text:
                return False, "the %s transcript does not hold %r" % (name, needle)
        for needle in lacks:
            if needle in text:
                return False, "the %s transcript holds %r, which its state must not" % (name, needle)
        return True, "the %s transcript holds its state" % name
    return check


FG_SCOPE = (
    ("idle", "no background work", ("notes.txt",), ('"backgroundTaskId"', '"async_launched"', "<task-notification>")),
    ("bg-running", "a background command with no notice", ('"backgroundTaskId": "bgjob1"',),
     ("<task-notification>", "Successfully stopped")),
    ("bg-moved", "a command its timeout moved to the background", ('"timedOutAfterMs": 120000',
                                                                  "moved to the background"),
     ("<task-notification>",)),
    ("bg-done", "a background command with a completion notice", ('"backgroundTaskId": "donejob1"',
                                                                  "<status>completed</status>"), ()),
    ("bg-stopped", "a background command stopped by TaskStop", ('"backgroundTaskId": "stopjob1"',
                                                                 "Successfully stopped task: stopjob1"),
     ("<task-notification>",)),
    ("agent-running", "a background agent with no notice", ('"status": "async_launched"',
                                                             '"agentId": "agentrun1"'),
     ("<task-notification>",)),
    ("agent-done", "a background agent with a completion notice", ('"agentId": "agentdone1"',
                                                                   "<status>completed</status>"), ()),
    ("restart-queue","three background commands stopped by a restart notice in queue-operation form",
     ('"backgroundTaskId": "bgrsta"', '"backgroundTaskId": "bgrst1"', '"backgroundTaskId": "bgrstc"',
      '"type": "queue-operation"', "<status>stopped</status>", "(task bgrst1)"), ("<task-id>",)),
    ("restart-reminder", "three background commands stopped by a restart notice in user reminder form",
     ('"backgroundTaskId": "bgrmb"', "The following background tasks were running and are now stopped",
      "(task bgrmb)"), ("<task-id>", "queue-operation")),
    ("restart-agent", "a background command and a background agent, both named by a restart notice",
     ('"backgroundTaskId": "bgrsa1"', '"agentId": "agentrst1"', "(task agentrst1)"), ("<task-id>",)),
    ("restart-other", "a background command, and a restart notice that names a longer id beginning with its id",
     ('"backgroundTaskId": "bgrot1"', "(task bgrot10)"), ("(task bgrot1)", "<task-id>")),
    ("reminder-other", "a background command, and a reminder that names a longer id beginning with its id",
     ('"backgroundTaskId": "bgrmo1"', "(task bgrmo10)"), ("(task bgrmo1)", "<task-id>")),
    ("queue-done", "a background command with a completed notice recorded as a queue-operation",
     ('"backgroundTaskId": "bgqd1"', "<task-id>bgqd1</task-id>", "<status>completed</status>",
      '"type": "queue-operation"'), ()),
    ("queue-running", "a background command with a running notice recorded as a queue-operation",
     ('"backgroundTaskId": "bgqr1"', "<task-id>bgqr1</task-id>", "<status>running</status>"), ()),
    ("restart-running", "a background command with a restart-shaped notice whose status is not terminal",
     ('"backgroundTaskId": "bgrr1"', "(task bgrr1)", "<status>running</status>"), ("<task-id>",)),
)


def fg_absent_check(name):
    """The file a missing-transcript case names must not exist, or that case reads a transcript after all."""
    def check():
        if os.path.exists(fg_path(name)):
            return False, "the %s transcript exists, so the missing-transcript case reads a file that is there" % name
        return True, "the %s transcript is absent, as the missing-transcript case needs" % name
    return check


def fg_out_check():
    """The shared output file of the launches exists, and its last line holds no end marker, so its jobs are live."""
    def check():
        if not os.path.isfile(FG_OUT):
            return False, "the shared output file %s is not written" % FG_OUT
        with open(FG_OUT, encoding="utf-8") as handle:
            text = handle.read()
        if re.search(r"\[(exited with code -?\d+|killed)\]\s*$", text):
            return False, "the shared output file ends with an end marker, so its jobs read as finished"
        return True, "the shared output file is written and holds no end marker"
    return check


FG_SCOPE_CHECKS = tuple(
    ("fg-bash-while-bg scope: the %s transcript holds %s" % (name, state),
     fg_scope_check(name, holds, lacks))
    for name, state, holds, lacks in FG_SCOPE) + (
    ("fg-bash-while-bg scope: the missing transcript file is absent", fg_absent_check("missing")),
    ("fg-bash-while-bg scope: the shared output file of the launches is live", fg_out_check()),)
for _fg_label, _fg_check in FG_SCOPE_CHECKS:
    LOG_FAMILY[_fg_label] = FAMILY
LOG_CHECKS = LOG_CHECKS + FG_SCOPE_CHECKS


# ------------------------------------------------------------------ a checkout switch while a background command runs
#
# A checkout, switch or reset that moves HEAD, or that changes the files of a checkout where this session's own long
# background command runs, is refused under fg-bash-while-bg with a second reason. A background command's verdict or push
# would read a tree that someone else moved mid-run (a detached checkout of another PR's head, while
# `verdict merge 4111 --confirm` ran in the same checkout). The reason names no target, and it gives no
# run_in_background remedy: backgrounding the switch changes nothing.
#
# Liveness, shared with the foreground reason: a background command is running when its output file exists, its last
# line holds no end marker (`[exited with code N]` or `[killed]`), and it is under 24 h old. A missing output file reads
# as not running. The age runs from the launch timestamp to the newest timestamp of the transcript, so no clock is read, and every
# timestamp here is fixed. Only a long background command counts: `sleep`, `mail wait` and background agents do not.
# The checkout is the folder of the run, compared with the checkout the call moves, by stat. The run's folder is the cd
# target when its command starts with `cd <dir> &&` (guard_core._run_dir), else the launch record's cwd.

BTS_TREE = os.path.join(ROOT, "bts-tree")  # the checkout a background merge runs in
BTS_SECOND = os.path.join(ROOT, "bts-second")  # a second checkout of this session, with no background work in it
BTS_LINKED = os.path.join(ROOT, "bts-linked")  # a linked worktree of BTS_TREE, on the branch linked-probe
BTS_OUT = os.path.join(ROOT, "bts-out")  # the output files the background jobs name
BTS_TRANSCRIPTS = os.path.join(ROOT, "bts-transcripts")
BTS_T0 = "2026-12-01T10:00:00.000Z"  # the launch timestamp of a recent job, and the newest timestamp of each transcript
BTS_OLD = "2026-11-28T10:00:00.000Z"  # a launch more than 24 h before BTS_T0
BTS_SHA = "9f2c7e1b4d8a6035c1e2f7a9b3d4e5f60718293a"
BTS_BRANCH = "pr-head-probe"
BTS_MERGE = "verdict merge 4111 --confirm"  # the incident's background run
BTS_NOTE = "merge 4111: waiting for checks\n"
BTS_CARRIES = ("still runs in this checkout", "completion notice", "TaskStop")
BTS_LACKS = ("run_in_background", "refused in the foreground while background work runs")


def bts_transcript(name):
    return os.path.join(BTS_TRANSCRIPTS, name + ".jsonl")


def bts_output(name):
    return os.path.join(BTS_OUT, name + ".output")


def bts_use(call_id, name, tool_input, timestamp, cwd=BTS_TREE):
    """An assistant record that calls a tool, from the folder cwd."""
    return {"type": "assistant", "timestamp": timestamp, "cwd": cwd, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": name, "input": tool_input}]}}


def bts_launch(call_id, command, job_id, out, timestamp=BTS_T0, cwd=BTS_TREE):
    """A background command launched from folder cwd (BTS_TREE by default), and its launch result, which names the output
    file out."""
    text = "Command running in background with ID: %s. Output is being written to: %s" % (job_id, out)
    return [bts_use(call_id, "Bash", {"command": command, "description": "tree switch test", "run_in_background": True},
                    timestamp, cwd=cwd),
            fg_result(call_id, text, {"stdout": "", "stderr": "", "interrupted": False, "backgroundTaskId": job_id},
                      timestamp)]


def bts_merge_job(name, timestamp=BTS_T0):
    return bts_launch("call-" + name, BTS_MERGE, "job-" + name, bts_output(name), timestamp)


def bts_notice(job_id, status, out, timestamp=BTS_T0):
    text = ("<task-notification>\n<task-id>%s</task-id>\n<tool-use-id>toolu_%s</tool-use-id>\n"
            "<output-file>%s</output-file>\n<status>%s</status>\n"
            "<summary>tree switch test</summary>\n</task-notification>" % (job_id, job_id, out, status))
    return {"type": "user", "timestamp": timestamp, "message": {"role": "user", "content": text}}


def bts_stop(call_id, job_id, timestamp=BTS_T0):
    """A TaskStop call that stops the background merge job_id, and its result."""
    body = {"message": "Successfully stopped task: %s (%s)" % (job_id, BTS_MERGE), "task_id": job_id,
            "task_type": "local_bash", "command": BTS_MERGE}
    return [bts_use(call_id, "TaskStop", {"task_id": job_id}, timestamp),
            fg_result(call_id, json.dumps(body), {"message": body["message"], "task_id": job_id}, timestamp)]


def bts_agent(call_id, agent_id, out, timestamp=BTS_T0):
    """A background agent launched async in BTS_TREE, and its launch result."""
    tur = {"isAsync": True, "status": "async_launched", "agentId": agent_id, "outputFile": out}
    return [bts_use(call_id, "Agent", {"description": "tree switch test", "prompt": "tree switch test",
                                       "subagent_type": "general-purpose", "run_in_background": True}, timestamp),
            fg_result(call_id, "Async agent launched successfully.\nagentId: %s" % agent_id, tur, timestamp)]


def bts_text(text, timestamp):
    """A plain user message, which closes nothing."""
    return {"type": "user", "timestamp": timestamp, "message": {"role": "user", "content": text}}


# One transcript and one output file per state: (records, output text). None writes no output file. Each state is named
# by its own row, so a row's fixture is built by its name alone.
BTS_STATES = {
    "merge-live": (bts_merge_job("merge-live"), BTS_NOTE),
    "merge-finished": (bts_merge_job("merge-finished") + [bts_notice("job-merge-finished", "completed",
                                                                     bts_output("merge-finished"))], BTS_NOTE),
    "merge-stopped": (bts_merge_job("merge-stopped") + bts_stop("stop-merge-stopped", "job-merge-stopped"), BTS_NOTE),
    "sleep-live": (bts_launch("call-sleep-live", "sleep 600", "job-sleep-live", bts_output("sleep-live")),
                   "sleep output\n"),
    "mail-live": (bts_launch("call-mail-live", "mail wait", "job-mail-live", bts_output("mail-live")), "mail output\n"),
    "agent-live": (bts_agent("agent-call-live", "agent-live", bts_output("agent-live")), "agent output\n"),
    "exit-zero": (bts_merge_job("exit-zero"), "merge 4111: checks passed\n[exited with code 0]\n"),
    # Longer than the 64-byte tail, so the marker sits in the last bytes of a file whose start is cut off.
    "exit-one": (bts_merge_job("exit-one"), "merge 4111: " + "checks are slow, " * 12 + "\n[exited with code 1]\n"),
    "killed": (bts_merge_job("killed"), "merge 4111: stopped\n[killed]\n"),
    "missing": (bts_merge_job("missing"), None),
    "old": (bts_merge_job("old", timestamp=BTS_OLD) + [bts_text("ok", BTS_T0)], BTS_NOTE),
    "blank-last": (bts_merge_job("blank-last"), "merge 4111: step 1 of 3\n\n"),
    "midfile-end": (bts_merge_job("midfile-end"), "[exited with code 0]\nmore output came after the marker\n"),
    "empty": (bts_merge_job("empty"), ""),
    "long-live": (bts_merge_job("long-live"), "merge 4111: " + "still waiting on the checks, " * 12 + "\n"),
    # A cd-prefixed run launched from BTS_SECOND. Its run's folder is the cd target BTS_TREE, not the launch folder.
    "merge-cd-from-second": (bts_launch("call-merge-cd-from-second", "cd '%s' && %s" % (slash(BTS_TREE), BTS_MERGE),
                                        "job-merge-cd-from-second", bts_output("merge-cd-from-second"), cwd=BTS_SECOND),
                             BTS_NOTE),
    # The control: the same cd-prefixed run launched from BTS_TREE itself, so its folder is the launch folder too.
    "merge-cd-from-tree": (bts_launch("call-merge-cd-from-tree", "cd '%s' && %s" % (slash(BTS_TREE), BTS_MERGE),
                                      "job-merge-cd-from-tree", bts_output("merge-cd-from-tree")), BTS_NOTE),
    # A background merge in the linked worktree, so a reset that runs there reads the linked worktree's own folder.
    "merge-live-linked": (bts_launch("call-merge-live-linked", BTS_MERGE, "job-merge-live-linked",
                                     bts_output("merge-live-linked"), cwd=BTS_LINKED), BTS_NOTE),
}


def bts_git(tree, *args):
    """One git call in a fixture checkout. A failed call stops the fixture build, so no case reads a half-built tree."""
    done = run_vcs(tree, *args)
    if done.returncode != 0:
        raise RuntimeError("fixture setup failed: git %s in %s: %s" % (" ".join(args), tree, done.stderr))


def write_bts_fixtures():
    """Two real checkouts with two commits each, so a reset to HEAD~1 names a real parent. BTS_TREE also holds the refs
    the reset rows name: packed-probe and packed-tag-probe are packed before the second commit, which rewrites main as a
    loose ref, origin/main (a remote-tracking ref) and v1.0 (a tag) are loose refs made after the pack, and
    linked-probe is a loose branch checked out in the linked worktree BTS_LINKED. Then the output files of BTS_STATES
    and their transcripts. The empty folder NOGIT_PATH is made for the case that takes no git from the PATH."""
    commit = ("-c", "user.name=tree-switch", "-c", "user.email=tree-switch@example.invalid", "commit", "-q")
    for tree in (BTS_TREE, BTS_SECOND):
        if os.path.isdir(os.path.join(tree, ".git")):
            continue
        write(os.path.join(tree, "notes.txt"), "notes\n")
        bts_git(tree, "init", "-q", "-b", "main")
        bts_git(tree, "add", "notes.txt")
        bts_git(tree, *commit, "-m", "fixture one")
        if tree == BTS_TREE:
            bts_git(tree, "branch", "packed-probe")
            bts_git(tree, "tag", "packed-tag-probe")
            bts_git(tree, "pack-refs", "--all")
        write(os.path.join(tree, "notes.txt"), "notes, second commit\n")
        bts_git(tree, "add", "notes.txt")
        bts_git(tree, *commit, "-m", "fixture two")
        if tree == BTS_TREE:
            bts_git(tree, "update-ref", "refs/remotes/origin/main", "HEAD")
            bts_git(tree, "tag", "v1.0")
    if not os.path.exists(os.path.join(BTS_LINKED, ".git")):
        bts_git(BTS_TREE, "branch", "linked-probe")
        bts_git(BTS_TREE, "worktree", "add", "-q", BTS_LINKED, "linked-probe")
    os.makedirs(NOGIT_PATH, exist_ok=True)
    for name, (records, output) in BTS_STATES.items():
        write(bts_transcript(name), "\n".join(json.dumps(record) for record in records) + "\n")
        if output is not None:
            write(bts_output(name), output)


lazy_fixture([bts_transcript(name) for name in BTS_STATES] + [BTS_TREE, BTS_SECOND, BTS_LINKED, NOGIT_PATH],
             write_bts_fixtures)


def bts_refuse(name, command, state, cwd=BTS_TREE, lacks=(), **fields):
    """A call the new reason refuses. The reason names the rule, carries the new text, and names no target. state is a
    key of BTS_STATES, whose transcript the case reads, or None for a call with no transcript."""
    add(name, "deny", rule=FG_RULE, carries=BTS_CARRIES, lacks=BTS_LACKS + tuple(lacks), cwd=cwd,
        transcript=bts_transcript(state) if state else None, command=command, **fields)


def bts_allow(name, command, state, cwd=BTS_TREE, **fields):
    """A call the new reason lets through. state is a key of BTS_STATES, or None for a call with no transcript."""
    add(name, "allow", cwd=cwd, transcript=bts_transcript(state) if state else None, command=command, **fields)


# REFUSED. Each row runs in BTS_TREE with a live background merge in it, unless its cwd or command says otherwise.
bts_refuse("fg-bash-while-bg: tree switch: a detached checkout of a sha is refused while a background merge runs in its checkout",
           "git checkout --detach " + BTS_SHA, "merge-live", lacks=(BTS_SHA,))
bts_refuse("fg-bash-while-bg: tree switch: a switch to branch pr-head-probe is refused while a background merge runs in its checkout",
           "git switch " + BTS_BRANCH, "merge-live", lacks=(BTS_BRANCH,))
bts_refuse("fg-bash-while-bg: tree switch: a switch to main is refused while a background merge runs in its checkout",
           "git switch main", "merge-live")
bts_refuse("fg-bash-while-bg: tree switch: a mixed reset to the parent commit is refused while a background merge runs in its checkout",
           "git reset HEAD~1", "merge-live")
bts_refuse("fg-bash-while-bg: tree switch: a soft reset to the parent commit is refused while a background merge runs in its checkout",
           "git reset --soft HEAD~1", "merge-live")
bts_refuse("fg-bash-while-bg: tree switch: a reset to main, a loose branch of the checkout, is refused while a background merge runs in its checkout",
           "git reset main", "merge-live", lacks=("main",))
bts_refuse("fg-bash-while-bg: tree switch: a reset to a hex sha is refused while a background merge runs in its checkout",
           "git reset " + BTS_SHA, "merge-live", lacks=(BTS_SHA,))
bts_refuse("fg-bash-while-bg: tree switch: a reset to a branch that exists only in packed-refs is refused while a background merge runs in its checkout",
           "git reset packed-probe", "merge-live", lacks=("packed-probe",))
bts_refuse("fg-bash-while-bg: tree switch: a reset to a loose remote-tracking branch, origin/main, is refused while a background merge runs in its checkout",
           "git reset origin/main", "merge-live", lacks=("origin/main",))
bts_refuse("fg-bash-while-bg: tree switch: a soft reset to a loose remote-tracking branch, origin/main, is refused while a background merge runs in its checkout",
           "git reset --soft origin/main", "merge-live", lacks=("origin/main",))
bts_refuse("fg-bash-while-bg: tree switch: a reset to a loose tag, v1.0, is refused while a background merge runs in its checkout",
           "git reset v1.0", "merge-live", lacks=("v1.0",))
bts_refuse("fg-bash-while-bg: tree switch: a reset to a tag that exists only in packed-refs is refused while a background merge runs in its checkout",
           "git reset packed-tag-probe", "merge-live", lacks=("packed-tag-probe",))
bts_refuse("fg-bash-while-bg: tree switch: a reset to a branch checked out in a linked worktree is refused while a background merge runs in that worktree",
           "git reset linked-probe", "merge-live-linked", cwd=BTS_LINKED, lacks=("linked-probe",))
bts_refuse("fg-bash-while-bg: tree switch: a checkout of a branch through git -C from another folder is refused while a background merge runs in that checkout",
           "git -C '%s' checkout %s" % (slash(BTS_TREE), BTS_BRANCH), "merge-live", cwd=NOGIT, lacks=(BTS_BRANCH,))
bts_refuse("fg-bash-while-bg: tree switch: a cd into the checkout and then a checkout of a branch is refused while a background merge runs in it",
           "cd '%s' && git checkout %s" % (slash(BTS_TREE), BTS_BRANCH), "merge-live", cwd=NOGIT, lacks=(BTS_BRANCH,))
bts_refuse("fg-bash-while-bg: tree switch: a switch with --orphan is refused while a background merge runs in its checkout",
           "git switch --orphan orphan-probe", "merge-live", lacks=("orphan-probe",))
bts_refuse("fg-bash-while-bg: tree switch: a new branch from origin with -b is refused while a background merge runs in its checkout",
           "git checkout -b new-from-origin origin/" + BTS_BRANCH, "merge-live", lacks=("new-from-origin", BTS_BRANCH))
bts_refuse("fg-bash-while-bg: tree switch: a new branch from a sha with switch -c is refused while a background merge runs in its checkout",
           "git switch -c new-from-sha " + BTS_SHA, "merge-live", lacks=("new-from-sha", BTS_SHA))
bts_refuse("fg-bash-while-bg: tree switch: a switch with run_in_background true is refused while a background merge runs in its checkout",
           "git switch " + BTS_BRANCH, "merge-live", lacks=(BTS_BRANCH,), run_in_background=True)
bts_refuse("fg-bash-while-bg: tree switch: a detached checkout of a sha is still refused with an empty folder on PATH",
           "git checkout --detach " + BTS_SHA, "merge-live", lacks=(BTS_SHA,), env_path=NOGIT_PATH)
bts_refuse("fg-bash-while-bg: tree switch: a switch to a dotted branch name, release-1.2, is refused while a background merge runs in its checkout",
           "git switch release-1.2", "merge-live", lacks=("release-1.2",))
bts_refuse("fg-bash-while-bg: tree switch: a checkout in the cd target is refused when the background cd merge was launched from another folder",
           "git checkout " + BTS_BRANCH, "merge-cd-from-second", lacks=(BTS_BRANCH,))
bts_refuse("fg-bash-while-bg: tree switch: a checkout in the folder of a background cd merge launched there is refused",
           "git checkout " + BTS_BRANCH, "merge-cd-from-tree", lacks=(BTS_BRANCH,))

# REFUSED on liveness. The output file is there and holds no end marker, or it is empty, or its marker is not last.
bts_refuse("fg-bash-while-bg: tree switch: a background merge whose output ends mid-file with a marker and more output is refused",
           "git switch " + BTS_BRANCH, "midfile-end", lacks=(BTS_BRANCH,))
bts_refuse("fg-bash-while-bg: tree switch: a background merge whose output ends in a blank line is refused",
           "git switch " + BTS_BRANCH, "blank-last", lacks=(BTS_BRANCH,))
bts_refuse("fg-bash-while-bg: tree switch: a background merge whose output file is empty is refused",
           "git switch " + BTS_BRANCH, "empty", lacks=(BTS_BRANCH,))
bts_refuse("fg-bash-while-bg: tree switch: a background merge whose long output holds no end marker is refused",
           "git switch " + BTS_BRANCH, "long-live", lacks=(BTS_BRANCH,))

# ALLOWED. Reads, new branches with no start point, detaches with no target, path-only resets that touch the index, and
# the same command in another checkout.
bts_allow("fg-bash-while-bg: tree switch: a read, git log, is allowed while a background merge runs in its checkout",
          "git log --oneline -3", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: a read of a revision, git show HEAD:notes.txt, is allowed while a background merge runs",
          "git show HEAD:notes.txt", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: the same detached checkout in a second checkout is allowed while a merge runs in the first",
          "git checkout --detach " + BTS_SHA, "merge-live", cwd=BTS_SECOND)
bts_allow("fg-bash-while-bg: tree switch: checkout -b with no start point is allowed while a background merge runs in its checkout",
          "git checkout -b new-probe", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: switch -c with no start point is allowed while a background merge runs in its checkout",
          "git switch -c new-probe", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: checkout -B with no start point is allowed while a background merge runs in its checkout",
          "git checkout -B new-probe", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: checkout -b with start point HEAD is allowed while a background merge runs in its checkout",
          "git checkout -b new-probe HEAD", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: checkout --orphan is allowed while a background merge runs in its checkout",
          "git checkout --orphan orphan-probe", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: checkout --detach with no target is allowed while a background merge runs in its checkout",
          "git checkout --detach", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: switch --detach with no target is allowed while a background merge runs in its checkout",
          "git switch --detach", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed once its background merge has its completion notice",
          "git switch " + BTS_BRANCH, "merge-finished")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed once TaskStop has stopped its background merge",
          "git switch " + BTS_BRANCH, "merge-stopped")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed while only a background sleep runs in its checkout",
          "git switch " + BTS_BRANCH, "sleep-live")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed while only a background mail wait runs in its checkout",
          "git switch " + BTS_BRANCH, "mail-live")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed while only a background agent runs",
          "git switch " + BTS_BRANCH, "agent-live")
bts_allow("fg-bash-while-bg: tree switch: a switch from an agent, with agent_id and agent_type, is not judged while a merge runs",
          "git switch " + BTS_BRANCH, "merge-live", agent_id="agent-own-call", agent_type="general-purpose")
bts_allow("fg-bash-while-bg: tree switch: a switch with no transcript is allowed",
          "git switch " + BTS_BRANCH, None)
bts_allow("fg-bash-while-bg: tree switch: a checkout in the launch folder is allowed when the background cd merge's run is in another folder",
          "git checkout " + BTS_BRANCH, "merge-cd-from-second", cwd=BTS_SECOND)
bts_allow("fg-bash-while-bg: tree switch: a reset of a path, git reset src, is allowed while a background merge runs in its checkout",
          "git reset src", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: a reset of one path to a revision, git reset HEAD~1 file.txt, is allowed while a background merge runs",
          "git reset HEAD~1 file.txt", "merge-live")
bts_allow("fg-bash-while-bg: tree switch: a reset of a word that is no ref and no revision, git reset docs, is allowed while a background merge runs",
          "git reset docs", "merge-live")

# ALLOWED on liveness: an end marker that is last, a missing output file, and a launch more than 24 h before the newest timestamp.
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed once a short output file ends with an exit 0 marker",
          "git switch " + BTS_BRANCH, "exit-zero")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed once a long output file ends with an exit 1 marker",
          "git switch " + BTS_BRANCH, "exit-one")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed once the output file ends with a killed marker",
          "git switch " + BTS_BRANCH, "killed")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed when the background merge's output file is missing",
          "git switch " + BTS_BRANCH, "missing")
bts_allow("fg-bash-while-bg: tree switch: a switch is allowed when the background merge started more than 24 h before the newest timestamp",
          "git switch " + BTS_BRANCH, "old")


def bts_scope_check(holds, lacks, path, state):
    """The fixture file holds its state: each needle is in it, and no needle that the state must not hold."""
    def check():
        if not os.path.isfile(path):
            return False, "the %s fixture is not written" % state
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for needle in holds:
            if needle not in text:
                return False, "the %s fixture does not hold %r" % (state, needle)
        for needle in lacks:
            if needle in text:
                return False, "the %s fixture holds %r, which its state must not" % (state, needle)
        return True, "the %s fixture holds its state" % state
    return check


def bts_refs_check():
    """The BTS_TREE refs the reset rows name. packed-probe and packed-tag-probe are lines of packed-refs with no loose
    file, so their rows read packed-refs. main, origin/main and v1.0 are loose files, so their rows read a loose ref.
    None of the five names is a branch under refs/heads/, so a reader that looks only there, as the mutant does, misses
    every row that names a tag or a remote-tracking ref."""
    git = os.path.join(BTS_TREE, ".git")
    packed = os.path.join(git, "packed-refs")
    if not os.path.isfile(packed):
        return False, "the bts tree has no packed-refs file"
    with open(packed, encoding="utf-8") as handle:
        lines = [line.rstrip() for line in handle]
    for ref in ("refs/heads/packed-probe", "refs/tags/packed-tag-probe"):
        if not any(line.endswith(ref) for line in lines):
            return False, "packed-refs does not name %s" % ref
        if os.path.exists(os.path.join(git, *ref.split("/"))):
            return False, "%s is a loose file, so its packed row would read a loose ref" % ref
    for ref in ("refs/heads/main", "refs/remotes/origin/main", "refs/tags/v1.0"):
        if not os.path.isfile(os.path.join(git, *ref.split("/"))):
            return False, "%s is not a loose file, so its row would read packed-refs" % ref
    for name in ("origin/main", "v1.0", "packed-tag-probe"):
        if os.path.exists(os.path.join(git, "refs", "heads", *name.split("/"))):
            return False, "refs/heads/%s is a loose file, so the mutant would read a branch for it" % name
        if any(line.endswith("refs/heads/" + name) for line in lines):
            return False, "packed-refs names refs/heads/%s, so the mutant would read a branch for it" % name
    return True, ("the bts tree holds packed-probe and packed-tag-probe in packed-refs only, main, origin/main and v1.0 "
                  "as loose files, and no branch of those three names")


def bts_linked_check():
    """The linked worktree's .git is a file that names a gitdir with a commondir, and that common folder holds
    linked-probe as a loose ref, so the linked row reads the common folder through the commondir file."""
    dotgit = os.path.join(BTS_LINKED, ".git")
    if not os.path.isfile(dotgit):
        return False, "the linked worktree's .git is not a file"
    with open(dotgit, encoding="utf-8") as handle:
        gitdir = os.path.join(BTS_LINKED, handle.read().split("gitdir:", 1)[1].strip())
    if not os.path.isfile(os.path.join(gitdir, "commondir")):
        return False, "the linked worktree's gitdir has no commondir file"
    if not os.path.isfile(os.path.join(BTS_TREE, ".git", "refs", "heads", "linked-probe")):
        return False, "linked-probe is not a loose ref in the common folder"
    return True, "the linked worktree names its common folder, which holds linked-probe as a loose ref"


BTS_SCOPE_CHECKS = (
    ("fg-bash-while-bg scope: the merge-live transcript holds a background merge in its checkout with no notice",
     bts_scope_check(('"backgroundTaskId": "job-merge-live"', BTS_MERGE, '"cwd"'), ("<task-notification>",),
                     bts_transcript("merge-live"), "merge-live")),
    ("fg-bash-while-bg scope: the old transcript holds a launch before BTS_T0 and a newer record at BTS_T0",
     bts_scope_check((BTS_OLD, BTS_T0), ("<task-notification>",), bts_transcript("old"), "old")),
    ("fg-bash-while-bg scope: the merge-cd-from-second transcript launches from the second checkout and cd's into the first",
     bts_scope_check(('"backgroundTaskId": "job-merge-cd-from-second"', "cd '%s' && %s" % (slash(BTS_TREE), BTS_MERGE),
                      '"cwd": "%s' % json.dumps(BTS_SECOND)[1:-1]), ("<task-notification>",),
                     bts_transcript("merge-cd-from-second"), "merge-cd-from-second")),
    ("fg-bash-while-bg scope: the merge-cd-from-tree transcript launches from the first checkout and cd's into it",
     bts_scope_check(('"backgroundTaskId": "job-merge-cd-from-tree"', "cd '%s' && %s" % (slash(BTS_TREE), BTS_MERGE),
                      '"cwd": "%s' % json.dumps(BTS_TREE)[1:-1]), ("<task-notification>",),
                     bts_transcript("merge-cd-from-tree"), "merge-cd-from-tree")),
    ("fg-bash-while-bg scope: the missing state has a transcript and no output file",
     (lambda: (True, "the missing state has no output file") if not os.path.exists(bts_output("missing"))
      else (False, "the missing state's output file exists, so the missing-file case reads a file that is there"))),
    ("fg-bash-while-bg scope: the bts tree holds its packed refs in packed-refs only, and its loose refs as loose files",
     bts_refs_check),
    ("fg-bash-while-bg scope: the linked worktree's .git names a common folder that holds linked-probe as a loose ref",
     bts_linked_check),
    ("fg-bash-while-bg scope: the merge-live-linked transcript launches from the linked worktree folder",
     bts_scope_check(('"backgroundTaskId": "job-merge-live-linked"', BTS_MERGE, '"cwd": "%s' % json.dumps(BTS_LINKED)[1:-1]),
                     ("<task-notification>",), bts_transcript("merge-live-linked"), "merge-live-linked")),
)
for _bts_label, _bts_check in BTS_SCOPE_CHECKS:
    LOG_FAMILY[_bts_label] = FAMILY
LOG_CHECKS = LOG_CHECKS + BTS_SCOPE_CHECKS
