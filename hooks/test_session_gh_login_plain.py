#!/usr/bin/env python3
"""Red cases for the plain-line form of hooks/session_gh_login.py. Standard library only.

Run it from the repository root:

    python3 hooks/test_session_gh_login_plain.py

WHY. The PowerShell tool reads the SessionStart env file only when every line is a plain `export NAME=value`, and
reads no value that holds `/` or `\\`. One non-plain line, such as today's `export GH_TOKEN="$(... gh auth token ...)"`,
makes it ignore the whole file (measured 2026-12-22 11:36 CST: `claude -p --setting-sources local`, throwaway plugin).
So today's line covers Bash only. The form tested here: the hook runs `gh auth token -u <login>` itself, once, and
writes the token as plain lines, so both tools carry it. A token on disk is allowed (owner, 11:03 CST Dec 22).

WHAT IT PROVES. After the hook runs: every line of the env file is `export NAME=value` with a value of letters,
digits, `_`, `.` or `-` only (no quote, `$`, backtick, `/`, `\\`, space, `#` or `;`); GH_TOKEN holds the token and
CLAUDE_GH_SESSION_LOGIN the login; the token is never printed on stdout or stderr; a token with any other character
(or none) writes nothing; a rerun leaves one pair of lines and every foreign line; GH_TOKEN or GITHUB_TOKEN already
set, a missing CLAUDE_ENV_FILE or a missing gh write nothing.

OPEN FOR THE BUILDER (not pinned here): how the hook finds its own lines again on a rerun. A trailing `# marker`
comment on the line is itself non-plain; whether a lone comment line keeps PowerShell reading is unmeasured. These
cases identify the hook's lines by the two variable names only.

HOW A RED READS. Against the hook as it is on origin/main (commit 5a8b9969 and later, until the plain form lands),
the env file holds the `$(...)` block, so the plain-line cases fail with their named cause. When the hook file is
absent every case reports that one cause.
"""
import functools
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "lint"))  # appended: a lint module never shadows a hook module
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
from case_runner_test import run_cases  # noqa: E402  the one case runner (hooks/case_runner_test.py)
from shared_names import GH_DEFAULT_LOGIN, GH_FALLBACK_LOGIN  # noqa: E402  the one home of the two gh logins

RUN = _test_temp.run_folder()  # removed when the suite ends
HOOK = os.path.join(HERE, "session_gh_login.py")
MISSING = "hooks/session_gh_login.py does not exist, so the hook never ran"
GOOD_TOKEN = "gho_Fake0123456789abcdefghijklmnopqrstuv"  # shaped like a token; the fake gh prints it
PLAIN_LINE = re.compile(r"^export [A-Za-z_][A-Za-z0-9_]*=[A-Za-z0-9_.-]*$")
ODD_TOKENS = {"slash": "gho_ab/cd", "backslash": "gho_ab\\cd", "space": "gho_ab cd", "quote": 'gho_ab"cd',
              "dollar": "gho_ab$cd", "hash": "gho_ab#cd", "semicolon": "gho_ab;cd"}
FOREIGN = "export OTHER_HOOK=1\n"  # another SessionStart hook's plain line: it must stay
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

    def env_text(self):
        try:
            with open(self.env_file, encoding="utf-8", newline="") as f:
                return f.read()
        except FileNotFoundError:
            return ""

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
def every_line_is_plain_and_holds_the_token():
    sb = Sandbox("plain")
    res = sb.run()
    text = sb.env_text()
    bad = [ln for ln in text.splitlines() if not PLAIN_LINE.match(ln)]
    return (exit_zero(res)
            + expect(text.strip() != "", "the hook wrote nothing to the env file")
            + expect(not bad, "env file lines that are not a plain `export NAME=value`: %d (first: %r)" % (len(bad), bad[:1]))
            + expect(value_of(text, "GH_TOKEN") == [GOOD_TOKEN], "GH_TOKEN is not exported once with the token the fake gh printed")
            + expect(value_of(text, "CLAUDE_GH_SESSION_LOGIN") == [GH_DEFAULT_LOGIN],
                     "CLAUDE_GH_SESSION_LOGIN is not exported once as %s" % GH_DEFAULT_LOGIN))


@case
def no_slash_or_backslash_in_any_value():
    sb = Sandbox("noslash")
    sb.run()
    values = [ln.split("=", 1)[1] for ln in sb.env_text().splitlines() if "=" in ln]
    return (expect(values, "the env file holds no value")
            + expect(not any("/" in v or "\\" in v for v in values), "a value holds `/` or `\\`, which PowerShell does not read"))


@case
def token_never_printed():
    sb = Sandbox("noprint")
    res = sb.run()
    return (expect(GOOD_TOKEN not in res.stdout, "the hook printed the token on stdout")
            + expect(GOOD_TOKEN not in res.stderr, "the hook printed the token on stderr")
            + expect(GOOD_TOKEN in sb.env_text(), "the token is not in the env file at all, so the case proves nothing"))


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
        problems += expect(token not in res.stdout + res.stderr, "a token with a %s was printed" % label)
    return problems


@case
def empty_token_writes_nothing():
    sb = Sandbox("empty", {GH_DEFAULT_LOGIN: ""})
    res = sb.run()
    return exit_zero(res) + expect(sb.env_text() == "", "an empty token left a line in the env file")


@case
def fallback_login_when_asked():
    sb = Sandbox("fallback", {GH_DEFAULT_LOGIN: GOOD_TOKEN, GH_FALLBACK_LOGIN: "gho_Other0123456789abcdefghijklmnop"})
    res = sb.run({"CLAUDE_GH_LOGIN": GH_FALLBACK_LOGIN})
    text = sb.env_text()
    return (exit_zero(res)
            + expect(value_of(text, "CLAUDE_GH_SESSION_LOGIN") == [GH_FALLBACK_LOGIN], "the session login is not %s" % GH_FALLBACK_LOGIN)
            + expect(value_of(text, "GH_TOKEN") == ["gho_Other0123456789abcdefghijklmnop"], "GH_TOKEN is not the fallback login's token")
            + expect("-u %s" % GH_DEFAULT_LOGIN not in sb.gh_log(), "the default login's token was read as well"))


@case
def unknown_login_writes_nothing():
    sb = Sandbox("unknownlogin")
    res = sb.run({"CLAUDE_GH_LOGIN": "someone-else"})
    return exit_zero(res) + expect(sb.env_text() == "", "an unknown CLAUDE_GH_LOGIN wrote to the env file")


@case
def rerun_keeps_one_pair_and_foreign_lines():
    sb = Sandbox("rerun")
    with open(sb.env_file, "w", newline="") as f:
        f.write(FOREIGN)
    sb.run()
    sb.run()
    text = sb.env_text()
    return (expect(text.count(FOREIGN) == 1, "the other hook's line was lost or doubled")
            + expect(len(value_of(text, "GH_TOKEN")) == 1 and len(value_of(text, "CLAUDE_GH_SESSION_LOGIN")) == 1,
                     "a second run did not leave exactly one GH_TOKEN and one CLAUDE_GH_SESSION_LOGIN line")
            + expect(all(PLAIN_LINE.match(ln) for ln in text.splitlines()), "a line is not plain after the rerun"))


@case
def rerun_replaces_a_changed_token():
    sb = Sandbox("rotate")
    sb.run()
    with open(os.path.join(sb.bindir, "token-" + GH_DEFAULT_LOGIN), "w", newline="") as f:
        f.write("gho_Rotated0123456789abcdefghijklmn")
    sb.run()
    return expect(value_of(sb.env_text(), "GH_TOKEN") == ["gho_Rotated0123456789abcdefghijklmn"],
                  "a rerun did not replace the old token with the new one")


@case
def token_already_set_writes_nothing():
    problems = []
    for var in ("GH_TOKEN", "GITHUB_TOKEN"):
        sb = Sandbox("preset-" + var)
        res = sb.run({var: "owner-own"})
        problems += exit_zero(res)
        problems += expect(sb.env_text() == "" and sb.gh_log() == "", "%s already set: the hook wrote or ran gh" % var)
    return problems


@case
def no_env_file_or_no_gh_writes_nothing():
    sb = Sandbox("noenvfile")
    res = sb.run(env_file=False)
    nogh = Sandbox("nogh", with_gh=False)
    res2 = nogh.run()
    return (exit_zero(res) + exit_zero(res2)
            + expect(sb.env_text() == "" and sb.gh_log() == "", "no CLAUDE_ENV_FILE: the hook still wrote or ran gh")
            + expect(nogh.env_text() == "", "gh missing: the hook wrote to the env file"))


if __name__ == "__main__":
    sys.exit(run_cases(CASES))
