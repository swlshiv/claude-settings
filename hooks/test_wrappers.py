#!/usr/bin/env python3
"""Cases for the hook command wrappers in settings.json. Standard library only.

Run it from the repository root:

    python hooks/test_wrappers.py

Contract, from decision guard-hooks-fail-closed:
- The guard entries (the PreToolUse guard; each PermissionRequest entry that runs rm_prompt_answer, one for mcp__
  tools and one for every other tool) carry no `onFailure`: a timeout under load must not refuse every call.
- A guard whose script is missing exits 2 and prints a remedy line naming install.sh and install.ps1.
- A guard whose script exists but has no python on PATH exits 2. Its remedy line names "Python"
  and both installers, so the reader installs Python 3 before running either one.
- A guard whose script exists runs it: stdin reaches the script, its stdout comes back, and its
  exit code is the script's own. Checked for exit 0 and exit 3.
- stall_watch and sim_boot_record are advisory: every entry that runs them carries no `onFailure`
  and exits 0 when the script is missing.
- Advisory entries (SessionStart, Stop, PreCompact, SessionEnd, PostToolUse, SubagentStop) exit 0
  when their script is missing, and carry no `onFailure`.
- SubagentStart holds one hook entry, and it runs hooks/agent_brief.py. The brief prints the local time line itself,
  so the event starts one process, not two.
- CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL equals CLAUDE_CODE_SUBAGENT_MODEL in `env`.
- From decision agent-model-cap, `env` holds CLAUDE_CODE_SUBAGENT_MODEL = "sonnet" and
  CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH = "1", both as strings.
- Python launcher: every command hook that runs a script through a `g="..."` assignment never
  execs a python candidate whose `command -v` path contains `/WindowsApps/`. The Microsoft Store
  alias there hangs the guard for 30 s. For each name, the first PATH hit decides: an alias there
  skips that name, and no later folder is searched for it. Every wrapper picks what main's walk
  picks. With only the alias on PATH, a guard exits 2 with the no-python remedy and an advisory hook exits 0.
  With PATH set, empty included, the walk forks no subshell. Only where PATH is unset in the shell may a wrapper run
  main's `$(command -v)` lookup, inside that branch (the no-fork case checks it as text).
- The guard split: a copied guard.py takes split_segments from its
  own guard_core.py sibling, never the real one. With the sibling missing, a Bash call is refused with
  the reinstall step named (decision guard-hooks-fail-closed), and one fallback line naming
  guard_core goes to guard.log. Every name other
  files reach through `guard` still resolves.
- The install stamp (decision install-hooks-whole): guard.py and each guard_*.py in hooks/ hold exactly one
  line equal to the placeholder that install.sh stamps. A line that drifted would install
  unstamped, and the guard would then deny every call.
- The SessionStart clone refresh runs merge/install_from_main.sh. That helper runs install.sh in the pin on every
  platform, Windows included (decision install-sh-stays-off-windows). The refresh cases stub uname to each platform's value.
- Wrapper starts: the stall_watch PreToolUse wrapper exits on MSYSTEM MINGW*, and reads uname only when MSYSTEM
  is unset, so a Windows shell that sets MSYSTEM starts no uname process. The ci_wake PostToolUse wrapper runs
  python on each call shape its triggers() accepts, and on no plain Bash call. The cut is on the bash path:
  where $BASH_VERSION is empty (dash), its gate keeps cat and grep by design. The cases run each wrapper with
  stand-ins that log their starts.

- The Windows launchers, bin/*.cmd: each runs its script by one line that calls bin/_py.cmd, the one home of the Python
  pick: the first `python` on PATH outside WindowsApps, then `py -3`, then the WindowsApps `python`. Arguments and the
  exit code pass unchanged. The run cases need cmd.exe, so they exist on Windows only. Elsewhere only the text case
  runs: it proves what each file says, never what cmd.exe does with it.

Each command string runs through `sh -c` (Git Bash on Windows). The no-python case runs with
PATH set to one empty folder. The guard commands use only shell builtins, so no python can be found.
The shell is started by absolute path, so it still runs.

Override the settings file with the env var WRAPPERS_SETTINGS_UNDER_TEST, and the refresh helper with
REFRESH_HELPER_UNDER_TEST.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from mutate_shared import guard_tree  # run as a script, so hooks/ is on sys.path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import case_runner_test  # noqa: E402  the one zero-case check for a hand runner (hooks/case_runner_test.py)
import _test_temp  # noqa: E402  the run folder for the wrapper-start cases (lint/_test_temp.py)
SETTINGS = os.environ.get("WRAPPERS_SETTINGS_UNDER_TEST") or os.path.join(HERE, "..", "settings.json")
HELPER = os.environ.get("REFRESH_HELPER_UNDER_TEST") or os.path.join(HERE, "..", "merge", "install_from_main.sh")
SH = shutil.which("sh")

# guard script -> the event whose entries must run it
GUARDS = {
    "hooks/guard.py": "PreToolUse",
    "hooks/rm_prompt_answer.py": "PermissionRequest",
}
# guard script -> how many entries in that event run it: rm_prompt_answer.py has one entry for MCP tools and one for every other tool
ENTRY_COUNT = {"hooks/guard.py": 1, "hooks/rm_prompt_answer.py": 2}
# scripts in the advisory class: they never deny
MOVED = ("hooks/stall_watch.py", "hooks/sim_boot_record.py")
ADVISORY_EVENTS = ("SessionStart", "Stop", "PreCompact", "SessionEnd", "PostToolUse", "SubagentStop")
REMEDY = ("install.sh", "install.ps1")
PAYLOAD = '{"probe": "d1-7f3a"}'
# a stand-in guard: echoes its stdin with a marker, then exits with the code the case picks
FAKE_GUARD = "import sys\nprint('stdin=' + sys.stdin.read())\nsys.exit(%d)\n"


def load():
    with open(SETTINGS, encoding="utf-8") as f:
        return json.load(f)


def hook_entries(settings):
    """Yield (event, hook) for every hook in settings."""
    for ev, groups in settings["hooks"].items():
        for group in groups:
            for h in group.get("hooks", []):
                yield ev, h


def command_of(h):
    return h.get("command") or ""


def guard_entries(settings, script):
    """Every entry in the guard's event whose command runs the script: one for each matcher the script is wired to."""
    needle = "/%s\"" % script  # the commands read "$g" = "${CLAUDE_CONFIG_DIR...}/hooks/guard.py"
    return [h for ev, h in hook_entries(settings) if ev == GUARDS[script] and needle in command_of(h)]


def entries_running(settings, script):
    """Every hook entry, in any event, whose command runs the script."""
    needle = "/%s\"" % script
    return [h for _ev, h in hook_entries(settings) if needle in command_of(h)]


def run_sh(cmd, env, stdin="{}", shell=None, cwd=None):
    exe = shell or SH
    if exe is None:
        raise RuntimeError("no sh on PATH; these tests need Git Bash on Windows")
    return subprocess.run([exe, "-c", cmd], env=env, capture_output=True, text=True, input=stdin, timeout=60, cwd=cwd)


def remedy_ok(r, reason):
    if r.returncode != 2:
        return False, "exit %d, want 2: %s" % (r.returncode, r.stderr.strip()[:120])
    missing = [n for n in REMEDY if n not in r.stderr]
    if missing or reason not in r.stderr:
        return False, "stderr lacks %s / %r: %s" % (missing, reason, r.stderr.strip()[:120])
    return True, "exit 2, remedy names %r and install.sh and install.ps1" % reason


def each_guard_entry(script, check_entry):
    """A case that runs check_entry(h) on every entry that runs the script, and fails when none does. The number of entries is
    pinned by check_guard_entry_count, so each case here names only what one entry does wrong."""
    def check():
        hits = guard_entries(load(), script)
        if not hits:
            return False, "no %s entry runs %s" % (GUARDS[script], script)
        for h in hits:
            ok, note = check_entry(h)
            if not ok:
                return False, note
        return True, "%d %s entry/entries for %s checked" % (len(hits), GUARDS[script], script)
    return check


def on_failure_entry(h):
    got = h.get("onFailure")
    return got is None, "onFailure is %r" % got


def case_on_failure(script):
    return each_guard_entry(script, on_failure_entry)


def missing_script_entry(h):
    with tempfile.TemporaryDirectory() as cfg:
        r = run_sh(command_of(h), {"CLAUDE_CONFIG_DIR": cfg, "PATH": os.environ.get("PATH", "")})
    return remedy_ok(r, "script missing")


def case_missing_script(script):
    return each_guard_entry(script, missing_script_entry)


def no_python_entry(h):
    with tempfile.TemporaryDirectory() as cfg, tempfile.TemporaryDirectory() as empty:
        for s in GUARDS:  # every guard script exists, so the only failure left is python
            path = os.path.join(cfg, s)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w").close()
        r = run_sh(command_of(h), {"CLAUDE_CONFIG_DIR": cfg, "PATH": empty})
    return remedy_ok(r, "Python")


def case_no_python(script):
    return each_guard_entry(script, no_python_entry)


def case_exec_runs_script(script, code):
    def exec_entry(h):
        with tempfile.TemporaryDirectory() as cfg:
            path = os.path.join(cfg, script)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(FAKE_GUARD % code)
            # PATH holds only the folder of the interpreter running this suite. The wrapper tries
            # python3 first, and on Windows that name can be an App Execution Alias that hangs on
            # piped stdin. That folder has no python3, so the wrapper falls through to python.
            py_dir = os.path.dirname(os.path.abspath(sys.executable))
            r = run_sh(command_of(h), {"CLAUDE_CONFIG_DIR": cfg, "PATH": py_dir}, PAYLOAD)
        want = "stdin=" + PAYLOAD
        ok = r.returncode == code and r.stdout.strip() == want
        return ok, "exit %d want %d; stdout %r want %r; stderr %s" % (
            r.returncode, code, r.stdout.strip()[:120], want, r.stderr.strip()[:120])
    return each_guard_entry(script, exec_entry)


def check_guard_entry_count():
    """Each guard script has the entry count ENTRY_COUNT names, in its event. The event is asserted first (P7): with no
    PermissionRequest entries at all, the message says so, and does not report a zero count for each script."""
    settings = load()
    if not any(ev == "PermissionRequest" for ev, _h in hook_entries(settings)):
        return False, "no PermissionRequest entries in settings.json"
    got = {s: len(guard_entries(settings, s)) for s in GUARDS}
    return got == ENTRY_COUNT, "entries per guard script %s, want %s" % (got, ENTRY_COUNT)


def case_advisory_exit0(h):
    def check():
        with tempfile.TemporaryDirectory() as cfg:
            env = dict(os.environ, CLAUDE_CONFIG_DIR=cfg)
            env.pop("CLAUDE_CODE_REMOTE", None)
            r = run_sh(command_of(h), env)
        return r.returncode == 0, "exit %d: %s" % (r.returncode, r.stderr.strip()[:120])
    return check


def case_moved_advisory(script):
    def check():
        hits = entries_running(load(), script)
        if not hits:
            return False, "no entry runs %s" % script
        for h in hits:
            if "onFailure" in h:
                return False, "onFailure on an entry that runs %s" % script
            ok, note = case_advisory_exit0(h)()
            if not ok:
                return False, note
        return True, "%d entry/entries: no onFailure, exit 0 when missing" % len(hits)
    return check


def check_advisory_no_onfailure():
    bad = [ev for ev, h in hook_entries(load()) if ev in ADVISORY_EVENTS and "onFailure" in h]
    return not bad, "onFailure on advisory events: %s" % bad


def check_env_agent_model():
    env = load().get("env", {})
    w = env.get("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL")
    s = env.get("CLAUDE_CODE_SUBAGENT_MODEL")
    return w is not None and w == s, "workflow=%r agent=%r" % (w, s)


def check_env_equals(key, want):
    """`env[key]` is the string `want`: env values are strings, so a bare number or a missing key fails."""
    def check():
        got = load().get("env", {}).get(key)
        return got == want, "%s=%r, want %r" % (key, got, want)
    return check


# a wrapper's script: the `g="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/<script>"` assignment
LAUNCH_RE = re.compile(r'g="\$\{CLAUDE_CONFIG_DIR:-\$HOME/\.claude\}/([^"]+)"')


def launcher_wrappers():
    """Every command hook that runs a python script, as (id, script, hook)."""
    out = []
    for n, (ev, h) in enumerate(hook_entries(load())):
        m = LAUNCH_RE.search(command_of(h))
        if m:
            out.append(("%s#%d %s" % (ev, n, m.group(1)), m.group(1), h))
    return out


def write_file(path, body=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:  # LF: the shebang must not get a CR
        f.write(body)


def make_stubs(root):
    """A fake WindowsApps alias that prints ALIAS and exits 9, and a fake real python that prints REAL."""
    alias_dir = os.path.join(root, "WindowsApps")
    real_dir = os.path.join(root, "real")
    for d, name, body in ((alias_dir, "python3", "echo ALIAS\nexit 9"), (real_dir, "python", "echo REAL")):
        path = os.path.join(d, name)
        write_file(path, "#!/bin/sh\n%s\n" % body)
        os.chmod(path, 0o755)
    return alias_dir, real_dir


def make_exe_stubs(root):
    """This PC's shape, with a Windows file name: a real folder holding python.exe, which prints REAL. Returns the folder."""
    real_dir = os.path.join(root, "real")
    path = os.path.join(real_dir, "python.exe")
    write_file(path, "#!/bin/sh\necho REAL\n")
    os.chmod(path, 0o755)
    return real_dir


# Git for Windows' bin/sh.exe puts /usr/bin (the real uname) ahead of PATH. A row that calls uname would
# then see MINGW whatever stub is on PATH. This prefix sets PATH again, in POSIX form, before the row runs.
PATH_FIRST = 'if command -v cygpath >/dev/null 2>&1; then PATH=$(cygpath -up "$STUB_PATH"); export PATH; fi; '


def run_launcher(h, script, path_value, cwd=None):
    """Run one wrapper with the script present, so the python loop is reached. Rows that exit before
    python where their hook does nothing (xcrun missing, MINGW uname) get stubs that make it work."""
    return run_text(command_of(h), script, path_value, cwd)


TOOLS = "TOOLS"  # the PATH entry that stands for the stubs' folder (stub_tools)
PATH_EMPTY = "PATH set but empty"  # a layout marker: PATH is "", the whole variable
PATH_UNSET = "PATH unset"  # a layout marker: no PATH variable in the shell (run_text unsets it)
PICK_FROM_MAIN = None  # an expected pick that main's walk gives, run in the same shell (case_same_pick), not a typed line
DIR_SUFFIX = "/"  # a layout name ending in this is a folder of that name, which the walks must skip
NOEXEC_SUFFIX = "!"  # a layout name ending in this is a file with no exec bit (no shebang: Git Bash reads it as not executable)


def stub_tools(folder):
    """xcrun and uname stand-ins in folder. uname says Linux, so a MINGW gate passes and the python loop is reached."""
    for name, body in (("xcrun", "exit 0"), ("uname", "echo Linux")):
        path = os.path.join(folder, name)
        write_file(path, "#!/bin/sh\n%s\n" % body)
        os.chmod(path, 0o755)
    return folder


def cyg_path(path):
    """A Windows path as Git Bash names it, C:\\x as /c/x. The walks read PATH with ':' between folders, and a drive's colon
    would split one; a path with no drive comes back as it is."""
    drive, rest = os.path.splitdrive(path)
    if not drive:
        return path
    return "/%s%s" % (drive[0].lower(), rest.replace("\\", "/"))


def run_text(command, script, path_value, cwd=None):
    """run_launcher for any command text, so main's walk runs on the same stubs as a live wrapper. path_value lists the PATH
    folders joined by os.pathsep. An empty entry is an empty PATH field, and TOOLS marks where the stubs' folder goes (last
    when absent). cwd is the folder the shell starts in. PATH is ':' joined in Git Bash form. A ';' list loses its empty
    fields in the shell's conversion, and so does cygpath -up, so the empty field would never reach the walk. path_value None
    unsets PATH, and "" sets it empty (pick_path). Both run with no tools folder and no PATH_FIRST prefix: that prefix would
    set PATH from STUB_PATH, and the shell's own PATH is what these states test. Bash fills an absent env PATH with its own
    default, so None runs `unset PATH` in the shell first: only then is `${PATH+x}` empty."""
    with tempfile.TemporaryDirectory(dir=run_dir()) as cfg:
        write_file(os.path.join(cfg, script))
        if path_value is None or path_value == "":
            env = {"CLAUDE_CONFIG_DIR": cfg, "OSTYPE": "linux-gnu"}
            if path_value is None:
                command = "unset PATH; " + command
            else:  # Windows hands the shell an env PATH of "" as "=", so the empty PATH is set in the shell
                command = "PATH=; export PATH; " + command
            return run_sh(command, env, PAYLOAD, cwd=cwd)
        tools = stub_tools(os.path.join(cfg, "tools"))
        entries = path_value.split(os.pathsep)
        fields = [tools if entry == TOOLS else entry for entry in entries]
        if TOOLS not in entries:
            fields.append(tools)
        path = ":".join(cyg_path(f) for f in fields)
        # The shell names Linux, to match the stub uname. A gate that reads OSTYPE sees Linux too, not this PC's cygwin.
        env = {"CLAUDE_CONFIG_DIR": cfg, "PATH": path, "STUB_PATH": path, "OSTYPE": "linux-gnu"}
        return run_sh(PATH_FIRST + command, env, PAYLOAD, cwd=cwd)


def launcher_real_ok(r):
    ok = r.returncode == 0 and r.stdout.strip() == "REAL"
    return ok, "exit %d; stdout %r; stderr %s" % (r.returncode, r.stdout.strip()[:120], r.stderr.strip()[:120])


def case_launcher(h, script, alias_first, exe=False):
    """Without exe: make_stubs' plain names, the real python alone, or the WindowsApps alias ahead of it when alias_first.
    The alias holds python3 only, so the walk skips it and its second name, python, reaches the real one. exe: the one real
    python.exe alone, as Windows names it (make_exe_stubs). An alias that holds both names, ahead of the real one, is a parity
    row (PARITY_WINDOWS_FIXTURES): the walk skips a name at the alias and searches no later folder for it, so it picks nothing."""
    def check():
        with tempfile.TemporaryDirectory(dir=run_dir()) as stubs:
            if exe:
                path = make_exe_stubs(stubs)
            else:
                alias_dir, real_dir = make_stubs(stubs)
                path = os.pathsep.join([alias_dir, real_dir]) if alias_first else real_dir
            r = run_launcher(h, script, path)
        return launcher_real_ok(r)
    return check


# main's launcher walk, pinned as text: the reference every live python launcher must pick the same interpreter as.
# Pinned, not read from main at run time: main moves, and a test never reads origin/main.
MAIN_WALK = ('g="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/hooks/stall_watch.py"; [ -f "$g" ] || exit 0; '
             'for p in python3 python; do c=$(command -v "$p" 2>/dev/null) || continue; '
             'case "$c" in */WindowsApps/*) continue;; esac; exec "$c" "$g" --stop; done; exit 0')

# PATH layouts for the parity rows: (name, [(folder, names)] in PATH order, the pick main's walk makes).
# WindowsApps holds the Store aliases. A pick is the stub's line: "PICK <folder>/<name>", or "" for no stub. A name with
# DIR_SUFFIX is a folder of that name; a name with NOEXEC_SUFFIX is a file with no exec bit. "" is an empty PATH field, the
# current folder, whose names go in the cwd folder the walks run from. TOOLS goes last unless a layout places it; on the
# trailing empty-field row it goes first, since a last TOOLS would turn the empty field into a middle one.
# PATH_EMPTY and PATH_UNSET replace the whole PATH. The cwd folder's stubs are still made, and the walks run from it. Bash
# searches the cwd for an empty PATH, as it does for an empty field. An unset PATH takes the shell's own default, which
# differs by machine, so its row takes main's pick from main's walk run in that shell (PICK_FROM_MAIN), not a typed line.
# The cwd also holds an xcrun stub, so sim_boot_record's `command -v xcrun` gate passes wherever PATH reaches the cwd.
PARITY_FIXTURES = [
    ("no python on PATH", [("empty", ())], ""),
    ("empty leading field", [("", ("python3",)), ("A", ())], "PICK cwd/python3"),
    ("empty middle field", [("A", ()), ("", ("python3",)), ("B", ())], "PICK cwd/python3"),
    ("empty trailing field", [(TOOLS, ()), ("A", ()), ("", ("python3",))], "PICK cwd/python3"),
    ("folder named python3 first", [("D", ("python3" + DIR_SUFFIX,)), ("real", ("python3",))], "PICK real/python3"),
    ("non-executable python3 first", [("N", ("python3" + NOEXEC_SUFFIX,)), ("real", ("python3",))], "PICK real/python3"),
    ("PATH set but empty", [(PATH_EMPTY, ()), ("", ("python3", "xcrun"))], "PICK cwd/python3"),
    ("PATH unset", [(PATH_UNSET, ()), ("", ("python3", "xcrun"))], PICK_FROM_MAIN),
]
# Windows only. The exe rows need the .exe names Windows gives.
PARITY_WINDOWS_FIXTURES = [
    ("python.exe: alias first hides real", [("WindowsApps", ("python3.exe", "python.exe")), ("real", ("python.exe",))], ""),
    ("python.exe: real python3 first", [("real", ("python3.exe", "python.exe")), ("WindowsApps", ("python3.exe", "python.exe"))],
     "PICK real/python3"),
    ("python3.exe only", [("real", ("python3.exe",))], "PICK real/python3"),
    ("python.exe only", [("real", ("python.exe",))], "PICK real/python"),
]


def stub_label(folder, name):
    """The line a stub prints: its folder and its file name with .exe off. The empty field's folder is labelled cwd. A
    label is fixed per file, so a launcher that reaches the file by another path (./python3, or a full path) prints the same line."""
    file_name = name[:-4] if name.endswith(".exe") else name
    return "%s/%s" % ("cwd" if folder == "" else folder, file_name)


def make_pick_stubs(root, layout):
    """Stubs for one PATH layout, in PATH order. A WindowsApps stub prints ALIAS and exits 9. Any other stub prints PICK
    and its label (stub_label). The cwd folder is made even when no row uses it. Returns the PATH entries in order: a
    folder, "" for the empty field, or a marker (TOOLS, PATH_EMPTY, PATH_UNSET)."""
    os.makedirs(os.path.join(root, "cwd"), exist_ok=True)
    entries = []
    for folder, names in layout:
        if folder in (TOOLS, PATH_EMPTY, PATH_UNSET):
            entries.append(folder)
            continue
        d = os.path.join(root, "cwd") if folder == "" else os.path.join(root, folder)
        os.makedirs(d, exist_ok=True)
        entries.append("" if folder == "" else d)
        for name in names:
            if name.endswith(DIR_SUFFIX):
                os.makedirs(os.path.join(d, name[:-len(DIR_SUFFIX)]), exist_ok=True)
                continue
            noexec = name.endswith(NOEXEC_SUFFIX)
            file_name = name[:-len(NOEXEC_SUFFIX)] if noexec else name
            label = stub_label(folder, file_name)
            if folder == "WindowsApps":
                body = 'echo "ALIAS %s"\nexit 9' % label
            else:
                body = 'echo "PICK %s"' % label
            path = os.path.join(d, file_name)
            if noexec:  # no shebang: Git Bash and Linux both see a file with no exec bit as not runnable
                write_file(path, body + "\n")
                os.chmod(path, 0o644)
            else:
                write_file(path, "#!/bin/sh\n%s\n" % body)
                os.chmod(path, 0o755)
    return entries


def pick_path(entries):
    """The PATH value a layout's entries make, for run_text: None when PATH is unset, "" when it is set and empty."""
    if PATH_UNSET in entries:
        return None
    if PATH_EMPTY in entries:
        return ""
    return os.pathsep.join(entries)


def case_same_pick(layout, expect):
    """On one PATH layout, each live python launcher picks what main's walk picks. The pick is the stub's line, so a
    launcher that runs no stub, or another one, differs. Exit codes are not compared: a guard exits 2 with no python
    and an advisory hook exits 0. Main's pick is checked against the fixture's own expectation first, so a harness that
    runs nothing for both cannot pass the parity. A PICK_FROM_MAIN row types no pick: main's pick is main's walk run in the
    same shell, and that run must exit 0. The walks run from the cwd folder, which holds the empty field's stubs.
    An empty PATH is read back from the shell as "[]" before the pick, so an empty pick cannot come from a PATH that
    arrived some other way. An unset PATH is read back as "[]" from `${PATH+x}`, for the same reason."""
    def check():
        with tempfile.TemporaryDirectory(dir=run_dir()) as stubs:
            path = pick_path(make_pick_stubs(stubs, layout))
            cwd = os.path.join(stubs, "cwd")
            if path is None:
                seen = run_text('printf "[%s]" "${PATH+x}"', "hooks/stall_watch.py", path, cwd).stdout
                if seen != "[]":
                    return False, "the shell sees PATH as set (%r), not unset" % seen
            if path == "":
                seen = run_text('printf "[%s]" "${PATH-UNSET}"', "hooks/stall_watch.py", path, cwd).stdout
                if seen != "[]":
                    return False, "the shell sees PATH as %r, not empty" % seen
            main = run_text(MAIN_WALK, "hooks/stall_watch.py", path, cwd)
            want = main.stdout.strip()
            if main.returncode != 0:
                return False, "main's walk did not run: exit %d: %s" % (main.returncode, main.stderr.strip()[:120])
            if expect != PICK_FROM_MAIN and want != expect:
                return False, "main's walk picks %r, the fixture expects %r" % (want, expect)
            wrappers = launcher_wrappers()
            differ = []
            for i, s, h in wrappers:
                got = run_launcher(h, s, path, cwd).stdout.strip()
                if got != want:
                    differ.append("%s picks %r" % (i, got))
        return not differ, "main's walk picks %r; %d of %d wrappers differ: %s" % (
            want, len(differ), len(wrappers), "; ".join(differ[:3]))
    return check


def check_launcher_selection():
    scripts = {s for _id, s, _h in launcher_wrappers()}
    missing = sorted(set(GUARDS) - scripts)
    return not missing and len(scripts) > 0, "wrapper scripts found: %d; guards missing: %s" % (len(scripts), missing)


def check_alias_only_guards():
    guards = [(i, s, h) for i, s, h in launcher_wrappers() if "exit 2" in command_of(h)]
    bad = []
    for i, s, h in guards:
        with tempfile.TemporaryDirectory() as stubs:
            alias_dir, _real = make_stubs(stubs)
            r = run_launcher(h, s, alias_dir)
        ok, note = remedy_ok(r, "Python")
        if not ok or "ALIAS" in r.stdout:
            bad.append("%s: %s, stdout %r" % (i, note, r.stdout.strip()[:40]))
    covered = {s for _i, s, _h in guards}  # each guard script has an exit-2 wrapper; check_guard_entry_count pins how many
    return (not bad and covered == set(GUARDS)), "guards checked %d for %d scripts; wrong: %s" % (
        len(guards), len(covered), bad)


def check_alias_only_advisory():
    adv = [(i, s, h) for i, s, h in launcher_wrappers() if "exit 2" not in command_of(h)]
    bad = []
    for i, s, h in adv:
        with tempfile.TemporaryDirectory() as stubs:
            alias_dir, _real = make_stubs(stubs)
            r = run_launcher(h, s, alias_dir)
        if r.returncode != 0 or "ALIAS" in r.stdout:
            bad.append("%s: exit %d, stdout %r" % (i, r.returncode, r.stdout.strip()[:40]))
    return (not bad and len(adv) > 0), "advisory checked %d; wrong: %s" % (len(adv), bad)


# Guard split. guard.py stays the entry point; shared code lives in
# guard_core.py beside it. The pins below fail on a guard.py that has no sibling.
GUARD_PY = os.path.join(HERE, "guard.py")
SPLIT_LABEL = "split_segments: a comment starting a word"  # a test_guard.py log check
# Built from parts, so this file cannot trip the guard it tests (as test_guard.py does).
DENIED_COMMAND = "rm -" + "rf /"
SPLIT_MUTANT = (
    "\n# MUTANT: split_segments answers its input whole, which the real one never does.\n"
    "def split_segments(cmd, ends=None):\n"
    "    return [cmd]\n"
)
# Every name a file outside guard.py reaches through `guard`, grepped from hooks/, janitor/ and lint/:
# config_watch, decision_watch, rm_prompt_answer, report_guard,
# check_agent_models, test_precompact_handoff, janitor/*, the sweep mutants, and test_guard.py.
# `re` is listed because config_watch calls guard.re.sub. The four test_guard.py names are
# POWERSHELL_CALL, judge, mask_script and session_is_live.
GUARD_NAMES = (
    "CAP_MAX_CHANGE", "CAP_MAX_PATH", "CAP_MAX_VALUE", "PROJECT_FROZEN_FILES", "SHELL_TOOLS",
    "AGENT_CAP_KEY", "WRITE_TOOLS", "_cap_reading", "_force_utf8_streams", "_resolved",
    "_shell_write_hit", "cap_change", "cap_change_parts", "cap_safe", "config_dir",
    "is_settings_file", "log_path_and_text", "re", "record", "strip_heredoc_bodies",
    "write_content_parts", "CONFIG_FROZEN_DIRS", "is_project_config", "project_config_shell_hit",
    "split_segments", "ASSIGNMENT", "_rm_target_bad", "segment_tokens", "is_frozen", "git_calls",
    "HAIKU_ROLES", "primary_checkout", "worktree_live_session", "is_worktree", "_git",
    "branch_cherry_empty", "branch_is_ancestor", "branch_is_empty", "porcelain", "session_records",
    "worktree_locked", "PROCESS_START_UNREADABLE", "SESSION_LIVE_TOLERANCE_MS", "_process_start_ms",
    "_process_start_ms_windows", "_path_identity", "git_common_dir", "resolve_default_base",
    "worktree_remove_subject", "POWERSHELL_CALL", "judge", "mask_script", "session_is_live",
)


def clean_env(**extra):
    """The environment with the guard-test switches and every GIT_* key removed, then `extra` set. A git hook
    sets GIT_DIR, which would point a fixture's git at the real repo."""
    env = dict(os.environ)
    for key in list(env):
        if key.startswith("GIT_") or key in ("GUARD_UNDER_TEST", "MUTATE_ONLY", "PYTHONPATH"):
            env.pop(key)
    env.update(extra)
    return env


def split_tree(mutant):
    """A scratch folder holding guard.py and its guard_* siblings, the way mutate_guard copies them.
    With `mutant`, the sibling guard_core.py (created if absent) ends in SPLIT_MUTANT, so a load that
    takes split_segments from that sibling shows it. Without it, the sibling is left as it is."""
    tree = os.path.join(tempfile.mkdtemp(prefix="guard-split-"), "hooks")
    guard_tree(tree)
    if mutant:
        with open(os.path.join(tree, "guard_core.py"), "a", encoding="utf-8") as handle:
            handle.write(SPLIT_MUTANT)
    return tree


def drive_test_guard(tree):
    """Run test_guard.py on the guard copy at `tree`, filtered to the split_segments log check."""
    cfg = tempfile.mkdtemp(prefix="guard-split-cfg-")
    try:
        env = clean_env(GUARD_UNDER_TEST=os.path.join(tree, "guard.py"), MUTATE_ONLY=SPLIT_LABEL,
                        CLAUDE_CONFIG_DIR=cfg)
        return subprocess.run([sys.executable, os.path.join(HERE, "test_guard.py")],
                              capture_output=True, text=True, env=env, timeout=900)
    finally:
        shutil.rmtree(cfg, ignore_errors=True)


def split_row(run):
    """The one result row for the split_segments check, or None. A MUTATE_ONLY run prints a `selected:` line
    naming that check ahead of its result row, so only a line with a result prefix counts."""
    rows = [line for line in run.stdout.splitlines()
            if SPLIT_LABEL in line and line.startswith(("PASS", "FAIL", "SKIP"))]
    return rows[0] if rows else None


def split_mutant_case():
    """A copied guard.py loads split_segments from its scratch sibling, not from the real hooks/."""
    tree = split_tree(mutant=True)
    try:
        run = drive_test_guard(tree)
    finally:
        shutil.rmtree(os.path.dirname(tree), ignore_errors=True)
    row = split_row(run)
    if run.returncode == 1 and row and row.startswith("FAIL"):
        return True, "the mutant sibling's split_segments reached the check: " + row[:100]
    return False, "exit %d, row %r: the copy did not take split_segments from its sibling" % (
        run.returncode, row)


def split_control_case():
    """Control for split_mutant_case: the same copy with its sibling unmutated passes the check."""
    tree = split_tree(mutant=False)
    try:
        run = drive_test_guard(tree)
    finally:
        shutil.rmtree(os.path.dirname(tree), ignore_errors=True)
    row = split_row(run)
    if run.returncode == 0 and row and row.startswith("PASS"):
        return True, "the unmutated copy passes the check"
    return False, "exit %d, row %r: the unmutated copy does not pass the check" % (
        run.returncode, row)


def missing_sibling_case():
    """Decision guard-hooks-fail-closed: a copied guard.py with
    no guard_core.py beside it refuses the call. Stdout carries a deny whose reason names the
    reinstall step and no file, the exit is 0 as for any other deny, and one fallback line naming
    guard_core goes to guard.log. The payload is a command the guard refuses when it can judge."""
    scratch = tempfile.mkdtemp(prefix="guard-nosib-")
    cfg = os.path.join(scratch, "cfg")
    # guard.py imports git_reads, shared_names and the other folder modules it reaches; guard_core.py
    # is the one module this case leaves out
    siblings = sorted(
        name for name in os.listdir(HERE)
        if name.endswith(".py") and name not in ("guard.py", "guard_core.py", "test_wrappers.py"))
    try:
        shutil.copy(GUARD_PY, os.path.join(scratch, "guard.py"))
        for name in siblings:
            shutil.copy(os.path.join(HERE, name), os.path.join(scratch, name))
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": DENIED_COMMAND},
                              "cwd": scratch})
        run = subprocess.run([sys.executable, os.path.join(scratch, "guard.py")], input=payload,
                             capture_output=True, text=True, env=clean_env(CLAUDE_CONFIG_DIR=cfg),
                             timeout=60)
        log = os.path.join(cfg, "guard.log")
        lines = []
        if os.path.exists(log):
            with open(log, encoding="utf-8") as handle:
                lines = [line for line in handle.read().splitlines() if line.strip()]
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    problems = []
    if run.returncode != 0:
        problems.append("exit %d" % run.returncode)
    decision, reason = "", ""
    try:
        block = json.loads(run.stdout.strip())["hookSpecificOutput"]
        decision, reason = block["permissionDecision"], block["permissionDecisionReason"]
    except Exception:
        pass  # an empty or unreadable stdout leaves decision "", and that is a problem below
    if decision != "deny":
        problems.append("decision %r with guard_core missing, want deny (stdout %r)"
                        % (decision, run.stdout.strip()[:60]))
    if not any(step in reason for step in ("install.sh", "install.ps1")):
        problems.append("the reason names no reinstall step: %r" % reason[:90])
    if "guard_core" in reason:
        problems.append("the reason names guard_core, the missing file")
    if len(lines) != 1:
        problems.append("%d guard.log lines, want 1" % len(lines))
    elif "guard_core" not in lines[0]:
        problems.append("the log line does not name guard_core: %r" % lines[0][-120:])
    if problems:
        return False, "; ".join(problems)
    return True, "refused with exit 0, the reason names the reinstall step, one log line names guard_core"


def guard_names_case():
    """Every name in GUARD_NAMES resolves on `guard` in a fresh process, from GUARD_UNDER_TEST or
    hooks/guard.py. The check reads the attribute, which a module __getattr__ also serves."""
    path = os.environ.get("GUARD_UNDER_TEST") or GUARD_PY
    code = ("import sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import guard\n"
            "print([n for n in sys.argv[2:] if not hasattr(guard, n)])\n")
    run = subprocess.run([sys.executable, "-c", code, os.path.dirname(path)] + list(GUARD_NAMES),
                         capture_output=True, text=True, env=clean_env(), timeout=60)
    if run.returncode != 0:
        return False, "import guard failed: %s" % run.stderr.strip()[-160:]
    if run.stdout.strip() != "[]":
        return False, "names that do not resolve on guard: %s" % run.stdout.strip()
    return True, "all %d names resolve on guard" % len(GUARD_NAMES)


def guard_sentinel_case():
    """A name no guard module defines must raise AttributeError through `guard`. A catch-all
    module __getattr__ would answer it and still pass guard_names_case, so this pins the other side."""
    path = os.environ.get("GUARD_UNDER_TEST") or GUARD_PY
    code = ("import sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import guard\n"
            "try:\n"
            "    getattr(guard, 'no_such_guard_name')\n"
            "except AttributeError:\n"
            "    print('raised')\n"
            "else:\n"
            "    print('resolved')\n")
    run = subprocess.run([sys.executable, "-c", code, os.path.dirname(path)],
                         capture_output=True, text=True, env=clean_env(), timeout=60)
    if run.returncode != 0:
        return False, "import guard failed: %s" % run.stderr.strip()[-160:]
    if run.stdout.strip() != "raised":
        return False, "the sentinel name resolved on guard: a catch-all __getattr__?"
    return True, "the sentinel name raises AttributeError"


def stamp_lines_case():
    """install.sh swaps one whole placeholder line in guard.py and each guard_*.py for the install id. A file whose line
    drifts installs unstamped: the installer exits 0 and the guard then denies every call. The placeholder is read from
    install.sh, never copied here. Each hooks/guard*.py holds exactly one."""
    root = os.path.dirname(HERE)
    with open(os.path.join(root, "install.sh"), encoding="utf-8") as f:
        m = re.search(r"^STAMP_PLACEHOLDER='([^'\n]*)'\r?$", f.read(), re.M)
    if not m or not m.group(1):
        return False, "install.sh names no placeholder text"
    want = m.group(1)
    files = sorted(n for n in os.listdir(HERE) if re.fullmatch(r"guard(_\w+)?\.py", n))
    if "guard.py" not in files or "guard_core.py" not in files:
        return False, "the guard files were not found in %s" % HERE
    bad = []
    for name in files:
        with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
            hits = sum(1 for line in f.read().split("\n") if line.rstrip("\r") == want)
        if hits != 1:
            bad.append("%s has %d placeholder lines" % (name, hits))
    if bad:
        return False, "%s; want exactly one line equal to %r" % ("; ".join(bad), want)
    return True, "%d guard files each hold one placeholder line" % len(files)


WINDOWS_UNAMES = ("MINGW64_NT-10.0-26200", "MSYS_NT-10.0-26200", "CYGWIN_NT-10.0-26200")
OTHER_UNAMES = ("Linux", "Darwin")


def wiring_case():
    """The clone refresh runs the helper. No SessionStart entry runs install.sh itself."""
    cmds = [command_of(h) for ev, h in hook_entries(load()) if ev == "SessionStart"]
    direct = [c for c in cmds if "install.sh" in c]
    runs = [c for c in cmds if "install_from_main.sh" in c]
    if direct:
        return False, "%d SessionStart entries name install.sh" % len(direct)
    if len(runs) != 1:
        return False, "%d SessionStart entries name install_from_main.sh, want 1" % len(runs)
    return True, "one SessionStart entry runs install_from_main.sh"


def agent_start_check(settings):
    """SubagentStart in `settings` holds one hook, and it runs agent_brief.py. No second entry runs local_time.py --agent."""
    hooks = [h for group in settings["hooks"].get("SubagentStart", []) for h in group.get("hooks", [])]
    if len(hooks) != 1:
        return False, "SubagentStart holds %d hook entries, want exactly 1" % len(hooks)
    if "/hooks/agent_brief.py\"" not in command_of(hooks[0]):
        return False, "the one SubagentStart entry does not run hooks/agent_brief.py: %s" % command_of(hooks[0])[:80]
    return True, "one SubagentStart entry runs hooks/agent_brief.py"


def agent_start_case():
    """SubagentStart in settings.json: one hook, and it runs agent_brief.py."""
    return agent_start_check(load())


def agent_start_control():
    """Control, green on the old code: a settings holding one SubagentStart entry that runs agent_brief.py passes the same
    check, so the red above is the entry count and not the check."""
    one = {"hooks": {"SubagentStart": [{"hooks": [{"type": "command",
                                                   "command": 'g="$HOME/.claude/hooks/agent_brief.py"; exec python3 "$g"'}]}]}}
    return agent_start_check(one)


def refresh_case(uname_value, runs):
    """The helper runs install.sh in the pin on every platform (decision install-sh-stays-off-windows), so each uname
    value must run it. The helper runs in a throwaway clone on main, with stub uname, powershell.exe and cygpath. The
    clone's install.sh writes a marker file next to itself, so the marker shows that install.sh ran in the pin. A
    dispatch to install.ps1 would reach the powershell.exe stub and write no marker."""
    def check():
        with tempfile.TemporaryDirectory() as root:
            clone, cfg, tools = (os.path.join(root, n) for n in ("clone", "cfg", "tools"))
            write_file(os.path.join(clone, "install.sh"), 'printf ran > "$(dirname "$0")/ran-sh.txt"\n')
            write_file(os.path.join(clone, "install.ps1"), "")
            for a in (("init", "-q", "-b", "main"), ("add", "."),
                      ("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c")):
                subprocess.run(["git", "-C", clone, *a], capture_output=True, text=True, check=True, env=clean_env())
            for name, body in (("uname", "echo %s" % uname_value), ("powershell.exe", "exit 0"),
                               ("cygpath", 'echo "$2"')):
                if name == "cygpath" and shutil.which("cygpath"):
                    continue
                write_file(os.path.join(tools, name), "#!/bin/sh\n%s\n" % body)
                os.chmod(os.path.join(tools, name), 0o755)
            # Git's bash sits after the stubs, so the helper's own bash call never finds the WSL stub first.
            path = os.pathsep.join([tools, os.path.dirname(SH or ""), os.environ.get("PATH", "")])
            r = run_sh(PATH_FIRST + 'cd "$CLONE" && bash "$HELPER"',
                       clean_env(CLAUDE_CONFIG_DIR=cfg, HOME=root, PATH=path, STUB_PATH=path,
                                 CLONE=clone.replace("\\", "/"),
                                 HELPER=os.path.abspath(HELPER).replace("\\", "/")))
            ran = os.path.exists(os.path.join(clone + "-live", "ran-sh.txt"))
        note = "exit %d; install.sh ran: %s; stderr %s" % (r.returncode, ran, r.stderr.strip()[:160])
        return r.returncode == 0 and ran == runs, note
    return check


# Wrapper starts. Each case runs one wrapper with stand-ins on PATH for python3, uname, cat and grep. A stand-in
# appends its name to a log when it starts, so a case reads the programs the wrapper started. A shell builtin
# logs nothing, so it does not count as a start.
WINDOWS_UNAME = "MINGW64_NT-10.0-26200"  # what this PC's uname prints
POSIX_TOOLS = os.path.dirname(SH or "")  # sh's folder: Git's bin/ or usr/bin/, /bin on macOS
BASH = shutil.which("bash", path=POSIX_TOOLS) if POSIX_TOOLS else None  # beside sh, never the System32 WSL launcher
REAL_CAT = shutil.which("cat")  # on PATH, not beside sh: Git's bin/sh.exe has no cat or grep (usr/bin has both)
REAL_GREP = shutil.which("grep")
MCP_UPDATE = "mcp__github__update_pull_request"  # the GitHub MCP tool in the ci_wake matcher
BIG = "x" * 65536  # full size: 64 KiB of command text
_RUN = []  # this run's folder from lint/_test_temp.py, made on the first request


def run_dir():
    """This run's folder. The helper sweeps old sibling folders when it is made, once per run."""
    if not _RUN:
        _RUN.append(_test_temp.run_folder())
    return _RUN[0]


def posix(path):
    return path.replace("\\", "/")


def stand_in(folder, name, log, body):
    """A program named `name` that appends its name to `log` when it starts, then runs `body`."""
    path = os.path.join(folder, name)
    write_file(path, "#!/bin/sh\necho %s >> \"%s\"\n%s\n" % (name, posix(log), body))
    os.chmod(path, 0o755)


# An `if` names one tool and one word, so ci_wake has one PostToolUse handler per route and word. The ready rows
# (`<tool>(*ready*)`) run for a `gh pr ready`, the MCP route (no `if`) for the cloud's draft-false ready, and the confirm
# rows (`<tool>(*confirm*)`) for a `merge --confirm`. The handlers of one word run one command, byte for byte.
CI_WAKE_ROUTES = ("Bash", "PowerShell", MCP_UPDATE)
CI_WAKE_SHAPE = "PostToolUse has no single ci_wake handler per route (Bash, PowerShell, MCP) running one command"


def wrapper_entry(event, script, routes=(), word=None):
    """The entry under `event` whose command runs `script`, or None. With no `routes`, that is the one such entry.
    With `routes`, each route needs exactly one entry whose matcher covers it, and the entries must carry one command.
    With `word`, a shell route's entry is the one whose `if` is `<route>(*<word>*)`, and the MCP route's entry is the one
    with no `if` whose matcher names that route. The entries of the other words are not this wrapper's, so they are not
    counted: the MCP create row has no `if` and another matcher, so it is the create word's handler. The first route's
    entry is returned."""
    needle = "/%s\"" % script
    found = [(group.get("matcher") or "", h) for group in load()["hooks"].get(event, [])
             for h in group.get("hooks", []) if needle in command_of(h)]
    if not routes:
        return found[0][1] if len(found) == 1 else None
    wanted = None if word is None else {
        route: None if route == MCP_UPDATE else "%s(*%s*)" % (route, word) for route in routes}
    if wanted is not None:
        found = [(matcher, h) for matcher, h in found
                 if h.get("if") in wanted.values()
                 and (h.get("if") is not None or any(wanted[route] is None and re.fullmatch(matcher, route)
                                                     for route in routes))]
    per_route = [[h for matcher, h in found if re.fullmatch(matcher, route)
                  and (wanted is None or h.get("if") == wanted[route])] for route in routes]
    if len(found) != len(routes) or any(len(hits) != 1 for hits in per_route):
        return None
    commands = {command_of(hits[0]) for hits in per_route}
    return per_route[0][0] if len(commands) == 1 else None


def wrapper_command(event, script, routes=(), word=None):
    entry = wrapper_entry(event, script, routes, word)
    return None if entry is None else command_of(entry)


def stand_in_run(command, stdin, ostype=None, unset_ostype=False, uname_value="Linux", msystem=None, shell=None):
    """Run `command` in the shell (sh by default) with the stand-ins first on PATH and each wrapper's script present.
    MSYSTEM is unset unless `msystem` names it. Returns (process result, names of the programs started, in order)."""
    if not (REAL_CAT and REAL_GREP):
        raise RuntimeError("no cat or grep on PATH")
    folder = tempfile.mkdtemp(prefix="stand-in-", dir=run_dir())
    try:
        cfg, stubs = os.path.join(folder, "cfg"), os.path.join(folder, "stubs")
        log = os.path.join(folder, "starts.log")
        for script in ("hooks/stall_watch.py", "hooks/ci_wake.py"):
            write_file(os.path.join(cfg, script))
        stand_in(stubs, "python3", log, "echo REAL")
        stand_in(stubs, "uname", log, "echo %s" % uname_value)
        stand_in(stubs, "cat", log, 'exec "%s" "$@"' % posix(REAL_CAT))
        stand_in(stubs, "grep", log, 'exec "%s" "$@"' % posix(REAL_GREP))
        path = os.pathsep.join([stubs, POSIX_TOOLS])
        env = clean_env(CLAUDE_CONFIG_DIR=cfg, PATH=path, STUB_PATH=path)
        env.pop("OSTYPE", None)
        env.pop("MSYSTEM", None)
        if ostype is not None:
            env["OSTYPE"] = ostype
        if msystem is not None:
            env["MSYSTEM"] = msystem
        # The command sets or clears MSYSTEM itself, so no launcher that sets it at start can leak it into a case.
        msystem_cmd = "unset MSYSTEM; " if msystem is None else "MSYSTEM=%s; export MSYSTEM; " % msystem
        r = run_sh(PATH_FIRST + ("unset OSTYPE; " if unset_ostype else "") + msystem_cmd + command, env, stdin,
                   shell=shell)
        starts = []
        if os.path.exists(log):
            with open(log, encoding="utf-8") as f:
                starts = f.read().split()
        return r, starts
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def hook_json(tool, tool_input, response, spaced=False):
    """A PostToolUse payload, in the compact form or the spaced form. The wrapper matches both."""
    body = {"tool_name": tool, "tool_input": tool_input, "tool_response": response}
    return json.dumps(body) if spaced else json.dumps(body, separators=(",", ":"))


def bash_call(command, spaced=False):
    return hook_json("Bash", {"command": command}, {"stdout": ""}, spaced)


def stall_case(ostype, uname_value, want_run, unset=False, msystem=None):
    """stall_watch's PreToolUse wrapper: MSYSTEM MINGW* exits without the script; with MSYSTEM unset, uname MINGW* does;
    any other runs it."""
    def check():
        command = wrapper_command("PreToolUse", "hooks/stall_watch.py")
        if command is None:
            return False, "no single PreToolUse entry runs hooks/stall_watch.py"
        r, _starts = stand_in_run(command, bash_call("ls -la"), ostype=ostype, unset_ostype=unset,
                                  uname_value=uname_value, msystem=msystem)
        ran = "REAL" in r.stdout
        return r.returncode == 0 and ran == want_run, "exit %d, script ran %s, want %s; stderr %s" % (
            r.returncode, ran, want_run, r.stderr.strip()[:120])
    return check


def stall_no_uname_case():
    """On a Windows shell (MSYSTEM MINGW64) a plain Bash call must not start uname: MSYSTEM answers, and no process is needed."""
    def check():
        command = wrapper_command("PreToolUse", "hooks/stall_watch.py")
        if command is None:
            return False, "no single PreToolUse entry runs hooks/stall_watch.py"
        r, starts = stand_in_run(command, bash_call("ls -la"), ostype="cygwin", msystem="MINGW64",
                                 uname_value=WINDOWS_UNAME)
        if "uname" in starts:
            return False, "the wrapper started uname on a plain Bash call"
        if r.returncode != 0 or "REAL" in r.stdout:
            return False, "no uname start, but exit %d and script ran %s: not the Windows exit" % (
                r.returncode, "REAL" in r.stdout)
        return True, "no uname start; exit 0 and the script does not run"
    return check


def stall_msystem_alone_case():
    """MSYSTEM is the only sign of Windows here: OSTYPE is set to linux-gnu and uname says Linux. The wrapper still
    exits, and starts no uname process."""
    def check():
        command = wrapper_command("PreToolUse", "hooks/stall_watch.py")
        if command is None:
            return False, "no single PreToolUse entry runs hooks/stall_watch.py"
        r, starts = stand_in_run(command, bash_call("ls -la"), ostype="linux-gnu", msystem="MINGW64",
                                 uname_value="Linux")
        if "uname" in starts:
            return False, "the wrapper started uname although MSYSTEM names Windows"
        if r.returncode != 0 or "REAL" in r.stdout:
            return False, "exit %d, script ran %s: MSYSTEM MINGW64 should exit with no run" % (
                r.returncode, "REAL" in r.stdout)
        return True, "MSYSTEM MINGW64 alone exits with no uname start"
    return check


def stall_uname_control_case():
    """Control for the no-uname case: the stand-in logs a start when a command runs uname, so an absent start means none."""
    def check():
        r, starts = stand_in_run("uname -s >/dev/null", "", ostype="cygwin", uname_value=WINDOWS_UNAME)
        if "uname" in starts:
            return True, "a command that runs uname starts the stand-in"
        return False, "the uname stand-in logged no start (exit %d): the no-uname case would see nothing" % r.returncode
    return check


def hook_shell_ostype_case():
    """The shell that runs the hooks names Windows in OSTYPE. This is a premise only: no wrapper case depends on it."""
    def check():
        env = clean_env()
        env.pop("OSTYPE", None)
        got = run_sh('printf %s "$OSTYPE"', env).stdout.strip()
        return got.startswith(("cygwin", "msys")), "the hook shell's OSTYPE is %r; want cygwin or msys" % got
    return check


def ci_reach_case(stdin, want_reach):
    """ci_wake's PostToolUse wrapper reaches python for `want_reach` and for no other call."""
    def check():
        command = wrapper_command("PostToolUse", "hooks/ci_wake.py", CI_WAKE_ROUTES, word="ready")
        if command is None:
            return False, CI_WAKE_SHAPE
        r, starts = stand_in_run(command, stdin)
        reached = "REAL" in r.stdout
        return r.returncode == 0 and reached == want_reach, "exit %d, python reached %s, want %s; starts %s" % (
            r.returncode, reached, want_reach, " ".join(starts))
    return check


def ci_plain_starts_case():
    """On the bash path of the ci_wake wrapper, a plain Bash call starts no program: no cat, no grep, no uname, no python.
    The case runs under bash whatever sh is: dash keeps its cat and grep in the else-branch, by design (see bash_path)."""
    def check():
        if BASH is None:
            return False, "no bash beside sh (%s): the bash path cannot run" % POSIX_TOOLS
        command = wrapper_command("PostToolUse", "hooks/ci_wake.py", CI_WAKE_ROUTES, word="ready")
        if command is None:
            return False, CI_WAKE_SHAPE
        r, starts = stand_in_run(command, bash_call("ls -la"), shell=BASH)
        if starts:
            return False, "a plain Bash call started %s" % " ".join(starts)
        return r.returncode == 0, "a plain Bash call starts no program; exit %d" % r.returncode
    return check


# Where $BASH_VERSION is empty (dash), ci_wake's gate keeps its $(cat) and grep in an else-branch. The bash path
# is the text a bash shell runs: each `if [ -n "$BASH_VERSION" ]` keeps its then-branch and drops its else-branch.
# A command with no such if runs whole under bash.
def bash_path(command):
    return re.sub(r'if \[ -n "\$BASH_VERSION" \]; then (.*?); else (.*?); fi', r"\1", command)


def ci_no_cat_case():
    """The bash path of ci_wake's gate holds no $(cat): under bash, stdin is read with the read builtin."""
    def check():
        command = wrapper_command("PostToolUse", "hooks/ci_wake.py", CI_WAKE_ROUTES, word="ready")
        if command is None:
            return False, CI_WAKE_SHAPE
        return "$(cat)" not in bash_path(command), "the bash path reads stdin with $(cat), one process start per Bash call"
    return check


FORK_TEXT = "$(command -v"  # a subshell fork that asks the PATH for one candidate name's file
# The PATH-unset branch: the then-clause of `if [ -z "${PATH+x}" ]; then`, or the else-clause of `if [ -n "${PATH+x}" ]; then`.
UNSET_IF = re.compile(r'\bif\s+\[\s*-([zn])\s+"?\$\{PATH\+x\}"?\s*\]\s*;\s*then\b')
BLOCK_WORD = re.compile(r"\b(if|else|fi)\b")


def unset_branch_spans(command):
    """The [start, end) spans of the command text that run only when PATH is unset in the shell: the then-clause of an
    `if [ -z "${PATH+x}" ]`, or the else-clause of an `if [ -n "${PATH+x}" ]`. A span ends at the fi that closes its own if,
    so a nested if counts once. A text check: it reads the keywords and holds no shell parser."""
    spans = []
    for guard in UNSET_IF.finditer(command):
        depth, else_at, close = 0, None, len(command)
        for word in BLOCK_WORD.finditer(command, guard.end()):
            if word.group(1) == "if":
                depth += 1
            elif word.group(1) == "else" and depth == 0 and else_at is None:
                else_at = word
            elif word.group(1) == "fi":
                if depth == 0:
                    close = word.start()
                    break
                depth -= 1
        if guard.group(1) == "z":
            spans.append((guard.end(), else_at.start() if else_at else close))
        elif else_at:
            spans.append((else_at.end(), close))
    return spans


def forks_outside_unset_branch(command):
    """True when a $(command -v) fork sits outside every PATH-unset branch (unset_branch_spans)."""
    spans = unset_branch_spans(command)
    for fork in re.finditer(re.escape(FORK_TEXT), command):
        if not any(start <= fork.start() < end for start, end in spans):
            return True
    return False


def no_fork_case():
    """Every python hook wrapper holds $(command -v) only inside the PATH-unset branch (unset_branch_spans). A text check, a
    proxy for the fork (test-practices P1): the stand-in log counts programs, and a subshell fork is not a program start.
    With PATH set, empty included, the walk forks nothing. The scope is checked first (P7)."""
    def check():
        wrappers = launcher_wrappers()
        if not wrappers:
            return False, "scope: no python hook wrapper found in settings.json"
        bad = [i for i, _s, h in wrappers if forks_outside_unset_branch(command_of(h))]
        return not bad, "%d of %d python hook wrappers fork $(command -v) outside the PATH-unset branch, e.g. %s" % (
            len(bad), len(wrappers), bad[:1])
    return check


def no_fork_control_case():
    """Green control beside no_fork_case, on samples of known shape. The predicate passes a walk with no subshell and a fork in
    either PATH-unset form (the then-clause of -z, the else-clause of -n). It flags a fork in the PATH-set clause and a fork
    outside any branch."""
    samples = [
        ('for p in python3 python; do exec "$p" "$g"; done', False),
        ('if [ -z "${PATH+x}" ]; then c=$(command -v "$p"); else exec "$g"; fi', False),
        ('if [ -n "${PATH+x}" ]; then exec "$g"; else c=$(command -v "$p"); fi', False),
        ('if [ -n "${PATH+x}" ]; then c=$(command -v "$p"); else exec "$g"; fi', True),
        ('c=$(command -v "$p") || continue', True),
    ]
    def check():
        got = [forks_outside_unset_branch(text) for text, _want in samples]
        want = [w for _text, w in samples]
        return got == want, "outside-branch flags per sample %s, want %s" % (got, want)
    return check


def ci_no_grep_pipe_case():
    """The bash path of ci_wake's gate pipes to no grep: under bash, the match is [[ =~ ]]."""
    def check():
        command = wrapper_command("PostToolUse", "hooks/ci_wake.py", CI_WAKE_ROUTES, word="ready")
        if command is None:
            return False, CI_WAKE_SHAPE
        return re.search(r"\|\s*grep\b", bash_path(command)) is None, "the bash path pipes text to grep, one process start per Bash call"
    return check


def ci_keeps_async_case():
    """Each ci_wake handler, on every route, keeps timeout 3600 and asyncRewake true."""
    def check():
        entries = entries_running(load(), "hooks/ci_wake.py")
        if not entries:
            return False, "no handler runs hooks/ci_wake.py"
        bad = [(e.get("timeout"), e.get("asyncRewake")) for e in entries
               if (e.get("timeout"), e.get("asyncRewake")) != (3600, True)]
        return not bad, "%d of %d ci_wake handlers lack timeout 3600 and asyncRewake true: %s" % (
            len(bad), len(entries), bad)
    return check


def ci_confirm_rows_case():
    """The confirm rows (`Bash(*confirm*)` and `PowerShell(*confirm*)`) run the ready rows' command, byte for byte. The
    other ci_wake cases read the ready rows' command, so this ties the confirm rows to those cases."""
    def check():
        ready = wrapper_command("PostToolUse", "hooks/ci_wake.py", CI_WAKE_ROUTES, word="ready")
        confirm = wrapper_command("PostToolUse", "hooks/ci_wake.py", CI_WAKE_ROUTES[:2], word="confirm")
        if ready is None or confirm is None:
            return False, "no single handler per shell route for the confirm word, or no single ready handler per route"
        return confirm == ready, "the confirm rows run a command other than the ready rows' command"
    return check


def wrapper_start_cases():
    stall = [
        ("stall_watch: MSYSTEM MINGW64 exits without running the script",
         stall_case("cygwin", WINDOWS_UNAME, False, msystem="MINGW64")),
        ("stall_watch: MSYSTEM unset, uname MINGW64 exits without running the script",
         stall_case("msys", WINDOWS_UNAME, False)),
        ("stall_watch: MSYSTEM unset, uname Linux runs the script", stall_case("linux-gnu", "Linux", True)),
        ("stall_watch: MSYSTEM unset, uname Darwin runs the script", stall_case("darwin23", "Darwin", True)),
        ("stall_watch: MSYSTEM and OSTYPE unset, uname Linux runs the script",
         stall_case(None, "Linux", True, unset=True)),
        ("stall_watch: MSYSTEM MINGW64 alone exits with no uname start", stall_msystem_alone_case()),
        ("stall_watch: MSYSTEM MINGW64 on a plain Bash call starts no uname process", stall_no_uname_case()),
        ("control: a command that runs uname starts the uname stand-in", stall_uname_control_case()),
    ]
    if os.name == "nt":  # the premise of the Windows cases: the hook shell itself names Windows
        stall.append(("stall_watch: the hook shell names Windows in OSTYPE (cygwin or msys)", hook_shell_ostype_case()))
    ci_rows = [
        # (name, payload, python reached?). The rows reach python: each shape triggers() accepts.
        ("Bash, gh pr ready 12", bash_call("gh pr ready 12"), True),
        ("Bash, gh pr ready 12, spaced JSON", bash_call("gh pr ready 12", spaced=True), True),
        ("Bash, gh pr ready 214 --repo", bash_call("gh pr ready 214 --repo shivinate7/home"), True),
        ("Bash, gh pr ready 214 -R", bash_call("gh pr ready 214 -R shivinate7/home"), True),
        ("Bash, gh pr ready 214 -R=", bash_call("gh pr ready 214 -R=shivinate7/home"), True),
        ("Bash, GH_REPO prefix", bash_call("GH_REPO=shivinate7/home gh pr ready 214"), True),
        ("Bash, two ready calls joined by &", bash_call("gh pr ready 12 & gh pr ready 13"), True),
        ("Bash, ready call with 2>&1", bash_call("gh pr ready 12 2>&1"), True),
        ("Bash, quoted text before the call", bash_call('echo "it is ready"; gh pr ready 12'), True),
        ("Bash, full-size text before the call", bash_call("echo %s; gh pr ready 12" % BIG), True),
        ("PowerShell, gh pr ready 214 --repo", hook_json("PowerShell", {"command": "gh pr ready 214 --repo shivinate7/home"}, {"stdout": ""}), True),
        ("PowerShell, $env:GH_REPO then gh pr ready", hook_json("PowerShell", {"command": '$env:GH_REPO = "shivinate7/home"; gh pr ready 214'}, {"stdout": ""}), True),
        ("MCP update_pull_request, draft false", hook_json(MCP_UPDATE, {"owner": "shivinate7", "repo": "home", "pullNumber": 214, "draft": False}, {"ok": True}), True),
        # Known gap, pinned as today's behaviour: the gate's pattern allows 16 characters between `gh` and `pr`, so a
        # repo flag before `pr` with a long repo name (over 11 characters for -R, over 7 for --repo) skips python.
        # The fix is a separate item; this step keeps main's decision and does not require python to be reached.
        ("Bash, KNOWN GAP gh -R with a long repo before pr ready: python not reached", bash_call("gh -R shivinate7/home pr ready 214"), False),
        ("Bash, KNOWN GAP gh --repo with a long repo before pr ready: python not reached", bash_call("gh --repo shivinate7/home pr ready 214"), False),
        # The rows that skip python: plain calls, a gh call that is not ready, empty and full-size text, output only.
        ("Bash, ls -la", bash_call("ls -la"), False),
        ("Bash, git status", bash_call("git status"), False),
        ("Bash, gh pr view 12 (not ready)", bash_call("gh pr view 12"), False),
        ("Bash, echo ready (no gh)", bash_call("echo ready"), False),
        ("Bash, empty command", bash_call(""), False),
        ("Bash, full-size plain command", bash_call("echo %s" % BIG), False),
        ("Bash, output names gh pr ready, command does not", hook_json("Bash", {"command": "ls -la"}, {"stdout": "gh pr ready 12 ran"}), False),
        ("MCP update_pull_request, draft true", hook_json(MCP_UPDATE, {"owner": "shivinate7", "repo": "home", "pullNumber": 214, "draft": True}, {"ok": True}), False),
    ]
    ci = [("ci_wake %s python: %s" % ("reaches" if want else "skips", name), ci_reach_case(stdin, want))
          for name, stdin, want in ci_rows]
    ci += [
        ("ci_wake: a plain Bash call starts no cat, grep, uname or python process", ci_plain_starts_case()),
        ("ci_wake: the bash path holds no $(cat)", ci_no_cat_case()),
        ("no subshell fork: $(command -v) only in the PATH-unset branch of every python hook wrapper", no_fork_case()),
        ("no subshell fork control: the same check passes the unset-branch forms and flags the rest", no_fork_control_case()),
        ("ci_wake: the bash path pipes to no grep", ci_no_grep_pipe_case()),
        ("ci_wake: each handler keeps timeout 3600 and asyncRewake true", ci_keeps_async_case()),
        ("ci_wake: the confirm rows run the ready rows' command, byte for byte", ci_confirm_rows_case()),
    ]
    return stall + ci


# The Windows launchers. Each run case copies one launcher (and bin/_py.cmd when it is there) into a throwaway bin
# folder beside a stand-in script of the launcher's name, so no real tool runs.
BIN = os.path.join(HERE, "..", "bin")
PY_HOME = "_py.cmd"
# prints which stub started python (CS_VIA, unset for the real one) and its arguments, then exits CS_EXIT
STAND_IN = ("import json, os, sys\nprint(json.dumps([os.environ.get('CS_VIA'), sys.argv[1:]]))\n"
            "sys.exit(int(os.environ.get('CS_EXIT', '0')))\n")
# as typed on a cmd.exe line, and what python must receive. `call` in a launcher doubles ^ and drops %CS_NO_SUCH%.
ARG_LINE = r'''"a b" "x&y" "c^d" "50%" "%CS_NO_SUCH%" "hi!" "" "say \"hi\""'''
ARGS = ["a b", "x&y", "c^d", "50%", "%CS_NO_SUCH%", "hi!", "", 'say "hi"']


def cmd_launchers():
    """The launcher names: every bin/*.cmd but the shared Python finder."""
    return sorted(n[:-4] for n in os.listdir(BIN) if n.endswith(".cmd") and n != PY_HOME)


def cmd_text_case():
    names = cmd_launchers()
    if len(names) < 16:
        return False, "found %d launchers in bin/, want 16 or more: %s" % (len(names), names)
    wrong = []
    for name in names:
        with open(os.path.join(BIN, name + ".cmd"), "rb") as f:
            raw = f.read()
        code = [t for t in (line.strip() for line in raw.decode("utf-8").splitlines())
                if t and not re.match(r"(?i)(@?rem\b|::|@echo off$)", t)]
        calls = [t for t in code if PY_HOME in t]
        if calls != ['"%%~dp0%s" "%%~dp0%s" %%*' % (PY_HOME, name)]:  # the whole line: a `call` before it changes the arguments
            wrong.append("%s: no one line that calls %s with its script and %%*, and nothing else" % (name, PY_HOME))
        elif any(re.search(r"(?i)\b(python|py|where)\b", t) for t in code if t not in calls):
            wrong.append("%s: still looks for Python itself" % name)
        elif raw.count(b"\r\n") != raw.count(b"\n"):
            wrong.append("%s: not CRLF" % name)
    if not wrong:
        with open(os.path.join(BIN, PY_HOME), "rb") as f:
            home = f.read()
        if home.count(b"\r\n") != home.count(b"\n"):
            wrong.append("%s: not CRLF" % PY_HOME)
    return not wrong, "; ".join(wrong)


def compile_queue_launcher_case():
    """compile-queue has a launcher, so PowerShell can run `compile-queue run -- ...`; the text and run cases then check its form."""
    names = cmd_launchers()
    return "compile-queue" in names, "bin/ holds no compile-queue.cmd; launchers: %s" % names


def cmd_run(name, path_kinds, exit_code=0):
    """Run bin\\<name>.cmd with ARG_LINE and a PATH of the named folders, then System32 (where, findstr). "alias" is a
    WindowsApps python that exits 9009, "store" a WindowsApps python that works, "py" a py stand-in that prints its first
    argument, "real" this interpreter's folder. C:\\Windows is left off, so no installed py launcher is found."""
    with tempfile.TemporaryDirectory(dir=run_dir()) as root:
        folder, cwd = os.path.join(root, "a b", "bin"), os.path.join(root, "cwd")
        os.makedirs(folder)
        os.makedirs(cwd)
        for n in (name + ".cmd", PY_HOME):
            if os.path.isfile(os.path.join(BIN, n)):
                shutil.copyfile(os.path.join(BIN, n), os.path.join(folder, n))
        write_file(os.path.join(folder, name), STAND_IN)
        stubs = {"alias": ("WindowsApps", "python.cmd", "@exit /b 9009"),
                 "store": ("WindowsApps", "python.cmd", '@set "CS_VIA=STORE"\r\n@"%s" %%*' % sys.executable),
                 "py": ("launcher", "py.cmd", "@echo PY %1")}
        path = []
        for kind in path_kinds:
            if kind == "real":
                path.append(os.path.dirname(sys.executable))
                continue
            sub, file_name, body = stubs[kind]
            write_file(os.path.join(root, sub, file_name), body + "\r\n")
            path.append(os.path.join(root, sub))
        path.append(os.path.join(os.environ["SystemRoot"], "System32"))
        env = clean_env(PATH=os.pathsep.join(path), PATHEXT=".COM;.EXE;.BAT;.CMD", CS_EXIT=str(exit_code))
        env.pop("CS_VIA", None)
        env.pop("CS_NO_SUCH", None)
        line = 'cmd.exe /d /v:off /s /c ""%s" %s"' % (os.path.join(folder, name + ".cmd"), ARG_LINE)
        return subprocess.run(line, env=env, cwd=cwd, capture_output=True, text=True, timeout=60)


def cmd_case(path_kinds, want_out, exit_code=0):
    """Every launcher gives want_out (stdout) and exit_code on this PATH."""
    def check():
        names, wrong = cmd_launchers(), []
        for name in names:
            r = cmd_run(name, path_kinds, exit_code)
            out = r.stdout.strip()
            try:
                out = json.loads(out)
            except ValueError:
                pass
            if (r.returncode, out) != (exit_code, want_out):
                wrong.append("%s: exit %d, stdout %r" % (name, r.returncode, r.stdout.strip()[:100]))
        return bool(names) and not wrong, "%d of %d: %s" % (len(wrong), len(names), "; ".join(wrong))
    return check


def cmd_cases():
    cases = [("cmd launcher text: each bin/*.cmd finds Python only through one line that calls bin/_py.cmd", cmd_text_case),
             ("cmd launcher: bin/compile-queue has a launcher, bin/compile-queue.cmd", compile_queue_launcher_case)]
    if os.name == "nt":
        cases += [
            ("cmd launcher control: a real python gets every argument unchanged and its exit code passes",
             cmd_case(("real",), [None, ARGS], exit_code=7)),
            ("cmd launcher: a WindowsApps alias first on PATH is skipped for the real python, ahead of py",
             cmd_case(("alias", "py", "real"), [None, ARGS], exit_code=7)),
            ("cmd launcher: with only the alias as python, py -3 runs the script",
             cmd_case(("alias", "py"), "PY -3")),
            ("cmd launcher: with a Store python alone, it runs the script, arguments and exit code unchanged",
             cmd_case(("store",), ["STORE", ARGS], exit_code=7)),
        ]
    return cases


def build_cases():
    settings = load()
    cases = []
    cases.append(("guard entries: each guard script has its entry count, rm_prompt_answer on mcp__ and on every other tool",
                  check_guard_entry_count))
    for s in GUARDS:
        cases.append(("guard %s carries no onFailure" % s, case_on_failure(s)))
    for s in GUARDS:
        cases.append(("guard %s exits 2 when script missing" % s, case_missing_script(s)))
    for s in GUARDS:
        cases.append(("guard %s exits 2 when no python" % s, case_no_python(s)))
    for s in GUARDS:
        for code in (0, 3):
            cases.append(("guard %s runs present script, exit %d, stdin and stdout pass" % (s, code),
                          case_exec_runs_script(s, code)))
    for s in MOVED:
        cases.append(("moved %s is advisory: no onFailure, exit 0 when script missing" % s,
                      case_moved_advisory(s)))
    for ev, h in hook_entries(settings):
        if ev in ADVISORY_EVENTS and command_of(h):
            cases.append(("advisory %s exits 0 when script missing: %s" % (ev, command_of(h)[:60]),
                          case_advisory_exit0(h)))
    cases.append(("launcher selection: python wrappers found, includes every GUARD", check_launcher_selection))
    for i, s, h in launcher_wrappers():
        cases.append(("launcher control %s: real python alone runs REAL" % i, case_launcher(h, s, False)))
    for i, s, h in launcher_wrappers():
        cases.append(("launcher %s: WindowsApps python3 skipped, REAL runs" % i, case_launcher(h, s, True)))
    if os.name == "nt":  # exe stubs use Windows file names; a POSIX [ -x ] test never finds python.exe
        for i, s, h in launcher_wrappers():
            cases.append(("launcher exe control %s: real python.exe alone runs REAL" % i, case_launcher(h, s, False, exe=True)))
        for name, layout, expect in PARITY_WINDOWS_FIXTURES:
            cases.append(("launcher same pick as main, %s" % name, case_same_pick(layout, expect)))
    for name, layout, expect in PARITY_FIXTURES:
        cases.append(("launcher same pick as main, %s" % name, case_same_pick(layout, expect)))
    cases.append(("launcher alias-only guards: exit 2 with no-python remedy, no ALIAS", check_alias_only_guards))
    cases.append(("launcher alias-only advisory: exit 0, no ALIAS", check_alias_only_advisory))
    cases.append(("no advisory entry carries onFailure", check_advisory_no_onfailure))
    cases.append(("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL equals CLAUDE_CODE_SUBAGENT_MODEL",
                  check_env_agent_model))
    cases.append(("SubagentStart: one hook entry in settings.json, and it runs hooks/agent_brief.py", agent_start_case))
    cases.append(("SubagentStart: one hook control, a settings with one agent_brief entry passes the same check",
                  agent_start_control))
    cases.append(("CLAUDE_CODE_SUBAGENT_MODEL is \"sonnet\"",
                  check_env_equals("CLAUDE_CODE_SUBAGENT_MODEL", "sonnet")))
    cases.append(("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH is \"1\"",
                  check_env_equals("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", "1")))
    cases.append(("guard split: a copied guard loads split_segments from its sibling, not the real one",
                  split_mutant_case))
    cases.append(("guard split control: the same copy with its sibling unmutated passes the check",
                  split_control_case))
    cases.append(("audit-high fail-closed: a missing guard_core refuses the call and logs one line",
                  missing_sibling_case))
    cases.append(("guard split: every name other files reach through guard still resolves",
                  guard_names_case))
    cases.append(("guard split: a name no guard module defines raises AttributeError through guard",
                  guard_sentinel_case))
    cases.append(("install stamp: each hooks/guard*.py holds exactly one placeholder line, as the stampers write it",
                  stamp_lines_case))
    cases.append(("refresh hook: the SessionStart entry runs install_from_main.sh, not install.sh", wiring_case))
    for u in WINDOWS_UNAMES + OTHER_UNAMES:
        cases.append(("refresh hook: uname %s runs install.sh" % u, refresh_case(u, True)))
    cases.extend(wrapper_start_cases())
    cases.extend(cmd_cases())
    return cases


def name_filters(argv):
    """The texts that `--name TEXT` names, in order. A case runs when its name holds one of them; with none, every case runs."""
    return [argv[i + 1] for i, arg in enumerate(argv[:-1]) if arg == "--name"]


def main():
    # `--starts` runs only the wrapper-start cases. The guard-split cases launch test_guard.py whole, which is slow.
    cases = wrapper_start_cases() if "--starts" in sys.argv[1:] else build_cases()
    filters = name_filters(sys.argv[1:])
    if filters:
        cases = [(name, fn) for name, fn in cases if any(text in name for text in filters)]
    if case_runner_test.no_cases_exit(cases, "test_wrappers"):
        return 1
    failed = 0
    for name, fn in cases:
        try:
            ok, note = fn()
        except Exception as e:  # a crash is a failed case, not a crash of the run
            ok, note = False, "raised %s: %s" % (type(e).__name__, e)
        failed += 0 if ok else 1
        print("%s  %s  %s" % ("PASS" if ok else "FAIL", name, "" if ok else "(%s)" % note))
    print()
    if failed:
        print("test_wrappers FAIL: %d of %d cases wrong" % (failed, len(cases)))
        return 1
    print("test_wrappers PASS: %d of %d cases right" % (len(cases), len(cases)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
