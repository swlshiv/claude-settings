#!/usr/bin/env python3
"""A hook row in settings.json must not start python where its script does nothing.
Run: python3 lint/test_hook_platform_exit.py -v

Each case runs the row's command string from settings.json (never a copy) through `sh -c`, with PATH
set to one folder of stubs. A stub python records each start. Where the script does nothing, the row
must exit 0, silent, with no python start. Where it works, the row must reach python.
- stall_watch --hook: on MINGW a foreground call exits before python; a background call reaches python
  with the payload, so the hook can give it the shell-job keeper prefix. Off MINGW the row reaches python.
  --stop has no posix check, so its row must still reach python on Windows.
- sim_boot_record (Pre and Post rows): does nothing without xcrun.
- ci_wake: watches a `gh pr ready` call in the COMMAND (ci_wake.triggers), and, on the draft route below, a push or a
  create --draft whose result names the PR. The row reads the
  payload first. It starts python for `gh pr ready`, with runs of spaces or tabs between the words,
  for a gh in any case, with `.exe`, quoted or with a full path, for a quoted `pr` or `ready`, and
  for `gh pr ready --undo` (python then watches nothing: the row is no parser). It starts none for
  another "ready" (`npm run ready`, a title, a description), none for the phrase in tool_response
  only, and none for `pr ready` in another case: python reads those lowercase only. It hands the
  same bytes and the exit code through. Empty stdin still reaches python, which
  reports "CI unknown". Each case asks ci_wake.triggers too, so no row hides a call python watches.
  The cloud's ready route (ci-wake-mcp-ready): an MCP update_pull_request call with draft false also
  reaches python, and the PostToolUse matcher covers that tool name. An MCP call with draft absent or
  true starts none, even when its body holds the ready words. The confirm row (`if` Bash(*confirm*) and
  PowerShell(*confirm*)) runs the same command: a merge with --confirm reaches python, and ci_wake.merge_calls reads it.
  The draft route (ci-wake-draft-parity): a push whose command names a branch reaches python through some ci_wake row,
  with the push output in the payload's stderr; so does a `gh pr create --draft`, and an MCP create_pull_request with
  draft true. A `ls`, a `git log --grep=push` or an `echo pushed` reaches python through no ci_wake row. Rows are found by
  their matcher and `if` (draft_rows), so a row's own name does not matter.
  A backslash-newline continued `merge N --confirm` is read the same way.
  A `merge N --ready` reaches python on some row whose `if` runs for it (the head's CI watch needs python).
- stall_watch --hook, a foreground call: a MSYSTEM MINGW* exits early; with MSYSTEM unset, a MINGW uname does. Cygwin and MSYS
  pythons report os.name "posix".
- MergeReadyWatch: the hook that a `merge N --ready` row starts, run for real, watches the head's run on an open PR that is not
  a draft. A green head run gives one line that says to run `merge N --confirm`; a red one gives its failed jobs. A draft PR, and
  the quoted, heredoc and comment forms, start no watch. A backslash-newline continued `merge N --ready` (the flag on the next
  line) watches as the one-line form does. Its harness is loaded from hooks/test_ci_wake.py, not copied.
- PrunedTreeWatch: the installed tree the hook was started from is removed while it waits (merge/install_from_main.sh
  prune_trees). The hook runs from a copy of the tree, the copy is removed at the watch's first pause, and each watch
  still ends on its real verdict line. A copy that never held clear_rule.py reads unknown. The same harness.
Override the settings file with HOOK_PLATFORM_EXIT_SETTINGS.
"""
import fnmatch
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import _test_temp  # noqa: F401  drops the caller's MAILBOX_REPO, so no run reaches the real mail repo

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.environ.get("HOOK_PLATFORM_EXIT_SETTINGS") or os.path.join(HERE, "..", "settings.json")
SH = shutil.which("sh")
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))   # ci_wake: the script a CiWake row guards
# Tools a row may use besides builtins. Each becomes a wrapper in the stub folder, so a row never
# finds the host's python, xcrun or uname.
PASS_THROUGH = ("cat", "grep", "sed", "tr", "head", "cut", "awk", "wc", "tee", "dirname", "basename")

# Git for Windows' bin/sh.exe puts /usr/bin (the real uname) ahead of PATH, so a stub uname would never
# run. This prefix sets PATH again, in POSIX form, before the row runs. (Same line as in
# hooks/test_wrappers.py: the two suites are standalone scripts.)
PATH_FIRST = 'if command -v cygpath >/dev/null 2>&1; then PATH=$(cygpath -up "$STUB_PATH"); export PATH; fi; '

STUB_PYTHON = '#!/bin/sh\necho "$0 $*" >> "$STUB_LOG"\ncat > "$STUB_LOG.stdin"\nexit "${STUB_RC:-0}"\n'


MCP_READY = "mcp__github__update_pull_request"   # the cloud's ready route: draft false marks a PR ready
MCP_CREATE = "mcp__github__create_pull_request"  # the cloud's create route: draft true makes a draft PR

# The payloads a PreToolUse Bash row gets: a background call, and two foreground ones (no key, or false).
BACKGROUND = json.dumps({"tool_name": "Bash", "tool_input": {"command": "sleep 1", "run_in_background": True}})
FOREGROUND = json.dumps({"tool_name": "Bash", "tool_input": {"command": "sleep 1"}})
FOREGROUND_FALSE = json.dumps({"tool_name": "Bash", "tool_input": {"command": "sleep 1", "run_in_background": False}})


def script_hooks(script):
    """[(event, matcher, if, command)] for every settings.json hook whose command runs hooks/<script>. if is None for a
    hook with no `if` filter."""
    needle = "/%s\"" % script
    with open(SETTINGS, encoding="utf-8") as f:
        events = json.load(f)["hooks"]
    return [(ev, e.get("matcher", ""), h.get("if"), h["command"]) for ev, entries in events.items() for e in entries
            for h in e["hooks"] if needle in h.get("command", "")]


def script_entries(script):
    """[(event, matcher, command)] for every settings.json hook whose command runs hooks/<script>."""
    return [(ev, matcher, command) for ev, matcher, _if, command in script_hooks(script)]


def rows(script):
    """[(event, command)] for every settings.json hook whose command runs hooks/<script>."""
    return [(ev, command) for ev, _matcher, command in script_entries(script)]


def run_row(command, script, payload="{}", platform="posix", xcrun=True, rc=0, uname=None, msystem=None):
    """-> (CompletedProcess, [python starts], python's stdin bytes or None). Bytes in and out, so no
    newline translation hides a change. msystem sets the row's MSYSTEM; None leaves it unset."""
    if SH is None:
        raise RuntimeError("no sh on PATH; these tests need Git Bash on Windows")
    with tempfile.TemporaryDirectory() as root:
        stubs, cfg = os.path.join(root, "stubs"), os.path.join(root, "cfg")
        os.makedirs(stubs)
        os.makedirs(os.path.join(cfg, "hooks"))
        open(os.path.join(cfg, "hooks", script), "w").close()  # the row passes its [ -f ] check

        def put(name, body):
            path = os.path.join(stubs, name)
            with open(path, "w", newline="\n") as f:
                f.write(body)
            os.chmod(path, 0o755)

        for name in ("python3", "python"):
            put(name, STUB_PYTHON)
        put("uname", '#!/bin/sh\necho "$FAKE_UNAME"\n')
        if xcrun:
            put("xcrun", "#!/bin/sh\nexit 0\n")
        for name in PASS_THROUGH:
            real = shutil.which(name)
            if real:
                put(name, '#!/bin/sh\nexec "%s" "$@"\n' % real.replace("\\", "/"))
        log = os.path.join(root, "calls.log")
        env = {"PATH": stubs, "STUB_PATH": stubs, "CLAUDE_CONFIG_DIR": cfg, "STUB_LOG": log, "STUB_RC": str(rc),
               "FAKE_UNAME": uname or "Linux"}
        if platform == "nt":
            env.update(FAKE_UNAME=uname or "MINGW64_NT-10.0-26200", OS="Windows_NT", OSTYPE="msys")
        # Git's bin/sh.exe sets MSYSTEM=MINGW64 at its start, so the shell line sets or clears it. (Same line as in
        # hooks/test_wrappers.py: the two suites are standalone scripts.)
        msystem_cmd = "unset MSYSTEM; " if msystem is None else "MSYSTEM=%s; export MSYSTEM; " % msystem
        done = subprocess.run([SH, "-c", PATH_FIRST + msystem_cmd + command], env=env, input=payload.encode("utf-8"),
                              capture_output=True, timeout=60)
        calls = open(log).read().splitlines() if os.path.exists(log) else []
        seen = open(log + ".stdin", "rb").read() if os.path.exists(log + ".stdin") else None
        return done, calls, seen


class Quiet(unittest.TestCase):
    def assert_does_nothing(self, result):
        done, calls, _ = result
        self.assertEqual(calls, [], "python started")
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b"", b""))

    def assert_reaches_python(self, result, script, flag=None):
        done, calls, _ = result
        self.assertEqual(len(calls), 1, "want one python start, got %r" % calls)
        self.assertIn(script, calls[0])
        if flag:
            self.assertIn(flag, calls[0])


class StallWatch(Quiet):
    script = "stall_watch.py"

    def row(self, flag):
        hits = [c for _ev, c in rows(self.script) if (" %s;" % flag) in c]
        self.assertEqual(len(hits), 1, "want one %s row" % flag)
        return hits[0]

    def test_hook_row_on_mingw_starts_python_only_for_a_background_call(self):
        row = self.row("--hook")
        for payload in (FOREGROUND, FOREGROUND_FALSE):
            with self.subTest(payload=payload):
                self.assert_does_nothing(run_row(row, self.script, payload=payload, platform="nt"))
        with self.subTest(payload=BACKGROUND):
            result = run_row(row, self.script, payload=BACKGROUND, platform="nt")
            self.assert_reaches_python(result, self.script, "--hook")
            self.assertEqual(result[2], BACKGROUND.encode("utf-8"), "the row did not hand python the payload")

    def test_hook_row_reaches_python_on_posix(self):
        self.assert_reaches_python(run_row(self.row("--hook"), self.script), self.script, "--hook")

    def test_hook_row_reaches_python_on_cygwin_and_msys_uname(self):
        for uname in ("CYGWIN_NT-10.0-26200", "MSYS_NT-10.0-26200"):
            with self.subTest(uname=uname):
                self.assert_reaches_python(
                    run_row(self.row("--hook"), self.script, platform="nt", uname=uname),
                    self.script, "--hook")

    def test_stop_row_still_reaches_python_off_posix(self):
        self.assert_reaches_python(run_row(self.row("--stop"), self.script, platform="nt", msystem="MINGW64"),
                                   self.script, "--stop")


class SimBootRecord(Quiet):
    script = "sim_boot_record.py"

    def each_row(self):
        found = rows(self.script)
        self.assertEqual(sorted(ev for ev, _ in found), ["PostToolUse", "PreToolUse"])
        return found

    def test_rows_exit_before_python_without_xcrun(self):
        for ev, command in self.each_row():
            with self.subTest(event=ev):
                self.assert_does_nothing(run_row(command, self.script, xcrun=False))

    def test_rows_reach_python_with_xcrun(self):
        for ev, command in self.each_row():
            with self.subTest(event=ev):
                self.assert_reaches_python(run_row(command, self.script), self.script)

    def test_rows_reach_python_on_windows_shell_with_xcrun(self):
        # The check is xcrun alone, not the platform.
        for ev, command in self.each_row():
            with self.subTest(event=ev):
                self.assert_reaches_python(run_row(command, self.script, platform="nt", msystem="MINGW64"),
                                           self.script)


def if_admits(rule, tool, command):
    """True when a settings `if` rule (`Bash(*ready*)`) runs its hook for a call of `tool` with `command`. The reading is
    the one lint/test_settings_matcher.py `if_matches` gives: a glob over the text, case-sensitive for Bash and not for
    PowerShell. A copy here, not an import: that file is a test module, and importing it runs its own setup."""
    m = re.fullmatch(r"(\w+)\((.*)\)", rule or "")
    if not m or m.group(1) != tool:
        return False
    flags = re.S | (re.I if tool == "PowerShell" else 0)
    return re.fullmatch(".*".join(re.escape(part) for part in m.group(2).split("*")), command, flags) is not None


class CiWake(Quiet):
    script = "ci_wake.py"

    def admitting_rows(self, tool, command):
        """The ci_wake rows whose `if` runs for this call. A row with no `if` runs for each call its matcher covers."""
        return [cmd for ev, matcher, cond, cmd in script_hooks(self.script)
                if ev == "PostToolUse" and re.fullmatch(matcher, tool) and (cond is None or if_admits(cond, tool, command))]

    def command(self, tool="Bash", word="ready"):
        """The ci_wake row the harness runs for this tool and word: the PostToolUse row whose matcher covers the tool and
        whose `if` is `<tool>(*<word>*)`. The "ready" row runs for a gh pr ready, the "confirm" row for a merge --confirm.
        The MCP route has no `if`: command(MCP_READY) takes that row, whatever the word."""
        want = None if tool == MCP_READY else "%s(*%s*)" % (tool, word)
        found = [cmd for ev, matcher, cond, cmd in script_hooks(self.script)
                 if ev == "PostToolUse" and re.fullmatch(matcher, tool) and cond == want]
        self.assertEqual(len(found), 1, "want one ci_wake row for %s with if %r" % (tool, want))
        return found[0]

    def assert_watch(self, command, tool, want=True):
        """The row's own script must (not) watch this command, or the row case built on it proves nothing."""
        import ci_wake
        got = bool(ci_wake.triggers(command, tool == "PowerShell"))
        self.assertEqual(got, want, "ci_wake.triggers %s %r: re-point this case"
                         % ("no longer watches" if want else "now watches", command))

    def assert_merge_watch(self, command, tool, want=True):
        """ci_wake reads the command as a merge --confirm (merge_calls), or not. The confirm row's case rests on it."""
        import ci_wake
        reads = getattr(ci_wake, "merge_calls", None)
        self.assertTrue(callable(reads), "hooks/ci_wake.py has no merge_calls to read a merge --confirm with")
        got = bool(reads(command, tool, "/x"))
        if want:
            msg = "ci_wake.merge_calls does not read a merge in %r" % command
        else:
            msg = "ci_wake.merge_calls reads a merge in %r: re-point this control" % command
        self.assertEqual(got, want, msg)

    def draft_rows(self, tool, command):
        """The ci_wake rows a call reaches: each PostToolUse row whose matcher covers the tool and whose `if`, if it has
        one, matches the text `<tool>(<command>)`. Found by matcher and `if` alone, so a row's name does not matter."""
        return [cmd for ev, matcher, cond, cmd in script_hooks(self.script)
                if ev == "PostToolUse" and re.fullmatch(matcher, tool)
                and (cond is None or fnmatch.fnmatchcase("%s(%s)" % (tool, command), cond))]

    def assert_draft_reaches_python(self, tool, command, payload):
        """Some ci_wake row reaches python with the same bytes. Every row that reaches python hands them through."""
        results = [run_row(cmd, self.script, payload) for cmd in self.draft_rows(tool, command)]
        self.assertTrue(results, "no ci_wake row passes %r: the draft route is not wired" % command)
        reached = [r for r in results if r[1]]
        self.assertTrue(reached, "no ci_wake row starts python for %r" % command)
        for result in reached:
            self.assertEqual(result[2], payload.encode("utf-8"), "a row changed the bytes it hands python")

    def test_draft_route_push_reaches_python(self):
        # A push to a branch: the push output (git's line, on stderr) is in the payload. The row reads tool_input for
        # the command and passes the payload through. The push is the same in every row's view: one branch, one line.
        for command in ("git push origin hook-wave-2", "git push -u origin hook-wave-2",
                        "git push origin HEAD:hook-wave-2"):
            with self.subTest(command=command):
                payload = self.payload(command, stderr="   6e0d4c3..9f3c2a1  hook-wave-2 -> hook-wave-2\n")
                self.assert_draft_reaches_python("Bash", command, payload)

    def test_draft_route_gh_pr_create_draft_reaches_python(self):
        command = 'gh pr create --draft --title "Lane" --body "x"'
        payload = self.payload(command, response="https://github.com/swlshiv/claude-settings/pull/12\n")
        self.assert_draft_reaches_python("Bash", command, payload)

    def test_draft_route_no_push_or_create_starts_no_python(self):
        # Text that names no push and no create: no ci_wake row starts python for it.
        for command in ("ls -la", "git log --grep=push", "echo pushed", "git status"):
            with self.subTest(command=command):
                for cmd in self.draft_rows("Bash", command):
                    self.assert_does_nothing(run_row(cmd, self.script, self.payload(command)))

    @staticmethod
    def payload(command, tool="Bash", response="", response_first=False, indent=None, description="d",
                compact=False, stderr=""):
        """A PostToolUse payload as the harness sends it, tool_response included. compact drops the spaces
        after the colons and commas, so the row's case reads "tool_name":"Bash" with no space. stderr: what the
        command wrote to stderr (git writes a push's refs there)."""
        parts = [("session_id", "abc"), ("transcript_path", "/t.jsonl"), ("cwd", "/x"),
                 ("hook_event_name", "PostToolUse"), ("tool_name", tool)]
        call = ("tool_input", {"command": command, "description": description})
        reply = ("tool_response", {"stdout": response, "stderr": stderr, "interrupted": False})
        parts += [reply, call] if response_first else [call, reply]
        return json.dumps(dict(parts + [("tool_use_id", "toolu_1")]), indent=indent,
                          separators=(",", ":") if compact else None)

    def test_command_without_ready_starts_no_python(self):
        # Both shell rows, on both shells: the ready row and the confirm row carry the same command text, so neither starts
        # python here. The confirm row's shell prefilter is the `--confirm` in its pattern, so a call that names `confirm`
        # without `--confirm` exits in the shell, before python: those two forms are the prefilter's own case.
        for word in ("ready", "confirm"):
            for tool in ("Bash", "PowerShell"):
                commands = ["ls -la", "gh pr view 12", "git push origin HEAD:x", "merge 4399 --fast-checks"]
                if word == "confirm":
                    commands += ["git log --grep=confirm", "echo confirmed"]
                for command in commands:
                    with self.subTest(word=word, tool=tool, command=command):
                        self.assert_does_nothing(run_row(self.command(tool, word), self.script, self.payload(command, tool)))

    def test_other_ready_text_starts_no_python(self):
        # "ready" in a script name, a title, a later word, a description, or another case.
        for command, tool, description in (
                ("echo already-ready", "Bash", "d"),
                ("npm run ready", "Bash", "d"),
                ("gh pr create --draft --title 'Make hooks ready'", "Bash", "d"),
                ("gh pr view 5 --json isDraft && echo ready", "Bash", "d"),
                ("echo ready pr gh", "Bash", "d"),
                ("git pull", "Bash", "Check the PR is ready"),
                ("GH PR READY 12", "Bash", "d"),
                ("gh pr Ready 7", "PowerShell", "d")):
            with self.subTest(command=command, description=description):
                self.assert_watch(command, tool, want=False)
                payload = self.payload(command, tool, description=description)
                self.assert_does_nothing(run_row(self.command(tool), self.script, payload))

    def test_ready_only_in_tool_response_starts_no_python(self):
        # The phrase itself in the response must not start python either: the row reads tool_name and tool_input only.
        for first in (False, True):
            for out in ("Already up to date.", "Ready to merge", "READY", "Next: gh pr ready 12"):
                with self.subTest(response_first=first, out=out):
                    payload = self.payload("git pull", response=out, response_first=first)
                    self.assert_does_nothing(run_row(self.command(), self.script, payload))

    def test_command_with_ready_reaches_python_with_same_bytes(self):
        for command, tool, out in (("gh pr ready 12", "Bash", "ok"),
                                   ("gh pr ready 7", "PowerShell", "Already up to date."),
                                   ('echo "a\\b" && gh pr ready 3\nls', "Bash", "line1\nline2\\n")):
            for first in (False, True):
                with self.subTest(command=command, tool=tool, response_first=first):
                    self.assert_watch(command, tool)
                    payload = self.payload(command, tool, out, first)
                    result = run_row(self.command(tool), self.script, payload)
                    self.assert_reaches_python(result, self.script)
                    self.assertEqual(result[2], payload.encode("utf-8"))

    def test_gh_pr_ready_forms_reach_python(self):
        # Each form is one ci_wake.triggers watches. A row that drops one loses a CI wake.
        for command, tool in (("gh pr ready 12", "Bash"),
                              ("cd x && gh pr ready 5", "Bash"),
                              ("gh   pr    ready 5", "Bash"),
                              ("gh\tpr\tready 5", "Bash"),
                              ("echo hi\ngh pr ready 5", "Bash"),
                              ("GH_REPO=o/r gh pr ready 5", "Bash"),
                              ("gh pr ready 5 -R o/r", "Bash"),
                              ("gh.exe pr ready 5", "PowerShell"),
                              ("& gh pr ready 5", "PowerShell"),
                              # A quoted or full-path gh, a quoted word, another case of the gh word.
                              ('& "C:\\Program Files\\GitHub CLI\\gh.exe" pr ready 5', "PowerShell"),
                              ('"/c/Program Files/GitHub CLI/gh.exe" pr ready 5', "Bash"),
                              ('& "$env:LOCALAPPDATA\\Programs\\gh\\bin\\gh.exe" pr ready 5', "PowerShell"),
                              ('"gh" pr ready', "Bash"),
                              ('gh "pr" ready', "Bash"),
                              ("gh pr 'ready'", "Bash"),
                              ("gh.EXE pr ready", "PowerShell"),
                              ("GH pr ready 5", "PowerShell"),
                              # PowerShell joins a line with a backtick before the newline.
                              ("gh `\npr ready 5", "PowerShell"),
                              ("gh pr `\nready 5", "PowerShell")):
            with self.subTest(command=command, tool=tool):
                self.assert_watch(command, tool)
                payload = self.payload(command, tool)
                result = run_row(self.command(tool), self.script, payload)
                self.assert_reaches_python(result, self.script)
                self.assertEqual(result[2], payload.encode("utf-8"))

    def test_compact_shell_ready_reaches_python_with_same_bytes(self):
        # Compact JSON has no space after "tool_name":, so the row's case must match the Bash and PowerShell
        # names with no space. Each case checks the payload is compact before the row runs on it.
        for command, tool in (("gh pr ready 12", "Bash"), ("gh pr ready 7", "PowerShell")):
            for first in (False, True):
                with self.subTest(command=command, tool=tool, response_first=first):
                    self.assert_watch(command, tool)
                    payload = self.payload(command, tool, "ok", first, compact=True)
                    self.assertIn('"tool_name":"%s"' % tool, payload)
                    result = run_row(self.command(tool), self.script, payload)
                    self.assert_reaches_python(result, self.script)
                    self.assertEqual(result[2], payload.encode("utf-8"))

    def test_undo_reaches_python_and_python_decides(self):
        # The row finds the phrase and leaves flags to ci_wake.ready_call, the one home of that parse.
        command = "gh pr ready --undo 12"
        self.assert_watch(command, "Bash", want=False)
        self.assert_reaches_python(run_row(self.command(), self.script, self.payload(command)), self.script)

    def test_merge_confirm_reaches_python_on_the_confirm_row(self):
        # The confirm row (`if` Bash(*confirm*) / PowerShell(*confirm*)) carries the same command text as the ready row. So a
        # merge with --confirm reaches python there, with the same bytes, and ci_wake reads it as a merge. A quoted --confirm
        # reaches python too (the row is no parser, as for --undo), and ci_wake reads no merge in it. A merge without --confirm
        # starts none. A --confirm continued onto a second line (a backslash-newline) is a merge too: it reaches python, and
        # ci_wake reads it as one.
        for command, tool in (("merge 4399 --confirm", "Bash"), ("~/.claude/bin/merge 4399 --confirm", "Bash"),
                              ("merge 4399 --confirm", "PowerShell"), ("merge 4399 \\\n  --confirm", "Bash")):
            with self.subTest(command=command, tool=tool):
                self.assert_merge_watch(command, tool, want=True)
                payload = self.payload(command, tool)
                result = run_row(self.command(tool, "confirm"), self.script, payload)
                self.assert_reaches_python(result, self.script)
                self.assertEqual(result[2], payload.encode("utf-8"))
        quoted = 'echo "merge 4399 --confirm"'
        self.assert_merge_watch(quoted, "Bash", want=False)
        self.assert_reaches_python(run_row(self.command("Bash", "confirm"), self.script, self.payload(quoted)), self.script)
        plain = "merge 4399 --fast-checks"
        self.assert_merge_watch(plain, "Bash", want=False)
        self.assert_does_nothing(run_row(self.command("Bash", "confirm"), self.script, self.payload(plain)))

    def test_merge_ready_reaches_python_on_a_row_whose_if_admits_it(self):
        # A `merge N --ready` starts the CI watch of the head's run, and that watch runs in python. So some ci_wake row whose
        # `if` runs for the call must reach python with the same bytes. Today the ready row's `if` (Bash(*ready*)) runs for it,
        # and the shell prefilter exits before python, since the prefilter reads only `gh ... ready` and `--confirm`. Which row
        # admits it is the builder's choice, so this asks only that one that does reaches python. Control: merge --confirm
        # reaches python on the confirm row, as it does today.
        self.assert_reaches_python(run_row(self.command("Bash", "confirm"), self.script, self.payload("merge 4399 --confirm")),
                                   self.script)
        for command, tool in (("merge 4399 --ready", "Bash"), ("~/.claude/bin/merge 4399 --ready", "Bash"),
                              ("merge 4399 --ready", "PowerShell")):
            with self.subTest(command=command, tool=tool):
                payload = self.payload(command, tool)
                rows = self.admitting_rows(tool, command)
                self.assertTrue(rows, "no ci_wake row's if runs for %r" % command)
                reached = [r for r in (run_row(row, self.script, payload) for row in rows) if r[1]]
                self.assertTrue(reached, "no ci_wake row whose if runs for %r starts python" % command)
                self.assert_reaches_python(reached[0], self.script)
                self.assertEqual(reached[0][2], payload.encode("utf-8"))

    def test_multi_line_payload_reaches_python_unchanged(self):
        # `i=$(cat)` drops trailing newlines only; every other byte must arrive.
        payload = self.payload("gh pr ready 12\n\techo \u00e9 \\n", response="a\r\nb", indent=2)
        result = run_row(self.command(), self.script, payload + "\n")
        self.assert_reaches_python(result, self.script)
        self.assertEqual(result[2], payload.encode("utf-8"))

    def test_empty_stdin_reaches_python(self):
        # Python, not the row, reports "CI unknown" on unreadable input.
        result = run_row(self.command(), self.script, "")
        self.assert_reaches_python(result, self.script)
        self.assertEqual(result[2], b"")

    def test_python_exit_code_reaches_the_harness(self):
        # Exit 2 is the wake. A prefilter that swallowed it would never wake the session.
        done, _, _ = run_row(self.command(), self.script, self.payload("gh pr ready 12"), rc=2)
        self.assertEqual(done.returncode, 2)

    @staticmethod
    def mcp_payload(tool_input, tool=MCP_READY, compact=False, response=None):
        """A PostToolUse payload for an MCP call, as the harness sends it. The row reads tool_name and tool_input only.
        compact drops the spaces after the colons and commas, so a draft field reads "draft":false. response: the
        call's result, the PR object a create returns (its tool_response), when given."""
        parts = {"session_id": "abc", "transcript_path": "/t.jsonl", "cwd": "/x",
                 "hook_event_name": "PostToolUse", "tool_name": tool,
                 "tool_input": tool_input, "tool_use_id": "toolu_1"}
        if response is not None:
            parts["tool_response"] = response
        return json.dumps(parts, separators=(",", ":") if compact else None)

    def post_matchers(self):
        found = [m for ev, m, _command in script_entries(self.script) if ev == "PostToolUse"]
        self.assertTrue(found, "no PostToolUse entry runs ci_wake.py")
        return found

    def test_post_matcher_covers_the_shell_ready_tools(self):
        # Control: the Bash and PowerShell calls already reach the row, so their matcher covers them now.
        matchers = self.post_matchers()
        for tool in ("Bash", "PowerShell"):
            with self.subTest(tool=tool):
                self.assertTrue(any(re.fullmatch(m, tool) for m in matchers),
                                "no ci_wake matcher covers %s: %r" % (tool, matchers))

    def test_post_matcher_covers_the_mcp_ready_tool(self):
        matchers = self.post_matchers()
        self.assertTrue(any(re.fullmatch(m, MCP_READY) for m in matchers),
                        "no ci_wake matcher covers %s: %r" % (MCP_READY, matchers))

    def test_mcp_ready_call_reaches_python_with_same_bytes(self):
        # The cloud's ready route (ci-wake-mcp-ready). The row's gh, pr, ready grep never applies to an MCP
        # call. This call passes the draft false pattern, because its draft field is false.
        payload = self.mcp_payload({"owner": "swlshiv", "repo": "claude-settings", "pullNumber": 12,
                                    "draft": False})
        result = run_row(self.command(MCP_READY), self.script, payload)
        self.assert_reaches_python(result, self.script)
        self.assertEqual(result[2], payload.encode("utf-8"))

    def assert_mcp_watch(self, tool_input, want):
        """The row's script must (not) watch this MCP call, or the row case built on it proves nothing."""
        import ci_wake
        got = bool(ci_wake.mcp_ready_calls(tool_input))
        self.assertEqual(got, want, "ci_wake.mcp_ready_calls %s %r: re-point this case"
                         % ("no longer watches" if want else "now watches", tool_input))

    def mcp_row(self, tool_input, compact=False):
        """-> (payload, row result) for one MCP update_pull_request call. The matcher must cover the tool first."""
        self.assertTrue(any(re.fullmatch(m, MCP_READY) for m in self.post_matchers()),
                        "no ci_wake matcher covers %s" % MCP_READY)
        payload = self.mcp_payload(tool_input, compact=compact)
        return payload, run_row(self.command(MCP_READY), self.script, payload)

    def test_mcp_ready_call_without_draft_starts_no_python(self):
        # The draft pattern reads tool_input, not the ready words in the body, so a call that marks no
        # PR ready starts no python.
        tool_input = {"owner": "swlshiv", "repo": "claude-settings", "pullNumber": 12,
                      "body": "Next: gh pr ready 12 after review."}
        self.assertNotIn("draft", tool_input)
        self.assert_mcp_watch(tool_input, want=False)
        _, result = self.mcp_row(tool_input)
        self.assert_does_nothing(result)

    def test_mcp_ready_call_with_draft_true_starts_no_python(self):
        tool_input = {"owner": "swlshiv", "repo": "claude-settings", "pullNumber": 12, "draft": True}
        self.assert_mcp_watch(tool_input, want=False)
        _, result = self.mcp_row(tool_input)
        self.assert_does_nothing(result)

    def test_mcp_ready_call_with_compact_draft_false_reaches_python(self):
        # Compact JSON: the row's draft pattern allows zero spaces after the colon.
        tool_input = {"owner": "swlshiv", "repo": "claude-settings", "pullNumber": 12, "draft": False}
        self.assert_mcp_watch(tool_input, want=True)
        payload, result = self.mcp_row(tool_input, compact=True)
        self.assertIn('"draft":false', payload)
        self.assert_reaches_python(result, self.script)
        self.assertEqual(result[2], payload.encode("utf-8"))

    def test_draft_route_mcp_create_draft_true_reaches_python(self):
        # The cloud's draft route: create_pull_request with draft true makes a draft PR, and its result is the PR object.
        # Its matcher must cover the create tool, and some ci_wake row must reach python with the same bytes.
        self.assertTrue(any(re.fullmatch(m, MCP_CREATE) for m in self.post_matchers()),
                        "no ci_wake matcher covers %s" % MCP_CREATE)
        # copy-of: hooks/test_ci_wake.py: the MCP create arguments, held there in mcp_create(); a pointer would import that module, whose import makes a temp folder and loads the merge fixture
        tool_input = {"owner": "swlshiv", "repo": "claude-settings", "title": "Lane", "head": "hook-wave-2",
                      "base": "main", "draft": True}
        response = {"number": 12, "html_url": "https://github.com/swlshiv/claude-settings/pull/12", "draft": True,
                    "head": {"ref": "hook-wave-2"}}
        payload = self.mcp_payload(tool_input, tool=MCP_CREATE, compact=True, response=response)
        self.assertIn('"draft":true', payload)
        self.assert_draft_reaches_python(MCP_CREATE, "", payload)


def ci_wake_cases():
    """The case harness of hooks/test_ci_wake.py, loaded from that file: its fakes, fixtures and expect_* checks. One home:
    that file keeps its cases, and this file calls the shared helpers. Loaded in setUpClass, so the other classes do not
    pay for its setup (a temp folder and the stubs)."""
    spec = importlib.util.spec_from_file_location(
        "ci_wake_cases", os.path.join(HERE, "..", "hooks", "test_ci_wake.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MergeReadyWatch(unittest.TestCase):
    """A `merge N --ready` on an open PR that is not a draft watches the PR head's run, as `gh pr ready N` does. The hook
    runs for real (hooks/ci_wake.py). The harness's expect_* checks append to its FAILS list and never raise, so each form
    checks its own slice of that list."""

    @classmethod
    def setUpClass(cls):
        cls.w = ci_wake_cases()

    def test_merge_ready_watches_the_head_run_and_says_confirm_on_green(self):
        w = self.w
        for tool, command in ((w.bash, "merge 4399 --ready"), (w.bash, "~/.claude/bin/merge 4399 --ready"),
                              (w.powershell, "merge 4399 --ready"), (w.bash, "merge 4399 \\\n  --ready")):
            label = "%s (%s tool)" % (command, "PowerShell" if tool is w.powershell else "Bash")
            with self.subTest(form=label):
                n = len(w.FAILS)
                res = w.run_hook(tool(command), w.fixture([w.pr(4399)], [w.LATE_906]), launcher=w.FAST_SLEEP_LAUNCHER)
                w.expect_verdict(label, res, "green")
                w.expect_watch(label, res, ["906"] * 3)
                w.check("%s: the green line says to run merge 4399 --confirm" % label,
                        any("merge 4399 --confirm" in line for line in res.lines), w.why(res))
                w.check("%s: one REST read of PR 4399" % label, len(w.pr_reads(res, 4399)) == 1, w.why(res))
                self.assertEqual(w.FAILS[n:], [])

        with self.subTest(form="merge 4399 --ready, head run red"):
            n = len(w.FAILS)
            res = w.run_hook(w.bash("merge 4399 --ready"), w.fixture([w.pr(4399)], [w.RED]), launcher=w.FAST_SLEEP_LAUNCHER)
            w.expect_verdict("merge 4399 --ready, head run red", res, "red", names_in=["unit", "e2e"], names_out=["lint"])
            w.expect_watch("merge 4399 --ready, head run red", res, ["902"])
            self.assertEqual(w.FAILS[n:], [])

        # Controls: a draft PR and the quoted forms start no watch on the old code too, so they are the green side of this case.
        with self.subTest(form="merge 4399 --ready, PR still a draft"):
            n = len(w.FAILS)
            res = w.run_hook(w.bash("merge 4399 --ready"), w.fixture([w.pr(4399, draft=True)], [w.GREEN]))
            w.expect_silent("merge 4399 --ready, PR still a draft", res)
            w.expect_no_watch("merge 4399 --ready, PR still a draft", res)
            self.assertEqual(w.FAILS[n:], [])

        for command in ('echo "merge 4399 --ready"', "cat <<'EOF'\nmerge 4399 --ready\nEOF", "# merge 4399 --ready"):
            with self.subTest(command=command):
                n = len(w.FAILS)
                res = w.run_hook(w.bash(command), w.fixture([w.pr(4399)], [w.GREEN]))
                w.expect_silent("control: %r starts no watch" % command, res)
                w.expect_no_gh("control: %r makes no gh call" % command, res)
                self.assertEqual(w.FAILS[n:], [])


# The hook under this launcher runs as it is. At its first pause the tree it was started from is removed, as prune_trees
# removes an installed tree under a waiting watch. The merge tool's verdict runs for real: only its GitHub reads are
# answered here (the runs of the base, and each run's jobs), so it still loads and uses clear_rule itself.
PRUNE_SRC = r'''
import json, os, runpy, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))
import guard_merge

merge = guard_merge.merge_module()
sha = os.environ["PRUNE_MERGE_SHA"]

def api(self, rel, *extra, fields=None, **kwargs):
    if rel != "actions/runs":
        return 1, "test launcher: unexpected read %s" % rel
    rows = [{"id": 933, "event": "push", "name": "checks", "path": ".github/workflows/checks.yml", "head_sha": sha,
             "status": "completed", "conclusion": "success", "run_attempt": 1}]
    return 0, json.dumps({"workflow_runs": rows if fields["event"] == "push" else []})

def pages(self, rel, key=None, **kwargs):
    return [{"name": "unit", "status": "completed", "conclusion": "success",
             "steps": [{"name": "Unit suite", "status": "completed", "conclusion": "success"}]}]

merge.Host.api, merge.Host.pages = api, pages
_real_sleep = time.sleep

def sleep(seconds):
    tree = os.environ.get("PRUNE_TREE")
    # subprocess polls a child with time.sleep: that is no pause of the watch, and a slow first read would end the tree early
    if tree and os.path.isdir(tree) and sys._getframe(1).f_code.co_filename != subprocess.__file__:
        shutil.rmtree(tree)
        with open(os.environ["PRUNE_MARK"], "w", encoding="utf-8") as f:
            f.write("removed at the first pause")
    _real_sleep(min(seconds, 0.05))

time.sleep = sleep
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


class PrunedTreeWatch(unittest.TestCase):
    """The hook runs from a copy of the tree, and the copy is removed while the watch waits."""

    @classmethod
    def setUpClass(cls):
        cls.w = ci_wake_cases()
        cls.launcher = os.path.join(cls.w.TMP, "prune_tree.py")
        with open(cls.launcher, "w", encoding="utf-8") as f:
            f.write(PRUNE_SRC)

    def watch(self, command, scen, background=False, prune=True, without=()):
        """Run the hook of a fresh copy of the tree. prune: the launcher removes the copy at the first pause, and the
        case then checks that it did. without: files the copy never holds. -> the harness Result."""
        w = self.w
        base = tempfile.mkdtemp(prefix="pruned-", dir=w.TMP)
        tree = os.path.join(base, "claude-settings-live-test")   # inside this run's own folder, never an installed tree
        for name in ("hooks", "merge", "actions", "lint", "janitor"):
            shutil.copytree(os.path.join(HERE, "..", name), os.path.join(tree, name),
                            ignore=shutil.ignore_patterns("__pycache__", "test_*", "node_modules"))
        for rel in without:
            os.remove(os.path.join(tree, *rel.split("/")))
        mark = os.path.join(base, "removed")
        env = {"PRUNE_MERGE_SHA": w.MERGE_SHA, "PRUNE_MARK": mark, "PRUNE_TREE": tree if prune else ""}
        payload = w.bash(command, background=background)
        res = w.run_hook(payload, scen, extra=env, launcher=self.launcher, stamp=w.PAGES_MERGE_CONFIG,
                         module=os.path.join(tree, "hooks", "ci_wake.py"))
        if prune:
            self.assertTrue(os.path.isfile(mark) and not os.path.exists(tree),
                            "the tree was not removed during a pause: " + w.why(res))
        return res

    def push_run(self):
        w = self.w
        return w.run(933, "checks", "success", [w.job("unit", "success")], sha=w.MERGE_SHA, event="push",
                     in_progress_reads=1)

    def assert_green_main_run(self, res):
        want = "main run %s: green. run 933 ran its suite and passed" % self.w.SHA9
        self.assertEqual((res.rc, res.lines), (2, [want]), self.w.why(res))

    def test_a_merged_pr_main_watch_reads_its_verdict_after_the_tree_is_removed(self):
        w = self.w
        res = self.watch("merge 4399 --confirm", w.fixture([w.pr(4399, merge_commit=w.MERGE_SHA)], [self.push_run()]))
        self.assert_green_main_run(res)

    def test_a_wait_for_the_merge_then_the_main_watch_reads_its_verdict_after_the_tree_is_removed(self):
        w = self.w
        res = self.watch("merge 4399 --confirm", w.fixture([w.flip_pr(4399, 3)], [self.push_run()]), background=True)
        self.assert_green_main_run(res)

    def test_a_queued_pr_watch_says_merged_after_the_tree_is_removed(self):
        w = self.w
        group = w.group_run(1301, 4399, None, [], status="in_progress")
        res = self.watch("merge 4399 --confirm",
                         w.fixture([w.flip_pr(4399, 3)], [group], branch_rules=w.MERGE_QUEUE_RULES))
        want = "PR 4399 merged as %s: run merge 4399 --confirm --head %s" % (w.SHA9, w.SHA)
        self.assertEqual((res.rc, res.lines), (2, [want]), w.why(res))

    def test_a_pr_run_watch_reads_its_verdict_after_the_tree_is_removed(self):
        w = self.w
        green = w.run(901, "checks", "success", [w.job("unit", "success"), w.job(w.REQUIRED_CHECK, "success")],
                      in_progress_reads=1)
        res = self.watch("gh pr ready 12", w.fixture([w.pr(12)], [green]))
        want = "CI green on %s: no failing jobs; run merge 12 --confirm --head %s" % (w.SHA7, w.SHA)
        self.assertEqual((res.rc, res.lines), (2, [want]), w.why(res))

    def test_a_tree_that_never_held_clear_rule_reads_unknown(self):
        w = self.w
        res = self.watch("merge 4399 --confirm", w.fixture([w.pr(4399, merge_commit=w.MERGE_SHA)], [self.push_run()]),
                         prune=False, without=("actions/ci-alarm/clear_rule.py",))
        said = "\n".join(res.lines)
        self.assertEqual(res.rc, 2, w.why(res))
        self.assertIn("unknown", said, w.why(res))
        self.assertIn("clear_rule", said, w.why(res))
        self.assertNotIn(": green", said, w.why(res))
        self.assertNotIn("Traceback", said, w.why(res))


if __name__ == "__main__":
    unittest.main()
