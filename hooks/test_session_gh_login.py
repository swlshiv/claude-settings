#!/usr/bin/env python3
"""Cases for hooks/session_gh_login.py: each session's gh calls carry their own login's token. Standard library only.

Run it from the repository root:

    python3 hooks/test_session_gh_login.py

WHAT IT PROVES. On SessionStart and CwdChanged the hook appends one marked block to the file Claude Code names in
CLAUDE_ENV_FILE. The block holds a command, not a token: bash evaluates
`export GH_TOKEN="$(env -u GH_TOKEN -u GITHUB_TOKEN gh auth token -u <login>)"` before each Bash call, so the token is
read fresh and written nowhere. The login is GH_DEFAULT_LOGIN, or GH_FALLBACK_LOGIN when CLAUDE_GH_LOGIN names it; any
other CLAUDE_GH_LOGIN value is refused. The block also exports CLAUDE_GH_SESSION_LOGIN set to that login. The hook writes
nothing when CLAUDE_ENV_FILE is unset or empty, when GH_TOKEN or
GITHUB_TOKEN is already set, or when gh is not on PATH.

Every case runs the hook as a child process with a fake gh first on PATH. The fake gh appends its argv and the token
variables it sees to a record file, then prints `dummy-value`, which is not shaped like a token. No case imports the
hook or runs the real gh.

HOW A RED READS. Until the hook is built its file is absent. Each case checks for the file first and fails with one
named cause: the hook does not exist. That is an absence, not a behaviour red (test-practices P3). The behaviour red of
each case is a mutant of the built hook, run after the build.
"""
import functools
import itertools
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "lint"))  # appended: a lint module never shadows a hook module
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
from case_runner_test import run_cases  # noqa: E402  the one case runner (hooks/case_runner_test.py)
from git_bash import find_git_bash  # noqa: E402  Git for Windows' bash, never the WSL launcher (hooks/git_bash.py)
from shared_names import GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN  # noqa: E402  the one home of the two gh logins

RUN = _test_temp.run_folder()  # removed when the suite ends
HOOK = os.path.join(HERE, "session_gh_login.py")
MARK = "# claude-settings-gh-login"
FOREIGN = "export OTHER_HOOK=1\n"  # a line another SessionStart hook wrote; the hook must leave it in place
DUMMY = "dummy-value"  # what the fake gh prints; it must never reach the env file or the hook's output
TOKEN_SHAPE = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}")
MISSING = "hooks/session_gh_login.py does not exist, so the hook never ran"
GH_SH = """#!/bin/sh
printf 'argv: %s\\n' "$*" >> '@LOG@'
if [ -n "${GH_TOKEN+x}" ]; then printf 'present: GH_TOKEN\\n' >> '@LOG@'; fi
if [ -n "${GITHUB_TOKEN+x}" ]; then printf 'present: GITHUB_TOKEN\\n' >> '@LOG@'; fi
echo dummy-value
"""
GH_CMD = """@echo off
>>"@LOG@" echo argv: %*
if defined GH_TOKEN >>"@LOG@" echo present: GH_TOKEN
if defined GITHUB_TOKEN >>"@LOG@" echo present: GITHUB_TOKEN
echo dummy-value
"""
CASES = []
_IDS = itertools.count(1)


def case(fn):
    """Register a case. A missing hook is the case's one named problem, so no case crashes on the absent file."""
    @functools.wraps(fn)
    def checked():
        if not os.path.isfile(HOOK):
            return [MISSING]
        return fn()
    CASES.append(checked)
    return checked


def write(path, text, newline="\n"):
    with open(path, "w", encoding="utf-8", newline=newline) as f:
        f.write(text)


def read_text(path):
    """The file's text, or "" when it is absent: an absent env file reads as nothing written."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def snapshot(folder):
    """Every file under `folder` with its bytes, so a no-op check sees a write anywhere under the case."""
    found = {}
    for dirpath, _dirs, files in os.walk(folder):
        for name in files:
            path = os.path.join(dirpath, name)
            with open(path, "rb") as f:
                found[os.path.relpath(path, folder)] = f.read()
    return found


def posix(path):
    return path.replace("\\", "/")


def count(text, needle):
    return sum(1 for line in text.splitlines() if needle in line)


def expect(ok, problem):
    return [] if ok else [problem]


def exit_zero(res):
    return expect(res.returncode == 0, "the hook exited %d, expected 0: %s" % (res.returncode, res.stderr.strip()[-200:]))


def stderr_traceback(res):
    return expect("Traceback" not in res.stderr, "the hook printed a Python traceback on stderr")


def leak_problems(label, text):
    return (expect(not TOKEN_SHAPE.search(text), "%s holds a token-shaped string" % label)
            + expect(DUMMY not in text, "%s holds the dummy value, so the hook evaluated a token" % label))


def default_block_problems(text):
    return (expect(count(text, MARK) == 1, "the env file does not hold exactly one `%s` marker line" % MARK)
            + expect(("-u %s" % GH_DEFAULT_LOGIN) in text, "the block does not name the default login -u %s" % GH_DEFAULT_LOGIN))


def noop_problems(sb, before, res):
    """A no-op run exits 0, prints no traceback, and writes no file anywhere under the case folder."""
    return (exit_zero(res) + stderr_traceback(res)
            + expect(snapshot(sb.root) == before, "the hook wrote a file under the case on a run that should do nothing"))


def base_env(home, path):
    """The child's environment, built here and never inherited, so the caller's GH_TOKEN, CLAUDE_GH_LOGIN and env-file
    settings stay out. PATH is the one the case names."""
    env = {"PATH": path, "HOME": home, "USERPROFILE": home}
    for name in ("SYSTEMROOT", "TEMP", "TMP"):
        if os.environ.get(name):
            env[name] = os.environ[name]
    return env


class Sandbox:
    """One case's folders under the run folder: a fake gh in bin/, an empty folder for a no-gh PATH, a home, a work
    folder for the hook's cwd, and the env file path. The env file is not created, so the first write makes it."""

    def __init__(self, tag):
        self.root = os.path.join(RUN, "%s-%d" % (tag, next(_IDS)))
        self.bin = os.path.join(self.root, "bin")
        self.empty = os.path.join(self.root, "empty")
        self.home = os.path.join(self.root, "home")
        self.work = os.path.join(self.root, "work")
        self.env_file = os.path.join(self.root, "env.sh")
        self.log = os.path.join(self.root, "gh.log")
        for folder in (self.bin, self.empty, self.home, self.work):
            os.makedirs(folder)
        sh = os.path.join(self.bin, "gh")
        write(sh, GH_SH.replace("@LOG@", posix(self.log)))
        os.chmod(sh, 0o755)
        write(os.path.join(self.bin, "gh.cmd"), GH_CMD.replace("@LOG@", self.log), newline="\r\n")

    def make_repo(self, url, name="repo"):
        """A git repo under the case folder whose origin is `url`. `git init` and `git remote add` only: no network."""
        folder = os.path.join(self.root, name)
        env = base_env(self.home, os.environ.get("PATH", ""))
        env["GIT_CONFIG_GLOBAL"] = os.devnull
        for argv in (["git", "init", "-q", folder], ["git", "-C", folder, "remote", "add", "origin", url]):
            subprocess.run(argv, check=True, capture_output=True, text=True, env=env, timeout=60)
        return folder


def event(sb, name="SessionStart"):
    return json.dumps({"hook_event_name": name, "session_id": "gh-login-test", "cwd": sb.work})


def run_hook(sb, stdin, extra=None, path=None, cwd=None):
    env = base_env(sb.home, sb.bin if path is None else path)
    env.update(extra or {})
    return subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True, text=True,
                          env=env, cwd=cwd or sb.work, timeout=60)


def source_block(sb, extra):
    """Source the env file in bash the way the Bash tool does, with the fake gh first on PATH. Return the bash run and
    the fake gh's record, or (None, "") when no bash is found."""
    bash = find_git_bash()
    if not bash:
        return None, ""
    env = base_env(sb.home, sb.bin + os.pathsep + os.environ.get("PATH", ""))
    env.update(extra)
    res = subprocess.run([bash, "-c", 'source "$1"; echo "${GH_TOKEN:+set}"', "bash", posix(sb.env_file)],
                         input="", capture_output=True, text=True, env=env, cwd=sb.work, timeout=60)
    return res, read_text(sb.log)


@case
def default_login_writes_one_marked_block():
    """No CLAUDE_GH_LOGIN: the env file gets one marked block that reads gh auth token -u shivinate7 into GH_TOKEN."""
    sb = Sandbox("default")
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file})
    text = read_text(sb.env_file)
    exports = [line for line in text.splitlines() if "export GH_TOKEN" in line]
    problems = exit_zero(res) + stderr_traceback(res) + default_block_problems(text)
    problems += expect(len(exports) == 1, "the env file does not hold exactly one `export GH_TOKEN` line")
    if exports:
        problems += expect("gh auth token" in exports[0], "the export line does not call gh auth token")
        problems += expect(("-u %s" % GH_DEFAULT_LOGIN) in exports[0],
                           "the export line does not read the token with -u %s" % GH_DEFAULT_LOGIN)
    problems += expect("GITHUB_TOKEN" in text, "the block does not unset GITHUB_TOKEN around the read")
    problems += expect("CLAUDE_GH_OWNER" not in text, "the block names CLAUDE_GH_OWNER, which steps the gh shim aside")
    problems += leak_problems("the env file", text)
    return problems


@case
def hook_runs_no_gh_auth_call_and_prints_no_token():
    """The hook runs no gh auth token and no gh auth switch, and its output holds no token and no dummy value."""
    sb = Sandbox("nocall")
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file})
    record = read_text(sb.log)
    return (exit_zero(res) + stderr_traceback(res)
            + expect(not re.search(r"argv: auth (token|switch)", record),
                     "the hook ran gh auth token or gh auth switch")
            + leak_problems("the hook's stdout", res.stdout) + leak_problems("the hook's stderr", res.stderr))


@case
def claude_gh_login_fallback_writes_the_fallback_login():
    """CLAUDE_GH_LOGIN=ssemwal-cdc: the block names the fallback login, and no line names the default."""
    sb = Sandbox("fallback")
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file, "CLAUDE_GH_LOGIN": GH_FALLBACK_LOGIN})
    text = read_text(sb.env_file)
    return (exit_zero(res) + stderr_traceback(res)
            + expect(("-u %s" % GH_FALLBACK_LOGIN) in text,
                     "the block does not name the fallback login -u %s" % GH_FALLBACK_LOGIN)
            + expect(("-u %s" % GH_DEFAULT_LOGIN) not in text, "the block still names the default login"))


@case
def other_claude_gh_login_is_refused_and_writes_nothing():
    """CLAUDE_GH_LOGIN names neither login: the hook exits 0, prints one stderr line, and writes nothing."""
    sb = Sandbox("refused")
    write(sb.env_file, FOREIGN)
    before = snapshot(sb.root)
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file, "CLAUDE_GH_LOGIN": "someone-else"})
    lines = [line for line in res.stderr.splitlines() if line.strip()]
    return (noop_problems(sb, before, res)
            + expect(read_text(sb.env_file) == FOREIGN, "the refused run changed the env file")
            + expect(len(lines) == 1, "the refused run printed %d stderr lines, expected one" % len(lines)))


@case
def unset_claude_env_file_is_a_no_op():
    """CLAUDE_ENV_FILE unset: exit 0, and no file is written under the case folder."""
    sb = Sandbox("unset")
    before = snapshot(sb.root)
    res = run_hook(sb, event(sb))
    return noop_problems(sb, before, res)


@case
def empty_claude_env_file_is_a_no_op():
    """CLAUDE_ENV_FILE set to the empty string: exit 0, and no file is written under the case folder."""
    sb = Sandbox("emptypath")
    before = snapshot(sb.root)
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": ""})
    return noop_problems(sb, before, res)


@case
def gh_token_already_set_is_a_no_op():
    """GH_TOKEN already in the hook's environment, as in cloud or with the user's own token: exit 0, no write."""
    sb = Sandbox("ghtoken")
    write(sb.env_file, FOREIGN)
    before = snapshot(sb.root)
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file, "GH_TOKEN": "preset-value"})
    return noop_problems(sb, before, res)


@case
def github_token_already_set_is_a_no_op():
    """GITHUB_TOKEN already in the hook's environment: exit 0, no write."""
    sb = Sandbox("githubtoken")
    write(sb.env_file, FOREIGN)
    before = snapshot(sb.root)
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file, "GITHUB_TOKEN": "preset-value"})
    return noop_problems(sb, before, res)


@case
def gh_not_on_path_is_a_no_op():
    """gh not on PATH: exit 0, no write. The PATH holds only an empty folder, so the fake gh is not found."""
    sb = Sandbox("nogh")
    write(sb.env_file, FOREIGN)
    before = snapshot(sb.root)
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file}, path=sb.empty)
    return noop_problems(sb, before, res)


@case
def empty_stdin_still_writes_the_block():
    """The event is ignored: empty stdin exits 0 and the default block still lands."""
    sb = Sandbox("emptystdin")
    res = run_hook(sb, "", extra={"CLAUDE_ENV_FILE": sb.env_file})
    return exit_zero(res) + stderr_traceback(res) + default_block_problems(read_text(sb.env_file))


@case
def non_json_stdin_still_writes_the_block():
    """The event is ignored: stdin that is not JSON exits 0 and the default block still lands."""
    sb = Sandbox("junkstdin")
    res = run_hook(sb, "not json {", extra={"CLAUDE_ENV_FILE": sb.env_file})
    return exit_zero(res) + stderr_traceback(res) + default_block_problems(read_text(sb.env_file))


@case
def second_run_does_not_stack_a_duplicate_block():
    """A CwdChanged run after a SessionStart run rewrites the marked block: one marker line, one export line, and the
    foreign line stays."""
    sb = Sandbox("twice")
    write(sb.env_file, FOREIGN)
    extra = {"CLAUDE_ENV_FILE": sb.env_file}
    first = run_hook(sb, event(sb), extra=extra)
    second = run_hook(sb, event(sb, "CwdChanged"), extra=extra)
    text = read_text(sb.env_file)
    return (exit_zero(first) + exit_zero(second) + stderr_traceback(second)
            + expect(count(text, MARK) == 1, "after two runs the env file holds %d marker lines, expected one" % count(text, MARK))
            + expect(count(text, "export GH_TOKEN") == 1,
                     "after two runs the env file holds %d export GH_TOKEN lines, expected one" % count(text, "export GH_TOKEN"))
            + expect(FOREIGN in text, "the second run dropped the foreign line another hook wrote"))


@case
def changed_login_rewrites_the_block_in_place():
    """A run with CLAUDE_GH_LOGIN=ssemwal-cdc after a default run rewrites the block: one marker, the fallback login, no
    default line left, and the foreign line stays."""
    sb = Sandbox("rewrite")
    write(sb.env_file, FOREIGN)
    first = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file})
    second = run_hook(sb, event(sb, "CwdChanged"),
                      extra={"CLAUDE_ENV_FILE": sb.env_file, "CLAUDE_GH_LOGIN": GH_FALLBACK_LOGIN})
    text = read_text(sb.env_file)
    return (exit_zero(first) + exit_zero(second) + stderr_traceback(second)
            + expect(count(text, MARK) == 1, "after the rewrite the env file holds %d marker lines, expected one" % count(text, MARK))
            + expect(count(text, "export GH_TOKEN") == 1, "after the rewrite the env file holds more than one export GH_TOKEN line")
            + expect(("-u %s" % GH_FALLBACK_LOGIN) in text, "the rewritten block does not name the fallback login")
            + expect(("-u %s" % GH_DEFAULT_LOGIN) not in text, "the default login's block line survived the rewrite")
            + expect(FOREIGN in text, "the rewrite dropped the foreign line another hook wrote"))


@case
def sourced_block_sets_the_token_from_the_login_read():
    """Bash sources the written block: GH_TOKEN is set, and the fake gh saw auth token -u <default login>."""
    sb = Sandbox("source")
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file})
    if res.returncode != 0:
        return exit_zero(res)
    bash_res, record = source_block(sb, {})
    if bash_res is None:
        return ["no bash to source the block with (hooks/git_bash.py finds Git for Windows' bash)"]
    return (expect(bash_res.returncode == 0, "bash exited %d while sourcing the block" % bash_res.returncode)
            + expect(bash_res.stdout.strip() == "set",
                     "after bash sources the block GH_TOKEN is not set (bash printed %r)" % bash_res.stdout.strip())
            + expect(("argv: auth token -u %s" % GH_DEFAULT_LOGIN) in record,
                     "the fake gh did not see auth token -u %s" % GH_DEFAULT_LOGIN)
            + expect("present: GH_TOKEN" not in record, "the fake gh saw GH_TOKEN set while it read the token")
            + expect("present: GITHUB_TOKEN" not in record, "the fake gh saw GITHUB_TOKEN set while it read the token"))


@case
def sourced_block_unsets_outer_tokens_before_the_read():
    """Bash already holds GH_TOKEN and GITHUB_TOKEN: the read still runs with both unset, so the fake gh sees neither."""
    sb = Sandbox("stale")
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file})
    if res.returncode != 0:
        return exit_zero(res)
    bash_res, record = source_block(sb, {"GH_TOKEN": "stale-outer", "GITHUB_TOKEN": "stale-outer"})
    if bash_res is None:
        return ["no bash to source the block with (hooks/git_bash.py finds Git for Windows' bash)"]
    return (expect(bash_res.returncode == 0, "bash exited %d while sourcing the block" % bash_res.returncode)
            + expect(bash_res.stdout.strip() == "set",
                     "after bash sources the block GH_TOKEN is not set (bash printed %r)" % bash_res.stdout.strip())
            + expect(("argv: auth token -u %s" % GH_DEFAULT_LOGIN) in record,
                     "the fake gh did not see auth token -u %s" % GH_DEFAULT_LOGIN)
            + expect("present: GH_TOKEN" not in record, "the fake gh saw the outer GH_TOKEN, so the read did not unset it")
            + expect("present: GITHUB_TOKEN" not in record,
                     "the fake gh saw the outer GITHUB_TOKEN, so the read did not unset it"))


def session_login_problems(text, login):
    """The env file exports CLAUDE_GH_SESSION_LOGIN exactly once, set to `login`."""
    return (expect(text.count("export CLAUDE_GH_SESSION_LOGIN=") == 1,
                   "the env file does not export CLAUDE_GH_SESSION_LOGIN exactly once")
            + expect(("export CLAUDE_GH_SESSION_LOGIN=%s" % login) in text,
                     "the env file does not export CLAUDE_GH_SESSION_LOGIN=%s" % login))


def run_hook_closed_stdin(sb, extra):
    """The hook with file descriptor 0 closed, so Python's sys.stdin is None. None when no bash is found."""
    bash = find_git_bash()
    if not bash:
        return None
    env = base_env(sb.home, sb.bin + os.pathsep + os.environ.get("PATH", ""))
    env.update(extra)
    return subprocess.run([bash, "-c", 'exec "$1" "$2" <&-', "bash", posix(sys.executable), posix(HOOK)],
                          capture_output=True, text=True, env=env, cwd=sb.work, timeout=60)


@case
def default_login_writes_the_session_login_line():
    """No CLAUDE_GH_LOGIN: the marked block also exports CLAUDE_GH_SESSION_LOGIN=shivinate7, the login its GH_TOKEN line
    reads, and the block holds no token."""
    sb = Sandbox("sessionlogin")
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file})
    text = read_text(sb.env_file)
    return (exit_zero(res) + stderr_traceback(res) + session_login_problems(text, GH_DEFAULT_LOGIN)
            + leak_problems("the env file", text))


@case
def claude_gh_login_fallback_writes_the_session_login_line():
    """CLAUDE_GH_LOGIN=ssemwal-cdc: the marked block exports CLAUDE_GH_SESSION_LOGIN=ssemwal-cdc, and no line exports the
    default login as the session login."""
    sb = Sandbox("sessionfallback")
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file, "CLAUDE_GH_LOGIN": GH_FALLBACK_LOGIN})
    text = read_text(sb.env_file)
    return (exit_zero(res) + stderr_traceback(res) + session_login_problems(text, GH_FALLBACK_LOGIN)
            + expect(("export CLAUDE_GH_SESSION_LOGIN=%s" % GH_DEFAULT_LOGIN) not in text,
                     "the fallback run exports the default login as the session login"))


@case
def changed_login_rewrites_the_session_login_line():
    """A CwdChanged run with CLAUDE_GH_LOGIN=ssemwal-cdc after a default run leaves one session login line, naming the
    fallback login, and no line that names the default login as the session login."""
    sb = Sandbox("sessionrewrite")
    first = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file})
    second = run_hook(sb, event(sb, "CwdChanged"),
                      extra={"CLAUDE_ENV_FILE": sb.env_file, "CLAUDE_GH_LOGIN": GH_FALLBACK_LOGIN})
    text = read_text(sb.env_file)
    return (exit_zero(first) + exit_zero(second) + stderr_traceback(second)
            + session_login_problems(text, GH_FALLBACK_LOGIN)
            + expect(("export CLAUDE_GH_SESSION_LOGIN=%s" % GH_DEFAULT_LOGIN) not in text,
                     "the rewrite left the default login as the session login"))


@case
def closed_stdin_exits_zero():
    """Claude Code can close the hook's stdin: the hook exits 0 with no traceback, as it does on empty stdin."""
    sb = Sandbox("closedstdin")
    res = run_hook_closed_stdin(sb, {"CLAUDE_ENV_FILE": sb.env_file})
    if res is None:
        return ["no bash to close the hook's stdin with (hooks/git_bash.py finds Git for Windows' bash)"]
    return exit_zero(res) + stderr_traceback(res)


# The owner lookup runs git, so these cases put the real PATH after the fake gh: the fake gh still answers first.
def owner_path(sb):
    return sb.bin + os.pathsep + os.environ.get("PATH", "")


def event_cwd(folder):
    return json.dumps({"hook_event_name": "SessionStart", "session_id": "gh-login-test", "cwd": folder})


def picked_login_problems(text, login):
    """The block reads the token of `login` and exports it as the session login, and names no other login."""
    other = GH_FALLBACK_LOGIN if login == GH_DEFAULT_LOGIN else GH_DEFAULT_LOGIN
    return (expect(count(text, MARK) == 1, "the env file does not hold exactly one `%s` marker line" % MARK)
            + expect(("gh auth token -u %s" % login) in text, "the block does not read the token of %s" % login)
            + session_login_problems(text, login)
            + expect(("-u %s" % other) not in text, "the block also names %s" % other))


def run_for_origin(sb, url, extra=None, process_cwd=None):
    """Run the hook with the event cwd set to a repo whose origin is `url`. Returns the run and the env file text."""
    repo = sb.make_repo(url)
    env = {"CLAUDE_ENV_FILE": sb.env_file}
    env.update(extra or {})
    res = run_hook(sb, event_cwd(repo), extra=env, path=owner_path(sb), cwd=process_cwd)
    return res, read_text(sb.env_file)


OWNER_LOGINS = (("compassdc", GH_FALLBACK_LOGIN), ("ssemwal-cdc", GH_FALLBACK_LOGIN),
                ("swlshiv", GH_DEFAULT_LOGIN), ("shivinate7", GH_DEFAULT_LOGIN))
URL_FORMS = (("https", "https://github.com/%s/proj.git"), ("ssh", "git@github.com:%s/proj.git"))


def origin_case(owner, login, form, template):
    """The factory for one case per owner and URL form. The docstring is the case's name in the run output."""
    def run():
        sb = Sandbox("owner-%s-%s" % (owner, form))
        res, text = run_for_origin(sb, template % owner)
        return exit_zero(res) + stderr_traceback(res) + picked_login_problems(text, login)
    run.__name__ = "origin_%s_%s" % (owner, form)
    run.__doc__ = "Event cwd is a repo with a %s origin of owner %s: the block reads the token of %s." % (form, owner, login)
    return case(run)


for _owner, _login in OWNER_LOGINS:
    for _form, _template in URL_FORMS:
        origin_case(_owner, _login, _form, _template)


@case
def upper_case_owner_matches_the_map():
    """The origin owner COMPASSDC in upper case still maps to ssemwal-cdc."""
    sb = Sandbox("upper")
    res, text = run_for_origin(sb, "https://github.com/COMPASSDC/proj.git")
    return exit_zero(res) + stderr_traceback(res) + picked_login_problems(text, GH_FALLBACK_LOGIN)


@case
def owner_not_in_the_map_gets_the_default_login():
    """An origin owner the map does not list gets the default login."""
    sb = Sandbox("stranger")
    res, text = run_for_origin(sb, "https://github.com/someone-else/proj.git")
    return exit_zero(res) + stderr_traceback(res) + picked_login_problems(text, GH_DEFAULT_LOGIN)


@case
def origin_on_another_host_gets_the_default_login():
    """A compassdc origin on a host that is not github.com (gitlab.com, a github.com lookalike) gets the default login."""
    problems = []
    for tag, url in (("gitlab", "https://gitlab.com/compassdc/proj.git"), ("gitlab-ssh", "git@gitlab.com:compassdc/proj.git"),
                     ("lookalike", "https://github.com.example.org/compassdc/proj.git")):
        sb = Sandbox("host-" + tag)
        res, text = run_for_origin(sb, url)
        problems += ["%s: %s" % (tag, p) for p in exit_zero(res) + stderr_traceback(res) + picked_login_problems(text, GH_DEFAULT_LOGIN)]
    return problems


@case
def cwd_that_is_not_a_git_repo_gets_the_default_login():
    """The event cwd is a plain folder while the hook's own process folder is a compassdc repo: the default login."""
    sb = Sandbox("nogit")
    process_repo = sb.make_repo("https://github.com/compassdc/proj.git", "process-repo")
    res = run_hook(sb, event(sb), extra={"CLAUDE_ENV_FILE": sb.env_file}, path=owner_path(sb), cwd=process_repo)
    return (exit_zero(res) + stderr_traceback(res)
            + picked_login_problems(read_text(sb.env_file), GH_DEFAULT_LOGIN))


@case
def cwd_that_does_not_exist_gets_the_default_login():
    """The event cwd names a folder that is not there: exit 0, no traceback, the default login."""
    sb = Sandbox("gone")
    res = run_hook(sb, event_cwd(os.path.join(sb.root, "no-such-folder")), extra={"CLAUDE_ENV_FILE": sb.env_file},
                   path=owner_path(sb))
    return (exit_zero(res) + stderr_traceback(res)
            + picked_login_problems(read_text(sb.env_file), GH_DEFAULT_LOGIN))


@case
def event_without_cwd_never_uses_the_process_folder():
    """The event has no cwd key and the hook's own process folder is a compassdc repo: the default login, not ssemwal-cdc."""
    sb = Sandbox("nocwd")
    process_repo = sb.make_repo("https://github.com/compassdc/proj.git", "process-repo")
    stdin = json.dumps({"hook_event_name": "SessionStart", "session_id": "gh-login-test"})
    res = run_hook(sb, stdin, extra={"CLAUDE_ENV_FILE": sb.env_file}, path=owner_path(sb), cwd=process_repo)
    return (exit_zero(res) + stderr_traceback(res)
            + picked_login_problems(read_text(sb.env_file), GH_DEFAULT_LOGIN))


@case
def claude_gh_login_beats_the_owner_map():
    """CLAUDE_GH_LOGIN set to each login wins over the origin owner: ssemwal-cdc on a swlshiv repo, shivinate7 on a compassdc one."""
    problems = []
    for login, owner in ((GH_FALLBACK_LOGIN, "swlshiv"), (GH_DEFAULT_LOGIN, "compassdc")):
        sb = Sandbox("beats-" + login)
        res, text = run_for_origin(sb, "https://github.com/%s/proj.git" % owner, extra={"CLAUDE_GH_LOGIN": login})
        problems += ["%s: %s" % (login, p) for p in exit_zero(res) + stderr_traceback(res) + picked_login_problems(text, login)]
    return problems


@case
def bad_claude_gh_login_still_refuses_on_a_mapped_repo():
    """CLAUDE_GH_LOGIN names neither login while the folder's owner is mapped: one stderr line and nothing written."""
    sb = Sandbox("badwithmap")
    write(sb.env_file, FOREIGN)
    repo = sb.make_repo("https://github.com/compassdc/proj.git")
    before = snapshot(sb.root)
    res = run_hook(sb, event_cwd(repo), extra={"CLAUDE_ENV_FILE": sb.env_file, "CLAUDE_GH_LOGIN": "someone-else"},
                   path=owner_path(sb))
    lines = [line for line in res.stderr.splitlines() if line.strip()]
    return (noop_problems(sb, before, res)
            + expect(read_text(sb.env_file) == FOREIGN, "the refused run changed the env file")
            + expect(len(lines) == 1, "the refused run printed %d stderr lines, expected one" % len(lines)))


@case
def owner_lookup_starts_no_gh():
    """Picking the login from a compassdc origin starts no gh at all: the fake gh's record file is never made."""
    sb = Sandbox("nogh-run")
    res, text = run_for_origin(sb, "https://github.com/compassdc/proj.git")
    return (exit_zero(res) + stderr_traceback(res)
            + expect(count(text, MARK) == 1, "the hook wrote no block, so the lookup did not finish")
            + expect(not os.path.exists(sb.log), "the hook started gh: %r" % read_text(sb.log)[:120]))


if __name__ == "__main__":
    sys.exit(run_cases(CASES))
