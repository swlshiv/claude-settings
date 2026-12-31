# section 44450
FAMILY = "audit-reads-pages"  # the audit agent reads the window files: no interpreter takes the transcript as input
# Rule audit-reads-pages (decision precompact-handoff, item 16). It judges a shell call of an agent whose own brief opens
# with `Audit:` and holds a `Window files:` line. The transcript is known by its file name, <session_id>.jsonl. Each check
# sends the whole PreToolUse payload to the guard. The session's transcript, its agents' own transcripts and a second
# session's transcript are built under ROOT, one folder with a space in its name. vc_guard_run is section 43896's.
AR_RULE = "audit-reads-pages"
AR_SID = "9c2b7a10-1111-4222-8333-444455556666"
AR_OTHER_SID = "0f0f0f0f-aaaa-4bbb-8ccc-ddddeeeeffff"
AR_DIR = slash(os.path.join(ROOT, "audit-reads", "my projects"))  # a space, so a path needs its quotes
AR_T = "%s/%s.jsonl" % (AR_DIR, AR_SID)
AR_OTHER = "%s/%s.jsonl" % (AR_DIR, AR_OTHER_SID)
AR_WINDOW = "%s/%s.1.window" % (AR_DIR, AR_SID)
AR_BRIEF = ("Audit: compare this session's handoff with its transcript. Read only.\n\nTranscript: %s\n"
            "Window files: %s\nBoundary: line 1\n" % (AR_T, AR_WINDOW))
AR_BRIEFS = {  # agent id -> its brief; None leaves the agent with no transcript of its own
    "a7f3c9e10b2d4e581": AR_BRIEF,
    "a7f3c9e10b2d4e582": "Read the transcript at %s and report what failed.\n" % AR_T,
    "a7f3c9e10b2d4e583": "Audit: check the handoff against the repo. Transcript: %s\n" % AR_T,
    "a7f3c9e10b2d4e584": "Review this.\n\n> Audit: quoted\nWindow files: %s\n" % AR_WINDOW,
    "a7f3c9e10b2d4e585": None,
}
AR_AUDIT, AR_PLAIN, AR_NO_PAGES, AR_QUOTED, AR_LOST = AR_BRIEFS
AR_GARBLED = "a7f3c9e10b2d4e586"  # its transcript is on disk and is not JSON


def ar_build():
    said = lambda text: json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n"
    for path in (AR_T, AR_OTHER, AR_WINDOW):
        write(path, said("hello"))
    for agent, brief in AR_BRIEFS.items():
        if brief is not None:
            write("%s/%s/subagents/agent-%s.jsonl" % (AR_DIR, AR_SID, agent), said(brief))
    write("%s/%s/subagents/agent-%s.jsonl" % (AR_DIR, AR_SID, AR_GARBLED), "{not json\n")


def ar_run(command, agent=AR_AUDIT, tool="Bash", tool_input=None):
    """(decision, reason) of one call. `agent` None is the main session's call."""
    if not os.path.isfile(AR_T):
        ar_build()
    payload = {"tool_name": tool, "tool_input": tool_input or {"command": command}, "cwd": NOGIT,
               "session_id": AR_SID, "transcript_path": AR_T}
    if agent:
        payload.update(agent_id=agent, agent_type="Explore")
    out, _err = vc_guard_run(payload)
    if not out or lift_line.rewrite_block(out) is not None:
        return "allow", ""
    try:
        block = json.loads(out)["hookSpecificOutput"]
        return block.get("permissionDecision", "allow"), block.get("permissionDecisionReason", "")
    except Exception:
        return "unparsable", out[:160]


def ar_add(label, check):
    global LOG_CHECKS
    name = "audit-reads-pages: %s" % label
    LOG_FAMILY[name] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((name, check),)


def ar_refused(label, command):
    def check():
        got, reason = ar_run(command)
        if got != "deny":
            return False, "want the audit agent's call refused, got %s: %r" % (got, command[:90])
        return AR_RULE in reason, "the refusal names rule %s: %r" % (AR_RULE, reason[:120])
    ar_add("refused, " + label, check)


def ar_allowed(label, command, **kw):
    def check():
        got, reason = ar_run(command, **kw)
        return got == "allow", "control, want an allow, got %s: %r" % (got, reason[:120])
    ar_add("allowed, " + label, check)


AR_Q = '"%s"' % AR_T
ar_refused("python3 -c opens the transcript", "python3 -c 'import sys; print(len(open(\"%s\").read()))'" % AR_T)
ar_refused("a python heredoc opens it", "python3 - <<'PY'\nfor line in open(\"%s\"):\n    print(line[:80])\nPY" % AR_T)
ar_refused("python3 takes it as a file argument", "python3 parse.py %s" % AR_Q)
ar_refused("python3 reads it with <", "python3 -c 'import sys; print(sys.stdin.read()[:80])' < %s" % AR_Q)
ar_refused("node -e reads it", "node -e 'require(\"fs\").readFileSync(\"%s\", \"utf8\")'" % AR_T)
ar_refused("perl takes it as a file argument", "perl -ne 'print if /ask/' %s" % AR_Q)
ar_refused("ruby takes it as a file argument", "ruby -ne 'puts $_' %s" % AR_Q)
ar_refused("jq takes it, a quoted path with a space", "jq -c .type %s" % AR_Q)
ar_refused("jq through T=<path>", "T=%s; jq -c .type \"$T\"" % AR_Q)
ar_refused("python3 -c opens it through T=<path>", "T=%s\npython3 -c \"print(open('$T').read()[:80])\"" % AR_Q)
ar_refused("python3 opens its bare name after cd", "cd \"%s\" && python3 -c 'print(open(\"%s.jsonl\").read()[:80])'"
           % (AR_DIR, AR_SID))
ar_refused("an open after a comment opener inside a string",
           "python3 -c 'mark = \"# not a comment //\"; print(open(\"%s\").read()[:80])'" % AR_T)
ar_refused("an open on a later line of a multi-line program, after a lone quote in text",
           "python3 - <<'PY'\n# don't stop here\nbanner = \"\"\"/*\nit's long\n\"\"\"\nprint(open(\"%s\").readline())\nPY" % AR_T)
for AR_TOOL in ("python3 -c 'import sys; print(sys.stdin.read()[:80])'", "node -e 'process.stdin.pipe(process.stdout)'",
                "perl -ne 'print'", "ruby -ne 'puts $_'", "jq -c .type"):
    ar_refused("cat of it piped into %s" % AR_TOOL.split()[0], "cat %s | %s" % (AR_Q, AR_TOOL))

ar_allowed("sed -n of one line piped into python3, a quoted path with a space",
           "sed -n '12p' %s | python3 -c 'import sys; print(sys.stdin.read())'" % AR_Q)
ar_allowed("sed -n of a range piped into jq", "sed -n '10,20p' %s | jq -c .type" % AR_Q)
ar_allowed("grep piped into python3", "grep -n ask %s | python3 -c 'import sys; print(sys.stdin.read())'" % AR_Q)
ar_allowed("cat of it piped into wc", "cat %s | wc -l" % AR_Q)
ar_allowed("cat of it piped into grep", "cat %s | grep -n ask" % AR_Q)
ar_allowed("a grep pattern that holds the word python", "grep -c python %s" % AR_Q)
ar_allowed("a grep pattern that holds an open of the transcript",
           "grep -n 'python3 -c open(\"%s.jsonl\")' %s" % (AR_SID, AR_Q))
ar_allowed("a grep pattern with a lone quote and a comment opener", "grep -n \"don't # python3 /*\" %s" % AR_Q)
ar_allowed("awk, tail, head, cat and wc on the transcript",
           "awk 'length > 10' %(t)s; tail -n 3 %(t)s; head -c 100 %(t)s; cat %(t)s; wc -l %(t)s" % {"t": AR_Q})
ar_allowed("python3 opens a window file", "python3 -c 'print(open(\"%s\").read()[:80])'" % AR_WINDOW)
ar_allowed("python3 opens another session's transcript", "python3 -c 'print(open(\"%s\").read()[:80])'" % AR_OTHER)
ar_allowed("jq takes another session's transcript", "jq -c .type \"%s\"" % AR_OTHER)
ar_allowed("python3 with no file", "python3 -c 'print(1)'")
ar_allowed("the Read tool on the transcript", "", tool="Read", tool_input={"file_path": AR_T})
AR_OPEN = "python3 -c 'print(open(\"%s\").read()[:80])'" % AR_T
ar_allowed("the main session's own open", AR_OPEN, agent=None)
ar_allowed("an agent with another brief", AR_OPEN, agent=AR_PLAIN)
ar_allowed("an Audit: agent whose brief has no Window files: line", AR_OPEN, agent=AR_NO_PAGES)
ar_allowed("an agent whose brief only quotes Audit: below its first line", AR_OPEN, agent=AR_QUOTED)
ar_allowed("an agent whose brief is not on disk", AR_OPEN, agent=AR_LOST)
ar_allowed("an agent whose transcript is not JSON", AR_OPEN, agent=AR_GARBLED)


def ar_remedy_check():
    """G9: the refusal names the window files and prints a sed pipe into python3, and that command passes the guard."""
    got, reason = ar_run(AR_OPEN)
    if got != "deny":
        return False, "want the call refused, got %s" % got
    if "window file" not in reason.lower():
        return False, "the refusal does not name the window files: %r" % reason[:200]
    printed = re.search(r"sed -n '<line>p' [^`\n]*?\| python3 -c", reason)
    if not printed:
        return False, "the refusal prints no `sed -n '<line>p' <transcript> | python3 -c` remedy: %r" % reason[:300]
    command = printed.group(0).replace("'<line>p'", "'12p'")
    command = re.sub(r"\"?<transcript>\"?", lambda _m: AR_Q, command) + " 'import sys; print(sys.stdin.read())'"
    if AR_SID not in command:
        return False, "the printed remedy does not read the transcript: %r" % command
    then, why = ar_run(command)
    return then == "allow", "the printed remedy %r is %s: %r" % (command[:120], then, why[:100])


ar_add("the refusal names the window files and its printed remedy passes", ar_remedy_check)
