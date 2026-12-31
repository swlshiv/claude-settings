# section 44600
FAMILY = "triage-bg-job"
#
# Rule triage-bg-job (decision long-jobs-run-in-agents). A background shell call of the main loop of the session that holds
# lease/triage is refused, so each long job runs in one agent. A lone `mail wait` passes, and so do an agent's call, a
# foreground call, the terminal tool, a session with no lease, and a lease that cannot be read.
# Uses from earlier sections: lt_lease_clone (13410); LAZY, lazy_fixture, slash, run_vcs (00442).

TBJ_RULE = "triage-bg-job"
TBJ_HOLDER = "session_1TBJHOLDER01"
TBJ_OTHER = "session_1TBJOTHER001"
TBJ_AGENT = "a1b2c3d4e5f607189"
TBJ_JOB = "merge 7 --confirm"
# The routes the refusal names.
TBJ_CARRIES = ("start one Agent", "foreground", "~/.claude/bin/mail wait", "check-in", "lease give back triage")


def tbj_clone(name, holder, unreadable=False):
    """An lt_lease_clone that also holds the lease's tracking ref, as `lease take` leaves it. `unreadable` then points
    origin at a path that is not there, so the local ref names the holder and the read of origin fails."""
    clone = lt_lease_clone("tbj-" + name, holder=holder)
    made = LAZY[slash(clone)]

    def build():
        made()
        if holder:
            run_vcs(clone, "fetch", "-q", "origin")
        if unreadable:
            run_vcs(clone, "remote", "set-url", "origin", clone + "-nowhere")

    lazy_fixture([clone], build)
    return clone


TBJ_HELD = tbj_clone("held", TBJ_HOLDER)
TBJ_FREE = tbj_clone("free", None)
TBJ_UNREAD = tbj_clone("unread", TBJ_HOLDER, unreadable=True)


def tbj(name, expected, command=TBJ_JOB, cwd=TBJ_HELD, session=TBJ_HOLDER, background=True, **over):
    kw = dict(command=command)
    if background:
        kw["run_in_background"] = True
    kw.update(over)
    add("triage-bg-job: " + name, expected, TBJ_RULE if expected == "deny" else None, cwd=cwd, session=session,
        carries=TBJ_CARRIES if expected == "deny" else (), **kw)


tbj("the triage holder's background job is refused", "deny")
tbj("the holder's background PowerShell job is refused", "deny", tool="PowerShell")
tbj("the holder's lone mail wait passes", "allow", command="~/.claude/bin/mail wait")
tbj("the holder's mail wait with --also passes", "allow", command="~/.claude/bin/mail wait --also repo/o-r")
tbj("a mail wait with a second command is refused", "deny", command="~/.claude/bin/mail wait && merge 7 --confirm")
tbj("the holder's foreground call passes", "allow", background=False)
tbj("an agent of the holder runs a background job", "allow", agent_id=TBJ_AGENT)
tbj("the holder's terminal tool call passes", "allow", tool="mcp__terminal__run_in_terminal", background=False)
tbj("a session that does not hold the lease passes", "allow", session=TBJ_OTHER)
tbj("a session passes while the lease is free", "allow", cwd=TBJ_FREE)
tbj("a lease that origin cannot answer for passes", "allow", cwd=TBJ_UNREAD)


def tbj_cost_case():
    """A checkout with no tracking ref of the lease, a lone mail wait and a foreground call start no git. A session that
    the ref does not name never asks origin."""
    from unittest import mock
    import git_reads
    import guard_merge
    import guard_stream
    import own_session
    job = {"command": "sleep 900", "run_in_background": True}
    with mock.patch.object(own_session, "lease_held_by", return_value=False) as local, \
            mock.patch.object(guard_merge, "_own_role_proved") as asked:
        with mock.patch.object(git_reads, "ref_from_files", return_value=None):
            guard_stream.triage_bg_hit(job, NOGIT, TBJ_HOLDER)
        if local.called or asked.called:
            return False, "a checkout with no lease ref started git"
        with mock.patch.object(git_reads, "ref_from_files", return_value="0" * 40) as ref:
            got = guard_stream.triage_bg_hit(job, NOGIT, TBJ_OTHER)
            if got or asked.called:
                return False, "a session that does not hold the lease: got %r, asked origin %r" % (got, asked.called)
            ref.reset_mock()
            for tool_input in ({"command": "~/.claude/bin/mail wait", "run_in_background": True}, {"command": "sleep 900"}):
                guard_stream.triage_bg_hit(tool_input, NOGIT, TBJ_HOLDER)
            if ref.called:
                return False, "a mail wait or a foreground call read the lease ref"
    return True, "no lease ref, a mail wait or a foreground call starts no git, and a non-holder reads no network"


TBJ_COST_LABEL = "triage-bg-job: the cost, no git with no lease ref and no network for a non-holder"
LOG_FAMILY[TBJ_COST_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((TBJ_COST_LABEL, tbj_cost_case),)
FIXTURELESS_CHECKS.add(tbj_cost_case)
