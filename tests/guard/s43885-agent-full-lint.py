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
# Block E: the same rule refuses an agent's whole-file run of a HEAVY suite (the HEAVY dict of
# .github/scripts/touched-tests.py): hooks/test_guard.py, merge/test_merge.py, janitor/test_sweep.py and
# hooks/test_install_src.sh. A run passes when its command segment names a narrowing: GUARD_FAMILY or MUTATE_ONLY for
# hooks/test_guard.py, a class or a test for the unittest suites, a case or --list for the shell suite. An earlier
# segment that exports the word counts too, `export GUARD_FAMILY=stream && ...`, but a bare assignment does not. A shard
# (GUARD_SHARD, INSTALL_SRC_SHARD) is a slice of the whole, so it is no narrowing. The suite is the file the run names.
# Block E pins that a cd before the run is read, and that an earlier export or `$env:` assignment is read.
# The refusal's reason may not name hooks/test_guard.py, since FORBIDDEN_IN_A_REASON holds guard.py. A section file under tests/guard/ has no case: it has
# no main block and names fixtures that other sections define, so it cannot run alone.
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

# ---- E. A whole-file run of a HEAVY suite. The reason names the suite's narrowing form, never hooks/test_guard.py.
SUITE_GUARD = ("GUARD_FAMILY",)              # the reason names the family filter
SUITE_CLASS = (("class", "case"),)           # any-of: a class or a test name
SUITE_CASE = ("case",)                       # the shell suite narrows to a case name
SUITE_GUARD_PS = SUITE_GUARD + ("$env:GUARD_FAMILY",)   # the remedy also names the PowerShell form of the env word

# A run the rule refuses from an agent: (label, tool, command, background, the fragments its reason must carry).
AL_SUITE_FORMS = (
    ("hooks/test_guard.py by python3", "Bash", "python3 hooks/test_guard.py", False, SUITE_GUARD_PS),
    ("hooks/test_guard.py by python", "Bash", "python hooks/test_guard.py", False, SUITE_GUARD),
    ("hooks/test_guard.py by py", "Bash", "py hooks/test_guard.py", False, SUITE_GUARD),
    ("hooks/test_guard.py by a backslash path", "PowerShell", "python3 hooks\\test_guard.py", False, SUITE_GUARD),
    ("hooks/test_guard.py inside verdict", "Bash", "verdict python3 hooks/test_guard.py", False, SUITE_GUARD),
    ("hooks/test_guard.py chained with ;", "Bash", "python3 hooks/test_limits.py; python3 hooks/test_guard.py", False, SUITE_GUARD),
    ("hooks/test_guard.py chained with &&", "Bash", "python3 hooks/test_limits.py && python3 hooks/test_guard.py", False, SUITE_GUARD),
    ("hooks/test_guard.py after a newline", "Bash", "python3 hooks/test_limits.py\npython3 hooks/test_guard.py", False, SUITE_GUARD),
    ("hooks/test_guard.py in the background", "Bash", "python3 hooks/test_guard.py", True, SUITE_GUARD),
    ("hooks/test_guard.py after a quoted # that is no comment", "Bash",
     'echo "step 1 # check" && python3 hooks/test_guard.py', False, SUITE_GUARD),
    ("hooks/test_guard.py after an apostrophe in unquoted text", "Bash", "echo Don't stop && python3 hooks/test_guard.py",
     False, SUITE_GUARD),
    ("hooks/test_guard.py with only a shard set", "Bash", "GUARD_SHARD=1-4 python3 hooks/test_guard.py", False, SUITE_GUARD),
    ("hooks/test_guard.py with the narrowing in another segment", "Bash",
     "echo GUARD_FAMILY=stream && python3 hooks/test_guard.py", False, SUITE_GUARD),
    ("merge/test_merge.py by python3", "Bash", "python3 merge/test_merge.py", False, SUITE_CLASS),
    ("janitor/test_sweep.py by python3", "Bash", "python3 janitor/test_sweep.py", False, SUITE_CLASS),
    ("hooks/test_install_src.sh by sh", "Bash", "sh hooks/test_install_src.sh", False, SUITE_CASE),
    ("hooks/test_install_src.sh by bash", "Bash", "bash hooks/test_install_src.sh", False, SUITE_CASE),
    ("hooks/test_install_src.sh with only a shard set", "Bash", "INSTALL_SRC_SHARD=1/2 sh hooks/test_install_src.sh", False,
     SUITE_CASE),
    # A cd before the run is read: the rows after it refuse a whole-file run from the suite's folder, so the cd hides nothing.
    ("hooks/test_guard.py after a cd into its folder", "Bash", "cd hooks && python3 test_guard.py", False, SUITE_GUARD),
    ("merge/test_merge.py after a cd into its folder", "Bash", "cd merge && python3 test_merge.py", False, SUITE_CLASS),
    ("janitor/test_sweep.py after a cd into its folder", "Bash", "cd janitor && python3 test_sweep.py", False, SUITE_CLASS),
    ("hooks/test_guard.py after a cd into its folder, then an echo", "Bash", "cd hooks && python3 test_guard.py; echo done", False,
     SUITE_GUARD),
    # An export in an earlier segment reaches the suite's process; a shard or another variable does not narrow it.
    ("hooks/test_guard.py with GUARD_SHARD exported in another segment", "Bash", "export GUARD_SHARD=1 && python3 hooks/test_guard.py",
     False, SUITE_GUARD),
    ("hooks/test_guard.py with another variable exported in another segment", "Bash", "export OTHER=1 && python3 hooks/test_guard.py",
     False, SUITE_GUARD),
    # A bare assignment sets a shell variable, which the suite's process does not inherit.
    ("hooks/test_guard.py with a bare shell variable set in another segment", "Bash", "GUARD_FAMILY=stream; python3 hooks/test_guard.py",
     False, SUITE_GUARD),
    # A quoted word that reads as an export is text, and runs nothing.
    ("hooks/test_guard.py after a quoted export that is no export", "Bash", 'echo "export GUARD_FAMILY=stream" && python3 hooks/test_guard.py',
     False, SUITE_GUARD),
    # A trailing `&` detaches the run. The word after it is no narrowing: `cmd & echo $!` is the detached-launch remedy, and it still runs the whole file.
    ("merge/test_merge.py by python3 with a trailing & then echo $!", "Bash", "python3 merge/test_merge.py & echo $!", False, SUITE_CLASS),
    ("janitor/test_sweep.py by python3 with its output redirected and a trailing & then echo $!", "Bash",
     "python3 janitor/test_sweep.py > /tmp/x 2>&1 & echo $!", False, SUITE_CLASS),
    ("hooks/test_install_src.sh by sh with a trailing & then echo $!", "Bash", "sh hooks/test_install_src.sh & echo $!", False, SUITE_CASE),
    # GUARD_FAMILY=fixtureless is the opt-in family whose whole run is 517 to 557 s on a runner: naming it narrows nothing.
    ("hooks/test_guard.py with GUARD_FAMILY=fixtureless alone", "Bash", "GUARD_FAMILY=fixtureless python3 hooks/test_guard.py", False,
     ("GUARD_FAMILY=fixtureless",)),
    ("hooks/test_guard.py with GUARD_FAMILY=fixtureless exported in another segment", "Bash",
     "export GUARD_FAMILY=fixtureless && python3 hooks/test_guard.py", False, ("GUARD_FAMILY=fixtureless",)),
    ("hooks/test_guard.py with GUARD_FAMILY=fixtureless set in PowerShell", "PowerShell",
     "$env:GUARD_FAMILY='fixtureless'; python3 hooks/test_guard.py", False, ("GUARD_FAMILY=fixtureless", "$env:GUARD_FAMILY")),
)

# A run that names its narrowing, and text that only names a suite. Each is allowed from an agent.
AL_SUITE_ALLOWED = (
    ("hooks/test_guard.py narrowed by GUARD_FAMILY", "Bash", "GUARD_FAMILY=stream python3 hooks/test_guard.py"),
    ("hooks/test_guard.py narrowed by MUTATE_ONLY", "Bash", "MUTATE_ONLY=check-tail python3 hooks/test_guard.py"),
    ("merge/test_merge.py narrowed to a class", "Bash", "python3 merge/test_merge.py RepoTemplate"),
    ("merge/test_merge.py narrowed to a test", "Bash",
     "python3 merge/test_merge.py RepoTemplate.test_a_copy_matches_a_fresh_build_and_is_private_to_its_test"),
    ("janitor/test_sweep.py narrowed to a class", "Bash", "python3 janitor/test_sweep.py OwnAgentLockTests"),
    ("janitor/test_sweep.py narrowed to a test", "Bash",
     "python3 janitor/test_sweep.py OwnAgentLockTests.test_own_lock_on_a_live_ancestor_is_freed_under_attended_fast"),
    ("hooks/test_install_src.sh with --list", "Bash", "sh hooks/test_install_src.sh --list"),
    ("hooks/test_install_src.sh narrowed to a case", "Bash", "sh hooks/test_install_src.sh caseF1"),
    ("a quoted string that names the suite", "Bash", 'echo "python3 hooks/test_guard.py"'),
    ("a multi-line quoted string that names the suite", "Bash", 'echo "first line\npython3 hooks/test_guard.py\nlast line"'),
    ("a heredoc body that names the suite", "Bash", "cat <<'EOF'\npython3 hooks/test_guard.py\nEOF"),
    ("a comment that names the suite", "Bash", "# python3 hooks/test_guard.py is barred for agents\npython3 hooks/test_limits.py"),
    ("a comment after a narrowed run that names the suite", "Bash",
     "GUARD_FAMILY=stream python3 hooks/test_guard.py # python3 hooks/test_guard.py"),
    ("an apostrophe in unquoted text before a narrowed run", "Bash",
     "echo Don't run test_guard && GUARD_FAMILY=stream python3 hooks/test_guard.py"),
    ("a grep for the suite name", "Bash", "grep test_guard.py x"),
    ("a commit message that names the suite", "Bash", 'git commit --allow-empty -m "barred: python3 hooks/test_guard.py"'),
    ("a PowerShell string that names the suite", "PowerShell", 'Write-Output "python3 hooks/test_guard.py"'),
    # A named class before a trailing `&` is still a narrowing: the word before the `&` names the run's class.
    ("merge/test_merge.py narrowed to a class, then a trailing & and echo $!", "Bash", "python3 merge/test_merge.py SomeClass & echo $!"),
    # A syntax check runs no case, so it names no run of the shell suite: `sh -n` and `bash -n` read the script and stop.
    ("hooks/test_install_src.sh syntax-checked by sh -n", "Bash", "sh -n hooks/test_install_src.sh"),
    ("hooks/test_install_src.sh syntax-checked by bash -n", "Bash", "bash -n hooks/test_install_src.sh"),
    ("a cat of the suite file", "Bash", "cat hooks/test_guard.py"),
    ("a git diff of the suite file", "Bash", "git diff -- hooks/test_guard.py"),
    # A narrowing reached through a cd into the suite's folder, or through an export or a PowerShell assignment in an earlier segment.
    ("hooks/test_guard.py narrowed by GUARD_FAMILY after a cd into its folder", "Bash", "cd hooks && GUARD_FAMILY=stream python3 test_guard.py"),
    ("hooks/test_other.py after a cd into its folder, a name that is no heavy suite", "Bash", "cd hooks && python3 test_other.py"),
    ("merge/test_merge.py narrowed to a class after a cd into its folder", "Bash", "cd merge && python3 test_merge.py SomeClass"),
    ("hooks/test_guard.py narrowed by an exported GUARD_FAMILY in another segment", "Bash",
     "export GUARD_FAMILY=stream && python3 hooks/test_guard.py"),
    ("hooks/test_guard.py narrowed by an exported MUTATE_ONLY in another segment", "Bash",
     "export MUTATE_ONLY=check-tail; python3 hooks/test_guard.py"),
    ("hooks/test_guard.py narrowed by a PowerShell env assignment in another segment", "PowerShell",
     "$env:GUARD_FAMILY='stream'; python3 hooks/test_guard.py"),
    # The opt-in family with its own narrowing: MUTATE_ONLY beside it runs the cases it names. A family name that only starts
    # with fixtureless is another name, so it narrows nothing to the opt-in family and passes as a narrowing of its own.
    ("hooks/test_guard.py narrowed by GUARD_FAMILY=fixtureless with MUTATE_ONLY", "Bash",
     "GUARD_FAMILY=fixtureless MUTATE_ONLY=check-tail python3 hooks/test_guard.py"),
    ("hooks/test_guard.py narrowed by GUARD_FAMILY=fixtureless-x", "Bash", "GUARD_FAMILY=fixtureless-x python3 hooks/test_guard.py"),
)


def al_suite_add(name, expected, tool, command, background, carries=(), agent=True, lacks=()):
    """One case on a shell call that runs or names a HEAVY or LONG suite. A refused case carries the rule and the fragments its
    reason must hold, and lacks the fragments it must not hold; an allowed case prints nothing. `agent` False is the session
    itself, which the rule never judges."""
    fields = {"command": command}
    if background:
        fields["run_in_background"] = True
        fields["description"] = AL_UNTIL
    if expected == "deny":
        kind = {"rule": AL_RULE, "carries": carries, "lacks": lacks}
    else:
        kind = {"silent": True}
    who = {"agent_id": AGENT_ID_VALUE, "agent_type": "general-purpose"} if agent else {}
    add(name, expected, tool=tool, cwd=AL_CWD, session=AL_SESSION, **who, **kind, **fields)


for _label, _tool, _command, _background, _carries in AL_SUITE_FORMS:
    al_suite_add("agent-full-lint: a whole-file run of %s from an agent is refused" % _label, "deny", _tool, _command,
                 _background, carries=_carries)

for _label, _tool, _command in AL_SUITE_ALLOWED:
    al_suite_add("agent-full-lint: %s from an agent is allowed" % _label, "allow", _tool, _command, False)

# A LONG suite: a whole file over LONG_SUITE_SECONDS in .github/scripts/suite-seconds.json, read from that table. A file whose
# row says draft is proved by the draft pull request's run, so its remedy names the draft run and the `<Class>` form. A file
# that the draft run skips, such as skills/waiting-page/test_export_page.py, is proved by the merge queue alone, so its remedy
# names the merge queue. Each pins its side with `lacks`, since both remedies carry the word draft.
LONG_DRAFT_CARRIES = ("draft", "<Class>")
for _label, _command, _carries, _lacks in (
        ("lint/test_ci_job.py by python3", "python3 lint/test_ci_job.py", LONG_DRAFT_CARRIES, ("merge queue",)),
        ("lint/test_ci_job.py after a cd into its folder", "cd lint && python3 test_ci_job.py", LONG_DRAFT_CARRIES, ("merge queue",)),
        ("skills/waiting-page/test_export_page.py by python3", "python3 skills/waiting-page/test_export_page.py", ("merge queue",),
         ("draft pull request's run runs",)),
):
    al_suite_add("agent-full-lint: a whole-file run of %s from an agent is refused" % _label, "deny", "Bash", _command, False,
                 carries=_carries, lacks=_lacks)

# A long suite narrowed to one class, or to one test of it, is a narrowing: the same forms as a HEAVY unittest file.
for _label, _command in (("lint/test_ci_job.py narrowed to a class", "python3 lint/test_ci_job.py Steps"),
                         ("lint/test_ci_job.py narrowed to a test", "python3 lint/test_ci_job.py "
                          "Steps.test_a_passing_step_passes_and_the_job_exits_zero")):
    al_suite_add("agent-full-lint: %s from an agent is allowed" % _label, "allow", "Bash", _command, False)

# The session itself runs the whole suite: the rule judges an agent's call only.
al_suite_add("agent-full-lint: a whole-file run of hooks/test_guard.py from the session itself is allowed", "allow", "Bash",
             "python3 hooks/test_guard.py", False, agent=False)
al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py from the session itself is allowed", "allow", "Bash",
             "python3 lint/test_ci_job.py", False, agent=False)
