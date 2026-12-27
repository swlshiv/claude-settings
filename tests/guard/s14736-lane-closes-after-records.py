# section 14736
FAMILY = "lane-closes-after-records"
#
# Rule lane-closes-after-records. The cases pin when archive_session of a lane is refused and when it is allowed,
# on the remote archive tool and on the desktop app's archive tool, which takes the same session id and the same checks.
# A lane must not close while its records pull request is open, or those records are lost. The guard reads
# the target's newest get_session record in this session's own transcript, as merge-role-proof
# reads its own. A cloud record is judged by its work, and its `tags` list, when it has one, is ignored:
#   - no record of the target in the transcript: refuse, and the remedy steers to get_session;
#   - the step and the repo come from the live step lease, else this session's start call of the target, plus the repos
#     the record names. Any open pull request whose head names the step slug refuses. A read that cannot run refuses:
#     guards fail closed;
#   - each branch the record names (external_metadata.current_branches): each branch ahead of its repo's
#     default branch, on no pull request in any state, refuses. A 404 on the branch's compare means the branch is not
#     in that repo. Any other failed read refuses. A branch equal to the default, or behind it, or archive/..., is skipped.
#     A branch whose archive copy holds its tip is covered. The copies are listed under archive/<branch>, and only the
#     exact name and `<branch>-<digits>` count; a listed copy under any other name is never compared.
# The allows are as load-bearing as the refusals: a false alarm on a finished lane blocks the batch runner.
ARCHIVE_TOOL = "mcp__claude-code-remote__archive_session"
DESKTOP_ARCHIVE_TOOL = "mcp__ccd_session_mgmt__archive_session"  # the desktop app's archive tool, the same act
ARCHIVE_TOOLS = (ARCHIVE_TOOL, DESKTOP_ARCHIVE_TOOL)  # every case of the archive helpers runs once on each
ARCHIVE_RULE = "lane-closes-after-records"
ARCHIVE_NAMED = ("archive_session",)  # the refusal never names the tool, so it never invites the same act
ARCHIVE_STEER = ("get_session on each target in one message", "archive them in the next message")  # the remedy: a batch
ARCHIVE_OLD_STEER = ("alone", "in its own turn")  # the one-target-at-a-time remedy the steer no longer names
# The refusal reasons, each told apart by a fragment: the open-pull-request reason, the read-failure reason, and the
# no-record reason. A case pins its own reason and not the other's.
ARCHIVE_OPEN_PIN = ("still open",)
ARCHIVE_READ_PIN = ("could not be read",)  # the reason of every unreadable read
ARCHIVE_NO_RECORD_PIN = ("holds no get_session record of the target",)
ARCHIVE_RETRY_PIN = ("Retry once gh answers",)  # the remedy of an unreadable read that is no 403 or 404: retry, and name no act
ARCHIVE_NO_ACT = ("add_repo",)  # a refusal that names no act to add a repo
ARCHIVE_OWNER = "5c2e7d1a-0000-4000-8000-00000000a7c1"  # the calling session's payload id, which an override names
AGENT_NO_REMOTE = "agent-no-remote-tools"  # the rule id the refusal names; the agent-remote-tools section reads it too


def fake_gh_path(folder):
    """The PATH a guard run gets to find the fake gh in `folder`, as the merge cases give it."""
    return folder + os.pathsep + PY_PATH


def archive_case_name(name, tool):
    """The case name of `name` on one archive tool. The remote tool keeps the bare name; the desktop tool's case says so."""
    return name if tool == ARCHIVE_TOOL else name + " (desktop archive tool)"


def archive_refuse(name, transcript, env_path, carries=(), lacks=(), agent_id=None, target=ROLE_OTHER, tools=ARCHIVE_TOOLS,
                   cwd=NOGIT):
    """An archive of the target the guard refuses, on each of `tools` (ARCHIVE_TOOLS by default): the same reason on both. The
    reason names its rule, never the tool. `lacks` adds fragments the reason must not hold, so a case can tell one refusal
    reason from another. `agent_id`, when given, makes the call an agent's, as the harness sends it. `target` is the
    session the archive names. `tools` narrows the case to one tool, for a record only that tool's shape reads. `cwd` is
    the folder the guard runs in (NOGIT: no git tree)."""
    more = (lacks,) if isinstance(lacks, str) else tuple(lacks)
    for tool in tools:
        add("lane-closes-after-records: " + archive_case_name(name, tool), "deny", rule=ARCHIVE_RULE, tool=tool, cwd=cwd,
            lacks=ARCHIVE_NAMED + more, carries=carries, transcript=transcript, env=ROLE_ENV, env_path=env_path,
            session_id=target, agent_id=agent_id)


def archive_allow(name, transcript, env_path, agent_id=None, target=ROLE_OTHER, tools=ARCHIVE_TOOLS, cwd=NOGIT):
    """An archive of the target the guard lets through silently, on each of `tools`. `agent_id`, `target`, `tools` and `cwd`
    as in archive_refuse."""
    for tool in tools:
        add("lane-closes-after-records: " + archive_case_name(name, tool), "allow", tool=tool, cwd=cwd, silent=True,
            transcript=transcript, env=ROLE_ENV, env_path=env_path, session_id=target, agent_id=agent_id)


def agent_archive_refuse(name, transcript, env_path, agent_id):
    """An agent's archive_session of a target lane-closes allows, refused by agent-no-remote-tools after it. The reason
    names that rule and none of the lane's reasons, so a refusal that came from the lane logic does not pass."""
    add("lane-closes-after-records: " + name, "deny", rule=AGENT_NO_REMOTE, tool=ARCHIVE_TOOL, cwd=NOGIT,
        lacks=ARCHIVE_NAMED + ARCHIVE_OPEN_PIN + ARCHIVE_NO_RECORD_PIN + ARCHIVE_READ_PIN, transcript=transcript,
        env=ROLE_ENV, env_path=env_path, session_id=ROLE_OTHER, agent_id=agent_id)


# A lane whose open pull request has a head exactly equal to its step slug is its own pull request: refused.
archive_refuse("a lane whose open head is exactly its slug is refused", role_path("arch-lane"),
               fake_gh_path(ARCHOPEN))
# A lane whose slug pull request was closed as replaced, or merged, has no open one: the archive is allowed.
archive_allow("a lane whose slug pull request was closed as replaced is allowed", role_path("arch-lane"),
              fake_gh_path(ARCHCLOSED))
archive_allow("a lane whose slug pull request was merged is allowed", role_path("arch-lane"),
              fake_gh_path(ARCHMERGED))
# A record whose `tags` is no list is still the target's record, judged by its work: the branch it names is on a merged
# pull request. With that pull request open, the reason is the open one, not a missing record.
archive_allow("a record with null tags whose branch is on a merged pull request is allowed",
              role_path("arch-lane-null-tags"), fake_gh_path(ARCHMERGED))
archive_refuse("a record with null tags whose branch is on an open pull request is refused for that pull request",
               role_path("arch-lane-null-tags"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN + ARCHIVE_READ_PIN)
# The match is exact: an open head that only contains the lane's step id is another pull request, not the lane's.
archive_allow("a lane c1 with an open head c10 is allowed: c10 is not c1", role_path("arch-lane-c1"),
              fake_gh_path(ARCHNEAR_C10))
archive_allow("a lane c1 with an open head claude/c10-x1 is allowed: that head is not c1", role_path("arch-lane-c1"),
              fake_gh_path(ARCHNEAR_C10X))
archive_allow("a lane ci with an open head claude/fix-ci-retry-x1 is allowed: that head is not ci",
              role_path("arch-lane-ci"), fake_gh_path(ARCHNEAR_CI))
# A wrapped record of a target whose work is covered, as another session's untrusted text. A reader that json-parses the
# whole body finds no record, and refuses.
archive_allow("a wrapped record of a target with covered work is allowed: the record is read inside its wrapper",
              role_path("arch-wrapped-done"), fake_gh_path(ARCHOPEN))
# No record of the target: the guard cannot tell it is no lane, so it refuses and steers to get_session. The
# gh here has no open slug pull request, so a guard that skips the record and reads gh alone would allow.
archive_refuse("no record of the target in the transcript is refused, and the remedy steers to get_session",
               role_path("archive-no-target"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_STEER, lacks=ARCHIVE_OLD_STEER)
# The calling session's own lane record is not the target's: a lane-tagged own record does not stand for it.
archive_refuse("an own lane record with no record of the target is refused, and the remedy steers to get_session",
               role_path("archive-own-lane"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_STEER, lacks=ARCHIVE_OLD_STEER)

# The desktop archive tool takes "self": the calling session. The guard resolves it to the calling session's own id, the
# one CLAUDE_CODE_REMOTE_SESSION_ID names (override.remote_session_id), and judges that session's own record with the same
# checks as any target. A session that archives itself with no get_session record of its own is refused, never passed: the
# probe lane that sent a message and then archived "self" in one turn had no such record.
ARCH_SELF_DIR = os.path.join(ROOT, "archself")  # the self transcripts, one folder of their own
ARCH_SELF_FIXTURES = {
    # The own record is a lane on the slug: the lane archives itself, so its own open pull request decides.
    "archive-self-lane": arch_work_lines(session=ROLE_OWN),
    "archive-self-done": arch_work_lines(session=ROLE_OWN, step=ARCH_DONE_STEP),
    # The session sent a message and never read its own record: the probe's shape.
    "archive-self-no-record": [role_use("m0", "Bash"), role_result("m0", "ok")],
}


def self_archive_path(name):
    """The transcript fixture for one self case."""
    return os.path.join(ARCH_SELF_DIR, name + ".jsonl")


def write_self_archive_transcripts():
    """Write each self transcript as JSONL, one line per entry."""
    os.makedirs(ARCH_SELF_DIR, exist_ok=True)
    for name, lines in ARCH_SELF_FIXTURES.items():
        with open(self_archive_path(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([self_archive_path(name) for name in ARCH_SELF_FIXTURES], write_self_archive_transcripts)


def self_archive(name, expected, transcript, env_path, carries=(), lacks=(), env=ROLE_ENV):
    """An archive of `self` on the desktop archive tool. A refusal is the lane rule's, and carries and lacks read its reason;
    an allow prints nothing. `env` as in add: None unsets the calling session's id, so `self` cannot be resolved."""
    if expected == "allow":
        add("lane-closes-after-records: " + name, "allow", tool=DESKTOP_ARCHIVE_TOOL, cwd=NOGIT, silent=True,
            transcript=transcript, env=env, env_path=env_path, session_id="self")
        return
    more = (lacks,) if isinstance(lacks, str) else tuple(lacks)
    add("lane-closes-after-records: " + name, "deny", rule=ARCHIVE_RULE, tool=DESKTOP_ARCHIVE_TOOL, cwd=NOGIT,
        lacks=ARCHIVE_NAMED + more, carries=carries, transcript=transcript, env=env, env_path=env_path, session_id="self")


self_archive("a self archive on the desktop tool, by a session with no get_session record of itself, is refused",
             "deny", self_archive_path("archive-self-no-record"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_NO_RECORD_PIN)
# The own record is a lane whose records pull request is open. The reason is the open pull request's only when self is
# resolved to the own session: an unresolved target finds no record and says so.
self_archive("a self archive on the desktop tool, by a lane whose records pull request is open, is refused for that pull request",
             "deny", self_archive_path("archive-self-lane"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN,
             lacks=ARCHIVE_NO_RECORD_PIN)
# The own work is covered: the self archive is allowed.
self_archive("a self archive on the desktop tool, by a session whose own work is covered, is allowed",
             "allow", self_archive_path("archive-self-done"), fake_gh_path(ARCHCLOSED))
# No calling-session id in the env: self cannot be resolved. The refusal names why, and is never a pass. The reason must
# name the self id, not the target's missing record. (The harness judges deny only; an ask is the other allowed shape.)
self_archive("a self archive on the desktop tool, whose calling session id cannot be resolved, is refused and names why",
             "deny", self_archive_path("archive-self-no-record"), fake_gh_path(ARCHCLOSED),
             carries=(("self", "resolve", "own session"),), env=None)

# The steer names a batch: get_session on each target in one message, then archive them in the next message. The
# guard pairs each result to its call by tool_use_id and reads each target's newest record, so a batch's targets are
# judged on their own records. Both transcript shapes are pinned: one line per block, as the harness writes a message,
# and one line holding a whole message. Each builder keeps the own record and the three messages in that order.
ARCH_BATCH_TARGETS = (ROLE_OTHER, "session_ARCHBATCH2", "session_ARCHBATCH3")  # three lane sessions closed together
ARCH_STEER_DIR = os.path.join(ROOT, "archsteer")  # the batch and steer transcripts, one folder of their own


def one_message(lines):
    """One JSONL line that holds the content blocks of every line in `lines`: a message whose several calls share a line."""
    first = json.loads(lines[0])
    content = [block for line in lines for block in json.loads(line)["message"]["content"]]
    return json.dumps({"type": first["type"], "message": {"role": first["message"]["role"], "content": content}})


def arch_result_text(target, wrapped):
    """The record of `target` as its get_session result holds it: bare, or inside the nonce wrapper that a read of
    another session's text comes back in."""
    body = arch_record(None, ARCH_MAIN, session=target)
    return role_wrapped(body) if wrapped else body


def arch_batch_head():
    """The batch runner's own record, then its start call of each of the three targets for the step ARCHIVE_SLUG."""
    lines = role_call("r0", RUNNER_TAGS)
    for i, target in enumerate(ARCH_BATCH_TARGETS, 1):
        lines += role_create_call("c%d" % i, None, session=target, brief_step=ARCHIVE_SLUG, repo="o/r")
    return lines


def arch_batch_transcript(count, one_line, wrapped=False):
    """The own record, then `count` get_session calls for the first targets in one message, their results in the next,
    and the archive call of every target in the one after. `one_line` writes each message as one line. `wrapped` puts
    each result inside its nonce wrapper."""
    gets = [role_use("b%d" % i, GET_SESSION, {"session_id": t}) for i, t in enumerate(ARCH_BATCH_TARGETS[:count], 1)]
    results = [role_result("b%d" % i, arch_result_text(t, wrapped)) for i, t in enumerate(ARCH_BATCH_TARGETS[:count], 1)]
    archives = [role_use("a%d" % i, ARCHIVE_TOOL, {"session_id": t}) for i, t in enumerate(ARCH_BATCH_TARGETS, 1)]
    lines = arch_batch_head()
    for message in (gets, results, archives):
        lines += [one_message(message)] if one_line else message
    return lines


def arch_same_message_transcript(one_line):
    """The own record, the get_session calls of the first two targets in one message, their wrapped results in the next,
    then the third target's get_session and its archive in one message. The transcript ends there: a result comes after
    the call that asked for it, so when the archive is checked the transcript holds no record of the third target yet."""
    gets = [role_use("b%d" % i, GET_SESSION, {"session_id": t}) for i, t in enumerate(ARCH_BATCH_TARGETS[:2], 1)]
    results = [role_result("b%d" % i, arch_result_text(t, True)) for i, t in enumerate(ARCH_BATCH_TARGETS[:2], 1)]
    last = [role_use("b3", GET_SESSION, {"session_id": ARCH_BATCH_TARGETS[2]}),
            role_use("a3", ARCHIVE_TOOL, {"session_id": ARCH_BATCH_TARGETS[2]})]
    lines = arch_batch_head()
    for message in (gets, results, last):
        lines += [one_message(message)] if one_line else message
    return lines


# A desktop-shaped record: the desktop app's get_session result, as bare JSON with no ccr block and no tags. A lane is a
# session with a parentSessionId, and its pull request is read from prState and prNumber. The ids have the desktop's
# local_<uuid> form (own_session._LOCAL_ID).
DESK_GET_SESSION = "mcp__ccd_session_mgmt__get_session"
DESK_TOOLS = (DESKTOP_ARCHIVE_TOOL,)  # a desktop-shaped record is read on the desktop archive tool only
DESK_LANE = "local_5a1e0d10-0000-4000-8000-00000000d501"  # the lane the archive names
DESK_OTHER = "local_5a1e0d10-0000-4000-8000-00000000d502"  # another desktop session
DESK_PARENT = "local_5a1e0d10-0000-4000-8000-00000000d503"  # the lane's parent session
DESK_SELF = "local_5a1e0d10-0000-4000-8000-00000000d504"  # the calling desktop session, named by the host's local id
DESK_REPO = os.path.join(ROOT, "desk-repo")  # the git tree a desktop record names as its worktree, built by build_desk_repo
DESK_BRANCH_BEHIND = "claude/desk-behind-x1"  # a branch at main's first commit: origin/main is ahead of it, on no pull request
DESK_BRANCH_AHEAD = "claude/desk-ahead-x1"    # a branch with one commit on top of origin/main, on no pull request


# The desktop lanes that have their own checkouts, built by build_desk_lanes. DESK_MAIN and DESK_ELSEWHERE each have a
# local bare origin; DESK_DEAD names an origin that does not exist. A lane's folder is .claude/worktrees/<name>.
DESK_MAIN = os.path.join(ROOT, "desk-main")
DESK_ELSEWHERE = os.path.join(ROOT, "desk-elsewhere")
DESK_DEAD = os.path.join(ROOT, "desk-dead")


def desk_tree(name, main=DESK_MAIN):
    """The folder of the lane `name` in the checkout `main`, as the app and the WorktreeCreate hooks place it."""
    return os.path.join(main, ".claude", "worktrees", name)


def desk_record(session, parent=None, branch=None, pr_number=None, pr_state=None, worktree="/work/desktop-lane",
                cwd=None, origin_cwd=None):
    """The get_session result of a desktop session: the keys the desktop tool returns, as bare JSON. `worktree` is its
    worktreePath, the folder the branch is read in when a case names a git tree there. `cwd` and `origin_cwd` are the
    record's cwd and originCwd, left out when None."""
    record = {"sessionId": session, "title": "a desktop lane session", "branch": branch, "prNumber": pr_number,
              "prState": pr_state, "parentSessionId": parent, "isArchived": False, "isRunning": False,
              "worktreePath": worktree, "isRemote": False, "state": "idle", "group": None}
    record.update({key: value for key, value in (("cwd", cwd), ("originCwd", origin_cwd)) if value})
    return json.dumps(record)


def desk_call(tool_id, body, target=DESK_LANE):
    """One paired desktop get_session call for `target`, whose result text is `body` as it stands."""
    return [role_use(tool_id, DESK_GET_SESSION, {"session_id": target}), role_result(tool_id, body)]


def desk_lane(label, folder=None, main=DESK_MAIN, **fields):
    """The transcript of one lane on no pull request: its record's branch label is `label`, and its worktreePath is the
    folder `folder` (the label when not given) of `main`, unless `fields` names a worktree."""
    fields.setdefault("worktree", desk_tree(folder or label, main))
    return desk_call("d1", desk_record(DESK_LANE, parent=DESK_PARENT, branch=label, **fields))


ARCH_STEER_FIXTURES = {
    # One lane of build_desk_lanes per entry, named by its label; build_desk_lanes says what each one holds.
    "desk-own-prefixed": desk_lane("r1-label"),
    "desk-own-gone": desk_lane("r2-label"),
    "desk-prefix-pruned": desk_lane("r3-label"),
    "desk-own-copied": desk_lane("r4-label"),
    "desk-nowhere-copied": desk_lane("r5-label"),
    "desk-own-other": desk_lane("r6-label"),
    "desk-label-landed-own-ahead": desk_lane("r7-label"),
    "desk-label-landed-path-ahead": desk_lane("r8-label", "r8-dir", cwd=DESK_MAIN),
    "desk-own-copy-past-tip": desk_lane("r9-label"),
    "desk-remote-only": desk_lane("r10-label"),
    "desk-detached-gone": desk_lane("r11-label"),
    "desk-detached-gone-ahead": desk_lane("r12-label"),
    "desk-origin-cwd": desk_lane("o1-label", worktree="/work/desktop-lane", origin_cwd=DESK_MAIN),
    "desk-other-clone": desk_lane("o2-label", cwd=DESK_ELSEWHERE),
    "desk-own-ahead": desk_lane("c2-label"),
    "desk-open-landed": desk_lane("c3-label", pr_number=4681, pr_state="OPEN"),
    "desk-gone-ahead": desk_lane("c4-label"),
    "desk-pruned-ahead": desk_lane("c4p-label"),
    "desk-nowhere": desk_lane("c6-label"),
    "desk-copy-old": desk_lane("c7-label"),
    "desk-copy-misnamed": desk_lane("c8-label"),
    "desk-leftover-folder": desk_lane("c9-label"),
    "desk-primary-folder": desk_lane("c10-label", worktree=DESK_MAIN),
    "desk-dead-nowhere": desk_lane("c11-label", main=DESK_DEAD),
    "desk-claude-ahead": desk_lane("c12-label"),
    "desk-claude-landed": desk_lane("c12t-label", "c12t-dir"),
    "desk-dead-ahead": desk_lane("c13-label", main=DESK_DEAD),
    "archive-batch-lines": arch_batch_transcript(3, False),
    "archive-batch-one-line": arch_batch_transcript(3, True),
    "archive-batch-absent-lines": arch_batch_transcript(2, False),
    "archive-batch-absent-one-line": arch_batch_transcript(2, True),
    "archive-batch-wrapped-lines": arch_batch_transcript(3, False, wrapped=True),
    "archive-batch-wrapped-one-line": arch_batch_transcript(3, True, wrapped=True),
    "archive-batch-wrapped-absent-lines": arch_batch_transcript(2, False, wrapped=True),
    "archive-batch-wrapped-absent-one-line": arch_batch_transcript(2, True, wrapped=True),
    "archive-batch-wrapped-same-message-lines": arch_same_message_transcript(False),
    "archive-batch-wrapped-same-message-one-line": arch_same_message_transcript(True),
    # A tagged record that names a step tag and no branch: the no-branch reason, and the steer it carries.
    "archive-tags-no-branch": role_call("r0", RUNNER_TAGS) + role_target_call("t1", ["cs-build:lane", "cs-step:" + ARCHIVE_SLUG]),
    # Desktop-shaped records: a lane with its pull request OPEN, with a branch and no pull request, and MERGED and CLOSED;
    # and a session with no parentSessionId, which is not a lane.
    "desk-lane-open": desk_call("d1", desk_record(DESK_LANE, parent=DESK_PARENT, branch=ARCH_BRANCH, pr_number=4681, pr_state="OPEN")),
    # A lane on no pull request, its branch read in DESK_REPO: behind origin/main, or ahead of it. And the same behind lane
    # in a folder that is no git tree, where the compare cannot run.
    "desk-lane-no-pr-behind": desk_call("d1", desk_record(DESK_LANE, parent=DESK_PARENT, branch=DESK_BRANCH_BEHIND,
                                                          worktree=DESK_REPO)),
    "desk-lane-no-pr-ahead": desk_call("d1", desk_record(DESK_LANE, parent=DESK_PARENT, branch=DESK_BRANCH_AHEAD,
                                                         worktree=DESK_REPO)),
    "desk-lane-no-pr-no-tree": desk_call("d1", desk_record(DESK_LANE, parent=DESK_PARENT, branch=DESK_BRANCH_BEHIND,
                                                           worktree=NOGIT)),
    "desk-lane-merged": desk_call("d1", desk_record(DESK_LANE, parent=DESK_PARENT, branch=ARCH_BRANCH, pr_number=4681, pr_state="MERGED")),
    "desk-lane-closed": desk_call("d1", desk_record(DESK_LANE, parent=DESK_PARENT, branch=ARCH_BRANCH, pr_number=4681, pr_state="CLOSED")),
    "desk-not-lane": desk_call("d1", desk_record(DESK_LANE, branch=ARCH_BRANCH, pr_number=4681, pr_state="OPEN")),
    # The calling desktop session's own record: a lane whose pull request was MERGED. It is archived as self.
    "desk-self-merged": desk_call("d1", desk_record(DESK_SELF, parent=DESK_PARENT, branch=ARCH_BRANCH, pr_number=4681,
                                                    pr_state="MERGED"), target=DESK_SELF),
}


def archive_steer_path(name):
    """The transcript fixture for one batch or steer case."""
    return os.path.join(ARCH_STEER_DIR, name + ".jsonl")


def write_archive_steer_transcripts():
    """Write each batch or steer transcript as JSONL, one line per entry."""
    os.makedirs(ARCH_STEER_DIR, exist_ok=True)
    for name, lines in ARCH_STEER_FIXTURES.items():
        with open(archive_steer_path(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([archive_steer_path(name) for name in ARCH_STEER_FIXTURES], write_archive_steer_transcripts)

# The premise: a batch of get_session calls in one message, their results in the next, and the archives in the one
# after. Each target's archive is allowed, its lane record having been read. Green on the old code: these pin the
# behaviour the steer will name, so a batch is safe to tell a session to run.
for shape, fixture in (("one line per block", "archive-batch-lines"), ("one line per message", "archive-batch-one-line")):
    for index, target in enumerate(ARCH_BATCH_TARGETS, 1):
        archive_allow("a batch of three get_session calls in one message, archived in the next (%s): target %d of 3 is allowed"
                      % (shape, index), archive_steer_path(fixture), fake_gh_path(ARCHCLOSED), target=target)
# The scope of the same batch: each target's open pull request refuses its archive, which only holds when each target's
# lane record was read from the batch. A reader that found no record would refuse with the no-record reason instead.
for index, target in enumerate(ARCH_BATCH_TARGETS, 1):
    archive_refuse("a batch of three get_session calls in one message, archived in the next: target %d of 3 is refused for its open pull request"
                   % index, archive_steer_path("archive-batch-lines"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN,
                   lacks=ARCHIVE_NO_RECORD_PIN + ARCHIVE_READ_PIN, target=target)
# A target whose get_session is absent from the batch still denies: the third target of two get_session calls has no record.
archive_refuse("a batch of two get_session calls in one message, then the archive of a third target with none, is refused (one line per block)",
               archive_steer_path("archive-batch-absent-lines"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN, target=ARCH_BATCH_TARGETS[2])
archive_refuse("a batch of two get_session calls in one message, then the archive of a third target with none, is refused (one line per message)",
               archive_steer_path("archive-batch-absent-one-line"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN, target=ARCH_BATCH_TARGETS[2])
# The same batch with each result inside its nonce wrapper, as a read of another session's text comes back. The reader
# takes the wrapper block by block, so each target's record is read from its own result in both transcript shapes.
# Green on arrival: the current reader already takes the wrapper, so these pin the steer's batch for the real shape.
for shape, fixture in (("one line per block", "archive-batch-wrapped-lines"), ("one line per message", "archive-batch-wrapped-one-line")):
    for index, target in enumerate(ARCH_BATCH_TARGETS, 1):
        archive_allow("a batch of three wrapped get_session calls in one message, archived in the next (%s): target %d of 3 is allowed"
                      % (shape, index), archive_steer_path(fixture), fake_gh_path(ARCHCLOSED), target=target)
# The scope of the wrapped batch: each target's open pull request refuses its archive, which holds only when each wrapped
# record was read for its own target.
for index, target in enumerate(ARCH_BATCH_TARGETS, 1):
    archive_refuse("a batch of three wrapped get_session calls in one message, archived in the next: target %d of 3 is refused for its open pull request"
                   % index, archive_steer_path("archive-batch-wrapped-lines"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN,
                   lacks=ARCHIVE_NO_RECORD_PIN + ARCHIVE_READ_PIN, target=target)
# A wrapped target whose get_session is absent from the batch still denies, in both transcript shapes.
archive_refuse("a batch of two wrapped get_session calls in one message, then the archive of a third target with none, is refused (one line per block)",
               archive_steer_path("archive-batch-wrapped-absent-lines"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN, target=ARCH_BATCH_TARGETS[2])
archive_refuse("a batch of two wrapped get_session calls in one message, then the archive of a third target with none, is refused (one line per message)",
               archive_steer_path("archive-batch-wrapped-absent-one-line"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN, target=ARCH_BATCH_TARGETS[2])
# A target's get_session in the same message as its archive: the result comes after the archive, so no record of the target
# is read when the archive is checked. The two earlier targets' wrapped reads are in the transcript, and the refusal is for the third.
archive_refuse("a wrapped get_session of a target in the same message as its archive, with no result yet, is refused (one line per block)",
               archive_steer_path("archive-batch-wrapped-same-message-lines"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN, target=ARCH_BATCH_TARGETS[2])
archive_refuse("a wrapped get_session of a target in the same message as its archive, with no result yet, is refused (one line per message)",
               archive_steer_path("archive-batch-wrapped-same-message-one-line"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN, target=ARCH_BATCH_TARGETS[2])
# The no-branch reason names the same batch steer: get_session on each target in one message, then archive. A step tag on
# the record names no work.
archive_refuse("a tagged record that names no branch is refused as naming none, and the remedy names one message, then the next",
               archive_steer_path("archive-tags-no-branch"), fake_gh_path(ARCHCLOSED),
               carries=ARCHIVE_STEER + ("names no branch",), lacks=ARCHIVE_OLD_STEER)
# A read that cannot run refuses: a broken gh, and a missing gh.
archive_refuse("a lane whose open pull requests cannot be read is refused", role_path("arch-lane"),
               fake_gh_path(GHBROKEN))
archive_refuse("a lane with no gh on the path is refused, and says retry: no act to add a repo",
               role_path("arch-lane"), GHNONE_PATH, carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN, lacks=ARCHIVE_NO_ACT)
# Every page of the open list is read: the slug's pull request sits on page two.
archive_refuse("a lane whose slug pull request is on page two of the open list is refused",
               role_path("arch-lane"), fake_gh_path(ARCHPAGE))
# The newest record of the target counts.
archive_refuse("a target read with a covered branch, then with a branch on an open pull request, is refused: the newest record counts",
               role_path("arch-stale-then-lane"), fake_gh_path(ARCHOPEN))
# No transcript at all: no record can be read, so the target's tags are unknown, and the call is refused.
archive_refuse("a payload with no transcript_path is refused", None, fake_gh_path(ARCHOPEN))
# The containment read. An open draft lane pull request whose head is already in main has landed through the integration
# pull request, so it no longer blocks the archive. Only a draft is released; a read that fails refuses, and says so.
# A 403 or 404 on a repo's read names add_repo access push, then retry. OLD_READ_PIN is the "(read)" scope, which that
# fix does not name, so the pins lack it.
OLD_READ_PIN = ("(read)",)


def add_repo_pin(repo):
    """The fragment a 403 or 404 on the read of `repo` names: the act, then the retry. The reason keeps ARCHIVE_READ_PIN too."""
    return "add_repo " + repo + " access push, then retry"


# Only a 403 or 404 on a repo's read names add_repo for that repo. Every other failure (a 500, a timeout, a refused
# connection, no gh, text that is not JSON, a shape the read does not know) says to retry, and names no act.
archive_refuse("a lane whose open pull requests answer non-JSON names no add_repo, and says retry",
               role_path("arch-lane"), fake_gh_path(GHBROKEN), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_NO_ACT)
# The branch arm: q_max's pull request list for the branch is a server error, and the refusal names no act.
archive_refuse("a lane whose branch pull request list in q_max is a server error names no add_repo, and says retry",
               role_path("archive-inc"), fake_gh_path(ARCHINC_PULLS500),
               carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN, lacks=ARCHIVE_NO_ACT)
archive_refuse("a lane whose q_max default-branch read is a server error names no add_repo, and says retry",
               role_path("archive-inc"), fake_gh_path(ARCHINC_REPO500),
               carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN, lacks=ARCHIVE_NO_ACT)
# Two cs-repo tags, claude-settings first and q_max second. Each case fails one repo's open-list read with a 500.
archive_refuse("a lane whose second cs-repo open pull request list is a server error names no add_repo, and says retry",
               role_path("archive-inc"), fake_gh_path(ARCHINC_OPENLIST_QMAX),
               carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN, lacks=ARCHIVE_NO_ACT)
archive_refuse("a lane whose first cs-repo open pull request list is a server error names no add_repo, and says retry",
               role_path("archive-inc"), fake_gh_path(ARCHINC_OPENLIST_SETTINGS),
               carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN, lacks=ARCHIVE_NO_ACT)
# A 403 or 404 on a repo's read names add_repo for that repo, and for that repo only. An unattached repo answers 403.
archive_refuse("a lane whose second cs-repo open pull request list answers 403 names add_repo for q_max, not claude-settings",
               role_path("archive-inc"), fake_gh_path(ARCHINC_OPENLIST403_QMAX),
               carries=(add_repo_pin(ARCH_REPO_QMAX),) + ARCHIVE_READ_PIN, lacks=("add_repo " + ARCH_REPO_SETTINGS,) + OLD_READ_PIN)
# A rate limit answers 403 too, with gh's rate-limit text, and it is no answer about the repo: the refusal names no add_repo.
# The control is the 403 above, the same repo and the same read; only the text differs, so add_repo is what the text decides.
archive_refuse("a lane whose second cs-repo open pull request list answers a rate-limit 403 names no add_repo, and says retry",
               role_path("archive-inc"), fake_gh_path(ARCHINC_OPENLIST_RATELIMIT_QMAX),
               carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN, lacks=ARCHIVE_NO_ACT)
archive_refuse("a lane whose first cs-repo open pull request list answers 404 names add_repo for claude-settings, not q_max",
               role_path("archive-inc"), fake_gh_path(ARCHINC_OPENLIST404_SETTINGS),
               carries=(add_repo_pin(ARCH_REPO_SETTINGS),) + ARCHIVE_READ_PIN, lacks=("add_repo " + ARCH_REPO_QMAX,) + OLD_READ_PIN)
archive_refuse("a lane whose q_max pull request list for its branch answers 403 names add_repo for q_max, not claude-settings",
               role_path("archive-inc"), fake_gh_path(ARCHINC_PULLS403),
               carries=(add_repo_pin(ARCH_REPO_QMAX),) + ARCHIVE_READ_PIN, lacks=("add_repo " + ARCH_REPO_SETTINGS,) + OLD_READ_PIN)
archive_refuse("a lane whose q_max pull request list for its branch answers 404 names add_repo for q_max, not claude-settings",
               role_path("archive-inc"), fake_gh_path(ARCHINC_PULLS404),
               carries=(add_repo_pin(ARCH_REPO_QMAX),) + ARCHIVE_READ_PIN, lacks=("add_repo " + ARCH_REPO_SETTINGS,) + OLD_READ_PIN)
archive_refuse("a lane whose q_max default-branch read answers 403 names add_repo for q_max, not claude-settings",
               role_path("archive-inc"), fake_gh_path(ARCHINC_REPO403),
               carries=(add_repo_pin(ARCH_REPO_QMAX),) + ARCHIVE_READ_PIN, lacks=("add_repo " + ARCH_REPO_SETTINGS,) + OLD_READ_PIN)
archive_refuse("a lane whose q_max compare of its branch answers 403 names add_repo for q_max, not claude-settings",
               role_path("archive-inc"), fake_gh_path(ARCHINC_COMPARE403),
               carries=(add_repo_pin(ARCH_REPO_QMAX),) + ARCHIVE_READ_PIN, lacks=("add_repo " + ARCH_REPO_SETTINGS,) + OLD_READ_PIN)
# The guard reads a repo's open pull requests with the session's token only, and a 403 or 404 on that read names add_repo
# for the repo, with access push, then retry. No anonymous read runs. ANON_API stands in for the host an anonymous read
# would reach (GITHUB_API_URL). It lists the lane's own open pull request, so an anonymous read would refuse as open, and
# these cases catch a guard that makes one.
import atexit
import http.server
ANON_SLUG_ROW = {"number": 13, "state": "open", "draft": False, "merged": False, "head": {"ref": ARCHIVE_SLUG, "sha": "d" * 40},
                 "base": {"ref": "main", "repo": {"default_branch": "main"}}}  # the lane's own open pull request, as GitHub lists it


class _AnonHost(http.server.BaseHTTPRequestHandler):
    """o/r's open list answers the lane's own pull request; any other path answers 404."""

    def do_GET(self):
        listing = [ANON_SLUG_ROW] if self.path.split("?")[0] == "/repos/o/r/pulls" else None
        data = json.dumps(listing if listing is not None else {"message": "Not Found"}).encode("utf-8")
        self.send_response(200 if listing is not None else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        """The runner's output stays its own: a request shows in the verdict, not in a log line."""


ANON_API = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _AnonHost)  # port 0: the OS picks a free port
threading.Thread(target=ANON_API.serve_forever, daemon=True).start()
atexit.register(ANON_API.shutdown)
ANON_URL = "http://127.0.0.1:%d" % ANON_API.server_address[1]
ANON_ENV = dict(ROLE_ENV, GH_TOKEN="fake-session-token", GITHUB_API_URL=ANON_URL,
                NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")  # the session holds a token; the stand-in is reached direct
ARCHREPO_ATTACHED = os.path.join(ROOT, "archrepo-attached")      # o/r, attached: the token read lists no open pull request
ARCHREPO_UNATTACHED = os.path.join(ROOT, "archrepo-unattached")  # o/r, unattached: the token read answers 403


def build_token_read_fixtures():
    """The two token reads. An attached repo lists no open pull request; an unattached one answers 403 through the proxy."""
    make_fake_gh(ARCHREPO_ATTACHED, "main", repos={"o/r": {}})
    make_fake_gh(ARCHREPO_UNATTACHED, "main", repos={"o/r": {"pulls_error": ["open", "forbidden"]}})


lazy_fixture([ARCHREPO_ATTACHED, ARCHREPO_UNATTACHED], build_token_read_fixtures)


def token_case(name, expected, env_path, carries=(), lacks=()):
    """An archive_session of the role's lane, read with the session's token. ANON_ENV names ANON_API, so a guard that read
    anonymously would meet the lane's own open pull request there."""
    more = (lacks,) if isinstance(lacks, str) else tuple(lacks)
    for tool in ARCHIVE_TOOLS:
        label = "lane-closes-after-records: " + archive_case_name(name, tool)
        if expected == "allow":
            add(label, "allow", tool=tool, cwd=NOGIT, silent=True,
                transcript=role_path("arch-lane"), env=ANON_ENV, env_path=env_path, session_id=ROLE_OTHER)
            continue
        add(label, "deny", rule=ARCHIVE_RULE, tool=tool, cwd=NOGIT,
            lacks=ARCHIVE_NAMED + more, carries=carries, transcript=role_path("arch-lane"), env=ANON_ENV,
            env_path=env_path, session_id=ROLE_OTHER)


# The control: an attached repo's token read lists no open lane pull request, so the archive is allowed. The stand-in lists one,
# so a guard that read anonymously would refuse here.
token_case("an attached repo with no open lane pull request is allowed on the session's token read",
           "allow", fake_gh_path(ARCHREPO_ATTACHED))
# An unattached repo answers 403 to the token read. The refusal names add_repo for that repo, with access push, then retry. A
# guard that read anonymously would find the lane's open pull request and say "still open", so the carries pin fails there.
token_case("an unattached repo whose token read answers 403 names add_repo for it with access push, then retry, not an open pull request",
           "deny", fake_gh_path(ARCHREPO_UNATTACHED), carries=(add_repo_pin("o/r"),) + ARCHIVE_READ_PIN,
           lacks=ARCHIVE_OPEN_PIN + OLD_READ_PIN)

# The refusals that are not an unreadable read name no repo to add: an open pull request, no record, no cs-repo tag.
archive_refuse("a lane with an open pull request names no add_repo", role_path("arch-lane"), fake_gh_path(ARCHOPEN),
               carries=ARCHIVE_OPEN_PIN, lacks=("add_repo",))
archive_refuse("a target with no record names no add_repo", role_path("archive-no-target"), fake_gh_path(ARCHCLOSED),
               carries=ARCHIVE_STEER, lacks=("add_repo",))
# The merge tool does not load. The guard copy has no merge/ beside it, and its config directory has no rules file, so neither
# place the tool is looked for holds it. This is the copy merge_tool_missing_case (s30130) builds. The lane has two cs-repo tags,
# so a refusal that named every tag would show both: the refusal says retry, and names no act and no tag.
ARCHIVE_NOTOOL_GUARD = os.path.join(ROOT, "archive-notool", "hooks", "guard.py")  # the copy the case runs in place of this repo's guard
ARCHIVE_NOTOOL_CFG = os.path.join(ROOT, "archive-notool", "cfg")  # the config directory, with no rules file
ARCHIVE_TAG_PINS = ("cs-repo:", "cs-step:", "cs-build:")  # the prefixes of the lane's tags, which a refusal must not spell out


def build_archive_notool():
    """The guard copy and its empty config directory, built the first time a case names the copy."""
    os.makedirs(os.path.dirname(ARCHIVE_NOTOOL_GUARD), exist_ok=True)
    os.makedirs(ARCHIVE_NOTOOL_CFG, exist_ok=True)
    copy_guard_family(os.path.dirname(ARCHIVE_NOTOOL_GUARD))


lazy_fixture([ARCHIVE_NOTOOL_GUARD], build_archive_notool)
for tool in ARCHIVE_TOOLS:
    add("lane-closes-after-records: " + archive_case_name("a lane whose merge tool does not load is refused as unreadable, "
                                                          "says retry, and names no act or tag", tool),
        "deny", rule=ARCHIVE_RULE, tool=tool, cwd=NOGIT,
        lacks=ARCHIVE_NAMED + ARCHIVE_NO_ACT + ARCHIVE_TAG_PINS + (ARCH_REPO_SETTINGS, ARCH_REPO_QMAX),
        carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN, transcript=role_path("archive-inc"), env=ROLE_ENV,
        env_path=fake_gh_path(ARCHOPEN), session_id=ROLE_OTHER, guard=ARCHIVE_NOTOOL_GUARD, config=ARCHIVE_NOTOOL_CFG)
archive_allow("an open draft lane pull request whose head is behind main is allowed: its commits have landed",
              role_path("arch-lane"), fake_gh_path(ARCHDRAFT_BEHIND))
archive_allow("an open draft lane pull request whose head is identical to main is allowed: its commits have landed",
              role_path("arch-lane"), fake_gh_path(ARCHDRAFT_IDENT))
# The same release on the lane/<slug> head form: the draft's head is behind main, so the lane's commits have landed.
archive_allow("an open draft on head lane/<slug> whose head is behind main is allowed: the lane/ head form releases too",
              role_path("arch-lane"), fake_gh_path(ARCHDRAFT_LANE_BEHIND))
archive_refuse("an open draft lane pull request whose head is ahead of main is refused: its commits have not landed",
               role_path("arch-lane"), fake_gh_path(ARCHDRAFT_AHEAD), carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_READ_PIN)
archive_refuse("an open draft lane pull request whose head diverged from main is refused",
               role_path("arch-lane"), fake_gh_path(ARCHDRAFT_DIVERGED), carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_READ_PIN)
archive_refuse("an open ready lane pull request whose head is behind main is refused: only a draft is released",
               role_path("arch-lane"), fake_gh_path(ARCHREADY_BEHIND), carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_READ_PIN)
archive_refuse("an open draft lane pull request whose containment read fails is refused, and the reason says the read failed",
               role_path("arch-lane"), fake_gh_path(ARCHDRAFT_READFAIL), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_OPEN_PIN + ARCHIVE_NO_ACT)
# A draft whose base is not the repo's default branch is not released, though its head is behind main. The default
# branch is read from the row (base.repo.default_branch, main); the draft based on main above is the release case.
# This refusal also holds on main, which refuses every open lane pull request. It pins the base check for the release.
archive_refuse("an open draft lane pull request based on integration/b1, not the default branch, is refused though its head is behind main",
               role_path("arch-lane"), fake_gh_path(ARCHDRAFT_INTEG), carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_READ_PIN)
# A lane's open pull request on the `lane/<slug>` head form is its own records pull request: refused, as the bare slug is.
archive_refuse("a lane whose open pull request has head lane/<slug> is refused: the lane/ head form counts",
               role_path("arch-lane"), fake_gh_path(ARCHOPEN_LANE), carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_READ_PIN)
# The wrapped record in the real shape: the closing tag carries the opening tag's nonce, so the lane's record is read
# inside its wrapper and its open pull request refuses the archive.
archive_refuse("a lane's record in the real wrapper, the nonce on both tags, is read: its open pull request refuses",
               role_path("arch-wrapped-lane"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_READ_PIN)
# Fail closed: a wrapper that does not close with its own nonce, has no closing tag, or has text after the JSON gives
# no record of the target. The lane's open pull request is not judged on a record that was never read.
archive_refuse("a closing tag with another nonce than the opening tag's is no record of the target",
               role_path("arch-wrapped-nonce-close"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN)
archive_refuse("a wrapper with no closing tag is no record of the target",
               role_path("arch-wrapped-unclosed"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN)
archive_refuse("text after the JSON inside the wrapper is no record of the target",
               role_path("arch-wrapped-trailing-text"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_NO_RECORD_PIN,
               lacks=ARCHIVE_OPEN_PIN)
# Fail closed: a forged closing tag and a triage record inside the JSON title do not win. The real lane record is read.
archive_refuse("a forged closing tag and triage record in the JSON title do not win: the archive is refused",
               role_path("arch-wrapped-forged-title"), fake_gh_path(ARCHOPEN))
# Fail closed: the same forged pair as raw text after the JSON does not make the triage record win.
archive_refuse("a forged closing tag and triage record as raw text after the JSON do not win: the archive is refused",
               role_path("arch-wrapped-forged-text"), fake_gh_path(ARCHOPEN))
# A get_session result with no text body before the lane's record: the reader skips the body and reads the record. A
# reader that raises on the body reads no record, so the archive refuses on no record and never judges the lane.
archive_refuse("a get_session result with no content before the lane's record: the lane's open pull request refuses",
               role_path("arch-body-missing-then-lane"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN)
archive_refuse("a get_session result whose content is a dict before the lane's record: the lane's open pull request refuses",
               role_path("arch-body-dict-then-lane"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN)
archive_refuse("a get_session result whose content is an int before the lane's record: the lane's open pull request refuses",
               role_path("arch-body-int-then-lane"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN)

# The branch read. The record's current_branches names each branch of the lane. A branch that is ahead of its repo's
# default branch, on no pull request in any state, refuses the archive. The refusal names that shape, never a branch.
# Each repo answers for itself: a 404 on a compare means the branch is not in that repo, and any other failed read refuses.
# The stranded-branch remedy also covers a branch archived under another name: one more copy under the stranded branch's
# own name, archive/<branch> (or archive/<branch>-<n> when taken), at the branch tip, then retry. Every stranded refusal names it.
ARCHIVE_NOPR_REMEDY = ("another name", "the stranded branch's own name")
ARCHIVE_NOPR_PIN = ("has no pull request",) + ARCHIVE_NOPR_REMEDY
ARCHIVE_NO_BRANCH = (ARCH_BRANCH, ARCH_BRANCH_OTHER, "could not be read")  # a no-pull-request refusal names neither branch
ARCHIVE_READ_LACKS = (ARCHIVE_NOPR_PIN[0], ARCH_BRANCH)  # a read-failure refusal is not the no-pull-request one
# The desktop-shaped record decides a lane's refusals and allows, where the remote record's tags and gh decide them. The gh
# here has no open pull request, so an open-PR refusal can only come from the record's prState. Each case runs on the
# desktop tool only.
archive_refuse("a desktop-shaped record of a lane whose pull request is OPEN is refused for that pull request",
               archive_steer_path("desk-lane-open"), fake_gh_path(ARCHCLOSED), carries=ARCHIVE_OPEN_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN, target=DESK_LANE, tools=DESK_TOOLS)
def build_desk_repo():
    """The git tree the desktop cases read. main has two commits, and origin/main is its second: set with update-ref, never
    pushed, so no real origin is read or moved. A branch at main's first commit is behind origin/main; a branch with one
    commit of its own is ahead. A control reads both compares the cases assume, so a broken build stops the run."""
    os.makedirs(DESK_REPO, exist_ok=True)
    desk_git("init", "-q")
    desk_git("symbolic-ref", "HEAD", "refs/heads/main")
    desk_git(*IDENT, "commit", "-q", "--allow-empty", "-m", "fixture: main, first")
    desk_git("branch", DESK_BRANCH_BEHIND)
    desk_git(*IDENT, "commit", "-q", "--allow-empty", "-m", "fixture: main, second")
    desk_git("update-ref", "refs/remotes/origin/main", "HEAD")
    desk_git("checkout", "-q", "-b", DESK_BRANCH_AHEAD)
    desk_git(*IDENT, "commit", "-q", "--allow-empty", "-m", "fixture: the lane's own commit")
    desk_git("checkout", "-q", "main")
    for branch, want in ((DESK_BRANCH_BEHIND, "0"), (DESK_BRANCH_AHEAD, "1")):
        got = desk_git("rev-list", "--count", "origin/main.." + branch)
        if got != want:
            sys.exit("fixture setup failed: %r has %s commits past origin/main, want %s" % (branch, got, want))


def desk_git(*args):
    """One git call in the desk checkout. A call that fails stops the run: a broken build proves nothing."""
    done = run_vcs(DESK_REPO, *args)
    if done.returncode != 0:
        sys.exit("fixture setup failed: git %s in %r: %s" % (" ".join(args), DESK_REPO, done.stderr.strip()))
    return done.stdout.strip()


lazy_fixture([DESK_REPO], build_desk_repo)


def desk_git_at(where, *args):
    """One git call in `where`. A call that fails stops the run: a broken build proves nothing."""
    done = run_vcs(where, *args)
    if done.returncode != 0:
        sys.exit("fixture setup failed: git %s in %r: %s" % (" ".join(args), where, done.stderr.strip()))
    return done.stdout.strip()


def desk_commit(where, what):
    """An empty commit in `where`, its message its own so no two commits share an id. -> its id."""
    desk_git_at(where, *IDENT, "commit", "-q", "--allow-empty", "-m", "fixture: " + what)
    return desk_git_at(where, "rev-parse", "HEAD")


def desk_checkout(main, origin=None):
    """A primary checkout on main with two commits and origin/main at the second. With `origin`, a bare repository is
    made there and main is pushed to it. With none, origin names a folder that does not exist, so no ls-remote answers."""
    os.makedirs(main)
    desk_git_at(main, "init", "-q")
    desk_git_at(main, "symbolic-ref", "HEAD", "refs/heads/main")
    desk_commit(main, "main, first")
    desk_commit(main, "main, second")
    if origin:
        os.makedirs(origin)
        desk_git_at(origin, "init", "-q", "--bare")
        desk_git_at(main, "remote", "add", "origin", origin)
        desk_git_at(main, "push", "-q", "origin", "main")
    else:
        desk_git_at(main, "remote", "add", "origin", main + "-no-origin")
        desk_git_at(main, "update-ref", "refs/remotes/origin/main", "HEAD")


def desk_worktree(name, branch, ahead=False):
    """The linked worktree of lane `name` in DESK_MAIN, on the new branch `branch` at main; `ahead` adds one commit of
    its own. -> its tip."""
    where = desk_tree(name)
    desk_git_at(DESK_MAIN, "worktree", "add", "-q", "-b", branch, where, "main")
    return desk_commit(where, name) if ahead else desk_git_at(where, "rev-parse", "HEAD")


def desk_copy(rev, name):
    """An archive copy of `rev` on DESK_MAIN's origin, as archive/<name>."""
    desk_git_at(DESK_MAIN, "push", "-q", "origin", rev + ":refs/heads/archive/" + name)


def build_desk_lanes():
    """The checkouts of the desktop lanes. Each lane's label is in ARCH_STEER_FIXTURES. A landed branch is at main's
    tip, an ahead one is one commit past it. A pruned folder is deleted and pruned; an unpruned one is only deleted."""
    desk_checkout(DESK_MAIN, DESK_MAIN + "-origin")
    desk_checkout(DESK_ELSEWHERE, DESK_ELSEWHERE + "-origin")
    desk_checkout(DESK_DEAD)
    # r1: the folder is on worktree-<label>, landed. r2: on a branch of no app name, landed, then deleted unpruned.
    desk_worktree("r1-label", "worktree-r1-label")
    desk_worktree("r2-label", "lane/r2-used")
    # r3: pruned, worktree-<label> landed. r4: ahead, a copy at its tip. r5: no branch and no folder, a copy by label.
    desk_worktree("r3-label", "worktree-r3-label")
    desk_copy(desk_worktree("r4-label", "worktree-r4-label", ahead=True), "worktree-r4-label")
    desk_copy("main", "r5-label")
    desk_worktree("r6-label", "lane/r6-other")
    # r7: the label branch is landed, the folder is on another branch that is ahead.
    desk_git_at(DESK_MAIN, "branch", "r7-label", "main")
    desk_worktree("r7-label", "lane/r7-ahead", ahead=True)
    # r8: the label branch is landed, the folder is pruned, worktree-<folder name> is ahead.
    desk_git_at(DESK_MAIN, "branch", "r8-label", "main")
    desk_worktree("r8-dir", "worktree-r8-dir", ahead=True)
    # r9: ahead, and the numbered copy is one commit past the tip.
    desk_worktree("r9-label", "worktree-r9-label", ahead=True)
    desk_commit(desk_tree("r9-label"), "r9, on the copy only")
    desk_copy("worktree-r9-label", "worktree-r9-label-2")
    desk_git_at(desk_tree("r9-label"), "reset", "-q", "--soft", "HEAD~1")
    # r10: the label branch is on origin only, landed. o1: worktree-<label> landed, found through originCwd.
    desk_git_at(DESK_MAIN, "push", "-q", "origin", "main:refs/heads/r10-label")
    desk_git_at(DESK_MAIN, "branch", "worktree-o1-label", "main")
    # o2: the label branch is landed in the other clone, and worktree-<label> is ahead in the lane's own clone.
    desk_git_at(DESK_ELSEWHERE, "branch", "o2-label", "main")
    desk_worktree("o2-label", "worktree-o2-label", ahead=True)
    # r11: detached at main, then deleted unpruned. r12: the same, one commit past main, and its label branch landed.
    for name in ("r11-label", "r12-label"):
        desk_git_at(DESK_MAIN, "worktree", "add", "-q", "--detach", desk_tree(name), "main")
    desk_commit(desk_tree("r12-label"), "r12, on no branch")
    desk_git_at(DESK_MAIN, "branch", "r12-label", "main")
    desk_worktree("c2-label", "worktree-c2-label", ahead=True)
    desk_git_at(DESK_MAIN, "branch", "c3-label", "main")
    desk_worktree("c4-label", "lane/c4-used", ahead=True)
    desk_worktree("c4p-label", "worktree-c4p-label", ahead=True)
    desk_worktree("c7-label", "worktree-c7-label", ahead=True)
    desk_copy("main", "worktree-c7-label")
    tip = desk_worktree("c8-label", "worktree-c8-label", ahead=True)
    desk_copy(tip, "worktree-c8-labelx")
    desk_copy(tip, "worktree-c8-label-r2")
    os.makedirs(desk_tree("c9-label"))  # a leftover folder: no .git, inside DESK_MAIN
    # c12: claude/<label> ahead and pruned, with a copy of main under the label. c12t: claude/<folder name> landed.
    desk_worktree("c12-label", "claude/c12-label", ahead=True)
    desk_copy("main", "c12-label")
    desk_worktree("c12t-dir", "claude/c12t-dir")
    desk_git_at(DESK_DEAD, "checkout", "-q", "-b", "c13-label")
    desk_commit(DESK_DEAD, "c13")
    desk_git_at(DESK_DEAD, "checkout", "-q", "main")
    for name in ("r3-label", "r8-dir", "o2-label", "c4p-label", "c12-label", "c12t-dir"):
        shutil.rmtree(desk_tree(name))
    desk_git_at(DESK_MAIN, "worktree", "prune")
    for name in ("r2-label", "r11-label", "r12-label", "c4-label"):
        shutil.rmtree(desk_tree(name))
    listed = desk_git_at(DESK_MAIN, "worktree", "list", "--porcelain")
    if "branch refs/heads/lane/r2-used" not in listed or "claude/c12-label" in listed:
        sys.exit("fixture setup failed: the unpruned and pruned worktrees are not as the cases assume: %r" % listed)


lazy_fixture([DESK_MAIN, DESK_ELSEWHERE, DESK_DEAD], build_desk_lanes)
# The desktop lane's branch is read locally, in the lane's worktree (or the repo the guard runs in), against origin/main.
# A branch that is not ahead of origin/main has no commits of its own to strand, so the archive is allowed. The same lane
# with its branch ahead is refused for that missing pull request. A read that cannot run keeps the refusal.
# The three cases below put GIT_PATH on the guard's PATH so git runs. Without it the behind case refuses on a read that
# could not run, and the ahead and no-tree cases refuse for that same reason, so they test nothing about the branch.
DESK_GIT_PATH = fake_gh_path(ARCHCLOSED) + os.pathsep + GIT_PATH
archive_allow("a desktop-shaped record of a lane whose branch is behind origin/main, on no pull request, is allowed",
              archive_steer_path("desk-lane-no-pr-behind"), DESK_GIT_PATH, target=DESK_LANE, tools=DESK_TOOLS,
              cwd=DESK_REPO)
archive_refuse("a desktop-shaped record of a lane whose branch is ahead of origin/main, on no pull request, is refused for that missing pull request",
               archive_steer_path("desk-lane-no-pr-ahead"), DESK_GIT_PATH, carries=ARCHIVE_NOPR_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN + ARCHIVE_OPEN_PIN + ARCHIVE_NO_BRANCH, target=DESK_LANE,
               tools=DESK_TOOLS, cwd=DESK_REPO)
archive_refuse("a desktop-shaped record of a lane whose branch is behind origin/main, on no pull request, is refused when no git tree can hold its read",
               archive_steer_path("desk-lane-no-pr-no-tree"), DESK_GIT_PATH, carries=ARCHIVE_NOPR_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN + ARCHIVE_OPEN_PIN, target=DESK_LANE, tools=DESK_TOOLS,
               cwd=NOGIT)
archive_allow("a desktop-shaped record of a lane whose pull request was MERGED is allowed",
              archive_steer_path("desk-lane-merged"), fake_gh_path(ARCHCLOSED), target=DESK_LANE, tools=DESK_TOOLS)
archive_allow("a desktop-shaped record of a lane whose pull request was CLOSED is allowed",
              archive_steer_path("desk-lane-closed"), fake_gh_path(ARCHCLOSED), target=DESK_LANE, tools=DESK_TOOLS)
# The desktop arm judges the branches the lane really used: the one its folder has checked out or had, and the label
# with and without worktree- or claude/ in front. Each refusal reason is told apart by its own fragment.
DESK_NOPR_PIN = ("has commits that are not in the local origin/main",)
DESK_UNREAD_PIN = ("could not read its branch",)
DESK_NOWHERE_PIN = ("<commit>:refs/heads/archive/<branch>", "push origin/main there")


def desk_allows(name, fixture, cwd=DESK_MAIN):
    """An archive of the lane of `fixture` is allowed."""
    archive_allow(name, archive_steer_path(fixture), DESK_GIT_PATH, target=DESK_LANE, tools=DESK_TOOLS, cwd=cwd)


def desk_refuses(name, fixture, pin, cwd=DESK_MAIN, env_path=DESK_GIT_PATH, also=()):
    """An archive of the lane of `fixture` is refused for the reason of `pin`, and for neither of the other two.
    The refusal holds the fragments of `also` too, which another reason may share."""
    others = [p for p in (DESK_NOPR_PIN, DESK_UNREAD_PIN, DESK_NOWHERE_PIN) if p != pin]
    archive_refuse(name, archive_steer_path(fixture), env_path, carries=pin + also,
                   lacks=ARCHIVE_NO_RECORD_PIN + tuple(f for p in others for f in p),
                   target=DESK_LANE, tools=DESK_TOOLS, cwd=cwd)


desk_allows("a desktop lane whose label is no branch, its folder on a landed worktree- branch, is allowed",
            "desk-own-prefixed")
desk_allows("a desktop lane whose deleted, unpruned folder had a landed branch of no app name is allowed", "desk-own-gone")
desk_allows("a desktop lane whose folder is pruned and whose worktree- branch is landed is allowed", "desk-prefix-pruned")
desk_allows("a desktop lane whose real branch is ahead, with an archive copy at its tip, is allowed", "desk-own-copied")
desk_allows("a desktop lane whose branch is found nowhere, with an archive copy under its label, is allowed",
            "desk-nowhere-copied")
desk_allows("a desktop lane whose folder is on a landed branch of no app name is allowed", "desk-own-other")
desk_allows("a desktop lane with an archive copy numbered -2 that contains its tip is allowed", "desk-own-copy-past-tip")
desk_allows("a desktop lane whose label branch is on origin only, and landed, is allowed", "desk-remote-only")
desk_allows("a desktop lane whose worktreePath names no clone is read in its originCwd", "desk-origin-cwd")
desk_allows("a desktop lane whose landed branch is claude/ and its folder name, pruned, is allowed", "desk-claude-landed")
desk_allows("a desktop lane whose deleted, unpruned folder was detached at a landed commit is allowed",
            "desk-detached-gone")
desk_refuses("a desktop lane whose deleted, unpruned folder was detached past origin/main is refused, its label landed",
             "desk-detached-gone-ahead", DESK_NOPR_PIN)
desk_refuses("a desktop lane whose label branch is landed while its folder is on a branch that is ahead is refused",
             "desk-label-landed-own-ahead", DESK_NOPR_PIN)
desk_refuses("a desktop lane whose label branch is landed while the worktree- branch of its pruned folder is ahead is refused",
             "desk-label-landed-path-ahead", DESK_NOPR_PIN)
desk_refuses("a desktop lane whose folder is gone is read in its own clone, not in the clone its cwd names",
             "desk-other-clone", DESK_NOPR_PIN)
desk_refuses("a desktop lane whose real branch is ahead with no copy is refused", "desk-own-ahead", DESK_NOPR_PIN)
archive_refuse("a desktop lane whose pull request is OPEN is refused though its label branch is landed",
               archive_steer_path("desk-open-landed"), DESK_GIT_PATH, carries=ARCHIVE_OPEN_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN, target=DESK_LANE, tools=DESK_TOOLS, cwd=DESK_MAIN)
desk_refuses("a desktop lane whose deleted, unpruned folder had a branch that is ahead is refused", "desk-gone-ahead",
             DESK_NOPR_PIN)
desk_refuses("a desktop lane whose folder is pruned and whose worktree- branch is ahead is refused", "desk-pruned-ahead",
             DESK_NOPR_PIN)
desk_refuses("a desktop lane whose branches cannot be read, with no git, is refused as unread", "desk-own-prefixed",
             DESK_UNREAD_PIN, env_path=NOGIT_PATH)
desk_refuses("a desktop lane whose branch is found nowhere, with no copy, is refused and names the push that clears it",
             "desk-nowhere", DESK_NOWHERE_PIN, also=("in the lane's clone",))
desk_refuses("a desktop lane whose archive copy is older than its tip is refused", "desk-copy-old", DESK_NOPR_PIN)
desk_refuses("a desktop lane whose archive copies carry other names, -r2 or x, is refused", "desk-copy-misnamed",
             DESK_NOPR_PIN)
desk_refuses("a desktop lane whose folder is a leftover with no .git is not cleared by the main checkout's HEAD",
             "desk-leftover-folder", DESK_NOWHERE_PIN)
desk_refuses("a desktop lane whose worktreePath is the primary checkout, its label no branch, is refused",
             "desk-primary-folder", DESK_NOWHERE_PIN)
desk_refuses("a desktop lane whose branch is found nowhere while origin does not answer is refused as unread",
             "desk-dead-nowhere", DESK_UNREAD_PIN, cwd=DESK_DEAD)
desk_refuses("a desktop lane whose branch is ahead while origin does not answer is refused for that branch",
             "desk-dead-ahead", DESK_NOPR_PIN, cwd=DESK_DEAD)
desk_refuses("a desktop lane whose claude/ branch is ahead is refused though a copy of main carries its label",
             "desk-claude-ahead", DESK_NOPR_PIN)
# No parentSessionId: the session is not a lane, so its open pull request does not decide the archive.
archive_allow("a desktop-shaped record of a session with no parentSessionId, not a lane, is allowed though its pull request is OPEN",
              archive_steer_path("desk-not-lane"), fake_gh_path(ARCHCLOSED), target=DESK_LANE, tools=DESK_TOOLS)
# A desktop app session has no cloud id (CLAUDE_CODE_REMOTE_SESSION_ID unset) and names itself by its local id in
# CLAUDE_CODE_HOST_SESSION_ID (decision lease, the desktop measure). A self archive of its merged lane is allowed. The guard
# resolves self to the host's local id when no cloud id is set, so the merged lane's record decides. The control is the
# explicit-id merged case above, which passes.
self_archive("a self archive on the desktop tool, by a desktop lane whose pull request was MERGED, with the host's local id and no cloud id, is allowed",
             "allow", archive_steer_path("desk-self-merged"), fake_gh_path(ARCHCLOSED),
             env={"CLAUDE_CODE_REMOTE_SESSION_ID": None, "CLAUDE_CODE_HOST_SESSION_ID": DESK_SELF})
# A cloud id of another shape (no cse_ prefix) gives no own session, and the host's local id does not stand in for it, even
# where that id names a merged lane. The refusal is the same unresolvable-self refusal.
self_archive("a self archive on the desktop tool, with a malformed cloud id and the host's local id of a merged lane, is refused",
             "deny", archive_steer_path("desk-self-merged"), fake_gh_path(ARCHCLOSED),
             carries=(("self", "resolve", "own session"),),
             env={"CLAUDE_CODE_REMOTE_SESSION_ID": "5a1e0d10-0000-4000-8000-00000000d504", "CLAUDE_CODE_HOST_SESSION_ID": DESK_SELF})
archive_refuse("an incident lane: its branch is ahead of main in q_max, on no pull request, and claude-settings has no such branch: refused",
               role_path("archive-inc"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
# The numbered copy and the branch tip are two parts of the remedy. This case pins each on its own, so a refusal that
# drops either one goes red here and names that one fragment.
ARCHIVE_NOPR_FRAGMENTS = ("has no pull request", "archive/<branch>-<n>", "taken", "at the branch tip")
archive_refuse("an incident lane: the stranded-branch refusal names the numbered copy for when the exact name is taken, and the branch tip",
               role_path("archive-inc"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_FRAGMENTS, lacks=ARCHIVE_NO_BRANCH)
archive_refuse("a lane whose branch has no pull request, while another branch of its repo has an open one: refused",
               role_path("archive-inc"), fake_gh_path(ARCHINC_OTHERPR), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
archive_refuse("a lane with two branches, the first behind main and the second on no pull request: refused for the second",
               role_path("archive-inc-two"), fake_gh_path(ARCHINC_TWO), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
archive_refuse("a lane whose branch compare in q_max is a server error: refused, and the reason says the branch read failed, not the open list",
               role_path("archive-inc"), fake_gh_path(ARCHINC_COMPARE500), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_READ_LACKS + ("open pull requests",) + ARCHIVE_NO_ACT)
archive_refuse("a lane whose branch compare in q_max is a refused connection, not a 404: refused, and the reason says the read failed",
               role_path("archive-inc"), fake_gh_path(ARCHINC_NETWORK), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_READ_LACKS + ARCHIVE_NO_ACT)
archive_refuse("a lane whose pull request list for its branch in q_max is a server error: refused, and the reason says the read failed",
               role_path("archive-inc"), fake_gh_path(ARCHINC_PULLS500), carries=ARCHIVE_READ_PIN, lacks=ARCHIVE_READ_LACKS)
archive_refuse("a lane whose pull request list for its branch in q_max is not JSON: refused, and the reason says the read failed",
               role_path("archive-inc"), fake_gh_path(ARCHINC_PULLSJUNK), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_READ_LACKS + ARCHIVE_NO_ACT)
archive_refuse("a lane whose q_max default branch cannot be read: refused, and the reason says the read failed",
               role_path("archive-inc"), fake_gh_path(ARCHINC_REPO500), carries=ARCHIVE_READ_PIN, lacks=ARCHIVE_READ_LACKS)
archive_refuse("a lane whose q_max default branch is trunk: its branch is judged against trunk, not main, and refused",
               role_path("archive-inc"), fake_gh_path(ARCHINC_TRUNK), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
# Allowed: a branch with a pull request in any state, a branch the rule skips, and a record that names no branch.
archive_allow("an incident lane whose branch has a merged pull request is allowed: a squash leaves the branch ahead",
              role_path("archive-inc"), fake_gh_path(ARCHINC_MERGED))
archive_allow("an incident lane whose branch has a closed, unmerged pull request is allowed: it was closed as replaced",
              role_path("archive-inc"), fake_gh_path(ARCHINC_CLOSED))
archive_allow("a branch named archive/... is skipped, though it is ahead with no pull request",
              role_path("archive-inc-archive"), fake_gh_path(ARCHINC_ARCHIVE))
archive_allow("a branch behind main with no pull request is allowed",
              role_path("archive-inc"), fake_gh_path(ARCHINC_BEHIND))
archive_allow("a branch identical to main with no pull request is allowed",
              role_path("archive-inc"), fake_gh_path(ARCHINC_IDENT))
archive_allow("a branch equal to its repo's default branch is skipped, though the compare would read it diverged",
              role_path("archive-inc-default"), fake_gh_path(ARCHINC_DEFAULT))
archive_allow("a null branch value beside a covered branch is no branch: allowed",
              role_path("archive-inc-null"), fake_gh_path(ARCHINC_BEHIND))
# A repo the record names only through session_context.sources is read too: a branch ahead there, on no pull request, refuses.
archive_refuse("a lane whose branch lives only in a repo its record names through sources, not its start call: refused",
               role_path("archive-inc-source-only"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
# A compare that reads diverged is a branch off main that is not in it: ahead of main for the rule, so no pull request refuses.
archive_refuse("a branch whose compare in q_max is diverged, on no pull request: refused",
               role_path("archive-inc"), fake_gh_path(ARCHINC_DIVERGED), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
# A source URL ending in .git names the same repo: its branch, ahead there on no pull request, refuses as it does without it.
archive_refuse("a source URL ending in .git names its repo: a branch ahead there on no pull request is refused",
               role_path("archive-inc-source-git"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
# A repo named only by a source whose own read answers 404 is unreadable, not skipped: the archive refuses, and names add_repo
# for that repo, since a 404 on the repo's read is one of the two answers that name the act.
archive_refuse("a sources-only repo whose own read answers 404 is refused, and names add_repo for that repo",
               role_path("archive-inc-source-only"), fake_gh_path(ARCHINC_REPO404),
               carries=(add_repo_pin(ARCH_REPO_QMAX),) + ARCHIVE_READ_PIN,
               lacks=ARCHIVE_READ_LACKS + OLD_READ_PIN)
# Shape drift fails closed: a current_branches that is not a map is a shape the read does not know, so it refuses as unreadable.
# A shape error names no act and no repo: no add_repo, and no list of every cs-repo tag. Both repos are tagged here, so an
# all-tags list would show two acts.
archive_refuse("a current_branches that is a list, not a map, is refused, and says retry: no add_repo for either repo",
               role_path("archive-inc-list"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_READ_LACKS + ARCHIVE_NO_ACT)
archive_refuse("a current_branches that is a string, not a map, is refused, and says retry: no add_repo for either repo",
               role_path("archive-inc-str"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_READ_LACKS + ARCHIVE_NO_ACT)
# No total across the archive's reads: each compare of q_max sleeps 13s, 26s for the two, and neither is silent past the window.
# Both reads finish, and both branches are behind main, so the archive passes.
archive_allow("a lane whose two branch compares take over 25 s together is read to the end and allowed",
              role_path("archive-inc-slow"), fake_gh_path(ARCHINC_SLOW))
# The draft's containment read and the branch read after it take over 25 s together. Both finish, so the lane is refused for
# what the branch read found, a branch ahead with no pull request, and never for a read that failed.
archive_refuse("a lane whose slug draft containment read and branch read take over 25 s together is refused for its branch",
               role_path("archive-inc"), fake_gh_path(ARCHDRAFT_SLOW), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
ARCHIVE_BRANCH_READ_LACKS = ARCHIVE_READ_LACKS + ("open pull requests",)  # a branch-read refusal is neither the open-list one nor the no-pull-request one
# Shape drift in the record's sources and branch values fails closed, with the branch read's reason. The branch is behind main
# in q_max (or sits in its own tagged repo), so only the drift can refuse the archive.
archive_refuse("a session_context.sources that is a string, not a list, is refused, and says retry: no add_repo",
               role_path("archive-inc-sources-str"), fake_gh_path(ARCHINC_BEHIND), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_BRANCH_READ_LACKS + ARCHIVE_NO_ACT)
# A github.com source with a trailing path is read as the repo it names: q_max, whose branch is ahead on no pull request.
archive_refuse("a github.com source with a trailing /tree/main path is read as its owner/repo: the branch ahead there is refused",
               role_path("archive-inc-source-tree"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
# A github.com source that names no owner and repo is unreadable, not skipped.
archive_refuse("a github.com source that names no owner and repo is refused, and says retry: no add_repo",
               role_path("archive-inc-source-bare"), fake_gh_path(ARCHINC_BEHIND), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_BRANCH_READ_LACKS + ARCHIVE_NO_ACT)
# current_branches [] names no branch: refused, and the branch read makes no call (see the call case below).
archive_refuse("a current_branches that is an empty list names no branch: refused as naming none",
               role_path("archive-inc-list-empty"), fake_gh_path(ARCHINC_NOPR), carries=("names no branch",),
               lacks=ARCHIVE_READ_PIN)
# A current_branches key that names owner/repo adds that repo to the repos read: its branch, ahead there on no pull request, refuses.
archive_refuse("a current_branches key that names owner/repo reads that repo: its branch ahead there on no pull request is refused",
               role_path("archive-inc-key-repo"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
# A merged pull request covers its branch only while its head is the branch tip. A commit pushed after the squash, with no new
# pull request, leaves the branch uncovered: refused. The control is the same merged pull request with the tip at its head (ARCHINC_MERGED).
archive_refuse("a lane whose merged pull request head is not the branch tip, and no new pull request, is refused",
               role_path("archive-inc"), fake_gh_path(ARCHINC_MERGEDMOVED), lacks=ARCHIVE_NO_BRANCH)
# A closed, unmerged pull request covers its branch only when the tip is contained in an open or merged pull request's head.
# With no such pull request the branch is uncovered, and the refusal names both ways out.
archive_refuse("a lane whose only pull request is closed unmerged, with no replacement, is refused, and names both ways out",
               role_path("archive-inc"), fake_gh_path(ARCHINC_CLOSEDALONE), carries=("open a pull request", "push an archive copy"),
               lacks=ARCHIVE_NO_BRANCH)
# A left branch: one of the repo's branches under the lane's slug forms (`<slug>` and `lane/<slug>`, and their `-*` variants),
# ahead of main, on no pull request, and not named by current_branches. The lane's own record names no branch here.
archive_refuse("a left branch under the lane's lane/<slug>-r2 form, ahead of main on no pull request, is refused",
               role_path("arch-lane"), fake_gh_path(ARCHLEFT_NOPR), carries=ARCHIVE_NOPR_PIN,
               lacks=("lane/" + ARCHIVE_SLUG + "-r2", "could not be read"))
archive_allow("a left branch under the slug form that has an open pull request is allowed",
              role_path("arch-lane"), fake_gh_path(ARCHLEFT_PR))
archive_allow("a branch named <slug>x, no -* variant of the slug, is not read: allowed though ahead on no pull request",
              role_path("arch-lane"), fake_gh_path(ARCHLEFT_NEAR))
# A closed pull request on lane/<slug> is covered by its merged replacement on lane/<slug>-r2 when the replacing head holds the
# lane branch's tip (the compare of that head with the tip reads behind). The ruling: a closed pull request counts as cover only
# when the branch tip is contained in an open or merged pull request's head. Its control reads ahead, so the tip is not contained.
archive_allow("a lane branch closed unmerged, replaced by a merged pull request on its lane/<slug>-r2 form that holds the tip, is allowed",
              role_path("arch-lane"), fake_gh_path(ARCHLEFT_REPLACED))
archive_refuse("a lane branch closed unmerged, replaced by a merged pull request whose head does not hold the tip, is refused",
               role_path("arch-lane"), fake_gh_path(ARCHLEFT_REPLACED_AHEAD), carries=("open a pull request", "push an archive copy"),
               lacks=("could not be read",))
# A lane branch ahead of main on no pull request is covered by its archive/ copy when the copy holds the tip. The copy is
# listed by the prefix read of archive/<branch>, then compared with the tip. The two cases differ in one value: that compare.
archive_allow("a lane branch ahead on no pull request, whose archive/ copy holds its tip, is allowed",
              role_path("archive-copy-lane"), fake_gh_path(ARCHCOPY_IDENT))
archive_refuse("a lane branch ahead on no pull request, whose archive/ copy is at an older tip, is refused as no pull request",
               role_path("archive-copy-lane"), fake_gh_path(ARCHCOPY_AHEAD), carries=ARCHIVE_NOPR_PIN,
               lacks=(ARCH_COPY_BRANCH, "could not be read"))
# No archive/ copy at all: the listing answers []. The refusal is the plain no-pull-request one, not a failed read.
# A guard that read an empty listing as a failure would refuse as "could not be read" and fail here.
archive_refuse("a lane branch ahead on no pull request, with no archive/ copy, is refused as no pull request",
               role_path("archive-copy-lane"), fake_gh_path(ARCHCOPY_MISSING), carries=ARCHIVE_NOPR_PIN,
               lacks=(ARCH_COPY_BRANCH, "could not be read"))
# The copy under archive/<branch>-2 holds the tip, and the exact copy is diverged: the -2 copy is one the guard counts.
# Red on the old code, which compares only the exact copy.
archive_allow("a lane branch ahead on no pull request, whose archive/<branch>-2 copy holds its tip, is allowed though archive/<branch> is diverged",
              role_path("archive-copy-lane"), fake_gh_path(ARCHCOPY_NUMBERED))
# Neither counted copy holds the tip: the exact copy is diverged and the -2 copy is ahead. Refused as no pull request.
archive_refuse("a lane branch ahead on no pull request, whose counted copies both miss its tip, is refused as no pull request",
               role_path("archive-copy-lane"), fake_gh_path(ARCHCOPY_NUMBERED_NONE), carries=ARCHIVE_NOPR_PIN,
               lacks=(ARCH_COPY_BRANCH, "could not be read"))
# A listed copy under a name that is neither the exact one nor `-<digits>` is not counted, though it holds the tip.
archive_refuse("a lane branch ahead on no pull request, whose only copy is archive/<branch>y holding its tip, is refused as no pull request",
               role_path("archive-copy-lane"), fake_gh_path(ARCHCOPY_LOOKALIKE), carries=ARCHIVE_NOPR_PIN,
               lacks=(ARCH_COPY_BRANCH, "could not be read"))
archive_refuse("a lane branch ahead on no pull request, whose only copy is archive/<branch>-r2 holding its tip, is refused as no pull request",
               role_path("archive-copy-lane"), fake_gh_path(ARCHCOPY_SUFFIX_R2), carries=ARCHIVE_NOPR_PIN,
               lacks=(ARCH_COPY_BRANCH, "could not be read"))
archive_refuse("a current_branches value that is an int is refused, and says retry: no add_repo",
               role_path("archive-inc-branch-int"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_BRANCH_READ_LACKS + ARCHIVE_NO_ACT)
archive_refuse("a current_branches value that is a map is refused, and says retry: no add_repo",
               role_path("archive-inc-branch-map"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_READ_PIN + ARCHIVE_RETRY_PIN,
               lacks=ARCHIVE_BRANCH_READ_LACKS + ARCHIVE_NO_ACT)
# Case-insensitive host match, with an optional www.: the source names q_max, and its branch, ahead there, is refused.
archive_refuse("a source URL on www.github.com names its repo: a branch ahead there on no pull request is refused",
               role_path("archive-inc-source-www"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
archive_refuse("a source URL on GitHub.com in capitals names its repo: a branch ahead there on no pull request is refused",
               role_path("archive-inc-source-upper"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH)
# Allowed: a source on another host is skipped, so the lane's branch, behind main in q_max, is judged on its tagged repos.
archive_allow("a source on gitlab.com is skipped: the lane's branch behind main in q_max is allowed",
              role_path("archive-inc-source-gitlab"), fake_gh_path(ARCHINC_BEHIND))


# The agent's own record. An agent (a call with an `agent_id`) made its get_session call in its own transcript, which
# sits beside the main transcript at `<transcript_path minus .jsonl>/subagents/agent-<agent_id>.jsonl`. The guard reads
# that file for the agent's call. A lane is refused when either record says lane. An orchestrator call (no agent_id)
# reads the main record alone. A malformed agent_id reads no file at all.
AGENT_OWN_ID = "ab12cd34ef56a7890"  # an agent id as the harness sends it: 17 hex characters
AGENT_QUIET = [role_use("m0", "Bash"), role_result("m0", "ok")]  # a transcript with no get_session call
# name -> (the main transcript's lines, [(agent_id, the agent file's lines), ...]). An agent id that the guard
# must refuse still gets its file written at the raw path it names, so a reader that skipped the check would read it.
ARCH_AGENT_LANE = arch_work_lines()  # the lane on ARCHIVE_SLUG
ARCH_AGENT_DONE = arch_work_lines(step=ARCH_DONE_STEP)  # a target whose work is covered
ARCH_AGENT_RECORD = arch_work_lines(step=None)  # a record on the default branch with no start call beside it
AGENT_FIXTURES = {
    "agent-own-triage": (AGENT_QUIET, [(AGENT_OWN_ID, ARCH_AGENT_DONE)]),
    "agent-own-lane": (AGENT_QUIET, [(AGENT_OWN_ID, ARCH_AGENT_LANE)]),
    "agent-no-record": (AGENT_QUIET, [(AGENT_OWN_ID, AGENT_QUIET)]),
    "agent-quiet-main-triage": (ARCH_AGENT_DONE, [(AGENT_OWN_ID, AGENT_QUIET)]),
    "orchestrator-agent-file": (ARCH_AGENT_DONE, [(AGENT_OWN_ID, ARCH_AGENT_LANE)]),
    "main-triage-agent-lane": (ARCH_AGENT_RECORD, [(AGENT_OWN_ID, ARCH_AGENT_LANE)]),
    "main-lane-agent-triage": (ARCH_AGENT_LANE, [(AGENT_OWN_ID, ARCH_AGENT_RECORD)]),
    "agent-malformed-id": (AGENT_QUIET, [("x.y", ARCH_AGENT_DONE)]),
    "agent-file-absent": (ARCH_AGENT_DONE, []),
    "agent-dir-at-file": (ARCH_AGENT_DONE, [(AGENT_OWN_ID, None)]),
    # Each record names one branch of its own, and no start call names a step.
    "main-lane-agent-second-step": (
        role_target_raw("g1", arch_record(None, {"o/r": ARCHIVE_SLUG})),
        [(AGENT_OWN_ID, role_target_raw("g1", arch_record(None, {"o/r": ARCH_AGENT_SLUG})))]),
    # The main transcript holds no record of the target: the lane's record is only in the agent's own file, with a branch.
    "agent-own-branch-lane": (AGENT_QUIET, [(AGENT_OWN_ID, role_target_raw("g1", role_wrapped(arch_record(
        None, {"": ARCH_BRANCH}, [ARCH_QMAX_SOURCE]))))]),
    # A desktop record of a lane in the main transcript, and a tagged cloud record of the same id, its work covered, in
    # the agent's own.
    **{"desk-beside-cloud-" + state.lower(): (
        desk_call("d1", desk_record(DESK_LANE, parent=DESK_PARENT, branch=ARCH_BRANCH, pr_number=4681, pr_state=state)),
        [(AGENT_OWN_ID, role_target_raw("g1", arch_record(ARCH_TRIAGE_TAGS, {"o/r": ARCH_DONE_BRANCH}, session=DESK_LANE),
                                        target=DESK_LANE))]) for state in ("OPEN", "MERGED")},
}


def agent_transcript(name, agent_id):
    """The agent's own transcript for the main transcript role_path(name): `<main minus .jsonl>/subagents/agent-<id>.jsonl`."""
    return os.path.join(role_path(name)[:-len(".jsonl")], "subagents", "agent-" + agent_id + ".jsonl")


def write_agent_transcripts():
    """Write each main transcript, and each agent file beside it, as the harness lays them out."""
    os.makedirs(ROLE_DIR, exist_ok=True)  # this builder may run before write_role_transcripts makes the folder
    for name, (main, agents) in AGENT_FIXTURES.items():
        with open(role_path(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(main) + "\n")
        for agent_id, lines in agents:
            path = agent_transcript(name, agent_id)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if lines is None:  # a folder where the agent's file would be: reading it fails, and not as a missing file
                os.makedirs(path, exist_ok=True)
                continue
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(lines) + "\n")
        if not agents:  # the scope of the no-file case: nothing at its agent path, so the read finds no file
            assert not os.path.exists(agent_transcript(name, AGENT_OWN_ID)), name


lazy_fixture([role_path(name) for name in AGENT_FIXTURES], write_agent_transcripts)
# An agent whose own record names a non-lane target passes lane-closes-after-records, and agent-no-remote-tools refuses
# it after that (decision session-tiers: no agent archives a session). The refusal names that rule, not a lane reason.
agent_archive_refuse("an agent whose own record is a non-lane target is refused by agent-no-remote-tools",
                     role_path("agent-own-triage"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID)
# An agent whose own record is a lane with an open records pull request: refused, for that pull request. The reason pin
# proves the agent's record was read: a guard that missed it would refuse for having no record.
archive_refuse("an agent whose own record is a lane with an open records pull request is refused, for the open pull request",
               role_path("agent-own-lane"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID,
               carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_NO_RECORD_PIN)
# No record in either transcript: refused for no record, and the open list is not read.
archive_refuse("an agent with no record in its own transcript or the main one is refused, for no record",
               role_path("agent-no-record"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID,
               carries=ARCHIVE_NO_RECORD_PIN, lacks=ARCHIVE_OPEN_PIN)
# An orchestrator call (no agent_id) reads the main transcript only: its lane record refuses for the open pull request.
archive_refuse("an orchestrator call with a lane record in the main transcript is refused, for the open pull request",
               role_path("arch-lane"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_NO_RECORD_PIN)
# An agent whose main record is non-lane, and whose own file reads clean but holds no record of the target: lane-closes
# allows it, so the refusal is the agent rule's. A lane reader that refused for no record would fail this case.
agent_archive_refuse("an agent whose main record is non-lane is refused by agent-no-remote-tools, though its own file holds no record",
                     role_path("agent-quiet-main-triage"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID)
# The same agent file, on an orchestrator call with no agent_id: the file is not its record, so the main record decides.
archive_allow("an orchestrator call with a non-lane main record is allowed though an agent file beside it holds a lane",
              role_path("orchestrator-agent-file"), fake_gh_path(ARCHOPEN))
# Precedence: a lane in either record refuses. The agent's own record is a lane, the main record is not.
archive_refuse("a lane in the agent's own record is refused though the main record says non-lane",
               role_path("main-triage-agent-lane"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID,
               carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_NO_RECORD_PIN)
# Precedence the other way: the main record is a lane, the agent's own record is not. It still refuses.
archive_refuse("a lane in the main record is refused though the agent's own record says non-lane",
               role_path("main-lane-agent-triage"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID,
               carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_NO_RECORD_PIN)
# A malformed agent_id: the file its raw text names holds a non-lane record. It is not read, so the call is refused for no
# record. A reader that skipped the AGENT_ID check would read that record and allow the archive. The id `x.y` has a dot,
# which AGENT_ID refuses, and its file name is legal on Windows, unlike an id with a path separator.
archive_refuse("a malformed agent_id reads no agent file: a non-lane record at its raw path is not read, and the call is refused for no record",
               role_path("agent-malformed-id"), fake_gh_path(ARCHOPEN), agent_id="x.y",
               carries=ARCHIVE_NO_RECORD_PIN, lacks=ARCHIVE_OPEN_PIN)
# No file at the agent's path, and a non-lane main record: no agent record is read, so lane-closes allows it, and
# agent-no-remote-tools refuses it after. A reader that refused on a missing agent file would fail this case for no record.
agent_archive_refuse("an agent with no file at its agent path is refused by agent-no-remote-tools: the main record is non-lane",
                     role_path("agent-file-absent"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID)
# A folder at the agent's file path, and a non-lane main record: the read fails with an error other than a missing file, so
# the archive is refused for no record. A reader that caught every read error as a missing file would allow it.
archive_refuse("an agent whose file path is a folder is refused, for no record: a read error is not a missing agent file",
               role_path("agent-dir-at-file"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID,
               carries=ARCHIVE_NO_RECORD_PIN, lacks=ARCHIVE_OPEN_PIN)
# The two records name different branches of the same repo. The open pull request is on the agent record's branch only, so
# the archive is refused for it only when the agent record's branch is read too.
archive_refuse("a lane in both records, with the open pull request on the agent record's branch only, is refused for that pull request",
               role_path("main-lane-agent-second-step"), fake_gh_path(ARCHOPEN_AGENT), agent_id=AGENT_OWN_ID,
               carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_NO_RECORD_PIN + ARCHIVE_READ_PIN)
# The mirror: the open pull request is on the main record's branch only. Together with the case above, each record's
# branch alone fails, whichever record comes first.
archive_refuse("a lane in both records, with the open pull request on the main record's branch only, is refused for that pull request",
               role_path("main-lane-agent-second-step"), fake_gh_path(ARCHOPEN), agent_id=AGENT_OWN_ID,
               carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_NO_RECORD_PIN + ARCHIVE_READ_PIN)
# The branch read takes the target's record from the main transcript only. Here the lane's record, with a branch
# ahead of main on no pull request, is in the agent's own transcript alone, so the branch read must find it there too.
archive_refuse("an agent's archive of a lane known only from the agent's transcript is refused for a stranded branch",
               role_path("agent-own-branch-lane"), fake_gh_path(ARCHINC_NOPR), agent_id=AGENT_OWN_ID,
               carries=ARCHIVE_NOPR_PIN, lacks=ARCHIVE_NO_BRANCH + ARCHIVE_NO_RECORD_PIN)


# The lease arm of the archive (decision lease, slice 3a): a target whose record carries no cs-build:lane tag is a lane when
# its live step lease names its send id. Its slug is the lease's step, and its repo the lease's repo line, so the open pull
# request check applies to it. A lane whose lease was given back is not judged here: that is a later slice's case.
from shared_names import step_lease_name  # noqa: E402  the step lease name's one home (hooks/shared_names.py)

ARCH_LEASE_LANE = "session_1ARCHLEASE01"    # a cloud lane whose record names no lane: its step lease is the only lane mark
ARCH_LEASE_OTHER = "session_1ARCHOTHER01"   # another session, which holds the step's lease
ARCH_LEASE_STEP = step_lease_name(ARCHIVE_SLUG)
ARCH_LEASE_HELD = lt_lease_clone("arch-lease-held", holder=ARCH_LEASE_LANE, lease=ARCH_LEASE_STEP, topic="arch-topic")
ARCH_LEASE_GONE = lt_lease_clone("arch-lease-unreachable", holder=ARCH_LEASE_LANE, missing=True, lease=ARCH_LEASE_STEP)
ARCH_LEASE_GIVEN = lt_lease_clone("arch-lease-given", holder=ARCH_LEASE_LANE, given=True, lease=ARCH_LEASE_STEP)
ARCH_LEASE_OTHER_HELD = lt_lease_clone("arch-lease-other", holder=ARCH_LEASE_OTHER, lease=ARCH_LEASE_STEP, topic="arch-topic")
ARCH_LEASE_LINES = {
    "archive-lease-lane": role_target_raw("t1", arch_record(None, {"o/r": ARCH_DONE_BRANCH}, session=ARCH_LEASE_LANE),
                                          target=ARCH_LEASE_LANE),
}


def write_archive_lease_transcripts():
    """Write each target's transcript as JSONL under this run's role folder."""
    os.makedirs(ROLE_DIR, exist_ok=True)
    for name, lines in ARCH_LEASE_LINES.items():
        with open(role_path(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([role_path(name) for name in ARCH_LEASE_LINES], write_archive_lease_transcripts)
# The lease read runs git, so each lease case puts git's folder on the guard's PATH beside its gh stand-in (as DESK_GIT_PATH does).
ARCH_LEASE_OPEN_PATH = fake_gh_path(ARCHOPEN) + os.pathsep + GIT_PATH
ARCH_LEASE_CLOSED_PATH = fake_gh_path(ARCHCLOSED) + os.pathsep + GIT_PATH
# Refused: the target's lease names it as the holder, and its step's pull request is open in the repo. The target's record
# holds no lane tag, so only the lease makes the archive a lane's.
archive_refuse("a target with no lane tag whose live step lease names it is refused while its step's pull request is open",
               role_path("archive-lease-lane"), ARCH_LEASE_OPEN_PATH, target=ARCH_LEASE_LANE, cwd=ARCH_LEASE_HELD,
               tools=(ARCHIVE_TOOL,), carries=ARCHIVE_OPEN_PIN, lacks=ARCH_LEASE_LANE)
# Refused: the lease read cannot finish, so the guard cannot tell whether the target is a lane. Unknown refuses.
archive_refuse("a target with no lane tag is refused when its step lease cannot be read from origin",
               role_path("archive-lease-lane"), ARCH_LEASE_CLOSED_PATH, target=ARCH_LEASE_LANE, cwd=ARCH_LEASE_GONE,
               tools=(ARCHIVE_TOOL,), lacks=ARCHIVE_NOPR_PIN + (ARCH_LEASE_LANE,))
# Allowed, the green control: a given-back lease names no holder, and the step's pull request is closed.
archive_allow("a target with no lane tag whose step lease was given back is allowed when its step's pull request is closed",
              role_path("archive-lease-lane"), ARCH_LEASE_CLOSED_PATH, target=ARCH_LEASE_LANE, cwd=ARCH_LEASE_GIVEN,
              tools=(ARCHIVE_TOOL,))
# Allowed, the green control: the step's lease is another session's, so the target is no lane of it, though a pull request is open.
archive_allow("a target with no lane tag is allowed while another session holds its step's lease and a pull request is open",
              role_path("archive-lease-lane"), ARCH_LEASE_OPEN_PATH, target=ARCH_LEASE_LANE, cwd=ARCH_LEASE_OTHER_HELD,
              tools=(ARCHIVE_TOOL,))


# A record with no tags field, the measured cloud shape: the archive judges the target's work. Its branches, a live step
# lease and this transcript's start call say what the work is, and an unknown is refused. Each refusal pins its reason,
# never the no-record one: the record is there.
ARCH_NO_TAGS = "a record with no tags field"


def no_tags_lines(target=ROLE_OTHER, branches=None, sources=None, start_repo=None):
    """The calling session's record, then this transcript's start call of `target` for the step ARCHIVE_SLUG in
    `start_repo` (none when it is None), then `target`'s record with no tags field (arch_record's `branches`, `sources`)."""
    lines = role_call("r0", RUNNER_TAGS)
    if start_repo:
        lines += role_create_call("c1", None, session=target, brief_step=ARCHIVE_SLUG, repo=start_repo)
    return lines + role_target_raw("t1", role_wrapped(arch_record(None, branches, sources, session=target)), target=target)


ARCH_NO_TAGS_LINES = {
    "arch-notags-no-field": no_tags_lines(sources=[ARCH_QMAX_SOURCE]),
    "arch-notags-empty": no_tags_lines(branches={}, sources=[ARCH_QMAX_SOURCE]),
    "arch-notags-branch": no_tags_lines(branches={"": ARCH_BRANCH}, sources=[ARCH_QMAX_SOURCE]),
    "arch-notags-no-repo": no_tags_lines(branches={"": ARCH_BRANCH}),
    "arch-notags-copy": no_tags_lines(branches={"o/r": ARCH_COPY_BRANCH}),
    "arch-notags-start": no_tags_lines(start_repo="o/r"),
    "arch-notags-start-branch": no_tags_lines(branches={"o/r": ARCH_COPY_BRANCH}, start_repo="o/r"),
    "arch-notags-lease": no_tags_lines(target=ARCH_LEASE_LANE),
    "arch-notags-desk": desk_call("d1", desk_record(DESK_LANE)),
    "arch-notags-two-repos": no_tags_lines(branches={ARCH_REPO_SETTINGS: ARCH_BRANCH, ARCH_REPO_QMAX: ARCH_BRANCH}),
    "arch-notags-start-main": no_tags_lines(branches={"o/r": "main"}, start_repo="o/r"),
    "arch-notags-default": no_tags_lines(branches={"": "main"}, sources=[ARCH_QMAX_SOURCE]),
    # An older record tagged with a step whose pull request is open, then a newer one that names a covered branch.
    "arch-newer-decides": role_call("r0", RUNNER_TAGS) + role_target_call("t1", ARCH_LANE_TAGS)
    + role_target_raw("t2", arch_record(None, {"o/r": ARCH_DONE_BRANCH})),
    # The same two records, of a target this session started on that step.
    "arch-newer-started": role_call("r0", RUNNER_TAGS)
    + role_create_call("c1", None, session=ROLE_OTHER, brief_step=ARCHIVE_SLUG, repo="o/r")
    + role_target_call("t1", ARCH_LANE_TAGS) + role_target_raw("t2", arch_record(None, {"o/r": ARCH_DONE_BRANCH})),
    # Records that hold a `tags` list: a triage one, and a lane one with no step or repo tag. Each names a branch of q_max.
    **{name: role_call("r0", RUNNER_TAGS) + role_target_raw("t1", arch_record(
        tags, {ARCH_REPO_QMAX: ARCH_BRANCH}, [ARCH_QMAX_SOURCE]))
       for name, tags in (("arch-tags-triage", ARCH_TRIAGE_TAGS), ("arch-tags-lane-only", ["cs-build:lane"]))},
}


def write_archive_no_tags_transcripts():
    """Write each transcript of a record with no tags field, one line per entry, under this run's role folder."""
    os.makedirs(ROLE_DIR, exist_ok=True)
    for name, lines in ARCH_NO_TAGS_LINES.items():
        with open(role_path(name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([role_path(name) for name in ARCH_NO_TAGS_LINES], write_archive_no_tags_transcripts)

# Unknown is never clear: the record names no branch, and no lease or start call names a step.
ARCH_NAMES_NO_BRANCH = ("names no branch",)
ARCH_UNKNOWN_LACKS = ARCHIVE_NO_RECORD_PIN + ARCHIVE_OPEN_PIN + ARCHIVE_NOPR_PIN
archive_refuse(ARCH_NO_TAGS + " and no current_branches is refused, not read as no record",
               role_path("arch-notags-no-field"), fake_gh_path(ARCHINC_MERGED), carries=ARCH_NAMES_NO_BRANCH, lacks=ARCH_UNKNOWN_LACKS)
archive_refuse(ARCH_NO_TAGS + " and an empty current_branches is refused, not read as no record",
               role_path("arch-notags-empty"), fake_gh_path(ARCHINC_MERGED), carries=ARCH_NAMES_NO_BRANCH, lacks=ARCH_UNKNOWN_LACKS)
# A named branch, whatever its name, with an open pull request, or ahead of the default branch with none.
archive_refuse(ARCH_NO_TAGS + " whose named branch has an open pull request is refused for that pull request",
               role_path("arch-notags-branch"), fake_gh_path(ARCHINC_OPEN), carries=ARCHIVE_OPEN_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN)
archive_refuse(ARCH_NO_TAGS + " whose named branch is ahead on no pull request is refused for that branch",
               role_path("arch-notags-branch"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN)
# Allowed: the record names a branch, each named branch is covered, and nothing says it is a lane.
archive_allow(ARCH_NO_TAGS + " whose named branch is merged is allowed",
              role_path("arch-notags-branch"), fake_gh_path(ARCHINC_MERGED))
archive_allow(ARCH_NO_TAGS + " whose named branch is contained in the default branch is allowed",
              role_path("arch-notags-branch"), fake_gh_path(ARCHINC_BEHIND))
archive_allow(ARCH_NO_TAGS + " whose named branch has an archive copy is allowed",
              role_path("arch-notags-copy"), fake_gh_path(ARCHCOPY_IDENT))
# This transcript's start call names the step and the repo: the step's records pull request decides.
archive_refuse(ARCH_NO_TAGS + ", started here for a step whose pull request is open, is refused for that pull request",
               role_path("arch-notags-start"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN)
archive_allow(ARCH_NO_TAGS + ", started here for a step with no open pull request and a covered branch, is allowed",
              role_path("arch-notags-start-branch"), fake_gh_path(ARCHCOPY_IDENT))
# A live step lease names the target.
archive_refuse(ARCH_NO_TAGS + " whose live step lease names it is refused while its step's pull request is open",
               role_path("arch-notags-lease"), ARCH_LEASE_OPEN_PATH, target=ARCH_LEASE_LANE, cwd=ARCH_LEASE_HELD,
               tools=(ARCHIVE_TOOL,), carries=ARCHIVE_OPEN_PIN, lacks=(ARCHIVE_NO_RECORD_PIN[0], ARCH_LEASE_LANE))
# No repo: no lease, no start call, no source, and a current_branches key that names none.
archive_refuse(ARCH_NO_TAGS + " whose repo cannot be found is refused, not read as no record",
               role_path("arch-notags-no-repo"), fake_gh_path(ARCHINC_MERGED), carries=("no repo is known",),
               lacks=ARCHIVE_NO_RECORD_PIN + ARCHIVE_NO_ACT)
# No step is known, so each named branch needs evidence that its work landed.
ARCH_NO_EVIDENCE_LACKS = ARCHIVE_NO_RECORD_PIN + ARCHIVE_READ_PIN
archive_refuse(ARCH_NO_TAGS + " whose named branch was never pushed and has no pull request is refused",
               role_path("arch-notags-branch"), fake_gh_path(ARCHINC_404ALL), carries=("was never pushed",),
               lacks=ARCH_NO_EVIDENCE_LACKS)
archive_refuse(ARCH_NO_TAGS + " that names only the default branch is refused",
               role_path("arch-notags-default"), fake_gh_path(ARCHINC_MERGED), carries=("names only the default branch",),
               lacks=ARCH_NO_EVIDENCE_LACKS)
archive_allow(ARCH_NO_TAGS + " whose named branch is gone from the remote after its pull request merged is allowed",
              role_path("arch-notags-branch"), fake_gh_path(ARCHINC_GONE_MERGED))
# Each named branch is judged in the repo its key names: the same name held in another repo is no evidence for it.
archive_refuse(ARCH_NO_TAGS + " whose branch name was never pushed to one of its two repos is refused",
               role_path("arch-notags-two-repos"), fake_gh_path(ARCHINC_BEHIND), carries=("was never pushed to a repo",),
               lacks=ARCH_NO_EVIDENCE_LACKS)
archive_allow(ARCH_NO_TAGS + " whose branch name is contained in the default branch of both its repos is allowed",
              role_path("arch-notags-two-repos"), fake_gh_path(ARCHINC_BEHIND_BOTH))
archive_allow(ARCH_NO_TAGS + " whose named branch has an open draft already in its base is allowed",
              role_path("arch-notags-copy"), fake_gh_path(ARCHNT_DRAFT))
# A pull request whose head is the default branch is a fork's or a promotion's, not work on the named branch.
archive_allow(ARCH_NO_TAGS + " naming main, started here, is allowed past an open pull request whose head is main",
              role_path("arch-notags-start-main"), fake_gh_path(ARCHNT_MAINHEAD))
# A desktop record has checks on the desktop tool only.
archive_refuse("a desktop record sent through the cloud archive tool is refused",
               role_path("arch-notags-desk"), fake_gh_path(ARCHCLOSED), target=DESK_LANE, tools=(ARCHIVE_TOOL,),
               carries=("is a desktop record",), lacks=ARCHIVE_NO_RECORD_PIN)
# The newest record decides alone: an older record's step tag names no work. A start call of that step still does.
archive_allow("an older record tagged with a step whose pull request is open, then a newer one with a covered branch, is allowed",
              role_path("arch-newer-decides"), fake_gh_path(ARCHOPEN))
archive_refuse("the same two records of a target started here on that step are refused for its open pull request",
               role_path("arch-newer-started"), fake_gh_path(ARCHOPEN), carries=ARCHIVE_OPEN_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN)
# A `tags` list is ignored: a record tagged triage is judged by its named branch.
archive_refuse("a record tagged cs-build:triage whose named branch is ahead on no pull request is refused for that branch",
               role_path("arch-tags-triage"), fake_gh_path(ARCHINC_NOPR), carries=ARCHIVE_NOPR_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN)
archive_allow("a record tagged cs-build:triage whose named branch is merged is allowed",
              role_path("arch-tags-triage"), fake_gh_path(ARCHINC_MERGED))
# A lane tag with no step or repo tag is no refusal of its own.
archive_allow("a record tagged cs-build:lane alone whose named branch is merged is allowed",
              role_path("arch-tags-lane-only"), fake_gh_path(ARCHINC_MERGED))
archive_refuse("a record tagged cs-build:lane alone whose named branch is on an open pull request is refused for it",
               role_path("arch-tags-lane-only"), fake_gh_path(ARCHINC_OPEN), carries=ARCHIVE_OPEN_PIN,
               lacks=ARCHIVE_NO_RECORD_PIN)
# A desktop record is judged by the desktop checks beside a tagged cloud record too. The two records sit in two transcripts,
# an agent's and the main one, so where this rule lets the call through, the agent rule refuses it (the MERGED case).
archive_refuse("a desktop lane record with an open pull request beside a tagged cloud record is refused for that pull request",
               role_path("desk-beside-cloud-open"), fake_gh_path(ARCHCLOSED), agent_id=AGENT_OWN_ID, target=DESK_LANE,
               tools=DESK_TOOLS, carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_NO_RECORD_PIN)
add("lane-closes-after-records: a desktop lane record with a MERGED pull request beside a tagged cloud record passes this "
    "rule, and agent-no-mcp-tools refuses the agent", "deny", rule="agent-no-mcp-tools", tool=DESKTOP_ARCHIVE_TOOL, cwd=NOGIT,
    lacks=ARCHIVE_NAMED + ARCHIVE_OPEN_PIN, transcript=role_path("desk-beside-cloud-merged"), env=ROLE_ENV,
    env_path=fake_gh_path(ARCHCLOSED), session_id=DESK_LANE, agent_id=AGENT_OWN_ID)
archive_refuse("a desktop lane record beside a tagged cloud record is refused on the cloud archive tool",
               role_path("desk-beside-cloud-merged"), fake_gh_path(ARCHCLOSED), agent_id=AGENT_OWN_ID, target=DESK_LANE,
               tools=(ARCHIVE_TOOL,), carries=("is a desktop record",), lacks=ARCHIVE_NO_RECORD_PIN)
# The desktop record has no tags field either. The lease's `local:` line names the target, whose own take holds it by its bare uuid.
ARCH_DESK_LEASE_HELD = lt_lease_clone("arch-lease-desk", holder=DESK_LANE.removeprefix("local_"), local=DESK_LANE, lease=ARCH_LEASE_STEP,
                                      topic="arch-topic")
archive_refuse("a desktop record, " + ARCH_NO_TAGS + ", whose live step lease names it is refused while its step's pull request is open",
               role_path("arch-notags-desk"), ARCH_LEASE_OPEN_PATH, target=DESK_LANE, cwd=ARCH_DESK_LEASE_HELD,
               tools=DESK_TOOLS, carries=ARCHIVE_OPEN_PIN, lacks=ARCHIVE_NO_RECORD_PIN)
archive_refuse("a desktop record, " + ARCH_NO_TAGS + ", is refused when the step leases cannot be read from origin",
               role_path("arch-notags-desk"), ARCH_LEASE_CLOSED_PATH, target=DESK_LANE, cwd=ARCH_LEASE_GONE,
               tools=DESK_TOOLS, carries=("step leases of this checkout's origin could not be read",),
               lacks=ARCHIVE_NO_RECORD_PIN)


# =========================================================================== 5h. one lane, one topic
