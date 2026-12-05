# section 43885
FAMILY = "agent-full-lint"
#
# `agent-full-lint`. An agent's call that runs a full local check is refused. The full checks are every form of
# bin/cheap-lints that has no --diff flag, `merge <N> --fast-checks`, and a foreground `bin/ci-job ... --lint`. A lane
# runs only the suites its change touches (decision lanes-run-no-full-ci-job). The cheap diff-scoped run,
# `bin/cheap-lints --diff <base>`, stays allowed to an agent, and so does one check through bin/ci-job checks with
# --step, --scoped and --base. The refusal names --diff and the PR's own base, and never a refused full form. The rule
# judges an agent's call only, so the same call from the session itself passes.
#
# Judged: a call whose payload carries an agent_id or an agent_type, the two fields guard.py reads as an agent. A
# background call is judged the same as a foreground one. Not judged: text that only names a command, since no command
# word runs it (a quoted string, a heredoc body, a comment, a grep for the name).
#
# Fixtures: AGENTWT (section 00442), the agent's own linked worktree, as agent-tree-scratch uses it. Each refused case
# and its session control name the same cwd and session id, so the agent_id is the only difference between them.
# Red: each refused case is an allow on the old code, an assert and not a crash. Each control passes there too.

AL_RULE = "agent-full-lint"
AL_CARRIES = ("--diff",)                      # the remedy names the diff-scoped flag
AL_LACKS = ("--fast-checks", "--lint")       # the remedy never names a refused full form's flag
AL_CWD = AGENTWT
AL_SESSION = FAKE_SESSION
AL_UNTIL = "until: the run prints its verdict"   # a background call says when it ends, as a background run does
# The shapes an agent's call comes in. The first two are AGENT_SHAPES (section 29526); the third carries agent_type alone.
AL_SHAPES = AGENT_SHAPES + (("an agent with agent_type and no agent_id", None, "general-purpose"),)

# The full check in each spelling the rule judges: (label, tool, command, background). Each is refused from an agent.
# The line "echo Don't stop" has an apostrophe in unquoted text. The masker reads an unclosed quote as code, so the call
# after it stays visible and is refused.
AL_FORMS = (
    ("a cheap-lints call by plain path", "Bash", "~/.claude/bin/cheap-lints main", False),
    ("a cheap-lints call by relative path with a base", "Bash", "bin/cheap-lints origin/main", False),
    ("a cheap-lints call through python", "Bash", "python bin/cheap-lints main", False),
    ("a cheap-lints call by .cmd path", "PowerShell", "bin\\cheap-lints.cmd main", False),
    ("a cheap-lints call by PowerShell path", "PowerShell", '& "$HOME/.claude/bin/cheap-lints" main', False),
    ("a cheap-lints call chained with ; and an echo", "Bash", '~/.claude/bin/cheap-lints main; echo "cheap-lints rc=$?"', False),
    ("a cheap-lints call chained with &&", "Bash", "python3 hooks/test_limits.py && ~/.claude/bin/cheap-lints main", False),
    ("a cheap-lints call after a newline", "Bash", "python3 hooks/test_limits.py\n~/.claude/bin/cheap-lints main", False),
    ("a cheap-lints call run in the background", "Bash", "~/.claude/bin/cheap-lints main", True),
    ("a cheap-lints call inside verdict", "Bash", "verdict ~/.claude/bin/cheap-lints main", False),
    ("a cheap-lints call after a quoted # that is no comment", "Bash", 'echo "step 1 # check" && ~/.claude/bin/cheap-lints main', False),
    ("a cheap-lints call after an apostrophe in unquoted text", "Bash", "echo Don't stop && ~/.claude/bin/cheap-lints main", False),
    ("a merge with --fast-checks", "Bash", "bin/merge 4101 --fast-checks", False),
    ("a foreground ci-job lint", "Bash", "bin/ci-job checks --lint --base origin/main", False),
)

# The narrow forms an agent may run, and text that only names a command. Each is allowed from the agent.
AL_AGENT_ALLOWED = (
    ("the diff-scoped cheap-lints run", "Bash", "~/.claude/bin/cheap-lints --diff origin/main"),
    ("the diff-scoped cheap-lints run by .cmd path", "PowerShell", "bin\\cheap-lints.cmd --diff origin/main"),
    ("a test file run directly", "Bash", "python3 hooks/test_limits.py"),
    ("the guard family run", "Bash", "GUARD_FAMILY=agent-full-lint python3 hooks/test_guard.py"),
    ("a test file named for cheap-lints, run directly", "Bash", "python3 lint/test_cheap_lints.py"),
    ("one check through bin/ci-job checks with --step, --scoped and --base", "Bash",
     'bin/ci-job checks --step "Code check" --scoped --base origin/main'),
    ("a quoted string that names the command", "Bash", 'echo "run ~/.claude/bin/cheap-lints main before you report"'),
    ("a multi-line quoted string that names the command", "Bash", 'echo "first line\n~/.claude/bin/cheap-lints main\nlast line"'),
    ("a heredoc body that names the command", "Bash", "cat <<'EOF'\n~/.claude/bin/cheap-lints main\nEOF"),
    ("a comment that names the command", "Bash", "# ~/.claude/bin/cheap-lints main is barred for agents\npython3 hooks/test_limits.py"),
    ("a comment after a test file that names the command", "Bash", "python3 hooks/test_limits.py # ~/.claude/bin/cheap-lints main"),
    ("an apostrophe in unquoted text before a test file, with the name as an argument", "Bash",
     "echo Don't run cheap-lints && python3 hooks/test_limits.py"),
    ("a grep for the name", "Bash", 'grep -rn "cheap-lints" docs/decisions'),
    ("a commit message that names the command", "Bash", 'git commit --allow-empty -m "barred: ~/.claude/bin/cheap-lints main"'),
    ("a PowerShell string that names the command", "PowerShell", 'Write-Output "run ~/.claude/bin/cheap-lints main"'),
)


def al_add(name, expected, tool, command, background, agent_id=None, agent_type=None):
    """One case on a shell call: the call's command, and `run_in_background` with an end note when it is backgrounded. A
    refused case carries the rule, the diff flag in its remedy and no refused full form's flag; an allowed case prints nothing."""
    fields = {"command": command}
    if background:
        fields["run_in_background"] = True
        fields["description"] = AL_UNTIL
    if expected == "deny":
        kind = {"rule": AL_RULE, "carries": AL_CARRIES, "lacks": AL_LACKS}
    else:
        kind = {"silent": True}
    add(name, expected, tool=tool, cwd=AL_CWD, session=AL_SESSION, agent_id=agent_id, agent_type=agent_type, **kind, **fields)


# ---- A. Refused: each full-check spelling, from a general-purpose agent with an agent_id.
for _label, _tool, _command, _background in AL_FORMS:
    al_add("agent-full-lint: %s from an agent is refused" % _label, "deny", _tool, _command, _background,
           agent_id=AGENT_ID_VALUE, agent_type="general-purpose")

# ---- B. Refused: the plain cheap-lints form from the other two agent shapes. The rule keys on either field, not on one.
for _shape, _id, _type in AL_SHAPES[1:]:
    al_add("agent-full-lint: a cheap-lints call by plain path from %s is refused" % _shape, "deny", "Bash",
           "~/.claude/bin/cheap-lints main", False, agent_id=_id, agent_type=_type)

# ---- C. Allowed: each refused spelling from the session itself, with no agent_id or agent_type. The rule judges an agent only.
for _label, _tool, _command, _background in AL_FORMS:
    al_add("agent-full-lint: %s from the session itself is allowed" % _label, "allow", _tool, _command, _background)

# ---- D. Allowed: the diff-scoped run, a narrow form, or text that only names a command, from the agent.
for _label, _tool, _command in AL_AGENT_ALLOWED:
    al_add("agent-full-lint: %s from an agent is allowed" % _label, "allow", _tool, _command, False,
           agent_id=AGENT_ID_VALUE, agent_type="general-purpose")
