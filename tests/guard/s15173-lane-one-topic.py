# section 15173
FAMILY = "lane-one-topic"
#
# Rule lane-one-topic. A lane is one topic. A send_message whose first non-blank line is `Lane brief: <step>. Topic: <topic>.`
# is judged by the target's work: its live step lease, else this transcript's create_session call of it. The tags of its
# get_session or list_sessions record are not read. A brief whose Topic differs from the one that work names is refused. Work
# with no topic (an older lane) is judged by its steps. A target with neither a lease nor a start call here is refused.
# Any other message passes unread. Only a marker brief reads the transcript.
LANE_ONE_TOPIC = "lane-one-topic"
SEND_MESSAGE = "mcp__claude-code-remote__send_message"
TOPIC_STEER = (("topic", "Topic"),)  # the refusal steers the sender to name the topic


def step_refuse(name, transcript, message, target=ROLE_OTHER, carries=(), lacks=(), session=None, config=None, cwd=NOGIT,
                env_path=None):
    """A send_message the guard refuses. The reason names its rule, and the rule's own id. `lacks` names fragments
    the reason must not hold. `session` and `config` name the sender and its feedback folder, for a message whose
    Grant line is a relay (section 15172 builds that folder). `cwd` is the sender's checkout: a checkout with a lease on
    the brief's step is the lease arm's read. `env_path` is the guard's PATH; None is the narrow default, which has no git."""
    add("lane-one-topic: " + name, "deny", rule=LANE_ONE_TOPIC, tool=SEND_MESSAGE, cwd=cwd, transcript=transcript,
        env=ROLE_ENV, session_id=target, message=message, carries=carries, lacks=lacks, session=session, config=config,
        env_path=env_path)


def step_allow(name, transcript, message, target=ROLE_OTHER, env_path=fake_gh_path(ARCHCLOSED), session=None,
               config=None, cwd=NOGIT):
    """A send_message the guard lets through silently. A brief that names a step also reads the open pull requests
    (lane-step-dup-pr), so the default is a stand-in tool that holds none open. `session` and `config` as in step_refuse."""
    add("lane-one-topic: " + name, "allow", tool=SEND_MESSAGE, cwd=cwd, silent=True, transcript=transcript,
        env=ROLE_ENV, session_id=target, message=message, env_path=env_path, session=session, config=config)


# Refused: the brief's topic differs from the lane's. Each brief names the lane's own step, so a match on the step
# alone cannot pass it. The refusal also tells the sender to tell the refused lane that its work moved.
step_refuse("a brief for topic colors to a lane on topic icons is refused, though it names the lane's own step",
            role_path("step-topic-lane"), "Lane brief: icon-a. Topic: colors.",
            carries=("tell the refused lane", "moved"))
# Refused, and the steer says to start one with create_session: the sender already holds a lane, so a new lane is the
# right next step here. The create_session start's reason is split from this one, so the steer must stay on this side.
step_refuse("a brief for topic colors to a lane on topic icons keeps the steer to start one with create_session",
            role_path("step-topic-lane"), "Lane brief: icon-b. Topic: colors.",
            carries=("start one with create_session",))
# Refused: a lane with a topic gets a brief that names none. The steer names the topic, so the sender can fix it.
step_refuse("a brief that names no topic, to a lane with a topic, is refused, and the steer names the topic",
            role_path("step-topic-lane"), "Lane brief: icon-a.", carries=TOPIC_STEER)
# Refused: the match is exact. Topic icons-v2 is not topic icons, though it holds it as a substring.
step_refuse("a brief for topic icons-v2 to a lane on topic icons is refused: a substring is not the topic",
            role_path("step-topic-lane"), "Lane brief: icon-b. Topic: icons-v2.")
# Refused: the marker is the first non-blank line, so leading blank lines do not hide it from the judge.
step_refuse("a brief after two blank lines is judged: the marker is the first non-blank line",
            role_path("step-topic-lane"), "\n\nLane brief: icon-a. Topic: colors.")
# Refused: an older lane with no cs-topic is judged by its cs-step tags, and icon-c is not one of them.
step_refuse("a brief naming a step the older lane does not carry is refused",
            role_path("step-old-lane"), "Lane brief: icon-c. Topic: icons.")
# Refused: a lane that create_session started on topic icons, with its result as JSON, then as plain text. Each
# result shape has its own fixture, so a reader that takes only one shape fails one case.
step_refuse("a brief for topic colors to a lane that create_session started on topic icons (JSON result) is refused",
            role_path("step-create-json"), "Lane brief: icon-b. Topic: colors.", target=ROLE_NEW)
step_refuse("a brief for topic colors to a lane that create_session started on topic icons (plain result) is refused",
            role_path("step-create-text"), "Lane brief: icon-b. Topic: colors.", target=ROLE_NEW)
# Refused: the lane's record comes back wrapped as another session's untrusted text. The topic is still read from it.
step_refuse("a brief for topic colors to a lane on topic icons, its record wrapped, is refused",
            role_path("step-topic-lane-wrapped"), "Lane brief: icon-a. Topic: colors.",
            carries=("names a topic",))
# Refused: a tagged lane record with no start call and no lease. Record tags are not read, so the lane's work is unknown.
step_refuse("a brief to a lane known only by its tagged record, with no start call and no lease, is refused",
            role_path("step-record-only"), "Lane brief: icon-a. Topic: icons.")
# Refused: the start call says colors, and a newer record is tagged icons. The start call decides.
step_refuse("a brief for topic icons to a lane this session started on colors is refused, though a newer record is tagged icons",
            role_path("step-start-colors-record-icons"), "Lane brief: icon-a. Topic: icons.", carries=("names a topic",))
# Refused: no record of the target in the transcript, so the guard cannot tell the lane's topic.
step_refuse("a marker brief to a target with no record in the transcript is refused",
            role_path("no-record"), "Lane brief: icon-b. Topic: icons.")
# Refused, and paired with the cost case below: the transcript cannot be read, so a marker brief is refused.
step_refuse("a marker brief whose transcript cannot be read is refused",
            role_path("unreadable"), "Lane brief: icon-b. Topic: icons.")
# Passes, the cost pair of the refusal above: a message without the marker passes with the same unreadable
# transcript, so it reads none. A guard that read the transcript for every message would refuse it here.
step_allow("a message without the marker passes with an unreadable transcript, so it reads no transcript",
           role_path("unreadable"), "Status: PR #12 merged for icon-a.")
# Passes: a status message about the lane's step, with no marker.
step_allow("a status message about the lane's step, with no marker, is allowed",
           role_path("step-topic-lane"), "Status: PR #12 merged for icon-a.")
# Passes: the marker is not the first line, so the brief is not judged, though its topic differs.
step_allow("a marker on line two is not the first line, so the brief is not judged",
           role_path("step-topic-lane"), "Status: PR #12 merged.\nLane brief: icon-a. Topic: colors.")
# Passes: one lane, one topic, many steps. A new step on the lane's own topic is allowed.
step_allow("a brief for a new step on the lane's own topic is allowed: one lane, one topic",
           role_path("step-topic-lane-listed"), "Lane brief: icon-b. Topic: icons.")
step_allow("a brief for the lane's own step on its own topic is allowed",
           role_path("step-topic-lane"), "Lane brief: icon-a. Topic: icons.")
# Refused: a start names one step, by its brief line. A second cs-step tag of an older start is not read.
step_refuse("a brief naming the step of a second cs-step tag of the start call is refused: the brief line names one step",
            role_path("step-old-lane"), "Lane brief: icon-b. Topic: icons.")
# The start call's brief line names topic colors, and its leftover tags name icon-a on topic icons. The line decides.
step_allow("a brief for topic colors to a lane whose start brief line says colors is allowed, though its leftover tag says icons",
           role_path("step-line-colors-tag-icons"), "Lane brief: colors-a. Topic: colors.", target=ROLE_NEW)
step_refuse("a brief for topic icons to a lane whose start brief line says colors is refused, though its leftover tag says icons",
            role_path("step-line-colors-tag-icons"), "Lane brief: icon-a. Topic: icons.", target=ROLE_NEW,
            carries=("names a topic",))
# Passes: a lane that create_session started on topic icons, with a new step on that topic, in both result shapes.
step_allow("a brief for a new step on topic icons to a lane that create_session started (JSON result) is allowed",
           role_path("step-create-json-listed"), "Lane brief: icon-b. Topic: icons.", target=ROLE_NEW)
step_allow("a brief for a new step on topic icons to a lane that create_session started (plain result) is allowed",
           role_path("step-create-text-listed"), "Lane brief: icon-b. Topic: icons.", target=ROLE_NEW)
# Allowed: a tag change after the record changes nothing, since the start call gives the topic.
step_allow("a brief for topic icons to a lane this session started is allowed after set_session_tags on it",
           role_path("step-topic-lane-retagged"), "Lane brief: icon-b. Topic: icons.")
# A create_session result shaped {"session_id": ...} is a record too: the brief is judged against the lane's topic.
step_allow("a create_session result shaped session_id counts as the record: a brief for its own topic icons passes",
           role_path("step-create-session-id-listed"), "Lane brief: icon-b. Topic: icons.", target=ROLE_NEW)
# The refusal must be the topic's, not the no-record one: a reader that misses the record refuses every brief here.
step_refuse("a create_session result shaped session_id counts as the record: a brief for topic colors is refused",
            role_path("step-create-session-id"), "Lane brief: icon-b. Topic: colors.", target=ROLE_NEW,
            carries=("names a topic",))
# Marker variants: bold, heading and lowercase all open a marker brief. Each names topic icons to a lane on colors.
step_refuse("a bold marker, **Lane brief:** x. Topic: icons., to a lane on topic colors is refused",
            role_path("step-colors-lane"), "**Lane brief:** x. Topic: icons.")
step_refuse("a heading marker, # Lane brief: x. Topic: icons., to a lane on topic colors is refused",
            role_path("step-colors-lane"), "# Lane brief: x. Topic: icons.")
step_refuse("a lowercase marker, lane brief: x. topic: icons., to a lane on topic colors is refused",
            role_path("step-colors-lane"), "lane brief: x. topic: icons.")
# A brief opens with the owner's Grant line, then the marker line. The guard skips the Grant line, so the marker line is
# judged as the marker case above is: topic colors to a lane on topic icons is refused, on the topic's reason.
# The Grant line quotes the owner's words, which the sender's own log holds, so the relay rule passes it, and the marker
# line is judged on its topic alone.
step_refuse("a Grant line, then a brief for topic colors to a lane on topic icons, is refused: the Grant line is skipped",
            role_path("step-topic-lane"),
            'Grant: "%s" (owner, 13:19 CST Nov 10) covers merging PR 12.\nLane brief: icon-a. Topic: colors.' % OWNER_GO,
            carries=("names a topic",), session=RELAY_SENDER, config=RELAY_CFG)
# Passes, the green control beside the refusal above: a Grant line, then plain text with no marker, passes as plain
# text does with no Grant line. The Grant line alone is not a refusal.
step_allow("a Grant line, then plain status text with no marker, is allowed",
           role_path("step-topic-lane"),
           'Grant: "%s" (owner, 13:19 CST Nov 10) covers merging PR 12.\nStatus: PR #12 merged for icon-a.' % OWNER_GO,
           session=RELAY_SENDER, config=RELAY_CFG)
# Refused: a placeholder Grant line is no grant, as on create_session. The brief's topic matches the lane, so only the
# placeholder can refuse it.
step_refuse("a Grant line that holds a placeholder is refused, though the brief's topic matches the lane",
            role_path("step-topic-lane"), "Grant: <owner words>, <time>\nLane brief: icon-a. Topic: icons.")


# The lease arm of a brief (decision lease, slice 3a). When the brief's step lease is live in the sender's checkout and its
# holder's send id is the target, the brief's Topic must equal the lease's topic. The target's record below is an older lane
# with no cs-topic tag, so the record's tags pass the brief and only the lease can refuse it. Holders are digit ids, so their
# send id is read; the desktop holder's send id is its `local:` line, taken under its own host id.
from shared_names import step_lease_name  # noqa: E402  the step lease name's one home (hooks/shared_names.py)

LEASE_BRIEF_LANE = "session_1BRIEFLANE01"    # the target lane, a cloud lane that holds the step lease
LEASE_BRIEF_OTHER = "session_1BRIEFOTHER01"  # another lane, which holds a lease on the step that the target does not
LEASE_BRIEF_DESK_OTHER = "local_6b2f1c20-0000-4000-8000-00000000e602"  # a second desktop lane, which the lease does not name
LEASE_BRIEF_BARE = "0f3c2b1a-0000-4000-8000-00000000b701"  # a bare uuid holder: no send id names it
LEASE_BRIEF_DESK = "local_6b2f1c20-0000-4000-8000-00000000e601"  # a desktop lane: its take runs under this host id
LEASE_BRIEF_STEP = step_lease_name("icon-a")
LEASE_BRIEF_OLD_TAGS = ["cs-build:lane", "cs-step:icon-a", "cs-step:icon-b", "cs-repo:o/r"]  # an older lane, no cs-topic
LEASE_BRIEF_OTHER_REPO_TAGS = ["cs-build:lane", "cs-step:icon-a", "cs-step:icon-b", "cs-repo:other/repo"]
LEASE_BRIEF_UNTAGGED = "session_1BRIEFUNTAG01"  # a lane whose record holds no lane tag: its live step lease is the only mark
# The lease read runs git, so every lease case puts git's folder on the guard's PATH beside the stand-in that holds no open
# pull request (as the create cases in section 42900 do). The default PATH of a case has no git.
LEASE_BRIEF_PATH = fake_gh_path(ARCHCLOSED) + os.pathsep + GIT_PATH
# The gh stand-in alone, so `git remote get-url` cannot start here. The interpreter's folder is left out: on some hosts it holds git.
LEASE_BRIEF_NOGIT_PATH = ARCHCLOSED
LEASE_BRIEF_LINES = {
    "lease-old-lane": role_started_lane("t0", LEASE_BRIEF_OLD_TAGS, target=LEASE_BRIEF_LANE, wrapped=True),
    # A start whose brief line names the step icon-b, for the briefs on that step that no lease judges.
    "lease-old-lane-b": role_create_call("s0", LEASE_BRIEF_OLD_TAGS, session=LEASE_BRIEF_LANE, brief_step="icon-b",
                                         topic="colors"),
    "lease-desk-lane": role_started_lane("t0", LEASE_BRIEF_OLD_TAGS, target=LEASE_BRIEF_DESK, wrapped=True),
    "lease-desk-other-lane": role_started_lane("t0", LEASE_BRIEF_OLD_TAGS, target=LEASE_BRIEF_DESK_OTHER, wrapped=True),
    "lease-other-repo-lane": role_started_lane("t0", LEASE_BRIEF_OTHER_REPO_TAGS, target=LEASE_BRIEF_LANE, wrapped=True),
    # A record with no tags, and no start call: its live step lease is the only source of its work.
    "lease-untagged-lane": role_target_call("t0", None, target=LEASE_BRIEF_UNTAGGED, wrapped=True),
}


def write_lease_brief_transcripts():
    """Write each target's transcript as JSONL under this run's role folder."""
    os.makedirs(ROLE_DIR, exist_ok=True)
    for name, lines in LEASE_BRIEF_LINES.items():
        with open(role_path(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([role_path(name) for name in LEASE_BRIEF_LINES], write_lease_brief_transcripts)
LEASE_BRIEF_HELD = lt_lease_clone("brief-held", holder=LEASE_BRIEF_LANE, lease=LEASE_BRIEF_STEP, topic="icons")
LEASE_BRIEF_OTHER_HELD = lt_lease_clone("brief-other-holder", holder=LEASE_BRIEF_OTHER, lease=LEASE_BRIEF_STEP, topic="icons")
LEASE_BRIEF_BARE_HELD = lt_lease_clone("brief-bare-holder", holder=LEASE_BRIEF_BARE, lease=LEASE_BRIEF_STEP, topic="icons")
LEASE_BRIEF_GIVEN = lt_lease_clone("brief-given", holder=LEASE_BRIEF_LANE, given=True, lease=LEASE_BRIEF_STEP, topic="icons")
LEASE_BRIEF_DESK_HELD = lt_lease_clone("brief-desk", holder=LEASE_BRIEF_DESK[len("local_"):], local=LEASE_BRIEF_DESK,
                                       lease=LEASE_BRIEF_STEP, topic="icons")
LEASE_BRIEF_UNTAGGED_HELD = lt_lease_clone("brief-untagged", holder=LEASE_BRIEF_UNTAGGED, lease=LEASE_BRIEF_STEP, topic="icons")
LEASE_BRIEF_UNREACHABLE = lt_lease_clone("brief-unreachable", holder=LEASE_BRIEF_LANE, missing=True, lease=LEASE_BRIEF_STEP, topic="icons")

# Refused: the target's lease names topic icons, and the brief says colors. The target's record has no cs-topic, so the
# record's tags pass the brief, and the lease alone refuses it.
step_refuse("a brief for topic colors to a lane whose step lease holds topic icons is refused, though its record names no topic",
            role_path("lease-old-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_LANE, cwd=LEASE_BRIEF_HELD,
            lacks=("lease lift", LEASE_BRIEF_LANE), env_path=LEASE_BRIEF_PATH)
# Refused: the desktop lane's lease names its `local:` id, and that id is the send target. The lease topic decides.
step_refuse("a brief for topic colors to a desktop lane whose step lease names its local id on topic icons is refused",
            role_path("lease-desk-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_DESK, cwd=LEASE_BRIEF_DESK_HELD,
            lacks=("lease lift", LEASE_BRIEF_DESK), env_path=LEASE_BRIEF_PATH)
# Passes: the lease's `local:` line is the target, so the target is the holder, though the `holder:` line is a bare uuid.
step_allow("a brief for topic icons to the desktop lane whose local id the step lease names is allowed",
           role_path("lease-desk-lane"), "Lane brief: icon-a. Topic: icons.", target=LEASE_BRIEF_DESK, cwd=LEASE_BRIEF_DESK_HELD,
           env_path=LEASE_BRIEF_PATH)
# Refused, under lane-step-dup: the lease's `local:` line names another desktop session than the target.
add("lane-one-topic: a brief to a desktop lane is refused while the step lease names another local id",
    "deny", rule="lane-step-dup", tool=SEND_MESSAGE, cwd=LEASE_BRIEF_DESK_HELD, transcript=role_path("lease-desk-other-lane"),
    env=ROLE_ENV, session_id=LEASE_BRIEF_DESK_OTHER, message="Lane brief: icon-a. Topic: icons.",
    carries=("lease show " + LEASE_BRIEF_STEP,), lacks=("lease lift",), env_path=LEASE_BRIEF_PATH)
# Passes, the green control beside the refusal: the brief's topic is the lease's topic.
step_allow("a brief for topic icons to a lane whose step lease holds topic icons is allowed",
           role_path("lease-old-lane"), "Lane brief: icon-a. Topic: icons.", target=LEASE_BRIEF_LANE, cwd=LEASE_BRIEF_HELD,
           env_path=LEASE_BRIEF_PATH)
# Passes: a bare uuid holder names no send id. The lease is read, and the send-id compare finds no target in it, so the start call decides.
step_allow("a brief for topic colors to a lane whose step lease a bare uuid holds is allowed: no send id, the record decides",
           role_path("lease-old-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_LANE, cwd=LEASE_BRIEF_BARE_HELD, env_path=LEASE_BRIEF_PATH)
# Refused, under lane-step-dup: the step lease is held by another session, so the step is that session's. The target's record
# carries the step and the brief names the lease's topic, so the tags and the topic pass it and only the holder refuses it.
add("lane-one-topic: a brief to a lane whose step lease another session holds is refused, though the tags pass it",
    "deny", rule="lane-step-dup", tool=SEND_MESSAGE, cwd=LEASE_BRIEF_OTHER_HELD, transcript=role_path("lease-old-lane"),
    env=ROLE_ENV, session_id=LEASE_BRIEF_LANE, message="Lane brief: icon-a. Topic: icons.",
    carries=("lease show " + LEASE_BRIEF_STEP,), lacks=("lease lift",), env_path=LEASE_BRIEF_PATH)
# Passes: a given-back lease holds nothing, so the start call decides.
step_allow("a brief for topic colors to a lane whose step lease was given back is allowed: the record decides",
           role_path("lease-old-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_LANE, cwd=LEASE_BRIEF_GIVEN, env_path=LEASE_BRIEF_PATH)
# Refused: the lease of this checkout's origin names the target, so it judges the topic, whatever repo the start call names.
step_refuse("a brief for topic colors to a lane whose step lease here holds topic icons is refused, though its start call names another repo",
            role_path("lease-other-repo-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_LANE, cwd=LEASE_BRIEF_HELD,
            carries=("names a topic",), env_path=LEASE_BRIEF_PATH)

# Refused: the target's record holds no lane tag, so only its live lease marks it a lane. The lease names topic icons, and the
# brief says colors. The tag read alone would let it through, so the lease refuses it.
step_refuse("a brief for topic colors to a lane with no lane tag, whose live step lease holds topic icons, is refused",
            role_path("lease-untagged-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_UNTAGGED,
            cwd=LEASE_BRIEF_UNTAGGED_HELD, carries=("names a topic",), lacks=("lease lift", LEASE_BRIEF_UNTAGGED),
            env_path=LEASE_BRIEF_PATH)
# Passes, the green control beside the refusal: the brief's topic is the lease's topic.
step_allow("a brief for topic icons to a lane with no lane tag, whose live step lease holds topic icons, is allowed",
           role_path("lease-untagged-lane"), "Lane brief: icon-a. Topic: icons.", target=LEASE_BRIEF_UNTAGGED,
           cwd=LEASE_BRIEF_UNTAGGED_HELD, env_path=LEASE_BRIEF_PATH)
# Refused: the lease read cannot finish, because the checkout's origin path is gone. The guard cannot tell which topic the
# lane holds, so the brief is refused rather than judged by the tags.
step_refuse("a brief for topic colors to a lane whose step lease cannot be read from a missing origin is refused",
            role_path("lease-old-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_LANE, cwd=LEASE_BRIEF_UNREACHABLE,
            carries=("could not be read from this checkout's origin",), lacks=("lease lift",), env_path=LEASE_BRIEF_PATH)
# Refused: git gives no answer about the checkout's origin, so the guard cannot name the repo whose step leases to read. The
# guard never reads that as "no origin": the brief is refused.
step_refuse("a brief for topic colors to a lane, judged from a checkout that git gives no origin for, is refused",
            role_path("lease-old-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_LANE, cwd=LEASE_BRIEF_HELD,
            carries=("could not be read from this checkout's origin",), lacks=("lease lift",), env_path=LEASE_BRIEF_NOGIT_PATH)
# Passes, the green control beside that refusal: a checkout with no origin remote at all is no lease's repo, so the record decides.
step_allow("a brief for topic colors to a lane in a checkout with no origin remote is allowed: the record decides",
           role_path("lease-old-lane"), "Lane brief: icon-a. Topic: colors.", target=LEASE_BRIEF_LANE, cwd=PUSHNOREMOTE,
           env_path=LEASE_BRIEF_PATH)

# The target's leases on other steps (step session-tags-retired-readers-rest). The brief names step icon-b, which has no lease,
# and the target's live lease is on icon-a. Each target record carries step icon-b, so the tags and the lease on the brief's
# step pass the brief, and only the target's own leases can refuse it.
LEASE_OTHER_TOPIC = ("names a topic the lane's step lease does not hold",)  # BRIEF_LEASE_TOPIC_REASON's opening, no other reason's


def lease_other_step(name, topic, cwd, transcript="lease-old-lane", target=LEASE_BRIEF_LANE, refuse=False, carries=(),
                     step="icon-b"):
    """A brief for `step` on `topic`, refused under lane-one-topic when `refuse`, else allowed."""
    message = "Lane brief: %s. Topic: %s." % (step, topic)
    if refuse:
        step_refuse(name, role_path(transcript), message, target=target, cwd=cwd, carries=carries,
                    lacks=("lease lift", target), env_path=LEASE_BRIEF_PATH)
    else:
        step_allow(name, role_path(transcript), message, target=target, cwd=cwd, env_path=LEASE_BRIEF_PATH)


LEASE_BRIEF_TWO = lt_lease_clone("brief-two", holder=LEASE_BRIEF_LANE, lease=LEASE_BRIEF_STEP, topic="icons",
                                 also=((step_lease_name("icon-c"), "colors"),))
LEASE_BRIEF_OWN_STEPS = lt_lease_clone("brief-own-steps", holder=LEASE_BRIEF_LANE, lease=LEASE_BRIEF_STEP, topic="icons",
                                       also=((step_lease_name("icon-b"), "colors"),))
LEASE_BRIEF_NO_TOPIC = lt_lease_clone("brief-no-topic", holder=LEASE_BRIEF_LANE, lease=LEASE_BRIEF_STEP)
LEASE_BRIEF_UNLISTABLE = lt_lease_clone("brief-unlistable", holder=LEASE_BRIEF_LANE, lease=LEASE_BRIEF_STEP, topic="icons",
                                        act_elsewhere=step_lease_name("icon-z"))

lease_other_step("a brief on another step is refused when its topic is not the one the target's step lease holds",
                 "colors", LEASE_BRIEF_HELD, refuse=True, carries=LEASE_OTHER_TOPIC)
lease_other_step("a brief on another step to a lane with no lane tag is refused when its topic is not its step lease's",
                 "colors", LEASE_BRIEF_UNTAGGED_HELD, transcript="lease-untagged-lane", target=LEASE_BRIEF_UNTAGGED, refuse=True,
                 carries=LEASE_OTHER_TOPIC)
lease_other_step("a brief on another step to a desktop lane is refused when its topic is not that of the lease naming its local id",
                 "colors", LEASE_BRIEF_DESK_HELD, transcript="lease-desk-lane", target=LEASE_BRIEF_DESK, refuse=True,
                 carries=LEASE_OTHER_TOPIC)
# The listing of step leases fails, on an act's lease from another host, while the read of the brief's own step succeeds. The
# brief's topic is the target lease's, so only the failed listing can refuse it.
lease_other_step("a brief on another step is refused when the step leases cannot be listed",
                 "icons", LEASE_BRIEF_UNLISTABLE, refuse=True, carries=("could not be read from this checkout's origin",))
lease_other_step("a brief on another step on the topic the target's step lease holds is allowed", "icons", LEASE_BRIEF_HELD)
lease_other_step("a brief on another step is allowed when one of the target's two step leases holds its topic",
                 "colors", LEASE_BRIEF_TWO)
# The target holds a lease on each step, each with its own topic: the lease on the brief's own step judges the brief.
lease_other_step("a brief is refused when its step's lease holds another topic, though the target's lease on another step holds it",
                 "colors", LEASE_BRIEF_OWN_STEPS, step="icon-a", refuse=True, carries=LEASE_OTHER_TOPIC)
lease_other_step("a brief on the topic its own step's lease holds is allowed when the target's other step lease holds another",
                 "colors", LEASE_BRIEF_OWN_STEPS)
lease_other_step("a brief on the lease's own step is allowed when the target's step lease holds no topic", "colors",
                 LEASE_BRIEF_NO_TOPIC, step="icon-a")
lease_other_step("a brief on another step is allowed when the lease on the first step is another session's",
                 "colors", LEASE_BRIEF_OTHER_HELD, transcript="lease-old-lane-b")
lease_other_step("a brief on another step is allowed when the target's lease on the first step was given back",
                 "colors", LEASE_BRIEF_GIVEN, transcript="lease-old-lane-b")

# ---- The desktop app's send (ruling own-translator-every-family). lane-one-topic and lane-step-dup judge a lane brief on it
# too, and refuse only on positive evidence. An unread source passes with one stderr line, where the cloud send refuses.
# A lane that start_session or start_lane started is not learned, so with no lease it is not caught.
DESKTOP_SEND_MESSAGE = "mcp__ccd_session_mgmt__send_message"
DESKTOP_UNREAD_LINE = (("lane-one-topic", "lane-step-dup"),)  # the stderr line names a rule that could not judge
LEASE_BRIEF_FREE = lt_lease_clone("brief-free", lease=LEASE_BRIEF_STEP)


def desktop_brief(name, expected, topic, cwd, target=LEASE_BRIEF_DESK, tool=DESKTOP_SEND_MESSAGE,
                  env_path=LEASE_BRIEF_PATH, stderr_carries=(), carries=(), lacks=(), grant=None, **kw):
    """A brief for icon-a on `topic` from the desktop app, refused under lane-one-topic when `expected` is deny. The
    transcript holds no start call of any target."""
    add("lane-one-topic: " + name, expected, rule=LANE_ONE_TOPIC if expected == "deny" else None, tool=tool, cwd=cwd,
        silent=expected == "allow", transcript=role_path("no-record"), env=ROLE_ENV, env_path=env_path,
        message=("" if grant is None else grant + "\n") + "Lane brief: icon-a. Topic: %s." % topic, carries=carries,
        lacks=lacks, stderr_carries=stderr_carries, **kw, **{"to" if tool == "SendMessage" else "session_id": target})


desktop_brief("a desktop brief for topic colors to a lane whose step lease holds topic icons is refused, and names start_session",
              "deny", "colors", LEASE_BRIEF_DESK_HELD, carries=("start_session",),
              lacks=("lease lift", LEASE_BRIEF_DESK))
desktop_brief("a desktop brief for topic icons to a lane whose step lease holds topic icons is allowed",
              "allow", "icons", LEASE_BRIEF_DESK_HELD)
desktop_brief("a desktop brief to a lane whose step lease holds no topic is allowed: no evidence of another topic",
              "allow", "colors", LEASE_BRIEF_NO_TOPIC, target=LEASE_BRIEF_LANE)
desktop_brief("a desktop brief passes with one stderr line when the step lease cannot be read from a missing origin",
              "allow", "colors", LEASE_BRIEF_UNREACHABLE, target=LEASE_BRIEF_LANE, stderr_carries=DESKTOP_UNREAD_LINE)
desktop_brief("a desktop brief passes with one stderr line when git gives no origin for its checkout",
              "allow", "colors", LEASE_BRIEF_HELD, target=LEASE_BRIEF_LANE, env_path=LEASE_BRIEF_NOGIT_PATH,
              stderr_carries=DESKTOP_UNREAD_LINE)
desktop_brief("a desktop brief to a target with no lease and no start call passes with one stderr line: a start_session or "
              "start_lane lane is not learned, so it is not caught", "allow", "colors", LEASE_BRIEF_FREE,
              stderr_carries=DESKTOP_UNREAD_LINE)
desktop_brief("a SendMessage lane brief on another topic than the lane's lease is allowed: SendMessage is outside this rule",
              "allow", "colors", LEASE_BRIEF_DESK_HELD, tool="SendMessage")
# The Grant line is text, so the desktop send judges it as the cloud send does, whatever the lease read would give. The
# brief's topic is the lease's, or the lease cannot be read, so only the Grant line can refuse.
desktop_brief("a desktop brief under a placeholder Grant line is refused, though its topic is the lease's",
              "deny", "icons", LEASE_BRIEF_DESK_HELD, grant="Grant: <owner words>, <time>",
              carries=("empty or a placeholder",))
desktop_brief("a desktop brief under an empty Grant line is refused before the lease read, which cannot finish here",
              "deny", "icons", LEASE_BRIEF_UNREACHABLE, target=LEASE_BRIEF_LANE, grant="Grant:",
              carries=("empty or a placeholder",))
desktop_brief("a desktop brief under a Grant line that holds the owner's words is allowed", "allow", "icons",
              LEASE_BRIEF_DESK_HELD, grant='Grant: "%s" (owner, 13:19 CST Nov 10) covers merging PR 12.' % OWNER_GO,
              session=RELAY_SENDER, config=RELAY_CFG)


# The start arm. A start's Topic is one slug, ended by `.` or the line's end: a longer Topic is never read as its first
# piece. Each start passes every other lane rule, so only the Topic's end can refuse it.
def lane_start_topic(name, brief_line, refuse=False):
    """A lane start with `brief_line` under its Grant line: refused under lane-one-topic when `refuse`, else allowed."""
    add("lane-one-topic: " + name, "deny" if refuse else "allow", LANE_ONE_TOPIC if refuse else None,
        tool=CREATE_SESSION, title="do the task", cwd=PUSHNOREMOTE, model="sonnet", effort="medium",
        source_url="https://github.com/o/r", transcript=role_path("lane-start-listed"), env_path=LEASE_BRIEF_PATH,
        prompt="Grant: B is good, 13:19 CST Nov 10\n" + brief_line + "\nDo the task in the brief file.",
        **({"carries": ("The Topic is one slug",)} if refuse else {}))


for label, topic in (("two words", "guard tags"), ("a dotted version", "v1.2"), ("a slashed path", "guard/tags")):
    lane_start_topic("a start whose Topic is %s is refused, never read as its first piece" % label,
                     "Lane brief: icon-a. Topic: %s." % topic, refuse=True)
lane_start_topic("a start whose bold brief line closes right after the Topic, with no period inside it, is allowed",
                 "**Lane brief: icon-a. Topic: colors**")
lane_start_topic("a start whose brief line ends at the Topic, with no period, is allowed",
                 "Lane brief: icon-a. Topic: colors")
lane_start_topic("a start whose brief line has text after the Topic's period is allowed",
                 "Lane brief: icon-a. Topic: guard-tags. Then fix the fan.")


# =========================================================================== a header stamp matches the clock
