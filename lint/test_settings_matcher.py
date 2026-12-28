#!/usr/bin/env python3
"""The PreToolUse matcher that routes to hooks/guard.py must cover every tool the guard judges, except start_session.
start_session is checked after the call, by its PostToolUse audit (roadmap step start-session-not-pretooluse). A PreToolUse
matcher that covers it makes the desktop app show the "Allow Claude to start the session?" card on every start, even in
Bypass (anthropics/claude-code#103832). Run: python3 lint/test_settings_matcher.py. Without Workflow in the matcher,
the guard's agent-model-floor never sees those calls.
It also pins the page-tool names in settings.json's permissions.allow: cloud page writes must not ask,
and ArtifactComments posts visible text, so it stays asking.
"""
import ast, fnmatch, glob, io, json, os, re, sys, tokenize, unittest
from unittest import mock
from _transcript import SEND_TOOLS  # the one list of send tools (lint/_transcript.py), read, never copied

SETTINGS = os.environ.get("SETTINGS_UNDER_TEST") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "settings.json")

CALL_JUDGE = os.environ.get("CALL_JUDGE_UNDER_TEST") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "hooks", "call_judge.py")


def call_judge_module():
    """hooks/call_judge.py loaded as its own module: its JUDGES, its constants and its spawn_timeout().
    CALL_JUDGE_UNDER_TEST points the test at another copy (a red run on a wrong model constant)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("call_judge_under_test", CALL_JUDGE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def call_judge_judges():
    """JUDGES of hooks/call_judge.py: tool name -> (prompt, model, timeout, rule, fallback). The Agent spawn
    judge and the AskUserQuestion reviewer live there, as one command hook, so an owner override can lift them."""
    return dict(call_judge_module().JUDGES)


sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "testing"))
import cost_probe  # noqa: E402  the shared judge time (testing/cost_probe.py)


def hooks_module(name):
    """A module of hooks/, found beside CALL_JUDGE, so a red-run copy imports its own copy of it."""
    import importlib
    hooks = os.path.dirname(os.path.abspath(CALL_JUDGE))
    if hooks not in sys.path:
        sys.path.insert(0, hooks)
    return importlib.import_module(name)


def judge_rows_here():
    """{row key: (model, effort)} of this checkout's model record, read as the judges read it (guard_agent_spawn.judge_rows).
    {} when the record reads no rows."""
    return hooks_module("guard_agent_spawn").judge_rows(os.path.dirname(SETTINGS)) or {}


def judge_model(key):
    """The model of the row `key` names in this checkout's record, or None when the record holds no such row."""
    row = judge_rows_here().get(key.lower())
    return row[0] if row else None


# The row a judge with no limit of its own reads (call_judge.spawn_timeout). Named here, not read from call_judge, so the
# test cannot agree with a wrong constant there.
COMMAND_HOOK_ROW = "command-hook-timeout"


def inner_limits():
    """Each limit inside the call_judge hook, name -> seconds: a judge's model call, as call_timeout reads it at the hook's
    start (a None limit in JUDGES is that read; the clock is pinned, so no time has elapsed), and the past-ruling check's
    git read, which runs in the same hook process."""
    module = call_judge_module()
    with mock.patch("time.monotonic", return_value=0.0):
        found = {tool: row[2] if row[2] is not None else module.call_timeout(tool, 0.0) for tool, row in module.JUDGES.items()}
    found["past-ruling git read"] = hooks_module("limits").limit("hook-read-silence-seconds")
    return found


def fail_closed_tools():
    """The tools whose model call refuses a question on a timeout (call_judge.unvetted): the question and page judges.
    A spawn judge fails open on a timeout, so it is not here."""
    module = call_judge_module()
    return sorted(tool for tool, row in module.JUDGES.items() if row[3] == module.QUESTION_RULE)


def fail_closed_limit_at(tool, started, now):
    """The seconds one fail-closed judge may wait, its hook started at `started` and it is now `now` (time.monotonic
    readings). A judge that waits the row's time left gives call_timeout's answer. A judge that still carries a fixed
    number keeps that number at every moment, which the caller shows outliving the hook's cut."""
    module = call_judge_module()
    fixed = module.JUDGES[tool][2]
    if fixed is not None:
        return fixed
    with mock.patch("time.monotonic", return_value=now):
        return module.call_timeout(tool, started)


def call_judge_entries():
    """The PreToolUse entries whose command hook runs call_judge.py."""
    with open(SETTINGS, encoding="utf-8") as f:
        pre = json.load(f)["hooks"]["PreToolUse"]
    return [(e, h) for e in pre for h in e["hooks"]
            if h.get("type") == "command" and "call_judge.py" in h.get("command", "")]


def guard_matchers():
    entries = json.load(open(SETTINGS))["hooks"]["PreToolUse"]
    return [e["matcher"] for e in entries
            if any("guard.py" in h.get("command", "") for h in e["hooks"])]


SHARED_NAMES = os.environ.get("SHARED_NAMES_UNDER_TEST") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "hooks", "shared_names.py")


def shared_names_module():
    """hooks/shared_names.py. SHARED_NAMES_UNDER_TEST points the test at another copy (a red run on a stand-in list)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("shared_names_under_test", SHARED_NAMES)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def remote_outward_tools():
    """REMOTE_OUTWARD_TOOLS, the one home of the claude-code-remote tools an agent may not call."""
    return tuple(shared_names_module().REMOTE_OUTWARD_TOOLS)


class RemoteOutwardMatcher(unittest.TestCase):
    def test_guard_matcher_covers_every_outward_tool(self):
        # The guard refuses an agent's call to each outward tool, so the guard's matcher must see every one.
        # The list is read from its one home, never copied into this file.
        tools = remote_outward_tools()
        self.assertTrue(tools, "REMOTE_OUTWARD_TOOLS is empty: the matcher has no outward list to check")
        matchers = guard_matchers()
        self.assertTrue(matchers, "no guard.py entry in settings.json PreToolUse")
        for tool in tools:
            with self.subTest(tool=tool):
                self.assertTrue(tool.startswith("mcp__claude-code-remote__"),
                                "%r is not a full claude-code-remote tool name" % tool)
                self.assertTrue(any(re.fullmatch(m, tool) for m in matchers),
                                "no guard matcher covers %s" % tool)


# Every tool a guard judges. The guard.py entry's matcher must match each one, or the guard never sees that call.
HOOKS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
GUARD_SOURCE = os.path.join(HOOKS, "guard.py")
GUARD_MERGE_SOURCE = os.path.join(HOOKS, "guard_merge.py")
# The constants that name the tools each file dispatches on, read by import and never copied here.
# READ_ONLY_TOOLS is left out: guard.py returns at once for Read and Grep ("no rule judges them"), so a matcher
# that skips them is right, and requiring them would be a false alarm. decision_watch's MERGE_TOOLS is left out
# too: no PreToolUse entry runs decision_watch.py, and its mod reads the tool calls from the transcript after a turn.
GUARD_NAMES = ("SPAWN_TOOLS", "START_TOOLS", "SESSION_TOOL", "CREATE_SESSION_TOOL", "SIM_MCP", "PAGE_TOOL",
               "DATA_TOOL", "REMOTE_OUTWARD_TOOLS", "SHELL_TOOLS", "WRITE_TOOLS")
MERGE_NAMES = ("MERGE_TOOLS", "TRUST_TOOLS", "ARCHIVE_TOOL", "BRIEF_TOOL")
# The six GitHub MCP write tools the owner named. Each one must be matched, whether or not a guard judges it yet.
GITHUB_WRITE_TOOLS = tuple("mcp__github__" + short for short in (
    "merge_pull_request", "create_pull_request", "push_files", "create_or_update_file", "delete_file",
    "update_pull_request"))
# The two GitHub comment tools a review record is posted by. Rules review-log-form and review-log-sha judge
# their body, so the guard's matcher must see both (the body is the record's form, read by merge/merge.py).
GITHUB_COMMENT_TOOLS = tuple("mcp__github__" + short for short in ("add_issue_comment", "update_issue_comment"))
# The GitHub tool that arms auto-merge on a pull request. The merge it arms is judged as merge_pull_request is, so the
# guard's matcher must see the call. Kept apart from GITHUB_WRITE_TOOLS, which is the six the owner named.
GITHUB_AUTO_MERGE_TOOLS = ("mcp__github__enable_pr_auto_merge",)


def load_hook(name, path):
    """Import one hook file by path. hooks/ goes first on sys.path, so its sibling imports resolve."""
    import importlib.util
    if HOOKS not in sys.path:
        sys.path.insert(0, HOOKS)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def flatten(value):
    """A tool-name constant as a list of names: one string, or a tuple of strings and tuples."""
    if isinstance(value, str):
        return [value]
    return [name for part in value for name in flatten(part)]


def literal_names(side):
    """The string constants a comparison side holds: one constant, or the constants of a tuple, list or set of them."""
    if isinstance(side, ast.Constant) and isinstance(side.value, str):
        return [side.value]
    if isinstance(side, (ast.Tuple, ast.List, ast.Set)):
        return [name for elt in side.elts for name in literal_names(elt)]
    return []


def compared_with_tool(source):
    """The string constants compared with `tool` in one source text (==, !=, in, not in). ast parses code only, so a
    name inside a string or a comment is never read as a comparison."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Compare):
            continue
        sides = [node.left] + node.comparators
        if not any(isinstance(side, ast.Name) and side.id == "tool" for side in sides):
            continue
        for side in sides:
            found.update(literal_names(side))
    return found


# Files where `tool` is the PreToolUse tool name, so each string compared with it is a tool name. The other guard_*.py
# files reuse `tool` for a shell word (`pkill` in guard_kill.py, `ps` in guard_argv.py), so only their GitHub names count.
TOOL_NAME_FILES = ("guard.py", "guard_merge.py")


def judged_names_in_guard_files():
    """Every tool name that guard.py or a guard_*.py rule family compares with `tool`."""
    found = set()
    for path in glob.glob(os.path.join(HOOKS, "guard*.py")):
        with open(path, encoding="utf-8") as f:
            names = compared_with_tool(f.read())
        if os.path.basename(path) not in TOOL_NAME_FILES:
            names = {name for name in names if name.startswith("mcp__github__")}
        found |= names
    return found


class JudgedToolMatcher(unittest.TestCase):
    """The guard.py PreToolUse entry's matcher covers every tool the guard family judges."""

    def setUp(self):
        self.matchers = guard_matchers()

    def unmatched(self, tools):
        return [tool for tool in tools if not any(re.fullmatch(m, tool) for m in self.matchers)]

    def judged_tools(self):
        guard = load_hook("guard_judged", GUARD_SOURCE)
        merge = load_hook("guard_merge_judged", GUARD_MERGE_SOURCE)
        names = []
        for module, constants in ((guard, GUARD_NAMES), (merge, MERGE_NAMES)):
            for constant in constants:
                self.assertTrue(hasattr(module, constant),
                                "%s has no %s: a renamed constant hides its tools from this test"
                                % (os.path.basename(module.__file__), constant))
                names += flatten(getattr(module, constant))
        names += list(GITHUB_WRITE_TOOLS) + sorted(judged_names_in_guard_files())
        # start_session is judged after the call, by its PostToolUse audit, so no PreToolUse matcher may cover it
        # (StartSessionNotPreToolUse). It is left out by value, since START_TOOLS names it as well as SESSION_TOOL.
        return sorted(set(names) - {guard.SESSION_TOOL})

    def test_guard_matcher_covers_every_judged_tool(self):
        self.assertTrue(self.matchers, "no guard.py entry in settings.json PreToolUse")
        self.assertTrue(judged_names_in_guard_files(),
                        "the scan found no tool name compared with `tool` in the guard files: the scan is broken")
        missed = self.unmatched(self.judged_tools())
        if missed:
            self.fail("no guard matcher covers: %s" % ", ".join(missed))

    def test_guard_files_scan_leaves_out_shell_words(self):
        # Scope first: the scan reads guard.py's string comparisons at all. Then guard_kill.py's and guard_argv.py's
        # shell words are left out, since their `tool` is no tool name.
        with open(GUARD_SOURCE, encoding="utf-8") as f:
            self.assertTrue(compared_with_tool(f.read()), "guard.py has no string compared with `tool`: nothing is read")
        found = judged_names_in_guard_files()
        for word in ("pkill", "ps", "npm"):
            with self.subTest(word=word):
                self.assertNotIn(word, found, "the scan reads the shell word %r as a tool name" % word)

    def test_guard_matcher_covers_the_six_github_write_tools(self):
        self.assertTrue(self.matchers, "no guard.py entry in settings.json PreToolUse")
        missed = self.unmatched(GITHUB_WRITE_TOOLS)
        if missed:
            self.fail("no guard matcher covers: %s" % ", ".join(missed))

    def test_guard_matcher_covers_the_github_comment_tools(self):
        self.assertTrue(self.matchers, "no guard.py entry in settings.json PreToolUse")
        missed = self.unmatched(GITHUB_COMMENT_TOOLS)
        if missed:
            self.fail("no guard matcher covers: %s" % ", ".join(missed))

    def test_guard_matcher_covers_the_auto_merge_tool(self):
        self.assertTrue(self.matchers, "no guard.py entry in settings.json PreToolUse")
        missed = self.unmatched(GITHUB_AUTO_MERGE_TOOLS)
        if missed:
            self.fail("no guard matcher covers: %s" % ", ".join(missed))

    def test_scan_reads_code_and_not_strings_or_comments(self):
        # Each line is a real comparison, or text that only looks like one: a comment line, a trailing comment, a
        # comment opener (#, /*, //) in a string, a multi-line string, a lone quote in text, and a comparison with
        # another name.
        sample = "\n".join([
            'if tool == "mcp__github__planted_eq": pass',
            'if tool in ("mcp__github__planted_in_a",',
            '            "mcp__github__planted_in_b"): pass',
            'if name == "mcp__github__not_a_tool": pass',
            'TEXT = "# tool == \'mcp__github__hash_in_string\'"',
            'NOTE = """',
            'if tool == "mcp__github__in_a_string": pass',
            'if tool == "Edit": pass',
            '"""',
            'WORDS = "don\'t"',
            'OPEN, FOUND = "/*", tool == "mcp__github__after_block_opener"',
            'URL, FOUND2 = "http://x", tool == "mcp__github__after_double_slash"',
            '# if tool == "mcp__github__in_a_comment": pass',
            '# if tool == "Bash": pass',
            'FLAG = tool == "mcp__github__before_trailing_comment"  # tool == "mcp__github__in_trailing_comment"',
            'if tool == "mcp__github__after_lone_quote": pass',
            'if tool not in ("Skill", "ExitWorktree"): pass',
            'if tool != "Write": pass',
        ])
        self.assertEqual(compared_with_tool(sample), {
            "mcp__github__planted_eq", "mcp__github__planted_in_a", "mcp__github__planted_in_b",
            "mcp__github__after_block_opener", "mcp__github__after_double_slash",
            "mcp__github__before_trailing_comment", "mcp__github__after_lone_quote",
            "Skill", "ExitWorktree", "Write"})

    def test_scan_of_empty_source_finds_nothing(self):
        self.assertEqual(compared_with_tool(""), set())


# A SHELL CALL READS THE SAME IN BASH AND POWERSHELL. The names of the shell tools have one home, shared_names.SHELL_TOOLS.
# A comparison with "Bash" alone skips every PowerShell call, and a second literal pair drifts from the home.
REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SHELL_SCAN_FOLDERS = ("hooks", "lint", "merge", "janitor", "skills")
SHELL_NAMES_HOME = "hooks/shared_names.py"
BASH_ONLY = re.compile(r"#\s*bash-only:\s*\S")   # the marker of a site that is Bash alone on purpose, with its reason


def shell_name_faults(source):
    """[(line, what)] for each shell-tool name read in `source` that skips PowerShell or copies the home's list:
    - a comparison with "Bash" alone (==, !=, or in / not in a collection that holds it alone), unless a `# bash-only:
      <reason>` comment stands on one of the comparison's lines;
    - a literal tuple, list or set holding "Bash" and "PowerShell", unless it stands in an `except` handler and equals the
      pair: the fallback of a file that must load with no file of ours.
    ast reads code and tokenize reads comments, so text inside a string is neither."""
    marked = {token.start[0] for token in tokenize.generate_tokens(io.StringIO(source).readline)
              if token.type == tokenize.COMMENT and BASH_ONLY.match(token.string)}
    tree = ast.parse(source)
    fallbacks = {id(node) for handler in ast.walk(tree) if isinstance(handler, ast.ExceptHandler)
                 for node in ast.walk(handler)
                 if isinstance(node, (ast.Tuple, ast.List, ast.Set)) and sorted(literal_names(node)) == ["Bash", "PowerShell"]}
    faults = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            sides = [node.left] + node.comparators
            alone = any(
                literal_names(side) == ["Bash"] and (isinstance(op, (ast.Eq, ast.NotEq))
                                                     or (isinstance(op, (ast.In, ast.NotIn)) and not isinstance(side, ast.Constant)))
                for op, left, right in zip(node.ops, sides, sides[1:]) for side in (left, right))
            if alone and not marked.intersection(range(node.lineno, node.end_lineno + 1)):
                faults.append((node.lineno, "compares a tool name with Bash alone"))
        elif isinstance(node, (ast.Tuple, ast.List, ast.Set)) and id(node) not in fallbacks:
            if {"Bash", "PowerShell"} <= {e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}:
                faults.append((node.lineno, "copies the pair of shell tool names"))
    return sorted(faults)


def shell_scan_files():
    """The product .py files of SHELL_SCAN_FOLDERS, as repo paths with `/`. Test files and the home are left out."""
    found = []
    for folder in SHELL_SCAN_FOLDERS:
        for path in glob.glob(os.path.join(REPO, folder, "**", "*.py"), recursive=True):
            name = os.path.relpath(path, REPO).replace(os.sep, "/")
            base = os.path.basename(path)
            if (name != SHELL_NAMES_HOME and base != "conftest.py" and not base.startswith("test_")
                    and not base.endswith("_test.py") and not {"guard.d", "node_modules"} & set(name.split("/"))):
                found.append(name)
    return sorted(found)


class ShellToolNames(unittest.TestCase):
    def test_no_product_file_skips_powershell_or_copies_the_pair(self):
        # Mistake it stops: eight sites compared a tool name with "Bash" alone, so a push, a merge, a failed
        # `gh pr merge`, a memory write and a route row were each unread when PowerShell ran them.
        files = shell_scan_files()
        self.assertIn("lint/report_guard.py", files, "scope: the scan does not reach lint/report_guard.py")
        self.assertIn("skills/project-ops/scripts/count_handoffs.py", files, "scope: the scan does not reach skills/")
        found = []
        for name in files:
            with open(os.path.join(REPO, name), encoding="utf-8") as f:
                found += ["%s:%d %s" % (name, line, what) for line, what in shell_name_faults(f.read())]
        if found:
            self.fail("use shared_names.SHELL_TOOLS, or mark a Bash-only site `# bash-only: <reason>`:\n" + "\n".join(found))

    def test_the_shell_tool_names_live_in_shared_names(self):
        self.assertEqual(sorted(getattr(shared_names_module(), "SHELL_TOOLS", ())), ["Bash", "PowerShell"],
                         "shared_names.SHELL_TOOLS does not hold the two shell tools")

    def test_shell_scan_reads_code_and_not_strings_or_comments(self):
        sample = "\n".join([
            'a = name == "Bash"',                                       # 1
            'b = "Bash" != payload.get("tool_name")',                   # 2
            'c = name in ("Bash",)',                                    # 3
            'PAIR = ("Bash", "PowerShell")',                            # 4
            'MORE = ["Read", "PowerShell", "Bash"]',                    # 5
            'd = name == "Bash"  # bash-only: only Bash sends it',      # 6, marked
            'e = name == "Bash"  # bash-only:',                         # 7, no reason
            'f = (name == "Bash", "# bash-only: in a string")',         # 8
            'TEXT = "# tool == \'Bash\' /* // (\'Bash\', \'PowerShell\')"',
            'NOTE = """',
            'if tool == "Bash": pass',
            '"""',
            'WORDS = "don\'t"',
            'OPEN, g = "/*", tool == "Bash"',                           # 14
            'URL, h = "http://x", tool == "Bash"',                      # 15
            '# if tool == "Bash": pass',
            'i = "Bash" in frontmatter_tools',                          # a membership in a value, not a tool-name test
            'j = tool == "PowerShell"',                                 # the shell kind
            'record("Bash", "noted")',
            'try:',
            '    from shared_names import SHELL_TOOLS',
            'except ImportError:',
            '    SHELL_TOOLS = ("Bash", "PowerShell")',
        ])
        self.assertEqual([line for line, _ in shell_name_faults(sample)], [1, 2, 3, 4, 5, 7, 8, 14, 15])

    def test_shell_scan_of_empty_source_finds_nothing(self):
        self.assertEqual(shell_name_faults(""), [])


class Matcher(unittest.TestCase):
    def test_guard_matcher_covers_model_floor_tools(self):
        # start_session is not listed: its model floor is checked after the call (StartSessionNotPreToolUse).
        matchers = guard_matchers()
        self.assertTrue(matchers)
        for tool in ("Agent", "Task", "Workflow"):
            with self.subTest(tool=tool):
                self.assertTrue(any(re.fullmatch(m, tool) for m in matchers))

    def test_guard_matcher_covers_lane_effort_tool(self):
        # Rule lane-effort-pin reads the create_session call that starts a lane, so the guard must see it.
        matchers = guard_matchers()
        self.assertTrue(matchers)
        tool = "mcp__claude-code-remote__create_session"
        self.assertTrue(any(re.fullmatch(m, tool) for m in matchers),
                        "no guard matcher covers %s: %r" % (tool, matchers))

    def test_guard_matcher_covers_exit_worktree(self):
        # Rule session-home deletes a session's record on ExitWorktree, so the guard must see that call.
        matchers = guard_matchers()
        self.assertTrue(any(re.fullmatch(m, "ExitWorktree") for m in matchers),
                        "no guard matcher covers ExitWorktree: %r" % matchers)

    def test_guard_matcher_covers_artifact(self):
        # Rule page-stale refuses a waiting-page publish made by the Artifact tool, so the guard must see that call.
        # The page writer's claude-artifacts db tools write the same items as ArtifactData, so the guard must see
        # their writes too (db_write, db_write_files, db_str_replace and db_delete: guard.py reads a delete as a write).
        # A cloud session publishes the page with publish_files or publish_version, which page-stale judges too.
        matchers = guard_matchers()
        self.assertTrue(any(re.fullmatch(m, "Artifact") for m in matchers),
                        "no guard matcher covers Artifact: %r" % matchers)
        # The names have one home, shared_names.PAGE_HOOK_TOOLS (ruling own-tool-name-translator).
        listed = {name for m in matchers for name in m.split("|") if name == "ArtifactData" or "__db_" in name}
        self.assertEqual(listed, set(getattr(shared_names_module(), "PAGE_HOOK_TOOLS", ())),
                         "the guard matchers' page tools differ from PAGE_HOOK_TOOLS")
        for tool in ("mcp__claude-artifacts__publish_files", "mcp__claude-artifacts__publish_version"):
            with self.subTest(tool=tool):
                self.assertTrue(any(re.fullmatch(m, tool) for m in matchers),
                                "no guard matcher covers %s: %r" % (tool, matchers))

    def test_guard_matcher_covers_artifact_comments(self):
        # Rule page-thread-reply refuses a reply into a comment thread on the waiting page, made by the
        # ArtifactComments tool, so the guard must see that call. Matchers are whole-name regexes, so
        # Artifact and ArtifactData do not reach it.
        matchers = guard_matchers()
        self.assertTrue(any(re.fullmatch(m, "ArtifactComments") for m in matchers),
                        "no guard matcher covers ArtifactComments: %r" % matchers)

    def test_guard_matcher_covers_trust_card_tools(self):
        # Rule trust-card-in-build refuses these two calls in every session, so the first guard.py
        # matcher must fire on both full tool names.
        matcher = guard_matchers()[0]
        for tool in ("mcp__claude-code-remote__confirm_repository_trust",
                     "mcp__claude-code-remote__request_computer_folder"):
            with self.subTest(tool=tool):
                self.assertTrue(re.fullmatch(matcher, tool), "the first guard matcher does not cover %s: %r" % (tool, matcher))

    def test_guard_matcher_covers_send_message(self):
        # Rule lane-one-topic refuses a brief sent to a lane of another topic, so a guard matcher must see send_message.
        matchers = guard_matchers()
        tool = "mcp__claude-code-remote__send_message"
        self.assertTrue(any(re.fullmatch(m, tool) for m in matchers),
                        "no guard matcher covers %s: %r" % (tool, matchers))

    def test_guard_matcher_covers_mcp_run_trigger(self):
        # Rule run-cancel judges a cancel of a CI run made by the MCP call actions_run_trigger with method cancel_workflow_run,
        # so a guard matcher must see that call.
        matchers = guard_matchers()
        tool = "mcp__github__actions_run_trigger"
        self.assertTrue(any(re.fullmatch(m, tool) for m in matchers),
                        "no guard matcher covers %s: %r" % (tool, matchers))

    def test_guard_matcher_covers_mcp_update_pull_request(self):
        # Rule ready-mcp-mark-guard refuses marking a pull request ready by MCP update_pull_request draft:false, so a guard matcher must see that call.
        matchers = guard_matchers()
        tool = "mcp__github__update_pull_request"
        self.assertTrue(any(re.fullmatch(m, tool) for m in matchers),
                        "no guard matcher covers %s: %r" % (tool, matchers))

    def test_guard_matcher_covers_sendmessage(self):
        # Rule sendmessage-session-id refuses a SendMessage that names a cloud session, so a guard matcher must see it.
        matchers = guard_matchers()
        self.assertTrue(matchers)
        tool = "SendMessage"
        self.assertTrue(any(re.fullmatch(m, tool) for m in matchers),
                        "no guard matcher covers %s: %r" % (tool, matchers))

    def test_session_start_hook_matcher_covers_compact(self):
        # After a compaction the start hook must run, so the session learns its hooks lag main.
        with open(SETTINGS, encoding="utf-8") as f:
            entries = json.load(f)["hooks"]["SessionStart"]
        starts = [e for e in entries if any("/hooks/session_start.sh" in h.get("command", "") for h in e.get("hooks", []))]
        self.assertEqual(len(starts), 1, "want one SessionStart entry running session_start.sh, found %d" % len(starts))
        matcher = starts[0].get("matcher", "")
        for source in ("startup", "resume", "compact"):
            with self.subTest(source=source):
                self.assertTrue(covers(starts[0], source),
                                "the session_start.sh SessionStart matcher %r does not cover %s" % (matcher, source))

    def test_a_forked_launcher_session_keeps_its_role_file(self):
        # Ruling: a fork keeps its role. The session_start.sh entry writes the launcher's role file, so its matcher must cover fork.
        with open(SETTINGS, encoding="utf-8") as f:
            entries = json.load(f)["hooks"]["SessionStart"]
        starts = [e for e in entries if any("/hooks/session_start.sh" in h.get("command", "") for h in e.get("hooks", []))]
        self.assertEqual(len(starts), 1, "want one SessionStart entry running session_start.sh, found %d" % len(starts))
        matcher = starts[0].get("matcher", "")
        self.assertTrue(covers(starts[0], "fork"),
                        "the session_start.sh SessionStart matcher %r does not cover fork: a forked launcher session keeps no role file" % matcher)

    def test_cloud_pull_session_start_entry_does_not_match_compact(self):
        # A compaction mid-task must not run the cloud pull: it would move main and reinstall the pin under the session.
        # The entry is found by its pin install, merge/install_from_main.sh, which only the cloud pull runs.
        with open(SETTINGS, encoding="utf-8") as f:
            entries = json.load(f)["hooks"]["SessionStart"]
        pulls = [e for e in entries if any("merge/install_from_main.sh" in h.get("command", "") for h in e.get("hooks", []))]
        self.assertEqual(len(pulls), 1, "want one SessionStart entry running merge/install_from_main.sh, found %d" % len(pulls))
        matcher = pulls[0].get("matcher", "")
        self.assertFalse(covers(pulls[0], "compact"), "the cloud-pull SessionStart matcher %r covers compact" % matcher)
        self.assertTrue(covers(pulls[0], "startup"), "the cloud-pull SessionStart matcher %r does not cover startup" % matcher)
        self.assertTrue(covers(pulls[0], "resume"), "the cloud-pull SessionStart matcher %r does not cover resume" % matcher)


def pre_tool_covers(matcher, tool):
    """True when a PreToolUse matcher covers `tool` in any form the harness may read: an absent or empty matcher and
    "*" cover every tool; any other matcher is a regex, which covers the tool when it matches the whole name (a pipe
    list is one such regex) or matches anywhere in the name."""
    if matcher in (None, "", "*"):
        return True
    return re.fullmatch(matcher, tool) is not None or re.search(matcher, tool) is not None


START_SESSION = "mcp__ccd_session__start_session"
START_SESSION_WORD = START_SESSION.split("__")[-1]
PLAIN_LIST = re.compile(r"[A-Za-z0-9_|, -]+")


# The desktop app reads a regex PreToolUse matcher as possibly reaching start_session, whether or not it matches. Owner,
# 18:30 CST Dec 3, 2026: with only the `|mcp__(?!...)` alternative removed, a Bypass session started a side session with
# no card; with it present, the card shows. Decision start-session-not-pretooluse. The covers scan above judges by
# match, so a regex that matches nothing passes it. The two scans below judge the form and the name instead.
def plain_list_fault(matcher):
    """The one reason a PreToolUse matcher is not a plain |-separated list of exact tool names, or None when it is one.
    An absent matcher, "" and "*" cover every tool; any other matcher with a character outside PLAIN_LIST is a regex."""
    if matcher in (None, ""):
        return "absent or empty"
    if matcher == "*":
        return "*"
    if PLAIN_LIST.fullmatch(matcher) is None:
        return "a regex"
    return None


def names_start_session(matcher):
    """True when the matcher text names the tool in any form, a negative lookahead included."""
    return matcher is not None and START_SESSION_WORD in matcher


class StartSessionNotPreToolUse(unittest.TestCase):
    """No PreToolUse entry covers start_session, in any form. The desktop app counts any non-built-in PreToolUse hook
    whose matcher covers the tool as an ask rule, so the "Allow Claude to start the session?" card shows on every
    start, even in Bypass, and even when the hook answers allow (anthropics/claude-code#103832). The start checks run
    at PostToolUse instead (the start-session audit section in tests/guard/)."""

    def test_no_pretooluse_matcher_covers_start_session(self):
        entries = pre_tool_entries()
        self.assertTrue(entries, "no PreToolUse entries in settings.json: the scan reads nothing")
        for index, entry in enumerate(entries):
            matcher = entry.get("matcher")
            for tool in (START_SESSION, "mcp__start-lane__start_lane"):
                with self.subTest(entry=index, tool=tool):
                    self.assertFalse(pre_tool_covers(matcher, tool),
                                     "PreToolUse entry %d matcher %r covers %s" % (index, matcher, tool))

    def test_matcher_forms_are_read_each_way(self):
        # A control for the scan above: each form it reads covers or misses the tool as it should, so the scan is not vacuous.
        cases = (
            (None, True), ("", True), ("*", True),
            ("Bash|mcp__ccd_session__start_session|Edit", True),
            ("mcp__ccd_session__.*", True),
            ("start_session", True),
            ("Bash|Edit", False),
            ("mcp__claude-code-remote__.*", False),
        )
        for matcher, want in cases:
            with self.subTest(matcher=matcher):
                self.assertEqual(pre_tool_covers(matcher, START_SESSION), want)

    def test_no_pretooluse_matcher_names_start_session(self):
        entries = pre_tool_entries()
        self.assertTrue(entries, "no PreToolUse entries in settings.json: the scan reads nothing")
        for index, entry in enumerate(entries):
            matcher = entry.get("matcher")
            with self.subTest(entry=index):
                self.assertFalse(names_start_session(matcher),
                                 "PreToolUse entry %d matcher %r names start_session" % (index, matcher))

    def test_every_pretooluse_matcher_is_a_plain_name_list(self):
        entries = pre_tool_entries()
        self.assertTrue(entries, "no PreToolUse entries in settings.json: the scan reads nothing")
        for index, entry in enumerate(entries):
            matcher = entry.get("matcher")
            fault = plain_list_fault(matcher)
            with self.subTest(entry=index):
                self.assertIsNone(fault, "PreToolUse entry %d matcher %r is %s, not a plain |-list of exact tool names"
                                  % (index, matcher, fault))

    def test_plain_list_forms_are_read_each_way(self):
        # A control for the two scans above: each form gets the fault and the name verdict it should, so neither is vacuous.
        cases = (
            (None, "absent or empty", False),
            ("", "absent or empty", False),
            ("*", "*", False),
            ("Bash|Edit", None, False),
            ("Bash|PowerShell|mcp__claude-code-remote__create_session", None, False),
            ("Bash|mcp__ccd_session__start_session", None, True),
            ("mcp__ccd_session__.*", "a regex", False),
            ("mcp__(?!ccd_session__start_session$).*", "a regex", True),
        )
        for matcher, fault, names in cases:
            with self.subTest(matcher=matcher):
                self.assertEqual(plain_list_fault(matcher), fault)
                self.assertEqual(names_start_session(matcher), names)


# The prose judge: ONE command hook on Edit and Write. It decides by path, in code, and calls the
# model only for Markdown and decision records. No prompt hook may sit on Edit or Write: it would call a
# model on every .ts, .tsx and .json edit.
def pre_tool_entries():
    with open(SETTINGS, encoding="utf-8") as f:
        return json.load(f)["hooks"]["PreToolUse"]


def covers(entry, tool):
    return re.fullmatch(entry.get("matcher", ""), tool) is not None


# The Agent judge's Explore clause as hooks/call_judge.py's SPAWN_PROMPT carries it, whitespace folded to single spaces.
# Its fix names no model: the spawn hook fills the model (ruling item 1180 a, sessions name none).
EXPLORE_CLAUSE = ("and the call's model field is neither sonnet nor opus (haiku, or no model field, blocks; "
                  "text in the brief does not count). One case passes: no model field and the `Audit:` marker on "
                  "the brief's first non-blank line, since the spawn hook then fills the model; the fix is the "
                  "`Audit:` marker on the brief's first non-blank line and no model field, since the spawn hook "
                  "fills the model and effort (rule agent-model-cap, audit Explore row).")
# The Agent judge's audit clause, re-pointed (owner, Dec 13 2026: an audit Explore runs sonnet only). A session names no model
# now: the spawn hook fills the model of an audit Explore with no model field, so the clause pins the marked case that the
# judge lets through.
AUDIT_CLAUSE = ("One case passes: no model field and the `Audit:` marker on the brief's first non-blank line, since the "
                "spawn hook then fills the model;")


def explore_clause_pinned(text):
    """True when the clause sits inside the Explore rule: from 'For an Explore spawn,' to 'Otherwise answer'."""
    found = re.search(r"For an Explore spawn,(.*?)Otherwise answer", text)
    return bool(found) and EXPLORE_CLAUSE in found.group(1)


class ProseJudgeRow(unittest.TestCase):
    def test_no_prompt_or_agent_hook_on_edit_or_write(self):
        for tool in ("Edit", "Write"):
            with self.subTest(tool=tool):
                bad = [h.get("type") for e in pre_tool_entries() if covers(e, tool)
                       for h in e["hooks"] if h.get("type") in JUDGE_TYPES]
                self.assertEqual(bad, [], "a model-judge hook still runs on every %s" % tool)

    def test_one_prose_judge_command_hook_covers_edit_and_write(self):
        rows = [(e, h) for e in pre_tool_entries() for h in e["hooks"]
                if h.get("type") == "command" and "prose_judge.py" in script_names(h.get("command", ""))]
        self.assertEqual(len(rows), 1, "want one prose_judge.py command hook, found %d" % len(rows))
        entry, hook = rows[0]
        for tool in ("Edit", "Write"):
            self.assertTrue(covers(entry, tool), "prose_judge.py does not run on %s" % tool)
        self.assertFalse(covers(entry, "AskUserQuestion"))
        self.assertGreater(hook.get("timeout", 0), 0)

    def test_agent_judge_stays(self):
        # The Agent spawn judge is a model call in hooks/call_judge.py, launched by one command hook that
        # covers Agent. It is no prompt hook now, because a prompt hook cannot read an owner override.
        rows = call_judge_entries()
        self.assertEqual(len(rows), 1, "want one call_judge.py command hook, found %d" % len(rows))
        self.assertTrue(covers(rows[0][0], "Agent"), "call_judge.py does not run on Agent")
        self.assertIn("Agent", call_judge_judges(), "call_judge.py holds no Agent judge")
        self.assertFalse([h for e in pre_tool_entries() if covers(e, "Agent") for h in e["hooks"]
                          if h.get("type") in JUDGE_TYPES], "a prompt or agent hook still runs on Agent")

    def agent_prompt(self):
        return " ".join(call_judge_judges()["Agent"][0].split())

    def test_audit_explore_clause_pins_the_marked_no_model_case(self):
        # The marked audit case is the one the judge passes; its wording stays pinned.
        # A word pin ("opus" appears) also holds for a reversed clause, so the pin is the whole clause.
        self.assertIn(AUDIT_CLAUSE, self.agent_prompt(),
                      "the Agent judge's audit Explore clause is not the pinned text: the audit Explore clause changed")

    def test_explore_rule_still_blocks_haiku_or_unset(self):
        self.assertTrue(explore_clause_pinned(self.agent_prompt()),
                        "the pinned clause is not inside the Explore rule: haiku or no model may pass")

    def test_explore_clause_mutants_fail_the_pin(self):
        # Each mutant is the real row text with the clause changed in memory. The pin must refuse all.
        text = self.agent_prompt()
        self.assertTrue(explore_clause_pinned(text), "no pinned clause in the row: nothing to mutate")
        mutants = {
            "reversed": "and the call sets model opus (a haiku or no model passes; text in the brief does not "
                        "count). One case passes: none.",
            "haiku passes": EXPLORE_CLAUSE.replace("(haiku, or no model field, blocks;",
                                                   "(haiku passes, no model field blocks;"),
            "brief text counts": EXPLORE_CLAUSE.replace("; text in the brief does not count", ""),
        }
        for name, clause in mutants.items():
            with self.subTest(mutant=name):
                self.assertNotEqual(clause, EXPLORE_CLAUSE, "the mutant did not change the clause")
                mutated = text.replace(EXPLORE_CLAUSE, clause)
                self.assertNotEqual(mutated, text)
                self.assertFalse(explore_clause_pinned(mutated), "the pin passes the %s mutant" % name)

# A prompt or agent hook names its model. The evaluator rejects the bare alias "haiku" (stderr
# unrecognized_model, query_source hook_prompt), so each judge would fail and let calls through.
# A call_judge.py row names a family, never a version, so it follows the newest model (decision agent-model-cap). A prompt
# or agent hook in settings.json names a full id (starts "claude-"): its evaluator rejects an alias (haiku-prompt-hooks).
FAMILIES = ("haiku", "sonnet", "opus")
JUDGE_TYPES = ("prompt", "agent")


def judge_hooks():
    """Yield (label, hook) for every prompt or agent hook in settings.json, under any event."""
    with open(SETTINGS, encoding="utf-8") as f:
        events = json.load(f)["hooks"]
    for event, entries in events.items():
        for entry in entries:
            for hook in entry.get("hooks", []):
                if hook.get("type") in JUDGE_TYPES:
                    label = event
                    if "matcher" in entry:
                        label += " matcher=" + entry["matcher"]
                    if "if" in hook:
                        label += " if=" + hook["if"]
                    yield label, hook


class JudgeModelIds(unittest.TestCase):
    def test_every_judge_names_a_model_family(self):
        # Each call_judge.py judge names its row's key, and the row's model is the judge's model. Any prompt or agent
        # hook that comes back to settings.json is held to the full-id rule.
        found, bad, short = 0, [], []
        for tool, judge in call_judge_judges().items():
            found += 1
            model = judge_model(judge[1])
            if model not in FAMILIES:
                bad.append("call_judge.py %s row=%r model=%r" % (tool, judge[1], model))
        for label, hook in judge_hooks():
            model = hook.get("model")
            if not (isinstance(model, str) and model.startswith("claude-")):
                short.append("%s (%s) model=%r" % (label, hook["type"], model))
        if not found:
            self.fail("call_judge.py holds no judge, so the scan proves nothing")
        if bad:
            self.fail("row model is not a family name %s: " % (FAMILIES,) + "; ".join(bad))
        if short:
            self.fail("hook model is not a full id (must start claude-): " + "; ".join(short))

    def test_the_agent_judge_runs_sonnet(self):
        key = call_judge_judges()["Agent"][1]
        model = judge_model(key)
        self.assertIsNotNone(model, "the Agent judge's row %r is not in the model record" % key)
        self.assertEqual(model, "sonnet", "the Agent spawn judge runs %r, want sonnet" % model)


# No plugin or Stop row runs decision_watch.py. The reply judge and the AskUserQuestion check keep their
# own calls. The Stop rows are pinned by script name, not by index.
DECISION_WATCH_PLUGIN = "decision-watch@claude-settings"
STOP_SCRIPTS_AFTER_SWAP = sorted([
    "stall_watch.py", "report_guard.py", "config_watch.py", "ruling_home.py",
    "swlshiv_precompaction.py", "reply_judge.py", "feedback_guard.py", "reread_check.py",
])


def command_rows(entries):
    """Every command string under a list of hook entries."""
    return [h.get("command", "") for e in entries for h in e.get("hooks", []) if h.get("type") == "command"]


def script_names(command):
    """The hooks/ or lint/ script names a command assigns to g, e.g. decision_watch.py."""
    return re.findall(r'/(\w+\.py)(?=["\s]|$)', command)


def decision_watch_stop_rows(settings):
    """The Stop command rows that run decision_watch.py, quoted path or bare."""
    return [c for c in command_rows(settings["hooks"]["Stop"]) if "decision_watch.py" in script_names(c)]


class DecisionWatchSwap(unittest.TestCase):
    def setUp(self):
        with open(SETTINGS, encoding="utf-8") as f:
            self.settings = json.load(f)

    def test_decision_watch_plugin_is_not_enabled(self):
        self.assertNotIn(DECISION_WATCH_PLUGIN, self.settings["enabledPlugins"], "settings.json still names the deleted mod")

    def test_no_stop_row_runs_decision_watch(self):
        self.assertEqual(decision_watch_stop_rows(self.settings), [], "a Stop row still runs decision_watch.py")

    def test_stop_rows_are_the_others_only(self):
        names = sorted(n for c in command_rows(self.settings["hooks"]["Stop"]) for n in script_names(c))
        self.assertEqual(names, STOP_SCRIPTS_AFTER_SWAP)

    def test_reply_judge_stop_row_stays(self):
        names = [n for c in command_rows(self.settings["hooks"]["Stop"]) for n in script_names(c)]
        self.assertIn("reply_judge.py", names)


# Mods reach each machine only through the marketplace (decision mods-install-via-marketplace). A
# third-party marketplace never refreshes unless autoUpdate is true, so without it a mod stays at the
# copy fetched on the first install.
class ModsAutoUpdate(unittest.TestCase):
    def test_claude_settings_marketplace_auto_updates(self):
        with open(SETTINGS, encoding="utf-8") as f:
            entry = json.load(f)["extraKnownMarketplaces"]["claude-settings"]
        self.assertEqual(entry["source"], {"source": "github", "repo": "swlshiv/claude-settings"})
        self.assertIs(entry.get("autoUpdate"), True)


# The question reviewer: ONE agent hook on PreToolUse AskUserQuestion, model
# pinned to opus, the rubric in the hook prompt. It replaces the prompt judge and
# hooks/question_outcome.py. A failed or timed-out model call lets the question through. Code reads the
# form lines and the marks on each option (hooks/question_form.py), so the prompt text is the only home of
# the items code cannot decide, and these cases pin that text.
# An agent hook takes only these keys (probed on Claude Code 2.1.296 on Windows). The prompt
# hooks beside it carry `continueOnBlock`, which is not one of them.
COMMAND_HOOK_KEYS = {"type", "command", "if", "timeout", "statusMessage", "once", "async"}
# Each rubric item the prompt must name, with the patterns that must all match the prompt. The prompt is
# whitespace-folded and matched without case. Code reads that the Goal, Problem and Based on lines are there
# (question_form.chat_hit); the prompt judges how they read, and never names a line.
RUBRIC = {
    "goal in the owner's terms": [r"\bgoal\b.{0,40}\bowner.s terms\b"],
    "problem is one plain sentence": [r"\bproblem\b.{0,60}\bplain\b.{0,60}\bneeds? his word\b"],
    "premises in plain words": [r"\bpremises?\b.{0,40}\bplain words\b"],
    "gain and lose are plain": [r"\bgains?\b.{0,80}\bplain\b|\bplain\b.{0,80}\bgains?\b", r"\blos(?:e|es|ing|s)\b"],
    "no unexplained ids": [r"\bunexplained\b.{0,40}\b(?:ids?|names?|identifiers?)\b"
                           r"|\b(?:ids?|identifiers?)\b.{0,80}\b(?:(?:un)?explain\w*|(?:un)?gloss\w*|plain)\b"],
    "nothing outside the box": [r"\boutside\b.{0,20}\bbox\b"],
    "one option recommended": [r"\bone\b.{0,40}\brecommend|\brecommend\w*\b.{0,40}\bone\b"],
}
# One sentence per item: a prompt that meets the rubric, and the mutants the check must see.
SAMPLE = {
    "goal in the owner's terms": "The Goal is in the owner's terms.",
    "problem is one plain sentence": "The Problem is one plain sentence that says why it needs his word.",
    "premises in plain words": "Each premise is in plain words.",
    "gain and lose are plain": "Each option's gain and lose are plain effects on the owner.",
    "no unexplained ids": "Reject unexplained ids.",
    "nothing outside the box": "Nothing points outside the box.",
    "one option recommended": "One option is recommended.",
}


def rubric_gaps(prompt):
    """The rubric items the prompt does not name, in RUBRIC order."""
    text = " ".join(prompt.split())
    return [item for item, pats in RUBRIC.items() if not all(re.search(p, text, re.I) for p in pats)]


# The premise kinds have two readers and no copy: the table in docs/decisions/premise-format.md says what each
# means, and PREMISE_KINDS in hooks/precompact_handoff.py is the list the form check reads. The question
# reviewer prompt lists none. PREMISE_FORMAT_UNDER_TEST points the test at another copy of the table, as SETTINGS_UNDER_TEST does.
PREMISE_FORMAT = os.environ.get("PREMISE_FORMAT_UNDER_TEST") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "docs", "decisions", "premise-format.md")
KIND_ROW = re.compile(r"^\|\s*`([a-z]+)`\s*\|", re.M)
KIND_LIST = re.compile(r"\bsource kinds?:\s*([a-z, ]+?)\s*(?:[(.;]|$)")


def table_kinds(text):
    """The kinds of the premise table: the backticked first cell of each row, in table order."""
    return KIND_ROW.findall(text)


def prompt_kinds(prompt):
    """The kinds the hook prompt lists after 'source kind:', in prompt order; [] when it lists none."""
    found = KIND_LIST.search(" ".join(prompt.split()))
    return [k for k in re.split(r"\s*,\s*|\s+or\s+", found.group(1)) if k] if found else []


class QuestionReviewer(unittest.TestCase):
    def ask_hooks(self):
        return [h for e in pre_tool_entries() if covers(e, "AskUserQuestion") for h in e["hooks"]]

    def question_prompt(self):
        return call_judge_judges()["AskUserQuestion"][0]

    def test_ask_user_question_runs_one_hook_and_it_is_call_judge(self):
        # The reviewer is a model call in hooks/call_judge.py, launched by one command hook, so an owner
        # override can lift its refusal. No agent hook may come back: it reads no override.
        hooks = self.ask_hooks()
        self.assertEqual([h.get("type") for h in hooks], ["command"],
                         "AskUserQuestion hooks are %s, want one command hook" % [h.get("type") for h in hooks])
        self.assertIn("call_judge.py", script_names(hooks[0].get("command", "")))

    def test_the_waiting_page_write_runs_the_call_judge_hook(self):
        # Ruled Nov 1 11:51 CST: a waiting-page item write gets the same model review as a chat question,
        # so the one command hook that runs call_judge.py also runs on ArtifactData. Its matcher keeps the two
        # chat tools, so one override path lifts a refusal on any of the three.
        rows = call_judge_entries()
        self.assertEqual(len(rows), 1, "want one call_judge.py command hook, found %d" % len(rows))
        entry = rows[0][0]
        self.assertTrue(covers(entry, "ArtifactData"),
                        "call_judge.py does not run on ArtifactData: matcher %r" % entry.get("matcher"))
        self.assertTrue(covers(entry, "Agent") and covers(entry, "AskUserQuestion"),
                        "call_judge.py lost a chat tool: matcher %r" % entry.get("matcher"))
        # The page writer's db tools write the same items, so the same hook reviews their writes.
        for tool in ("mcp__claude-artifacts__db_write", "mcp__claude-artifacts__db_write_files",
                     "mcp__claude-artifacts__db_str_replace"):
            with self.subTest(tool=tool):
                self.assertTrue(covers(entry, tool),
                                "call_judge.py does not run on %s: matcher %r" % (tool, entry.get("matcher")))

    def test_no_prompt_or_agent_hook_on_the_waiting_page_write(self):
        bad = [h.get("type") for e in pre_tool_entries() if covers(e, "ArtifactData") for h in e["hooks"]
               if h.get("type") in JUDGE_TYPES]
        self.assertEqual(bad, [], "a prompt or agent hook runs on ArtifactData: %s" % bad)

    def test_the_reviewer_runs_opus(self):
        key = call_judge_judges()["AskUserQuestion"][1]
        model = judge_model(key)
        self.assertIsNotNone(model, "the question reviewer's row %r is not in the model record" % key)
        self.assertEqual(model, "opus", "the question reviewer model is %r, want opus" % model)

    def test_call_judge_hook_uses_only_command_hook_keys(self):
        # The models and prompts live in call_judge.py. A model or prompt key on the row would be dead text.
        (_, hook), = call_judge_entries()
        extra = sorted(set(hook) - COMMAND_HOOK_KEYS)
        self.assertEqual(extra, [], "keys outside the command-hook schema: %s" % extra)

    def test_a_judge_with_no_limit_of_its_own_reads_the_command_hook_row(self):
        # Ruling 86e (owner, 01:38 CST Dec 4, 2026): every judge hook goes to the app's 600 s row. A judge with no limit of its
        # own reads that row less one full hang stop, the room kept for its work after the call (ruling 92): the spawn check
        # through spawn_timeout(started), the prose judge through model_timeout(started). The clock is pinned, so no time has
        # elapsed.
        module, prose = call_judge_module(), hooks_module("prose_judge")
        started = 1000.0
        for name, judge in (("spawn_timeout", module.spawn_timeout), ("model_timeout", prose.model_timeout)):
            with self.subTest(judge=name), mock.patch("time.monotonic", return_value=started):
                value = judge(started)
                self.assertEqual(value, cost_probe.judge_room(), "%s is %r, the %s row less one hang stop is %r"
                                 % (name, value, COMMAND_HOOK_ROW, cost_probe.judge_room()))

    def test_the_hook_limit_covers_every_inner_limit(self):
        # Ruling 86e: the hook's limit is at least each limit inside it (>=, not >). The spawn judge's limit equals the hook's.
        (_, hook), = call_judge_entries()
        for name, seconds in sorted(inner_limits().items()):
            with self.subTest(limit=name):
                self.assertGreaterEqual(hook.get("timeout", 0), seconds,
                                        "the hook timeout is %r, below %s at %r: the app kills the hook before that limit ends"
                                        % (hook.get("timeout"), name, seconds))

    def test_each_fail_closed_limit_sits_strictly_below_the_hook_limit(self):
        # A timeout in a question judge refuses the question (call_judge.unvetted), and that refusal must run before the app
        # kills the hook. A question or page judge waits the time left (call_timeout): the row less one full hang stop less
        # the time already spent. So at every moment a call that may still start ends with one hang stop of room before the
        # hook's limit. The spawn judge fails open and is not checked here.
        (_, hook), = call_judge_entries()
        hook_limit = hook.get("timeout", 0)
        tools = fail_closed_tools()
        self.assertTrue(tools, "no fail-closed judge found: the check would pass on nothing")
        started = 1000.0
        reserve = cost_probe.hang_reserve()
        self.assertGreater(reserve, 0, "one hang stop is %r s, so the %s refusal has no room to print" % (reserve, tools))
        for tool in tools:
            for spent in sorted({0, 1, hook_limit // 2, hook_limit - 1}):
                with self.subTest(tool=tool, spent=spent):
                    wait = fail_closed_limit_at(tool, started, started + spent)
                    self.assertLess(spent + wait, hook_limit,
                                    "%s waits %r s after %r s spent, so it ends at %r s, not before the hook's %r s"
                                    % (tool, wait, spent, spent + wait, hook_limit))
                    if wait > 0:
                        self.assertLessEqual(spent + wait, hook_limit - reserve,
                                             "%s ends at %r s, so less than one hang stop (%r s) is left before the hook's "
                                             "%r s" % (tool, spent + wait, reserve, hook_limit))
        silence = hooks_module("limits").limit("hook-read-silence-seconds")
        self.assertLess(silence, hook_limit,
                        "a silent past-ruling git read ends after %r s, not below the hook's %r s" % (silence, hook_limit))

    def test_a_fail_closed_judge_with_no_reserve_to_work_out_waits_no_time(self):
        # The room kept after the call comes from bin/verdict's tick and grace. With no bin/verdict, or one that will not
        # load, it cannot be worked out: the question and page judges wait 0 s, so each refuses as Unvetted, never passes
        # and never waits into the app's cut.
        module, nowindow = call_judge_module(), hooks_module("_nowindow")
        tools = fail_closed_tools()
        self.assertTrue(tools, "no fail-closed judge found: the check would pass on nothing")
        missing = os.path.join(os.path.dirname(nowindow.VERDICT_PATH), "no-such-verdict")
        faults = (("no bin/verdict", mock.patch.object(nowindow, "VERDICT_PATH", missing)),
                  ("a bin/verdict that will not load",
                   mock.patch.object(nowindow, "load_verdict", side_effect=SyntaxError("broken"))))
        for name, fault in faults:
            for tool in tools:
                with self.subTest(fault=name, tool=tool), fault, mock.patch("time.monotonic", return_value=1000.0):
                    wait = module.call_timeout(tool, 1000.0)
                    self.assertEqual(wait, 0, "with %s the %s judge waits %r s, want 0" % (name, tool, wait))

    def test_the_reviewer_prompt_names_every_rubric_item(self):
        gaps = rubric_gaps(self.question_prompt())
        self.assertEqual(gaps, [], "the question reviewer prompt does not name: %s" % gaps)

    def test_the_rubric_check_sees_each_missing_item(self):
        # It tests the check itself, not settings.json, so an edit to settings.json cannot change its result.
        self.assertEqual(set(SAMPLE), set(RUBRIC), "SAMPLE and RUBRIC name different items")
        self.assertEqual(rubric_gaps(" ".join(SAMPLE.values())), [])
        self.assertEqual(rubric_gaps(""), list(RUBRIC))
        for item in RUBRIC:
            with self.subTest(dropped=item):
                rest = " ".join(v for k, v in SAMPLE.items() if k != item)
                self.assertEqual(rubric_gaps(rest), [item])

    def test_the_premise_table_kinds_equal_the_kinds_the_form_check_reads(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
        import question_form
        from swlshiv_precompaction import PREMISE_KINDS
        with open(PREMISE_FORMAT, encoding="utf-8") as f:
            table = table_kinds(f.read())
        self.assertTrue(table, "no kind rows in %s" % PREMISE_FORMAT)
        self.assertEqual(sorted(table), sorted(question_form.PREMISE_KINDS),
                         "premise table kinds %s, question_form kinds %s: update the one that drifted"
                         % (table, list(question_form.PREMISE_KINDS)))
        self.assertIs(question_form.PREMISE_KINDS, PREMISE_KINDS,
                      "question_form must import PREMISE_KINDS from swlshiv_precompaction, never copy it")

    def test_the_reviewer_prompt_lists_no_premise_kinds(self):
        # The form check is the one reader of the kinds; a list in the prompt would be a second copy.
        listed = prompt_kinds(self.question_prompt())
        self.assertEqual(listed, [], "the question reviewer prompt lists source kinds %s: code reads them" % listed)

    def test_the_kinds_readers_see_a_kind_added_or_dropped(self):
        # It tests the two readers, not settings.json, so an edit to settings.json cannot change its result.
        row = "| `%s` | means | Weak |\n"
        table = table_kinds("| Kind | Means |\n|---|---|\n" + row % "ruling" + row % "assumed")
        self.assertEqual(table, ["ruling", "assumed"])
        self.assertEqual(prompt_kinds("each with its source kind: ruling or assumed (see the table)"), table)
        self.assertEqual(prompt_kinds("its source kind: ruling, measured, assumed."), ["ruling", "measured", "assumed"])
        self.assertEqual(prompt_kinds("no list here"), [])
        self.assertEqual(table_kinds("prose with `ruling` in it\n"), [])

    def test_no_hook_runs_question_outcome(self):
        with open(SETTINGS, encoding="utf-8") as f:
            events = json.load(f)["hooks"]
        found = sorted(ev for ev, entries in events.items() if "question_outcome" in json.dumps(entries))
        self.assertEqual(found, [], "a hook still names question_outcome under: %s" % found)

    def test_retired_stubs_are_gone(self):
        # lint/check_hook_stubs.py allowed their removal once no settings.json from the last 14 days called them.
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        for rel in ("hooks/question_outcome.py", "lint/ste_gate.py", "lint/md_sweep.py"):
            with self.subTest(script=rel):
                self.assertFalse(os.path.exists(os.path.join(root, rel)), "%s is back" % rel)


class RepeatCheckMargin(unittest.TestCase):
    def test_the_repeat_check_margin_covers_the_reads_after_its_call(self):
        # The Stop runs judge_stop, then problems(), and problems() prefetches git: the fast read, the for-each-ref and the
        # slow read, each at its own limit (ruling_home.GIT_TIMEOUT, and the slow read's cap SLOW_BATCH_TIMEOUT_CAP). The
        # Stop then writes its log lines, each waiting at most guard_core.LOG_LOCK_WAIT. The room kept after the call, one
        # full hang stop, must hold all of it, or the app's cut lands before the Stop's blocks. One repo root only: the
        # prefetch loops over each root, and this pin does not bound a second root's reads.
        ruling_home, guard_core = hooks_module("ruling_home"), hooks_module("guard_core")
        after_call = ruling_home.GIT_TIMEOUT + ruling_home.GIT_TIMEOUT + ruling_home.SLOW_BATCH_TIMEOUT_CAP
        need = after_call + 2 * guard_core.LOG_LOCK_WAIT
        reserve = cost_probe.hang_reserve()
        self.assertGreaterEqual(reserve, need,
                                "one hang stop is %r s, but the Stop reads git for up to %r s after the call and writes its "
                                "log lines (%r s of lock wait): the app's cut can come before the Stop's blocks"
                                % (reserve, after_call, 2 * guard_core.LOG_LOCK_WAIT))


# The STE write guard and the markdown sweep are not wired in settings.json.
# CI's STE lint (actions/ste-lint) carries STE011 and STE013 on changed lines instead.
class SteHooksRemoved(unittest.TestCase):
    def test_no_hook_runs_the_removed_scripts(self):
        with open(SETTINGS, encoding="utf-8") as f:
            events = json.load(f)["hooks"]
        for script in ("ste_gate.py", "md_sweep.py"):
            with self.subTest(script=script):
                wired = ["%s %s" % (event, entry.get("matcher", "*"))
                         for event, entries in events.items() for entry in entries
                         if script in [n for c in command_rows([entry]) for n in script_names(c)]]
                self.assertEqual(wired, [], "%s is still wired in settings.json" % script)

    def test_the_guard_and_the_question_check_still_guard_pre_tool_use(self):
        # The two command guards stay: hooks/test_wrappers.py pins that each one fails closed. The question
        # check is the call_judge.py command hook, matched by its script and its matcher.
        with open(SETTINGS, encoding="utf-8") as f:
            pre = json.load(f)["hooks"]["PreToolUse"]
        names = [n for c in command_rows(pre) for n in script_names(c)]
        self.assertIn("guard.py", names)
        covered = [e for e, _ in call_judge_entries() if "AskUserQuestion" in e.get("matcher", "").split("|")]
        self.assertTrue(covered, "no PreToolUse call_judge.py command hook has AskUserQuestion in its matcher")


# The SendMessage judge reads the roster and the sender's transcript, and the override. A prompt hook sees only
# its tool input (to, summary, message), so these are read by code: a command hook.
def pre_tool_hooks(matcher):
    return [h for e in json.load(open(SETTINGS))["hooks"]["PreToolUse"] if e["matcher"] == matcher
            for h in e["hooks"]]


class SendMessageJudge(unittest.TestCase):
    def test_sendmessage_has_a_hook_that_reads_the_roster_and_the_transcript(self):
        hooks = pre_tool_hooks("SendMessage")
        self.assertTrue(hooks, "no PreToolUse hook on SendMessage")
        self.assertTrue(any(h.get("type") in ("command", "agent") for h in hooks),
                        "SendMessage has only prompt hooks, which cannot read the Standing sessions roster or the sender's transcript")


class SendFillRow(unittest.TestCase):
    """The PreToolUse row that runs hooks/send_fill.py covers every send tool, so each send call reaches the clock fill.
    The send tools are SEND_TOOLS (lint/_transcript.py), read here and never copied into this file."""

    def fill_rows(self):
        return [e for e in pre_tool_entries() if "send_fill.py" in script_names(" ".join(command_rows([e])))]

    def test_a_pretooluse_row_runs_send_fill(self):
        self.assertTrue(self.fill_rows(), "no PreToolUse row in settings.json runs hooks/send_fill.py, so no send call is filled")

    def test_the_send_fill_row_covers_every_send_tool(self):
        rows = self.fill_rows()
        self.assertTrue(rows, "no PreToolUse row runs hooks/send_fill.py, so no send tool reaches the fill")
        for tool in SEND_TOOLS:
            with self.subTest(tool=tool):
                self.assertTrue(any(covers(e, tool) for e in rows),
                                "the send_fill.py row's matcher %r does not cover %s" % ([e.get("matcher") for e in rows], tool))


# Every judge in hooks/call_judge.py names a row of the model-per-role table (docs/decisions/agent-model-cap.md) by its key,
# and the judge's model is that row's model (guard_agent_spawn.judge_rows reads both).
RECORD = os.path.join(os.path.dirname(SETTINGS), "docs", "decisions", "agent-model-cap.md")
ROW_NAMES = {"Agent": "Agent spawn judge", "Workflow": "Agent spawn judge", "AskUserQuestion": "question reviewer",
             "ArtifactData": "question reviewer"}  # first-cell words of each row; the question reviewer row covers both


def table_rows(text):
    """Table rows as cell lists."""
    return [[c.strip() for c in line.strip().strip("|").split("|")] for line in text.splitlines()
            if line.startswith("|")]


def table_gaps(rows, judges):
    """One line per judge whose row key the record does not hold. rows: judge_rows() of the record; judges: tool -> judge tuple,
    whose [1] is the row key."""
    return ["%s: no model-table row for key %r" % (tool, judge[1]) for tool, judge in judges.items()
            if judge[1].lower() not in rows]


class JudgeModelRows(unittest.TestCase):
    def setUp(self):
        with open(RECORD, encoding="utf-8") as f:
            self.text = f.read()
        self.rows = judge_rows_here()

    def test_every_call_judge_judge_has_a_row_with_its_model(self):
        judges = call_judge_judges()
        self.assertEqual(sorted(judges), sorted(ROW_NAMES), "call_judge.py judges changed; update ROW_NAMES")
        self.assertEqual(table_gaps(self.rows, judges), [])

    def test_the_question_row_names_the_standing_grant(self):
        # The reviewer runs Opus under the owner's class-level standing grant (decision question-reviewer-agent-hook).
        row = [r for r in table_rows(self.text) if len(r) >= 2 and ROW_NAMES["AskUserQuestion"] in r[0]]
        self.assertTrue(row and "standing grant" in row[0][1], "the question reviewer row does not name its standing grant")

    def test_check_goes_red_when_the_agent_row_is_missing(self):
        # Mutation: the record holds no row under the Agent judge's key. The check must name that judge and key.
        judges = call_judge_judges()
        key = judges["Agent"][1].lower()
        self.assertIn(key, self.rows, "the Agent judge's row is gone; update this mutation")
        mutated = {k: v for k, v in self.rows.items() if k != key}
        # The Workflow judge shares the Agent judge's row, so it loses its row too.
        self.assertEqual(table_gaps(mutated, judges), ["%s: no model-table row for key %r" % (tool, judges["Agent"][1])
                                                       for tool in judges if tool in ("Agent", "Workflow")])

    def test_check_goes_red_when_the_row_key_is_unknown(self):
        # Mutation: a judge names a row key the record does not hold. The check must name that judge and key.
        judges = call_judge_judges()
        wrong = dict(judges, Agent=(judges["Agent"][0], "no such row") + tuple(judges["Agent"][2:]))
        self.assertEqual(table_gaps(self.rows, wrong), ["Agent: no model-table row for key 'no such row'"])


class PermissionsAllow(unittest.TestCase):
    """permissions.allow in settings.json holds the page-tool names that cloud page writes need, so the writes do
    not ask. ArtifactComments posts visible text, so it stays off the list. The desktop archive tool stays off it too.
    Each name is a literal here. The list itself is read from SETTINGS, never copied."""

    def allow_list(self):
        # Scope first: a moved key or an empty list must fail here, or the absence case would pass on nothing.
        with open(SETTINGS, encoding="utf-8") as handle:
            permissions = json.load(handle).get("permissions")
        self.assertIsInstance(permissions, dict, "settings.json has no permissions object")
        allow = permissions.get("allow")
        self.assertIsInstance(allow, list, "settings.json permissions.allow is not a list")
        self.assertTrue(allow, "settings.json permissions.allow is empty")
        return allow

    def test_artifactdata_is_allowed(self):
        self.assertIn("ArtifactData", self.allow_list(),
                      "ArtifactData is missing from permissions.allow, so cloud page writes would ask")

    def test_page_write_tools_are_allowed(self):
        for name in ("mcp__claude-artifacts__db_write", "mcp__claude-artifacts__db_str_replace",
                     "mcp__claude-artifacts__db_write_files"):
            with self.subTest(tool=name):
                self.assertIn(name, self.allow_list(), "%s is missing from permissions.allow" % name)

    def test_db_usage_is_allowed(self):
        self.assertIn("mcp__claude-artifacts__db_usage", self.allow_list(),
                      "db_usage is missing from permissions.allow, so its page write would ask")

    def test_read_artifact_is_allowed(self):
        self.assertIn("mcp__claude-artifacts__read_artifact", self.allow_list(),
                      "read_artifact is missing from permissions.allow, so its page write would ask")

    def test_desktop_archive_session_is_not_allowed(self):
        # The owner's allow entry covers the remote archive tool only. The desktop tool is judged by the archive guard, so
        # its name stays off the silent-allow list: a listed name would let its calls through without the guard's checks.
        self.assertNotIn("mcp__ccd_session_mgmt__archive_session", self.allow_list(),
                         "the desktop archive tool is in permissions.allow, so its calls pass without the archive guard's checks")

    def test_artifactcomments_is_not_allowed(self):
        # ArtifactComments posts visible text, so it stays asking. A scoped form such as ArtifactComments(...)
        # allows it too, so that form is held as well.
        held = [entry for entry in self.allow_list()
                if entry == "ArtifactComments" or entry.startswith("ArtifactComments(")]
        self.assertFalse(held, "ArtifactComments is on permissions.allow, but it posts visible text and must stay asking")

    # The inline-code entries: permissions.allow holds exactly one `Bash(python3 -c '*)` and one `Bash(node -e '*)`.
    # A space before the star, or a bare `Bash(python3 -c *)`, is another entry and fails its pin.
    def inline_code_entries(self, prefix):
        return [entry for entry in self.allow_list() if entry.startswith(prefix)]

    def test_python_c_allow_entry_is_the_no_space_form(self):
        held = self.inline_code_entries("Bash(python3 -c ")
        self.assertEqual(held, ["Bash(python3 -c '*)"],
                         "permissions.allow must hold exactly Bash(python3 -c '*) for inline python, not %r" % (held,))

    def test_node_e_allow_entry_is_the_no_space_form(self):
        held = self.inline_code_entries("Bash(node -e ")
        self.assertEqual(held, ["Bash(node -e '*)"],
                         "permissions.allow must hold exactly Bash(node -e '*) for inline node, not %r" % (held,))

    def test_no_other_python_or_node_allow_entry(self):
        inline = ("Bash(python3 -c ", "Bash(node -e ")
        other = [entry for entry in self.allow_list()
                 if entry.startswith(("Bash(python", "Bash(node")) and not entry.startswith(inline)]
        self.assertFalse(other, "permissions.allow holds an entry that starts with Bash(python or Bash(node beyond the "
                         "two inline-code entries: %r" % (other,))


# The guard entry's matcher names the MCP tools the guard screens. An unlisted MCP tool starts no guard: agent files withhold
# mcp__* instead (decision agent-no-remote-tools). start_session stays off every PreToolUse matcher (StartSessionNotPreToolUse).
MCP_TOOLS = (
    "mcp__claude-code-remote__create_session",
    "mcp__ccd_session_mgmt__archive_session",  # the desktop app's archive tool: lane-closes-after-records judges it too
    "mcp__terminal__run_in_terminal",  # its command gets the shell rules
)


class McpToolMatcher(unittest.TestCase):
    def test_guard_matcher_covers_each_listed_mcp_tool(self):
        matchers = guard_matchers()
        self.assertTrue(matchers, "no guard.py entry in settings.json PreToolUse")
        for tool in MCP_TOOLS:
            with self.subTest(tool=tool):
                self.assertTrue(any(pre_tool_covers(matcher, tool) for matcher in matchers),
                                "no guard matcher covers %s, so the guard never judges its calls" % tool)

    def test_guard_matcher_still_leaves_start_session_out(self):
        # A control for the exception: the guard entry's matcher must not cover start_session.
        for matcher in guard_matchers():
            with self.subTest(matcher=matcher):
                self.assertFalse(pre_tool_covers(matcher, START_SESSION),
                                 "the guard matcher %r covers %s" % (matcher, START_SESSION))


# The acting tools that can do irreversible or outside harm, which the guard matcher newly names for rule agent-mcp-kind
# (decision agent-no-remote-tools; owner, 13:48 CST Dec 26 2026). A matcher entry for a session-start or start-lane
# name makes the app show a card, so the guard entry names none of them.
# copy-of: hooks/shared_names.py: written out, so a name dropped from AGENT_ONLY_MATCHED_TOOLS still fails this matcher case
ACTING_MCP_TOOLS = tuple("mcp__" + name for name in (
    "ccd_session_mgmt__stop_session", "ccd_session_mgmt__delete_session", "ccd_session_mgmt__clear_session",
    "scheduled-tasks__create_scheduled_task", "scheduled-tasks__update_scheduled_task",
    "scheduled-tasks__delete_scheduled_task", "claude-artifacts__delete_artifact",
    "github__add_reply_to_pull_request_comment", "github__resolve_review_thread", "Cloudflare__execute",
    "f2eb6b00-115a-49e6-91f2-5615732d2b3d__execute", "57f4a2ec-9bbf-45cf-a0da-f5b6e6ef52d2__execute",
    "ccd_settings__set_setting", "ccd_sidebar__delete_group",
    "ccd_sidebar__delete_section", "ccd_host__clean_up_worktrees", "ccd_host__discard_kept_worktree",
    "ccd_host__sync_with_base_branch", "terminal__stop_terminal_tab"))
# The acting tools a rule of the session's own judges too.
ACTING_MCP_TOOLS += ("mcp__ccd_session_mgmt__archive_session", "mcp__ccd_session_mgmt__send_message",
                     "mcp__claude-artifacts__db_delete")
CARD_PREFIXES = ("mcp__ccd_session__", "mcp__start-lane__")
# The Chrome and computer-use input calls, which the guard matcher names for rule one-driver.
# copy-of: hooks/shared_names.py: written out, so a name dropped from the code's list still fails this matcher case
DRIVER_MCP_TOOLS = tuple("mcp__claude-in-chrome__" + short for short in (
    "computer", "navigate", "form_input", "javascript_tool", "browser_batch", "tabs_close_mcp"))
# copy-of: hooks/shared_names.py: written out, so a name dropped from the code's list still fails this matcher case
DRIVER_MCP_TOOLS += tuple("mcp__computer-use__" + short for short in (
    "computer_batch", "open_application", "left_click", "double_click", "triple_click", "right_click", "middle_click",
    "left_click_drag", "left_mouse_down", "left_mouse_up", "hold_key", "key", "type", "scroll", "app_click", "app_type",
    "app_key", "app_drag", "app_scroll", "app_menu", "app_batch"))


class ActingToolMatcher(unittest.TestCase):
    def test_guard_matcher_lists_each_acting_tool_by_exact_name(self):
        matchers = guard_matchers()
        self.assertEqual(len(matchers), 1, "want one guard.py PreToolUse entry, found %d" % len(matchers))
        self.assertEqual(unlisted_mcp_names(ACTING_MCP_TOOLS, matchers[0]), [],
                         "the guard matcher does not list these acting tools, so the guard never judges them")

    def test_guard_matcher_lists_each_driving_tool_by_exact_name(self):
        matchers = guard_matchers()
        self.assertEqual(len(matchers), 1, "want one guard.py PreToolUse entry, found %d" % len(matchers))
        self.assertEqual(unlisted_mcp_names(DRIVER_MCP_TOOLS, matchers[0]), [],
                         "the guard matcher does not list these driving tools, so rule one-driver never judges them")

    def test_guard_matcher_names_no_session_start_or_start_lane_tool(self):
        matchers = guard_matchers()
        self.assertTrue(matchers, "no guard.py entry in settings.json PreToolUse")
        for matcher in matchers:
            self.assertEqual([name for name in matcher.split("|") if name.startswith(CARD_PREFIXES)], [],
                             "the guard matcher names a tool whose entry makes the app show a card")


# An unlisted MCP tool starts no guard (decision agent-no-remote-tools, Cost): no entry names these tools, and no matcher
# covers them. The iOS simulator tool is named by its own hook entry, which runs no guard.py.
GENERIC_MCP_TOOLS = (
    "mcp__an-unlisted-server__any_tool",
    "mcp__Claude_Browser_evil__navigate",
    "mcp__computer-use__app_screenshot",  # a read of the screen: the input calls start the guard (one-driver)
    "mcp__rea__list_names",
)
IOS_CONTROL_TOOL = "mcp__Claude_Code_iOS_Simulator__control"


def guard_entry_indexes():
    """The indexes of the PreToolUse entries whose command runs guard.py, read from SETTINGS."""
    return [index for index, entry in enumerate(pre_tool_entries())
            if any("guard.py" in hook.get("command", "") for hook in entry.get("hooks", []))]


class McpGuardStarts(unittest.TestCase):
    def test_one_pretooluse_entry_runs_the_guard(self):
        indexes = guard_entry_indexes()
        self.assertEqual(len(indexes), 1, "PreToolUse entries %s run guard.py; one start per MCP call needs exactly one"
                         % indexes)

    def test_no_entry_covers_an_unlisted_mcp_tool(self):
        # Scope first: the scan must read the guard entry, or zero covering entries would pass on nothing.
        guard = guard_entry_indexes()
        self.assertTrue(guard, "no PreToolUse entry runs guard.py: the scan reads nothing")
        entries = pre_tool_entries()
        for tool in GENERIC_MCP_TOOLS:
            with self.subTest(tool=tool):
                covering = [index for index, entry in enumerate(entries) if pre_tool_covers(entry.get("matcher"), tool)]
                self.assertEqual(covering, [],
                                 "PreToolUse entries %s cover %s; an unlisted MCP tool starts no guard" % (covering, tool))

    def test_the_ios_control_tool_starts_the_guard_once(self):
        # A control for the iOS exception: its own entry covers the tool too, and the guard still starts once for it.
        entries = pre_tool_entries()
        guard_hits = [index for index in guard_entry_indexes() if pre_tool_covers(entries[index].get("matcher"), IOS_CONTROL_TOOL)]
        self.assertEqual(len(guard_hits), 1, "the guard entry covers %s %d times, not once" % (IOS_CONTROL_TOOL, len(guard_hits)))


# ------------------------------------------------------------------ the hook `if` filters
#
# Decision hook-if-filters, probe facts (measured on Claude Code 2.1.334). A handler's `if` runs it only for
# a call the rule matches. The model below encodes those measured rules, so each case reads what the harness
# does with the settings file. A bad `if` never runs its hook and prints nothing, so the grammar refuses every
# form the probe did not prove, and the filters are built from the same constant the hook's own matcher uses.

TOOL_EVENTS = ("PreToolUse", "PostToolUse")
# Events whose handler may carry `if` (the hooks docs). A Stop handler with `if` never runs.
IF_EVENTS = ("PreToolUse", "PostToolUse", "PostToolUseFailure", "PermissionRequest", "PermissionDenied",
             "PreSkillShellCommand")
# Tools the probe proved. NotebookEdit, MultiEdit, Monitor, Grep and Glob were not probed.
PROVEN_TOOLS = ("Bash", "PowerShell", "Read", "Edit", "Write")
# The pattern shapes the probe proved: `*word*` on a command text, and `*suffix` on a file path.
COMMAND_SHAPE = re.compile(r"\*[A-Za-z][A-Za-z0-9_.-]*\*")
SUFFIX_SHAPE = re.compile(r"\*[A-Za-z0-9_.-]+")
RULE = re.compile(r"([A-Za-z]+)\((.*)\)", re.S)

# The most handler runs one call may start, read from settings.json as it stands: Edit 2 (guard, prose_judge), Read 0,
# Bash 5 (guard, stall_watch, sim_boot_record x2, config_watch). ci_wake starts none of these: its Bash and PowerShell rows
# run only when the command names a gh pr ready, a merge --confirm, a push or a create (their if filters). A handler run
# is one hook start; each start costs about three OS process starts, which is unmeasured.
COUNT_CALLS = (
    ("Edit", "C:\\work\\proj\\src\\app.py", 2),
    ("Read", "C:\\work\\proj\\src\\app.py", 0),
    ("Bash", "ls -la", 5),
)

# The gh pr ready shapes the hook acts on (ci_wake.triggers accepts each one). The twelfth shape the probe
# listed, `bash -c 'gh pr ready 12'`, is left out: triggers() returns no call for it today.
ACTED_SHAPES = (
    ("gh pr ready 12", "plain"),
    ("gh -R o/r pr ready 12", "-R before pr"),
    ("/usr/bin/gh.exe pr ready 12", "exe path"),
    ("cd x && gh pr ready 12 --repo o/r", "after &&"),
    ("echo \"it's ready\"; gh pr ready 12", "after ; past a quoted apostrophe"),
    ("cat <<'EOF'\nbody\nEOF\ngh pr ready 12", "after a heredoc"),
    ("echo a\ngh pr ready 12", "after a newline"),
    ("GH_REPO=o/r gh pr ready 12", "with GH_REPO"),
    ("timeout 5 gh pr ready 12", "behind timeout"),
    ("gh pr ready 12 2>&1", "with a redirect"),
    ("gh pr ready 12 & gh pr ready 13", "two calls"),
)

# Forms the grammar must refuse, each with the event it sits on. Every one would leave its hook silent.
REFUSED_IFS = (
    ("", "PostToolUse"),
    ("Bash(", "PostToolUse"),
    ("garbage", "PostToolUse"),
    ("NoSuchTool(*)", "PostToolUse"),
    ("Bash(*a*) && Bash(*b*)", "PostToolUse"),
    ("Bash(*a*) || Bash(*b*)", "PostToolUse"),
    ("(*hello*)", "PostToolUse"),
    ("bash(*ready*)", "PostToolUse"),
    ("NotebookEdit(*settings.json)", "PostToolUse"),
    ("Edit(settings.json)", "PostToolUse"),
    ("Bash(*ready*)", "Stop"),
    (["Bash(*ready*)"], "PostToolUse"),
)
ACCEPTED_IFS = (
    ("Bash(*ready*)", "PostToolUse"),
    ("PowerShell(*ready*)", "PostToolUse"),
    ("Edit(*settings.json)", "PostToolUse"),
    ("Write(*settings.local.json)", "PostToolUse"),
    ("Read(*.md)", "PreToolUse"),
)


def settings_doc():
    with open(SETTINGS, encoding="utf-8") as f:
        return json.load(f)


def hook_module(name):
    return load_hook(name, os.path.join(HOOKS, name + ".py"))


def handler_rows(settings):
    """Every command handler of every event, as (event, group index, matcher, handler)."""
    return [(event, index, group.get("matcher"), handler)
            for event, groups in settings["hooks"].items()
            for index, group in enumerate(groups)
            for handler in group.get("hooks", []) if handler.get("type") == "command"]


def rows_running(settings, script, events=TOOL_EVENTS):
    """The handlers on a tool event that run one hooks/ script. A Stop row has no matcher and no `if`."""
    return [row for row in handler_rows(settings)
            if row[0] in events and script in script_names(row[3].get("command", ""))]


def parse_if(text):
    """The (tool, pattern) of one `if` rule, or None: a rule is one `Tool(pattern)`, with no list or operator."""
    if not isinstance(text, str) or "&&" in text or "||" in text:
        return None
    found = RULE.fullmatch(text)
    return (found.group(1), found.group(2)) if found else None


def proven_if(text, event):
    """True when a handler on `event` may carry `text`: a tool event, a proven tool, a proven pattern shape."""
    rule = parse_if(text)
    if event not in IF_EVENTS or rule is None or rule[0] not in PROVEN_TOOLS:
        return False
    shape = COMMAND_SHAPE if rule[0] in ("Bash", "PowerShell") else SUFFIX_SHAPE
    return shape.fullmatch(rule[1]) is not None


def command_text(command):
    """The text the Bash matcher reads. An unquoted `#` that opens a word drops the rest of its line; a `#`
    inside quotes stays (probe (c)). Quotes are kept, so quoted text is matched."""
    out, quote, skip, prev = [], "", False, " "
    for ch in command:
        if skip:
            if ch == "\n":
                skip = False
                out.append(ch)
        elif quote:
            out.append(ch)
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
            out.append(ch)
        elif ch == "#" and (prev.isspace() or prev in ";&|("):
            skip = True
        else:
            out.append(ch)
        prev = ch
    return "".join(out)


def if_matches(text, tool, value):
    """True when one `if` rule starts its hook for a call of `tool` with `value`: the command, or the file path.
    The tool name is case-sensitive. Bash matches its text case-sensitively and PowerShell case-insensitively.
    A file path is matched as a backslash path, by suffix, case-sensitively (probe (b) and (d))."""
    rule = parse_if(text)
    if rule is None or rule[0] != tool:
        return False
    pattern = rule[1]
    if tool in ("Bash", "PowerShell"):
        flags = re.S | (re.I if tool == "PowerShell" else 0)
        regex = ".*".join(re.escape(part) for part in pattern.split("*"))
        return re.fullmatch(regex, command_text(value), flags) is not None
    if not pattern.startswith("*") or "*" in pattern[1:]:
        return False
    return value.replace("/", "\\").endswith(pattern[1:])


def starts_for(settings, tool, value):
    """The handlers a call starts: the matcher covers the tool, and any `if` rule matches the call."""
    return [row for row in handler_rows(settings)
            if row[0] in TOOL_EVENTS and pre_tool_covers(row[2], tool)
            and ("if" not in row[3] or if_matches(row[3]["if"], tool, value))]


class CommandTextScan(unittest.TestCase):
    """Controls for the Bash matcher's comment scan: a `#` inside quotes is text, an unquoted `#` ends its line."""

    def test_a_hash_inside_double_quotes_stays_in_the_text(self):
        self.assertIn("gh pr ready 12", command_text('echo "a # gh pr ready 12"'))

    def test_a_hash_inside_a_multi_line_quote_stays_in_the_text(self):
        self.assertIn("gh pr ready 12", command_text('echo "one\n# gh pr ready 12\ntwo"'))

    def test_an_unquoted_hash_drops_the_rest_of_its_line(self):
        self.assertNotIn("ready", command_text("echo ok # gh pr ready 12"))

    def test_the_line_after_an_unquoted_hash_is_read_again(self):
        self.assertIn("gh pr ready 12", command_text("echo ok # note\ngh pr ready 12"))

    def test_a_lone_apostrophe_opens_a_quote_as_bash_does(self):
        self.assertIn("ready", command_text("echo it's; gh pr ready 12"))


class ConfigWatchFilter(unittest.TestCase):
    """config_watch runs on Edit and Write through handlers filtered by WATCHED_NAMES (hooks/config_watch.py).
    Bash, PowerShell and MultiEdit stay unfiltered: a script or `cp` changes a watched file without naming it."""

    @classmethod
    def setUpClass(cls):
        cls.settings = settings_doc()
        cls.watched = hook_module("config_watch").WATCHED_NAMES

    def covering(self, tool, script="config_watch.py"):
        return [row for row in rows_running(self.settings, script) if pre_tool_covers(row[2], tool)]

    def test_edit_and_write_filters_are_built_from_the_watched_names(self):
        # Each watched name's extension, and its upper-case form, as an if on each tool. The names come from
        # WATCHED_NAMES, never copied here. NotebookEdit has no filter: a NotebookEdit never reaches a settings file.
        exts = {os.path.splitext(name)[1] for name in self.watched}
        for tool in ("Edit", "Write"):
            want = {"%s(*%s)" % (tool, form) for ext in exts for form in (ext, ext.upper())}
            got = {row[3].get("if") for row in self.covering(tool)}
            with self.subTest(tool=tool):
                self.assertEqual(got, want, "config_watch runs on %s through handlers with if %s; want the extension "
                                 "and its upper-case form, %s" % (tool, sorted(map(str, got)), sorted(want)))

    def test_edit_and_write_matchers_are_anchored(self):
        # The anchored matcher leaves MultiEdit to the unfiltered row alone.
        for tool in ("Edit", "Write"):
            matchers = {row[2] for row in self.covering(tool)}
            with self.subTest(tool=tool):
                self.assertEqual(matchers, {"^%s$" % tool}, "config_watch runs on %s under matchers %s; want ^%s$"
                                 % (tool, sorted(map(str, matchers)), tool))

    def test_upper_case_settings_outside_the_cwd_is_run_by_its_own_filter(self):
        # A call spells the path as written. Outside the cwd the match is case-sensitive as spelled, so an upper-case
        # name matches no lower-case filter and needs the upper-case one (probe (d) and (f)).
        for tool in ("Edit", "Write"):
            ifs = [row[3].get("if") for row in self.covering(tool)]
            for name in self.watched:
                head, _, base = name.rpartition("/")
                ext = os.path.splitext(base)[1]
                path = "C:\\work\\proj\\" + (head.replace("/", "\\") + "\\" if head else "") + base.upper()
                with self.subTest(tool=tool, path=path):
                    self.assertFalse(if_matches("%s(*%s)" % (tool, ext.lower()), tool, path),
                                     "the lower-case filter already runs for %s, so this case would not test the "
                                     "upper-case handler" % path)
                    self.assertTrue(any(if_matches(text, tool, path) for text in ifs),
                                    "no %s filter on config_watch runs for %s; if values %s" % (tool, path, ifs))

    def test_each_watched_path_is_run_by_its_filter(self):
        for tool in ("Edit", "Write"):
            ifs = [row[3].get("if") for row in self.covering(tool)]
            for name in self.watched:
                path = "C:\\work\\proj\\" + name.replace("/", "\\")
                with self.subTest(tool=tool, path=path):
                    self.assertTrue(any(if_matches(text, tool, path) for text in ifs),
                                    "no %s filter on config_watch runs for %s; if values %s" % (tool, path, ifs))

    def test_bash_powershell_and_multiedit_stay_unfiltered(self):
        for tool in ("Bash", "PowerShell", "MultiEdit"):
            rows = self.covering(tool)
            with self.subTest(tool=tool):
                self.assertTrue(rows, "no config_watch row covers %s" % tool)
                self.assertEqual({row[3].get("if") for row in rows}, {None},
                                 "config_watch row covering %s carries an if; a script can change a watched file "
                                 "without naming it" % tool)


class CiWakeFilter(unittest.TestCase):
    """ci_wake runs on Bash and PowerShell through handlers filtered by the four words of hooks/ci_wake.py (READY_WORD,
    CONFIRM_WORD, PUSH_WORD, CREATE_WORD). The MCP ready route stays unfiltered."""

    @classmethod
    def setUpClass(cls):
        cls.settings = settings_doc()
        cls.ci_wake = hook_module("ci_wake")

    def ready_word(self):
        word = getattr(self.ci_wake, "READY_WORD", None)
        self.assertIsInstance(word, str, "hooks/ci_wake.py defines no READY_WORD string to build the filter from")
        return word

    def confirm_word(self):
        word = getattr(self.ci_wake, "CONFIRM_WORD", None)
        self.assertIsInstance(word, str, "hooks/ci_wake.py defines no CONFIRM_WORD string to build the merge filter from")
        return word

    def push_word(self):
        word = getattr(self.ci_wake, "PUSH_WORD", None)
        self.assertIsInstance(word, str, "hooks/ci_wake.py defines no PUSH_WORD string to build the draft filter from")
        return word

    def create_word(self):
        word = getattr(self.ci_wake, "CREATE_WORD", None)
        self.assertIsInstance(word, str, "hooks/ci_wake.py defines no CREATE_WORD string to build the draft filter from")
        return word

    def covering(self, tool):
        return [row for row in rows_running(self.settings, "ci_wake.py") if pre_tool_covers(row[2], tool)]

    def test_ci_wake_runs_on_bash_and_powershell_only_through_the_four_word_rows(self):
        """Each shell tool runs ci_wake through exactly four handlers, one per word: the ready, confirm, push and create rows,
        with these ifs and no other. The confirm row starts the merge watch on `merge N --confirm`; the push and create rows
        start the draft watch. A handler with no if, or any other if (such as Bash(*gh*)), fails here, since it would run
        ci_wake on calls it must not."""
        words = (self.ready_word(), self.confirm_word(), self.push_word(), self.create_word())
        for tool in ("Bash", "PowerShell"):
            with self.subTest(tool=tool):
                got = sorted(str(row[3].get("if")) for row in self.covering(tool))
                self.assertEqual(got, sorted("%s(*%s*)" % (tool, word) for word in words),
                                 "ci_wake runs on %s through handlers with if %s" % (tool, got))

    def test_the_confirm_filter_matches_a_merge_confirm_and_no_ordinary_call(self):
        rule = "Bash(*%s*)" % self.confirm_word()
        self.assertTrue(if_matches(rule, "Bash", "merge 4399 --confirm"),
                        "the confirm filter %s does not run for merge 4399 --confirm" % rule)
        for command in ("ls -la", "merge 4399 --fast-checks", "gh pr ready 12"):
            with self.subTest(command=command):
                self.assertFalse(if_matches(rule, "Bash", command),
                                 "the confirm filter %s runs for %r, an ordinary call" % (rule, command))

    def test_the_mcp_ready_route_stays_unfiltered(self):
        rows = self.covering("mcp__github__update_pull_request")
        self.assertTrue(rows, "no ci_wake row covers the MCP ready tool")
        self.assertEqual({row[3].get("if") for row in rows}, {None})

    def test_every_shape_the_hook_acts_on_is_run_by_the_bash_filter(self):
        ifs = [row[3].get("if") for row in self.covering("Bash")]
        for command, label in ACTED_SHAPES:
            with self.subTest(shape=label):
                self.assertTrue(self.ci_wake.triggers(command, False),
                                "ci_wake does not act on %r, so it is outside the shapes this case covers" % command)
                self.assertTrue(any(if_matches(text, "Bash", command) for text in ifs),
                                "no Bash filter runs ci_wake for %r; if values %s" % (command, ifs))

    def test_the_plain_powershell_shape_is_run_by_the_powershell_filter(self):
        ifs = [row[3].get("if") for row in self.covering("PowerShell")]
        self.assertTrue(self.ci_wake.triggers("gh pr ready 12", True))
        self.assertTrue(any(if_matches(text, "PowerShell", "gh pr ready 12") for text in ifs),
                        "no PowerShell filter runs ci_wake for gh pr ready 12; if values %s" % ifs)


class RereadFilter(unittest.TestCase):
    """reread_check runs on Read through a handler filtered by the handoff suffix (hooks/swlshiv_precompaction.py
    names the handoff path). The hook's own check decides which Read it acts on."""

    @classmethod
    def setUpClass(cls):
        cls.settings = settings_doc()
        cls.precompact = hook_module("swlshiv_precompaction")

    def covering(self):
        return [row for row in rows_running(self.settings, "reread_check.py") if pre_tool_covers(row[2], "Read")]

    def test_read_filter_is_the_handoff_suffix(self):
        suffix = os.path.splitext(self.precompact.handoff_path("probe-session"))[1]
        self.assertTrue(suffix, "precompact_handoff.handoff_path names no suffix")
        got = {row[3].get("if") for row in self.covering()}
        self.assertEqual(got, {"Read(*%s)" % suffix}, "reread_check runs on Read through if %s" % sorted(map(str, got)))

    def test_long_and_short_handoff_names_are_run_by_the_filter(self):
        ifs = [row[3].get("if") for row in self.covering()]
        for path in ("C:\\Users\\owner\\.claude\\handoffs\\probe-session.md",
                     "C:\\Users\\OWNER~1\\.claude\\handoffs\\probe-session.md"):
            with self.subTest(path=path):
                self.assertTrue(any(if_matches(text, "Read", path) for text in ifs),
                                "no Read filter runs reread_check for %s; if values %s" % (path, ifs))


class IfGrammar(unittest.TestCase):
    """Every `if` in settings.json is a form the probe proved, on a tool event. A form it did not prove is refused."""

    def test_every_if_in_settings_is_a_proven_form(self):
        for event, index, matcher, handler in handler_rows(settings_doc()):
            if "if" not in handler:
                continue
            with self.subTest(event=event, group=index, matcher=matcher):
                self.assertTrue(proven_if(handler["if"], event),
                                "%r on %s is not a proven form; a bad if never runs its hook" % (handler["if"], event))

    def test_the_grammar_refuses_each_unproven_form(self):
        for text, event in REFUSED_IFS:
            with self.subTest(text=text, event=event):
                self.assertFalse(proven_if(text, event))

    def test_the_grammar_accepts_each_proven_form(self):
        for text, event in ACCEPTED_IFS:
            with self.subTest(text=text, event=event):
                self.assertTrue(proven_if(text, event))


class UnfilteredHooks(unittest.TestCase):
    """prose_judge and sim_boot_record run on every call their matcher covers. Neither takes an `if`."""

    def test_prose_judge_and_sim_boot_record_rows_carry_no_if(self):
        settings = settings_doc()
        for script in ("prose_judge.py", "sim_boot_record.py"):
            rows = rows_running(settings, script, events=TOOL_EVENTS)
            with self.subTest(script=script):
                self.assertTrue(rows, "no tool-event row runs %s" % script)
                self.assertEqual([row[3] for row in rows if "if" in row[3]], [],
                                 "%s carries an if; it must stay unfiltered" % script)


class HandlerStarts(unittest.TestCase):
    """Counts the handler runs one call starts, read from settings.json. A handler whose `if` does not match the call adds no run."""

    @classmethod
    def setUpClass(cls):
        cls.settings = settings_doc()

    def test_plain_calls_start_no_more_handlers_than_the_target(self):
        for tool, value, target in COUNT_CALLS:
            starts = starts_for(self.settings, tool, value)
            with self.subTest(tool=tool, value=value):
                self.assertLessEqual(len(starts), target,
                                     "%s on %r starts %d handlers, target %d: %s" % (
                                         tool, value, len(starts), target,
                                         [(row[0], row[2], row[3].get("if")) for row in starts]))

    def test_an_edit_of_the_settings_file_still_starts_config_watch(self):
        starts = starts_for(self.settings, "Edit", "C:\\work\\proj\\.claude\\settings.json")
        scripts = [script_names(row[3].get("command", "")) for row in starts]
        self.assertTrue(any("config_watch.py" in names for names in scripts),
                        "an Edit of .claude\\settings.json starts no config_watch handler")


# Each MCP name a guard file writes in a string. The scan reads string literals by ast, so a comment never counts,
# while a docstring or an f-string counts as the code it sits in. The guard entry's matcher must list each name by
# exact name: a regex matcher lists none, and a tool the matcher does not list never reaches the guard that judges it.
MCP_NAME = re.compile(r"mcp__[\w-]+__[\w-]+")
ANSWERED_CLAIMS = os.path.join(HOOKS, "answered_claims.py")


def mcp_names_in_source(source):
    """The mcp__<server>__<tool> names in the string literals of one source text. A placeholder such as mcp__server
    or mcp__server__* holds no tool name, so it matches nothing."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.update(MCP_NAME.findall(node.value))
    return found


def guard_code_mcp_names():
    """Each MCP name in hooks/guard*.py and hooks/answered_claims.py, and each one the send table and the publish list
    build, mapped to the files that name it."""
    found = {}
    for path in sorted(glob.glob(os.path.join(HOOKS, "guard*.py"))) + [ANSWERED_CLAIMS]:
        with open(path, encoding="utf-8") as f:
            for name in mcp_names_in_source(f.read()):
                found.setdefault(name, set()).add(os.path.basename(path))
    for owner, names in (("shared_names.py", shared_names_module().SESSION_SENDS),
                         ("guard_pages.py", hooks_module("guard_pages").PAGE_TOOLS)):
        for name in names:
            if MCP_NAME.fullmatch(name):  # the built-in SendMessage is no MCP name
                found.setdefault(name, set()).add(owner)
    return found


def unlisted_mcp_names(names, matcher):
    """The names the matcher's |-list does not spell out exactly. A regex matcher spells none, so it lists none."""
    listed = matcher.split("|")
    return sorted(name for name in names if name not in listed)


class GuardCodeNamesListed(unittest.TestCase):
    """Every MCP name a guard file writes is an exact name in the guard entry's plain matcher list. The catch-all that
    matched all of them was removed, so a name the list lacks never reaches the guard that judges it."""

    def test_every_mcp_name_in_guard_code_is_listed(self):
        # Scope first: one guard entry, and the scan reads names out of guard_merge.py and out of the send table.
        matchers = guard_matchers()
        self.assertEqual(len(matchers), 1, "want one guard.py PreToolUse entry, found %d" % len(matchers))
        found = guard_code_mcp_names()
        files = set().union(*found.values())
        self.assertIn("guard_merge.py", files, "the scan reads no MCP name from guard_merge.py")
        self.assertIn("shared_names.py", files, "the scan reads no MCP name from the shared send table")
        # start_session is judged after the call, so no PreToolUse matcher lists it (StartSessionNotPreToolUse).
        names = set(found) - {START_SESSION}
        for name in unlisted_mcp_names(names, matchers[0]):
            with self.subTest(name=name):
                self.fail("the guard matcher does not list %s, which %s names"
                          % (name, ", ".join(sorted(found[name]))))

    def test_the_scan_reads_the_send_names_from_the_shared_table(self):
        # A send name that moves into hooks/shared_names.py must stay in the scan, or the matcher check goes blind to it.
        found = guard_code_mcp_names()
        for name in ("mcp__claude-code-remote__send_message", "mcp__ccd_session_mgmt__send_message"):
            with self.subTest(name=name):
                self.assertIn("shared_names.py", found.get(name, set()),
                              "the scan does not read %s from the shared send table" % name)

    def test_guard_matcher_lists_the_six_browser_tools_by_exact_name(self):
        # Rule agent-browser-file-open judges the URL-opening calls of the built-in browser and of the cloud session's
        # mcp__remote-devices__ browser. Each of the six names must be an exact entry of the guard's list: a regex that
        # happens to match a name does not count, so the matcher is split on | and each name is looked up whole.
        matchers = guard_matchers()
        self.assertEqual(len(matchers), 1, "want one guard.py PreToolUse entry, found %d" % len(matchers))
        listed = matchers[0].split("|")
        browser_tools = (
            "mcp__Claude_Browser__navigate", "mcp__Claude_Browser__preview_start", "mcp__Claude_Browser__browser_batch",
            "mcp__remote-devices__Claude_Browser__navigate", "mcp__remote-devices__Claude_Browser__preview_start",
            "mcp__remote-devices__Claude_Browser__browser_batch",
        )
        for name in browser_tools:
            with self.subTest(name=name):
                self.assertIn(name, listed, "the guard matcher does not list %s as an exact name" % name)

    def test_the_list_check_takes_exact_names_only(self):
        # A control for the check: a name the |-list spells is listed, and a regex that matches it does not list it.
        self.assertEqual(unlisted_mcp_names({"mcp__a__b"}, "Bash|mcp__a__b"), [])
        self.assertEqual(unlisted_mcp_names({"mcp__a__c"}, "Bash|mcp__a__b"), ["mcp__a__c"])
        self.assertEqual(unlisted_mcp_names({"mcp__a__b"}, "mcp__a__.*"), ["mcp__a__b"])
        self.assertEqual(unlisted_mcp_names(set(), "Bash"), [])

    def test_name_scan_reads_strings_and_not_comments(self):
        # Each line is a string or a comment a scanner could misread: a comment opener inside a string, a multi-line
        # string, a lone quote in text, an f-string, a name in a comment, and placeholders that name no tool.
        sample = "\n".join([
            'TOOL = "mcp__planted__in_a_string"',
            'HASH = "# mcp__planted__hash_opener"',
            'SLASH = "// mcp__planted__slash_opener"',
            'BLOCK = "/* mcp__planted__block_opener"',
            'TEXT = "don\'t mcp__planted__after_lone_quote"',
            'MULTI = """',
            'mcp__planted__multi_line',
            '"""',
            'FSTR = f"{1} mcp__planted__in_fstring"',
            '# mcp__planted__in_a_comment',
            'CODE = 1  # mcp__planted__in_trailing_comment',
            'PREFIX = "mcp__planted__"',
            'GLOB = "`mcp__planted__*`"',
            'SHORT = "mcp__planted"',
        ])
        self.assertEqual(mcp_names_in_source(sample), {
            "mcp__planted__in_a_string", "mcp__planted__hash_opener", "mcp__planted__slash_opener",
            "mcp__planted__block_opener", "mcp__planted__after_lone_quote", "mcp__planted__multi_line",
            "mcp__planted__in_fstring"})

    def test_scan_of_empty_source_finds_nothing(self):
        self.assertEqual(mcp_names_in_source(""), set())


# The outward MCP servers a design agent withholds in disallowedTools. The designer draws with the built-in browser
# pane, so the browser server is the one MCP server a design agent keeps.
OUTWARD_MCP = (
    "mcp__ccd_session_mgmt__*", "mcp__ccd_session__*", "mcp__ccd_pr__*", "mcp__github__*", "mcp__claude-artifacts__*",
    "mcp__claude-in-chrome__*", "mcp__computer-use__*", "mcp__d724dd59-4596-4cc7-bfe7-4306516d07ce__*",
    "mcp__start-lane__*", "mcp__Cloudflare__*",
)
# The built-in browser pane, and the cloud browser pane a linked cloud session reaches on the owner's computer
# (mcp__remote-devices__Claude_Browser__*). The bare server name counts too, so a deny of the whole server is seen.
BROWSER_SAMPLES = ("mcp__Claude_Browser", "mcp__Claude_Browser__navigate", "mcp__remote-devices",
                   "mcp__remote-devices__Claude_Browser__navigate")
AGENTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "agents")
DESIGN_AGENTS = ("designer.md", "design-reviewer.md")


def withheld_by(denied, pattern):
    """True when the disallowedTools tokens withhold the server that a `mcp__<server>__*` pattern names, by the glob
    or by the bare server name."""
    return pattern in denied or pattern[: -len("__*")] in denied


def browser_withheld(denied):
    """The tokens that withhold the built-in browser pane: a glob that matches its tool name or its bare server name."""
    return sorted({token for token in denied for sample in BROWSER_SAMPLES if fnmatch.fnmatchcase(sample, token)})


def agent_reader():
    """The frontmatter readers, each taken from its one home: lint/check_agent_models.py and hooks/guard.py."""
    for folder in (os.path.dirname(os.path.abspath(__file__)), HOOKS):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    import check_agent_models
    return check_agent_models, load_hook("guard_frontmatter", GUARD_SOURCE)


class AgentWithholds:
    """The reader the agent classes share. A mixin, so unittest runs no case from it. It reads each agent file's
    disallowedTools, never a copy of it."""

    def denied(self, agent):
        agents, guard = agent_reader()
        # Scope first: the file is there, it is the role it names, it has the list, and the list sits on its key's line.
        self.assertTrue(os.path.isfile(os.path.join(AGENTS_DIR, agent)), "agents/%s is missing" % agent)
        with open(os.path.join(AGENTS_DIR, agent), encoding="utf-8") as f:
            keys = guard.frontmatter_keys(agents.frontmatter(f.read()) or [])
        self.assertEqual(agents.scalar(keys.get("name", "")), agent[: -len(".md")], "%s: its name is not its file" % agent)
        self.assertIn("disallowedTools", keys, "%s has no disallowedTools key in its frontmatter" % agent)
        self.assertIsNone(agents.unread_list(keys), "%s: its disallowedTools list sits below its key" % agent)
        return agents.tokens(agents.scalar(keys["disallowedTools"]))


class DesignAgentsWithholdOutward(AgentWithholds, unittest.TestCase):
    """Each design agent file withholds the outward MCP servers and keeps the browser pane. The list is read from each
    file's disallowedTools, never copied from it."""

    def test_each_design_agent_withholds_each_outward_server(self):
        for agent in DESIGN_AGENTS:
            denied = self.denied(agent)
            for pattern in OUTWARD_MCP:
                with self.subTest(agent=agent, server=pattern):
                    self.assertTrue(withheld_by(denied, pattern),
                                    "%s does not withhold %s in disallowedTools" % (agent, pattern))

    def test_no_design_agent_withholds_the_browser_pane(self):
        for agent in DESIGN_AGENTS:
            with self.subTest(agent=agent):
                self.assertEqual(browser_withheld(self.denied(agent)), [],
                                 "%s withholds the built-in browser pane in disallowedTools" % agent)

    def test_the_withheld_checks_take_synthetic_lists(self):
        # Controls on the two checks, so neither passes on nothing: no token withholds a server from an empty list,
        # every outward pattern is withheld by its own list, a bare server name withholds it, and a glob withholds
        # the browser pane while a glob for another server does not.
        self.assertFalse(any(withheld_by([], pattern) for pattern in OUTWARD_MCP))
        self.assertTrue(all(withheld_by(list(OUTWARD_MCP), pattern) for pattern in OUTWARD_MCP))
        self.assertTrue(withheld_by(["mcp__github"], "mcp__github__*"))
        self.assertEqual(browser_withheld(["mcp__*"]), ["mcp__*"])
        self.assertEqual(browser_withheld(["mcp__github__*"]), [])
        self.assertEqual(browser_withheld([]), [])


# The guide withholds every MCP tool. The two catch-all agents draw on the built-in browser pane, so they withhold the
# outward servers and the remote server, and keep the pane.
GUIDE_AGENT = "claude-code-guide.md"
CATCH_ALL_AGENTS = ("general-purpose.md", "claude.md")


class GuideAndCatchAllAgents(AgentWithholds, unittest.TestCase):
    """The guide withholds every MCP tool. Each catch-all agent withholds the outward servers and the remote server, and
    keeps the browser pane. Each list is read from its file's disallowedTools, never copied from it."""

    def test_claude_code_guide_withholds_every_mcp_tool(self):
        agents, _ = agent_reader()
        self.assertIn(agents.MCP_GLOB, self.denied(GUIDE_AGENT),
                      "%s does not withhold %s in disallowedTools" % (GUIDE_AGENT, agents.MCP_GLOB))

    def test_catch_all_agents_withhold_each_outward_server_and_the_remote_server(self):
        agents, _ = agent_reader()
        for agent in CATCH_ALL_AGENTS:
            denied = self.denied(agent)
            for pattern in OUTWARD_MCP + (agents.REMOTE_SERVER + "__*",):
                with self.subTest(agent=agent, server=pattern):
                    self.assertTrue(withheld_by(denied, pattern),
                                    "%s does not withhold %s in disallowedTools" % (agent, pattern))

    def test_catch_all_agents_keep_the_browser_pane(self):
        for agent in CATCH_ALL_AGENTS:
            with self.subTest(agent=agent):
                self.assertEqual(browser_withheld(self.denied(agent)), [],
                                 "%s withholds the built-in browser pane in disallowedTools" % agent)

    def test_the_guide_and_catch_all_checks_take_synthetic_lists(self):
        # Controls on the three checks, so none passes on nothing: the MCP glob is withheld only by a list that names it,
        # the remote server is withheld by its glob or its bare name and by no outward server, and the browser check
        # catches a glob for the pane and passes a list of the outward servers.
        agents, _ = agent_reader()
        remote = agents.REMOTE_SERVER + "__*"
        self.assertNotIn(agents.MCP_GLOB, [])
        self.assertNotIn(agents.MCP_GLOB, list(OUTWARD_MCP) + [remote])
        self.assertIn(agents.MCP_GLOB, ["mcp__*"])
        self.assertFalse(withheld_by(list(OUTWARD_MCP), remote))
        self.assertTrue(withheld_by(list(OUTWARD_MCP) + [remote], remote))
        self.assertTrue(withheld_by([agents.REMOTE_SERVER], remote))
        self.assertEqual(browser_withheld(["mcp__Claude_Browser__*"]), ["mcp__Claude_Browser__*"])
        self.assertEqual(browser_withheld(list(OUTWARD_MCP) + [remote]), [])


# The four keep roles keep the browser panes, and each withholds the remote desktop's computer tools, which drive the
# owner's desktop. The roles come from the lint's MCP_KEEPING_ROLES, never a copy.
REMOTE_DESKTOP_SAMPLES = ("mcp__remote-devices__computer_batch", "mcp__remote-devices__computer_screenshot")


def samples_withheld(denied, samples):
    """The samples that some disallowedTools token withholds, as the harness matches a token: a glob matches a name it covers."""
    return [sample for sample in samples if any(fnmatch.fnmatchcase(sample, token) for token in denied)]


class KeepRolesWithholdRemoteDesktop(AgentWithholds, unittest.TestCase):
    """Each keep role withholds the remote desktop's computer tools and keeps the rest of the remote server, the cloud
    browser pane. Each list is read from its file's disallowedTools, never copied from it."""

    def test_each_keep_role_withholds_each_remote_desktop_computer_tool(self):
        agents, _ = agent_reader()
        for role in agents.MCP_KEEPING_ROLES:
            with self.subTest(role=role):
                self.assertEqual(samples_withheld(self.denied(role + ".md"), REMOTE_DESKTOP_SAMPLES),
                                 list(REMOTE_DESKTOP_SAMPLES),
                                 "%s.md does not withhold mcp__remote-devices__computer_* in disallowedTools" % role)

    def test_each_keep_role_keeps_the_remote_browser_pane(self):
        agents, _ = agent_reader()
        for role in agents.MCP_KEEPING_ROLES:
            with self.subTest(role=role):
                self.assertEqual(browser_withheld(self.denied(role + ".md")), [],
                                 "%s.md withholds the remote browser pane in disallowedTools" % role)

    def test_the_remote_desktop_and_pane_checks_take_synthetic_lists(self):
        # Controls on the two checks, so neither passes on nothing: an empty list withholds no computer tool, a glob for them
        # withholds each one and not the pane, a partial name withholds none, and a deny of the whole remote server withholds
        # the pane, which fails the keep check.
        self.assertEqual(samples_withheld([], REMOTE_DESKTOP_SAMPLES), [])
        self.assertEqual(samples_withheld(["mcp__remote-devices__computer_*"], REMOTE_DESKTOP_SAMPLES),
                         list(REMOTE_DESKTOP_SAMPLES))
        self.assertEqual(samples_withheld(["mcp__remote-devices__*"], REMOTE_DESKTOP_SAMPLES), list(REMOTE_DESKTOP_SAMPLES))
        self.assertEqual(samples_withheld(["mcp__remote-devices__compute"], REMOTE_DESKTOP_SAMPLES), [])
        self.assertEqual(browser_withheld(["mcp__remote-devices__computer_*"]), [])
        self.assertEqual(browser_withheld(["mcp__remote-devices__*"]), ["mcp__remote-devices__*"])
        self.assertEqual(browser_withheld(["mcp__remote-devices"]), ["mcp__remote-devices"])


# The PermissionRequest entries (hooks/rm_prompt_answer.py). Together the two take the prompt of every tool, so in auto mode no tool's
# prompt reaches the owner past the hook (decision auto-mode-owner-acts). The MCP entry stays exactly mcp__.*, the one form the owner
# tested as raising no start-session card (decision agent-no-remote-tools). No PermissionRequest matcher alternates with `|`.
PERMISSION_MATCHERS = ["^(?!mcp__).*$", "mcp__.*"]
RM_HOOK = "rm_prompt_answer.py"


def permission_rows():
    """(matcher, command) for each command hook in a PermissionRequest group of settings.json. A settings file with no such event gives no rows."""
    with open(SETTINGS, encoding="utf-8") as f:
        groups = json.load(f).get("hooks", {}).get("PermissionRequest", [])
    return [(group.get("matcher"), hook.get("command", ""))
            for group in groups for hook in group.get("hooks", []) if hook.get("type") == "command"]


def rm_prompt_matchers(rows):
    """The matchers of the rows whose command runs rm_prompt_answer.py, in file order."""
    return [matcher for matcher, command in rows if RM_HOOK in script_names(command)]


def alternation_matchers(rows):
    """The matchers that alternate with `|`. A matcher with no `|` names one tool or one regex, so no row is listed for it."""
    return [matcher for matcher, _command in rows if matcher is not None and "|" in matcher]


class PermissionRequestMatchers(unittest.TestCase):
    def test_two_entries_run_rm_prompt_answer(self):
        self.assertEqual(rm_prompt_matchers(permission_rows()), PERMISSION_MATCHERS,
                         "want the PermissionRequest entries %r, each running %s" % (PERMISSION_MATCHERS, RM_HOOK))

    def test_each_tool_meets_exactly_one_entry(self):
        for tool in ("Bash", "Edit", "Write", "WebFetch", "AskUserQuestion", "mcp__someserver__tool", "mcp__ccd_session__start_session"):
            with self.subTest(tool=tool):
                self.assertEqual(len([m for m in rm_prompt_matchers(permission_rows()) if re.fullmatch(m, tool)]), 1)

    def test_no_permission_request_matcher_alternates(self):
        rows = permission_rows()
        self.assertTrue(rows, "no PermissionRequest entries in settings.json: the scan reads nothing")
        self.assertEqual(alternation_matchers(rows), [], "a PermissionRequest matcher alternates with |")

    def test_alternation_scan_flags_a_pipe_matcher(self):
        # A control for the scan: a pipe matcher is listed, and the two single matchers and a missing matcher are not.
        rows = [("Bash|mcp__.*", "c"), ("mcp__.*", "c"), ("Bash", "c"), (None, "c")]
        self.assertEqual(alternation_matchers(rows), ["Bash|mcp__.*"])

    def test_rm_prompt_scan_names_only_the_rm_hook(self):
        # A control for the scan: a row that runs another script is not an rm_prompt_answer row.
        rows = [("Bash", 'g="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hooks/rm_prompt_answer.py"; exec "$c" "$g"'),
                ("Bash", 'g="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hooks/other_hook.py"; exec "$c" "$g"')]
        self.assertEqual(rm_prompt_matchers(rows), ["Bash"])


# The app's own limit for a command hook on the events that do not use command-hook-timeout: a UserPromptSubmit hook
# with none is cut at 30 s, and SessionEnd hooks share 1.5 s unless one sets its own
# (https://code.claude.com/docs/en/hooks.md, Timeouts).
EVENT_DEFAULTS = {"UserPromptSubmit": 30, "SessionEnd": 1.5}
SESSION_END_MOST_ROW = "session-end-hook-timeout-most"  # the most a SessionEnd hook's own timeout may reach: one row of hooks/limits.json


def session_end_most():
    """The value of row SESSION_END_MOST_ROW. A missing row fails the test as an assert, not as a KeyError."""
    limits = hooks_module("limits")
    if SESSION_END_MOST_ROW not in [row["id"] for row in limits.rows()]:
        raise AssertionError("limits.json has no row %s" % SESSION_END_MOST_ROW)
    return limits.limit(SESSION_END_MOST_ROW)


def cut_short(settings):
    """(event, limit) for each command hook that the app cuts before the most it allows that event."""
    most = hooks_module("limits").limit(COMMAND_HOOK_ROW)
    most_by_event = {"SessionEnd": session_end_most()}
    found = []
    for event, groups in settings.get("hooks", {}).items():
        for group in groups:
            for hook in group.get("hooks", []):
                limit = hook.get("timeout", EVENT_DEFAULTS.get(event, most))
                if limit < most_by_event.get(event, most):
                    found.append((event, limit))
    return found


class NoLimitOfOurOwn(unittest.TestCase):
    """A hook the app cuts is discarded: a guard stops guarding and a start loses its lines (decision hang-stop)."""

    def test_no_hook_is_cut_before_the_most_the_app_allows(self):
        with open(SETTINGS, encoding="utf-8") as handle:
            self.assertEqual(cut_short(json.load(handle)), [])

    def test_the_scan_reads_each_event_default(self):
        entry = lambda **limit: [{"hooks": [dict(type="command", command="c", **limit)]}]
        self.assertEqual(cut_short({"hooks": {"Stop": entry(timeout=10), "PreToolUse": entry(), "PostToolUse": entry(timeout=3600),
                                             "UserPromptSubmit": entry(), "SessionEnd": entry(timeout=60) + entry(timeout=30) + entry()}}),
                         [("Stop", 10), ("UserPromptSubmit", 30), ("SessionEnd", 30), ("SessionEnd", 1.5)])


if __name__ == "__main__":
    unittest.main()
