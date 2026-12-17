# section 43894
FAMILY = "pick-cites-ruling"  # a coordinator's pick cites a ruling before it is sent (decision pick-cites-ruling-before-send)

# ---- A coordinator's pick cites a ruling before it is sent. The deterministic half only: a pick with no cite and no
# `no ruling found:` line is refused with no model call. A cited pick passes here. The model judge of a cited pick is not
# revived: each cited pick would cost a model call (decision pick-cites-ruling-before-send).
#
# Scope: the sends hooks/send_text.py reads, which are SendMessage, both send_message tools and `bin/mail send`.
# create_session is outside them and is not judged here.
#
# Identity: the sender is a coordinator when the live coordinator lease of its checkout names its own id (the roster is the
# lease records, own_session.lease_roster_rows; decision lease). The own id is the cse_ env value, read as session_<x>
# (override.remote_session_id), or the desktop app's CLAUDE_CODE_HOST_SESSION_ID, a local_<uuid>. A roster that cannot be
# read, or an own id that cannot be read, passes.
#
# Each DENY row is a send the guard must refuse on this rule, with the remedy that names `no ruling found:`. Each ALLOW
# row is a send it must pass with nothing printed on stdout.

PICK_RULE = "pick-cites-ruling"
PICK_SEND = "mcp__claude-code-remote__send_message"
PICK_DESKTOP = "mcp__ccd_session_mgmt__send_message"
PICK_AGENT = "SendMessage"
# The runner's own environment may hold a desktop host id. Each remote case unsets it, and each local case unsets the remote
# id, so one case's verdict reads one identity source only.
PICK_COORD_ENV = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_" + ROSTER_COORD[len("session_"):],
                  "CLAUDE_CODE_HOST_SESSION_ID": None}  # the roster's coordinator row
PICK_TRIAGE_ENV = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_" + ROSTER_TRIAGE[len("session_"):],
                   "CLAUDE_CODE_HOST_SESSION_ID": None}  # a triage row: no coordinator
PICK_LANE_ENV = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_" + ROSTER_LANE[len("session_"):],
                 "CLAUDE_CODE_HOST_SESSION_ID": None}  # a lane id on no roster row
PICK_MESSAGE = "Pick: route B for the lane."
PICK_PEER = "lane-pick-route"  # a SendMessage peer named by its agent name
PICK_AGENT_ID = "a1b2c3d4e5f6a7b8c"  # an agent's id on the payload: 17 hex characters, the shape the guard reads

# A local coordinator's lease names a `local_<uuid>` id on its local line, and its holder is the bare uuid. The desktop app puts
# that id in CLAUDE_CODE_HOST_SESSION_ID on its CLI, so the env value is the coordinator's own id, and its uncited pick is
# refused like a remote coordinator's.
PICK_LOCAL_COORD = "local_5c1a9e20-7f3b-4d8e-9a61-2b4c8d0e6f13"
PICK_LOCAL_ENV = {"CLAUDE_CODE_HOST_SESSION_ID": PICK_LOCAL_COORD, "CLAUDE_CODE_REMOTE_SESSION_ID": None}
PICK_LOCAL_UNSET_ENV = {"CLAUDE_CODE_HOST_SESSION_ID": None, "CLAUDE_CODE_REMOTE_SESSION_ID": None}  # None unsets the variable
PICK_LOCAL_ROSTER = os.path.join(ROOT, "roster-local-coord")
PICK_LOCAL_HOLDER = PICK_LOCAL_COORD[len("local_"):]  # the lease holder of a desktop session: its bare uuid, the local id on its line
PICK_BODY_FILE = os.path.join(ROOT, "pick-body.txt")  # the --body-file form's message, read against the case's cwd


def build_pick_fixtures():
    roster_repo(PICK_LOCAL_ROSTER, "# Claude settings fixture\n\nThe roster is the lease records, not this file.\n")
    roster_leases(PICK_LOCAL_ROSTER, (("coordinator", PICK_LOCAL_HOLDER, "coordinator", PICK_LOCAL_COORD),
                                      ("batch-runner", ROSTER_RUNNER, "batch runner 10")))  # the runner is the peer's lease
    text = roster_reads(PICK_LOCAL_ROSTER)
    if text is None or PICK_LOCAL_COORD not in text or ROSTER_RUNNER not in text:
        sys.exit("fixture setup failed in build_pick_fixtures: %r does not hold its local coordinator row" % PICK_LOCAL_ROSTER)
    write(PICK_BODY_FILE, PICK_MESSAGE + "\n")


lazy_fixture([PICK_LOCAL_ROSTER, PICK_BODY_FILE], build_pick_fixtures)


def pick_send(name, expected, message, tool=PICK_SEND, env=PICK_COORD_ENV, cwd=ROSTER_REPO, stderr_carries=(), **extra):
    """A send_message or SendMessage the rule judges. A send_message tool names its peer in session_id, SendMessage in `to`.
    `extra` adds to the call's payload, such as agent_id. `stderr_carries` names what an allow must print on stderr."""
    peer = {"to": PICK_PEER} if tool == PICK_AGENT else {"session_id": ROSTER_RUNNER}
    if expected == "deny":
        add(name, "deny", rule=PICK_RULE, carries=("no ruling found",), tool=tool, cwd=cwd, env=env, message=message,
            **dict(peer, **extra))
    else:
        add(name, "allow", tool=tool, cwd=cwd, env=env, silent=True, stderr_carries=stderr_carries, message=message,
            **dict(peer, **extra))


def pick_mail(name, expected, command, env=PICK_COORD_ENV, cwd=ROSTER_REPO, stderr_carries=()):
    """A Bash call that runs `bin/mail send`, judged by its message body (hooks/send_text.py). `stderr_carries` names what an
    allow must print on stderr."""
    if expected == "deny":
        add(name, "deny", rule=PICK_RULE, carries=("no ruling found",), tool="Bash", cwd=cwd, env=env, command=command)
    else:
        add(name, "allow", tool="Bash", cwd=cwd, env=env, silent=True, stderr_carries=stderr_carries, command=command)


HEREDOC = "bin/mail send --to " + PICK_PEER + " <<'EOF'\n%s\nEOF"
PIPED = 'echo "%s" | bin/mail send --to ' + PICK_PEER
HERE_STRING = 'bin/mail send --to ' + PICK_PEER + ' <<< "%s"'
# A Bash command reads a backslash as an escape (the reader lexes the command as Git Bash does), so a Windows path goes in with
# forward slashes: `C:/...` is absolute on Windows and reads whole, where `C:\...` reads as a relative path that is not there.
BODY_FILE = "bin/mail send --to " + PICK_PEER + " --body-file " + slash(PICK_BODY_FILE)
UNREADABLE_BODY = ('echo "' + PICK_MESSAGE + '" > pick-written.txt && bin/mail send --to ' + PICK_PEER
                   + " --body-file pick-written.txt")  # the command writes its own body file, so the reader cannot read it

# ---- Refused: a pick with no cite and no `no ruling found:` line. No model call is made.
pick_send("pick-cites-ruling: a send_message pick with no cite is refused", "deny", PICK_MESSAGE)
pick_send("pick-cites-ruling: the desktop send tool with a pick and no cite is refused", "deny",
          "I pick route B for the lane.", tool=PICK_DESKTOP)
pick_send("pick-cites-ruling: a SendMessage Pick: line with no cite is refused", "deny", PICK_MESSAGE, tool=PICK_AGENT)
pick_send("pick-cites-ruling: a SendMessage Our pick: line with no cite is refused", "deny",
          "Our pick: route B for the lane.", tool=PICK_AGENT)
pick_send("pick-cites-ruling: a SendMessage Recommended pick: line with no cite is refused", "deny",
          "Recommended pick: route B for the lane.", tool=PICK_AGENT)
pick_mail("pick-cites-ruling: a heredoc mail send with a bare hold and no cite is not a pick", "allow",
          HEREDOC % "Hold the lane until the CI passes.")
pick_mail("pick-cites-ruling: a piped mail send with a pick and no cite is refused", "deny", PIPED % PICK_MESSAGE)
pick_mail("pick-cites-ruling: a here-string mail send with a pick and no cite is refused", "deny", HERE_STRING % PICK_MESSAGE)
pick_mail("pick-cites-ruling: a mail send --body-file with a pick and no cite is refused", "deny", BODY_FILE)
pick_send("pick-cites-ruling: a no ruling found: line with no words after its colon is no cite", "deny",
          PICK_MESSAGE + "\nno ruling found:")
pick_send("pick-cites-ruling: a bare item number is no cite", "deny", "Pick: route B, per item 644.")
pick_send("pick-cites-ruling: a bare R-number after route is no cite", "deny", "Pick: route R2 for the lane.")
pick_send("pick-cites-ruling: a cite on a second pick does not clear the first pick", "deny", "Pick: A. Pick: B, per R51.")
pick_send("pick-cites-ruling: an uncited second pick after a cite on the first is refused", "deny",
          "Pick: A. Per R51. Pick: B.")
pick_send("pick-cites-ruling: a Decision: marker with a slug and no cite is refused on a SendMessage", "deny",
          "Decision: route-b", tool=PICK_AGENT)

# ---- Passed: a pick that cites a ruling, or says `no ruling found:` with its search.
pick_send("pick-cites-ruling: a pick that cites a plan R-number passes", "allow", "Pick: route B, per R51.")
pick_send("pick-cites-ruling: a pick that cites a decision passes", "allow",
          "I pick route B, per decision pick-cites-ruling-before-send.")
pick_send("pick-cites-ruling: a decision: slug cite with its colon passes", "allow",
          "Pick: route B, decision: pick-cites-ruling-before-send.")
pick_send("pick-cites-ruling: a hold that cites a step passes", "allow", "Hold the lane, per step pick-ack-past-ruling.")
pick_send("pick-cites-ruling: a pick that cites a page item with its letter after a space passes", "allow",
          "Pick: route B, per page item 644 b.")
pick_send("pick-cites-ruling: a cite in the sentence after a pick clears that pick", "allow", "Pick: B. Per R51.")
# A cite before the first pick clears that pick. The base passes this row, so its red is the mutant that drops that clearing.
pick_send("pick-cites-ruling: a cite before the first pick clears that pick", "allow", "Per R51. Pick: B.")
pick_send("pick-cites-ruling: a no ruling found: line that names its search passes", "allow",
          PICK_MESSAGE + " no ruling found: searched the decisions and R1 to R60 for pick.")
pick_send("pick-cites-ruling: a SendMessage pick that cites a plan R-number passes", "allow",
          "Pick: route B, per R51.", tool=PICK_AGENT)
pick_mail("pick-cites-ruling: a heredoc mail send that cites a plan R-number passes", "allow",
          HEREDOC % "Pick: route B, per R51.")
# A body file the same command writes is no body the reader can give (hooks/send_text.py body_unreadable). The send passes, and
# the one stderr line says the body was not read; the uncited pick in the file is never judged.
pick_mail("pick-cites-ruling: a mail send whose body file the same command writes passes with one stderr line", "allow",
          UNREADABLE_BODY, stderr_carries=("pick-cites-ruling check failed open", "body could not be read"))
pick_send("pick-cites-ruling: a pick that cites a ruling by its own-slug passes", "allow",
          "Pick: B, per ruling own-everyone-merges.")
pick_send("pick-cites-ruling: a plan cite after a hyphenated word, per restart-plan R51, passes", "allow",
          "Pick: B, per restart-plan R51.")
pick_send("pick-cites-ruling: a ruling id in brackets, ruling (own-x), passes", "allow", "Pick: B, ruling (own-x).")
pick_send("pick-cites-ruling: a pick that cites a record path passes", "allow",
          "Pick: B, per docs/decisions/lease.md.")
pick_send("pick-cites-ruling: each of two picks with its own cite passes", "allow",
          "Pick: A, per R51. Pick: B, per R52.")
pick_send("pick-cites-ruling: a cite after reason lines in the same paragraph clears the pick", "allow",
          "Pick: B\nBecause the lane is red.\nPer R51.")
pick_send("pick-cites-ruling: a Decision: marker with its own cite passes on a SendMessage", "allow",
          "Decision: route-b, per R51.", tool=PICK_AGENT)

# ---- Passed: a message that states no pick. The word list has chatter exceptions (decision pick-cites-ruling-before-send).
pick_send("pick-cites-ruling: holding up and on hold are chatter, not a pick", "allow",
          "The CI is holding up the merge, and the lane is on hold.")
pick_send("pick-cites-ruling: pick up, holding company and hold on are chatter, not a pick", "allow",
          "Pick up the lane work after the holding company review; hold on.")
pick_send("pick-cites-ruling: a hyphenated step id and held up are chatter, not a pick", "allow",
          "The pick-ack-past-ruling step is held up by CI.")
pick_send("pick-cites-ruling: a PR held by a red main is chatter, not a pick", "allow",
          "PR 4601 is held by the red main; the lane waits.")
pick_send("pick-cites-ruling: the picks page as a noun is chatter, not a pick", "allow", "The picks page lists five items.")
pick_send("pick-cites-ruling: a SendMessage hold with no marker is no pick", "allow",
          "Hold the lane until the CI passes.", tool=PICK_AGENT)
pick_send("pick-cites-ruling: an agent's pick passes: its call carries agent_id", "allow", PICK_MESSAGE,
          tool=PICK_AGENT, agent_id=PICK_AGENT_ID)

# ---- Passed: a bare noun or a question with the word pick states no pick. The scope judges a labeled pick (`Pick:`) or a
# first-person one, not a noun, a question or an imperative with no label.
pick_send("pick-cites-ruling: No pick is needed passes as a bare noun", "allow", "No pick is needed.")
pick_send("pick-cites-ruling: a question with the word pick passes", "allow", "What is your pick?")
pick_send("pick-cites-ruling: The pick list is empty passes as a noun", "allow", "The pick list is empty.")
pick_send("pick-cites-ruling: It does not match pick 9 passes as a noun phrase", "allow", "It does not match pick 9.")
pick_send("pick-cites-ruling: an unlabeled imperative Pick the next item passes", "allow",
          "Pick the next item from the queue.")

# ---- Passed: a conditional or phrasal use of pick states no pick. An `if` clause that names a pick is a condition, `the pick
# is` is about the owner's choice, and `picked it up` is the phrasal verb `pick up` in the past tense.
pick_send("pick-cites-ruling: a conditional If we pick is no pick", "allow", "If we pick B, the lane waits for the mailbox.")
pick_send("pick-cites-ruling: a conditional If I pick after a list is no pick", "allow",
          "Options: A or B. If I pick B, lane 3 waits.")
pick_send("pick-cites-ruling: the pick is up to the owner is no pick", "allow", "The pick is up to the owner.")
pick_send("pick-cites-ruling: I picked it up is the phrasal verb, no pick", "allow", "Lane 2 is done; I picked it up at 9.")

# ---- Pinned: the forms the word list judges today. The scope keeps each one: a clock-time hold is no pick, a labeled
# Hold: is a pick, and a first-person my pick, re-pick or picked is a pick.
pick_send("pick-cites-ruling: pinned-pick: hold the call at a clock time is no pick", "allow", "Hold the call at 3pm.")
pick_send("pick-cites-ruling: pinned-pick: a first-person my pick is refused with no cite", "deny",
          "My pick is route B for the lane.")
pick_send("pick-cites-ruling: pinned-pick: a first-person re-pick is refused with no cite", "deny",
          "I re-pick route B for the lane.")
pick_send("pick-cites-ruling: pinned-pick: a first-person picked is refused with no cite", "deny",
          "I picked route B for the lane.")
pick_send("pick-cites-ruling: pinned-pick: a labeled Hold: line is refused with no cite", "deny",
          "Hold: the lane waits for CI.")

# ---- Passed: the sender is not a coordinator, or its roster is not readable.
pick_send("pick-cites-ruling: a triage session's pick is not judged", "allow", PICK_MESSAGE, env=PICK_TRIAGE_ENV)
pick_send("pick-cites-ruling: a sender on no roster row is not judged", "allow", PICK_MESSAGE, env=PICK_LANE_ENV)
pick_send("pick-cites-ruling: an unreadable roster fails open: the pick passes", "allow", PICK_MESSAGE,
          cwd=ROSTER_UNREADABLE, stderr_carries="pick-cites-ruling check failed open")
# An empty roster is readable: the lease refs answer, and no live lease is among them, so the sender is no coordinator.
# The target-id guard refuses a session id on an empty roster, so this row sends to an agent name.
# The SendMessage Pick: row in the deny section refuses the same message on ROSTER_REPO, so this row is that refusal's
# green control.
pick_send("pick-cites-ruling: a readable empty roster with no live coordinator passes an uncited pick", "allow",
          PICK_MESSAGE, tool=PICK_AGENT, cwd=ROSTER_EMPTY)
pick_send("pick-cites-ruling: a cwd with no git fails open: the pick passes", "allow", PICK_MESSAGE, cwd=NOGIT)
# An echo that quotes `mail send` runs no send (hooks/send_text.py reads a command that runs the mail script).
pick_mail("pick-cites-ruling: an echo that quotes mail send is not a send", "allow",
          'echo "Pick: route B for the lane. Then run mail send to ' + PICK_PEER + '."')

# ---- A local coordinator: its own id is the host id, so its uncited pick is refused on a send and on a mail send.
pick_send("pick-cites-ruling: a local coordinator's uncited pick is refused by its host id", "deny", PICK_MESSAGE,
          cwd=PICK_LOCAL_ROSTER, env=PICK_LOCAL_ENV)
pick_mail("pick-cites-ruling: a local coordinator's uncited mail send is refused by its host id", "deny",
          HEREDOC % PICK_MESSAGE, env=PICK_LOCAL_ENV, cwd=PICK_LOCAL_ROSTER)
# The green control: the same pick with no host id set passes, so the refusal above is the host id's doing.
pick_send("pick-cites-ruling: a local coordinator's pick passes when no host id is set", "allow", PICK_MESSAGE,
          cwd=PICK_LOCAL_ROSTER, env=PICK_LOCAL_UNSET_ENV)
