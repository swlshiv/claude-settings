#!/usr/bin/env python3
"""The judge failure alert: one shared contract for every judge (owner, 23:32 CST Dec 16, 2026: "Build all seven"; one
shared mechanism, one failure code; "if/when more judges are added they'll get the same mechanically no gaps").

Part A (ROWS): each judge point runs as a hook process. Its model call is stubbed to time out, or to fail, and the
check is that stdout is one JSON object whose systemMessage holds the shared alert: ALERT_HEAD, then the judge's name and
the outcome word of its mode (timeout for a timeout or a block, error for an error). A judge that answers gets no alert
(the control). A fail-closed judge still refuses, in the same object. The same object also tells Claude to report the
failure in its reply (owner, 23:18 CST Dec 21, 2026): hookSpecificOutput names the row's event (ROW_EVENTS) and its
additionalContext leads with the failure and the ask (ContextTests holds the merge itself).

Part B (CoverageTests): every .py under hooks/ and lint/ is read with ast. A module that refers to a model entry
(decision_watch.invoke_model, decision_watch._run_model) or to any function that reaches one, in any scanned module,
needs a row in Part A. A new judge joins by adding its row, and the coverage test names any module that has none.

Part C (TreeTests): decision_watch._run_model passes tree=True to _nowindow.run, so a timed-out judge's process tree ends.

No real model and no real clock. A stub `claude` on PYTHONPATH (a sitecustomize in the case folder) raises
subprocess.TimeoutExpired, exits 1, or blocks. A blocked call ends at its own limit only once the hook is waiting on
its join, so the join case shows the hook waits for the call. It uses no clock.
The run folder is lint/_test_temp.py's (test-temp-standard); the hook's own temp folder is TMPDIR inside it.

Run from the repository root:  python3 hooks/test_judge_fail_alert.py
"""
import ast
import functools
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import decision_watch as DW  # noqa: E402  the model entries under test (hooks/decision_watch.py)
import limits  # noqa: E402  the one reader of the fixed limits (hooks/limits.py)

ALERT_HEAD = "Judge call failed"  # the shared lead of the alert (decision_watch.JUDGE_ALERT_HEAD); a literal here, so a change shows
OUTCOMES = ("timeout", "error")  # the two failure codes, the words log_judge_call writes for them
LOCAL_TIME = "hooks/local_time.py"  # the prompt-time hook: its failure object also carries the held output, in additionalContext

TELL_OWNER = "The owner asked to be told of this in the reply to him."  # the ask in the context line; a literal, so a change shows
# The hook event each row's object names. A row absent here must be in NO_CONTEXT.
ROW_EVENTS = {"handoff": "PreToolUse", "spawn": "PreToolUse", "question": "PreToolUse", "prose": "PreToolUse",
              "sendmessage": "PreToolUse", "sendmessage_join": "PreToolUse", "reply": "Stop", "feedback": "Stop",
              "report": "Stop", "model_ask": "UserPromptSubmit", "override_ask": "UserPromptSubmit",
              "odd_model": "UserPromptSubmit", "odd_scope": "UserPromptSubmit"}
NO_CONTEXT = {"decision_watch": "no hook row or mod runs the decision watch, so its main() gets no context wiring"}

ENTRY_DEFS = ("invoke_model", "_run_model")  # decision_watch's two model entries: the public call and the process call
SCAN_DIRS = ("hooks", "lint")  # the folders whose .py files the coverage scan reads
HOME = "hooks/decision_watch.py"  # the one home of the model entries: its own defs are the entries, not callers of them
HOME_STEM = "decision_watch"  # the module name an import of HOME uses


def _stem(rel):
    return os.path.basename(rel)[:-3]


def _ref(node):
    """What a node refers to, as ('name', id) or ('attr', object name, attribute), or None. getattr(obj, "x") with a literal
    x is an attribute reference too: the string is in code, not in a comment or a docstring, and it names the attribute."""
    if isinstance(node, ast.Name):
        return ("name", node.id)
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return ("attr", node.value.id, node.attr)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) > 1
            and isinstance(node.args[0], ast.Name) and isinstance(node.args[1], ast.Constant)
            and isinstance(node.args[1].value, str)):
        return ("attr", node.args[0].id, node.args[1].value)
    return None


class ScannedModule:
    """One scanned module: its top-level functions, and what its imports bind to a function of another scanned module."""

    def __init__(self, rel, tree, known):
        self.rel, self.tree, self.stem = rel, tree, _stem(rel)
        self.tops = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        self.modules = {}  # local name -> the stem of a scanned module it names: import X, import X as Y, from P import X
        self.names = {}  # local name -> (stem, name) of a function that a from-import binds
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    stem = alias.name.split(".")[-1]
                    if stem in known:
                        self.modules[alias.asname or stem] = stem
            elif isinstance(node, ast.ImportFrom):
                stem = (node.module or "").split(".")[-1]
                for alias in node.names:
                    if alias.name in known:
                        self.modules[alias.asname or alias.name] = alias.name
                    elif stem in known:
                        self.names[alias.asname or alias.name] = (stem, alias.name)

    def resolve(self, ref):
        """(stem, name) of the scanned function that `ref` names, or None when this module does not bind it to one."""
        if ref is None:
            return None
        if ref[0] == "name":
            return (self.stem, ref[1]) if ref[1] in self.tops else self.names.get(ref[1])
        stem = self.modules.get(ref[1])
        return (stem, ref[2]) if stem else None


def scanned_files():
    for folder in SCAN_DIRS:
        for dirpath, dirnames, filenames in os.walk(os.path.join(REPO, folder)):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for name in sorted(filenames):
                if name.endswith(".py") and not name.startswith("test_"):
                    yield os.path.join(dirpath, name)


@functools.lru_cache(maxsize=None)
def scanned_modules():
    """Every scanned module, parsed once for the file: a tuple of ScannedModule in path order."""
    trees = {}
    for path in scanned_files():
        with open(path, encoding="utf-8") as handle:
            trees[os.path.relpath(path, REPO).replace(os.sep, "/")] = ast.parse(handle.read(), filename=path)
    known = {_stem(rel) for rel in trees}
    return tuple(ScannedModule(rel, tree, known) for rel, tree in sorted(trees.items()))


@functools.lru_cache(maxsize=None)
def model_reach():
    """The (stem, name) of each function that reaches a model entry: decision_watch's two, and each top-level function of a
    scanned module whose body refers to one already in the set, by a fixed point across the modules. `main` is no link: a
    hook's own main is the hook, not a model entry. A reference counts only where ScannedModule.resolve binds it, so a hook
    that calls override.grant_override_ask is a caller through override.py, whichever module the hook is in."""
    edges = {}
    for mod in scanned_modules():
        for node in mod.tree.body:
            if isinstance(node, ast.FunctionDef) and node.name != "main":
                edges[(mod.stem, node.name)] = {mod.resolve(_ref(sub)) for sub in ast.walk(node)} - {None}
    reach = {(HOME_STEM, name) for name in ENTRY_DEFS}
    grew = True
    while grew:
        grew = False
        for key, targets in edges.items():
            if key not in reach and targets & reach:
                reach.add(key)
                grew = True
    return frozenset(reach)


def _module_lines(mod, reach):
    """The sorted lines of `mod` that refer to a model entry: a reference that resolves into `reach`, or one that resolves to
    no scanned function and carries an entry's name. A def named like an entry counts in every module but HOME, where the
    entries are defined; the entry defs and their bodies are skipped there."""
    skip = set()
    if mod.rel == HOME:
        for node in ast.walk(mod.tree):
            if isinstance(node, ast.FunctionDef) and node.name in ENTRY_DEFS:
                skip.update(id(sub) for sub in ast.walk(node))
    lines = []
    for node in ast.walk(mod.tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.FunctionDef):
            if node.name in ENTRY_DEFS and mod.rel != HOME:
                lines.append(node.lineno)
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                target = mod.names.get(alias.asname or alias.name)
                if (target in reach) if target else (alias.name in ENTRY_DEFS):
                    lines.append(node.lineno)
        else:
            ref = _ref(node)
            if ref is None:
                continue
            target = mod.resolve(ref)
            if (target in reach) if target else (ref[-1] in ENTRY_DEFS):
                lines.append(node.lineno)
    return sorted(set(lines))


def model_callers():
    """{repo path: first line} of each scanned module that refers to a model entry (see _module_lines)."""
    callers = {}
    for mod in scanned_modules():
        lines = _module_lines(mod, model_reach())
        if lines:
            callers[mod.rel] = lines[0]
    return callers


def model_callers_of_source(source, rel="hooks/judge_under_test.py"):
    """The sorted lines of a module with this source, at repo path `rel`, that refer to a model entry."""
    known = {_stem(mod.rel) for mod in scanned_modules()}
    return _module_lines(ScannedModule(rel, ast.parse(source), known), model_reach())


# ----------------------------------------------------------------- Part A: the rows, one per judge point

class Row:
    """One judge point. `module` is its hook or lint file. `argv` and `stdin` run it. `judge` is the name the alert
    gives. `outcome` is the failure code its alert names. `fail_closed` rows must still refuse. `control_answer` is the
    model's reply that passes the call, for the control case. `extra_env` and `setup` shape the case. `run` is the script
    the case runs when it is not `module`: a judge that a hook reaches runs through that hook."""

    def __init__(self, name, module, judge, stdin, outcome="timeout", fail_closed=False, control_answer='{"ok": true}',
                 argv=(), modes=("timeout", "error"), extra_env=None, setup=None, run=None):
        self.name, self.module, self.judge, self.stdin = name, module, judge, stdin
        self.outcome, self.fail_closed, self.control_answer = outcome, fail_closed, control_answer
        self.argv, self.modes, self.extra_env = tuple(argv), tuple(modes), dict(extra_env or {})
        self.setup = setup  # called with the case folder before the hook runs: fixtures that need a repo or a file
        self.run = run


# ----------------------------------------------------------------- the case harness (Part A)

RUN = []  # [this run's folder], set once by setUpModule


def setUpModule():
    RUN[:] = [_test_temp.run_folder()]


CASE_COUNT = [0]


def new_case(row):
    """A case folder under the run folder: its config, temp, stub, record and cwd. Nothing here is the real ~/.claude."""
    CASE_COUNT[0] += 1
    base = os.path.join(RUN[0], "case-%03d-%s" % (CASE_COUNT[0], row.name))
    case = {"base": base, "config": os.path.join(base, "config"), "tmp": os.path.join(base, "tmp"),
            "stub": os.path.join(base, "stub"), "cwd": os.path.join(base, "cwd"), "record": os.path.join(base, "calls.jsonl")}
    for key in ("config", "tmp", "stub", "cwd"):
        os.makedirs(case[key], exist_ok=True)
    with open(os.path.join(case["stub"], "sitecustomize.py"), "w", encoding="utf-8") as handle:
        handle.write(STUB_SITE)
    return case


STUB_SITE = r'''
import json, os, subprocess, threading
_real_run = subprocess.run
CALLED = threading.Event()  # set when the stub's model call starts, before any wait in it
JOINED = threading.Event()  # set when the hook starts a join that outlasts the call
LIMIT = []  # [the call's own timeout]


def _is_claude(argv):
    # The model call's own flags, not the program's name: the program may resolve to a full path, or to none.
    return isinstance(argv, (list, tuple)) and "-p" in argv and "--output-format" in argv


ANSWERS = json.loads(os.environ.get("JFA_ANSWERS") or "[]")  # one answer per model call, in call order; empty: JFA_ANSWER for all


def _answer():
    if not ANSWERS:
        return os.environ["JFA_ANSWER"]
    return ANSWERS.pop(0) if len(ANSWERS) > 1 else ANSWERS[0]


def _fake_run(argv, **kwargs):
    if not _is_claude(argv):
        return _real_run(argv, **kwargs)
    prompt = kwargs.get("input") or b""
    prompt = prompt.decode("utf-8", "replace") if isinstance(prompt, bytes) else str(prompt)
    with open(os.environ["JFA_RECORD"], "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"argv": list(argv), "prompt": prompt}) + "\n")
    LIMIT[:] = [kwargs.get("timeout")]
    CALLED.set()
    mode = os.environ.get("JFA_MODE", "answer")
    if mode == "timeout":
        raise subprocess.TimeoutExpired(argv, kwargs.get("timeout"))
    if mode == "error":
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="stub model failure")
    if mode == "block":
        JOINED.wait()  # ends at the call's own limit, once the hook waits for it; a hook that gives up first never gets here
        if kwargs.get("timeout") is None:
            threading.Event().wait()  # a call with no limit never returns
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
    envelope = dict(json.loads(os.environ.get("JFA_DURATIONS") or "{}"), result=_answer())
    return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(envelope), stderr="")


subprocess.run = _fake_run
if os.environ.get("JFA_MODE") == "block":
    # A join with no limit, or one longer than the call's, lasts until the call ends. A shorter join gives up at once,
    # as it would before the call ends. It is judged only after the call has started, so the case is not a race.
    _real_join = threading.Thread.join

    def _ordered_join(self, timeout=None):
        if timeout is not None:
            CALLED.wait(20)
            if not LIMIT or LIMIT[0] is None or timeout <= LIMIT[0]:
                return None
        JOINED.set()
        return _real_join(self, timeout)

    threading.Thread.join = _ordered_join
'''


def run_case(row, mode, answer, answers=()):
    """Run the row's hook once with the model stubbed to `mode`. Returns (exit code, stdout, stderr, model calls). `answers`,
    when given, is the reply to each model call in turn (the stub's ANSWERS); `answer` serves every call without it."""
    case = new_case(row)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "JFA_", "CJ_", "GH_"))}
    env.update({"CLAUDE_CONFIG_DIR": case["config"], "PYTHONPATH": case["stub"], "TMPDIR": case["tmp"],
                "TMP": case["tmp"], "TEMP": case["tmp"], "JFA_MODE": mode, "JFA_RECORD": case["record"],
                "JFA_ANSWER": answer, "JFA_ANSWERS": json.dumps(list(answers)),
                "JFA_DURATIONS": json.dumps({"duration_ms": 1, "duration_api_ms": 1})})
    env.update(row.extra_env)
    if row.setup:
        row.setup(case)  # first: a fixture can name its repo, session or control answer, which the stdin and the stub then carry
    env["JFA_ANSWER"] = case.get("answer_override", answer)
    stdin = row.stdin(case) if callable(row.stdin) else row.stdin
    proc = subprocess.run([sys.executable, os.path.join(REPO, row.run or row.module)] + list(row.argv),
                          input=stdin.encode("utf-8"), capture_output=True, env=env, cwd=case["cwd"], timeout=60)
    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace") + ("\n[fixture] " + case["setup_error"] if case.get("setup_error") else "")
    calls = []
    if os.path.exists(case["record"]):
        with open(case["record"], encoding="utf-8") as handle:
            calls = [json.loads(line) for line in handle if line.strip()]
    return proc.returncode, stdout, stderr, calls


def one_object(stdout):
    """(object, '') when stdout is one line holding one JSON object, else (None, why). Never raises."""
    lines = [line for line in stdout.splitlines() if line.strip()]
    if len(lines) != 1:
        return None, "stdout has %d lines, not one" % len(lines)
    try:
        value = json.loads(lines[0])
    except ValueError as exc:
        return None, "stdout is not JSON (%s)" % exc
    if not isinstance(value, dict):
        return None, "stdout is JSON but not an object"
    return value, ""


def refusal_of(obj):
    """'deny' or 'block' when the object refuses: a PreToolUse deny, or a Stop block. Anything else is no refusal."""
    if obj.get("decision") == "block":
        return "deny"
    return (obj.get("hookSpecificOutput") or {}).get("permissionDecision")


def check_failure_alert(test, row, mode, stdout, stderr, calls):
    """The shared assertions for a failing judge: it reached the model, stdout is one object, the object's systemMessage
    holds ALERT_HEAD, the outcome word and the judge's name; a fail-closed judge still refuses in the same object."""
    test.assertTrue(calls, "the %s case never reached the model call (the row's input does not reach the judge); "
                    "stdout: %r; stderr: %s" % (row.name, stdout[-200:], stderr[-300:]))
    obj, why = one_object(stdout)
    test.assertIsNotNone(obj, "%s: stdout must be one JSON object with the alert (%s); stderr: %s" % (row.name, why, stderr[-300:]))
    message = obj.get("systemMessage")
    test.assertIsInstance(message, str, "%s: the object has no systemMessage field, so no alert reaches the session" % row.name)
    test.assertIn(ALERT_HEAD, message, "%s: systemMessage lacks the shared alert head" % row.name)
    test.assertIn(row.judge, message, "%s: systemMessage does not name the judge %r" % (row.name, row.judge))
    # The alert names the judge and its outcome as one pair ("agent spawn judge error"). A bare word proves nothing: the
    # alert's own sentence reads "a judge timeout or error", so both words are in every alert.
    outcome = "error" if mode == "error" else row.outcome
    test.assertIn("%s %s" % (row.judge, outcome), message,
                  "%s: systemMessage does not name %r with the outcome %r (%s mode)" % (row.name, row.judge, outcome, mode))
    if row.name not in NO_CONTEXT:
        check_context(test, row, obj, message)
    if row.run == LOCAL_TIME:
        # The prompt-time hook's object holds the held output as additionalContext, beside the alert. A systemMessage check never reads it.
        test.assertIn("Local time:", (obj.get("hookSpecificOutput") or {}).get("additionalContext") or "",
                      "%s: hookSpecificOutput.additionalContext lacks the Local time line" % row.name)
    if row.fail_closed:
        test.assertEqual(refusal_of(obj), "deny", "%s: a fail-closed judge must still refuse, in the same object" % row.name)
    else:
        test.assertNotEqual(refusal_of(obj), "deny", "%s: a fail-open judge must not refuse" % row.name)


def check_context(test, row, obj, message):
    """The object tells Claude: its hookSpecificOutput names the row's event, and additionalContext leads with the same
    failure list the systemMessage holds (judge, outcome, cause), then asks Claude to tell the owner."""
    test.assertIn(row.name, ROW_EVENTS, "%s: name the row's event in ROW_EVENTS, or its reason in NO_CONTEXT" % row.name)
    hook_out = obj.get("hookSpecificOutput") or {}
    test.assertEqual(hook_out.get("hookEventName"), ROW_EVENTS[row.name],
                     "%s: hookSpecificOutput must name the row's hook event" % row.name)
    context = hook_out.get("additionalContext") or ""
    failures = message[message.index(ALERT_HEAD):].split(". A judge timeout or error")[0]
    test.assertTrue(context.startswith(failures), "%s: additionalContext must lead with %r; it is %r"
                    % (row.name, failures, context[:300]))
    # One line: hooks/test_feedback_inbox.py ran_central drops the first line of additionalContext.
    test.assertIn(TELL_OWNER, context.split("\n")[0], "%s: the first line does not ask Claude to tell the owner" % row.name)


def check_control(test, row, stdout, stderr, calls):
    """A judge that answers gets no alert: the model was called, and no systemMessage carries the alert head."""
    test.assertTrue(calls, "the %s control never reached the model call (the row's input does not reach the judge); "
                    "stdout: %r; stderr: %s" % (row.name, stdout[-200:], stderr[-300:]))
    obj, _ = one_object(stdout) if stdout.strip() else ({}, "")
    message = obj.get("systemMessage") if isinstance(obj, dict) else None
    test.assertFalse(isinstance(message, str) and ALERT_HEAD in message,
                     "%s: an answered judge must not raise the alert (systemMessage %r)" % (row.name, message))
    hook_out = (obj.get("hookSpecificOutput") if isinstance(obj, dict) else None) or {}
    test.assertNotIn(ALERT_HEAD, hook_out.get("additionalContext") or "",
                     "%s: an answered judge must not tell Claude of a failure" % row.name)


class RowTests(unittest.TestCase):
    """Part A: one timeout case, one error case and one control case per row, generated from ROWS below."""


def _failure_test(row, mode):
    def test(self):
        code, stdout, stderr, calls = run_case(row, mode, "")
        self.assertEqual(code, 0, "%s: the hook must exit 0 (stderr: %s)" % (row.name, stderr[-300:]))
        check_failure_alert(self, row, mode, stdout, stderr, calls)
    return test


def _control_test(row):
    def test(self):
        _code, stdout, stderr, calls = run_case(row, "answer", row.control_answer)
        check_control(self, row, stdout, stderr, calls)
    return test


def _install_row_tests():
    for row in ROWS:
        for mode in row.modes:
            setattr(RowTests, "test_%s_alert_%s" % (row.name, mode), _failure_test(row, mode))
        setattr(RowTests, "test_%s_control" % row.name, _control_test(row))


# ----------------------------------------------------------------- Part B: the coverage scan

class CoverageTests(unittest.TestCase):
    def test_scanner_counts_a_real_call_and_an_alias(self):
        self.assertEqual(model_callers_of_source("from decision_watch import invoke_model as home\nanswer = home(p)\n"), [1, 2],
                         "the import and the call through its alias must count")
        self.assertEqual(model_callers_of_source("x = decision_watch.invoke_model(p)\n"), [1],
                         "an attribute call must count")
        self.assertEqual(model_callers_of_source("model_call = invoke_model\n"), [1],
                         "a bound reference that is not yet called must count")
        self.assertEqual(model_callers_of_source('import decision_watch as dw\nmodel = getattr(dw, "invoke_model")\n'), [2],
                         "getattr with a literal entry name is a reference: the string names the attribute")
        self.assertEqual(model_callers_of_source("import override\nanswer = override.grant_override_ask(s, p, at)\n"), [2],
                         "a call to a function that reaches the model in another module is a call of a model entry")
        self.assertEqual(model_callers_of_source("from override import grant_override_ask\n"), [1],
                         "an import of a function that reaches the model is a reference to it")

    def test_scanner_ignores_a_call_in_a_string_or_a_comment(self):
        self.assertEqual(model_callers_of_source('S = "decision_watch.invoke_model(p)"\n'), [],
                         "a call spelled inside a string is not a call")
        self.assertEqual(model_callers_of_source("# invoke_model(p) and don't call it\n"), [],
                         "a call in a comment, with a lone quote beside it, is not a call")
        self.assertEqual(model_callers_of_source('DOC = """\nlines\ninvoke_model(p)\n"""\n'), [],
                         "a call inside a multi-line string is not a call")
        self.assertEqual(model_callers_of_source("# comment opener / inside a string: \"#\"\n"), [],
                         "a comment opener inside a string opens no comment, and holds no call")

    def test_scanner_skips_the_entry_definition_itself(self):
        self.assertEqual(model_callers_of_source("def invoke_model(p):\n    return _run_model(p)\n", rel=HOME), [],
                         "an entry's own def in its home is the entry, not a caller of it")
        self.assertEqual(model_callers_of_source("def invoke_model(p):\n    return p\n", rel="hooks/wrapper.py"), [1],
                         "a def named like an entry in another module is a caller: a wrapper with that name must not slip")

    def test_every_model_caller_has_a_row(self):
        callers = model_callers()
        missing = unlisted(callers)
        self.assertFalse(missing, "module(s) call a model entry with no row and no named exemption (EXEMPT): %s"
                         % ", ".join("%s (line %d)" % (path, callers[path]) for path in missing))

    def test_a_new_caller_with_no_row_fails_beside_the_exemptions(self):
        self.assertEqual(unlisted({"hooks/new_judge.py": 3, "hooks/override.py": 1, "hooks/guard_handoff.py": 9}),
                         ["hooks/new_judge.py"], "only a module with neither a row nor an exemption may fail")

    def test_every_exemption_names_a_reason(self):
        blank = sorted(path for path, reason in EXEMPT.items() if not reason.strip())
        self.assertFalse(blank, "exemption(s) with no reason: %s" % ", ".join(blank))

    def test_every_exemption_still_calls_a_model_entry(self):
        stale = sorted(set(EXEMPT) - set(model_callers()))
        self.assertFalse(stale, "exempt module(s) no longer call a model entry: %s" % ", ".join(stale))

    def test_every_row_module_is_a_model_caller(self):
        callers = model_callers()
        stale = sorted(ROW_MODULES - set(callers))
        self.assertFalse(stale, "row module(s) no longer call a model entry: %s" % ", ".join(stale))


# ----------------------------------------------------------------- Part C: the tree flag

class TreeTests(unittest.TestCase):
    def test_run_model_passes_tree_true_to_the_process_start(self):
        seen = {}

        def fake_run(argv, **kwargs):
            seen.update(kwargs)
            return subprocess.CompletedProcess(argv, 0, stdout='{"result": "{\\"verdict\\": \\"ALLOW\\"}"}', stderr="")

        # The isolation folder is the test's own, so no real token or credential file is read. No process starts: run is faked.
        root = os.path.join(RUN[0], "tree-isolation")
        os.makedirs(root, exist_ok=True)
        isolation = mock.patch.object(DW, "_judge_isolation", return_value=(root, {}))
        with isolation, mock.patch.object(DW._nowindow, "run", fake_run):
            DW._run_model("probe", "haiku", 5, DW.VERDICT_SHAPE, None)
        self.assertIs(seen.get("tree"), True,
                      "decision_watch._run_model must pass tree=True to _nowindow.run (it passed %r)" % seen.get("tree", "<absent>"))


# ----------------------------------------------------------------- the rows: one per judge point

SESSION = "jfa-session-0001"


def _json_line(value):
    return json.dumps(value)


def _session_payload(tool_name, tool_input, event="PreToolUse", session=SESSION):
    return _json_line({"hook_event_name": event, "session_id": session, "tool_name": tool_name, "tool_input": tool_input})

SPAWN_INPUT = _session_payload("Agent", {"subagent_type": "Explore", "description": "check",
                                          "prompt": "Audit the module. The brief names no page.", "model": "haiku"})

PROSE_INPUT = _session_payload("Edit", {"file_path": "docs/decisions/judge-fail-alert-probe.md",
                                         "old_string": "old line", "new_string": "new line"})

SEND_INPUT = _session_payload("SendMessage", {"to": "jfa-peer-lane",
                                               "message": "Status: the step is done, no change for you."})


def _question_stdin(case):
    """An AskUserQuestion box that passes the code check, so the question judge is the call that runs."""
    import test_call_judge as tcj  # the one box builder (hooks/test_call_judge.py good_box)
    return tcj.question_input(session=SESSION, box=tcj.good_box(), cwd=case["cwd"])


T_HUMAN = "2026-12-16T10:00:00.000Z"


def _transcript(case, records):
    path = os.path.join(case["base"], "transcript.jsonl")
    with open(path, "w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
    return path


def _human(text):
    return {"type": "user", "timestamp": T_HUMAN, "message": {"role": "user", "content": [{"type": "text", "text": text}]}}


def _assistant(text):
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


def _stop_stdin(case, reply, transcript_records=None):
    records = transcript_records if transcript_records is not None else [_human("update the readme"), _assistant(reply)]
    path = _transcript(case, records)
    return _json_line({"hook_event_name": "Stop", "session_id": SESSION, "stop_hook_active": False,
                       "transcript_path": path, "cwd": case["cwd"], "last_assistant_message": reply})


def _decision_stdin(case):
    """A Stop with a protected change this turn: a committed decision record, deleted in the working tree."""
    repo = os.path.join(case["base"], "repo")
    os.makedirs(os.path.join(repo, "decisions"), exist_ok=True)
    git = ["git", "-C", repo, "-c", "user.email=t@example.com", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "-C", repo, "init", "-q"], check=True, capture_output=True)
    rule = os.path.join(repo, "decisions", "some-other-rule.md")
    with open(rule, "w", encoding="utf-8") as handle:
        handle.write("# A rule\n\nAlways check X.\n")
    subprocess.run(git + ["add", "-A"], check=True, capture_output=True)
    subprocess.run(git + ["commit", "-q", "-m", "init"], check=True, capture_output=True,
                   env=dict(os.environ, GIT_AUTHOR_DATE="2020-01-01T00:00:00Z", GIT_COMMITTER_DATE="2020-01-01T00:00:00Z"))
    os.remove(rule)
    path = _transcript(case, [_human("please fix the typo in the readme"),
                              _assistant("Removed the stale rule doc too while I was in there.")])
    return _json_line({"hook_event_name": "Stop", "session_id": SESSION, "stop_hook_active": False,
                       "transcript_path": path, "cwd": repo})


# The feedback guard's fixture is test_feedback_inbox's own: a rolled-out repo with a roadmap step on its record ref, and an
# inbox holding one new item. The builders run in a child process, so this file never imports that module (its import
# patches decision_watch). The child prints the repo's path and the session id as one JSON line.
FEEDBACK_SETUP = r'''
import json, shutil, sys
sys.path.insert(0, sys.argv[1])
import test_feedback_inbox as T
repo = T.repeat_repo("judge-alert-feedback", step=True)
T.write_inbox(sys.argv[2], T.NEW_SID, [(T.EARLY_HEADER, T.MSG_ONE, [T.ITEM_LINE])])
shutil.move(repo, sys.argv[3])  # this process's test-temp folder is removed at its exit: the repo must outlive it
print(json.dumps({"repo": sys.argv[3], "sid": T.NEW_SID, "turns": T.turns_rel(T.NEW_SID)}))
'''


def _feedback_setup(case):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "JFA_", "CJ_", "GH_", "FG_"))}
    env.update({"TMPDIR": case["tmp"], "TMP": case["tmp"], "TEMP": case["tmp"], "CLAUDE_CONFIG_DIR": case["config"]})
    repo = os.path.join(case["base"], "repo")
    proc = subprocess.run([sys.executable, "-c", FEEDBACK_SETUP, HERE, case["config"], repo], capture_output=True, env=env,
                          timeout=120)
    try:
        fixture = json.loads(proc.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
    except (IndexError, ValueError):
        fixture = {}  # no fixture: the case's hook gets no stop, and the row's reach check names it
        case["setup_error"] = proc.stderr.decode("utf-8", "replace")[-300:]
    case["repo"], case["sid"] = fixture.get("repo", case["cwd"]), fixture.get("sid", SESSION)
    case["turns"] = fixture.get("turns", "")


def _feedback_stdin(case):
    return _json_line({"hook_event_name": "Stop", "session_id": case["sid"], "stop_hook_active": False, "cwd": case["repo"]})


def _feedback_stdin_active(case):
    return _json_line(dict(json.loads(_feedback_stdin(case)), stop_hook_active=True))


def _feedback_unwritable_setup(case):
    """The feedback fixture with a folder at the turn-state file's path, so the Stop's state write fails."""
    _feedback_setup(case)
    if case["turns"]:
        os.makedirs(os.path.join(case["config"], case["turns"]))


def _report_stdin(case):
    """A Stop whose reply asks the owner a question under Input Needed: the past-ruling check is the call that runs."""
    reply = ("Shipped the readme fix.\n\nInput Needed:\n1. Which wording should the readme use?\n"
             "   Options: (a) the short form (b) the long form. Recommended: (a).")
    return _stop_stdin(case, reply)


# The handoff lost-ask judge is reached through hooks/guard.py, a Write to the session's handoff that removes one line. Its
# builders are the handoff tests' own: a six-section handoff (test_handoff_wave2.cut_flight) with the keep and ask lines
# (test_precompact_handoff). The child process prints the before and after texts and the number of the removed line,
# which the model's answer must name. The child keeps the two test modules out of this process.
HANDOFF_SID = "5b1d7e90-0000-4000-8000-0000000c0d44"
HANDOFF_SETUP = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import swlshiv_precompaction as P
import test_handoff_wave2 as T
import test_precompact_handoff as Q
before = T.cut_flight([Q.KEEP_LINE, Q.ASK_LINE])
after = T.cut_flight([Q.KEEP_LINE])
print(json.dumps({"before": before, "after": after, "line": P.removed_numbered(before, after)[0][0]}))
'''


def _handoff_setup(case):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "JFA_", "CJ_", "GH_", "FG_"))}
    env.update({"TMPDIR": case["tmp"], "TMP": case["tmp"], "TEMP": case["tmp"], "CLAUDE_CONFIG_DIR": case["config"]})
    proc = subprocess.run([sys.executable, "-c", HANDOFF_SETUP, HERE], capture_output=True, env=env, timeout=120)
    try:
        fixture = json.loads(proc.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
    except (IndexError, ValueError):
        fixture = {}  # no fixture: the handoff is missing and the row's reach check names it
        case["setup_error"] = proc.stderr.decode("utf-8", "replace")[-300:]
    path = os.path.join(case["config"], "handoffs", HANDOFF_SID + ".md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(fixture.get("before", ""))
    case["handoff_path"], case["handoff_after"] = path, fixture.get("after", "")
    line = fixture.get("line", 1)
    case["answer_override"] = json.dumps({"verdicts": [{"line": line, "verdict": "kept"}]})  # the control's reply: the write passes


def _handoff_stdin(case):
    tool_input = {"file_path": case["handoff_path"], "content": case["handoff_after"]}
    return _json_line({"hook_event_name": "PreToolUse", "session_id": HANDOFF_SID, "tool_name": "Write",
                       "tool_input": tool_input, "cwd": case["cwd"]})


LOCAL_SESSION = "jfa-local-session-0001"  # the session a prompt-time ask writes its held model or override under
MODEL_ASK_PROMPT = "use opus for the reviewers"  # the plain model ask: one Haiku judge call, the model named in the words
OVERRIDE_ASK_PROMPT = "yes override that"  # the plain override ask: one Haiku judge call, no model word


def _prompt_stdin(prompt):
    """A UserPromptSubmit payload that carries the owner's typed prompt and no `source` key, so the prompt is his own turn."""
    def stdin(case):
        return _json_line({"hook_event_name": "UserPromptSubmit", "session_id": LOCAL_SESSION, "prompt": prompt,
                           "cwd": case["cwd"]})
    return stdin


ROWS = [
    Row("handoff", "hooks/guard_handoff.py", "lost-ask judge", _handoff_stdin, outcome="timeout", fail_closed=False,
        setup=_handoff_setup, run="hooks/guard.py"),
    Row("spawn", "hooks/call_judge.py", "agent spawn judge", SPAWN_INPUT, outcome="timeout", fail_closed=False),
    Row("question", "hooks/call_judge.py", "question reviewer", _question_stdin, outcome="timeout", fail_closed=True),
    Row("prose", "hooks/prose_judge.py", "prose judge", PROSE_INPUT, outcome="timeout", fail_closed=False),
    Row("sendmessage", "hooks/sendmessage_state.py", "sendmessage wording judge", SEND_INPUT, outcome="timeout",
        fail_closed=False),
    Row("sendmessage_join", "hooks/sendmessage_state.py", "sendmessage wording judge", SEND_INPUT, outcome="timeout",
        fail_closed=False, modes=("block",)),
    Row("reply", "hooks/reply_judge.py", "reply judge",
        lambda case: _stop_stdin(case, "Done. The readme now names the short form."), outcome="timeout", fail_closed=False),
    Row("decision_watch", "hooks/decision_watch.py", "decision watch", _decision_stdin, outcome="timeout",
        fail_closed=False, control_answer='{"verdict": "ALLOW"}'),
    Row("feedback", "hooks/feedback_guard.py", "feedback guard", _feedback_stdin, outcome="timeout", fail_closed=False,
        control_answer='{"repeats": []}', setup=_feedback_setup),
    Row("report", "lint/report_guard.py", "report guard past-ruling check", _report_stdin, outcome="timeout",
        fail_closed=True),
    # The two prompt-time asks run in hooks/local_time.py, a UserPromptSubmit hook, and reach their judge through override.py.
    Row("model_ask", "hooks/override.py", "local_time", _prompt_stdin(MODEL_ASK_PROMPT), outcome="timeout", fail_closed=False,
        control_answer='{"ok": true, "model": "opus"}', extra_env={"MAILBOX_REPO": ""}, run=LOCAL_TIME),
    Row("override_ask", "hooks/override.py", "local_time", _prompt_stdin(OVERRIDE_ASK_PROMPT), outcome="timeout",
        fail_closed=False, control_answer='{"ok": false}', extra_env={"MAILBOX_REPO": ""}, run=LOCAL_TIME),
]

ROW_MODULES = {row.module for row in ROWS} | {row.run for row in ROWS if row.run}  # a row's run script is covered by its row too

# A model-calling module with no row is named here, with its reason. Each reason is the owner's pick through the
# coordinator, which wants no gaps for hook judges: a judge that no hook reaches, or that prints no hook stdout, has no
# alert to carry. Any other module that calls a model entry and has no row fails the coverage scan.
EXEMPT = {
    "lint/prove_route_judge.py": "an on-demand script, not a hook: it prints its failure to its own reader, the person who "
                                 "ran it, and no hook stdout carries an alert",
}


def unlisted(callers, rows=ROW_MODULES, exempt=EXEMPT):
    """The model-calling modules that have neither a row nor a named exemption, sorted."""
    return sorted(set(callers) - set(rows) - set(exempt))

_install_row_tests()


# ----------------------------------------------------------------- Part D: an odd answer to a prompt-time ask alerts

# A prompt-time judge answer that its reader cannot take is a judge failure: the alert names it as `local_time error`.
OPUS_ANSWER = '{"ok": true, "model": "opus"}'  # the model ask's valid first answer, for the scope case
UNKNOWN_MODEL_ANSWER = '{"ok": true, "model": "banana"}'  # a model word that MODEL_FAMILIES does not hold
UNNAMED_FAMILY_ANSWER = '{"ok": true, "model": "sonnet"}'  # a valid family that "use opus for the reviewers" does not name
EARLIER_PROMPT = "the builders should do the refactor next"  # the owner's earlier typed prompt: the scope read's context
OPUS_NO_ROLE_PROMPT = "use opus"  # a plain model ask that names no role, so the scope read runs
VALID_ROLES_ANSWER = '{"ok": true, "roles": ["builders"]}'  # the scope read's valid answer: the control
ODD_ROLES_ANSWER = '{"ok": true, "roles": [7]}'  # a roles list that holds a non-string


def _scope_setup(case):
    """A transcript with the owner's earlier typed prompt, the context the scope read takes (override._context_prompts)."""
    path = os.path.join(case["base"], "transcript.jsonl")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"type": "user", "message": {"role": "user", "content": EARLIER_PROMPT}}) + "\n")
    case["transcript"] = path


def _scope_stdin(case):
    return _json_line({"hook_event_name": "UserPromptSubmit", "session_id": LOCAL_SESSION, "prompt": OPUS_NO_ROLE_PROMPT,
                       "cwd": case["cwd"], "transcript_path": case["transcript"]})


ODD_MODEL = Row("odd_model", "hooks/override.py", "local_time", _prompt_stdin(MODEL_ASK_PROMPT), outcome="timeout",
                fail_closed=False, extra_env={"MAILBOX_REPO": ""}, run=LOCAL_TIME)
ODD_SCOPE = Row("odd_scope", "hooks/override.py", "local_time", _scope_stdin, outcome="timeout", fail_closed=False,
                extra_env={"MAILBOX_REPO": ""}, setup=_scope_setup, run=LOCAL_TIME)


class OddAnswerTests(unittest.TestCase):
    """Part D: an answer the prompt-time reader cannot take alerts as `local_time error`. The scope case runs its valid
    roles answer first, as the control, and the odd roles answer second."""

    def test_model_ask_unknown_model_alerts(self):
        code, stdout, stderr, calls = run_case(ODD_MODEL, "answer", UNKNOWN_MODEL_ANSWER)
        self.assertEqual(code, 0, "the hook must exit 0 (stderr: %s)" % stderr[-300:])
        check_failure_alert(self, ODD_MODEL, "error", stdout, stderr, calls)

    def test_model_ask_unnamed_family_alerts(self):
        code, stdout, stderr, calls = run_case(ODD_MODEL, "answer", UNNAMED_FAMILY_ANSWER)
        self.assertEqual(code, 0, "the hook must exit 0 (stderr: %s)" % stderr[-300:])
        check_failure_alert(self, ODD_MODEL, "error", stdout, stderr, calls)

    def test_scope_read_odd_roles_alerts(self):
        _code, stdout, stderr, calls = run_case(ODD_SCOPE, "answer", OPUS_ANSWER, answers=(OPUS_ANSWER, VALID_ROLES_ANSWER))
        check_control(self, ODD_SCOPE, stdout, stderr, calls)
        code, stdout, stderr, calls = run_case(ODD_SCOPE, "answer", OPUS_ANSWER, answers=(OPUS_ANSWER, ODD_ROLES_ANSWER))
        self.assertEqual(code, 0, "the hook must exit 0 (stderr: %s)" % stderr[-300:])
        check_failure_alert(self, ODD_SCOPE, "error", stdout, stderr, calls)


# ----------------------------------------------------------------- Part E: what tells Claude, and when it must not

# The event a call with no hookSpecificOutput object takes: the label of its log_as (a tool name means PreToolUse).
LABEL_EVENTS = (("Stop", "Stop"), ("UserPromptSubmit", "UserPromptSubmit"), ("Write", "PreToolUse"))
RECORDED_EVENT = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import decision_watch as DW
DW._run_model = lambda *args: (None, "boom")
DW.invoke_model("probe", row="prose judge", log_as=(sys.argv[2], "jfa-session-0001"))
own = {"hookSpecificOutput": {"hookEventName": "PreToolUse"}}
print(json.dumps([DW.with_judge_alert(None), DW.with_judge_alert(own)]))
'''


class ContextTests(unittest.TestCase):
    """Part E: the merge of the alert into hookSpecificOutput, and the feedback guard's stop on a repeat loop."""

    def merged(self, out, cause="boom"):
        """with_judge_alert(out) in this process, with one noted failure and no event recorded by a model call."""
        with mock.patch.object(DW, "JUDGE_FAILURES", []):
            DW.note_judge_failure("prose judge", "error", cause)
            return DW.with_judge_alert(out) or {}

    def test_context_keeps_the_fields_the_object_holds(self):
        held = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "no",
                "updatedInput": {"a": 1}, "additionalContext": "held hint"}
        got = self.merged({"systemMessage": "kept note", "hookSpecificOutput": dict(held)}).get("hookSpecificOutput") or {}
        context = got.get("additionalContext") or ""
        self.assertTrue(context.startswith("Judge call failed: prose judge error (boom)"),
                        "the judge line must come first in additionalContext: %r" % context)
        self.assertIn("held hint", context, "the additionalContext the object held is lost")
        self.assertEqual(dict(got, additionalContext=None), dict(held, additionalContext=None),
                         "a field of the held hookSpecificOutput changed")
        for out in (None, {"systemMessage": "kept note"}):  # the control: no object event and no recorded one
            got = self.merged(out)
            self.assertEqual(set(got), {"systemMessage"}, "with no event there is no hookSpecificOutput to name: %r" % got)

    def test_cause_over_the_cap_is_dropped_and_the_held_text_stays(self):
        cap = limits.field_cap("additionalContext")
        # Held text that leaves room for the judge line, then held text that already fills the field to its cap.
        for room, fits in ((1000, True), (50, False)):
            held = "h" * (cap - room)
            out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": held}}
            context = (self.merged(out, cause="c" * (cap + 5)).get("hookSpecificOutput") or {}).get("additionalContext") or ""
            self.assertTrue(context.startswith("Judge call failed: prose judge error"), "no judge line first: %r" % context[:80])
            self.assertIn(TELL_OWNER, context.split("\n")[0], "the ask to tell the owner is lost over the cap")
            self.assertIn(held, context, "the held text is lost over the cap")
            if fits:  # held text and line that pass the cap with no cause go out uncut (hook_text.fit)
                self.assertLessEqual(len(context), cap, "additionalContext passes its cap")

    def test_a_model_call_records_its_event_and_the_object_s_own_event_wins(self):
        for label, event in LABEL_EVENTS:
            config = os.path.join(RUN[0], "recorded-%s" % label)
            os.makedirs(config, exist_ok=True)
            proc = subprocess.run([sys.executable, "-c", RECORDED_EVENT, HERE, label], capture_output=True, timeout=60,
                                  env=dict(os.environ, CLAUDE_CONFIG_DIR=config))
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace")[-300:])
            bare, own = json.loads(proc.stdout.decode("utf-8").strip().splitlines()[-1])
            self.assertEqual((bare.get("hookSpecificOutput") or {}).get("hookEventName"), event,
                             "a call labelled %r must name the event %r: %r" % (label, event, bare))
            self.assertEqual((own.get("hookSpecificOutput") or {}).get("hookEventName"), "PreToolUse",
                             "the object's own hookEventName must win over the %r call's: %r" % (label, own))

    def test_report_guard_rewrite_with_no_refusal_alerts_on_screen_only(self):
        def rewrite(*extra):
            def stdin(case):
                hook = json.loads(_report_stdin(case))
                reply = "\n".join((hook["last_assistant_message"],) + extra)
                return _json_line(dict(json.loads(_stop_stdin(case, reply)), stop_hook_active=True))
            return Row("report", "lint/report_guard.py", "report guard past-ruling check", stdin, fail_closed=True)

        # The control: with no `Unvetted:` line the failed check refuses, so the block starts a turn and does tell Claude.
        row = rewrite()
        _code, stdout, stderr, calls = run_case(row, "timeout", "")
        check_failure_alert(self, row, "timeout", stdout, stderr, calls)

        # An `Unvetted:` line leaves no block reason. The failure must still show, and must not start another turn.
        row = rewrite("Unvetted: the past-ruling check could not run")
        code, stdout, stderr, calls = run_case(row, "timeout", "")
        self.assertEqual(code, 0, stderr[-300:])
        self.assertTrue(calls, "the case never reached the model call; stderr: %s" % stderr[-300:])
        self.assertTrue(stdout.strip(), "a failed judge on a rewrite with no block reason printed nothing")
        obj, why = one_object(stdout)
        self.assertIsNotNone(obj, why)
        self.assertIn("%s timeout" % row.judge, obj.get("systemMessage") or "", "systemMessage does not name the failure")
        self.assertIn(ALERT_HEAD, obj.get("systemMessage") or "", "systemMessage lacks the shared alert head")
        self.assertNotIn("additionalContext", obj.get("hookSpecificOutput") or {},
                         "context on a Stop that does not block starts another turn, which loops during an outage")
        self.assertNotIn("decision", obj, "a reply with its Unvetted line must not be blocked")

    def test_feedback_guard_withholds_context_only_when_its_state_write_fails(self):
        saved = Row("feedback", "hooks/feedback_guard.py", "feedback guard", _feedback_stdin_active, setup=_feedback_setup,
                    control_answer='{"repeats": []}')
        code, stdout, stderr, calls = run_case(saved, "timeout", "")
        self.assertEqual(code, 0, stderr[-300:])
        check_failure_alert(self, saved, "timeout", stdout, stderr, calls)  # stop_hook_active true is no reason to withhold
        unsaved = Row("feedback", "hooks/feedback_guard.py", "feedback guard", _feedback_stdin_active,
                      setup=_feedback_unwritable_setup, control_answer='{"repeats": []}')
        code, stdout, stderr, calls = run_case(unsaved, "timeout", "")
        self.assertIn("turn state not saved", stderr, "the case's state write did not fail")
        self.assertTrue(calls, "the failed-write case never reached the model call; stderr: %s" % stderr[-300:])
        obj, why = one_object(stdout)
        self.assertIsNotNone(obj, why)
        self.assertIn(ALERT_HEAD, obj.get("systemMessage") or "", "the screen alert must stay")
        self.assertNotIn(ALERT_HEAD, (obj.get("hookSpecificOutput") or {}).get("additionalContext") or "",
                         "a Stop that could not save its state judges again, so it must not give Claude another turn")


if __name__ == "__main__":
    unittest.main()
