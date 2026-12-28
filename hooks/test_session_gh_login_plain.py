#!/usr/bin/env python3
"""Cases for what hooks/session_gh_login.py keeps on disk and in the env file. Standard library only.

Run it from the repository root:

    python3 hooks/test_session_gh_login_plain.py

WHY. Claude Code puts the env-file lines into each shell's command line, which a process listing shows. So the hook runs
`gh auth token -u <login>` once, writes the token to `<CLAUDE_ENV_FILE>.gh-token`, and the env file only reads that file.

WHAT IT PROVES. After the hook runs: no env file line holds the token; the token file holds it, with mode 0600 on posix,
also after a rerun over a wider file; the login line is a plain `export NAME=value`; the token is never printed on stdout
or stderr; a token with any character outside letters, digits, `_`, `.` or `-` (or none) writes nothing; a rerun leaves
one pair of lines and every foreign line; GH_TOKEN or GITHUB_TOKEN already set, a missing CLAUDE_ENV_FILE or a missing
gh write nothing.

HOW A RED READS. Against a hook that writes the token into the env file, the cases fail with their named cause. When the
hook file is absent every case reports that one cause.
"""
import functools
import os
import re
import stat
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "lint"))  # appended: a lint module never shadows a hook module
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
from case_runner_test import Skip, run_cases  # noqa: E402  the one case runner (hooks/case_runner_test.py)
from shared_names import GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN  # noqa: E402  the one home of the two gh logins

RUN = _test_temp.run_folder()  # removed when the suite ends
HOOK = os.path.join(HERE, "session_gh_login.py")
MISSING = "hooks/session_gh_login.py does not exist, so the hook never ran"
GOOD_TOKEN = "gho_Fake0123456789abcdefghijklmnopqrstuv"  # shaped like a token; the fake gh prints it
PLAIN_LINE = re.compile(r"^export [A-Za-z_][A-Za-z0-9_]*=[A-Za-z0-9_.-]*$")
ODD_TOKENS = {"slash": "gho_ab/cd", "backslash": "gho_ab\\cd", "space": "gho_ab cd", "quote": 'gho_ab"cd',
              "dollar": "gho_ab$cd", "hash": "gho_ab#cd", "semicolon": "gho_ab;cd"}
FOREIGN = "export OTHER_HOOK=1\n"  # another SessionStart hook's plain line: it must stay
LOGIN_LINE = "export CLAUDE_GH_SESSION_LOGIN=%s\n" % GH_DEFAULT_LOGIN
LITERAL_LINE = "export GH_TOKEN=gho_FakeLiteral0123456789\n"
CAT_LINE = 'export GH_TOKEN="$(command cat /fake/envfile.gh-token 2>/dev/null)"\n'
GH_SH = """#!/bin/sh
here=${0%/*}
printf 'argv: %s\\n' "$*" >> "$here/log.txt"
[ -z "${GH_TOKEN+x}" ] || printf 'present: GH_TOKEN\\n' >> "$here/log.txt"
[ -z "${GITHUB_TOKEN+x}" ] || printf 'present: GITHUB_TOKEN\\n' >> "$here/log.txt"
if [ "$1" = auth ] && [ "$2" = token ] && [ "$3" = -u ] && [ -f "$here/token-$4" ]; then
  IFS= read -r t < "$here/token-$4"; printf '%s' "$t"
fi
exit 0
"""
GH_CMD = """@echo off
>>"%~dp0log.txt" echo argv: %*
if defined GH_TOKEN >>"%~dp0log.txt" echo present: GH_TOKEN
if defined GITHUB_TOKEN >>"%~dp0log.txt" echo present: GITHUB_TOKEN
if "%1 %2 %3"=="auth token -u" if exist "%~dp0token-%4" type "%~dp0token-%4"
exit /b 0
"""
CASES = []


def case(fn):
    @functools.wraps(fn)
    def checked():
        return [MISSING] if not os.path.isfile(HOOK) else fn()
    CASES.append(checked)
    return checked


def expect(ok, problem):
    return [] if ok else [problem]


class Sandbox:
    """One folder per case: a fake gh first on PATH (printing a token file per login), an env file, a log."""

    def __init__(self, name, tokens=None, with_gh=True):
        self.root = os.path.join(RUN, name)
        self.bindir = os.path.join(self.root, "bin")
        os.makedirs(self.bindir)
        self.env_file = os.path.join(self.root, "envfile")
        self.log = os.path.join(self.bindir, "log.txt")
        for login, token in (tokens if tokens is not None else {GH_DEFAULT_LOGIN: GOOD_TOKEN}).items():
            with open(os.path.join(self.bindir, "token-" + login), "w", newline="") as f:
                f.write(token)
        if with_gh:
            for fname, body in (("gh", GH_SH), ("gh.cmd", GH_CMD)):
                with open(os.path.join(self.bindir, fname), "w", newline="\n") as f:
                    f.write(body)
                os.chmod(os.path.join(self.bindir, fname), 0o755)

    def run(self, extra=None, env_file=True):
        # The fake gh is the only gh on PATH, and the sh fake uses shell builtins only.
        env = {"PATH": self.bindir, "HOME": self.root, "USERPROFILE": self.root}
        for name in ("SYSTEMROOT", "TEMP", "TMP"):
            if os.environ.get(name):
                env[name] = os.environ[name]
        if env_file:
            env["CLAUDE_ENV_FILE"] = self.env_file
        env.update(extra or {})
        return subprocess.run([sys.executable, HOOK], input="{}", capture_output=True, text=True, env=env, timeout=60)

    def seed(self, text):
        with open(self.env_file, "w", newline="") as f:
            f.write(text)

    def env_text(self):
        try:
            with open(self.env_file, encoding="utf-8", newline="") as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def token_path(self):
        return self.env_file + ".gh-token"

    def token(self):
        try:
            with open(self.token_path(), encoding="utf-8", newline="") as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def token_files(self):
        """The token file and any temp file of it that is on disk."""
        return [name for name in os.listdir(self.root) if ".gh-token" in name]

    def gh_log(self):
        try:
            with open(self.log, encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return ""


def exit_zero(res):
    return expect(res.returncode == 0 and "Traceback" not in res.stderr,
                  "the hook exited %d or printed a traceback: %s" % (res.returncode, res.stderr.strip()[-200:]))


def value_of(text, name):
    found = [ln.split("=", 1)[1] for ln in text.splitlines() if ln.startswith("export %s=" % name)]
    return found


@case
def no_env_file_line_holds_the_token():
    sb = Sandbox("plain")
    res = sb.run()
    text = sb.env_text()
    return (exit_zero(res)
            + expect(text.strip() != "", "the hook wrote nothing to the env file")
            + expect(GOOD_TOKEN not in text, "the env file holds the token")
            + expect(sb.token() == GOOD_TOKEN + "\n", "the token file does not hold the token the fake gh printed")
            + expect(value_of(text, "CLAUDE_GH_SESSION_LOGIN") == [GH_DEFAULT_LOGIN],
                     "CLAUDE_GH_SESSION_LOGIN is not exported once as %s" % GH_DEFAULT_LOGIN))


@case
def no_backslash_in_any_value_and_the_login_line_is_plain():
    """Git Bash reads the path, so it has forward slashes, also on Windows."""
    sb = Sandbox("noslash")
    sb.run()
    text = sb.env_text()
    values = [ln.split("=", 1)[1] for ln in text.splitlines() if "=" in ln]
    logins = [ln for ln in text.splitlines() if ln.startswith("export CLAUDE_GH_SESSION_LOGIN=")]
    return (expect(values, "the env file holds no value")
            + expect(not any("\\" in v for v in values), "a value holds a backslash")
            + expect(len(logins) == 1 and PLAIN_LINE.match(logins[0]), "the session login line is not one plain line"))


@case
def token_file_is_owner_only():
    """Mode 0600 on the first write, and again after a rerun over a token file left at 0644."""
    if os.name != "posix":
        raise Skip("posix only: Windows does not enforce the mode")
    sb = Sandbox("mode")
    sb.run()
    if not os.path.isfile(sb.token_path()):
        return ["the hook wrote no token file"]
    first = stat.S_IMODE(os.stat(sb.token_path()).st_mode)
    os.chmod(sb.token_path(), 0o644)
    sb.run()
    second = stat.S_IMODE(os.stat(sb.token_path()).st_mode)
    return (expect(first == 0o600, "the first write left the token file at mode %o" % first)
            + expect(second == 0o600, "a rerun over a 0644 token file left it at mode %o" % second))


@case
def token_never_printed():
    sb = Sandbox("noprint")
    res = sb.run()
    return (expect(GOOD_TOKEN not in res.stdout, "the hook printed the token on stdout")
            + expect(GOOD_TOKEN not in res.stderr, "the hook printed the token on stderr")
            + expect(GOOD_TOKEN in sb.token(), "the token is not in the token file at all, so the case proves nothing"))


@case
def gh_runs_once_with_both_token_variables_unset():
    sb = Sandbox("cleanread")
    sb.run({"GH_TOKEN": "", "GITHUB_TOKEN": ""})  # empty values: the hook treats them as unset, as today
    log = sb.gh_log()
    return (expect(log.count("argv: auth token -u %s" % GH_DEFAULT_LOGIN) == 1,
                   "gh was not asked once for `auth token -u %s`" % GH_DEFAULT_LOGIN)
            + expect("present:" not in log, "the token read ran with GH_TOKEN or GITHUB_TOKEN in its environment, so an outer token could answer for the login"))


@case
def odd_token_writes_nothing():
    problems = []
    for label, token in ODD_TOKENS.items():
        sb = Sandbox("odd-" + label, {GH_DEFAULT_LOGIN: token})
        res = sb.run()
        problems += exit_zero(res)
        problems += expect("GH_TOKEN" not in sb.env_text() and "CLAUDE_GH_SESSION_LOGIN" not in sb.env_text(),
                           "a token with a %s was written to the env file" % label)
        problems += expect(sb.token_files() == [], "a token with a %s was written to a token file" % label)
        problems += expect(token not in res.stdout + res.stderr, "a token with a %s was printed" % label)
    return problems


@case
def empty_token_writes_nothing():
    sb = Sandbox("empty", {GH_DEFAULT_LOGIN: ""})
    res = sb.run()
    return (exit_zero(res) + expect(sb.env_text() == "", "an empty token left a line in the env file")
            + expect(sb.token_files() == [], "an empty token left a token file"))


@case
def fallback_login_when_asked():
    sb = Sandbox("fallback", {GH_DEFAULT_LOGIN: GOOD_TOKEN, GH_FALLBACK_LOGIN: "gho_Other0123456789abcdefghijklmnop"})
    res = sb.run({"CLAUDE_GH_LOGIN": GH_FALLBACK_LOGIN})
    text = sb.env_text()
    return (exit_zero(res)
            + expect(value_of(text, "CLAUDE_GH_SESSION_LOGIN") == [GH_FALLBACK_LOGIN], "the session login is not %s" % GH_FALLBACK_LOGIN)
            + expect(sb.token() == "gho_Other0123456789abcdefghijklmnop\n", "the token file does not hold the fallback login's token")
            + expect("-u %s" % GH_DEFAULT_LOGIN not in sb.gh_log(), "the default login's token was read as well"))


@case
def unknown_login_writes_nothing():
    sb = Sandbox("unknownlogin")
    res = sb.run({"CLAUDE_GH_LOGIN": "someone-else"})
    return (exit_zero(res) + expect(sb.env_text() == "", "an unknown CLAUDE_GH_LOGIN wrote to the env file")
            + expect(sb.token_files() == [], "an unknown CLAUDE_GH_LOGIN left a token file"))


@case
def rerun_keeps_one_pair_and_foreign_lines():
    sb = Sandbox("rerun")
    with open(sb.env_file, "w", newline="") as f:
        f.write(FOREIGN + "export GH_TOKEN=gho_OldPlainLine0123456789\n")  # the earlier form of this hook's line
    sb.run()
    sb.run()
    text = sb.env_text()
    return (expect(text.count(FOREIGN) == 1, "the other hook's line was lost or doubled")
            + expect(len(value_of(text, "GH_TOKEN")) == 1 and len(value_of(text, "CLAUDE_GH_SESSION_LOGIN")) == 1,
                     "a second run did not leave exactly one GH_TOKEN and one CLAUDE_GH_SESSION_LOGIN line")
            + expect("gho_" not in text, "a token is still in the env file after the rerun")
            + expect(all(PLAIN_LINE.match(ln) for ln in text.splitlines() if not ln.startswith("export GH_TOKEN=")),
                     "a line besides GH_TOKEN is not plain after the rerun"))


@case
def rerun_replaces_a_changed_token():
    sb = Sandbox("rotate")
    sb.run()
    with open(os.path.join(sb.bindir, "token-" + GH_DEFAULT_LOGIN), "w", newline="") as f:
        f.write("gho_Rotated0123456789abcdefghijklmn")
    sb.run()
    return expect(sb.token() == "gho_Rotated0123456789abcdefghijklmn\n",
                  "a rerun did not replace the old token with the new one")


@case
def token_already_set_writes_nothing():
    problems = []
    for var in ("GH_TOKEN", "GITHUB_TOKEN"):
        sb = Sandbox("preset-" + var)
        res = sb.run({var: "owner-own"})
        problems += exit_zero(res)
        problems += expect(sb.env_text() == "" and sb.gh_log() == "" and sb.token_files() == [],
                           "%s already set: the hook wrote or ran gh" % var)
    return problems


@case
def literal_line_is_removed_before_every_early_exit():
    """The literal line and its login line go also when the hook ends early; another hook's line stays."""
    rows = (("failed token read", {}, {}, "gh gave no usable token"),
            ("failed token-file write", None, {}, "cannot update the env file"),
            ("GH_TOKEN preset", None, {"GH_TOKEN": "owner-own"}, ""),
            ("GITHUB_TOKEN preset", None, {"GITHUB_TOKEN": "owner-own"}, ""))
    problems = []
    for number, (label, tokens, extra, said) in enumerate(rows):
        sb = Sandbox("earlyexit-%d" % number, tokens)
        if label == "failed token-file write":
            os.makedirs(sb.token_path())  # a folder where the token file goes: the write cannot replace it
        sb.seed(FOREIGN + LITERAL_LINE + LOGIN_LINE)
        res = sb.run(extra)
        problems += exit_zero(res)
        problems += expect(said in res.stderr and (not extra or sb.gh_log() == ""),
                           "%s: the hook did not take that early exit, so the row proves nothing" % label)
        problems += expect(sb.env_text() == FOREIGN, "%s: the env file is not just the other hook's line" % label)
    return problems


@case
def cat_line_and_login_line_stay_after_a_failed_read():
    """A line that reads the token file holds no token, so the removal of literal lines leaves it and its login line."""
    sb = Sandbox("keepcat", {})
    sb.seed(FOREIGN + CAT_LINE + LOGIN_LINE)
    res = sb.run()
    return (exit_zero(res)
            + expect("gh gave no usable token" in res.stderr, "the token read did not fail, so the case proves nothing")
            + expect(sb.env_text() == FOREIGN + CAT_LINE + LOGIN_LINE, "a failed read changed the earlier token or login line"))


@case
def no_env_file_or_no_gh_writes_nothing():
    sb = Sandbox("noenvfile")
    res = sb.run(env_file=False)
    nogh = Sandbox("nogh", with_gh=False)
    res2 = nogh.run()
    return (exit_zero(res) + exit_zero(res2)
            + expect(sb.env_text() == "" and sb.gh_log() == "" and sb.token_files() == [],
                     "no CLAUDE_ENV_FILE: the hook still wrote or ran gh")
            + expect(nogh.env_text() == "" and nogh.token_files() == [], "gh missing: the hook wrote a file"))


if __name__ == "__main__":
    sys.exit(run_cases(CASES))
