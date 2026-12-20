"""Read a GitHub workflow's jobs and steps by line, stdlib only: no YAML library on a fresh runner or Mac.

The one home of the step parser. lint/test_windows_split.py reads the Windows split with it, and
bin/ci-job runs a job's steps locally with it. It reads the layout checks.yml keeps: jobs at 2 spaces,
`      - ` steps, step keys at 8 spaces, `env:` keys and `run: |` bodies at 10.
"""
import ast
import os
import re
import sys

# The Linux jobs that hold the suites of the one old `checks` job, split for wall time: the lint family (`checks`, `checks-2`, `checks-3`
# and `checks-4`, named by merge.lintJobs in .github/stamp.json), the hooks/ suites (checks-hooks and checks-hooks-2), the other suites (checks-rest and checks-rest-2), the
# merge and install suites (checks-merge-install), the install.sh checkout-detection suite (checks-install-checkout, in 3 shard jobs), the merge tool git-half suite (checks-merge-git, in 2 shard jobs)
# and the guard progress beat suite (checks-guard-progress).
# lint/test_windows_split.py checks that each suite runs in one of them.
CHECKS_SUITE_JOBS = ("checks", "checks-2", "checks-3", "checks-4", "checks-hooks", "checks-hooks-2", "checks-rest", "checks-rest-2", "checks-merge-install", "checks-install-checkout", "checks-install-checkout-2", "checks-install-checkout-3", "checks-merge-git", "checks-merge-git-2", "checks-guard-progress", "checks-debt-retire")


def job_re(name):
    """The pattern of one job: group 1 is the text from its `  name:` line to the next job line. `name` is a regex."""
    return re.compile(rf"^  {name}:\s*$(.*?)(?=^  [\w-]+:\s*$|\Z)", re.M | re.S)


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
    ids = re.findall(r"^  ([\w-]+):[ \t]*$", text[top.end():] if top else "", re.M)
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
# Group 1 is the `-c` snippet, which must run the wrapper (runs_the_wrapper); group 2 is the shell word.
HANG_SHELL = re.compile(r'python3? -I -c "([^"]*)"(?: (bash|pwsh|powershell))? \{0\}')


def names_the_wrapper(node, names):
    """True when a parsed expression is the wrapper's path: a string that ends in bin/hang-shell, a `+` whose right side is one, or a name in `names`."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        node = node.right
    if isinstance(node, ast.Name):
        return node.id in names
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith("bin/hang-shell")


def runs_the_wrapper(snippet):
    """True when a `-c` snippet hands bin/hang-shell to runpy.run_path with run_name='__main__', in a statement of its own or as the last part of an `and`.
    With no such run_name the wrapper's main never runs. Read as Python, so a string that only mentions the path or the call is no run."""
    try:
        tree = ast.parse(snippet)
    except (SyntaxError, ValueError):
        return False
    paths = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and names_the_wrapper(node.value, paths):
            paths.update(target.id for target in node.targets if isinstance(target, ast.Name))
        elif isinstance(node, ast.Expr):
            call = node.value
            if isinstance(call, ast.BoolOp) and isinstance(call.op, ast.And):
                call = call.values[-1]
            if (isinstance(call, ast.Call) and ast.unparse(call.func) == "runpy.run_path" and call.args
                    and names_the_wrapper(call.args[0], paths)
                    and any(k.arg == "run_name" and isinstance(k.value, ast.Constant) and k.value.value == "__main__" for k in call.keywords)):
                return True
    return False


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


def step_key(step, key):
    """A step's own `key:` value (`        key:` or inline `      - key:`), or None. Body lines sit deeper. A `shell:` value reads as
    the shell it names (shell_name)."""
    m = re.search(rf"^(?:      - |        ){re.escape(key)}:[ \t]*(.*?)[ \t]*$", step, re.M)
    if not m:
        return None
    return shell_name(m.group(1)) if key == "shell" else m.group(1)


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


def step_env(step):
    """A step's own `env:` block as {name: raw value}, or {} when it has none."""
    return step_map(step, "env")


def step_with(step):
    """A step's own `with:` block as {name: raw value}, or {} when it has none."""
    return step_map(step, "with")


GATING_KEYS = ("continue-on-error", "if")


def disables(key, value):
    """True when a `key:` value makes its step or job unable to fail a pull request: `continue-on-error: true`, or an
    `if:` that is always false. The value loses its inline comment first. hooks/guard.py's WORKFLOW_DISABLE_STEP is the
    one home of the disabling forms, so it decides; the import is lazy because guard.py is large and bin/ci-job loads
    this file."""
    hooks = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "hooks")
    if hooks not in sys.path:
        sys.path.insert(0, hooks)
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
