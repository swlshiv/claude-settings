# section 43885
FAMILY = "agent-full-lint"
#
# `agent-full-lint`. A call that runs a full local check is refused, from the session and from an agent alike (owner,
# 15:42 CST Dec 24, 2026: "i do'nt want sessions exercising "their own caution" it should be mechanically disavowed for
# this"; decision lanes-run-no-full-ci-job). The full checks are every form of bin/cheap-lints that has no --diff flag,
# `merge <N> --fast-checks`, a whole `bin/ci-job <job>` (no --step, --plan or --help), a whole hooks/mutate_guard.py, and a
# whole-file run of a HEAVY or LONG suite, behind a wrapper script too. A session runs only what its change touches. The cheap diff-scoped run,
# `bin/cheap-lints --diff <base>`, stays allowed to an agent, and so does one check through bin/ci-job checks with
# --step, --scoped and --base. The refusal names --diff and the PR's own base, and never a refused full form.
#
# Judged: every shell call. A background call is judged the same as a foreground one. Not judged: text that only names a command, since no command
# word runs it (a quoted string, a heredoc body, a comment, a grep for the name).
#
# Block E: the same rule refuses an agent's whole-file run of a HEAVY suite (any path the HEAVY dict of
# .github/scripts/touched-tests.py names). A run passes when its command segment names a narrowing: GUARD_FAMILY or MUTATE_ONLY for
# hooks/test_guard.py, a class or a test for the unittest suites, a case or --list for the shell suite. An earlier
# segment that exports the word counts too, `export GUARD_FAMILY=stream && ...`, but a bare assignment does not. A shard
# (GUARD_SHARD, INSTALL_SRC_SHARD) is a slice of the whole, so it is no narrowing. The suite is the file the run names.
# Block E pins that a cd before the run is read, and that an earlier export or `$env:` assignment is read.
# The refusal's reason may not name hooks/test_guard.py, since FORBIDDEN_IN_A_REASON holds guard.py. A section file under tests/guard/ has no case: it has
# no main block and names fixtures that other sections define, so it cannot run alone.
#
# Fixtures: AGENTWT (section 00442), the agent's own linked worktree, as agent-tree-scratch uses it. A refused agent
# case and its session case name the same cwd and session id, so the agent_id is the only difference between them.

AL_RULE = "agent-full-lint"
AL_CARRIES = ("--diff",)                      # the remedy names the diff-scoped flag
AL_LACKS = ("--fast-checks", "--lint")       # the remedy never names a refused full form's flag
AL_NO_OWN = ("add no check of your own",)    # what every refusal tells a session: the merge queue's run is the proof
AL_CWD = AGENTWT
# A LONG suite is judged only where .github/scripts/suite-seconds.json stands beside the folder the run is in (`_elsewhere`), so
# a LONG case runs from this checkout, which holds the table. AGENTWT holds none, and a run from it passes.
AL_TABLE_CWD = REPO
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
    ("a cheap-lints call under compile-queue run", "Bash", "compile-queue run -- bin/cheap-lints", False),
    ("a cheap-lints call under red-run", "Bash", "red-run x -- bin/cheap-lints", False),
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
    ("the diff-scoped cheap-lints run under compile-queue run", "Bash", "compile-queue run -- bin/cheap-lints --diff origin/main"),
    ("compile-queue waits", "Bash", "compile-queue waits"),
)


def al_add(name, expected, tool, command, background, agent_id=None, agent_type=None, carries=AL_CARRIES, env=None):
    """One case on a shell call: the call's command, and `run_in_background` with an end note when it is backgrounded. A
    refused case carries the rule, the diff flag in its remedy and no refused full form's flag; an allowed case prints nothing."""
    fields = {"command": command}
    if background:
        fields["run_in_background"] = True
        fields["description"] = AL_UNTIL
    if expected == "deny":
        kind = {"rule": AL_RULE, "carries": carries, "lacks": AL_LACKS}
    else:
        kind = {"silent": True}
    add(name, expected, tool=tool, cwd=AL_CWD, session=AL_SESSION, agent_id=agent_id, agent_type=agent_type, env=env,
        **kind, **fields)


# ---- A. Refused: each full-check spelling, from a general-purpose agent with an agent_id.
for _label, _tool, _command, _background in AL_FORMS:
    al_add("agent-full-lint: %s from an agent is refused" % _label, "deny", _tool, _command, _background,
           agent_id=AGENT_ID_VALUE, agent_type="general-purpose")

# ---- B. Refused: the plain cheap-lints form from the other two agent shapes. The rule keys on either field, not on one.
for _shape, _id, _type in AL_SHAPES[1:]:
    al_add("agent-full-lint: a cheap-lints call by plain path from %s is refused" % _shape, "deny", "Bash",
           "~/.claude/bin/cheap-lints main", False, agent_id=_id, agent_type=_type)

# ---- C. Refused: each spelling from the session itself, with no agent_id or agent_type (owner, 15:42 CST Dec 24, 2026).
for _label, _tool, _command, _background in AL_FORMS:
    al_add("agent-full-lint: %s from the session itself is refused" % _label, "deny", _tool, _command, _background,
           carries=AL_CARRIES + AL_NO_OWN)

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


def al_suite_add(name, expected, tool, command, background, carries=(), agent=True, lacks=(), cwd=AL_CWD, env=None):
    """One case on a shell call that runs or names a HEAVY or LONG suite, run from `cwd`, with `env` set on the guard's
    environment. A refused case carries the rule and the fragments its reason must hold, and lacks the fragments it must not
    hold; an allowed case prints nothing. `agent` False is the session itself, which the rule never judges."""
    fields = {"command": command}
    if background:
        fields["run_in_background"] = True
        fields["description"] = AL_UNTIL
    if expected == "deny":
        kind = {"rule": AL_RULE, "carries": carries, "lacks": lacks}
    else:
        kind = {"silent": True}
    who = {"agent_id": AGENT_ID_VALUE, "agent_type": "general-purpose"} if agent else {}
    add(name, expected, tool=tool, cwd=cwd, session=AL_SESSION, env=env, **who, **kind, **fields)


for _label, _tool, _command, _background, _carries in AL_SUITE_FORMS:
    al_suite_add("agent-full-lint: a whole-file run of %s from an agent is refused" % _label, "deny", _tool, _command,
                 _background, carries=_carries)

for _label, _tool, _command in AL_SUITE_ALLOWED:
    al_suite_add("agent-full-lint: %s from an agent is allowed" % _label, "allow", _tool, _command, False)

# A LONG suite: a whole file that .github/scripts/suite-seconds.json lists, read from that table. A file whose
# row says draft is proved by the draft pull request's run, so its remedy names the draft run and the `<Class>` form. A file
# that the draft run skips, such as skills/waiting-page/test_export_page.py, is proved by the merge queue alone, so its remedy
# names the merge queue. Each pins its side with `lacks`, since both remedies carry the word draft.
LONG_DRAFT_CARRIES = ("draft", "<Class>", "A lane with no draft pull request open opens its own first")
for _label, _command, _carries, _lacks in (
        ("lint/test_ci_job.py by python3", "python3 lint/test_ci_job.py", LONG_DRAFT_CARRIES, ("merge queue",)),
        ("lint/test_ci_job.py after a cd into its folder", "cd lint && python3 test_ci_job.py", LONG_DRAFT_CARRIES, ("merge queue",)),
        ("skills/waiting-page/test_export_page.py by python3", "python3 skills/waiting-page/test_export_page.py", ("merge queue",),
         ("draft pull request's run runs",)),
):
    al_suite_add("agent-full-lint: a whole-file run of %s from an agent is refused" % _label, "deny", "Bash", _command, False,
                 carries=_carries, lacks=_lacks, cwd=AL_TABLE_CWD)

# A long suite narrowed to one class, or to one test of it, is a narrowing: the same forms as a HEAVY unittest file.
for _label, _command in (("lint/test_ci_job.py narrowed to a class", "python3 lint/test_ci_job.py Steps"),
                         ("lint/test_ci_job.py narrowed to a test", "python3 lint/test_ci_job.py "
                          "Steps.test_a_passing_step_passes_and_the_job_exits_zero")):
    al_suite_add("agent-full-lint: %s from an agent is allowed" % _label, "allow", "Bash", _command, False, cwd=AL_TABLE_CWD)

# The session itself is judged as an agent is (owner, 15:42 CST Dec 24, 2026), in PowerShell and in a cloud session too.
al_suite_add("agent-full-lint: a whole-file run of hooks/test_guard.py from the session itself is refused", "deny", "Bash",
             "python3 hooks/test_guard.py", False, carries=SUITE_GUARD + AL_NO_OWN + ("own run where main has no queue",), agent=False)
al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py from the session itself is refused", "deny", "Bash",
             "python3 lint/test_ci_job.py", False, carries=("<Class>",) + AL_NO_OWN, agent=False, cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a PowerShell whole-file run of hooks/test_guard.py from the session is refused", "deny", "PowerShell",
             "python3 hooks\\test_guard.py", False, carries=SUITE_GUARD + AL_NO_OWN, agent=False)
al_suite_add("agent-full-lint: a cloud session's whole-file run of hooks/test_guard.py is refused", "deny", "Bash",
             "python3 hooks/test_guard.py", False, carries=SUITE_GUARD, agent=False, env={"CLAUDE_CODE_REMOTE": "true"})
# A file only the merge queue runs, which takes no case name: its refusal speaks to a session, which has no spawner.
al_suite_add("agent-full-lint: the refusal of a merge-queue-only file sends a session to the queue, not to a spawner", "deny", "Bash",
             "sh lint/test_sim_test.sh", False, carries=("override agent-full-lint",) + AL_NO_OWN, lacks=("spawner",), agent=False,
             cwd=AL_TABLE_CWD)

# ---- E1. Each new form, from the session and from an agent: (label, command, the fragments its reason must carry).
AL_STEP_FORM = ('ci-job <job> --step "<step>"',)   # the narrow form of a whole CI job
AL_NEW_REFUSED = (
    # A wrapper script that runs the command in its later words is read at the interpreter word.
    ("a whole suite behind a python wrapper script, with a job count",
     "GUARD_JOBS=4 verdict python3 /tmp/clean_suite.py python3 hooks/test_guard.py", SUITE_GUARD),
    ("a whole suite behind a wrapper named as the command word",
     "/tmp/clean_suite.py python3 hooks/test_guard.py", SUITE_GUARD),
    ("a whole suite behind a shell wrapper", "sh /tmp/wrap.sh python3 hooks/test_guard.py", SUITE_GUARD),
    ("a whole shell suite behind a shell wrapper", "bash /tmp/wrap.sh sh hooks/test_install_src.sh", SUITE_CASE),
    ("a full cheap-lints run behind a wrapper script", "python3 /tmp/w.py python3 bin/cheap-lints", AL_CARRIES),
    # A whole CI job, with no --lint.
    ("a whole `bin/ci-job checks`", "bin/ci-job checks", AL_NO_OWN + AL_STEP_FORM),
    ("a whole `bin/ci-job checks` scoped to a base", "bin/ci-job checks --scoped --base origin/main", AL_NO_OWN + AL_STEP_FORM),
    ("a whole `bin/ci-job` job inside verdict", "verdict bin/ci-job checks", AL_NO_OWN + AL_STEP_FORM),
    ("a whole `bin/ci-job` job run by python3", "python3 bin/ci-job lane --pinned", AL_NO_OWN + AL_STEP_FORM),
    # The mutation test is a whole CI job.
    ("a whole hooks/mutate_guard.py run", "python3 hooks/mutate_guard.py", AL_NO_OWN),
    ("a whole hooks/mutate_guard.py run inside verdict", "verdict python3 hooks/mutate_guard.py", AL_NO_OWN),
    # A `bash -c` behind a runner is read as a plain `bash -c` is.
    ("a whole suite in bash -c", "bash -c 'python3 hooks/test_guard.py'", SUITE_GUARD),
    ("a whole suite in bash -c under compile-queue run", "compile-queue run -- bash -c 'python3 hooks/test_guard.py'", SUITE_GUARD),
    ("a whole suite in bash -c under red-run",
     "~/.claude/bin/red-run b9b0b88518 -- bash -c 'python3 hooks/test_guard.py'", SUITE_GUARD),
    ("a full cheap-lints run in bash -c under compile-queue run", "compile-queue run -- bash -c 'bin/cheap-lints'", AL_CARRIES),
)
for _label, _command, _carries in AL_NEW_REFUSED:
    al_suite_add("agent-full-lint: %s from an agent is refused" % _label, "deny", "Bash", _command, False, carries=_carries)
    al_suite_add("agent-full-lint: %s from the session is refused" % _label, "deny", "Bash", _command, False, carries=_carries,
                 agent=False)

# What still passes, from the session and from an agent. The env word before a runner or a wrapper narrows the run behind it.
AL_STILL_ALLOWED = (
    ("merge --lane-lint", "bin/merge 5 --lane-lint"),
    ("the diff-scoped cheap-lints run of a PR's base", "~/.claude/bin/cheap-lints --diff origin/main"),
    ("one ci-job step", 'bin/ci-job checks --step "Code check"'),
    ("a ci-job plan", "bin/ci-job checks --plan"),
    ("a ci-job lint plan", "bin/ci-job checks --lint --plan"),
    ("a ci-job --help", "bin/ci-job checks --help"),
    ("a ci-job -h", "bin/ci-job -h"),
    ("a mutation run of one label", "MUTATE_ONLY=check-tail python3 hooks/mutate_guard.py"),
    ("a family named before a wrapper script", "GUARD_FAMILY=stream verdict python3 /tmp/w.py python3 hooks/test_guard.py"),
    ("a family named before compile-queue run", "GUARD_FAMILY=stream compile-queue run -- python3 hooks/test_guard.py"),
    ("a script that takes a suite's path", "python3 lint/x.py hooks/test_guard.py"),
    ("a grep for a whole run's words", "grep python3 hooks/test_guard.py"),
    ("a quoted wrapper run", 'echo "python3 /tmp/w.py python3 hooks/test_guard.py"'),
    ("a heredoc that holds a wrapper run", "cat <<'EOF'\npython3 /tmp/w.py python3 hooks/test_guard.py\nEOF"),
    ("a comment that holds a whole ci-job", "# bin/ci-job checks\npython3 hooks/test_limits.py"),
    ("a narrowed run in bash -c under compile-queue run",
     "compile-queue run -- bash -c 'GUARD_FAMILY=stream python3 hooks/test_guard.py'"),
    ("a family named before a runner of bash -c",
     "GUARD_FAMILY=stream compile-queue run -- bash -c 'python3 hooks/test_guard.py'"),
    ("a narrowed run in bash -c under red-run",
     "~/.claude/bin/red-run b9b0b88518 -- bash -c 'GUARD_FAMILY=stream python3 hooks/test_guard.py'"),
)
for _label, _command in AL_STILL_ALLOWED:
    al_suite_add("agent-full-lint: %s from an agent stays allowed" % _label, "allow", "Bash", _command, False)
    al_suite_add("agent-full-lint: %s from the session stays allowed" % _label, "allow", "Bash", _command, False, agent=False)

# ---- E2. The LONG table's own row forms: `cases` and `flags` (`_suite_narrowed`), and a runner's own form. Each runs from
# AL_TABLE_CWD, where the table stands.
# A file marked `cases` false takes no class or case name: a word after it, or --list, is the whole file.
AL_NO_CASE_CARRIES = ("is a whole-file run", "takes no class or case name")
AL_NO_CASE_FILES = (
    ("sh lint/test_sim_test.sh", "lint/test_sim_test.sh"),
    ("python3 hooks/test_checks_never_raise.py", "hooks/test_checks_never_raise.py"),
    ("python3 hooks/test_wrappers.py", "hooks/test_wrappers.py"),
    ("python3 hooks/test_stall_watch.py", "hooks/test_stall_watch.py"),
    ("python3 hooks/test_stall_watch_stop.py", "hooks/test_stall_watch_stop.py"),
    ("python3 hooks/test_scratchpad_owner.py", "hooks/test_scratchpad_owner.py"),
    ("python3 actions/ste-lint/test_action.py", "actions/ste-lint/test_action.py"),
    ("node --test skills/roadmap/tests/page.test.mjs", "skills/roadmap/tests/page.test.mjs"),
)
for _run, _path in AL_NO_CASE_FILES:
    for _word in ("caseX", "--list"):
        al_suite_add("agent-full-lint: a run of %s with %s from an agent is refused" % (_path, _word), "deny", "Bash",
                     "%s %s" % (_run, _word), False, carries=AL_NO_CASE_CARRIES, cwd=AL_TABLE_CWD)
# merge/test_install_from_main.sh takes case names (WANT="$*"), so a case name after it is a narrowing, not a whole-file run.
al_suite_add("agent-full-lint: a run of merge/test_install_from_main.sh with a case name from an agent is allowed", "allow",
             "Bash", "sh merge/test_install_from_main.sh case5", False, cwd=AL_TABLE_CWD)
# hooks/test_handoff_wave2.py takes case names (run_named in its __main__), so a case name after it is a narrowing. Its whole-file
# run stays refused.
al_suite_add("agent-full-lint: a run of hooks/test_handoff_wave2.py with a case name from an agent is allowed", "allow",
             "Bash", "python3 hooks/test_handoff_wave2.py case_safe_stop_entry_pinned", False, cwd=AL_TABLE_CWD)
# hooks/test_ci_wake.py takes case names too (its main reads them).
al_suite_add("agent-full-lint: a run of hooks/test_ci_wake.py with a case name from an agent is allowed", "allow",
             "Bash", "python3 hooks/test_ci_wake.py case_the_watch_reads_the_folder_the_call_runs_in", False, cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a whole-file run of hooks/test_handoff_wave2.py from an agent is refused", "deny", "Bash",
             "python3 hooks/test_handoff_wave2.py", False, carries=("a whole-file run",), cwd=AL_TABLE_CWD)
# Its row says `cases` true, so a word after the file narrows its run, --list included, and the guard allows it.
al_suite_add("agent-full-lint: a run of hooks/test_handoff_wave2.py with --list from an agent is allowed, since its row says cases true",
             "allow", "Bash", "python3 hooks/test_handoff_wave2.py --list", False, cwd=AL_TABLE_CWD)

# A narrowing flag a file marked cases false names (`flags`) narrows its run, and --help on a unittest file only prints help.
# A node whole-file run is refused, since page.test.mjs takes no case name.
for _label, _command in (
        ("hooks/test_checks_never_raise.py with --exit-cases", "python3 hooks/test_checks_never_raise.py --exit-cases"),
        ("hooks/test_wrappers.py with --starts", "python3 hooks/test_wrappers.py --starts x"),
        ("hooks/test_wrappers.py with --name", "python3 hooks/test_wrappers.py --name x"),
        ("skills/roadmap/tests/page.test.mjs with --test-name-pattern",
         "node --test --test-name-pattern x skills/roadmap/tests/page.test.mjs"),
        ("lint/test_ci_job.py with --help", "python3 lint/test_ci_job.py --help"),
):
    al_suite_add("agent-full-lint: a run of %s from an agent is allowed" % _label, "allow", "Bash", _command, False, cwd=AL_TABLE_CWD)
# The runner reads a flag only in the exact form its own argv check names: `--name TEXT`, `--starts` and `--exit-cases`. The `=` form
# (`--name=TEXT`, `--starts=1`, `--exit-cases=1`) and a `--name` with no text after it are no flag to the runner, so the whole file runs.
for _label, _command in (
        ("hooks/test_wrappers.py with --name=foo", "python3 hooks/test_wrappers.py --name=foo"),
        ("hooks/test_wrappers.py with --name as the last word", "python3 hooks/test_wrappers.py --name"),
        ("hooks/test_wrappers.py with --starts=1", "python3 hooks/test_wrappers.py --starts=1"),
        ("hooks/test_checks_never_raise.py with --exit-cases=1", "python3 hooks/test_checks_never_raise.py --exit-cases=1"),
):
    al_suite_add("agent-full-lint: a whole-file run of %s from an agent is refused" % _label, "deny", "Bash", _command, False,
                 carries=AL_NO_CASE_CARRIES, cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a run of hooks/test_wrappers.py with a bare --starts from an agent is allowed", "allow", "Bash",
             "python3 hooks/test_wrappers.py --starts", False, cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a whole-file run of skills/roadmap/tests/page.test.mjs by node --test from an agent is refused", "deny",
             "Bash", "node --test skills/roadmap/tests/page.test.mjs", False, carries=AL_NO_CASE_CARRIES + ("--test-name-pattern",),
             cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a whole-file run of skills/roadmap/tests/page.test.mjs with --test-reporter from an agent is refused",
             "deny", "Bash", "node --test --test-reporter spec skills/roadmap/tests/page.test.mjs", False,
             carries=AL_NO_CASE_CARRIES + ("--test-name-pattern",), cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a run of skills/roadmap/tests/page.test.mjs with --test-name-pattern=x from an agent is allowed", "allow",
             "Bash", "node --test --test-name-pattern=x skills/roadmap/tests/page.test.mjs", False, cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a whole-file run of skills/roadmap/tests/page.test.mjs with a trailing --test-name-pattern from an agent is refused",
             "deny", "Bash", "node --test skills/roadmap/tests/page.test.mjs --test-name-pattern", False,
             carries=AL_NO_CASE_CARRIES + ("--test-name-pattern",), cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a whole-file run of skills/roadmap/tests/page.test.mjs with --test-timeout from an agent is refused",
             "deny", "Bash", "node --test --test-timeout 5000 skills/roadmap/tests/page.test.mjs", False,
             carries=AL_NO_CASE_CARRIES + ("--test-name-pattern",), cwd=AL_TABLE_CWD)

# A unittest file run by a runner's own form (`python3 -m unittest`, `python3 -m pytest`, `pytest`) is read as the same file: a whole
# run is refused, and a class, a node id or -k narrows it.
for _label, _command in (
        ("lint/test_ci_job.py by python3 -m unittest", "python3 -m unittest lint.test_ci_job"),
        ("lint/test_ci_job.py by python3 -m pytest", "python3 -m pytest lint/test_ci_job.py"),
        ("lint/test_ci_job.py by pytest", "pytest lint/test_ci_job.py"),
        ("lint/test_ci_job.py by pytest with -s", "pytest -s lint/test_ci_job.py"),
        ("lint/test_ci_job.py by pytest with -c", "pytest -c cfg.ini lint/test_ci_job.py"),
):
    al_suite_add("agent-full-lint: a whole-file run of %s from an agent is refused" % _label, "deny", "Bash", _command, False,
                 carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=AL_TABLE_CWD)
for _label, _command in (
        ("a dotted class of lint/test_ci_job.py by python3 -m unittest", "python3 -m unittest lint.test_ci_job.Steps"),
        ("a node-id of lint/test_ci_job.py by python3 -m pytest", "python3 -m pytest lint/test_ci_job.py::Steps"),
        ("a -k run of lint/test_ci_job.py by python3 -m pytest", "python3 -m pytest lint/test_ci_job.py -k passing"),
        ("a node-id of lint/test_ci_job.py by pytest", "pytest lint/test_ci_job.py::Steps"),
        ("a -k run of lint/test_ci_job.py by pytest", "pytest lint/test_ci_job.py -k passing"),
        ("a -k run of lint/test_ci_job.py by pytest with a config file", "pytest -c cfg.ini -k passing lint/test_ci_job.py"),
):
    al_suite_add("agent-full-lint: %s from an agent is allowed" % _label, "allow", "Bash", _command, False, cwd=AL_TABLE_CWD)

# A red-run wrapper runs the command after its `--`, so that command's whole-file run is refused, and its class narrows it.
al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py under red-run from an agent is refused", "deny", "Bash",
             "~/.claude/bin/red-run b9b0b88518 --add lint/test_ci_job.py -- python3 lint/test_ci_job.py", False,
             carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a run of lint/test_ci_job.py with a class under red-run from an agent is allowed", "allow", "Bash",
             "~/.claude/bin/red-run b9b0b88518 --add lint/test_ci_job.py -- python3 lint/test_ci_job.py Steps", False, cwd=AL_TABLE_CWD)

# compile-queue runs the command after its `--`, as red-run does: that command's run is judged, and a runner inside a runner is unwrapped
# again. A nested red-run comes after compile-queue's `--`, so the second `--` is the one that counts.
al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py under compile-queue run from an agent is refused", "deny", "Bash",
             "compile-queue run -- python3 lint/test_ci_job.py", False, carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py under compile-queue run, nested in red-run, from an agent is refused",
             "deny", "Bash", "compile-queue run -- red-run b9b0b88518 --add lint/test_ci_job.py -- python3 lint/test_ci_job.py", False,
             carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=AL_TABLE_CWD)
al_suite_add("agent-full-lint: a run of lint/test_ci_job.py with a class under compile-queue run from an agent is allowed", "allow", "Bash",
             "compile-queue run -- python3 lint/test_ci_job.py Steps", False, cwd=AL_TABLE_CWD)
# A path the guard cannot read a folder for (a substitution, a backtick, or a variable other than HOME and PWD) names this repo's
# file, so it is judged. A path into another repo's folder, which holds no suite table, is that repo's file and passes.
# `$REPO` is the variable the check cannot read. A `$PWD` path is expanded first (`_expand_home_and_pwd`), so the check never
# sees its `$` and its case cannot tell the check apart from one without the `$` test.
for _label, _command in (
        ("a $PWD path", "python3 $PWD/lint/test_ci_job.py"),
        ("a $REPO path", "python3 $REPO/lint/test_ci_job.py"),
        ("a $(...) path", 'python3 "$(git rev-parse --show-toplevel)/lint/test_ci_job.py"'),
        ("a backtick path", "python3 `pwd`/lint/test_ci_job.py"),
):
    al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py by %s from an agent is refused" % _label, "deny", "Bash", _command,
                 False, carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=AL_TABLE_CWD)

# The home forms, `~` and `$HOME`, are read as the home folder the guard runs under (HOME, or USERPROFILE on Windows). Each case sets
# both to ALH_HOME, a fixture folder: ALH_TABLED is a repo under it that holds the long-file table, and ALH_PLAIN holds none. The real
# home may hold no table, so no case reads it.
ALH_HOME = os.path.join(ROOT, "al-home")
ALH_TABLED = os.path.join(ALH_HOME, "tabled")
ALH_PLAIN = os.path.join(ALH_HOME, "plain")
ALH_ENV = {"HOME": ALH_HOME, "USERPROFILE": ALH_HOME}
write(os.path.join(ALH_TABLED, ".github", "scripts", "suite-seconds.json"), '{"files": {"lint/test_layout.py": {"s": 96}}}\n')
write(os.path.join(ALH_PLAIN, "lint", "test_layout.py"), "")
for _label, _command in (
        ("a ~ path", "python3 ~/tabled/lint/test_ci_job.py"),
        ("a $HOME path", "python3 $HOME/tabled/lint/test_ci_job.py"),
):
    al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py by %s from an agent is refused" % _label, "deny", "Bash", _command,
                 False, carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=AL_TABLE_CWD, env=ALH_ENV)
# A guard that judges every ~ and $HOME path as this repo's file refuses the plain repo's run too, so these allow cases pin the reading.
al_suite_add("agent-full-lint: a whole-file run of lint/test_layout.py by a ~ path to a repo with the table from an agent is refused", "deny",
             "Bash", "python3 ~/tabled/lint/test_layout.py", False, carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=AL_TABLE_CWD,
             env=ALH_ENV)
al_suite_add("agent-full-lint: a whole-file run of lint/test_layout.py by a ~ path to a repo with no table from an agent is allowed", "allow",
             "Bash", "python3 ~/plain/lint/test_layout.py", False, cwd=AL_TABLE_CWD, env=ALH_ENV)
al_suite_add("agent-full-lint: a whole-file run of lint/test_layout.py by a $HOME path to a repo with the table from an agent is refused", "deny",
             "Bash", "python3 $HOME/tabled/lint/test_layout.py", False, carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=AL_TABLE_CWD,
             env=ALH_ENV)
al_suite_add("agent-full-lint: a whole-file run of lint/test_layout.py by a $HOME path to a repo with no table from an agent is allowed", "allow",
             "Bash", "python3 $HOME/plain/lint/test_layout.py", False, cwd=AL_TABLE_CWD, env=ALH_ENV)
al_suite_add("agent-full-lint: a whole-file run of lint/test_layout.py by a $PWD path in a repo with no table from an agent is allowed", "allow",
             "Bash", "python3 $PWD/lint/test_layout.py", False, cwd=ALH_PLAIN, env=ALH_ENV)
al_suite_add("agent-full-lint: a whole-file run of lint/test_layout.py by a $PWD path in a repo with the table from an agent is refused", "deny",
             "Bash", "python3 $PWD/lint/test_layout.py", False, carries=LONG_DRAFT_CARRIES, lacks=("merge queue",), cwd=ALH_TABLED,
             env=ALH_ENV)
al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py by a path in another repo from an agent is allowed", "allow", "Bash",
             "python3 /other/repo/lint/test_ci_job.py", False, cwd=AL_TABLE_CWD)
# node reads its flags before the file. A value flag after the file is the file's own argument, so it narrows nothing. The same two flags
# before the file are the allowed forms above.
for _label, _command in (
        ("--test-name-pattern=x", "node --test skills/roadmap/tests/page.test.mjs --test-name-pattern=x"),
        ("--test-name-pattern x", "node --test skills/roadmap/tests/page.test.mjs --test-name-pattern x"),
):
    al_suite_add("agent-full-lint: a whole-file run of skills/roadmap/tests/page.test.mjs with %s after the file from an agent is refused" % _label,
                 "deny", "Bash", _command, False, carries=AL_NO_CASE_CARRIES + ("--test-name-pattern",), cwd=AL_TABLE_CWD)

# A long file run from a folder with no table is no LONG suite there: the rule reads the table beside the folder, and this one has none.
al_suite_add("agent-full-lint: a whole-file run of lint/test_ci_job.py in a folder with no table from an agent is allowed", "allow",
             "Bash", "python3 lint/test_ci_job.py", False, cwd=AL_CWD)

# ---- F. The LONG table (.github/scripts/suite-seconds.json) against the selector (.github/scripts/touched-tests.py). Each check
# reads the files of its own checkout (REPO) and no git read, so a copy with no .git runs it. Each one runs in-process, and
# restores what it changes: a log check that leaves guard_stream's cached list or guard_merge's roots changed would skew
# every case after it.
AL_LONG_TABLE = os.path.join(REPO, ".github", "scripts", "suite-seconds.json")
AL_SELECTOR = os.path.join(REPO, ".github", "scripts", "touched-tests.py")
AL_CHECKS_YML = os.path.join(REPO, ".github", "workflows", "checks.yml")
AL_LANE_YML = os.path.join(REPO, ".github", "workflows", "lane-touched-tests.yml")


def al_long_rows(table=AL_LONG_TABLE):
    """{path: its row} of the table's files. Raises when the table is not read, which the callers never allow to pass."""
    with open(table, encoding="utf-8") as handle:
        return json.load(handle)["files"]


def al_load_selector(path=AL_SELECTOR):
    """The selector module, loaded from `path` with no bytecode file written beside it."""
    import importlib.util
    kept = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("touched_tests_under_check", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = kept


def al_kept_legs(selector, text):
    """The OS words the lane workflow's `legs` step keeps, read from its own `e["os"] in (...)` filter: the draft run starts only
    these legs. The OS names map through the selector's OS_RUNNERS, so no name is copied here. An unreadable filter keeps none."""
    found = re.search(r'\["os"\]\s*in\s*\(([^)]*)\)', text)
    names = re.findall(r'"([\w-]+)"', found.group(1)) if found else []
    return [word for name in names for prefix, word in selector.OS_RUNNERS.items() if name.startswith(prefix)]


def al_draft_answer(selector, texts, path, kept):
    """True when the selector's draft pick runs `path` whole on one of the legs `kept` names (al_kept_legs), taking the pick's own
    steps in main's order: a HEAVY or NEEDS_SETUP member is not run, a job's run line that names no interpreter, an env prefix or a
    LINUX_NEEDS_SETUP member skips the Linux leg, and a shared macOS suite skips the macOS leg. A leg the workflow drops is no answer
    of True, so a flag set for a Linux-only file while the Linux leg is dropped reads false. The caller's cwd is the checkout, since
    shared_on_macos opens the file by its path."""
    if selector.reason(path, selector.HEAVY) or selector.reason(path, selector.NEEDS_SETUP):
        return False
    listed = []
    for word in kept:
        cmd, env = selector.command_for(path, texts[word], env_ok=word == "linux")
        if cmd is None or (word == "linux" and (env or selector.reason(path, selector.LINUX_NEEDS_SETUP))):
            continue
        if word == "macos" and selector.shared_on_macos(path):
            continue
        listed.append(word)
    return bool(listed)


def al_long_family_text_check():
    """The agent-full-lint text (FAMILIES, this file's runner) names a LONG suite that is no HEAVY member, beside the HEAVY suites."""
    selector = al_load_selector()
    text = FAMILIES["agent-full-lint"]
    named = [path for path in sorted(al_long_rows()) if path in text and path not in selector.HEAVY]
    if not named:
        return False, "the agent-full-lint text names no LONG suite of suite-seconds.json beside its HEAVY suites"
    return True, "the agent-full-lint text names the LONG suite %s beside its HEAVY suites" % named[0]


def al_long_unreadable_check():
    """A suite-seconds table that cannot be read adds no LONG refusal, and the HEAVY refusals stand. The selector and the table
    come from a fixture root that guard_merge.settings_roots is pointed at alone, so the pointer clone cannot answer for it."""
    import guard_merge
    import guard_stream
    broken = (
        ("no table", None),
        ("a table that is not JSON", "{not json"),
        ("a files map that is a list", json.dumps({"measured": "2026-12-12", "files": ["lint/test_ci_job.py"]})),
        ("a row with no s", json.dumps({"measured": "2026-12-12", "files": {"lint/test_ci_job.py": {"leg": "linux", "draft": True}}})),
    )
    saved_roots = guard_merge.settings_roots
    saved_heavy = list(guard_stream._HEAVY_SUITES)
    try:
        for number, (form, text) in enumerate(broken, 1):
            root = os.path.join(ROOT, "al-long-table-%d" % number)
            os.makedirs(os.path.join(root, ".github", "scripts"), exist_ok=True)
            shutil.copy(AL_SELECTOR, os.path.join(root, ".github", "scripts", "touched-tests.py"))
            if text is not None:
                with open(os.path.join(root, ".github", "scripts", "suite-seconds.json"), "w", encoding="utf-8") as handle:
                    handle.write(text)
            guard_merge.settings_roots = lambda root=root: [root]
            del guard_stream._HEAVY_SUITES[:]
            heavy = guard_stream.agent_full_lint_hit("python3 hooks/test_guard.py", "")
            long = guard_stream.agent_full_lint_hit("python3 lint/test_ci_job.py", "")
            if heavy != "hooks/test_guard.py":
                return False, "with %s, the HEAVY run of hooks/test_guard.py is not refused (got %r)" % (form, heavy)
            if long:
                return False, "with %s, a LONG run of lint/test_ci_job.py is refused (by %r)" % (form, long)
    finally:
        guard_merge.settings_roots = saved_roots
        guard_stream._HEAVY_SUITES[:] = saved_heavy
    return True, "each of %d broken table forms keeps the HEAVY refusal and adds none" % len(broken)


def al_long_no_heavy_check():
    """No HEAVY member stands in the table: a table row is no file or glob the selector runs as a HEAVY suite."""
    import fnmatch
    selector = al_load_selector()
    rows = al_long_rows()
    clash = [path for path in sorted(rows)
             if any(path == member or fnmatch.fnmatchcase(path, member) for member in selector.HEAVY)]
    if clash:
        return False, "suite-seconds.json lists a HEAVY member: %s" % clash[0]
    return True, "none of the %d table rows is a HEAVY member" % len(rows)


def al_long_draft_flags_check():
    """Each row's draft flag equals the selector's own answer for that file on the legs the lane workflow keeps, read from checks.yml
    and lane-touched-tests.yml at this checkout."""
    selector = al_load_selector()
    with open(AL_CHECKS_YML, encoding="utf-8") as handle:
        jobs = selector.ci_jobs(handle.read())
    texts = {word: [] for word in selector.OS_RUNNERS.values()}
    for job, (runner, runs) in jobs.items():
        texts[selector.os_of(job, runner)].extend(runs)
    with open(AL_LANE_YML, encoding="utf-8") as handle:
        legs = al_kept_legs(selector, handle.read())
    if not legs:
        return False, "the legs step of lane-touched-tests.yml keeps no leg the check can read"
    rows = al_long_rows()
    cwd = os.getcwd()
    os.chdir(REPO)
    try:
        wrong = [path for path in sorted(rows) if bool(rows[path]["draft"]) != al_draft_answer(selector, texts, path, legs)]
    finally:
        os.chdir(cwd)
    if wrong:
        return False, ("the draft flag of %s disagrees with the selector's own answer on the legs the lane workflow keeps (%s)"
                       % (", ".join(wrong), ", ".join(legs)))
    return True, "the draft flag of each of the %d rows equals the selector's answer on the legs %s" % (len(rows), ", ".join(legs))


def al_long_bad_row_check():
    """One row whose `s` is text is skipped alone: the HEAVY refusal stands, the row beside it is still refused, and that refusal's
    reason carries the table's unread line (the words `_long_suites` emits when it reads a table in part)."""
    import guard_merge
    import guard_stream
    root = os.path.join(ROOT, "al-long-bad-row")
    os.makedirs(os.path.join(root, ".github", "scripts"), exist_ok=True)
    shutil.copy(AL_SELECTOR, os.path.join(root, ".github", "scripts", "touched-tests.py"))
    table = {"measured": "2026-12-12", "files": {
        "lint/test_ci_job.py": {"s": "267", "leg": "linux", "n": 9, "src": "draft+queue", "draft": True},
        "skills/waiting-page/test_export_page.py": {"s": 142, "leg": "linux", "n": 3, "src": "queue", "draft": False},
    }}
    with open(os.path.join(root, ".github", "scripts", "suite-seconds.json"), "w", encoding="utf-8") as handle:
        json.dump(table, handle)
    saved_roots = guard_merge.settings_roots
    saved_heavy = list(guard_stream._HEAVY_SUITES)
    try:
        guard_merge.settings_roots = lambda: [root]
        del guard_stream._HEAVY_SUITES[:]
        heavy = guard_stream.agent_full_lint_hit("python3 hooks/test_guard.py", "")
        if heavy != "hooks/test_guard.py":
            return False, "with one row whose s is text, the HEAVY run of hooks/test_guard.py is not refused (got %r)" % heavy
        skipped = guard_stream.agent_full_lint_hit("python3 lint/test_ci_job.py", "")
        if skipped:
            return False, "with one row whose s is text, that row still refuses lint/test_ci_job.py (by %r)" % skipped
        beside = guard_stream.agent_full_lint_hit("python3 skills/waiting-page/test_export_page.py", "")
        if beside != "skills/waiting-page/test_export_page.py":
            return False, "with one row whose s is text, the row beside it is not refused (got %r)" % beside
        if "could not be read in full" not in guard_stream.agent_full_lint_reason(beside):
            return False, "the refusal beside a row whose s is text has no could-not-be-read line"
    finally:
        guard_merge.settings_roots = saved_roots
        guard_stream._HEAVY_SUITES[:] = saved_heavy
    return True, "a row whose s is text is skipped alone: the HEAVY refusal and the row beside it stand, and that refusal names the unread table"


def al_override_spends_check():
    """The owner's `override agent-full-lint` lifts the session's next refused full run, once: the way out for a run he asks for."""
    config = ov_config("al-override")
    session = "al-override-session"

    def run(seconds):
        return ov_call("Bash", {"command": "python3 hooks/test_guard.py"}, AL_CWD, config, session, seconds)

    def now():  # guard.log rows carry the real time, so the override is typed and spent on the real clock too
        return (datetime.now(timezone.utc) - OV_T0).total_seconds()

    ok, why = ov_story((("the run with no override", lambda: run(now()), "deny", AL_RULE),))
    if not ok:
        return ok, why
    note = ov_type(config, session, "override agent-full-lint", now())
    return ov_story((("the run after the owner's override", lambda: run(now()), "allow", AL_RULE),
                     ("the run after that, with the override spent", lambda: run(now()), "deny", AL_RULE)), note)


AL_LONG_CHECKS = (
    ("agent-full-lint: `override agent-full-lint` lifts one full run of the session, and is spent", al_override_spends_check),
    ("agent-full-lint: the family's text names a LONG suite beside its HEAVY suites", al_long_family_text_check),
    ("agent-full-lint: an unreadable suite-seconds table adds no refusal and keeps the HEAVY refusals", al_long_unreadable_check),
    ("agent-full-lint: one suite-seconds row whose s is text is skipped alone, and the row beside it is still refused", al_long_bad_row_check),
    ("agent-full-lint: no HEAVY member is listed in suite-seconds.json", al_long_no_heavy_check),
    ("agent-full-lint: each suite-seconds row's draft flag equals the selector's own answer", al_long_draft_flags_check),
)
# Section 40805 joins LOG_CHECKS_EXTRA before this section loads, so each check joins LOG_CHECKS here, with its family.
for _label, _check in AL_LONG_CHECKS:
    LOG_FAMILY[_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((_label, _check),)
    FIXTURELESS_CHECKS.add(_check)
