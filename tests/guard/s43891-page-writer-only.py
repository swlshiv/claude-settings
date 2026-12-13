# section 43891
FAMILY = "page-writer-only"
#
# Rule page-writer-only (decision session-tiers; decision lease: the page writer is whoever holds lease/triage). hooks/guard.py
# refuses an ArtifactData write of a waiting-page item (collection items) when the call's session does not hold lease/triage on
# the checkout's origin, and also when that lease cannot be read. An agent of the holder passes under the holder's session. The
# check is hooks/guard_pages.py page_writer_hit. A read, a write to another collection and a write to another page are not
# item writes of this repo's waiting page, so they are not refused here.

PW_OTHER = "session_PWOTHER01"  # a session that holds no lease on PQ_REPO
PW_AGENT = "a1b2c3d4e5f607189"  # an agent id: 17 hex characters, as its hook payload carries it
PW_OTHER_PAGE = "https://claude.ai/artifact/pwother"  # a waiting page of another repo
# A checkout whose origin has no lease/triage ref: nobody holds the lease, so the writer is not the holder.
PW_FREE = lt_lease_clone("pw-free", page=PQ_URL)
# A checkout whose origin path is not there: the lease cannot be read, which is a refusal, never a pass.
PW_UNREADABLE = lt_lease_clone("pw-unreadable", missing=True, page=PQ_URL)


def pw_set(name, expected, session, cwd=PQ_REPO, agent_id=None, **over):
    """One ArtifactData set of today's item to the waiting page of `cwd`, sent under `session` (and `agent_id`). The item is one
    that every other page rule passes, so an allow is the writer's own word, and a deny names page-writer-only."""
    kw = dict(action="set", collection="items", doc_id="suspense-cards", data=pq_item(port=False, departs=True), url=PQ_URL)
    kw.update(over)
    add("page writer: " + name, expected, "page-writer-only" if expected == "deny" else None,
        tool="ArtifactData", cwd=cwd, session=session, agent_id=agent_id, **kw)


pw_set("a session that does not hold lease/triage is refused its item write", "deny", PW_OTHER)
pw_set("the holder's own session is allowed its item write", "allow", PQ_HOLDER)
pw_set("an agent of the holder is allowed its item write, under the holder's session", "allow", PQ_HOLDER,
       agent_id=PW_AGENT)
pw_set("an agent of a session that does not hold lease/triage is refused its item write", "deny", PW_OTHER,
       agent_id=PW_AGENT)
pw_set("an item write while lease/triage is free is refused", "deny", PW_OTHER, cwd=PW_FREE)
pw_set("an item write while the lease cannot be read is refused", "deny", PQ_HOLDER, cwd=PW_UNREADABLE)
add("page writer: a read of a waiting item is not refused", "allow", None, tool="ArtifactData", cwd=PQ_REPO,
    session=PW_OTHER, url=PQ_URL, action="get", collection="items", doc_id="suspense-cards")
pw_set("a write to another collection of the waiting page is not refused", "allow", PW_OTHER,
       collection="answers", doc_id="a", data={"note": "x"})
pw_set("a write to an item of another page is not refused", "allow", PW_OTHER, url=PW_OTHER_PAGE)
