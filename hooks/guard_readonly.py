"""The guard's readonly family: the readonly-shell-write rule, a shell write by a read-only role.

guard.py is the only entry point, and it calls these checks in its fixed order. Other files reach these names
through `guard`. The rule index, in check order:

  readonly-shell-write
                       deny. A shell call by an agent of a read-only role (`READ_ONLY` in agent_brief.py) that
                       writes a file outside its own session's scratchpad: a redirect to a target that is no null
                       device, `tee`, `touch`, or `mktemp` without `-u`. The same forms in an ssh remote command,
                       where no scratchpad path is exempt. A relative write inside the copy a `red-run` with no
                       `--link` runs passes. A `>` in quotes, a comment or a heredoc body is text.
                       The reason gives the scratchpad remedy. An override lifts it. (guard-guards-mistakes-only)
                       The same rule also refuses a git option that writes a file outside the scratchpad or runs a
                       program (`_git_option_hit`): --output, format-patch without --stdout, archive -o, bundle
                       create, grep -O, --ext-diff and `-c diff.external=` on diff.
                       The same rule also refuses, from `shell_hit`, a git verb of SESSION_HOME_GIT_VERBS that
                       changes files or a branch, or `gh pr checkout`, run by such an agent in a folder that is not
                       its own recorded home, its own red-run folder, the temp folder or its own session's
                       scratchpad, or in a folder the call does not name (a variable). The stash reads and the git
                       reads pass. (decision readonly-agent-moves-no-checkout)
"""
import os
import re
import shlex

import guard_core
from guard_core import (
    GIT_OPT_WITH_VALUE, POWERSHELL_CALL, REDIRECTION, SILENT_WRITE_REDIRECT, _REDIRECT_OPERATOR,
    _segment_git_c_target, basename, command_indexes, dir_before_segment, inner_commands, long_flag_abbrev,
    path_is_inside, primary_checkout, resolve_command, runner_at, segment_tokens, shell_abs, split_segments,
    ssh_remote_script, strip_heredoc_bodies, strip_redirections, walk_quotes, without_closers, wrapped_commands,
)
from guard_frozen import _resolve_vars
from guard_shared_tree import under_session_scratchpad
from guard_write import unquoted_at


# Rule readonly-shell-write. An agent whose type is a READ_ONLY role (hooks/agent_brief.py, the one home) writes no
# file from the shell: not by a redirect, `tee`, `touch` or `mktemp` (not `-u`). Its own session's scratchpad is
# the one place it may write. Over ssh the same forms are judged on the remote command, where the scratchpad
# exemption never applies: that path sits on the other machine. Quotes, comments and heredoc bodies are read as
# the other shell rules read them (`split_segments`, `strip_heredoc_bodies`, `strip_redirections`). Cost: pure
# text work inside the guard call already running; no process, no file.
# A step that can move a `red-run` command out of its copy: `eval`, a sourced file, `env -C`.
_LEAVES_COPY = re.compile(r"(?:^|[;&|({'\"\n]|\b(?:then|do|builtin|command)\s)\s*(?:eval|source|\.)\s|"
                          r"\benv\s[^;&|\n]*?(?<!\S)(?:-\w*C|--chdir)")
READONLY_WRITE_DEPTH = 4          # nested shells, ssh commands and substitutions read; text nested deeper is not judged
READONLY_STREAMS = ("/dev/stdout", "/dev/stderr", "/dev/tty")   # open descriptors and the terminal: no file is written
READONLY_TOUCH_VALUE_FLAGS = ("-d", "-t", "-r", "--date", "--reference")   # `touch` flags that take the next word
RED_RUN_COPY = os.path.abspath(os.path.join(os.sep, "red-run-copy"))   # stands for the folder `red-run` makes


def _red_run_texts(tokens) -> list:
    """The command texts a `red-run` in this segment runs in its copy. With `--link`, which puts a link to a folder of
    the caller's checkout in the copy, there are none: a relative write could go through it. A text that may leave the
    copy (`_LEAVES_COPY`) is left out too."""
    found = []
    for at in command_indexes(tokens):
        word, rest = runner_at(tokens, at)
        if word == "red-run" and "--link" not in rest[:rest.index("--") if "--" in rest else 0]:
            found.extend(text for text in wrapped_commands(tokens, at) if not _LEAVES_COPY.search(text))
    return found


def _null_device(path: str) -> bool:
    """True when `path` writes no file: a null device or a stream. The null devices are SILENT_WRITE_REDIRECT's list,
    narrowed by the tool: NUL and `$null` are PowerShell's, and on Bash `NUL` is an ordinary file name. The streams are
    READONLY_STREAMS."""
    if path in READONLY_STREAMS:
        return True
    if not SILENT_WRITE_REDIRECT.match(">" + path):
        return False
    return POWERSHELL_CALL[0] or path.strip("'\"").lower() != "nul"


READONLY_TEST_LEADS = guard_core.LOOP_KEYWORDS | {"!", "time"}   # words after which a `[[` or `((` still starts a command


def _command_start(text: str, at: int) -> bool:
    """True when `text[at]` starts a command: it opens the text or follows a command separator, an opening
    paren or backquote, or a keyword such as `if` or `!` that itself starts a command. Elsewhere `[[` and `((`
    are ordinary words, as `echo [[ x` shows."""
    before = text[:at].rstrip(" \t")
    if not before or before[-1] in ";&|\n(`":
        return True
    word = re.split(r"[\s;&|(`]", before)[-1]
    return word in READONLY_TEST_LEADS and _command_start(text, len(before) - len(word))


def _comparison_spans(text: str):
    """The (start, end) of each unquoted, closed `[[ ... ]]` test and `(( ... ))` or `$(( ... ))` arithmetic.
    A `>` inside one is a comparison, not a redirect. `[[` and `((` open one only at a command start; `$((` opens
    one anywhere. Bash reads `((` as arithmetic only when the paren after it closes right before the last `)`,
    so `((a) && b)` is two subshells. An opener never closed is no span: its `>` stays a redirect."""
    spans, open_at, depth = [], None, 0
    steps = [(at, bool(quote)) for at, _, quote in walk_quotes(text)]
    # walk_quotes skips the second char of an escape or `$'`: that char keeps the state of the one before it
    quoted = {at + gap for (at, inside), (after, _) in zip(steps, steps[1:] + [(len(text), False)])
              if inside for gap in range(after - at)}
    for at, char in enumerate(text):
        if at in quoted:
            continue
        if open_at is None:
            if text.startswith("[[", at) and text[at + 2:at + 3] in (" ", "\t") and _command_start(text, at):
                open_at, depth = at, -1
            elif text.startswith("((", at) and (text[at - 1:at] == "$" or _command_start(text, at)):
                open_at, depth = at, 1
        elif depth < 0:      # inside [[ ]]
            if text.startswith("]]", at) and text[at - 1] in " \t":
                spans.append((open_at, at + 2))
                open_at = None
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 1 and text[at + 1:at + 2] != ")":
                open_at = None   # the inner paren closed before the end: subshells, not arithmetic
            elif depth == 0:
                spans.append((open_at, at + 1))
                open_at = None
    return spans


def _mask_comparisons(text: str) -> str:
    """The text with each unquoted `>` inside a comparison span (`_comparison_spans`) made a space. The spans are
    found on the whole command, because `split_segments` cuts a test such as `[[ a > b || c ]]` at its `||`."""
    if "[[" not in text and "((" not in text:
        return text
    chars = list(text)
    for start, end in _comparison_spans(text):
        for at in range(start, end):
            if chars[at] == ">" and unquoted_at(text, at):
                chars[at] = " "
    return "".join(chars)


def _redirect_targets(segment: str):
    """The target of each unquoted output redirect in one segment that writes no file (`_null_device`) and is no
    descriptor duplicate (`2>&1`). An input redirect and a heredoc header (`<<`) write nothing. A comparison's `>`
    is already masked (`_mask_comparisons`)."""
    for target, _append in _redirect_writes(segment):
        yield target


def _redirect_writes(segment: str):
    """(target, append) for each redirect `_redirect_targets` counts; `append` is True for `>>`."""
    for found in REDIRECTION.finditer(segment):
        word = found.group()
        if word[0] == "<" or not unquoted_at(segment, found.start()):
            continue
        operator = _REDIRECT_OPERATOR.match(word).end()
        if SILENT_WRITE_REDIRECT.match(word) and _null_device(word[operator:].lstrip("&")):
            continue
        start = found.start() + operator
        target = segment[start:found.end()]
        if re.fullmatch(r"&(?:\d+|-)[)`]*", target):   # `)` closes a subshell or `$(`, it names no file
            continue
        target = target.lstrip("&|")   # `>&FILE` sends both streams, `>|FILE` overrides noclobber
        if not target:                 # a space after the operator: the next word is the file
            target = (segment[found.end():].split() or [""])[0]
        if target[:1] in ("'", '"') and target.count(target[0]) < 2:
            opened = segment.index(target[0], start)
            close = segment.find(target[0], opened + 1)
            target = segment[opened + 1:close] if close > 0 else target[1:]
        else:
            try:
                target = "".join(shlex.split(target.rstrip(")`") or target))
            except ValueError:
                pass
        if target and not _null_device(target):
            yield target, ">>" in word[:operator]


def _mktemp_paths(args):
    """The path a `mktemp` creates, as a list of one, or [] for a dry run (`-u`). '' when the place is the shell's
    own temp folder (no template and no `-p DIR`, `-t`, or a bare `--tmpdir`): no scratchpad exemption names it."""
    names, folder, temp, index = [], None, False, 0
    while index < len(args):
        arg, index = args[index], index + 1
        if arg == "--dry-run" or (arg.startswith("-") and not arg.startswith("--") and "u" in arg[1:]):
            return []
        if arg == "-p" and index < len(args):
            folder, index = args[index], index + 1
        elif arg.startswith("-p") and not arg.startswith("--"):
            folder = arg[2:]
        elif arg.startswith("--tmpdir="):
            folder = arg.split("=", 1)[1]
        elif arg == "--tmpdir" or (arg.startswith("-") and not arg.startswith("--") and "t" in arg[1:]):
            temp = True
        elif not arg.startswith("-"):
            names.append(arg)
    if temp and folder is None:
        return [""]
    if names:
        return [os.path.join(folder, names[0]) if folder else names[0]]
    return [folder or ""]


def _verb_written_paths(verb: str, args):
    """The paths one command word writes when it is `tee`, `touch` or `mktemp`, else []."""
    if verb == "mktemp":
        return _mktemp_paths(list(args))
    if verb not in ("tee", "touch"):
        return []
    paths, skip = [], False
    for arg in args:
        if skip:
            skip = False
        elif verb == "touch" and arg in READONLY_TOUCH_VALUE_FLAGS:
            skip = True
        elif not arg.startswith("-") or arg == "-":
            paths.append(arg)
    return [path for path in paths if not _null_device(path)]


# Rule readonly-shell-write, the git options that write a file or run a program. The verbs that take git's diff
# options, so `--output` and `--ext-diff`; `archive` and `format-patch` take `--output` too.
GIT_DIFF_OPTION_VERBS = ("show", "diff", "log", "diff-tree", "diff-index", "diff-files", "stash", "whatchanged",
                         "range-diff", "reflog", "shortlog", "rev-list", "blame",
                         "annotate", "format-patch", "archive")
GIT_TEXT_VALUE_FLAGS = ("--grep", "-S", "-G", "--author", "--committer")   # the next word is text to search
GREP_VALUE_LETTERS = "efABCm"   # a short `git grep` flag whose value is the rest of the word, or the next word
# The short `-o` of each verb, alone or after flags that take no value, its file joined or the next word.
GIT_SHORT_OUTPUT = {"archive": re.compile(r"-[v0-9]*o(.*)"), "format-patch": re.compile(r"-[knspq]*o(.*)")}


class _GitHit(str):
    """What a git option writes or runs, with the words that name the option in its refusal."""

    def __new__(cls, matched: str, does: str, remedy: str):
        hit = super().__new__(cls, matched)
        hit.detail = (does, remedy)   # fills READONLY_GIT_OPTION_REASON
        return hit


def _grep_runs_pager(args) -> bool:
    """True when `git grep` args hold `-O`, alone or in a flag cluster, or `--open-files-in-pager`."""
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif arg == "--":
            break
        elif arg.startswith("--"):
            if long_flag_abbrev(arg, "--open-files-in-pager", "--op"):
                return True
        elif arg.startswith("-"):
            for at, letter in enumerate(arg[1:], 1):
                if letter == "O":
                    return True
                if letter in GREP_VALUE_LETTERS:
                    skip = at == len(arg) - 1
                    break
    return False


def _git_options(verb: str, args):
    """(flags, outputs) of one git call: `flags` is the name of each long option, `outputs` the (spelling, path) of
    each option that names an output. Text after `--` and the value of a GIT_TEXT_VALUE_FLAGS word are skipped."""
    from guard_checkout import GIT_ACTING_OPTIONS   # loads after this family
    output = GIT_ACTING_OPTIONS[0]
    flags, outputs, index = [], [], 0
    while index < len(args) and args[index] != "--":
        arg, index = args[index], index + 1
        if arg in GIT_TEXT_VALUE_FLAGS:
            index += 1
            continue
        name, joined, value = arg.partition("=")
        short = GIT_SHORT_OUTPUT[verb].fullmatch(arg) if verb in GIT_SHORT_OUTPUT else None
        directory = verb == "format-patch" and long_flag_abbrev(name, "--output-directory", "--output-")
        if short:
            spelled, joined, value = "-o", short.group(1), short.group(1)
        elif directory or long_flag_abbrev(name, output, "--ou"):
            spelled = "--output-directory" if directory else output
        else:
            if name.startswith("--"):
                flags.append(name)
            continue
        if not joined and index < len(args):
            value, index = args[index], index + 1
        outputs.append((spelled, value))
    return flags, outputs


def _git_option_hit(words, folder, outside):
    """The _GitHit of one git call, `words` being those after `git`, that writes a file `outside` accepts or runs a
    program, else ''. `folder` is where git runs, None when the call does not name it."""
    from guard_checkout import GIT_ACTING_OPTIONS
    ext_diff = GIT_ACTING_OPTIONS[1]
    words, configs, index = without_closers(words), [], 0
    while index < len(words) and words[index].startswith("-"):
        if words[index] == "-c" and index + 1 < len(words):
            configs.append(words[index + 1])
        index += 2 if words[index] in GIT_OPT_WITH_VALUE else 1
    if index >= len(words):
        return ""
    verb, args = words[index], words[index + 1:]
    if args in (["-h"], ["--help"]):
        return ""

    def writes(path: str) -> bool:
        return not _null_device(path) and outside(path, folder)

    if verb == "grep" and _grep_runs_pager(args):
        return _GitHit("git grep -O", "runs a pager program through -O (--open-files-in-pager)",
                       "drop the option and read the matches git prints")
    if verb == "bundle":
        named = [arg for arg in args if arg == "-" or not arg.startswith("-")]
        if named[:1] == ["create"] and named[1:2] and named[1] != "-" and writes(named[1]):
            return _GitHit(named[1], "writes a file through `bundle create`",
                           "name `-` to print the bundle, or a file under your session's scratchpad folder")
        return ""
    if verb not in GIT_DIFF_OPTION_VERBS:
        return ""
    flags, outputs = _git_options(verb, args)
    if any(long_flag_abbrev(flag, ext_diff, "--ext") for flag in flags):
        return _GitHit("git %s %s" % (verb, ext_diff), "runs a program through --ext-diff",
                       "drop --ext-diff, or pass --no-ext-diff")
    external = any(key.lower() == "diff.external" and value
                   for key, _, value in (config.partition("=") for config in configs))
    if verb == "diff" and external and "--no-ext-diff" not in flags:
        return _GitHit("git -c diff.external", "runs a program through `-c diff.external=`, the --ext-diff program",
                       "drop the -c setting, or pass --no-ext-diff")
    if verb == "format-patch":
        remedy = "print with format-patch --stdout, or give -o a folder under your session's scratchpad folder"
        # With no output option and no --stdout, the patches land in the folder git runs in.
        landed = outputs or ([] if "--stdout" in flags else [("", "0001.patch")])
    else:
        remedy = "drop the option and read what git prints, or name a file under your session's scratchpad folder"
        landed = outputs
    for spelled, path in landed:
        if writes(path):
            through = "through " + spelled if spelled else "as patch files (format-patch without --stdout)"
            return _GitHit("git %s %s %s" % (verb, spelled, path), "writes a file " + through, remedy)
    return ""


def readonly_write_hit(command: str, cwd: str, session: str, remote: bool = False, depth: int = 0,
                       copy: bool = False) -> str:
    """The path (or the verb) a read-only agent's shell command writes outside its own scratchpad, else ''.
    `remote` reads `command` as the text an ssh call runs on the far side: every write counts there.
    `copy` reads it as the text `red-run` runs in its own copy: a relative path that stays inside it passes."""
    if depth > READONLY_WRITE_DEPTH:
        return ""
    from guard_merge import dir_the_call_names   # loads after this family
    ends = []
    masked = _mask_comparisons(_resolve_vars(strip_heredoc_bodies(command, shells_only=True, per_body=True)))
    segments = split_segments(masked, ends)

    def outside(path: str, where: str) -> bool:
        if remote or not path:
            return True
        full = shell_abs(path, where)
        if not full:
            return True
        # An unread variable may hold an absolute path, so it never counts as a path inside the copy.
        if copy and "$" not in path and "`" not in path and os.path.normpath(full).startswith(RED_RUN_COPY + os.sep):
            return False
        return not under_session_scratchpad(full, session)

    for number, segment in enumerate(segments):
        if not segment.strip():
            continue
        # A folder this call makes counts when `&&` joins the `cd` to the write. In the copy an unknown folder
        # has no fallback: the shell may have left the copy.
        where = (dir_before_segment(segments, number, cwd, ends) or dir_the_call_names(segments, number, cwd, ends)
                 or (None if copy else cwd))
        for target in _redirect_targets(segment):
            if outside(target, where):
                return target
        tokens = segment_tokens(strip_redirections(segment))
        if not tokens:
            continue
        for at in command_indexes(tokens):
            verb = basename(tokens[at]).lower()
            for path in _verb_written_paths(verb, tokens[at + 1:]):
                if outside(path, where):
                    return path or verb
            if verb not in ("git", "git.exe"):
                continue
            # `-C`, and an `env -C` ahead of the segment's own command, name where git runs.
            named = _segment_git_c_target(tokens if at == resolve_command(tokens) else tokens[at:])
            folder = where if named is None else None if "$" in named else shell_abs(named, where)
            hit = _git_option_hit(tokens[at + 1:], folder, outside)
            if hit:
                return hit
        remote_text = ssh_remote_script(tokens)
        copied = _red_run_texts(tokens)
        for text in inner_commands(tokens):
            fresh = text in copied
            hit = readonly_write_hit(text, RED_RUN_COPY if fresh else where, session,
                                     remote or text == remote_text, depth + 1, copy or fresh)
            if hit:
                return hit
    return ""


READONLY_SHELL_WRITE_REASON = (
    "Rule (readonly-shell-write): a read-only agent changes no file outside its own session's scratchpad folder, "
    "and this shell call writes one (a redirect, tee, touch or mktemp), here or over ssh. "
    "Remedy: read with the shell, and write notes only to a file under your session's scratchpad folder; "
    "put any other finding in your report, and the orchestrator assigns the change to a builder. "
    "(decision guard-guards-mistakes-only, guards stop the mistakes Claude makes in normal work)"
)


READONLY_GIT_OPTION_REASON = (
    "Rule (readonly-shell-write): a read-only agent changes no file outside its own session's scratchpad folder and "
    "runs no program through a git option, and this git call %s. "
    "Remedy: %s. "
    "(decision readonly-agent-moves-no-checkout, a read-only agent writes no file in a checkout through git)"
)


# Rule readonly-shell-write, git arm (decision readonly-agent-moves-no-checkout). A read-only agent moves no checkout it
# does not own: a git verb that changes files or a branch (SESSION_HOME_GIT_VERBS, the one list, read from
# guard_checkout and never copied) is refused when it runs in a folder that is none of the agent's own recorded home,
# its own red-run folder, a repo under the temp folder, or its own session's scratchpad. The stash reads
# (STASH_READ_ACTIONS) pass, and so does every git read. `gh pr checkout` switches a branch too, so it is judged the
# same way. A folder named by a variable or a substitution is not shown to be the agent's own, so it is refused. The
# families this reads load after this one, so they are imported when the call runs (as guard_merge does). Cost: text
# work inside the guard call; one git read (the primary checkout) only when such a write of a read-only agent is found
# outside the temp folder and its scratchpad.
def _read_only_agent(payload) -> bool:
    """True when the call is an agent's and its type is a read-only role (READ_ONLY in agent_brief.py), the plugin
    prefix dropped. With no read-only list (the import failed) every agent is judged: fail closed. A duplicate of
    guard.readonly_agent, kept here because a family cannot import guard.py (decision
    readonly-agent-moves-no-checkout)."""
    if not isinstance(payload, dict) or not payload.get("agent_id"):
        return False
    try:
        from agent_brief import READ_ONLY as read_only
    except (Exception, SystemExit):
        read_only = ()
    roles = {role.lower() for role in read_only}
    if not roles:
        return True
    kind = payload.get("agent_type")
    return isinstance(kind, str) and kind.strip().lower().rsplit(":", 1)[-1] in roles


def _foreign_checkout_test(payload, cwd: str, session: str):
    """A predicate `(folder, at) -> bool` for session_home_git_hit: True when `folder` is a place this agent did not
    make. The places it made are the temp folder, its own session's scratchpad, its recorded home and its own
    red-run folder. A "no-record" or "unknown" home status gives no home, so only the other places pass."""
    import tempfile
    from guard_checkout import _own_red_run, agent_worktree_home, drive_form_cwd
    held = []

    def foreign(folder: str, _at) -> bool:
        if path_is_inside(folder, tempfile.gettempdir()) is True or under_session_scratchpad(folder, session):
            return False
        if not held:
            held.append(agent_worktree_home(payload, drive_form_cwd(cwd)))
        status, home, primary = held[0]
        if status == "home" and path_is_inside(folder, home) is True:
            return False
        return not _own_red_run(payload, primary or primary_checkout(folder), folder)
    return foreign


def _git_move_hit(command: str, where: str, foreign, depth: int = 0) -> str:
    """The git or gh command in COMMAND, or in a shell, `eval` or `ssh` text it hands on, that changes files or a
    branch and runs in a folder `foreign` accepts or one the text does not name, else ''."""
    if depth > READONLY_WRITE_DEPTH:
        return ""
    from guard_checkout import session_home_git_hit
    from guard_merge import dir_the_call_names, gh_switches_branch
    command = strip_heredoc_bodies(command, shells_only=True, per_body=True)
    verb = session_home_git_hit(command, where, foreign, by_name=True)
    if verb:
        return "git " + verb
    # No named folder is foreign, so a hit here is a verb in a folder the text does not name.
    verb = session_home_git_hit(command, where, lambda _folder, _at: False, unknown_hits=True)
    if verb:
        return "git " + verb + READONLY_UNKNOWN_FOLDER
    ends = []
    segments = split_segments(command, ends)
    for number, segment in enumerate(segments):
        bare = strip_redirections(segment)
        if gh_switches_branch(bare):
            folder = dir_the_call_names(segments, number, where, ends)
            if not folder:
                return "gh pr checkout" + READONLY_UNKNOWN_FOLDER
            if foreign(folder, folder):
                return "gh pr checkout"
        tokens = segment_tokens(bare)
        wrapped = inner_commands(tokens) if tokens else []
        if not wrapped:
            continue
        here = dir_the_call_names(segments, number, where, ends) or ""   # "": a git move there is in no named folder
        for text in wrapped:
            hit = _git_move_hit(text, here, foreign, depth + 1)
            if hit:
                return hit
    return ""


def shell_hit(call) -> None:
    """Refuse (rule readonly-shell-write) a read-only agent's git verb or `gh pr checkout` that moves a checkout it
    does not own, here or in a substitution. A call with no `agent_id`, and an agent of another role, are never
    judged."""
    raw = getattr(call, "raw", None) or ""
    lowered = raw.lower()
    # A cheap first test only: the parsed tokens decide.
    if ("git" not in lowered and "gh" not in lowered) or not _read_only_agent(call.payload):
        return
    from guard_checkout import drive_form_cwd
    from guard_env import substitution_commands
    where = drive_form_cwd(call.cwd)
    foreign = _foreign_checkout_test(call.payload, call.cwd, call.session_id)
    # `$(( ))` arithmetic runs no command, so its text is left out.
    data = strip_heredoc_bodies(raw, shells_only=True, per_body=True)
    for text in [raw, *substitution_commands(raw, data, arithmetic=False)]:
        hit = _git_move_hit(text, where, foreign)
        if hit:
            guard_core.refuse(call.tool, "deny", "readonly-shell-write", READONLY_GIT_REASON, hit)


READONLY_UNKNOWN_FOLDER = " in a folder the call does not name"


READONLY_GIT_REASON = (
    "Rule (readonly-shell-write): a read-only agent moves no checkout it does not own, and this shell call runs a git "
    "verb or `gh pr checkout`, which changes the files or the branch of one, in a folder that is not your own "
    "worktree, your own red-run folder, the temp folder or your session's scratchpad, or in a folder named by a "
    "variable or a substitution. A switch under another session's test run changes the code that run reads. "
    "Remedy: no switch is needed. Read a file with `git show <rev>:<path>`, a change with "
    "`git diff origin/<base>...origin/<head>`, and history with `git log`. Read a pull request with `gh pr view` or "
    "`gh pr diff`. In a folder of your own, name it literally, not by a variable. A reviewer runs a check on another revision "
    "with `~/.claude/bin/red-run <rev> -- <command>`; any other agent puts the need in its report. "
    "(decision readonly-agent-moves-no-checkout, a read-only agent moves no other session's checkout)"
)


# INSTALL_ID = "uninstalled"
