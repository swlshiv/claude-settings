"""The guard's frozen family: a write to the settings, the hooks or the global CLAUDE.md.

guard.py is the only entry point, and it runs these checks in its fixed order.
Other files reach these names through `guard`.

Rule index:

  frozen-path          deny. Work in the live pin: a git write run in it (see pin_hit), or a
                       write by a relative path after a `cd` into it. guard.py's index holds the config half.
                       (merge-reinstalls-from-main)
"""
import itertools
import os
import re
import shlex

import guard_core
from guard_core import (
    CD_WORDS, GIT_WRITES, HEREDOC_HEADER, POP_WORDS, PS_DOUBLE_QUOTES, PS_SINGLE_QUOTES, PS_STRAIGHT_QUOTES, REDIRECT, SCRIPT_HEADERS,
    PowerShellScript, _expanded, _resolved, _split_heredocs, _strip_heredoc_bodies_unconditionally, basename,
    dir_before_segment, heredoc_delimiter, interpreter_bodies, is_powershell, nested_script, norm, resolve_command,
    dirs_before_segments, segment_dirs, segment_tokens, split_segments, strip_heredoc_bodies,
)
from guard_env import INLINE_HOME, INLINE_UNREAD, _JS_NAME, _quoted_words, _substitutions, script_spots


# ------------------------------------------------------------------ the frozen paths
#
# The harness configuration is the owner's. A session that edits its own settings, its own hooks or
# its own CLAUDE.md can grant itself anything, so those files change through a pull request on the
# clone of claude-settings and in no other way.
#
# THE CLONE ITSELF IS NOT FROZEN. `<clone>/settings.json` is the source that the install script
# copies into the config directory, so it must stay editable. The test is that a path is frozen only
# when it sits under the config directory. A file at the root of the clone does not.
#
# A PROJECT'S OWN `.claude/settings.json`, `.claude/settings.local.json`, and `.claude/hooks/*` are
# a SEPARATE, UNFROZEN set (Decision 7: allowed; no hook runs a report of the edit). They decide only that one project's
# session, the owner is often away from the desk, and the edit is not sensitive enough for a hard
# wall. `is_project_config` answers that question; `is_frozen` never does.
CONFIG_FROZEN_FILES = (
    os.path.normcase("settings.json"),
    os.path.normcase("CLAUDE.md"),
    # The link itself (decision install-hooks-whole): the DIRS entry below covers what is under it, and
    # only this exact name covers a write to the name when the link is absent.
    os.path.normcase(".cs-current"),
)
# This tuple is a literal on purpose, not a read of landed-dirs.txt at the repo root (the
# manifest install.sh reads). A frozen-path list read from a file shrinks
# to nothing when the file is missing or unreadable, which turns a missing file into a silent
# weakening of a security control. This list must not be shrinkable, so it stays hardcoded here.
# lint/check_landed_dirs.py checks by hand that this set and the manifest agree, `state` (below)
# excepted as a documented guard-only extra.
CONFIG_FROZEN_DIRS = (
    os.path.normcase("hooks"),
    os.path.normcase("lint"),
    os.path.normcase("agents"),
    # janitor/sweep.py deletes branches and worktrees. A session must not rewrite a program that
    # deletes things, same reasoning as hooks/lint/agents, so it lands here too (decision
    # janitor-one-machine-wide-sweep, the janitor is one machine-wide sweep).
    os.path.normcase("janitor"),
    # bin/ holds the merge shim that every merge runs. Same reasoning as janitor.
    os.path.normcase("bin"),
    # output-styles/ holds the rules for the main session's replies. A session that could rewrite
    # its own style could loosen those rules, same reasoning as agents/.
    os.path.normcase("output-styles"),
    # docs/design/ holds the house rules builders and reviewers read (decision ux-house-rules). A
    # session that could rewrite them could loosen its own review bar, same reasoning as
    # output-styles/. It is two levels deep, so is_frozen matches an entry as a path prefix.
    os.path.normcase("docs/design"),
    # `state` holds the baseline `hooks/config_watch.py` restores a reverted file from. A session
    # that could rewrite the baseline could launder a cap lift into it, so the store is frozen on
    # the same terms as the hooks themselves. Rule 7 needs only the PATH, never the value, so this
    # covers every shape rule 8 misses for want of a readable value: `cp`, `mv` and `sed -i`
    # included. The two shapes that hide the path from PreToolUse, `python3 -c` and a script file,
    # are not covered here and `config_watch.py` reports a lost baseline as unknown, never clear.
    os.path.normcase("state"),
    # `installs` holds each cloud install generation and `.cs-current` is the link that names the live one
    # (decision install-hooks-whole). Every landed hook, guard module and skill resolves into the live
    # generation, so a write there is a write to a hook by its real path, outside the `hooks` entry above.
    os.path.normcase("installs"),
    os.path.normcase(".cs-current"),
)
# skills/ is NOT frozen whole: a person's own skills under ~/.claude/skills stay writable.
# Only the skills this repo ships are frozen, one name per entry, because a skill's frontmatter
# `allowed-tools` can grant tools without a prompt, so a session that could edit a landed skill
# could grant itself tools the same way it could through a rewritten hook. lint/check_landed_dirs.py
# checks by hand that this set matches the repo's own skills/*/ subdirectories.
CONFIG_FROZEN_SKILLS = (
    os.path.normcase("ci-hygiene"),
    os.path.normcase("compliance-check"),
    os.path.normcase("fresh-prose"),
    os.path.normcase("design-review"),
    os.path.normcase("design-explore"),
    os.path.normcase("impeccable"),
    os.path.normcase("ios-apps"),
    os.path.normcase("plain-english-map"),
    os.path.normcase("project-ops"),
    os.path.normcase("roadmap"),
    os.path.normcase("waiting-page"),
)
# THE LIVE PINNED CHECKOUT IS FROZEN (decision merge-reinstalls-from-main, ruling 1: no work runs in
# the pinned checkout). The links in the config directory load
# from it, so a write there changes what every session runs. The pin's names (LIVE_PIN_SUFFIX, PIN_TREE, PIN_SCRIPT)
# are in hooks/shared_names.py, the one home, which the stale-install hook reads too.
# A folder counts as a pin only when the clone beside it holds the install script that makes the
# pin, so an unrelated `something-live` folder stays editable.
# A stamped worktree is frozen only while the pin link resolves to it: the install tells a person
# to move an older one aside, and prunes them, so those stay writable.
from shared_names import LIVE_PIN_SUFFIX, PIN_SCRIPT, PIN_TREE, PROJECT_FROZEN_FILES  # noqa: E402  the one home, shared with the config watch and the stale-install hook
PROJECT_FROZEN_DIR = "/.claude/hooks/"
# THE MAIN MIRROR IS FROZEN TOO. A cloud install whose session checkout is on a branch takes its files from a mirror of
# main at `$HOME/claude-settings-main`, and the CLAUDE.md pointer names it, so a write there changes what every session
# runs. install.sh's MAIN_MIRROR builds the same name and must stay equal to this one.
MAIN_MIRROR_NAME = "claude-settings-main"

FROZEN_REASON = (
    "Rule (configuration): this file decides what a session is allowed to do, so a session "
    "does not change it. "
    "Remedy: edit the clone of claude-settings and open a pull request. "
    "Run the install script after the merge."
)


PROTECTED_REASON = (
    "Rule (protected path): this repo lists this path as one a session does not write. Why: {why}. "
    "Remedy: change what produces it, or ask the owner to lift the entry in the repo's layout extras file "
    "(decision protected-path)."
)


def protected_reason(path: str) -> str:
    """The deny text for `path`, which `is_protected` matched: the entry's why, cleaned for one printed line."""
    why = guard_core.cap_safe(protected_why(path), 300).strip().rstrip(".") or "the repo lists it"
    return PROTECTED_REASON.format(why=why)


def _literal_resolved(path: str, cwd: str) -> str:
    """Same reading as `_resolved`, but stops short of following a symlink: `..`, a trailing
    slash and case are normalized, the path's own leaf is not.

    `install.sh` lands every frozen file under the config directory as a symlink INTO the clone
    (`~/.claude/hooks/guard.py -> <clone>/hooks/guard.py`). `_resolved`'s realpath follows that
    link and reports a path that has already left the config directory, which is the live-path
    gap `is_frozen` closes by also checking this literal reading.
    """
    return os.path.normcase(os.path.normpath(_expanded(path, cwd)))


def _in_live_pin(target: str) -> bool:
    """True when the path is the pinned checkout, or sits inside it or inside the stamped worktree
    the pin link points at now."""
    while True:
        parent, name = os.path.split(target)
        found = PIN_TREE.fullmatch(name)
        if found:
            clone = os.path.join(parent, found["clone"])
            if os.path.isfile(os.path.join(clone, PIN_SCRIPT)):
                if not found["stamp"]:
                    return True
                pin = os.path.realpath(clone + LIVE_PIN_SUFFIX)
                if os.path.normcase(pin) == os.path.normcase(os.path.realpath(target)):
                    return True
        if not name or parent == target:
            return False
        target = parent


# NO WORK RUNS IN A PIN (decision merge-reinstalls-from-main, ruling 1). A file write is refused above; this half refuses
# the git verbs that move the pin's HEAD, index or files, and a relative write after a `cd` into it. The install moves
# the pin from inside its own process, which no hook judges. A script that writes through a variable is not seen.
# The writes of GIT_WRITES that leave a pin's HEAD, index and files alone: `push` sends refs, `tag` and `config` write
# the clone's shared store, and `init` and `clone` only make a repository. A verb GIT_WRITES gains is refused.
PIN_KEEPS_FILES = frozenset(("push", "tag", "config", "init", "clone"))
PIN_REASON = (
    "Rule (configuration): this checkout is the live pin, which every session runs from, so no work runs in it. "
    "Remedy: work in a clone of your own, or start an agent with `isolation: worktree`."
)


def _is_pin_checkout(folder: str) -> bool:
    """True when FOLDER sits in a checkout the install made: a locked linked worktree under a pin's name, beside the
    clone that holds the install script. The lock is read from the worktree's admin folder, so no process starts."""
    root = guard_core._checkout_root_by_stat(os.path.realpath(folder))
    found = PIN_TREE.fullmatch(os.path.basename(root)) if root else None
    if not found or not os.path.isfile(os.path.join(os.path.dirname(root), found["clone"], PIN_SCRIPT)):
        return False
    try:
        with open(os.path.join(root, ".git"), encoding="utf-8") as handle:
            first = handle.readline().strip()
    except (OSError, UnicodeDecodeError):
        return False   # a `.git` folder is a clone of its own, not a worktree
    return first.startswith("gitdir: ") and os.path.isfile(os.path.join(root, first[len("gitdir: "):], "locked"))


def pin_hit(raw: str, stripped: str, cwd: str) -> str:
    """What a shell command does to a live pin: a git write run in one (GIT_WRITES and
    guard_checkout.OTHER_CHECKOUT_GIT_VERBS, less PIN_KEEPS_FILES), or a write whose path, read
    from the folder a `cd` moved to, is in the pin. Else ''. A call that names no pin reads nothing."""
    if LIVE_PIN_SUFFIX not in raw and LIVE_PIN_SUFFIX not in cwd:
        return ""
    from guard_checkout import OTHER_CHECKOUT_GIT_VERBS, session_home_git_hit   # late: guard_checkout imports this file
    verbs = frozenset(GIT_WRITES + OTHER_CHECKOUT_GIT_VERBS) - PIN_KEEPS_FILES
    verb = session_home_git_hit(stripped, cwd, lambda folder, _at: _is_pin_checkout(folder), verbs)
    if verb:
        return "git " + verb + " in the live pin"
    return shell_write_hit(raw, cwd, lambda path, at: _in_live_pin(_resolved(path, at)), follow_cd=True)


def shell_hit(call) -> None:
    """Rule frozen-path for work in the live pin (`pin_hit`)."""
    matched = pin_hit(call.raw, call.stripped, call.cwd)
    if matched:
        guard_core.refuse(call.tool, "deny", "frozen-path", PIN_REASON, matched)


def _in_main_mirror(target: str) -> bool:
    """True when the path is the main mirror folder directly under the home directory, or inside it."""
    root = os.path.normcase(os.path.normpath(os.path.join(os.path.expanduser("~"), MAIN_MIRROR_NAME)))
    return target == root or target.startswith(root + os.sep)


def is_frozen(path: str, cwd: str) -> bool:
    """True when the path is part of the harness configuration under the config directory, or is
    the live pinned checkout (`_in_live_pin`), or the main mirror (`_in_main_mirror`).

    A path is frozen when EITHER its literal spelling (no symlink followed) OR its fully
    resolved spelling (every symlink followed) sits under the config directory. The literal
    reading catches the LIVE path itself, which `install.sh` lands as a symlink into the clone:
    realpath alone follows that link back out and misses it. The resolved reading keeps
    catching a symlink a session creates ELSEWHERE that points INTO the config directory -- a
    symlink is a spelling of the file it points at, same as rule 8's alias case. Case and a
    trailing slash read the same either way, so a `~`, a forward slash and a backslash all
    still read the same on Windows. A skill under `skills/<name>` freezes the same way: a whole
    shipped skill directory lands as one directory symlink, so the literal reading is what
    keeps it frozen too, while a user's own unlisted skill directory stays unfrozen. A
    project's own `.claude` files are a separate, unfrozen set: see `is_project_config`.
    """
    if not path:
        return False
    try:
        literal = _literal_resolved(path, cwd)
        resolved = _resolved(path, cwd)
        literal_root = os.path.normcase(os.path.normpath(guard_core.config_dir()))
        resolved_root = os.path.normcase(os.path.realpath(guard_core.config_dir()))
    except Exception:
        return False
    if _in_live_pin(literal) or _in_live_pin(resolved):
        return True
    if _in_main_mirror(literal) or _in_main_mirror(resolved):
        return True
    for target, root in ((literal, literal_root), (resolved, resolved_root)):
        if not target.startswith(root + os.sep):
            continue
        rel = target[len(root) + 1:]
        parts = rel.split(os.sep)
        if len(parts) == 1 and parts[0] in CONFIG_FROZEN_FILES:
            return True
        if any(rel.startswith(d + os.sep) for d in CONFIG_FROZEN_DIRS):
            return True
        if len(parts) > 1 and parts[0] == os.path.normcase("skills") and parts[1] in CONFIG_FROZEN_SKILLS:
            return True
    return False


# The part of the frozen set the owner's typed override may open (decision owner-override,
# "The frozen paths an override opens"). Everything else in the frozen set stays shut to every override.
OVERRIDE_OPENS_FILES = tuple(os.path.normcase(name) for name in ("settings.json", "CLAUDE.md"))
OVERRIDE_OPENS_DIRS = tuple(os.path.normcase(name) for name in ("hooks", "lint", "agents", "janitor", "state"))
# The stores of the owner's grants, under `state`, and the load brake's mode that he types (override.brake_mode_path). A
# session that could write one could grant itself an override, and a grant comes only from words the owner typed, so no
# override opens these.
GRANT_STORES = (("state", "override"), ("state", "relay"), ("state", "brake-mode.json"))


# A spelling the shell still expands or unescapes. The guard cannot tell which path it names, so no override opens it.
_UNREAD_SPELLING = re.compile(r"[*?\[{$`]" + ("" if os.sep == "\\" else r"|\\"))
FROZEN_LINK_HINT = " This name is a link, and the edit tools refuse a link, so no override opens the name. The owner's override opens the file it points at, which `readlink -f` prints."


def _config_rel(target: str) -> str:
    """The path of `target` below the config directory, '' for the directory itself, None when it sits outside."""
    for root in (os.path.normcase(os.path.normpath(guard_core.config_dir())),
                 os.path.normcase(os.path.realpath(guard_core.config_dir()))):
        if target == root:
            return ""
        if target.startswith(root + os.sep):
            return target[len(root) + 1:]
    return None


def _override_opens(rel: str) -> bool:
    parts = rel.split(os.sep)
    return parts[0] in OVERRIDE_OPENS_DIRS if len(parts) > 1 else parts[0] in OVERRIDE_OPENS_FILES


def _live_roots():
    """The folders the installed links lead into: the live install's own, or a clone's."""
    config = guard_core.config_dir()
    return {os.path.normcase(root) for root in (
        os.path.dirname(os.path.realpath(os.path.join(config, "settings.json"))),
        os.path.dirname(os.path.dirname(os.path.realpath(os.path.join(config, "hooks", "guard.py")))))}


def _opened_link_target(resolved: str) -> bool:
    """True when `resolved` is the file that an opened installed path links to. The install links each file, and the edit
    tools refuse a link, so an edit names the target. The target's own folder gives the relative path, and the
    installed name at that path must lead back to the same file, or be absent, as for a new file."""
    config = guard_core.config_dir()
    for root in _live_roots():
        if resolved.startswith(root + os.sep):
            rel = resolved[len(root) + 1:]
            installed = os.path.join(config, rel)
            if _override_opens(rel) and (os.path.normcase(os.path.realpath(installed)) == resolved
                                         or not os.path.lexists(installed)):
                return True
    return False


def is_never_opened(path: str, cwd: str) -> bool:
    """True when the path is frozen and no override opens it. An opened path is one of OVERRIDE_OPENS by its installed
    name, or the file such a name links to. Neither spelling may sit in a grant store."""
    if not is_frozen(path, cwd):
        return False
    try:
        if _UNREAD_SPELLING.search(path):
            return True
        literal, resolved = _literal_resolved(path, cwd), _resolved(path, cwd)
        rels = [_config_rel(literal), _config_rel(resolved)]
        for rel in rels:
            # Lower case on every platform: a macOS disk reads `state/Override` as the store.
            parts = tuple(rel.lower().split(os.sep)) if rel else ()
            if any(parts[:len(store)] == store for store in GRANT_STORES):
                return True
        folder = _opened_folder(path, cwd)
        return not (rels[0] and _override_opens(rels[0]) or _opened_link_target(resolved)
                    or folder and folder != os.path.normcase("state"))
    except Exception:
        return True


def left_to_frozen(path: str, cwd: str) -> bool:
    """True when the path is frozen and an override opens it, so a rule that runs before frozen-path leaves it to that rule."""
    return is_frozen(path, cwd) and not is_never_opened(path, cwd)


def is_opened_link(path: str, cwd: str) -> bool:
    """True when the path is an installed link that an override would open, but for the edit tools' refusal of a link."""
    try:
        return (is_frozen(path, cwd) and os.path.islink(_literal_resolved(path, cwd))
                and not is_never_opened(path, cwd))
    except Exception:
        return False


def _opened_folder(path: str, cwd: str):
    """'' when the path is the config directory or the live install's folder, the name when it is one of the
    OVERRIDE_OPENS_DIRS in either, else None. A copy into such a folder, or its removal, writes the frozen files it holds."""
    literal, resolved = _literal_resolved(path, cwd), _resolved(path, cwd)
    rels = [_config_rel(literal)]
    for root in _live_roots():
        # A clone the links lead into is a work tree, and its files are not frozen.
        if (resolved == root or resolved.startswith(root + os.sep)) and is_frozen(os.path.join(root, "hooks", "_"), cwd):
            rels.append(resolved[len(root) + 1:])
    return next((rel for rel in rels if rel in ("",) + OVERRIDE_OPENS_DIRS), None)


_MAKES_LINK = re.compile(r"\bln\b|\bmklink\b|\bSymbolicLink\b|\bJunction\b|(?-i:\bcp\b[^\n;|&]*\s(?:-[A-Za-z]*[ls]|--l|--sy))", re.IGNORECASE)


_COPIES = ("cp", "mv", "rsync", "install")
_REMOVES = ("rm", "rmdir", "shred", "mv")
# Endings no installed file has: a `find` that removes only such names removes none of them.
_LEFTOVER = re.compile(r"(?:.*[^\w])?(?:pyc|pyo|tmp|swp|bak|orig|DS_Store|__pycache__)")
# The words of an inline script that copy, move or remove a whole folder.
_WHOLE_FOLDER = re.compile(r"\b(?:copytree|rmtree|move|rename|renames|replace|cp|cpSync|rm|rmSync|rmdir|rmdirSync|renameSync)\b")
_FIND_REMOVES = ("rm", "rmdir", "shred", "mv", "truncate", "sed", "perl", "tee")


def _only_leftovers(words) -> bool:
    """True when a `find` removes only names that match _LEFTOVER: such a `-name` stands before the first action, no `-o`
    or `!` widens it, and each command it runs names no path but the one found."""
    acts = [at for at, word in enumerate(words) if word == "-delete" or word.startswith(("-exec", "-ok"))]
    names = [words[at + 1] for at in range(acts[0] if acts else 0) if words[at] in ("-name", "-iname")]
    if not any(map(_LEFTOVER.fullmatch, names)) or {"-o", "-or", "!", "-not", ","}.intersection(words):
        return False
    for at in acts:
        run = [] if words[at] == "-delete" else list(
            itertools.takewhile(lambda word: word not in (";", "\\;", "+"), words[at + 2:]))
        if any(word != "{}" and not word.startswith("-") for word in run):
            return False
    return True


def _folder_write(verb: str, words, where: str, named, shut_folder) -> str:
    """The word of one command that writes the frozen files of a folder, or a frozen file by its place as the destination,
    else ''. `words` follow the command name `verb`. `named(path, where)` tells a frozen file, and `shut_folder(rel)`
    whether a write into the opened folder `rel` counts. A copy out of a folder, a listing and a `chmod` of it write none of
    its files."""
    if verb == "dd":
        return next((word[3:] for word in words if word.startswith("of=") and named(word[3:], where)), "")
    if verb == "find":
        runs = [words[at + 1] for at, word in enumerate(words[:-1]) if word in ("-exec", "-execdir", "-ok", "-okdir")]
        if "-delete" not in words and not any(basename(run) in _FIND_REMOVES for run in runs):
            return ""
        if _only_leftovers(words):
            return ""
        walked = itertools.takewhile(lambda word: not word.startswith("-"), words)
        return next((word for word in walked if _folder_counts(word, where, shut_folder)), "")
    if verb not in _COPIES + _REMOVES:
        return ""
    operands, dest = [], None
    rest = iter(words)
    for word in rest:
        if verb != "rsync" and word in ("-t", "--target-directory"):
            dest = next(rest, None)
        elif word.startswith("--target-directory="):
            dest = word.split("=", 1)[1]
        elif verb == "install" and word in ("-m", "-o", "-g", "--mode", "--owner", "--group"):
            next(rest, None)
        elif not word.startswith("-"):
            operands.append(word)
    if verb in _COPIES and dest is None and len(operands) > 1:
        dest = operands.pop()
    if verb in _REMOVES:
        for word in operands:
            if _folder_counts(word, where, shut_folder):
                return word
    if verb not in _COPIES or dest is None or dest.startswith(("$", "`")):
        return ""
    rel = _opened_folder(dest, where)
    if rel is None:
        return dest if named(dest, where) else ""
    # Into the config folder itself, only a source of an opened name lands on one. `dir/.` and `dir/*` may hold any name.
    opened = OVERRIDE_OPENS_FILES + OVERRIDE_OPENS_DIRS
    lands = bool(rel) or verb == "rsync" and any(word.endswith("/") for word in operands) or any(
        os.path.normcase(basename(word.rstrip("/\\"))) in opened + (".", "*") for word in operands)
    return dest if lands and shut_folder(rel) else ""


def _folder_counts(path: str, where: str, shut_folder) -> bool:
    rel = _opened_folder(path, where)
    return rel is not None and shut_folder(rel)


def frozen_write_hit(raw: str, cwd: str, never_opened: bool = False) -> str:
    """The frozen path a shell command writes, else ''. With `never_opened`, only a path no override opens.

    The first read is the frozen rule's own, over the whole frozen set. The others read more write forms, for the names
    of OVERRIDE_OPENS under the config directory alone: a relative path after a `cd`, the forms of the protected-path
    rule, a folder as the target, `dd of=`, and an inline python or node script. settings.json once refused some of
    these by its own entries, which no override could lift."""
    shell_text = strip_heredoc_bodies(raw, shells_only=True, per_body=True)   # a script fed to an interpreter is data here
    makes_link = bool(_MAKES_LINK.search(raw))

    def shut(path, where):
        # A shell write of the config settings names no result to judge, so the agent model cap could move unseen.
        # A new link could lead a later write of the same command into a grant store.
        mixed = os.sep == "\\" and "\\" in path and "/" in path   # Git Bash drops the backslash that Windows reads as a separator
        return is_frozen(path, where) and (makes_link or mixed or is_never_opened(path, where)
                                           or basename(path).lower() == "settings.json")
    predicate = shut if never_opened else is_frozen
    hit = shell_write_hit(raw, cwd, predicate, _holds_frozen, leaves_cwd=True)
    if hit:
        return hit

    def shut_folder(rel):
        return not never_opened or makes_link or rel in ("", os.path.normcase("state"))

    def named(path, where, verb=""):
        # `_folder_write` reads a copy: its sources are only read. The empty word stands for a `cp` source or a script.
        # A path that starts at an unread variable may be anywhere.
        path = _unquoted(path)
        if verb in ("cp", "install") or not path or path.startswith(("$", "`")):
            return False
        try:
            rel = _config_rel(_literal_resolved(path, where))
        except Exception:
            return False
        if rel and _override_opens(rel):
            return predicate(path, where)
        return is_frozen(path, where) and _opened_link_target(_resolved(path, where)) and predicate(path, where)

    def in_script(path, where, script):   # a script's `rmtree` or copy names a folder, with no command to read
        try:
            folder = _opened_folder(path, where) if path else None
            # The config folder itself counts for a whole-folder call, or when the script says an opened name.
            if folder == "" and not (_WHOLE_FOLDER.search(script)
                                     or any(name in script for name in OVERRIDE_OPENS_FILES + OVERRIDE_OPENS_DIRS)):
                folder = None
            return folder is not None and shut_folder(folder) or named(path, where)
        except Exception:
            return False
    hit = _shell_write_hit(shell_text, cwd, named, lambda path, where: False, follow_cd=True, command_position=True,
                           predicate_command=True, script_data=True, protected=True)
    if hit:
        return hit
    try:
        ends = []
        segments = split_segments(_resolve_vars(shell_text), ends)
        for segment, folder in zip(segments, segment_dirs(segments, cwd, ends)):
            tokens = segment_tokens(segment)
            index = resolve_command(tokens) if tokens else None
            if index is not None:
                where = folder or cwd
                hit = _folder_write(basename(tokens[index]), [str(word) for word in tokens[index + 1:]], where, named, shut_folder)
                if hit:
                    return hit
        for kind, script, where in interpreter_scripts(raw, cwd, follow_cd=True):
            def judged(path, at, script=script):
                return in_script(path, at, script)
            hit = (_py_hit(script, where, judged, protected=True) if kind == "py"
                   else _js_hit(_js_with_home(script), where, judged))
            if hit:
                return hit
    except Exception:
        return ""   # as interpreter_write_hit: a crash of the scan never skips the rules after it
    return ""


def is_project_config(path: str, cwd: str) -> bool:
    """True when the path is a project's own `.claude/settings*.json` or `.claude/hooks/*`.

    Decision 7: allowed in any checkout, never refused. The caller logs the edit as `noted` under
    rule `config-edit` instead of refusing it.
    """
    if not path:
        return False
    try:
        target = _resolved(path, cwd)
    except Exception:
        return False
    posix = norm(target)
    if any(posix.endswith(name) for name in PROJECT_FROZEN_FILES):
        return True
    return PROJECT_FROZEN_DIR in posix


# Commands that change a file named in their arguments. `mv` stays on the list even when the frozen
# path is its source, because guessing wrong on `mv` loses the file. `cp` FROM a frozen path to a
# path outside the frozen set only reads it, and is allowed (`_copy_reads`). Deliberate over-blocking elsewhere, narrow in scope.
#
# The list holds the PowerShell cmdlets (`Set-Content`, `Out-File`, `Add-Content`, `Remove-Item`) as
# well as the POSIX commands. Matching folds case, as PowerShell does.
_MUTATING_WORDS = (
    r"rm|mv|cp|chmod|truncate|tee|install|ln"
    r"|set-content|add-content|clear-content|out-file|new-item|remove-item|move-item|copy-item"
    r"|rename-item|set-itemproperty|ri|rd|rmdir|del|erase|move|copy|ren"
)
MUTATING_COMMAND = r"\b(?i:" + _MUTATING_WORDS + r")\b"

# The protected-path rule reads more write forms than the other rules do. They count only when its caller passes
# `protected=True`: that rule, and frozen_write_hit for the installed names an override opens.
# The extra verbs join MUTATING_COMMAND's list in PROTECTED_MUTATING_COMMAND.
_PROTECTED_WORDS = r"touch|rsync|unlink|shred"
PROTECTED_MUTATING_COMMAND = r"\b(?i:" + _MUTATING_WORDS + "|" + _PROTECTED_WORDS + r")\b"


# A command that hands its arguments to another program, so a mutating word in them may run.
_RUNS_ITS_ARGUMENTS = {"find", "eval", "exec", "pwsh", "powershell", "cmd"}


def _mutates_as_command(command: str, words, protected: bool = False) -> bool:
    """True when the segment's own command (`command`, its resolved name) changes the files it names:
    a word of MUTATING_COMMAND or a `mv` or `rm` of the version control tool. A command that runs its
    arguments counts too, as it always did, so `find -exec rm` stays seen. A shell `-c` script is read at
    its own command positions, so `bash -c "pytest -k install t.py"` reads and `bash -c "rm x"` writes.
    `protected` adds the forms only the protected-path rule reads: PROTECTED_MUTATING_COMMAND's verbs and the
    version control tool's `restore` and `checkout`."""
    if command in guard_core.INLINE_SCRIPT_SHELLS:
        return _script_mutates(guard_core.inline_script([command, *words]), protected)
    if command in _RUNS_ITS_ARGUMENTS:
        return True
    if command == "git":
        rest = [word for word in words if not word.startswith("-")]
        if any(word in ("mv", "rm") for word in rest[:2]):
            return True
        if protected and "restore" in rest[:2]:   # `git restore --staged` alone rewrites the index, never the working tree
            staged = any(word in ("--staged", "-S") for word in words)
            return not staged or any(word in ("--worktree", "-W") for word in words)
        # `checkout <path>` and `checkout <tree> <path>` need no `--`; `-b` names a new branch, which no path is
        return protected and "checkout" in rest[:2] and not any(word in ("-b", "-B", "--orphan") for word in words)
    return bool(re.fullmatch(PROTECTED_MUTATING_COMMAND if protected else MUTATING_COMMAND, command))


# A character that lets a script run text the segment split cannot see: a substitution, a group, a brace,
# or a backslash (an escaped quote or separator the split would read wrongly).
_SCRIPT_RUNS_HIDDEN = re.compile(r"[$`(){}\\]")


def _script_mutates(script: str, protected: bool = False) -> bool:
    """True when a `sh -c` script may change files through a command of its own. No script found, or one
    with a substitution or group in it, counts as a write, as it always did."""
    if not script or _SCRIPT_RUNS_HIDDEN.search(script):
        return True
    for segment in split_segments(script):
        command, rest = _segment_command([_unquoted(word) for word in _quoted_words(segment, True)])
        # `sed -i` is no mutating word: `writes_to` reads it by its own pattern, so it must get that far.
        if _mutates_as_command(command, rest, protected) or (
                command == "sed" and any(re.match(r"-[a-z]*i\b|--in-place", word) for word in rest)):
            return True
    return False


# The forms below count only for the protected-path rule (`protected=True`). `%s` takes the escaped path.
# `sed -i`, `sed --in-place` and `perl -pi` rewrite the file they name; `sort -o` and `sort --output` write theirs.
_IN_PLACE_FLAG = r"(?:(?<![\w-])-[A-Za-z]*i\b|--in-place\b)"
_IN_PLACE_EDIT = r"\b(?:sed|perl)\b[^\n;|&]*" + _IN_PLACE_FLAG + r"[^\n;|&]*%s"
_SORT_OUTPUT = r"\bsort\b[^\n;|&]*(?:\s-[A-Za-z]*o|\s--output[=\s])\s*['\"]?%s"
# The version control tool's `restore <path>` and `checkout [<tree>] <path>` overwrite the working tree file.
_GIT_PATH_WRITE = r"\bgit\b[^\n;|&]*\b(?:restore|checkout)\b[^\n;|&]*%s"
# A `find` that names the path and deletes, or runs a mutating command, writes what it walks. The path may stand
# anywhere in the command (`find . -path ./fixtures/a -exec rm {} +`).
_FIND_WRITES = (r"\bfind\b(?=[^\n;|&]*%s)[^\n;|&]*\s-(?:delete\b|(?:exec|execdir|ok|okdir)\s+(?:"
                + PROTECTED_MUTATING_COMMAND + r"|(?:sed|perl)\b[^\n;|&]*" + _IN_PLACE_FLAG + r"))")


def writes_to(path: str, cmd: str, command=None, words=(), protected: bool = False) -> bool:
    """True when the command looks like it writes to the path, rather than merely naming it.

    Two ways to write a named file from a shell: redirect onto it, or hand it to a command that
    mutates its arguments. Everything else is a mention.

    Reading the TARGET of the redirect is what separates
    `echo x > .claude/settings.json` from `cat .claude/settings.json 2>/dev/null`. The second
    redirects to the null device. It is also what stops a redirect elsewhere on the line from
    counting as a write to a path named in a comment.

    `protected` also reads the forms only the protected-path rule counts (decision protected-path).
    """
    target = re.escape(path)
    # With `protected`, `> settings.json.bak` writes another file than `settings.json`.
    if re.search(r"\d?>>?\s*['\"]?" + target + (r"(?![\w.~-])" if protected else ""), cmd):
        return True
    # `command` is the segment's resolved command name, given by a caller that reads a mutating
    # word only in command position (`grep -n install tests/x.py` reads, never writes).
    if command is not None and not _mutates_as_command(command, words, protected):
        if command == "sed" and re.search(r"\bsed\b[^\n;|&]*-i\b[^\n;|&]*" + target, cmd):
            return True
        return protected and command in ("sed", "perl", "sort") and bool(
            re.search((_SORT_OUTPUT if command == "sort" else _IN_PLACE_EDIT) % target, cmd))
    if protected:
        if command == "rsync":   # only the destination, the last operand, is written
            operands = [word for word in words if not word.startswith("-")]
            return bool(operands) and operands[-1] == path
        if re.search(_GIT_PATH_WRITE % target, cmd) or re.search(_FIND_WRITES % target, cmd):
            return True
        if re.search(PROTECTED_MUTATING_COMMAND + r"[^\n;|&]*" + target, cmd):
            return True
        return any(re.search(form % target, cmd) for form in (_IN_PLACE_EDIT, _SORT_OUTPUT))
    if re.search(MUTATING_COMMAND + r"[^\n;|&]*" + target, cmd):
        return True
    if re.search(r"\bsed\b[^\n;|&]*-i\b[^\n;|&]*" + target, cmd):
        return True
    return False


# VARIABLE INDIRECTION. In `D=~/.claude/state/handoff/x.md; ...; cp "$S/handoff.md" "$D"` the parse
# sees only the word `$D`. `_resolve_vars` (called first by `_shell_write_hit`, which feeds the frozen
# and project-config checks) reads the command once, left to right, as the shell reads it: it splits
# the text into words and quoted spans, keeps a table of simple assignments, and reads each `$D` or
# `${D}` as the value current at that point. The table holds `D=v` at a command's start (a value is
# the whole shell word, so `WT="$BASE"/../lane` is one path), the arguments of `export`, `declare`,
# `typeset`, `local` and `readonly` (`export A=1 D=v`), and a PowerShell assignment: `$D = v` or `$D =v`
# anywhere, and `$D=v`, `$D='v'` or `$D= v` at a statement's start only, so a bash `echo $D=x` sets
# nothing. A backslash-newline joins two lines, so it reads as a blank. The text keeps its type: a
# PowerShell text (a `pwsh -c` script, `PowerShellScript`, or any text in a PowerShell call) comes back
# PowerShell, so a later reader judges it by the same rules. In PowerShell text a smart quote U+2018 to
# U+201E is a quote (`_straight`): the words are read as if it were its ASCII twin, and the result
# keeps the smart quote as written, so the scan for text that is no data still sees it. The last assignment
# wins, `unset D` clears it, a use before the assignment stays as written, and single quotes do not
# expand. An unassigned variable stays unresolved and allowed. `$HOME` reads as `~`:
# `os.path.expandvars` leaves it literal when HOME is unset (the Windows default), so a literal
# `$HOME/.claude/...` target was allowed.
# Text is not code, and code is not text. An assignment inside double quotes or after a `#` comment
# is text, and a lone apostrophe in double quotes opens no span, because quotes are read in pairs
# from the left. An unmated quote is one ordinary character, so the text after it is still read as
# code, the fail-closed side: a variable read as code resolves, one read as text stays as written.
# Every heredoc body is read alone, whatever its delimiter, so its quotes never pair with a quote
# after it and its assignments end with it. A header with no closer (its body was dropped before this
# read, or it runs to the end) is read on as code at the same level, so blocks in a row nest nothing;
# past `_NEST_LIMIT` a nested body is read inline as code too. The body of `$(...)` or backticks is a
# command even inside double quotes, and so is the argument of `eval "..."`. A prefix assignment
# (`S=x cmd "$S"`) sets the variable for that one command and the environment of the child it starts:
# the command's own words and all later text see the value from before it, and its heredoc body sees
# the new one. `env S=x cmd` gives the child the same. A verbatim body (`<<'EOF'`) is the child's text,
# so it sees each new value; the parent expands any other body, so it sees only names the table lacks.
# A subshell `( ... )`, `$( ... )` or backtick pair gives its assignments back where it ends.
# A redirect (`>/dev/null`, `2>f`, `<<'EOF'`) and the name after `function` leave the command's start
# as it was, so `D=x >/dev/null` still sets D. An unquoted `$D` whose value holds two words is an
# ambiguous redirect target that writes nothing, so it stays as written there (unless IFS is set).
# RESIDUAL GAP: a value from `$(...)`, backticks, `read`, `${D:-x}`, a loop variable, `eval '...'`, or
# an interpreter (`python -c`) is not resolved, nor is a variable set in a different tool call. An
# assignment in a pipeline stage or a background job (`D=x | cat`, `D=x &`) is kept here, though the
# shell runs it in a subshell and keeps nothing, so a later `$D` can read a value the shell does not.
# An escaped `\$D` in an unquoted heredoc body reads the parent's value, not the child's.
# Fixing these needs a shell parser, not this one pass.
_WORD_STOP = frozenset(" \t\r\n;&|()`")
_ASSIGN_WORD = re.compile(r"([A-Za-z_]\w*)(\+?)=")
_VAR_USE = re.compile(r"\$(?:([A-Za-z_]\w*)|\{([A-Za-z_]\w*)\})")
_PS_NAME = re.compile(r"\$[A-Za-z_]\w*")
_PS_EQUALS = re.compile(r"[ \t]*=(?!=)[ \t]*")
_PS_ASSIGN = re.compile(r"\$([A-Za-z_]\w*)=(?!=)")
_BLANKS = re.compile(r"[ \t]*")
# `env` options whose next word is their argument, not the command or an assignment.
_ENV_ARGUMENT_OPTIONS = frozenset(("-u", "--unset", "-C", "--chdir", "-S", "--split-string"))
# A redirect operator at the start of a word (`>`, `>>`, `2>`, `>&`, `>|`, `<`, `<&`, `<>`).
_REDIRECT_OP = re.compile(r"\d*(?:>>|>&|>\||<&|<>|[<>])")
# Whitespace between two non-blank characters: the shell splits such a value into two words.
_TWO_WORDS = re.compile(r"[^ \t\n][ \t\n]+[^ \t\n]")
# Words after which the next word is still a command's start (`{ D=x; }`, `then D=x`, `eval D=x`).
_COMMAND_STARTERS = frozenset((
    "{", "!", "if", "then", "elif", "else", "do", "while", "until", "time", "eval", "function"))
_DECLARERS = frozenset(("export", "declare", "typeset", "local", "readonly"))
# Quotes nested in `$(...)` nested in quotes, or heredoc in heredoc; a deeper quoted body reads as plain
# text, a deeper heredoc body as code at the cap's level. It bounds the reader's recursion.
_NEST_LIMIT = 20


def _subst_end(text: str, j: int, depth: int) -> int:
    """Index of the `)` that ends the `$(` body starting at `j`, or -1 when it has no mate."""
    if depth > _NEST_LIMIT:
        return -1
    level, n = 1, len(text)
    while j < n:
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == "'":
            j = text.find("'", j + 1)
            if j < 0:
                return -1
        elif c == '"':
            j = _dq_end(text, j + 1, depth + 1)
            if j < 0:
                return -1
        elif c == "(":
            level += 1
        elif c == ")":
            level -= 1
            if level == 0:
                return j
        j += 1
    return -1


def _dq_end(text: str, j: int, depth: int = 0) -> int:
    """Index of the `"` that closes a double-quoted span whose text starts at `j`, or -1."""
    n = len(text)
    while j < n and text[j] != '"':
        if text[j] == "\\":
            j += 2
        elif text[j] == "$" and text.startswith("(", j + 1):
            j = _subst_end(text, j + 2, depth)   # no mate for the body: no mate for the quote either
            if j < 0:
                return -1
            j += 1
        else:
            j += 1
    return j if j < n else -1


def _like(src: str, text: str) -> str:
    """`text` with the type of `src`, so a slice of PowerShell text is still read as PowerShell."""
    return text if type(src) is str else type(src)(text)


def _read_word(cmd: str, i: int, src=None):
    """(end, parts) of the shell word at `i`. `parts` are (kind, text, marks): kind `p` plain, `d` the
    inside of a double-quoted span, `s` the inside of a single-quoted span; `marks` is the span's opening
    and closing quote as written. Quotes are read in pairs; a quote with no mate is an ordinary character.
    `cmd` is the text the quotes are read in. `src` is the text the parts are cut from, the same text
    but for PowerShell's smart quotes (`_straight`): `cmd` has them as ASCII quotes, `src` as written."""
    src = cmd if src is None else src
    parts, plain, n = [], [], len(cmd)

    def flush():
        if plain:
            parts.append(("p", _like(src, "".join(plain)), ""))
            plain.clear()

    while i < n and cmd[i] not in _WORD_STOP:
        c = cmd[i]
        if c == "\\" and i + 1 < n:
            plain.append(src[i:i + 2])
            i += 2
            continue
        if c == "'":
            j = cmd.find("'", i + 1)
            if j >= 0:
                flush()
                parts.append(("s", _like(src, src[i + 1:j]), src[i] + src[j]))
                i = j + 1
                continue
        elif c == '"':
            j = _dq_end(cmd, i + 1)
            if j >= 0:
                flush()
                parts.append(("d", _like(src, src[i + 1:j]), src[i] + src[j]))
                i = j + 1
                continue
        elif c == "$" and cmd.startswith("{", i + 1):
            j = cmd.find("}", i + 2)
            if j >= 0:
                plain.append(src[i:j + 1])
                i = j + 1
                continue
        plain.append(src[i])
        i += 1
    flush()
    return i, parts


def _expand(text: str, table: dict, as_target: bool = False) -> str:
    """`text` with each `$VAR` read. `as_target` is an unquoted redirect target: a value of two words
    is an ambiguous redirect that writes nothing, so its variable stays as written (fail closed when
    IFS is set, which can change where the shell splits)."""
    splits = as_target and "IFS" not in table

    def read(use):
        value = table.get(use.group(1) or use.group(2))
        return use.group(0) if value is None or (splits and _TWO_WORDS.search(value)) else value
    return _VAR_USE.sub(read, text)


def _dq_text(text: str, table: dict, depth: int = 0) -> str:
    """Double-quoted text with each `$VAR` read. A `$(...)` or backtick body is a command, read on a copy
    of the table so its assignments end with it. Past `_NEST_LIMIT` levels a body is plain text."""
    if depth >= _NEST_LIMIT:
        return _expand(text, table)
    out, i, start, n = [], 0, 0, len(text)
    scan = _straight(text)   # the quotes inside a `$(...)` are read as PowerShell reads them
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "$" and text.startswith("(", i + 1):
            end, skip = _subst_end(scan, i + 2, 0), 2
        elif c == "`":
            end, skip = text.find("`", i + 1), 1
        else:
            i += 1
            continue
        if end < 0:
            i += 1
            continue
        out.append(_expand(text[start:i], table))
        body = _like(text, text[i + skip:end])
        out.append(text[i:i + skip] + _resolve_into(body, dict(table), depth + 1)[0] + text[end])
        i = start = end + 1
    out.append(_expand(text[start:], table))
    return "".join(out)


def _rebuild(parts, table: dict, as_script: bool = False, depth: int = 0, as_target: bool = False):
    """(the word's text with each `$VAR` outside single quotes read as its value, the table after it).
    `as_script` reads a double-quoted span as a command that runs here (`eval "D=x"`). `as_target` is
    a redirect target word (see `_expand`)."""
    out = []
    for kind, text, marks in parts:
        if kind == "s":
            out.append(marks[0] + text + marks[1])
        elif kind == "d" and as_script and depth < _NEST_LIMIT:
            text, table = _resolve_into(text, table, depth + 1)
            out.append(marks[0] + text + marks[1])
        elif kind == "d":
            out.append(marks[0] + _dq_text(text, table, depth) + marks[1])
        else:
            out.append(_expand(text, table, as_target))
    return "".join(out), table


def _value_of(parts, table: dict) -> str:
    """The value a shell gives an assignment's word: quotes removed, `$VAR` read, escapes dropped. A
    backslash-newline outside single quotes joins two lines, so it adds nothing to the value."""
    pieces = []
    for kind, text, _marks in parts:
        if kind == "s":
            pieces.append(text)
        elif kind == "d":
            pieces.append(re.sub(r'\\(?:\n|(["\\$`]))', r"\1", _expand(text, table)))
        else:
            pieces.append(re.sub(r"\\(?:\n|(.))", r"\1", _expand(text, table), flags=re.S))
    return "".join(pieces)


def _assign(table: dict, name: str, plus: str, parts, opens_group: bool) -> None:
    """Set `name` in `table` to the value `parts` read as. A value that holds `$` or a backtick, or that is
    cut by a `(` or backtick (an array, `$(...)`), is not known: the name forgets its old value too."""
    value = _value_of(parts, table)
    if "$" in value or "`" in value or opens_group:
        table.pop(name, None)
    elif plus:
        if name in table:
            table[name] += value
    else:
        table[name] = value


_HEREDOC_MARK = re.compile(r"(?<!<)<<(?!<)")   # `<<` or `<<-`, never the here-string `<<<`


def _heredoc_at(parts) -> int:
    """Offset in the word of an unquoted `<<` that opens a heredoc (not `<<<`), or -1."""
    offset = 0
    for kind, text, _marks in parts:
        if kind != "p":
            offset += len(text) + 2   # the quotes around the span
            continue
        found = _HEREDOC_MARK.search(text)
        if found:
            return offset + found.start()
        offset += len(text)
    return -1


def _heredoc_end(cmd: str, start: int, delimiter: str):
    """(index where the delimiter line starts, index where its text ends) for a heredoc body that
    starts at `start`; both are the end of `cmd` when the delimiter never comes."""
    n, pos = len(cmd), start
    while pos < n:
        eol = cmd.find("\n", pos)
        eol = n if eol < 0 else eol
        if cmd[pos:eol].strip() == delimiter:
            return pos, eol
        pos = eol + 1
    return n, n


def _resolve_vars(cmd: str) -> str:
    """Read each `$VAR` or `${VAR}` as the value assigned earlier in the command. The text keeps its
    type, so a script that pwsh runs (PowerShellScript) is still read by PowerShell's rules after."""
    return type(cmd)(_resolve_into(cmd, {"HOME": "~"})[0])


def _resolve_into(cmd: str, table: dict, depth: int = 0):
    """(`cmd` with each `$VAR` read, the table after it): `_resolve_vars` from a given table. In PowerShell
    text a smart quote is a quote (`_straight`): the words are read on the text with ASCII quotes, and
    every piece of the result is cut from the text as written, so the smart quotes stay in it."""
    src = cmd
    cmd = str(_straight(src))
    # stack: (table to restore where the group ends, glued to a `$`, closer, the outer command's child names)
    out, stack = [], []
    n, i = len(cmd), 0
    at_start, before, mode = True, None, ""   # before: the table from before this command's assignments
    operand = ""   # "target": the next word names a redirect's file; "name": a function's name
    # (delimiter, quoted?, the child's names) of the heredocs whose bodies start after the next newline
    heredocs = []
    child = {}   # names this command's prefix or `env NAME=v` words give its child: value, or None if unknown
    while i < n:
        c = cmd[i]
        if c in " \t\r":
            out.append(c)
            i += 1
        elif c == "\\" and cmd.startswith("\n", i + 1):   # a line join is a blank: the command goes on
            out.append("\\\n")
            i += 2
        elif c == "&" and (cmd[i - 1:i] in ("<", ">") or cmd.startswith(">", i + 1)):
            out.append(c)   # `>&1`, `<&-` and `&>f` are redirects, not a background job
            i += 1
        elif c in ";&|\n":
            out.append(c)
            i += 1
            at_start, before, mode, operand, child = True, None, "", "", {}
            while c == "\n" and heredocs:   # a body is read in itself: its quotes never pair outward
                delimiter, quoted, names = heredocs.pop(0)
                body_end, line_end = _heredoc_end(cmd, i, delimiter)
                if body_end == n:   # no closer: the rest is read on here as code, and nests nothing
                    heredocs.clear()
                    break
                scope = dict(table)
                for name, value in names.items():
                    if value is None and quoted:
                        scope.pop(name, None)
                    elif value is not None and (quoted or name not in table):
                        scope[name] = value   # the child expands a verbatim body; the parent, any other
                out.append(_resolve_into(_like(src, src[i:body_end]), scope, depth + 1)[0])
                out.append(src[body_end:line_end])
                i = line_end
                if heredocs and cmd.startswith("\n", i):
                    out.append("\n")
                    i += 1
        elif c == "(" or (c == "`" and not (stack and stack[-1][2] == "`")):
            stack.append((dict(table), c == "`" or cmd[i - 1:i] == "$", ")" if c == "(" else "`", child))
            out.append(c)
            i += 1
            at_start, before, mode, operand, child = True, None, "", "", {}
        elif c == ")" or c == "`":   # `)` ends the nearest `(`; a second backtick ends the open one
            glued, outer = False, {}
            for level in range(len(stack) - 1, -1, -1):
                if stack[level][2] == (")" if c == ")" else "`"):
                    table, glued, _closer, outer = stack[level]
                    del stack[level:]
                    break
            out.append(c)
            i += 1
            at_start, before, mode, operand = not glued, None, "", ""
            child = outer if glued else {}   # `$(...)` ends inside a word of the outer command
        elif c == "#":   # a comment: its text is read for uses and holds no assignment
            j = cmd.find("\n", i)
            j = n if j < 0 else j
            out.append(_expand(src[i:j], table))
            i = j
        else:
            end, parts = _read_word(cmd, i, src)
            word = src[i:end]
            if operand:   # a redirect's file or a function's name: a word, never a command or assignment
                text, table = _rebuild(parts, table, False, depth, operand == "target")
                out.append(text)
                operand = ""
                i = end
                continue
            at = _heredoc_at(parts)
            if at >= 0 and depth < _NEST_LIMIT:   # past the cap a body is read on here as code
                header = HEREDOC_HEADER.match(cmd, i + at)
                if header:   # any quote or backslash in the delimiter makes the body verbatim
                    heredocs.append((heredoc_delimiter(header.group(1))[1],
                                     any(mark in header.group(1) for mark in "'\"\\"), child))
            redirect = _REDIRECT_OP.match(word)
            if redirect:   # a redirect is no command: it leaves the command's start as it was
                text, table = _rebuild(parts, table, False, depth, True)
                out.append(text)
                if redirect.end() == len(word) or re.fullmatch(r"\d*<<<?-?", word):
                    operand = "target"
                i = end
                continue
            head = _ASSIGN_WORD.match(parts[0][1]) if parts and parts[0][0] == "p" else None
            if head and (at_start or mode == "declare"):
                if at_start and before is None:
                    before = dict(table)
                rest = parts[0][1][head.end():]
                _assign(table, head.group(1), head.group(2), ([("p", rest, "")] if rest else []) + parts[1:],
                        cmd.startswith(("(", "`"), end))
                out.append(word)
                i = end
                continue
            if head and mode == "env":   # `env NAME=v cmd`: the value reaches the child only
                scope = dict(table)
                scope.update((name, value) for name, value in child.items() if value is not None)
                rest = parts[0][1][head.end():]
                _assign(scope, head.group(1), head.group(2), ([("p", rest, "")] if rest else []) + parts[1:],
                        cmd.startswith(("(", "`"), end))
                child[head.group(1)] = scope.get(head.group(1))
                out.append(word)
                i = end
                continue
            ps = _PS_ASSIGN.match(parts[0][1]) if at_start and parts and parts[0][0] == "p" else None
            if ps:   # PowerShell `$D=v`, `$D='v'` or `$D= v` at a statement's start
                rest = parts[0][1][ps.end():]
                vend, vparts = end, ([("p", rest, "")] if rest else []) + parts[1:]
                if not vparts:   # `$D= v`: the value is the next word
                    vend, vparts = _read_word(cmd, _BLANKS.match(cmd, end).end(), src)
                for held in [table] + [level[0] for level in stack]:
                    _assign(held, ps.group(1), "", vparts, cmd.startswith(("(", "`"), vend))
                out.append(src[i:vend])
                i = vend
                continue
            if head is None and len(parts) == 1 and parts[0][0] == "p" and _PS_NAME.fullmatch(parts[0][1]):
                eq = _PS_EQUALS.match(cmd, end)
                if eq:   # PowerShell `$D = v`. A paren is no scope there, so every level keeps it.
                    vend, vparts = _read_word(cmd, eq.end(), src)
                    for held in [table] + [level[0] for level in stack]:
                        _assign(held, parts[0][1][1:], "", vparts, cmd.startswith(("(", "`"), vend))
                    out.append(src[i:vend])
                    i = vend
                    continue
            if at_start:
                if word in _COMMAND_STARTERS:
                    mode = "eval" if word == "eval" else mode
                    operand = "name" if word == "function" else operand
                    out.append(word)
                    i = end
                    continue
                if before is not None:   # a prefix assignment reaches only its own command and its child
                    child.update((name, table.get(name)) for name in set(table) | set(before)
                                 if table.get(name) != before.get(name))
                    table, before = before, None
                at_start = False
                mode = ("declare" if word in _DECLARERS else "unset" if word == "unset"
                        else "env" if word.rsplit("/", 1)[-1] == "env" else mode if mode == "eval" else "")
            elif mode == "unset" and re.fullmatch(r"\w+", word):
                table.pop(word, None)
            elif mode == "env-argument":
                mode = "env"
            elif mode == "env":   # an option goes on; the first other word is the command
                mode = "env-argument" if word in _ENV_ARGUMENT_OPTIONS else "env" if word.startswith("-") else ""
            text, table = _rebuild(parts, table, mode == "eval", depth)
            out.append(text)
            i = end
    return "".join(out), table


# DATA IS NOT A WRITE. A command that only names the cap key or a frozen path as text is not asked
# about, and no real write passes. A list of "reader" commands does not converge (git, gh, rg, sort
# and python run text they are given), so quoted text is data in TWO places only (review option A):
#  (a) the value of a named message flag: `git [-C dir] commit` -m, --message or -F, and
#      `gh pr|issue create|edit` --title, --body, -t or -b;
#  (b) a quoted argument of a pure printer (`echo`, `printf`, `cat`, `grep`, `wc`, `jq`).
# Either is data only when its output runs nowhere: a pipe only into a printer (an interpreter as a
# pipe target fails closed, as on main: it may run the text, and `python run.py` may read it), and
# a write to a file only when every segment of the command is a printer or
# a `cd`. A redirect target is never data. All other text stays in view. Each segment is judged
# alone, so a leading `cd dir &&` or `Set-Location dir;` does not change the answer.
# FAIL CLOSED. No text is data when the command holds, outside single quotes, a backtick, `$(`,
# `$'`, `$"`, `<(`, `>(`, a backslash before a quote, an unmated quote, a `<#` (a PowerShell block
# comment, which hides its quotes), or anywhere a smart quote U+2018 to U+201E (PowerShell reads it
# as a quote, even inside single quotes, so text with one is never data; a word that holds one is read
# with it as a quote, `_unquoted`): the shell may then read its quotes differently from the
# scanner. Bash text is read by bash's own rules: inside double quotes `\"` and `\\` are literal, and
# a smart quote is an ordinary character. A newline and a `#` inside quotes are text. A backtick and
# `$(` inside double quotes stay live and stay closed. PowerShell text keeps every mark above. A segment with an unquoted `&`, `(`, `)`, `{` or `}`
# holds no data: a background job, a call operator, a PowerShell group such as `(iex "...")`.
# A word in view that holds a quote is read in whole: the text of each quote is its own words, so
# `system("sh", "-c", "tee P")` shows its `tee P`.
# RESIDUAL GAPS: a write made by a program's own code;
# `cat <<EOF | sh`, an eval of a heredoc, a subshell `( ... > P)` and `"$( ... )"`; `sort -o P`,
# `git diff --output=P`, `git config --file P`, `>| P` and a quoted redirect target with a space.
# Main missed these too.
_PRINTERS = frozenset(("echo", "printf", "cat", "grep", "wc", "jq"))
_QUIET = _PRINTERS | {"cd", "set-location"}
_MESSAGE_FLAGS = {"git": ("-m", "--message", "-F"), "gh": ("--title", "--body", "-t", "-b")}
# gh runs no shell over a comment or review body, so a `>` quoted in it is text (rule building-scanner-respects-strings).
_GH_MESSAGE_CALLS = frozenset((
    ("pr", "create"), ("pr", "edit"), ("issue", "create"), ("issue", "edit"),
    ("pr", "comment"), ("issue", "comment"), ("pr", "review")))
# This guard's probe prints a verdict on its --command value and never runs it, so that value is text. The probe is a
# probe.py whose hooks/ folder also holds these files.
_PROBE_FILES = ("probe.py", "guard.py", "guard_core.py")
_FOLDER_MOVES = frozenset(CD_WORDS + POP_WORDS + ("sl",))
_UNSAFE_MARK = re.compile(r"""`|\\["']|\$['"(]|[<>]\(|<#""")
# PowerShell reads these as quote marks. They end or open a quote that the scanner does not see.
_SMART_QUOTES = frozenset(PS_DOUBLE_QUOTES + PS_SINGLE_QUOTES)
_GROUP_MARK = re.compile(r"[&(){}]")
_FD_DUP = re.compile(r"\d*>&\d*|&>")
_COMMAND_WORD_HOLDS = re.compile(r"""['"$`(){}\[\]!&]""")
# A command that can run stored text, or rename what a printer is, makes no text data (review r2
# H2, H3): `eval`, `printf -v`, a command word built from a variable (`$D`, `"${D}"`), a `${F@P}`
# operator (even inside double quotes), and a function, an alias or a PATH change, which can make
# `cat` or `echo` run its input. Read on the text outside quotes, so a message may name them.
_RENAMES_A_COMMAND = re.compile(
    r"\b(?:eval|function|alias|set-alias|new-alias|sal|nal|hash)\b|\(\s*\)|(?<![-\w])path\s*\+?=",
    re.IGNORECASE)
_PARAM_OPERATOR = re.compile(r"\$\{[^}]*@")
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
_REDIRECT_CHARS = frozenset("0123456789<>&|")
_NULL_TARGETS = ("/dev/null", "nul", "$null")
# A descriptor dup or close after a redirect (`&1`, `&2-`, `&-`) names a descriptor, not a file.
# Digits only: `>&name` writes the file `name`.
_DESCRIPTOR = r"&(?:\d+-?|-)"


def _scan(segment: str):
    """(fail closed?, the segment's text outside quotes). Single-quoted text is skipped whole, so a
    `\\"` in a JSON sample there is plain text. In bash text, inside double quotes, `\\"` and `\\\\` are
    one literal character each and a smart quote is an ordinary one; a backtick and `$(` there are
    live code, so they still fail closed. PowerShell text keeps every smart quote and backslash mark
    as a fail-closed form."""
    plain, quote = [], ""
    bash = not is_powershell(segment)
    index, length = 0, len(segment)
    while index < length:
        char = segment[index]
        if char in _SMART_QUOTES and not bash:   # PowerShell ends a string at one, even in '...'
            return True, ""
        if quote == "'":
            quote = "" if char == "'" else quote
        elif bash and quote == '"' and char == "\\" and segment[index + 1:index + 2] in ('"', "\\"):
            index += 2   # an escaped pair is text and neither opens nor closes a quote
            continue
        elif _UNSAFE_MARK.match(segment, index):
            return True, ""
        elif char in "'\"":
            quote = "" if quote == char else (quote or char)
        elif not quote:
            plain.append(char)
        index += 1
    return bool(quote), "".join(plain)   # a quote with no mate: fail closed


def _name(word: str) -> str:
    """The command name of a word, or '' when the word is quoted or built from a variable."""
    if _COMMAND_WORD_HOLDS.search(word):
        return ""
    return word.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower().removesuffix(".exe")


def _is_redirect(word: str) -> bool:
    return bool(word) and set(word) <= _REDIRECT_CHARS


def _kind(words, plain: str) -> str:
    """'printer', 'message', 'probe', 'cd' or '' for one segment."""
    if not words or _GROUP_MARK.search(_FD_DUP.sub("", plain)):
        return ""
    name = _name(words[0])
    if name in _PRINTERS and re.search(r"[/\\]", words[0]):
        return ""   # `./cat` or `b/echo` is a local program, not the printer (review r2 H3)
    if name in _QUIET:
        return "cd" if name not in _PRINTERS else "printer"
    if name == "git":
        index = 1
        while words[index:index + 1] == ["-C"]:
            index += 2
        return "message" if words[index:index + 1] == ["commit"] else ""
    if name == "gh" and tuple(words[1:3]) in _GH_MESSAGE_CALLS:
        return "message"
    if _PY_COMMAND.match(name) and words[1:] and _unquoted(words[1]).replace("\\", "/").endswith("probe.py"):
        return "probe"   # by its name only: `_data_words` asks whose probe it is
    return ""


def _writes_a_file(words) -> bool:
    """True when the segment redirects output onto a file, not a null device or a descriptor."""
    for index, word in enumerate(words):
        if ">" in word and _is_redirect(word) and not word.endswith("&"):
            target = words[index + 1].strip("'\"").lower() if index + 1 < len(words) else ""
            if target not in _NULL_TARGETS and not re.fullmatch(_DESCRIPTOR, target):
                return True
    return False


def _own_probe(script: str, cwd: str, earlier) -> bool:
    """True when the script word, read from `cwd`, is this guard's probe. A relative path after a folder move in
    the `earlier` segments, or with no `cwd`, names no known file, so it is not."""
    if any(_unquoted(word).lstrip("({").lower() in _FOLDER_MOVES for words in earlier for word in words):
        cwd = ""
    path = _expanded(script, cwd)
    if not os.path.isabs(path):
        return False
    real = os.path.realpath(path)
    folder = os.path.dirname(real)
    return (os.path.basename(real) == _PROBE_FILES[0] and os.path.basename(folder) == "hooks"
            and all(os.path.isfile(os.path.join(folder, name)) for name in _PROBE_FILES))


def _data_words(kind: str, words, cwd: str, earlier):
    """The indexes of the words that are data in a printer, message or probe segment."""
    data = set()
    if kind == "printer":
        for index in range(1, len(words)):
            if ("'" in words[index] or '"' in words[index]) and not _is_redirect(words[index - 1]):
                data.add(index)
        return data
    if kind == "probe":
        if not _own_probe(_unquoted(words[1]).replace("\\", "/"), cwd, earlier):
            return data
        for index, word in enumerate(words):
            if word == "--command" and index + 1 < len(words) and not _is_redirect(words[index + 1]):
                data.add(index + 1)
            elif word.startswith("--command="):
                data.add(index)
        return data
    name = _name(words[0])
    flags = _MESSAGE_FLAGS[name]
    for index, word in enumerate(words):
        if word in flags or (name == "git" and re.fullmatch(r"-[A-Za-z]*m", word)):
            if index + 1 < len(words) and not _is_redirect(words[index + 1]):
                data.add(index + 1)
        elif any(word.startswith(flag + "=") if flag.startswith("--")
                 else word.startswith(flag) and len(word) > 2 for flag in flags):
            data.add(index)   # a glued value: --body=..., -m"..."
    return data


def _typed(text: str, like: str) -> str:
    """`text` with the PowerShell type of `like`, so the reading follows a word to the next reader."""
    return PowerShellScript(text) if isinstance(like, PowerShellScript) else text


def _straight(word: str) -> str:
    """In PowerShell text, the word with each smart quote spelled as its ASCII twin. Bash text is as it is."""
    return _typed(word.translate(PS_STRAIGHT_QUOTES), word) if is_powershell(word) else word


def _has_quote(word: str) -> bool:
    """True when the word holds a quote mark: ASCII, or a smart quote in PowerShell text."""
    return "'" in word or '"' in word or (is_powershell(word) and any(c in _SMART_QUOTES for c in word))


def _unquoted(word: str) -> str:
    """The shell word after quote removal: `a/'b.py'` reads `a/b.py`. A quote inside the other
    kind of quote is text. The `$` of an unquoted `$'...'` or `$"..."` goes with the quote.
    In PowerShell text a smart quote is a quote too (`_straight`).
    RESIDUAL GAP: a backslash escape inside `$'...'` (hex or octal) is not decoded."""
    out, quote = [], ""
    word = _straight(word)
    for index, char in enumerate(word):
        if char == quote:
            quote = ""
        elif not quote and char in "'\"":
            quote = char
        elif not (not quote and char == "$" and word[index + 1:index + 2] in ("'", '"')):
            out.append(char)
    return "".join(out)


def _words_of(word: str):
    """The words a word stands for with its quotes read: the word itself after quote removal, that
    text split as the shell splits it (a `bash -c` script), and each quote's text as its own words
    (cut at a paren too, so `'$(echo 1 > P)'` shows `P`)."""
    word = _straight(word)
    inner = _typed(_unquoted(word), word)
    out = [inner] + [_unquoted(_typed(w, word)) for w in _quoted_words(inner)]   # a quoted script, read again
    for piece in re.split(r"""['"()]""", word):
        out.extend(REDIRECT.sub(r" \1 ", piece).split())
    return out


def _runs_stored_text(segment: str, words, plain: str) -> bool:
    """True when the segment can run text it holds or stores, or rename a printer."""
    if _RENAMES_A_COMMAND.search(plain) or _PARAM_OPERATOR.search(segment):
        return True
    command = next((word for word in words if not _ASSIGNMENT.match(word)), "")
    if "$" in command:
        return True
    return _name(command) == "printf" and any(word.startswith("-v") for word in words)


# COPY-OUT. `cp SRC... DEST` writes only DEST. Only plain POSIX flags are read (a PowerShell
# `-Destination` fails closed to a deny), and a DEST built from a variable, a glob or a brace fails
# closed too. DEST also counts as hit when it is a directory the predicate hits (`DEST/_`), so a
# frozen file copied into a frozen folder stays refused.
# `l` and `s` (and the long `--link`, `--symbolic-link`, even cut short) make a link, not a copy: a
# later write to the new name writes the frozen file, so those flags are never read as a copy.
_CP_FLAGS = re.compile(r"-[RrfiaHLPpnvuxTS]+|--[a-z][a-z-]*(?:=.*)?|--")
_CP_TARGET = re.compile(r"-[RrfiaHLPpnvuxTS]*t|--target-directory")
_CP_LINK_LONG = ("link", "symbolic-link")
# A redirect to the null device or onto another descriptor writes no file.
_NULL_REDIRECT = re.compile(r"(?:\d*|&)>>?(?:/dev/null|nul|\$null)|\d*>" + _DESCRIPTOR, re.IGNORECASE)
_OPEN_REDIRECT = re.compile(r"\d*>>?|&>>?")
_CP_DEST_UNSAFE = re.compile(r"[$`*?\[{<>]")
# A DEST that is one quoted variable (`"$f"`) stays one word, so it cannot split into `-t dir`. Its
# value is unknown, but a DEST is only ever written, so the sources stay reads.
_QUOTED_VAR = re.compile(r'"\$(?:\w+|\{\w+\})"')


def _cp_start(raw) -> int:
    """The index of the `cp` command word of a segment, past assignments, a loop keyword (`do`, `then`,
    `else`, `{`) and a wrapper, by the one reader `resolve_command`; -1 when the segment runs no `cp`."""
    start = resolve_command(tuple(raw))
    return start if start is not None and _name(raw[start]) == "cp" else -1


def _copy_reads(raw, predicate, cwd):
    """The indexes of the words of a `cp` segment that are only read, else an empty set."""
    words = [_unquoted(word) for word in raw]
    start = _cp_start(raw)
    if start < 0:
        return set()
    operands, target, index, shown = [], None, start + 1, ""
    while index < len(words):
        word = words[index]
        if _NULL_REDIRECT.fullmatch(word):
            index += 1
            continue
        if words[index:index + 2] in (["&", ">"], ["&", ">>"], [">", "&"]):
            # `&>`, `&>>` and `>&` are one redirect: its `&` is no source, and a file it opens is no destination
            # unless it is unsafe or the predicate hits it. Any other redirect leaves the segment judged.
            out = words[index + 2:index + 3]
            if out and (out[0].lower() in _NULL_TARGETS or re.fullmatch(_DESCRIPTOR, out[0]) or not (
                    _CP_DEST_UNSAFE.search(out[0]) or predicate(out[0], cwd)
                    or predicate(out[0].rstrip("/\\") + "/_", cwd))):
                index += 3
                continue
            return set()
        if _OPEN_REDIRECT.fullmatch(word) and words[index + 1:index + 2] and \
                (words[index + 1].lower() in _NULL_TARGETS or re.fullmatch(_DESCRIPTOR, words[index + 1])):
            index += 2
            continue
        if word != "--" and word.startswith("--") and any(
                name.startswith(word[2:].split("=")[0]) for name in _CP_LINK_LONG):
            return set()
        if _CP_TARGET.fullmatch(word):
            target, index = (words[index + 1] if index + 1 < len(words) else None), index + 2
            if target is None:
                return set()
            shown = raw[index - 1]
            continue
        if word.startswith("--target-directory="):
            target, shown = word.split("=", 1)[1], ""
        elif word.startswith("-t") and len(word) > 2 and word[1] != "-":
            target, shown = word[2:], ""
        elif _CP_FLAGS.fullmatch(word):
            pass
        elif word.startswith("-") or ">" in word or "<" in word:
            return set()
        else:
            operands.append(index)
        index += 1
    if target is None:
        if len(operands) < 2:
            return set()
        shown = raw[operands[-1]]
        target = words[operands.pop()]
    if not operands or not target or (_CP_DEST_UNSAFE.search(target) and not _QUOTED_VAR.fullmatch(shown)):
        return set()
    if predicate(target, cwd) or predicate(target.rstrip("/\\") + "/_", cwd):
        return set()
    return set(operands)


def _cp_link_source(raw, holds, cwd) -> str:
    """The word of a linking `cp` (`-l`, `-s`, `--link`, `--symbolic-link`, in any cluster) that
    `holds(word, cwd)` accepts, else ''. A link to a frozen file, or to a folder of them, gives the
    new name the frozen file itself, so a later write there writes it. Every operand but a plain
    DEST is judged; with `-t` every operand is, which fails closed."""
    words = [_unquoted(word) for word in raw]
    start = _cp_start(raw)
    if start < 0:
        return ""
    link = target = False
    operands = []
    for word in words[start + 1:]:
        if word.startswith("--"):
            name = word[2:].split("=")[0]
            link = link or bool(name) and any(full.startswith(name) for full in _CP_LINK_LONG)
            target = target or bool(name) and "target-directory".startswith(name)
        elif word.startswith("-") and len(word) > 1:
            flags, cut, _dir = word[1:].partition("t")
            link = link or bool({"l", "s"} & set(flags))
            target = target or bool(cut)
        elif ">" not in word and "<" not in word:
            operands.append(word)
    if not link:
        return ""
    return next((word for word in (operands if target else operands[:-1]) if holds(word, cwd)), "")


def _holds(path: str, cwd: str, predicate) -> bool:
    """True when `predicate` accepts the path, a path inside it, or a path one level below it."""
    base = path.rstrip("/\\") or path
    if predicate(path, cwd) or predicate(base + "/_", cwd):
        return True
    try:
        children = os.listdir(_expanded(path, cwd))
    except (OSError, ValueError):
        return False
    return any(predicate(os.path.join(base, child), cwd) or
               predicate(os.path.join(base, child, "_"), cwd) for child in children)


def _holds_frozen(path: str, cwd: str) -> bool:
    """`_holds` for the frozen set, plus a folder that holds the config directory at any depth.
    ponytail: a live pin more than one level below the folder is missed (`cp -al /opt` with the
    pin at /opt/a/clone-live); a walk of the tree closes it, at the cost of a slow hook."""
    if _holds(path, cwd, is_frozen):
        return True
    try:
        readings = ((_literal_resolved(path, cwd), os.path.normpath(guard_core.config_dir())),
                    (_resolved(path, cwd), os.path.realpath(guard_core.config_dir())))
    except Exception:
        return False
    return any(os.path.normcase(root) == target or
               os.path.normcase(root).startswith(target.rstrip(os.sep) + os.sep)
               for target, root in readings)


_CLOSERS = frozenset(("done", "fi", "esac"))


def _output_may_be_taken(parsed, scans) -> bool:
    """True when something outside a segment's own pipeline may take what it prints: a group or a compound,
    whose pipe or redirect stands after it, a heredoc whose body a shell runs (the shell's pipe or redirect
    stands on the header line), or an `exec` that redirects the shell. Read over the whole command,
    since a function or a redirect can carry the output far from the segment."""
    return (any(_GROUP_MARK.search(_FD_DUP.sub("", plain)) or _HEREDOC_MARK.search(plain)
                for _unsafe, plain in scans)
            or any(words[:1] and words[0] in _CLOSERS for words in parsed)
            or any(_unquoted(word).replace("\\", "") == "exec" for words in parsed for word in words))


def _opens_with_the_only_cd(parsed, ends) -> bool:
    """True when the command opens with `cd <folder>`, joins what follows by `&&`, `;` or a newline, names no other
    folder move and runs no text in its own shell (`.`, `source`, `eval`). Only then is the folder the walk gives the
    folder each later segment runs in: a `||`, a `!`, a second move or a `cd` in a shell's heredoc can make it another."""
    bare = [[_unquoted(word).lstrip("({").replace("\\", "").lower() for word in words] for words in parsed]
    return (len(bare) > 1 and len(bare[0]) == 2 and parsed[0][0] in CD_WORDS and ends[0] in ("&&", ";", "\n")
            and sum(word in _FOLDER_MOVES for words in bare for word in words) == 1
            and not any(word in (".", "source", "eval") for words in bare for word in words))


_PLAIN_NAME = re.compile(r"[\w.][\w./-]*")   # a relative file name the shell takes as written: no expansion, no `~`
_BACKGROUND = re.compile(r"(?<!&)&(?!&)")     # read after `_FD_DUP` is dropped


def _only_redirected(words, name: str) -> bool:
    """True when the segment names `name` only as the target of a redirect its own shell makes. A command's operand
    or a child's script may run in another folder."""
    uses = [index for index, word in enumerate(words) if name in word]
    return bool(uses) and all(index and _is_redirect(words[index - 1]) and _unquoted(words[index]) == name
                              for index in uses)


def _may_run_later(parsed, scans) -> bool:
    """True when the command starts something that can run after its last segment: a background job or a `trap`."""
    return (any(_BACKGROUND.search(_FD_DUP.sub("", plain)) for _unsafe, plain in scans)
            or any(_unquoted(word) in ("trap", "coproc") for words in parsed for word in words))


def _shell_write_hit(cmd: str, cwd: str, predicate, holds=None, follow_cd=False,
                     command_position=False, predicate_command=False, script_data=False, protected=False,
                     leaves_cwd=False) -> str:
    """Return the path a shell command writes to that `predicate(path, cwd)` accepts, else ''.
    `holds(path, cwd)` tells a folder that holds such a path, for a linking `cp` (`_cp_link_source`).
    `follow_cd` hands `predicate` the folder a leading `cd` moved to (`dir_before_segment`), or `cwd`
    when that folder cannot be told. `predicate_command` also hands `predicate` the segment's command
    name as a third argument (`''` when none). `script_data` reads the script of a `python -c` or a
    `node -e` as data, for a caller that reads its shell spots on its own (`shell_write_hit`). `protected` reads the
    write forms only the protected-path rule counts (`writes_to`). `leaves_cwd` drops a hit on a relative path that is
    accepted from `cwd` but not from the folder an opening `cd` moved to, and only for the shell's own redirect onto a
    plain name (`_only_redirected`). It never adds a hit."""
    holds = holds or (lambda path, where: _holds(path, where, predicate))
    cmd = _resolve_vars(cmd)
    ends = []
    segments = split_segments(cmd, ends)
    scans = [_scan(segment) for segment in segments]
    parsed = [[_typed(word, segment) for word in _quoted_words(segment)] for segment in segments]
    # The same words with a quoted newline kept, for a `sh -c` script read at its command positions only:
    # the text the write patterns read keeps newlines as spaces, so a quoted newline never ends a command.
    scripts = ([[_typed(word, segment) for word in _quoted_words(segment, True)] for segment in segments]
               if command_position else parsed)
    closed = any(unsafe or _runs_stored_text(segment, words, plain)
                 for segment, words, (unsafe, plain) in zip(segments, parsed, scans))
    kinds = ["" if closed else _kind(words, plain) for words, (_u, plain) in zip(parsed, scans)]
    quiet = all(kind in ("printer", "cd") or not words for kind, words in zip(kinds, parsed))
    inner = []
    taken = _output_may_be_taken(parsed, scans)
    folders = list(segment_dirs(segments, cwd, ends)) if follow_cd else []   # one walk, so a long command stays linear
    # No relaxing where a later write can run in another folder than the walk says, or through a link made here.
    moved = (list(dirs_before_segments(segments, cwd, ends))
             if leaves_cwd and not closed and not _may_run_later(parsed, scans) and not _MAKES_LINK.search(cmd)
             and not is_powershell(cmd) and _opens_with_the_only_cd(parsed, ends) else [])
    for number, raw in enumerate(parsed):
        linked = _cp_link_source(raw, holds, cwd)
        if linked:
            return linked
        data = set() if closed else _copy_reads(raw, predicate, cwd)
        searches = False   # a plain grep whose output goes only to printers: its words are no program names
        found = None if closed or not script_data else _inline_script_at([_unquoted(word) for word in raw])
        if found:
            data.add(found[1])
            # the shell still runs a substitution in a double-quoted script word
            inner += [text for text, _ in _substitutions(raw[found[1]])[0][:-1]]
        if kinds[number] in ("printer", "message", "probe"):
            last = number
            while last + 1 < len(kinds) and ends[last] == "|":
                last += 1
            chain = range(number, last + 1)
            runs_nowhere = all(kinds[k] == "printer" for k in chain[1:])
            to_file = any(_writes_a_file(parsed[k]) for k in chain)
            searches = raw[0] == "grep" and not to_file and not taken and all(
                kinds[k] == "printer" or parsed[k][:1] in (["head"], ["tail"]) for k in chain[1:])
            # What the last segment writes, this command cannot run, unless it started something that runs later.
            if runs_nowhere and (quiet or not to_file or (last == len(kinds) - 1 and not _may_run_later(parsed, scans))):
                data = data | _data_words(kinds[number], raw, cwd, parsed[:number])
        words, shown, script = [], [], []
        for index, word in enumerate(raw):
            if index in data:
                words.append('""')   # data, or a `cp` source: no redirect or `tee` in it runs
                shown.append('""')
                script.append('""')
            elif word == "&" and (raw[index + 1:index + 2] in ([">"], [">>"]) or raw[index - 1:index] == [">"]):
                continue   # the `&` of `&>` or `>&` ends no command, so the text reads `> PATH` whole
            elif index and re.fullmatch(_DESCRIPTOR, word) and _is_redirect(raw[index - 1]):
                # Never judged as a path. `dup` stays in the text so `2> PATH` is not read as `> PATH`.
                # The raw word is unquoted: a quoted "&1" is a file and is judged.
                shown.append("dup")
            else:
                # An unquoted `)` or backtick glued to the path (`( echo > F)`, `$(... > F)`) is not
                # part of it. A quoted word ends in its quote, so it is never cut here.
                word = _typed(word.rstrip(")`") or word, word)   # keeps the PowerShell type of the word
                pieces = _words_of(word) if _has_quote(word) else [word]
                # `_words_of` cuts a quote's text at a paren but not at a backtick: a `bash -c` script that
                # holds a backtick substitution ends its path word with one.
                pieces = [_typed(piece.rstrip("`") or piece, piece) for piece in pieces]
                words.extend(pieces)
                shown.extend(pieces)
                kept = scripts[number][index]
                script.extend(_words_of(kept) if _has_quote(kept) else [kept])
        text = " ".join(shown)
        at = (folders[number] or cwd) if follow_cd else cwd
        verb = _segment_command(words)[0] if predicate_command else ""
        position = ("grep", ()) if searches else _segment_command(script) if command_position else ()
        for nested in _powershell_scripts_of(segments[number]):
            # a script pwsh, `cmd /c` or iex runs is PowerShell text: judge it by PowerShell's rules too
            hit = _shell_write_hit(nested, at, predicate, holds, follow_cd, command_position, predicate_command,
                                   protected=protected)
            if hit:
                return hit
        for word in words:
            if word.startswith("-") or REDIRECT.fullmatch(word):
                continue
            if not word or word in (">", ">>", '""'):   # `""` is data or a `cp` source taken out above: no path
                continue
            if (predicate(word, at, verb) if predicate_command else predicate(word, at)) and writes_to(word, text, *position, protected=protected):
                there, unsure = moved[number] if moved else (None, True)
                if (there and not unsure and _PLAIN_NAME.fullmatch(word) and _only_redirected(raw, word)
                        and not predicate(word, there)):
                    continue
                return word
    for text in inner:
        hit = _shell_write_hit(text, cwd, predicate, holds, follow_cd, command_position, protected=protected)
        if hit:
            return hit
    return ""


_PS_LAUNCHER = re.compile(r"pwsh|powershell|cmd|iex|invoke-expression", re.IGNORECASE)


def _powershell_scripts_of(segment: str) -> list:
    """The PowerShell scripts a segment hands on (`pwsh -c`, `powershell -Command`, `cmd /c`, `iex`), else [].
    A shell the segment starts (`bash -c`, `sh -c`, `env -S`, `eval`) hands on text that is no PowerShell
    itself: its segments are read the same way, so a `pwsh -c` inside one is found. Each step cuts the
    text to the script the segment holds, so the walk ends."""
    if not _PS_LAUNCHER.search(segment):
        return []
    tokens = segment_tokens(segment)
    script = nested_script(tokens) if tokens else ""
    if not script:
        return []
    if isinstance(script, PowerShellScript):
        return [script]
    return [found for inner in split_segments(script, []) for found in _powershell_scripts_of(inner)]


def _segment_command(words):
    """(resolved command name, plain words after it) of a segment, for `writes_to`'s command position."""
    index = resolve_command(tuple(words))
    if index is None:
        index = next((i for i, word in enumerate(words) if not _ASSIGNMENT.match(word)), len(words))
    command = _name(words[index]) if index < len(words) else ""
    return command, [word for word in words[index + 1:] if word]


def frozen_shell_hit(cmd: str, cwd: str) -> str:
    """Return the frozen (config-dir) path a shell command writes to, else ''."""
    return _shell_write_hit(cmd, cwd, is_frozen, _holds_frozen)


def shell_write_hit(raw: str, cwd: str, predicate, holds=None, follow_cd: bool = False, leaves_cwd: bool = False) -> str:
    """Return the path a whole shell command writes to that `predicate(path, cwd)` accepts, else ''.
    A shell reads the command with its heredoc bodies dropped, except a body a shell runs
    (`strip_heredoc_bodies`). The text a python, node, perl or ruby script holds is data: its heredoc body,
    a file written and then run by one, and the script of a `python -c` or `node -e` are read only at their
    shell spots (`script_spots`: os.system, subprocess, `%x`, a backtick in ruby). A crash of that reading
    falls back to reading every body, which refuses more and never less. `follow_cd` reads a relative path from the
    folder a `cd` before it moved to (`_shell_write_hit`); `leaves_cwd` reads it there only to drop a hit."""
    try:
        hit = _shell_write_hit(strip_heredoc_bodies(raw, shells_only=True, per_body=True), cwd, predicate, holds,
                           follow_cd, script_data=True, leaves_cwd=leaves_cwd)
        texts = []
        resolved = _resolve_vars(raw)   # each body and `-c` script reads `$F` as the command's own assignment
        for lang, body, quote in interpreter_bodies(resolved):
            texts += script_spots(body, lang)
            if not quote:
                texts += [text for text, _ in _substitutions(body, heredoc=True)[0][:-1]]   # bash runs these
        if _has_inline_flag(raw):
            for kind, script, *_ in _inline_scripts(resolved):
                texts += script_spots(script, kind)
        for text in texts:
            hit = hit or _shell_write_hit(text, cwd, predicate, holds, follow_cd)
        return hit
    except Exception:
        return _shell_write_hit(strip_heredoc_bodies(raw), cwd, predicate, holds, follow_cd)


def project_config_shell_hit(cmd: str, cwd: str) -> str:
    """Return the project config path a shell command writes to, else ''."""
    return _shell_write_hit(cmd, cwd, is_project_config)


# ------------------------------------------------------------------ the protected paths
#
# A repo lists, in its layout extras file, the files and folders a session may not write (lint/layout.py
# protected_paths, decision protected-path). The list judged is that of the checkout that holds the TARGET, found by
# walking up from the resolved target to the nearest `.git`, so a write from one repo into another is judged by the
# other's list. One guard call is one process, so each checkout's list is read once, here: `_PROTECTED` maps a
# checkout root to its entries, or to None for a list that could not be read (noted once, then allowed).
_PROTECTED = {}
_PROTECTED_WHY = {}   # the path text a predicate matched -> the why of the entry that matched it


def _protected_entries(root: str):
    """The entries of the checkout at `root`, [] for none. A list that cannot be read allows, and says so once."""
    if root not in _PROTECTED:
        try:
            _PROTECTED[root] = guard_core.layout_module().protected_paths(root)
        except Exception as err:
            _PROTECTED[root] = []
            guard_core.record("", "noted", "protected-path", guard_core.cap_safe("unread: %s" % err, 200))
    return _PROTECTED[root]


_EXTRAS_WHY = "the repo's layout extras file holds the protected list, so only the owner edits it"


def _extras_rel() -> str:
    """The layout extras file's repo-relative path, from the layout (lint/layout.json), else ''."""
    try:
        return guard_core.layout_module().layout().get("extras", "")
    except Exception:
        return ""


def _protected_why(reading: str) -> str:
    """The why of the first entry of the holding checkout's list that `reading` (a normalised absolute path) sits under, else ''."""
    root = guard_core._checkout_root_by_stat(reading)
    if not root:
        return ""
    rel = norm(reading[len(root):]).strip("/")
    if not rel:
        return ""
    entries = _protected_entries(root)
    for entry in entries:
        listed = os.path.normcase(norm(entry["path"]))
        while listed.startswith("./"):
            listed = listed[2:]
        listed = listed.strip("/")
        if not listed:
            continue
        # A listed path covers itself and what is under it, per segment. A file has nothing under it, so a
        # name with no trailing slash that is a folder on disk covers the folder's files too.
        if rel == listed or rel.startswith(listed + "/"):
            return entry["why"]
    # The extras file holds the list, so a repo with a list keeps that file from a session's write too.
    extras = _extras_rel()
    if entries and extras and rel == os.path.normcase(norm(extras)):
        return _EXTRAS_WHY
    return ""


def is_protected(path: str, cwd: str) -> bool:
    """True when the path is one the repo that holds it lists as protected. Both spellings are read, as `is_frozen`
    reads them: the literal one (no symlink followed) and the resolved one. A backslash reads as a slash. A folder
    entry matches the folder and what is under it, per path segment (`fixturesX/` is no part of `fixtures/`). The
    entry's why is kept for `protected_why`."""
    if not path:
        return False
    try:
        spelled = norm(path)
        for reading in (_literal_resolved(spelled, cwd), _resolved(spelled, cwd)):
            why = _protected_why(reading)
            if why:
                _PROTECTED_WHY[path] = why
                return True
    except Exception:
        return False
    return False


def protected_why(path: str) -> str:
    """The why of the entry that `is_protected` matched for `path`, else ''."""
    return _PROTECTED_WHY.get(path, "")


def protected_shell_hit(cmd: str, cwd: str) -> str:
    """Return the protected path a shell command writes to, else ''. A leading `cd` moves the folder the path is read from."""
    return _shell_write_hit(cmd, cwd, is_protected, follow_cd=True, command_position=True, protected=True)


# ------------------------------------------------------------------ an interpreter's own writes
#
# A python or node script, run from a heredoc body, from `-c` / `-e`, or from a file named on the
# command line, writes a file the shell never names, so `_shell_write_hit` cannot see it.
# `interpreter_write_hit` reads the script itself. A script file is read from disk (bounded), or, when
# the same command writes it with a heredoc first, from that heredoc body.
# A quoted `<<'EOF'` body is read too: the interpreter runs it. Python is read with `ast`, so a path
# in a printed string or a comment is text and a path held in a variable is still found. A body
# `ast` cannot parse is read by a literal path beside a write call. Node is read by pattern.
_PY_HEADER = SCRIPT_HEADERS["py"]
_NODE_HEADER = SCRIPT_HEADERS["js"]
_PY_COMMAND = re.compile(r"^python[\d.]*(?:\.exe)?$")
_NODE_COMMAND = re.compile(r"^(?:node|nodejs|bun|deno)(?:\.exe)?$")
_PY_C_FLAG = re.compile(r"^-[A-Za-z]*c$")
_NODE_EVAL_FLAG = re.compile(r"^(?:-[ep]{1,2}|--eval|--print)$")
_INLINE_FLAG_WORDS = ("-c", "-e", "-p", "--eval", "--print")
_INLINE_BUNDLE = re.compile(r"(?<![\w-])-[A-Za-z]+[cep](?![\w-])")   # a flag bundle that ends in one: `-Bc`


def _has_inline_flag(text: str) -> bool:
    return any(flag in text for flag in _INLINE_FLAG_WORDS) or bool(_INLINE_BUNDLE.search(text))
_PATH_CTORS = ("Path", "PurePath", "PosixPath", "WindowsPath", "PurePosixPath", "PureWindowsPath")
_PATH_PASS = ("resolve", "expanduser", "absolute")
_COPY_NAMES = ("copy", "copy2", "copyfile", "copytree", "move")
_REMOVE_NAMES = ("remove", "unlink", "rmdir", "removedirs")   # os.remove(path), os.unlink(path), ...
_PATH_REMOVE_METHODS = ("unlink", "rmdir", "touch")           # Path(...).unlink(), a method of the path itself
_PY_WRITE_CALL = re.compile(
    r"""open\s*\([^)]*['"][rwabt]*[wax+][rwabt+]*['"]|write_text|write_bytes|shutil\s*\.\s*(?:copy|move)"""
    r"""|os\s*\.\s*(?:replace|rename)""")
# `interpreter_may_write` also lets one call stand inside `open(...)`. `_PY_WRITE_CALL` reads a body that does not
# parse too, so it takes no nested call.
_PY_NESTED_OPEN = re.compile(r"""open\s*\((?:[^()]|\([^()]*\))*['"][rwabt]*[wax+][rwabt+]*['"]""")
# The removals and `touch` only the protected-path rule counts (`protected=True`).
_PY_REMOVE_CALL = re.compile(r"""\b(?:remove|unlink|rmdir|removedirs|rmtree|touch)\s*\(""")
_STRING_LITERAL = re.compile(r"""'([^'\n]+)'|"([^"\n]+)\"""")


def _join_path(head: str, tail: str) -> str:
    return head.rstrip("/") + "/" + tail if head else tail


_PY_TEMP = "\0temp"   # a folder a python or node temp call made: no path of the repo, so nothing under it is judged
_PY_TEMP_CALLS = ("mkdtemp", "mkstemp", "gettempdir", "TemporaryDirectory")


def _py_call_name(node):
    import ast
    func = node.func
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""


_PY_BOUND = "\0bound"   # the env key of the body's length, which bounds the text a join may spell; no name holds a NUL


def _py_plain_field(node) -> bool:
    """True for an f-string field with no conversion (`!r`) and no format (`:>8`), so its text is its value's."""
    import ast
    return isinstance(node, ast.FormattedValue) and node.conversion == -1 and node.format_spec is None


def _py_join_pieces(node):
    """The expressions a `+` chain or an f-string joins, left to right; None for an f-string with a conversion or
    a format. A loop, so a long chain does not recurse."""
    import ast
    if isinstance(node, ast.JoinedStr):
        if not all(isinstance(each, ast.Constant) or _py_plain_field(each) for each in node.values):
            return None
        return [each if isinstance(each, ast.Constant) else each.value for each in node.values]
    pieces, stack = [], [node]
    while stack:
        each = stack.pop()
        if isinstance(each, ast.BinOp) and isinstance(each.op, ast.Add):
            stack.extend((each.right, each.left))
        else:
            pieces.append(each)
    return pieces


def _py_concat(pieces, env, protected: bool):
    """Each text the pieces make, joined exactly: no slash is added. Empty when a piece is unknown, a temp folder
    stands after other text, or the values spell more text than the body does (`_PY_BOUND`). Growth does that,
    as `s = s + s` or `s = s + 'x'` in many `if` blocks. A short body that joins a long folder to several names bound
    under `if` can too: its write is not read."""
    out = [""]
    for piece in pieces:
        options = _py_paths(piece, env, protected)
        if not options:
            return []
        joined, spelled = [], 0
        for head in out:
            for tail in options:
                temp = head == _PY_TEMP or head == "" and tail == _PY_TEMP
                if tail == _PY_TEMP and not temp:
                    continue
                spelled += len(head) + len(tail)
                if spelled > env.get(_PY_BOUND, 0):
                    return []
                joined.append(_PY_TEMP if temp else head + tail)
        out = list(dict.fromkeys(joined))
    return [text for text in out if text]


def _py_temp_head(node, env):
    """True when the first piece of a path expression is a folder a temp call made: the call itself, a
    name bound to one, its `.name`, or a join, `/`, `+` or f-string that starts with one. Any other head, such as
    `sys.argv[1]` or `Path(__file__).parents[1]`, may name a folder of the repo, so it is no temp head.
    A temp call given a folder (`dir=`, a third argument, `*args` or `**kwargs`) may make it in the repo.
    `_test_temp.run_folder()` counts as a temp call when it is given no argument."""
    import ast
    while isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Div)):
        node = node.left
    if isinstance(node, ast.JoinedStr):
        return bool(node.values) and _py_plain_field(node.values[0]) and _py_temp_head(node.values[0].value, env)
    if isinstance(node, ast.Name):
        return env.get(node.id) == [_PY_TEMP]
    if isinstance(node, ast.Attribute) and node.attr == "name":   # `TemporaryDirectory().name`
        return _py_temp_head(node.value, env)
    if isinstance(node, ast.Call):
        name = _py_call_name(node)
        if name == "run_folder":   # `_test_temp.run_folder()` makes a fresh folder under the system temp; a root given to it may be the repo
            return (isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "_test_temp" and not node.args and not node.keywords)
        if name in _PY_TEMP_CALLS:
            return len(node.args) < 3 and not any(isinstance(arg, ast.Starred) for arg in node.args) \
                and not any(keyword.arg in ("dir", None) for keyword in node.keywords)
        if name in _PATH_CTORS or name == "join":
            return bool(node.args) and _py_temp_head(node.args[0], env)
        if name in _PATH_PASS and isinstance(node.func, ast.Attribute):
            return _py_temp_head(node.func.value, env)
    return False


def _py_up(paths, steps: int):
    """Each path `steps` folders up. A temp folder stays a temp folder: nothing under it is judged."""
    out = []
    for path in paths:
        for _ in range(steps if path != _PY_TEMP else 0):
            path = os.path.dirname(path)
        out.append(path)
    return out


def _py_paths(node, env, protected: bool = False):
    """The path strings an expression can hold: a string, `Path(...)`, `a / b`, `os.path.join`, a `+` or
    f-string join (`_py_concat`: every piece known), a name bound to one of those, or a chain of path calls. A part it cannot tell (`Path.cwd()`,
    `os.getcwd()`, `__file__`) is left out, so the literal pieces still join: `Path.cwd() / 'tests'`
    reads `tests`. A join that starts with a temp folder (`_py_temp_head`) holds only that folder.
    Empty when no piece is known. `protected` also reads `joinpath`, which only the protected-path rule counts."""
    import ast
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    if isinstance(node, ast.Name):
        return list(env.get(node.id, ()))
    if isinstance(node, ast.JoinedStr) or isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        if _py_temp_head(node, env):
            return [_PY_TEMP]
        pieces = _py_join_pieces(node)
        return [] if pieces is None else _py_concat(pieces, env, protected)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        if _py_temp_head(node.left, env):
            return [_PY_TEMP]
        left, right = _py_paths(node.left, env, protected), _py_paths(node.right, env, protected)
        if not right:
            return left
        return [_join_path(a, b) for a in (left or [""]) for b in right]
    if isinstance(node, ast.Call):
        func = node.func
        name = _py_call_name(node)
        if _py_temp_head(node, env):
            return [_PY_TEMP]
        if protected and isinstance(func, ast.Attribute) and func.attr == "joinpath":
            out = _py_paths(func.value, env, protected) or [""]
            for options in (_py_paths(arg, env, protected) for arg in node.args):
                if options:
                    out = [_join_path(a, b) for a in out for b in options]
            return out if out != [""] else []
        if name in _PATH_CTORS or name == "join":
            out = [""]
            for options in (_py_paths(arg, env, protected) for arg in node.args):
                if options:
                    out = [_join_path(a, b) for a in out for b in options]
            return out if out != [""] else []
        if name == "expanduser" and len(node.args) == 1:   # `os.path.expanduser(p)`; the method form takes no argument
            return _py_paths(node.args[0], env, protected)
        if isinstance(func, ast.Attribute) and func.attr in _PATH_PASS:
            return _py_paths(func.value, env, protected)
        if name == "home" and isinstance(func, ast.Attribute) and not node.args and (
                getattr(func.value, "id", "") in _PATH_CTORS or getattr(func.value, "attr", "") in _PATH_CTORS):
            return ["~"]   # `Path.home()`; each predicate expands it
        if name in ("dirname", "abspath", "realpath", "normpath") and len(node.args) == 1:
            inner = _py_paths(node.args[0], env, protected)
            return _py_up(inner, 1) if name == "dirname" else inner
    if isinstance(node, ast.Attribute) and node.attr == "parent":
        return _py_up(_py_paths(node.value, env, protected), 1)
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) \
            and node.value.attr == "parents" and isinstance(node.slice, ast.Constant) \
            and isinstance(node.slice.value, int) and node.slice.value >= 0:
        return _py_up(_py_paths(node.value.value, env, protected), node.slice.value + 1)
    return []


def _py_bindings(tree):
    """(end position, name, value expression, statement) of each name a script binds to a path: a simple
    `name = <path>`, and a name taken from a temp call by a tuple (`fd, tmp = mkstemp()`) or by
    `with TemporaryDirectory() as tmp`. In source order."""
    import ast
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            end = (node.end_lineno, node.end_col_offset)
            if isinstance(target, ast.Name):
                out.append((end, target.id, node.value, node))
            elif isinstance(target, ast.Tuple) and isinstance(node.value, ast.Call) \
                    and _py_call_name(node.value) in _PY_TEMP_CALLS:
                out.extend((end, name.id, node.value, node) for name in target.elts if isinstance(name, ast.Name))
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                if isinstance(item.optional_vars, ast.Name) and isinstance(item.context_expr, ast.Call) \
                        and _py_call_name(item.context_expr) in _PY_TEMP_CALLS:
                    end = (item.context_expr.end_lineno, item.context_expr.end_col_offset)
                    out.append((end, item.optional_vars.id, item.context_expr, node))
    return sorted(out, key=lambda event: event[0])


def _py_env_at(tree, length: int, script: str = "", protected: bool = False):
    """A function `env_at(node)`: the path each `name = <path>` binding gave, as it stands where `node`
    begins. One pass in source order; a later top-level assignment replaces the value, one inside an
    `if`, loop, `try` or function adds to it, since either may not run. `script` is the file the body
    came from: `__file__` is that path, so `dirname(__file__)` is the script's own folder. `length` is the body's,
    for `_PY_BOUND`."""
    import ast
    top = {id(statement) for statement in tree.body}
    events = _py_bindings(tree)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            args = node.args
            for arg in args.posonlyargs + args.args + args.kwonlyargs + [args.vararg, args.kwarg]:
                if arg is not None:
                    events.append(((node.lineno, node.col_offset), arg.arg, None, node))
    events.sort(key=lambda event: event[0])

    def env_at(call):
        env = {"__file__": [script]} if script else {}
        env[_PY_BOUND] = length + len(script)
        where = (call.lineno, call.col_offset)
        for end, name, value, node in events:
            if end > where:
                break
            if value is None:   # a parameter: unknown inside its own function, so a same-named name another function bound is no temp folder here
                if (node.lineno, node.col_offset) <= where <= (node.end_lineno, node.end_col_offset):
                    env[name] = []
                continue
            values = _py_paths(value, env, protected)
            if id(node) in top:
                env[name] = values
            else:
                env[name] = env.get(name, []) + [v for v in values if v not in env.get(name, [])]
        return env
    return env_at


def _py_mode_writes(mode) -> bool:
    import ast
    return isinstance(mode, ast.Constant) and isinstance(mode.value, str) and any(c in mode.value for c in "wax+")


def _py_arg(call, index, keyword):
    if len(call.args) > index:
        return call.args[index]
    return next((kw.value for kw in call.keywords if kw.arg == keyword), None)


def _py_written(tree, env_at, protected: bool = False):
    """(call, path expression) of each write call of a script: `open` with a writing mode, `write_text`,
    `write_bytes`, the destination of a copy, a move or a rename. `protected` adds the removals and `touch`
    (`_REMOVE_NAMES`, `rmtree`, `_PATH_REMOVE_METHODS`), which only the protected-path rule counts."""
    import ast
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            if func.id == "open" and _py_mode_writes(_py_arg(node, 1, "mode")):
                out.append((node, _py_arg(node, 0, "file")))
            elif func.id in _COPY_NAMES and len(node.args) >= 2:
                out.append((node, node.args[1]))
            elif protected and (func.id in _REMOVE_NAMES or func.id == "rmtree") and node.args:
                out.append((node, node.args[0]))   # `from os import remove`
        elif isinstance(func, ast.Attribute):
            attr, owner = func.attr, func.value
            module = isinstance(owner, ast.Name) and owner.id in ("os", "shutil", "io", "codecs", "gzip", "bz2")
            if attr in ("write_text", "write_bytes"):
                out.append((node, owner))
            elif attr == "open" and module and _py_mode_writes(_py_arg(node, 1, "mode")):
                out.append((node, _py_arg(node, 0, "file")))
            elif attr == "open" and not module and _py_mode_writes(_py_arg(node, 0, "mode")):
                out.append((node, owner))
            elif attr in _COPY_NAMES and isinstance(owner, ast.Name) and owner.id == "shutil" and len(node.args) >= 2:
                out.append((node, node.args[1]))
            elif protected and (attr in _REMOVE_NAMES and isinstance(owner, ast.Name) and owner.id == "os"
                                or attr == "rmtree" and isinstance(owner, ast.Name) and owner.id == "shutil") and node.args:
                out.append((node, node.args[0]))
            elif protected and attr in _PATH_REMOVE_METHODS and not module and not node.args:
                out.append((node, owner))
            elif attr in ("replace", "rename") and isinstance(owner, ast.Name) and owner.id == "os" \
                    and len(node.args) >= 2:
                out.append((node, node.args[1]))
            elif attr in ("replace", "rename") and not module and len(node.args) == 1 \
                    and _py_paths(owner, env_at(node), protected):
                out.append((node, node.args[0]))   # Path.rename(target) writes the target
    return [(call, expression) for call, expression in out if expression is not None]


_PY_PREFIX_TRIES = 8   # parses of a cut script, at most; each is of no more than `_SCRIPT_READ_LIMIT` bytes


def _py_prefix_tree(body: str):
    """The tree of the longest run of whole lines from the start of a cut script that parses, else None.
    The last line may be partial, so it goes first. A parse error names the line its statement opens
    on (an open bracket or triple quote), so each try cuts there and the search ends in a few tries."""
    import ast
    lines = body.splitlines(keepends=True)[:-1]
    for _ in range(_PY_PREFIX_TRIES):
        if not lines:
            return None
        try:
            return ast.parse("".join(lines))
        except SyntaxError as error:
            line = error.lineno or len(lines)
            lines = lines[:min(line - 1, len(lines) - 1)]
        except ValueError:
            lines = lines[:-1]
    return None


def _py_hit(body: str, cwd: str, predicate, script: str = "", cut: bool = False, protected: bool = False) -> str:
    """`cut` is True for a script file read only up to `_SCRIPT_READ_LIMIT`: it is judged by the part
    that parses (`_py_prefix_tree`), never by the literal fallback, which would count every test-path
    string in the file beside any write call."""
    import ast
    import textwrap
    if cut:
        tree = _py_prefix_tree(body)
        if tree is None:
            return ""
    else:
        try:
            tree = ast.parse(textwrap.dedent(body))
        except (SyntaxError, ValueError):
            tree = None
    if tree is None:
        # Unparsable (a shell variable in an unquoted body, a Python 2 line): a literal path the
        # predicate accepts, beside a write call in the same body, counts.
        if _PY_WRITE_CALL.search(body) or (protected and _PY_REMOVE_CALL.search(body)):
            for match in _STRING_LITERAL.finditer(body):
                text = match.group(1) or match.group(2)
                if predicate(text, cwd):
                    return text
        return ""
    env_at = _py_env_at(tree, len(body), script, protected)
    for call, expression in _py_written(tree, env_at, protected):
        for path in _py_paths(expression, env_at(call), protected):
            if predicate(path, cwd):
                return path
    return ""


# A python script acts on files and processes only through the modules in `_PY_ACTING`. `py_spots` reads it with
# `ast`: each name an import binds to one of them must be the callee of a shell call of os or subprocess with
# literal arguments (an alias resolves: `import subprocess as sp`, `from os import system`), or a name that acts
# on nothing (`_py_inert`). Any other use (shutil.copy, os.chmod, a call held in a variable) cannot be told, so
# the script reads whole, as a shell reads it. A comment or a plain string is text.
_PY_ACTING = ("os", "subprocess", "shutil", "pty", "asyncio", "posix", "nt", "sys", "importlib", "ctypes",
              "multiprocessing", "pathlib", "builtins", "runpy", "_posixsubprocess")
_OS_SPOT = re.compile(r"system|popen|startfile|exec\w*|spawn\w*|posix_spawn\w*")
_SUBPROCESS_SPOTS = ("run", "call", "check_call", "check_output", "Popen", "getoutput", "getstatusoutput")
_PY_FILE_ONLY = ("pathlib", "shutil")
_PY_INERT = ("subprocess.PIPE", "subprocess.DEVNULL", "subprocess.STDOUT")
_PY_DYNAMIC = ("eval", "exec", "compile", "__import__", "__builtins__", "import_module", "globals", "locals",
               "vars")
# The keyword arguments of a shell call that set what runs: a variable there cannot be told.
_PY_SPOT_KEYWORDS = ("args", "executable")


def _py_spot_name(name: str) -> str:
    """The dotted `name` when that call hands its text to a shell (`os.system`, `subprocess.run`), else ''."""
    module, _, call = name.rpartition(".")
    if module == "os" and _OS_SPOT.fullmatch(call) or module == "subprocess" and call in _SUBPROCESS_SPOTS:
        return name
    return ""


def _py_inert(name: str) -> bool:
    """True for a dotted name of an acting module that names or reads things and acts on nothing: os.path, a
    subprocess constant, and every name of sys but sys.modules, which can swap a module for another."""
    return (name in _PY_INERT or name == "os.path" or name.startswith("os.path.")
            or name.startswith("sys.") and name.split(".")[1] != "modules")


def _py_literal(node) -> bool:
    import ast
    if isinstance(node, ast.Constant):
        return True
    return isinstance(node, (ast.List, ast.Tuple)) and all(_py_literal(each) for each in node.elts)


def _py_bindable(node) -> bool:
    """True for a value a name can be bound to and still be read: a literal, a string or a list built from parts
    (an f-string, a `+` join, a `%` or `.format` fill, a list with a name in it), and the home folder
    (`expanduser(...)`, `Path.home()`). The parts it cannot tell read as `INLINE_UNREAD` where the name is used."""
    import ast
    if _py_literal(node) or isinstance(node, (ast.JoinedStr, ast.List, ast.Tuple)) or _py_is_path_home(node):
        return True
    if isinstance(node, ast.BinOp):
        return isinstance(node.op, (ast.Add, ast.Mod))
    if isinstance(node, ast.Call):
        return (_py_call_name(node) == "expanduser" and len(node.args) == 1) or (
            isinstance(node.func, ast.Attribute) and node.func.attr == "format")
    return False


def _py_import_bindings(tree):
    """{name: dotted name} for each name an import binds to an acting module or a name of one: `import os.path`
    binds `os` to os, `import os.path as p` binds `p` to os.path, `from shutil import copy as c` binds `c` to
    shutil.copy. None for a `from` import of every name, which binds names that cannot be told."""
    import ast
    bound = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for each in node.names:
                top = each.name.split(".")[0]
                if top in _PY_ACTING:
                    bound[each.asname or top] = each.name if each.asname else top
        elif (isinstance(node, ast.ImportFrom) and node.module and not node.level
              and node.module.split(".")[0] in _PY_ACTING):
            for each in node.names:
                if each.name == "*":
                    return None
                bound[each.asname or each.name] = node.module + "." + each.name
    return bound


_PY_RM_LINES = {"shutil.rmtree": "rm -rf", "os.remove": "rm", "os.unlink": "rm", "os.rmdir": "rmdir",
                "os.removedirs": "rmdir"}
_PY_PATH_RM_LINES = {"unlink": "rm", "rmdir": "rmdir"}   # Path(...).unlink(), Path(...).rmdir()
_PY_ARGV_CALLS = ("asyncio.create_subprocess_exec",)     # the argv is the positional arguments themselves


def _py_dotted(func, bound) -> str:
    """The dotted name a call's function holds with its first name resolved through the imports
    (`sp.run` -> `subprocess.run`, `system` -> `os.system`), else ''."""
    import ast
    attrs = []
    while isinstance(func, ast.Attribute):
        attrs.append(func.attr)
        func = func.value
    if isinstance(func, ast.Name) and func.id in bound:
        return ".".join([bound[func.id]] + attrs[::-1])
    return ""


def _py_text(node, literals, env, loose: bool = True, depth: int = 0):
    """The one string an expression holds: a literal, a name bound once to one, `expanduser(x)` as x (the
    guard reads `~` as it reads a typed one), or, when `loose`, the single path `_py_paths` reads: a path
    with a part it cannot tell left out is a path, never a command. None when it is not one string, or a
    folder a temp call made (nothing under it is judged)."""
    import ast
    if depth > 4:
        return None
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else None
    if isinstance(node, ast.Name) and node.id in literals:
        return _py_text(literals[node.id], literals, env, loose, depth + 1)
    if isinstance(node, ast.Call) and _py_call_name(node) == "expanduser" and len(node.args) == 1 \
            and not node.keywords:
        return _py_text(node.args[0], literals, env, loose, depth + 1)
    if _py_is_path_home(node):
        return "~"
    paths = _py_paths(node, env) if loose else []
    return paths[0] if len(paths) == 1 and paths[0] != _PY_TEMP else None


def _py_is_path_home(node) -> bool:
    """True for `Path.home()` and `pathlib.Path.home()`, the home folder as `expanduser("~")` is: the guard reads each as
    a typed `~`. Matched by name, as `expanduser` is."""
    import ast
    func = node.func if isinstance(node, ast.Call) else None
    if not isinstance(func, ast.Attribute) or func.attr != "home" or node.args or node.keywords:
        return False
    owner = func.value
    return (isinstance(owner, ast.Name) and owner.id == "Path") or (isinstance(owner, ast.Attribute) and owner.attr == "Path")


def _py_argv(node, literals, env, depth: int = 0):
    """The list of strings a literal list or tuple holds (or a name bound once to one), else None."""
    import ast
    if depth > 4:
        return None
    if isinstance(node, ast.Name) and node.id in literals:
        return _py_argv(literals[node.id], literals, env, depth + 1)
    if not isinstance(node, (ast.List, ast.Tuple)):
        return None
    words = [_py_text(each, literals, env) for each in node.elts]
    return None if any(word is None for word in words) else words


_PY_FORMAT_FIELD = re.compile(r"\{\{|\}\}|\{[^{}]*\}")
_PY_PERCENT_FIELD = re.compile(r"%%|%(?:\([^)]*\))?[-#0 +]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[hlL]?[diouxXeEfFgGcrsa]")


def _py_template(node, literals, env, depth: int = 0) -> str:
    """The text of a string expression with each part it cannot tell written as `INLINE_UNREAD`: an f-string
    field, a `%` or `.format` field, a name or a call, a part of a concatenation. A part `_py_text` can tell is
    its text."""
    import ast
    text = _py_text(node, literals, env, loose=False)
    if text is not None:
        return text
    if depth > 4:
        return INLINE_UNREAD
    if isinstance(node, ast.Name) and node.id in literals:
        return _py_template(literals[node.id], literals, env, depth + 1)
    if isinstance(node, ast.JoinedStr):
        return "".join(
            each.value if isinstance(each, ast.Constant) else
            _py_template(each.value, literals, env, depth + 1)
            if isinstance(each, ast.FormattedValue) and each.conversion == -1 and each.format_spec is None
            else INLINE_UNREAD for each in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _py_template(node.left, literals, env, depth + 1) + _py_template(node.right, literals, env, depth + 1)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        fmt = _py_text(node.left, literals, env, loose=False)
        if fmt is not None:
            return _PY_PERCENT_FIELD.sub(lambda field: "%" if field.group() == "%%" else INLINE_UNREAD, fmt)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        fmt = _py_text(node.func.value, literals, env, loose=False)
        if fmt is not None:
            return _PY_FORMAT_FIELD.sub(
                lambda field: {"{{": "{", "}}": "}"}.get(field.group(), INLINE_UNREAD), fmt)
    return INLINE_UNREAD


def _py_words_template(node, literals, env, depth: int = 0):
    """The words of a list or tuple (or a name bound once to one, or two joined with `+`), each as `_py_template`
    reads it, or None when the expression is no list. A `*name` item is one unread word."""
    import ast
    if depth > 4:
        return None
    if isinstance(node, ast.Name) and node.id in literals:
        return _py_words_template(literals[node.id], literals, env, depth + 1)
    if isinstance(node, (ast.List, ast.Tuple)):
        return [INLINE_UNREAD if isinstance(each, ast.Starred) else _py_template(each, literals, env)
                for each in node.elts]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _py_words_template(node.left, literals, env, depth + 1)
        right = _py_words_template(node.right, literals, env, depth + 1)
        return None if left is None or right is None else left + right
    return None


def _shell_word(word: str) -> str:
    """`word` quoted as one shell word, except `INLINE_UNREAD` and `INLINE_HOME`, which stay bare so a shell reads `$name`."""
    return word if word in (INLINE_UNREAD, INLINE_HOME) else shlex.quote(word)


def _shell_join(words) -> str:
    return " ".join(_shell_word(word) for word in words)


def _py_unread_line(words=None, text=None):
    """The shell line for words or a text that hold `INLINE_UNREAD`, or '' when it names no program or no static
    word: the program is the first word, and a line of only unread parts says nothing a rule can judge."""
    if words is not None:
        if not words or words[0].startswith(INLINE_UNREAD) or not any(
                word.replace(INLINE_UNREAD, "").strip() for word in words):
            return ""
        return _shell_join(words)
    if text is None or text.lstrip().startswith(INLINE_UNREAD) or not text.replace(INLINE_UNREAD, "").strip():
        return ""
    return text


_PY_EXEC_NAME = re.compile(r"os\.(exec|spawn)([lv])p?(e?)")   # execl, execvp, spawnlpe, ...: l = argv as arguments, v = a list
_PY_SHELLS = ("sh", "bash", "zsh", "dash", "ksh")


def _py_exec_words(node, dotted, literals, env):
    """The argv words of an `os.exec*` or `os.spawn*` call (each as `_py_template` reads it), or None for any other
    call or an argv that is no list. The path arg comes first (after the mode of a spawn); the `l` forms take the
    argv as the arguments that follow it, and a name that ends in `e` takes an environment as the last one; the `v`
    forms take the argv as one list."""
    import ast
    found = _PY_EXEC_NAME.fullmatch(dotted)
    if not found:
        return None
    after = 1 if found.group(1) == "exec" else 2
    if len(node.args) <= after:
        return None
    if found.group(2) == "v":
        return _py_words_template(node.args[after], literals, env)
    items = node.args[after:len(node.args) - 1 if found.group(3) else None]
    return [INLINE_UNREAD if isinstance(each, ast.Starred) else _py_template(each, literals, env) for each in items]


def _py_signal(node) -> str:
    """The signal an `os.kill` call names, as the word `kill` takes it (`9`, `KILL`), else ''."""
    import ast
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return str(node.value)
    name = node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""
    return name[3:] if name.startswith("SIG") and name[3:].isalnum() else ""


def _py_int(node):
    import ast
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _py_int(node.operand)
        return None if inner is None else -inner
    return node.value if isinstance(node, ast.Constant) and type(node.value) is int else None


def _py_rm_targets(node, literals, env):
    """The paths a removal can reach: the one string `_py_text` reads, else each path `_py_paths` reads. A folder a
    temp call made is no target."""
    text = _py_text(node, literals, env)
    return [text] if text is not None else [path for path in _py_paths(node, env) if path != _PY_TEMP]


def _py_home_env(tree, bound):
    """`tree` with each `os.environ["HOME"]` and `os.environ.get("HOME")` written as the literal `INLINE_HOME`, so every
    reader of `_py_shell_lines` sees the home as a typed `$HOME`. `bound` resolves the names (`import os as o`, `from os
    import environ`). Any other environment name is left as it is."""
    import ast

    def is_home(node):
        if isinstance(node, ast.Subscript):
            key = node.slice.value if type(node.slice).__name__ == "Index" else node.slice
            return _py_dotted(node.value, bound) == "os.environ" and isinstance(key, ast.Constant) \
                and key.value == "HOME"
        return isinstance(node, ast.Call) and _py_dotted(node.func, bound) == "os.environ.get" and bool(node.args) \
            and isinstance(node.args[0], ast.Constant) and node.args[0].value == "HOME"

    for parent in ast.walk(tree):
        for field, value in ast.iter_fields(parent):
            if isinstance(value, list):
                value[:] = [ast.copy_location(ast.Constant(value=INLINE_HOME), each) if is_home(each) else each
                            for each in value]
            elif is_home(value):
                setattr(parent, field, ast.copy_location(ast.Constant(value=INLINE_HOME), value))
    return tree


_PY_PATH_READS = ("read_text", "read_bytes")   # Path(...).read_text(), Path(...).read_bytes()


def _py_read_targets(node, dotted, literals, env):
    """The files a call reads, as the paths a typed `cat` would name: `open(path)` with no write,
    append, create or update in the mode, and `Path(path).read_text()` or `.read_bytes()`. A path with a part it cannot
    tell is no target (the line would be `cat $unread`, which no rule judges). An `open` whose mode it cannot tell is read
    as a write."""
    import ast
    if isinstance(node.func, ast.Attribute) and node.func.attr in _PY_PATH_READS and not dotted:
        return _py_rm_targets(node.func.value, literals, env)
    if not (isinstance(node.func, ast.Name) and node.func.id == "open"):
        return []
    mode = node.args[1] if len(node.args) > 1 else next((kw.value for kw in node.keywords if kw.arg == "mode"), None)
    if mode is not None and not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)
                                 and not set(mode.value) & set("wax+")):
        return []
    path = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "file"), None)
    return [] if path is None else _py_rm_targets(path, literals, env)


def _py_shell_lines(tree, length: int):
    """The shell lines a python script runs, each as the line typed would read: the string a shell call takes,
    the argv of a call that takes a list (`shlex.join`), the argv of an `os.exec*` or `os.spawn*` call
    (`_py_exec_words`, and the string of a `sh -c` argv as a line of its own), `rm` for a removal of a path it can
    tell, `kill` for an `os.kill` of a literal pid. A name bound once to a literal list or string resolves. Every call whose
    argument cannot be told keeps its static words and writes `INLINE_UNREAD` for each part it cannot tell (a
    variable, an f-string field, a concatenated name), as a shell reads `pkill -f $NAME`; a line that starts with
    one or has no static word gives no line (`_py_unread_line`). Nothing is added for a script that names the
    names of an acting module with a `from ... import *`."""
    import ast
    bound = _py_import_bindings(tree)
    if bound is None:
        return []
    tree = _py_home_env(tree, bound)
    counts, literals = {}, {}
    for _end, name, value, statement in _py_bindings(tree):
        counts[name] = counts.get(name, 0) + 1
        if isinstance(statement, ast.Assign) and _py_bindable(value):
            literals[name] = value
    for node in ast.walk(tree):   # `cmd += "; rm -rf x"` changes the text a name holds, so the name holds no one text
        if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            counts[node.target.id] = counts.get(node.target.id, 0) + 2
    literals = {name: value for name, value in literals.items() if counts[name] == 1}
    env_at = _py_env_at(tree, length)
    out = []

    def add(line):
        if line.strip() and line not in out:
            out.append(line)

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        env = env_at(node)
        dotted = _py_dotted(node.func, bound)
        arg = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "args"), None)
        if dotted in _PY_RM_LINES and node.args:
            for path in _py_rm_targets(node.args[0], literals, env):
                add(_PY_RM_LINES[dotted] + " " + _shell_word(path))
        elif dotted in ("os.kill", "os.killpg") and len(node.args) in (1, 2):
            pid = _py_int(node.args[0])
            signal = _py_signal(node.args[1]) if len(node.args) == 2 else ""
            if pid is not None:
                add("kill " + ("-" + signal + " " if signal else "") + str(-pid if dotted == "os.killpg" else pid))
        elif (exec_words := _py_exec_words(node, dotted, literals, env)) is not None:
            add(_py_unread_line(words=exec_words))
            if len(exec_words) > 2 and os.path.basename(exec_words[0]) in _PY_SHELLS and exec_words[1] == "-c":
                add(_py_unread_line(text=exec_words[2]))   # the string `sh -c` runs, as a line of its own
        elif dotted in _PY_ARGV_CALLS:
            words = [_py_text(each, literals, env) for each in node.args]
            if words and None not in words:
                add(_shell_join(words))
            else:
                add(_py_unread_line(words=[_py_template(each, literals, env) for each in node.args]))
        elif dotted in ("os.system", "os.popen", "asyncio.create_subprocess_shell") or (
                dotted.startswith("subprocess.") and _py_spot_name(dotted)):
            if arg is None:
                continue
            text = _py_text(arg, literals, env, loose=False)
            words = _py_argv(arg, literals, env)
            if text is not None:
                add(text)
            elif words:
                add(_shell_join(words))
            else:
                listed = _py_words_template(arg, literals, env)
                add(_py_unread_line(words=listed) if listed is not None
                    else _py_unread_line(text=_py_template(arg, literals, env)))
        elif isinstance(node.func, ast.Attribute) and node.func.attr in _PY_PATH_RM_LINES and not node.args \
                and not dotted:
            for path in _py_rm_targets(node.func.value, literals, env):
                add(_PY_PATH_RM_LINES[node.func.attr] + " " + _shell_word(path))
        for path in _py_read_targets(node, dotted, literals, env):
            add("cat " + _shell_word(path))
    return out


def py_spots(script: str, lines: bool = False, files: bool = True):
    """The shell text of each call of a python script that hands a string to a shell, as `os.system('...')`,
    or None when the script cannot be told: it uses an acting module another way (`_PY_ACTING`), reaches code by
    another route (`eval`, `__import__`), or a shell call takes an argument that is no literal. The caller then
    reads the whole script as shell. A script that does not parse raises SyntaxError or ValueError: python
    runs none of it. With `lines`, the shell lines the script runs instead (`_py_shell_lines`), never None, and
    [] for a script that does not parse: the reader of inline code (`inline_code_lines`) reads those as typed
    commands. Only the parse is caught: an error of the reader itself is a crash, never "does not parse". With `files` False the
    caller asks only what reaches a shell, so a module that acts on files alone (`_PY_FILE_ONLY`) makes no script
    untold."""
    import ast
    import textwrap
    source = textwrap.dedent(script)
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        if lines:
            return []
        raise
    if lines:
        return _py_shell_lines(tree, len(source))
    bound = _py_import_bindings(tree)
    if bound is None:
        return None
    if not files:
        bound = {name: dotted for name, dotted in bound.items() if dotted.split(".")[0] not in _PY_FILE_ONLY}
    calls, callee_names, parents = [], set(), {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
        if isinstance(node, ast.Name) and node.id in _PY_DYNAMIC:
            return None
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in bound:
            spot, base = _py_spot_name(bound[func.value.id] + "." + func.attr), func.value
        elif isinstance(func, ast.Name) and func.id in bound:
            spot, base = _py_spot_name(bound[func.id]), func
        else:
            continue
        if spot:
            calls.append((node, spot))
            callee_names.add(id(base))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Name) or node.id not in bound or id(node) in callee_names:
            continue
        name, parent = bound[node.id], parents.get(id(node))
        if not (_py_inert(name) or isinstance(parent, ast.Attribute) and parent.value is node
                and _py_inert(name + "." + parent.attr)):
            return None
    out = []
    for node, spot in calls:
        args = list(node.args) + [kw.value for kw in node.keywords if kw.arg in _PY_SPOT_KEYWORDS]
        if (not args or not all(_py_literal(arg) for arg in args) or any(kw.arg is None for kw in node.keywords)
                or any(isinstance(arg, ast.Starred) for arg in node.args)):
            return None
        out.append(spot + "(" + ", ".join(ast.get_source_segment(source, arg) or "" for arg in args) + ")")
    return out


_JS_STR = (r"""(?:'([^'\n]*)'|"([^"\n]*)"|`([^`$]*)`|([A-Za-z_$][\w$]*)(?![\w$]|\s*[.(])"""
           r"""|path\s*\.\s*(?:join|resolve)\s*\(([^()]*)\))""")
_JS_ONE = re.compile(
    r"\b(?:writeFileSync|writeFile|appendFileSync|appendFile|createWriteStream)\s*\(\s*" + _JS_STR)
_JS_TWO = re.compile(
    r"(?:\b(?:copyFileSync|copyFile|renameSync|cpSync)|\bfs(?:\.promises)?\s*\.\s*(?:rename|cp))"
    r"\s*\(\s*" + _JS_STR + r"\s*,\s*" + _JS_STR)
_JS_BIND = re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*")
_JS_VALUE = re.compile(_JS_STR)
_JS_JOIN_PIECE = re.compile(r"""\s*(?:'([^']*)'|"([^"]*)"|`([^`$]*)`|([A-Za-z_$][\w$]*))\s*$""")
_JS_CWD = re.compile(r"process\s*\.\s*cwd\s*\(\s*\)")
_JS_TEMP_STEP = re.compile(
    r"\s*(?:await\s+)?(?:(?:[A-Za-z_$][\w$]*\s*\.\s*)*(tmpdir|mkdtempSync|mkdtemp)\s*\("
    r"|path\s*\.\s*(?:join|resolve)\s*\(|([A-Za-z_$][\w$]*)(?![\w$]|\s*[.(]))")


def _js_temp_head(body: str, at: int, env, depth: int = 0) -> bool:
    """True when the expression at `at` starts with a folder a temp call made: `os.tmpdir()`, a name bound
    to one, a `path.join` that starts with one, or `fs.mkdtempSync` given one. A mkdtemp prefix that starts
    anywhere else makes the folder there, maybe in the repo, as python's `dir=` does: no temp head."""
    match = _JS_TEMP_STEP.match(body, at)
    if not match or depth > 4:
        return False
    if match.group(2):
        return env.get(match.group(2)) == [_PY_TEMP]
    if match.group(1) == "tmpdir":
        return True
    return _js_temp_head(body, match.end(), env, depth + 1)


def _js_join(args: str, env) -> list:
    """The paths `path.join(...)` or `path.resolve(...)` can hold: each quoted piece, and each name bound
    to a path (`__dirname`, a `const`), joined in order. A later piece it cannot tell is left out, as for
    python. A first piece it cannot tell may be any folder, the repo's or not, so nothing under it is
    judged: empty. A temp folder stays a temp folder (`_PY_TEMP`)."""
    out = [""]
    for number, piece in enumerate(args.split(",")):
        match = _JS_JOIN_PIECE.match(piece)
        quoted = next((g for g in match.groups()[:3] if g is not None), None) if match else None
        options = [quoted] if quoted is not None else list(env.get(match.group(4), ())) if match else []
        if not options:
            if number == 0:
                return []
            continue
        out = [a if a == _PY_TEMP else _join_path(a, b.lstrip("/")) if a else b for a in out for b in options]
    return out if out != [""] else []


def _js_values(groups, env):
    """The path strings one `_JS_STR` match holds, from its five groups."""
    quoted = next((g for g in groups[:3] if g is not None), None)
    if quoted is not None:
        return [quoted]
    if groups[3]:
        return list(env.get(groups[3], ()))
    if groups[4] is not None:
        return _js_join(groups[4], env)
    return []


def _js_hit(body: str, cwd: str, predicate, script: str = "") -> str:
    """`script` is the file the body came from: `__filename` is that path and `__dirname` its folder."""
    env = {"__filename": [script], "__dirname": [os.path.dirname(script)]} if script else {}
    for match in _JS_BIND.finditer(body):
        if _js_temp_head(body, match.end(), env):
            values = [_PY_TEMP]
        elif _JS_CWD.match(body, match.end()):
            values = [""]   # the cwd itself, so a join from it reads repo-relative
        else:
            value = _JS_VALUE.match(body, match.end())
            values = _js_values(value.groups(), env) if value else []
        if values:
            known = env.setdefault(match.group(1), [])
            known.extend(v for v in values if v not in known)
    for match in _JS_ONE.finditer(body):
        for path in _js_values(match.groups(), env):
            if predicate(path, cwd):
                return path
    for match in _JS_TWO.finditer(body):
        for path in _js_values(match.groups()[5:], env):   # the second operand is the one written
            if predicate(path, cwd):
                return path
    return ""


def _inline_script_at(tokens):
    """(kind, index of the script word) for a `python -c SCRIPT` or `node -e SCRIPT` command, else None."""
    index = resolve_command(tokens) if tokens else None
    if index is None:
        return None
    name = basename(tokens[index])
    kind = "py" if _PY_COMMAND.match(name) else "js" if _NODE_COMMAND.match(name) else ""
    flag = _PY_C_FLAG if kind == "py" else _NODE_EVAL_FLAG
    for at in range(index + 1, len(tokens) - 1):
        if kind and flag.match(tokens[at]):
            return kind, at + 1
    return None


def _inline_scripts(command: str):
    """Yield (kind, script, segment number, segments, ends) for each `python -c` and `node -e` script."""
    ends = []
    segments = split_segments(_strip_heredoc_bodies_unconditionally(command), ends)
    for number, segment in enumerate(segments):
        if not _has_inline_flag(segment):
            continue
        tokens = segment_tokens(segment)
        found = _inline_script_at(tokens)
        if found:
            yield found[0], str(tokens[found[1]]), number, segments, ends


_JS_CALL_TEXT = re.compile(r"[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*\s*\(")
_JS_QUOTED = re.compile(r"""'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)"|`([^`$\\]*)`""")
_JS_ESCAPES = {"n": "\n", "t": "\t", "r": "\r"}


def _js_string(arg: str):
    """The text of a js string literal argument, else None."""
    found = _JS_QUOTED.fullmatch(arg.strip())
    if not found:
        return None
    text = next(group for group in found.groups() if group is not None)
    return re.sub(r"\\(.)", lambda each: _JS_ESCAPES.get(each.group(1), each.group(1)), text)


_JS_HOME_ENV = re.compile(r"process\s*\.\s*env\s*(?:\.\s*HOME|\[\s*(?P<q>['\"`])HOME(?P=q)\s*\])")


def _js_unread_text(arg: str, literals=None, homedir=None) -> str:
    """The text of a js argument: a string literal, a template, or pieces joined with `+`, with each part it cannot
    tell (a name, a call, a `${}` field) written as `INLINE_UNREAD`. A name in `literals` (`_js_literals`) is its
    string. A piece that the pattern `homedir` matches (`os.homedir()`) is `~`, as a shell reads the home. `process.env.HOME` is `INLINE_HOME`, a typed `$HOME`; any other
    environment name stays `INLINE_UNREAD`."""
    from guard_env import _call_args
    text = ""
    for piece in _call_args(arg.strip(), 0, True, sep="+"):
        piece = piece.strip()
        quoted = _js_string(piece)
        if quoted is not None:
            text += quoted
        elif len(piece) > 1 and piece[0] == piece[-1] == "`":
            text += _js_template_text(piece[1:-1])
        elif literals and piece in literals:
            text += literals[piece]
        elif homedir and homedir.fullmatch(piece):
            text += "~"
        elif _JS_HOME_ENV.fullmatch(piece):
            text += INLINE_HOME
        else:
            text += INLINE_UNREAD
    return text


def _js_template_text(body: str) -> str:
    """The text inside a template's backticks, each `${...}` field (braces nested) as `INLINE_UNREAD`."""
    out, i = [], 0
    while i < len(body):
        if body.startswith("${", i):
            depth, i = 1, i + 2
            while i < len(body) and depth:
                depth += (body[i] == "{") - (body[i] == "}")
                i += 1
            out.append(INLINE_UNREAD)
        elif body[i] == "\\" and i + 1 < len(body):
            out.append(_JS_ESCAPES.get(body[i + 1], body[i + 1]))
            i += 2
        else:
            out.append(body[i])
            i += 1
    return "".join(out)


_JS_DECLARED_STRING = re.compile(r"(?<![\w$.])(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?=['\"`])")
_JS_ENDS_STATEMENT = re.compile(r"[ \t]*(?:[;,}\n]|$)")
# A string built from parts: quoted strings and templates (`${}` fields allowed), and names, joined with `+`.
_JS_PART = r"""(?:'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`|[A-Za-z_$][\w$]*(?:\.[\w$]+|\[[^\[\]]*\])*)"""
_JS_BUILT_STRING = re.compile(_JS_PART + r"(?:[ \t]*\+[ \t]*" + _JS_PART + r")*")


def _js_literals(text: str, shape: str) -> dict:
    """{name: string} for each `const|let|var name = "<literal>"`, or a string built from literals, templates and names
    joined with `+` (each part it cannot tell is `INLINE_UNREAD`, as `_js_unread_text` reads it), of a node script whose name is assigned nowhere else
    (no second declaration, no `=`, `+=` or `++`): the name holds that string wherever it is read, as a python name
    bound once to a literal does. `text` and `shape` are the two views of `js_views`: a declaration counts where
    `shape` shows code, and the string is cut from `text`."""
    found = {}
    for decl in _JS_DECLARED_STRING.finditer(text):
        quoted = _JS_BUILT_STRING.match(text, decl.end())
        if not quoted or shape[decl.start()] != text[decl.start()] or not _JS_ENDS_STATEMENT.match(text, quoted.end()):
            continue
        value = _js_unread_text(quoted.group(0), found)
        name = re.escape(decl.group(1))
        assigned = re.findall(
            r"(?<![\w$.])" + name + r"\s*(?:[-+*/%&|^]|\*\*|<<|>>>?|&&|\|\||\?\?)?=(?![=>])"
            r"|(?<![\w$.])" + name + r"\s*(?:\+\+|--)|(?:\+\+|--)\s*" + name + r"(?![\w$])", shape)
        if len(assigned) == 1:
            found[decl.group(1)] = value
    return found


_JS_RM_NAMES = ("rmSync", "rmdirSync", "rm", "rmdir")
_JS_FS_MODULE = r"(?:node:)?fs(?:/promises)?"
_JS_OS_MODULE = r"(?:node:)?os"
_JS_GLOBALS = {_JS_FS_MODULE: "fs", _JS_OS_MODULE: "os"}   # the built-in modules `node -e` holds as globals, with no require


def _js_require(module: str, label: str) -> str:
    """The pattern of `require("<module>")`; `label` names its quote group, so two of them fit in one pattern."""
    return r"require\s*\(\s*(?P<" + label + r">['\"`])" + module + r"(?P=" + label + r")\s*\)"


def _js_module_use(text: str, shape: str, module: str):
    """(names, members) that a node script binds to the node module `module` (a pattern of its names, as
    `_JS_FS_MODULE`). `names` are the names of the whole module (`const fs = require("fs")`, `import fs from "fs"`,
    `import * as fs from "fs"`). `members` is {member: [bound name]} for the members it destructures
    (`const {rmSync, rm: del} = require("fs")`, `import {rm as del} from "fs"`). Only a binding in code counts. `node -e`
    holds `fs` and `os` as globals (`_JS_GLOBALS`), so the global name is always one of the module's names."""
    from guard_env import _js_members
    names, members = [_JS_GLOBALS[module]], {}

    def code(found):
        return shape[found.start()] == text[found.start()]

    for found in re.finditer(r"(?<![\w$.])(?:const|let|var)\s+(" + _JS_NAME + r")\s*=\s*" + _js_require(module, "q")
                             + r"(?:\.promises)?", text):
        if code(found):
            names.append(found.group(1))
    for found in re.finditer(r"(?<![\w$.])import\s+(?:\*\s*as\s+)?(" + _JS_NAME + r")\s+from\s*(?P<q>['\"`])" + module
                             + r"(?P=q)", text):
        if code(found):
            names.append(found.group(1))
    for found in re.finditer(r"(?<![\w$.])(?:const|let|var)\s*\{([^{}]*)\}\s*=\s*" + _js_require(module, "q")
                             + r"(?:\.promises)?", text):
        for member, bound in (_js_members(found.group(1)) or []) if code(found) else []:
            members.setdefault(member, []).append(bound)
    for found in re.finditer(r"(?<![\w$.])import\s*\{([^{}]*)\}\s*from\s*(?P<q>['\"`])" + module + r"(?P=q)", text):
        for member, bound in (_js_members(found.group(1)) or []) if code(found) else []:
            members.setdefault(member, []).append(bound)
    return names, members


def _js_call_ends(text: str, shape: str, module: str, member_names) -> list:
    """The offset after the open paren of each call, in code, to one of `member_names` of the node module `module`:
    `require("<module>").name(`, `bound.name(` and `bound.promises.name(` for a name bound to the module, and
    `name(` for a name bound to the member."""
    names, members = _js_module_use(text, shape, module)
    called = "|".join(member_names)
    forms = [_js_require(module, "q") + r"(?:\.promises)?\.(?:" + called + r")\s*\("]
    forms += [r"(?<![\w$.])" + re.escape(name) + r"(?:\.promises)?\.(?:" + called + r")\s*\(" for name in names]
    forms += [r"(?<![\w$.])" + re.escape(bound) + r"\s*\(" for member in member_names for bound in members.get(member, [])]
    return [call.end() for form in forms for call in re.finditer(form, text)
            if shape[call.start()] == text[call.start()]]


def _js_homedir_pattern(text: str, shape: str):
    """The pattern of an expression that reads the home folder in a node script: `require("os").homedir()`,
    `os.homedir()` for a name bound to the module, and `homedir()` for a name bound to that member."""
    names, members = _js_module_use(text, shape, _JS_OS_MODULE)
    forms = [_js_require(_JS_OS_MODULE, "q") + r"\.homedir\s*\(\s*\)"]
    forms += [re.escape(name) + r"\.homedir\s*\(\s*\)" for name in names]
    forms += [re.escape(bound) + r"\s*\(\s*\)" for bound in members.get("homedir", [])]
    return re.compile("|".join(forms))


def _js_rm_line(path: str) -> str:
    """`rm -rf <path>`, the path quoted as one shell word, with each `INLINE_UNREAD` and `INLINE_HOME` in it left bare."""
    parts = re.split("(" + re.escape(INLINE_UNREAD) + "|" + re.escape(INLINE_HOME) + ")", path)
    return "rm -rf " + "".join(part if part in (INLINE_UNREAD, INLINE_HOME) else shlex.quote(part) if part else ""
                               for part in parts)


def _js_delete_lines(text: str, shape: str, literals: dict) -> list:
    """`rm -rf <path>` for each recursive delete of a node script: `fs.rmSync`, `fs.rmdirSync`, `fs.promises.rm` and
    `fs.promises.rmdir` (the module read as `_js_call_ends` reads it) whose options name `recursive` and do not say
    `recursive: false`. The path is the first argument as `_js_unread_text` reads it: a literal, a name bound once
    to one, `os.homedir()` as `~`, anything else `INLINE_UNREAD`. A delete with no `recursive` option is not read."""
    from guard_env import _call_args
    homedir = _js_homedir_pattern(text, shape)
    out = []
    for at in _js_call_ends(text, shape, _JS_FS_MODULE, _JS_RM_NAMES):
        args = [arg.strip() for arg in _call_args(text, at, True, shape) if arg.strip()]
        options = args[1] if len(args) > 1 else ""
        if not args or not re.search(r"\brecursive\b", options) or re.search(r"\brecursive\s*:\s*false\b", options):
            continue
        line = _js_rm_line(_js_unread_text(args[0], literals, homedir))
        if line not in out:
            out.append(line)
    return out


_JS_READ_NAMES = ("readFileSync", "readFile", "createReadStream")


def _js_read_lines(text: str, shape: str, literals: dict) -> list:
    """`cat <path>` for each read of a file in a node script: `fs.readFileSync`, `fs.readFile` and `fs.createReadStream`
    (the module read as `_js_call_ends` reads it, `fs.promises.readFile` too). The path is the first
    argument as `_js_unread_text` reads it. A path with a part it cannot tell gives no line (`cat $unread` is no line a
    rule judges)."""
    from guard_env import _call_args
    out = []
    for at in _js_call_ends(text, shape, _JS_FS_MODULE, _JS_READ_NAMES):
        args = [arg.strip() for arg in _call_args(text, at, True, shape) if arg.strip()]
        if not args:
            continue
        path = _js_unread_text(args[0], literals)
        line = "cat " + shlex.quote(path) if path and INLINE_UNREAD not in path else ""
        if line and line not in out:
            out.append(line)
    return out


def _js_shell_lines(script: str):
    """The shell lines a node script runs, read from the call texts `script_spots` finds with its pattern reader
    (no child process, no TypeScript parse): the string a call takes, or the command and the list of strings
    that follows it (`shlex.join`), and `rm -rf` for each recursive fs delete (`_js_delete_lines`). The whole-script
    reading that `script_spots` gives a call it cannot tell holds no call text, so it adds no line. A string it
    cannot tell keeps its static words and writes `INLINE_UNREAD` for each part it cannot tell (`_js_unread_text`).
    A name bound once to a string literal is that string (`_js_literals`)."""
    from guard_env import _call_args, script_spots
    from guard_mask_script import js_views
    text, shape = js_views(script)
    literals = _js_literals(text, shape)
    out = []
    for call in script_spots(script, "js", unread=True):
        head = _JS_CALL_TEXT.match(call)
        if call == script or not head or not call.rstrip().endswith(")"):
            continue
        args = [arg.strip() for arg in _call_args(call, head.end(), True) if arg.strip()]
        first = _js_unread_text(args[0], literals) if args else ""
        if not first.replace(INLINE_UNREAD, "").strip() or first.lstrip().startswith(INLINE_UNREAD):
            continue
        words = [first]
        if len(args) > 1 and args[1].startswith("["):
            words += [_js_unread_text(each, literals) for each in _call_args(args[1], 1, True) if each.strip()]
        line = _shell_join(words) if len(words) > 1 else first
        if line not in out:
            out.append(line)
    return out + [line for line in _js_delete_lines(text, shape, literals) + _js_read_lines(text, shape, literals)
                  if line not in out]


_INLINE_LINES = {}   # (kind, script) -> its shell lines: one reading per script in a call, however many rules ask


def inline_code_lines(tokens) -> list:
    """The shell lines inside the `python -c` or `node -e` code of one segment, read as the typed commands they
    run (`py_spots` with `lines`, and `_js_shell_lines`). [] for any other segment, for python that does not
    parse (python runs none of it) and for a call that holds no static word. A part of a call it cannot tell is
    `INLINE_UNREAD`. The caller reads any other failure as a crash."""
    found = _inline_script_at(tokens) if tokens else None
    if not found:
        return []
    key = (found[0], str(tokens[found[1]]))
    if key not in _INLINE_LINES:
        _INLINE_LINES[key] = py_spots(key[1], lines=True) if key[0] == "py" else _js_shell_lines(key[1])
    return _INLINE_LINES[key]


def inline_command_lines(command: str) -> list:
    """The shell lines inside each `python -c` and `node -e` code of a whole command (`inline_code_lines`)."""
    return [line for kind, script, number, segments, _ends in _inline_scripts(command)
            for line in inline_code_lines(segment_tokens(segments[number]) or [])]


_SCRIPT_READ_LIMIT = 256 * 1024
_PY_VALUE_FLAGS = ("-W", "-X", "-Q", "--check-hash-based-pycs")
_NODE_VALUE_FLAGS = ("-r", "--require", "--import", "--loader", "--experimental-loader", "-C", "--conditions",
                     "--env-file", "--input-type", "--title")
_HEREDOC_TARGET = re.compile(
    r"""(?<![\d&<>])>>?(?![&>])\s*(?:'([^']+)'|"([^"]+)"|([^\s'"<>|;&()]+))"""
    r"""|\btee\s+(?:-\S+\s+)*(?:'([^']+)'|"([^"]+)"|([^\s'"<>|;&()-][^\s'"<>|;&()]*))""")


def _script_file_arg(tokens, index: int, kind: str):
    """The script file an interpreter command runs: its first argument that is no flag, else None.
    `-c` / `-e` / `-m` / `-` (a body, a module, stdin) name no file. A flag that takes a value is skipped
    with it; bun and deno name the file after `run`."""
    values = _PY_VALUE_FLAGS if kind == "py" else _NODE_VALUE_FLAGS
    at = index + 1
    while at < len(tokens):
        token = str(tokens[at])
        at += 1
        if token == "--":
            return str(tokens[at]) if at < len(tokens) else None
        if kind == "py" and (_PY_C_FLAG.match(token) or token.startswith("-m")):
            return None
        if kind == "js" and _NODE_EVAL_FLAG.match(token):
            return None
        if token.startswith("-"):
            if token == "-":
                return None
            if token in values:
                at += 1
            continue
        if kind == "js" and token == "run" and basename(str(tokens[index])).split(".")[0] in ("bun", "deno"):
            continue
        return token
    return None


def _script_path(name: str, where: str) -> str:
    """The absolute path a script argument names from folder `where`, else '' (it holds a variable or
    a command substitution, so it cannot be told)."""
    if not name or "$" in name or "`" in name:
        return ""
    name = os.path.expanduser(name)
    if not os.path.isabs(name):
        if not where:
            return ""
        name = os.path.join(where, name)
    return os.path.normpath(name)


def _read_script(path: str):
    """(text, cut): the first `_SCRIPT_READ_LIMIT` bytes of a script file, and True when the file runs past
    them. ('', False) for a folder, a missing or an unreadable file."""
    try:
        if not os.path.isfile(path):
            return "", False
        with open(path, "rb") as handle:
            data = handle.read(_SCRIPT_READ_LIMIT + 1)
    except OSError:
        return "", False
    return data[:_SCRIPT_READ_LIMIT].decode("utf-8", "replace"), len(data) > _SCRIPT_READ_LIMIT


def _heredoc_scripts(raw: str, segments, ends, cwd: str) -> dict:
    """{absolute path: [(segment number, body, replaces), ...]} of each file a heredoc in `raw` writes (`cat > f <<EOF`,
    `cat >> f <<EOF`, `tee [-a] f <<EOF`), in the order the bodies come: the script the run of that file
    executes, when it runs after the write. Every body counts: an append adds to the file, it never hides it.
    `replaces` is True when the write surely overwrites the file (`_heredoc_replaces`)."""
    written = {}
    for reading in (False, True):
        used = set()
        for _quote, body, header in _split_heredocs(raw, reading)[1]:
            for number, segment in enumerate(segments):
                if number in used or "<<" not in segment or segment.strip() not in header:
                    continue
                match = _HEREDOC_TARGET.search(segment)
                if not match:
                    continue
                used.add(number)
                target = next(group for group in match.groups() if group)
                at = dir_before_segment(segments, number, cwd, ends) or cwd
                path = _script_path(target, at)
                entry = (number, body, _heredoc_replaces(segments, number, ends, match.group()))
                if path and entry not in written.setdefault(path, []):
                    written[path].append(entry)
                break
    return written


def _heredoc_replaces(segments, number: int, ends, redirect: str) -> bool:
    """True when the heredoc write of `segments[number]` surely overwrites its file: no append (`>>`, `tee -a`), not
    after `||` or a test, in no `if`, loop, `case`, group or function, and after `&&` only behind `cd` or `mkdir`: else
    the old file may be what runs."""
    if redirect.lstrip().startswith(">>") or re.match(r"tee\s+(?:-\S+\s+)*(?:-\w*a|--append)\b", redirect):
        return False
    if number and ends[number - 1] == "||":
        return False
    at = number
    while at and ends[at - 1] == "&&":
        at -= 1
        if segments[at].split()[:1] not in (["cd"], ["mkdir"]):
            return False
    if any(re.match(r"\s*(?:[({]|function\s|[\w-]+\s*\(\))", segment) for segment in segments[:number + 1]):
        return False
    for segment in segments[:number + 1]:
        words = segment.split()
        if words and words[0] in ("if", "then", "else", "elif", "for", "while", "until", "do", "case", "test", "[", "[["):
            return False
    return True


def _rewritten(segments, path: str) -> bool:
    """True when one of these segments may write `path` again: it names the file, or is a git verb that restores one."""
    named = re.compile(r"(?<![\w.-])" + re.escape(basename(path)) + r"(?![\w.-])|\bgit\b.*\s(?:checkout|restore|stash|reset)\b")
    return any("<<" not in segment and named.search(segment) for segment in segments)


def _script_file_hit(raw: str, cwd: str, predicate) -> str:
    """The test path a script file run by `python3 f.py` or `node f.js` writes: the file as it stands on
    disk, and each heredoc body of the same command that writes it before the run. When such a heredoc overwrites
    the file, the text judged starts there and the disk copy is not read. The disk copy is not read either when its real
    path is a `test_*` script that `predicate` accepts and that lies in a repository (a test script run by name):
    a builder cannot write it. A folder, a missing or an unreadable file is no hit. `__file__` and `__dirname` are the
    script's own path and folder."""
    from guard_paths import repo_rel   # loads after this file
    ends = []
    segments = split_segments(_strip_heredoc_bodies_unconditionally(raw), ends)
    written = None
    for number, segment in enumerate(segments):
        if not (_PY_HEADER.search(segment) or _NODE_HEADER.search(segment)):
            continue
        tokens = segment_tokens(segment)
        index = resolve_command(tokens) if tokens else None
        if index is None:
            continue
        name = basename(tokens[index])
        kind = "py" if _PY_COMMAND.match(name) else "js" if _NODE_COMMAND.match(name) else ""
        script = _script_file_arg(tokens, index, kind) if kind else None
        if script is None:
            continue
        at = dir_before_segment(segments, number, cwd, ends) or cwd
        path = _script_path(script, at)
        if not path:
            continue
        if written is None:
            written = _heredoc_scripts(raw, segments, ends, cwd) if "<<" in raw else {}
        before = [(body, replaces and not _rewritten(segments[made + 1:number], path))
                  for made, body, replaces in written.get(path, ()) if made < number]
        last = max((i for i, (_body, replaces) in enumerate(before) if replaces), default=None)
        bodies = [(body, False) for body, _replaces in before[last or 0:]]
        real = os.path.realpath(path)   # a link may spell a writable file as a test of the repository
        if last is None and not (basename(real).startswith("test_") and predicate(real, at)
                                 and repo_rel(real, at, outside=False) is not None):
            bodies.append(_read_script(path))
        for body, cut in bodies:
            if not body:
                continue
            hit = _py_hit(body, at, predicate, path, cut) if kind == "py" else _js_hit(body, at, predicate, path)
            if hit:
                return hit
    return ""


def interpreter_may_write(raw: str) -> bool:
    """True when `raw` holds a heredoc or an inline flag and a write call an interpreter body could make:
    the cheap match that gates `interpreter_write_hit` for a caller that pays to learn its predicate."""
    return ("<<" in raw or any(flag in raw for flag in _INLINE_FLAG_WORDS)) and bool(
        _PY_WRITE_CALL.search(raw) or _PY_NESTED_OPEN.search(raw) or _JS_ONE.search(raw) or _JS_TWO.search(raw))


def interpreter_write_hit(raw: str, cwd: str, predicate, script_files: bool = False, protected: bool = False) -> str:
    """Return the path a python or node script in `raw` writes that `predicate(path, cwd)` accepts, else ''.
    Read: the body of each heredoc fed to python or node, quoted or not, and each `python -c` and
    `node -e` script. With `script_files`, also each script file a python or node command runs by name
    (read from disk, and from each heredoc of the same command that writes it before the run). Only the
    builder-test check asks for that: it reads files, which no other caller pays for. A script that only
    reads a path, or names it in a string, hits nothing. `protected` also counts the removals, `touch` and
    `joinpath` that only the protected-path rule reads.
    A crash of the scan reads as no hit: it must never skip the rules after it."""
    try:
        return _interpreter_write_hit(raw, cwd, predicate, script_files, protected)
    except Exception:
        return ""


def _js_with_home(script: str) -> str:
    """The node script with each direct read of the home folder written as `~`, which the path predicates expand."""
    from guard_mask_script import js_views
    home = "(?:" + _js_homedir_pattern(*js_views(script)).pattern + ")"
    script = re.sub(r"\$\{\s*" + home + r"\s*\}", "~", script)
    script = re.sub(home + r"\s*\+\s*(?P<opens>['\"`])", lambda found: found["opens"] + "~", script)
    return re.sub(home, "'~'", script)


def interpreter_scripts(raw: str, cwd: str, follow_cd: bool = False):
    """Yield (kind, script, folder) for each python ("py") and node ("js") script `raw` feeds: the body of each heredoc
    whose header names one (the folder is `cwd`, or with `follow_cd` the one the shell is in when it runs), and each `python -c` and `node -e` script (the folder the shell is in
    when it runs). The one reading of these scripts; `_interpreter_write_hit` and the handoff rules take it from here."""
    if "<<" in raw:
        seen = set()
        ends = []
        segments = split_segments(_strip_heredoc_bodies_unconditionally(raw), ends) if follow_cd else []
        folders = list(segment_dirs(segments, cwd, ends))
        for reading in (False, True):   # bash's own walk, and the one where a contraction's `'` is text
            used = set()
            for _quote, body, header in _split_heredocs(raw, reading)[1]:
                number = next((n for n, segment in enumerate(segments)
                               if n not in used and "<<" in segment and segment.strip() in header), None)
                used.add(number)
                where = cwd if number is None else folders[number] or cwd
                if (header, body) in seen:
                    continue
                seen.add((header, body))
                if _PY_HEADER.search(header):
                    yield "py", body, where
                elif _NODE_HEADER.search(header):
                    yield "js", body, where
    if any(flag in raw for flag in _INLINE_FLAG_WORDS):
        folders = None   # every script of `raw` comes with the same segments, so one walk serves them all
        for kind, script, number, segments, ends in _inline_scripts(raw):
            folders = list(segment_dirs(segments, cwd, ends)) if folders is None else folders
            yield kind, script, folders[number] or cwd


def _interpreter_write_hit(raw: str, cwd: str, predicate, script_files: bool = False, protected: bool = False) -> str:
    for kind, script, at in interpreter_scripts(raw, cwd):
        hit = _py_hit(script, at, predicate, protected=protected) if kind == "py" else _js_hit(script, at, predicate)
        if hit:
            return hit
    return _script_file_hit(raw, cwd, predicate) if script_files else ""


# The installer swaps the next line for `INSTALL_ID = "<id>"` at copy time; guard.py compares the
# ids across the modules it loads. In the repo it stays a comment, which counts as a match.
# INSTALL_ID = "uninstalled"
