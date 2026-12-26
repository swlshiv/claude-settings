"""Reads Python for lint/shared_picker.py, on `ast` and `tokenize`. Python 3.9.

`read(src, path)` answers {"strings", "paths", "imports", "folders", "reads", "broken"} of one file at repo path `path`:
  strings  the string literals that are no docstring, no part of a path joined from literals and no text of an f-string
           with a field, plus each path joined from literals after a base the file does not give.
  paths    the repo paths built from `__file__` and literals.
  imports  (level, dotted module, names) of each import statement and each `import_module` of a literal.
  folders  what the file puts on `sys.path`, as ("path", repo path) or ("lit", text).
  reads    the entries of the `# reads:` comments alone on their line.
  broken   True when the file does not parse.
"""
import ast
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
        self.names = {}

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
            return ("path", self.path) if node.id == "__file__" else self.names.get(node.id)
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


def is_join(node):
    if isinstance(node, ast.BinOp):
        return isinstance(node.op, ast.Div)
    return isinstance(node, ast.Call) and bool(node.args) and dotted(node.func) in JOINS | PATHS


def declared(src):
    entries = []
    for token in tokenize.generate_tokens(io.StringIO(src).readline):
        if token.type == tokenize.COMMENT and not token.line[:token.start[1]].strip():
            text = token.string[1:].strip()
            if text.startswith("reads:"):
                entries += text[len("reads:"):].split()
    return entries


def read(src, path):
    found = {"strings": [], "paths": [], "imports": [], "folders": [], "reads": [], "broken": False}
    src = src.lstrip("\ufeff")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # an invalid escape in the read file is not the picker's to report
            tree = ast.parse(src)
        found["reads"] = declared(src)
    except (SyntaxError, ValueError, RecursionError, tokenize.TokenError):
        found["broken"] = True
        return found
    nodes = list(ast.walk(tree))  # outermost first
    paths = Paths(path)
    for node in sorted((n for n in nodes if isinstance(n, ast.Assign)), key=lambda n: n.lineno):
        value = paths.value(node.value, set())
        for target in node.targets:
            if isinstance(target, ast.Name):
                paths.names[target.id] = value

    silent = set()  # nodes that name nothing on their own
    for node in nodes:
        if isinstance(node, ast.Expr) and is_text(node.value):
            silent.add(node.value)
        elif isinstance(node, ast.JoinedStr) and any(isinstance(v, ast.FormattedValue) for v in node.values):
            silent.update(v for v in node.values if is_text(v))
    for node in nodes:
        if isinstance(node, ast.Import):
            found["imports"] += [(0, alias.name, []) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found["imports"].append((node.level, node.module or "", [alias.name for alias in node.names]))
        elif isinstance(node, ast.Call) and node.args:
            name = dotted(node.func)
            if name in ("importlib.import_module", "import_module", "__import__") and is_text(node.args[0]):
                found["imports"].append((0, node.args[0].value, []))
            elif name in ("sys.path.insert", "sys.path.append"):
                value = paths.value(node.args[-1], set())
                if value:
                    found["folders"].append(value)
        if is_join(node) and node not in silent:
            used = set()
            value = paths.value(node, used)
            if value:
                found["paths" if value[0] == "path" else "strings"].append(value[1])
                silent.update(used)
                silent.update(n for n in ast.walk(node) if is_join(n))  # an inner join is part of this one
    found["strings"] += [node.value for node in nodes if is_text(node) and node not in silent]
    return found
