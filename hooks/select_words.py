"""The words of a profile's `select` (REPLAY_PROFILES, hooks/mutate_guard.py): what each placeholder means.
Every reader that runs a `select` makes its command here."""
import os

# The claude-settings checkout that runs this module, and the picker in it that a `select` names by {settings}.
SETTINGS_HOME = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHARED_PICKER = "{settings}/lint/shared_picker.py"


def select_argv(select, *paths) -> list:
    """The command that `select` makes for `paths`: the word {path} or {paths} becomes the paths, and {settings} in a
    word the root of the claude-settings checkout that runs it, so the tool it names is that version's. More than one
    path is for a command that `takes_many`."""
    argv = []
    for part in select:
        if part in ("{path}", "{paths}"):
            argv.extend(paths)
        else:
            argv.append(part.replace("{settings}", SETTINGS_HOME).replace("{path}", paths[0]))
    return argv


def takes_many(select) -> bool:
    """True for a `select` of the shared picker, or one with the word {paths}: it takes many paths in one run and
    answers each after a `== <path>` line."""
    return SHARED_PICKER in select or "{paths}" in select
