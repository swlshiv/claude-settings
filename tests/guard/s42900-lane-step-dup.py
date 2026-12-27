# section 42900
FAMILY = "lane-step-dup"
#
# Rule lane-step-dup, part one: a lane already holds the step. A create_session for a step, or a send_message whose first
# non-blank line is `Lane brief: <slug>. Topic: <topic>.`, is refused while a session that this transcript started on the step
# in the same repo is not archived, and the refusal names that session's id; it is refused too while the step's lease is live
# (the lease arm below). No list_sessions row's tags are read, and no whole list read is asked for: a row only shows that a
# started session is archived. A brief's target takes its step, topic and repo from its live step lease, else from its start
# call here. A create whose result names no session started none.
# Part two (open pull requests) is in the lane-step-dup-pr section, so the two can be held apart.
STEPDUP_RULE = "lane-step-dup"
STEPDUP_LIVE = "SESSION_STATUS_RUNNING"
STEPDUP_ARCHIVED = "SESSION_STATUS_ARCHIVED"
STEPDUP_CARRIER = "session_STEPDUPCARRIER01"  # a live lane on the topic that carries dup-step-a
STEPDUP_NEW = "session_STEPDUPNEW01"          # a live lane on the same topic that carries no step of the brief
STEPDUP_CARRIER_TAGS = ["cs-build:lane", "cs-topic:dup-topic", "cs-step:dup-step-a", "cs-repo:o/r"]
STEPDUP_NEW_TAGS = ["cs-build:lane", "cs-topic:dup-topic", "cs-repo:o/r"]
STEPDUP_NEW_STARTED = STEPDUP_NEW_TAGS + ["cs-step:dup-step-z"]  # STEPDUP_NEW's start call names another step
STEPDUP_NEAR_TAGS = ["cs-build:lane", "cs-topic:dup-topic", "cs-step:dup-step-ab", "cs-repo:o/r"]
STEPDUP_OTHER_REPO_TAGS = ["cs-build:lane", "cs-topic:dup-topic", "cs-step:dup-step-a", "cs-repo:other/repo"]
STEPDUP_UPPER_TAGS = ["cs-build:lane", "cs-topic:dup-topic", "cs-step:DUP-STEP-A", "cs-repo:o/r"]
STEPDUP_BRIEF = "Lane brief: dup-step-a. Topic: dup-topic.\n\nDo the step."
STEP_CREATE_TAGS = ["cs-build:lane", "cs-step:dup-step-a", "cs-repo:o/r"]
# The id a create_session call for dup-step-a starts in the chain cases: a session this transcript made, not one a list read showed.
STEPDUP_MADE = "session_STEPDUPMADE01"
# A stand-in pull request tool whose only pull request on a slug is closed, so no slug in these cases is held by an open one.
STEPDUP_NO_OPEN_PR = fake_gh_path(ARCHCLOSED)


# stepdup_row and stepdup_list, the list_sessions read, are in section 13406 with the other transcript helpers.
def stepdup_fill(count):
    """`count` live lanes on other steps: the rows a full page holds before its last row."""
    return [stepdup_row("session_STEPDUPFILL%03d" % n, STEPDUP_LIVE,
                        ["cs-build:lane", "cs-step:stepdup-filler-%03d" % n, "cs-repo:o/r"]) for n in range(count)]


def stepdup_noise():
    """One unrelated Bash call and its result: a transcript with no list_sessions read in it."""
    return [role_use("b1", "Bash", {"command": "git status"}), role_result("b1", "ok")]


def stepdup_new(tool_id="t0"):
    """STEPDUP_NEW as a lane this session started on another step, then read: a brief's target takes its work from the start."""
    return (role_create_call("start-new", STEPDUP_NEW_STARTED, session=STEPDUP_NEW)
            + role_target_call(tool_id, STEPDUP_NEW_TAGS, target=STEPDUP_NEW, wrapped=True))


def stepdup_started(tags, session=STEPDUP_CARRIER):
    """The create_session call by which this session started `session` with `tags`."""
    return role_create_call("start-carrier", tags, session=session)


def stepdup_failed_create(tool_id, tags, body="Error: the session could not be created.", is_error=False):
    """One create_session call whose result is `body`: the call started no session, and its result names none. With
    `is_error`, the result carries is_error true, as a tool error does."""
    result = (role_result_block(tool_id, content=[{"type": "text", "text": body}], is_error=True) if is_error
              else role_result(tool_id, body))
    return [role_use(tool_id, CREATE_SESSION, {"title": "a lane session", "tags": list(tags)}), result]


STEPDUP_CARRIER_ROW = stepdup_row(STEPDUP_CARRIER, STEPDUP_LIVE, STEPDUP_CARRIER_TAGS)
STEPDUP_ARCHIVED_ROW = stepdup_row(STEPDUP_CARRIER, STEPDUP_ARCHIVED, STEPDUP_CARRIER_TAGS)
STEPDUP_PAGE_A = stepdup_row("session_STEPDUPPAGEA", STEPDUP_LIVE, ["cs-build:lane", "cs-step:dup-step-b", "cs-repo:o/r"])
STEPDUP_PAGE_B = stepdup_row("session_STEPDUPPAGEB", STEPDUP_LIVE, ["cs-build:lane", "cs-step:dup-step-c", "cs-repo:o/r"])

# Each fixture is one session's transcript: the reads the rule judges, in the order they were made.
STEPDUP_LINES = {
    # One whole read of one page.
    "stepdup-create-carrier": stepdup_started(STEPDUP_CARRIER_TAGS) + stepdup_list("l1", []),
    "stepdup-create-carrier-upper": stepdup_started(STEPDUP_UPPER_TAGS) + stepdup_list("l1", []),
    "stepdup-create-archived": stepdup_started(STEPDUP_CARRIER_TAGS) + stepdup_list("l1", [stepdup_row(STEPDUP_CARRIER, STEPDUP_ARCHIVED, STEPDUP_CARRIER_TAGS)]),
    "stepdup-create-near": stepdup_started(STEPDUP_NEAR_TAGS) + stepdup_list("l1", []),
    "stepdup-create-other-repo": stepdup_started(STEPDUP_OTHER_REPO_TAGS) + stepdup_list("l1", []),
    "stepdup-create-empty": stepdup_list("l1", []),
    # Sessions this transcript started, then list reads that show them archived in one place or another.
    "stepdup-create-full": stepdup_started(STEPDUP_CARRIER_TAGS)
                           + stepdup_list("l1", stepdup_fill(39) + [STEPDUP_ARCHIVED_ROW]),
    "stepdup-create-cut": stepdup_started(STEPDUP_CARRIER_TAGS) + stepdup_list("l1", [STEPDUP_ARCHIVED_ROW], cut=True),
    "stepdup-create-no-read": stepdup_noise(),
    # A chain of two reads: the second names the last row of the first by after_id.
    "stepdup-create-chain-archived-first": stepdup_started(STEPDUP_CARRIER_TAGS)
                                           + stepdup_list("l1", [STEPDUP_ARCHIVED_ROW, STEPDUP_PAGE_B], more=True)
                                           + stepdup_list("l2", [], args={"after_id": STEPDUP_PAGE_B["id"]}),
    "stepdup-create-chain-archived-second": stepdup_started(STEPDUP_CARRIER_TAGS)
                                            + stepdup_list("l1", [STEPDUP_PAGE_A, STEPDUP_PAGE_B], more=True)
                                            + stepdup_list("l2", [STEPDUP_ARCHIVED_ROW], args={"after_id": STEPDUP_PAGE_B["id"]}),
    "stepdup-create-chain-wrong-cursor": stepdup_started(STEPDUP_CARRIER_TAGS)
                                         + stepdup_list("l1", [STEPDUP_PAGE_A, STEPDUP_PAGE_B], more=True)
                                         + stepdup_list("l2", [STEPDUP_ARCHIVED_ROW], args={"after_id": STEPDUP_PAGE_A["id"]}),
    "stepdup-create-chain-incomplete": stepdup_started(STEPDUP_CARRIER_TAGS)
                                       + stepdup_list("l1", [STEPDUP_ARCHIVED_ROW], more=True),
    # A list row tagged with the step, for a session this transcript never started.
    "stepdup-create-row-only": stepdup_list("l1", [STEPDUP_CARRIER_ROW]),
    # A brief: the target is a lane on the brief's topic, read with get_session, then the list read.
    "stepdup-send-carrier": stepdup_new("t0")
                            + stepdup_started(STEPDUP_CARRIER_TAGS) + stepdup_list("l1", []),
    "stepdup-send-self": stepdup_started(STEPDUP_CARRIER_TAGS) + role_target_call("t0", STEPDUP_CARRIER_TAGS, target=STEPDUP_CARRIER, wrapped=True)
                         + stepdup_list("l1", [STEPDUP_CARRIER_ROW]),
    "stepdup-send-empty": stepdup_new("t0")
                          + stepdup_list("l1", []),
    "stepdup-send-no-read": stepdup_new("t0"),
    "stepdup-send-target-only": stepdup_started(STEPDUP_CARRIER_TAGS) + role_target_call("t0", STEPDUP_CARRIER_TAGS, target=STEPDUP_CARRIER, wrapped=True),
    # A create_session chain. Each starts from one whole read of a full page of forty live lanes on other steps, with no
    # carrier of dup-step-a. The first create's result names STEPDUP_MADE, a session the list read never showed.
    "stepdup-chain-first": stepdup_list("l1", stepdup_fill(40)),
    "stepdup-chain-made": stepdup_list("l1", stepdup_fill(40)) + role_create_call("c1", STEP_CREATE_TAGS, session=STEPDUP_MADE),
    "stepdup-chain-made-send": stepdup_list("l1", stepdup_fill(40))
                               + role_create_call("c1", STEP_CREATE_TAGS, session=STEPDUP_MADE)
                               + stepdup_new("t2"),
    "stepdup-chain-failed": stepdup_list("l1", stepdup_fill(40)) + stepdup_failed_create("c1", STEP_CREATE_TAGS),
    "stepdup-chain-archived": stepdup_list("l1", stepdup_fill(40)) + role_create_call("c1", STEP_CREATE_TAGS, session=STEPDUP_MADE)
                              + [role_use("a1", ARCHIVE_TOOL, {"session_id": STEPDUP_MADE}), role_result("a1", "ok")],
    # The session the create started, shown by a later whole read whose row holds no tags: live, then archived.
    "stepdup-chain-made-listed": stepdup_list("l1", stepdup_fill(40)) + role_create_call("c1", STEP_CREATE_TAGS, session=STEPDUP_MADE)
                                 + stepdup_list("l2", [stepdup_row(STEPDUP_MADE, STEPDUP_LIVE, [])]),
    "stepdup-chain-made-listed-archived": stepdup_list("l1", stepdup_fill(40))
                                          + role_create_call("c1", STEP_CREATE_TAGS, session=STEPDUP_MADE)
                                          + stepdup_list("l2", [stepdup_row(STEPDUP_MADE, STEPDUP_ARCHIVED, [])]),
    # The same session, whose later live row holds a tag the host set, none of the lane's.
    "stepdup-chain-made-listed-tagged": stepdup_list("l1", stepdup_fill(40))
                                        + role_create_call("c1", STEP_CREATE_TAGS, session=STEPDUP_MADE)
                                        + stepdup_list("l2", [stepdup_row(STEPDUP_MADE, STEPDUP_LIVE, ["machine-id:abc123"])]),
    # A start by its brief line, with no tags, and the brief's target.
    "stepdup-start-brief-line": role_create_call("c1", None, session=ROLE_NEW, brief_step="dup-step-a", topic="dup-topic",
                                                 repo="o/r"),
    # An archive_session call on it whose result is an error: the session still runs.
    "stepdup-chain-archive-refused": stepdup_list("l1", stepdup_fill(40))
                                     + role_create_call("c1", STEP_CREATE_TAGS, session=STEPDUP_MADE)
                                     + [role_use("a1", ARCHIVE_TOOL, {"session_id": STEPDUP_MADE}),
                                        role_result_block("a1", content=[{"type": "text", "text": "refused"}], is_error=True)],
    # An errored create whose text holds a session_ word, or a null session_id. The call started no session.
    "stepdup-error-session-limit": stepdup_list("l1", stepdup_fill(40))
                                   + stepdup_failed_create("c1", STEP_CREATE_TAGS, body="Error: session_limit reached", is_error=True),
    "stepdup-error-bad-parent": stepdup_list("l1", stepdup_fill(40))
                                + stepdup_failed_create("c1", STEP_CREATE_TAGS,
                                                        body="Error: invalid parent_session_id session_PARENT01", is_error=True),
    "stepdup-error-null-id": stepdup_list("l1", stepdup_fill(40))
                             + stepdup_failed_create("c1", STEP_CREATE_TAGS, body='{"error":"boom","session_id":null}', is_error=True),
    # A successful create whose result names its session in one shape: an id key, a created-session line, a session_id key.
    "stepdup-ok-id": stepdup_list("l1", stepdup_fill(40)) + role_create_call("c1", STEP_CREATE_TAGS, session="session_OK01"),
    "stepdup-ok-plain": stepdup_list("l1", stepdup_fill(40))
                        + role_create_call("c1", STEP_CREATE_TAGS, session="session_OK02", plain=True),
    "stepdup-ok-session-id": stepdup_list("l1", stepdup_fill(40))
                             + role_create_call("c1", STEP_CREATE_TAGS, session="session_OK03", key="session_id"),
    # A successful create whose result nests its id under `ccr`, the wrapper a get_session record comes back in.
    "stepdup-nest-id": stepdup_list("l1", stepdup_fill(40))
                       + role_create_call("c1", STEP_CREATE_TAGS, body=json.dumps({"ccr": {"id": "session_NEST01", "title": "x"}})),
    "stepdup-nest-session-id": stepdup_list("l1", stepdup_fill(40))
                               + role_create_call("c1", STEP_CREATE_TAGS, body=json.dumps({"ccr": {"session_id": "session_NEST02"}})),
    "stepdup-nest-send": stepdup_list("l1", stepdup_fill(40))
                         + role_create_call("c1", STEP_CREATE_TAGS, body=json.dumps({"ccr": {"id": "session_NEST01", "title": "x"}}))
                         + stepdup_new("t2"),
    "stepdup-nest-null": stepdup_list("l1", stepdup_fill(40))
                         + role_create_call("c1", STEP_CREATE_TAGS, body=json.dumps({"ccr": {"id": None}})),
    # An errored create whose result nests an id, and one whose result is an object with an id. Each started no session.
    "stepdup-nest-error": stepdup_list("l1", stepdup_fill(40))
                          + stepdup_failed_create("c1", STEP_CREATE_TAGS,
                                                  body=json.dumps({"ccr": {"id": "session_NEST03", "title": "x"}}), is_error=True),
    # A cs-build:triage target that this session started on another step.
    "stepdup-triage-started": stepdup_started(STEPDUP_NEW_STARTED, ROLE_OTHER)
                              + role_target_call("t2", TRIAGE_TAGS, target=ROLE_OTHER) + LIST_NO_CARRIER,
    # A brief's lease arm: a whole read with no carrier, or with one, then the record of a target that carries no step.
    "stepdup-brief-empty": stepdup_list("l1", stepdup_fill(40))
                          + stepdup_new("t2"),
    # The lease holder: its record holds no tags, and this transcript did not start it.
    "stepdup-brief-holder-empty": stepdup_list("l1", stepdup_fill(40))
                                 + role_target_call("t2", None, target="session_1STEPDUPHOLD01", wrapped=True),
    # The target carries the step and no cs-repo tag, so the lease of the checkout's origin judges it alone.
    "stepdup-brief-carries-norepo": stepdup_started(["cs-step:dup-step-a", "cs-topic:dup-topic"], STEPDUP_NEW) + role_target_call("t0", ["cs-build:lane", "cs-topic:dup-topic", "cs-step:dup-step-a"],
                                                     target=STEPDUP_NEW, wrapped=True),
    "stepdup-error-flat-id": stepdup_list("l1", stepdup_fill(40))
                             + stepdup_failed_create("c1", STEP_CREATE_TAGS, body='{"id":"session_ERR01"}', is_error=True),
}


def write_stepdup_transcripts():
    """Write each fixture as JSONL under this run's role folder."""
    os.makedirs(ROLE_DIR, exist_ok=True)
    for name, lines in STEPDUP_LINES.items():
        with open(role_path(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([role_path(name) for name in STEPDUP_LINES], write_stepdup_transcripts)


def stepdup_create(name, expected, transcript, tags, prompt=LANE_PROMPT, carries=(), lacks=(), env_path=STEPDUP_NO_OPEN_PR,
                   cwd=NOGIT, leftover=None):
    """A create_session the rule judges. The call is a lane start that passes the lane rules (its Grant line, effort,
    model and source), so only lane-step-dup decides it. An allow must print nothing. `cwd` is the checkout the start
    runs in: a checkout with a lease on the step (section 13410's lt_lease_clone) is the lease arm's read. `tags` spell
    what the start names, which goes to its brief line and source_url (lane_fields); the call sends only `leftover` as tags."""
    fields = lane_fields(tags, "dup-topic")
    if prompt == LANE_PROMPT and "prompt" in fields:
        prompt = LANE_GRANT + "\n" + fields["prompt"] + "\n" + LANE_PROMPT.partition("\n")[2]
    add("lane-step-dup: " + name, expected, rule=None if expected == "allow" else STEPDUP_RULE, tool=CREATE_SESSION,
        cwd=cwd, transcript=transcript, env=ROLE_ENV, silent=expected == "allow", carries=carries, lacks=lacks,
        env_path=env_path, title="Lane dup-step: do the step", prompt=prompt, effort=LANE_EFFORT_FIELD, model="sonnet",
        source_url=fields.get("source_url", LANE_SOURCE_URL), **({"tags": list(leftover)} if leftover else {}))


def stepdup_send(name, expected, transcript, message, target=STEPDUP_NEW, carries=(), lacks=(), env_path=STEPDUP_NO_OPEN_PR,
                 cwd=NOGIT, rule=STEPDUP_RULE):
    """A send_message the rule judges. The target's start call is in the transcript, or its live lease names it, so
    lane-one-topic passes the brief and only lane-step-dup decides it. A case that lane-one-topic refuses names it as
    `rule`. An allow must print nothing."""
    add("lane-step-dup: " + name, expected, rule=None if expected == "allow" else rule, tool=SEND_MESSAGE,
        cwd=cwd, transcript=transcript, env=ROLE_ENV, silent=expected == "allow", carries=carries, lacks=lacks,
        env_path=env_path, session_id=target, message=message)


# Refused: a live session carries the step. The refusal names that session.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused while a session this transcript started on it in the cs-repo is not archived, and names that session",
               "deny", role_path("stepdup-create-carrier"), STEP_CREATE_TAGS, carries=STEPDUP_CARRIER)
# Refused: a start with no step tag takes its step from its brief line. Its cs-topic matches the brief, so only the
# step read decides it.
stepdup_create("a create_session with a brief line for dup-step-a and no step tag is refused while a session this transcript started on it in the cs-repo is not archived, and names that session",
               "deny", role_path("stepdup-create-carrier"), ["cs-build:lane", "cs-topic:dup-topic", "cs-repo:o/r"],
               prompt=LANE_GRANT + "\n" + STEPDUP_BRIEF, carries=STEPDUP_CARRIER)
stepdup_send("a brief for dup-step-a to a new lane is refused while another session this transcript started holds the step, and names that session",
             "deny", role_path("stepdup-send-carrier"), STEPDUP_BRIEF, carries=STEPDUP_CARRIER)
# Allowed: a list row's tags name no carrier. This transcript never started that session, and no list read is needed.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed though a live list row of a session this transcript never started is tagged with the step",
               "allow", role_path("stepdup-create-row-only"), STEP_CREATE_TAGS)
# Allowed: the archived row frees the started session wherever a read shows it, in a whole chain or not.
stepdup_create("a create_session for dup-step-a is allowed when the started session's archived row is on the first page of a whole chain",
               "allow", role_path("stepdup-create-chain-archived-first"), STEP_CREATE_TAGS)
stepdup_create("a create_session for dup-step-a is allowed when the started session's archived row is on the second page of a whole chain",
               "allow", role_path("stepdup-create-chain-archived-second"), STEP_CREATE_TAGS)
stepdup_create("a create_session for dup-step-a is allowed when the started session's archived row is on an incomplete first page",
               "allow", role_path("stepdup-create-chain-incomplete"), STEP_CREATE_TAGS)
stepdup_create("a create_session for dup-step-a is allowed when the started session's archived row is on a page whose cursor is not the page before's last row",
               "allow", role_path("stepdup-create-chain-wrong-cursor"), STEP_CREATE_TAGS)
stepdup_create("a create_session for dup-step-a is allowed when the started session's archived row is the last row of a full page of forty",
               "allow", role_path("stepdup-create-full"), STEP_CREATE_TAGS)
# Refused: a list read that is cut short is text, not a read, so it frees nothing.
stepdup_create("a create_session for dup-step-a is refused when the only archived row of the started session is in a list read cut short",
               "deny", role_path("stepdup-create-cut"), STEP_CREATE_TAGS, carries=STEPDUP_CARRIER)
# Refused: a step tag in capitals is the same step as the carrier's lower-case tag.
stepdup_create("a create_session tagged cs-step:DUP-STEP-A is refused by a live carrier of dup-step-a, and names it",
               "deny", role_path("stepdup-create-carrier"), ["cs-build:lane", "cs-step:DUP-STEP-A", "cs-repo:o/r"],
               carries=STEPDUP_CARRIER)
# Refused: the carrier's tag is in capitals, and the create's tag is lower case.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused by a live carrier whose step tag is in capitals, and names it",
               "deny", role_path("stepdup-create-carrier-upper"), STEP_CREATE_TAGS, carries=STEPDUP_CARRIER)
# Allowed: a free step needs no list_sessions read.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when this session has no list_sessions read",
               "allow", role_path("stepdup-create-no-read"), STEP_CREATE_TAGS)
stepdup_send("a brief for dup-step-a is allowed when this session has no list_sessions read",
             "allow", role_path("stepdup-send-no-read"), STEPDUP_BRIEF)
# Refused: the transcript cannot be read, so the guard cannot tell whether it started a session on the step.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when the transcript cannot be read",
               "deny", role_path("unreadable"), STEP_CREATE_TAGS)

# Allowed: each shape changes one fact of a refused case. These keep the rule narrow.
stepdup_send("a brief to the live carrier itself is allowed: the target already carries the step",
             "allow", role_path("stepdup-send-self"), STEPDUP_BRIEF, target=STEPDUP_CARRIER)
# Allowed: the target's own record carries the step, and the transcript holds no list read. The brief goes to the carrier.
stepdup_send("a brief to a target that carries the step is allowed with no list_sessions read in the transcript",
             "allow", role_path("stepdup-send-target-only"), STEPDUP_BRIEF, target=STEPDUP_CARRIER)
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when the carrier is archived",
               "allow", role_path("stepdup-create-archived"), STEP_CREATE_TAGS)
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when a whole read finds no live session on it",
               "allow", role_path("stepdup-create-empty"), STEP_CREATE_TAGS)
stepdup_create("a create_session tagged cs-step:dup-step-c is allowed when the live carrier holds only dup-step-a",
               "allow", role_path("stepdup-create-carrier"), ["cs-build:lane", "cs-step:dup-step-c", "cs-repo:o/r"])
# Refused: the brief line names the step, and a leftover cs-step tag that names another is not read.
stepdup_create("a create_session with a brief line for dup-step-a and a leftover tag cs-step:dup-step-c is refused by the live carrier of dup-step-a: the brief line names the step",
               "deny", role_path("stepdup-create-carrier"), ["cs-repo:o/r"], prompt=LANE_GRANT + "\n" + STEPDUP_BRIEF,
               leftover=["cs-build:lane", "cs-step:dup-step-c"], carries=STEPDUP_CARRIER)
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when the live carrier holds only dup-step-ab: a step id is exact",
               "allow", role_path("stepdup-create-near"), STEP_CREATE_TAGS)
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when the live carrier is in another cs-repo",
               "allow", role_path("stepdup-create-other-repo"), STEP_CREATE_TAGS)

# Refused: an earlier create_session for the step started STEPDUP_MADE, which no list read shows. The whole read before it
# holds no carrier, so only the create's own result makes the session live. The refusal names it.
stepdup_create("a second create_session tagged cs-step:dup-step-a is refused while the session an earlier create started carries the step, and names it",
               "deny", role_path("stepdup-chain-made"), STEP_CREATE_TAGS, carries=STEPDUP_MADE)
# Refused: the same carrier holds the step against a lane brief sent to another lane on the topic.
stepdup_send("a lane brief for dup-step-a is refused while the session an earlier create started carries the step, and names it",
             "deny", role_path("stepdup-chain-made-send"), STEPDUP_BRIEF, carries=STEPDUP_MADE)

# Refused: a later list read shows that session live with no tags. The row says it runs, and the create says what it carries.
stepdup_create("a second create_session tagged cs-step:dup-step-a is refused while a later list row shows the session an earlier create started, live and with no tags",
               "deny", role_path("stepdup-chain-made-listed"), STEP_CREATE_TAGS, carries=STEPDUP_MADE)
# Refused: the later row is live and holds a tag of the host's own. A row's tags never replace what the start call says.
stepdup_create("a second create_session tagged cs-step:dup-step-a is refused while a later list row shows the session an earlier create started, live and with a host tag",
               "deny", role_path("stepdup-chain-made-listed-tagged"), STEP_CREATE_TAGS, carries=STEPDUP_MADE)
# Allowed: a start that named its step by its brief line, with no tags, is the brief's target.
stepdup_send("a brief to a lane this session started by a brief line with no tags is allowed",
             "allow", role_path("stepdup-start-brief-line"), STEPDUP_BRIEF, target=ROLE_NEW)
# Refused: the archive of that session failed, so it still runs.
stepdup_create("a second create_session tagged cs-step:dup-step-a is refused when the archive of the session an earlier create started failed",
               "deny", role_path("stepdup-chain-archive-refused"), STEP_CREATE_TAGS, carries=STEPDUP_MADE)
# Allowed: the later list read shows that session archived.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when a later list row with no tags shows the session an earlier create started as archived",
               "allow", role_path("stepdup-chain-made-listed-archived"), STEP_CREATE_TAGS)

# Allowed: the first create of a chain, after a full page with no carrier. No create precedes it.
stepdup_create("the first create_session tagged cs-step:dup-step-a is allowed after a full page of forty with no carrier",
               "allow", role_path("stepdup-chain-first"), STEP_CREATE_TAGS)
# Allowed: the earlier create named no session, because its result is an error. It started no live session.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when the earlier create for the step failed and named no session",
               "allow", role_path("stepdup-chain-failed"), STEP_CREATE_TAGS)
# Allowed: the session the earlier create started was archived afterwards, so it is no live carrier.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when the session an earlier create started was archived",
               "allow", role_path("stepdup-chain-archived"), STEP_CREATE_TAGS)
# Allowed: the session the earlier create started carries dup-step-a, not dup-step-c, so a create for dup-step-c is not held.
stepdup_create("a create_session tagged cs-step:dup-step-c is allowed when the session an earlier create started carries only dup-step-a",
               "allow", role_path("stepdup-chain-made"), ["cs-build:lane", "cs-step:dup-step-c", "cs-repo:o/r"])

# Allowed: an errored create names no session, even when its text holds a session_ word, so a retry of the step is not
# held by a session that was never started.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when an earlier create failed with session_limit and named no session",
               "allow", role_path("stepdup-error-session-limit"), STEP_CREATE_TAGS)
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when an earlier create failed with an invalid parent_session_id and named no session",
               "allow", role_path("stepdup-error-bad-parent"), STEP_CREATE_TAGS)
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when an earlier create failed with a null session_id and named no session",
               "allow", role_path("stepdup-error-null-id"), STEP_CREATE_TAGS)
# Refused: a successful create names its session in each shape its result takes, and the retry names that session.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when an earlier create returned an id, and names that session",
               "deny", role_path("stepdup-ok-id"), STEP_CREATE_TAGS, carries="session_OK01")
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when an earlier create returned a created-session line, and names that session",
               "deny", role_path("stepdup-ok-plain"), STEP_CREATE_TAGS, carries="session_OK02")
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when an earlier create returned a session_id, and names that session",
               "deny", role_path("stepdup-ok-session-id"), STEP_CREATE_TAGS, carries="session_OK03")
# Refused: a successful create whose result nests its id under ccr, and the retry names that session. The id is read
# from the ccr object under either key, as a get_session record holds it.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when an earlier create's result nests its id under ccr, and names that session",
               "deny", role_path("stepdup-nest-id"), STEP_CREATE_TAGS, carries="session_NEST01")
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when an earlier create's result nests its session_id under ccr, and names that session",
               "deny", role_path("stepdup-nest-session-id"), STEP_CREATE_TAGS, carries="session_NEST02")
stepdup_send("a lane brief for dup-step-a is refused when an earlier create's result nests its id under ccr, and names that session",
             "deny", role_path("stepdup-nest-send"), STEPDUP_BRIEF, carries="session_NEST01")
# Allowed: a nested id that is null names no session, so the retry of the step is not held.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when an earlier create's result nests a null id under ccr",
               "allow", role_path("stepdup-nest-null"), STEP_CREATE_TAGS)
# Allowed: an errored create names no session, nested or not.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when an earlier create failed and its result nests an id under ccr",
               "allow", role_path("stepdup-nest-error"), STEP_CREATE_TAGS)
# Allowed: an errored create whose result is an object with a flat id names no session, so the retry of the step passes.
# The guard reads no id from an errored result, whatever its shape.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when an earlier create failed and its result is an object with an id",
               "allow", role_path("stepdup-error-flat-id"), STEP_CREATE_TAGS)

# Refused: a triage target has no step lease and no start call here, so its work is unknown. Its record is not read for it,
# and a whole list read changes nothing. Chosen refusal: the step itself may be free.
stepdup_send("a lane brief for dup-step-a to a cs-build:triage target with no lease and no start call here is refused, though a whole read shows no carrier",
             "deny", role_path("step-triage-listed"), STEPDUP_BRIEF, target=ROLE_OTHER, rule="lane-one-topic")


# The lease arm of the create (decision lease, slice 3a): a live lease on the step, read from this checkout's origin, refuses
# a start on that step with the tag read's verdict unchanged beside it. The lease is named by the step's lease name, the one
# home in shared_names. A holder with a digit after `session_` gets a send id too; the create arm needs none. The refusal's
# remedy is `lease show` on the step, never `lease lift`: only the owner lifts a lease.
from shared_names import step_lease_name  # noqa: E402  the step lease name's one home (hooks/shared_names.py)

STEPDUP_LEASE = step_lease_name("dup-step-a")
STEPDUP_HOLDER = "session_1STEPDUPHOLD01"  # a cloud lane that took the step lease on its topic
STEPDUP_HELD = lt_lease_clone("stepdup-held", holder=STEPDUP_HOLDER, lease=STEPDUP_LEASE, topic="dup-topic")
STEPDUP_CALLER = lt_lease_clone("stepdup-caller", holder=LT_CLOUD_HOLDER, lease=STEPDUP_LEASE, topic="dup-topic")  # this run's caller
STEPDUP_RELEASED = lt_lease_clone("stepdup-released", holder=STEPDUP_HOLDER, given=True, lease=STEPDUP_LEASE, topic="dup-topic")
STEPDUP_FREE = lt_lease_clone("stepdup-free", lease=STEPDUP_LEASE)
STEPDUP_UNREACHABLE = lt_lease_clone("stepdup-unreachable", holder=STEPDUP_HOLDER, missing=True, lease=STEPDUP_LEASE)
STEPDUP_LEASE_REMEDY = ("lease show " + STEPDUP_LEASE,)
# The lease read runs git, so the lease cases put git's folder on the guard's PATH beside the no-open-pull-request stand-in.
STEPDUP_LEASE_PATH = STEPDUP_NO_OPEN_PR + os.pathsep + GIT_PATH
# The gh stand-in alone, so `git remote get-url` cannot start here. The interpreter's folder is left out: on some hosts it holds git.
STEPDUP_NOGIT_PATH = ARCHCLOSED

# Refused: the step's lease is live on origin. The whole read holds no carrier, so only the lease refuses the start.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused while the step's lease is live on origin, though the whole read holds no carrier",
               "deny", role_path("stepdup-create-empty"), STEP_CREATE_TAGS, carries=STEPDUP_LEASE_REMEDY, lacks=("lease lift",),
               cwd=STEPDUP_HELD, env_path=STEPDUP_LEASE_PATH)
# Refused: the caller holds the step's lease itself. The arm takes no id compare, so the caller's own lease refuses too.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when the caller itself holds the step's lease",
               "deny", role_path("stepdup-create-empty"), STEP_CREATE_TAGS, carries=STEPDUP_LEASE_REMEDY, lacks=("lease lift",),
               cwd=STEPDUP_CALLER, env_path=STEPDUP_LEASE_PATH)
# Refused: the lease read cannot finish, so the guard cannot tell whether the step is held. The refusal is unknown, not free.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when the step's lease cannot be read from origin",
               "deny", role_path("stepdup-create-empty"), STEP_CREATE_TAGS, carries=("dup-step-a",), lacks=("lease lift",),
               cwd=STEPDUP_UNREACHABLE, env_path=STEPDUP_LEASE_PATH)
# Allowed, the green control: a given-back lease holds nothing, so the tag read decides, and it finds no carrier.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when the step's lease was given back and the whole read holds no carrier",
               "allow", role_path("stepdup-create-empty"), STEP_CREATE_TAGS, cwd=STEPDUP_RELEASED, env_path=STEPDUP_LEASE_PATH)
# Allowed, the green control: no lease ref on the step, so the tag read decides as it does on main.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed when no lease is taken on the step and the whole read holds no carrier",
               "allow", role_path("stepdup-create-empty"), STEP_CREATE_TAGS, cwd=STEPDUP_FREE, env_path=STEPDUP_LEASE_PATH)
# Refused: git names no origin for the checkout, so the step's lease cannot be read from it. The refusal is unknown, not free,
# though the lease is not taken and the whole read holds no carrier.
stepdup_create("a create_session tagged cs-step:dup-step-a is refused when git names no origin for its checkout",
               "deny", role_path("stepdup-create-empty"), STEP_CREATE_TAGS, carries=("could not be read from this checkout's origin",),
               lacks=("lease lift",), cwd=STEPDUP_FREE, env_path=STEPDUP_NOGIT_PATH)
# Allowed, the green control beside that refusal: a checkout with no origin remote at all is no lease's repo, so the tag read
# decides. git answers "no such remote" here, which is no unknown.
stepdup_create("a create_session tagged cs-step:dup-step-a is allowed in a checkout with no origin remote, the whole read holds no carrier",
               "allow", role_path("stepdup-create-empty"), STEP_CREATE_TAGS, cwd=PUSHNOREMOTE, env_path=STEPDUP_LEASE_PATH)

# The lease arm of a brief: a live step lease whose holder is not the target refuses the brief, under lane-step-dup. The holder
# is STEPDUP_HOLDER. A target that carries the step and a cs-repo tag, and a
# desktop holder, are judged in section 15173.
def stepdup_lease_send(name, expected, transcript, target, cwd, carries=(), lacks=()):
    """stepdup_send from a checkout with a lease on the step, with git on the guard's PATH."""
    stepdup_send(name, expected, role_path(transcript), STEPDUP_BRIEF, target=target, cwd=cwd, carries=carries, lacks=lacks,
                 env_path=STEPDUP_LEASE_PATH)


stepdup_lease_send("a brief to a lane with no step tag is refused while another session holds the step's lease, though the whole read holds no carrier",
                   "deny", "stepdup-brief-empty", STEPDUP_NEW, STEPDUP_HELD, carries=STEPDUP_LEASE_REMEDY, lacks=("lease lift",))
# Refused: a target that carries the step and no cs-repo tag is judged by the lease of the checkout's origin alone.
stepdup_lease_send("a brief to a lane that carries the step and no cs-repo tag is refused while another session holds the step's lease",
                   "deny", "stepdup-brief-carries-norepo", STEPDUP_NEW, STEPDUP_HELD, carries=STEPDUP_LEASE_REMEDY, lacks=("lease lift",))
# Refused: the target is no lane (cs-build:triage), and the step is still another session's.
stepdup_lease_send("a lane brief to a cs-build:triage target is refused while another session holds the step's lease",
                   "deny", "stepdup-triage-started", ROLE_OTHER, STEPDUP_HELD, carries=STEPDUP_LEASE_REMEDY, lacks=("lease lift",))
# Allowed: the target is the holder, so the brief starts no second lane, though its tags name no step.
stepdup_lease_send("a brief to the step lease's own holder, whose tags name no step, is allowed",
                   "allow", "stepdup-brief-holder-empty", STEPDUP_HOLDER, STEPDUP_HELD)
# Allowed: the checkout's origin is another repo than the target's cs-repo, so its lease on the step is not the target's step.
STEPDUP_ELSEWHERE = lt_lease_clone("stepdup-elsewhere", holder=STEPDUP_HOLDER, lease=STEPDUP_LEASE, topic="dup-topic",
                                   repo="other")
stepdup_lease_send("a brief to a non-holder of a live step lease, sent from another repo's checkout, is allowed",
                   "allow", "stepdup-brief-empty", STEPDUP_NEW, STEPDUP_ELSEWHERE)
# Allowed, the green control: no lease ref on the step, so the start calls decide.
stepdup_lease_send("a brief to a lane with no step tag is allowed when no lease is taken on the step and the whole read holds no carrier",
                   "allow", "stepdup-brief-empty", STEPDUP_NEW, STEPDUP_FREE)

# The desktop app's send (ruling own-translator-every-family): a live lease that another session holds is positive evidence,
# though the target has no readable work. The holder's own brief is the control. The unread sources are in section 15173.
for _name, _expected, _target in (
        ("a desktop brief to a lane with no readable work is refused while another session holds the step's lease",
         "deny", "local_6b2f1c20-0000-4000-8000-00000000e603"),
        ("a desktop brief to the step lease's own holder is allowed", "allow", STEPDUP_HOLDER)):
    add("lane-step-dup: " + _name, _expected, rule="lane-step-dup" if _expected == "deny" else None,
        tool=DESKTOP_SEND_MESSAGE, cwd=STEPDUP_HELD, silent=_expected == "allow",
        transcript=role_path("stepdup-brief-empty"), env=ROLE_ENV, env_path=STEPDUP_LEASE_PATH, session_id=_target,
        message=STEPDUP_BRIEF, carries=STEPDUP_LEASE_REMEDY if _expected == "deny" else (),
        lacks=("lease lift",) if _expected == "deny" else ())
