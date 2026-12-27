"""The guard's zsh-var-modifier family: a bare `$NAME:` that zsh reads as a modifier.

guard.py is the only entry point, and it calls this check in its fixed order.

Rule index:

  zsh-var-modifier
      deny. In a zsh session, a typed shell command that holds an unbraced `$NAME:` followed by a letter zsh reads
      as a modifier, which changes the value. Text zsh does not expand passes: single quotes, an escaped `$`, a
      comment, and the script of `bash -c` or `eval`. `${NAME}:` passes. Of a heredoc body, only the `$( )` and
      backtick substitutions under an unquoted delimiter are read. An owner override lifts it.
      Decision `zsh-var-modifier`, which lists what is not read.
"""
# INSTALL_ID = "uninstalled"

import os
import re

from guard_core import _split_heredocs, split_segments, walk_quotes
from guard_env import substitution_commands
import guard_core  # attribute call keeps `refuse` readable by rule_audit

# A name, a positional or a special parameter, with its subscript. The letters are the ones measured with
# `zsh -fc` (hooks/test_guard_zsh_var.py): `f`, `g` and `w` change the text only when a modifier follows them.
BARE_MODIFIER = re.compile(r"\$((?:[A-Za-z_]\w*|\d+|[@*#?$!\-])(?:\[[^\]\s]*\])?):(?=[fgw]*[acehlqrstuAPQ])")
WORD_REST = re.compile(r"""[^\s"'`;|&()<>]*""")
# A name that a `$(` follows. `substitution_commands` writes the substitution as `x`, which would join the name.
NAME_BEFORE_SUBSTITUTION = re.compile(r"(\$\w+)(?=\$\()")

ZSH_VAR_REASON = (
    "Rule (zsh-var-modifier): zsh reads a letter after a bare `$NAME:` as a modifier and changes the value. "
    "Write it braced: %s. For a modifier you mean, put it inside the braces, as in `${file:t}`. "
    "(decision zsh-var-modifier)"
)


def session_shell_is_zsh() -> bool:
    """The one read of the session's shell: CLAUDE_CODE_SHELL when set, else SHELL."""
    shell = os.environ.get("CLAUDE_CODE_SHELL") or os.environ.get("SHELL") or ""
    return os.path.basename(shell).startswith("zsh")


def bare_modifier_words(text: str) -> list:
    """(word, braced form) for each bare `$NAME:<modifier>` zsh would expand in one command text."""
    found = []
    for segment in split_segments(text):   # drops comments
        skip = -1
        for index, char, quote in walk_quotes(segment):   # an escaped pair yields its backslash, never its `$`
            if char != "$" or quote not in ("", '"') or index == skip:
                continue
            if segment[index + 1:index + 2] == "$":
                skip = index + 1   # `$$` is one parameter
            match = BARE_MODIFIER.match(segment, index)
            if match:
                rest = WORD_REST.match(segment, match.end()).group()
                found.append(("$%s:%s" % (match.group(1), rest), "${%s}:%s" % (match.group(1), rest)))
    return found


def first_shell_hit(call):
    """Refuse (rule zsh-var-modifier) a typed command zsh would change. It runs before the other shell rules, which
    would judge a word that is not the word that runs. No process and no file read."""
    raw = getattr(call, "raw", None) or ""
    dollar = raw.find("$")
    if dollar < 0 or raw.find(":", dollar) < 0 or not session_shell_is_zsh():
        return
    # Every heredoc body goes, a shell's too: another shell reads it. An unquoted body's substitutions come back below.
    # The lane's walk alone: it reads `\EOF` and `'END-X'` as quoted delimiters, as zsh does. `strip_heredoc_bodies`
    # also keeps the lines of main's narrower walk, for rules that judge what a later command may run.
    stripped = "\n".join(_split_heredocs(raw)[0]) if "<<" in raw else raw
    stripped = NAME_BEFORE_SUBSTITUTION.sub(r"\1 ", stripped)
    hits = {}
    # Each substitution is a text of its own, so a quote inside `"$( )"` reads as the shell reads it.
    for text in substitution_commands(raw, stripped, outer=True, arithmetic=False):
        hits.update(bare_modifier_words(text))
    if hits:
        guard_core.refuse(call.tool, "deny", "zsh-var-modifier",
                          ZSH_VAR_REASON % ", ".join("`%s` for `%s`" % (braced, word) for word, braced in hits.items()),
                          " ".join(hits))
