"""Reads Python for lint/shared_picker.py, on `ast` and `tokenize`. Python 3.9.

`read(src, path)` answers {"strings", "paths", "imports", "folders", "reads", "setup", "broken"} of one file at repo
path `path`:
  strings  the string literals that are no docstring, no part of a path joined from literals and no text of an f-string
           with a field, plus each path joined from literals after a base the file does not give.
  paths    the repo paths built from `__file__` and literals.
  imports  (level, dotted module, names) of each import statement, each `import_module` of a literal and each
           `"-m", "a.b"` pair of a list or tuple, which runs a package's `__main__`.
  folders  what the file puts on `sys.path` (`insert`, `append`, `extend`, `+=`), as ("path", repo path) or
           ("lit", text).
  reads    the entries of the `# reads:` comments alone on their line.
  setup    (entry, words) of each entry of the `# setup only: <entry> ...; words: <word>, ...` comments alone on their
           line. What they mean: lint/shared_picker.py.
  loaders  {name: position} of each top-level function that hands that parameter to `import_module` or `__import__`.
  skips    the top-level names that only a `unittest.skip`, `skipIf` or `skipUnless` call binds: such a decorator
           registers nothing.
  plain    False when the file can run or register something that no used name shows. What is plain: an import; a
           constant or an assignment to names; an `if __name__ == "__main__":` block; a function or a class, whose
           class body holds only these; a class with no keyword and no base but `object`, `unittest.TestCase` or a
           built-in exception; no `__subclasses__`; no annotation that calls; no name bound by both an import and
           something else; no function that rebinds a `global` or changes a module value.
  marks    the decorators, at any depth, that are not on the list PLAIN_MARKS, `skips` aside, as written. A
           `.setter`, `.getter` or `.deleter` of a property of the same class is on it.
  parts    the file cut by top-level statement, so that a test helper is read by the names used from it. Each is
           {"defines": the names it binds but by an import, "base": runs when the file is imported, "top_import": is
           an import statement, "strings", "paths", "imports" (dynamic ones), "binds": (level, module, name or None,
           alias) of each import statement, "uses": dotted names read other than as a call, "calls": (dotted name,
           [literal argument or None]), "opaque": imports or looks up what no literal gives}. A
           definition's decorators, defaults, bases and class-level statements are a part of their own that is `base`.
  broken   True when the file does not parse.
"""
import ast
import builtins
import io
import posixpath
import tokenize
import warnings

SAME_PATH = {"os.path.abspath", "os.path.realpath", "os.path.normpath", "os.fspath", "str"}
JOINS = {"os.path.join", "posixpath.join", "join"}
PATHS = {"Path", "PurePath", "PurePosixPath", "pathlib.Path", "pathlib.PurePath", "pathlib.PurePosixPath"}


def dotted(node):
    """`a.b.c` for a name or an attribute chain, else ""."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    return ".".join([node.id] + parts[::-1]) if isinstance(node, ast.Name) else ""


def is_text(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def parent(value, up=1):
    """The folder `up` levels above a ("path", p) value, else None: only a path built from `__file__` has a known one."""
    if not value or value[0] != "path":
        return None
    path = value[1]
    for _ in range(up):
        path = posixpath.dirname(path)
    return ("path", path)


class Paths:
    """The value of a path expression: ("path", repo path), ("lit", text) or None when the file does not give it.
    `used` collects the literals that went into a join, so none of them is also read alone."""

    def __init__(self, path):
        self.path = path
        self.names = {}  # name -> [(where its binding ends, value)], in file order

    def named(self, node):
        """The value of the last binding that ends before this use. A use above every binding, such as in a function
        body that reads a later name, takes the last one."""
        bindings = self.names.get(node.id)
        if not bindings:
            return None
        before = [value for end, value in bindings if end <= (node.lineno, node.col_offset)]
        return (before or [bindings[-1][1]])[-1]

    def join(self, pieces, used):
        """A base the file does not give is dropped: the literals after it are read as a string."""
        value = self.value(pieces[0], used)
        for piece in pieces[1:]:
            tail = self.value(piece, used)
            if not tail or tail[0] != "lit":
                return None
            if value is None:
                value = tail
                continue
            joined = posixpath.normpath(posixpath.join(value[1], tail[1]))
            value = (value[0], "" if joined == "." else joined)
        return value

    def value(self, node, used):
        if is_text(node):
            used.add(node)
            return ("lit", node.value)
        if isinstance(node, ast.Name):
            return ("path", self.path) if node.id == "__file__" else self.named(node)
        if isinstance(node, ast.Attribute) and node.attr == "parent":
            return parent(self.value(node.value, used))
        if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "parents"
                and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, int)):
            return parent(self.value(node.value.value, used), node.slice.value + 1)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return self.join([node.left, node.right], used)
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if isinstance(node.func, ast.Attribute) and node.func.attr in ("resolve", "absolute"):
                return self.value(node.func.value, used)
            if node.args and name in SAME_PATH:
                return self.value(node.args[0], used)
            if node.args and name == "os.path.dirname":
                return parent(self.value(node.args[0], used))
            if node.args and (name in JOINS or name in PATHS):
                return self.join(node.args, used)
        return None


DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
IMPORTERS = ("importlib.import_module", "import_module", "__import__")
SKIPS = {"unittest.skip", "unittest.skipIf", "unittest.skipUnless"}
# Decorators that register nothing, by the module they come from. `unittest.mock.patch*` is matched by its start.
PLAIN_MARKS = SKIPS | {"staticmethod", "classmethod", "property", "functools.wraps", "functools.lru_cache",
                       "functools.cache", "functools.cached_property", "functools.total_ordering",
                       "contextlib.contextmanager", "dataclasses.dataclass"}
# Methods that change nothing. A call of any other method of a mutable module value counts as a change.
READS_ONLY = {"get", "keys", "values", "items", "copy", "count", "index", "find", "rfind", "format", "join", "split",
              "rsplit", "splitlines", "strip", "lstrip", "rstrip", "startswith", "endswith", "lower", "upper",
              "replace", "encode", "decode", "partition", "rpartition", "match", "search", "fullmatch", "findall",
              "finditer", "sub", "isoformat", "read_text", "read_bytes", "exists", "is_file", "is_dir", "glob", "rglob",
              "iterdir", "joinpath", "with_name", "with_suffix", "relative_to", "resolve", "as_posix", "debug", "info",
              "warning", "error", "exception", "log"}


def loader(node):
    """(position of the parameter, the calls that take it) when function `node` hands a parameter to an importer."""
    params = [a.arg for a in node.args.posonlyargs + node.args.args]
    calls = [n for n in ast.walk(node) if isinstance(n, ast.Call) and n.args and dotted(n.func) in IMPORTERS
             and isinstance(n.args[0], ast.Name) and n.args[0].id in params]
    return (params.index(calls[0].args[0].id), calls) if calls else (None, [])


def stored(node):
    """The names a top-level statement binds, without those local to a function or class in it."""
    found, todo = set(), [node]
    while todo:
        current = todo.pop()
        if isinstance(current, DEFS):
            found.add(current.name)
            continue
        if isinstance(current, ast.Name) and isinstance(current.ctx, ast.Store):
            found.add(current.id)
        todo.extend(ast.iter_child_nodes(current))
    return found


def skip_names(body):
    """The names that only a skip condition of `unittest` binds at the top level."""
    skips, others = set(), set()
    for top in body:
        skip = isinstance(top, ast.Assign) and isinstance(top.value, ast.Call) and dotted(top.value.func) in SKIPS
        (skips if skip else others).update(stored(top))
    return skips - others


def main_block(node):
    test = node.test if isinstance(node, ast.If) else None
    return (isinstance(test, ast.Compare) and dotted(test.left) == "__name__" and not node.orelse
            and [getattr(c, "value", None) for c in test.comparators] == ["__main__"])


def plain_statement(node):
    """True when a statement of a module or a class body is on the plain list."""
    if isinstance(node, (ast.Import, ast.ImportFrom, ast.Pass) + DEFS):
        return all(plain_statement(n) for n in node.body) if isinstance(node, ast.ClassDef) else True
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return all(isinstance(n, (ast.Name, ast.Tuple, ast.List, ast.Starred, ast.Store))
                   for target in targets for n in ast.walk(target))
    return (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)) or main_block(node)


def constant(node):
    """True for a value that nothing can change in place."""
    if isinstance(node, ast.Tuple):
        return all(constant(n) for n in node.elts)
    if isinstance(node, ast.BinOp):
        return constant(node.left) and constant(node.right)
    return isinstance(node, (ast.Constant, ast.JoinedStr))


def root_name(node):
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def changes(function, values, classes):
    """True when `function` rebinds a `global`, or changes a module value or a class of the file in place."""
    nodes = list(ast.walk(function))
    declared = {name for n in nodes if isinstance(n, ast.Global) for name in n.names}
    local = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} - declared
    local |= {n.arg for n in nodes if isinstance(n, ast.arg)}
    for node in nodes:
        if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load) and node.id in declared:
            return True
        if isinstance(node, (ast.Attribute, ast.Subscript)) and not isinstance(node.ctx, ast.Load):
            name = root_name(node)
            if name in (values.keys() | classes) - local:
                return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr not in READS_ONLY:
            held = node.func.value
            name = root_name(held)
            if name not in local and (values.get(name) or (name in classes and not isinstance(held, ast.Name))):
                return True
    return False


def property_marks(classes):
    """The ids of the decorators that only extend a property which the same class defines."""
    found = set()
    for node in classes:
        properties = set()
        for method in (n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
            for mark in method.decorator_list:
                head, _, rest = dotted(mark).partition(".")
                if head in properties and rest in ("setter", "getter", "deleter"):
                    found.add(id(mark))
            if "property" in map(dotted, method.decorator_list):
                properties.add(method.name)
    return found


def plainness(tree, nodes, skips):
    """(plain, marks) of a file, as `read` gives them."""
    origins, imported, defined, values, classes = {}, set(), set(), {}, set()
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                head = alias.asname or alias.name.split(".")[0]
                origins[head] = alias.name if alias.asname else head
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                origins[alias.asname or alias.name] = "%s.%s" % (node.module or "", alias.name)
    for top in tree.body:
        if isinstance(top, (ast.Import, ast.ImportFrom)):
            imported.update(alias.asname or alias.name.split(".")[0] for alias in top.names)
            continue
        if main_block(top):
            continue
        defined |= stored(top)
        if isinstance(top, ast.ClassDef):
            classes.add(top.name)
        elif isinstance(top, (ast.Assign, ast.AnnAssign)):
            for name in stored(top):
                values[name] = values.get(name, False) or not (top.value and constant(top.value))
    def full(written):
        """`written` with its first name replaced by where it comes from, or "" when the file itself binds it."""
        head, dot, rest = written.partition(".")
        return "" if head in defined else origins.get(head, head) + dot + rest

    def plain_base(written):
        name = full(written)
        found = getattr(builtins, name, None)
        return name in ("object", "unittest.TestCase") or (isinstance(found, type) and issubclass(found, BaseException))

    marks, extends = [], property_marks(n for n in nodes if isinstance(n, ast.ClassDef))
    plain = all(plain_statement(node) for node in tree.body) and not imported & defined
    for node in nodes:
        annotation = getattr(node, "annotation", None) or getattr(node, "returns", None)
        if isinstance(annotation, ast.AST) and any(isinstance(n, ast.Call) for n in ast.walk(annotation)):
            plain = False
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            plain = plain and not changes(node, values, classes)
        if isinstance(node, ast.ClassDef):
            plain = plain and not node.keywords and all(plain_base(dotted(b)) for b in node.bases)
        if "__subclasses__" in (getattr(node, "attr", None), getattr(node, "value", None)):
            plain = False
        for mark in getattr(node, "decorator_list", ()):
            written = dotted(mark.func if isinstance(mark, ast.Call) else mark)
            name = full(written)
            if not (written in skips or id(mark) in extends or name in PLAIN_MARKS
                    or name.startswith("unittest.mock.patch")):
                marks.append(written)
    return plain, marks


def runs_on_import(node):
    """True when a top-level statement does more than import, define, or assign plain names a value with no call."""
    if isinstance(node, (ast.Import, ast.ImportFrom) + DEFS):
        return False
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return (not all(isinstance(t, (ast.Name, ast.Tuple, ast.List)) for t in targets)
                or any(isinstance(n, ast.Call) for n in ast.walk(node)))
    return not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))


def header(node):
    """What a definition runs when the file is imported."""
    found = list(node.decorator_list)
    if isinstance(node, ast.ClassDef):
        found += node.bases + [k.value for k in node.keywords]
        found += [n for n in node.body if not isinstance(n, DEFS) and runs_on_import(n)]
    else:
        found += node.args.defaults + [d for d in node.args.kw_defaults if d]
    return found


def part(defines=(), base=False, top_import=False):
    return {"defines": set(defines), "base": base, "top_import": top_import, "strings": [], "paths": [], "imports": [],
            "binds": [], "uses": [], "calls": [], "opaque": False}


def names_read(nodes, forwarding, into):
    """Adds what `nodes` read to the part `into`. `forwarding` holds the ids of a loader's own import calls."""
    todo = list(nodes)
    while todo:
        node = todo.pop()
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if name in IMPORTERS:
                into["opaque"] |= id(node) not in forwarding and not (node.args and is_text(node.args[0]))
            elif name in ("globals", "eval", "exec") or (name == "vars" and not node.args):
                into["opaque"] = True
            elif name == "sys.modules.get":
                into["opaque"] |= not (node.args and is_text(node.args[0]))
            if name:
                into["calls"].append((name, [a.value if is_text(a) else None for a in node.args]))
                todo += node.args + [k.value for k in node.keywords]
                continue
        elif isinstance(node, ast.Subscript) and dotted(node.value) == "sys.modules":
            into["opaque"] |= isinstance(node.ctx, ast.Load) and not is_text(node.slice)
        name = dotted(node) if isinstance(node, (ast.Name, ast.Attribute)) else ""
        if name:
            if not (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)):
                into["uses"].append(name)
            continue
        todo.extend(ast.iter_child_nodes(node))


def is_join(node):
    if isinstance(node, ast.BinOp):
        return isinstance(node.op, ast.Div)
    return isinstance(node, ast.Call) and bool(node.args) and dotted(node.func) in JOINS | PATHS


def declared(src):
    """(the `reads:` entries, the `setup only:` (entry, words) pairs)."""
    entries, setup = [], []
    for token in tokenize.generate_tokens(io.StringIO(src).readline):
        if token.type == tokenize.COMMENT and not token.line[:token.start[1]].strip():
            text = token.string[1:].strip()
            if text.startswith("reads:"):
                entries += text[len("reads:"):].split()
            elif text.startswith("setup only:"):
                paths, _, words = text[len("setup only:"):].partition("; words:")
                words = [word.strip() for word in words.split(",") if word.strip()]
                setup += [(entry, words) for entry in paths.split()]
    return entries, setup


def read(src, path):
    found = {"strings": [], "paths": [], "imports": [], "folders": [], "reads": [], "setup": [], "loaders": {},
             "skips": set(), "plain": True, "marks": [], "parts": [], "broken": False}
    src = src.lstrip("\ufeff")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # an invalid escape in the read file is not the picker's to report
            tree = ast.parse(src)
        found["reads"], found["setup"] = declared(src)
    except (SyntaxError, ValueError, RecursionError, tokenize.TokenError):
        found["broken"] = True
        return found
    found["skips"] = skip_names(tree.body)
    nodes = list(ast.walk(tree))  # outermost first
    found["plain"], found["marks"] = plainness(tree, nodes, found["skips"])
    paths = Paths(path)
    bindings = [n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value]
    for node in sorted(bindings, key=lambda n: (n.lineno, n.col_offset)):
        value = paths.value(node.value, set())
        for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
            if isinstance(target, ast.Name):
                paths.names.setdefault(target.id, []).append(((node.end_lineno, node.end_col_offset), value))

    forwarding = set()
    for top in tree.body:
        if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef)):
            position, calls = loader(top)
            if calls:
                found["loaders"][top.name] = position
                forwarding.update(id(call) for call in calls)
    owners = {}  # id of a node -> the parts that hold it

    def cut(holder, nodes_of):
        found["parts"].append(holder)
        names_read(nodes_of, forwarding, holder)
        for top in nodes_of:
            for inner in ast.walk(top):
                owners.setdefault(id(inner), []).append(holder)

    for top in tree.body:
        imported = isinstance(top, (ast.Import, ast.ImportFrom))
        cut(part(() if imported else stored(top), runs_on_import(top), imported), [top])
        if isinstance(top, DEFS):
            cut(part(base=True), header(top))

    silent = set()  # nodes that name nothing on their own
    for node in nodes:
        if isinstance(node, ast.Expr) and is_text(node.value):
            silent.add(node.value)
        elif isinstance(node, ast.JoinedStr) and any(isinstance(v, ast.FormattedValue) for v in node.values):
            silent.update(v for v in node.values if is_text(v))
    def add(node, key, items):
        for holder in owners.get(id(node), ()):
            holder[key] += items

    def dynamic(node, items):
        found["imports"] += items
        add(node, "imports", items)

    for node in nodes:
        folders = []  # the expressions this node puts on sys.path
        if isinstance(node, ast.Import):
            found["imports"] += [(0, alias.name, []) for alias in node.names]
            add(node, "binds", [(0, alias.name, None, alias.asname) for alias in node.names])
        elif isinstance(node, ast.ImportFrom):
            found["imports"].append((node.level, node.module or "", [alias.name for alias in node.names]))
            add(node, "binds", [(node.level, node.module or "", alias.name, alias.asname or alias.name)
                                for alias in node.names])
        elif isinstance(node, ast.Call) and node.args:
            name = dotted(node.func)
            if name in IMPORTERS and is_text(node.args[0]):
                dynamic(node, [(0, node.args[0].value, [])])
            elif name in ("sys.path.insert", "sys.path.append"):
                folders = node.args[-1:]
            elif name == "sys.path.extend":
                folders = getattr(node.args[0], "elts", [])
        elif isinstance(node, ast.AugAssign) and dotted(node.target) == "sys.path":
            folders = getattr(node.value, "elts", [])
        elif isinstance(node, (ast.List, ast.Tuple)):
            dynamic(node, [(0, module.value, ["__main__"]) for flag, module in zip(node.elts, node.elts[1:])
                           if is_text(flag) and flag.value == "-m" and is_text(module)])
        found["folders"] += [value for value in (paths.value(folder, set()) for folder in folders) if value]
        if is_join(node) and node not in silent:
            used = set()
            value = paths.value(node, used)
            if value:
                key = "paths" if value[0] == "path" else "strings"
                found[key].append(value[1])
                add(node, key, [value[1]])
                silent.update(used)
                silent.update(n for n in ast.walk(node) if is_join(n))  # an inner join is part of this one
    for node in nodes:
        if is_text(node) and node not in silent:
            found["strings"].append(node.value)
            add(node, "strings", [node.value])
    return found
