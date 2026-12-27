"""The guard's paths family: the paths and diff rules, with builder-refuse.

guard.py is the only entry point, and it calls these checks in its fixed order. The family holds the test-path
and workflow-path readers, the builder's write and commit refusals, the role write rules, and the diff judged at
commit, push and stop. Other files reach these names through `guard`.
This module's own `Rule index:` section lists each rule added
here; guard.py's header lists the earlier ones.
"""
# INSTALL_ID = "uninstalled"

import difflib
import json
import os
import re
import shlex
import sys

import guard_builder_js_merge
import guard_core
from guard_checkout import drive_form_cwd
from guard_cite import RECORD_LAYOUT_FILE
from guard_core import (
    AUTHOR_ROLE, BUILDER_ROLE, DESIGNER_ROLE, MARK_START, MARK_STOP, POWERSHELL_CALL, REPLAY_MARKS, ROLE_MARK,
    WRITER_ROLE, _expanded, agent_role, basename, is_worktree, layout_module, mark_role, norm, quote_advance, record,
    refuse, split_segments,
)
from guard_frozen import _shell_write_hit, interpreter_write_hit
from guard_merge import settings_roots
from guard_model_cap import write_content_parts
from guard_shared_tree import in_any_session_scratchpad, under_session_scratchpad


TEST_BASENAME = re.compile(
    r"^(?:test_.*\.py|.*_test\.(?:py|go)|.*\.test\.[cm]?[jt]sx?|.*\.spec\..+|conftest\.py"
    r"|jest\.setup\..+|(?:.*[-_]selftest|selftest_.*)\.(?!md$).+"
    # Shell/PowerShell test suites (incident 2026-10-03): `test_*.sh`, `*_test.sh`, `*.test.ps1`,
    # `*.Tests.ps1` (match runs on the lowercased basename, so `.Tests.ps1` arrives as `.tests.ps1`).
    r"|test_.*\.sh|.*_test\.sh|.*\.tests?\.ps1"
    r"|test_.*\.(?:[cm]js|[jt]sx?))$")
# SELF-TEST files (`*-selftest.*`, `*_selftest.*`, `selftest_*.*`) are test paths, except .md notes.
# `selftestify.py`, `myselftest.py` and a bare `scripts/selftest` match no shape.
# Case matters: `FooTest.java` is a test, `Contest.java` is not.
JAVA_TEST = re.compile(r"^\w*Tests?\.java$")
SWIFT_TEST = re.compile(r"^\w+Tests\.swift$")
XCODE_TEST_DIR = re.compile(r"^[A-Z]\w*Tests$")
TEST_DIRS = {"tests", "test", "__tests__", "spec", "testdata", "__snapshots__", "test_support", "testing"}
# Dependency lists only a test-author owns. A builder may add a dev dependency.
AUTHOR_BASENAMES = {"requirements-dev.txt"}
# The three mutation tests are test code: only a test-author edits them, since a builder that writes mutants
# grades its own code. Named one by one so a later product mutate_*.py stays a builder's. Case folds as in
# `is_test_rel`.
AUTHOR_MUTATION_TESTS = {"hooks/mutate_guard.py", "hooks/mutate_shared.py", "janitor/mutate_sweep.py"}
MUTATION_TEST_NAMES = {name.rsplit("/", 1)[-1] for name in AUTHOR_MUTATION_TESTS}
# A mutant row file: a direct child .py of hooks/mutants/, read by hooks/mutate_guard.py. Matched by path, since
# every row file has its own name.
MUTANT_FILE_REL = re.compile(r"^hooks/mutants/[^/]+\.py$")
TEST_CONFIG = re.compile(
    r"^(?:pytest\.ini|tox\.ini|setup\.cfg|pyproject\.toml|package\.json"
    r"|(?:jest|vitest|playwright|karma)\.conf(?:ig)?\.\w+|vitest\.workspace\.\w+|\.mocharc(?:\.\w+)?|[^/]+\.xctestplan)$")
# What disables tests. NAMES are test-runner settings that no lint tool shares, so they count in any
# test config. FLAGS (`--ignore` is also ruff's and flake8's) count only in a test-runner context:
# pytest `addopts`, a `[tool.pytest*]` section, or a line that calls a test runner.
TEST_DISABLE_NAMES = re.compile(
    r"collect_ignore|norecursedirs|testpaths|skippedTests|testPathIgnorePatterns|testIgnore|testMatch"
    r"|testRegex|xfail|passWithNoTests"
    r"|pytest\.(?:mark\.)?skip|unittest\.(?:skip|expectedFailure)|\.skip\(|\bx(?:it|describe)\("
    r"|\bt\.Skip(?:Now)?\(")
TEST_DISABLE_FLAGS = re.compile(
    r"--(?:deselect|ignore|ignore-glob|collect-only)(?![\w-])|-p\s+no:|-[km]\s*['\"]?not\b")
TEST_RUNNER_CONTEXT = re.compile(
    r"addopts|\b(?:pytest|py\.test|jest|vitest|mocha|playwright|karma)\b|go\s+test")


def disables_tests(new_lines, old_lines) -> bool:
    """True when the ADDED lines (those of `new_lines` not in `old_lines`) disable tests."""
    section = ""
    for index, line in enumerate(new_lines):
        header = re.match(r"^\s*\[([^\]]+)\]", line)
        if header:
            section = header.group(1)
        if line in old_lines:
            continue
        if TEST_DISABLE_NAMES.search(line):
            return True
        if TEST_DISABLE_FLAGS.search(line) and (
                "pytest" in section
                or any(TEST_RUNNER_CONTEXT.search(near) for near in new_lines[max(0, index - 3):index + 1])):
            return True
    return False
BUILDER_TEST_REASON = (
    "A builder does not change tests or test config. Report the needed test change in your "
    "report. The orchestrator assigns it to a test-author."
    " A merge conflict in a test file takes the same route, unless you keep every test case of both parents unchanged."
    " (decision builders-cannot-edit-tests, a builder never changes a test or test config)"
)
AUTHOR_SCOPE_REASON = (
    "A test-author changes only tests and test config. Report the needed product change in your "
    "report. The orchestrator assigns it to a builder."
)
WRITER_SCOPE_REASON = (
    "A record-writer changes only Markdown (*.md) files. Report the needed change to any other "
    "file in your report. The orchestrator assigns it to a builder."
)
# A record-writer's spawn carries no prior-work line (decision spawn-searches-existing-builds), so it creates no new capability
# file: a builder writes it, and a builder's spawn gets the prior-work hits. Edits to a file that exists stay allowed.
WRITER_NEW_CAPABILITY_REASON = (
    "A record-writer creates no new skill, agent file, output style, rule, concept page or instruction file. Report it. The orchestrator assigns the new file to a builder, whose spawn gets the prior-work hits."
)
CAPABILITY_FILE_NAMES = frozenset(("CLAUDE.md", "AGENTS.md", "SKILL.md"))  # in any folder, in this case only: a record slug is lower case
DESIGNER_SCOPE_REASON = (
    "A designer changes only files in the repo's design folder. Report the needed change to any "
    "other file in your report. The orchestrator assigns it to a builder."
)


def is_test_rel(rel: str) -> bool:
    """True when a repository-relative path is a test path (see the block comment above)."""
    parts = [part for part in norm(rel).split("/") if part]
    return bool(parts) and (
        bool(TEST_BASENAME.match(parts[-1].lower())) or bool(JAVA_TEST.match(parts[-1]))
        or bool(SWIFT_TEST.match(parts[-1])) or any(XCODE_TEST_DIR.match(p) for p in parts)
        or _in_test_dir(parts)
    )


# `spec` is a test folder for code (`spec/foo_spec.rb`) and for its fixtures, but a Markdown or text
# file there is a document (`docs/spec/api.md`), not a test.
SPEC_DOC_EXTENSIONS = {".md", ".mdx", ".markdown", ".txt", ".rst", ".adoc"}


def _in_test_dir(parts) -> bool:
    for index, part in enumerate(parts):
        name = part.lower()
        if name not in TEST_DIRS:
            continue
        if (name == "spec" and index < len(parts) - 1
                and os.path.splitext(parts[-1])[1].lower() in SPEC_DOC_EXTENSIONS):
            continue
        return True
    return False


def is_test_config_rel(rel: str) -> bool:
    return bool(TEST_CONFIG.match(basename(rel)))


def is_mutation_test_rel(rel: str) -> bool:
    """True when a repository-relative path is one of the three mutation tests (`AUTHOR_MUTATION_TESTS`), or a
    direct child `.py` file of `hooks/mutants/` (one file of mutant rows per rule)."""
    if MUTANT_FILE_REL.match(norm(rel).lstrip("/").lower()):
        return True
    return norm(rel).lstrip("/").lower() in AUTHOR_MUTATION_TESTS


def is_builder_test_rel(rel: str) -> bool:
    """A path a builder may not change: a test path, or a mutation test."""
    return is_test_rel(rel) or is_mutation_test_rel(rel)


def author_path_ok(rel: str) -> bool:
    """A test-author may change a test path, test config, or a dev dependency list. `package.json`
    and `pyproject.toml` pass here and are read by content in `role_offences`. A workflow does not pass
    here: its whole test-run steps pass in `role_write_hit` and `role_offences` (`workflow_test_steps_only`)."""
    return (is_test_rel(rel) or is_test_config_rel(rel) or basename(rel) in AUTHOR_BASENAMES
            or is_mutation_test_rel(rel))


# ---- workflow files (decision builders-cannot-edit-tests). The test-author check and the builder check are two
# verdicts that share the step and run readers below. A test-author changes a workflow only by adding, removing or
# moving whole test-run steps, so a new suite gets its CI step. A builder changes any workflow line, except one
# that disables tests or drops a test run.
WORKFLOW_REL = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$")
# The only keys a test-run step holds. `continue-on-error`, `env`, `uses`, `with` are no test-run key.
WORKFLOW_STEP_KEYS = {"name", "if", "run", "shell", "working-directory", "timeout-minutes"}
WORKFLOW_STEP_START = re.compile(r"^(\s*)-\s+(name|run):")
WORKFLOW_KEY_LINE = re.compile(r"^(\s*)(?:-\s+)?([A-Za-z][\w-]*):\s*(.*)$")
WORKFLOW_INTERPRETERS = {"python", "python3", "node", "bash", "sh", "pwsh"}
# Interpreter flags whose next token is their value, not the script (`python -X utf8`, `node -r ts-node/register`).
WORKFLOW_VALUE_FLAGS = {"-X", "-W", "-r", "--require", "--import", "-o"}
# pytest's own value flags (`pytest -k expr F`, `-m mark`, `-c cfg`, `-p plugin`), read only when the runner is
# pytest: `bash -k F` and `bash -p F` take no value, so F is their script.
WORKFLOW_PYTEST_VALUE_FLAGS = {"-k", "-m", "-p", "-c", "--rootdir", "--deselect", "--ignore", "--ignore-glob",
                               "--confcutdir", "--basetemp", "--junitxml", "--maxfail", "--durations", "--tb",
                               "--import-mode", "--cache-dir"}
# Interpreter flags after which a command or module follows, so no script path does (`python -m`, `bash -c`).
# Not so for pytest, whose `-m` and `-c` take a value (`python -m pytest -m mark F`).
WORKFLOW_NO_PATH_FLAGS = {"-c", "-m"}
# The word a runner takes before its script (`uv run F`, `npx tsx F`), and the module `python -m` hands its
# arguments to as scripts (`python -m pytest F`). Read only for a caller that names the runner.
WORKFLOW_RUNNER_VERBS = {"uv": ("run",), "bun": ("run",), "deno": ("run",), "npx": ("tsx", "ts-node")}
WORKFLOW_RUNNER_MODULES = ("pytest",)
WORKFLOW_DISABLE_STEP = re.compile(
    r"^\s*(?:-\s+)?(?:continue-on-error:\s*(?:true|\$\{\{\s*true\s*\}\})|if:\s*(?:false|\$\{\{\s*false\s*\}\}))(?:\s+#.*)?\s*$")  # YAML: a comment needs space before `#`


def is_workflow_rel(rel: str) -> bool:
    """True when a repository-relative path is a GitHub workflow file (`.github/workflows/*.yml|*.yaml`)."""
    return bool(WORKFLOW_REL.match(norm(rel).lstrip("/").lower()))


def workflow_path(token: str) -> str:
    """One spelling of a path a run line names: `\\` as `/`, no leading `./`."""
    token = token.replace("\\", "/")
    while token.startswith("./"):
        token = token[2:]
    return token


def workflow_script_index(args, runner=None):
    """The index in `args` (the tokens after an interpreter) of the script it runs: the first token past the
    interpreter's flags and their values, or None when a `-c` or `-m` runs a command or module instead.
    `runner`, the command word, also reads the words that stand between a runner and its script:
    `uv run`, `bun run`, `deno run`, `npx tsx` (WORKFLOW_RUNNER_VERBS) and `python -m pytest`
    (WORKFLOW_RUNNER_MODULES). A caller that passes none reads the interpreters alone."""
    verbs = WORKFLOW_RUNNER_VERBS.get(runner, ()) if runner else ()
    pytest = runner in ("pytest", "py.test")
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--":
            index += 1
            break
        if arg in verbs:
            index += 1
        elif runner and arg == "-m" and args[index + 1:index + 2] and args[index + 1] in WORKFLOW_RUNNER_MODULES:
            index += 2
            pytest = True
        elif arg.startswith("-"):
            if arg in WORKFLOW_NO_PATH_FLAGS and not pytest:
                return None
            index += 2 if arg in WORKFLOW_VALUE_FLAGS or (pytest and arg in WORKFLOW_PYTEST_VALUE_FLAGS) else 1
        else:
            break
    return index if index < len(args) else None


# Commands that run the command after them. Each maps to the flags that take a value (their next token is
# not the wrapped command); `timeout` also takes a duration, and `coverage` and `uv` run their subcommand `run`.
WORKFLOW_WRAPPERS = {
    "timeout": {"-k", "-s", "--kill-after", "--signal"},
    "xvfb-run": {"-e", "-n", "-f", "-s", "-w", "--error-file", "--server-num", "--auth-file",
                 "--server-args", "--wait"},
    "env": {"-u", "-C", "--unset", "--chdir"},
    "nice": {"-n", "--adjustment"},
    "coverage": {"--rcfile", "--include", "--omit", "--source", "--data-file", "--context"},
    "uv": {"--with", "--python", "-p", "--project", "--directory", "--group", "--extra", "--env-file",
           "--package", "-w", "--with-requirements"},
}
WORKFLOW_RUN_SUBCOMMAND = {"coverage", "uv"}


def workflow_unwrap(tokens):
    """`tokens` without the wrapper commands before the command they run (`timeout 600`, `xvfb-run -a`,
    `env FOO=1`, `nice`, `coverage run`, `uv run`, `python -m coverage run`), each with its own flags and
    values. A wrapper that wraps nothing, or `coverage` or `uv` with another subcommand, is left as it is."""
    tokens = list(tokens)
    while tokens:
        if (tokens[0] in WORKFLOW_INTERPRETERS and tokens[1:4] == ["-m", "coverage", "run"]):
            tokens = tokens[4:]
            name = "coverage"
        elif tokens[0] in WORKFLOW_WRAPPERS:
            name, tokens = tokens[0], tokens[1:]
            if name in WORKFLOW_RUN_SUBCOMMAND:
                # `uv` takes global flags before `run`; skip them to find it.
                probe = 0
                while probe < len(tokens) and tokens[probe].startswith("-"):
                    probe += 2 if tokens[probe] in WORKFLOW_WRAPPERS[name] else 1
                if tokens[probe:probe + 1] != ["run"]:
                    return [name] + tokens
                tokens = tokens[probe + 1:]
        else:
            break
        values = WORKFLOW_WRAPPERS[name]
        while tokens and (tokens[0].startswith("-") or (name == "env" and re.match(r"^\w+=", tokens[0]))):
            tokens = tokens[2:] if tokens[0] in values else tokens[1:]
        if name == "timeout" and tokens:
            tokens = tokens[1:]   # the duration
    return tokens


def workflow_step_disables(line: str) -> bool:
    """True when one step line is `continue-on-error: true` or `if: false`, so the step runs no test that counts."""
    return bool(WORKFLOW_DISABLE_STEP.match(line))


def workflow_run_is_test(value: str) -> bool:
    """True when one single-line `run:` value is `[interpreter] <test path> [args]` and nothing else.
    A tokenizer that keeps quotes whole judges it, so a `#` or `//` in quotes is an argument and an
    unquoted `&&`, `;`, `|`, redirect or `$(` is a token of its own that no test run holds."""
    value = value.strip()
    if not value or value[0] in "|>\"'&*!%@`" or "$(" in value or "`" in value:
        return False
    lexer = shlex.shlex(value, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        return False
    if any(set(tok) <= set(lexer.punctuation_chars) for tok in tokens):
        return False
    script = 0
    tokens = workflow_unwrap(tokens)
    if tokens and tokens[0] in WORKFLOW_INTERPRETERS:
        tokens = tokens[1:]
        script = workflow_script_index(tokens)
    if script is None or not tokens or ".." in norm(tokens[script]).split("/") or not is_test_rel(tokens[script]):
        return False
    rest = tokens[:script] + tokens[script + 1:]
    return not TEST_DISABLE_FLAGS.search(" ".join(rest)) and not disables_tests([value], [])


def workflow_test_step(lines) -> bool:
    """True when `lines` (non-blank) are exactly one whole test-run step."""
    start = WORKFLOW_STEP_START.match(lines[0]) if lines else None
    if not start:
        return False
    keys = []
    for line in lines:
        found = WORKFLOW_KEY_LINE.match(line)
        if not found or found.group(2) not in WORKFLOW_STEP_KEYS or (
                line is not lines[0] and (len(found.group(1)) <= len(start.group(1)) or line.lstrip().startswith("- "))):
            return False
        keys.append((found.group(2), found.group(3)))
        if disables_tests([line], []) or workflow_step_disables(line):
            return False
    runs = [value for key, value in keys if key == "run"]
    return len(runs) == 1 and len(set(key for key, _ in keys)) == len(keys) and workflow_run_is_test(runs[0])


def workflow_step_chunk(lines) -> bool:
    """True when the non-blank `lines` split into whole test-run steps, each starting at a step line."""
    lines = [line for line in lines if line.strip()]
    if not lines:
        return True
    indent = len(WORKFLOW_STEP_START.match(lines[0]).group(1)) if WORKFLOW_STEP_START.match(lines[0]) else None
    if indent is None:
        return False
    steps = []
    for line in lines:
        starts = WORKFLOW_STEP_START.match(line)
        if starts and len(starts.group(1)) == indent:
            steps.append([line])
        else:
            steps[-1].append(line)
    return all(workflow_test_step(step) for step in steps)


def workflow_changed_lines(old_text: str, new_text: str):
    """The (removed, added) line groups of a diff from `old_text` to `new_text`, one pair per change."""
    old, new = old_text.splitlines(), new_text.splitlines()
    ops = difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    return [(old[i1:i2], new[j1:j2]) for tag, i1, i2, j1, j2 in ops if tag != "equal"]


def workflow_test_steps_only(old_text: str, new_text: str) -> bool:
    """True when every added and removed non-blank line of the change forms whole test-run steps."""
    return all(workflow_step_chunk(removed) and workflow_step_chunk(added)
               for removed, added in workflow_changed_lines(old_text, new_text))


WORKFLOW_COMMAND_SPLIT = re.compile(r"&&|\|\||[;|]")
WORKFLOW_RUN_PREFIX = re.compile(r"^\s*(?:-\s+)?run:\s*")
WORKFLOW_RUN_BLOCK = re.compile(r"^(\s*)(?:-\s+)?run:\s*[|>][+-]?\s*$")


def workflow_runs_test(path: str) -> bool:
    """A run of this path is a test run: a test path, or a mutation test (also a test path for edit ownership).
    A mutation test counts by file name, so `cd hooks && python3 mutate_guard.py` and a `working-directory`
    step are runs too."""
    return (is_test_rel(path) or basename(norm(path).lower()) in MUTATION_TEST_NAMES
            or bool(MUTANT_FILE_REL.match(norm(path).lstrip("/").lower())))


def workflow_command_tests(command: str) -> set:
    """The test paths one shell command line runs, each in its `workflow_path` spelling: the script an
    interpreter runs past its flags, every test path after a test runner, or the command itself when it is a
    test path. A lint tool that is given a test folder (`ruff check tests/`) runs none."""
    found = set()
    for segment in WORKFLOW_COMMAND_SPLIT.split(command):
        # A quoted value with a space is one word. No escape character, so a Windows `tests\x.py` keeps its
        # backslash for `workflow_path` to turn into `/`.
        lexer = shlex.shlex(segment, posix=True)
        lexer.whitespace_split, lexer.commenters, lexer.escape = True, "", ""
        try:
            tokens = list(lexer)
        except ValueError:
            tokens = [tok.strip("\"'") for tok in segment.split()]
        while tokens:
            if re.match(r"^\w+=", tokens[0]) or tokens[0] in ("npx", "sudo", "time"):
                tokens.pop(0)
            elif workflow_unwrap(tokens) != tokens:
                tokens = workflow_unwrap(tokens)
            else:
                break
        if not tokens:
            continue
        runner = bool(TEST_RUNNER_CONTEXT.search(segment))
        if tokens[0] in WORKFLOW_INTERPRETERS:
            script = workflow_script_index(tokens[1:])
            args = tokens[1:] if runner else ([] if script is None else [tokens[1 + script]])
        else:
            args = tokens if runner else tokens[:1]
        found.update(workflow_path(tok) for tok in args if workflow_runs_test(workflow_path(tok)))
    return found


# `case WORD in` at command position. A pattern may follow on the same line. No two alternatives of the word can
# take the same text, so a failed match never backtracks exponentially.
WORKFLOW_CASE_OPEN = re.compile(
    r"""^\s*(?:(?:then|do|else|\{|\(|!)\s+)*case\s+"""
    r"""(?:\$\{\{(?:[^}]|\}[^}])*\}\}|\$\([^()]*\)|\$\{[^{\s"']|\$[^\s"'$({]|"[^"]*"|'[^']*'|[^\s"'$])+"""
    r"""\s+in(?=\s|$)""")
WORKFLOW_CASE_CLOSE = re.compile(r"^\s*esac(?![\w-])")


def workflow_pattern_end(segment: str) -> int:
    """The index just past the unquoted `)` that closes a `case` pattern in `segment`, else 0. An opening
    bracket before the pattern, and brackets inside it (`@(a)`), are no close."""
    index = len(segment) - len(segment.lstrip())
    index += segment[index:index + 1] == "("
    quote, depth = "", 0
    while index < len(segment):
        char = segment[index]
        if quote or char in "'\"\\":
            width, quote = quote_advance(segment, index, quote)
            index += width
            continue
        if char == ")" and not depth:
            return index + 1
        depth += (char == "(") - (char == ")")
        index += 1
    return 0


def workflow_without_case_patterns(script):
    """The command lines of one `run:` script with each `case` header and pattern cut out, since neither runs
    a command; what follows a pattern's `)` stays. A line with nothing cut stays as written. A script this
    cannot follow to every `esac` is returned whole, so a misread never hides a test run."""
    commands, stack = [], []   # one entry per open `case`: True while a pattern is due, False in an arm's body
    for line in script:
        ends, kept, cut, before = [], [], False, ""
        for segment, end in zip(split_segments(line, ends), ends):
            text = segment
            while True:
                if stack and stack[-1] and not WORKFLOW_CASE_CLOSE.match(text):
                    if text.strip() in ("", "&", "\\"):  # `&` is the rest of `;;&`
                        break
                    close = workflow_pattern_end(text)
                    if not close and end != "|" and not text.rstrip().endswith("\\"):
                        return script
                    cut = True
                    if not close:
                        text = ""
                        break
                    text, stack[-1] = text[close:], False
                    continue
                opened = WORKFLOW_CASE_OPEN.match(text)
                if not opened:
                    break
                text, cut = text[opened.end():], True
                stack.append(True)
            if stack and WORKFLOW_CASE_CLOSE.match(text):
                stack.pop()
            elif stack and not stack[-1] and before == ";":
                # `;;` leaves an empty segment between two `;`; `;&` and `;;&` leave one that starts with `&`.
                stack[-1] = (not segment.strip() and end == ";") or re.match(r"\s*&(?![&>])", segment) is not None
            kept.append(text)
            before = end
        commands.extend([text for text in kept if text.strip()] if cut else [line])
    return script if stack else commands


def workflow_run_commands(text: str):
    """The command lines of every `run:` in `text`: an inline value, or each line of a block scalar, without
    `case` patterns."""
    scripts, block = [], None
    for line in text.splitlines():
        if block is not None:
            if not line.strip() or len(line) - len(line.lstrip()) > block:
                scripts[-1].append(line.strip())
                continue
            block = None
        opened = WORKFLOW_RUN_BLOCK.match(line)
        if opened:
            block = len(opened.group(1)) + (2 if line.lstrip().startswith("- ") else 0)
            scripts.append([])
        elif WORKFLOW_RUN_PREFIX.match(line):
            scripts.append([WORKFLOW_RUN_PREFIX.sub("", line, count=1)])
    return [command for script in scripts for command in workflow_without_case_patterns(script)]


def workflow_invoked_tests(text: str) -> set:
    """Every test path a `run:` line of the workflow text runs."""
    return set().union(set(), *(workflow_command_tests(cmd) for cmd in workflow_run_commands(text)))


def workflow_command_is_test(command: str) -> bool:
    return bool(workflow_command_tests(command) or TEST_RUNNER_CONTEXT.search(command))


def workflow_added_indexes(old_text: str, new_text: str):
    """The line numbers of `new_text` that the change from `old_text` adds."""
    ops = difflib.SequenceMatcher(None, old_text.splitlines(), new_text.splitlines(), autojunk=False).get_opcodes()
    return [index for tag, _i1, _i2, j1, j2 in ops if tag != "equal" for index in range(j1, j2)]


def workflow_step_lines(lines, index: int):
    """The lines of the step (or job) that holds `lines[index]`: those at the key's indent or deeper, up to
    and with the `- ` line that opens the step. A fragment ends at its own first and last line."""
    def indent(line):
        return len(line) - len(line.lstrip())
    key = indent(lines[index]) + (2 if lines[index].lstrip().startswith("- ") else 0)
    start = index
    while start > 0 and not lines[start].lstrip().startswith("- "):
        above = lines[start - 1]
        if above.strip() and indent(above) < key:
            start = start - 1 if above.lstrip().startswith("- ") and indent(above) == key - 2 else start
            break
        start -= 1
    end = index + 1
    while end < len(lines) and (not lines[end].strip() or indent(lines[end]) >= key):
        end += 1
    return lines[start:end]


def workflow_disables_tests(old_text: str, new_text: str) -> bool:
    """True when an added line of the change disables tests: a disable name or flag on a line that calls
    a test runner or runs a test path through an interpreter."""
    for _removed, added in workflow_changed_lines(old_text, new_text):
        for line in added:
            if (TEST_DISABLE_NAMES.search(line) or TEST_DISABLE_FLAGS.search(line)) and (
                    TEST_RUNNER_CONTEXT.search(line)
                    or workflow_command_tests(WORKFLOW_RUN_PREFIX.sub("", line, count=1))):
                return True
    return False


def workflow_disables_step(old_text: str, new_text: str) -> bool:
    """True when the change adds `continue-on-error: true` or `if: false` to a step that runs tests."""
    lines = new_text.splitlines()
    return any(
        workflow_step_disables(lines[index])
        and any(workflow_command_is_test(cmd) for cmd in workflow_run_commands("\n".join(workflow_step_lines(lines, index))))
        for index in workflow_added_indexes(old_text, new_text))


def workflow_drops_tests(old_text: str, new_text: str) -> bool:
    """True when a test path that a run line runs in `old_text` is run nowhere in `new_text`."""
    return bool(workflow_invoked_tests(old_text) - workflow_invoked_tests(new_text))


def workflow_builder_refused(old_text: str, new_text: str) -> bool:
    """The one verdict on a builder's workflow change, for the write tools and the commit diff."""
    return (workflow_disables_tests(old_text, new_text) or workflow_disables_step(old_text, new_text)
            or workflow_drops_tests(old_text, new_text))


def without_conflict_hunks(text: str, keep_bodies: bool = False) -> str:
    """`text` with each conflict hunk, from its `<<<<<<<` line to its `>>>>>>>` line, cut out; an unclosed hunk
    runs to the end. The lines left are the ones git merged clean: both sides agree on them, or only one side changed them.
    With `keep_bodies`, every marker line at column 0 goes, wherever it sits (`<<<<<<<`, `=======`, `>>>>>>>` or `|||||||`,
    as git writes them: none is workflow content, and a stray one kept would end a step read), and the base section of a
    diff3 hunk goes (its `|||||||` line down to the `=======` line: it is neither side). Each side's other lines stay, so a
    step that a hunk boundary splits reads as one step."""
    kept, inside, base = [], False, False
    for line in lf_text(text).splitlines(keepends=True):
        if not inside and line.startswith("<<<<<<<"):
            inside = True
        elif inside and line.startswith(">>>>>>>"):
            inside = base = False
        elif keep_bodies and inside and line.rstrip("\n") == "=======":
            base = False
        elif keep_bodies and inside and line.startswith("|||||||"):
            base = True
        elif keep_bodies and inside and base:
            pass
        elif keep_bodies and inside and line.startswith("<<<<<<<"):
            pass  # a stray opener inside a hunk
        elif keep_bodies and not inside and (line.rstrip("\n") == "=======" or line.startswith((">>>>>>>", "|||||||"))):
            pass  # a stray marker line outside every hunk
        elif keep_bodies or not inside:
            kept.append(line)
    return "".join(kept)


def without_comment_lines(text: str) -> str:
    """`text` without each line whose first non-blank character is `#`, at any indent, in a hunk or not. A comment
    between a step's keys must not end the step read (`workflow_step_lines` stops at a line shallower than the keys)."""
    return "".join(line for line in text.splitlines(keepends=True) if not line.lstrip().startswith("#"))


def workflow_result_refused(before: str, after: str) -> bool:
    """The merge route's verdict on a conflicted workflow `before` (git's markers still in it) resolved to `after`:
    the builder's check on the change, and on the lines the resolution takes from a conflict hunk, so a disabling
    line that one side already held and the resolution keeps is refused too. A line outside every hunk is one git
    merged clean, so it counts as unchanged. Each text is read without its marker lines, diff3 base sections and
    comment-only lines: a step whose run line sits in a hunk that is still open is read whole, so resolving hunk 1
    to a disabler is refused before hunk 2 is.
    Builders use `workflow_builder_refused` only."""
    before_read, after = without_comment_lines(without_conflict_hunks(before, keep_bodies=True)), without_comment_lines(without_conflict_hunks(after, keep_bodies=True))
    baseline = without_comment_lines(without_conflict_hunks(before))
    return workflow_builder_refused(before_read, after) or workflow_builder_refused(baseline, after)


def workflow_pairs(tool_input, full: str):
    """The (old, new) texts a write tool call makes of a workflow: an Edit's old and new string, each edit
    of a MultiEdit, a Write's file on disk (empty if none) and its content; None when the call has none."""
    if not isinstance(tool_input, dict):
        return None
    edits = tool_input.get("edits")
    if isinstance(edits, list):
        pairs = [(e.get("old_string"), e.get("new_string")) for e in edits if isinstance(e, dict)]
    elif "old_string" in tool_input or "new_string" in tool_input:
        pairs = [(tool_input.get("old_string"), tool_input.get("new_string"))]
    elif "content" in tool_input:
        try:
            with open(full, encoding="utf-8", errors="replace") as handle:
                disk = handle.read()
        except Exception:
            disk = ""
        pairs = [(disk, tool_input.get("content"))]
    else:
        return None
    if not pairs or any(not isinstance(o, str) or not isinstance(n, str) for o, n in pairs):
        return None
    return pairs


def lf_text(text: str) -> str:
    """`text` with each CRLF as LF, so a Windows checkout and an Edit's LF strings meet on one line end."""
    return text.replace("\r\n", "\n")


def written_pair(tool_input, full: str):
    """`(before, after)`: the whole text of the file at `full` and the whole text it holds once a Write, Edit or
    MultiEdit makes its change, all with LF line ends; None when the call is none of these, the file is
    unreadable, or an edit's old text is not in the file. `workflow_pairs` reads only the strings of an edit, so
    a lone added line has no run line near it; this reads the file the edit lands in. An Edit's strings are LF,
    and a Windows checkout holds CRLF, so both sides are read as LF."""
    if not isinstance(tool_input, dict):
        return None
    try:
        with open(full, encoding="utf-8", errors="replace", newline="") as handle:
            before = lf_text(handle.read())
    except Exception:
        return None
    if "content" in tool_input:
        return (before, lf_text(tool_input["content"])) if isinstance(tool_input["content"], str) else None
    edits = tool_input.get("edits")
    if not isinstance(edits, list):
        edits = [tool_input]
    after = before
    for edit in edits:
        old = edit.get("old_string") if isinstance(edit, dict) else None
        new = edit.get("new_string") if isinstance(edit, dict) else None
        if not isinstance(old, str) or not isinstance(new, str):
            return None
        old, new = lf_text(old), lf_text(new)
        if not old or old not in after:
            return None
        after = after.replace(old, new) if edit.get("replace_all") else after.replace(old, new, 1)
    return before, after


def design_folder():
    """The repo-relative design folder, lower case, from the `design` kind of lint/layout.json (the
    file RECORD_LAYOUT_FILE names), or None when no settings clone holds a readable layout. The
    layout keeps no legacy path for it, so every repo keeps it at the layout path."""
    if _DESIGN_FOLDER:
        return _DESIGN_FOLDER[0]
    for root in settings_roots():
        try:
            with open(os.path.join(root, RECORD_LAYOUT_FILE), encoding="utf-8") as handle:
                found = json.load(handle)["kinds"]["design"]["path"]
        except Exception:
            continue
        if isinstance(found, str) and found.strip("/"):
            _DESIGN_FOLDER.append(found.strip("/").lower())
            return _DESIGN_FOLDER[0]
    return None


_DESIGN_FOLDER = []


def designer_path_ok(rel: str) -> bool:
    """True when a repository-relative path sits inside the design folder. The case is folded,
    because the folder is one folder on a case-insensitive disk. An unread layout allows nothing."""
    folder = design_folder()
    parts = [part for part in norm(rel).lower().split("/") if part]
    if folder is None or ".." in parts:
        return False
    return "/".join(parts).startswith(folder + "/")


def repo_rel(path: str, cwd: str, outside: bool = True):
    """The path relative to its repository root (the nearest parent holding `.git`), posix, or the
    full path when it sits in no repository (`outside` False: None there). None when it cannot be
    read."""
    if not path or not isinstance(path, str):
        return None
    try:
        # Case kept: normcase would lowercase on Windows and break the case-sensitive Xcode/Java tests.
        full = norm(os.path.normpath(_expanded(path, cwd)))
    except Exception:
        return None
    parent = os.path.dirname(full)
    while parent and parent != os.path.dirname(parent):
        if os.path.exists(os.path.join(parent, ".git")):
            return full[len(parent):]
        parent = os.path.dirname(parent)
    return full if outside else None


def builder_test_path(path: str, cwd: str) -> bool:
    """True when `path` is a test path a builder may not change. The one predicate the Edit and Write
    tools (`role_write_hit`) and a shell write (`builder_shell_test_hit`) both ask. Test config that
    disables tests is judged on content, so only the Edit tools read it."""
    rel = repo_rel(path, cwd)
    if rel is None:
        return False
    # From a call that runs in a repository, a path in no repository is no test of it, as for the test-author
    # in role_write_hit. From a call in no repository nothing says which paths are outside, so the shape decides.
    # Both reads take cwd in drive form: a `/c/` cwd read raw hides its own repo from the target
    # read but not from the probe, and the target would then count as outside.
    where = drive_form_cwd(cwd)
    if (repo_rel(os.path.join(where or "", "x"), where, outside=False) is not None
            and repo_rel(path, where, outside=False) is None):
        return False
    return is_builder_test_rel(rel)


def shell_written_test_rels(text: str, cwd: str) -> list:
    """The repository-relative test paths the shell command `text` writes (a redirect, `tee`, `sed -i`, `cp`), by the
    one shell-write reader (`_shell_write_hit`) and `is_test_rel`. The red-run commit read asks it for the steps that
    run before a commit in the same call, whose edits the hook cannot yet see in the tree."""
    found = []
    last = []

    def test_path(path, where, verb=""):
        if verb in ("rm", "unlink", "rmdir", "shred", "trash"):
            return False   # a delete adds no test line (decision red-run-trailer-on-test-commits)
        rel = repo_rel(path, where)
        if rel is not None and is_test_rel(rel) and rel not in found:
            last[:] = [rel]
            return True
        return False

    # The reader returns its first write hit, and the predicate only names a candidate: a path a command reads or
    # runs (`cat`, `grep`, `python3 hooks/test_x.py`) is judged by it and is no hit. Each pass skips the paths found.
    while _shell_write_hit(text, cwd, test_path, follow_cd=True, predicate_command=True):
        found.append(last[0])
    return found


def builder_shell_test_hit(raw: str, stripped: str, cwd: str, tool) -> str:
    """The test path a builder's shell command writes, else ''. Two readings: the plain forms (a
    redirect, `tee`, `sed -i`, `cp`, a heredoc header) on the heredoc-stripped command, and the
    python or node script a heredoc body, `-c` / `-e` or a script file run by name holds, on the raw
    command (this is the one caller that reads script files). `tool` is the
    call's tool: it sets which shell's rules read the text."""
    POWERSHELL_CALL[0] = tool == "PowerShell"
    return (_shell_write_hit(stripped, cwd, builder_test_path, follow_cd=True, command_position=True)
            or interpreter_write_hit(raw, cwd, builder_test_path, script_files=True))


def builder_merge_write_ok(target: str, cwd: str, rel: str) -> bool:
    """True when a builder's write tool may write the test path `target`: the open merge left it conflicted,
    and it is no mutation test. The content is judged at commit, push and stop (`builder_merge_test_why`).
    Git runs only for a test path already refused, and reads none of the target's text."""
    if is_mutation_test_rel(rel):
        return False
    where = norm(os.path.normpath(_expanded(target, cwd)))
    where = where[:len(where) - len(rel)] if rel and where.endswith(rel) else ""
    return bool(where) and norm(rel).lstrip("/") in {norm(c).lstrip("/") for c in merge_conflicts(where) or ()}


def write_result_texts(tool_input, full: str):
    """`(old, new)`: the whole file on disk and the whole text a write tool call leaves in it, or None when the
    file is unreadable, an old string is not found, or the call carries no text. An Edit or a MultiEdit applies
    each edit in order (every match with `replace_all`, else the first)."""
    if not isinstance(tool_input, dict):
        return None
    try:
        with open(full, encoding="utf-8") as handle:
            old = handle.read()
    except (OSError, ValueError):
        return None
    edits = tool_input.get("edits")
    if isinstance(edits, list):
        pairs = [(e.get("old_string"), e.get("new_string"), e.get("replace_all")) for e in edits if isinstance(e, dict)]
    elif "old_string" in tool_input:
        pairs = [(tool_input.get("old_string"), tool_input.get("new_string"), tool_input.get("replace_all"))]
    elif isinstance(tool_input.get("content"), str):
        return old, tool_input["content"]
    else:
        return None
    text = old
    for before, after, every in pairs:
        if not isinstance(before, str) or not isinstance(after, str) or not before or before not in text:
            return None
        text = text.replace(before, after) if every is True else text.replace(before, after, 1)
    return old, text


def test_shape(text: str):
    """`(shape, count, clashes)` of a python test file: its `ast` dump with each test function name and each
    docstring blanked, the number of distinct test names (one per class path), and the test names that a non-def
    statement of the same scope also binds (an assignment, an import, a class attribute, a class, a def that is no
    test). A test is a def named `test` with no decorator or only `pytest.mark` ones. A fixture or any other
    decorated def is no test: its name stays in the dump.
    A comment is no node. None when the text does not parse."""
    import ast

    def is_mark(deco):
        # `@pytest.mark.parametrize`, `@pytest.mark.skip(...)`: a mark leaves the def a test.
        head = deco.func if isinstance(deco, ast.Call) else deco
        return (isinstance(head, ast.Attribute) and isinstance(head.value, ast.Attribute)
                and head.value.attr == "mark" and isinstance(head.value.value, ast.Name)
                and head.value.value.id == "pytest")

    def is_test(node):
        return (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")
                and all(is_mark(deco) for deco in node.decorator_list))

    def binds(owner):
        # The names the scope's own statements bind: not what a def or a lambda binds inside itself.
        found, stack = set(), list(owner.body)
        while stack:
            node = stack.pop()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if not is_test(node):
                    found.add(node.name)
                continue
            if isinstance(node, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                continue
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                found.add(node.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                found.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                found.add(node.name)
            elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
                found.add(node.name)
            elif isinstance(node, ast.MatchMapping) and node.rest:
                found.add(node.rest)
            stack.extend(ast.iter_child_nodes(node))
        return found

    def blank_docstring(node):
        first = node.body[0] if node.body else None
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
            node.body = node.body[1:] or [ast.Pass()]

    names, bound = set(), set()

    def strip(node, scope):
        if isinstance(node, (ast.Module, ast.ClassDef)):
            bound.update(scope + (name,) for name in binds(node))
        for child in ast.iter_child_nodes(node):
            inner = scope
            if is_test(child):
                names.add(scope + (child.name,))
                child.name = ""
            if isinstance(child, ast.ClassDef):
                inner = scope + (child.name,)
            strip(child, inner)
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                blank_docstring(child)

    try:
        tree = ast.parse(text)
        strip(tree, ())
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    blank_docstring(tree)
    return ast.dump(tree), len(names), frozenset(names & bound)


def builder_rename_only(rel: str, tool_input, target: str, cwd: str) -> bool:
    """True when a builder's write to the python test path `rel` renames tests or edits comments and docstrings
    only: the parsed bodies and the count of distinct test names stay (decision builders-cannot-edit-tests). A mutation test, test config, a file that is not python, a file that is not on
    disk, and text that does not parse are not. The rule reads the file once and parses both texts."""
    if not python_test_rel(rel):
        return False
    texts = write_result_texts(tool_input, _expanded(target, cwd))
    return texts is not None and same_test_shape(*texts)


def python_test_rel(rel: str) -> bool:
    """True for a python file the rename route reads: no mutation test, no test config."""
    return rel.lower().endswith(".py") and not is_mutation_test_rel(rel) and not is_test_config_rel(rel)


def same_test_shape(before, after) -> bool:
    """True when two texts hold the same python test file but for test names, comments and docstrings, and the new
    text binds no test name a second way that the old text did not (a rename onto a name an assignment, an import
    or a class attribute holds). A text that is None (a file that does not exist there) or does not parse is not."""
    if before is None or after is None:
        return False
    left, right = test_shape(before), test_shape(after)
    return left is not None and right is not None and left[:2] == right[:2] and right[2] <= left[2]


def builder_rename_diff(root: str, top: str, rel: str, names, old: str, new=None) -> bool:
    """True when the builder's change of the test path `rel`, from `old` to `new` (see `own_changes`), renames
    tests or edits comments and docstrings only (`same_test_shape`). The path must read the same through symlinks.
    Cost: two `git show` or one working-tree read, and two `ast` parses, for each changed python test path."""
    if not python_test_rel(rel) or any(norm(n) != norm(rel) for n in names):
        return False
    before, after = text_at(root, old, rel, top, missing=None), text_at(root, new, rel, top, missing=None)
    # Equal texts mean the change is a mode or a byte the text read hides, so it is no rename.
    return before != after and same_test_shape(before, after)


def new_capability_file(rel: str, full: str, cwd: str) -> bool:
    """True when the write creates a file in a capability home: a name in CAPABILITY_FILE_NAMES, or a path under a layout
    kind flagged `capability`. A file in no repository (a scratchpad, say) is not judged. A layout
    that cannot be read leaves the names only, with a note on stderr."""
    if repo_rel(full, cwd, outside=False) is None or os.path.exists(full):
        return False
    path = norm(rel).strip("/").lower()
    if norm(rel).rsplit("/", 1)[-1] in CAPABILITY_FILE_NAMES:
        return True
    where = norm(os.path.normpath(full))
    if not where.lower().endswith(path):
        return False
    try:
        homes = layout_module().folders(where[:len(where) - len(path)] or ".", "capability")
    except Exception as error:
        print("record-writer capability check failed open (folders unknown): %s" % type(error).__name__, file=sys.stderr)
        return False
    return any(path == home.lower() or path.startswith(home.lower() + "/") for home in homes)


def role_write_hit(role: str, tool_input, target: str, cwd: str, session_id: str = "") -> str:
    """The early warning for a write tool call: the target path a role may not change, else ''.

    A test-author may also write its own session scratchpad and any path in no repository
    (owner ruling 2026-10-13): only product code IN a repository is out of its scope."""
    rel = repo_rel(target, cwd)
    if rel is None:
        return ""
    if role in (AUTHOR_ROLE, DESIGNER_ROLE):
        full = _expanded(target, cwd)
        ok = author_path_ok if role == AUTHOR_ROLE else designer_path_ok
        if ok(rel) or under_session_scratchpad(full, session_id):
            return ""
        if role == AUTHOR_ROLE and is_workflow_rel(rel):
            pairs = workflow_pairs(tool_input, full)
            if pairs and all(workflow_test_steps_only(o, n) for o, n in pairs):
                return ""
        # `session_id` is the parent's, the same for an agent (decision
        # agent-outside-home-tree-stops), and so is the id in the scratchpad path.
        # Another session's scratchpad is neither this one's nor "outside a repository".
        if in_any_session_scratchpad(full):
            return target
        if repo_rel(target, cwd, outside=False) is None:
            return ""
        # The merge route: a test-author resolves a whole merge that has a test conflict, so a product path git left
        # conflicted is its own.
        # Git runs only here, for a path refused so far, and the answer reads none of the target's text.
        if role == AUTHOR_ROLE:
            where = norm(os.path.normpath(full))
            where = where[:len(where) - len(rel)] if rel and where.endswith(rel) else ""
            if where and norm(rel).lstrip("/") in merge_route_paths(merge_conflicts(where) or ()):
                return ""
            # A conflicted workflow is the author's when the whole file after the write passes the builder's check
            # (ruling B). An edit's own strings are no proof: a lone `if: false` line has no run line near it.
            if where and is_workflow_rel(rel) and norm(rel).lstrip("/") in merge_workflow_paths(
                    merge_conflicts(where) or ()):
                whole = written_pair(tool_input, full)
                if whole is not None and not workflow_result_refused(*whole):
                    return ""
        return target
    if role == WRITER_ROLE:
        if not rel.lower().endswith(".md") or new_capability_file(rel, _expanded(target, cwd), cwd):
            return target
        return ""
    if (builder_test_path(target, cwd) and not builder_merge_write_ok(target, cwd, rel)
            and not builder_rename_only(rel, tool_input, target, cwd)):
        return target
    if is_test_config_rel(rel) and any(
            disables_tests(part.splitlines(), []) for part in write_content_parts(tool_input)):
        return target
    if is_workflow_rel(rel) and any(
            workflow_builder_refused(o, n) for o, n in workflow_pairs(tool_input, _expanded(target, cwd)) or ()):
        return target
    return ""


# HEAD reflog subjects (`%gs`). The agent's own commit: `commit`, `commit (initial)`, `commit (amend)` and
# `commit (merge)`. A replay the agent resolved or chose: a hand-resolved cherry-pick, a revert, and a
# rebase step that is no plain pick. A plain cherry-pick, rebase pick or `am` copies a commit someone
# else made, and a reset, checkout, pull or clean merge hands the agent other people's commits: none is read.
ENTRY_OWN = re.compile(r"^commit(?: \((?:initial|amend|merge)\))?:")
ENTRY_REBASE = re.compile(r"^(?:pull --)?rebase\b[^:(]*\(([^)]*)\)")
ENTRY_RESOLVED = re.compile(r"^(?:commit \(cherry-pick\)|revert)\b")
REBASE_PLAIN_STEPS = ("start", "finish", "abort", "pick", "reword", "edit")
# How a builder's test path in one change counts: refused, logged, or logged as the upstream side a
# rebase kept.
OWN, NOTED, KEPT = "own", "noted", "kept"


def entry_kind(subject: str) -> str:
    """OWN, NOTED (a replay the agent resolved or chose), 'start' (a rebase start) or '' for one HEAD
    reflog subject."""
    rebase = ENTRY_REBASE.match(subject)
    if rebase:
        step = rebase.group(1).strip()
        if step.startswith("start"):
            return "start"
        return "" if step.startswith(REBASE_PLAIN_STEPS) else NOTED
    if ENTRY_OWN.match(subject):
        return OWN
    return NOTED if ENTRY_RESOLVED.match(subject) else ""


def git_names(root: str, *args):
    """The NUL-separated names one git call prints, or None when git failed."""
    answer = guard_core._git(root, *args)
    if answer is None or answer.returncode != 0:
        return None
    return [p for p in answer.stdout.split("\0") if p]


def changed_paths(root: str, old: str, new=None, top: str = ""):
    """The paths that differ from `old` (a commit or tree) to `new` (a commit), or to the working tree
    and its untracked files when `new` is None; None when git failed.
    Every path is relative to the checkout's top. `git diff` prints that from any folder, but only
    with `--no-relative`: under `diff.relative=true` it names paths relative to the run folder, and
    `text_at` would read the wrong file. `git ls-files --others` lists only the folder it
    runs in, relative to it, so it runs in `top` (the checkout's top, which `diff_violation` already
    read; it defaults to `root`)."""
    if new is not None:
        return git_names(root, "diff", "--no-relative", "--name-only", "-z", "--no-renames", old, new)
    tracked = git_names(root, "diff", "--no-relative", "--name-only", "-z", "--no-renames", old)
    fresh = git_names(top or root, "ls-files", "--others", "--exclude-standard", "-z")
    if tracked is None or fresh is None:
        return None
    return tracked + sorted(fresh)


def merge_tree(root: str, ours: str, theirs: str):
    """`(tree, conflicts)` for git's own merge of two commits: the tree it makes, each conflict left as
    markers, and the sorted paths it left conflicted. None when git failed. A path that differs from the
    tree is one the agent resolved or added. This is the one home for "conflicted in this merge": the
    index list goes empty after `git add`. Needs git 2.38 or newer (`merge-tree --write-tree`), and
    writes the merged objects to the object store.

    The `-z` output is the tree id, then one `<mode> <id> <stage>\\t<path>` entry per conflicted stage,
    each ended by NUL, then an empty entry before any message (`--no-messages` leaves none)."""
    answer = guard_core._git(root, "merge-tree", "--write-tree", "--no-messages", "-z", ours, theirs)
    if answer is None or answer.returncode not in (0, 1):
        return None
    tree, *entries = answer.stdout.split("\0")
    if not tree.strip():
        return None
    conflicts = set()
    for entry in entries:
        if not entry:
            break
        conflicts.add(entry.partition("\t")[2])
    if conflicts:
        # From a subfolder git names each path from that folder (`../tests/x.py`): put it back to the checkout's top.
        prefix = guard_core._git(root, "rev-parse", "--show-prefix")
        if prefix is None or prefix.returncode != 0:
            return None
        if prefix.stdout.strip():
            conflicts = {os.path.normpath(os.path.join(prefix.stdout.strip(), path)).replace(os.sep, "/")
                         for path in conflicts}
    return tree.strip(), sorted(conflicts)


def has_test_conflict(conflicts) -> bool:
    """True when a test path or a mutation test is among `conflicts`: the test-author's merge route is open."""
    return any(is_builder_test_rel(path) for path in conflicts)


def merge_route_paths(conflicts):
    """The paths a test-author owns in a merge that left `conflicts` (decision builders-cannot-edit-tests).
    The route needs a test path or a mutation test (`AUTHOR_MUTATION_TESTS`) among the conflicts, and covers
    product paths only: a workflow, test config or manifest is no product path. Test config and manifests pass by
    path, and only package.json and pyproject.toml have a content check (`role_offences`). A conflicted workflow of such a merge is `merge_workflow_paths`'s."""
    if not has_test_conflict(conflicts):
        return []
    return [path for path in conflicts if not (is_workflow_rel(path) or author_path_ok(path))]


def merge_workflow_paths(conflicts):
    """The conflicted workflow paths a test-author may write in a merge that left `conflicts` (decision
    builders-cannot-edit-tests, ruling B). Like `merge_route_paths`, it needs `has_test_conflict`. A workflow git merged
    clean is no conflict, so it is none of these."""
    if not has_test_conflict(conflicts):
        return []
    return [path for path in conflicts if is_workflow_rel(path)]


def merge_conflicts(root: str):
    """The paths git's own merge of HEAD and MERGE_HEAD left conflicted, for the merge in progress at
    `root`; [] when no merge is in progress; None when git failed."""
    merging = guard_core._git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD")
    if merging is None or merging.returncode not in (0, 1):
        return None
    if merging.returncode:
        return []
    merged = merge_tree(root, "HEAD", merging.stdout.strip())
    return None if merged is None else merged[1]


def upstream_kept(root: str, orig: str, onto: str):
    """The paths a rebase of `orig` onto `onto` replayed that hold `onto`'s bytes again in the working
    tree: the agent kept the upstream side. Empty when HEAD no longer holds `onto`; None when git
    failed."""
    held = guard_core._git(root, "merge-base", "--is-ancestor", onto, "HEAD")
    if held is None or held.returncode not in (0, 1):
        return None
    if held.returncode:
        return []
    replayed = git_names(root, "diff", "--no-relative", "--name-only", "-z", "--no-renames", onto + "..." + orig)
    moved = git_names(root, "diff", "--no-relative", "--name-only", "-z", "--no-renames", onto)
    if replayed is None or moved is None:
        return None
    return [p for p in replayed if p not in set(moved)]


def role_mark_skips(gitdir: str, entries) -> set:
    """The indexes in `entries` (the HEAD reflog, oldest first) of the commits a test-author made: those after its
    start mark and at or before its stop mark, a pair that names one agent id. A mark line is `<sha> <kind> <id>`.
    Each failure skips nothing, so the builder's window only widens: a missing or unreadable file, a start with no
    stop, a stop with no start, ids that differ, a sha the reflog lacks, or a stop that comes at or before its start.
    A start's own commit is not skipped, so a builder's commit made before the author started stays counted. The start
    takes the last reflog entry at its sha, the narrowest window; the stop takes the first entry after it."""
    try:
        with open(os.path.join(gitdir, ROLE_MARK), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return set()
    shas = [sha for sha, _subject in entries]
    skipped, started = set(), {}
    for line in lines:
        mark = line.split()
        if len(mark) != 3:
            continue
        sha, kind, agent = mark
        if kind == MARK_START:
            started[agent] = sha
        elif kind == MARK_STOP and agent in started:
            first = started.pop(agent)
            if first not in shas:
                continue
            begin = len(shas) - 1 - shas[::-1].index(first)
            end = next((i for i in range(begin + 1, len(shas)) if shas[i] == sha), None)
            if end is not None:
                skipped.update(range(begin + 1, end + 1))
    return skipped


def own_changes(root: str, top: str = ""):
    """The agent's own change, as a list of `(old, new, paths, kind, conflicts)`; None when git could not
    answer: unknown, never clear. `new` None is the working tree, and `old` '' is no commit. `conflicts`
    holds the paths git's own merge left conflicted, for a 2-parent merge commit and for the working tree
    while a merge is in progress, and is empty for any other change.

    OWN (a builder's test path in it is refused):
      - each commit the agent made (HEAD reflog `commit`, `commit (amend)`, `commit (merge)`) that HEAD
        still holds, against its first parent. A merge commit is measured against git's own merge of
        its parents, so only what the agent resolved or added counts;
      - the working tree against HEAD, or, while a merge is in progress, against git's own merge of
        HEAD and MERGE_HEAD.
    NOTED (logged, never refused): a replay the agent resolved or chose (a hand-resolved cherry-pick, a
    revert, a rebase squash, fixup or continue), and the working tree while a replay is in progress.
    KEPT (logged only): a path a held rebase replayed that holds the rebase start's bytes again, as the
    builder left it during the rebase. A write of those bytes after the rebase finished is its own change:
    the working tree or a commit of its own carries it, and that is refused.
    A plain cherry-pick or rebase pick, a clean merge, a reset, a checkout and a pull are other
    people's commits, and are not read.
    `top` is the checkout's top, where untracked files are listed. A caller that already read it passes
    it, so no git call is added; it defaults to `root`."""
    log = guard_core._git(root, "reflog", "show", "--format=%H %gs", "HEAD")
    gitdir = guard_core._git(root, "rev-parse", "--absolute-git-dir")
    merging = guard_core._git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD")
    if log is None or gitdir is None or merging is None or log.returncode or gitdir.returncode:
        return None
    entries = [line.partition(" ")[::2] for line in log.stdout.splitlines() if line.strip()][::-1]
    kinds = {}
    author = role_mark_skips(gitdir.stdout.strip(), entries)
    for index, (sha, subject) in enumerate(entries):
        if index in author:
            continue
        kind = entry_kind(subject)
        if kind in (OWN, NOTED):
            kinds.setdefault(sha, kind)
    lost = set()
    if kinds:
        # `kinds --not HEAD` lists what HEAD does not reach: a commit in it was reset or amended away.
        answer = guard_core._git(root, "rev-list", "--stdin", stdin=guard_core.rev_input(kinds, ["HEAD"]))  # one id per own reflog commit: unbounded
        if answer is None or answer.returncode != 0:
            return None
        lost = set(answer.stdout.split())
    changes = []
    for sha, kind in kinds.items():
        if sha in lost:
            continue
        parents = guard_core._git(root, "show", "-s", "--format=%P", sha)
        if parents is None or parents.returncode != 0:
            return None
        parents = parents.stdout.split()
        if len(parents) > 2:
            return None
        conflicts = ()
        if len(parents) == 2:
            merged = merge_tree(root, *parents)
            if merged is None:
                return None
            old, conflicts = merged
        else:
            old = parents[0] if parents else ""
        paths = (changed_paths(root, old, sha) if old else
                 git_names(root, "diff-tree", "--no-relative", "--root", "-r", "--name-only",
                           "--no-commit-id", "-z", "--no-renames", sha))
        if paths is None:
            return None
        changes.append((old, sha, paths, kind, conflicts))
    old, conflicts = "HEAD", ()
    if merging.returncode == 0:
        merged = merge_tree(root, "HEAD", merging.stdout.strip())
        if merged is None:
            return None
        old, conflicts = merged
    paths = changed_paths(root, old, top=top)
    if paths is None:
        return None
    replaying = merging.returncode != 0 and any(
        os.path.exists(os.path.join(gitdir.stdout.strip(), mark)) for mark in REPLAY_MARKS)
    changes.append((old, None, paths, NOTED if replaying else OWN, conflicts))
    for index, (sha, subject) in enumerate(entries):
        if index and entry_kind(subject) == "start":
            kept = upstream_kept(root, entries[index - 1][0], sha)
            if kept is None:
                return None
            if kept:
                changes.append((sha, None, kept, KEPT, ()))
    return changes


def package_json_author_ok(old: str, new: str) -> bool:
    """A test-author may change `devDependencies`, `jest`, and the test scripts of a manifest, and
    nothing else in it."""
    try:
        before, after = json.loads(old), json.loads(new)
    except Exception:
        return False
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False

    def scripts(manifest):
        found = manifest.get("scripts")
        found = found if isinstance(found, dict) else {}
        return {k: v for k, v in found.items() if not re.match(r"^(?:pre|post)?test", k)}

    for key in set(before) | set(after):
        if key in ("devDependencies", "jest"):
            continue
        if key == "scripts":
            if scripts(before) != scripts(after):
                return False
        elif before.get(key) != after.get(key):
            return False
    return True


def toml_sections(text: str):
    """Split TOML text into {header: body}, the lines before any header under ''."""
    sections, name = {"": []}, ""
    for line in text.splitlines():
        found = re.match(r"^\s*\[\[?([^\]]+)\]\]?\s*$", line)
        if found:
            name = found.group(1).strip()
            sections.setdefault(name, [])
        else:
            sections[name].append(line.strip())
    return {key: "\n".join(body).strip() for key, body in sections.items()}


def pyproject_author_ok(old: str, new: str) -> bool:
    """A test-author may change the `[tool.pytest*]` sections of a project file, and nothing else."""
    before, after = toml_sections(old), toml_sections(new)
    return all(before.get(key) == after.get(key)
               for key in set(before) | set(after) if not key.startswith("tool.pytest"))


def text_at(root: str, rev, rel: str, top: str = "", missing="") -> str:
    """The file's text at `rev` (a commit or tree), in the working tree when `rev` is None, and `missing`
    when it does not exist there or `rev` is '' (no commit). `rel` is relative to the top of the checkout,
    so the working tree is read from `top`; `top` defaults to `root`. A caller that must tell a missing file
    from an empty one passes `missing=None`."""
    if rev is None:
        try:
            with open(os.path.join(top or root, rel), encoding="utf-8", errors="replace") as handle:
                return handle.read()
        except Exception:
            return missing
    if not rev:
        return missing
    answer = guard_core._git(root, "show", rev + ":" + norm(rel))
    return answer.stdout if answer is not None and answer.returncode == 0 else missing


# ---- a builder's resolution of a merge conflict in a test file (decision builders-cannot-edit-tests).
# The one home of the reading: `builder_merge_test_why` names the class of loss, or '' when the resolution
# keeps every test case of both parents as the parents have it.
MERGE_TEST_REASONS = {
    "lost": "A test case of a parent is missing from your merge result.",
    "renamed": "Your merge result renames a test case of a parent.",
    "moved": "Your merge result has a test case of a parent moved to another file.",
    "skip": "Your merge result adds a skip or expected-fail mark to a test.",
    "body": "A test case body or test file part in your merge result differs from both parents' versions.",
    "new": "Your merge result holds a new test case that no parent had.",
    "config": "Your merge result changes test config beyond one parent's version.",
    "mutation": "A merge that conflicts in a mutation test goes to a test-author, whatever you keep.",
    "unread": "The guard could not read a test file of this merge, so it cannot tell that every case survived."
              " In a JavaScript or TypeScript test file, keep both added tests whole, one after the other."
              " This passes only for tests added at top level (column 0, outside any describe block), where neither"
              " side edited a line. Otherwise run 'git merge --abort' and report.",
}
# The classes in the order the reason names them, when a file holds more than one.
MERGE_TEST_ORDER = ("unread", "lost", "renamed", "moved", "skip", "body", "new")
MERGE_SKIP_NAMES = {"skip", "skipif", "skiptest", "skipunless", "xfail", "expectedfailure", "importorskip"}
# The files a builder may add a dependency to: a conflict there keeps its own content check, not this reading.
MERGE_MANIFESTS = {"package.json", "pyproject.toml", "setup.cfg", "tox.ini"}


class MergeOffence(str):
    """A path a builder's merge resolution is refused for, with the class of loss in `why`."""
    why = ""


def _skip_marks(node) -> int:
    import ast
    return sum(1 for n in ast.walk(node)
               if (isinstance(n, ast.Attribute) and n.attr.lower() in MERGE_SKIP_NAMES)
               or (isinstance(n, ast.Name) and n.id.lower() in MERGE_SKIP_NAMES))


def _node_key(node, prefix):
    """What names a module or class statement across the parents and the result: a def or class by its name, an
    assignment by its targets. Any other statement is its own key, so a missing one reads as lost."""
    import ast
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return (prefix, type(node).__name__, node.name)
    if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return (prefix, "assign", "|".join(ast.dump(t) for t in targets))
    return None


def test_file_parts(text: str):
    """A python test file read with `ast`, or None when it does not parse. `cases` maps each test function by
    its class path and name to `(dump, node)`. `others` holds each other statement, and each class header with
    its members taken out as their own entries, as `(dump, node)`; `keys` holds `(key, dump)` for each of them
    but an import (a union of imports is free) and a bare string, `key_nodes` the same `(key, node)` pairs, and `calls`
    each module-level call statement. Comments are no
    node, so they are free, and a test written inside a string is no case."""
    import ast
    import copy
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    cases, others, keys, calls, key_nodes = {}, [], [], [], []

    def walk(body, prefix, top_level):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                key, count = prefix + node.name, 1
                while key in cases:
                    count += 1
                    key = "%s%s#%d" % (prefix, node.name, count)
                cases[key] = (ast.dump(node), node)
            elif isinstance(node, ast.ClassDef):
                shell = copy.copy(node)
                shell.body = []
                others.append((ast.dump(shell), shell))
                keys.append((_node_key(node, prefix), ast.dump(shell)))
                key_nodes.append((_node_key(node, prefix), shell))
                walk(node.body, prefix + node.name + ".", False)
            elif top_level and isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                calls.append((ast.dump(node), node))
            else:
                others.append((ast.dump(node), node))
                # An import, or a bare string (a docstring or a ghost test in a string), runs nothing: free.
                if not isinstance(node, (ast.Import, ast.ImportFrom)) and not (
                        isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
                    keys.append((_node_key(node, prefix) or (prefix, ast.dump(node)), ast.dump(node)))
                    key_nodes.append((_node_key(node, prefix) or (prefix, ast.dump(node)), node))

    walk(tree.body, "", True)
    return {"cases": cases, "others": others, "keys": keys, "calls": calls, "key_nodes": key_nodes}


# The verdict words a case asserts. A case key masks them, so a flip of the expected verdict (refused to asked)
# keeps the key.
# An underscore or a digit joins a word: `PUSH_ALLOWED` and `PUSH_DENIED` are two names, not one masked name.
_VERDICT_WORDS = re.compile(
    r"(?<![A-Za-z0-9_])(?:allow(?:s|ed)?|ask(?:s|ed)?|den(?:y|ies|ied)|refus(?:e|es|ed)|lift(?:s|ed)?)(?![A-Za-z0-9_])",
    re.IGNORECASE)


def _is_label(arg) -> bool:
    """True when `arg` reads as a case's description: a string of three words or more, plain, `%`-formatted or
    an f-string."""
    import ast
    left = arg.left if isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Mod) else arg
    if isinstance(left, ast.Constant) and isinstance(left.value, str):
        return left.value.count(" ") >= 2
    if isinstance(left, ast.JoinedStr):
        return "".join(v.value for v in left.values
                       if isinstance(v, ast.Constant) and isinstance(v.value, str)).count(" ") >= 2
    return False


def _case_key(node, renames=None, exact=False) -> str:
    """The key of a case across a rename of its description or its function and a flip of its expected verdict:
    the statement with its function name and docstring dropped, the description of a call (its first argument,
    when it reads as a sentence) blanked, each verdict word masked, and a verdict keyword dropped. `renames` maps the old name of a function
    to its new name (`_def_renames`), applied to each name the statement reads. With `exact`, nothing is masked
    or blanked: only the function name, the docstring and the renamed names differ from the plain dump."""
    import ast
    import copy
    tree = copy.deepcopy(node)
    if exact:
        for n in ast.walk(tree):
            if isinstance(n, ast.Name):
                n.id = (renames or {}).get(n.id, n.id)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if not isinstance(n, ast.ClassDef):
                    n.name = ""
                if n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) \
                        and isinstance(n.body[0].value.value, str):
                    n.body = n.body[1:]
        return ast.dump(tree)
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            n.value = _VERDICT_WORDS.sub("V", n.value)
        elif isinstance(n, ast.Name):
            n.id = _VERDICT_WORDS.sub("V", (renames or {}).get(n.id, n.id))
        elif isinstance(n, ast.Attribute):
            n.attr = _VERDICT_WORDS.sub("V", n.attr)
        elif isinstance(n, ast.keyword) and n.arg:
            n.arg = _VERDICT_WORDS.sub("V", n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not isinstance(n, ast.ClassDef):
                n.name = ""
            if n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) \
                    and isinstance(n.body[0].value.value, str):
                n.body = n.body[1:]
        elif isinstance(n, ast.Call):
            if n.args and _is_label(n.args[0]):
                n.args[0] = ast.Constant(value="<label>")
            # A verdict given by keyword (`want="ask"`) is the verdict itself: with the word masked, the keyword
            # that a flip adds or drops (the default verdict is no keyword) is no difference.
            n.keywords = [k for k in n.keywords if not (
                isinstance(k.value, ast.Constant) and isinstance(k.value.value, str)
                and _VERDICT_WORDS.fullmatch(k.value.value))]
    return ast.dump(tree)


def _module_defs(part):
    """The module-level functions of `part` (from `test_file_parts`), by name."""
    return {k[2]: n for k, n in part["key_nodes"]
            if len(k) == 3 and k[0] == "" and k[1] in ("FunctionDef", "AsyncFunctionDef")}


def _def_renames(part, result, base=None):
    """The functions of `part` that `result` holds under another name: `{old name: new name}`. A function the
    result lacks by name is paired with a function that only the result has, when their case keys are equal. A
    function that calls a renamed function pairs once that one has: the pairing runs until nothing new pairs.
    A function the parent edited (its statement differs from `base`'s, or the base lacks it) pairs only on its
    exact text, with no verdict masked: a rename carries the base's statement, never a parent's edit, so main's
    unflipped copy of a function the lane flipped is no pair."""
    mine, theirs = _module_defs(part), _module_defs(result)
    origin = _module_defs(base) if base is not None else {}
    open_mine = [name for name in mine if name not in theirs]
    free = [name for name in theirs if name not in mine]
    renames, changed = {}, True
    while changed:
        changed = False
        for name in open_mine:
            if name in renames:
                continue
            exact = name not in origin or _case_key(origin[name], exact=True) != _case_key(mine[name], exact=True)
            key = _case_key(mine[name], renames, exact)
            for fresh in free:
                if _case_key(theirs[fresh], exact=exact) == key:
                    renames[name] = fresh
                    free.remove(fresh)
                    changed = True
                    break
    return renames


def _stable_counts(part, renames=None):
    """`(statements, calls, listed)` for `part`: how many module statements and how many module-level calls hold
    each case key, and the `[(statement key, case key)]` of its statements."""
    import collections
    listed = [(k, _case_key(n, renames)) for k, n in part["key_nodes"]]
    calls = collections.Counter(_case_key(n, renames) for _, n in part["calls"])
    return collections.Counter(c for _, c in listed), calls, listed


def _key_versions(parts):
    """Each statement key of `parts` with the dumps it holds, in file order, so a key held twice (an assign and
    an augmented assign of one name) compares as one version."""
    versions = {}
    for key, dump in parts["keys"]:
        versions[key] = versions.get(key, ()) + (dump,)
    return versions


def _key_counts(parts):
    return {key: len(dumps) for key, dumps in _key_versions(parts).items()}


def _entries(node):
    """The entry dumps of a list, tuple, set or dict display, else None. A dict entry is its key and value."""
    import ast
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return [ast.dump(e) for e in node.elts]
    if isinstance(node, ast.Dict) and None not in node.keys:
        return [ast.dump(k) + ":" + ast.dump(v) for k, v in zip(node.keys, node.values)]
    return None


def _entry_union(result, first, second, base) -> bool:
    """True when the entry lists `result`, `first`, `second` and `base` (None when the base lacks the display)
    make a union: the result holds each entry as often as the parent that holds it most, and no more often than
    both parents added it beyond the base, and holds no entry neither parent holds."""
    for entry in set(result) | set(first) | set(second):
        c1, c2 = first.count(entry), second.count(entry)
        origin = base.count(entry) if base is not None else 0
        if not (max(c1, c2) <= result.count(entry) <= max(c1, c2, c1 + c2 - origin)):
            return False
    return True


def _is_union(result, first, second, base) -> bool:
    """True when statement `result` is the union of `first` and `second`: the three differ only in the entries of
    the list, tuple, set or dict displays they hold, and `result` keeps every entry both parents added to a display
    and adds none. `base` is the merge base's statement, or None. Any other difference is no union."""
    import ast
    if ast.dump(first) == ast.dump(second):
        return ast.dump(result) == ast.dump(first)
    if not (type(result) is type(first) is type(second)):
        return False
    base = base if type(base) is type(first) else None
    entries = [_entries(n) for n in (result, first, second)]
    if all(e is not None for e in entries):
        if isinstance(first, (ast.List, ast.Tuple)) and ast.dump(result.ctx) != ast.dump(first.ctx):
            return False
        return _entry_union(*entries, _entries(base) if base is not None else None)
    for field in first._fields:
        got = [getattr(n, field, None) for n in (result, first, second)]
        origin = getattr(base, field, None) if base is not None else None
        if all(isinstance(v, list) for v in got):
            if len({len(v) for v in got}) != 1:
                return False
            for i, items in enumerate(zip(*got)):
                kin = origin[i] if isinstance(origin, list) and len(origin) == len(got[0]) else None
                if not _node_union(items, kin):
                    return False
        elif not _node_union(got, origin):
            return False
    return True


def _node_union(items, origin) -> bool:
    """`_is_union` for one field of three nodes, or a plain value that the three must hold alike."""
    import ast
    if all(isinstance(v, ast.AST) for v in items):
        return _is_union(*items, origin if isinstance(origin, ast.AST) else None)
    return items[0] == items[1] == items[2]


def _union_keys(parts):
    """The statement keys of `parts`' result that are a union of both parents' statements, as a set of keys.
    `parts` is `(first, second, base, result)` from `test_file_parts`. A key counts only when each reading holds it
    once (the base may lack it); a key held twice reads as before."""
    nodes = []
    for part in parts:
        found = {}
        for key, node in part["key_nodes"]:
            found.setdefault(key, []).append(node)
        nodes.append(found)
    first, second, base, result = nodes
    return {key for key, held in result.items()
            if len(held) == 1 and len(first.get(key, ())) == 1 and len(second.get(key, ())) == 1
            and len(base.get(key, ())) <= 1
            and _is_union(held[0], first[key][0], second[key][0], (base.get(key) or [None])[0])}


def _edit_dropped(first, second, base, result, union=()) -> bool:
    """True when a key both parents hold at different versions loses a parent's edit. Each argument maps a key to
    its version. Both parents changed it from the base: the result keeps one version at most, so one parent's edit
    is dropped, even when the edits only rename a case or flip its verdict. One changed it: the result must keep
    that version, since the base version drops that parent's edit. A key in `union` is one the result built from
    both parents' entries (`_union_keys`), or a case whose body the result rewrote to a version that neither parent
    nor the base holds (`merge_test_issue` refuses that one as a body): it drops no edit."""
    for key in set(first) & set(second) - set(union):
        mine, theirs, origin = first[key], second[key], base.get(key)
        if mine != theirs and (origin not in (mine, theirs) or result.get(key) == origin):
            return True
    return False


def _removed_on_purpose(mine, theirs, origin) -> bool:
    """True when the other parent removed what `mine` still holds as the base had it: the base holds it (`origin`),
    this parent left it as the base had it, and the other parent (`theirs`) holds none of it. The three are one
    case's dump, one statement key's versions, or one call's count. The result may then lack it."""
    return bool(origin) and mine == origin and not theirs


def _kept_view(part, other, base):
    """`part` (from `test_file_parts`) without what `other` removed on purpose since `base`: the cases, the
    statements and the calls that `_removed_on_purpose` names. With no base, `part` itself."""
    import collections
    if base is None:
        return part
    cases = {key: held for key, held in part["cases"].items()
             if not _removed_on_purpose(held[0], key in other["cases"], base["cases"].get(key, (None,))[0])}
    mine, theirs, origin = _key_versions(part), _key_versions(other), _key_versions(base)
    keys_gone = {key for key, versions in mine.items()
                 if _removed_on_purpose(versions, theirs.get(key), origin.get(key))}
    calls = [collections.Counter(d for d, _ in p["calls"]) for p in (part, other, base)]
    calls_gone = {d for d, count in calls[0].items() if _removed_on_purpose(count, calls[1][d], calls[2][d])}
    return dict(part, cases=cases, keys=[(k, d) for k, d in part["keys"] if k not in keys_gone],
                key_nodes=[(k, n) for k, n in part["key_nodes"] if k not in keys_gone],
                calls=[(d, n) for d, n in part["calls"] if d not in calls_gone])


def merge_test_issue(result, first, second, elsewhere, base=None):
    """The class of loss in a merge result of a test file, else ''. `result`, `first`, `second` and `base` (the
    merge base's file; None skips the same-name check) come from `test_file_parts`; `elsewhere(key)` is True when
    another test file of the merge holds that case as new."""
    issues = set()
    parents = (first, second)
    # What the lane (`first`) left as the base had it, and the merged-in parent (`second`, main) removed or renamed on
    # purpose, is no loss when the result lacks it: the loss checks below read these views. The lane's own removal
    # stays a loss: it is the builder's own act (debt merge-deliberate-case-removal-unhonoured).
    views = (_kept_view(first, second, base), second)
    parent_keys = set(first["cases"]) | set(second["cases"])
    fresh = {k: v for k, v in result["cases"].items() if k not in parent_keys}
    fresh_shapes = {}
    for key, (_, node) in fresh.items():
        fresh_shapes.setdefault(_case_key(node), key)
    renamed = set()
    for key in (set(views[0]["cases"]) | set(views[1]["cases"])) - set(result["cases"]):
        node = (views[0]["cases"].get(key) or views[1]["cases"][key])[1]
        if elsewhere(key):
            issues.add("moved")
        elif _case_key(node) in fresh_shapes:
            issues.add("renamed")
            renamed.add(fresh_shapes[_case_key(node)])
        else:
            issues.add("lost")
    if set(fresh) - renamed:
        issues.add("new")
    for key, (dump, node) in result["cases"].items():
        held = [p["cases"][key] for p in parents if key in p["cases"]]
        if held and all(dump != h[0] for h in held):
            issues.add("skip" if _skip_marks(node) > max(_skip_marks(h[1]) for h in held) else "body")
    if base is not None:
        # The same reading for a case body and for any other statement a parent edited (a table, a helper, a class
        # header): a result that keeps the other parent's version drops the edit, though every key survives.
        read = (first, second, base, result)
        unions = _union_keys(read)
        # A parent's rename or flip is an edit too: a result that drops it is lost. A parent that only renamed or
        # flipped a case that the other parent left as the base had it is kept by the exact reading.
        dumps = [{key: dump for key, (dump, _) in p["cases"].items()} for p in read]
        # A case resolved to a third body (neither parent's, not the base's) keeps its key and drops no case: the body
        # check above has refused it as a body, and a "lost" reason would tell the builder a case is missing.
        rewritten = {key for key, dump in dumps[3].items()
                     if key in dumps[0] and key in dumps[1]
                     and dump not in (dumps[0][key], dumps[1][key], dumps[2].get(key))}
        if _edit_dropped(*dumps, union=rewritten) \
                or _edit_dropped(*(_key_versions(p) for p in read), union=unions):
            issues.add("lost")
    # A statement a parent holds (not an import, not a comment) that the result no longer holds, unless the result
    # holds as many statements with its case key: a case that a rename or a flipped verdict carried over.
    have = _key_counts(result)
    base_keys = _key_counts(base) if base is not None else {}
    for part in views:
        gone = {key for key, count in _key_counts(part).items() if have.get(key, 0) < count}
        if gone:
            import collections
            renames = _def_renames(part, result, base)
            held, kept = _stable_counts(part, renames), _stable_counts(result)
            # Only the base's own statement is carried over by a rename: a statement the parent added or edited,
            # that the result lacks, is a dropped edit. A parent's edit of a base statement is held only by a result
            # statement of the same exact text (its verdict words unmasked), so main's unflipped copy of a case
            # helper the lane flipped does not hold the flip.
            versions = _key_versions(part)
            edited = {key for key in gone if key in base_keys and versions[key] != _key_versions(base).get(key)}
            exact = collections.Counter(_case_key(n, renames, True) for key, n in part["key_nodes"] if key in edited)
            there = collections.Counter(_case_key(n, None, True) for _, n in result["key_nodes"])
            if any(key not in base_keys for key in gone) \
                    or any(kept[0][case] < held[0][case] for key, case in held[2] if key in gone and key not in edited) \
                    or any(there[case] < count for case, count in exact.items()):
                issues.add("lost")
    kept = {d for p in parents for d, _ in p["others"]}
    if base is not None:
        # A statement built as the union of both parents' entries is held by neither parent, and drops none.
        kept |= {dump for key, dump in result["keys"] if key in unions}
    for dump, node in result["others"]:
        if dump not in kept:
            issues.add("skip" if _skip_marks(node) else "body")
    held_calls = {d for p in parents for d, _ in p["calls"]}
    for dump, node in result["calls"]:
        if dump not in held_calls:
            issues.add("skip" if _skip_marks(node) else "new")
    gone = [dump for dump in held_calls
            if sum(1 for d, _ in result["calls"] if d == dump)
            < max(sum(1 for d, _ in p["calls"] if d == dump) for p in parents)]
    # A call that the other parent removed on purpose is held by no view: the result may lack it.
    gone = [dump for dump in gone
            if sum(1 for d, _ in result["calls"] if d == dump)
            < max(sum(1 for d, _ in p["calls"] if d == dump) for p in views)]
    if gone:
        # Held by key, not by text: a call whose description, function name or expected verdict changed still
        # holds its case. A case is lost only when the result holds fewer calls of its key than a parent.
        # A call the base holds is carried over by a rename; a call a parent added or edited is not.
        base_calls = {d for d, _ in base["calls"]} if base is not None else set()
        kept = _stable_counts(result)[1]
        held = [_stable_counts(p, _def_renames(p, result, base))[1] for p in views]
        if any(d not in base_calls for d in gone) \
                or any(kept[case] < max(h[case] for h in held) for h in held for case in h):
            issues.add("lost")
    return next((name for name in MERGE_TEST_ORDER if name in issues), "")


def merge_parent_revs(root: str, new):
    """The two parents of the merge commit `new`, or of the merge in progress (HEAD and MERGE_HEAD) when `new`
    is None; None when git could not say."""
    if new is None:
        answer = guard_core._git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD")
        return ("HEAD", answer.stdout.strip()) if answer is not None and answer.returncode == 0 else None
    answer = guard_core._git(root, "show", "-s", "--format=%P", new)
    found = answer.stdout.split() if answer is not None and answer.returncode == 0 else []
    return tuple(found) if len(found) == 2 else None


def merge_base_parts(root: str, parents, rel: str, top: str):
    """`test_file_parts` of `rel` at the merge base of the two parents, with `held` True when the base holds the
    file; an empty reading with `held` False when they share no ancestor or the base lacks the file; None when
    git or the parse could not say."""
    answer = guard_core._git(root, "merge-base", parents[0], parents[1])
    if answer is None or answer.returncode not in (0, 1):
        return None
    found = answer.stdout.split()
    text = text_at(root, found[0], rel, top, missing=None) if found else None
    parts = test_file_parts(text or "")
    if parts is not None:
        parts["held"] = text is not None
    return parts


def builder_merge_test_path(rel: str, names, conflicts) -> bool:
    """True when `rel`, a path a builder changed in a merge, is one the merge left conflicted that this check
    reads: a test path, a mutation test, or test config other than a manifest."""
    held = {norm(c).lstrip("/") for c in conflicts}
    if not all(norm(n).lstrip("/") in held for n in names):
        return False
    return is_builder_test_rel(rel) or (is_test_config_rel(rel) and basename(rel) not in MERGE_MANIFESTS)


def builder_merge_test_why(root: str, top: str, rel: str, paths, new=None) -> str:
    """Why a builder's resolution of the conflicted test path `rel` is refused: a key of `MERGE_TEST_REASONS`;
    '' when it keeps every test case of both parents as the parents have it. `paths` holds the files the
    resolution changed, for a case moved to another test file. A mutation test is always refused. Test config
    must equal one parent's version. A JS or TS test file passes when both added sides are kept whole
    (hooks/guard_builder_js_merge.py). Any other test file that is no python the check can parse is unread."""
    if is_mutation_test_rel(rel):
        return "mutation"
    parents = merge_parent_revs(root, new)
    if parents is None:
        return "unread"

    def same_text(left, right):
        return left.replace("\r\n", "\n") == right.replace("\r\n", "\n")

    result = text_at(root, new, rel, top)
    if is_test_config_rel(rel) and not is_test_rel(rel):
        return "" if any(same_text(result, text_at(root, p, rel, top)) for p in parents) else "config"
    if not rel.lower().endswith(".py"):
        return guard_builder_js_merge.why(root, top, rel, parents, new)
    texts = [text_at(root, p, rel, top, missing=None) for p in parents]
    read = [test_file_parts(text or "") for text in [result] + texts]
    if None in read:
        return "unread"
    base = merge_base_parts(root, parents, rel, top)
    if base is None:
        return "unread"
    if None in texts and not base["held"]:
        # A rename that conflicts: the path is new since the base, and the parent that lacks it holds the file at
        # another path, so its cases cannot be matched here. A delete against a modify keeps the base's file.
        return "unread"

    def elsewhere(key):
        for other in paths:
            if other == rel or not other.lower().endswith(".py") or not is_test_rel(other):
                continue
            there = test_file_parts(text_at(root, new, other, top))
            if there is None or key not in there["cases"]:
                continue
            before = [test_file_parts(text_at(root, p, other, top)) for p in parents]
            if not any(b and key in b["cases"] for b in before):
                return True
        return False

    return merge_test_issue(read[0], read[1], read[2], elsewhere, base)


def role_offences(root: str, top: str, role: str, paths, old: str, new=None, conflicts=()):
    """The paths among `paths`, changed from `old` to `new` (see `own_changes`), whose change the role
    may not make. Each path is checked as spelled and as resolved through symlinks. A test-author owns a
    path in `conflicts`: it resolves the whole merge (decision builders-cannot-edit-tests)."""
    found = []
    for rel in paths:
        # `is_test_rel` is the one place a backslash becomes `/`. A path outside the repository
        # reads `../...`, which no role owns.
        real = os.path.realpath(os.path.join(top, rel))
        names = [rel, os.path.relpath(real, top)]
        if role == AUTHOR_ROLE and all(norm(n) in merge_route_paths(conflicts) for n in names):
            continue
        if role == AUTHOR_ROLE and is_workflow_rel(rel) and all(
                is_workflow_rel(n) or author_path_ok(n) for n in names):
            before, after = text_at(root, old, rel, top), text_at(root, new, rel, top)
            # A conflicted workflow of a test-conflict merge: `old` holds git's markers, so the check reads the
            # whole file, as the write check does.
            if all(norm(n) in merge_workflow_paths(conflicts) for n in names):
                bad = workflow_result_refused(before, after)
            else:
                bad = not workflow_test_steps_only(before, after)
        elif role == AUTHOR_ROLE:
            bad = not all(author_path_ok(n) for n in names)
            if not bad and basename(rel) == "package.json":
                bad = not package_json_author_ok(text_at(root, old, rel, top), text_at(root, new, rel, top))
            if not bad and basename(rel) == "pyproject.toml":
                bad = not pyproject_author_ok(text_at(root, old, rel, top), text_at(root, new, rel, top))
        elif role == WRITER_ROLE:
            bad = not all(n.lower().endswith(".md") for n in names)
        elif role == DESIGNER_ROLE:
            bad = not all(designer_path_ok(n) for n in names)
        else:
            bad = any(is_builder_test_rel(n) for n in names) or (is_test_config_rel(rel) and disables_tests(
                text_at(root, new, rel, top).splitlines(), text_at(root, old, rel, top).splitlines())) or (
                is_workflow_rel(rel) and workflow_builder_refused(text_at(root, old, rel, top), text_at(root, new, rel, top)))
            if bad and builder_rename_diff(root, top, rel, names, old, new):
                bad = False
        why = ""
        if role == BUILDER_ROLE and builder_merge_test_path(rel, names, conflicts):
            # The merge route: a builder resolves a conflict in a test file when no test case of either parent
            # is lost, and the reading says which loss when one is. Git runs only for a conflicted path.
            why = builder_merge_test_why(root, top, rel, paths, new)
            bad = bool(why) or (bad and not is_builder_test_rel(rel))
        if bad:
            offence = MergeOffence(rel)
            offence.why = why
            found.append(offence)
    return found


def diff_violation(root: str, role: str):
    """Judge the agent's own change (`own_changes`). Returns `(offence, noted)`: the first path the role
    may not change ('' when none, None when git could not answer: UNKNOWN, never clear), and the paths
    a builder changed that are logged and never refused. Every offence of another role is logged only."""
    top = guard_core._git(root, "rev-parse", "--show-toplevel")
    if top is None or top.returncode != 0:
        return None, []
    top = os.path.realpath(top.stdout.strip())
    changes = own_changes(root, top)
    if changes is None:
        return None, []
    builder = role == BUILDER_ROLE
    noted = []
    for old, new, paths, kind, conflicts in changes:
        if kind == KEPT and not builder:
            continue
        found = role_offences(root, top, role, paths, old, new, conflicts)
        if found is None:
            return None, []
        for rel in found:
            if not builder or kind == OWN:
                return rel, noted
            noted.append(rel)
    return "", noted


def diff_rule(role: str) -> str:
    return {AUTHOR_ROLE: "author-diff", WRITER_ROLE: "writer-diff",
            DESIGNER_ROLE: "designer-diff"}.get(role, "builder-diff")


def builder_diff_reason(offence="") -> str:
    """The refusal text for a builder's test change. It names no path: it gives the undo route. A merge
    resolution that loses a test case (`MergeOffence`) gets the class of loss and the merge route."""
    why = getattr(offence, "why", "")
    if why:
        return (
            MERGE_TEST_REASONS[why] + " A builder may resolve a merge conflict in a test file only by keeping every "
            "test case of both parents exactly as the parents have it. The guard judges it at commit, push and stop. "
            "Undo your resolution, or run `git merge --abort` and report it, so the orchestrator hands the whole "
            "merge to a test-author. Never write the files another way. "
            "(decision builders-cannot-edit-tests, a builder never changes a test or test config)"
        )
    return (
        BUILDER_TEST_REASON + " The guard refuses a test change you made, at commit, push and stop. "
        "Undo it: restore each test file you changed to its text at HEAD, and delete each test file "
        "you added. If a commit of yours holds the change, stop and report it. "
        "If a merge is in progress and the refusal is about a test conflict, run `git merge --abort` "
        "and report it, so the orchestrator hands the whole merge to a test-author. "
        "Never write the files another way. (decision builders-cannot-edit-tests)"
    )


def diff_refusal(tool: str, role: str, root: str) -> None:
    """Judge a role's own change at commit or push. A builder's test change is refused (rule `builder-diff`,
    with the undo route). A builder's logged change, any other role's offence, and a change that could
    not be read are logged for the reviewer: a refusal on an unread change would be a false alarm."""
    found, noted = diff_violation(root, role)
    if found is None:
        record(tool, "noted", "role-diff-unread", root)
    elif found and role == BUILDER_ROLE:
        refuse(tool, "deny", "builder-diff", builder_diff_reason(found), found)
    elif found or noted:
        record(tool, "noted", diff_rule(role), found or noted[0])


def _lift_covers(payload, found: str) -> bool:
    """True when a typed override lifted `builder-diff` for this builder on the path its stop finds (override.agent_lifted).
    Another builder's lift covers nothing. A failed read covers nothing."""
    try:
        import override
        return override.agent_lifted(payload.get("session_id"), payload.get("agent_id"), diff_rule(BUILDER_ROLE), found)
    except Exception:
        return False


def judge_stop(payload) -> None:
    """A builder, test-author, record-writer or designer that stops has its own change judged. A
    builder's test change is refused at the first stop (rule `builder-diff`, with the undo route), unless a typed
    override lifted that rule for this builder on that path. A second
    stop (`stop_hook_active`) is allowed and logs `role-diff-unresolved`, so an agent that cannot fix
    its tree never loops. A builder's logged change and the other roles' offences log under the role's
    rule and never refuse. A cwd that is the main checkout and a change that could not be read log too,
    and allow. A missing cwd logs nothing."""
    role = agent_role(payload)
    if not role:
        return
    where = str(payload.get("cwd") or "")
    if not where:
        return
    if is_worktree(where) is False:
        record("SubagentStop", "noted", "role-diff-main-checkout", where)
        return
    found, noted = diff_violation(where, role)
    if found != "" and payload.get("stop_hook_active"):
        record("SubagentStop", "noted", "role-diff-unresolved", found or "unread")
    elif found is None:
        record("SubagentStop", "noted", "role-diff-unread", where)
    elif found and role == BUILDER_ROLE and not _lift_covers(payload, found):
        record("SubagentStop", "deny", diff_rule(role), found)
        print(json.dumps({"decision": "block", "reason": diff_rule(role) + ": " + builder_diff_reason(found)}))
        sys.exit(0)
    elif found or noted:
        record("SubagentStop", "noted", diff_rule(role), found or noted[0])
    if role == AUTHOR_ROLE:
        mark_role(where, MARK_STOP, payload.get("agent_id"))   # after the judge: the author's own stop reads an open window
