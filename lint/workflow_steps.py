"""Read a GitHub workflow's jobs and steps by line, stdlib only: no YAML library on a fresh runner or Mac.

The one home of the step parser, and of the reader of a workflow's `on:` (ci_triggers). lint/test_windows_split.py reads the Windows split with it, and
bin/ci-job runs a job's steps locally with it. It is also the one home of the reader of an `if:` and of
the step-to-flag derivation: .github/scripts/ci-scope.sh runs it as a command (main) for the flags a
picked suite needs to run, and for the flags of the steps a change to checks.yml touches. It reads the layout checks.yml keeps: jobs at 2 spaces,
`      - ` steps, step keys at 8 spaces, `env:` keys and `run: |` bodies at 10.
"""
import ast
import collections
import difflib
import itertools
import json
import os
import re
import sys
from itertools import combinations

MERGE_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".github/stamp.json")


def lint_family(path):
    """merge.lintJobs of the stamp at `path`, the one home of the lint family's job names. No stamp (a copy that holds lint/ and no
    .github/) and a stamp with no list both name the one job `checks`. A stamp that is not JSON raises."""
    if not os.path.exists(path):
        return ("checks",)
    with open(path, encoding="utf-8") as f:
        jobs = json.load(f).get("merge", {}).get("lintJobs")
    return tuple(jobs) if isinstance(jobs, list) and jobs else ("checks",)


# The Linux jobs that hold the suites of the one old `checks` job, split for wall time: the lint family (`checks`, `checks-2` and on,
# read from the stamp), the hooks/ suites (LINUX_HOOK_JOBS), the other suites (checks-rest, checks-rest-2 and checks-rest-3), the
# merge and install suites (checks-merge-install), the install.sh checkout-detection suite (checks-install-checkout, in 4 shard jobs), the merge tool git-half suite (checks-merge-git, in 2 shard jobs),
# the guard progress beat suite (checks-guard-progress) and the debt retire job (checks-debt-retire).
# lint/test_windows_split.py checks that each suite runs in one of them.
LINUX_HOOK_JOBS = ("checks-hooks", "checks-hooks-2", "checks-hooks-3", "checks-hooks-4", "checks-hooks-5", "checks-hooks-6", "checks-hooks-7")
CHECKS_SUITE_JOBS = (*lint_family(MERGE_CONFIG), *LINUX_HOOK_JOBS, "checks-rest", "checks-rest-2", "checks-rest-3", "checks-merge-install", "checks-install-checkout", "checks-install-checkout-2", "checks-install-checkout-3", "checks-install-checkout-4", "checks-merge-git", "checks-merge-git-2", "checks-guard-progress", "checks-debt-retire")
# The lint jobs that stay in a row: each holds one suite, so nothing could run beside it.
ONE_SUITE_LINT_JOBS = ("checks-4", "checks-5", "checks-8", "checks-12")
# The jobs whose suite steps run side by side: `background: true` on each, then one `wait-all:` step (lint/test_windows_split.py
# BackgroundSuites). checks-rest and checks-rest-3 stay in a row: the `project-ops brief tool suite` of checks-rest-3 has a time limit that goes red on a busy machine.
BACKGROUND_JOBS = (*(job for job in lint_family(MERGE_CONFIG) if job not in ONE_SUITE_LINT_JOBS), "checks-merge-install", "checks-rest-2")


def is_wait_step(step):
    """True for a step that waits on background steps: it holds a `wait-all:` key and no `run:`, whatever its name. GitHub refuses an
    `if:` on it and always runs it."""
    return step_key(step, "wait-all") is not None and run_body(step) is None


JOB_LINE_END = r":(?:[ \t]+#[^\n]*)?\s*$"  # after a job key: nothing, or a comment


def job_key_re(name):
    """The pattern of the job key `name` (a regex), bare or quoted."""
    return rf"""(?:{name}|"{name}"|'{name}')"""


ANY_JOB_KEY = job_key_re(r"[\w-]+")


def job_re(name):
    """The pattern of one job: group 1 is the text from its `  name:` line to the next job line. `name` is a regex."""
    return re.compile(rf"^  {job_key_re(name)}{JOB_LINE_END}(.*?)(?=^  {ANY_JOB_KEY}{JOB_LINE_END}|\Z)", re.M | re.S)


def job_ids(text):
    """Each job id in `text`, a workflow's text from its `jobs:` line on, in file order, without its quotes."""
    return [key.strip("\"'") for key in re.findall(rf"^  ({ANY_JOB_KEY}){JOB_LINE_END}", text, re.M)]


def job_block(text, name):
    """Raw text of one job: from its `  name:` line to the next job line. None when the job is absent. Only text under `jobs:` holds jobs
    (a top-level `defaults:` has a `  run:` line too); a text with no `jobs:` line is read whole."""
    top = re.search(r"^jobs:", text, re.M)
    m = job_re(re.escape(name)).search(text, top.end() if top else 0)
    return m.group(1) if m else None


def job_workflow(top, job):
    """The one workflow file in `<top>/.github/workflows/` (*.yml, *.yaml) that holds `job`. -> (path, None), or
    (None, why) when the folder is unreadable or no file, or more than one file, holds it. The file name is the repo's
    own (checks.yml, check.yml), so the job is the key."""
    folder = os.path.join(top, ".github", "workflows")
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith((".yml", ".yaml")))
    except OSError as e:
        return None, "cannot read %s: %s" % (folder, e)
    found = []
    for n in names:
        try:
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                if job_block(f.read(), job) is not None:
                    found.append(n)
        except (OSError, UnicodeError):
            continue  # a file it cannot read names no job; the job is found in another file, or none
    if len(found) == 1:
        return os.path.join(folder, found[0]), None
    if not found:
        return None, "no workflow file in %s has a `%s` job" % (folder, job)
    return None, "more than one workflow file in %s has a `%s` job: %s" % (folder, job, ", ".join(found))


WAKE_STEP = re.compile(r"uses:\s*\$/actions/ci-done-comment\s*\n\s*with:\s*\n\s*job:")


def job_name(text, job):
    """The name a job's check row and job row carry: its `name:` line, quotes and an inline comment removed, else its id. A name written with an
    expression reads as the id, since the text of its rows is not in the file."""
    m = re.search(r"^    name:[ \t]*(.*?)[ \t]*$", job_block(text, job) or "", re.M)
    value = drop_comment(m.group(1)).strip() if m else ""
    if len(value) > 1 and value[0] in "'\"" and value[-1] == value[0]:
        value = value[1:-1]
    return job if not value or "${{" in value else value


def job_names(text):
    """{job id: its check name} for each job under `jobs:`. The one reader that maps an id (the stamp, the ready rows, `needs:`) to the name a check row carries."""
    top = re.search(r"^jobs:", text, re.M)
    ids = job_ids(text[top.end():] if top else "")
    return {job: job_name(text, job) for job in ids}


def folder_job_names(folder):
    """job_names over each workflow file in `folder`, merged; an id that two files hold keeps the first file's name. {} when the folder cannot be read."""
    found = {}
    try:
        for name in sorted(os.listdir(folder)):
            if name.endswith((".yml", ".yaml")):
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    for job, label in job_names(f.read()).items():
                        found.setdefault(job, label)
    except (OSError, UnicodeError):
        pass
    return found


# One install command: a lockfile install, or a framework's type generation (bin/ci-job runs an install CI step under --lint).
INSTALL_CMD = re.compile(r"(?:npm ci|(?:pnpm|yarn) install --(?:frozen-lockfile|immutable)|(?:python3 -m )?pip install(?: -[-\w]+)* -r [^\s|&;`<>$()]+"
                         r"|npx(?: --no-install)? [\w@./-]+ (?:sync|generate))(?: [^|&;`<>$()]*)?")
PIP_INSTALL = re.compile(r"(?:python3 -m )?pip ")  # writes to the active Python, not into the tree


def run_lines(step):
    """The step's run: lines, with no blank line and no comment."""
    return [ln.strip() for ln in (run_body(step) or "").splitlines() if ln.strip() and not ln.strip().startswith("#")]


def is_install(step):
    """True when the step's whole run: is install commands: a lockfile install or a framework's type generation."""
    lines = run_lines(step)
    return bool(lines) and all(INSTALL_CMD.fullmatch(ln) for ln in lines)


def installs_before(block, step_name):
    """The names of the install steps above the step `step_name` of the job `block` that write inside the tree, in workflow order: a pip-only step is left
    out. Each name is the one bin/ci-job gives the step: its `name:` as written, else `step N`, counted with the wait steps removed. [] for no block and no such step."""
    steps = [st for st in step_blocks(block) if not is_wait_step(st)]
    above = []
    for n, st in enumerate(steps, 1):
        name = step_key(st, "name") or "step %d" % n
        if name == step_name:
            return above
        if is_install(st) and not all(PIP_INSTALL.match(ln) for ln in run_lines(st)):
            above.append(name)
    return []


READY_JOB_PREFIX = re.compile(r"^([a-z][a-z0-9_-]*):(.+)$")  # a `<job>:<step>` ready check; a step name that does not open this way is a step of job `checks`


def ready_job_groups(checks):
    """-> {job: [(declared name, bare step name)]} of `merge.readyChecks` `checks`, jobs in first-appearance order. An entry `<job>:<step>` names its job;
    any other entry is a step of job `checks`. The merge tool and the `lag` group of lint/compliance_probes.py read a name with it."""
    groups = {}
    for entry in checks:
        m = READY_JOB_PREFIX.match(entry)
        groups.setdefault(m.group(1) if m else "checks", []).append((entry, m.group(2) if m else entry))
    return groups


def step_blocks(block):
    """Each `      - ` step of a job block, as raw text. Block scalars stay whole.

    The red-job wake step (`uses: $/actions/ci-done-comment` with a `job:` input) ends every job and
    is no suite step, so it is left out (decision ci-wait-reads-run-status). The run-end ci-done step
    passes `needs:`, not `job:`, and stays.
    """
    return [p for p in re.split(r"^(?=      - )", block or "", flags=re.M)
            if p.startswith("      - ") and not WAKE_STEP.search(p)]


# A `shell:` line that runs a step under bin/hang-shell (decision hang-stop): the shell it wraps is the word before the script argument `{0}`.
# With no word, it is the runner's own default shell, and the line is a workflow's `defaults.run.shell`. A Windows job's line starts `python`, the launcher its jobs use; every other line starts `python3`.
# Group 1 is the `-c` snippet, which must run the wrapper (wrapper_path); group 2 is the shell word.
HANG_SHELL = re.compile(r'python3? -I -c "([^"]*)"(?: (bash|pwsh|powershell))? \{0\}')


def names_the_wrapper(node, names):
    """True when a parsed expression is the wrapper's path: a string that ends in bin/hang-shell, a `+` whose right side is one, or a name in `names`."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        node = node.right
    if isinstance(node, ast.Name):
        return node.id in names
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith("bin/hang-shell")


def wrapper_path(snippet):
    """The path expression that a `-c` snippet hands bin/hang-shell to runpy.run_path with, each assigned name replaced by its value, as
    ast.unparse writes it. The call is run_name='__main__', in a statement of its own or as the last part of an `and`: with no such
    run_name the wrapper's main never runs. Read as Python, so a string that only mentions the path or the call is no run. None when
    the snippet runs no wrapper."""
    try:
        tree = ast.parse(snippet)
    except (SyntaxError, ValueError):
        return None
    paths, values = set(), {}

    class Assigned(ast.NodeTransformer):
        def visit_Name(self, node):
            return values.get(node.id, node)

    for node in tree.body:
        if isinstance(node, ast.Assign):
            wraps = names_the_wrapper(node.value, paths)
            value = Assigned().visit(node.value)
            for target in node.targets:
                if isinstance(target, ast.Name):
                    values[target.id] = value
                    if wraps:
                        paths.add(target.id)
        elif isinstance(node, ast.Expr):
            call = node.value
            if isinstance(call, ast.BoolOp) and isinstance(call.op, ast.And):
                call = call.values[-1]
            if (isinstance(call, ast.Call) and ast.unparse(call.func) == "runpy.run_path" and call.args
                    and names_the_wrapper(call.args[0], paths)
                    and any(k.arg == "run_name" and isinstance(k.value, ast.Constant) and k.value.value == "__main__" for k in call.keywords)):
                return ast.unparse(Assigned().visit(call.args[0]))
    return None


def runs_the_wrapper(snippet):
    """True when a `-c` snippet runs bin/hang-shell (wrapper_path)."""
    return wrapper_path(snippet) is not None


def hang_shell_line(value):
    """The match of a `shell:` value that runs bin/hang-shell, or None."""
    m = HANG_SHELL.fullmatch(value or "")
    return m if m and runs_the_wrapper(m.group(1)) else None


def shell_name(value):
    """The shell a `shell:` value names: the one a hang-shell line wraps, else the value as written. None stays None."""
    m = hang_shell_line(value)
    return m.group(2) if m and m.group(2) else value


def is_hang_shell_default(value):
    """True when a `shell:` value runs bin/hang-shell with no shell name, so each step that names none runs the runner's own default shell, as without it."""
    m = hang_shell_line(value)
    return bool(m) and m.group(2) is None


def step_value(step, key):
    """A step's own `key:` value as written (`        key:` or inline `      - key:`), or None. Body lines sit deeper."""
    m = re.search(rf"^(?:      - |        ){re.escape(key)}:[ \t]*(.*?)[ \t]*$", step, re.M)
    return m.group(1) if m else None


def step_key(step, key):
    """step_value, but a `shell:` value reads as the shell it names (shell_name)."""
    value = step_value(step, key)
    return shell_name(value) if key == "shell" else value


def block_scalar(style, lines, floor):
    """The text of a block scalar whose header is `style` (`|` or `>`, with an optional `-` or `+`) and whose body is
    `lines`, the lines after the header. The body is the blank lines and the lines indented `floor` spaces or deeper;
    its indent is that of its first non-blank line, as in YAML, and is removed. A literal block keeps its lines. A folded
    block joins the lines of a paragraph with a space; a blank line between two lines is a newline, and a line indented
    deeper than the body keeps its own line. `-` drops the final newline and `+` keeps the blank lines at the end;
    otherwise the text ends in one newline. None when `style` is not a block header."""
    kind = re.fullmatch(r"([|>])([+-]?)", style)
    if not kind:
        return None
    body = []
    for ln in lines:
        if ln.strip() and len(ln) - len(ln.lstrip(" ")) < floor:
            break
        body.append(ln)
    first = next((ln for ln in body if ln.strip()), None)
    if first is None:
        return ""
    indent = len(first) - len(first.lstrip(" "))
    body = [ln[indent:] if ln.strip() else "" for ln in body]
    trailing = 0
    while not body[-1]:
        body.pop()
        trailing += 1
    while not body[0]:
        body.pop(0)
    if kind.group(1) == ">":
        text, gap, prev = "", 0, None
        for ln in body:
            if not ln:
                gap += 1
                continue
            if prev is not None:
                deeper = ln.startswith(" ") or prev.startswith(" ")
                text += "\n" * (gap + 1 if deeper else gap) if (gap or deeper) else " "
            text, gap, prev = text + ln, 0, ln
    else:
        text = "\n".join(body)
    return text + {"-": "", "": "\n", "+": "\n" * (1 + trailing)}[kind.group(2)]


def run_body(step):
    """A step's `run:` text: the one line, or a block scalar with its 10-space indent removed. None if absent."""
    lines = step.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^(?:      - |        )run:[ \t]*(.*?)[ \t]*$", line)
        if not m:
            continue
        text = block_scalar(drop_comment(m.group(1)), lines[i + 1:], 10)   # a comment after the header is no script
        return m.group(1) if text is None else text
    return None


def drop_comment(value):
    """A map value without its inline comment. A comment is a `#` at the start or after a space or tab, outside
    quotes. A quote opens only at the start of the value, as in YAML, so a lone `'` in `don't/ # x` is text."""
    quote = value[:1] if value[:1] in ("'", '"') else ""
    i = 1 if quote else 0
    while quote and i < len(value):  # skip to the closing quote: `\x` in double quotes, `''` in single quotes
        if quote == '"' and value[i] == "\\":
            i += 2
            continue
        if value[i] == quote:
            if quote == "'" and value[i + 1:i + 2] == "'":
                i += 2
                continue
            i += 1
            break
        i += 1
    for j in range(i, len(value)):
        if value[j] == "#" and (j == 0 or value[j - 1] in " \t"):
            return value[:j].rstrip()
    return value


def step_map(step, key):
    """A step's own `key:` block (`env:` or `with:`) as {name: value}, or {} when it has none. A `|` or `>` value reads
    as its lines (block_scalar, indented past the 10-space keys); other values lose an inline comment."""
    found, inside = {}, False
    lines = step.split("\n")
    for i, line in enumerate(lines):
        if re.match(rf"^(?:      - |        ){re.escape(key)}:[ \t]*$", line):
            inside = True
        elif inside and (m := re.match(r"^          ([\w-]+):[ \t]*(.*?)[ \t]*$", line)):
            value = drop_comment(m.group(2))
            text = block_scalar(value, lines[i + 1:], 11)
            found[m.group(1)] = value if text is None else text
        elif inside and line.strip() and not line.startswith("          "):
            inside = False
    return found


FOLD_MARK = re.compile(r"^>[+-]?\d?[ \t]+")  # left in front of a folded value that `uncommented` joined


def scalar_value(value):
    """A one-line YAML value without its comment and quotes, the escapes read. ValueError on a double-quoted escape not read."""
    text = drop_comment((value or "").strip())
    if not QUOTED.fullmatch(text):
        return text
    return text[1:-1].replace("''", "'") if text.startswith("'") else json.loads(text)


def step_inputs(step):
    """The strict read of a step's `with:`, a block or a one-line flow map: {name, lowercased: its text, without quotes}.
    A value that is not read is None. None when the `with:` itself is not read."""
    def scalar(value):
        try:
            return scalar_value(value)
        except ValueError:
            return None

    lines = step.split("\n")
    at, found = next(((n, m) for n, line in enumerate(lines)
                      for m in [re.match(r"(?:      - |        )with:(.*)$", line)] if m), (None, None))
    if found is None:
        return {}
    inline = drop_comment(found.group(1).strip())
    body = list(itertools.takewhile(lambda line: not line.strip() or line.startswith("         "), lines[at + 1:]))
    inputs = {}
    if inline:
        if any(line.strip() for line in body) or not (inline.startswith("{") and inline.endswith("}")):
            return None
        pair = re.compile(r"""\s*["']?([\w-]+)["']?\s*:\s*('(?:[^']|'')*'|"(?:\\.|[^"\\])*"|[^,{}\[\]'"]*)\s*(?:,|$)""")
        rest = inline[1:-1].strip()
        while rest:
            entry = pair.match(rest)
            if not entry:
                return None
            inputs[entry.group(1).lower()] = scalar(entry.group(2).strip())
            rest = rest[entry.end():].strip()
        return inputs
    pad = next((len(line) - len(line.lstrip(" ")) for line in body if line.strip()), 0)
    for n, line in enumerate(body):
        depth = len(line) - len(line.lstrip(" "))
        if not line.strip() or depth > pad:
            continue
        entry = re.match(r" *([\w-]+):(.*)$", line)
        if depth < pad or not entry:
            return None
        value = drop_comment(entry.group(2).strip())
        under = list(itertools.takewhile(lambda later: not later.strip() or len(later) - len(later.lstrip(" ")) > pad,
                                         body[n + 1:]))
        block = block_scalar(value, under, pad + 1)
        if block is None and not any(later.strip() for later in under):
            block = scalar(FOLD_MARK.sub("", value))
        inputs[entry.group(1).lower()] = block
    return inputs


def step_env(step):
    """A step's own `env:` block as {name: raw value}, or {} when it has none."""
    return step_map(step, "env")


def step_with(step):
    """A step's own `with:` block as {name: raw value}, or {} when it has none."""
    return step_map(step, "with")


GATING_KEYS = ("continue-on-error", "if")


def add_hooks_path():
    """Put hooks/ on sys.path, for a lazy import of one of its modules."""
    hooks = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "hooks")
    if hooks not in sys.path:
        sys.path.insert(0, hooks)


def disables(key, value):
    """True when a `key:` value makes its step or job unable to fail a pull request: `continue-on-error: true`, or an
    `if:` that is always false. The value loses its inline comment first. hooks/guard.py's WORKFLOW_DISABLE_STEP is the
    one home of the disabling forms, so it decides; the import is lazy because guard.py is large and bin/ci-job loads
    this file."""
    add_hooks_path()
    import guard
    return guard.workflow_step_disables(f"{key}: {drop_comment(value).strip()}")


def gating_text(text):
    """The workflow text without each step or job that cannot fail a pull request (see `disables`), so a read of what
    CI runs counts only what can fail. A job's own keys sit at 4 spaces; a step's, by step_key. A comment, a block
    scalar body or a quoted run is never the key."""
    def disabled(own_value):
        return any(disables(key, own_value(key)) for key in GATING_KEYS if own_value(key) is not None)

    def keep(job):
        body = job.group(1)
        if disabled(lambda key: next((m.group(1) for m in re.finditer(rf"^    {key}:[ \t]*(.*?)[ \t]*$", body, re.M)), None)):
            return ""
        first = re.search(r"^      - ", body, re.M)
        if not first:
            return job.group(0)
        live = "".join(s for s in step_blocks(body) if not disabled(lambda key: step_key(s, key)))
        return job.group(0)[:job.start(1) - job.start(0)] + body[:first.start()] + live
    return job_re(r"[\w-]+").sub(keep, text)


_IF_TOKEN = re.compile(r"==|!=|&&|\|\||\(|\)|!|,|'[^']*'|[A-Za-z_][\w.\-]*(?:\(\))?")
_IF_FUNCTIONS = {"always()": True, "cancelled()": False, "success()": True}


def _as_text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _truthy(value):
    return value if isinstance(value, bool) else _as_text(value) != ""


class _IfParser:
    """Recursive descent over one if: expression, without its ${{ }} wrapper. Precedence as GitHub's: ! binds first, then
    == and !=, then &&, then ||. A name the env does not hold reads as empty, as a missing scope output does."""

    def __init__(self, src, env):
        self.toks = _IF_TOKEN.findall(src)
        # Whitespace outside a quoted string is no token; a quoted string keeps its spaces (the suites term pads its suite with them).
        bare = re.sub(r"'[^']*'|\s+", lambda m: m.group(0) if m.group(0).startswith("'") else "", src)
        if bare != "".join(self.toks):
            raise ValueError(f"an if: form this reader does not know: {src!r}")
        self.env = env
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self):
        tok = self.peek()
        if tok is None:
            raise ValueError("an if: ends early")
        self.i += 1
        return tok

    def parse(self):
        value = self.disjunction()
        if self.peek() is not None:
            raise ValueError(f"an if: has text after its end: {self.peek()!r}")
        return _truthy(value)

    # Both operands are parsed before they combine: a short-circuit would leave the right side's tokens unread.
    def disjunction(self):
        value = self.conjunction()
        while self.peek() == "||":
            self.take()
            right = self.conjunction()
            value = _truthy(value) or _truthy(right)
        return value

    def conjunction(self):
        value = self.comparison()
        while self.peek() == "&&":
            self.take()
            right = self.comparison()
            value = _truthy(value) and _truthy(right)
        return value

    def comparison(self):
        value = self.unary()
        if self.peek() in ("==", "!="):
            op = self.take()
            same = _as_text(value).lower() == _as_text(self.unary()).lower()
            return same if op == "==" else not same
        return value

    def unary(self):
        if self.peek() == "!":
            self.take()
            return not _truthy(self.unary())
        return self.primary()

    def primary(self):
        tok = self.take()
        if tok == "(":
            value = self.disjunction()
            if self.take() != ")":
                raise ValueError("an if: has an open parenthesis")
            return value
        if tok.startswith("'"):
            return tok[1:-1]
        if tok in _IF_FUNCTIONS:
            return _IF_FUNCTIONS[tok]
        if tok == "contains":  # contains(haystack, needle): GitHub's case-insensitive substring test, on two values
            if self.take() != "(":
                raise ValueError("an if: has contains without its arguments")
            haystack = self.primary()
            if self.take() != ",":
                raise ValueError("an if: has contains with one argument")
            needle = self.primary()
            if self.take() != ")":
                raise ValueError("an if: has contains with more than two arguments")
            return _as_text(needle).lower() in _as_text(haystack).lower()
        if tok.endswith("()"):
            raise ValueError(f"an if: calls {tok}, which this reader does not know")
        return self.env.get(tok, "")


def if_env(outs, event, results=None, draft=False):
    """The names an if: reads: the event, the pull request's draft flag, each scope output of the run, and each job's result.
    The scope job succeeded unless `results` says otherwise. A name the env does not hold reads as empty."""
    env = {"github.event_name": event, "github.event.pull_request.draft": draft if event == "pull_request" else None}
    env.update({f"needs.scope.outputs.{name}": value for name, value in outs.items()})
    env.update({f"needs.{job}.result": result for job, result in {"scope": "success", **(results or {})}.items()})
    return env


def job_if(text, job):
    """A job's job-level if: expression, without its ${{ }} wrapper. None when the job has no job-level if."""
    m = re.search(r"^    if: (.*)$", job_block(text, job) or "", re.M)
    if m is None:
        return None
    raw = m.group(1).strip()
    wrapped = re.fullmatch(r"\$\{\{(.*)\}\}", raw)
    return (wrapped.group(1) if wrapped else raw).strip()


def job_runs(expr, outs, event, results=None, draft=False):
    """True when the job starts on this run: it has no job-level if, or its if: is true on the run's outputs and job results."""
    return True if expr is None else _IfParser(expr, if_env(outs, event, results, draft)).parse()


def step_runs(raw, outs, event, draft=False):
    """True when a step whose if: is `raw` (with its ${{ }}) runs on this run. A step with no if: runs, as success() is its default."""
    if raw is None:
        return True
    wrapped = re.fullmatch(r"\$\{\{(.*)\}\}", raw.strip())
    return _IfParser((wrapped.group(1) if wrapped else raw).strip(), if_env(outs, event, draft=draft)).parse()


# A suite step runs a test file with python, node or bash: `python3 <path>/test_<name>.py`, `node <path>/test_<name>.mjs`,
# `node --test <path>/<name>.test.mjs` or `bash <path>/test_<name>.sh`. A lint (check_*.py, map-check.sh), a mod runner
# (mod-tests.sh) and a mutation script (mutate_sweep.py) are no suite, so they may run on any delta.
SUITE_CMD = re.compile(r"\b(?:python3?|node|bash)\s+(?:--test\s+)?((?:\S*/)?(?:test_[\w.-]*|[\w.-]+\.test)\.(?:py|mjs|sh))\b")  # group 1: the suite's path


def step_commands(step):
    """The command lines of a step's run: a comment line is no command. A block scalar's body is read through run_body, so each
    line of a multi-line run is a command. The one home of that reading."""
    return [line.strip() for line in (run_body(step) or "").split("\n") if line.strip() and not line.lstrip().startswith("#")]


def suite_paths(step):
    """The repo path of each test suite a step runs (SUITE_CMD's group 1), in run order, one per command line that names one."""
    return [m.group(1) for m in (SUITE_CMD.search(line) for line in step_commands(step)) if m]


def starting_flags(job_expr, step_if, flags, names, event="pull_request", draft=False):
    """-> the smallest tuple of the off flags in `names` that starts the step on an `event` run, or None when no set of them does. A
    step that no flag starts on that event (a schedule or dispatch job) has no flag to set, so it is no miss."""
    off = [n for n in sorted(names) if flags.get(n) == "false"]
    for size in range(1, len(off) + 1):
        for combo in combinations(off, size):
            trial = dict(flags, **{n: "true" for n in combo})
            if job_runs(job_expr, trial, event, draft=draft) and step_runs(step_if, trial, event, draft=draft):
                return combo
    return None


PLATFORMS = ("ubuntu", "windows", "macos")  # a job's runs-on, the cheapest first
SLICE_ENV = ("GUARD_TESTS", "GUARD_FAMILY", "MERGE_TESTS")  # a step with one of these in its env runs a part of its suite
SuiteStep = collections.namedtuple("SuiteStep", "platform job_if step_if suites sliced")


def suite_step_rows(text):
    """-> a SuiteStep for each step of the workflow `text` that runs a suite, in file order. Raises on a text with no job, or a job
    with such a step whose runs-on names no platform of PLATFORMS."""
    jobs = job_names(text)
    if not jobs:
        raise ValueError("the workflow holds no job")
    rows = []
    for job in jobs:
        block = job_block(text, job)
        for step in step_blocks(block):
            suites = set(suite_paths(step))
            if suites:
                runs_on = re.search(r"^    runs-on: ([a-z]+)", block, re.M)
                rows.append(SuiteStep(PLATFORMS.index(runs_on.group(1) if runs_on else None), job_if(text, job), step_key(step, "if"),
                                      suites, bool(set(step_env(step)) & set(SLICE_ENV))))
    return rows


def step_starts(row, outs, event):
    """True when a SuiteStep starts, job and step, on a run that picks: a pull request picks only while it is a draft."""
    draft = event == "pull_request"
    return job_runs(row.job_if, outs, event, draft=draft) and step_runs(row.step_if, outs, event, draft=draft)


def picked_outs(picks, flags, event):
    """-> the scope outputs the `if:` lines read on a run that picks `picks` with `flags`. checks_windows_rest_2 repeats
    checks_windows_rest, and a draft's pr_full is false."""
    outs = dict(flags, checks_windows_rest_2=flags.get("checks_windows_rest", "false"), suites=" %s " % " ".join(sorted(picks)))
    if event == "pull_request":
        outs["pr_full"] = "false"
    return outs


def picked_flags(text, picks, flags, event):
    """-> the off flags to set so that each suite of `picks` has a step of the workflow `text` that runs it on an `event` run. `flags`
    maps each job and suite flag to "true" or "false". A suite that some step already runs on those flags adds none. A step on any
    platform counts, so a suite that only Windows or macOS jobs run counts only there. A step that runs a part of a suite (SLICE_ENV)
    does not count. A suite no step runs gets the flags of one step: a Linux step before a Windows one before a macOS one, then the
    fewest flags, then the flags that start the fewest suite steps. Raises on a text or an if: this reader cannot read."""
    rows = suite_step_rows(text)
    outs = picked_outs(picks, flags, event)
    own = {pick: [row for row in rows if pick in row.suites and not row.sliced] for pick in picks}
    found = set()

    def started(combo):
        trial = dict(outs, **{name: "true" for name in combo})
        return sum(step_starts(row, trial, event) and not step_starts(row, outs, event) for row in rows)

    # The suites with the fewest steps go first, so a flag one of them needs can serve a suite that has a choice.
    for pick in sorted(own, key=lambda name: (len(own[name]), name)):
        if any(step_starts(row, outs, event) for row in own[pick]):
            continue
        choices = []
        for row in own[pick]:
            reads = set(re.findall(r"needs\.scope\.outputs\.(\w+)", f"{row.step_if or ''} {row.job_if or ''}"))
            # Only a flag of `flags` (or checks_windows_rest_2, its copy) can be turned on. pr_full, the draft's form of the run, is no flag.
            reads &= set(flags) | {"checks_windows_rest_2"}
            combo = starting_flags(row.job_if, row.step_if, outs, reads, event, draft=event == "pull_request")
            if combo is not None:
                choices.append((row.platform, len(combo), combo))
        if choices:
            combo = min(choices, key=lambda choice: (choice[0], choice[1], started(choice[2]), choice[2]))[2]
            combo = {"checks_windows_rest" if name == "checks_windows_rest_2" else name for name in combo}
            found |= combo
            outs.update({name: "true" for name in combo})
            outs["checks_windows_rest_2"] = outs.get("checks_windows_rest", "false")
    return found


WORKFLOW_PATH = ".github/workflows/checks.yml"
# A changed step narrows only with these keys and with commands of this form: one test or check file, and no shell operator.
PLAIN_KEYS = re.compile(r"(?:      - |        )(name|background|if|env|run):(?:[ \t]+(.*?))?[ \t]*$")
PLAIN_COMMAND = re.compile(r"(?:python3?|node(?: --test)?|bash) +(?:\S*/)?(?:test_[\w.-]*|check_[\w.-]*|[\w.-]+\.test)\.(?:py|mjs|sh)"
                           r"(?: +[^;&|<>`$()\\]*)?")
BLOCK_HEADER = re.compile(r"(?::|^\s*-)\s+[|>][0-9+-]*\s*(?:#.*)?$")


# The value of a line: what follows its `- ` marks and its `key:`, if it has them.
LINE_KEY = re.compile(r"""\s*(?:- +)*(?:(?:"[^"\\]*"|'[^']*'|[^\s'"#&*!\[{][^:]*):(?:\s+|$))?""")
QUOTED = re.compile(r""""(?:[^"\\]|\\.)*"|'(?:[^']|'')*'""")


def refuse_unreadable(value):
    """Raise ValueError on a value this line reader cannot follow: an anchor, alias or tag, which gives a text a second use or
    another reading, and a quoted value or flow collection that does not close on its line, whose later lines could look like comments."""
    if value[:1] in ("&", "*", "!"):
        raise ValueError("an anchor, alias or tag: %r" % value)
    if value[:1] in ("'", '"') and not QUOTED.match(value):
        raise ValueError("a quoted value runs over more than one line")
    if value[:1] in ("[", "{") and (not drop_comment(value).endswith(("]", "}")) or re.search(r"[\[{,:]\s*[&*!]", value)):
        raise ValueError("a flow collection this reader does not know: %r" % value)


def without_comments(text):
    """The workflow text without full-line comments and blank lines. A block scalar's body (`|` or `>`) is content, so it is kept
    whole. Raises ValueError on a value refuse_unreadable refuses."""
    kept, column = [], None
    for line in text.split("\n"):
        if column is not None:
            if not line.strip() or len(line) - len(line.lstrip(" ")) > column:
                kept.append(line)
                continue
            column = None
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        refuse_unreadable(line[LINE_KEY.match(line).end():])
        if BLOCK_HEADER.search(line):
            column = len(re.match(r"[ -]*", line).group(0))
        kept.append(line)
    return "\n".join(kept)


def workflow_parts(text):
    """-> (the text above `jobs:`, a (job id, the job's own lines, its raw steps) for each job). Every line is in one of them.
    Raises ValueError on a text with no `jobs:` line or a job line this reader does not know."""
    split = re.split(r"^jobs:[ \t]*$\n?", without_comments(text), maxsplit=1, flags=re.M)
    if len(split) != 2:
        raise ValueError("the workflow has no jobs: line")
    top, rest = split
    jobs = []
    for chunk in filter(None, re.split(r"^(?=  \S)", rest, flags=re.M)):
        lines = chunk.rstrip().split("\n")
        name = re.fullmatch(r"  ([\w-]+):[ \t]*", lines[0])
        if not name:
            raise ValueError("a job line this reader does not know: %r" % lines[0])
        first = next((i for i, line in enumerate(lines) if line.startswith("      - ")), len(lines))
        end = next((i for i in range(first + 1, len(lines)) if lines[i] and not lines[i].startswith("      ")), len(lines))
        steps = [s.rstrip() for s in re.split(r"^(?=      - )", "\n".join(lines[first:end]), flags=re.M) if s]
        jobs.append((name.group(1), lines[:first] + lines[end:], steps))
    return top, jobs


def is_plain_step(step):
    """True when a step has only the PLAIN_KEYS, a one-line name: and if:, and each command of its run: is one PLAIN_COMMAND."""
    key, block = None, False
    for line in step.split("\n"):
        if not line.strip():
            continue
        if line.startswith("      - ") or len(line) - len(line.lstrip(" ")) <= 8:
            m = PLAIN_KEYS.match(line)
            if not m:
                return False
            key, block = m.group(1), bool(BLOCK_HEADER.search(line))
        elif not (key == "env" or (key == "run" and block)):
            return False  # a second line of a name:, an if: or a one-line run:
    commands = step_commands(step)
    return bool(commands) and all(PLAIN_COMMAND.fullmatch(command) for command in commands)


# The scope outputs that are no flag and that the lint and heavy jobs' if: lines read, with the values .github/scripts/ci-scope.sh
# writes on a queue or push run. An if: that reads any other such output is doubt.
QUEUE_VALUES = {"pr_full": "true", "records_only_skip": "false", "records_only_short_run": "false", "draft_proven": "false",
                "skip_comment_delta": "false"}


def reads_only(expr, outputs):
    """True when each name an if: reads is one the run gives a value: a github context, the scope job's result or one of
    `outputs`. Any other name reads as empty here, so `!=` and `!` on it would read true with no ground."""
    names = [t for t in _IF_TOKEN.findall(expr or "") if (t[0].isalpha() or t[0] == "_") and t != "contains" and not t.endswith("()")]
    return all(name.startswith("github.") or name == "needs.scope.result" or name in outputs for name in names)


def touched_step_flags(old, new, flags, event):
    """-> the off flags of `flags` to turn on so that each step that differs between the workflow texts `old` and `new` starts on an
    `event` run. `flags` maps each job and suite flag to "true" or "false"; the run's suites are `all`. A step that starts already
    adds none. Doubt gives every off flag: an unreadable text or if:, a change outside the steps, a changed step that is not plain or
    whose if: lines read a name with no value (reads_only),
    and a step that does not start already and that no set of the flags its if: lines read can start."""
    off = {name for name, value in flags.items() if value == "false"}

    def mirrored(values):
        return {**QUEUE_VALUES, **values, "checks_windows_rest_2": values.get("checks_windows_rest", "false"), "suites": "all"}

    try:
        (top, jobs), (new_top, new_jobs) = workflow_parts(old), workflow_parts(new)
        if top != new_top or [job[:2] for job in jobs] != [job[:2] for job in new_jobs]:
            return off
        outs, found = mirrored(flags), set()
        outputs = {"needs.scope.outputs.%s" % name for name in outs}  # the run's own values
        for (job, _, before), (_, _, after) in zip(jobs, new_jobs):
            expr = job_if(new, job)
            changed = []
            for tag, i, j, k, m in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
                if tag != "equal":
                    changed += before[i:j] + after[k:m]
            for step in changed:
                step_if = step_key(step, "if")
                if not (is_plain_step(step) and reads_only(expr, outputs) and reads_only((step_if or "").strip("${} "), outputs)):
                    return off
                if job_runs(expr, outs, event) and step_runs(step_if, outs, event):
                    continue
                reads = set(re.findall(r"needs\.scope\.outputs\.(\w+)", f"{step_if or ''} {expr or ''}"))
                combo = starting_flags(expr, step_if, outs, reads & (set(flags) | {"checks_windows_rest_2"}), event)
                if combo is None:
                    return off  # the if: may read a name this reader has no value for
                combo = {"checks_windows_rest" if name == "checks_windows_rest_2" else name for name in combo}
                found |= combo
                outs = mirrored(dict(outs, **{name: "true" for name in combo}))
        return found
    except ValueError:
        return off


FOLDED = re.compile(r"^(\s*)(- )?[\w-]+:\s*>[+-]?\d?\s*$")


def uncommented(text):
    """`text` with each `#` comment cut, one pass that skips quoted strings. Backslash-continued
    lines join, so a flag on a continuation line stays with its command."""
    out = []
    for line in text.replace("\\\n", " ").splitlines():
        quote, cut = None, len(line)
        for i, ch in enumerate(line):
            if quote:
                if ch == quote:
                    quote = None
            elif ch in "\"'" and not (i and line[i - 1].isalnum()):
                quote = ch  # a quote after a letter is an apostrophe in text, as in "don't"
            elif ch == "#" and (i == 0 or line[i - 1].isspace()):
                cut = i
                break
        out.append(line[:cut])
    return folded(out)


def folded(lines):
    """A YAML folded scalar (`run: >`) is one command over several lines, so its lines join onto
    the key's line, and the line count stays the same."""
    out, key, indent = [], None, 0
    for line in lines:
        if key is not None and (not line.strip() or len(line) - len(line.lstrip()) > indent):
            out[key] += " " + line.strip()
            out.append("")
            continue
        key, match = None, FOLDED.match(line)
        if match:
            key, indent = len(out), len(match[1])
        out.append(line)
    return out


def ci_block(text, key):
    """(inline value, body lines) of the top-level `key:` of an uncommented workflow, or None."""
    found = re.search(r"""^(["']?)%s\1:[ \t]*(.*?)[ \t]*$""" % key, text, re.M)
    if not found:
        return None
    body = []
    for line in text[found.end():].split("\n")[1:]:
        if line.strip() and not line.startswith((" ", "- ")):
            break
        body.append(line)
    return found.group(2), [line for line in body if line.strip()]


def ci_list(inline, body, form=r"[\w-]+"):
    """The names of a YAML list: a flow list, one scalar, or `- item` lines. None for another shape, or for a name that
    does not match `form`."""
    if inline.startswith("[") and inline.endswith("]"):
        words = inline[1:-1].split(",")
    elif inline:
        words = [inline]
    else:
        words = [line.strip()[2:] for line in body if line.strip().startswith("- ")]
        if len(words) != len(body):
            return None
    words = [word.strip().strip("\"'") for word in words if word.strip()]
    return words if all(re.fullmatch(form, word) for word in words) else None


def ci_group_types(value, lines):
    """The `types` of a `merge_group` event, from its inline `value` and its body `lines`: a list, None when it names none,
    False when unreadable."""
    if value:
        if lines:
            return False
        if value in ("{}", "null", "~"):
            return None
        pair = r"""[ \t]*([\w-]+):[ \t]*(\[[^][{}]*\]|[^][{},]+)[ \t]*"""
        if not re.fullmatch(r"\{%s(,%s)*\}" % (pair, pair), value):
            return False
        types = dict(re.findall(pair, value[1:-1])).get("types")
        if types is None:
            return None
        names = ci_list(types.strip(), [])
        return False if names is None else names
    types, at = None, 0
    depth = len(lines[0]) - len(lines[0].lstrip()) if lines else 0
    while at < len(lines):
        entry = re.fullmatch(r"""["']?([\w-]+)["']?:[ \t]*(.*?)""", lines[at].strip())
        if not entry or len(lines[at]) - len(lines[at].lstrip()) != depth:
            return False
        under = list(itertools.takewhile(lambda line: len(line) - len(line.lstrip()) > depth or line.lstrip().startswith(("- ", "]")),
                                         lines[at + 1:]))
        if entry.group(1) == "types":
            flow = " ".join([entry.group(2), *(line.strip() for line in under)]).strip()  # a flow list may run over several lines
            types = ci_list(flow, []) if flow.startswith("[") else ci_list(entry.group(2), under)
            if types is None or (entry.group(2) and under and not flow.startswith("[")):
                return False
        at += 1 + len(under)
    return types


def ci_triggers(text, push=None):
    """{event: its `types` list, or None when it names none}. None when `on:` has a shape this does not read.
    `push`: a dict that gets the filters of the `push` event, {key: patterns} for `branches`, `branches-ignore`, `tags` and
    `tags-ignore`, or None under "unread" when the filters have a shape this does not read."""
    found = ci_block(text, "on")
    if found is None:
        return None
    inline, body = found
    if inline or not body or body[0].lstrip().startswith("- "):
        names = ci_list(inline, body)
        return None if names is None else dict.fromkeys(names)
    indent = len(body[0]) - len(body[0].lstrip())
    events, values, event = {}, {}, None
    for line in body:
        if len(line) - len(line.lstrip()) == indent:
            entry = re.fullmatch(r"""["']?([\w-]+)["']?:[ \t]*(.*?)""", line.strip())
            if not entry or (entry.group(1) == "pull_request" and entry.group(2).startswith(("{", "*", "&"))):
                return None
            event = entry.group(1)
            events[event], values[event] = [], entry.group(2)
        elif event is None:
            return None
        else:
            events[event].append(line)
    if push is not None and "push" in events:
        push.update(ci_push_filters(values["push"], events["push"]))
    for name, lines in events.items():
        if name == "merge_group":
            events[name] = ci_group_types(values[name], lines)
            if events[name] is False:
                return None
            continue
        types = None
        for at, line in enumerate(lines):
            entry = re.fullmatch(r"(\s*)types:[ \t]*(.*?)[ \t]*", line)
            if entry:
                depth, items = len(entry.group(1)), []
                for later in lines[at + 1:]:
                    if len(later) - len(later.lstrip()) < depth or not later.lstrip().startswith("- "):
                        break
                    items.append(later)
                types = ci_list(entry.group(2), items)
                if types is None and name == "pull_request":
                    return None
        events[name] = types
    return events


def ci_push_filters(value, lines):
    """The ref filters of a `push` event, from its inline `value` and its body `lines`, as ci_triggers gives them."""
    unread = {"unread": None}
    if value:
        return {} if value in ("{}", "null", "~") and not lines else unread
    found, at = {}, 0
    depth = len(lines[0]) - len(lines[0].lstrip()) if lines else 0
    while at < len(lines):
        entry = re.fullmatch(r"""["']?([\w-]+)["']?:[ \t]*(.*?)""", lines[at].strip())
        if not entry or len(lines[at]) - len(lines[at].lstrip()) != depth:
            return unread
        under = list(itertools.takewhile(lambda line: len(line) - len(line.lstrip()) > depth or line.lstrip().startswith(("- ", "]")),
                                         lines[at + 1:]))
        key, inline = entry.groups()
        if key in ("branches", "branches-ignore", "tags", "tags-ignore"):
            flow = " ".join([inline, *(line.strip() for line in under)]).strip()  # a flow list may run over several lines
            # A YAML alias or anchor is not read: unquoted `*name` and `&name` stand for another line's value.
            if any(word.lstrip("- [").startswith(("*", "&")) for word in [inline, *(line.strip() for line in under)]):
                return unread
            names = ci_list(flow, [], r"[^\s\[\]{}]+") if flow.startswith("[") else ci_list(inline, under, r"[^\s\[\]{}]+")
            if names is None or (inline and under and not flow.startswith("[")):
                return unread
            found[key] = names
        at += 1 + len(under)
    return found


def main_touched(argv):
    """`BASE EVENT FLAGS ON`: print touched_step_flags of WORKFLOW_PATH from BASE to HEAD of the repository in the current folder.
    A failed git read raises, so the exit is not 0."""
    add_hooks_path()
    import _nowindow
    base, event, names, on = argv
    flags = {name: "true" if name in on.split() else "false" for name in names.split()}
    old, new = (_nowindow.run(["git", "show", "%s:%s" % (rev, WORKFLOW_PATH)], capture_output=True, check=True).stdout.decode("utf-8")
                for rev in (base, "HEAD"))
    print(" ".join(sorted(touched_step_flags(old, new, flags, event))))
    return 0


def main(argv):
    """`touched ...` runs main_touched. Else `WORKFLOW EVENT FLAGS ON PICKS`, the last three space-separated lists: print the flags of FLAGS, off in ON, that a suite of
    PICKS needs to run in WORKFLOW (picked_flags), on one line. An unreadable workflow or if: raises, so the exit is not 0."""
    if argv[:1] == ["touched"]:
        return main_touched(argv[1:])
    workflow, event, names, on, picks = argv
    flags = {name: "true" if name in on.split() else "false" for name in names.split()}
    with open(workflow, encoding="utf-8") as f:
        print(" ".join(sorted(picked_flags(f.read(), set(picks.split()), flags, event))))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
