# section 15866
FAMILY = "sendmessage-session-id"
#
# Rule sendmessage-session-id. SendMessage addresses an agent by name. A `session_` id is no agent name, and auto mode
# refused a SendMessage that named one. So a SendMessage whose `to` starts `session_` is refused: its hand-off could go
# missing, and whether SendMessage delivers to such an id is unmeasured. The refusal names the right tool,
# mcp__claude-code-remote__send_message, and its session_id argument. Only SendMessage with such a `to` is refused.
# An agent name, @parent, an empty, missing or non-string `to`, and the right tool itself all pass.
# The allows are as load-bearing as the refusals: a false alarm here stops a hand-off to a reviewer or the parent.
# The same rule also reads a lane's built-in SendMessage to the bare agentId of a spawn (the send half of decision
# agent-name-on-spawn). Its cases sit in the section after these: a named spawn's id is denied, an unnamed spawn's id, or one
# whose name is spaces only, is allowed.
SENDMESSAGE_RULE = "sendmessage-session-id"
SENDMESSAGE_TOOL = "SendMessage"
SENDMESSAGE_STEER = (SEND_MESSAGE, "session_id")  # the remedy names the right tool and the argument that takes the id
SENDMESSAGE_BODY = "Review the diff and report back."


def sendmessage_refuse(name, to):
    """A SendMessage the guard refuses. The reason names its rule, and the right tool with its session_id argument."""
    add("sendmessage-session-id: " + name, "deny", rule=SENDMESSAGE_RULE, tool=SENDMESSAGE_TOOL, cwd=NOGIT,
        carries=SENDMESSAGE_STEER, to=to, message=SENDMESSAGE_BODY)


def sendmessage_allow(name, **tool_input):
    """A SendMessage the guard lets through silently. This rule refuses none of them."""
    add("sendmessage-session-id: " + name, "allow", tool=SENDMESSAGE_TOOL, cwd=NOGIT, silent=True, **tool_input)


# Refused: a session_ id in `to`, short and full length.
sendmessage_refuse("to a session_ id is refused", "session_abc123")
sendmessage_refuse("to a full-length cloud session id is refused", "session_01AbCdEfGhIjKlMnOpQrStUv")
# Allowed: an agent name and the parent, which SendMessage reaches as before.
sendmessage_allow("to an agent name, reviewer-1, is allowed", to="reviewer-1", message=SENDMESSAGE_BODY)
sendmessage_allow("to @parent is allowed", to="@parent", message=SENDMESSAGE_BODY)
# Allowed: a `to` with no session_ at its start. The empty string is the empty state, and a name with session_
# mid-name is a near miss that pins the match to the start of the value.
sendmessage_allow("to an empty string is allowed", to="", message=SENDMESSAGE_BODY)
sendmessage_allow("to a name with session_ mid-name is allowed", to="my-session_1", message=SENDMESSAGE_BODY)
# Allowed: a near miss to the prefix. Each pins the match to the exact `session_` at the start: a looser prefix such as
# startswith("session") refuses session-abc, a case-insensitive match refuses Session_abc, and a match that drops a
# leading @ refuses @session_abc.
sendmessage_allow("to session-abc, a dash not an underscore, is allowed", to="session-abc", message=SENDMESSAGE_BODY)
sendmessage_allow("to Session_abc, a capital S, is allowed", to="Session_abc", message=SENDMESSAGE_BODY)
sendmessage_allow("to @session_abc, an @ before the id, is allowed", to="@session_abc", message=SENDMESSAGE_BODY)
# Allowed: a missing `to`, and a `to` that is not a string.
sendmessage_allow("a call with no to is allowed", message=SENDMESSAGE_BODY)
sendmessage_allow("to a number is allowed", to=3, message=SENDMESSAGE_BODY)
sendmessage_allow("to null is allowed", to=None, message=SENDMESSAGE_BODY)
sendmessage_allow("to a list that holds a session_ id is allowed", to=["session_abc123"], message=SENDMESSAGE_BODY)
# The right tool is not refused by this rule, even with a session_ id. A cloud session's id goes in session_id.
add("sendmessage-session-id: the right tool, send_message, to a session_ id is allowed", "allow", tool=SEND_MESSAGE,
    cwd=NOGIT, silent=True, session_id=ROLE_OTHER, message=SENDMESSAGE_BODY)


# ---- a lane's SendMessage to a bare agent id (the send half of agent-name-on-spawn, under this rule's id).
# A lane addresses each of its agents by the name given at spawn. So a built-in SendMessage whose `to` is the bare agentId
# of a spawn that had a name is refused. The same send to a spawn with no name, or a name of spaces only, is allowed: the
# SendMessage tool text prescribes the raw agentId when the agent has no name.
# The rule is judged only in a session whose own get_session record is a claude-settings lane (cs-build:lane with the
# cs-repo tag), so a coordinator's send passes. A spawn's agentId is its launch result's toolUseResult.agentId. The spawn
# with no name is NOT refused here: the spawn half of agent-name-on-spawn is not revived (the PreToolUse payload may strip
# `name`, so refusing it could refuse every lane spawn; unmeasured).
AN_LANE_TAGS = ["cs-build:lane", CS_REPO_TAG]
AN_COORD_TAGS = ["cs-build:coordinator", CS_REPO_TAG]
AN_DIR = os.path.join(ROOT, "agentname")                     # the transcripts of the agent-id cases, under this run's root
AN_LANE = os.path.join(AN_DIR, "lane.jsonl")                 # a lane whose spawns are the four below
AN_COORD = os.path.join(AN_DIR, "coordinator.jsonl")         # a coordinator with the same spawns: never judged
AN_UNTAGGED = os.path.join(AN_DIR, "untagged.jsonl")         # a record with no tag, and the same spawns: only the checkout can show a lane
AN_MISSING = os.path.join(AN_DIR, "never-written.jsonl")     # a transcript path that is never written
AN_NAMED_ID = "agnamed0001"    # the spawn given the name overlap-a
AN_UNNAMED_ID = "agunnamed01"  # the spawn given no name
AN_OLD_ID = "agsameold01"      # the older of two spawns that both took the name reviewer-x
AN_NEW_ID = "agsamenew01"      # the newer spawn, which holds the name reviewer-x
AN_BLANK_ID = "agblank0001"    # the spawn given a name of spaces only, which is no name
AN_CALLER_ID = "agcaller001"   # the agent a send comes from: a call with an agent_id is no lane's send
AN_STEER_WORDS = ("name",)     # the remedy says to send to the name given at spawn


def an_spawn(tool_id, agent, name=None):
    """One Agent spawn and its launch result. The spawn's input carries `name` when given; the result's toolUseResult holds
    the agentId the guard reads."""
    tool_input = {"subagent_type": "builder", "prompt": "Build the list."}
    if name is not None:
        tool_input["name"] = name
    return [role_use(tool_id, "Agent", tool_input),
            role_result(tool_id, "Async agent launched successfully.\nagentId: %s" % agent, {"agentId": agent})]


def write_an_transcripts():
    """The lane and the coordinator, each with the same five spawns: a named one, an unnamed one, two that took one name in
    turn, and one whose name is spaces only. AN_MISSING is never written."""
    os.makedirs(AN_DIR, exist_ok=True)
    spawns = (an_spawn("s1", AN_NAMED_ID, "overlap-a") + an_spawn("s2", AN_UNNAMED_ID)
              + an_spawn("s3", AN_OLD_ID, "reviewer-x") + an_spawn("s4", AN_NEW_ID, "reviewer-x")
              + an_spawn("s5", AN_BLANK_ID, "   "))
    for path, tags in ((AN_LANE, AN_LANE_TAGS), (AN_COORD, AN_COORD_TAGS), (AN_UNTAGGED, [])):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(role_call("g1", tags) + spawns) + "\n")


lazy_fixture([AN_LANE, AN_COORD, AN_UNTAGGED], write_an_transcripts)


def agent_send_refuse(name, to, transcript=AN_LANE, cwd=NOGIT):
    """A lane's SendMessage to a bare agent id that a named spawn holds. The rule denies it, and the reason never names
    the agent id."""
    add("sendmessage-session-id: " + name, "deny", rule=SENDMESSAGE_RULE, tool=SENDMESSAGE_TOOL, cwd=cwd,
        env=ROLE_ENV, transcript=transcript, carries=AN_STEER_WORDS, lacks=(AN_NAMED_ID, AN_NEW_ID),
        to=to, message=SENDMESSAGE_BODY)


def agent_send_allow(name, to, transcript=AN_LANE, agent_id=None, cwd=NOGIT):
    """A SendMessage the guard lets through silently, on the lane's transcript unless the case names another."""
    add("sendmessage-session-id: " + name, "allow", tool=SENDMESSAGE_TOOL, cwd=cwd, silent=True,
        env=ROLE_ENV, transcript=transcript, agent_id=agent_id, to=to, message=SENDMESSAGE_BODY)


# Refused: a lane's send to the bare id of its named spawn, plain, with a ` [ref]` suffix, and to the newer of two spawns
# that took one name, which holds that name now.
agent_send_refuse("a lane's send to the bare agent id of a named spawn is refused", AN_NAMED_ID)
agent_send_refuse("a lane's send to a named spawn's bare id with a ` [ref]` suffix is refused: the suffix is stripped",
                  AN_NAMED_ID + " [a1b2c3]")
agent_send_refuse("a lane's send to the newer of two spawns that took one name is refused: it holds the name",
                  AN_NEW_ID)
# Allowed: a lane's send to the bare id of a spawn with no name, or a name of spaces only. The SendMessage tool text
# prescribes the raw agentId when the agent has no name, and a blank name is no name.
agent_send_allow("a lane's send to the bare agent id of a spawn with no name is allowed", AN_UNNAMED_ID)
agent_send_allow("a lane's send to the bare agent id of a spawn whose name is spaces only is allowed: a blank name is no name",
                 AN_BLANK_ID)
# Allowed: a name, `main`, and an id no spawn holds pass. The guard reads a name as the address it is.
agent_send_allow("a lane's send to a name, overlap-a, is allowed", "overlap-a")
agent_send_allow("a lane's send to main is allowed", "main")
agent_send_allow("a lane's send to an id no spawn holds is allowed", "agnothere01")
# Allowed: the older of two spawns that took one name. The newer spawn holds the name, so the raw id is the only route.
agent_send_allow("a lane's send to the older of two same-name spawns is allowed: the newer spawn holds the name",
                 AN_OLD_ID)
# Allowed: a send from an agent, which carries an agent_id, is no lane's own send.
agent_send_allow("a send from an agent to a named spawn's bare id is allowed: the call carries an agent_id",
                 AN_NAMED_ID, agent_id=AN_CALLER_ID)
# Allowed: a transcript that is missing, or no transcript path at all, proves no lane, so nothing is judged.
agent_send_allow("a send to a named spawn's bare id with a missing transcript is allowed", AN_NAMED_ID,
                 transcript=AN_MISSING)
agent_send_allow("a send to a named spawn's bare id with no transcript path is allowed", AN_NAMED_ID, transcript=None)
# Allowed: a coordinator is no lane, so its send to a named spawn's bare id is not judged by this rule.
agent_send_allow("a coordinator's send to a named spawn's bare id is allowed: only a lane is judged", AN_NAMED_ID,
                 transcript=AN_COORD)

# A lane with no tag: its record carries none (AN_UNTAGGED), so only the call's checkout shows a lane (slice 4, decision session-tiers):
# lane/<step> in claude-settings, or its own step lease on a claude-settings origin. The fixtures are built in s13410 (the SL_ names).
# A guard that reads the tags only allows each refusal below. The lease is read last: a send to an unnamed spawn from a checkout whose
# lease read fails is allowed, so a read that came first would refuse it.
agent_send_refuse("an untagged record on lane/<step> in claude-settings: a send to a named spawn's bare id is refused", AN_NAMED_ID,
                  transcript=AN_UNTAGGED, cwd=SL_LANE_CS)
agent_send_refuse("an untagged record holding its own step lease in claude-settings: a send to a named spawn's bare id is refused",
                  AN_NAMED_ID, transcript=AN_UNTAGGED, cwd=SL_STEP_CS)
agent_send_refuse("an untagged record whose step lease read fails in claude-settings: a send to a named spawn's bare id is refused",
                  AN_NAMED_ID, transcript=AN_UNTAGGED, cwd=SL_STEP_BROKEN)
agent_send_allow("an untagged record holding the step lease in another repo: a send to a named spawn's bare id is allowed",
                 AN_NAMED_ID, transcript=AN_UNTAGGED, cwd=SL_STEP_A)
agent_send_allow("an untagged record on lane/<step> in another repo: a send to a named spawn's bare id is allowed",
                 AN_NAMED_ID, transcript=AN_UNTAGGED, cwd=SL_LANE_A)
agent_send_allow("an untagged record holding another session's step lease: a send to a named spawn's bare id is allowed",
                 AN_NAMED_ID, transcript=AN_UNTAGGED, cwd=SL_STEP_OTHER)
agent_send_allow("an untagged record on main with no lease: a send to a named spawn's bare id is allowed",
                 AN_NAMED_ID, transcript=AN_UNTAGGED, cwd=SL_MAIN_CS)
agent_send_allow("a batch runner with its batch lease and no step lease: a send to a named spawn's bare id is allowed",
                 AN_NAMED_ID, transcript=AN_UNTAGGED, cwd=SL_BATCH_CS)
agent_send_allow("a batch runner on lane/<step> in claude-settings with its batch lease: a send to a named spawn's bare id is allowed",
                 AN_NAMED_ID, transcript=AN_UNTAGGED, cwd=SL_BATCH_LANE_CS)
add("sendmessage-session-id: an untagged record in a checkout whose origin git cannot name: a send to a named spawn's bare id is refused",
    "deny", rule=SENDMESSAGE_RULE, tool=SENDMESSAGE_TOOL, cwd=SL_MAIN_CS, env=ROLE_ENV, transcript=AN_UNTAGGED, env_path=ARCHCLOSED,
    carries=AN_STEER_WORDS, lacks=(AN_NAMED_ID, AN_NEW_ID), to=AN_NAMED_ID, message=SENDMESSAGE_BODY)
agent_send_allow("an unreadable step lease and a send to an unnamed spawn's bare id: allowed, the lease is read last",
                 AN_UNNAMED_ID, transcript=AN_UNTAGGED, cwd=SL_STEP_BROKEN)


# =========================================================================== 5d. cite by id
