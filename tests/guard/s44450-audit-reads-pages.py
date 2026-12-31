# section 44450
FAMILY = "audit-reads-pages"  # the audit agent reads the window files: no interpreter takes the transcript as input
# Rule audit-reads-pages (decision precompact-handoff, item 16). It judges a shell call of an agent whose own brief opens
# with `Audit:` and holds a `Window files:` line. The transcript is known by its file name, <session_id>.jsonl. Each check
# sends the whole PreToolUse payload to the guard. The session's transcript, its agents' own transcripts and a second
# session's transcript are built under ROOT, one folder with a space in its name. vc_guard_run is section 43896's.
ARP_RULE = "audit-reads-pages"
ARP_SID = "9c2b7a10-1111-4222-8333-444455556666"
ARP_OTHER_SID = "0f0f0f0f-aaaa-4bbb-8ccc-ddddeeeeffff"
ARP_DIR = slash(os.path.join(ROOT, "audit-reads", "my projects"))  # a space, so a path needs its quotes
ARP_T = "%s/%s.jsonl" % (ARP_DIR, ARP_SID)
ARP_OTHER = "%s/%s.jsonl" % (ARP_DIR, ARP_OTHER_SID)
ARP_WINDOW = "%s/%s.1.window" % (ARP_DIR, ARP_SID)
ARP_BRIEF = ("Audit: compare this session's handoff with its transcript. Read only.\n\nTranscript: %s\n"
            "Window files: %s\nBoundary: line 1\n" % (ARP_T, ARP_WINDOW))
ARP_BRIEFS = {  # agent id -> its brief; None leaves the agent with no transcript of its own
    "a7f3c9e10b2d4e581": ARP_BRIEF,
    "a7f3c9e10b2d4e582": "Read the transcript at %s and report what failed.\n" % ARP_T,
    "a7f3c9e10b2d4e583": "Audit: check the handoff against the repo. Transcript: %s\n" % ARP_T,
    "a7f3c9e10b2d4e584": "Review this.\n\n> Audit: quoted\nWindow files: %s\n" % ARP_WINDOW,
    "a7f3c9e10b2d4e585": None,
}
ARP_AUDIT, ARP_PLAIN, ARP_NO_PAGES, ARP_QUOTED, ARP_LOST = ARP_BRIEFS
ARP_GARBLED = "a7f3c9e10b2d4e586"  # its transcript is on disk and is not JSON


def arp_build():
    said = lambda text: json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n"
    for path in (ARP_T, ARP_OTHER, ARP_WINDOW):
        write(path, said("hello"))
    for agent, brief in ARP_BRIEFS.items():
        if brief is not None:
            write("%s/%s/subagents/agent-%s.jsonl" % (ARP_DIR, ARP_SID, agent), said(brief))
    write("%s/%s/subagents/agent-%s.jsonl" % (ARP_DIR, ARP_SID, ARP_GARBLED), "{not json\n")


def arp_run(command, agent=ARP_AUDIT, tool="Bash", tool_input=None):
    """(decision, reason) of one call. `agent` None is the main session's call."""
    if not os.path.isfile(ARP_T):
        arp_build()
    payload = {"tool_name": tool, "tool_input": tool_input or {"command": command}, "cwd": NOGIT,
               "session_id": ARP_SID, "transcript_path": ARP_T}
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


def arp_add(label, check):
    global LOG_CHECKS
    name = "audit-reads-pages: %s" % label
    LOG_FAMILY[name] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((name, check),)


def arp_refused(label, command):
    def check():
        got, reason = arp_run(command)
        if got != "deny":
            return False, "want the audit agent's call refused, got %s: %r" % (got, command[:90])
        return ARP_RULE in reason, "the refusal names rule %s: %r" % (ARP_RULE, reason[:120])
    arp_add("refused, " + label, check)


def arp_allowed(label, command, **kw):
    def check():
        got, reason = arp_run(command, **kw)
        return got == "allow", "control, want an allow, got %s: %r" % (got, reason[:120])
    arp_add("allowed, " + label, check)


ARP_Q = '"%s"' % ARP_T
arp_refused("python3 -c opens the transcript", "python3 -c 'import sys; print(len(open(\"%s\").read()))'" % ARP_T)
arp_refused("a python heredoc opens it", "python3 - <<'PY'\nfor line in open(\"%s\"):\n    print(line[:80])\nPY" % ARP_T)
arp_refused("python3 takes it as a file argument", "python3 parse.py %s" % ARP_Q)
arp_refused("python3 reads it with <", "python3 -c 'import sys; print(sys.stdin.read()[:80])' < %s" % ARP_Q)
arp_refused("node -e reads it", "node -e 'require(\"fs\").readFileSync(\"%s\", \"utf8\")'" % ARP_T)
arp_refused("perl takes it as a file argument", "perl -ne 'print if /ask/' %s" % ARP_Q)
arp_refused("ruby takes it as a file argument", "ruby -ne 'puts $_' %s" % ARP_Q)
arp_refused("jq takes it, a quoted path with a space", "jq -c .type %s" % ARP_Q)
arp_refused("jq through T=<path>", "T=%s; jq -c .type \"$T\"" % ARP_Q)
arp_refused("python3 -c opens it through T=<path>", "T=%s\npython3 -c \"print(open('$T').read()[:80])\"" % ARP_Q)
arp_refused("python3 opens its bare name after cd", "cd \"%s\" && python3 -c 'print(open(\"%s.jsonl\").read()[:80])'"
           % (ARP_DIR, ARP_SID))
arp_refused("an open after a comment opener inside a string",
           "python3 -c 'mark = \"# not a comment //\"; print(open(\"%s\").read()[:80])'" % ARP_T)
arp_refused("an open on a later line of a multi-line program, after a lone quote in text",
           "python3 - <<'PY'\n# don't stop here\nbanner = \"\"\"/*\nit's long\n\"\"\"\nprint(open(\"%s\").readline())\nPY" % ARP_T)
for ARP_TOOL in ("python3 -c 'import sys; print(sys.stdin.read()[:80])'", "node -e 'process.stdin.pipe(process.stdout)'",
                "perl -ne 'print'", "ruby -ne 'puts $_'", "jq -c .type"):
    arp_refused("cat of it piped into %s" % ARP_TOOL.split()[0], "cat %s | %s" % (ARP_Q, ARP_TOOL))

arp_allowed("sed -n of one line piped into python3, a quoted path with a space",
           "sed -n '12p' %s | python3 -c 'import sys; print(sys.stdin.read())'" % ARP_Q)
arp_allowed("sed -n of a range piped into jq", "sed -n '10,20p' %s | jq -c .type" % ARP_Q)
arp_allowed("grep piped into python3", "grep -n ask %s | python3 -c 'import sys; print(sys.stdin.read())'" % ARP_Q)
arp_allowed("cat of it piped into wc", "cat %s | wc -l" % ARP_Q)
arp_allowed("cat of it piped into grep", "cat %s | grep -n ask" % ARP_Q)
arp_allowed("a grep pattern that holds the word python", "grep -c python %s" % ARP_Q)
arp_allowed("a grep pattern that holds an open of the transcript",
           "grep -n 'python3 -c open(\"%s.jsonl\")' %s" % (ARP_SID, ARP_Q))
arp_allowed("a grep pattern with a lone quote and a comment opener", "grep -n \"don't # python3 /*\" %s" % ARP_Q)
arp_allowed("awk, tail, head, cat and wc on the transcript",
           "awk 'length > 10' %(t)s; tail -n 3 %(t)s; head -c 100 %(t)s; cat %(t)s; wc -l %(t)s" % {"t": ARP_Q})
arp_allowed("python3 opens a window file", "python3 -c 'print(open(\"%s\").read()[:80])'" % ARP_WINDOW)
arp_allowed("python3 opens another session's transcript", "python3 -c 'print(open(\"%s\").read()[:80])'" % ARP_OTHER)
arp_allowed("jq takes another session's transcript", "jq -c .type \"%s\"" % ARP_OTHER)
arp_allowed("python3 with no file", "python3 -c 'print(1)'")
arp_allowed("the Read tool on the transcript", "", tool="Read", tool_input={"file_path": ARP_T})
ARP_OPEN = "python3 -c 'print(open(\"%s\").read()[:80])'" % ARP_T
arp_allowed("the main session's own open", ARP_OPEN, agent=None)
arp_allowed("an agent with another brief", ARP_OPEN, agent=ARP_PLAIN)
arp_allowed("an Audit: agent whose brief has no Window files: line", ARP_OPEN, agent=ARP_NO_PAGES)
arp_allowed("an agent whose brief only quotes Audit: below its first line", ARP_OPEN, agent=ARP_QUOTED)
arp_allowed("an agent whose brief is not on disk", ARP_OPEN, agent=ARP_LOST)
arp_allowed("an agent whose transcript is not JSON", ARP_OPEN, agent=ARP_GARBLED)


def arp_remedy_check():
    """G9: the refusal names the window files and prints a sed pipe into python3, and that command passes the guard."""
    got, reason = arp_run(ARP_OPEN)
    if got != "deny":
        return False, "want the call refused, got %s" % got
    if "window file" not in reason.lower():
        return False, "the refusal does not name the window files: %r" % reason[:200]
    printed = re.search(r"sed -n '<line>p' [^`\n]*?\| python3 -c", reason)
    if not printed:
        return False, "the refusal prints no `sed -n '<line>p' <transcript> | python3 -c` remedy: %r" % reason[:300]
    command = printed.group(0).replace("'<line>p'", "'12p'")
    command = re.sub(r"\"?<transcript>\"?", lambda _m: ARP_Q, command) + " 'import sys; print(sys.stdin.read())'"
    if ARP_SID not in command:
        return False, "the printed remedy does not read the transcript: %r" % command
    then, why = arp_run(command)
    return then == "allow", "the printed remedy %r is %s: %r" % (command[:120], then, why[:100])


arp_add("the refusal names the window files and its printed remedy passes", arp_remedy_check)
