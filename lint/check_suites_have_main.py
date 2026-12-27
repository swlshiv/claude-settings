#!/usr/bin/env python3
"""Fails when a test_*.py or *_test.py file defines a unittest.TestCase and never calls unittest.main.

Run directly, such a file does nothing: its cases never run, and the run reads as a pass. CI runs most
steps without bin/verdict, the one place that fails a run of zero tests, so a suite that loses its
`unittest.main()` call stays green and silent.

    python3 lint/check_suites_have_main.py [--root DIR]

DIR defaults to the repo root. A file counts when its name is test_*.py or *_test.py and it defines a
TestCase: a class with a base named *TestCase, or a base that reaches one through the repo's own files
(`_Bases`). It is clean when a run of the file reaches unittest.main (also a `main` imported from unittest
or an alias of the module), pytest.main, run_class (testing/cost_probe.py, the shared runner of one
TestCase class) or a TextTestRunner's run. The scan reads the syntax tree, so a TestCase named only in a
string or a comment is no class, and a script with no TestCase is no suite. A class with no `test*` or
`runTest` method that another file imports is an abstract base, not a suite. A file another runner imports
and runs is still a problem, unless ALLOWED names it with a reason.

Skips .git, node_modules and any `worktrees` folder under .claude (other checkouts, not this tree).

Such a file whose __main__ path calls run_cases (bare name or attribute) as a statement of its own is a
problem too: run_cases returns the number of failed cases, and a dropped value exits 0 on a failure.
Assigning it, passing it to sys.exit, or returning it is clean. A bare pytest.main(...) statement on that
path is a problem the same way: it exits 0 when a case fails and when there are no cases.

Exits 0 and prints nothing when clean. Exits 1 and prints one "<path>: <text>" line per finding (`findings`).
An unparseable file is a problem too, since an unread file is never clean.

lint/compliance_probes.py `probe_suites` reads a child repo with `findings`, with `started` (how the
child's own commands start each file) and with `flags` (a runner flag that lets a run of zero cases pass).
"""
import ast
import builtins
import gc
import json
import os
import pkgutil
import posixpath
import re
import sys
import sysconfig

# Repo-relative path (forward slashes) -> why the file may define a TestCase and never call unittest.main.
ALLOWED = {}

SKIP_DIRS = {".git", "node_modules", "__pycache__"}
RUN_CLASS = "run_class"  # testing/cost_probe.py run_class(case_class), the one home of running one TestCase class
RUN_CASES = "run_cases"  # hooks/case_runner_test.py run_cases(cases): returns the number of failed cases
DROPPED = "calls run_cases as a bare statement: its return value is dropped, so a failed case still exits 0"
SUFFIX = "defines a TestCase but never calls unittest.main"
DROPPED_PYTEST = ("calls pytest.main as a bare statement: its exit code is dropped, so a failed case or a run of no cases "
                  "still exits 0. Pass it to sys.exit")
def _stdlib_names():
    """The standard library's top names. Python 3.9 has no list of them, so there they are read from its folders."""
    named = getattr(sys, "stdlib_module_names", None)
    if named:
        return named
    lib = sysconfig.get_paths()["stdlib"]
    found = pkgutil.iter_modules([lib, os.path.join(lib, "lib-dynload")])
    return frozenset(sys.builtin_module_names) | {module.name for module in found}


STDLIB = _stdlib_names()
NO_RUNNER = "its __main__ block calls no runner this check knows. Call unittest.main() there"
NO_BASE = ("base %s of class %s is not in this repo, so its cases cannot be told. "
           "Add unittest.main() under a __main__ block")
UNREAD = "cannot be read or parsed (%s)"


def _nodes(tree):
    """ast.walk(tree) as a list, walked once per tree: the readers below ask for it many times."""
    if not hasattr(tree, "walked_nodes"):
        tree.walked_nodes = list(ast.walk(tree))[1:]  # without the module: no cycle back to the tree
    return tree.walked_nodes


def _is_testcase_base(node):
    if isinstance(node, ast.Attribute):
        return node.attr.endswith("TestCase")
    return isinstance(node, ast.Name) and node.id.endswith("TestCase")


def _unittest_main_names(tree):
    """Names bound to unittest.main by `from unittest import main [as x]`."""
    names = set()
    for node in _nodes(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "unittest" and node.level == 0:
            for alias in node.names:
                if alias.name == "main":
                    names.add(alias.asname or alias.name)
    return names


def _dotted(node):
    """["a", "b", "C"] of the expression `a.b.C`, else None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    return [node.id] + parts[::-1] if isinstance(node, ast.Name) else None


def _is_test_name(name):
    return name.startswith("test") or name == "runTest"


def _own_tests(node):
    for stmt in node.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_test_name(stmt.name):
            return True
        if isinstance(stmt, ast.Assign) and any(isinstance(t, ast.Name) and _is_test_name(t.id) for t in stmt.targets):
            return True
    return False


class _Index:
    """The tracked .py files of one tree, each parsed once, when a reader first asks for it."""

    def __init__(self, root, files):
        self.root = root
        self.files = [rel for rel in files if rel.endswith(".py")]
        self.known = set(self.files)
        self._trees, self._bound, self._imports = {}, {}, None

    def source(self, rel):
        """(tree, None), or (None, why it cannot be read)."""
        if rel not in self._trees:
            try:
                with open(os.path.join(self.root, *rel.split("/")), encoding="utf-8-sig") as f:
                    self._trees[rel] = (ast.parse(f.read(), filename=rel), None)
            except (OSError, SyntaxError, ValueError) as e:
                self._trees[rel] = (None, str(e))
        return self._trees[rel]

    def forget(self, rel):
        self._trees.pop(rel, None)
        self._bound.pop(rel, None)

    def modules(self, dotted, level, rel):
        """The files that `dotted` names in an import of the file `rel`. A file in the same folder wins."""
        parts = [p for p in dotted.split(".") if p]
        folder = posixpath.dirname(rel)
        if level:
            for _ in range(level - 1):
                folder = posixpath.dirname(folder)
        stem = "/".join(parts)
        tails = [stem + ".py", stem + "/__init__.py"] if stem else ["__init__.py"]
        near = [posixpath.join(folder, t) for t in tails]
        found = [n for n in near if n in self.known]
        if found or level or not parts or parts[0] in STDLIB:
            return found[:1]
        return [f for f in self.files if any(f == t or f.endswith("/" + t) for t in tails)]

    def bindings(self, rel):
        """{name: [what it is bound to]} of the file `rel`: its classes, imports and rebinds. "*" lists star imports."""
        if rel not in self._bound:
            tree, out, classes = self.source(rel)[0], {}, {}

            def bind(name, what):
                out.setdefault(name, []).append(what)

            def statements(body):
                for node in body:
                    if isinstance(node, ast.ClassDef):
                        bind(node.name, ("class", node))
                    elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
                        for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                            pairs = [(target, node.value)]
                            if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple) \
                                    and len(target.elts) == len(node.value.elts):
                                pairs = list(zip(target.elts, node.value.elts))
                            for left, right in pairs:
                                if isinstance(left, ast.Name):
                                    bind(left.id, ("alias", right))
                    elif isinstance(node, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
                        for part in ("body", "orelse", "finalbody"):
                            statements(getattr(node, part, []))
                        for handler in getattr(node, "handlers", []):
                            statements(handler.body)

            for node in _nodes(tree) if tree else []:
                if isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        if alias.name == "*":
                            bind("*", ("star", node.module or "", node.level))
                        else:
                            bind(alias.asname or alias.name, ("from", node.module or "", node.level, alias.name))
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        bind(alias.asname or top, ("import", alias.name if alias.asname else top))
                elif isinstance(node, ast.ClassDef):
                    classes.setdefault(node.name, []).append(("class", node))
            statements(tree.body if tree else [])
            for name, found in classes.items():  # a class in a function, when nothing at module level has its name
                out.setdefault(name, found)
            self._bound[rel] = out
        return self._bound[rel]

    def imported(self, rel, name):
        """True when another file imports the class `name` of the file `rel`."""
        stem = posixpath.basename(rel)[:-3]
        for other in self.files:
            if other == rel:
                continue
            try:
                with open(os.path.join(self.root, *other.split("/")), "rb") as f:
                    if stem.encode() not in f.read():
                        continue
            except OSError:
                continue
            tree = self.source(other)[0]
            for node in _nodes(tree) if tree else []:
                if isinstance(node, ast.ImportFrom):
                    if rel in self.modules(node.module or "", node.level, other) \
                            and any(a.name in (name, "*") for a in node.names):
                        return True
                    for a in node.names:  # `from pkg import mod` + `mod.Name`
                        dotted = (node.module + "." if node.module else "") + a.name
                        if rel in self.modules(dotted, node.level, other) and _attribute_of(tree, a.asname or a.name, name):
                            return True
                elif isinstance(node, ast.Import):
                    for a in node.names:
                        if rel in self.modules(a.name, 0, other) and _attribute_of(tree, a.asname or a.name, name):
                            return True
        return False


def _attribute_of(tree, module, name):
    wanted = module.split(".") + [name]
    return any(isinstance(n, ast.Attribute) and _dotted(n) == wanted for n in _nodes(tree))


class _Bases:
    """What a base class is, followed through the file and the repo's own modules. Each answer is
    (testcase, tests): testcase is True, False, or None when the class is not in the repo; tests is True
    when it may hand down a test method."""

    def __init__(self, index):
        self.index = index

    def of_class(self, rel, node, seen):
        testcase, tests = False, _own_tests(node)
        for base in node.bases:
            found, inherited = self.of_expr(rel, base, seen)
            tests = tests or inherited
            if found:
                testcase = True
            elif found is None and testcase is False:
                testcase = None
        return testcase, tests

    def of_expr(self, rel, expr, seen):
        if isinstance(expr, ast.Subscript):
            expr = expr.value
        parts = _dotted(expr)
        if parts is None:
            return None, True
        found = self.of_name(rel, parts, seen)
        if _is_testcase_base(expr):  # the name alone says TestCase, and a repo class of that name may hand down tests
            return True, bool(found[0]) and found[1]
        return found

    def of_name(self, rel, parts, seen):
        key = (rel, tuple(parts))
        if key in seen:
            return False, False
        seen = seen | {key}
        name, rest = parts[0], parts[1:]
        bound = self.index.bindings(rel)
        found = [self.of_binding(rel, what, rest, seen) for what in bound.get(name, [])]
        if not found and not rest:
            for _, module, level in bound.get("*", []):
                for target in self.index.modules(module, level, rel):
                    if name in self.index.bindings(target):
                        found.append(self.of_name(target, parts, seen))
        if not found:
            return (False, False) if not rest and hasattr(builtins, name) else (None, True)
        return self.merge(found)

    @staticmethod
    def merge(found):
        if any(f[0] for f in found):
            return True, any(f[1] for f in found if f[0])
        if any(f[0] is None for f in found):
            return None, True
        return False, any(f[1] for f in found)

    def of_binding(self, rel, what, rest, seen):
        if what[0] == "class":
            return self.of_class(rel, what[1], seen) if not rest else (None, True)
        if what[0] == "alias":
            value = what[1]
            parts = _dotted(value.value if isinstance(value, ast.Subscript) else value)
            if parts is None:
                return None, True
            return self.of_name(rel, parts + rest, seen)
        if what[0] == "import":
            return self.of_module(rel, what[1].split(".") + rest, 0, seen)
        _, module, level, original = what
        return self.of_module(rel, [p for p in module.split(".") if p] + [original] + rest, level, seen)

    def of_module(self, rel, path, level, seen):
        """The class that the dotted `path` names: the longest prefix that is a module, then names inside it."""
        for cut in range(len(path) - 1, -1, -1):
            targets = self.index.modules(".".join(path[:cut]), level, rel) if cut or level else []
            if targets:
                return self.merge([self.of_name(t, path[cut:], seen) for t in targets])
        if path and path[0] in STDLIB and not level:
            return False, False
        return None, True


def _testcases(tree, rel, index):
    """(cases, unknown) of one test file. cases: each TestCase class as (node, has tests). unknown: (base,
    class) of the first class with a test method whose base is not in the repo, else None."""
    bases, cases, unknown = _Bases(index), [], None
    patched = any(isinstance(n, ast.Name) and n.id in ("load_tests", "setattr")
                  or isinstance(n, ast.FunctionDef) and n.name == "load_tests" for n in _nodes(tree))
    for node in _nodes(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        testcase, tests = bases.of_class(rel, node, frozenset())
        if testcase:
            cases.append((node, tests or patched))
        elif testcase is None and _own_tests(node) and unknown is None:
            for base in node.bases:
                if bases.of_expr(rel, base, frozenset())[0] is None:
                    unknown = (".".join(_dotted(base) or ["?"]), node.name)
                    break
    return cases, unknown


def _name_test(test):
    """True or False when `test` compares __name__ with a text, as its value in a direct run. Else None."""
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1):
        return None
    operands = [test.left, test.comparators[0]]
    if not any(isinstance(o, ast.Name) and o.id == "__name__" for o in operands):
        return None
    other = [o for o in operands if not (isinstance(o, ast.Name) and o.id == "__name__")]
    if len(other) != 1:
        return None
    value, op = other[0], test.ops[0]
    if isinstance(value, ast.Constant):
        same = value.value == "__main__"
    elif isinstance(value, (ast.Tuple, ast.List, ast.Set)) and all(isinstance(e, ast.Constant) for e in value.elts):
        same = any(e.value == "__main__" for e in value.elts)
    else:
        return None
    if isinstance(op, (ast.Eq, ast.In)):
        return same
    return not same if isinstance(op, (ast.NotEq, ast.NotIn)) else None


def _is_main_guard(node):
    """True for an `if` whose body a direct run takes because of `__name__`, as `if __name__ == "__main__":`."""
    return isinstance(node, ast.If) and _name_test(node.test) is True


def _reached_nodes(nodes):
    """Nodes that run when these statements run directly: not inside a nested def, class or lambda, and not
    in the body of an `if False:`/`if 0:` or of a test that is false for __main__ (its else branch still runs)."""
    for node in nodes:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(node, ast.If) and (_name_test(node.test) is False
                                         or isinstance(node.test, ast.Constant) and not node.test.value):
            yield node.test
            yield from _reached_nodes(node.orelse)
            continue
        yield node
        yield from _reached_nodes(ast.iter_child_nodes(node))


def _is_text_runner(node):
    if not isinstance(node, ast.Call):
        return False
    made = node.func
    return (isinstance(made, ast.Attribute) and made.attr == "TextTestRunner") \
        or (isinstance(made, ast.Name) and made.id == "TextTestRunner")


def _runner_names(tree):
    """(modules whose `main` runs tests, names that hold a TextTestRunner)."""
    modules, runners = {"unittest", "pytest"}, set()
    for node in _nodes(tree):
        if isinstance(node, ast.Import):
            modules |= {a.asname for a in node.names if a.asname and a.name in ("unittest", "pytest")}
        elif isinstance(node, ast.Assign) and _is_text_runner(node.value):
            runners |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    return modules, runners


def _is_runner_call(func, bare, modules, runners):
    """unittest.main(...) or pytest.main(...), a `main` imported from unittest, run_class(...), or a
    TextTestRunner's run, made in place or held in a name."""
    if isinstance(func, ast.Attribute):
        if func.attr == "main" and isinstance(func.value, ast.Name) and func.value.id in modules:
            return True
        if func.attr == RUN_CLASS:
            return True
        if func.attr == "run":
            return _is_text_runner(func.value) or (isinstance(func.value, ast.Name) and func.value.id in runners)
        return False
    return isinstance(func, ast.Name) and func.id in bare | {RUN_CLASS}


def _main_path_nodes(tree):
    """Every node a direct run reaches: the module's statements, with each `__main__` block, and the body of
    each module-level function they call or name (a case list handed to a runner). A function nothing calls
    or names, or `if False:`, never runs."""
    functions = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    bodies = [tree.body]
    seen = set()
    for body in bodies:  # bodies grows as called or named functions are found
        for node in _reached_nodes(body):
            yield node
            if isinstance(node, ast.Name) and node.id in functions and node.id not in seen:
                seen.add(node.id)
                bodies.append(functions[node.id].body)


def _calls_main(tree):
    """True when a direct run reaches a test runner."""
    bare = _unittest_main_names(tree)
    modules, runners = _runner_names(tree)
    return any(isinstance(n, ast.Call) and _is_runner_call(n.func, bare, modules, runners) for n in _main_path_nodes(tree))


def _is_run_cases_call(node):
    func = node.func
    return (isinstance(func, ast.Name) and func.id == RUN_CASES) or (isinstance(func, ast.Attribute) and func.attr == RUN_CASES)


def _drops_run_cases_result(tree):
    """True when the __main__ path calls run_cases as a statement of its own: the failure count it returns is
    dropped, so a failed case or "no cases ran" still exits 0."""
    return any(isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and _is_run_cases_call(n.value)
               for n in _main_path_nodes(tree))


def _drops_pytest_result(tree):
    """True when the __main__ path calls pytest.main as a statement of its own: its exit code is dropped."""
    names = {"pytest"} | {a.asname for n in _nodes(tree) if isinstance(n, ast.Import)
                          for a in n.names if a.asname and a.name == "pytest"}
    for node in _main_path_nodes(tree):
        func = node.value.func if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) else None
        if isinstance(func, ast.Attribute) and func.attr == "main" and isinstance(func.value, ast.Name) \
                and func.value.id in names:
            return True
    return False


def walk(root):
    """Every .py file under `root`, `/` separated, SKIP_DIRS and .claude/worktrees aside."""
    for folder, dirs, files in os.walk(root):
        rel_folder = os.path.relpath(folder, root).replace(os.sep, "/")
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (d == "worktrees" and rel_folder == ".claude"))
        for name in sorted(files):
            if name.endswith(".py"):
                yield name if rel_folder == "." else rel_folder + "/" + name


def is_test_file(rel):
    name = posixpath.basename(rel)
    return name.endswith("_test.py") or (name.startswith("test_") and name.endswith(".py"))


def findings(root, files=None, also=()):
    """[(path, kind, text)] over the test-named files of `files` (tracked paths; None walks `root`) and the
    .py paths in `also`. Kinds:
      no-main   a TestCase, and a direct run reaches no runner
      unsure    its __main__ block reaches no known runner, or a base is not in the repo
      abstract  its TestCase classes hold no test and another file imports each one (no problem on its own)
      unread    the file cannot be read or parsed
      dropped   a run_cases result is dropped
      dropped-pytest  a pytest.main exit code is dropped
    """
    # A syntax tree holds no cycle, and the collector re-scans every node each time: it more than doubles the parse.
    paused = gc.isenabled()
    gc.disable()
    try:
        return _findings(root, files, also)
    finally:
        if paused:
            gc.enable()


def _findings(root, files, also):
    index = _Index(root, list(walk(root)) if files is None else files)
    found = []
    for rel in index.files:
        if rel in ALLOWED or not (is_test_file(rel) or rel in also):
            continue
        tree, why = index.source(rel)
        if tree is None:
            found.append((rel, "unread", UNREAD % why))
            continue
        cases, unknown = _testcases(tree, rel, index)
        if (cases or unknown) and not _calls_main(tree):
            if not cases:
                found.append((rel, "unsure", NO_BASE % unknown))
            elif not any(tests for _, tests in cases) and _all_imported(index, rel, cases):
                found.append((rel, "abstract", SUFFIX))
            elif any(_is_main_guard(n) for n in _reached_nodes(tree.body)):
                found.append((rel, "unsure", NO_RUNNER))
            else:
                found.append((rel, "no-main", SUFFIX))
        if _drops_run_cases_result(tree):
            found.append((rel, "dropped", DROPPED))
        if _drops_pytest_result(tree):
            found.append((rel, "dropped-pytest", DROPPED_PYTEST))
        index.forget(rel)  # a few hundred kept trees make each garbage collection slow
    return found


def _all_imported(index, rel, cases):
    """True when each TestCase class is imported by another file, or is a base of a class in its own file."""
    used = {(_dotted(b) or ["?"])[-1] for node, _ in cases for b in node.bases}
    return all(node.name in used or index.imported(rel, node.name) for node, _ in cases)


def problems(root):
    """A list of "<path>: ..." strings, one per finding that fails the parent repo."""
    return ["%s: %s" % (rel, text) for rel, kind, text in findings(root) if kind != "abstract"]


# How a child starts a test file. A command is (words, path, line, folder); folder is where it runs from.
PYTHON_WORD = re.compile(r"^(?:python(?:\d+(?:\.\d+)?)?(?:\.exe)?|py|\$[({]?(?:PYTHON\d?|PY)[)}]?)$", re.I)
PRINTS = {"echo", "printf", "grep", "rg"}  # a command whose words are text to it
BEFORE_WORDS = {"do", "then", "else", "!", "time", "env", "nice", "sudo", "exec", "verdict", "compile-queue", "run", "--",
                "timeout", "poetry", "uv", "pipenv", "npx", "xvfb-run"}  # words that may stand before the command
# Words that lead on to the command a flag belongs to, so that `if grep` and `git grep` are a grep.
SHELL_LEADS = {"if", "elif", "while", "until"}
LEAD_WORDS = SHELL_LEADS | {"git", "xargs"}
RUN_KEY = re.compile(r"^([ \t]*(?:- )?)run:[ \t]*(.*)$")
FOLD_MARK = re.compile(r"^>[+-]?\d?[ \t]+")  # left in front of a folded `run:` that uncommented() joined
BLOCK_MARK = re.compile(r"^[|>][+-]?\d?$")
WORKDIR = re.compile(r"^[ \t]*(?:- )?working-directory:[ \t]*[\"']?([^\"'\s]+)")
PYTEST_VALUE_FLAGS = {"-k", "-m", "-c", "-p", "-o", "-n", "--maxfail", "--tb", "--rootdir", "--ignore", "--deselect",
                      "--junitxml", "--cov", "--cov-report", "--durations", "--timeout"}
UNITTEST_VALUE_FLAGS = {"-k", "-s", "-p", "-t", "--start-directory", "--pattern", "--top-level-directory"}
PYTEST_SETTINGS = ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini")


def run_scripts(text):
    """[(line number, script, working-directory or "", line number of its `run:`)] of each `run:` of an
    uncommented workflow or action, one entry per script line."""
    lines, out, at = text.split("\n"), [], 0
    while at < len(lines):
        found = RUN_KEY.match(lines[at])
        if not found:
            at += 1
            continue
        column, value = len(found.group(1)), found.group(2).strip()
        folder, step = _step_folder(lines, at, column), at + 1
        if BLOCK_MARK.match(value):
            at += 1
            while at < len(lines) and (not lines[at].strip() or len(lines[at]) - len(lines[at].lstrip()) > column):
                out.append((at + 1, lines[at].strip(), folder, step))
                at += 1
            continue
        value = FOLD_MARK.sub("", value)
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out.append((at + 1, value, folder, step))
        at += 1
    return out


def _step_folder(lines, at, column):
    """The `working-directory:` of the step that holds the `run:` key at line `at`, column `column`."""
    for step in (-1, 1):
        i = at + step if step == 1 else at
        while 0 <= i < len(lines):
            line = lines[i]
            indent = len(line) - len(line.lstrip(" "))
            dash = line.lstrip().startswith("- ")
            if line.strip() and indent + 2 * dash < column:
                break
            found = WORKDIR.match(line)
            if found and indent + 2 * dash == column:
                return found.group(1)
            if dash and indent + 2 == column and (step == -1 or i != at):
                break  # the step's first line going up, or the next step going down
            i += step
    return ""


def logical_lines(text):
    """`text` with each backslash-continued line joined onto its first line, and the line count kept."""
    out, held = [], []
    for line in text.split("\n"):
        if line.endswith("\\"):
            held.append(line[:-1])
            continue
        out.append(" ".join(held + [line]))
        out += [""] * len(held)
        held = []
    return "\n".join(out + [" ".join(held)] if held else out)


HELD_SPACE = "\x01"  # a blank inside quotes: command_words splits at every blank, so it is hidden from it
# A quoted text with no substitution in it. A quote after a letter or a digit is an apostrophe and opens none.
QUOTED = re.compile(r"""(?<![A-Za-z0-9])(["'])((?:(?!\1|\$\(|`)[^\n])*)\1""")


def hold_quoted(script):
    """`script` with each blank inside quotes held as HELD_SPACE. A word read from it goes through `release`."""
    return QUOTED.sub(lambda m: m.group(0).replace(" ", HELD_SPACE).replace("\t", HELD_SPACE), script)


def release(words):
    return [w.replace(HELD_SPACE, " ") for w in words]


def _command_at(words, before=BEFORE_WORDS):
    """The index of the command word of one command: past assignments, wrappers and their flags."""
    for at, word in enumerate(words):
        bare = word.lstrip("@-+") if word != "--" else word
        if "=" in bare and re.match(r"^[A-Za-z_]\w*=", bare):
            continue
        if posixpath.basename(bare) in before or word.startswith("-") and at or word.isdigit():
            continue
        return at
    return None


def _norm(folder, path):
    joined = posixpath.normpath(posixpath.join(folder, path))
    return "" if joined == "." else joined


def _resolve(folder, path, files):
    """The tracked file that `path` names from `folder`: there, else the one tracked path that ends with it."""
    path = re.sub(r"^(?:\$\{\{[^}]*\}\}|\$\w+|\$\{\w+\}|\$\(\w+\))/", "", path)
    near = _norm(folder, path)
    if near in files:
        return near
    tail = _norm("", path)
    found = [f for f in files if f == tail or f.endswith("/" + tail)]
    return found[0] if len(found) == 1 else None


def _glob(pattern):
    """A regex of a path glob: `*` stays in one folder, `**` crosses folders."""
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", pattern)
    forms = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(forms.get(p, re.escape(p)) for p in parts) + r"\Z")


def _under(rel, folder):
    return not folder or rel.startswith(folder + "/")


def _discovered(files, start, pattern):
    """The files `unittest discover` loads: named by `pattern`, under `start`, each folder between a package."""
    match = _glob(pattern)
    found = []
    for rel in files:
        if not rel.endswith(".py") or not _under(rel, start) or not match.match(posixpath.basename(rel)):
            continue
        folder = posixpath.dirname(rel)
        while folder != start and posixpath.join(folder, "__init__.py") in files:
            folder = posixpath.dirname(folder)
        if folder == start:
            found.append(rel)
    return found


def _unittest_loads(args, folder, files):
    values, plain, at = {}, [], 0
    while at < len(args):
        if args[at] in UNITTEST_VALUE_FLAGS and at + 1 < len(args):
            values[args[at].lstrip("-")[0]] = args[at + 1]
            at += 1
        elif not args[at].startswith("-"):
            plain.append(args[at])
        at += 1
    if not plain or plain[0] == "discover":
        rest = plain[1:]
        start = values.get("s") or (rest[0] if rest else ".")
        pattern = values.get("p") or (rest[1] if len(rest) > 1 else "test*.py")
        return _discovered(files, _norm(folder, start), pattern)
    found = []
    for name in plain:
        if name.endswith(".py"):
            found.append(_resolve(folder, name, files))
            continue
        parts = name.split(".")
        for cut in range(len(parts), 0, -1):  # the tail past the module names a class or a case
            rel = _resolve(folder, "/".join(parts[:cut]) + ".py", files)
            if rel:
                found.append(rel)
                break
    return [f for f in found if f]


def _testpaths(text):
    """The paths of a `testpaths` setting in an ini or a TOML file, or [] with none."""
    found = re.search(r"(?m)^[ \t]*testpaths[ \t]*[=:][ \t]*(\[[^\]]*\]|[^\n]*(?:\n[ \t]+[^\n]*)*)", text)
    return re.findall(r"""[^\s,\[\]"']+""", re.sub(r"#[^\n]*", "", found.group(1))) if found else []


def _pytest_loads(args, folder, files, testpaths):
    """`testpaths`: {folder of a settings file: its testpaths}, which a run from that folder with no path loads."""
    paths, at = [], 0
    while at < len(args):
        if args[at] in PYTEST_VALUE_FLAGS:
            at += 1
        elif not args[at].startswith("-"):
            paths.append(args[at].split("::")[0])
        at += 1
    found = []
    nears = []
    for path in paths or testpaths.get(folder) or ["."]:
        near = _norm(folder, path)
        if "*" in near or "?" in near:  # pytest expands a glob in testpaths, the shell one in a command
            match = _glob(near)
            nears += sorted(p for p in set(files) | _folders(files) if match.match(p))
        else:
            nears.append(near)
    for near in nears:
        if near in files:
            found.append(near)
        else:
            found += [f for f in files if _under(f, near) and is_test_file(f)]
    return found


def _folders(files):
    """Each folder that holds a file of `files`."""
    return {f.rsplit("/", i)[0] for f in files for i in range(1, f.count("/") + 1)}


def _own_runner_loads(tree, runner, files):
    """The files a runner script of the repo's own loads, when it fails a run that lost cases: it calls
    loadTestsFrom* or discover, and it compares countTestCases() or testsRun. It holds the glob and the
    folder of what it loads as text."""
    nodes = _nodes(tree)
    called = {(_dotted(n.func) or [""])[-1] if not isinstance(n.func, ast.Attribute) else n.func.attr
              for n in nodes if isinstance(n, ast.Call)}
    discovers = "discover" in called
    if not (discovers or any(c.startswith("loadTestsFrom") for c in called)):
        return []
    tests = [n for n in nodes if isinstance(n, ast.Compare)]
    tests += [n.test for n in nodes if isinstance(n, (ast.If, ast.IfExp))]
    tests += [n.operand for n in nodes if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not)]
    if not any(isinstance(m, ast.Attribute) and m.attr in ("countTestCases", "testsRun")
               for t in tests for m in ast.walk(t)):
        return []
    texts = {n.value for n in nodes if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    patterns = [_glob(t) for t in texts if "*" in t and t.endswith(".py") and "\n" not in t]
    if not patterns and discovers:
        patterns = [_glob("test*.py")]
    home = posixpath.dirname(runner)
    folders = {_norm(base, t) for t in texts if t and not t.startswith(("/", ".")) for base in ("", home)}
    folders = (folders & _folders(files)) or {home}
    return [f for f in files if any(p.match(posixpath.basename(f)) for p in patterns) and any(_under(f, d) for d in folders)]


def _runner_loads(index, runner, files):
    """_own_runner_loads of the script `runner`. It is parsed only when its text names a loader call."""
    try:
        with open(os.path.join(index.root, *runner.split("/")), "rb") as f:
            text = f.read()
    except OSError:
        return []
    if b"loadTestsFrom" not in text and b"discover" not in text:
        return []
    tree = index.source(runner)[0]
    loads = _own_runner_loads(tree, runner, sorted(files)) if tree else []
    index.forget(runner)
    return [rel for rel in loads if rel != runner]


def started(root, commands, files):
    """{tracked .py: (mode, "path:line")} of each file that a command starts. mode is "direct" (python runs
    the file itself) or "loader" (a runner that fails a run of no cases loads it). Direct wins.
    `commands`: (words, path, line, folder, script) rows, in file order; `script` names the shell that a
    `cd` or a `for` of the row lasts in. A row's words are one command."""
    index, found, state, runners = _Index(root, files), {}, {}, {}
    files = set(files)
    vouches = True  # pytest: a repo that renames what it collects is not read
    testpaths = {}
    for name in sorted(files):
        if posixpath.basename(name) in PYTEST_SETTINGS:
            try:
                with open(os.path.join(root, *name.split("/")), encoding="utf-8") as f:
                    text = f.read()
            except (OSError, ValueError):
                vouches = False
                continue
            vouches = vouches and not re.search(r"(?m)^[ \t]*python_files\b", text)
            if _testpaths(text):
                testpaths.setdefault(posixpath.dirname(name), _testpaths(text))

    def note(rel, mode, where):
        if rel and rel.endswith(".py") and (rel not in found or mode == "direct" and found[rel][0] == "loader"):
            found[rel] = (mode, where)

    def direct(rel, where):
        """Python runs `rel` itself. What it loads, as a runner of the repo's own, a loader runs."""
        if not (rel and rel.endswith(".py")):
            return
        note(rel, "direct", where)
        if rel not in runners:
            runners[rel] = _runner_loads(index, rel, files)
        for loaded in runners[rel]:
            note(loaded, "loader", where)

    def module_file(cwd, module):
        """The tracked file that `python -m module` runs, or None. A standard library name is its own unless
        the folder holds that file."""
        stem = module.replace(".", "/")
        for path in (stem + ".py", stem + "/__main__.py"):
            near = _norm(cwd, path)
            if near in files:
                return near
            if module.split(".")[0] not in STDLIB and _resolve(cwd, path, files):
                return _resolve(cwd, path, files)
        return None

    for words, path, line, folder, script in commands:
        here = state.setdefault(script, {"cwd": folder, "loops": {}})
        where, at = "%s:%d" % (path, line), _command_at(words, BEFORE_WORDS | SHELL_LEADS)
        if at is None:
            continue
        name, rest = posixpath.basename(words[at].lstrip("@-+")), words[at + 1:]
        cwd = here["cwd"]
        if name == "cd" and rest:
            here["cwd"] = _norm(cwd, rest[0])
            continue
        if name == "for" and len(rest) > 2 and rest[1] == "in":
            here["loops"][rest[0]] = rest[2:]
            continue
        if name in PRINTS:
            continue
        if words[at].startswith("./"):
            direct(_resolve(cwd, words[at], files), where)
        if name in ("pytest", "py.test"):
            for rel in _pytest_loads(rest, cwd, files, testpaths) if vouches else []:
                note(rel, "loader", where)
            continue
        python = next((i for i, w in enumerate(words) if PYTHON_WORD.match(posixpath.basename(w.lstrip("@-+")) or w)), None)
        if python is None or PRINTS & set(words[:python]):
            continue
        args, at = words[python + 1:], 0
        while at < len(args) and args[at].startswith("-") and args[at] not in ("-m", "-c"):
            at += 2 if args[at] in ("-X", "-W") else 1
        if at >= len(args) or args[at] == "-c":
            continue
        if args[at] == "-m":
            module, after = args[at + 1:at + 2], args[at + 2:]
            if module == ["unittest"]:
                for rel in _unittest_loads(after, cwd, files):
                    note(rel, "loader", where)
            elif module == ["pytest"]:
                for rel in _pytest_loads(after, cwd, files, testpaths) if vouches else []:
                    note(rel, "loader", where)
            elif module:
                direct(module_file(cwd, module[0]), where)
            continue
        operand = args[at]
        loop = re.match(r"^\$\{?(\w+)\}?$", operand)
        if loop and loop.group(1) in here["loops"]:
            for pattern in here["loops"][loop.group(1)]:
                match = _glob(_norm(cwd, pattern))
                for rel in files:
                    if match.match(rel):
                        note(rel, "direct", where)
            continue
        direct(_resolve(cwd, operand, files), where)
    return found


# A flag that lets a run of zero cases pass.
ZERO_FLAGS = ("--pass-with-no-tests", "--passWithNoTests")
ZERO_KEY = "passWithNoTests"
ZERO_CONFIG = re.compile(r"(^|/)(vitest|vite|jest)(\.[\w-]+)*\.(config|workspace)(\.[\w-]+)*\.([cm]?[jt]s|json)$")
FLAG_GAP = "line %d sets %s, so a run of zero cases passes. Remove it"
FLAG_UNKNOWN = "line %d sets " + ZERO_KEY + " to an expression. Write false, or remove it"


def flag_grade(value, line, flag):
    """(kind, text) of one setting of a flag to `value`, or None when it is off."""
    if value == "false":
        return None
    return ("gap", FLAG_GAP % (line, flag)) if value in ("", "true") else ("unknown", FLAG_UNKNOWN % line)


def command_flags(words):
    """[(flag, value)] of each zero-case flag one command passes. When the command word is in PRINTS, a flag
    after it is text. An argument of that name is no command."""
    at = _command_at(words, BEFORE_WORDS | LEAD_WORDS)
    if at is not None and posixpath.basename(words[at].lstrip("@-+")) in PRINTS:
        words = words[:at]
    parts = (word.partition("=") for word in words)
    return [(flag, value) for flag, _, value in parts if flag in ZERO_FLAGS]


def _is_object_key(before):
    """True when the code that follows `before` starts a property of an object literal."""
    if not before.rstrip().endswith(("{", ",")):
        return False
    depth = 0
    for char in reversed(before):
        if char in ")]}":
            depth += 1
        elif char in "([{":
            if not depth:
                return char == "{"
            depth -= 1
    return False


def config_flags(rel, text):
    """[(kind, text)] of passWithNoTests in a vitest, vite or jest config, or in a package.json."""
    found = []
    if rel.endswith("package.json") or rel.endswith(".json"):
        try:
            data = json.loads(text)
        except ValueError:
            return [("unknown", UNREAD % "not JSON" + ". Fix the file")]
        lines = [text.count("\n", 0, m.start()) + 1 for m in re.finditer('"%s"' % ZERO_KEY, text)]
        stack, values = [data], []
        while stack:
            node = stack.pop(0)
            if isinstance(node, dict):
                values += [v for k, v in node.items() if k == ZERO_KEY]
                stack[:0] = [v for k, v in node.items() if k != "scripts"]
            elif isinstance(node, list):
                stack[:0] = node
        found = [flag_grade(json.dumps(v), line, ZERO_KEY) for v, line in zip(values, lines)]
    else:
        from check_agent_models import js_code_only  # the one home of a JS read that skips strings and comments
        code = js_code_only(text)
        for m in re.finditer(r"""(["']?)\b%s\b\1""" % ZERO_KEY, text):
            if code[m.start()] != text[m.start()]:
                continue
            line = text.count("\n", 0, m.start()) + 1
            after = code[m.end():]
            value = re.match(r"\s*:\s*([^,}\n]*)", after)
            if value:
                found.append(flag_grade(value.group(1).strip() or "a string", line, ZERO_KEY))
            elif not m.group(1) and re.match(r"\s*[,}]", after) and _is_object_key(code[:m.start()]):
                found.append(flag_grade("shorthand", line, ZERO_KEY))
    return [f for f in found if f]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if "--root" in argv:
        root = argv[argv.index("--root") + 1]
    found = problems(root)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
