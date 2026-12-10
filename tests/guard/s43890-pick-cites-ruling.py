# section 43890
FAMILY = "pick-cites-ruling"  # a coordinator's pick cites a ruling before it is sent (decision pick-cites-ruling-before-send)

# ---- A coordinator's pick cites a ruling before it is sent. The deterministic half only: a pick with no cite and no
# `no ruling found:` line is refused with no model call. A cited pick passes here. The model judge of a cited pick is not
# revived: each cited pick would cost a model call (decision pick-cites-ruling-before-send).
#
# Scope: the sends hooks/send_text.py reads, which are SendMessage, both send_message tools and `bin/mail send`.
# create_session is outside them and is not judged here.
#
# Identity: the sender is a coordinator when a Standing sessions row of the roadmap
# record (own_session.roster_rows) names its own id with role Coordinator. The own id is the cse_ env value, read as
# session_<x> (override.remote_session_id). A roster that cannot be read, or an own id that cannot be read, passes.
#
# Each DENY row is a send the guard must refuse on this rule, with the remedy that names `no ruling found:`. Each ALLOW
# row is a send it must pass with nothing printed on stdout.

PICK_RULE = "pick-cites-ruling"
PICK_SEND = "mcp__claude-code-remote__send_message"
PICK_DESKTOP = "mcp__ccd_session_mgmt__send_message"
PICK_AGENT = "SendMessage"
PICK_COORD_ENV = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_" + ROSTER_COORD[len("session_"):]}  # the roster's coordinator row
PICK_TRIAGE_ENV = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_" + ROSTER_TRIAGE[len("session_"):]}  # a triage row: no coordinator
PICK_LANE_ENV = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_" + ROSTER_LANE[len("session_"):]}  # a lane id on no roster row
PICK_MESSAGE = "Pick: route B for the lane."
PICK_PEER = "lane-pick-route"  # a SendMessage peer named by its agent name

# A local coordinator's roster row names a `local_<uuid>` id, which no env value carries. Its own id cannot be read, so
# its pick passes: a known gap, pinned by the last case.
PICK_LOCAL_COORD = "local_5c1a9e20-7f3b-4d8e-9a61-2b4c8d0e6f13"
PICK_LOCAL_ROSTER = os.path.join(ROOT, "roster-local-coord")
PICK_LOCAL_ROW = ('- Coordinator (starts every other session, holds lane state, talks with the owner): '
                  '"coordinator", %s, since 2026-12-10 09:00 CST.' % PICK_LOCAL_COORD)
PICK_BODY_FILE = os.path.join(ROOT, "pick-body.txt")  # the --body-file form's message, read against the case's cwd


def build_pick_fixtures():
    roster_repo(PICK_LOCAL_ROSTER, roster_claude_md([PICK_LOCAL_ROW, ROSTER_ROW_RUNNER]))  # the runner is the peer's row
    text = roster_reads(PICK_LOCAL_ROSTER)
    if text is None or PICK_LOCAL_COORD not in text or ROSTER_RUNNER not in text:
        sys.exit("fixture setup failed in build_pick_fixtures: %r does not hold its local coordinator row" % PICK_LOCAL_ROSTER)
    write(PICK_BODY_FILE, PICK_MESSAGE + "\n")


lazy_fixture([PICK_LOCAL_ROSTER, PICK_BODY_FILE], build_pick_fixtures)


def pick_send(name, expected, message, tool=PICK_SEND, env=PICK_COORD_ENV, cwd=ROSTER_REPO):
    """A send_message or SendMessage the rule judges. A send_message tool names its peer in session_id, SendMessage in `to`."""
    peer = {"to": PICK_PEER} if tool == PICK_AGENT else {"session_id": ROSTER_RUNNER}
    if expected == "deny":
        add(name, "deny", rule=PICK_RULE, carries=("no ruling found",), tool=tool, cwd=cwd, env=env, message=message, **peer)
    else:
        add(name, "allow", tool=tool, cwd=cwd, env=env, silent=True, message=message, **peer)


def pick_mail(name, expected, command, env=PICK_COORD_ENV, cwd=ROSTER_REPO):
    """A Bash call that runs `bin/mail send`, judged by its message body (hooks/send_text.py)."""
    if expected == "deny":
        add(name, "deny", rule=PICK_RULE, carries=("no ruling found",), tool="Bash", cwd=cwd, env=env, command=command)
    else:
        add(name, "allow", tool="Bash", cwd=cwd, env=env, silent=True, command=command)


HEREDOC = "bin/mail send --to " + PICK_PEER + " <<'EOF'\n%s\nEOF"
PIPED = 'echo "%s" | bin/mail send --to ' + PICK_PEER
HERE_STRING = 'bin/mail send --to ' + PICK_PEER + ' <<< "%s"'
BODY_FILE = "bin/mail send --to " + PICK_PEER + " --body-file " + PICK_BODY_FILE

# ---- Refused: a pick with no cite and no `no ruling found:` line. No model call is made.
pick_send("pick-cites-ruling: a send_message pick with no cite is refused", "deny", PICK_MESSAGE)
pick_send("pick-cites-ruling: the desktop send tool with a pick and no cite is refused", "deny",
          "I pick route B for the lane.", tool=PICK_DESKTOP)
pick_send("pick-cites-ruling: a SendMessage Pick: line with no cite is refused", "deny", PICK_MESSAGE, tool=PICK_AGENT)
pick_mail("pick-cites-ruling: a heredoc mail send that holds a hold with no cite is refused", "deny",
          HEREDOC % "Hold the lane until the CI passes.")
pick_mail("pick-cites-ruling: a piped mail send with a pick and no cite is refused", "deny", PIPED % PICK_MESSAGE)
pick_mail("pick-cites-ruling: a here-string mail send with a pick and no cite is refused", "deny", HERE_STRING % PICK_MESSAGE)
pick_mail("pick-cites-ruling: a mail send --body-file with a pick and no cite is refused", "deny", BODY_FILE)
pick_send("pick-cites-ruling: a no ruling found: line with no words after its colon is no cite", "deny",
          PICK_MESSAGE + "\nno ruling found:")
pick_send("pick-cites-ruling: a bare item number is no cite", "deny", "Pick: route B, per item 644.")

# ---- Passed: a pick that cites a ruling, or says `no ruling found:` with its search.
pick_send("pick-cites-ruling: a pick that cites a plan R-number passes", "allow", "Pick: route B, per R51.")
pick_send("pick-cites-ruling: a pick that cites a decision passes", "allow",
          "I pick route B, per decision pick-cites-ruling-before-send.")
pick_send("pick-cites-ruling: a hold that cites a step passes", "allow", "Hold the lane, per step pick-ack-past-ruling.")
pick_send("pick-cites-ruling: a pick that cites a page item with its letter after a space passes", "allow",
          "Pick: route B, per page item 644 b.")
pick_send("pick-cites-ruling: a no ruling found: line that names its search passes", "allow",
          PICK_MESSAGE + " no ruling found: searched the decisions and R1 to R60 for pick.")
pick_send("pick-cites-ruling: a SendMessage pick that cites a plan R-number passes", "allow",
          "Pick: route B, per R51.", tool=PICK_AGENT)
pick_mail("pick-cites-ruling: a heredoc mail send that cites a plan R-number passes", "allow",
          HEREDOC % "Pick: route B, per R51.")

# ---- Passed: a message that states no pick. The word list has chatter exceptions (decision pick-cites-ruling-before-send).
pick_send("pick-cites-ruling: holding up and on hold are chatter, not a pick", "allow",
          "The CI is holding up the merge, and the lane is on hold.")
pick_send("pick-cites-ruling: pick up, holding company and hold on are chatter, not a pick", "allow",
          "Pick up the lane work after the holding company review; hold on.")
pick_send("pick-cites-ruling: a hyphenated step id and held up are chatter, not a pick", "allow",
          "The pick-ack-past-ruling step is held up by CI.")
pick_send("pick-cites-ruling: a SendMessage hold with no marker is no pick", "allow",
          "Hold the lane until the CI passes.", tool=PICK_AGENT)

# ---- Passed: the sender is not a coordinator, or its roster is not readable.
pick_send("pick-cites-ruling: a triage session's pick is not judged", "allow", PICK_MESSAGE, env=PICK_TRIAGE_ENV)
pick_send("pick-cites-ruling: a sender on no roster row is not judged", "allow", PICK_MESSAGE, env=PICK_LANE_ENV)
pick_send("pick-cites-ruling: an unreadable roster fails open: the pick passes", "allow", PICK_MESSAGE,
          cwd=ROSTER_UNREADABLE)
pick_send("pick-cites-ruling: a cwd with no git fails open: the pick passes", "allow", PICK_MESSAGE, cwd=NOGIT)
# An echo that quotes `mail send` runs no send (hooks/send_text.py reads a command that runs the mail script).
pick_mail("pick-cites-ruling: an echo that quotes mail send is not a send", "allow",
          'echo "Pick: route B for the lane. Then run mail send to ' + PICK_PEER + '."')

# Known gap: a local coordinator's own id cannot be read, so its uncited pick passes.
add("pick-cites-ruling: KNOWN GAP a local coordinator whose own id cannot be read fails open: the pick passes", "allow",
    tool=PICK_SEND, cwd=PICK_LOCAL_ROSTER, env=None, session=PICK_LOCAL_COORD, silent=True,
    session_id=ROSTER_RUNNER, message=PICK_MESSAGE)
