"""One home for a test's stand-in program: a script that takes the place of a real command (`claude`, `node`, `npx`) first on a child's PATH.

Why: a script with a `#!` line runs on POSIX by its name. On Windows a list-form start never runs a file with no extension, and
resolve_program (hooks/_nowindow.py) finds a program there only as `<name>.exe` or through PATHEXT, so the stand-in also gets a `<name>.cmd`
twin that starts the script's interpreter on it. Off Windows the twin is not written and nothing changes.
The twin quotes the script and interpreter paths and passes its own arguments on as `%*`, so cmd.exe reads any `& ^ %` in those arguments as
syntax: a test that hands a stand-in a file name must quote it, or pass it on stdin as lint/check_comment_narration.py does.
"""
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "..", "hooks"))
from git_bash import find_git_bash  # noqa: E402  the one home of the Git Bash lookup (hooks/git_bash.py)

SHELL_INTERPRETERS = ("/bin/sh", "/bin/bash", "/usr/bin/env bash", "/usr/bin/env sh")
# `#!/usr/bin/env python3` and `python`: this run's own interpreter. `python3.12` only when this run is 3.12.
PYTHON_RE = re.compile(r"/usr/bin/env python(3(?:\.([0-9]+))?)?")


def interpreter_of(text):
    """The Windows program a stand-in's `#!` line stands for: a shell line gives Git Bash, a python line gives this run's python.
    Any other line raises, so a test never gets a .cmd that starts nothing."""
    shebang = text.split("\n", 1)[0].rstrip("\r")
    if not shebang.startswith("#!"):
        raise ValueError("a stand-in's first line must be a #! line, got %r" % shebang[:40])
    interpreter = shebang[2:].strip()
    if interpreter in SHELL_INTERPRETERS:
        found = find_git_bash()
        if not found:
            raise FileNotFoundError("no Git Bash to run a shell stand-in")
        return found
    python = PYTHON_RE.fullmatch(interpreter)
    if python and (python.group(2) is None or int(python.group(2)) == sys.version_info[1]):
        return sys.executable
    raise ValueError("no Windows interpreter for the stand-in line %r" % shebang[:60])


def write_standin(folder, name, text):
    """Write the script `text` as `folder/name`, executable, with LF line ends. On Windows also write `folder/name.cmd`, which runs the script's interpreter on it.
    `text` starts with a `#!` line. -> the script's path."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.chmod(path, 0o755)
    if os.name == "nt":
        with open(path + ".cmd", "w", encoding="utf-8", newline="\r\n") as f:
            f.write('@"%s" "%%~dp0%s" %%*\n' % (interpreter_of(text), name))
    return path


def program_named(args, name):
    """True when args[0] names program `name` by base name: any folder, forward or back slash, any case, one trailing .exe/.cmd/.bat.
    Why: a start by a full Windows path is still `claude`; os.path.basename alone keeps a back-slash path whole on Linux."""
    if not args:
        return False
    try:
        first = os.fspath(args[0])
    except TypeError:
        return False
    if not isinstance(first, str):
        return False
    base = re.split(r"[\\/]", first)[-1].lower()
    for ext in (".exe", ".cmd", ".bat"):
        if base.endswith(ext):
            base = base[: -len(ext)]
            break
    return base == name.lower()
