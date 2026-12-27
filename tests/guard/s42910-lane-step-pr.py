# section 42910
FAMILY = "lane-step-dup-pr"
#
# Rule lane-step-dup, part two: an open lane pull request holds the step. A create_session whose tags hold cs-step:<slug>,
# or a send_message whose brief names <slug>, is refused when an open pull request in the cs-repo has the slug as its head
# (the `lane/<slug>` head form counts too). The refusal names that pull request's number. A brief that says `continues #N`
# or `replaces #N` passes when #N is an open pull request of the step. A number that is no open pull request of the step
# does not pass, even where the phrase stands in a line of its own. A closed or merged pull request holds nothing, and
# neither does a pull request on another slug.
# A pull request read that cannot run is refused. Part one (live sessions) is in the lane-step-dup section, so the two can
# be held apart.
STEPPR_RULE = "lane-step-dup"
STEPPR_SLUG = ARCHIVE_SLUG  # the step slug the shared open-pull-request fixtures name: their open pull request has this head
STEPPR_PR = "#13"           # the number of the open pull request those fixtures hold
STEPPR_CONTINUES = LANE_PROMPT + " It continues #13."
STEPPR_REPLACES = LANE_PROMPT + " It replaces #13."
STEPPR_BRIEF = "Lane brief: lane-closes-after-records. Topic: dup-topic.\n\nDo the step."
STEPPR_BRIEF_CONTINUES = STEPPR_BRIEF + "\n\nThis continues #13."
STEPPR_TAGS = ["cs-build:lane", "cs-step:" + STEPPR_SLUG, "cs-repo:o/r"]
# A fixture whose open pull request #5 holds the step, and whose open pull request #9 is on another step. The
# continues and replaces cases name #5, or a number that is no open pull request of the step (#1, #2, #9).
ARCHOPEN_FIVE = os.path.join(ROOT, "archopen-five")


def build_archopen_five():
    """The step's open pull request #5, and #9 open on another slug: each a row of the open list."""
    make_fake_gh(ARCHOPEN_FIVE, "main", need=["o/r"], others=[
        {"number": 5, "head": "5" * 40, "ref": STEPPR_SLUG},
        {"number": 9, "head": "9" * 40, "ref": "dup-step-c"}])


lazy_fixture([ARCHOPEN_FIVE], build_archopen_five)

# Two open pull requests on the step, one per head form: #5 on the slug, #7 on lane/<slug>. GitHub allows one open pull
# request per head and base, so the two take different heads. #9 is open on another step. The two folders list the same
# rows in opposite orders, so a case reads the step's pull requests in both orders.
ARCHOPEN_TWO_5 = os.path.join(ROOT, "archopen-two-5-first")  # the list reads #5, then #7, then #9
ARCHOPEN_TWO_7 = os.path.join(ROOT, "archopen-two-7-first")  # the list reads #7, then #5, then #9


def build_archopen_two():
    """The step's open pull requests #5 and #7, and #9 open on another step, listed in two orders."""
    five = {"number": 5, "head": "5" * 40, "ref": STEPPR_SLUG}
    seven = {"number": 7, "head": "7" * 40, "ref": "lane/" + STEPPR_SLUG}
    nine = {"number": 9, "head": "9" * 40, "ref": "dup-step-c"}
    make_fake_gh(ARCHOPEN_TWO_5, "main", need=["o/r"], others=[five, seven, nine])
    make_fake_gh(ARCHOPEN_TWO_7, "main", need=["o/r"], others=[seven, five, nine])


lazy_fixture([ARCHOPEN_TWO_5, ARCHOPEN_TWO_7], build_archopen_two)


def steppr_create(name, expected, env_path, prompt=LANE_PROMPT, tags=STEPPR_TAGS, carries=(), rule=STEPPR_RULE,
                  prefix="lane-step-dup: ", effort=LANE_EFFORT_FIELD, transcript=None):
    """A create_session the pull request rule judges, over a whole read with no live session on the step. The call is a
    lane start that passes the lane rules, so only this rule decides it (`effort` is the field a case breaks, or none).
    `rule` is the rule a refusal names, and `prefix` leads the case name: the Prior work cases below pass their own.
    `transcript` is the session's records (the empty step-dup read when None). An allow must print nothing."""
    fields = lane_fields(tags, "dup-topic")
    if "prompt" in fields:
        first, _, rest = prompt.partition("\n")
        prompt = first + "\n" + fields["prompt"] + "\n" + rest
    add(prefix + name, expected, rule=None if expected == "allow" else rule, tool=CREATE_SESSION,
        cwd=NOGIT, transcript=transcript or role_path("stepdup-create-empty"), env=ROLE_ENV, silent=expected == "allow",
        carries=carries, env_path=env_path, title="Lane dup-step: do the step", prompt=prompt, effort=effort, model="sonnet",
        source_url=fields.get("source_url", LANE_SOURCE_URL))


def steppr_send(name, expected, env_path, message, carries=(), rule=STEPPR_RULE, prefix="lane-step-dup: ", transcript=None,
                tool=SEND_MESSAGE, target=STEPDUP_NEW):
    """A send_message the pull request rule judges. The target is a lane on the brief's topic, and the transcript holds
    its record, so lane-one-topic passes the brief and only this rule decides it. An allow must print nothing. `rule`,
    `prefix` and `transcript` work as in steppr_create (the empty step-dup read when `transcript` is None). `tool` is the send
    tool; the built-in SendMessage names its target in `to`."""
    add(prefix + name, expected, rule=None if expected == "allow" else rule, tool=tool,
        cwd=NOGIT, transcript=transcript or role_path("stepdup-send-empty"), env=ROLE_ENV, silent=expected == "allow",
        carries=carries, env_path=env_path, message=message, **{"to" if tool == "SendMessage" else "session_id": target})


# Refused: an open lane pull request on the step's slug. The refusal names the pull request.
steppr_create("a create_session tagged cs-step:lane-closes-after-records is refused while an open lane pull request holds the step, and names it",
              "deny", fake_gh_path(ARCHOPEN), carries=STEPPR_PR)
steppr_send("a brief for lane-closes-after-records is refused while an open lane pull request holds the step, and names it",
            "deny", fake_gh_path(ARCHOPEN), STEPPR_BRIEF, carries=STEPPR_PR)
# Refused: the open pull request's head is the lane/<slug> form, which holds the step too.
steppr_create("a create_session tagged cs-step:lane-closes-after-records is refused for an open pull request whose head is lane/lane-closes-after-records, and names it",
              "deny", fake_gh_path(ARCHOPEN_LANE), carries=STEPPR_PR)
# Refused: a brief that says continues the work, with no pull request number, does not pass the exemption.
steppr_create("a create_session whose brief says continues with no number is still refused while an open pull request holds the step",
              "deny", fake_gh_path(ARCHOPEN), prompt=LANE_PROMPT + " It continues the work.", carries=STEPPR_PR)
# Allowed: a brief that says it continues the open pull request passes it.
steppr_create("a create_session whose brief says continues #13 is allowed while the open pull request #13 holds the slug",
              "allow", fake_gh_path(ARCHOPEN), prompt=STEPPR_CONTINUES)
# Allowed: a brief that says it replaces the open pull request passes it.
steppr_create("a create_session whose brief says replaces #13 is allowed while the open pull request #13 holds the slug",
              "allow", fake_gh_path(ARCHOPEN), prompt=STEPPR_REPLACES)
# Allowed: the continues line in a brief sent to a lane passes the same exemption.
steppr_send("a brief whose body says continues #13 is allowed while the open pull request #13 holds the slug",
            "allow", fake_gh_path(ARCHOPEN), STEPPR_BRIEF_CONTINUES)

# Allowed: a closed pull request on the slug holds nothing.
steppr_create("a create_session tagged cs-step:lane-closes-after-records is allowed when the slug's pull request is closed",
              "allow", fake_gh_path(ARCHCLOSED))
# Allowed: a merged pull request on the slug holds nothing.
steppr_create("a create_session tagged cs-step:lane-closes-after-records is allowed when the slug's pull request is merged",
              "allow", fake_gh_path(ARCHMERGED))
# Allowed: an open pull request on another slug does not hold this step.
steppr_create("a create_session tagged cs-step:dup-step-c is allowed while an open pull request holds another slug",
              "allow", fake_gh_path(ARCHOPEN), tags=["cs-build:lane", "cs-step:dup-step-c", "cs-repo:o/r"])

# Refused: a pull request read that cannot run is refused, not allowed through.
steppr_create("a create_session tagged cs-step:lane-closes-after-records is refused when the pull request read cannot run",
              "deny", fake_gh_path(GHBROKEN))
steppr_send("a brief for lane-closes-after-records is refused when the pull request read cannot run",
            "deny", fake_gh_path(GHBROKEN), STEPPR_BRIEF)

# Refused: "a CI job continues #1 of 3" holds the phrase, but #1 is no open pull request of the step. The refusal names #5.
steppr_create("a create_session whose brief says a CI job continues #1 of 3 is refused while open pull request #5 holds the step, and names #5",
              "deny", ARCHOPEN_FIVE, prompt=LANE_PROMPT + " A CI job continues #1 of 3.", carries="#5")
# Refused: an unrelated line says the old doc replaces #2. #2 is no open pull request of the step, so #5 still holds it.
steppr_send("a brief for lane-closes-after-records with an unrelated line that replaces #2 is refused while open pull request #5 holds the step, and names #5",
            "deny", ARCHOPEN_FIVE, STEPPR_BRIEF + "\nThe old doc replaces #2 in the index.", carries="#5")
# Refused: continues #9 names an open pull request, but #9 is open on another step, not on this one.
steppr_create("a create_session whose brief says continues #9 is refused while open pull request #5 holds the step, though #9 is open on another step",
              "deny", ARCHOPEN_FIVE, prompt=LANE_PROMPT + " It continues #9.", carries="#5")
# Allowed: continues #5 and replaces #5 name the open pull request of the step.
steppr_create("a create_session whose brief says continues #5 is allowed while open pull request #5 holds the step",
              "allow", ARCHOPEN_FIVE, prompt=LANE_PROMPT + " It continues #5.")
steppr_create("a create_session whose brief says replaces #5 is allowed while open pull request #5 holds the step",
              "allow", ARCHOPEN_FIVE, prompt=LANE_PROMPT + " It replaces #5.")

# Allowed: a continues #5 names one of two open pull requests on the step, whichever the list reads first.
steppr_create("a create_session whose brief says continues #5 is allowed while open pull requests #5 and #7 hold the step, #5 listed first",
              "allow", ARCHOPEN_TWO_5, prompt=LANE_PROMPT + " It continues #5.")
steppr_create("a create_session whose brief says continues #5 is allowed while open pull requests #5 and #7 hold the step, #7 listed first",
              "allow", ARCHOPEN_TWO_7, prompt=LANE_PROMPT + " It continues #5.")
steppr_send("a brief whose body says continues #5 is allowed while open pull requests #5 and #7 hold the step, #5 listed first",
            "allow", ARCHOPEN_TWO_5, STEPPR_BRIEF + "\n\nThis continues #5.")
steppr_send("a brief whose body says continues #5 is allowed while open pull requests #5 and #7 hold the step, #7 listed first",
            "allow", ARCHOPEN_TWO_7, STEPPR_BRIEF + "\n\nThis continues #5.")
# Refused: continues #9 names no open pull request of the step, since #9 is open on another step. The refusal names one of
# the step's open pull requests, whichever the list reads first. A tuple in carries is any-of.
steppr_create("a create_session whose brief says continues #9 is refused while open pull requests #5 and #7 hold the step, and names one of them",
              "deny", ARCHOPEN_TWO_7, prompt=LANE_PROMPT + " It continues #9.", carries=(("#5", "#7"),))

# ---- Prior work (rule spawn-searches-existing-builds). A lane start or a lane brief names the prior work it searched, on a
# line of its own. The constants and the Agent side are in section 40805. Each case below passes the step rules, since its
# slug has a closed pull request and no open one, so only the Prior work line can refuse it.
steppr_create("a lane start with no Prior work line is refused while the slug's pull request is closed",
              "deny", fake_gh_path(ARCHCLOSED), rule=PW_RULE, prefix="prior-work: ", carries=PW_LINE)
steppr_create("a lane start whose Prior work line is empty is refused while the slug's pull request is closed",
              "deny", fake_gh_path(ARCHCLOSED), prompt=LANE_PROMPT + "\n" + PW_LINE, rule=PW_RULE, prefix="prior-work: ",
              carries=PW_LINE)
steppr_send("a lane brief with no Prior work line is refused while the slug's pull request is closed",
            "deny", fake_gh_path(ARCHCLOSED), STEPPR_BRIEF, rule=PW_RULE, prefix="prior-work: ", carries=PW_LINE)
# A none names the two searches a builder runs, and a lane start or brief with no search in its records is refused.
steppr_create("a lane start whose Prior work line says none found is refused with no search in its transcript while the slug's pull request is closed",
              "deny", fake_gh_path(ARCHCLOSED), prompt=LANE_PROMPT + "\n" + PW_NONE, rule=PW_RULE, prefix="prior-work: ",
              carries=PW_SEARCHES)
steppr_send("a lane brief whose body says Prior work: none found is refused with no search in its transcript while the slug's pull request is closed",
            "deny", fake_gh_path(ARCHCLOSED), STEPPR_BRIEF + "\n" + PW_NONE, rule=PW_RULE, prefix="prior-work: ",
            carries=PW_SEARCHES)

# The same lane start and brief, with both searches in their records: a none for the words is backed.
STEPPR_SEARCHED_CREATE = role_path("stepdup-create-searched")  # the empty step-dup read, then the two searches
STEPPR_SEARCHED_SEND = role_path("stepdup-send-searched")      # the empty step-dup brief read, then the two searches


def write_steppr_searched():
    """Write the two lane fixtures: each step-dup read the lane rules judge, with the searches a none needs and a --prior-work run appended."""
    os.makedirs(ROLE_DIR, exist_ok=True)
    for path, base in ((STEPPR_SEARCHED_CREATE, "stepdup-create-empty"), (STEPPR_SEARCHED_SEND, "stepdup-send-empty")):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(STEPDUP_LINES[base] + PW_SEARCH_LINES + PW_RUN_PRIOR) + "\n")


lazy_fixture([STEPPR_SEARCHED_CREATE, STEPPR_SEARCHED_SEND], write_steppr_searched)
steppr_create("a lane start whose Prior work line says none found for its words is allowed while the slug's pull request is closed, both searches ran and a --prior-work run ran",
              "allow", fake_gh_path(ARCHCLOSED), prompt=LANE_PROMPT + "\n" + PW_NONE_FOR, prefix="prior-work: ",
              transcript=STEPPR_SEARCHED_CREATE)
steppr_send("a lane brief whose body says none found for its words is allowed while the slug's pull request is closed, both searches ran and a --prior-work run ran",
            "allow", fake_gh_path(ARCHCLOSED), STEPPR_BRIEF + "\n" + PW_NONE_FOR, prefix="prior-work: ",
            transcript=STEPPR_SEARCHED_SEND)

# ---- Prior work on the other session sends (ruling own-translator-every-family). The desktop app's send is judged as the
# cloud send. The built-in SendMessage is judged only when its first non-blank line, after an optional Grant line, is the
# lane brief line. The step rules read the desktop send too, on positive evidence only; target-id-in-roster does not.
STEPPR_DESKTOP_SEND = "mcp__ccd_session_mgmt__send_message"
steppr_send("a desktop lane brief with no Prior work line, in a folder with no git repo, is refused", "deny",
            fake_gh_path(ARCHCLOSED), STEPPR_BRIEF, rule=PW_RULE, prefix="prior-work: ", carries=PW_LINE,
            tool=STEPPR_DESKTOP_SEND)
steppr_send("a SendMessage lane brief with no Prior work line is refused", "deny", fake_gh_path(ARCHCLOSED), STEPPR_BRIEF,
            rule=PW_RULE, prefix="prior-work: ", carries=PW_LINE, tool="SendMessage", target="lane-worker")
# The target is in no roster, holds no lease, and its step has an open pull request: the cloud send refuses each of those.
# On the desktop send a target with no record and no repo is an unread source, and target-id-in-roster does not read it.
add("lane-step-dup-pr: a desktop lane brief to a target with no record, in no repo, passes with one stderr line while the "
    "step's pull request is open (ruling own-translator-every-family)", "allow", tool=STEPPR_DESKTOP_SEND, cwd=NOGIT,
    silent=True, transcript=STEPPR_SEARCHED_SEND, env=ROLE_ENV, env_path=fake_gh_path(ARCHOPEN),
    session_id="session_01NotOnAnyRoster9", message=STEPPR_BRIEF + "\n" + PW_NONE_FOR,
    stderr_carries=(("lane-one-topic", "lane-step-dup"),))
steppr_send("a SendMessage lane brief with a backed Prior work line passes", "allow", fake_gh_path(ARCHCLOSED),
            STEPPR_BRIEF + "\n" + PW_NONE_FOR, prefix="prior-work: ", transcript=STEPPR_SEARCHED_SEND, tool="SendMessage",
            target="lane-worker")
steppr_send("a SendMessage whose lane brief line is not its first line is a plain message and passes", "allow",
            fake_gh_path(ARCHCLOSED), "Status: the step is done.\n" + STEPPR_BRIEF, prefix="prior-work: ",
            tool="SendMessage", target="lane-worker")
steppr_send("a lane brief on another server's send_message is allowed: a made-up new send tool is not caught until it joins "
            "the send table", "allow", fake_gh_path(ARCHCLOSED), STEPPR_BRIEF, prefix="prior-work: ",
            tool="mcp__other__send_message")
steppr_send("a lane brief text on send_later is allowed: a check-in is no session send", "allow", fake_gh_path(ARCHCLOSED),
            STEPPR_BRIEF, prefix="prior-work: ", tool="mcp__claude-code-remote__send_later")

# A parenthesised qualifier after n/a, or after a bare none, names nothing in a lane start either: the constants are section
# 40805's, and the lane start is judged by the same parser as a builder spawn.
steppr_create("a lane start whose Prior work line is n/a with a parenthesised qualifier is refused while the slug's pull request is closed",
              "deny", fake_gh_path(ARCHCLOSED), prompt=LANE_PROMPT + "\n" + PW_NA_QUALIFIED, rule=PW_RULE, prefix="prior-work: ",
              carries=PW_LINE)
steppr_create("a lane start whose Prior work line is a bare none with a parenthesised qualifier is refused with no search in its records while the slug's pull request is closed",
              "deny", fake_gh_path(ARCHCLOSED), prompt=LANE_PROMPT + "\n" + PW_BARE_QUALIFIED, rule=PW_RULE, prefix="prior-work: ",
              carries=PW_SEARCHES)

# A brief's target with no tags in its record takes its step and repo from its live step lease, so both pull request
# readings below come from the lease. The holder briefed on its own step passes, though that step's pull request is open. A
# holder of another step is refused under the pull request rule for the step the brief names.
STEPPR_HOLDER = "session_1STEPPRHOLD01"
STEPPR_UNTAGGED = role_path("steppr-untagged-holder")


def write_steppr_untagged():
    """The holder's get_session record, with no tags field."""
    os.makedirs(ROLE_DIR, exist_ok=True)
    with open(STEPPR_UNTAGGED, "w", encoding="utf-8") as handle:
        handle.write("\n".join(role_target_call("t0", None, target=STEPPR_HOLDER, wrapped=True)) + "\n")


lazy_fixture([STEPPR_UNTAGGED], write_steppr_untagged)
STEPPR_OWN_HELD = lt_lease_clone("steppr-own-step", holder=STEPPR_HOLDER, lease=step_lease_name(STEPPR_SLUG), topic="dup-topic")
STEPPR_OTHER_HELD = lt_lease_clone("steppr-other-step", holder=STEPPR_HOLDER, lease=step_lease_name("dup-step-z"),
                                   topic="dup-topic")
for _name, _expected, _cwd in (
        ("a brief to the untagged holder of the step's own lease is allowed while that step's pull request is open",
         "allow", STEPPR_OWN_HELD),
        ("a brief to the untagged holder of another step's lease is refused for the named step's open pull request, read in the lease's repo",
         "deny", STEPPR_OTHER_HELD)):
    add("lane-step-dup: " + _name, _expected, rule=None if _expected == "allow" else STEPPR_RULE, tool=SEND_MESSAGE,
        cwd=_cwd, transcript=STEPPR_UNTAGGED, env=ROLE_ENV, silent=_expected == "allow",
        carries=() if _expected == "allow" else STEPPR_PR, env_path=fake_gh_path(ARCHOPEN) + os.pathsep + GIT_PATH,
        session_id=STEPPR_HOLDER, message=STEPPR_BRIEF)

# The pull request half on the desktop send (ruling own-translator-every-family). The target's live lease on another step
# gives the repo. `continues #13` and the holder of the step's own lease are the controls. A list gh cannot give passes.
for _name, _expected, _cwd, _gh, _message, _stderr in (
        ("a desktop brief is refused while an open pull request holds the step and the target's lease is on another step",
         "deny", STEPPR_OTHER_HELD, ARCHOPEN, STEPPR_BRIEF, ()),
        ("a desktop brief whose body says continues #13 is allowed while the open pull request #13 holds the step",
         "allow", STEPPR_OTHER_HELD, ARCHOPEN, STEPPR_BRIEF_CONTINUES, ()),
        ("a desktop brief to the holder of the step's own lease is allowed while that step's pull request is open",
         "allow", STEPPR_OWN_HELD, ARCHOPEN, STEPPR_BRIEF, ()),
        ("a desktop brief passes with one stderr line when gh cannot give the pull request list",
         "allow", STEPPR_OTHER_HELD, GHBROKEN, STEPPR_BRIEF, (("lane-one-topic", "lane-step-dup"),))):
    add("lane-step-dup: " + _name, _expected, rule=None if _expected == "allow" else STEPPR_RULE,
        tool=STEPPR_DESKTOP_SEND, cwd=_cwd, transcript=STEPPR_UNTAGGED, env=ROLE_ENV, silent=_expected == "allow",
        carries=() if _expected == "allow" else STEPPR_PR, env_path=fake_gh_path(_gh) + os.pathsep + GIT_PATH,
        session_id=STEPPR_HOLDER, message=_message, stderr_carries=_stderr)
