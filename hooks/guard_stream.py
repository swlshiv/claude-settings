"""The guard's stream family: a stream that never ends, a waiter loop, a background server with no end
note, a waiter loop over a pattern and two ported shell traps.

guard.py is the only entry point, and it runs these checks in its fixed order.
Other files reach these names through `guard`.

Rule index:
  triage-bg-job        deny. A background shell call of the main loop of the session that holds lease/triage, a lone
                       `mail wait` aside. An agent's call, the terminal tool, a session with no lease and a lease that
                       cannot be read allow. (long-jobs-run-in-agents)
"""
import importlib
import json
import os
import re
import shlex
import sys

from guard_core import (
    ASSIGNMENT, DURATION, PATH_PREFIX, PLAYWRIGHT_PS_SHELLS, PosixScript, PowerShellScript, _absolute,
    _checkout_root_by_stat, _pwsh_script, _run_dir, _segment_cd_target, _skip_assignments_and_keywords,
    _wrapper_flags, backgrounding_amp, backgrounding_amp_spots, basename, bare_words, command_indexes, inline_script, inner_commands,
    is_powershell, plain_cmd_flag, redirect_width, refuse, resolve_command, git_calls, segment_dirs, segment_tokens, split_segments, walk_quotes,
    wrapped_commands, SCRIPT_INTERPRETER, THROUGH_RUNNERS, uv_run_start, INLINE_SCRIPT_SHELLS, _NAMED_OPTION,
)
from guard_env import _substitutions
from guard_paths import WORKFLOW_PYTEST_VALUE_FLAGS
from merge_options import MERGE_OPTIONS
from shared_names import MAKE_VALUE_FLAGS


# ------------------------------------------------------------------ a stream that never ends
#
# Guard rule live-stream. A follow flag turns `tail` or `Get-Content` into a command that never
# exits on its own, so it outlives the turn and the agent that started it. A `tail` at any bare
# (unquoted) word counts, so a runner no reader names still shows it (bare_words). Quoted text, a
# commit message or a search command's pattern never matches. A script inside one quoted word
# (`sh -c`, `ssh`, `docker exec` and the like) is read as a nested command (inner_commands).
#
# The short-flag test reads the WHOLE TOKEN for an `f` or an `F`, the same shape as
# `clean_deletes_files` and `push_is_forced` above, so `-fn 20` and `-nf` both match a combined
# flag. `-F` is `tail`'s own retry-on-rotate form of follow, so it counts too.
LIVE_STREAM_TAIL_TOOL = "tail"
LIVE_STREAM_GETCONTENT_TOOLS = ("get-content", "gc")


def _follow_hit(token: str, args) -> str:
    """The matched text when the command `token` with arguments `args` follows a stream, else ''."""
    tool = basename(token)
    for arg in args:
        if tool == LIVE_STREAM_TAIL_TOOL:
            if arg == "--follow" or arg.startswith("--follow="):
                return token + " " + arg
            if arg.startswith("-") and not arg.startswith("--") and ("f" in arg or "F" in arg):
                return token + " " + arg
        elif tool in LIVE_STREAM_GETCONTENT_TOOLS and arg.lower() == "-wait":
            return token + " " + arg
    return ""


def live_stream_hit(segment: str) -> str:
    """Return the matched text when one segment follows a stream and never ends, else ''.

    A segment shlex cannot parse is read word by word, every word as a command word, so an
    unmatched quote elsewhere in the line does not hide a follow."""
    tokens = segment_tokens(segment)
    if tokens is None:
        words = segment.split()
        return next((h for i, w in enumerate(words) if (h := _follow_hit(w, words[i + 1:]))), "")
    for start in command_indexes(tokens):
        hit = _follow_hit(tokens[start], tokens[start + 1:])
        if hit:
            return hit
    words, bare = bare_words(segment)
    hit = next((h for i in sorted(bare) if (h := _follow_hit(words[i], words[i + 1:]))), "")
    if hit:
        return hit
    return next((h for text in inner_commands(tokens) for part in split_segments(text)
                 if (h := live_stream_hit(part))), "")


WAIT_UNTIL_AHEAD = 25   # a foreground wait-until that lasts this many seconds or more is refused

# The wait-until remedy, said once for each reason that points at it. A foreground wait for a far time is refused,
# so every reason that names the helper also names the background.
WAIT_UNTIL_FAR_REFUSED = ("A foreground wait-until for a time %d seconds or more away is refused: "
                          "run it with run_in_background." % WAIT_UNTIL_AHEAD)
WAIT_UNTIL_REMEDY = "To wait until a clock time, use `~/.claude/bin/wait-until TIME [--timeout SECS]`. " + WAIT_UNTIL_FAR_REFUSED

LIVE_STREAM_REASON = (
    "this command follows a stream and never ends on its own, so it outlives the turn "
    "and the agent that started it. "
    "Remedy: run the command in the foreground with a timeout, or in the background and "
    "wait for its completion notice. To wait on a pid, use `~/.claude/bin/wait-pid PID [--timeout SECS]`. "
    + WAIT_UNTIL_REMEDY
)


# A COMMAND THAT NARRATES WHILE IT WAITS, piped into `tail` or `head`. The merge tool waits minutes for
# a claim commit's checks and prints a line a minute. A pipe block-buffers that heartbeat and the
# filter keeps one end of it, so a working wait reads as a hang. The roster is NAMED, one entry per
# incident, because "does this command narrate for minutes" cannot be resolved from the system, and
# refusing every `| tail` is the cry-wolf guard (docs/decisions/guard-that-cries-wolf-is-spent.md). A `tee`
# with nothing after it keeps every byte and is not refused; a `tee` followed by `tail` or `head` is
# refused, since the filter still cuts what the agent reads. Only `--confirm` reaches the wait: a bare
# `merge <pr>` is a preview that returns in seconds, so piping it is allowed.
NARRATING_COMMANDS = ("merge", "merge.cmd")
NARRATING_SCRIPT_TAILS = ("merge/merge.py", "merge/launch.py")
TRUNCATING_FILTERS = ("tail", "head")
# The lone writer stage the check rule lets through: `tee`, `tee.exe`, `Tee-Object` and `Out-File`. No filter
# cuts what it keeps. `tee` and `Tee-Object -FilePath` print the whole stream and write it to a file the agent
# reads back. `Tee-Object -Variable` writes no file but prints the stream in full. `Out-File` prints nothing, so
# its file is the only copy of the stream, as with `> file`.
# Compared on the word `basename` gives, with `.exe` stripped as in `_roster_word`.
FILE_WRITER_STAGES = ("tee", "tee-object", "out-file")


def narrating_stage(segment: str) -> str:
    """The command word when one segment is a long, narrating `--confirm` run, else ''."""
    tokens = segment_tokens(segment)
    if not tokens or "--confirm" not in tokens:
        return ""
    index = resolve_command(tokens)
    if index is None:
        return ""
    return _roster_word(tokens, index)


# The interpreter flags that take the next word as their value, so `python -W ignore run.py` skips `ignore`.
INTERPRETER_VALUE_FLAGS = ("-W", "-X")
def _skip_redirects(tokens, at: int) -> int:
    """The index of the first word from `at` on that is no redirect word. A redirect before the command
    (`2>/dev/null python3 lint/x.py`) is stripped by the shell, so the command is the word after it."""
    while at < len(tokens) and (width := redirect_width(tokens, at)):
        at += width
    return at


def _flag_module(tokens, at: int):
    """What the interpreter flag at `at` (`-m`, `-Im`, `-Wignore`, `-uc`) does with the rest of the word.
    Returns (module, next_at): module is the `-m` operand, `""` for `-c` (code, no script), None for a
    flag that names neither. A value flag (-W, -X) takes the rest of its word, else the next word."""
    flag = tokens[at]
    if flag.startswith("--"):
        return None, at + 1
    for pos, char in enumerate(flag[1:], 1):
        rest = flag[pos + 1:]
        if char == "c":
            return "", at + 1
        if char == "m":
            if rest:
                return rest, at + 1
            return (tokens[at + 1] if at + 1 < len(tokens) else ""), at + 2
        if "-" + char in INTERPRETER_VALUE_FLAGS:
            return None, at + (1 if rest else 2)
    return None, at + 1


def _script_operand(tokens, index: int) -> str:
    """The script an interpreter at `index` runs: its first word that is no flag and no redirect. A
    `-m <module>` runs the module's file, so `-m lint.ste_lint` reads as `lint/ste_lint.py` and the
    roster and lint tails judge it as they judge the path. '' for `-c <code>`, which runs no script."""
    at = index + 1
    while at < len(tokens):
        width = redirect_width(tokens, at)
        if width:
            at += width
        elif basename(tokens[index]) in INLINE_SCRIPT_SHELLS and _NAMED_OPTION.fullmatch(tokens[at]):
            at += 2   # `bash -euo pipefail x.sh`: the word after is an option's name
        elif tokens[at].startswith("-"):
            module, at = _flag_module(tokens, at)
            if module is not None:
                return module.replace(".", "/") + ".py" if module else ""
        else:
            return _whole_word(tokens, at)
    return ""


def _script_run(tokens, index: int) -> str:
    """The script the command at `index` runs, else ''. An interpreter runs its script operand
    (`_script_operand`). A `.py` command word is the script itself, which is how `uv run lint/x.py` runs
    it. The one reader of both spellings, for `_roster_word`, `check_stage` and `lint_stage`."""
    word = basename(tokens[index])
    script = _script_operand(tokens, index) if SCRIPT_INTERPRETER.match(word.removesuffix(".exe")) else ""
    if not script and word.endswith(".py"):
        script = tokens[index]
    return script


def _whole_word(tokens, at: int) -> str:
    """The word at `at`, joined across the tokens an unquoted substitution split. A `$(` or a backtick
    opens a substitution that reads as several tokens, so the word reads on to the token that closes it
    and the roster tail is judged on the joined word. A quoted substitution is one token and joins nothing."""
    word = tokens[at]
    depth = word.count("$(") - word.count(")")
    ticks = word.count("`") % 2
    while (depth > 0 or ticks) and at + 1 < len(tokens):
        at += 1
        word += " " + tokens[at]
        depth += tokens[at].count("$(") - tokens[at].count(")")
        ticks = (ticks + tokens[at].count("`")) % 2
    return word


def _roster_word(tokens, index: int, interpreter_only: bool = False, launcher_script: bool = False) -> str:
    """The roster spelling the command at `index` runs (`merge`, `merge.cmd`, or a script run through
    a runner, `python merge.py`), else ''. The one reader of NARRATING_COMMANDS and
    NARRATING_SCRIPT_TAILS. A word carrying a script path counts, so `python3.11` and `uv run python`
    both match. `interpreter_only` keeps the word to a command that runs a script (`_script_run`) and the
    path to that script: the check rule needs it, so `grep -n x merge/merge.py` and
    `python3 -m pytest -k merge/merge.py` are no run of the script. `launcher_script` also counts the launcher
    run as a script (`python3 bin/merge`)."""
    word = basename(tokens[index])
    if word in NARRATING_COMMANDS:
        return word
    if interpreter_only:
        script = _script_run(tokens, index)
        if script.replace("\\", "/").endswith(NARRATING_SCRIPT_TAILS):
            return word if script == tokens[index] else word + " " + basename(script)
        if launcher_script and basename(script) in NARRATING_COMMANDS:
            return word + " " + basename(script)
        return ""
    for token in tokens[index:]:
        if token.replace("\\", "/").endswith(NARRATING_SCRIPT_TAILS):
            return word + " " + basename(token)
    return ""


def narrated_tail_hit(stripped: str) -> str:
    """Return the matched text when a narrating stage reaches `tail`/`head`, directly or through a
    `tee` or other filters. Same pipeline walk as `check_tail_hit`, one stage reader apart."""
    flags = []
    pipelines = _pipelines(stripped, flags)
    for stages, list_amp in zip(pipelines, flags):
        hit = _pipeline_hit(stages, False, lambda segment, _background: narrating_stage(segment), list_amp=list_amp)
        if hit:
            return hit
    return ""


NARRATED_TAIL_REASON = (
    "this command waits for minutes and prints a line as it goes, and a pipe into a filter "
    "that keeps one end of the stream hides that line until the end, so a working wait looks "
    "like a hang. "
    "Remedy: run the command through `verdict <cmd>`, or with nothing after it, or through a "
    "`tee` with nothing after it, and read its output as it arrives, or redirect to a file you "
    "read back afterwards."
)


# A CHECK piped into any filter but a lone `tee`, `tee.exe`, `Tee-Object` or `Out-File` (decision
# background-check-through-verdict). A filter
# after the run can cut or hide the verdict line, the one useful line, so it can be lost or never read. `verdict <cmd>` keeps the whole log and prints the
# verdict itself. Only named checks count, one entry per incident, because refusing every `| tail` is the
# cry-wolf guard (docs/decisions/guard-that-cries-wolf-is-spent.md). The merge tool's verdict calls
# (`--lane-lint`, `--review-record`, `--release-check`) follow the same pipe rule in the foreground and in the background:
# a plain call passes, a lone `tee` passes, a pipe into any other filter is refused. They count as `merge`,
# `merge.cmd`, or `merge/merge.py` or `merge/launch.py` run by `python`, a `python3.N`, `pythonw` or
# `py`, behind a wrapper or `uv run`. A call through `verdict` is verdict-pipe's, never read here.
# `merge --confirm` is narrated_tail_hit's, so it is left out here and never refused twice.
# `ci-job` is refused in the background only, and a trailing `&` is the background.
CHECK_COMMANDS = ("ci-job", "ci-job.cmd")
CHECK_FLAGS = ("--lane-lint", "--review-record", "--release-check")
CHECK_SCRIPT_TAIL = "bin/ci-job"
def _skip_uv_run(tokens, index: int) -> int:
    """The index of the command `uv [flags] run [flags] ...` starts, read through `resolve_command`
    again, else `index`. `uv` is no entry of COMMAND_WRAPPERS: adding it would move every rule that
    reads the command word. `wrapped_commands` reads its command too."""
    index = _skip_redirects(tokens, index)
    while index < len(tokens) and basename(tokens[index]) == "uv":
        start = uv_run_start(tokens, index)
        if start is None:
            break
        at = resolve_command(tokens[start:])
        if at is None:
            break
        index = _skip_redirects(tokens, start + at)
    return index


def _merge_flag(tokens, flag: str) -> bool:
    """True when a token is the merge tool's option `flag`, or a prefix that names it alone. The merge parser sets
    allow_abbrev off, so a prefix runs no check (`--lane` is an error, not `--lane-lint`). The guard still reads a
    unique prefix as the flag: a tail after it is refused, which costs nothing, because the command fails anyway.
    A prefix that matches two or more options is no flag (`--l`). The option names are MERGE_OPTIONS, the list
    the merge parser is checked against. `--name=value` is split at the first `=`, so `--lane=7` reads as `--lane 7`.
    `check_timeout_hit` takes the exact token only."""
    for token in tokens:
        if token.startswith("--"):
            token = token.split("=", 1)[0]
        if len(token) > 2 and token.startswith("--") and token not in MERGE_OPTIONS:
            named = [name for name in MERGE_OPTIONS if name.startswith(token)]
            if named == [flag]:
                return True
        elif token == flag:
            return True
    return False


def _skip_setsid(tokens, index: int) -> int:
    """The index of the command `setsid [flags] cmd ...` starts, read through `resolve_command` again, else `index`.
    `setsid` is no entry of COMMAND_WRAPPERS, for the same reason `uv` is none (`_skip_uv_run`). Its flags
    (`-c`, `-f`, `-w`) take no value."""
    while index < len(tokens) and basename(tokens[index]) == "setsid":
        start = index + 1
        while start < len(tokens) and tokens[start].startswith("-"):
            start += 1
        at = resolve_command(tokens[start:])
        if at is None:
            break
        index = start + at
    return index


def check_stage(segment: str, background: bool, launcher_script: bool = False) -> str:
    """The command word when one segment runs a named check, else ''. `ci-job` counts
    only in the background, which a trailing `&` makes it (the caller passes that in `background`).
    `launcher_script` also reads `python3 bin/merge` as a run of `merge`: only the lint-start
    reader asks, so check-timeout and the tail rule keep their own reading of that spelling. It also reads through
    `setsid`, which they do not."""
    tokens = segment_tokens(segment)
    if not tokens:
        return ""
    index = resolve_command(tokens)
    if index is None:
        return ""
    index = _skip_uv_run(tokens, _skip_setsid(tokens, index) if launcher_script else index)
    if index >= len(tokens):   # a redirect-only segment (`> out.txt`) leaves no command word
        return ""
    if basename(tokens[index]) in CHECK_COMMANDS:
        return basename(tokens[index]) if background else ""
    if _script_run(tokens, index).replace("\\", "/").endswith(CHECK_SCRIPT_TAIL):
        return CHECK_COMMANDS[0] if background else ""
    if "--confirm" in tokens or not any(_merge_flag(tokens, flag) for flag in CHECK_FLAGS):
        return ""
    return _roster_word(tokens, index, interpreter_only=True, launcher_script=launcher_script)


LINT_SCRIPT = re.compile(r"(?:^|/)lint/[^/]+\.py$")


CD_COMMANDS = ("cd", "pushd", "chdir", "set-location", "sl")


def _enters_lint_dir(segment: str, in_lint: bool) -> bool:
    """Whether the working directory is `lint/` after `segment`, given `in_lint` before it. A `cd` to a
    path that ends in `lint` enters it; a `cd` anywhere else leaves it; any other segment keeps it."""
    tokens = segment_tokens(segment)
    index = resolve_command(tokens) if tokens else None
    if index is None or basename(tokens[index]).lower() not in CD_COMMANDS:
        return in_lint
    targets = [word for word in tokens[index + 1:] if not word.startswith("-")]
    path = targets[0].replace("\\", "/").rstrip("/") if targets else ""
    return basename(path) == "lint"


LINT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lint")


def _is_lint_file(name: str, folder=None) -> bool:
    """Whether `name` is a file in the lint folder the call has entered. `folder` is that folder, read
    from the call's own cwd and its `cd`. A copy install has no lint/ beside its guard, and another repo
    has its own lint scripts. So the guard's own folder is wrong for both. LINT_DIR, the lint/ of the
    checkout this guard runs from, is read only when `folder` is None: the cwd is unknown, or a `cd`
    went to a folder that does not exist. No list of lint scripts exists (LINT_SCRIPT is a path
    pattern), so the folder is the one home. Under `cd lint`, a bare name that is no file there
    (`-m pytest` reads as `pytest.py`) runs no lint script."""
    return os.path.isfile(os.path.join(folder or LINT_DIR, name))


def lint_stage(segment: str, background: bool, in_lint: bool = False, folder=None) -> str:
    """`lint` when one segment runs a script under `lint/`, through an interpreter, as `-m lint.<name>`,
    or as the `.py` command word (`uv run lint/x.py`), else ''. With `in_lint` (an earlier `cd lint` in
    the same command), a script named by its basename is under `lint/` too (`./ste_lint.py`) when it is
    a file in `folder`, the folder the segment runs in (see _is_lint_file). The `background` argument
    keeps the signature of check_stage, the other stage reader."""
    tokens = segment_tokens(segment)
    index = resolve_command(tokens) if tokens else None
    if index is None:
        return ""
    index = _skip_uv_run(tokens, index)
    if index >= len(tokens):   # a redirect-only segment (`> out.txt`) leaves no command word
        return ""
    script = _script_run(tokens, index).replace("\\", "/").lstrip("(")   # `(./x.py` opens a subshell
    if in_lint and script and "/" not in script.removeprefix("./") and _is_lint_file(
            script.removeprefix("./"), folder):
        script = "lint/" + script.removeprefix("./")
    if LINT_SCRIPT.search(script):
        return "lint"
    return ""


SUBSTITUTION_SLOT = re.compile(r"(?<![\w.-])x(?![\w.-])|`x`")


def _flat(pipelines):
    """The segments of `pipelines` in order, and the `ends` that segment_dirs reads. Only a pipe
    end matters to it here (a pipe part's `cd` moves nothing), so each pipeline ends in `;`."""
    segments, ends = [], []
    for stages in pipelines:
        for place, segment in enumerate(stages):
            segments.append(segment)
            ends.append("|" if place < len(stages) - 1 else ";")
    return segments, ends


def _inherited_in_lint(pipelines, cwd: str = ""):
    """Whether a command substitution inside the outer text `pipelines` runs with `lint/` as its working
    directory, and the folder it runs in (None when unknown). `_substitutions` leaves each substitution's
    place in the outer text as `x`, so a segment holding that slot, reached after a `cd lint`, hands
    `lint/` to every substitution. Which slot a text fills is not tracked, so one slot after `cd lint`
    counts for all (the reading that refuses more)."""
    segments, ends = _flat(pipelines)
    in_lint = False
    for segment, folder in zip(segments, segment_dirs(segments, cwd, ends)):
        if in_lint and SUBSTITUTION_SLOT.search(segment):
            return True, folder
        in_lint = _enters_lint_dir(segment, in_lint)
    return False, None


def _ends_in_ampersand(stages, first: int) -> bool:
    """Whether the pipeline is backgrounded by a `&` in the stage at `first` or a later one, spaced
    or glued to the last word (`backgrounding_amp`, the one reader detached-launch shares)."""
    for segment in stages[first:]:
        tokens = segment_tokens(segment)
        if tokens and backgrounding_amp(segment, tokens):
            return True
    return False


def _list_ends_in_ampersand(segments, ends, after: int) -> bool:
    """Whether the `&&` or `||` list that a pipeline closes, which goes on from segment `after`, is
    ended by a job `&`: `ci-job x | tail && echo done & echo $!` backgrounds the whole list. The
    list runs on through `|`, `&&` and `||` and stops at `;` or a newline, or at the first `&`."""
    for segment, end in zip(segments[after:], ends[after:]):
        tokens = segment_tokens(segment)
        if tokens and backgrounding_amp(segment, tokens):
            return True
        if end not in ("|", "&&", "||"):
            return False
    return False


LINT_NEST_DEPTH = 4   # `bash -c` or `( ... )` inside another is followed this far; a deeper lint is read as no start
GROUP_MARK = "\x01"  # stands for one `( ... )` group in the text around it; the call's own text never holds it


def _subshell_groups(text: str):
    """(outer, inners): `text` with each top-level `( ... )` subshell group cut out and replaced by a word
    `\x01N\x01`, and the N-th group's inner text. A `$(`, `<(` or `>(` is no group, and a paren in quotes, escaped
    or in a comment is text, so the scan reads the call as walk_quotes does. A `(` never closed leaves the text as it is."""
    outer, inners, stack = [], [], []
    copied = start = skip = 0
    for at, char, quote in walk_quotes(text):
        if at < skip or quote:
            continue
        if char == "#" and (at == 0 or text[at - 1] in " \t\n;|&("):
            end = text.find("\n", at)
            skip = len(text) if end < 0 else end
        elif char == "(":
            kind = "other" if at and text[at - 1] in "$<>" else "group"
            if not stack and kind == "group":
                outer.append(text[copied:at])
                start = at + 1
            stack.append(kind)
        elif char == ")" and stack:
            if stack.pop() == "group" and not stack:
                outer.append(" %s%d%s " % (GROUP_MARK, len(inners), GROUP_MARK))
                inners.append(text[start:at])
                copied = at + 1
    if stack:   # an unclosed group: nothing was cut
        return text, []
    outer.append(text[copied:])
    kind = type(text) if isinstance(text, (PosixScript, PowerShellScript)) else str
    return kind("".join(outer)), [kind(inner) for inner in inners]


def _background_split(segment: str):
    """One segment cut at each unquoted `&` that sends the command before it to the background. A `&&`, `&>`, `>&`,
    `<&`, a `|&` at the start of a segment and a quoted or escaped `&` cut nothing."""
    parts, last = [], 0
    for at, char, quote in walk_quotes(segment):
        if char != "&" or quote or segment[at + 1:at + 2] in (">", "&") or segment[at - 1:at] in ("&", ">", "<"):
            continue
        if not segment[:at].strip():
            continue
        parts.append(segment[last:at])
        last = at + 1
    parts.append(segment[last:])
    return parts


def _lint_stage(part: str) -> str:
    """The matched text when one command part names a lint start, `merge --lane-lint` or `ci-job --lint`, else ''."""
    word = check_stage(part, True, launcher_script=True)
    if not word:
        return ""
    flag = "--lint" if word in CHECK_COMMANDS else "--lane-lint"
    return word + " " + flag if flag in (segment_tokens(part) or ()) else ""


def _lint_start_in(text: str, background: bool, depth: int) -> str:
    """The lint start in `text`, read list by list. A list is the commands joined by `&&`, `||` and `|`, and it ends at
    `;`, a newline or a `&`. Only a list a `&` ends, or any list when the call itself runs in the background, starts a
    background lint. A `( ... )` group and the script a `bash -c` or `sh -c` hands on are read the same way, in the
    background state of the list that holds them."""
    if depth > LINT_NEST_DEPTH:
        return ""
    powershell = is_powershell(text)   # `&` there is the call operator and `( )` an expression: no cut
    outer, inners = (text, []) if powershell else _subshell_groups(text)
    ends = []
    pieces = []
    for segment, end in zip(split_segments(outer, ends), ends):
        parts = [segment] if powershell else _background_split(segment)
        pieces += [(part, "&" if n < len(parts) - 1 else end) for n, part in enumerate(parts)]
    group = []
    for part, end in pieces:
        group.append(part)
        if end in ("&&", "||", "|"):
            continue
        listed_background = background or end == "&"
        for member in group:
            if listed_background:
                hit = _lint_stage(member)
                if hit:
                    return hit
            for number in (int(n) for n in _group_numbers(member)):
                hit = _lint_start_in(inners[number], listed_background, depth + 1)
                if hit:
                    return hit
            tokens = segment_tokens(member)
            for script in inner_commands(tokens) if tokens else ():
                hit = _lint_start_in(script, listed_background, depth + 1)
                if hit:
                    return hit
        group = []
    return ""


def _group_numbers(member: str):
    """The numbers of the group marks a part holds, in order."""
    return [word[1:-1] for word in member.split() if len(word) > 2 and word[0] == word[-1] == GROUP_MARK
            and word[1:-1].isdigit()]


def lint_start_hit(stripped: str, background: bool = True) -> str:
    """The matched text when a call starts a lint in the background: `merge --lane-lint` or `ci-job --lint`, in any
    segment, else ''. A bare `ci-job` with no --lint is no lint start, and a foreground lint with no `&` is none.
    `background` is true when the call runs in the background; a trailing `&`, a `( ... )` group or a `bash -c`
    script is read for its own background state (`_lint_start_in`)."""
    return _lint_start_in(stripped.replace(GROUP_MARK, " "), background, 0)


def _pipeline_hit(stages, background: bool, stage_of=check_stage, any_filter: bool = False,
                  any_later: bool = False, list_amp: bool = False) -> str:
    """The matched text when a stage that `stage_of(segment, backgrounded)` names, in one pipeline's
    stages, reaches `tail`/`head`. A `tee` between them does not end the reach, since the filter after it
    still cuts what the agent reads. A `tee` with no `tail` or `head` after it is not a hit. The one walk
    for the narrated rule and the check rule. `backgrounded` is the call's `background`, or a lone `&` word
    in this stage or a later one, or a job `&` that ends the `&&` or `||` list this pipeline closes
    (`list_amp`). `any_filter` (the check rule, decision `background-check-through-verdict`)
    widens the reach to every later stage but a file writer (`tee`, `tee.exe`, `Tee-Object`, `Out-File`),
    since `sed -n`, `grep -m1` and `awk` cut what the agent reads as `tail` does. With `any_later`, any
    later command counts: a pipeline's exit is its last stage's, so `grep`, `tee` and `wc` mask the
    exit of the stage before them as `tail` does (the lint-then-commit gate reads the exit, not the cut)."""
    for first, segment in enumerate(stages):
        stage = stage_of(segment, background or list_amp or _ends_in_ampersand(stages, first))
        if not stage:
            continue
        for later in stages[first + 1:]:
            tokens = segment_tokens(later)
            at = resolve_command(tokens) if tokens else None
            if at is None:
                continue
            at = _skip_redirects(tokens, at)
            if at >= len(tokens):
                continue
            word = basename(tokens[at])
            if any_later or ((word.removesuffix(".exe") not in FILE_WRITER_STAGES) if any_filter
                             else (word in TRUNCATING_FILTERS)):
                return stage + " | " + word
    return ""


def _commits_or_pushes(segment: str) -> bool:
    """True when one segment runs a commit or a push, read by the one reader of git calls."""
    return any(verb in ("commit", "push") for verb, _args in git_calls(segment))


def _pipelines(text: str, list_amps=None):
    """One command text as its pipelines, each a list of stage segments. A pipeline ends at any
    separator other than `|`. With `list_amps` (a list), it gets one flag per pipeline: whether the `&&`
    or `||` list that pipeline closes is ended by a job `&` (`_list_ends_in_ampersand`)."""
    ends = []
    segments = split_segments(text, ends)
    pipelines = []
    stages = []
    for number, (segment, end) in enumerate(zip(segments, ends)):
        stages.append(segment)
        if end != "|":
            pipelines.append(stages)
            if list_amps is not None:
                list_amps.append(end in ("&&", "||") and _list_ends_in_ampersand(segments, ends, number + 1))
            stages = []
    pipelines.append(stages)
    if list_amps is not None:
        list_amps.append(False)
    return pipelines


def check_tail_hit(stripped: str, background: bool, cwd: str = "") -> str:
    """The matched text when a call pipes a named check into any filter but a lone `tee`, `tee.exe`,
    `Tee-Object` or `Out-File`, directly or through other filters. Each command substitution is its own
    text, read through the one reader in guard_env as `verdict_pipe_hit` reads it, so a pipe inside `$(...)` counts. A lint script piped into any later
    command counts only when a later segment of the call runs a commit or a push: the pipeline's exit is
    the last stage's, so a red lint hides, and the commit or push runs on it (incident, lane
    windows-tests-for-touched-files). Order across texts is not tracked: a lint inside a substitution
    counts when any other text of the call runs a commit or a push, and so does an outer lint when a
    substitution after it runs one (`lint | tail -2 && out=$(git commit ...)`). Under `cd lint`, a bare
    script name is looked up in the folder its pipeline runs in. That folder is read from `cwd`, the
    call's own, and each `cd` before it. A pipe part's `cd` moves nothing, so all stages of a pipeline
    share the folder of its first stage. With no cwd, the guard's own lint/ is read (see _is_lint_file)."""
    texts, too_deep = _substitutions(stripped, powershell=is_powershell(stripped))
    if too_deep:   # the env layer refuses a nest this deep; read the command as it stands
        texts = [(stripped, False)]
    amps = [[] for _ in texts]
    texts = [_pipelines(text, flags) for (text, _in_message), flags in zip(texts, amps)]
    for pipelines, flags in zip(texts, amps):
        for stages, list_amp in zip(pipelines, flags):
            hit = _pipeline_hit(stages, background, any_filter=True, list_amp=list_amp)
            if hit:
                return hit
    inherited, slot_folder = _inherited_in_lint(texts[-1], cwd) if len(texts) > 1 else (False, None)
    for number, pipelines in enumerate(texts):
        inner = number < len(texts) - 1
        in_lint = inherited and inner
        segments, ends = _flat(pipelines)
        folders = list(segment_dirs(segments, slot_folder if inner else cwd, ends))
        first = 0
        for at, stages in enumerate(pipelines):
            folder = folders[first] if stages else None
            first += len(stages)
            hit = _pipeline_hit(stages, background,
                                lambda segment, bg: lint_stage(segment, bg, in_lint, folder), any_later=True)
            for segment in stages:
                in_lint = _enters_lint_dir(segment, in_lint)
            if not hit:
                continue
            others = texts[:number] + texts[number + 1:]
            after = list(pipelines[at + 1:]) + [stages for text in others for stages in text]
            if any(_commits_or_pushes(segment) for later in after for segment in later):
                return hit + " then a commit or push"
    return ""


CHECK_TAIL_REASON = (
    "this check's output goes into a filter after the run, and the filter can cut or hide the "
    "verdict line "
    "(decision background-check-through-verdict). "
    "Remedy: run the check through verdict, as `verdict <cmd>` with nothing after it. It keeps the "
    "full log and prints the verdict itself. "
    "Start a lane lint in the background with no time limit: the merge tool sets none, and any limit "
    "you give ends it before the verdict (rule check-timeout)."
)


# A LANE LINT'S TIME LIMIT (rule check-timeout). `merge --lane-lint` waits for its pushed head and then runs ci-job, and the
# merge tool sets no time limit of its own (decision hang-stop: bin/verdict ends a step only when it goes silent). A call
# whose `timeout` is set ends the run at that limit, before the verdict, at any value, so a lane lint that sets one is refused,
# in the foreground and in the background. A call that sets no `timeout` is not judged. The rule reads no bound and loads no
# merge tool.


def check_timeout_hit(stripped: str, timeout_ms=None) -> str:
    """The matched text when a call runs `merge --lane-lint` with a time limit set, else ''.
    A call that sets no limit is not judged; one that sets any limit is refused, in the foreground or the background.
    `timeout_ms` is the `timeout` of the call, None when unset."""
    hit = ""
    for segment in split_segments(stripped):
        word = check_stage(segment, False)  # False: ci-job is no lane lint
        tokens = segment_tokens(segment) if word else None
        if word and tokens and "--lane-lint" in tokens:
            hit = word + " --lane-lint"
            break
    if not hit or isinstance(timeout_ms, bool) or not isinstance(timeout_ms, (int, float)):
        return ""
    return hit


CHECK_TIMEOUT_REASON = (
    "a lane lint that sets a time limit ends at that limit, before it prints a verdict: the merge tool sets none, "
    "and ~/.claude/bin/verdict stops a step only when it goes silent "
    "(decision hang-stop, decision background-check-through-verdict). "
    "Remedy: start it in the background, as `verdict <cmd>`, with no time limit. "
    "Read the verdict when the run ends."
)


# A FULL LOCAL CHECK (rule agent-full-lint, decision lanes-run-no-full-ci-job), judged on every shell call, the session's and an agent's. These
# spellings run every ready check, a whole CI job or the whole mutation test: `cheap-lints` with no `--diff`, `merge <N> --fast-checks`, a
# `ci-job` run with no step or plan, and `mutate_guard.py` with no argument and no narrowing. This reader names the spelling, one segment at a
# time through the same stage readers the check rule uses, so quoted text, a heredoc body and a comment name a command and run none.
CHEAP_LINTS_WORDS = ("cheap-lints", "cheap-lints.cmd")
CI_JOB_NO_RUN = ("--plan", "-h", "--help")   # the words with which `ci-job` runs nothing
MUTATION_SCRIPT = "mutate_guard.py"
MUTATION_NARROWING = re.compile(r"(?:MUTATE_ONLY|MUTATE_SINCE)=.")   # the env words that run less than every mutant; MUTATE_SHARD is a slice
# The words that start the command a wrapper script runs: `python3 wrap.py python3 hooks/test_guard.py`.
WRAPPED_INTERPRETER = re.compile(r"(?:python[\d.]*|py|bash|sh|node|pytest)(?:\.exe)?")
ENV_WORD = re.compile(r"[A-Za-z_]\w*=")


def _unwrap_runner(tokens, index: int):
    """(tokens, index) of the command a THROUGH_RUNNERS word at `index` runs after its first `--`, read through `resolve_command` and `_skip_uv_run` like a
    command at the start of a segment, and again for a runner inside a runner. (tokens, index) unchanged when the word is none of them or has no `--`;
    an index past the last token when nothing follows the `--`, which each caller reads as no command."""
    while index < len(tokens) and basename(tokens[index]).removesuffix(".exe") in THROUGH_RUNNERS and "--" in tokens[index:]:
        tokens = tokens[tokens.index("--", index) + 1:]
        index = resolve_command(tokens) if tokens else None
        index = _skip_uv_run(tokens, index) if index is not None else len(tokens)
    return tokens, index


def _judged_commands(tokens, index: int):
    """(tokens, index) of each command the full-check stages judge in one segment: the command itself, read through a THROUGH_RUNNERS word
    (`_unwrap_runner`), then the command a wrapper script runs, from the first interpreter word after the script that a word follows. The env
    words before a runner or a wrapper stay in front of each, so they still narrow the run behind it."""
    lead = [token for token in tokens[:index] if ENV_WORD.match(token)]
    inner, at = _unwrap_runner(tokens, index)
    if inner is not tokens:   # a runner was read through: the env words of the command before it lead, then its own
        tokens, index = lead + inner, len(lead) + at
    if index >= len(tokens):
        return
    yield tokens, index
    word = basename(tokens[index])
    interpreter = word.removesuffix(".exe")
    start = index + 1
    if SCRIPT_INTERPRETER.match(interpreter) or SHELL_INTERPRETER.match(interpreter) or interpreter in ("node", "nodejs"):
        start += 1   # the word after the interpreter is the script, or its flag
    elif not word.endswith((".py", ".sh")):
        return
    lead = [token for token in tokens[:index] if ENV_WORD.match(token)]
    for at in range(start, len(tokens) - 1):
        if WRAPPED_INTERPRETER.fullmatch(basename(tokens[at])):
            yield lead + tokens[at:], len(lead)
            return


def _full_lint_stage(segment: str, exported: bool = False) -> str:
    """The command word when one segment runs a full local check, else ''. `cheap-lints --diff <base>`, `ci-job --step ...`, `ci-job --plan` and a
    narrowed mutation run are no hit: `--diff` runs the ready rows minus merge.readyDiffSkip and never waits for the CPU, and a step is one
    check. `exported` is True when an earlier segment exported a narrowing."""
    tokens = segment_tokens(segment)
    index = resolve_command(tokens) if tokens else None
    if index is None:
        return ""
    index = _skip_uv_run(tokens, index)
    if index >= len(tokens):
        return ""
    spots = backgrounding_amp_spots(segment, tokens, index)
    if spots:   # the words after a job's `&` belong to another command
        tokens = spots[0][2]
    for judged, at in _judged_commands(tokens, index):
        hit = _full_lint_command(judged, at, exported)
        if hit:
            return hit
    return ""


def _full_lint_command(tokens, index: int, exported: bool) -> str:
    """`_full_lint_stage`'s answer for the one command at `index`."""
    rest = tokens[index + 1:]
    word, script = basename(tokens[index]), _script_run(tokens, index)
    if word in CHEAP_LINTS_WORDS or basename(script) in CHEAP_LINTS_WORDS:
        return "" if any(t == "--diff" or t.startswith("--diff=") for t in rest) else "cheap-lints"
    if word in CHECK_COMMANDS or script.replace("\\", "/").endswith(CHECK_SCRIPT_TAIL):
        narrowed = any(t in CI_JOB_NO_RUN or t == "--step" or t.startswith("--step=") for t in rest)
        return "" if narrowed else "ci-job"
    if basename(script.replace("\\", "/")) == MUTATION_SCRIPT:
        at = next((at for at in range(index, len(tokens)) if basename(tokens[at].replace("\\", "/")) == MUTATION_SCRIPT), index)
        cursor = at + 1
        while cursor < len(tokens) and redirect_width(tokens, cursor):
            cursor += redirect_width(tokens, cursor)
        if cursor < len(tokens) or exported or any(MUTATION_NARROWING.match(t) for t in tokens[:at]):
            return ""   # an argument names a mode, or prints the usage: mutate_guard starts the whole test on none
        return "mutate_guard"
    if _roster_word(tokens, index, interpreter_only=True, launcher_script=True) and _merge_flag(rest, "--fast-checks"):
        return "merge"
    return ""


# A WHOLE-FILE RUN OF A HEAVY OR LONG SUITE (rule agent-full-lint, decision lanes-run-no-full-ci-job). The suites the batch's CI shards run are named by
# HEAVY in .github/scripts/touched-tests.py, read from there and never copied (rule building-allow-list-is-the-constant). A LONG suite is a file
# the table beside the selector lists (SUITE_SECONDS_TAIL), and it is judged by its row there. The selector's header says what a draft run runs.
# No number in code decides the set: the table's list does, since no outsider imposes a bound here (decision outsider-fixed-numbers). A run is narrowed by what its
# own segment names: the suite behind GUARD_SUITE by an env word, or by an `export` or PowerShell `$env:` assignment in an earlier segment of
# the same command; any other suite by a test name or `--list` after the file. A script named bare is the file in the folder its segment runs
# in. A glob member (the section files under tests/guard) names files that cannot run alone, so it is judged by no one.
HEAVY_SELECTOR_TAIL = (".github", "scripts", "touched-tests.py")
SUITE_SECONDS_TAIL = (".github", "scripts", "suite-seconds.json")
# A GUARD_FAMILY whose whole run is long, so naming it narrows nothing. fixtureless (the opt-in family): 427 s on a 4-CPU Linux box
# (one run; unmeasured on a runner or a Mac since its members run side by side). Its time is its fixtures, so MUTATE_ONLY=<case text> beside it is the narrowing. Every other family
# measured by its case rows ran under 100 s on a runner; those rows name 47 % of the cases, so the rest is unmeasured.
LONG_GUARD_FAMILIES = ("fixtureless",)
GUARD_NARROWING = re.compile(
    r"(?:GUARD_FAMILY=(?!['\"]?(?:%s)(?![\w-]))|MUTATE_ONLY=)." % "|".join(map(re.escape, LONG_GUARD_FAMILIES)))   # GUARD_SHARD is a slice of the whole run, no narrowing
SHELL_INTERPRETER = re.compile(r"(?:ba|da|z)?sh$")
NO_EXEC_FLAG = re.compile(r"-[A-Za-z]*n[A-Za-z]*")
FULL_LINT_WORDS = ("cheap-lints", "ci-job", "merge", "mutate_guard")
_HEAVY_SUITES = []   # one entry once read: (HEAVY, GUARD_SUITE, LONG, the table's unread line), or None when the list cannot be read


TABLE_UNREAD = ("The long-file table (.github/scripts/suite-seconds.json) could not be read in full, so a long file may be missing from this check.")


LONG_FLAG_KEYS = ("flags", "value_flags", "eq_flags")   # the table's row fields that list words (`_suite_narrowed`)


def _usable_row(row) -> bool:
    """True for a table row this reader can judge: a mapping with a number `s`, a boolean `cases` when it has one, and a list of words in each of LONG_FLAG_KEYS it has."""
    return (isinstance(row, dict) and isinstance(row.get("s"), (int, float)) and not isinstance(row.get("s"), bool)
            and isinstance(row.get("cases", True), bool)
            and all(isinstance(row.get(key, []), list) and all(isinstance(flag, str) for flag in row.get(key, [])) for key in LONG_FLAG_KEYS))


def _long_suites(root: str):
    """({path: its row, plus the table's `measured` date} for each file of the table under `root` (SUITE_SECONDS_TAIL),
    TABLE_UNREAD or ''). A row that cannot be judged is skipped alone and the rest stand. A table that cannot be read gives {}: the HEAVY refusal still holds
    and no long suite is refused. Either way the second item is the one line a refusal carries (`agent_full_lint_reason`)."""
    try:
        with open(os.path.join(root, *SUITE_SECONDS_TAIL), encoding="utf-8") as f:
            table = json.load(f)
        measured, listed = str(table.get("measured") or "an unknown date"), list(table["files"].items())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}, TABLE_UNREAD
    rows = {path: dict(row, measured=measured) for path, row in listed if isinstance(path, str) and _usable_row(row)}
    return rows, TABLE_UNREAD if len(rows) < len(listed) else ""


def _heavy_suites():
    """(HEAVY, GUARD_SUITE, LONG, the table's unread line) read from touched-tests.py and the table beside it, in the clone beside this file, else the clone
    the global rules file points at. None when neither loads: an unread list refuses nothing, as check-timeout does for its bound. Loaded
    on first use, so a call that runs no test pays nothing. The load leaves no bytecode file in the clone."""
    if _HEAVY_SUITES:
        return _HEAVY_SUITES[0]
    import guard_merge
    import importlib.util
    found = None
    for root in guard_merge.settings_roots():
        path = os.path.join(root, *HEAVY_SELECTOR_TAIL)
        if not os.path.isfile(path):
            continue
        kept = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec = importlib.util.spec_from_file_location("heavy_suites_selector", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            found = (dict(module.HEAVY), module.GUARD_SUITE) + _long_suites(root)
            break
        except (Exception, SystemExit):   # a selector that exits at import is unloadable too
            continue
        finally:
            sys.dont_write_bytecode = kept
    _HEAVY_SUITES.append(found)
    return found


RUNNER_MODULES = {"unittest.py": "unittest", "pytest.py": "pytest"}   # what `_script_operand` reads `-m unittest` and `-m pytest` as
# Each test runner's flags that take their value as the next word, so the value is no test file. `-s` takes none in either runner (pytest `-s` is no capture;
# unittest's only follows `discover`, a form `_suite_runs` does not read), and unittest `-c` is --catch. pytest `-c FILE` takes a config file. A flag left
# out only leaves its value read as one more operand, which names no listed file.
UNITTEST_VALUE_FLAGS = ("-k", "-p", "-t", "--durations")
TEST_RUNNER_VALUE_FLAGS = {"pytest": WORKFLOW_PYTEST_VALUE_FLAGS, "unittest": UNITTEST_VALUE_FLAGS}
RUNNER_NO_CASE_FLAGS = ("--collect-only", "--co", "-h", "--help")   # a run of the runner that runs no case
NODE_VALUE_FLAGS = ("-r", "--require", "--import", "--loader", "--experimental-loader", "--test-name-pattern", "--test-reporter", "--test-timeout",
                    "--test-concurrency", "--test-shard")


def _node_script(tokens, index: int) -> str:
    """The file `node [flags] <file>` runs, else '' (`-e` and `-p` run code, no file)."""
    at = index + 1
    while at < len(tokens):
        token = tokens[at]
        if token in ("-e", "-p", "--eval", "--print"):
            return ""
        if not token.startswith("-"):
            return token
        at += 2 if token in NODE_VALUE_FLAGS else 1
    return ""


def _suite_runs(tokens, index: int, word: str, script: str):
    """[(file path, the token that names it, by_word)] for the test files the command at `index` runs. by_word is None for a script run, whose words after
    the file are read for a narrowing; for `python3 -m unittest <module or file>` and `pytest <file>` the form itself says it: True when it names a class, a test,
    `-k` or no case, False for a whole file. A dotted unittest operand reads as each file a prefix of it names (`lint.test_x.Steps` is `lint/test_x.py`,
    narrowed). `python3 -m unittest` with no operand discovers in the folder and is not read."""
    runner = "pytest" if word == "pytest" else RUNNER_MODULES.get(script, "")
    if not runner:
        spelled = (script, script.removesuffix(".py").replace("/", "."))   # `-m a.b` runs a/b.py
        at = next((at for at in range(index, len(tokens)) if tokens[at] in spelled), index)
        return [(script.replace("\\", "/"), at, None)]
    start = index if word == "pytest" else next((at for at in range(index + 1, len(tokens)) if tokens[at] == runner), None)
    if start is None:
        return []
    narrowed, operands, at = False, [], start + 1
    while at < len(tokens):
        token = tokens[at]
        width = redirect_width(tokens, at)
        if width:
            at += width
        elif token.startswith("-"):
            narrowed = narrowed or token.startswith("-k") or token in RUNNER_NO_CASE_FLAGS
            at += 2 if token in TEST_RUNNER_VALUE_FLAGS[runner] else 1
        else:
            if token != "discover":
                operands.append((token.replace("\\", "/"), at))
            at += 1
    runs = []
    for text, where in operands:
        if "::" in text:
            runs.append((text.split("::")[0], where, True))
        elif "/" in text or text.endswith(".py"):
            runs.append((text, where, narrowed))
        else:
            parts = text.split(".")
            runs.extend(("/".join(parts[:k]) + ".py", where, narrowed or k < len(parts)) for k in range(len(parts), 0, -1))
    return runs


def _value_flag_given(tokens, row) -> bool:
    """True when the segment gives a value flag of the table `row` a value. A `value_flags` word narrows when a word follows it (`--name x`); an `eq_flags`
    word narrows also as `--flag=x`. A flag with no value after it, or `--flag=` with none, narrows nothing: the file runs whole. A word listed in neither is
    read as the exact word only (`flags`), so `--starts=1` is a whole run. Each file's own reader decides which form it takes (hooks/test_wrappers.py reads
    `--name x` only; node reads `--test-name-pattern` in both)."""
    two_word, with_equals = row.get("value_flags", ()), row.get("eq_flags", ())
    for at, token in enumerate(tokens):
        if token in two_word and at + 1 < len(tokens) and tokens[at + 1] and not redirect_width(tokens, at + 1):
            return True
        if any(token.startswith(flag + "=") and len(token) > len(flag) + 1 for flag in with_equals):
            return True
    return False


def _suite_narrowed(tokens, at: int, guard: bool, exported: bool = False, row=None, by_word=None, path: str = "", node: bool = False) -> bool:
    """True when the segment names a narrowing for the suite whose script sits at `at`: for the guard suite an env word
    before the script, or `exported` (an earlier segment exported one), else a word after it that is no flag and no
    redirect, or `--list`, or `--help` of a .py file. `row` is the suite's table row. Its `flags` are the words that
    run less than the file whole, read in any place of the segment as the exact word, and its value flags (`_value_flag_given`) are read for a value. A row with
    `cases` False takes no class or case name, so a word after the file narrows nothing, and nor does `--list`
    or `--help`. `by_word`, when not None, is the answer a runner's own form gave (`_suite_runs`)."""
    if guard:
        return exported or any(GUARD_NARROWING.match(token) for token in tokens[:at])
    flags = (row or {}).get("flags", ())
    if any(token in flags for token in tokens) or _value_flag_given(tokens[:at] if node else tokens, row or {}):   # node reads its own flags before the file; after it they are the file's arguments, which it ignores
        return True
    if not (row or {}).get("cases", True):
        return False
    if by_word is not None:
        return by_word
    cursor = at + 1
    while cursor < len(tokens):
        width = redirect_width(tokens, cursor)
        if width:
            cursor += width
            continue
        if tokens[cursor] == "--list" or not tokens[cursor].startswith("-"):
            return True
        if tokens[cursor] in ("-h", "--help") and path.endswith(".py"):
            return True
        cursor += 1
    return False


def _exports_narrowing(segment: str, end: str) -> bool:
    """Whether `segment` puts GUARD_FAMILY or MUTATE_ONLY into the environment of the segments after it: `export NAME=value`,
    or in PowerShell `$env:NAME='value'`. A bare `NAME=value` sets a shell variable the next process does not inherit. A
    segment piped onward runs in a subshell, so its export reaches nothing."""
    tokens = segment_tokens(segment) if end != "|" else None
    if not tokens:
        return False
    if is_powershell(segment):
        head = tokens[0]
        if not head.lower().startswith("$env:"):
            return False
        word = head[len("$env:"):]
        if "=" not in word and len(tokens) > 2 and tokens[1] == "=":   # `$env:NAME = 'value'`
            word += "=" + tokens[2]
        return bool(GUARD_NARROWING.match(word))
    index = resolve_command(tokens)
    if index is None or basename(tokens[index]) != "export":
        return False
    return any(GUARD_NARROWING.match(token) for token in tokens[index + 1:])


def _segment_folders(segments, cwd: str, ends):
    """The folder each of `segments` runs in, read by `segment_dirs`, from the call's own `cwd`. A segment whose folder
    is unknown there (no cwd, or a `cd` to a folder that is not there) takes the folder a walk from the guard's own
    repo root gives it, the clone `_heavy_suites` reads HEAVY from."""
    import guard_merge
    folders = list(segment_dirs(segments, cwd, ends))[:len(segments)]
    if None in folders:
        fallback = list(segment_dirs(segments, guard_merge.settings_roots()[0], ends))
        folders = [folder or (fallback[at] if at < len(fallback) else None) for at, folder in enumerate(folders)]
    return folders


def _expand_home_and_pwd(path: str, folder) -> str:
    """`path` with a leading `~`, `$HOME`, `${HOME}`, `$PWD` or `${PWD}` read as the folder it names: the home folder of the guard's own process, or the folder the
    segment runs in (`folder`; `$PWD` stays unread when it is unknown). Any other variable or substitution is left as written."""
    home = os.path.expanduser("~")
    for word in ("$HOME", "${HOME}"):
        if path == word or path.startswith(word + "/"):
            path = home + path[len(word):]
    if path == "~" or path.startswith("~/"):
        path = home + path[1:]
    if folder:
        for word in ("$PWD", "${PWD}"):
            if path == word or path.startswith(word + "/"):
                path = folder + path[len(word):]
    return path


def _elsewhere(path: str, folder, member: str) -> bool:
    """True when the file `path` (read from `folder`) hangs from a folder that holds no suite table: another repo's file of the same name, which the rule
    leaves alone. A path that cannot be made absolute reads as this repo's, so the run is judged."""
    path = _expand_home_and_pwd(path, folder)
    if path.startswith(("$", "~")) or "$(" in path or "`" in path:   # any other variable, a user's home folder or a substitution names a folder the guard cannot read: this repo's, so judged
        return False
    if not os.path.isabs(path):
        if not folder:
            return False
        path = os.path.join(folder, path)
    path = os.path.normpath(path).replace("\\", "/")
    if not path.endswith(member):
        return False
    return not os.path.isfile(os.path.join(path[:-len(member)] or ".", *SUITE_SECONDS_TAIL))


def _suite_stage(segment: str, folder_of=lambda: None, exported: bool = False) -> str:
    """The HEAVY or LONG member (its path in HEAVY or in the table) when one segment runs that suite as a whole file, else ''. `folder_of` reads
    the folder the segment runs in, only when the script names a test: a bare name is judged as that folder's file.
    `exported` is True when an earlier segment exported a narrowing. A run through a runner or a wrapper script is judged too (`_judged_commands`)."""
    tokens = segment_tokens(segment)
    index = resolve_command(tokens) if tokens else None
    if index is None:
        return ""
    index = _skip_uv_run(tokens, index)
    if index >= len(tokens):
        return ""
    spots = backgrounding_amp_spots(segment, tokens, index)
    if spots:   # the words after a job's `&` (`& echo $!`) belong to another command, never to this run's narrowing
        tokens = spots[0][2]
    for judged, at in _judged_commands(tokens, index):
        hit = _suite_command(judged, at, folder_of, exported)
        if hit:
            return hit
    return ""


def _suite_command(tokens, index: int, folder_of, exported: bool) -> str:
    """`_suite_stage`'s answer for the one command at `index`."""
    word = basename(tokens[index]).removesuffix(".exe")
    script = _script_run(tokens, index)
    if not script and SHELL_INTERPRETER.match(word):
        if any(NO_EXEC_FLAG.fullmatch(token) for token in tokens[index + 1:]):   # `sh -n file` reads the script and runs no case
            return ""
        script = _script_operand(tokens, index)
    if not script and word.endswith(".sh"):
        script = tokens[index]
    if not script and word in ("node", "nodejs"):
        script = _node_script(tokens, index)
    if not script and word == "pytest":
        script = "pytest.py"
    path = script.replace("\\", "/")
    if "test" not in path.lower():   # every HEAVY and LONG member is a test file; a call that runs no test never loads the list
        return ""
    loaded = _heavy_suites()
    if loaded is None:
        return ""
    heavy, guard_suite, long = loaded[:3]
    folder = folder_of()
    members = [member for member in list(heavy) + list(long) if "*" not in member]
    for file, at, by_word in _suite_runs(tokens, index, word, script):
        named = [file]
        if folder and not os.path.isabs(file):
            named.append(os.path.normpath(os.path.join(folder, file)).replace("\\", "/"))
        for member in members:
            if not any(name == member or name.endswith("/" + member) for name in named):
                continue
            if member not in heavy and _elsewhere(file, folder, member):
                continue
            if not _suite_narrowed(tokens, at, member == guard_suite, exported, long.get(member), by_word, member, word in ("node", "nodejs")):
                return member
    return ""


def _runner_script(segment: str) -> str:
    """The script a shell's `-c` runs behind a THROUGH_RUNNERS word in one segment, else ''. The env words before the
    runner and the shell lead it as an export, so they still narrow the run. A `-c` with no runner is judged by
    `judge_shell` itself (`nested_shell_texts`)."""
    tokens = segment_tokens(segment)
    index = resolve_command(tokens) if tokens else None
    if index is None:
        return ""
    index = _skip_uv_run(tokens, index)
    inner, at = _unwrap_runner(tokens, index)
    if inner is tokens or at >= len(inner):
        return ""
    script = inline_script(inner[at:])
    lead = [shlex.quote(token) for token in tokens[:index] + inner[:at] if ENV_WORD.match(token)]
    return type(script)("export %s && %s" % (" ".join(lead), script)) if script and lead else script


def agent_full_lint_hit(stripped: str, cwd: str = "") -> str:
    """The command word when any segment of `stripped` runs a full local check (`_full_lint_stage`), or the HEAVY or LONG member it
    runs whole (`_suite_stage`), else ''. `cwd` is the call's own folder."""
    ends = []
    segments = split_segments(stripped, ends)
    folders = []

    def folder_at(at: int):
        if not folders:   # a call that runs no test never walks its folders
            folders.extend(_segment_folders(segments, cwd, ends))
        return folders[at] if at < len(folders) else None

    exported = False
    for at, segment in enumerate(segments):
        hit = _full_lint_stage(segment, exported) or _suite_stage(segment, lambda at=at: folder_at(at), exported)
        script = "" if hit else _runner_script(segment)
        if script:
            hit = agent_full_lint_hit(script, folder_at(at) or cwd)
        if hit:
            return hit
        exported = exported or _exports_narrowing(segment, ends[at] if at < len(ends) else "")
    return ""


# What every refusal of the rule tells its caller, the session or an agent.
NO_OWN_CHECK = "Queue the pull request; add no check of your own."
MERGE_QUEUE_PROOF = ("The merge queue's run is the proof, or the pull request's own run where main has no queue. "
                     + NO_OWN_CHECK)


AGENT_FULL_LINT_REASON = (
    "a full local check runs every ready check, a whole CI job or the whole mutation test, and takes minutes "
    "(decision lanes-run-no-full-ci-job). " + MERGE_QUEUE_PROOF + " "
    "Remedy: run `~/.claude/bin/cheap-lints --diff <the PR's base>`, with the base the PR targets (a stacked PR's base is not main). "
    "It runs the checks that go red from your own lines. Run the test files your change touches, each on its own. "
    "For one check of a CI job, run `ci-job <job> --step \"<step>\"`."
)


SUITE_LINT_REASON = (
    "a whole-file run of a heavy suite takes minutes, and the merge queue runs it in full "
    "(decision lanes-run-no-full-ci-job). " + MERGE_QUEUE_PROOF + " "
    "Remedy: %s Then run the narrowed command in the background through `verdict`."
)
SUITE_NARROWINGS = (
    "set an env word in the same command that names one family or one case, as `GUARD_FAMILY=<family>` or `MUTATE_ONLY=<case text>`. "
    "`GUARD_SHARD` alone is a slice of the whole run, not a narrowing. An `export` of one of them in an earlier segment of the same command counts. "
    "In PowerShell, assign it first, as `$env:GUARD_FAMILY='<family>'; <the run>`. "
    "`GUARD_FAMILY=%s` alone is no narrowing: that family takes about 9 minutes on a CI runner, so add `MUTATE_ONLY=<case text>` to it." % ", ".join(LONG_GUARD_FAMILIES),
    "name one test class, or one test of it, after the file, as `<Class>` or `<Class>.<test>`.",
    "name one case after the file, or pass `--list` to run none.",
)
LONG_SUITE_REASON = (
    "a whole-file run of %s takes about %d s on a CI runner (measured %s), more on a busy Mac while the lanes wait for CPU "
    "(decision lanes-run-no-full-ci-job). Remedy: run the cases you add or change by name, with their red run on the old code: "
    "`<Class>` or `<Class>.<test>` after the file for a unittest file, a case name or `--list` for a file with its own runner "
    "(its header says which). %s Then run the named cases in the background through `verdict`. " + NO_OWN_CHECK
)
# A row whose `cases` is false is a file that takes no case name: any run of it is the whole file.
LONG_SUITE_WHOLE_REASON = (
    "a run of %s is a whole-file run: the file takes no class or case name, so a word after it narrows nothing. The whole file takes about %d s on a CI runner "
    "(measured %s), more on a busy Mac while the lanes wait for CPU (decision lanes-run-no-full-ci-job).%s Remedy: run nothing of it here. %s "
    + NO_OWN_CHECK
)
LONG_SUITE_FLAGS = " Only %s runs less than the whole file."
LONG_SUITE_DRAFT = ("If your change edits the file, the draft pull request's run runs it whole, so push and let that run prove the rest. "
                    "Do not take that run as proof of a file your change only reaches. "
                    "A lane with no draft pull request open opens its own first.")
LONG_SUITE_QUEUE = ("The draft pull request's run does not run this file (the selector, .github/scripts/touched-tests.py, skips it): "
                    "only the merge queue's full run does, so the cases you run by name are your proof until then.")
# The red run of a file that takes no case name and no narrowing flag is a CI run of the test-only commit. The trailer forms are read by lint/check_red_run.py
# (`ci_pending_gaps`); the owner ruled long runs go to CI (decision lanes-run-no-full-ci-job, 17:38 CST Dec 12 2026).
LONG_SUITE_WHOLE_DRAFT = (LONG_SUITE_DRAFT + " Its red run is a CI run on the old product code: a test-author commits the test with no product change, with "
                          "`Red-run: ci-pending: <file>`, and pushes it. In a repo that holds .github/scripts/pending-red-runs.py the `checks` run proves it, "
                          "with no second commit. In a repo without that script, or for a file Linux cannot run, it waits for the draft run to end (the next "
                          "push cancels it), reads it, then pushes an empty commit with `Red-run: ci <run id> -> <N> failed on <the test commit's sha>`.")
LONG_SUITE_WHOLE_QUEUE = ("The draft pull request's run does not run this file (the selector, .github/scripts/touched-tests.py, skips it): "
                          "only the merge queue's full run does, so no run before the merge reds it. The merge queue's run is the proof.")


def agent_full_lint_reason(matched: str) -> str:
    """The refusal text for `matched`, a word from FULL_LINT_WORDS, a HEAVY member or a LONG member: the narrowing the suite takes, and the table's
    unread line when the table was read in part (`_long_suites`)."""
    if matched in FULL_LINT_WORDS:
        return AGENT_FULL_LINT_REASON
    loaded = _heavy_suites()
    if loaded is not None and matched == loaded[1]:
        text = SUITE_LINT_REASON % SUITE_NARROWINGS[0]
    elif loaded is not None and matched not in loaded[0] and matched in loaded[2]:
        row = loaded[2][matched]
        if row.get("cases", True):
            text = LONG_SUITE_REASON % (matched, row["s"], row["measured"], LONG_SUITE_DRAFT if row.get("draft") else LONG_SUITE_QUEUE)
        else:
            flags = LONG_SUITE_FLAGS % " or ".join("`%s`" % flag for flag in row.get("flags", []) + row.get("value_flags", [])) if row.get("flags") or row.get("value_flags") else ""
            text = LONG_SUITE_WHOLE_REASON % (matched, row["s"], row["measured"], flags,
                                              (LONG_SUITE_WHOLE_DRAFT if not flags else LONG_SUITE_DRAFT) if row.get("draft") else LONG_SUITE_WHOLE_QUEUE)
    else:
        text = SUITE_LINT_REASON % SUITE_NARROWINGS[2 if matched.endswith(".sh") else 1]
    return text + " " + loaded[3] if loaded is not None and loaded[3] else text


# A PIPE OUT OF `verdict`. A pipeline's exit is its last stage's, so `verdict CMD | tail` returns
# tail's exit and a red run reads 0. verdict prints its `FAIL ... rc=` line first, and a filter
# that keeps the end of the stream (or anything that selects lines) can cut it. Every command after
# the pipe counts, not only TRUNCATING_FILTERS: grep, tee and cat all return their own exit.
# `verdict` is a COMMAND_WRAPPERS entry, so `resolve_command` skips it and names the program it
# runs; the verdict word is read from the tokens up to that program (`timeout 600 verdict x`,
# `python bin/verdict x`, `VAR=1 verdict x`). A verdict that closes a segment on something other
# than `|` (`&&`, `;`, a redirect target, the last stage) has no pipe out of it.
VERDICT_WORDS = ("verdict", "verdict.cmd")


def _is_lookup(tokens) -> bool:
    """True for `command -v NAME` / `command -V NAME`: the shell names a program and runs none."""
    at = _skip_assignments_and_keywords(tokens)
    return (at < len(tokens) and basename(tokens[at]) == "command"
            and any(token in ("-v", "-V") for token in tokens[at + 1:]))


def _verdict_pipe_in(text: str) -> str:
    """One command text, no substitution left in it (they are read apart): the `verdict |` match, else ''."""
    ends = []
    segments = split_segments(text, ends)
    for index, segment in enumerate(segments):
        # A pipe at a line end (`verdict x |` then a newline) still pipes into the next line.
        if ends[index] != "|":
            continue
        tokens = segment_tokens(segment)
        if not tokens:
            continue
        at = resolve_command(tokens)
        if at is None and _is_lookup(tokens):
            continue
        # `uv` is no wrapper, so `uv run verdict x` names `uv`; _skip_uv_run reads on to the program.
        reach = tokens if at is None else tokens[:_skip_uv_run(tokens, at) + 1]
        if any(basename(token.lstrip("(")) in VERDICT_WORDS for token in reach):
            return "verdict |"
    # A shell's script (`bash -c '...'`) is its own command text, read the way the live-stream rule reads it.
    for segment in segments:
        tokens = segment_tokens(segment)
        hit = tokens and next((h for inner in inner_commands(tokens)
                               if (h := verdict_pipe_hit(inner))), "")
        if hit:
            return hit
    return ""


def verdict_pipe_hit(stripped: str) -> str:
    """Return the matched text when a `verdict` stage is piped into another command, else ''.
    Each command substitution (`$(...)`, backticks, in double quotes too) is its own text, read
    through the one reader in guard_env, as the draft-pr rule reads it."""
    texts, too_deep = _substitutions(stripped, powershell=is_powershell(stripped))
    if too_deep:   # the env layer refuses a nest this deep; read the command as it stands
        texts = [(stripped, False)]
    return next((hit for text, _in_message in texts if (hit := _verdict_pipe_in(text))), "")


VERDICT_PIPE_REASON = (
    "a pipe out of verdict hides its result: the pipeline returns the last command's exit, so a "
    "failed run reads as exit 0, and verdict prints its FAIL line first, which a filter can cut. "
    "Remedy: run `verdict <cmd>` with nothing after it. Its output is already short. "
    "(rule tokens-run-through-verdict, verdict keeps the full output in a log)"
)


# A PIPE OUT OF A GIT WRITE. A pipeline's exit is its last stage's, so `git switch x 2>&1 | tail -3; git merge y`
# reads the filter's exit 0 when the switch failed, and the merge runs on the wrong checkout (decision pipe-hides-git-failure).
# It counts only when a later command runs after the pipeline. The pipeline is covered when `pipefail` is set
# earlier and every join from it to the end of the call is `&&` (a failed git stops the list), or when `-e` and
# `pipefail` are both set earlier and the join right after it is not `&&` or `||` (those two disarm errexit for the
# pipeline, so a failed git would not end the shell). `-e` alone or `pipefail` alone, joined by `;`, is no cover.
# A command substitution that pipes a git write feeds its status to an assignment (`X=$(git merge | tail)`); that
# assignment is judged as the pipeline is. Each command text is read by itself, as verdict_pipe_hit reads it, and a
# shell's script (`bash -c`) starts with no option set.
GIT_WRITE_VERBS = ("switch", "checkout", "merge", "commit", "push", "pull", "rebase", "reset", "cherry-pick",
                   "revert", "tag", "branch", "stash", "worktree")
# Forms of `branch` and `tag` that only list: a piped listing is no incident.
_GIT_LIST_FLAGS = {
    "branch": ("-l", "--list", "-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose", "--show-current",
               "--contains", "--no-contains", "--merged", "--no-merged", "--points-at"),
    "tag": ("-l", "--list", "-n", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at"),
}


def _git_write_verb(segment: str) -> str:
    """The write verb of the git call this segment runs as its command, else ''."""
    tokens = segment_tokens(segment)
    if not tokens:
        return ""
    at = resolve_command(tokens)
    if at is None or basename(tokens[at].lstrip("(")) not in ("git", "git.exe"):
        return ""
    calls = git_calls(segment)
    if not calls or calls[0][0] not in GIT_WRITE_VERBS:
        return ""
    verb, args = calls[0]
    if verb == "stash":
        return verb if not args or args[0] not in ("list", "show") else ""
    if verb == "worktree":
        return verb if args and args[0] in ("add", "remove") else ""
    if verb in _GIT_LIST_FLAGS and (not args or any(arg in _GIT_LIST_FLAGS[verb] for arg in args)):
        return ""
    return verb


def _set_options(segment: str, state: dict) -> None:
    """Fold a `set` segment into `state`: its `-e`, `-o errexit` and `-o pipefail`, and their `+` forms."""
    tokens = segment_tokens(segment)
    at = resolve_command(tokens) if tokens else None
    if at is None or tokens[at] != "set":
        return
    args = tokens[at + 1:]
    for number, arg in enumerate(args):
        if len(arg) < 2 or arg[0] not in "-+" or arg.startswith("--"):
            continue
        on = arg[0] == "-"
        if "e" in arg[1:]:
            state["errexit"] = on
        if arg.endswith("o") and number + 1 < len(args) and args[number + 1] in ("errexit", "pipefail"):
            state[args[number + 1]] = on


def _pipe_covered(state: dict, joins: list, pipefail: bool = False) -> bool:
    """True when a failed git write in a pipeline, or in a substitution feeding an assignment, ends or gates
    what follows. `joins` are the operators from that command to the end of the call. `pipefail` is a cover the
    command set for itself."""
    if not (pipefail or state["pipefail"]):
        return False
    between = [join for join in joins if join != "|"]   # a pipe inside a later command is no join between commands
    if all(join == "&&" for join in between):
        return True
    return state["errexit"] and joins[0] not in ("&&", "||")


def _piped_write_pipefail(text: str):
    """(verb, whether `text` sets pipefail before it) for the first piped git write in this one command text,
    last command included, else None. A substitution's own text is read this way."""
    ends = []
    segments = split_segments(text, ends)
    state = {"errexit": False, "pipefail": False}
    index = 0
    while index < len(segments):
        close = index
        while close < len(segments) - 1 and ends[close] == "|":
            close += 1
        verb = next((v for v in map(_git_write_verb, segments[index:close]) if v), "")
        if verb and close > index:
            return verb, state["pipefail"]
        for segment in segments[index:close + 1]:
            _set_options(segment, state)
        index = close + 1
    return None


# The placeholder `x` for a substitution, as guard_env leaves it: not inside a longer word such as `next` or `index.html`.
_SUBSTITUTION_PLACEHOLDER = re.compile(r"(?<![\w.\-/])x(?![\w.\-/])")


def _feeds_status(segment: str) -> bool:
    """True when this segment is only variable assignments, one of them holding a substitution placeholder."""
    tokens = segment_tokens(segment)
    return bool(tokens) and all(ASSIGNMENT.match(token) for token in tokens) and any(
        _SUBSTITUTION_PLACEHOLDER.search(token.split("=", 1)[1]) for token in tokens)


def _pipe_hides_git_failure_in(text: str, subs=()) -> str:
    """One command text, no substitution left in it: the `git <verb> |` match, else ''. `subs` are the
    (verb, pipefail) pairs of piped git writes in the substitutions of the whole call."""
    ends = []
    segments = split_segments(text, ends)
    state = {"errexit": False, "pipefail": False}
    last = max((n for n, segment in enumerate(segments) if segment_tokens(segment)), default=-1)
    index = 0
    while index < len(segments):
        close = index
        while close < len(segments) - 1 and ends[close] == "|":
            close += 1
        verb = next((v for v in map(_git_write_verb, segments[index:close]) if v), "")
        if verb and last > close:
            if not _pipe_covered(state, ends[close:last]):
                return "git " + verb + " |"
        if subs and close == index and last > index and _feeds_status(segments[index]):
            for sub_verb, sub_pipefail in subs:
                if not _pipe_covered(state, ends[index:last], sub_pipefail):
                    return "git " + sub_verb + " |"
        for segment in segments[index:close + 1]:
            _set_options(segment, state)
        index = close + 1
    scripts = [inner for segment in segments for inner in inner_commands(segment_tokens(segment) or [])]
    return next((hit for inner in scripts if (hit := pipe_hides_git_failure_hit(inner))), "")


def pipe_hides_git_failure_hit(stripped: str) -> str:
    """The matched text when a git write is piped into another command and a later command runs after that
    pipeline, with no pipefail cover, else ''. Each command substitution is its own text (guard_env); one
    that pipes a git write also counts when an assignment it feeds has a later command after it."""
    texts, too_deep = _substitutions(stripped, powershell=is_powershell(stripped))
    if too_deep:   # the env layer refuses a nest this deep; read the command as it stands
        texts = [(stripped, False)]
    found = next((hit for text, _in_message in texts if (hit := _pipe_hides_git_failure_in(text))), "")
    subs = [hit for text, _in_message in texts[:-1] if (hit := _piped_write_pipefail(text))]
    if found or not subs:
        return found
    return next((hit for text, _in_message in texts if (hit := _pipe_hides_git_failure_in(text, subs))), "")


PIPE_HIDES_GIT_FAILURE_REASON = (
    "a git write's output is piped, so the pipe's exit status is the filter's: the next command runs even when git "
    "failed, on the wrong branch or tree (decision pipe-hides-git-failure, rule git-never-discard-output). "
    "Remedy: run the git write alone, then the next command. To keep the pipe, set -o pipefail first "
    "and join every later command with &&."
)


# ------------------------------------------------------------------ a waiter loop
#
# Rule 9, approved by the owner: a shell segment whose command word is a sleep-and-poll turns
# waiting into a loop of turns that each print a word. Placed beside the live-stream rule, because
# both are about a command that should not be how a session waits.
#
# THE COMMAND WORD is read through `resolve_command`, wrappers and leading loop keywords skipped,
# not the segment's raw first token: `split_segments` cuts a loop's `while COND; do sleep 1;
# done` into `do sleep 1` as its own segment, and the command inside that block is `sleep`, not
# `do`. A segment `shlex` cannot parse fails open, this file's standing rule. The Windows
# `timeout /t` form is the one case where the wait is the SECOND word after the command, so it is
# read apart: `timeout /t 5` waits, `timeout /help` (no `/t`) does not.
WAITER_COMMANDS = ("sleep", "start-sleep")


SLEEP_LIMIT = 25   # one sleep under 25 s is allowed
LOOP_WORDS = {"while", "until", "for", "foreach", "do", "%", "foreach-object"}


def sleep_seconds(tokens, index) -> float:
    """Seconds of one `sleep N` / `Start-Sleep [-Seconds] N`; infinity when unreadable."""
    scale = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    unit = 1.0
    for token in tokens[index + 1:]:
        if token.lower() in ("-milliseconds", "-m"):
            unit = 0.001
        if DURATION.match(token):
            return float(token.rstrip("smhd")) * scale.get(token[-1], 1) * unit
    return float("inf")


def waiter_hit(segment: str) -> str:
    """Return the matched text for a `timeout /t` wait, else ''. Sleeps and watchers are
    judged over the whole command by `waiter_verdict`."""
    tokens = segment_tokens(segment)
    if not tokens:
        return ""
    index = resolve_command(tokens)
    if index is None:
        return ""
    # `timeout /t` is read at the first word (`timeout 5 /t 5` waits, and the unwrap would hide
    # it) and at the resolved word (`sudo timeout /t 5`, `verdict timeout /t 5`).
    for at in (_skip_assignments_and_keywords(tokens), index):
        if (at < len(tokens) and basename(tokens[at]) == "timeout"
                and any(t.lower() == "/t" for t in tokens[at + 1:])):
            return tokens[at] + " /t"
    return ""


def gh_watches(rest) -> str:
    """"run" for `gh run watch`, "checks" for `gh pr checks` with --watch or --watch=...; else ''.

    The global `-R`/`--repo` flag may sit between the group and the verb. `-w` on `gh pr checks`
    is `--web`, and `--watch` has no short form."""
    words, i = [], 0
    while i < len(rest) and len(words) < 2:
        t = rest[i]
        i += 2 if t in ("-R", "--repo") else 1
        if not (t in ("-R", "--repo") or t.startswith(("--repo=", "-R"))):
            words.append(t)
    if words == ["run", "watch"]:
        return "run"
    return "checks" if words == ["pr", "checks"] and watch_flag(rest[i:]) else ""


def watch_flag(args) -> bool:
    """True for `--watch` or `--watch=<v>`; not when the value is `false` or `0`, in either spelling
    (`--watch=false`, `--watch 0`), as test runners take it."""
    for i, a in enumerate(args):
        if a == "--watch":
            if args[i + 1:i + 2] and args[i + 1].lower() in ("false", "0"):
                continue
            return True
        if a.startswith("--watch=") and a[8:].lower() not in ("false", "0"):
            return True
    return False


# A loop ends at a clock time only when its one test orders a `date` read against a literal time of the same
# kind, in the direction that turns the test at that time. Two shapes do: a `+%s` read ordered with -gt, -ge,
# -lt or -le against an epoch number, and an ISO date-time read ordered with `>` or `<` against a full ISO
# date-time. `until` takes the later-than operators and `while` the earlier-than ones. Any other pairing never
# turns: a numeric order of a text read is an error, and a text order of epoch digits never meets an ISO time.
# The read is the clock only with no flag but -u: `-d` and `-r` read a fixed time, and a format outside
# CLOCK_FORMATS is not ordered like the ISO literal.
CLOCK_LITERAL = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?$|\d{9,}$")
CLOCK_READ = re.compile(r"\$\(date(?:\s[^;&|<>$`()]*)?\)$|`date(?:\s[^;&|<>$`()]*)?`$")
TEST_CLOSER = {"[": "]", "[[": "]]", "test": None}   # the only commands a clock loop's test may use
LATER_THAN = {">", "-gt", "-ge"}     # ends an `until` loop once the clock is past the literal
EARLIER_THAN = {"<", "-lt", "-le"}   # ends a `while` loop when the clock reaches the literal
CLOCK_FLAGS = ("-u", "--utc")        # the only flags a clock read may carry
# The formats a clock read may use: the epoch, and the ISO date-time with or without its `Z`.
CLOCK_FORMATS = ("+%s", "+%Y-%m-%dT%H:%M:%S", "+%Y-%m-%dT%H:%M:%SZ", "+%FT%T", "+%FT%TZ")


def clock_test(head) -> bool:
    """True when the loop header `head` (tokens, `while` or `until` first) is one `[ ]`, `[[ ]]` or `test`
    whose operands are exactly a `date` read, an ordering that ends the loop, and a literal time, with the
    read's format, the ordering and the literal all of one kind (epoch or ISO date-time)."""
    opener = head[1] if len(head) > 1 else ""
    if opener not in TEST_CLOSER:
        return False
    rest, closer = head[2:], TEST_CLOSER[opener]
    if closer:
        if not rest or rest[-1] != closer:
            return False
        rest = rest[:-1]
    # An unquoted `$(date -u +%s)` is split on its spaces: take the words up to the one that closes it.
    cut = next((n for n in range(1, len(rest) + 1) if CLOCK_READ.match(" ".join(rest[:n]))), 0)
    if not cut:
        return False
    form = date_format(" ".join(rest[:cut]))
    rest = rest[cut:]
    ends_loop = LATER_THAN if head[0].lower() == "until" else EARLIER_THAN
    if not (len(rest) == 2 and rest[0] in ends_loop and bool(CLOCK_LITERAL.match(rest[1]))):
        return False
    # CLOCK_LITERAL has matched, so a `:` marks the ISO form and all digits the epoch form.
    if rest[0].startswith("-"):
        return form == "+%s" and ":" not in rest[1]
    return form is not None and "%s" not in form and not rest[1].isdigit()


def date_format(read: str):
    """The `+FORMAT` argument of a `$(date ...)` or backtick `date` read, unquoted, when it is one of
    CLOCK_FORMATS and every other argument is one of CLOCK_FLAGS; else None, as for a read that cannot be split."""
    inner = read[2:-1] if read.startswith("$(") else read[1:-1]
    try:
        words = shlex.split(inner)
    except ValueError:
        return None
    forms = [word for word in words[1:] if word.startswith("+")]
    flags = [word for word in words[1:] if not word.startswith("+")]
    if len(forms) != 1 or forms[0] not in CLOCK_FORMATS or any(flag not in CLOCK_FLAGS for flag in flags):
        return None
    return forms[0]


def clock_loop(token_rows) -> bool:
    """True when the command's one loop is a `while`/`until` whose own test (no `&&` or `||` clause after
    it) is a `clock_test`, and no other loop. A quoted word is one token, so `grep -q "date"` names no clock."""
    words = [re.match(r"[\w%-]*", row[0]).group().lower() for row in token_rows]
    heads = [i for i, word in enumerate(words) if word in ("while", "until")]
    if len(heads) != 1 or any(w in LOOP_WORDS and w not in ("while", "until", "do") for w in words):
        return False
    return words[heads[0] + 1:heads[0] + 2] == ["do"] and clock_test(token_rows[heads[0]])


WAIT_UNTIL_REDIRECT_WORD = re.compile(r"(?:\d*|&)(?:>>?|<)")   # a redirect operator at the start of a word


def wait_until_words(words):
    """The words after `wait-until`, as the helper would receive them: an unquoted `$(...)` or backtick
    substitution that the tokenizer split on its spaces is one word again, a redirect (`2>&1`, `> f`) is dropped,
    a `)` that closes a grouping is cut off, and a `--timeout` whose value is not a literal is dropped, since the
    helper never gets a number it could cap the wait with."""
    merged, at = [], 0
    while at < len(words):
        word, at = words[at], at + 1
        while at < len(words) and (word.startswith("$(") and word.count("(") > word.count(")")
                                   or word.count("`") % 2):
            word, at = word + " " + words[at], at + 1
        merged.append(word)
    kept, skip = [], False
    for word in merged:
        if skip:
            skip = False
        elif WAIT_UNTIL_REDIRECT_WORD.match(word) and not word.startswith("$"):
            skip = bool(WAIT_UNTIL_REDIRECT_WORD.fullmatch(word))   # `>` or `2>` takes the next word as its file
        else:
            while word.endswith(")") and word.count(")") > word.count("("):
                word = word[:-1]
            if word:
                kept.append(word)
    args, at = [], 0
    while at < len(kept):
        value = kept[at + 1] if at + 1 < len(kept) else ""
        if kept[at] == "--timeout" and ("$" in value or "`" in value):
            at += 2
        elif kept[at].startswith("--timeout=") and ("$" in kept[at] or "`" in kept[at]):
            at += 1
        else:
            args.append(kept[at])
            at += 1
    return args


def wait_until_far(tokens, index) -> bool:
    """True when `wait-until TIME` at `tokens[index]` waits WAIT_UNTIL_AHEAD seconds or more: TIME is that far after the
    hook clock (local_time.clock, which LOCAL_TIME_NOW replaces in tests) and no --timeout under that caps the wait.
    The arguments are read by wait_common.split_args, the helper's own reader, so a flag value is never the time.
    A TIME that is not a literal (`$(...)`, `$VAR`) cannot be read here, so it counts as far unless --timeout caps
    it. A literal that cannot be read, or has no zone, is the helper's own error at once, so it is not a wait."""
    import contextlib
    import io
    import local_time
    from wait_common import parse_instant, split_args
    try:
        with contextlib.redirect_stderr(io.StringIO()):   # split_args exits 2 with a message on a bad argument
            time_arg, timeout = split_args("wait-until", "usage: wait-until TIME [--timeout SECS]",
                                         wait_until_words(tokens[index + 1:]))
    except SystemExit:
        return False
    if time_arg is None or 0 < timeout < WAIT_UNTIL_AHEAD:
        return False
    if "$" in time_arg or "`" in time_arg:
        return True
    when = parse_instant(time_arg)
    if when is None:
        return False
    return (when - local_time.clock()).total_seconds() >= WAIT_UNTIL_AHEAD


# A PAUSE IS LOOPED ONLY INSIDE A LOOP: from `do` to `done`, and in the test of a `while` or `until`, up to its
# `do`. A `for` header waits for its `do` the same way, since `for ((...)) do` holds `do` mid-segment. Where the
# text cannot show which pause a loop runs (a function a loop may call; a `case` arm, whose `done)` pattern reads
# like a closer; PowerShell, whose loops have no `done`), a loop word anywhere in the command counts.
LOOP_HEAD = re.compile(r"(?:^|[($`)])(while|until|for|select)(?![\w-])")
CASE_HEAD = re.compile(r"(?:^|[($`)])(case)(?![\w-])")
LOOP_LEAD_WORDS = frozenset(("!", "time", "-p", "{", "(", "do", "then", "else", "elif", "if", "while", "until", "&",
                             "coproc"))
LOOP_CLOSER = re.compile(r"done\)*(?:[<>&].*)?$")
AFTER_CLOSER = re.compile(r"\d*[<>]|&|\)|\}")
FUNCTION_NAME = re.compile(r"[\w.:-]+\(\).*")


def command_head(words, pattern) -> bool:
    """True when a word `pattern` names stands where a command starts: first, after a keyword, `(` or `)`, or joined
    to the `(`, `$(` or backtick that opens a substitution."""
    for at, word in enumerate(words):
        found = None if any(c.isspace() for c in word) else pattern.search(word)
        if found and (found.start(1) or not at or words[at - 1] in LOOP_LEAD_WORDS or words[at - 1].endswith((")", "("))):
            return True
    return False


def defines_function(words) -> bool:
    """True for `name()`, `name ()` or `function name`."""
    return words[0] == "function" or any(
        FUNCTION_NAME.fullmatch(word) or at and word == "()" for at, word in enumerate(words))


def loop_depth(words, depth: int, pending: bool):
    """(depth, pending) after one segment: `do` opens a loop and `done` closes one; `pending` is a loop head that has
    not met its `do`."""
    if words[0] == "do":
        depth, pending = depth + 1, False
    elif LOOP_CLOSER.match(words[0]) and (len(words) == 1 or AFTER_CLOSER.match(words[1])):
        depth, pending = (depth if pending else max(0, depth - 1)), False
    return depth, pending or command_head(words, LOOP_HEAD)


def waiter_verdict(segments, background: bool) -> str:
    """Return the matched text when a command waits by looping, else ''.

    Refused: a loop around a sleep, two or more sleeps, one sleep of SLEEP_LIMIT seconds or
    more, `timeout /t`, `gh run watch` (foreground or background), and a foreground
    `gh pr checks --watch`, and a foreground `wait-until` for a time WAIT_UNTIL_AHEAD seconds or more away, or a time not a literal. Allowed: one short sleep, `gh pr checks --watch` with
    run_in_background, and, with run_in_background, one sleep of any length followed by a command
    and a `clock_loop`: a `+%s` read ordered against an epoch, or an ISO read ordered against an ISO time."""
    sleeps, loop, watcher, run_watch, followed = [], False, "", "", False
    token_rows = []
    depth, pending, looped_pause, unscoped = 0, False, False, False
    for segment in segments:
        # Braces get their own token, so a compact `while(1){Start-Sleep 1}` reads like a spaced one.
        spaced = re.sub(r"([{}])", r" \1 ", segment)
        tokens = segment_tokens(spaced)
        words = tokens or spaced.split()
        if words:
            depth, pending = loop_depth(words, depth, pending)
            unscoped = unscoped or is_powershell(segment) or defines_function(words) or command_head(words, CASE_HEAD)
        if not tokens:
            continue
        token_rows.append(tokens)
        loop = loop or re.match(r"[\w%-]*", tokens[0]).group().lower() in LOOP_WORDS
        index = resolve_command(tokens)
        if index is None:
            continue
        word = basename(tokens[index]).lower()
        followed = followed or bool(sleeps) and word not in WAITER_COMMANDS
        paused = len(sleeps)
        # A PowerShell loop keeps its sleep in a `{ ... }` block inside the same segment.
        for at in sorted({index, *(i + 1 for i, t in enumerate(tokens[:-1]) if t == "{")}):
            if basename(tokens[at]).lower() in WAITER_COMMANDS:
                sleeps.append((tokens[at], sleep_seconds(tokens, at)))
        looped_pause = looped_pause or len(sleeps) > paused and (depth > 0 or pending)
        if word in WAITER_COMMANDS:
            pass
        elif word.lstrip("(") == "wait-until":
            if not background and wait_until_far(tokens, index):
                return tokens[index]
        elif word in ("gh", "gh.exe") and gh_watches(tokens[index + 1:]):
            found = "gh " + " ".join(tokens[index + 1:index + 3])
            watcher = watcher or found
            if gh_watches(tokens[index + 1:]) == "run":
                run_watch = run_watch or found
        elif waiter_hit(segment):
            return waiter_hit(segment)
    if not unscoped:
        loop = looped_pause
    if background and clock_loop(token_rows):
        # A `+%s` read ordered against an epoch, or an ISO read ordered against an ISO time, ends the loop at
        # that time, so only its pauses are judged.
        loop = False
    if sleeps and loop:
        return sleeps[0][0]
    long_ok = background and followed
    if len(sleeps) > 1 or (any(seconds >= SLEEP_LIMIT for _, seconds in sleeps) and not long_ok):
        return sleeps[0][0]
    return run_watch or ("" if background else watcher)


WAITER_REASON = (
    "a pause between polls turns waiting into a loop of turns that each print a word. "
    "Remedy: in the main session, to wait for your own background command, end the turn: its completion notice "
    "wakes the session. For a short pause use one `sleep 20`, or any one pause under 25 seconds, or wait-until with "
    "a literal time under 25 seconds away, or with a `--timeout` under 25. To wait, then run a command, use "
    "`~/.claude/bin/wait-until TIME [--timeout SECS]`, with TIME an ISO-8601 "
    "instant that has a zone, then run the command. To wait for CI, wait for the CI-wake notice that "
    "follows gh pr ready. To wait on one pid, use `~/.claude/bin/wait-pid PID [--timeout SECS]`. "
    "To wait for another condition, run the long command in the background and wait for its completion "
    "notice. In the background, one pause of any length followed by a command is allowed, and so is a "
    "loop whose test orders the date output against a literal time of the same kind: date +%s against an "
    "epoch with -gt or -ge, or an ISO date-time read against an ISO time with \\>. "
    + WAIT_UNTIL_FAR_REFUSED + " Avoid gh pr checks --watch in the "
    "foreground, which serves a cached status. For a server warm-up, use a "
    "readiness check such as `curl --retry 5 --retry-connrefused http://localhost:3000`."
)


# ------------------------------------------------------------------ a background end condition
#
# A server or watcher that runs in the background has no end of its own. The call must say when it
# ends: an `until: <condition>` note in the tool's `description`. The note
# belongs to the call, not the command text. stall_watch.py --stop shows the note per quiet job, and
# reads it through `until_note` below, the one parser.
#
# The roster is NAMED: "does this command ever end" cannot be resolved from the system, and a rule
# for every background call would refuse the builds and test runs that end by themselves. A foreground
# server that the harness timeout later moves to the background is NOT covered: its call never
# carried run_in_background (named safety hole).
UNTIL_NOTE = re.compile(r"\buntil:[ \t]*(\S[^\r\n]*)", re.I)
SCRIPT_RUNNERS = ("npm", "pnpm", "yarn", "bun", "npx", "pnpx", "bunx")
SCRIPT_MANAGERS = ("npm", "pnpm", "yarn", "bun")
RUNNER_VERBS = ("run", "run-script", "exec", "dlx", "x")
# A package manager's flag that takes its value as the next token, so the value is not the script name.
PACKAGE_VALUE_FLAGS = ("--prefix", "-w", "--workspace", "-C", "--dir", "--filter", "-F", "--cwd",
                      "-p", "--package")
SERVER_SCRIPTS = ("dev", "serve", "start", "watch", "preview")
SERVER_PROGRAMS = ("serve", "http-server", "live-server", "nodemon", "uvicorn", "http.server")
# A program that serves when its first positional word is one of these verbs.
SERVER_VERBS = {"next": ("dev", "start"), "deno": ("serve",), "jupyter": ("lab", "notebook"),
                "webpack": ("serve",), "astro": ("dev",), "rails": ("s", "server"),
                "streamlit": ("run",)}
SHELL_EXTENSION = re.compile(r"\.(exe|cmd|bat|ps1)$")
# Named safety holes (decision background-needs-end-note): `node <file>` is not in the roster, the note
# is checked for presence only, and some wrappers and forms are not read (debt notes).


def until_note(description) -> str:
    """The end condition after `until:` in a tool description, to the end of its line, else ''."""
    found = UNTIL_NOTE.search(description) if isinstance(description, str) else None
    return found.group(1).strip() if found else ""


def program_name(token: str) -> str:
    """A command word or package name without its path, `@version` or `.exe`/`.cmd` suffix."""
    return SHELL_EXTENSION.sub("", basename(token)).split("@", 1)[0]


def server_script(name: str) -> bool:
    """True for a script name with a part, split on `:` and `-`, that serves or watches."""
    return any(part in SERVER_SCRIPTS for part in re.split(r"[:-]", name))


def server_program(word: str, args) -> bool:
    """True for a program (with its args) that serves or watches and never ends by itself.
    The `--watch` flag is read by the caller, on the whole command tail."""
    if word in SERVER_PROGRAMS:
        return True
    if re.fullmatch(r"python[\d.]*|py", word):
        for i, a in enumerate(args):  # options (`-u`, `-3`) may come before -m
            if a == "-m":  # the module is read as the program: `-m flask run`, `-m http.server`
                return i + 1 < len(args) and server_program(args[i + 1], args[i + 2:])
            if not a.startswith("-"):
                return False
        return False
    if word == "vite":
        return "build" not in args
    positional = [a for a in args if not a.startswith("-")]
    if word == "deno" and positional[:1] == ["task"]:
        return len(positional) > 1 and server_script(positional[1])
    if word in SERVER_VERBS:
        return positional[:1] != [] and positional[0] in SERVER_VERBS[word]
    if word == "flask":  # `flask --app hello run` puts an option value before the verb
        return "run" in positional
    if word == "tsc":
        return "-w" in args
    return False


def _inner_scripts(tokens, at: int):
    """The script text a wrapper at `tokens[at]` runs: `sh -c`, `pwsh -Command`, `cmd /c`, else ''."""
    script = inline_script(tokens)
    if script:
        return script
    word = basename(tokens[at])
    if word in PLAYWRIGHT_PS_SHELLS:
        return _pwsh_script(tokens)
    if word in ("cmd", "cmd.exe") and at + 1 < len(tokens) and plain_cmd_flag(tokens[at + 1:at + 2])[0] in ("/c", "/k"):
        return PowerShellScript(" ".join(tokens[at + 2:]))
    return ""


def _tokens_hit(tokens) -> str:
    tokens = [t for t in ([tokens[0].lstrip("(")] + tokens[1:-1] + [tokens[-1].rstrip(")")]
                          if len(tokens) > 1 else [tokens[0].strip("()")]) if t]  # a subshell `(...)`
    at = resolve_command(tokens) if tokens else None
    if at is None:
        return ""
    if tokens[at] == "&":  # PowerShell's call operator
        return _tokens_hit(tokens[at + 1:]) if at + 1 < len(tokens) else ""
    script = _inner_scripts(tokens, at)
    if script:
        return next((hit for hit in map(server_hit, split_segments(script)) if hit), "")
    word, args = program_name(tokens[at]), tokens[at + 1:]
    tail, runner, script = args, word, word in SCRIPT_MANAGERS
    if word in SCRIPT_RUNNERS:
        # The flag skip below drops `--watch` and `--hot`, so both are read on `tail`, the whole args.
        while args and (args[0].startswith("-") or args[0] in RUNNER_VERBS):
            script = script and args[0] not in ("exec", "dlx", "x")  # a package binary, not a script
            args = args[2:] if args[0] in PACKAGE_VALUE_FLAGS else args[1:]
        if not args:
            return ""
        name, rest = program_name(args[0]), args[1:]
        if script and server_script(name):
            return word + " " + name
        word, args = name, rest
    if word != "gh" and (watch_flag(tail) or runner == "bun" and "--hot" in tail):
        return word  # `gh ... --watch` ends when the run ends, so it is out of the roster
    return word if server_program(word, args) else ""


def server_hit(segment: str) -> str:
    """The matched text when one segment starts a server or watcher, else ''. Wrappers (`cmd /c`,
    `bash -c`, `pwsh -Command`, `&`, a subshell) are read through by guard_core's own resolvers."""
    tokens = segment_tokens(segment)
    return _tokens_hit(tokens) if tokens else ""


def background_end_hit(segments, background: bool, description) -> str:
    """The matched text when a background call starts a server or watcher with no until note."""
    if not background or until_note(description):
        return ""
    return next((hit for hit in map(server_hit, segments) if hit), "")


BACKGROUND_END_REASON = (
    "this command starts a server or watcher that never ends on its own, and nothing says when it "
    "should stop, so it can run unnoticed for a day. "
    "Remedy: put an end condition in this tool call's description, as `until: <condition>`, such "
    "as `until: round 1 bids are served`. The Stop check shows that note beside the job."
)


# ------------------------------------------------------------------ a long foreground call while background work runs
#
# Guard rule fg-bash-while-bg (decision fg-bash-while-bg). It refuses only a call that can
# run long: a test, lint, merge, build or install, or a time limit over 60 s. Quick reads stay in the foreground.
# A foreground call that runs long holds the session still while its agents and background commands run, so nothing
# can read their notices until it ends. The call is refused only while this session has background work: a
# background command or a background agent with no terminal notice and no TaskStop (stall_watch.scan_jobs, the
# one reader of that state). A call from an agent is not judged: the transcript is its parent's, and an agent's
# own wait freezes no session. A missing or unreadable transcript, or a failed import, allows.
# THE LONG FORMS are read by shape, per command word, and never by substring, so `grep test notes.txt` and
# `git status` stay quick. Wrappers (`verdict`, `timeout`, `sudo`, `uv run`) and `bash -c` text are read through.
# A call that runs nothing stays quick: a version or help flag, a dry run (`make -n`) and a `command -v` lookup.
FG_LIMIT_MS = 60000
# Each long list is split into a build or test part and a lint or install part, and its name is their union. The required compile queue
# (queue_required_hits) reads the build or test parts only: lint and installs are never required. FG_QUEUE_EXEMPT names the programs
# that are never required: a ci-job run has its own remedy (push, CI runs it), and sim-test and ios-ship queue themselves.
FG_BUILD_TEST_PROGRAMS = frozenset((
    "pytest", "py.test", "tox", "nox", "jest", "vitest", "mocha", "playwright", "make", "gmake", "cmake", "ninja", "xcodebuild",
    "gradle", "gradlew", "mvn", "bazel", "ci-job", "sim-test", "rspec", "invoke-pester",
))
FG_LINT_PROGRAMS = frozenset((
    "eslint", "pylint", "flake8", "mypy", "pyright", "shellcheck", "markdownlint", "ruff", "black",
))
FG_PROGRAMS = FG_BUILD_TEST_PROGRAMS | FG_LINT_PROGRAMS
FG_QUEUE_EXEMPT = frozenset(("ci-job", "sim-test", "ios-ship"))
FG_BUILD_TEST_MODULES = frozenset(("pytest", "unittest", "tox", "nox", "build"))
FG_LINT_MODULES = frozenset(("mypy", "pylint", "flake8", "ruff", "black", "pip", "playwright"))  # python's playwright runs no test
FG_PYTHON_MODULES = FG_BUILD_TEST_MODULES | FG_LINT_MODULES
FG_BUILD_TEST_INSTALLERS = {  # the build and test verbs of the tools that install too
    "dotnet": ("build", "test"), "swift": ("build", "test"), "cargo": ("build", "test"), "go": ("build", "test"),
}
FG_LINT_INSTALLERS = {  # the install and lint verbs of each installer
    "pip": ("install",), "pip3": ("install",), "pipx": ("install", "upgrade"), "poetry": ("install", "add", "update"),
    "uv": ("sync", "add", "install", "pip", "tool"), "brew": ("install", "upgrade", "reinstall"),
    "apt": ("install", "upgrade"), "apt-get": ("install", "upgrade"), "gem": ("install",), "bundle": ("install",),
    "composer": ("install", "update"), "conda": ("install", "create"), "dotnet": ("restore",),
    "cargo": ("check", "clippy", "install"), "go": ("install", "vet"),
}
FG_INSTALLERS = {  # the install verbs of each installer
    word: FG_BUILD_TEST_INSTALLERS.get(word, ()) + FG_LINT_INSTALLERS.get(word, ())
    for word in {**FG_LINT_INSTALLERS, **FG_BUILD_TEST_INSTALLERS}
}
FG_BUILD_TEST_VERBS = {"deno": ("test", "bench", "compile"), "docker": ("build", "buildx", "compose")}
FG_LINT_VERBS = {
    "pre-commit": ("run", "run-hooks", "autoupdate", "install-hooks"),
    "deno": ("lint", "check", "install"),
    "git": ("clone",),
}
FG_VERBS = {  # a program that runs long only for some verbs: the verbs, read after the program's own flags
    word: FG_BUILD_TEST_VERBS.get(word, ()) + FG_LINT_VERBS.get(word, ())
    for word in {**FG_LINT_VERBS, **FG_BUILD_TEST_VERBS}
}
FG_VERB_FLAGS = {  # the flags of a FG_VERBS program that take a value
    "git": ("-C", "-c", "--git-dir", "--work-tree", "--namespace"),
    "docker": ("-H", "--host", "-c", "--context"),
}
FG_PACKAGE_MANAGERS = ("npm", "pnpm", "yarn", "bun")
FG_BUILD_TEST_PACKAGE_VERBS = frozenset(("test", "t", "tst", "build"))
FG_PACKAGE_VERBS = FG_BUILD_TEST_PACKAGE_VERBS | frozenset(("install", "i", "ci", "add", "lint"))
FG_BUILD_TEST_SCRIPT = "test|build|compile|e2e"
FG_BUILD_TEST_SCRIPT_NAME = re.compile(FG_BUILD_TEST_SCRIPT)
FG_SCRIPT_NAME = re.compile(FG_BUILD_TEST_SCRIPT + "|lint|check|install|verify|ci$")
# A make target that lints or installs, and no build or test: `make lint` is not required. `make check` often runs tests, so it is.
FG_MAKE_LINT_TARGET = re.compile(r"lint|format|fmt|install")
# Each only hands off to a tool that paces its own local run: `phone` and `testflight` call bin/ios-ship, which queues its compile,
# and `merge` calls the merge tool, which waits for the CPU itself (banchi's Makefile).
FG_MAKE_SHIP_TARGETS = frozenset(("phone", "testflight", "merge"))
FG_INTERPRETERS = frozenset(("node", "bash", "sh", "zsh", "ruby", "deno", "pwsh", "powershell"))
FG_TEST_FILE = re.compile(r"(?:^tests?\.\w+$|^test[_-]|[_-]tests?\.\w+$|\.(?:test|spec)\.\w+$|^run[_-]?tests?\.\w+$)")
FG_TEST_DIR = re.compile(r"(?:^|/)tests?/")  # a script kept in a test folder, such as tests/run.sh
# The programs whose lone `-v` prints the version. For pytest, flake8, mypy, pip and most others `-v` is verbose,
# and `pytest -v` runs the tests.
FG_VERSION_V = frozenset((
    "tsc", "node", "npm", "npx", "pnpm", "yarn", "bun", "make", "gmake", "gradle", "gradlew", "mvn", "rspec",
    "eslint", "jest", "vitest", "docker", "ruby", "gem",
))
FG_QUICK_FLAGS = {  # per program, the flags that run nothing: an info read or a dry run
    "xcodebuild": ("-version", "-showsdks", "-help", "-usage", "-list", "-showBuildSettings"),
    "pytest": ("--collect-only", "--co"),
    "py.test": ("--collect-only", "--co"),
    "playwright": ("--list",),
    "gradle": ("--stop",),
    "gradlew": ("--stop",),
    "make": ("-n", "--dry-run", "--just-print", "--recon"),
    "gmake": ("-n", "--dry-run", "--just-print", "--recon"),
}
# PACKAGE_VALUE_FLAGS is the one list of a package manager's flags that take a value. These managers read one of
# its flags as taking no value: pnpm `-w` is --workspace-root and npm `-p` is --parseable.
FG_PACKAGE_BOOL_FLAGS = {"pnpm": ("-w",), "npm": ("-p",)}


def _fg_verb_hit(word: str, args, verbs=FG_VERBS) -> str:
    """The matched text when `word` (a `verbs` program, FG_VERBS by default) runs one of its long verbs, else ''. `docker buildx` and
    `docker compose` count for their `build` verb only. A flag that takes a value is skipped with it."""
    at = 0
    while at < len(args) and args[at].startswith("-"):
        at += 2 if args[at] in FG_VERB_FLAGS.get(word, ()) else 1
    verb = args[at] if at < len(args) else ""
    if verb not in verbs[word]:
        return ""
    if verb in ("buildx", "compose") and args[at + 1:at + 2] != ["build"]:
        return ""
    return word + " " + verb


def _fg_info_read(word: str, args) -> bool:
    """True for a call that runs nothing. `--version`, `--help` and `-h` print and exit, so they count anywhere.
    A lone `-v` counts only for a FG_VERSION_V program, since `pytest -v` runs the tests. A FG_QUICK_FLAGS flag
    counts for its own program only, so `make -n` is quick and `pytest -n 4` is not. The program `npx` or `python -m pytest`
    runs is read as itself. `gradle tasks` lists the tasks."""
    if "--version" in args or "--help" in args or "-h" in args:
        return True
    if word in FG_VERSION_V and list(args) == ["-v"]:
        return True
    if word == "npx" and args and args[0] in FG_QUICK_FLAGS:
        return _fg_info_read(args[0], args[1:])
    if SCRIPT_INTERPRETER.match(word) and "-m" in args:
        at = list(args).index("-m")
        if args[at + 1:at + 2] == ["pytest"]:
            return _fg_info_read("pytest", args[at + 2:])
    if word in ("gradle", "gradlew") and _fg_positional(args) == ["tasks"]:
        return True
    return any(arg in FG_QUICK_FLAGS.get(word, ()) for arg in args)


def _fg_lookup(tokens, at: int) -> bool:
    """True when `tokens[at]` follows `command -v` or `command -V`, which prints where the word is and runs
    nothing. `command` is a COMMAND_WRAPPERS entry, so the resolver has already stepped past it and its flags."""
    start = at
    while start > 0 and tokens[start - 1].startswith("-"):
        start -= 1
    if start == 0 or basename(tokens[start - 1].lstrip("$(")) != "command":
        return False
    return any(not flag.startswith("--") and ("v" in flag or "V" in flag) for flag in tokens[start:at])


class _FgTokens(list):
    quoted = frozenset()


def _fg_clean(tokens):
    """The tokens with the `)` that closes a group cut off each unquoted word, so `(npm test)` reads as
    `npm test`. A word that is only `)` stays. `quoted` is kept for command_indexes."""
    quoted = getattr(tokens, "quoted", frozenset())
    cleaned = _FgTokens(token.rstrip(")") if i not in quoted and token.rstrip(")") else token
                        for i, token in enumerate(tokens))
    cleaned.quoted = quoted
    return cleaned


FG_UNQUEUED_RUNNERS = ("red-run", "caffeinate")


def _fg_skip_ionice(tokens, index: int) -> int:
    """The index of the command `ionice [flags] ...` runs, read through `resolve_command` again, else `index`.
    `ionice` is no entry of COMMAND_WRAPPERS, which would move every rule that reads the command word."""
    while index < len(tokens) and basename(tokens[index]) == "ionice":
        start = _wrapper_flags("ionice", tokens, index + 1)[0]
        at = resolve_command(tokens[start:])
        if at is None:
            break
        index = start + at
    return index


def _fg_positional(args):
    return [arg for arg in args if not arg.startswith("-")]


def _fg_package_positional(word: str, args):
    """The positional words of a package manager's args. A PACKAGE_VALUE_FLAGS flag's value is skipped with it,
    so `npm --prefix web test` reads `test`, unless FG_PACKAGE_BOOL_FLAGS names that flag for this manager."""
    found, at = [], 0
    while at < len(args):
        arg = args[at]
        at += 1
        if not arg.startswith("-"):
            found.append(arg)
        elif arg in PACKAGE_VALUE_FLAGS and arg not in FG_PACKAGE_BOOL_FLAGS.get(word, ()):
            at += 1
    return found


def _fg_test_file(path: str) -> bool:
    """True for a file named as a test, or kept in a `test` or `tests` folder."""
    return bool(FG_TEST_FILE.search(basename(path)) or FG_TEST_DIR.search(path))


def _fg_script_long(word: str, args, modules=FG_PYTHON_MODULES) -> str:
    """The script an interpreter runs when it is a test file, else ''. `-m <module>` names the module instead.
    `node --test` runs node's own test runner."""
    at = 0
    while at < len(args) and args[at].startswith("-"):
        flag = args[at]
        if word == "node" and flag == "--test":
            return flag
        if flag == "-m":
            module = args[at + 1] if at + 1 < len(args) else ""
            return "-m " + module if module in modules and (
                module != "pip" or "install" in args[at + 2:]) else ""
        if flag == "-c":
            return ""
        at += 2 if flag in INTERPRETER_VALUE_FLAGS else 1
    script = args[at] if at < len(args) else ""
    return script if script and _fg_test_file(script) else ""


def _fg_package_hit(word: str, positional, verbs=FG_PACKAGE_VERBS, names=FG_SCRIPT_NAME) -> str:
    """The matched text when an npm, pnpm, yarn or bun call installs, tests, lints or builds, else ''.
    `run <script>` reads the script's name. The other managers also run a script by its bare name."""
    verb = positional[0] if positional else ""
    runs = verb in ("run", "run-script")
    script = positional[1] if runs and len(positional) > 1 else verb
    if verb in verbs or (runs or word != "npm") and names.search(script):
        return word + " " + script
    return ""


# `cpu` mode: the heavy-command read of the CPU brake (hooks/guard_load_brake.py cpu_shell_hit). It uses the same lists, but the
# verdict wrapper's inner command is judged by its own word (`verdict sweep.py` is a recovery call, `verdict pytest` is heavy), and
# these recovery commands are never heavy: the merge tool, git, and `ci-job --lint` or `ci-job --plan` (the lint waits for the CPU inside
# itself and the plan runs nothing). A `ci-job <job>` run of a job's suites is heavy (owner, 22:05 CST Dec 6 2026, "every heavy command").
FG_CPU_RECOVERY_WORDS = frozenset(("git",))
FG_CPU_CI_JOB_EXEMPT = ("--lint", "--plan")
JANITOR_SWEEP_TAIL = "janitor/sweep.py"  # the sweep that frees a full disk (recovery_act)


def _fg_script_path(tokens, at: int) -> str:
    """The script the command at `tokens[at]` runs, with forward slashes, else ''. _script_run reads the python spellings; a shell or
    other fg interpreter runs its first non-flag operand."""
    script = _script_run(tokens, at) or (_script_operand(tokens, at) if program_name(tokens[at]) in FG_INTERPRETERS else "")
    return script.replace("\\", "/")


def _fg_cpu_word(tokens, at: int) -> str:
    """The command word at `tokens[at]` as the CPU read judges it: an interpreter that runs the ci-job script
    (`python3 bin/ci-job x`, `bash bin/ci-job x`) is a ci-job run."""
    word = program_name(tokens[at])
    if word not in CHECK_COMMANDS and _fg_script_path(tokens, at).endswith(CHECK_SCRIPT_TAIL):
        return CHECK_COMMANDS[0]
    return word


def _fg_recovery_word(word: str, args) -> bool:
    """True for git, and for `ci-job --lint` or `ci-job --plan` (the merge tool is read by guard_merge_runs)."""
    return word in FG_CPU_RECOVERY_WORDS or (word == "ci-job" and any(a in FG_CPU_CI_JOB_EXEMPT for a in args))


def recovery_act(argv, depth: int = 0) -> bool:
    """True when a command a wrapper runs, given as its argument list, holds a recovery act the CPU brake exempts: the merge tool,
    git, `ci-job --lint` or `--plan`, or the janitor sweep. The disk stop (hooks/_nowindow.py DiskWatch) never stops such a run: it
    lands or frees what the full disk needs. One recovery segment of a `-c` script spares the whole run, since a stop ends the whole tree."""
    return any(_recovery_segment(segment, depth) for segment in split_segments(shlex.join(argv)))


def _recovery_segment(segment: str, depth: int) -> bool:
    if guard_merge_runs(segment):
        return True
    tokens = segment_tokens(segment)
    if not tokens:
        return False
    tokens = _fg_clean(tokens)
    for start in command_indexes(tokens):
        line, at = _unwrap_runner(tokens, _fg_skip_ionice(tokens, _skip_uv_run(tokens, start)))
        if at >= len(line):
            continue
        if program_name(line[at]) == "verdict":
            at += 1
            if at >= len(line):
                continue
        if (_fg_recovery_word(_fg_cpu_word(line, at), line[at + 1:])
                or _roster_word(line, at, interpreter_only=True, launcher_script=True)  # merge as `python3 bin/merge` or `merge.cmd`
                or _fg_script_path(line, at).endswith(JANITOR_SWEEP_TAIL) or line[at].replace("\\", "/").endswith(JANITOR_SWEEP_TAIL)):
            return True
    index = resolve_command(tokens)
    script = _inner_scripts(tokens, index) if depth < 3 and index is not None else ""
    return any(_recovery_segment(part, depth + 1) for part in split_segments(script)) if script else False


def _fg_make_needs_no_queue(args) -> bool:
    """True when a make call names targets and each one lints, installs or ships (FG_MAKE_SHIP_TARGETS). A redirect ends the words make reads."""
    targets, skip = [], False
    for arg in args:
        if "<" in arg or ">" in arg:
            break
        if skip:
            skip = False
        elif arg in MAKE_VALUE_FLAGS:
            skip = True
        elif not arg.startswith("-") and "=" not in arg and not arg.isdigit():
            targets.append(arg)
    return bool(targets) and all(
        t in FG_MAKE_SHIP_TARGETS or FG_MAKE_LINT_TARGET.search(t) and not FG_BUILD_TEST_SCRIPT_NAME.search(t) for t in targets)


def _fg_word_hit(tokens, at: int, cpu: bool = False, required: bool = False) -> str:
    """The matched text when the command at `tokens[at]` can run long, else ''. `cpu`: see FG_CPU_RECOVERY_WORDS. `required` (with
    `cpu`): a build or test run only, the read of the required compile queue."""
    word, args = program_name(tokens[at]), tokens[at + 1:]
    if cpu:
        word = _fg_cpu_word(tokens, at)
    positional = _fg_positional(args)
    if _fg_info_read(word, args) or _fg_lookup(tokens, at):
        return ""
    if cpu and _fg_recovery_word(word, args):
        return ""
    if not cpu and any(basename(token) in VERDICT_WORDS for token in tokens[:at]):
        return "verdict " + word
    if required:
        if word in FG_QUEUE_EXEMPT or word == "playwright" and positional[:1] != ["test"] or (
                word in ("make", "gmake") and _fg_make_needs_no_queue(args)):
            return ""
        programs, modules, installers, verbs = (
            FG_BUILD_TEST_PROGRAMS, FG_BUILD_TEST_MODULES, FG_BUILD_TEST_INSTALLERS, FG_BUILD_TEST_VERBS)
        package_verbs, names = FG_BUILD_TEST_PACKAGE_VERBS, FG_BUILD_TEST_SCRIPT_NAME
    else:
        programs, modules, installers, verbs = FG_PROGRAMS, FG_PYTHON_MODULES, FG_INSTALLERS, FG_VERBS
        package_verbs, names = FG_PACKAGE_VERBS, FG_SCRIPT_NAME
    if word in programs:
        return word
    if word in FG_VERBS:
        return _fg_verb_hit(word, args, verbs) if word in verbs else ""
    if _roster_word(tokens, at, interpreter_only=True):
        return "" if cpu else "merge"
    if word in FG_PACKAGE_MANAGERS:
        return _fg_package_hit(word, _fg_package_positional(word, args), package_verbs, names)
    if word == "npx" and positional[:1] and (positional[0] in programs or positional[0] == "tsc"):
        return "" if required and (positional[0] in FG_QUEUE_EXEMPT or positional[0] == "playwright" and positional[1:2] != ["test"]
                                   or positional[0] == "tsc" and "--noEmit" in args) else word + " " + positional[0]
    if word in FG_INSTALLERS:
        verb = positional[0] if positional else ""
        if verb in installers.get(word, ()) and (word != "uv" or verb != "tool" and (
                verb != "pip" or positional[1:2] == ["install"])):
            return word + " " + verb
        return ""
    if word == "tsc":
        # A type check writes no build, so the queue does not require it.
        return "" if "-w" in args or "--watch" in args or required and "--noEmit" in args else word
    if _fg_test_file(tokens[at]):  # a test file run directly
        return word
    if SCRIPT_INTERPRETER.match(word) or word in FG_INTERPRETERS:
        script = _fg_script_long(word, args, modules)
        return word + " " + script if script else ""
    return ""


def _fg_tokens_hit(tokens, depth: int, cpu: bool = False, required: bool = False) -> str:
    """The matched text when the one segment `tokens` runs a command that can run long, else ''. A shell's
    `-c` text, `cmd /c` and `pwsh -Command` are read as segments of their own."""
    tokens = _fg_clean(tokens)
    for start in command_indexes(tokens):
        at = _fg_skip_ionice(tokens, _skip_uv_run(tokens, start))
        if at >= len(tokens):   # a redirect-only segment (`> out.txt`) leaves no command word, like check_stage reads it
            continue
        # `red-run <sha> -- <cmd>` and `caffeinate <cmd>` take no queue slot, so the required queue judges <cmd> (wrapped_commands).
        if required and depth < 3 and program_name(tokens[at]) in FG_UNQUEUED_RUNNERS:
            hit = next((found for text in wrapped_commands(tokens, at) for part in split_segments(text)
                        if (found := fg_long_segment(part, depth + 1, cpu=cpu, required=required))), "")
            if hit:
                return hit
        # `compile-queue run -- <cmd>` is as long as <cmd>: the foreground read judges <cmd>. The CPU reads do not, since a queued
        # run waits for the CPU itself and is the remedy they print.
        if not cpu and depth < 3 and program_name(tokens[at]) == "compile-queue":
            inner, start_at = _unwrap_runner(tokens, at)
            hit = _fg_tokens_hit(inner[start_at:], depth + 1) if start_at < len(inner) and inner is not tokens else ""
        else:
            hit = _fg_word_hit(tokens, at, cpu, required)
        if hit:
            return hit
    script = _inner_scripts(tokens, resolve_command(tokens)) if depth < 3 and resolve_command(tokens) is not None else ""
    return next((hit for seg in split_segments(script)
                 if (hit := fg_long_segment(seg, depth + 1, cpu=cpu, required=required))), "") if script else ""


# The short merge tool options, named from MERGE_OPTIONS (hooks/merge_options.py, the one home of the tool's option
# names; importing merge/merge.py for its parser would load the whole tool on each long-capable call). Whether an
# option takes a value is read from build_parser() in merge/merge_args.py: -C/--repo-dir, --session and --head do;
# --ready and --confirm do not. A renamed option drops out of these sets, so the call is refused, never exempt.
FG_MERGE_EXEMPT_FLAGS = frozenset(name for name in MERGE_OPTIONS if name in ("--ready", "--confirm"))
FG_MERGE_EXEMPT_VALUE_FLAGS = frozenset(name for name in MERGE_OPTIONS if name in ("--repo-dir", "--session", "--head")) | {"-C"}


def _fg_merge_exempt(segment: str) -> bool:
    """True when the segment runs a short merge tool call: one PR number, with `--ready`, `--confirm`,
    `--head SHA`, `--session NAME` and `-C PATH` (or `--repo-dir PATH`) in any order. guard_merge's one reader says which
    segment runs the merge tool (a git merge, or merge text in a string or heredoc, is not one). Any other option, such as
    `--lane-lint` (a long local test run), or a value that is missing or starts with `-`, is not exempt."""
    import guard_merge  # Lazy: only a call that can run long pays to load the merge tool reader.
    args = guard_merge.merge_tool_args(segment)
    if not args:
        return False
    number, at = None, 0
    while at < len(args):
        arg = args[at]
        name, equals, value = arg.partition("=")
        if arg in FG_MERGE_EXEMPT_FLAGS:
            pass
        elif equals and name.startswith("--") and name in FG_MERGE_EXEMPT_VALUE_FLAGS:
            if not value or value.startswith("-"):
                return False
        elif arg in FG_MERGE_EXEMPT_VALUE_FLAGS:
            at += 1
            if at >= len(args) or args[at].startswith("-"):
                return False
        elif arg.startswith("-"):
            return False
        elif number is None and arg.isdigit():
            number = arg
        # Any other word is a value split off a substitution (`$(git rev-parse HEAD)`); _fg_merge_inner_hit judges what it runs.
        at += 1
    return number is not None


def _fg_merge_inner_hit(segment: str, depth: int) -> str:
    """The matched text when a command substitution, backtick or process substitution inside a merge tool
    segment runs a long command, else ''. The segment's own words stay exempt; the long part does not.
    A cut too deep to read is judged as a refusal."""
    found, too_deep = _substitutions(segment)
    if too_deep:
        return "merge nested substitution"
    return next((hit for text, _in_message in found[:-1] for part in split_segments(text)
                 if (hit := fg_long_segment(part, depth + 1))), "")


def fg_long_segment(segment: str, depth: int = 0, merge_exempt: bool = True, cpu: bool = False, required: bool = False) -> str:
    """The matched text when one segment can run long, else ''. A short merge tool call is exempt, but a long
    command inside it is not; the other segments of the same call are still judged. merge_exempt=False judges a
    command that already runs in the background, where a merge run is as long as its checks take. `cpu`: the CPU brake's
    heavy read (FG_CPU_RECOVERY_WORDS); a merge tool call is then never heavy, short or long."""
    if cpu and guard_merge_runs(segment):
        return ""
    if merge_exempt and _fg_merge_exempt(segment):
        return _fg_merge_inner_hit(segment, depth)
    tokens = segment_tokens(segment)
    return _fg_tokens_hit(tokens, depth, cpu, required) if tokens else ""


def guard_merge_runs(segment: str) -> bool:
    """True when the segment runs the merge tool (guard_merge's one reader), whatever its options."""
    import guard_merge  # Lazy, as _fg_merge_exempt: only a call that can run long pays to load the merge tool reader.
    return guard_merge.merge_tool_args(segment) is not None


def cpu_heavy_hit(segments) -> str:
    """The matched text when a shell call runs a heavy command, one the CPU brake holds while the CPU is Busy, else ''.
    The foreground long list (fg_long_hit) read in `cpu` mode: the same programs, installers and test files, with no timeout
    clause, and with recovery commands (merge, git, `ci-job --lint` and `--plan`, and the verdict wrapper's sweep) never heavy."""
    return next(iter(cpu_heavy_hits(segments)), "")


def cpu_heavy_hits(segments) -> list:
    """The matched text of each segment that runs a heavy command (cpu_heavy_hit's read), in order; [] when none."""
    return [hit for hit in (fg_long_segment(segment, cpu=True) for segment in segments) if hit]


def queue_required_hits(segments) -> list:
    """The matched text of each segment that runs a build or a test, which the compile queue requires (hooks/guard_load_brake.py
    queue_required_hit), in order; [] when none. The heavy read (cpu_heavy_hits) over the build or test parts of the lists alone."""
    return [hit for hit in (fg_long_segment(segment, cpu=True, required=True) for segment in segments) if hit]


def fg_long_hit(segments, timeout_ms=None) -> str:
    """The matched text when a foreground call can run long, else ''. A `timeout` over FG_LIMIT_MS is long too."""
    if isinstance(timeout_ms, (int, float)) and not isinstance(timeout_ms, bool) and timeout_ms > FG_LIMIT_MS:
        return "timeout %d ms" % timeout_ms
    return next((hit for hit in map(fg_long_segment, segments) if hit), "")


# One lone `mail wait` call, with its plain options: no pipe, chain, redirect, substitution or second line. It is
# the doorbell that wakes an idle session, and a session inside a call is not idle (decision fg-bash-while-bg).
LONE_MAIL_WAIT = re.compile(r"(?:(?:\$HOME|~)?[\w./-]*bin/)?mail[ \t]+wait"
                            r"(?:[ \t]+(?:--(?:interval|max-seconds)(?:[ \t]+|=)\d+|--also(?:[ \t]+|=)[\w./-]+))*")


def background_work_running(transcript) -> bool:
    """True when the session's transcript shows a background command or agent with no terminal notice and no
    TaskStop, a lone `mail wait` aside. False for no transcript, an unreadable one, or a failed import: the rule
    fails open."""
    if not isinstance(transcript, str) or not transcript:
        return False
    try:
        # Loaded by name, and only for a call that can run long. The darwin-arm scan of test_guard reads import
        # statements, and scan_jobs reads one file and never reaches the process-table arms of stall_watch.
        extra = {}
        jobs, _stop = importlib.import_module("stall_watch").scan_jobs(transcript, extra=extra)
        # An agent has no command, so it always counts.
        return any(not LONE_MAIL_WAIT.fullmatch((extra["commands"].get(job) or "").strip()) for job in jobs)
    except Exception:
        return False


# Guard rule triage-bg-job (decision long-jobs-run-in-agents). guard.py calls it for the typed background shell call of
# a main loop. An agent's own calls never reach it, so the agent route is open for each job it blocks.
TRIAGE_BG_REASON = (
    "this session holds lease/triage, and its main loop runs no background shell call: each long job runs in one "
    "agent (ruling own-record-writes-and-long-jobs-leave-triage, owner, 2026-12-31 02:13 CST). Remedy: start one Agent "
    "for this job, and have it run the command in its own foreground. One foreground call stops at 10 minutes: for a "
    "longer job the agent sets run_in_background itself and waits for the completion notice, since an agent's calls "
    "pass this rule. A short call may run in this session's foreground, `merge <pr> --ready` and `--confirm` included. "
    "An agent cannot set a check-in: when it reports on a run that is still open, set the check-in here. The doorbell "
    "passes as one lone call: `~/.claude/bin/mail wait`. If you took the lease for one write only, give it back first: "
    "`~/.claude/bin/lease give back triage`. (decision long-jobs-run-in-agents)")


def triage_bg_hit(tool_input: dict, cwd: str, session_id: str) -> str:
    """The command of a main-loop background shell call that is refused, else "". A lone `mail wait` passes, and so does
    a session that does not hold lease/triage. A lease that cannot be read passes: the rule fails open. The local
    tracking ref is asked first, so a session that does not hold the lease reads no network."""
    command = str(tool_input.get("command") or "").strip()
    if tool_input.get("run_in_background") is not True or LONE_MAIL_WAIT.fullmatch(command):
        return ""
    try:
        import git_reads
        import guard_merge
        import lease
        import own_session
        holder = lease.holder_id(os.environ, session_id)
        role = guard_merge.RECORD_WRITER_TIER  # glossary-ok: RECORD_WRITER_TIER is the existing name
        # The ref is read from its file, so a checkout that never fetched the lease starts no git.
        if not holder or not git_reads.ref_from_files(cwd, own_session.LEASE_TRACKING + role):
            return ""
        if not own_session.lease_held_by(cwd, role, (holder,)):
            return ""
        root = guard_merge._checkout_top(cwd)
        return command if guard_merge._own_role_proved("", role, session_id, root) else ""
    except Exception:
        return ""


FG_BACKGROUND_REASON = (
    "refused in the foreground while background work runs: this call can run long, and this session has a "
    "background command or agent that is still running. A long foreground call holds the session still, so no "
    "notice from that work can be read until it ends (decision fg-bash-while-bg, owner, 2026-11-16 13:47 CST). "
    "Remedy: rerun it with run_in_background and it is allowed. Read its result when its notice arrives. "
    "A session that holds lease/triage gives it to one agent instead (rule triage-bg-job). "
    "A quick call stays in the foreground: when it is quick, drop its timeout to 60000 ms or less, or omit it."
)


# ------------------------------------------------------------------ a tree switch while a background command runs
#
# The second reason of rule fg-bash-while-bg (decision fg-bash-while-bg, section "A tree switch while a background
# command runs"). A background command reads or writes its checkout (a test run, a merge confirm). A checkout, switch
# or reset in that checkout changes the files and the HEAD it reads mid-run, so its verdict or its push is about a
# tree nobody asked about. The call is refused when this session's own background command, a long one (the long forms
# of fg_long_segment, a merge run included), still runs in the checkout the call changes. run_in_background on the
# switch does not exempt it. A call from an agent is not judged, and no transcript allows.
# A checkout or switch passes when it moves nothing: every start point is absent or HEAD/@ (`checkout -b new`,
# `switch -c new`, `checkout --orphan new`, a bare `--detach`), or the call is a path operation (rule shared-tree
# judges those). `switch --orphan` empties the tree, so it is refused. A reset is refused when it names a revision with no path, or
# is --hard, --merge or --keep (rule shared-tree refuses --hard and --keep first); a reset that names a path moves only the
# index. The run's folder is read from its command (guard_core._run_dir), so a `cd T && ...` run counts as running in T.
# The running job is read by stall_watch.job_running: one reader, shared with no other rule yet.
# Cost: no process start. A call that is no checkout, switch or reset reads nothing. One of those reads the transcript
# once (as the foreground reason does), then one stat and one 64-byte read per open long job in the same checkout.
TREE_HEAD_NAMES = frozenset(("HEAD", "@"))
TREE_RESET_FLAGS = frozenset(("--hard", "--merge", "--keep"))
TREE_WORDS = ("checkout", "switch", "reset")

TREE_SWITCH_REASON = (
    "this session's background command still runs in this checkout, and a checkout, switch or reset here changes "
    "its files or its HEAD mid-run, so its verdict or its push would be about a tree nobody asked about "
    "(decision fg-bash-while-bg, incident 2026-12-01 09:43 CST). "
    "Remedy: wait for its completion notice or TaskStop it; to read another revision use "
    "`git show <rev>:<path>`, or use your own worktree."
)


REVISION_SHAPE = re.compile(r"^(?:HEAD|@|FETCH_HEAD|ORIG_HEAD|MERGE_HEAD)(?![\w.-])|[~^:]|@\{|^[0-9a-fA-F]{4,40}$")
REF_FOLDERS = ("refs/heads/", "refs/tags/", "refs/remotes/")


def _names_ref(root: str, word: str) -> bool:
    """True when `word` is a branch, a tag or a remote-tracking branch of the checkout at root, read by stat and one
    read of packed-refs, no process start. A linked worktree's refs sit in the common folder its `.git` file names.
    A checkout that cannot be read answers True: the word then stays a revision, as it was before this read."""
    try:
        gitdir = os.path.join(root, ".git")
        if os.path.isfile(gitdir):
            with open(gitdir, encoding="utf-8", errors="replace") as handle:
                gitdir = _absolute(handle.read().split("gitdir:", 1)[1].strip(), root)
        common = gitdir
        if os.path.isfile(os.path.join(gitdir, "commondir")):
            with open(os.path.join(gitdir, "commondir"), encoding="utf-8", errors="replace") as handle:
                common = _absolute(handle.read().strip(), gitdir)
        if any(os.path.isfile(os.path.join(common, *(folder + word).split("/"))) for folder in REF_FOLDERS):
            return True
        packed = os.path.join(common, "packed-refs")
        if os.path.isfile(packed):
            with open(packed, encoding="utf-8", errors="replace") as handle:
                return any(line.rstrip().endswith(folder + word) for line in handle for folder in REF_FOLDERS)
        return False
    except Exception:
        return True


def _tree_reset_moves(args, root: str = "") -> bool:
    """True when a `git reset` names a revision with no path, or is --hard, --merge or --keep. A reset that names a path
    (`--`, `-p`, `--pathspec-from-file`, a revision then paths, a lone word that is no revision) and a reset to HEAD
    change only the index. A lone word is a revision when it is shaped like one (REVISION_SHAPE) or names a ref of the
    checkout at root, else a path: git's own order."""
    if any(arg in TREE_RESET_FLAGS for arg in args):
        return True
    if "--" in args or "-p" in args or "--patch" in args or any(arg.startswith("--pathspec-from-file") for arg in args):
        return False
    plain = [arg for arg in args if not arg.startswith("-")]
    if len(plain) != 1 or plain[0] in TREE_HEAD_NAMES:
        return False
    word = plain[0]
    if PATH_PREFIX.match(word) or "\\" in word or word.endswith("/"):
        return False
    return bool(REVISION_SHAPE.search(word)) or _names_ref(root, word)


def tree_move_target(subcommand: str, args, root: str = "") -> str:
    """The arguments of a `git checkout`, `git switch` or `git reset` call that changes the files or the HEAD of the
    checkout, else ''. The checkout and switch parse is guard_pointer.parse_head_move, the one parse that
    head_move_target reads too. The difference: a new branch passes when every start point is absent or HEAD/@, and
    `main` is a target like any other. root is the checkout, which a lone `reset` word is read against."""
    if subcommand == "reset":
        return " ".join(args).strip() if _tree_reset_moves(args, root) else ""
    import guard_pointer  # Lazy: only a call that names checkout, switch or reset pays for it.
    parsed = guard_pointer.parse_head_move(subcommand, args)
    if parsed is None:
        return ""
    new_branch, detached, orphan, plain = parsed
    matched = " ".join(args).strip()
    if new_branch or detached:
        if orphan and subcommand == "switch":  # `switch --orphan` empties the tree; `checkout --orphan` keeps its files
            return matched
        return matched if any(word not in TREE_HEAD_NAMES for word in plain) else ""
    target = guard_pointer.lone_branch_target(plain, switching=subcommand == "switch")
    return matched if target and target not in TREE_HEAD_NAMES else ""


def _tree_moves(stripped: str, cwd: str):
    """The checkouts a call changes, as {root folder: 'git <subcommand>'}: each checkout, switch or reset segment, read
    in the folder it runs in (a `git -C`, a `--git-dir`, or the cwd as earlier `cd` segments left it)."""
    import guard_pointer
    moves, here = {}, cwd
    for segment in split_segments(stripped):
        if not segment.strip():
            continue
        words = segment_tokens(segment)
        moved = _segment_cd_target(words) if words else None
        if moved is not None:
            here = _absolute(moved, here)
            continue
        for subcommand, args in git_calls(segment):
            root = _checkout_root_by_stat(guard_pointer.head_root(segment, here))
            if root and tree_move_target(subcommand, args, root):
                moves.setdefault(os.path.normcase(os.path.realpath(root)), "git " + subcommand)
    return moves


def _tree_job_hit(transcript, moves) -> str:
    """The matched text when this session has a long background shell command that still runs in one of the moved
    checkouts, else ''. A background agent, a job with no starting folder and a short command (`sleep`, `mail wait`) do
    not count. Any failure allows."""
    try:
        stall_watch = importlib.import_module("stall_watch")
        extra = {}
        jobs, _stop = stall_watch.scan_jobs(transcript, extra=extra)
        for job_id, (path, _note, logs, started, is_agent, _pause) in jobs.items():
            command, launched = extra["commands"].get(job_id), logs[1]
            if is_agent or not command or not isinstance(launched, str) or not launched:
                continue
            root = _checkout_root_by_stat(_run_dir(command, launched))
            subcommand = moves.get(os.path.normcase(os.path.realpath(root))) if root else None
            if not subcommand:
                continue
            long_hit = next((hit for seg in split_segments(command) if (hit := fg_long_segment(seg, merge_exempt=False))), "")
            if long_hit and stall_watch.job_running(path, started, extra["newest"]):
                return subcommand + " while " + long_hit + " runs"
    except Exception:
        return ""
    return ""


def shell_hit(call) -> None:
    """Refuse (rule fg-bash-while-bg, second reason) a checkout, switch or reset that changes a checkout where this
    session's own long background command still runs. A call from an agent, a call with no transcript and a failed
    read allow. First rule triage-bg-job, on the typed call alone."""
    payload = call.payload or {}
    # The terminal tool's call carries `sent_tool`: the guard made it a background Bash call, and it is none.
    if not payload.get("agent_id") and not payload.get("sent_tool"):
        matched = triage_bg_hit(call.tool_input or {}, call.cwd, call.session_id)
        if matched:
            refuse(call.tool, "deny", "triage-bg-job", TRIAGE_BG_REASON, matched)
    stripped = getattr(call, "stripped", None)
    transcript = call.transcript
    payload = call.payload or {}  # an agent is read as guard.py reads it for the foreground reason: agent_id or agent_type
    if (not stripped or payload.get("agent_id") or payload.get("agent_type") or not isinstance(transcript, str) or not transcript
            or "git" not in stripped.lower() or not any(word in stripped.lower() for word in TREE_WORDS)):
        return
    moves = _tree_moves(stripped, call.cwd)
    matched = _tree_job_hit(transcript, moves) if moves else ""
    if matched:
        refuse(call.tool, "deny", "fg-bash-while-bg", TREE_SWITCH_REASON, matched)


# ------------------------------------------------------------------ a waiter loop over a pattern
#
# THE CONDITION IS READ WHOLE, not only in command position: a negation (`while ! pgrep ...`) or
# a subshell can sit ahead of the poller, the same reason `live_stream_hit` below reads every
# token of its segment rather than only the first.
PATTERN_POLLERS = {"pgrep", "pkill", "lsof"}


def loop_condition_polls_a_pattern(segment: str) -> str:
    """Return the matched tool when a `while`/`until` segment's condition polls a pattern."""
    tokens = segment.split()
    if not tokens or tokens[0] not in ("while", "until"):
        return ""
    for token in tokens[1:]:
        if basename(token) in PATTERN_POLLERS:
            return token
    return ""


PATTERN_POLLER_REASON = (
    "the loop's own condition polls for a process by name or by pattern. That pattern can match "
    "every process whose command line names it, including this session's own wrapper for the "
    "same wait, so the condition can stay true long after the work is done. "
    "Remedy: wait on one pid with `~/.claude/bin/wait-pid PID [--timeout SECS]`, which also takes a job a stall "
    "left behind. " + WAIT_UNTIL_REMEDY + " "
    "To wait for CI, wait for the CI-wake notice that follows gh pr ready."
)


# ------------------------------------------------------------------ one shell trap

# `ln -s` where the link name is a directory that is already there. ln does not fail: it creates the
# link INSIDE that directory (`images/images`), the original is still in place, and the call exits 0.
# A real directory always
# descends, whatever flags. A symlink to a directory descends unless `-n`/`-h`, so `-sf` over one is
# the trap and `-sfn` is the answer. Nothing else is refused: a file or a link to a file either
# fails loudly or, with `-f`, is replaced as asked, and neither loses anything silently. A trailing
# slash, `-t`, and `-T` each say the destination is, or is not, a directory, so each is allowed.
# `-sf` over a link to a file is therefore allowed: it replaces the link, which is what `-f` means.
def ln_descends_hit(segment: str, where: str) -> str:
    """Return the matched text when `ln -s` would create a link inside an existing directory."""
    tokens = segment_tokens(segment)
    if not tokens:
        return ""
    at = resolve_command(tokens)
    if at is None or basename(tokens[at]) != "ln":
        return ""
    symbolic = no_deref = False
    operands = []
    index = at + 1
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if token == "--":
            operands.extend(tokens[index:])
            break
        if token in ("-t", "--target-directory", "--no-target-directory") or token.startswith(
                "--target-directory="):
            return ""
        if token.startswith("--"):
            symbolic = symbolic or token == "--symbolic"
            no_deref = no_deref or token == "--no-dereference"
        elif token.startswith("-") and len(token) > 1:
            if "T" in token[1:] or "t" in token[1:]:
                return ""
            symbolic = symbolic or "s" in token[1:]
            no_deref = no_deref or "n" in token[1:] or "h" in token[1:]
        else:
            operands.append(token)
    if not symbolic or len(operands) != 2:
        return ""
    dest = operands[1]
    if dest.endswith(("/", "\\")) or "$" in dest or "*" in dest:
        return ""
    full = _absolute(os.path.expanduser(dest), where or os.getcwd())
    if not os.path.isdir(full):
        return ""
    if os.path.islink(full) and no_deref:
        return ""
    return "ln -s over an existing directory"


LN_DESCENDS_REASON = (
    "the link name is a directory that already exists, so ln does not replace it: it creates the "
    "link inside it and exits 0, leaving the original where it was. "
    "Remedy: add -n beside -f to replace a link to a directory, check that the path is free first "
    "with a test such as [ -e path ], or end the destination with a slash when you mean a link "
    "inside the directory."
)

# The installer swaps the next line for `INSTALL_ID = "<id>"` at copy time; guard.py compares the
# ids across the modules it loads. In the repo it stays a comment, which counts as a match.
# INSTALL_ID = "uninstalled"
