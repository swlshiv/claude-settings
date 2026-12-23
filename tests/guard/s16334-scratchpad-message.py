# section 16334
FAMILY = "scratchpad-message"
#
# `scratchpad-commit-msg-owner`. An agent's `git commit -F <file>` is refused when the file sits in ANY
# session's scratchpad. The agents of a session share that folder, so the file may hold another agent's
# message, and the commit would carry it. The rule reads the path only. The session id does not decide
# it, and a link is judged by the file it resolves to. An orchestrator's call (no agent_id) and the other
# ways to pass a message stay allowed.

SCRATCH_RULE = "scratchpad-commit-msg-owner"  # the rule id the refusal prints: the lane slug
SCRATCH_REMEDY = ("-F -",)                    # the refusal names the heredoc form as a way to pass a message
SCRATCH_AGENT = "9f3c1a7e5b2d4c8f6"           # an agent's id on its payload


def scratch_refuse(name, command, cwd=NOGIT, session=FAKE_SESSION, agent_id=SCRATCH_AGENT,
                   rule=SCRATCH_RULE, carries=SCRATCH_REMEDY):
    """One case: an agent's commit is refused. By default the refusal is the scratchpad rule, and its remedy
    names `-F -`. `rule=None` and `carries=()` pin only the refusal, whichever rule gives it."""
    sh(name, command, "deny", rule, carries=carries, cwd=cwd, session=session, agent_id=agent_id)


def scratch_allow(name, command, cwd=NOGIT, session=FAKE_SESSION, agent_id=SCRATCH_AGENT):
    """One case: the call is allowed. Its only difference from a deny case is the one variable named."""
    sh(name, command, "allow", cwd=cwd, session=session, agent_id=agent_id)


SCRATCH_CMD = VCS + " commit -F " + slash(SCRATCH_MSG)
# Another session's message file under the scratchpad base (s00442 SCRATCH_BASE), written the first time a case names it.
SCRATCH_BASE_OTHER_MSG = os.path.join(SCRATCH_BASE, "msg-proj", OTHER_SESSION, "scratchpad", "probe", "commit_msg.txt")


def _build_scratch_base_msg():
    write(SCRATCH_BASE_OTHER_MSG, "title\n\nthe message of another session, under the scratchpad base\n")


lazy_fixture([SCRATCH_BASE_OTHER_MSG], _build_scratch_base_msg)
# Each flag form reaches its own branch of message_sources: the long form, the value after the flag,
# the glued value, a cluster of short flags, and the amend act.
scratch_refuse("scratchpad-message: an agent's commit -F of a scratchpad file is refused", SCRATCH_CMD)
scratch_refuse("scratchpad-message: an agent's commit --file= of a scratchpad file is refused",
             VCS + " commit --file=" + slash(SCRATCH_MSG))
scratch_refuse("scratchpad-message: an agent's commit --file of a scratchpad file is refused",
             VCS + " commit --file " + slash(SCRATCH_MSG))
scratch_refuse("scratchpad-message: an agent's commit -F<file> glued of a scratchpad file is refused",
             VCS + " commit -F" + slash(SCRATCH_MSG))
scratch_refuse("scratchpad-message: an agent's commit -aF <file> cluster of a scratchpad file is refused",
             VCS + " commit -aF " + slash(SCRATCH_MSG))
scratch_refuse("scratchpad-message: an agent's commit --amend -F of a scratchpad file is refused",
             VCS + " commit --amend -F " + slash(SCRATCH_MSG))
# A relative path resolves against the call's cwd, which here is the scratchpad folder itself.
scratch_refuse("scratchpad-message: an agent's relative -F from inside its scratchpad is refused",
             VCS + " commit -F commit_msg.txt", cwd=os.path.dirname(SCRATCH_MSG))
# The file is judged by its path, so an empty file, another session's file and a call with no
# session id are all refused alike.
scratch_refuse("scratchpad-message: an agent's commit -F of an empty scratchpad file is refused",
             VCS + " commit -F " + slash(SCRATCH_EMPTY))
scratch_refuse("scratchpad-message: an agent's commit -F of another session's scratchpad file is refused",
             VCS + " commit -F " + slash(SCRATCH_OTHER_MSG))
# The scratchpad base (s00442 SCRATCH_BASE): another session's file under it is refused the same way. The caller
# asks whether the file sits in any session's scratchpad, so the base's own folder layout must name it.
sh("scratchpad-message: an agent's commit -F of another session's file under the scratchpad base is refused",
   VCS + " commit -F " + slash(SCRATCH_BASE_OTHER_MSG), "deny", SCRATCH_RULE, carries=SCRATCH_REMEDY,
   cwd=NOGIT, session=FAKE_SESSION, agent_id=SCRATCH_AGENT, env=SCRATCH_BASE_ENV)
scratch_refuse("scratchpad-message: an agent's commit -F of a scratchpad file with no session id is refused",
             SCRATCH_CMD, session=None)
# A scanner reads the commit after a comment opener in a string, a multi-line string, or a lone quote.
scratch_refuse("scratchpad-message: a comment opener in a string does not hide the -F scratchpad commit",
             'echo "# not a comment" && ' + SCRATCH_CMD)
scratch_refuse("scratchpad-message: a comment opener in a multi-line string does not hide the -F scratchpad commit",
             'echo "first\n# second"\n' + SCRATCH_CMD)
scratch_refuse("scratchpad-message: a lone quote in text does not hide the -F scratchpad commit",
             LONE_PAIR + SCRATCH_CMD)
if LINKS_MADE:
    scratch_refuse("scratchpad-message: an agent's commit -F of a link outside its scratchpad, into it, is refused",
                 VCS + " commit -F " + slash(SCRATCH_LINK_IN))
else:
    skip_case("scratchpad-message: an agent's commit -F of a link into its scratchpad is refused", NO_LINK_HERE)

# The controls. Each differs from a deny above by the one variable its name gives.
scratch_allow("scratchpad-message: an orchestrator's commit -F of the same scratchpad file is allowed",
              SCRATCH_CMD, agent_id=None)
scratch_allow("scratchpad-message: an agent's commit -F - with a heredoc is allowed",
              VCS + " commit -F - <<'EOF'\ntitle\n\nclean body\nEOF")
scratch_allow("scratchpad-message: an agent's heredoc body that names a scratchpad path is allowed",
              VCS + " commit -F - <<'EOF'\ntitle\n\nsee " + slash(SCRATCH_MSG) + "\nEOF")
scratch_allow("scratchpad-message: an agent's commit -m is allowed", VCS + ' commit -m "title"')
scratch_allow("scratchpad-message: an agent's commit -F of a file outside every scratchpad is allowed",
              VCS + " commit -F " + slash(MSG_NOGIT))
scratch_allow("scratchpad-message: a commit named in a shell comment runs no commit and is allowed",
              "echo x # " + SCRATCH_CMD)
scratch_allow("scratchpad-message: an agent's gh pr create --body-file of a scratchpad file is not this rule",
              "gh pr create --draft --title t --body-file " + slash(SCRATCH_MSG))
if LINKS_MADE:
    scratch_allow("scratchpad-message: an agent's commit -F of a link in its scratchpad, out to a file, is allowed",
                  VCS + " commit -F " + slash(SCRATCH_LINK_OUT))
else:
    skip_case("scratchpad-message: an agent's commit -F of a link out of its scratchpad is allowed", NO_LINK_HERE)

# The directory the commit runs in is set in the same command: by a variable, by pushd, or by git's own
# -C. Each form must still deny, judged from the directory the command really runs in.
# The variable binds the long-name form of the folder. A value holding `~` is no literal to the guard's
# _rm_literal, so `$S` would stay unexpanded, cite-by-id would refuse the file as unread, and this case
# would test a different rule on a Windows temp folder named with its 8.3 short name.
SCRATCH_DIR = slash(long_name(os.path.dirname(SCRATCH_MSG)))
if "~" in SCRATCH_DIR:   # no long name on this host: the case would test cite-by-id, so it does not run here
    skip_case("scratchpad-message: an agent's commit -F through a variable set in the same command is refused",
              "the temp folder holds ~ and has no long name here, so the variable case would test cite-by-id")
else:
    scratch_refuse("scratchpad-message: an agent's commit -F through a variable set in the same command is refused",
                 "S=" + SCRATCH_DIR + "; " + VCS + " commit -F $S/commit_msg.txt")
# A variable whose value holds `~` is no literal to the guard, so the file it names is unread and the call is
# refused by cite-by-id, the rule that reads the unreadable message file. The file is clean and sits outside every
# scratchpad.
scratch_refuse("scratchpad-message: an agent's commit -F through a variable holding ~ is refused by cite-by-id",
             "S=" + slash(TILDE_DIR) + "; " + VCS + " commit -F $S/commit_msg.txt", rule="cite-by-id", carries=())
scratch_refuse("scratchpad-message: an agent's commit -F after pushd into its scratchpad is refused",
             "pushd " + SCRATCH_DIR + " && " + VCS + " commit -F commit_msg.txt")
scratch_refuse("scratchpad-message: an agent's commit -C . -F after cd into its scratchpad is refused",
             "cd " + SCRATCH_DIR + " && " + VCS + " -C . commit -F commit_msg.txt")
# The control for the pushd form: the same directory move, to a folder outside every scratchpad, allows.
scratch_allow("scratchpad-message: an agent's commit -F of a relative file after pushd outside every scratchpad is allowed",
              "pushd " + slash(NOGIT) + " && " + VCS + " commit -F msg_nogit.txt")
# The message from stdin (`-F -`, `-F-`, `--file=-`, `-F /dev/stdin`). The file that feeds stdin is the
# message file, so it is judged as `-F <file>` judges it: by a redirect, a pipe from `cat`, or a
# substitution that an unquoted heredoc or a here-string runs.
SCRATCH_FED = slash(SCRATCH_MSG)
CLEAN_FED = slash(MSG_NOGIT)
for _name, _command in (
    # each spelling of stdin
    ("a redirect into -F -", STDIN + " < " + SCRATCH_FED),
    ("a redirect into -F-", VCS + " commit -F- < " + SCRATCH_FED),
    ("a redirect into --file=-", VCS + " commit --file=- < " + SCRATCH_FED),
    ("a redirect into -F /dev/stdin", VCS + " commit -F /dev/stdin < " + SCRATCH_FED),
    # each spelling of the redirect
    ("a glued redirect <file", STDIN + " <" + SCRATCH_FED),
    ("a redirect 0< file", STDIN + " 0< " + SCRATCH_FED),
    ("a redirect placed before the command", "< " + SCRATCH_FED + " " + STDIN),
    ("the last of two stdin redirects", STDIN + " < " + CLEAN_FED + " < " + SCRATCH_FED),
    # a pipe from cat
    ("a cat pipe", "cat " + SCRATCH_FED + " | " + STDIN),
    ("a cat < file pipe", "cat < " + SCRATCH_FED + " | " + STDIN),
    ("a cat |& pipe", "cat " + SCRATCH_FED + " |& " + STDIN),
    ("the second file of a cat pipe", "cat " + CLEAN_FED + " " + SCRATCH_FED + " | " + STDIN),
    ("a cat pipe through a filter", "cat " + SCRATCH_FED + " | sed s/a/b/ | " + STDIN),
    # a substitution that runs
    ("a $(cat file) in an unquoted heredoc", STDIN + " <<EOF\n$(cat " + SCRATCH_FED + ")\nEOF"),
    ("a $(< file) in an unquoted heredoc", STDIN + " <<EOF\n$(< " + SCRATCH_FED + ")\nEOF"),
    ("a $(cat file) in a here-string", STDIN + ' <<< "$(cat ' + SCRATCH_FED + ')"'),
    ("a $(< file) in a here-string", STDIN + ' <<< "$(< ' + SCRATCH_FED + ')"'),
    # a comment opener in a string, a multi-line string and a lone quote do not hide the redirect
    ("a redirect after a comment opener in a string",
     'echo "# not a comment" && ' + STDIN + " < " + SCRATCH_FED),
    ("a redirect after a comment opener in a multi-line string",
     'echo "first\n# second"\n' + STDIN + " < " + SCRATCH_FED),
    ("a redirect after a lone quote in text", LONE_PAIR + STDIN + " < " + SCRATCH_FED),
):
    scratch_refuse("scratchpad-message: an agent's stdin message of a scratchpad file, " + _name + ", is refused",
                   _command)

for _name, _command in (
    ("a clean file by redirect", STDIN + " < " + CLEAN_FED),
    ("a clean file by pipe", "cat " + CLEAN_FED + " | " + STDIN),
    ("a clean file by pipe through a filter", "cat " + CLEAN_FED + " | sed s/a/b/ | " + STDIN),
    ("a clean redirect after a scratchpad one", STDIN + " < " + SCRATCH_FED + " < " + CLEAN_FED),
    ("a redirect with -m, which reads no stdin", VCS + " commit -m x < " + SCRATCH_FED),
    ("a quoted heredoc whose body names $(cat file)",
     STDIN + " <<'EOF'\ntitle\n\nran $(cat " + SCRATCH_FED + ")\nEOF"),
    ("an unrelated pipe before a heredoc commit",
     "cat " + SCRATCH_FED + " | grep x; " + STDIN + " <<'EOF'\ntitle\nEOF"),
    ("a printf of the path piped in", "printf 'see " + SCRATCH_FED + "' | " + STDIN),
    ("a generator's output piped in", "python3 x.py | " + STDIN),
    ("a cat before ||, which is no pipe", "cat " + SCRATCH_FED + " || " + STDIN),
    ("a redirect named inside a string", 'echo "< ' + SCRATCH_FED + '" && ' + STDIN + " < " + CLEAN_FED),
    ("a redirect named in a comment", STDIN + " < " + CLEAN_FED + " # < " + SCRATCH_FED),
):
    scratch_allow("scratchpad-message: an agent's " + _name + " is allowed", _command)
scratch_allow("scratchpad-message: an orchestrator's redirect of the same scratchpad file is allowed",
              STDIN + " < " + SCRATCH_FED, agent_id=None)

# A relative redirect is read from the shell's directory, never from git's own -C.
for _name, _command in (
    ("after cd, with -C elsewhere",
     "cd " + SCRATCH_DIR + " && " + VCS + " -C " + slash(NOGIT) + " commit -F - < commit_msg.txt"),
    ("after pushd", "pushd " + SCRATCH_DIR + " && " + STDIN + " < commit_msg.txt"),
):
    scratch_refuse("scratchpad-message: an agent's relative stdin redirect " + _name + " is refused", _command)
scratch_allow("scratchpad-message: an agent's relative stdin redirect outside every scratchpad, with -C into one, is allowed",
              "cd " + slash(NOGIT) + " && " + VCS + " -C " + SCRATCH_DIR + " commit -F - < msg_nogit.txt")
if "~" in SCRATCH_DIR:
    skip_case("scratchpad-message: an agent's stdin redirect through a variable is refused",
              "the temp folder holds ~ and has no long name here, so the variable case would test cite-by-id")
else:
    scratch_refuse("scratchpad-message: an agent's stdin redirect through a variable set in the same command is refused",
                   "S=" + SCRATCH_DIR + "; " + STDIN + " < $S/commit_msg.txt")
    scratch_refuse("scratchpad-message: an agent's cat pipe through a variable set in the same command is refused",
                   "S=" + SCRATCH_DIR + "; cat $S/commit_msg.txt | " + STDIN)

# A main session's payload as measured (docs/decisions/a-kill-by-pid-needs-an-owned-pid.md): agent_id and
# agent_type both null. It is no agent call, so the same scratchpad file passes.
add("scratchpad-message: an orchestrator payload with agent_id and agent_type null is allowed", "allow",
    raw=json.dumps({"tool_name": "Bash", "tool_input": {"command": SCRATCH_CMD}, "cwd": NOGIT,
                    "session_id": FAKE_SESSION, "agent_id": None, "agent_type": None}))

# =========================================================================== 5b2. the records page on a ready pull request
