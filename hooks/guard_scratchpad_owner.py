"""The guard's scratchpad-owner family: the scratchpad-owner rules.

guard.py is the only entry point, and it calls these checks in its fixed order. The family refuses an agent's run
of, write over, or removal of a scratchpad file another agent of the session wrote, and records each writer.
Other files reach these names through `guard`. This module's own `Rule index:` section lists each rule added
here; guard.py's header lists the earlier ones.
"""
# INSTALL_ID = "uninstalled"

import os
import re

from guard_checkout import AGENT_ID, write_targets
from guard_core import (
    SHELL_TOOLS, UV_VALUE_FLAGS, WRITE_TOOLS, _RUNNER, basename, dir_before_segment, inner_commands, refuse, resolve_command,
    segment_tokens, shell_abs, split_segments, strip_heredoc_bodies, walk_quotes,
)
from guard_env import ENV_RUNNER_VALUE_FLAGS, _substitutions
from guard_frozen import _resolve_vars, _shell_write_hit
from guard_handoff import scratchpad_command_words, scratchpad_copies
from guard_paths import (
    WORKFLOW_NO_PATH_FLAGS, WORKFLOW_RUNNER_MODULES, WORKFLOW_RUNNER_VERBS, WORKFLOW_VALUE_FLAGS, workflow_script_index,
)
from guard_shared_tree import (
    scratchpad_clear_writer, scratchpad_folder_writer, scratchpad_record_writer, scratchpad_writer_of, session_id_of,
    under_session_scratchpad,
)


# ------------------------------------------------------------------ another agent's scratchpad script
#
# Rule scratchpad-owner (decision scratchpad-owner). Every agent of a session shares the session's
# scratchpad, so one agent can run a script another agent left there. A call from an agent that writes a
# file in the scratchpad records the agent as its writer (`scratchpad_record_writer`); a shell call from an
# agent that runs a scratchpad file another agent recorded is refused; so are a write over such a file and a folder removal. A call
# with no `agent_id`, a file with no record, an agent's own file and a read pass. The text gate (`SCRATCHPAD_WORD`) keeps a call that names no scratchpad from
# touching the disk: a path that reaches the scratchpad by a symlink is the ceiling, and passes.
SCRATCHPAD_WORD = "scratchpad"
SCRATCHPAD_OWNER_REASON = (
    "Rule (scratchpad-owner): this script was written by another agent of this session, and running it "
    "runs code this agent did not write. "
    "Remedy: read the file, write your own copy of the script under a fresh file name "
    "in your own folder in the scratchpad (your start rules name it), and run that copy. "
    "If this refusal looks wrong for your task, comply anyway and say so in your report. "
    "(decision scratchpad-owner, an agent runs only its own read copy of a scratchpad file, and never overwrites another agent's)"
)
SCRATCHPAD_OVERWRITE_REASON = (
    "Rule (scratchpad-owner): this file was written by another agent of this session, and removing, moving or writing over it "
    "destroys work that agent may still need. "
    "Remedy: write your own file under a fresh file name "
    "in your own folder in the scratchpad (your start rules name it). "
    "If this refusal looks wrong for your task, comply anyway and say so in your report. "
    "(decision scratchpad-owner, an agent runs only its own read copy of a scratchpad file, and never overwrites another agent's)"
)
SCRATCHPAD_FOLDER_REASON = (
    "Rule (scratchpad-owner): this folder holds a file written by another agent of this session, and removing or "
    "moving it destroys work that agent may still need. "
    "Remedy: remove only the files you wrote, each by its own name, and leave the rest. "
    "(decision scratchpad-owner, an agent runs only its own read copy of a scratchpad file, and never overwrites another agent's)"
)
# Shell verbs that remove or move a file: a write the rule judges, but the file stays no agent's text, so no record.
SCRATCHPAD_REMOVERS = ("rm", "mv")
SCRATCHPAD_WRITE_PASSES = 8   # shell write targets listed from one call, at most
SCRATCHPAD_NESTING = 3        # `bash -c` inside `bash -c`, at most this deep


def scratchpad_agent(payload) -> str:
    """The valid `agent_id` of the call, or '' for the top-level session and a call with no valid id."""
    agent = payload.get("agent_id") if isinstance(payload, dict) else None
    return agent if isinstance(agent, str) and AGENT_ID.match(agent) else ""


def scratchpad_writes(payload, tool: str, tool_input: dict, cwd: str):
    """(agent, session, the scratchpad files this call writes, those of them a remover verb names, the `mv`
    destinations with the source each one moves): the Write family's targets and the shell write targets
    `_shell_write_hit` reads, and the destination of each `cp` and `mv`. `agent` is '' for a call with no
    `agent_id`. Only a call that names a scratchpad reaches the disk; any other call gets no files."""
    agent, session = scratchpad_agent(payload), session_id_of(payload)
    files, removed, moved = [], set(), {}
    if not session:
        return agent, session, files, removed, moved
    try:
        if tool in WRITE_TOOLS:
            for target in write_targets(tool_input):
                full = target if os.path.isabs(target) else os.path.join(cwd, target)
                if SCRATCHPAD_WORD in full and under_session_scratchpad(full, session):
                    files.append(full)
        elif tool in SHELL_TOOLS:
            command = str(tool_input.get("command", "") or "")
            if SCRATCHPAD_WORD not in command and SCRATCHPAD_WORD not in cwd:
                return agent, session, files, removed, moved
            command, found = strip_heredoc_bodies(command), {}

            def in_scratchpad(word, at, verb=None):
                if verb is None:   # `_copy_reads` asks with two arguments, about the `cp` target: no, so the sources are only read; `scratchpad_copies` judges the destination
                    return False
                full = shell_abs(word, at)
                if full and SCRATCHPAD_WORD in full and full not in files and under_session_scratchpad(full, session):
                    found[word] = (full, verb in SCRATCHPAD_REMOVERS)
                    return True
                return False

            for _ in range(SCRATCHPAD_WRITE_PASSES):   # the reader names one hit a pass: exclude each as it is listed
                hit = _shell_write_hit(command, cwd, in_scratchpad, follow_cd=True, predicate_command=True)
                if not hit:
                    break
                files.append(found[hit][0])
                if found[hit][1]:
                    removed.add(found[hit][0])
            # A `cp` or `mv` destination is a file this call writes. An `mv` is judged as a removal above, and its
            # destination is recorded too: it carries the record of its source.
            for verb, source, dest, into in scratchpad_copies(_resolve_vars(command), cwd):
                # The folder an `mv` moves into loses nothing, so it is not walked as a removal; its sources are.
                # It is no written file either: the new entry `dest` is, so the folder takes no record of its own.
                for listed in [full for full in files if into and os.path.normpath(full) == os.path.normpath(into)]:
                    files.remove(listed)
                    removed.discard(listed)
                if SCRATCHPAD_WORD in dest and under_session_scratchpad(dest, session):
                    if dest not in files:
                        files.append(dest)
                    removed.discard(dest)   # written here, though a later `mv` names it as its source
                    if verb == "mv":
                        moved[dest] = source
    except Exception:
        pass   # a file that cannot be read is not judged and not recorded, never a failed call
    return agent, session, files, removed, moved


def scratchpad_owner_write(payload, tool: str, tool_input: dict, cwd: str, record: bool = True) -> None:
    """Rule scratchpad-owner, the write form. A call with no `agent_id` clears the record of each scratchpad
    file it writes: the file is its own now. An agent's call records the agent as the writer of each file it
    writes, and is refused when a file's record named another agent. A refused write moves no record; an owner
    override that lifts the refusal moves it (`refuse`'s `on_lift`), because an approved write lands. A file an
    `rm` names is judged but not recorded. A `cp` destination is the caller's file; an `mv` destination carries
    the record of its source, or the caller's when the source lies outside the scratchpad. A first write, a
    rewrite of its own file and a file that no longer exists pass (`scratchpad_writer_of`). Run once the call's
    other rules passed. `record=False` judges only: the run rule calls it so an overwrite is refused as an overwrite,
    and the refused run records nothing."""
    agent, session, files, removed, moved = scratchpad_writes(payload, tool, tool_input, cwd)
    after = {}   # the writer each recorded file gets, read before any record changes

    def writer_after(full, seen=()):
        # A source this same call writes (`cat > x.tmp <<EOF && mv x.tmp x.py`) has no record yet: the call's own
        # writer carries over, or the one its own source gets (`cp a b && mv b c`).
        if full in moved and under_session_scratchpad(moved[full], session):
            source = moved[full]
            if source not in files or source in removed:   # a removed source is only moved: its record stays
                return scratchpad_writer_of(source, session)
            return agent if source in seen else writer_after(source, seen + (full,))
        return agent

    for full in files:
        after[full] = writer_after(full)
    if not agent:
        if not record:
            return
        for full in files:
            if full in moved and under_session_scratchpad(moved[full], session):
                scratchpad_record_writer(full, session, after[full])
            else:
                scratchpad_clear_writer(full, session)
        return
    taken, reason = "", SCRATCHPAD_OVERWRITE_REASON
    for full in files:
        writer = scratchpad_writer_of(full, session)
        if writer and writer != agent:
            if not taken:
                taken = "agent %s writes over a scratchpad file agent %s wrote: %s" % (agent, writer, full)
        elif full in removed:
            # An `rm` or `mv` that names a folder, the scratchpad itself or a glob removes each file under it, and
            # only a file has a record: read the files (`scratchpad_folder_writer`). A folder and a file are both
            # refused, each with its own reason, so the folder wins whatever its place in the call: a file listed first must not hide it.
            held = scratchpad_folder_writer(full, session, agent)
            if held:
                taken = "agent %s removes a scratchpad folder holding a file agent %s wrote: %s" % (agent, held[1], held[0])
                reason = SCRATCHPAD_FOLDER_REASON
                break

    def record_writers():
        for full in files:
            if full not in removed:
                scratchpad_record_writer(full, session, after[full])

    if taken:
        # A refused write lands nothing, so the record stays with the first writer; an override that lifts it moves it.
        refuse(tool, "deny", "scratchpad-owner", reason, taken,
               on_lift=record_writers)
    if record:
        record_writers()


def scratchpad_folder_hit(payload, tool: str, tool_input: dict, cwd: str) -> str:
    """Rule scratchpad-owner, the folder form: the log detail when an agent's call removes or moves a folder, the
    scratchpad itself or a glob that holds a file another agent wrote, else ''. A removed file that is itself
    another agent's is an overwrite refusal (`scratchpad_owner_write`), not a folder, so it is skipped here. The shell
    path reads this before the run refusal: a folder removal is its own refusal, and the run refusal must not hide it."""
    agent, session, files, removed, _moved = scratchpad_writes(payload, tool, tool_input, cwd)
    if not agent:
        return ""
    for full in files:
        writer = scratchpad_writer_of(full, session)
        if full in removed and not (writer and writer != agent):
            held = scratchpad_folder_writer(full, session, agent)
            if held:
                return "agent %s removes a scratchpad folder holding a file agent %s wrote: %s" % (agent, held[1], held[0])
    return ""


def scratchpad_stdin(args):
    """(args without any `<` redirect, the file a `<` redirect names, else ''). A heredoc, a here-string and a
    process substitution (`<<`, `<<<`, `<(`) name no file."""
    kept, stdin, take = [], "", False
    for arg in args:
        if take:
            stdin, take = arg, False
        elif arg == "<":
            take = True
        elif arg.startswith("<") and not arg.startswith(("<<", "<(")):
            stdin = arg[1:]
        else:
            kept.append(arg)
    return kept, stdin


# The words the scratchpad-owner check reads as running a file. A second set, not `_RUNNER`: `_runs_written_file`
# reads `_RUNNER` as "this word runs a file argument", so a word added there makes a heredoc written to a file
# count as run when a command names that file. This check asks only whether a recorded scratchpad file is
# reached, so it adds the runners and wrappers that reach one (a verb, flags and values of their own).
SCRATCHPAD_RUNNER = re.compile(
    r"(?:" + _RUNNER.__self__.pattern + r"|uv|npx|tsx|ts-node|bun|pytest|stdbuf|ionice|setsid|py)"
    r"(?:\.exe|\.cmd)?").fullmatch
# Runners that take test or script files anywhere in their arguments (`pytest -n 2 F`, `uv run --with x F`):
# a flag's value cannot be told from a file, so every argument after the verb is judged.
SCRATCHPAD_FILES_ANYWHERE = ("pytest", "py.test")
# The flags of a verb runner, after its verb, that take the next word as their value (`uv run --with x F`), so
# `scratchpad_verb_run` skips that word. A flag missing here is read as taking no value. Each entry costs a miss
# when wrong: a listed flag that takes none skips the script, and a missing one that takes one makes its value the
# judged word.
#   uv: guard_stream's table, which matches `uv run --help` (uv 0.11.32) entry for entry.
#   bun: `bun run --help` (bun 1.4.4), each `--flag=<val>` probed as `bun run FLAG a.js`; the ones that still ran
#     a.js (`--inspect`, `-c`, `--config`) take a value only after `=`. `--inspect-wait` and `--inspect-brk` wait
#     for a debugger, so the probe could not tell; they are left out, as `--inspect` is.
#   deno: deno is not installed here, so the list is short: the `deno run` flags that need a value in deno 2.
#     A flag with an optional value (`--env-file`, `-r`, `--allow-read`, `--watch`, `--inspect`) takes it only
#     after `=`, so it is left out.
#   npx: `tsx` and `ts-node` take node's flags (guard_env's runner table) and add their own. Inline code
#     (`-e`, `-p`) is left out: unlisted, the code is the judged word, which is no scratchpad file.
SCRATCHPAD_VERB_VALUE_FLAGS = {
    "uv": UV_VALUE_FLAGS,
    "bun": frozenset((
        "--elide-lines", "-F", "--filter", "--shell", "--watch-kill-signal", "-r", "--preload", "--require",
        "--import", "--cpu-prof-name", "--cpu-prof-dir", "--cpu-prof-interval", "--heap-prof-name",
        "--heap-prof-dir", "--heap-prof-interval", "--install", "--port", "--conditions", "--fetch-preconnect",
        "--max-http-header-size", "--dns-result-order", "--redirect-warnings", "--disable-warning", "--title",
        "--unhandled-rejections", "--console-depth", "--user-agent", "--cron-title", "--cron-period",
        "--main-fields", "--extension-order", "--tsconfig-override", "-d", "--define", "--drop", "--feature",
        "-l", "--loader", "--jsx-factory", "--jsx-fragment", "--jsx-import-source", "--jsx-runtime",
        "--env-file", "--cwd",
    )),
    "deno": frozenset(("-c", "--config", "--import-map", "--cert", "--location", "--seed", "-L", "--log-level",
                       "--ext")),
    "npx": frozenset(ENV_RUNNER_VALUE_FLAGS + ("--title", "--tsconfig", "-P", "--project", "-O",
                                               "--compiler-options", "--compiler", "-I", "--ignore", "--cwd",
                                               "--scope-dir")),
}


def scratchpad_files_start(name, args):
    """The index in `args` from which a plain argument may be a file the runner runs, else None: from the
    start for pytest, past the verb for `uv run`, `bun run`, `deno run` and `npx tsx`, past the module for
    `python -m pytest`. The caller judges every plain argument after it, except for a verb runner, where only
    the first one is the run (`scratchpad_script`)."""
    if name in SCRATCHPAD_FILES_ANYWHERE:
        return 0
    for at, arg in enumerate(args):
        if arg in WORKFLOW_RUNNER_VERBS.get(name, ()):
            return at + 1
        if arg == "-m" and args[at + 1:at + 2] and args[at + 1] in WORKFLOW_RUNNER_MODULES:
            return at + 2
    return None


def scratchpad_verb_run(name, args):
    """The index in `args` (the words after the verb of runner `name`) of the script word, the one file the
    runner runs, else None. A flag in the verb's table (`SCRATCHPAD_VERB_VALUE_FLAGS`) skips itself and its value
    (`uv run --with x F`, `uv run --env-file D python F`); every other flag skips only itself: a `--flag=value`, a
    glued `-p3.12`, a flag that takes none (`uv run -q F`, `deno run -A F`) and an unknown flag
    (`uv run --unknown-flag F` judges F). `--` ends the flags. The first plain word is the script word, and every
    word after it is an argument of the command that runs (`uv run -q mine.py D`, `uv run ruff check F`), so it
    is not judged. An unknown flag that takes a value, or a short cluster that ends in one (`-qp 3.12`), makes
    its value the script word: the real script is a miss."""
    takes = SCRATCHPAD_VERB_VALUE_FLAGS.get(name, frozenset())
    at = 0
    while at < len(args):
        arg = args[at]
        if arg == "--":
            at += 1
            break
        if not arg.startswith("-"):
            break
        at += 2 if arg in takes else 1
    return at if at < len(args) else None


# The shells whose `-n` (or `--noexec`) reads a script and runs none. `node --check` is the same for node.
SCRATCHPAD_SYNTAX_SHELLS = ("bash", "sh", "zsh", "dash", "ksh")


def scratchpad_syntax_only(name, args, at):
    """True when interpreter `name` with `args` only checks the syntax of its script and runs nothing: a shell
    with `-n` or `--noexec` among its own flags (a combined `-nv` too), or `node --check`. `at` is the script
    index `workflow_script_index` found, so a `-n` after the script is the script's own argument. Any `-c`,
    alone or in a cluster, anywhere in `args` is a command string that may run the file, so it is never a check.
    A value flag before the script (`node -r F --check G`) is a preload that runs, so it is no check either."""
    flags = args if at is None else args[:at]
    if "--" in flags:
        flags = flags[:flags.index("--")]
    if any(arg.startswith("-") and not arg.startswith("--") and "c" in arg for arg in args):
        return False
    if any(arg in WORKFLOW_VALUE_FLAGS for arg in flags):
        return False
    if name == "node":
        return "--check" in flags
    if name not in SCRATCHPAD_SYNTAX_SHELLS:
        return False
    return any(arg == "--noexec" or (arg.startswith("-") and not arg.startswith("--") and "n" in arg)
               for arg in flags)


def scratchpad_script(word, args):
    """([the files the command `word args` runs], the file it reads its script from stdin, whether it reads its
    script from stdin). A run is an interpreter or runner word (`SCRATCHPAD_RUNNER`) with the file as its first
    plain argument (past the flags and words `workflow_script_index` reads), or the file as the command word.
    A runner that takes files anywhere in its arguments (`scratchpad_files_start`) names each plain argument
    it has; a verb runner (`uv run`, `npx tsx`) names its script word (`scratchpad_verb_run`), the rest being
    arguments of the command it runs. A script word that is a runner (`uv run python F`) is read again for that
    command."""
    name = basename(word)
    if not SCRATCHPAD_RUNNER(name):
        word = re.sub(r"^(?:\$?\()+", "", word).rstrip(")`")   # a glued group mark is no part of the path
        return ([word] if "/" in word else []), "", False
    args, stdin = scratchpad_stdin(args)
    start = scratchpad_files_start(name, args)
    if start is not None:
        if name not in WORKFLOW_RUNNER_VERBS:
            return [arg for arg in args[start:] if not arg.startswith("-")], "", False
        at = scratchpad_verb_run(name, args[start:])
        if at is None:
            return [], "", False
        at += start
        # A wrapper as the script word hands on its command (`uv run timeout 60 python3 F`, `uv run env X=1 ...`).
        at += resolve_command(args[at:]) or 0
        files = [args[at]]
        if SCRATCHPAD_RUNNER(basename(args[at])):
            inner = scratchpad_script(args[at], args[at + 1:] + (["<", stdin] if stdin else []))
            files += inner[0] + ([inner[1]] if inner[1] else [])
        return files, "", False
    at = workflow_script_index(args, name)   # past the interpreter's flags and their values
    if scratchpad_syntax_only(name, args, at):
        return [], "", False
    # A lone `-` before the script position reads the script from stdin, so no scratchpad file runs.
    script = args[at] if at is not None and "-" not in args[:at] else ""
    if script and SCRATCHPAD_RUNNER(basename(script)) and name in WORKFLOW_RUNNER_VERBS:
        return scratchpad_script(script, args[at + 1:])
    reads = not script and not any(flag in args for flag in WORKFLOW_NO_PATH_FLAGS)
    return ([script] if script else []), (stdin if reads else ""), reads


def scratchpad_piped_files(segments, ends, number, cwd):
    """The files the stages of the pipeline ahead of segment `number` name: their words past the command word
    and past the flags, a `<` redirect's file too (`cat F | python3`, `tr a b < F | python3`)."""
    found, at = [], number - 1
    while at >= 0 and ends[at] == "|":
        tokens = segment_tokens(segments[at])
        index = resolve_command(tokens) if tokens else None
        if index is not None:
            base = dir_before_segment(segments, at, cwd, ends)
            for word in tokens[index + 1:]:
                word = word[1:] if word.startswith("<") and not word.startswith(("<<", "<(")) else word
                if word and not word.startswith(("-", "<", ">")):
                    found.append(shell_abs(word, base))
        at -= 1
    return found


def scratchpad_run_files(text: str, cwd: str, depth: int = 0):
    """The absolute path of each file a shell text runs, command by command: every command of each segment
    (`scratchpad_command_words`), the text a shell, `eval`, `ssh` or a wrapper hands on (`inner_commands`:
    `bash -c`, `stdbuf`), a `<` redirect that feeds an interpreter and a pipe that does. A `cd` ahead of the
    run names the folder a relative path is read from (`dir_before_segment`)."""
    ends = []
    segments = split_segments(text, ends)
    for number, segment in enumerate(segments):
        tokens = segment_tokens(segment)
        if not tokens:
            continue
        where = dir_before_segment(segments, number, cwd, ends)
        for word, args in scratchpad_command_words(tokens):
            scripts, stdin, reads = scratchpad_script(word, args)
            named = [shell_abs(file, where) for file in (scripts or ([stdin] if stdin else []))]
            if reads and not stdin and number and ends[number - 1] == "|":
                named = scratchpad_piped_files(segments, ends, number, cwd)
            yield from (full for full in named if full)
        if depth < SCRATCHPAD_NESTING:
            for inner in inner_commands(tokens):
                yield from scratchpad_run_files(inner, where or cwd, depth + 1)
            # A substitution in double quotes runs too (`out="$(python3 F)"`), but shlex keeps it as one token,
            # so `scratchpad_command_words` cannot read its command. `_substitutions` cuts each one out. A segment
            # with no substitution in double quotes is left to `scratchpad_command_words` alone.
            if '"' in segment and any(quote == '"' and (char == "`" or segment.startswith("$(", at))
                                      for at, char, quote in walk_quotes(segment)):
                for inner, _in_message in _substitutions(segment)[0][:-1]:
                    yield from scratchpad_run_files(inner, where or cwd, depth + 1)


def scratchpad_owner_hit(payload, tool: str, tool_input: dict, cwd: str) -> str:
    """Rule scratchpad-owner: the log detail when an agent's shell call runs a scratchpad file that another
    agent of the session wrote, else ''. Quoted text, comments and heredoc bodies hold no run: the text is the
    heredoc-stripped command with its variables read as `_shell_write_hit` reads them (`_resolve_vars`), and
    `scratchpad_run_files` lists the runs in it."""
    agent, session = scratchpad_agent(payload), session_id_of(payload)
    command = str(tool_input.get("command", "") or "") if tool in SHELL_TOOLS else ""
    if not agent or not session or (SCRATCHPAD_WORD not in command and SCRATCHPAD_WORD not in cwd):
        return ""
    for full in scratchpad_run_files(_resolve_vars(strip_heredoc_bodies(command)), cwd):
        if SCRATCHPAD_WORD not in full or not under_session_scratchpad(full, session):
            continue
        writer = scratchpad_writer_of(full, session)
        if writer and writer != agent:
            return "agent %s runs a scratchpad file agent %s wrote: %s" % (agent, writer, full)
    return ""
