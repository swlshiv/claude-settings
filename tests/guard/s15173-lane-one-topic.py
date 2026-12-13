# section 15173
FAMILY = "lane-one-topic"
#
# Rule lane-one-topic. A lane is one topic, and its topic comes from its title, `Lane <slug>: <topic>` (LANE_TITLE_FORM).
# Tags are retired, so no record here has a tags key. A record is a lane when it names a parent session or its title is
# that form. A send_message whose first non-blank line is `Lane brief: <step>. Topic: <topic>.` is refused when the
# target's newest record is a lane whose topic differs from the brief's Topic, or when the brief names no Topic. A lane
# record with no lane-form title is refused: its topic cannot be read. Any other message passes, and so does a brief to
# a target that is no lane. A marker brief with no record of its target is refused. Only a marker brief reads the
# transcript: a message without the marker passes unread.
LANE_ONE_TOPIC = "lane-one-topic"
SEND_MESSAGE = "mcp__claude-code-remote__send_message"
TOPIC_STEER = (("topic", "Topic"),)  # the refusal steers the sender to name the topic
NO_RECORD_TEXT = "holds no get_session"  # the reason a target with no record gets; no topic or title refusal prints it


def step_refuse(name, transcript, message, target=ROLE_OTHER, carries=(), lacks=(), record_missing=False):
    """A send_message the guard refuses. The reason names its rule, and the rule's own id. `lacks` names fragments
    the reason must not hold. Unless `record_missing` (the target has no record, or the transcript cannot be read), the
    reason must not be the no-record one: a fixture the topic cannot be read from is not a pass for a no-record refusal."""
    if not record_missing:
        lacks = tuple(lacks) + (NO_RECORD_TEXT,)
    add("lane-one-topic: " + name, "deny", rule=LANE_ONE_TOPIC, tool=SEND_MESSAGE, cwd=NOGIT, transcript=transcript,
        env=ROLE_ENV, session_id=target, message=message, carries=carries, lacks=lacks)


def step_allow(name, transcript, message, target=ROLE_OTHER, env_path=fake_gh_path(ARCHCLOSED)):
    """A send_message the guard lets through silently. A brief that names a step also reads the open pull requests
    (lane-step-dup-pr), so the default is a stand-in tool that holds none open."""
    add("lane-one-topic: " + name, "allow", tool=SEND_MESSAGE, cwd=NOGIT, silent=True, transcript=transcript,
        env=ROLE_ENV, session_id=target, message=message, env_path=env_path)


# Refused: the brief's topic differs from the lane's. Each brief names the lane's own step, so a match on the step
# alone cannot pass it. The lane's record is tagless: its topic is read from its title.
step_refuse("a brief for topic colors to a lane on topic icons is refused, though it names the lane's own step",
            role_path("title-topic-lane"), "Lane brief: icon-a. Topic: colors.",
            carries=("names a topic the lane does not hold",))
# Refused, and the steer says to start one with create_session: the sender already holds a lane, so a new lane is the
# right next step here. The create_session start's reason is split from this one, so the steer must stay on this side.
step_refuse("a brief for topic colors to a lane on topic icons keeps the steer to start one with create_session",
            role_path("title-topic-lane"), "Lane brief: icon-b. Topic: colors.",
            carries=("start one with create_session",))
# Refused: a lane with a topic gets a brief that names none. The steer names the topic, so the sender can fix it.
step_refuse("a brief that names no topic, to a lane with a topic, is refused, and the steer names the topic",
            role_path("title-topic-lane"), "Lane brief: icon-a.", carries=TOPIC_STEER)
# Refused: the match is exact. Topic icons-v2 is not topic icons, though it holds it as a substring.
step_refuse("a brief for topic icons-v2 to a lane on topic icons is refused: a substring is not the topic",
            role_path("title-topic-lane"), "Lane brief: icon-b. Topic: icons-v2.",
            carries=("names a topic the lane does not hold",))
# Refused: the marker is the first non-blank line, so leading blank lines do not hide it from the judge.
step_refuse("a brief after two blank lines is judged: the marker is the first non-blank line",
            role_path("title-topic-lane"), "\n\nLane brief: icon-a. Topic: colors.",
            carries=("names a topic the lane does not hold",))
# Refused: a lane record whose title is not the lane form has no topic to judge a brief by, though it names a parent
# session. icon-c is no step of any title, and the reason is the lane's topic, not its missing record.
step_refuse("a brief to a lane whose title is not the lane form is refused: its topic cannot be read",
            role_path("title-no-form-lane"), "Lane brief: icon-c. Topic: icons.")
# Allowed: a record that carries a lane tag and nothing else is no lane. No parent id and no lane-form title make it so,
# whatever its tags say (no guard reads a session tag), so the brief passes unjudged, though its topic is icons. The brief
# names step icon-a, which the record does not hold, so the transcript also holds a whole list read with no live carrier.
step_allow("a brief for topic colors to a record that carries only a lane tag, with no parent and no lane title, is allowed",
           role_path("tag-only-listed"), "Lane brief: icon-a. Topic: colors.")
# Refused, and a lane with a lane-form title and no parent id is still a lane: its title's topic decides the brief.
step_refuse("a lane title with no parent id still makes a lane: a brief for topic colors to topic icons is refused",
            role_path("title-topic-no-parent"), "Lane brief: icon-a. Topic: colors.",
            carries=("names a topic the lane does not hold",))
# Refused: a lane that create_session started on topic icons, with its result as JSON, then as plain text. Each
# result shape has its own fixture, so a reader that takes only one shape fails one case.
step_refuse("a brief for topic colors to a lane that create_session started on topic icons (JSON result) is refused",
            role_path("title-create-json"), "Lane brief: icon-b. Topic: colors.", target=ROLE_NEW,
            carries=("names a topic the lane does not hold",))
step_refuse("a brief for topic colors to a lane that create_session started on topic icons (plain result) is refused",
            role_path("title-create-text"), "Lane brief: icon-b. Topic: colors.", target=ROLE_NEW,
            carries=("names a topic the lane does not hold",))
# Refused: the lane's record comes back wrapped as another session's untrusted text. The topic is still read from it.
step_refuse("a brief for topic colors to a lane on topic icons, its record wrapped, is refused",
            role_path("title-topic-lane-wrapped"), "Lane brief: icon-a. Topic: colors.",
            carries=("names a topic the lane does not hold",))
# Refused: no record of the target in the transcript, so the guard cannot tell the lane's topic. This is the control
# for the no-record reason, so it does not forbid that reason.
step_refuse("a marker brief to a target with no record in the transcript is refused",
            role_path("no-record"), "Lane brief: icon-b. Topic: icons.", record_missing=True)
# Refused, and paired with the cost case below: the transcript cannot be read, so a marker brief is refused.
step_refuse("a marker brief whose transcript cannot be read is refused",
            role_path("unreadable"), "Lane brief: icon-b. Topic: icons.", record_missing=True)
# Passes, the cost pair of the refusal above: a message without the marker passes with the same unreadable
# transcript, so it reads none. A guard that read the transcript for every message would refuse it here.
step_allow("a message without the marker passes with an unreadable transcript, so it reads no transcript",
           role_path("unreadable"), "Status: PR #12 merged for icon-a.")
# Passes: a status message about the lane's step, with no marker.
step_allow("a status message about the lane's step, with no marker, is allowed",
           role_path("title-topic-lane"), "Status: PR #12 merged for icon-a.")
# Passes: the marker is not the first line, so the brief is not judged, though its topic differs.
step_allow("a marker on line two is not the first line, so the brief is not judged",
           role_path("title-topic-lane"), "Status: PR #12 merged.\nLane brief: icon-a. Topic: colors.")
# Passes: one lane, one topic, many steps. A new step on the lane's own topic is allowed.
step_allow("a brief for a new step on the lane's own topic is allowed: one lane, one topic",
           role_path("title-topic-lane-listed"), "Lane brief: icon-b. Topic: icons.")
step_allow("a brief for the lane's own step on its own topic is allowed",
           role_path("title-topic-lane"), "Lane brief: icon-a. Topic: icons.")
# Refused: a lane with no lane-form title has no topic to judge a brief by, so its second step is refused as well.
step_refuse("a brief naming the second step of a lane with no lane-form title is refused: its topic cannot be read",
            role_path("title-no-form-lane"), "Lane brief: icon-b. Topic: icons.")
# Passes: a lane that create_session started on topic icons, with a new step on that topic, in both result shapes.
step_allow("a brief for a new step on topic icons to a lane that create_session started (JSON result) is allowed",
           role_path("title-create-json-listed"), "Lane brief: icon-b. Topic: icons.", target=ROLE_NEW)
step_allow("a brief for a new step on topic icons to a lane that create_session started (plain result) is allowed",
           role_path("title-create-text-listed"), "Lane brief: icon-b. Topic: icons.", target=ROLE_NEW)
# Passes: a brief to a target that is no lane is not judged, whatever its topic line says. A triage session has no
# lane-form title and names no parent.
step_allow("a brief with topic colors to a target that is no lane (a triage session) is allowed",
           role_path("title-triage-listed"), "Lane brief: icon-b. Topic: colors.")
# Passes: a session with no parent id and no lane-form title is no lane, whatever its title says.
step_allow("a brief with topic colors to a session with no parent and no lane title is allowed",
           role_path("title-plain-session-listed"), "Lane brief: icon-b. Topic: colors.")
# Passes: the newest record decides. A lane read, then a newer triage read, makes the target no lane.
step_allow("the newest record decides: a lane read, then a newer triage read, lets a brief through",
           role_path("title-lane-then-triage-listed"), "Lane brief: icon-b. Topic: colors.")
# Refused: the target's record was set after its newest read, so the record is stale. The steer re-reads the record
# with get_session. It never tells the sender to start a new lane, for a topic lane or a lane with no lane-form title.
step_refuse("a brief for topic icons, after set_session_tags on a topic lane, is refused: re-read the record with get_session",
            role_path("title-topic-lane-retagged"), "Lane brief: icon-b. Topic: icons.",
            carries=("get_session",), lacks=("new lane",))
step_refuse("a brief for topic icons, after set_session_tags on a lane with no lane-form title, is refused: re-read with get_session",
            role_path("title-no-form-lane-retagged"), "Lane brief: icon-b. Topic: icons.",
            carries=("get_session",), lacks=("new lane",))
# A create_session result shaped {"session_id": ...} is a record too: the brief is judged against the lane's topic.
step_allow("a create_session result shaped session_id counts as the record: a brief for its own topic icons passes",
           role_path("title-create-session-id-listed"), "Lane brief: icon-b. Topic: icons.", target=ROLE_NEW)
# The refusal must be the topic's, not the no-record one: a reader that misses the record refuses every brief here.
step_refuse("a create_session result shaped session_id counts as the record: a brief for topic colors is refused",
            role_path("title-create-session-id"), "Lane brief: icon-b. Topic: colors.", target=ROLE_NEW,
            carries=("names a topic the lane does not hold",))
# Marker variants: bold, heading and lowercase all open a marker brief. Each names topic icons to a lane on colors.
step_refuse("a bold marker, **Lane brief:** x. Topic: icons., to a lane on topic colors is refused",
            role_path("title-colors-lane"), "**Lane brief:** x. Topic: icons.",
            carries=("names a topic the lane does not hold",))
step_refuse("a heading marker, # Lane brief: x. Topic: icons., to a lane on topic colors is refused",
            role_path("title-colors-lane"), "# Lane brief: x. Topic: icons.",
            carries=("names a topic the lane does not hold",))
step_refuse("a lowercase marker, lane brief: x. topic: icons., to a lane on topic colors is refused",
            role_path("title-colors-lane"), "lane brief: x. topic: icons.",
            carries=("names a topic the lane does not hold",))
# A brief opens with the owner's Grant line, then the marker line. The guard skips the Grant line, so the marker line is
# judged as the marker case above is: topic colors to a lane on topic icons is refused, on the topic's reason.
step_refuse("a Grant line, then a brief for topic colors to a lane on topic icons, is refused: the Grant line is skipped",
            role_path("title-topic-lane"), "Grant: B is good, 13:19 CST Nov 10\nLane brief: icon-a. Topic: colors.",
            carries=("names a topic the lane does not hold",))
# Passes, the green control beside the refusal above: a Grant line, then plain text with no marker, passes as plain
# text does with no Grant line. The Grant line alone is not a refusal.
step_allow("a Grant line, then plain status text with no marker, is allowed",
           role_path("title-topic-lane"), "Grant: B is good, 13:19 CST Nov 10\nStatus: PR #12 merged for icon-a.")
# Refused: a placeholder Grant line is no grant, as on create_session. The brief's topic matches the lane, so only the
# placeholder can refuse it.
step_refuse("a Grant line that holds a placeholder is refused, though the brief's topic matches the lane",
            role_path("title-topic-lane"), "Grant: <owner words>, <time>\nLane brief: icon-a. Topic: icons.")


# =========================================================================== a header stamp matches the clock
