#!/usr/bin/env python3
"""CI check: every rule anchor maps to a mechanism, or an argued `unmechanized`.

RULE_FILES names the files read for anchors: CLAUDE.md, and the output style that holds the
rules for the main session's replies. The anchors of all files form one list, so a slug
used in two files reads as a duplicate.

CLAUDE.md says to turn each rule into a hook or a check, and calls itself "the fallback, not
the enforcement". Nothing measured that statement. This is the measurement. It runs in CI only,
never at Stop: the map does not change turn to turn, so there is nothing to gain from paying
its cost on every reply.

`--base REF` is a second, separate check on where a rule is placed (decision guard-split-by-family), against the merge
base with REF. hooks/guard.py gains no rule id, and every rule id in it is a string literal (the `code, why` table
excepted). A rule id a hooks/guard_<family>.py gains has a line in the `Rule index:` section of that module's header, and
no other family's section lists it unless that family emits it too. Accepted gaps: a new refusal under an id the module
already holds, a family module's rule id given as a constant name (hooks/guard_load_brake.py does this; an f-string id
is caught), and a new rule listed in the wrong family's file are not caught. Limits: a renamed module counts every old
id as new, and an earlier header line that mentions "rule index" and ends in a colon hides the real section. Cost: one
run per pull request in CI, two git starts, no file written.

WHAT COUNTS AS A RULE. Each prescriptive sentence in a rule file carries an inline anchor,
`<!-- rule:<slug> -->`, placed right after the sentence it names. The anchor is the stable
key. A rule's wording can be reworded around its anchor without breaking this check; only
deleting or renaming the anchor comment does. Purely descriptive or argumentative sentences
that assert no independent, checkable behavior carry no anchor and are not rules for this
check. That line is a judgment call the person who adds a rule makes when they add its
anchor, not something this script infers from prose.

THE MAP. lint/rule_mechanisms.json holds one row per anchor. A row's mechanism is one of:
  - `guard`: a rule name string this session's hooks/guard.py actually passes as the third
    argument to `refuse(...)` or `record(...)`.
  - `check`: a file, named by its path from the repo root, that exists on disk, plus the proof
    that the check WORKS. A row carries `test`, `setting`, or both. `needle` (a substring
    that must appear in the file) is refused: a docstring or a label satisfies it while the
    code under it does nothing.
      - `test`: a test id, `path::name` or `path::Class.name`, resolved by `citation_problem`.
        A `.py` id must name a `def` (a method of a unittest.TestCase class with no skip
        marker, or a case function that code which runs names), or a case registered by a
        literal first argument to `add(`, `sh(` or `check(` in code that runs. All of that is
        read from the AST. "Runs" is static: module-level code and the bodies of functions it
        names; a form that cannot be proved so is refused. The test file must also be the
        row's `ref`, or import it, or pass its file name to a call (`link_problem`). A `.mjs` id must be a name the file registers, read from Node and never
        scanned: a file containing `node:test` runs under a stub that swaps `node:test` for a `test(n)`
        that prints a `LISTED <JSON name>` line (an import of any other export fails the check); a file containing `LIST_TESTS`
        runs with LIST_TESTS=1 and prints `LISTED <JSON name>` lines; any other file is refused. Node missing,
        a non-zero exit, or 10 s without an exit means the names could not be read, and never passes.
        CI still runs the tests. Known limit: a file that prints its own `LISTED ` line can forge a
        name; closing that needs a channel outside stdout.
      - `setting`: `{"file": "settings.json", "path": "env.NAME", "equals": "v"}` or
        `"contains": "v"`. The value is read from the parsed JSON, never the name. `[*]` in a
        path fans out over a list.
  - `ci`: a CI step name that appears in a `- name:` line of .github/workflows/checks.yml.
  - `unmechanized`: the literal token, paired with a `reason` of real length. A rule a check
    could still cover needs a row saying so, and saying why.
  - `judgment`: the same shape and reason floor as `unmechanized`, with its own pin. A rule
    only judgment can apply, so no hook or check could judge it. Not counted as a debt.

NON-VACUITY, TWO WAYS. A reader that finds no anchors must never print `ok`: that is this
repo's own signature defect in a new coat, a check that cannot tell "nothing is wrong" from
"nothing is known yet". So a fall in the anchor count below RULE_FLOOR fails loud, and names
the drop, rather than reporting a clean map over a page the parser stopped seeing.
UNMECHANIZED_EXPECTED and JUDGMENT_EXPECTED are equalities on purpose, not a ceiling: a ceiling lets a mutation that
deletes an honest `unmechanized` admission pass silently, because the count only falls, which
reads as debt paid rather than as debt hidden. Both directions are guarded: build a mechanism
for a rule and lower this pin in the same commit, or add a rule with no mechanism and raise it
and say why.

THE CHILD TABLE (`child_problems`). lint/rule_mechanisms.json also says how each shared source reaches a child repo.
An entry of section `checks` (each lint/check_*.py and lint/find_*.py, by stem), `actions` (each actions/ folder with an
action.yml), `rows` (a strict row with a known gap), `decisions` (a record that an open gap names) or `rules` holds
`child`: `rows` (strict rows that read it) and `open` (debt slugs), or `none` (CHILD_NONE) with `names` and `why`. Each
source of `checks` and `actions` needs an entry. Each debt whose slug starts with `child-`, or that holds a `Holes:`
line, needs an entry that names it in `open`, or a line `- **Outside the table.** <reason>` of its own. It runs from
main(), on this repo only. It cannot judge that a row reads the whole rule, or that a reason is true.

WHAT THIS CANNOT SEE, BY NAME. It reads a citation, not the coverage behind it: a row can name
a real guard rule, or a real test, that does not actually cover what the rule sentence
demands, and this check passes it anyway. It proves a cited test exists and is collected, not
that the test goes red on the defect; the fixture tests in lint/test_rule_audit.py and the
mutants in hooks/mutate_guard.py carry that proof for the checks changed with them. It cannot judge whether an `unmechanized` reason is a good argument,
only whether one was written at length. And it governs only the RULE_FILES text: a rule
recorded in a decision file or an agent prompt is a different surface, ungoverned here.
"""
from __future__ import annotations

import argparse
import ast
import glob
import importlib
import io
import json
import os
import posixpath
import re
import subprocess
import sys
import tokenize
from typing import List
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks"))
try:
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:  # a hook never dies for a missing helper (it lands a moment after the hook in an install)
    _nowindow = subprocess

# Stub for node:test: `test(n)` prints `LISTED <JSON name>` and runs nothing. A file that imports another export fails.
NODE_TEST_STUB = ('data:text/javascript,import{registerHooks}from"node:module";registerHooks({load(u,c,n){'
                  'if(u==="node:test")return{format:"module",source:"export function test(n){console.log(\'LISTED \'+JSON.stringify(n))}",'
                  'shortCircuit:true};return n(u,c)}})')
NODE_LIST_TIMEOUT = 10
ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
# Paths relative to the repo root, so a fixture test reads the same list under its own root.
RULE_FILES = ["CLAUDE.md", os.path.join("output-styles", "shiv-stylisms.md")]
MAP_FILE = os.path.join(ROOT, "lint", "rule_mechanisms.json")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "checks.yml")

ANCHOR_RE = re.compile(r"<!--\s*rule:([a-z0-9][a-z0-9-]*)\s*-->")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", re.S)
# Where a rule id sits in each call that writes a guard.log line (0-based argument index).
GUARD_RULE_ARG = {"refuse": 2, "record": 2, "ask_command": 0}
CI_STEP_RE = re.compile(r'^\s*-\s*name:\s*(.+?)\s*$', re.MULTILINE)

# FOUR PINNED NUMBERS, HELD DELIBERATELY RATHER THAN COUNTED FRESH EVERY RUN. See the
# module docstring, "NON-VACUITY, TWO WAYS", for the argument. Update RULE_FLOOR when a rule
# is deliberately removed. Update UNMECHANIZED_EXPECTED in the SAME commit that builds a
# mechanism (lower it) or adds an unmechanized rule (raise it, and say why in the message).
# JUDGMENT_EXPECTED moves the same way for a rule only judgment can apply.
RULE_FLOOR = 98
UNMECHANIZED_EXPECTED = 59
JUDGMENT_EXPECTED = 29
REASON_MIN_WORDS = 8

KINDS = {"guard", "check", "ci", "unmechanized", "judgment"}
# The reasons a `child` answer may give for `none`, and the sections of the table that hold `child` answers.
CHILD_NONE = ("parent-only", "no-file", "same-as", "owner")
CHILD_SECTIONS = ("checks", "actions", "rows", "decisions", "rules")
CHILD_FORMS = ('Give it `child` in lint/rule_mechanisms.json: `rows` (strict rows that read it, such as the group `ci`, '
               'the group item `ci: hang-stop` or the hand row `hand:tests-first`), `open` (slugs of files in %s/, such '
               'as `child-secret-values`), or `none` (%s) with `names` and `why`.')
# Files a child repo holds under the same name as this one, so a path to one does not tie a source to the parent. A
# workflow is one more: any file of .github/workflows/.
EVERY_CHILD_HAS = ("CLAUDE.md", "GLOSSARY.md", "README.md", ".github/stamp.json")
# The guard loads this module and never calls `child_problems`. The one import walk (hooks/pin_files.py) reads an
# `import` and a literal name given to `import_module`, so a constant keeps the probes, and all they load, out of the
# guard's file set and out of the files that the audit's CI step is read to open.
PROBES_MODULE = "compliance_probes"
# The line by which a debt says that it stands outside the child table.
OUTSIDE_LINE = re.compile(r"(?m)^- \*\*Outside the table\.\*\* (.*)$")
# A case-registering call whose first argument is a literal case name.
CASE_REGISTRARS = {"add", "sh", "check"}
# The guard runner's lists of (label, check) rows (hooks/test_guard.py): a case also joins one with no registrar call.
LOG_LISTS = {"LOG_CHECKS", "LOG_CHECKS_EXTRA"}


def _defs(tree):
    """Every function def in `tree`, as (class node or None, node)."""
    out = []
    in_class = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.append((node, item))
                    in_class.add(id(item))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and id(node) not in in_class:
            out.append((None, node))
    return out


def _loop_tables(tree):
    """Names of module-level tuple, list or dict literals that a top-level `for` loop registers cases from.

    The loop iterates the name, or `NAME.items()`, `.values()` or `.keys()`. Its body calls a
    registrar, or a module def that does. A name rebound to anything but a literal is left out.
    """
    literal, other = set(), set()
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            into = literal if isinstance(node.value, (ast.Tuple, ast.List, ast.Dict)) else other
            into.update(t.id for t in targets if isinstance(t, ast.Name))
    registrars = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and _calls_to(n, CASE_REGISTRARS)}
    reached = set()
    for node in tree.body:
        if not isinstance(node, ast.For):
            continue
        it = node.iter
        if (isinstance(it, ast.Call) and not it.args and isinstance(it.func, ast.Attribute)
                and it.func.attr in ("items", "values", "keys")):
            it = it.func.value
        if isinstance(it, ast.Name) and any(_calls_to(stmt, CASE_REGISTRARS | registrars) for stmt in node.body):
            reached.add(it.id)
    return (literal - other) & reached


def _calls_to(node, names) -> bool:
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in names
               for n in ast.walk(node))


def _skipped(node) -> bool:
    """True when a def or class carries a skip marker we cannot prove is lifted."""
    for dec in node.decorator_list:
        text = ast.unparse(dec)
        if "skip" in text.lower() or "expectedFailure" in text:
            return True
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and n.id == "SkipTest":
            return True
        if isinstance(n, ast.Attribute) and n.attr in ("skipTest", "SkipTest"):
            return True
    return False


def _is_testcase(cls, classes) -> bool:
    """A class unittest collects: derives, directly or through a local class, from TestCase."""
    for base in cls.bases:
        name = base.id if isinstance(base, ast.Name) else getattr(base, "attr", None)
        if name == "TestCase":
            return True
        if name in classes and classes[name] is not cls and _is_testcase(classes[name], classes):
            return True
    return False


def _constant_false(test) -> bool:
    return isinstance(test, ast.Constant) and not test.value


def _scan(nodes, out):
    """Collect `nodes` and everything under them, skipping def bodies and `if False:` bodies."""
    for node in nodes:
        out.append(node)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        if isinstance(node, ast.If) and _constant_false(node.test):
            _scan(node.orelse, out)
            continue
        _scan(ast.iter_child_nodes(node), out)


def _live_nodes(tree):
    """Every node that runs when the file runs: module-level code, plus the body of any module
    function that live code names. A def nobody names, a branch under `if False:`, and a call
    inside an uncalled function are not live. Static and conservative: a function reached only
    through a dynamic lookup reads as dead, and the row must then cite something provable."""
    funcs = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    live = []
    _scan(tree.body, live)
    seen = set()
    i = 0
    while i < len(live):
        node = live[i]
        i += 1
        if (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
                and node.id in funcs and node.id not in seen):
            seen.add(node.id)
            _scan(funcs[node.id].body, live)
    return live


def _section_dir(tree, full):
    """The folder a runner's `SECTION_DIR = os.path.join(...)` names, read by ast (the runner holds the one
    copy of the path), or None when the runner assigns none or builds it from anything but its own folder
    (`HERE`), strings and os.path.join."""
    def value(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return n.value
        if isinstance(n, ast.Name) and n.id == "HERE":
            return os.path.dirname(os.path.abspath(full))
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "join"
                and not n.keywords):
            parts = [value(a) for a in n.args]
            return None if None in parts or not parts else os.path.join(*parts)
        return None
    for n in tree.body:
        if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                and n.targets[0].id == "SECTION_DIR"):
            return value(n.value)
    return None


def section_dir(root: str = ROOT):
    """The folder of the guard runner's section files (hooks/test_guard.py SECTION_DIR, read by `_section_dir`), relative to `root` with `/`
    separators, or None when the runner is missing, does not parse, or names no folder. Another tool reads the path here, never copies it."""
    full = os.path.join(root, "hooks", "test_guard.py")
    try:
        folder = _section_dir(ast.parse(read(full)), full)
    except (OSError, SyntaxError):
        return None
    return os.path.relpath(folder, root).replace(os.sep, "/") if folder else None


def _with_sections(tree, full):
    """`tree` with the body of each section file of its runner added, so a case a section file registers
    resolves as one the runner registers. The runner execs the sections in its own globals, one module."""
    folder = _section_dir(tree, full)
    if not folder or not os.path.isdir(folder):
        return tree
    body = list(tree.body)
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".py"):
            continue
        try:
            body += ast.parse(read(os.path.join(folder, name))).body
        except SyntaxError:
            continue  # the run itself stops on it; the audit reads the cases it can
    return ast.Module(body=body, type_ignores=[])


# lb_add (tests/guard/s39497-load-brake.py) prepends this to the label it registers; no other helper does.
LB_ADD_PREFIX = "load-brake: "
LB_ADD = "lb_add"
# One grammar for a %-spec: the template reader and the check on a cite both use it, so a form one reads
# as a spec the other reads too. The conversion set is Python's own, so `% b` in `91.7% busy` is no spec.
_FORMAT_SPEC = re.compile(r"%(?:\([^)]*\))?[-#0+ ]*(?:\*|\d+)?(?:\.(?:\*|\d+))?[hlL]?([diouxXeEfFgGcrsa%])")


def label_pieces(arg, concat=False):
    """The text a label argument renders to, as a list of pieces (a literal string, or None for a slot), or None when `arg` is no template.

    A `%` BinOp whose left operand is a literal string, or an f-string: `%%` is a literal `%`, each %-spec or f-string slot is None.
    With `concat`, also a `+` chain with a literal string among its operands: each other operand is a slot, or its own pieces when it is
    a template. Adjacent literals are joined. Any other argument is no template.
    """
    pieces = []

    def add(text):
        if pieces and pieces[-1] is not None:
            pieces[-1] += text
        else:
            pieces.append(text)

    if isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Mod) and isinstance(arg.left, ast.Constant) \
            and isinstance(arg.left.value, str):
        pos, text = 0, arg.left.value
        for m in _FORMAT_SPEC.finditer(text):
            add(text[pos:m.start()])
            add("%") if m.group(1) == "%" else pieces.append(None)
            pos = m.end()
        add(text[pos:])
        return pieces
    if isinstance(arg, ast.JoinedStr):
        for v in arg.values:
            add(v.value) if isinstance(v, ast.Constant) else pieces.append(None)
        return pieces
    if concat and isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Add):
        operands, todo = [], [arg]
        while todo:
            node = todo.pop()
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
                todo += [node.right, node.left]
            else:
                operands.append(node)
        if not any(isinstance(o, ast.Constant) and isinstance(o.value, str) for o in operands):
            return None
        for operand in operands:
            if isinstance(operand, ast.Constant) and isinstance(operand.value, str):
                add(operand.value)
                continue
            inner = label_pieces(operand, True)
            for piece in [None] if inner is None else inner:
                add(piece) if piece is not None else pieces.append(None)
        return pieces
    return None


def case_labels(tree):
    """[(first line, literal pieces, last line of the label argument)] of each guard case label that a registrar
    (CASE_REGISTRARS, LB_ADD) or a label wrapper call registers with a literal string or a template as its first argument.
    A slot is dropped. Any other argument gives nothing."""
    wrappers = _label_wrappers(tree)
    out = []
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args
                and (n.func.id in CASE_REGISTRARS or n.func.id == LB_ADD or n.func.id in wrappers)):
            continue
        arg = n.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            out.append((n.lineno, [arg.value], arg.end_lineno))
            continue
        pieces = label_pieces(arg, True)
        if pieces is not None:
            out.append((n.lineno, [p for p in pieces if p is not None], arg.end_lineno))
    return out


def _label_template(arg):
    """(leading literal, anchored regex) for the text a registrar's label argument renders to, or None. Each slot is `.*`."""
    pieces = label_pieces(arg)
    if pieces is None:
        return None
    if isinstance(arg, ast.BinOp):
        head = arg.left.value
    else:
        head = arg.values[0].value if arg.values and isinstance(arg.values[0], ast.Constant) else ""
    return head, re.compile("".join("(.*)" if p is None else re.escape(p) for p in pieces), re.S)


def _registers_label(node, cites, wrappers=None) -> bool:
    """True when `node` is a registrar call whose label is one of `cites`, literally or as a rendered template.

    A cite whose slot opens with a %-spec shows the template unrendered, not a rendered label, and
    matches no template. Rendered text that holds a percent sign, as `94% ignored` does, still matches.
    `lb_add` renders `load-brake: ` before its label, so a cite may omit that prefix, except for a label
    that already starts with it: that label renders the prefix twice and only the doubled cite names it.
    A wrapper built as `add("<prefix>: " + name, ...)` renders its prefix before the label it is called with, so a cite
    may carry the prefix or omit it (as for `lb_add`); a cite that cuts the label short, or names another label, names no case.
    """
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.args):
        return False
    fn, wrappers = node.func.id, wrappers or {}
    if fn not in CASE_REGISTRARS and fn != LB_ADD and fn not in wrappers:
        return False
    cites = {c for c in cites if isinstance(c, str)}
    arg = node.args[0]
    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
        head, rx, is_template = arg.value, re.compile(re.escape(arg.value), re.S), False
    else:
        template = _label_template(arg)
        if template is None:
            return False
        (head, rx), is_template = template, True
    pats = [rx]
    if fn in wrappers and fn not in CASE_REGISTRARS:
        pats += [re.compile(re.escape(p) + rx.pattern, re.S) for p in wrappers[fn] if p]
    if fn == LB_ADD:
        pats = [re.compile(re.escape(LB_ADD_PREFIX) + rx.pattern, re.S)]
        if not head.startswith(LB_ADD_PREFIX):
            pats.append(rx)
    for p in pats:
        for c in cites:
            m = p.fullmatch(c)
            if m and not (is_template and any(_FORMAT_SPEC.match(g) for g in m.groups())):
                return True
    return False


def citation_problem(test_id: str, root: str = ROOT, exists_only: bool = False):
    """Return why `test_id` names no test that provably runs, or None when it does.

    `path::name`, `path::Class.name`. The file must exist; the name must resolve as the module
    docstring says. Refused: a name defined twice in a class (the last `def` wins), a skip
    marker, a `test*` method outside a TestCase subclass, a case function that only dead code
    names, and a registration inside a function that live code never calls.

    `exists_only` asks a weaker question: does the name exist in the file. Any def or literal
    `add`/`sh`/`check` registration of it passes, and so does a label that joins a log list
    (`_log_list_labels`), or a module-level tuple, list or dict
    literal that a top-level loop registers cases from (the table a test-author extends). No "runs"
    proof is made. It also takes the pytest forms `path::Class::test_m` and `path::test_f[param]`.
    An id whose file is not .py passes when the file exists and holds the literal case name, and
    starts no node.

    A case registered by a formatted label (`%` or f-string) resolves by its rendered text. A slot of
    a formatted label matches any text, so a typo inside a slot is not caught.
    """
    path, sep, name = test_id.partition("::")
    if not sep or not name:
        return f"test id {test_id!r} is not `path::name`."
    if exists_only and path.endswith(".py"):
        raw, name = name, re.sub(r"\[[^\]]*\]$", "", name.replace("::", "."))
    if exists_only and (os.path.isabs(path) or ".." in path.replace("\\", "/").split("/")):
        return f"test file `{path}` is not a path inside the tree."  # the existence read never leaves `root`
    full = os.path.join(root, path)
    if not os.path.exists(full):
        return f"test file `{path}` does not exist."
    text = read(full)
    if exists_only and not path.endswith(".py"):
        return None if name in text else f"`{path}` does not hold the case name {name!r}."
    if path.endswith(".mjs"):
        if "node:test" in text:
            cmd, env = ["node", "--import", NODE_TEST_STUB, full], None
        elif "LIST_TESTS" in text:
            cmd, env = ["node", full], {**os.environ, "LIST_TESTS": "1"}
        else:
            return f"`{path}` has no known way to list its tests."
        try:
            run = _nowindow.run(cmd, env=env, cwd=os.path.dirname(full), capture_output=True,
                                 encoding="utf-8", errors="replace", timeout=NODE_LIST_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"names in `{path}` could not be read: {e}."
        if run.returncode:
            return f"names in `{path}` could not be read: node exited {run.returncode}: {run.stderr.strip()[:200]}"
        try:
            listed = [json.loads(l[7:]) for l in (run.stdout or "").split("\n") if l.startswith("LISTED ")]
        except ValueError as e:
            return f"names in `{path}` could not be read: malformed LISTED line: {e}."
        if name in listed:
            return None
        return f"`{path}` registers no test named {name!r}."
    if not path.endswith(".py"):
        return f"test file `{path}` is neither .py nor .mjs."
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        return f"`{path}` does not parse: {e}."
    tree = _with_sections(tree, full)
    cls_name, _, func = name.rpartition(".")
    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    if exists_only:
        cls_name = cls_name.rpartition(".")[2]  # the nearest class names the owner
    matches = [(c, n) for c, n in _defs(tree)
               if n.name == func and (not cls_name or (c is not None and c.name == cls_name))]
    if exists_only:
        wrappers = _label_wrappers(tree)
        registered = any(_registers_label(n, (name, raw), wrappers) for n in ast.walk(tree)) \
            or not _log_list_labels(tree, ast.walk(tree)).isdisjoint((name, raw))
        if matches or registered or (not cls_name and func in _loop_tables(tree)):
            return None
        return f"`{path}` has no test, case function, or registered case named {name!r}."
    if len(matches) > 1:
        return f"`{path}` defines {name!r} {len(matches)} times; the last silently wins."
    if matches:
        owner, node = matches[0]
        if _skipped(node) or (owner is not None and _skipped(owner)):
            return f"`{name}` in `{path}` carries a skip marker, so it may never run."
        if owner is not None:
            if not func.startswith("test") or not _is_testcase(owner, classes):
                return f"`{name}` in `{path}` is not a test method of a unittest.TestCase class."
            return None
        if not any(isinstance(n, ast.Name) and n.id == func and isinstance(n.ctx, ast.Load)
                   for n in _live_nodes(tree)):
            return f"`{name}` in `{path}` is never named by code that runs, so no run calls it."
        return None
    wrappers = _label_wrappers(tree)
    live = _live_nodes(tree)
    if name in _log_list_labels(tree, live):
        return None
    for n in live:
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)
                and any(p + n.args[0].value == name
                        for p in ((("",) if n.func.id in CASE_REGISTRARS else ()) + tuple(wrappers.get(n.func.id, ()))))):
            return None
    return f"`{path}` has no test, case function, or live registered case named {name!r}."


def _label_wrappers(tree):
    """{name: prefixes} of module-level defs that pass their own first parameter to a registrar as its label: a section file's
    `def tgt_send(name, ...): add(name, ...)`, prefix `""`. A def that builds the label as `"<prefix>: " + name` has that
    prefix. A def that passes it to another such def, at any depth, has that def's prefixes too. A call to one with a
    literal label registers a case of the prefix and the label, joined.
    A def that registers a fixed label, takes the label and registers nothing, or binds its first parameter anywhere (a normalizing wrapper reads as none: the safe side), is no wrapper.
    A call to the def's own name that prefixes the label adds that prefix once, on top of the def's other prefixes: the
    run it starts registers the label under any number of copies of it, and the walk names one. The loop stops after one
    pass per def: a chain of k defs settles in k passes, while a cycle that prefixes its label (`f` calls `g` calls `f`)
    would grow its prefixes without end."""
    found = {}
    defs = [fn for fn in tree.body if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))]
    grew = True
    passes = 0
    while grew and passes <= len(defs):
        grew = False
        passes += 1
        for fn in tree.body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.args.args:
                continue
            first = fn.args.args[0].arg
            if any(isinstance(n, ast.Name) and n.id == first and isinstance(n.ctx, ast.Store) for n in ast.walk(fn)):
                continue
            for n in ast.walk(fn):
                if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args and n.func.id != fn.name
                        and (n.func.id in CASE_REGISTRARS or n.func.id in found)):
                    continue
                inner = ("",) if n.func.id in CASE_REGISTRARS else tuple(found[n.func.id])
                label = n.args[0]
                if isinstance(label, ast.Name) and label.id == first:
                    prefix = ""
                elif (isinstance(label, ast.BinOp) and isinstance(label.op, ast.Add)
                        and isinstance(label.left, ast.Constant) and isinstance(label.left.value, str)
                        and isinstance(label.right, ast.Name) and label.right.id == first):
                    prefix = label.left.value
                else:
                    continue
                prefixes = found.get(fn.name, set())
                joined = {outer + prefix for outer in inner}
                if not joined <= prefixes:
                    found[fn.name] = prefixes | joined
                    grew = True
    for fn in defs:
        if fn.name in found and fn.args.args:
            first = fn.args.args[0].arg
            for n in ast.walk(fn):
                if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == fn.name and n.args
                        and isinstance(n.args[0], ast.BinOp) and isinstance(n.args[0].op, ast.Add)
                        and isinstance(n.args[0].left, ast.Constant) and isinstance(n.args[0].left.value, str)
                        and isinstance(n.args[0].right, ast.Name) and n.args[0].right.id == first):
                    found[fn.name] = found[fn.name] | {p + n.args[0].left.value for p in found[fn.name]}
    return {name: tuple(sorted(prefixes)) for name, prefixes in found.items()}


def _log_row_labels(node):
    """The label expression of each row `node` adds to a log list, by `LIST.append((label, ..))`,
    `LIST += ((label, ..),)` or `LIST = LIST + ((label, ..),)`."""
    rows = []
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append"
            and isinstance(node.func.value, ast.Name) and node.func.value.id in LOG_LISTS):
        rows = node.args
    elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id in LOG_LISTS \
            and isinstance(node.value, (ast.Tuple, ast.List)):
        rows = node.value.elts
    elif (isinstance(node, ast.Assign) and isinstance(node.value, ast.BinOp) and isinstance(node.value.left, ast.Name)
          and node.value.left.id in LOG_LISTS and isinstance(node.value.right, (ast.Tuple, ast.List))):
        rows = node.value.right.elts
    return [r.elts[0] for r in rows if isinstance(r, ast.Tuple) and r.elts]


def _joins_log_list(nodes, name, live):
    """True when code under `nodes` adds a row to a log list whose label is the variable `name`. Only a node whose id
    is in `live` counts."""
    return any(isinstance(label, ast.Name) and label.id == name
               for top in nodes for n in ast.walk(top) if id(n) in live for label in _log_row_labels(n))


def _prefix_wrappers(tree, live):
    """{name: prefix} of the module-level defs that join a log list under `"prefix" + <first parameter>`, bound once
    to a local. A def that rebinds that parameter or that local is no wrapper."""
    found = {}
    for fn in tree.body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.args.args:
            continue
        first = fn.args.args[0].arg
        stores = [n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
        if first in stores:
            continue
        for n in ast.walk(fn):
            if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                    and isinstance(n.value, ast.BinOp) and isinstance(n.value.op, ast.Add)
                    and isinstance(n.value.left, ast.Constant) and isinstance(n.value.left.value, str)
                    and isinstance(n.value.right, ast.Name) and n.value.right.id == first
                    and stores.count(n.targets[0].id) == 1 and _joins_log_list(fn.body, n.targets[0].id, live)):
                found[fn.name] = n.value.left.value
    return found


def _log_list_labels(tree, nodes):
    """The case labels that join a log list with no registrar call: each row head of a module-level tuple or list
    literal that a top-level `for label, ..` loop adds, and each literal label a call in `nodes` passes to a
    prefix wrapper, with its prefix. An add to a log list counts only when `nodes` holds it (_live_nodes)."""
    nodes = list(nodes)
    live = {id(n) for n in nodes}
    tables = {n.targets[0].id: n.value.elts for n in tree.body
              if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
              and isinstance(n.value, (ast.Tuple, ast.List))}
    labels = set()
    for node in tree.body:
        if not (isinstance(node, ast.For) and isinstance(node.iter, ast.Name) and isinstance(node.target, ast.Tuple)
                and node.target.elts and isinstance(node.target.elts[0], ast.Name)):
            continue
        if _joins_log_list(node.body, node.target.elts[0].id, live):
            labels.update(row.elts[0].value for row in tables.get(node.iter.id, ())
                          if isinstance(row, ast.Tuple) and row.elts and isinstance(row.elts[0], ast.Constant))
    prefixes = _prefix_wrappers(tree, live)
    for n in nodes:
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in prefixes and n.args
                and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
            labels.add(prefixes[n.func.id] + n.args[0].value)
    return labels


def link_problem(test_id: str, ref: str, root: str = ROOT):
    """Return why the cited test's file never touches `ref`, or None when it does.

    A test that proves some other file proves nothing about the row's check. The test file must
    be `ref`, or import its module, or pass its file name to a call (a subprocess path).
    """
    path = test_id.partition("::")[0]
    if os.path.normpath(path) == os.path.normpath(ref):
        return None
    base = os.path.basename(ref)
    stem = os.path.splitext(base)[0]
    text = read(os.path.join(root, path))
    if path.endswith(".mjs"):
        return None if base in text else f"`{path}` never names `{base}`."
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None  # citation_problem already reports an unparsable file
    for n in ast.walk(tree):
        if isinstance(n, ast.Import) and any(a.name.split(".")[-1] == stem for a in n.names):
            return None
        if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[-1] == stem:
            return None
        if isinstance(n, ast.Call):
            # A path handed straight to a call (a subprocess argv, os.path.join), never a
            # string in a dict or a keyword: a citation row itself would satisfy that.
            args = [a for arg in n.args
                    for a in (arg.elts if isinstance(arg, (ast.List, ast.Tuple)) else [arg])]
            if any(isinstance(a, ast.Constant) and isinstance(a.value, str) and base in a.value
                   for a in args):
                return None
    return (f"`{path}` neither imports nor runs `{ref}`, so a test there proves nothing "
            f"about that check.")


def _walk(value, parts):
    """Yield every value at `parts` under `value`. A `name[*]` part fans out over a list."""
    if not parts:
        yield value
        return
    head, rest = parts[0], parts[1:]
    fan = head.endswith("[*]")
    key = head[:-3] if fan else head
    if not isinstance(value, dict) or key not in value:
        return
    child = value[key]
    if fan:
        if isinstance(child, list):
            for item in child:
                yield from _walk(item, rest)
    else:
        yield from _walk(child, rest)


def setting_problem(spec, root: str = ROOT):
    """Return why a `setting` spec does not hold in its JSON file, or None when it does."""
    if not isinstance(spec, dict) or not spec.get("file") or not spec.get("path"):
        return "a `setting` needs \"file\" and \"path\"."
    if ("equals" in spec) == ("contains" in spec):
        return "a `setting` needs exactly one of \"equals\" and \"contains\"."
    full = os.path.join(root, spec["file"])
    try:
        data = json.loads(read(full))
    except Exception as e:
        return f"`{spec['file']}` is unreadable as JSON: {e}."
    found = list(_walk(data, spec["path"].split(".")))
    if "equals" in spec:
        ok = any(v == spec["equals"] for v in found)
        want = f"= {spec['equals']!r}"
    else:
        ok = any(isinstance(v, str) and spec["contains"] in v for v in found)
        want = f"containing {spec['contains']!r}"
    if ok:
        return None
    return (f"`{spec['file']}` at `{spec['path']}` does not hold {want} "
            f"(found {found!r}).")


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def guard_paths(root: str) -> List[str]:
    """Every guard module under root: hooks/guard.py and its hooks/guard_*.py siblings."""
    return sorted(glob.glob(os.path.join(root, "hooks", "guard*.py")))


def guard_text(root: str) -> str:
    """The text of every guard module under root. A rule refused in any of them is a guard rule.
    Empty when there is none."""
    return "\n".join(read(path) for path in guard_paths(root))


def claude_md_anchors(text: str) -> List[str]:
    return [m.group(1) for m in ANCHOR_RE.finditer(text)]


class Unknown(Exception):
    """A read that could not run."""


POINTER_WORDS = 40  # the most words a resolved brief pointer carries; some anchors close a whole paragraph


class AnchorMap(dict):
    """The slugs anchor_sentences read. A lookup by `[]` of a slug that is not there raises Unknown, so a pointer to a
    missing or renamed anchor never reads as empty prose. `in` and `.get` behave as on a dict."""

    def __missing__(self, slug):
        raise Unknown("no anchor %s in the text: the pointer is dead or the anchor was renamed" % slug)


def anchor_sentences(text, budget=POINTER_WORDS):
    """{slug: the prose since the previous anchor, or the paragraph start, spaces collapsed}, cut to `budget` words
    (the first words, then an ellipsis on the last one). `budget=None` keeps the whole prose, for a reader that
    compares sentences rather than resolving a pointer. An anchor inside a code span is a mention of the form, not
    an anchor. `result[slug]` raises Unknown for a slug that is not an anchor in the text."""
    found = AnchorMap()
    for block in re.split(r"\n[ \t]*\n", text.replace("\r\n", "\n")):
        spans = [m.span() for m in CODE_SPAN.finditer(block)]
        start = 0
        for match in ANCHOR_RE.finditer(block):
            if any(a <= match.start() < b for a, b in spans):
                continue
            words = block[start:match.start()].split()
            if budget is not None and len(words) > budget:
                words = words[:budget]
                words[-1] += "..."
            found[match.group(1)] = " ".join(words)
            start = match.end()
    return found


def rule_text(root: str = ROOT) -> str:
    """The text of every RULE_FILES entry under `root`, joined. One list of anchors."""
    return "\n".join(read(os.path.join(root, p)) for p in RULE_FILES)


def _string_constants(node) -> set:
    return {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


def guard_rule_names(text: str, path: str = "<source>"):
    """The rule ids Python source writes to guard.log, read with `ast` so a comment or a string
    that shows a call names nothing. Three shapes write an id: a string literal in refuse() or
    record() (third argument) or ask_command() (first), by position or as `rule=`; the table in
    diff_rule(); and the first string of each (id, reason) row of the `code, why = {...}` role-scope table. A call that passes a variable names
    no id. An f-string id cannot be listed, so it raises ValueError naming `path:line`: a rule
    that can fire but is not listed would hide from a never-fired cull."""
    ids = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            at = GUARD_RULE_ARG.get(name)
            if at is None:
                continue
            args = [kw.value for kw in node.keywords if kw.arg == "rule"]
            if len(node.args) > at:
                args = [node.args[at]]
            for arg in args:
                if isinstance(arg, ast.JoinedStr):
                    raise ValueError(f"{path}:{node.lineno}: {name}() takes an f-string rule id; "
                                     "pass a string literal so the id can be listed")
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    ids.add(arg.value)
        elif isinstance(node, ast.FunctionDef) and node.name == "diff_rule":
            for stmt in node.body:  # a docstring is a bare string statement: it names no id
                if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)):
                    ids |= _string_constants(stmt)
        elif (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Tuple)
              and [getattr(e, "id", "") for e in node.targets[0].elts] == ["code", "why"]):
            ids |= {row.elts[0].value for row in ast.walk(node.value) if isinstance(row, ast.Tuple) and row.elts
                    and isinstance(row.elts[0], ast.Constant) and isinstance(row.elts[0].value, str)}  # a row is (id, reason)
    return ids


def emitted_rule_ids(root: str = ROOT) -> set:
    """Every rule id the guard can write to guard.log: the one home for that list.
    Guard ids come from hooks/guard*.py and hooks/config_watch.py (it logs `agent-model-cap`
    reverts). The Stop check's overridable rule comes from hooks/shared_names.py. No hook writes an STE code now."""
    from shared_names import GREEN_UNQUEUED_RULE  # here, not at the top: the CI suite selector loads this module, and each file it loads runs every suite
    ids = {GREEN_UNQUEUED_RULE}
    config_watch = os.path.join(root, "hooks", "config_watch.py")
    for path in guard_paths(root) + ([config_watch] if os.path.exists(config_watch) else []):
        ids |= guard_rule_names(read(path), os.path.relpath(path, root))
    return ids


def child_sources(root: str) -> dict:
    """{section: the names that must have an entry}, read off disk under `root`."""
    top = glob.escape(root)
    checks = {os.path.splitext(os.path.basename(p))[0] for shape in ("check_*.py", "find_*.py")
              for p in glob.glob(os.path.join(top, "lint", shape))}
    actions = {os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(top, "actions", "*", "action.yml"))}
    return {"checks": checks, "actions": actions}


def _read_or_empty(path: str) -> str:
    return read(path) if os.path.isfile(path) else ""


def printed_items(tree: ast.Module, group: str, grades: str) -> set:
    """The item names that probe_<group> of the parsed probes `tree` can print as item lines, read with `ast`: a name
    given to `item(...)`, the first of an appended (item, grade, why) row, the name an item-line format holds, and the
    names a loop feeds to one of those. A string that spells the whole `group: item` row counts too. `grades` is the probes'
    own pattern of an item's grades."""
    def text(node):
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

    form = re.compile(r"^\s+(?:- )?([^:%%\n]+): (?:%%s|(?:%s) - )" % grades)  # `  <item>: %s` or `  <item>: <grade> - `
    top = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    values = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}

    def said(node, bound):
        """The text `node` holds with a loop's names in `bound`, else None."""
        if isinstance(node, ast.Name):
            return text(bound.get(node.id))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = said(node.left, bound), said(node.right, bound)
            return None if left is None or right is None else left + right
        return text(node)

    def looped(loop):
        """The item names a `for` over literal rows prints: what each item line in its body says on each turn."""
        over = values.get(loop.iter.id, loop.iter) if isinstance(loop.iter, ast.Name) else loop.iter
        for each in getattr(over, "elts", []):
            bound = {}
            if isinstance(loop.target, ast.Name):
                bound[loop.target.id] = each
            elif isinstance(loop.target, ast.Tuple) and isinstance(each, ast.Tuple):
                bound = {t.id: v for t, v in zip(loop.target.elts, each.elts) if isinstance(t, ast.Name)}
            for node in (n for part in loop.body for n in ast.walk(part)):
                if isinstance(node, ast.Call) and node.args:
                    called = getattr(node.func, "id", getattr(node.func, "attr", ""))
                    if called == "item":
                        yield said(node.args[0], bound)
                    elif called == "append" and isinstance(node.args[0], ast.Tuple) and len(node.args[0].elts) == 3:
                        yield said(node.args[0].elts[0], bound)
                elif (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod) and isinstance(node.right, ast.Tuple)
                      and (text(node.left) or "").lstrip().startswith("%s: ")):
                    # A turn that gives the line's grade as None prints a note, which no row can grade.
                    others = [n.id for part in node.right.elts[1:] for n in ast.walk(part) if isinstance(n, ast.Name)]
                    if not any(isinstance(bound.get(name), ast.Constant) and bound[name].value is None for name in others):
                        yield said(node.right.elts[0], bound)

    found = {v[len(group) + 2:] for v in _string_constants(tree) if v.startswith(group + ": ")}
    todo, seen = ["probe_" + group.replace("-", "_")], set()
    while todo:
        name = todo.pop()
        if name in seen or name not in top:
            continue
        seen.add(name)
        for node in ast.walk(top[name]):
            if isinstance(node, ast.Name):
                todo.append(node.id)
            elif isinstance(node, ast.Call):
                called = getattr(node.func, "id", getattr(node.func, "attr", ""))
                first = node.args[0] if node.args else None
                if called == "item" and first is not None:
                    found.add(text(first))
                elif called == "append" and isinstance(first, ast.Tuple) and len(first.elts) == 3:
                    found.add(text(first.elts[0]))
            elif text(node) is not None:
                shaped = form.match(node.value)
                if shaped:
                    found.add(shaped.group(1))
            elif isinstance(node, ast.For):
                found.update(looped(node))
    # A (grade, why, where) row and a whole printed line are no item name.
    return {name for name in found - {None} if re.fullmatch(r"[\w./ -]+", name) and not re.fullmatch(grades, name)
            and " - " not in name}


def names_in_code(source: str, own: str, path: str) -> bool:
    """True when the source file named `own` names `path` outside a comment and outside a line that names `own` itself,
    as a usage line does. A path of three parts or more may be named by its last two. A file that is no Python may
    reach the repo's root by `../../` before the path, as an action's step does."""
    if own.endswith(".py"):
        lines = source.split("\n")
        try:
            for token in tokenize.generate_tokens(io.StringIO(source).readline):
                if token.type == tokenize.COMMENT:
                    row, column = token.start
                    lines[row - 1] = lines[row - 1][:column]
        except (tokenize.TokenError, SyntaxError):
            return False
    else:
        from workflow_steps import uncommented  # the one comment cut for YAML and shell
        lines = [re.sub(r"\S*\.\./\.\./", "", line) for line in uncommented(source)]
    parts = path.split("/")
    spellings = [path] + (["/".join(parts[-2:])] if len(parts) > 2 else [])
    shape = re.compile(r"(?<![\w./-])(?:%s)(?![\w/-]|\.\w)" % "|".join(map(re.escape, spellings)))
    return any(shape.search(line) for line in lines if own not in line)


def run_by_action(root: str, key: str) -> bool:
    """True when a code file of a shared action runs lint/<key>.py: it imports the check, holds its file name as a
    value, or names its path outside a comment. A check that only another program of the action uses is not seen."""
    own = key + ".py"
    for path in glob.glob(os.path.join(glob.escape(root), "actions", "*", "*")):
        name = os.path.basename(path)
        if not os.path.isfile(path) or name.startswith("test_") or name.endswith(".md"):
            continue
        if not name.endswith(".py"):
            if names_in_code(read(path), name, "lint/" + own):
                return True
            continue
        try:
            tree = ast.parse(read(path))
        except (SyntaxError, ValueError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(a.name == key for a in node.names):
                return True
            if isinstance(node, ast.ImportFrom) and node.module == key:
                return True
            if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and (node.value == own or node.value.endswith("lint/" + own)):
                return True
    return False


def child_problems(root: str = ROOT) -> List[str]:
    """What is wrong with the `child` answers of `root`'s lint/rule_mechanisms.json, one line for each cause."""
    import layout
    probes = importlib.import_module(PROBES_MODULE)

    debts, decisions = layout.path(ROOT, "debts"), layout.path(ROOT, "decisions")
    forms = CHILD_FORMS % (debts, ", ".join(CHILD_NONE))
    try:
        table = json.loads(read(os.path.join(root, "lint", "rule_mechanisms.json")))
        sections = {name: dict(table.get(name, {})) for name in CHILD_SECTIONS}
    except (OSError, ValueError, TypeError, AttributeError) as e:
        return ["lint/rule_mechanisms.json cannot be read, so no `child` answer was judged: %s" % e]
    probes_text = _read_or_empty(os.path.join(root, "lint", "compliance_probes.py"))
    groups = set(probes.GROUPS) - set(probes.NOT_STRICT) - {"hooks"}  # `hooks` reads the parent, never the child
    try:
        probes_tree = ast.parse(probes_text)  # once: the file is long, and each item row asks it
    except (SyntaxError, ValueError):
        probes_tree = ast.parse("")
    fixed = {"copies", "agents"}  # strict's two rows outside GROUPS
    for rel, heading, row in probes.HAND_FILES:
        fixed |= {"hand:" + name for name in probes.hand_rows(_read_or_empty(os.path.join(root, rel)), heading, row)}

    printed = {}  # {group: its item names}, each read once

    def resolves(row):
        group, colon, item = row.partition(": ")
        if row in fixed or group not in groups or not colon:
            return row in fixed or group in groups
        if group not in printed:
            printed[group] = printed_items(probes_tree, group, probes.GRADES)
        return item in printed[group]

    def answer_of(entry):
        answer = entry.get("child") if isinstance(entry, dict) else None
        return answer if isinstance(answer, dict) else {}

    own_suites = importlib.import_module("check_red_run")._suite_candidates  # the one home of a check's test names

    def none_problem(section, key, answer):
        reason, names, why = answer.get("none"), str(answer.get("names", "")), str(answer.get("why", ""))
        beside = [k for k in answer if k not in ("none", "names", "why")]
        if beside:
            return "`none` stands alone, but `%s` is beside it" % "`, `".join(beside)
        if reason not in CHILD_NONE:
            return "`none` is `%s`, not one of %s" % (reason, ", ".join(CHILD_NONE))
        if len(why.split()) < REASON_MIN_WORDS:
            return "`why` holds under %d words" % REASON_MIN_WORDS
        if reason == "parent-only":
            if section == "actions":
                return "parent-only: a shared action is made for a child to call, so it takes another answer"
            if section == "checks" and run_by_action(root, key):
                return "parent-only: a shared action runs this check, so it reaches a child"
            if names != posixpath.normpath(names) or not os.path.isfile(os.path.join(root, names)):
                return "parent-only: `names` is `%s`, which is no file" % names
            if (names in EVERY_CHILD_HAS or posixpath.basename(names) in EVERY_CHILD_HAS
                    or names.startswith(".github/workflows/")):
                return "parent-only: every child has a file like `%s` too" % names
            if section == "checks":
                if names in ["lint/%s.py" % key] + own_suites(key):
                    return "parent-only: `%s` is the check itself or its test" % names
                if not names_in_code(_read_or_empty(os.path.join(root, "lint", key + ".py")), key + ".py", names):
                    return "parent-only: lint/%s.py never names `%s` in code or a docstring" % (key, names)
        if reason == "no-file" and section == "checks":
            return "no-file: a check reads files, so it takes another answer"
        if reason == "same-as":
            found = [answer_of(entries[names]) for other, entries in sections.items()
                     if names in entries and (other, names) != (section, key)]
            if not found or any(not a or a.get("none") == "same-as" for a in found):
                return "same-as: `%s` is no other entry with an answer of its own" % names
        if reason == "owner" and not probes.full_grant(names):
            return "owner: `names` holds no quoted words with a date and a time"
        return None

    def answer_problems(section, key, answer):
        if "none" in answer:
            found = none_problem(section, key, answer)
            return [found] if found else []
        unknown = [k for k in answer if k not in ("rows", "open")]
        if unknown:
            return ["`%s` is no part of an answer" % "`, `".join(unknown)]
        rows, open_slugs = answer.get("rows", []), answer.get("open", [])
        if not all(isinstance(v, list) and all(isinstance(s, str) for s in v) for v in (rows, open_slugs)):
            return ["`rows` and `open` are lists of names"]
        if not rows and not open_slugs:
            return ["the answer is empty. " + forms]
        # A row or a decision has an entry only for its gap, so the close of its only debt frees the entry too.
        freed = (". It was the entry's only debt, so the entry may be deleted too"
                 if section in ("rows", "decisions") and len(open_slugs) == 1 else "")
        return (["row `%s` is no strict row that reads a child" % row for row in rows if not resolves(row)]
                + ["`open` names `%s`, and %s/%s.md is no debt file%s" % (slug, debts, slug, freed)
                   for slug in open_slugs
                   if "/" in slug or "\\" in slug or slug == "README"
                   or not os.path.isfile(os.path.join(root, debts, slug + ".md"))])

    sources = child_sources(root)
    problems, named = [], set()
    for section, names in sources.items():
        problems += ["%s: `%s` has no entry. %s" % (section, name, forms) for name in sorted(names - set(sections[section]))]
    for section, entries in sections.items():
        for key, entry in entries.items():
            gone = (key not in sources[section] if section in sources
                    else not resolves(key) if section == "rows"
                    else not os.path.isfile(os.path.join(root, decisions, key + ".md")) if section == "decisions"
                    else False)
            if section == "rules" and "child" not in (entry if isinstance(entry, dict) else {}):
                continue  # `rules` entries need no answer yet
            answer = answer_of(entry)
            named.update(s for s in answer.get("open", []) if isinstance(s, str))
            if gone:
                problems.append("%s: `%s` has an entry, but its source is gone" % (section, key))
            else:
                problems += ["%s: `%s`: %s" % (section, key, p) for p in answer_problems(section, key, answer)]
    for path in sorted(glob.glob(os.path.join(glob.escape(root), debts, "*.md"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug in named:
            continue
        body = read(path)
        outside = OUTSIDE_LINE.search(body)
        if ((slug.startswith("child-") or re.search(r"(?m)^Holes:", body))
                and not (outside and outside.group(1).strip())):
            problems.append("%s/%s.md: no entry of lint/rule_mechanisms.json names it in `open`, and it has no line "
                            "`- **Outside the table.** <reason>`" % (debts, slug))
    return problems


def ci_step_names(text: str):
    return {m.group(1).strip().strip('"').strip("'") for m in CI_STEP_RE.finditer(text)}


def check(
    claude_text: str,
    rule_map: dict,
    guard_text: str,
    workflow_text: str,
    rule_floor: int = RULE_FLOOR,
    unmechanized_expected: int = UNMECHANIZED_EXPECTED,
    judgment_expected: int = JUDGMENT_EXPECTED,
) -> List[str]:
    """Return every problem found. An empty list means the audit passes.

    `rule_floor`, `unmechanized_expected` and `judgment_expected` default to this repo's own pinned numbers.
    Fixture tests pass their own, sized to the small CLAUDE.md fragment they build, so a
    fixture's rule count is never mistaken for a shrunk real document.
    """
    problems: List[str] = []

    anchors = claude_md_anchors(claude_text)
    if len(anchors) < rule_floor:
        problems.append(
            f"found {len(anchors)} rule anchors in the rule files, fewer than the pinned floor "
            f"{rule_floor}. An anchor was likely deleted, or this reader broke on a reword. "
            f"Lower RULE_FLOOR in lint/rule_audit.py deliberately if a rule genuinely went. "
            f"Never let a shrinking reader report clean."
        )

    dupes = sorted({a for a in anchors if anchors.count(a) > 1})
    if dupes:
        problems.append("duplicate rule anchors across the rule files: " + ", ".join(dupes))

    anchor_set = set(anchors)
    rules = rule_map.get("rules") if isinstance(rule_map, dict) else None
    if not isinstance(rules, dict):
        problems.append("lint/rule_mechanisms.json has no top-level \"rules\" object.")
        return problems

    missing = sorted(anchor_set - rules.keys())
    for slug in missing:
        problems.append(f"rule `{slug}` has no row in lint/rule_mechanisms.json.")

    orphaned = sorted(rules.keys() - anchor_set)
    for slug in orphaned:
        problems.append(
            f"lint/rule_mechanisms.json row `{slug}` names no rule anchor left in the rule files. "
            f"Remove the row, or restore the anchor."
        )

    guard_names = guard_rule_names(guard_text)
    ci_names = ci_step_names(workflow_text)

    unmechanized_count = 0
    judgment_count = 0
    for slug in sorted(rules.keys() & anchor_set):
        entry = rules[slug]
        mech = entry.get("mechanism") if isinstance(entry, dict) else None
        if not isinstance(mech, dict):
            problems.append(f"row `{slug}` has no \"mechanism\" object.")
            continue
        kind = mech.get("kind")
        if kind not in KINDS:
            problems.append(f"row `{slug}` has an unknown mechanism kind {kind!r}.")
            continue

        if kind in ("unmechanized", "judgment"):
            if kind == "judgment":
                judgment_count += 1
            else:
                unmechanized_count += 1
            reason = (mech.get("reason") or "").strip()
            if len(reason.split()) < REASON_MIN_WORDS:
                problems.append(
                    f"row `{slug}` is `{kind}` with {len(reason.split())} words of "
                    f"reason. Say what a hook or a check would have to see, in at least "
                    f"{REASON_MIN_WORDS} words, or the token is a rubber stamp."
                )
            continue

        ref = mech.get("ref")
        if not ref:
            problems.append(f"row `{slug}` names kind {kind!r} with no \"ref\".")
            continue

        if kind == "guard":
            if ref not in guard_names:
                problems.append(
                    f"row `{slug}` names guard rule `{ref}`, which is not a `refuse`/`record` "
                    f"rule name in hooks/guard*.py any more. Stale row."
                )
        elif kind == "check":
            path = os.path.join(ROOT, ref)
            if not os.path.exists(path):
                problems.append(f"row `{slug}` names check file `{ref}`, which does not exist.")
                continue
            if "needle" in mech:
                problems.append(
                    f"row `{slug}` cites a `needle`, which passes on a docstring or a label. "
                    f"Cite a `test` that exercises the behaviour, or a `setting` value, or "
                    f"downgrade the row to `unmechanized`."
                )
            if not mech.get("test") and not mech.get("setting"):
                problems.append(
                    f"row `{slug}` names check file `{ref}` and proves nothing about it. "
                    f"Add a `test` id or a `setting`."
                )
            if mech.get("test"):
                why = citation_problem(mech["test"])
                if why:
                    problems.append(f"row `{slug}` cites a test that does not resolve: {why}")
                else:
                    why = link_problem(mech["test"], ref)
                    if why:
                        problems.append(f"row `{slug}` cites a test unlinked to its ref: {why}")
            if mech.get("setting"):
                why = setting_problem(mech["setting"])
                if why:
                    problems.append(f"row `{slug}` cites a setting that does not hold: {why}")
        elif kind == "ci":
            if ref not in ci_names:
                problems.append(
                    f"row `{slug}` names CI step {ref!r}, which is not a step name in "
                    f".github/workflows/checks.yml any more. Stale row."
                )

    if unmechanized_count != unmechanized_expected:
        direction = "more" if unmechanized_count > unmechanized_expected else "fewer"
        problems.append(
            f"{unmechanized_count} rules read `unmechanized`, {direction} than the pinned "
            f"{unmechanized_expected}. Built a mechanism for one? Lower UNMECHANIZED_EXPECTED "
            f"in this commit. Added a rule with no mechanism? Raise it and say why. This "
            f"count moves only in the commit that changes it."
        )

    if judgment_count != judgment_expected:
        direction = "more" if judgment_count > judgment_expected else "fewer"
        problems.append(
            f"{judgment_count} rules read `judgment`, {direction} than the pinned "
            f"{judgment_expected}. Gave a rule a machine check? Lower JUDGMENT_EXPECTED "
            f"in this commit. Added a rule only judgment can apply? Raise it and say why. This "
            f"count moves only in the commit that changes it."
        )

    return problems


def _is_id_table(value) -> bool:
    """True for the `code, why` role table: a dict, or a `.get` on one, whose every (id, reason) pair starts
    with a string literal, so guard_rule_names lists each id it can give."""
    pairs = [n for n in ast.walk(value) if isinstance(n, ast.Tuple)]
    return (any(isinstance(n, ast.Dict) for n in ast.walk(value)) and bool(pairs)
            and all(p.elts and isinstance(p.elts[0], ast.Constant) and isinstance(p.elts[0].value, str) for p in pairs))


def _table_calls(tree) -> set:
    """The id() of each node inside a function whose every store of `code` is the `code, why` table."""
    inside = set()
    for func in ast.walk(tree):
        if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        stores = [n for n in ast.walk(func) if isinstance(n, ast.Name) and n.id == "code" and isinstance(n.ctx, ast.Store)]
        tables = [n for n in ast.walk(func) if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Tuple)
                  and [getattr(e, "id", "") for e in n.targets[0].elts] == ["code", "why"] and _is_id_table(n.value)]
        if tables and len(stores) == len(tables):
            inside |= {id(n) for n in ast.walk(func)}
    return inside


def unlisted_rule_calls(text: str):
    """(line, name) of each rule call in `text` whose id is no string literal, the `code, why` table excepted."""
    tree = ast.parse(text)
    table = _table_calls(tree)
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
        at = GUARD_RULE_ARG.get(name)
        if at is None:
            continue
        arg = next((kw.value for kw in node.keywords if kw.arg == "rule"), None)
        if any(isinstance(a, ast.Starred) for a in node.args[:at + 1]):
            found.append((node.lineno, name))
            continue
        if len(node.args) > at:
            arg = node.args[at]
        if arg is None:
            if any(kw.arg is None for kw in node.keywords):  # **kwargs may carry the id
                found.append((node.lineno, name))
        elif not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                  or isinstance(arg, ast.Name) and arg.id == "code" and id(node) in table):
            found.append((node.lineno, name))
    return sorted(found)


# A family module's header section: a line that holds "rule index" and ends with a colon, up to the next line at column 0.
# An entry is indented two spaces and starts with its id, or with ids joined by ", ". Deeper lines continue an entry.
RULE_INDEX_HEAD = re.compile(r"(?i)\brule index\b.*:\s*$")
RULE_INDEX_ENTRY = re.compile(r"^ {2}([a-z0-9][a-z0-9-]*(?:, [a-z0-9][a-z0-9-]*)*)(?=\s|$)")


def rule_index_ids(text: str) -> set:
    """The rule ids that the `Rule index:` section of a module's docstring lists."""
    ids, inside = set(), False
    for line in (ast.get_docstring(ast.parse(text), clean=False) or "").split("\n"):
        if not inside:
            inside = bool(RULE_INDEX_HEAD.search(line))
        elif line[:1].strip():
            break
        else:
            entry = RULE_INDEX_ENTRY.match(line)
            if entry:
                ids.update(entry.group(1).split(", "))
    return ids


def placement_problems(heads: dict, before: dict) -> list:
    """One problem per rule id a family module gains that is placed wrong. `heads` and `before` map each
    hooks/guard_<family>.py path to its text now and at the merge base; a module new since then has no `before`."""
    emitted, listed, problems = {}, {}, []
    for rel, text in heads.items():
        try:
            emitted[rel] = guard_rule_names(text, rel)
        except ValueError as e:  # an f-string id, named with its path:line
            emitted[rel] = set()
            problems.append(str(e))
        listed[rel] = rule_index_ids(text)
    for rel in sorted(heads):
        old = guard_rule_names(before[rel], "merge base " + rel) if rel in before else set()
        for rule in sorted(emitted[rel] - old):
            others = [m for m in sorted(heads) if m != rel and rule in listed[m] and rule not in emitted[m]]
            if others:
                problems.append(
                    "%s gains the rule id `%s`, but the `Rule index:` of %s lists it. Move the rule to the family that "
                    "lists it. If the rule's family changed, move its index line too; a rule that fits no family takes a "
                    "new module. (decision guard-split-by-family)" % (rel, rule, ", ".join(others)))
            elif rule not in listed[rel]:
                problems.append(
                    "%s gains the rule id `%s`, but its `Rule index:` header section has no line for it. Add the line "
                    "`  %s  <what it refuses>` under `Rule index:` in that module's docstring, and make the section if "
                    "there is none. If the rule belongs to another family, move it to that module, or make a new one. "
                    "(decision guard-split-by-family)" % (rel, rule, rule))
    return problems


NEW_RULE_REMEDY = (
    "Rules pile up in guard.py, and then many open PRs edit that one file and meet in it. Put the rule in a family "
    "module, hooks/guard_<family>.py, as `hit(call)`, `shell_hit(call)` or `early_hit(call)` with a string literal "
    "rule id, and list the id under `Rule index:` in that module's docstring. (decision guard-split-by-family)")


def run_range(base: str, root: str = ROOT, say_ok: bool = True) -> int:
    """Judge where each new rule id is placed, against the merge base with `base`: 0 pass, 1 a new or unlistable id in
    hooks/guard.py or a family id placed wrong, 2 unknown."""
    import check_comment_narration as narration  # beside this file; imported here, so the plain audit never needs it
    import check_silent_undo as objects  # the one home of a `git cat-file --batch` reader

    rel = "hooks/guard.py"
    try:
        fork = narration.git("merge-base", base, "HEAD", cwd=root).strip()
        heads = {p: read(os.path.join(root, p))
                 for p in (os.path.relpath(full, root).replace(os.sep, "/") for full in guard_paths(root))}
        old_texts = {}
        with objects.borrowed(root, None) as blobs:  # one git process for every read at the merge base
            for path in sorted(set(heads) | {rel}):
                got = blobs.ask("%s:%s" % (fork, path), path)
                if got is not None:
                    old_texts[path] = got[2].decode("utf-8", "replace")
        if rel not in old_texts:
            raise narration.Unread("the merge base %s has no %s" % (fork[:12], rel))
        before = guard_rule_names(old_texts.pop(rel), "merge base " + rel)
        text = heads.pop(rel) if rel in heads else read(os.path.join(root, rel))
        unlisted = unlisted_rule_calls(text)
        placed = placement_problems(heads, old_texts)
    except (narration.Unread, objects.Unknown, OSError, UnicodeError, SyntaxError, ValueError) as e:
        print("rule_audit: UNKNOWN\n - hooks/guard*.py was not judged against %s: %s" % (base, " ".join(str(e).split())))
        return 2
    problems = ["%s:%d: %s() takes a rule id that is no string literal, so it cannot be listed. %s"
                % (rel, line, name, NEW_RULE_REMEDY) for line, name in unlisted]
    try:
        added = sorted(guard_rule_names(text, rel) - before)
    except ValueError as e:  # an f-string id: the line above names it
        added, problems = [], problems or [str(e)]
    problems += ["%s gains the rule id `%s`. %s" % (rel, rule, NEW_RULE_REMEDY) for rule in added]
    problems += placed
    if problems:
        print("rule_audit: FAIL")
        for p in problems:
            print(" - " + p)
        return 1
    if say_ok:
        print("rule_audit: OK. %s gains no rule id since %s." % (rel, fork[:12]))
    return 0


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", help="judge only where new guard rule ids are placed, against the merge base with this ref")
    ap.add_argument("--root", default=ROOT, help="the repo --base reads (default: this one)")
    args = ap.parse_args(argv)
    own = os.path.realpath(args.root) == ROOT  # the child table is this repo's: a --root fixture holds none
    if args.base:
        problems = child_problems(ROOT) if own else []
        code = run_range(args.base, os.path.abspath(args.root), say_ok=not problems)
        if problems:
            print("rule_audit: FAIL")
            for p in problems:
                print(" - " + p)
        sys.exit(1 if problems else code)
    for path in RULE_FILES:
        if not os.path.exists(os.path.join(ROOT, path)):
            print(f"rule_audit: FAIL\n - {path} does not exist.")
            sys.exit(1)
    if not os.path.exists(MAP_FILE):
        print("rule_audit: FAIL\n - lint/rule_mechanisms.json does not exist.")
        sys.exit(1)

    claude_text = rule_text()
    try:
        rule_map = json.loads(read(MAP_FILE))
    except Exception as e:
        print(f"rule_audit: FAIL\n - lint/rule_mechanisms.json is not valid JSON: {e}")
        sys.exit(1)

    workflow_text = read(WORKFLOW) if os.path.exists(WORKFLOW) else ""

    try:
        emitted_rule_ids(ROOT)  # an id the reader cannot list fails here, with its file:line
    except ValueError as e:
        print(f"rule_audit: FAIL\n - {e}")
        sys.exit(1)
    problems = check(claude_text, rule_map, guard_text(ROOT), workflow_text)
    problems += child_problems(ROOT) if own else []
    if problems:
        print("rule_audit: FAIL")
        for p in problems:
            print(" - " + p)
        sys.exit(1)

    anchors = claude_md_anchors(claude_text)
    rules = rule_map["rules"]
    unmechanized = sum(1 for s in anchors if rules[s]["mechanism"]["kind"] == "unmechanized")
    judgment = sum(1 for s in anchors if rules[s]["mechanism"]["kind"] == "judgment")
    print(
        f"rule_audit: OK. {len(anchors)} rule anchors, "
        f"{len(anchors) - unmechanized - judgment} name a mechanism that resolves, "
        f"{unmechanized} argue `unmechanized` (pinned at {UNMECHANIZED_EXPECTED}), "
        f"{judgment} are `judgment` (pinned at {JUDGMENT_EXPECTED})."
    )


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    main()
