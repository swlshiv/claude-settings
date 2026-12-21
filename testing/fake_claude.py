"""The one stub `claude` for the handoff judge's tests (decision precompact-handoff, rule handoff-lost-ask).

A test puts the stub's `bin` folder first on PATH. The guard's model call (decision_watch._run_model, the `claude -p`
every judge makes) then runs this stub and never a real model. Only a handoff write reaches it: the guard's other judges
get the same stub, and it answers every prompt that is not a lost-ask prompt with exit 1, a failed call.

A lost-ask prompt names the three verdict words `kept`, `done` and `lost`. The stub answers it with one verdict for each
line the prompt numbers (`N.` or `[N]` at the start of the line). A line gets `kept` unless a phrase in `verdicts` is in
it, then that verdict. A line that holds a phrase in `skip` gets no entry, which is a reply that skips a line. `reply`
replaces the whole result text, and `exit_code` fails the call. `extra` adds fields to the reply object: a planted
field proves that the rule never copies a model's words into its refusal.

Each lost-ask call writes its prompt to `calls/<n>.txt`, so a test counts the calls and reads what the model was sent.
`configure` writes `config.json`, which the stub reads at each call; `reset` clears the calls and the config.
"""
import json
import os
import re
import shutil
import sys

VERDICT_WORDS = ("kept", "done", "lost")  # the words a lost-ask prompt names; the stub's test for one
# How a prompt numbers a line: `N.` or `N)` at the start of the line, or `[N]`, after any bullet. The stub answers each line so
# numbered, and a test reads a number from a prompt the same way (line_number).
NUMBERED_PATTERN = r"\s*(?:[-*]\s*)?(?:\[(\d+)\]|(\d+)[.)])\s"

STUB_SRC = r'''
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
prompt = sys.stdin.buffer.read().decode("utf-8", "replace")
if not all(word in prompt for word in ("kept", "done", "lost")):
    sys.stderr.write("fake claude: not a lost-ask prompt\n")
    sys.exit(1)
calls = os.path.join(HERE, "calls")
os.makedirs(calls, exist_ok=True)
with open(os.path.join(calls, "%06d.txt" % len(os.listdir(calls))), "w", encoding="utf-8") as f:
    f.write(prompt)
try:
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        config = json.load(f)
except (OSError, ValueError):
    config = {}
if config.get("exit_code") is not None:
    sys.stderr.write("fake claude: failed on purpose\n")
    sys.exit(config["exit_code"])
if "reply" in config:
    text = config["reply"]
else:
    verdicts, skip = config.get("verdicts", {}), config.get("skip", [])
    entries, seen = [], set()
    for line in prompt.splitlines():
        found = re.match(NUMBERED, line)
        if not found:
            continue
        number = int(found.group(1) or found.group(2))
        if number in seen or any(phrase in line for phrase in skip):
            continue
        seen.add(number)
        verdict = next((word for phrase, word in verdicts.items() if phrase in line), "kept")
        entries.append({"line": number, "verdict": verdict})
    text = json.dumps(dict({"verdicts": entries}, **config.get("extra", {})))
sys.stdout.write(json.dumps({"result": text}))
'''


def line_number(line):
    """The number a prompt gives `line`, read as the stub reads it, or None when the line is not numbered."""
    found = re.match(NUMBERED_PATTERN, line)
    return int(found.group(1) or found.group(2)) if found else None


def _bin(folder):
    return os.path.join(folder, "bin")


def _calls(folder):
    return os.path.join(folder, "calls")


def install(folder):
    """Write the stub under `folder` (the stub's source and its launcher) and return the `bin` folder. Idempotent."""
    bin_dir = _bin(folder)
    os.makedirs(bin_dir, exist_ok=True)
    source = os.path.join(folder, "fake_claude.py")
    with open(source, "w", encoding="utf-8") as f:
        f.write("NUMBERED = %r\n" % NUMBERED_PATTERN + STUB_SRC)
    if os.name == "nt":
        with open(os.path.join(bin_dir, "claude.cmd"), "w", encoding="utf-8") as f:
            f.write('@"%s" "%s" %%*\r\n' % (sys.executable, source))
    else:
        launcher = os.path.join(bin_dir, "claude")
        with open(launcher, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, source))
        os.chmod(launcher, 0o755)
    return bin_dir


def with_stub(folder, path):
    """The PATH value that puts the stub first: the stub's `bin` folder, installed under `folder`, then `path`."""
    return _bin(folder) + os.pathsep + path


def configure(folder, verdicts=None, skip=(), reply=None, exit_code=None, extra=None):
    """Set what the next calls answer. Each argument left out keeps the stub's default: every numbered line `kept`."""
    config = {}
    if verdicts:
        config["verdicts"] = dict(verdicts)
    if skip:
        config["skip"] = list(skip)
    if reply is not None:
        config["reply"] = reply
    if exit_code is not None:
        config["exit_code"] = exit_code
    if extra:
        config["extra"] = dict(extra)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "config.json"), "w", encoding="utf-8") as f:
        json.dump(config, f)


def reset(folder):
    """Clear the calls and the config: the next call runs with the default answer and counts from zero."""
    shutil.rmtree(_calls(folder), ignore_errors=True)
    try:
        os.remove(os.path.join(folder, "config.json"))
    except OSError:
        pass


def prompts(folder):
    """The prompts the stub was sent, in call order."""
    try:
        names = sorted(os.listdir(_calls(folder)))
    except OSError:
        return []
    out = []
    for name in names:
        with open(os.path.join(_calls(folder), name), encoding="utf-8") as f:
            out.append(f.read())
    return out


def count(folder):
    """How many lost-ask calls the stub has answered since the last reset."""
    return len(prompts(folder))
