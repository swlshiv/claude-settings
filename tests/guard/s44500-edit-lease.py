# section 44500
FAMILY = "edit-lease"
#
# The record of edited files on a step lease (hooks/guard_edit_lease.py) refuses nothing. Its cases that read a lease or a
# notice are in hooks/test_guard_edit_lease.py. This one is the NotebookEdit path, which names its file `notebook_path`: a
# crash on it fails the case through the guard log.
EDIT_LEASE_REPO = os.path.join(ROOT, "editlease-repo")
_EDIT_LEASE_GONE = os.path.join(ROOT, "editlease-gone", "swlshiv", "claude-settings.git")  # no such folder: every read fails


def _build_edit_lease_repo():
    _build_origins({EDIT_LEASE_REPO: _EDIT_LEASE_GONE}, {EDIT_LEASE_REPO: "lane/edit-lease"})


lazy_fixture([EDIT_LEASE_REPO], _build_edit_lease_repo)
add("edit-lease: a NotebookEdit in a checkout whose origin cannot be read is allowed", "allow", tool="NotebookEdit",
    cwd=EDIT_LEASE_REPO, notebook_path=os.path.join(EDIT_LEASE_REPO, "notes.ipynb"), new_source="x")


# ---- The live step leases a lane start prints (card 1414 pick g, owner 2026-12-28T03:04:43Z: "a start shows the live step
# leases"). decide() reads that notice alone as an allow. The lines come from the code that prints them.
def edit_lease_listing_case():
    """read_decision reads a start's lease listing as a silent allow, and any other added context as not allow."""
    import guard_core
    import guard_edit_lease
    import lease
    import shared_names
    taken = "2026-01-01T00:00:00Z"
    records = {shared_names.step_lease_name(slug): mock.Mock(fields=fields) for slug, fields in (
        ("step-a", {"topic": "colors, and icons", "holder": "session_A", "taken": taken}), ("step-b", {}))}
    with mock.patch.object(lease, "tips", return_value=records):
        listing = lease.step_list(NOGIT, "origin")
    with mock.patch.object(lease, "tips", side_effect=OSError("no such remote")):
        unread = lease.step_list(NOGIT, "origin")
    before = list(guard_core.CALL_CONTEXT)
    del guard_core.CALL_CONTEXT[:]
    guard_edit_lease._lane_start({}, NOGIT)
    elsewhere = list(guard_core.CALL_CONTEXT)
    guard_core.CALL_CONTEXT[:] = before

    def printed(lines, **more):
        block = dict({"hookEventName": "PreToolUse", "additionalContext": " ".join(lines)}, **more)
        return json.dumps({"hookSpecificOutput": block})

    if len(listing) != 2 or len(unread) != 1 or len(elsewhere) != 1:
        return False, "the scope: want two listed lines and one of each unknown line, got %r" % ([listing, unread, elsewhere],)
    for name, lines in (("two leases", listing), ("a failed read", unread), ("another checkout", elsewhere)):
        got = read_decision(printed(lines))
        if got != ("allow", ""):
            return False, "the notice of %s alone is not a silent allow: %r" % (name, got)
    other = "Same-file check: unknown."
    both = json.loads(printed(listing))
    for name, out in (("other context alone", printed([other])), ("other context after the listing", printed(listing + [other])),
                      ("other context before the listing", printed([other] + listing)),
                      ("other context after the other-checkout line", printed(elsewhere + [other])),
                      ("a systemMessage beside the listing", json.dumps(dict(both, systemMessage=other)))):
        if read_decision(out)[0] == "allow":
            return False, "%s is read as an allow" % name
    got = read_decision(printed(listing, permissionDecision="deny", permissionDecisionReason="no"))
    if got != ("deny", "no"):
        return False, "a permissionDecision beside the listing does not decide: %r" % (got,)
    return True, "the lease listing alone reads as a silent allow, and nothing else added does"


EDIT_LEASE_LISTING_LABEL = "edit-lease: only a start's own lease listing reads as a silent allow"
LOG_FAMILY[EDIT_LEASE_LISTING_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((EDIT_LEASE_LISTING_LABEL, edit_lease_listing_case),)
FIXTURELESS_CHECKS.add(edit_lease_listing_case)
