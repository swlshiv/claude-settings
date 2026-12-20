# section 43896
FAMILY = "verdict-claim-needs-run"  # a send that forecasts a check's verdict needs its run this turn, or a cite (rule verdict-claim-needs-run)
# The send side of the verdict-claim guard (decision claims-carry-backing). A send that forecasts a check's verdict, such as
# "CI will pass.", is refused unless this turn ran the file it names, or the send carries a `(test path::name)` or `(read path)`
# cite that backs it. A read of the file is no run. The sends are the three send tools and a Bash or PowerShell `mail send`,
# all judged through hooks/send_text.py (send_texts), the one reader of a send's text. Each DENY row is refused on this rule;
# each ALLOW row passes with nothing printed. The log checks at the end read the stderr of a run, which a row cannot.
#
# The fixture repo commits one test file, so a cite can back at head. The transcripts come from the shared record builders
# (role_said, role_use, role_result), so a case differs from another only in its message and its transcript.
VC_RULE = "verdict-claim-needs-run"
VC_REPO = os.path.join(ROOT, "verdict-claim-repo")  # a real checkout: VC_FILE is committed at head
VC_FILE = "hooks/test_claim_fixture.py"
VC_FILE_TEXT = "def case_refuses_it():\n    assert True\n"
VC_BODY = "claim-body.md"  # a message file in the checkout, read by `--body-file` against the payload's cwd
VC_TDIR = os.path.join(ROOT, "verdict-claim-transcripts")
VC_TARGET = "peer-lane"
VC_SESSION = "session_vcclaim0001"
VC_CCD = "mcp__ccd_session_mgmt__send_message"
VC_REMOTE = "mcp__claude-code-remote__send_message"
VC_OWNER = "Check the send gate and report."
VC_NAMED = "The check " + VC_FILE + " will refuse it."  # a forecast that names its file and has no run or cite
VC_CI = "CI will pass."  # a forecast that names no file: only a cite can back it
VC_MISSING = os.path.join(VC_TDIR, "missing.jsonl")  # never written: the unreadable transcript
VC_DOC = "docs/backing-notes.md"  # a Markdown file at head: not Python, so a test cite to it matches by whole word
VC_ABSENT = "hooks/test_absent.py"  # never committed: a cite to it names no file at head
VC_DOC_TEXT = "# Backing\n\nA claim is backed by a cite that names the Backing rule.\n"


def build_vc_repo():
    make_repo(VC_REPO, {VC_FILE: VC_FILE_TEXT, VC_BODY: VC_CI + "\n", VC_DOC: VC_DOC_TEXT})


lazy_fixture([VC_REPO], build_vc_repo)


def vc_transcript(name):
    return os.path.join(VC_TDIR, name + ".jsonl")


def vc_bash(tool_id, command):
    """One Bash call and its result, as a record pair."""
    return [role_use(tool_id, "Bash", {"command": command}), role_result(tool_id, "ok")]


# The owner's turn opens with a typed message. Each transcript is that turn, with the calls the case names.
VC_TURNS = {
    "none": [role_said(VC_OWNER)],
    "run": [role_said(VC_OWNER)] + vc_bash("v1", "python3 hooks/test_claim_fixture.py"),
    "run-unittest": [role_said(VC_OWNER)] + vc_bash("v2", "python3 -m unittest discover -s hooks -p test_claim_fixture.py"),
    "run-verdict": [role_said(VC_OWNER)] + vc_bash("v3", "verdict python3 hooks/test_claim_fixture.py"),
    "run-compile-queue": [role_said(VC_OWNER)] + vc_bash("v8", "compile-queue run -- python3 hooks/test_guard.py"),
    "run-node-id": [role_said(VC_OWNER)] + vc_bash("v9", "pytest hooks/test_guard.py::test_x"),
    "run-module-pytest": [role_said(VC_OWNER)]
    + vc_bash("v10", "python3 -m pytest tests/guard/s43896-verdict-claim-send.py::case_x -q"),
    "run-module": [role_said(VC_OWNER)] + vc_bash("v11", "python3 -m unittest hooks.test_guard"),
    "read": [role_said(VC_OWNER), role_use("r1", "Read", {"file_path": VC_FILE}), role_result("r1", VC_FILE_TEXT)],
    "cat": [role_said(VC_OWNER)] + vc_bash("v4", "cat hooks/test_claim_fixture.py"),
    "py-compile": [role_said(VC_OWNER)] + vc_bash("v5", "python3 -m py_compile hooks/test_claim_fixture.py"),
    "other-run": [role_said(VC_OWNER)] + vc_bash("v6", "python3 hooks/test_other.py"),
    # The run is in the owner's first turn; the second turn holds no call, so the claim in it has no run.
    "earlier-run": ([role_said(VC_OWNER)] + vc_bash("v7", "python3 hooks/test_claim_fixture.py")
                    + [role_said("Now report on the check.")]),
}


def write_vc_transcripts():
    os.makedirs(VC_TDIR, exist_ok=True)
    for name, lines in VC_TURNS.items():
        with open(vc_transcript(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(json.dumps(line) if isinstance(line, dict) else line for line in lines) + "\n")


lazy_fixture([VC_TDIR], write_vc_transcripts)


def vc_fields(tool, text):
    """The tool input of a send: SendMessage names its peer in `to`, the two MCP send tools name it in `session_id`."""
    if tool == "SendMessage":
        return {"to": VC_TARGET, "message": text}
    return {"session_id": VC_SESSION, "message": text}


def vc_send(name, text, expected="deny", transcript=None, cwd=NOGIT, tool="SendMessage", **extra):
    """A send judged by the rule: a deny names the rule, an allow prints nothing."""
    add("verdict-claim-send: " + name, expected, rule=VC_RULE if expected == "deny" else None, tool=tool, cwd=cwd,
        transcript=transcript, silent=expected == "allow", **extra, **vc_fields(tool, text))


def vc_shell(name, command, expected="deny", transcript=None, cwd=NOGIT, tool="Bash"):
    """A Bash or PowerShell call judged by the rule. Only a mail send's body is text the rule reads."""
    add("verdict-claim-shell: " + name, expected, rule=VC_RULE if expected == "deny" else None, tool=tool, cwd=cwd,
        transcript=transcript, silent=expected == "allow", command=command)


# REFUSED: a forecast of a check's verdict with no run this turn and no cite. Each form is one the old guard named.
vc_send("CI will pass, with no file, run or cite", VC_CI)
vc_send("a plain guard forecast with no run or cite is refused", "The guard will refuse it.")
vc_send("a named file's forecast with no run in this turn", VC_NAMED, transcript=vc_transcript("none"),
        carries=(("(test", "(read"),))  # the refusal names the cite forms a send can carry
vc_send("a pull request number forecast with no cite", "PR #1516 will pass. See http://example.invalid/checks.")
vc_send("would: a guard would block it", "The guard would block it.")
vc_send("should: a check should reject this", "The check should reject this.")
vc_send("won't: a check won't allow the send", "The check won't allow the send.")
vc_send("'ll with let it through", "The check'll let it through.")
vc_send("a curly apostrophe in won't does not hide the forecast", "CI won’t pass.")
vc_send("a curly apostrophe in 'll does not hide the forecast", "The guard’ll refuse it.")
vc_send("a passive forecast, named by its check after by", "The change will be refused by the check.")
vc_send("an adverb between the forecast and the verb", "The check will probably refuse it.")
vc_send("not before a bare verb that ends the sentence", "The check will not pass.")
vc_send("a bullet line that forecasts", "Status:\n- The check will refuse it.")
vc_send("an unquoted forecast beside a blockquote is still refused", "> The owner asked.\n\nThe guard will refuse it.")
vc_send("a lone apostrophe does not hide the forecast", "Owner's note: the check will refuse it without the stop.")
vc_send("a code span around the subject does not hide the forecast", "`CI` will pass.")
vc_send("a code span around a guard subject does not hide the forecast", "The `guard` will refuse it.")
vc_send("a cite to an absent file backs nothing", VC_NAMED + " (test hooks/test_missing.py::case_refuses_it)", cwd=VC_REPO)
vc_send("a cite whose name is not defined at head backs nothing", VC_NAMED + " (test %s::case_missing)" % VC_FILE,
        cwd=VC_REPO)
vc_send("a read cite the claim does not name backs nothing", "The check will refuse it. (read %s)" % VC_FILE, cwd=VC_REPO)
vc_send("a read of the named file in this turn is no run", VC_NAMED, transcript=vc_transcript("read"))
vc_send("cat of the named file is no run", VC_NAMED, transcript=vc_transcript("cat"))
vc_send("py_compile of the named file is no run", VC_NAMED, transcript=vc_transcript("py-compile"))
vc_send("a run in an earlier turn does not clear a later claim", VC_NAMED, transcript=vc_transcript("earlier-run"))
vc_send("a run of another file does not clear the claim", VC_NAMED, transcript=vc_transcript("other-run"))
vc_send("the same forecast through mcp__claude-code-remote__send_message is refused", VC_CI, tool=VC_REMOTE)
vc_send("the same forecast through mcp__ccd_session_mgmt__send_message is refused", VC_CI, tool=VC_CCD)

vc_shell("a heredoc mail send of a forecast is refused",
         "bin/mail send --to peer-lane --kind inform <<'EOF'\nCI will pass.\nEOF")
vc_shell("--body-file names a file that the payload's cwd holds",
         "bin/mail send --to peer-lane --kind inform --body-file " + VC_BODY, cwd=VC_REPO)
vc_shell("python3 bin/mail send with an echo piped into --body-file -",
         'echo "CI will pass." | python3 bin/mail send --to peer-lane --kind inform --body-file -')
vc_shell("mail.cmd send with an echo piped into --body-file -",
         'echo "CI will pass." | mail.cmd send --to peer-lane --kind inform --body-file -')
vc_shell("an env prefix before bin/mail send",
         "MAILBOX_REPO=/x/repo bin/mail send --to peer-lane --kind inform <<'EOF'\nCI will pass.\nEOF")
vc_shell("a path to bin/mail send",
         "/x/repo/bin/mail send --to peer-lane --kind inform <<'EOF'\nCI will pass.\nEOF")
vc_shell("PowerShell: bin\\mail.cmd send with --body-file",
         "bin\\mail.cmd send --to peer-lane --kind inform --body-file " + VC_BODY, cwd=VC_REPO, tool="PowerShell")

# ALLOWED: a cite that backs the forecast, or a run of the named file in this turn.
vc_send("a test cite that names a test at head backs the forecast",
        VC_NAMED + " (test %s::case_refuses_it)" % VC_FILE, expected="allow", cwd=VC_REPO)
vc_send("a read cite that names the claimed file backs the forecast",
        VC_NAMED + " (read %s)" % VC_FILE, expected="allow", cwd=VC_REPO)
vc_send("a CI forecast with a test cite that names a test at head backs it",
        VC_CI + " (test %s::case_refuses_it)" % VC_FILE, expected="allow", cwd=VC_REPO)
vc_send("a test cite to a non-Python file that holds its name backs the forecast",
        VC_CI + " (test %s::Backing)" % VC_DOC, expected="allow", cwd=VC_REPO)
vc_send("a run of the named file in this turn backs the forecast", VC_NAMED, expected="allow",
        transcript=vc_transcript("run"))
vc_send("a unittest discover run of the file in this turn backs the forecast", VC_NAMED, expected="allow",
        transcript=vc_transcript("run-unittest"))
vc_send("a verdict-wrapped run of the file in this turn backs the forecast", VC_NAMED, expected="allow",
        transcript=vc_transcript("run-verdict"))
vc_send("a compile-queue run with -- before the command backs the forecast", "The check hooks/test_guard.py will pass.",
        expected="allow", transcript=vc_transcript("run-compile-queue"))
vc_send("a pytest node id run of the file backs the forecast", "The check hooks/test_guard.py will pass.",
        expected="allow", transcript=vc_transcript("run-node-id"))
vc_send("a python -m pytest node id run of the file backs the forecast",
        "The check tests/guard/s43896-verdict-claim-send.py will pass.", expected="allow",
        transcript=vc_transcript("run-module-pytest"))
vc_send("a python -m unittest module run of the file backs the forecast", "The check hooks/test_guard.py will pass.",
        expected="allow", transcript=vc_transcript("run-module"))
vc_shell("a heredoc mail send whose claim a run this turn backs",
         "bin/mail send --to peer-lane --kind inform <<'EOF'\nThe check " + VC_FILE + " will refuse it.\nEOF",
         expected="allow", transcript=vc_transcript("run"))

# ALLOWED: the false alarms. A question, a past report, a quote, a fence, another subject and an ask word are no claim.
vc_send("a yes/no question with a forecast is no claim", "Will the check refuse it?", expected="allow")
vc_send("a do-you-think question with a forecast is no claim", "Do you think the guard will refuse it?", expected="allow")
vc_send("a which question is no claim", "Which check will fail?", expected="allow")
vc_send("a which question with a short question after it is no claim", "Which check will fail. Do you know?",
        expected="allow")
vc_send("an ask word before the forecast is no claim", "Verify the check will pass it.", expected="allow")
vc_send("whether before the forecast is no claim", "Whether the check will refuse it is unknown.", expected="allow")
vc_send("a forecast of the actor's own act is no claim", "I will block it until the check is green.", expected="allow")
vc_send("a past report is no claim", "The check refused it at 16:20 without the stop.", expected="allow")
vc_send("a forecast in a fenced block is no claim", "Result:\n```\nThe check will refuse it.\n```", expected="allow")
vc_send("a forecast in double quotes is no claim", 'He wrote "The check will refuse it." in the note.', expected="allow")
vc_send("a blockquoted forecast is quoted, not a claim", "> The guard will refuse it.\n\nAgreed.", expected="allow")
vc_send("a code span that only quotes a forecast is no claim", "The string `CI will pass` appears in the log.",
        expected="allow")
vc_send("a forecast whose subject is no check is no claim", "The owner will pass it along.", expected="allow")
vc_send("a bare verb followed by a word is no claim", "The hook will catch OSError.", expected="allow")
vc_send("an imperative that asks for a test of a forecast is no claim", "Add a test so that the guard will refuse it.",
        expected="allow")
vc_send("a request to make sure a check passes is no claim", "Please make sure CI will pass.", expected="allow")
vc_send("a spec sentence with a when clause is no claim", "The new rule should refuse it when the file is missing.",
        expected="allow")
vc_send("a send with no forecast word reads no transcript", "The check refuses it without the stop.", expected="allow",
        transcript=VC_MISSING)
vc_shell("an echo that only quotes mail send is no send",
         "echo \"bin/mail send --to peer-lane --kind inform --body 'CI will pass.'\"", expected="allow")
vc_shell("bin/mail read is no send", "bin/mail read --addr cloud/session_a", expected="allow")
vc_shell("bin/mail take is no send", "bin/mail take abc", expected="allow")
vc_shell("a blockquoted forecast in a heredoc mail send is quoted, not a claim",
         "bin/mail send --to peer-lane --kind inform <<'EOF'\n> The guard will refuse it.\n\nAgreed.\nEOF", expected="allow")


# Checks run after the cases. The first two read a run's stderr; the copy checks hold the guard's copies to their homes.
# The send is written as the harness writes it, with the guard's own environment.
def vc_guard_run(payload):
    """The guard's stdout and its non-blank stderr lines for one payload, run as the suite runs it."""
    env = dict(os.environ)
    env["CLAUDE_CONFIG_DIR"] = CFG
    for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_PROJECT_DIR",
                 "CLAUDE_SCRATCHPAD_BASE", "CLAUDE_CODE_REMOTE"):
        env.pop(name, None)
    env["CLAUDE_GUARD_ROOT_PID"] = str(os.getpid())
    got = subprocess.run(guard_start(), input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=120)
    return got.stdout.strip(), [line for line in got.stderr.splitlines() if line.strip()]


def vc_send_payload(text, transcript):
    return {"tool_name": "SendMessage", "tool_input": {"to": VC_TARGET, "message": text}, "cwd": NOGIT,
            "transcript_path": transcript}


def vc_unreadable_check():
    """A forecast whose transcript cannot be read is allowed, with one stderr line and no printed verdict."""
    out, err = vc_guard_run(vc_send_payload(VC_NAMED, VC_MISSING))
    if out:
        return False, "the send printed %r; an unreadable transcript allows it with no printed verdict" % out[:80]
    if len(err) != 1:
        return False, "want one stderr line for an unreadable transcript, got %d: %r" % (len(err), err[:2])
    return True, "an unreadable transcript allows the forecast and prints one stderr line"


def vc_no_read_check():
    """A send with no forecast word reads no transcript: an unreadable one prints nothing."""
    out, err = vc_guard_run(vc_send_payload("The check refuses it without the stop.", VC_MISSING))
    if out or err:
        return False, "a send with no forecast word printed %r and %r; it should read no transcript" % (out[:80], err[:2])
    return True, "a send with no forecast word reads no transcript and prints nothing"


def vc_opener_check():
    """The guard's opener pattern copies ten words of lint/_clause.py's tuples. Each copied word must still be one of them."""
    import _clause
    import guard_send_verdict
    match = re.search(r"\(\?:([^)]*)\)", guard_send_verdict._OPENER.pattern)
    if match is None:
        return False, "scope: the guard's _OPENER holds no (?:...) alternation to read the words from"
    words = match.group(1).split("|")
    if len(words) != 10:
        return False, "scope: the guard's _OPENER holds %d words, not the ten this check reads: %r" % (len(words), words)
    homes = set(_clause._DO) | set(_clause._MODALS) | set(_clause._BE)
    for word in words:
        if word not in homes:
            return False, ("the guard's opener word %r is in no lint/_clause.py tuple (_DO, _MODALS, _BE), so the copy "
                           "drifted from its home" % word)
    return True, "the guard's ten opener words are lint/_clause.py words"


def vc_parity_check():
    """A read cite backs a claim by the same file-at-head rule in the send guard and in RouteClaimReader.judge. Each
    fixture names its file in the claim, so the guard's own naming condition holds and only the file-at-head rule differs."""
    import guard_send_verdict
    materialize(VC_REPO)
    stale = guard_send_verdict._stale_cites()
    files = run_vcs(VC_REPO, "ls-files").stdout.split()
    rng = namedtuple("Rng", "head batch")("HEAD", {"HEAD:" + name: name for name in files})
    reader = stale.RouteClaimReader()
    fixtures = (
        ("The check %s will refuse it. (test %s::case_refuses_it)" % (VC_FILE, VC_FILE), True),
        ("The check %s will refuse it. (test %s::case_refuses_it)" % (VC_ABSENT, VC_ABSENT), False),
        ("The check %s will refuse it. (read %s)" % (VC_FILE, VC_FILE), True),
        ("The check %s will refuse it. (read %s)" % (VC_ABSENT, VC_ABSENT), False),
    )
    for sentence, want in fixtures:
        guard_backs = guard_send_verdict.cite_backs(sentence, VC_REPO, stale)
        judge_backs = reader.judge(rng, sentence, []) is None
        if guard_backs != want or judge_backs != want:
            return False, ("the send guard backs %s and RouteClaimReader.judge backs %s, want %s, for %r: the file-at-head "
                           "rule drifted" % (guard_backs, judge_backs, want, sentence))
    return True, "the send guard and RouteClaimReader.judge agree on a read or test cite's file at head"


VC_LOG_CHECKS = (
    ("verdict-claim-send: an unreadable transcript allows the forecast and prints one stderr line", vc_unreadable_check),
    ("verdict-claim-send: a send with no forecast word reads no transcript and prints nothing", vc_no_read_check),
    ("verdict-claim-copy: the guard's ten opener words are lint/_clause.py words", vc_opener_check),
    ("verdict-claim-copy: the guard and RouteClaimReader.judge agree on a cite's file at head", vc_parity_check),
)
# LOG_CHECKS_EXTRA joined LOG_CHECKS in section 40805, so these join LOG_CHECKS directly, with their family set here.
for _label, _check in VC_LOG_CHECKS:
    LOG_FAMILY[_label] = FAMILY
LOG_CHECKS = LOG_CHECKS + VC_LOG_CHECKS
