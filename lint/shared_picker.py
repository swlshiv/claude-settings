#!/usr/bin/env python3
"""The shared test picker: the suites of a repository that can catch a mistake in a file.

    python3 lint/shared_picker.py --profile <row> [--root <repo>] <path>...

`--profile` names a row of REPLAY_PROFILES (hooks/mutate_guard.py). The root is the working folder when not given, and
a root that is no folder is a usage error.
One path prints its suites, narrowest first, one repo path per line; none prints nothing. More than one path reads the
repository once and prints `== <path>` before each answer. A run that cannot tell prints `all: <reason>` in place of a
list. All of these exit 0. A `reads:` entry, or a `picks` file, that matches no tracked file exits 1 and names it; a
`picks` folder entry that matches nothing does not.

The suites are the tracked files that a `tests` pattern of the row's parts matches. A tracked file that looks like a
test and that no part matches is named on stderr. A suite that does not parse is always picked.
A test helper (a .py file that is no suite, under a `test` or `tests` folder or named `_test_*`) that a suite or a
helper imports names from counts only for what those names use: their definitions, the names of the helper those use,
its `setUpModule` and `tearDownModule`, and the code that runs when it is imported. So does a suite that another one
imports. A top-level import of product code counts only for a name that uses it.
The whole file counts unless it is plain, so that nothing in it runs or registers past the names used: an import; a
constant or an assignment to names; an `if __name__ == "__main__":` block; a function or a class, whose class body
holds only these, with no decorator at any depth but `staticmethod`, `classmethod`, `property`, `functools` wrappers,
`contextlib.contextmanager`, `dataclass`, `unittest.skip*` and `unittest.mock.patch*`, no `metaclass=`, and no base of
this file or a helper it imports that defines `__init_subclass__`; no annotation that calls; no name bound by both an
import and something else; no function that rebinds a `global` or changes a module value.
It counts whole too when its use cannot be followed: a star import, the module itself used other than as
`module.name`, a name it does not bind, a star import of its own, `__getattr__`, or a reached definition that imports
or looks up a module by no literal.
A suite may declare the files it reads in comments alone on their line: `// reads: a/b.sh src/**/*.astro` (`#` in
shell and Python). `*` stays in one folder, `**/` is zero or more folders, a last `/**` is every file below, `[` and `]`
are literal.
A path that git does not track, such as a file the change deletes, is read as if it were still there and named nothing
itself: each suite that still imports or names it is picked.
A Python file that is no suite may say which files it uses only to set up or to drain, in a comment alone on its line:
`# setup only: <path> ...; words: <word>, ...`. A suite that reaches such a file only through files with such a line
(what they lead to included) is picked for it only when the suite's own source holds one of the words, as plain text.
The suite's own import, a way past those files, a `reads:` line and a `picks` entry count as usual, and so does every
file the line does not name. The line changes no pick of a suite or of a file that holds such a line. It is read in the
files that a suite reaches. An entry that matches no tracked file, or a line with no words, exits 1 and names it.
What a suite names:
  JavaScript, TypeScript  each string literal that resolves to a tracked file: tried against the suite's folder, each
                          parent, then the root. A file name alone needs an extension, so a bare word other than `Makefile`
                          is no name. Outside those folders a name with an extension names the one tracked file that
                          bears it. `Makefile`, and a name with no extension that holds `-` or `_`, name a file of
                          those folders only. Comments and template text name
                          nothing, but a template of one `${ }` and then a path with a folder names that path, and in JSX every quote pair on a line counts (lint/shared_picker_js.mjs). `./n.js`
                          with no tracked n.js names n.ts or n.tsx.
  Python                  (lint/shared_picker_py.py) a string by the rule above; a path joined from literals; each
                          import that is a tracked file, tried against what the file puts on `sys.path`, its folder,
                          each parent, then the root. A call with a literal of a function that hands that parameter
                          to `import_module` or `__import__` imports it. `-m a.b` in a list is an import. A name bound twice has, at
                          each use, the value of the binding above it. Docstrings, comments and f-strings with a field
                          name nothing. A suite that reaches a file that does not parse is always picked.
  shell                   each `$root/<path>` that resolves to a tracked file, outside comments and heredoc bodies. A
                          code file is also run when a `node` line gives it: by that path, by a variable that holds it,
                          or by a relative path or `*` glob read from a `cd "$root/<dir>"` folder.
  Swift                   `reads:` lines only, and the row's `picks` key: {"<folder>/": ["<suite>", ...]}.
Narrowest first: a suite that names or declares the file (depth 1), then one that reaches it through the files that a
code file it names goes on to name (depth 2 and up). A suite that is the path itself is picked only by a declaration.
Known limits, a path in these forms is not followed: a path joined from bare segments, a template-literal import, an
import with no file extension, a shell glob loop, a file name alone that two tracked files bear outside the naming
file's folders, a Python dynamic import with no literal, a `sys.path` folder that no literal gives, the imports of a
`.py` file that a shell suite names. A Python name bound in another function of the file counts too: bindings are read
by line, not by scope.
A `picks` entry that ends in `/` is every suite under that folder.
A suite of the row's `last_resort` list, such as one that drives the whole app, is left out of a pick when a suite
outside that list names the file itself (depth 1), unless a `reads:` or `picks` entry of its own gives it.
Cost: one `git ls-files`, one read of each suite and code file, one node process. A call that asks a tracked and an
untracked path reads the files twice, with two node processes.
"""
import argparse
import json
import os
import posixpath
import re
import shutil
import sys
import tempfile
from itertools import zip_longest

sys.dont_write_bytecode = True  # the picker writes no file in any checkout
HOME = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(HOME, "hooks"))
import _nowindow  # noqa: E402
import guard_core  # noqa: E402  the home of the shell splitter and the heredoc walk
import mutate_guard  # noqa: E402  the home of REPLAY_PROFILES
import mutate_shared  # noqa: E402
import shared_picker_py  # noqa: E402
from utf8_streams import force_utf8_streams  # noqa: E402

READER = os.path.join(HOME, "lint", "shared_picker_js.mjs")
JS = re.compile(r"\.(?:[mc]?[jt]s|[jt]sx)$")
CODE = re.compile(r"\.(?:[mc]?[jt]s|[jt]sx|py)$")
EXTENSION = re.compile(r"\.\w+$")
NAMES_WITH_NO_EXTENSION = {"Makefile"}  # a file a suite reads by this name, which no extension marks as a file
HELPER = re.compile(r"(?:^|/)tests?/(?:.*/)?(?!__init__\.py$)[^/]*\.py$|(?:^|/)_test_[^/]*\.py$")
SUITE_ROOT = "*"  # every part of a suite, each helper it imports read by the names used
BASE = ""  # what runs when a helper is imported
ROOT_VAR = r"(?:\$\{(?:root|ROOT|repo|REPO|repo_root|REPO_ROOT)\}|\$(?:root|ROOT|repo|REPO|repo_root|REPO_ROOT)\b)"
ROOT_PATH = re.compile(ROOT_VAR + r"/([^\s\"'`$*?;&|()<>{}\\]+)")
ROOT_CD = re.compile(r"\bcd\s+[\"']?" + ROOT_VAR + r"(/[^\s\"'`;&|)]*)?")
ASSIGN = re.compile(r"^\s*(?:local\s+|export\s+|declare\s+)?([A-Za-z_]\w*)=(.*)$")
# A comment that may declare reads, never narrower than what the JavaScript reader takes. It spares that reader a large
# Swift file whose `reads:` is a label or prose.
SWIFT_READS = re.compile(r"^[\s\ufeff]*//[\s\ufeff]*reads:", re.M)
NODE_LINE = re.compile(r"(?:^|[\s;&|(`])node(?=\s)(.*)$")
LOOKS_LIKE_TEST = re.compile(r"\.test\.(?:[mc]?[jt]s|[jt]sx)$|(^|/)tests/test_[^/]*\.(?:sh|py|[mc]?js)$|Tests\.swift$")


class CannotTell(Exception):
    """The reason no list can be given: every test."""


class Stale(Exception):
    """A declared entry that matches no tracked file."""


MODULE_FIXTURES = ("setUpModule", "tearDownModule")


def tracked_files(root):
    """The files git tracks. A folder with no .git, such as a planted fixture, lists every file in it."""
    if os.path.exists(os.path.join(root, ".git")):
        return [name for name in mutate_shared._git(root, "ls-files", "-z").split("\0") if name]
    found = []
    for folder, names, files in os.walk(root):
        names[:] = [name for name in names if name not in (".git", "node_modules")]
        found += [os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/") for name in files]
    return found


def read(root, path):
    try:
        with open(os.path.join(root, path), encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError as error:
        raise CannotTell("%s cannot be read (%s)" % (path, error.strerror))


def entry_pattern(entry):
    """A regular expression for one declared entry. Every character but `*` is literal."""
    words = {"**/": "(?:[^/]+/)*", "/**": "/.+", "*": "[^/]*"}
    parts = re.split(r"(\*\*/|/\*\*$|\*)", entry)
    return re.compile("".join(words.get(part, re.escape(part)) for part in parts) + r"\Z")


def shell_read(src):
    """(source without comments and heredoc bodies, the `reads:` entries, True when it does not parse)."""
    lines, _, unclosed = guard_core._walk_heredocs(src)
    marks = {}  # a marker at the end of a `# reads:` line: the splitter drops it with a comment, and keeps it in a quote
    for number, line in enumerate(lines):
        text = line.strip()
        if text.startswith("#") and text[1:].lstrip().startswith("reads:"):
            mark = "\x01%d\x01" % number
            marks[mark] = text[1:].lstrip()[len("reads:"):].split()
            lines[number] = line + " " + mark
    joined = "\n".join(lines)
    ends = []
    segments = guard_core.split_segments(joined, ends)
    text = "".join(segment + end for segment, end in zip_longest(segments, ends, fillvalue="\n"))
    reads = [entry for mark, entries in marks.items() if mark not in text for entry in entries]
    return text, reads, unclosed or bool(guard_core._split_reading(joined, [], False)[1])


def join(base, rel):
    """`rel` under the repo folder `base`, normalized. A leading `/` does not leave `base`."""
    found = posixpath.normpath(posixpath.join(base, rel.lstrip("/")))
    return "" if found == "." else found


def javascript(root, files, checked):
    """{file: {"strings": [...], "reads": [...], "broken": bool}} of `files`, from one node process. A file of
    `checked` is also parsed."""
    if not files:
        return {}
    node = shutil.which("node")
    if not node:
        raise CannotTell("no node to read the JavaScript and TypeScript files")
    with tempfile.TemporaryFile() as request:
        request.write(json.dumps({"root": os.path.abspath(root), "files": files, "checked": sorted(checked)}).encode())
        request.seek(0)
        code, output, hung = _nowindow.run_until_hang(
            [node, "--experimental-vm-modules", "--no-warnings", READER], stdin=request)
    if hung or code != 0:
        raise CannotTell("the JavaScript reader %s" % ("hung" if hung else "exited %d" % code))
    try:
        return json.loads(output)
    except ValueError:
        raise CannotTell("the JavaScript reader gave no answer")


class Repo:
    """One read of the repository, and what each suite of `profile` names."""

    def __init__(self, root, profile, tracked, gone=frozenset()):
        """`tracked` is the files git tracks. `gone` are asked paths it does not track: names resolve to them, so the
        suites that still name one are found. None of them is read or is a suite."""
        parts = list(profile["parts"].values()) if "parts" in profile else [profile]
        self.root = root
        self.gone = gone
        self.files = tracked | gone
        self.dirs = {""}
        self.in_dir = {}
        self.named_as = {}
        for name in self.files:
            folder = posixpath.dirname(name)
            self.in_dir.setdefault(folder, []).append(name)
            self.named_as.setdefault(posixpath.basename(name), []).append(name)
            while folder:
                self.dirs.add(folder)
                folder = posixpath.dirname(folder)
        patterns = [re.compile(part["tests"]) for part in parts]
        self.suites = sorted(name for name in tracked if any(pattern.search(name) for pattern in patterns))
        if not self.suites:
            raise CannotTell("no file matches the tests setting")
        for name in sorted(tracked):
            if LOOKS_LIKE_TEST.search(name) and not any(pattern.search(name) for pattern in patterns):
                print("shared_picker: %s looks like a test, and no part of the profile matches it" % name,
                      file=sys.stderr)
        for suite in self.suites:
            if not (CODE.search(suite) or suite.endswith((".sh", ".swift"))):
                raise CannotTell("no reader for the suite %s" % suite)

        shell = {suite: shell_read(read(root, suite)) for suite in self.suites if suite.endswith(".sh")}
        runs = {suite: self.shell_names(text) for suite, (text, _, _) in shell.items()}
        js_suites = [suite for suite in self.suites if JS.search(suite)]
        py_suites = [suite for suite in self.suites if suite.endswith(".py")]
        swift = [suite for suite in self.suites if suite.endswith(".swift") and SWIFT_READS.search(read(root, suite))]
        code = []
        if js_suites or py_suites or any(ran for _, ran in runs.values()):
            code = sorted(name for name in tracked if JS.search(name))
        self.js = javascript(root, sorted(set(code) | set(swift)), js_suites)
        self.edge_cache = {}
        self.py_cache = {}
        self.target_cache = {}
        self.bound_cache, self.loader_cache = {}, {}  # each name read asks them again

        declared = {suite: entries for suite, (_, entries, _) in shell.items()}
        declared.update((suite, self.js.get(suite, {}).get("reads", [])) for suite in js_suites + swift)
        declared.update((suite, self.python(suite)["reads"]) for suite in py_suites)
        self.declared, stale = {}, []
        for suite, entries in sorted(declared.items()):
            self.declared[suite] = [entry_pattern(entry) for entry in entries]
            stale += ["%s reads %s, which matches no tracked file" % (suite, entry)
                      for entry, pattern in zip(entries, self.declared[suite])
                      if not any(pattern.match(name) for name in self.files)]
        self.picks = []
        self.last_resort = []
        for part in parts:
            for suite in part.get("last_resort", ()):
                if suite in self.suites:
                    self.last_resort.append(suite)
                else:
                    stale.append("last_resort names %s, which is no suite" % suite)
            for folder, entries in part.get("picks", {}).items():
                for entry in entries:
                    if entry.endswith("/"):  # every suite of that folder; a repository may hold none
                        self.picks += [(folder, suite) for suite in self.suites if suite.startswith(entry)]
                    elif entry in self.suites:
                        self.picks.append((folder, entry))
                    else:
                        stale.append("picks %s names %s, which is no suite" % (folder, entry))
        if stale:
            raise Stale("\n".join("shared_picker: " + line for line in stale))

        self.broken = {suite for suite, (_, _, bad) in shell.items() if bad}
        self.broken |= {suite for suite in js_suites if self.js.get(suite, {}).get("broken")}
        self.broken |= {suite for suite in py_suites if self.python(suite)["broken"]}
        for suite in sorted(self.broken):
            print("shared_picker: %s does not parse, so it is always picked" % suite, file=sys.stderr)
        self.reach, self.roots = {}, {}
        for suite in js_suites + py_suites:
            self.roots[suite] = self.from_suite(suite)
            self.reach[suite] = self.follow(*self.roots[suite])
            for name in sorted(self.reach[suite]):
                if (name.endswith(".py") and name not in gone and self.python(name)["broken"]
                        and suite not in self.broken):
                    self.broken.add(suite)
                    print("shared_picker: %s does not parse, so %s is always picked" % (name, suite), file=sys.stderr)
        for suite, (named, ran) in runs.items():
            self.roots[suite] = ({(name, None) for name in named}, {(name, None) for name in ran})
            self.reach[suite] = self.follow(*self.roots[suite])
        self.setup = self.setup_lines()
        self.sources = {}

    def setup_lines(self):
        """{file: [(pattern, words)]} of the `# setup only:` lines of the Python files read that are no suite."""
        found, stale = {}, []
        for name, read_of in sorted(self.py_cache.items()):
            if name in self.suites:
                continue
            for entry, words in read_of["setup"]:
                pattern = entry_pattern(entry)
                if not any(pattern.match(path) for path in self.files):
                    stale.append("%s: setup only: %s matches no tracked file" % (name, entry))
                if not words:
                    stale.append("%s: setup only: %s has no words" % (name, entry))
                else:
                    found.setdefault(name, []).append((pattern, words))
        if stale:
            raise Stale("\n".join("shared_picker: " + line for line in stale))
        return found

    def only_sets_up(self, suite, path):
        """True when `suite` reaches `path` only through files that use it to set up, and holds none of their words."""
        if path in self.suites or path in self.setup:
            return False
        helpers = {}
        for name, lines in self.setup.items():
            for pattern, words in lines:
                if name in self.reach[suite] and pattern.match(path):
                    helpers.setdefault(name, []).extend(words)
        if not helpers or path in self.follow(*self.roots[suite], blocked=helpers):
            return False
        if suite not in self.sources:
            self.sources[suite] = read(self.root, suite)
        return not any(word in self.sources[suite] for words in helpers.values() for word in words)

    def resolve(self, folder, spec):
        """The tracked file the string `spec` names from `folder`, or None."""
        if spec.startswith(("./", "../")):
            found = join(folder, spec)
            if found not in self.files and found.endswith(".js"):  # TypeScript imports n.ts as n.js
                found = next((found[:-2] + end for end in ("ts", "tsx") if found[:-2] + end in self.files), found)
            return found if found in self.files else None
        while True:
            found = join(folder, spec)
            if found in self.files:
                return found
            if not folder:
                return None
            folder = posixpath.dirname(folder)

    def python(self, name):
        if name not in self.py_cache:
            self.py_cache[name] = shared_picker_py.read(read(self.root, name), name)
        return self.py_cache[name]

    def string(self, folder, spec):
        """The tracked file a string of a JavaScript or Python file names. A file name alone needs an extension, so a
        bare word is no name, but for NAMES_WITH_NO_EXTENSION. Outside the file's folder and its parents, a name with
        an extension names the one tracked file that bears it. A name of NAMES_WITH_NO_EXTENSION, and one with no
        extension that joins words, such as a script's, name only a file of those folders."""
        if "/" in spec:
            return self.resolve(folder, spec)
        if not EXTENSION.search(spec):
            is_name = "-" in spec or "_" in spec or spec in NAMES_WITH_NO_EXTENSION
            return self.resolve(folder, spec) if is_name else None
        bearers = self.named_as.get(spec, ())
        return self.resolve(folder, spec) or (bearers[0] if len(bearers) == 1 else None)

    def module(self, bases, dotted):
        """The files that an import of `dotted` loads from the first of `bases` that holds it: the module or the
        package's __init__.py, and the __init__.py of each package above it."""
        parts = dotted.split(".") if dotted else []
        for base in bases:
            path = join(base, "/".join(parts))
            found = [name for name in (path + ".py", join(path, "__init__.py")) if name in self.files]
            if found:
                above = [join(base, "/".join(parts[:end] + ["__init__.py"])) for end in range(1, len(parts))]
                return set(found + [name for name in above if name in self.files])
        return set()

    def chain_of(self, name):
        """The folder of `name`, then each parent."""
        chain = [posixpath.dirname(name)]
        while chain[-1]:
            chain.append(posixpath.dirname(chain[-1]))
        return chain

    def bases_of(self, name, level):
        """The folders an import of `level` in file `name` is tried against."""
        chain = self.chain_of(name)
        if level:
            return [chain[min(level - 1, len(chain) - 1)]]
        added = []
        for kind, value in self.python(name)["folders"]:
            tries = [value] if kind == "path" else [join(base, value) for base in chain]
            added += [found for found in tries if found in self.dirs][:1]
        return added + chain

    def imported(self, name, level, dotted, names):
        """The files one import statement or dynamic import of file `name` loads."""
        bases = self.bases_of(name, level)
        found = self.module(bases, dotted)
        for item in names:
            found |= self.module(bases, "%s.%s" % (dotted, item) if dotted else item)
        return found

    def main_module(self, name, level, dotted):
        """(the module or package file that `dotted` names, or None; the __init__.py files loaded on the way)."""
        bases = self.bases_of(name, level)
        found = self.module(bases, dotted)
        tail = "/".join(dotted.split(".")) if dotted else ""
        for base in bases:
            path = join(base, tail)
            for main in (path + ".py", join(path, "__init__.py")):
                if main in found:
                    return main, found - {main}
        return None, found

    def bound(self, name, bind):
        if (name, bind) not in self.bound_cache:
            self.bound_cache[name, bind] = self.resolve_bind(name, bind)
        return self.bound_cache[name, bind]

    def resolve_bind(self, name, bind):
        """What one import binding of file `name` means: (alias, dots before an attribute, file or None, the name
        taken from it or None for the module itself, the other files loaded)."""
        level, dotted, item, alias = bind
        if item == "*":
            main, above = self.main_module(name, level, dotted)
            return "*", 0, main, None, above
        if item is None:
            main, above = self.main_module(name, level, dotted)
            return (alias or dotted.split(".")[0]), (1 if alias else len(dotted.split("."))), main, None, above
        sub, above = self.main_module(name, level, "%s.%s" % (dotted, item) if dotted else item)
        if sub:
            return alias, 1, sub, None, above
        main, above = self.main_module(name, level, dotted)
        return alias, 1, main, item, above

    def loader_at(self, name, called):
        if (name, called) not in self.loader_cache:
            self.loader_cache[name, called] = self.find_loader(name, called, ())
        return self.loader_cache[name, called]

    def find_loader(self, name, called, seen):
        """The position of the parameter that `called`, as file `name` writes it, imports, else None."""
        read_of = self.python(name)
        if called in read_of["loaders"]:
            return read_of["loaders"][called]
        for bind in (bind for part in read_of["parts"] for bind in part["binds"]):
            alias, dots, main, item, _ = self.bound(name, bind)
            if not main or not main.endswith(".py") or main in seen:
                continue
            pieces = called.split(".")
            if item is not None and called == alias:
                target = item
            elif item is None and alias != "*" and pieces[0] == alias and len(pieces) == dots + 1:
                target = pieces[-1]
            else:
                continue
            found = self.find_loader(main, target, seen + (name,))
            if found is not None:
                return found
        return None

    def loads(self, name, part):
        """(the modules that the loader calls of one part name, True when a loader is used past a literal)."""
        found, hidden = [], any(self.loader_at(name, used) is not None for used in part["uses"])
        for called, args in part["calls"]:
            position = self.loader_at(name, called)
            if position is None:
                continue
            if position < len(args) and args[position] is not None:
                found.append(args[position])
            else:
                hidden = True
        return found, hidden

    def named_by(self, name, read_of):
        """The tracked files that a file, or one part of it, names by a string, a path or an import."""
        folder = posixpath.dirname(name)
        found = {self.string(folder, spec) for spec in read_of["strings"]}
        found.update(path for path in read_of["paths"] if path in self.files)
        for level, dotted, names in read_of["imports"]:
            found |= self.imported(name, level, dotted, names)
        return found - {None, name}

    def loaded(self, name, part):
        """(the files that the loader calls of one part load, True when a loader is used past a literal)."""
        modules, hidden = self.loads(name, part)
        return set().union(*(self.imported(name, 0, dotted, ()) for dotted in modules)) - {name}, hidden

    def python_names(self, name):
        """The tracked files that one Python file names, when the whole of it counts."""
        read_of = self.python(name)
        return self.named_by(name, read_of).union(*(self.loaded(name, part)[0] for part in read_of["parts"]))

    def helper(self, name):
        return name not in self.gone and (name in self.suites or bool(HELPER.search(name))) and name.endswith(".py")

    def helper_binds(self, name):
        """{alias: (helper file, the name taken from it or None)} of the imports of `name` that reach a helper."""
        found = {}
        for bind in (bind for part in self.python(name)["parts"] for bind in part["binds"]):
            alias, _, main, item, _ = self.bound(name, bind)
            if main and self.helper(main):
                found[alias] = (main, item)
        return found

    def registers(self, name, seen):
        """True when helper `name` holds a class that registers, or subclasses a class of a helper that does."""
        read_of = self.python(name)
        if read_of["registers"]:
            return True
        lenders = self.helper_binds(name)
        heads = {base.split(".")[0] for base in read_of["bases"]}
        return any(lenders[head][0] not in seen and self.registers(lenders[head][0], seen | {name})
                   for head in heads & set(lenders))

    def opaque(self, name, parts):
        """True when a helper can run or register something that no used name shows, so it is taken whole."""
        read_of = self.python(name)
        defined = {symbol for part in parts for symbol in part["defines"]}
        if not read_of["plain"] or "__getattr__" in defined or self.registers(name, frozenset()):
            return True
        if any(bind[2] == "*" for part in parts for bind in part["binds"]):
            return True
        lenders = self.helper_binds(name)
        for mark in read_of["marks"]:  # only an imported skip condition is left to clear
            main, item = lenders.get(mark, (None, None))
            if not main or item not in self.python(main)["skips"]:
                return True
        return False

    def from_binding(self, name, bind, used):
        """The (file, symbol) pairs that binding `bind` leads to, for the dotted names `used` of it. No use is the
        whole module."""
        alias, dots, main, item, above = self.bound(name, bind)
        found = {(other, None) for other in above}
        if not main:
            return found
        if not self.helper(main) or alias == "*":
            return found | {(main, None)}
        if item is not None:
            return found | {(main, item)}
        prefix = bind[1].split(".") if bind[3] is None and bind[2] is None else [alias]
        symbols = set()
        for pieces in (use.split(".") for use in used):
            if pieces[:dots] == prefix[:dots] and len(pieces) > dots:
                symbols.add(pieces[dots])
            elif len(pieces) <= dots:
                symbols.add(None)
        return found | {(main, symbol) for symbol in symbols or {None}}

    def narrowed(self, name, symbol):
        """The (file, symbol) pairs one step from the names `symbol` of a helper, from what runs when it is imported
        (BASE), or from all of a suite (SUITE_ROOT)."""
        parts = self.python(name)["parts"]
        whole = {(found, None) for found in self.edges(name)}
        root = symbol == SUITE_ROOT
        if not root and self.opaque(name, parts):
            return whole
        defined, binds = {}, {}
        for part in parts:
            for item in part["defines"]:
                defined.setdefault(item, []).append(part)
            for bind in part["binds"]:
                alias = self.bound(name, bind)[0]
                binds.setdefault(alias, []).append(bind)
        found = set()
        # Importing a helper also runs what it imports at the top.
        for part in (part for part in parts if part["top_import"]):
            for bind in part["binds"]:
                _, _, main, _, above = self.bound(name, bind)
                found |= {(other, None) for other in above}
                if main and self.helper(main):
                    found.add((main, BASE))
        todo = list(parts) if root else [part for part in parts if part["base"]]
        wanted = [] if root or symbol == BASE else [symbol]
        # unittest runs these for a borrowed test class, however the file binds them.
        wanted += [] if root else [item for item in MODULE_FIXTURES if item in defined or item in binds]
        seen = set()
        used_by_root = [use for part in parts for use in part["uses"] + [c[0] for c in part["calls"]]]
        if root:
            for alias, several in binds.items():
                for bind in several:
                    mine = [use for use in used_by_root if use.split(".")[0] == alias]
                    found |= self.from_binding(name, bind, mine)
        while todo or wanted:
            if wanted:
                item = wanted.pop()
                if item in seen:
                    continue
                seen.add(item)
                if item in defined:
                    todo += defined[item]
                elif item in binds:
                    for bind in binds[item]:
                        found |= self.from_binding(name, bind, [])
                else:
                    return whole
                continue
            part = todo.pop()
            loaded, hidden = self.loaded(name, part)
            if not root and (part["opaque"] or hidden):
                return whole
            found |= {(other, None) for other in self.named_by(name, part) | loaded}
            if root:
                continue
            used = part["uses"] + [called for called, _ in part["calls"]]
            heads = {use.split(".")[0] for use in used}
            wanted += [head for head in heads if head in defined]
            for head in heads & set(binds):
                for bind in binds[head]:
                    found |= self.from_binding(name, bind, [use for use in used if use.split(".")[0] == head])
            if not part["top_import"]:  # an import inside this part that binds no name it reads
                for bind in part["binds"]:
                    if self.bound(name, bind)[0] not in heads:
                        found |= self.from_binding(name, bind, [])
        return {(other, item) for other, item in found if other != name}

    def targets(self, node):
        """The (file, symbol) pairs one step from a (file, symbol) pair. A symbol None is the whole file."""
        if node not in self.target_cache:
            name, symbol = node
            if symbol is None or not self.helper(name) or self.python(name)["broken"]:
                found = {(other, None) for other in self.edges(name)}
            else:
                found = self.narrowed(name, symbol)
            self.target_cache[node] = found
        return self.target_cache[node]

    def from_suite(self, suite):
        """(the pairs a suite names, the same to go on from)."""
        if suite.endswith(".py") and not self.python(suite)["broken"]:
            named = self.targets((suite, SUITE_ROOT))
        else:
            named = {(name, None) for name in self.edges(suite)}
        return named, named

    def edges(self, name):
        """The tracked files that one code file names. A data file and a gone one name none."""
        if name not in self.edge_cache:
            if name in self.gone:
                found = set()
            elif name.endswith(".py"):
                found = self.python_names(name)
            elif self.js.get(name, {}).get("unreadable"):
                raise CannotTell("%s cannot be read" % name)
            else:
                folder = posixpath.dirname(name)
                found = {self.string(folder, spec) for spec in self.js.get(name, {}).get("strings", [])}
            self.edge_cache[name] = found - {None, name}
        return self.edge_cache[name]

    def follow(self, named, queue, blocked=()):
        """{file: depth}: 1 for a file the suite names, one more for each import of a file it runs. No way goes on
        through a file of `blocked`. `named` and `queue` hold (file, symbol) pairs."""
        dist = {name: 1 for name, _ in named}
        seen, depth = set(queue), 1
        while queue:
            after = []
            depth += 1
            for node in (node for node in queue if node[0] not in blocked):
                for found in self.targets(node):
                    dist.setdefault(found[0], depth)
                    if found not in seen:
                        seen.add(found)
                        after.append(found)
            queue = after
        return dist

    def shell_names(self, text):
        """(every tracked file that shell source `text` names, the code files a node line runs)."""
        def named_in(piece):
            return [found for found in (join("", m.group(1)) for m in ROOT_PATH.finditer(piece))
                    if found in self.files]

        def code_in(piece):
            return [found for found in named_in(piece) if JS.search(found)]

        folders = [""] + [found for found in (join("", m.group(1) or "") for m in ROOT_CD.finditer(text))
                          if found in self.dirs]
        lines = text.split("\n")
        variables = {}
        for line in lines:
            assign = ASSIGN.match(line)
            if assign:
                variables.setdefault(assign.group(1), []).extend(code_in(assign.group(2)))
        ran = set()
        for line in lines:
            call = NODE_LINE.search(line)
            if not call:
                continue
            for raw in call.group(1).split():
                word = re.sub(r"[;&|)]+$", "", re.sub(r"^[\"']+|[\"']+$", "", re.sub(r"[;&|)]+$", "", raw)))
                for variable in re.findall(r"\$\{?(\w+)\}?", word):
                    ran.update(variables.get(variable, ()))
                ran.update(code_in(word))
                if "$" in word or word.startswith("-") or not JS.search(word):
                    continue
                for base in folders:
                    path = join(base, word)
                    leaf = posixpath.basename(word)
                    if "*" not in leaf:
                        if path in self.files:
                            ran.add(path)
                        continue
                    pattern = entry_pattern(leaf)
                    ran.update(name for name in self.in_dir.get(posixpath.dirname(path), ())
                               if pattern.match(posixpath.basename(name)))
        return set(named_in(text)) | ran, ran

    def suites_for(self, path):
        hits = {}
        for suite in self.suites:
            if any(pattern.match(path) for pattern in self.declared.get(suite, ())):
                hits[suite] = 1
            elif path != suite and path in self.reach.get(suite, ()) and not self.only_sets_up(suite, path):
                hits[suite] = self.reach[suite][path]
        named = {suite for suite in hits if self.reach.get(suite, {}).get(path) == 1}
        for suite in self.last_resort:
            own = any(pattern.match(path) for pattern in self.declared.get(suite, ()))
            if not own and named - set(self.last_resort):
                hits.pop(suite, None)
        hits.update((suite, 1) for folder, suite in self.picks if path.startswith(folder))
        for suite in self.broken:
            hits.setdefault(suite, float("inf"))
        return sorted(hits, key=lambda suite: (hits[suite], suite))


def repo_path(root, arg):
    """The asked path `arg`, as a path of the repository at `root`."""
    path = arg.replace("\\", "/")
    if os.path.isabs(path):
        path = os.path.relpath(path, os.path.abspath(root)).replace(os.sep, "/")
    return posixpath.normpath(path)


def answer(root, profile, paths):
    """The suites of each of `paths`. A gone path is answered by its own read, so it changes no other answer."""
    tracked = set(tracked_files(root))
    gone = frozenset(path for path in paths if path not in tracked and path != "." and not path.startswith("../")
                     and not os.path.isdir(os.path.join(root, path)))
    repos = {}
    answers = []
    for path in paths:
        missing = path in gone
        if missing not in repos:
            repos[missing] = Repo(root, profile, tracked, gone if missing else frozenset())
        answers.append(repos[missing].suites_for(path))
    return answers


def main(argv=None):
    parser = argparse.ArgumentParser(prog="shared_picker.py")
    parser.add_argument("--profile", required=True, choices=sorted(mutate_guard.REPLAY_PROFILES))
    parser.add_argument("--root", default=".")
    parser.add_argument("paths", nargs="+", metavar="path")
    args = parser.parse_args(argv)
    if not os.path.isdir(args.root):
        parser.error("--root %s is no folder" % args.root)
    force_utf8_streams("replace")
    try:
        answers = answer(args.root, mutate_guard.REPLAY_PROFILES[args.profile],
                         [repo_path(args.root, path) for path in args.paths])
    except Stale as error:
        print(error, file=sys.stderr)
        return 1
    except (CannotTell, OSError, ValueError) as error:  # a failed git read is a ValueError
        answers = [["all: %s" % " ".join(str(error).split())]] * len(args.paths)
    for path, lines in zip(args.paths, answers):
        if len(args.paths) > 1:
            print("== %s" % path)
        for line in lines:
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
