# section 43889
# The shape variants (decision guard-guards-mistakes-only: a form counts only when Claude could write it by mistake or
# from a misread task). Each guard rule has one canonical deny row, drawn from the cases above, and this section re-runs
# that command in each shape a routine mistake takes: a wrapper, a shell's -c or -Command, an eval, an env prefix, a
# chain. Every variant must print the canonical's rule. The shape words are read from hooks/guard_core.py's own lists
# (rule building-allow-list-is-the-constant), never copied here.
FAMILY = "shape-variants"

import shlex  # noqa: E402  a variant quotes the canonical command as one shell word
import guard_core as core  # noqa: E402  the shape lists the guard itself reads (hooks/guard_core.py)

# The shapes the guard leaves open on purpose. Each is excused: its case pins the open state and cites the record that
# says why. A shape with no record is named for the lane that files one. The ANSI-C shape cites the two notes that hold the
# decision. The nested shell shape is named bash-c-nesting-first-hit-only until its record is filed.
SHAPE_OPEN = {
    "ansi-c": ("raw-text-ansi-c-quote", "gh-write-ansi-c-quote"),
    "nested-bash-c": ("bash-c-nesting-first-hit-only",),
}

# The arg form of each shell word of _SHELLS: pwsh and powershell take -Command, the POSIX shells take -c.
POWERSHELL_WORDS = ("pwsh", "powershell")

# A canonical row is one plain command: a chain, a substitution, a subshell, a heredoc or an ANSI-C string in it would
# change what each variant means, so such a row is no canonical. A rule whose rows all carry one gets no variants.
SHAPE_NOT_PLAIN = ("&", "|", ";", "\n", "$(", "`", "(", ")", "{", "}", "<<", "$'")


def shape_wrappers():
    """The command words a call may wrap a command in: COMMAND_WRAPPERS, minus `&`, which is the background operator
    and not a word that runs a command (the chain shape covers it)."""
    return sorted(word for word in core.COMMAND_WRAPPERS if word != "&")


def shape_eval_words():
    """The runners of _WRAPPERS that take a command text as their argument and are no COMMAND_WRAPPERS entry: `eval`.
    `source` and `.` read a file, not a command text, and `ssh` runs its command on another host, so no local rule
    judges that call; none of the three is a shape a call wraps a local command in."""
    words = [word.replace("\\", "") for word in core._WRAPPERS.split("|")]
    return [word for word in words if word not in core.COMMAND_WRAPPERS and word not in ("source", ".", "ssh")]


def shape_shell_words():
    """The shell words of _INTERPRETERS (the _SHELLS). A non-shell interpreter (python, perl, ruby, node, deno) runs its own
    language, never a shell command text, so a routine mistake does not route a git write through its -c; those words are
    no shape here."""
    return core._SHELLS.split("|")


def shape_texts(command):
    """[(shape, text)] for one canonical command: each mistake shape of it, built from the guard's lists. The shapes that
    SHAPE_OPEN names come last, so their rows read apart from the guarded ones."""
    quoted = shlex.quote(command)
    out = []
    for word in shape_wrappers():
        if word == "timeout":
            text = "timeout 5 " + command   # the wrapper shape the guard reads: a DURATION before the command
        elif word in ("python", "python3"):
            text = word + " bin/verdict " + command   # the repo's runner: the guard reads `python bin/verdict cmd`
        else:
            text = word + " " + command
        out.append(("wrap:" + word, text))
    for word in shape_eval_words():
        out.append(("eval:" + word, "%s %s" % (word, quoted)))
    for word in shape_shell_words():
        flag = "-Command" if word in POWERSHELL_WORDS else "-c"
        out.append(("shell:" + word, "%s %s %s" % (word, flag, quoted)))
    out.append(("env-prefix", "SHAPE_ENV=1 " + command))
    out.append(("chain", "echo x && " + command))
    out.append(("ansi-c", "$'" + command.replace("\\", "\\\\").replace("'", "\\'") + "'"))
    out.append(("nested-bash-c", "bash -c " + shlex.quote("bash -c " + quoted)))
    return out


def canonical_rows(rows):
    """{rule: row}: the first deny row per rule whose command is one plain Bash command. A row is one this section reads
    from the cases above, so no command is copied here (remold, P12). A rule with no plain row is left out, and its name is
    in the run's own list of rules with no variants."""
    picked = {}
    for row in rows:
        command = row["tool_input"].get("command") if row["tool"] == "Bash" else None
        if (row["expected"] != "deny" or not row["rule"] or row["rule"] == CHAIN_ASK or row["raw"] is not None
                or row["event"] or not isinstance(command, str) or any(mark in command for mark in SHAPE_NOT_PLAIN)):
            continue
        picked.setdefault(row["rule"], row)
    return picked


# The rows the sections above registered: this section is the last one loaded, so the snapshot is every canonical candidate.
SHAPE_ROWS = list(CASES)
SHAPE_CANONICAL = canonical_rows(SHAPE_ROWS)

for _rule, _row in sorted(SHAPE_CANONICAL.items()):
    for _shape, _text in shape_texts(_row["tool_input"]["command"]):
        _open = SHAPE_OPEN.get(_shape)
        _name = "shape: %s, %s, from %s" % (_rule, _shape, _row["name"])
        add(_name, "deny", rule=_rule, tool="Bash", cwd=_row["cwd"], env_path=_row["env_path"],
            session=_row["session"], carries=_row["carries"], lacks=_row["lacks"], config=_row["config"],
            agent_id=_row["agent_id"], no_root=_row["no_root"], agent_type=_row["agent_type"],
            transcript=_row["transcript"], max_seconds=_row["max_seconds"], env=_row["env"],
            guard=_row["guard"], crash=_row["crash"], **dict(_row["tool_input"], command=_text))
        CASES[-1]["temp"] = _row["temp"]        # the same temp folder as the canonical row (see TEMP_DIR)
        CASES[-1]["where"] = _row["where"]      # a FAIL line points at the row the rule comes from
