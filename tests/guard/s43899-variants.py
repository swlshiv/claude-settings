# section 43899
# The shape variants (decision guard-guards-mistakes-only: a form counts only when Claude could write it by mistake or
# from a misread task). Each guard rule has one canonical deny row, drawn from the cases above, and this section re-runs
# that command in each shape a routine mistake takes: a wrapper, a shell's -c or -Command, an eval, an env prefix, a
# chain. Every variant must print the canonical's rule. The shape words are read from hooks/guard_core.py's own lists
# (rule building-allow-list-is-the-constant), never copied here.
# Cost: one guard start per variant, 1921 cases (71 rules x 27 shapes, plus 4 reader rows), about 9 minutes for the family
# (GUARD_FAMILY=shape-variants). The section builds no fixture of its own: each variant reuses its canonical row's folders.
FAMILY = "shape-variants"

import shlex  # noqa: E402  a variant quotes the canonical command as one shell word
import guard_core as core  # noqa: E402  the shape lists the guard itself reads (hooks/guard_core.py)

# The shapes the guard leaves open on purpose. A variant in one of these shapes is pinned ALLOWED, unless its rule already
# refuses it (OPEN_REFUSED_TODAY): the guard lets it through today, and the record that says it stays open is cited. A pin
# goes red when a later change closes the gap, so that change must also rewrite the pin. The ANSI-C shape cites the two notes
# that hold the decision (docs/notes/raw-text-ansi-c-quote.md and docs/notes/gh-write-ansi-c-quote.md). The nested shell shape
# cites docs/notes/bash-c-nesting-first-hit-only.md.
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
    """[(shape, text)] for one canonical command: each mistake shape of it, built from the guard's lists."""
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


def shape_label(text):
    """A rule or row name as a variant's case name. _family files any name holding `rm-var` in the rm-var family, wherever
    it sits, so the text is spelled `rm var` here: the variants of the rm-var rules stay in this section's family."""
    return text.replace("rm-var", "rm var")


def canonical_rows(rows):
    """{rule: row}: the first deny row per rule whose command is one plain Bash command. A row is one this section reads
    from the cases above, so no command is copied here (remold, P12)."""
    picked = {}
    for row in rows:
        command = row["tool_input"].get("command") if row["tool"] == "Bash" else None
        if (row["expected"] != "deny" or not row["rule"] or row["rule"] == CHAIN_ASK or row["raw"] is not None
                or row["event"] or not isinstance(command, str) or any(mark in command for mark in SHAPE_NOT_PLAIN)):
            continue
        picked.setdefault(row["rule"], row)
    return picked


# Measured on origin/main: the rules whose guard already refuses an open shape with their own rule name. The
# shape is closed for them, so their variant is a deny row. Every other rule's open variant is pinned allowed. A later change
# that adds or drops a refusal moves that rule's pin, so the change says so here. Each set answers to its shape's record in
# SHAPE_OPEN: the two ANSI-C notes for ansi-c, docs/notes/bash-c-nesting-first-hit-only.md for nested-bash-c.
# relay-grant-words is measured on this branch's send reader (hooks/send_text.py). The reader reads a quoted-shell `mail send`
# (ANSI-C, or a nested `bash -c`) and refuses a body it cannot give whole under relay-grant-words, so that rule's variant in
# those two shapes is a deny row. Ruling: "Fix the reader, then block what stays unreadable" (the messaging lane's pick),
# settled by the owner's "You can merge", 12:28 CST, Dec 20, 2026.
OPEN_REFUSED_TODAY = {
    "ansi-c": frozenset({"agent-tree-scratch", "builder-test-edit", "fg-bash-while-bg", "frozen-path", "git-env-set",
                         "handoff-unread", "message-time-matches-clock", "playwright-browsers-path",
                         "relay-grant-words"}),
    "nested-bash-c": frozenset({
        "agent-tree-scratch", "background-end", "browser-keychain", "builder-test-edit", "destructive-delete",
        "detached-launch", "draft-pr", "fg-bash-while-bg", "force-push", "frozen-path", "gh-write-cloud", "git-env-set",
        "handoff-unread", "hook-bypass", "impeccable-review-only", "linked-node-modules", "live-stream", "machine-wide-kill",
        "merge-bare-call", "merge-confirm-repo", "merge-role-proof", "message-time-matches-clock", "pick-cites-ruling",
        "playwright-browsers-path", "playwright-install", "pr-body-empty-edit-guard", "pr-create-session-link",
        "process-args", "push-agent-branch", "push-all-main", "readonly-shell-write", "ready-pr-push", "relay-grant-words",
        "rm-var-unguarded", "roadmap-one-writer", "simulator-boot-bypass", "simulator-boot-cap", "simulator-boot-route",
        "simulator-boot-twin", "verdict-claim-needs-run", "waiting-raw-commit", "wsl-allow-list"}),
}

# A shape that another rule's refusal stops before the canonical's own rule: its variant prints that refuser, not the
# canonical's rule (P3). Each row is (refuser, rules, shape prefixes). Measured on origin/main: handoff-shell-write refuses a
# shell or eval wrap of a session-handoff write before the rule the canonical row names. Measured on this branch: the send
# reader cannot give the body of an ANSI-C `$'...'` mail send, so relay-grant-words refuses it before pick-cites-ruling or
# verdict-claim-needs-run. The shapes that reach the canonical's own rule (the wrappers, the env prefix, the chain) keep it.
WRAP_REFUSERS = (
    ("handoff-shell-write", frozenset({"handoff-checked-stamp", "handoff-sections", "handoff-too-big"}),  # glossary-ok: the guard's own rule ids, emitted by the guard; a rule is not renamed in a test
     ("shell:", "eval:", "ansi-c", "nested-bash-c")),
    ("relay-grant-words", frozenset({"pick-cites-ruling", "verdict-claim-needs-run"}), ("ansi-c",)),
)


def expected_for(rule, shape):
    """(verdict, printed rule) one variant must give, as measured on origin/main and this branch: a refuser of WRAP_REFUSERS
    that stops the shape first, an open shape pinned allowed, or the canonical's own deny."""
    for refuser, rules, shapes in WRAP_REFUSERS:
        if rule in rules and shape.startswith(shapes):
            return "deny", refuser
    if shape in SHAPE_OPEN and rule not in OPEN_REFUSED_TODAY[shape]:
        return "allow", None
    return "deny", rule


# The rows the sections above registered: this section is the last one loaded, so the snapshot is every canonical candidate.
SHAPE_ROWS = list(CASES)
SHAPE_CANONICAL = canonical_rows(SHAPE_ROWS)

# P7, scope before subject: an empty scope would pass with no case, so it stops the run instead.
if not SHAPE_CANONICAL or not shape_wrappers() or not shape_eval_words() or not shape_shell_words():
    sys.exit("fixture setup failed: shape-variants found no canonical deny row, or guard_core's shape lists are empty; "
             "the section would pass with no case")

for _rule, _row in sorted(SHAPE_CANONICAL.items()):
    for _shape, _text in shape_texts(_row["tool_input"]["command"]):
        _expect, _printed = expected_for(_rule, _shape)
        _kw = dict(tool="Bash", cwd=_row["cwd"], env_path=_row["env_path"],
                   session=_row["session"], config=_row["config"], agent_id=_row["agent_id"],
                   no_root=_row["no_root"], agent_type=_row["agent_type"], transcript=_row["transcript"],
                   max_seconds=_row["max_seconds"], env=_row["env"], guard=_row["guard"], crash=_row["crash"],
                   **dict(_row["tool_input"], command=_text))
        if _expect == "allow":
            # Pinned open: the guard allows this shape today, and SHAPE_OPEN names the record that keeps it open.
            _name = "shape open: %s, %s, from %s" % (shape_label(_rule), _shape, shape_label(_row["name"]))
            add(_name, "allow", carries=(), lacks=(), **_kw)
        else:
            # The canonical's reason fragments name its own rule, so a variant that another rule refuses carries none.
            _carries = _row["carries"] if _printed == _rule else ()
            _name = "shape: %s, %s, from %s" % (shape_label(_rule), _shape, shape_label(_row["name"]))
            add(_name, "deny", rule=_printed, carries=_carries, lacks=_row["lacks"], **_kw)
        CASES[-1]["temp"] = _row["temp"]        # the same temp folder as the canonical row (see TEMP_DIR)
        CASES[-1]["where"] = _row["where"]      # a FAIL line points at the row the rule comes from

# The allowed side of the nested reader (bash -c text is read as a command of its own): a quoted text the call only echoes
# is data, and an assignment before the call does not change what the shell runs. These pin the reader's allow verdicts.
sh("nested reader: a bash -c that only echoes a pkill text is data, allowed", 'bash -c \'echo "pkill -9 node"\'',
   "allow", cwd=NOGIT)
sh("nested reader: a bash -c that runs git status is allowed", "bash -c 'git status'", "allow", cwd=NOGIT)
sh("nested reader: a quoted assignment before bash -c keeps an ampersand in its value as data",
   "TITLE=\"R&D\" bash -c 'echo ok'", "allow", cwd=NOGIT)
sh("nested reader: a quoted assignment before bash -c keeps a semicolon and rm text in its value as data",
   "MSG=\"hi; rm -rf /\" bash -c 'echo ok'", "allow", cwd=NOGIT)
