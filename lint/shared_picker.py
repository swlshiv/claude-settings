#!/usr/bin/env python3
"""The shared test picker: the suites of a repository that can catch a mistake in a file.

    python3 lint/shared_picker.py --profile <row> [--root <repo>] <path>...

`--profile` names a row of REPLAY_PROFILES (hooks/mutate_guard.py). The root is the working folder when not given, and
a root that is no folder is a usage error.
One path prints its suites, narrowest first, one repo path per line; none prints nothing. More than one path reads the
repository once and prints `== <path>` before each answer. A run that cannot tell prints `all: <reason>` in place of a
list. All of these exit 0. A `reads:` or `picks` entry that matches no tracked file exits 1 and names it.

The suites are the tracked files that a `tests` pattern of the row's parts matches. A tracked file that looks like a
test and that no part matches is named on stderr. A suite that does not parse is always picked.
A suite may declare the files it reads in comments alone on their line: `// reads: a/b.sh src/**/*.astro` (`#` in
shell). `*` stays in one folder, `**/` is zero or more folders, a last `/**` is every file below, `[` and `]` are literal.
What a suite names:
  JavaScript, TypeScript  each string literal that resolves to a tracked file: tried against the suite's folder, each
                          parent, then the root. A file that is not code is named only by a string that holds `/`, so a
                          bare word is no name. Comments and template text name nothing, but in JSX every quote pair on a
                          line counts (lint/shared_picker_js.mjs). `./n.js` with no tracked n.js names n.ts or n.tsx.
  shell                   each `$root/<path>` that resolves to a tracked file, outside comments and heredoc bodies. A
                          code file is also run when a `node` line gives it: by that path, by a variable that holds it,
                          or by a relative path or `*` glob read from a `cd "$root/<dir>"` folder.
  Swift                   `reads:` lines only, and the row's `picks` key: {"<folder>/": ["<suite>", ...]}.
Narrowest first: a suite that names or declares the file (depth 1), then one that reaches it through the imports of a
code file it runs (depth 2 and up). A suite that is the path itself is picked only by a declaration.
Known limits, a path in these forms is not followed: a path joined from bare segments, a template-literal import, an
import with no file extension, a shell glob loop, a file that only an imported module names by a string.
Cost: one `git ls-files`, one read of each suite and code file, one node process.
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
from utf8_streams import force_utf8_streams  # noqa: E402

READER = os.path.join(HOME, "lint", "shared_picker_js.mjs")
CODE = re.compile(r"\.(?:[mc]?[jt]s|[jt]sx)$")
ROOT_VAR = r"(?:\$\{(?:root|ROOT|repo|REPO|repo_root|REPO_ROOT)\}|\$(?:root|ROOT|repo|REPO|repo_root|REPO_ROOT)\b)"
ROOT_PATH = re.compile(ROOT_VAR + r"/([^\s\"'`$*?;&|()<>{}\\]+)")
ROOT_CD = re.compile(r"\bcd\s+[\"']?" + ROOT_VAR + r"(/[^\s\"'`;&|)]*)?")
ASSIGN = re.compile(r"^\s*(?:local\s+|export\s+|declare\s+)?([A-Za-z_]\w*)=(.*)$")
NODE_LINE = re.compile(r"(?:^|[\s;&|(`])node(?=\s)(.*)$")
LOOKS_LIKE_TEST = re.compile(r"\.test\.(?:[mc]?[jt]s|[jt]sx)$|(^|/)tests/test_[^/]*\.(?:sh|py|[mc]?js)$|Tests\.swift$")


class CannotTell(Exception):
    """The reason no list can be given: every test."""


class Stale(Exception):
    """A declared entry that matches no tracked file."""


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

    def __init__(self, root, profile):
        parts = list(profile["parts"].values()) if "parts" in profile else [profile]
        self.root = root
        self.files = set(tracked_files(root))
        self.dirs = {""}
        self.in_dir = {}
        for name in self.files:
            folder = posixpath.dirname(name)
            self.in_dir.setdefault(folder, []).append(name)
            while folder:
                self.dirs.add(folder)
                folder = posixpath.dirname(folder)
        patterns = [re.compile(part["tests"]) for part in parts]
        self.suites = sorted(name for name in self.files if any(pattern.search(name) for pattern in patterns))
        if not self.suites:
            raise CannotTell("no file matches the tests setting")
        for name in sorted(self.files):
            if LOOKS_LIKE_TEST.search(name) and not any(pattern.search(name) for pattern in patterns):
                print("shared_picker: %s looks like a test, and no part of the profile matches it" % name,
                      file=sys.stderr)
        for suite in self.suites:
            if not (CODE.search(suite) or suite.endswith((".sh", ".swift"))):
                raise CannotTell("no reader for the suite %s" % suite)

        shell = {suite: shell_read(read(root, suite)) for suite in self.suites if suite.endswith(".sh")}
        runs = {suite: self.shell_names(text) for suite, (text, _, _) in shell.items()}
        js_suites = [suite for suite in self.suites if CODE.search(suite)]
        swift = [suite for suite in self.suites if suite.endswith(".swift") and "reads:" in read(root, suite)]
        code = []
        if js_suites or any(ran for _, ran in runs.values()):
            code = sorted(name for name in self.files if CODE.search(name))
        self.js = javascript(root, sorted(set(code) | set(swift)), js_suites)
        self.edge_cache = {}

        declared = {suite: entries for suite, (_, entries, _) in shell.items()}
        declared.update((suite, self.js.get(suite, {}).get("reads", [])) for suite in js_suites + swift)
        self.declared, stale = {}, []
        for suite, entries in sorted(declared.items()):
            self.declared[suite] = [entry_pattern(entry) for entry in entries]
            stale += ["%s reads %s, which matches no tracked file" % (suite, entry)
                      for entry, pattern in zip(entries, self.declared[suite])
                      if not any(pattern.match(name) for name in self.files)]
        self.picks = [(folder, suite) for part in parts for folder, suites in part.get("picks", {}).items()
                      for suite in suites]
        stale += ["picks %s names %s, which is no suite" % (folder, suite)
                  for folder, suite in self.picks if suite not in self.suites]
        if stale:
            raise Stale("\n".join("shared_picker: " + line for line in stale))

        self.broken = {suite for suite, (_, _, bad) in shell.items() if bad}
        self.broken |= {suite for suite in js_suites if self.js.get(suite, {}).get("broken")}
        for suite in sorted(self.broken):
            print("shared_picker: %s does not parse, so it is always picked" % suite, file=sys.stderr)
        self.reach = {}
        for suite in js_suites:
            queue = sorted(self.edges(suite))
            named = {self.resolve(posixpath.dirname(suite), spec) for spec in self.js.get(suite, {}).get("strings", [])
                     if "/" in spec and not CODE.search(spec)}
            self.reach[suite] = self.follow(set(queue) | (named - {None}), queue)
        for suite, (named, ran) in runs.items():
            self.reach[suite] = self.follow(named, sorted(ran))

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

    def edges(self, name):
        """The code files one code file names."""
        if name not in self.edge_cache:
            if self.js.get(name, {}).get("unreadable"):
                raise CannotTell("%s cannot be read" % name)
            found = {self.resolve(posixpath.dirname(name), spec) for spec in self.js.get(name, {}).get("strings", [])
                     if CODE.search(spec)}
            self.edge_cache[name] = found - {None, name}
        return self.edge_cache[name]

    def follow(self, named, queue):
        """{file: depth}: 1 for a file the suite names, one more for each import of a file it runs."""
        dist = dict.fromkeys(named, 1)
        while queue:
            after = []
            for name in queue:
                for found in sorted(self.edges(name)):
                    if found not in dist:
                        dist[found] = dist[name] + 1
                        after.append(found)
            queue = after
        return dist

    def shell_names(self, text):
        """(every tracked file that shell source `text` names, the code files a node line runs)."""
        def named_in(piece):
            return [found for found in (join("", m.group(1)) for m in ROOT_PATH.finditer(piece))
                    if found in self.files]

        def code_in(piece):
            return [found for found in named_in(piece) if CODE.search(found)]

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
                if "$" in word or word.startswith("-") or not CODE.search(word):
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

    def suites_for(self, arg):
        path = arg.replace("\\", "/")
        if os.path.isabs(path):
            path = os.path.relpath(path, os.path.abspath(self.root)).replace(os.sep, "/")
        path = posixpath.normpath(path)
        hits = {}
        for suite in self.suites:
            if any(pattern.match(path) for pattern in self.declared.get(suite, ())):
                hits[suite] = 1
            elif path not in self.suites and path in self.reach.get(suite, ()):
                hits[suite] = self.reach[suite][path]
        hits.update((suite, 1) for folder, suite in self.picks if path.startswith(folder))
        for suite in self.broken:
            hits.setdefault(suite, float("inf"))
        return sorted(hits, key=lambda suite: (hits[suite], suite))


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
        repo = Repo(args.root, mutate_guard.REPLAY_PROFILES[args.profile])
        answers = [repo.suites_for(path) for path in args.paths]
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
