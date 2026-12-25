# section 6591
FAMILY = "stream"  # the check-timeout rule belongs with check-tail in the stream family
#
# A lane lint that sets a time limit is refused, in the background and in the foreground, at any limit (rule check-timeout).
# The merge tool's lint bound is gone (decision ci-job-caps), so no limit is safe to set. The limit is the `timeout` of the
# Bash or PowerShell tool input, in milliseconds. A call that sets no limit is not judged: it runs under the tool's default,
# 120000 ms in the foreground and 1800000 ms in the background (see THE NO LIMIT FORMS below).
FOREGROUND_MAX_MS = 600000  # the Bash tool's foreground limit
CHECK_TIMEOUT_HIGH_MS = 86400000  # one day: above any bound the merge tool ever had, so a rule that allowed it would fail here
# The refusal names the remedy: run the lint in the background, with no time limit. It never names the refused call's flag,
# bin/merge, its own limit, or the merge tool's bound: a refusal never names the forbidden target.
CHECK_TIMEOUT_REFUSED_NAMES = ("--lane-lint", "bin/merge", str(CHECK_TIMEOUT_LOW_MS))
CHECK_TIMEOUT_REFUSED_CARRIES = ("background", "no time limit")

# THE REFUSAL. A lane lint with a limit is refused in the background at any limit, and in the foreground at any limit.
add("check-timeout: a lane lint under run_in_background with a limit under the old bound is refused", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, run_in_background=True, timeout=CHECK_TIMEOUT_LOW_MS,
    description=TAIL_BG_UNTIL, carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES,
    command=CHECK_TIMEOUT_LINT)
add("check-timeout: a lane lint under run_in_background with a limit above the old bound is refused", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, run_in_background=True, timeout=CHECK_TIMEOUT_HIGH_MS,
    description=TAIL_BG_UNTIL, carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES,
    command=CHECK_TIMEOUT_LINT)
add("check-timeout: a lane lint under run_in_background with a limit of one ms is refused", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, run_in_background=True, timeout=1,
    description=TAIL_BG_UNTIL, carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES,
    command=CHECK_TIMEOUT_LINT)
add("check-timeout: a lane lint in the foreground at the tool maximum is refused", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, timeout=FOREGROUND_MAX_MS, carries=CHECK_TIMEOUT_REFUSED_CARRIES,
    lacks=CHECK_TIMEOUT_REFUSED_NAMES, command=CHECK_TIMEOUT_LINT)
add("check-timeout: a lane lint in the foreground with a limit under the old bound is refused", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, timeout=CHECK_TIMEOUT_LOW_MS, carries=CHECK_TIMEOUT_REFUSED_CARRIES,
    lacks=CHECK_TIMEOUT_REFUSED_NAMES, command=CHECK_TIMEOUT_LINT)
add("check-timeout: a lane lint in the foreground with a limit above the old bound is refused", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, timeout=CHECK_TIMEOUT_HIGH_MS, carries=CHECK_TIMEOUT_REFUSED_CARRIES,
    lacks=CHECK_TIMEOUT_REFUSED_NAMES, command=CHECK_TIMEOUT_LINT)
add("check-timeout: a PowerShell lane lint under run_in_background with a limit under the old bound is refused", "deny",
    CHECK_TIMEOUT_RULE, tool="PowerShell", cwd=NOGIT, run_in_background=True, timeout=CHECK_TIMEOUT_LOW_MS,
    description=TAIL_BG_UNTIL, carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES,
    command=CHECK_TIMEOUT_LINT)
add("check-timeout: a PowerShell lane lint under run_in_background with a limit above the old bound is refused", "deny",
    CHECK_TIMEOUT_RULE, tool="PowerShell", cwd=NOGIT, run_in_background=True, timeout=CHECK_TIMEOUT_HIGH_MS,
    description=TAIL_BG_UNTIL, carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES,
    command=CHECK_TIMEOUT_LINT)
add("check-timeout: the lane lint through verdict with a limit above the old bound under run_in_background is refused", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, run_in_background=True, timeout=CHECK_TIMEOUT_HIGH_MS,
    description=TAIL_BG_UNTIL, carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES,
    command="verdict " + CHECK_TIMEOUT_LINT)

# THE NO LIMIT FORMS. Ruling own-896-897-glued-amp-b, option b, loosens the refusals main added since Nov 11. A lane
# lint with no `timeout` is not refused, in the foreground or in the background: the call runs under the tool's
# default. Each form is a call the rule does not judge.
add("check-timeout: a lane lint in the foreground with no limit is allowed", "allow",
    cwd=NOGIT, command=CHECK_TIMEOUT_LINT)
add("check-timeout: a lane lint under run_in_background with no limit is allowed", "allow",
    cwd=NOGIT, run_in_background=True, description=TAIL_BG_UNTIL, command=CHECK_TIMEOUT_LINT)
add("check-timeout: the lane lint through verdict under run_in_background with no limit is allowed", "allow",
    cwd=NOGIT, run_in_background=True, description=TAIL_BG_UNTIL, command="verdict " + CHECK_TIMEOUT_LINT)
add("check-timeout: a PowerShell lane lint under run_in_background with no limit is allowed", "allow",
    tool="PowerShell", cwd=NOGIT, run_in_background=True, description=TAIL_BG_UNTIL, command=CHECK_TIMEOUT_LINT)

# THE MERGE TOOL'S BOUND IS NOT READ. A copy of the guard whose merge tool assigns no LINT_SECONDS still refuses a lane
# lint with a limit, in the foreground and in the background: the rule reads no bound to decide. The copy is the guard
# family with its merge tool beside it, the tool's own imports, and the bound's line replaced by a no-op.
# No verdict here depends on the copy's merge.py: a copy with merge.py alone gives the same verdict.
CHECK_TIMEOUT_NOBOUND_FOLDER = os.path.join(ROOT, "guard-no-lint-bound")
CHECK_TIMEOUT_NOBOUND_GUARD = os.path.join(CHECK_TIMEOUT_NOBOUND_FOLDER, "hooks", "guard.py")


import re  # the copy's bound line is edited below
import merge_tool_copy  # noqa: E402  the merge tool and the family files it loads by path (testing/merge_tool_copy.py)


def _build_no_lint_bound():
    folder = CHECK_TIMEOUT_NOBOUND_FOLDER
    hooks = os.path.join(folder, "hooks")
    os.makedirs(hooks, exist_ok=True)
    copy_guard_family(hooks)
    merge_tool_copy.copy_merge_tool(REPO, folder)  # merge.py and each family file it loads by path, so the copy loads
    with open(os.path.join(folder, "merge", "merge.py"), encoding="utf-8") as handle:
        text = handle.read()
    edited = re.sub(r'^(\s*)LINT_SECONDS = limits\.limit\("merge-lint-seconds"\)\s*$', r"\1pass", text, flags=re.M)
    with open(os.path.join(folder, "merge", "merge.py"), "w", encoding="utf-8") as handle:
        handle.write(edited)
    shutil.copytree(os.path.join(REPO, "actions", "ci-alarm"), os.path.join(folder, "actions", "ci-alarm"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "test_*"))
    shutil.copytree(os.path.join(REPO, "lint"), os.path.join(folder, "lint"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "test_*"))


lazy_fixture([CHECK_TIMEOUT_NOBOUND_GUARD], _build_no_lint_bound)
add("check-timeout: a lane lint in the foreground with a limit is refused when the merge tool has no lint bound", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, timeout=CHECK_TIMEOUT_LOW_MS, carries=CHECK_TIMEOUT_REFUSED_CARRIES,
    lacks=CHECK_TIMEOUT_REFUSED_NAMES, command=CHECK_TIMEOUT_LINT, guard=CHECK_TIMEOUT_NOBOUND_GUARD)
add("check-timeout: a lane lint under run_in_background with a limit is refused when the merge tool has no lint bound", "deny",
    CHECK_TIMEOUT_RULE, cwd=NOGIT, run_in_background=True, timeout=CHECK_TIMEOUT_HIGH_MS,
    description=TAIL_BG_UNTIL, carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES,
    command=CHECK_TIMEOUT_LINT, guard=CHECK_TIMEOUT_NOBOUND_GUARD)

# THE SPELLINGS THAT COUNT. Each is refused in the background under a limit. The roster is the one
# check_stage reads: merge, merge.cmd, the merge script run by python, and each of them behind a wrapper.
for _name, _command in (
    ("the bin path", "~/.claude/bin/merge --lane-lint 3270"),
    ("merge.cmd", "merge.cmd --lane-lint 3270"),
    ("the merge script run by python", "python merge/merge.py --lane-lint 3270"),
    ("the launcher run by python", "python merge/launch.py --lane-lint 3270"),
    ("the merge script run by uv", "uv run python merge/merge.py --lane-lint 3270"),
    ("merge behind an env assignment", "env FOO=1 merge --lane-lint 3270"),
    ("merge behind verdict with no pipe", "verdict merge --lane-lint 3270"),
    ("the incident line behind the bin path verdict", "~/.claude/bin/verdict ~/.claude/bin/merge --lane-lint 1476 2>&1"),
):
    add("check-timeout: %s under run_in_background with a limit is refused" % _name, "deny",
        CHECK_TIMEOUT_RULE, cwd=NOGIT, run_in_background=True, timeout=CHECK_TIMEOUT_LOW_MS,
        description=TAIL_BG_UNTIL, carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES,
        command=_command)

# THE RUNS NOT JUDGED. The rule reads only a lane lint. The other merge verbs, a check that is not the merge tool, and
# an ordinary command pass at a limit.
for _name, _command in (
    ("merge --review-record", "merge --review-record 3270"),
    ("merge --release-check", "merge --release-check 3270"),
    ("merge --confirm", "merge 3270 --confirm"),
    ("ci-job checks --lint, which is not the merge tool", "~/.claude/bin/ci-job checks --lint --base origin/main"),
    ("an ordinary command", "make check"),
):
    add("check-timeout: %s under run_in_background with a limit is allowed" % _name, "allow",
        cwd=NOGIT, run_in_background=True, timeout=CHECK_TIMEOUT_LOW_MS, description=TAIL_BG_UNTIL, command=_command)

# SCANNER PINS (rule building-scanner-respects-strings). A mention of the run in a comment, a quote, a heredoc, a commit
# message or a template literal is no run. A real run after such text is one. Each construct is pinned on its own, as
# the live-stream pins are.
for _name, _command in (
    ("a # inside quotes", 'echo "# merge --lane-lint 3270"'),
    ("a // inside quotes", 'echo "x // merge --lane-lint"'),
    ("a /* inside quotes", 'echo "/* merge --lane-lint 3270"'),
    ("a multi-line quote", 'echo "first line\nmerge --lane-lint 3270\nlast line"'),
    ("a lone apostrophe in quotes", 'echo "don\'t merge --lane-lint"'),
    ("a heredoc body", "cat <<'EOF'\nmerge --lane-lint 3270\nEOF"),
    ("a commit message", VCS + ' commit -m "merge --lane-lint 3270 under a low limit"'),
    ("a multi-line template literal in single quotes", "node -e 'const s = `\nmerge --lane-lint 3270\n`'"),
):
    add("check-timeout: scanner: " + _name + " is no run", "allow", cwd=NOGIT, run_in_background=True,
        timeout=CHECK_TIMEOUT_LOW_MS, description=TAIL_BG_UNTIL, command=_command)
for _name, _command in (
    ("a lone apostrophe in quotes", 'echo "it\'s"; merge --lane-lint 1'),
    ("a # inside quotes", 'echo "# x"; merge --lane-lint 1'),
    ("a // inside quotes", 'echo "a // b"; merge --lane-lint 1'),
    ("a /* inside quotes", 'echo "/* x"; merge --lane-lint 1'),
    ("a multi-line quote", 'echo "a\nb"\nmerge --lane-lint 1'),
    ("a lone apostrophe in plain text", "echo don't; merge --lane-lint 1"),
    ("a heredoc body", "cat <<'EOF'\nnote\nEOF\nmerge --lane-lint 1"),
    ("a commit message with an apostrophe", VCS + ' commit -m "it\'s done"; merge --lane-lint 1'),
):
    add("check-timeout: scanner: a run after " + _name + " is refused", "deny", CHECK_TIMEOUT_RULE, cwd=NOGIT,
        run_in_background=True, timeout=CHECK_TIMEOUT_LOW_MS, description=TAIL_BG_UNTIL,
        carries=CHECK_TIMEOUT_REFUSED_CARRIES, lacks=CHECK_TIMEOUT_REFUSED_NAMES, command=_command)


# THE REMEDY NAMES NO TARGET (the stack refusal's style: stack_reason_hygiene_case). The guard's printed reason is read
# for each refusal form, not the constant alone: the reason names the background form and that no time limit is set,
# and it names none of the parts of the refused call (its flag, bin/merge, its limit) or the merge tool's bound. Each
# problem names one cause.
CHECK_TIMEOUT_HYGIENE_REFUSALS = (
    ("a background lane lint with a limit under the old bound", "Bash", CHECK_TIMEOUT_LINT, True, CHECK_TIMEOUT_LOW_MS),
    ("a PowerShell lane lint in the background", "PowerShell", CHECK_TIMEOUT_LINT, True, CHECK_TIMEOUT_LOW_MS),
    ("a verdict-wrapped lane lint in the background", "Bash", "verdict " + CHECK_TIMEOUT_LINT, True,
     CHECK_TIMEOUT_LOW_MS),
)
CHECK_TIMEOUT_HYGIENE_NAMED_BOUND = ("LINT_SECONDS", "PUSHED_HEAD_WAIT_MINUTES", str(CHECK_TIMEOUT_HIGH_MS))


def check_timeout_hygiene_case():
    """CLAUDE.md: "A refusal's printed remedy never names the forbidden target."

    The refused call is the forbidden target here: its flag, bin/merge and its own limit. The bound is the merge tool's
    and no part of the remedy. The remedy must point at the background run with no time limit, so an agent that reads
    it runs the lint correctly.
    """
    problems = []
    for label, tool, command, background, timeout in CHECK_TIMEOUT_HYGIENE_REFUSALS:
        tool_input = {"command": command, "description": TAIL_BG_UNTIL}
        if background:
            tool_input["run_in_background"] = True
        if timeout is not None:
            tool_input["timeout"] = timeout
        got, reason = decide({"raw": None, "tool": tool, "cwd": NOGIT, "session": None,
                              "env_path": None, "tool_input": tool_input})
        if got != "deny":
            problems.append("%s: expected deny, got %s" % (label, got))
            continue
        if CHECK_TIMEOUT_RULE not in reason:
            problems.append("%s: the refusal does not name rule %s" % (label, CHECK_TIMEOUT_RULE))
        if "background" not in reason:
            problems.append("%s: the refusal does not say to run in the background" % label)
        if "no time limit" not in reason:
            problems.append("%s: the refusal does not say to run with no time limit" % label)
        if "`~/.claude/bin/verdict <cmd>`" not in reason:
            problems.append("%s: the command to run does not name verdict by its installed path" % label)
        if re.search(r"(?<!\.claude/)bin/verdict", reason):
            problems.append("%s: the refusal names verdict by a bin/ path that only this repo has" % label)
        for fragment in CHECK_TIMEOUT_REFUSED_NAMES + CHECK_TIMEOUT_HYGIENE_NAMED_BOUND:
            if fragment in reason:
                problems.append("%s: the refusal names %r, part of the refused call or the bound" % (label, fragment))
    if problems:
        return False, "; ".join(problems)
    return True, "%d refusals name the background run with no time limit, and none names the refused call or the bound" % len(
        CHECK_TIMEOUT_HYGIENE_REFUSALS)
