# section 43732
FAMILY = "compaction-audit"
# While the audit is owed, compaction-audit allows the one remedy command it prints: guard.audit_helper_hit compares the
# call's command with reread_check.audit_helper_command, as exact text. The same call written another way runs the same
# file with the same arguments, so the rule should judge it the same: the spellings below must be allowed. The other
# spellings name another file, another session, or more than the helper, and stay refused.
# Each command is read from the refusal text the guard returns (the backticked command after "print the brief with"),
# never typed here, so a drift in the printed text fails a case. The helpers are the compaction-audit ones of section
# 43700 (ca_copy, ca_config, ca_owed, ca_call, CA_BASH, CA_HANDOFF, ca_crash_line) and the verdict helpers of sections
# 35642 (_decision) and 36421 (ov_want). A spelling that must pass is a RED case on main, which allows only the exact
# text. A spelling that must stay refused, and the exact text itself, are GREEN pins.
import shlex

AR_RULE = "compaction-audit"
AR_REMEDY_RE = re.compile(r"print the brief with `([^`]*)`")
AR_LINKS = os.path.join(ROOT, "ar-links")       # the symlinks a spelling reaches the helper through
AR_LEAK = os.path.join(ROOT, "ar-leak.txt")     # the file a piped spelling would write, if it ran


def ar_crashes(cfg):
    """How many guard-crash lines the config folder's guard.log holds. A crash fails open, so a crashed call reads as an
    allow; a count that rises during one call says the call crashed."""
    try:
        with open(os.path.join(cfg, "guard.log"), encoding="utf-8") as handle:
            return sum(1 for line in handle if "guard-crash" in line)
    except OSError:
        return 0


def ar_judge(folder, cfg, command, where=None, home=None):
    """One Bash call through the copy's guard, run from `where` (None: the suite's folder). -> (decision, reason, crashed)."""
    before = ar_crashes(cfg)
    run = _decision(ca_call(folder, cfg, "Bash", {"command": command}, where, home=home))
    return run[0], run[1], ar_crashes(cfg) > before


def ar_words(command):
    """The words of a command, read with the shell's own quoting rules."""
    return shlex.split(command)


def ar_setup(name):
    """The copy, the config folder and the printed remedy, with the audit owed. -> (folder, cfg, command, why). The Bash
    call before the remedy is judged first, so the remedy is read from the compaction-audit refusal and nothing else."""
    folder = ca_copy("intact", drop_layout=False)
    cfg = ca_config("ar-%s-cfg" % name, None)
    _, why = ca_owed(folder, cfg)
    if why:
        return folder, cfg, "", why
    command, why = ar_remedy(folder, cfg)
    return folder, cfg, command, why


def ar_remedy(folder, cfg, home=None):
    """The command the compaction-audit refusal of an ordinary Bash call prints, with the audit owed. -> (command, why)."""
    decision, reason, _ = ar_judge(folder, cfg, CA_BASH["command"], home=home)
    why = ov_want(decision, reason, "deny", AR_RULE)
    if why:
        return "", "setup: the Bash call before the remedy was not refused by compaction-audit: %s" % why
    return ar_printed(reason)


def ar_printed(reason):
    """The remedy command in a refusal or Stop text. -> (command, why)."""
    found = AR_REMEDY_RE.search(reason)
    if not found or "--audit-brief" not in found.group(1):
        return "", "setup: the refusal prints no remedy command with --audit-brief: %s" % reason[:160]
    command = found.group(1)
    words = ar_words(command)
    if len(words) != 5 or words[0] != "python3" or words[2:4] != ["--audit-brief", "--handoff"]:
        return "", ("setup: the printed command is not `python3 <script> --audit-brief --handoff <handoff>`: %s"
                    % command[:160])
    return command, ""


def ar_same_file(spelled, script):
    """Scope: the spelling reaches the printed helper, so a case that varies the spelling tests that spelling and not
    another file."""
    return os.path.realpath(spelled) == os.path.realpath(script)


def ar_link(path, target):
    """A symlink at `path` to `target`, made once. A folder target makes a directory link."""
    if not os.path.lexists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.symlink(target, path, target_is_directory=os.path.isdir(target))
    return path


def ar_swap(command, old, new):
    """The printed command with one text swapped for another. The text must sit in the printed command exactly once, so
    a drift in the printed form is a setup fault rather than a verdict. -> (text, where, why)."""
    if command.count(old) != 1:
        return "", None, "setup: %r is not in the printed command exactly once" % old
    return command.replace(old, new), None, ""


def ar_exact(folder, cfg, command):
    """The printed command as the refusal prints it: the control the rest are measured against."""
    return command, None, ""


def ar_exact_from_hooks(folder, cfg, command):
    """The printed absolute command, run from the hooks folder: the spelling is the one allowed, whatever the folder."""
    return command, os.path.dirname(ar_words(command)[1]), ""


def ar_unquoted(folder, cfg, command):
    """The printed command with its shell quotes removed. The words must read back the same, so a path with a space is a
    setup fault, not a verdict."""
    words = ar_words(command)
    bare = " ".join(words)
    if ar_words(bare) != words:
        return "", None, "setup: the printed command has a word that quotes cannot drop, so no bare form exists"
    return bare, None, ""


def ar_bare_windows(folder, cfg, command):
    """The printed command with its quotes removed, read back with no check. On Windows shlex drops the backslashes of the
    paths, so these words name other files than the remedy does, and the guard judges them as they are."""
    return " ".join(ar_words(command)), None, ""


def ar_single_quoted(folder, cfg, command):
    """The script and the handoff path in single quotes, the interpreter and the flags bare."""
    words = ar_words(command)
    if "'" in words[1] or "'" in words[4]:
        return "", None, "setup: the printed script or handoff holds a single quote, so no single-quoted form exists"
    text = "%s '%s' %s %s '%s'" % (words[0], words[1], words[2], words[3], words[4])
    if ar_words(text) != words:
        return "", None, "setup: the single-quoted form does not read back as the printed words"
    return text, None, ""


def ar_hooks_link(folder, cfg, command):
    """The printed script spelled through a symlink to its hooks folder: the same file, reached by another path."""
    words = ar_words(command)
    script = words[1]
    link = ar_link(os.path.join(AR_LINKS, "hooks-link"), os.path.dirname(script))
    spelled = os.path.join(link, os.path.basename(script))
    if not ar_same_file(spelled, script):
        return "", None, "setup: %r is not the printed helper through the hooks link" % spelled
    return '%s "%s" %s %s "%s"' % (words[0], spelled, words[2], words[3], words[4]), None, ""


def ar_install_link(folder, cfg, command):
    """The printed script spelled through a symlink to the install folder that holds its hooks folder."""
    words = ar_words(command)
    script = words[1]
    root = os.path.dirname(os.path.dirname(script))
    link = ar_link(os.path.join(AR_LINKS, "install-link"), root)
    spelled = os.path.join(link, os.path.relpath(script, root))
    if not ar_same_file(spelled, script):
        return "", None, "setup: %r is not the printed helper through the install link" % spelled
    return '%s "%s" %s %s "%s"' % (words[0], spelled, words[2], words[3], words[4]), None, ""


def ar_from_hooks(command, prefix):
    """The printed script written relative to the hooks folder (`prefix` then its file name), run from that folder: the
    payload's cwd and the guard process's working folder are both the hooks folder."""
    words = ar_words(command)
    hooks = os.path.dirname(words[1])
    written = prefix + os.path.basename(words[1])
    if not ar_same_file(os.path.join(hooks, written), words[1]):
        return "", None, "setup: %r does not name the printed helper from the hooks folder" % written
    return '%s %s %s %s "%s"' % (words[0], written, words[2], words[3], words[4]), hooks, ""


def ar_relative_bare(folder, cfg, command):
    return ar_from_hooks(command, "")


def ar_relative_dot(folder, cfg, command):
    return ar_from_hooks(command, "./")


def ar_python_bin(folder, cfg, command):
    """The printed command run through `python`, not `python3`."""
    return ar_swap(command, 'python3 "', 'python "')


def ar_other_session(folder, cfg, command):
    """The printed command, its handoff argument another session's handoff path."""
    other = os.path.join(cfg, "handoffs", OTHER_SESSION + ".md")
    write(other, CA_HANDOFF)
    return ar_swap(command, '"%s"' % ar_words(command)[4], '"%s"' % other)


def ar_extra_flag(folder, cfg, command):
    """The printed command with one more mode flag after the handoff path."""
    return command + " --session-end", None, ""


def ar_swapped_flags(folder, cfg, command):
    """The printed command with --handoff ahead of --audit-brief."""
    swapped, _, why = ar_swap(command, " --audit-brief --handoff ", " --handoff ")
    if why:
        return "", None, why
    return swapped + " --audit-brief", None, ""


def ar_and_chain(folder, cfg, command):
    return command + " && echo done", None, ""


def ar_semi_chain(folder, cfg, command):
    return command + "; echo done", None, ""


def ar_pipe(folder, cfg, command):
    return command + ' | tee "%s"' % AR_LEAK, None, ""


def ar_substitution(folder, cfg, command):
    """The printed command with the handoff argument wrapped in a command substitution."""
    handoff = ar_words(command)[4]
    return ar_swap(command, '"%s"' % handoff, '"$(echo %s)"' % handoff)


def ar_env_prefix(folder, cfg, command):
    return "PYTHONDONTWRITEBYTECODE=1 " + command, None, ""


def ar_symlink_other(folder, cfg, command):
    """The printed script replaced by a symlink, named as the script is, in another folder, that points at another
    script. The guard judges the link's real path, so the call is not the helper."""
    words = ar_words(command)
    other = os.path.join(ROOT, "ar-elsewhere", "other-script.py")
    write(other, "# another script, not the audit helper\n")
    link = ar_link(os.path.join(ROOT, "ar-elsewhere", os.path.basename(words[1])), other)
    return '%s "%s" %s %s "%s"' % (words[0], link, words[2], words[3], words[4]), None, ""


def ar_pass_check(name, spell):
    """The remedy written as `spell` writes it is allowed while the audit is owed, and the ordinary call after it is
    refused, so the audit stays owed. -> (ok, why). The message starts with the spelling's name: one cause per line."""
    folder, cfg, command, why = ar_setup(name)
    if why:
        return False, "%s: %s" % (name, why)
    spelled, where, why = spell(folder, cfg, command)
    if why:
        return False, "%s: %s" % (name, why)
    decision, reason, crashed = ar_judge(folder, cfg, spelled, where)
    if crashed:
        return False, "%s: the guard crashed on the remedy, so the call was not judged: %s" % (name, ca_crash_line(cfg))
    why = ov_want(decision, reason, "allow", AR_RULE)
    if why:
        return False, "%s: the remedy the refusal prints was refused, want allowed while owed: %s" % (name, why)
    decision, reason, _ = ar_judge(folder, cfg, CA_BASH["command"])
    why = ov_want(decision, reason, "deny", AR_RULE)
    if why:
        return False, "%s: after the allowed remedy the ordinary call was allowed, so the audit is no longer owed: %s" % (
            name, why)
    return True, "%s: the remedy is allowed while the audit is owed, and the ordinary call after it is refused" % name


def ar_refused_check(name, spell):
    """The command written as `spell` writes it is refused by compaction-audit while the audit is owed. -> (ok, why)."""
    folder, cfg, command, why = ar_setup(name)
    if why:
        return False, "%s: %s" % (name, why)
    spelled, where, why = spell(folder, cfg, command)
    if why:
        return False, "%s: %s" % (name, why)
    decision, reason, crashed = ar_judge(folder, cfg, spelled, where)
    if crashed:
        return False, "%s: the guard crashed on the variant, so it was not judged: %s" % (name, ca_crash_line(cfg))
    why = ov_want(decision, reason, "deny", AR_RULE)
    if why:
        return False, "%s: not refused by compaction-audit while the audit is owed: %s" % (name, why)
    return True, "%s: refused by compaction-audit while the audit is owed" % name


# Each spelling of the printed remedy that the rule must allow while the audit is owed. A case fails when its spelling is refused.
# The unquoted spelling is POSIX only: on Windows it is the bare form below, which the rule must refuse.
AR_PASS_CASES = (() if os.name == "nt" else (
    ("compaction-audit: the printed remedy with its quotes removed is allowed while the audit is owed",
     "unquoted", ar_unquoted),
)) + (
    ("compaction-audit: the printed remedy with its script and handoff in single quotes is allowed while the audit is owed",
     "single-quoted", ar_single_quoted),
)
# Windows only: the printed remedy with its quotes removed. shlex drops the backslashes of the paths, so the bare form names
# other files, and the rule must refuse it. ar_bare_windows reads no round trip, so the refusal is judged on those words.
AR_BARE_WIN_CASES = (
    ("compaction-audit: on Windows the printed remedy with its quotes removed is refused while the audit is owed",
     "bare-windows", ar_bare_windows),
) if os.name == "nt" else ()
AR_PASS_LINK_CASES = (
    ("compaction-audit: the printed remedy, script spelled through a symlinked hooks folder, is allowed while owed",
     "hooks-link", ar_hooks_link),
    ("compaction-audit: the printed remedy, script spelled through a symlinked install folder, is allowed while owed",
     "install-link", ar_install_link),
)
# GREEN pins: the exact text, and the printed absolute text run from the hooks folder, stay allowed on main.
AR_ANCHOR_CASES = (
    ("compaction-audit: control, the printed remedy's exact text is allowed while the audit is owed",
     "exact", ar_exact),
    ("compaction-audit: control, the printed absolute remedy run from the hooks folder stays allowed while owed",
     "exact-from-hooks", ar_exact_from_hooks),
)
# GREEN pins: each spelling that names another file, another session, or more than the helper stays refused on main.
AR_REFUSED_CASES = (
    ("compaction-audit: control, the script as a bare file name run from the hooks folder stays refused while owed",
     "relative-bare", ar_relative_bare),
    ("compaction-audit: control, the script as ./ and a file name run from the hooks folder stays refused while owed",
     "relative-dot", ar_relative_dot),
    ("compaction-audit: control, the remedy run through python, not python3, stays refused while the audit is owed",
     "python-bin", ar_python_bin),
    ("compaction-audit: control, the remedy with another session's handoff stays refused while the audit is owed",
     "other-session", ar_other_session),
    ("compaction-audit: control, the remedy with an extra flag stays refused while the audit is owed",
     "extra-flag", ar_extra_flag),
    ("compaction-audit: control, the remedy with its flags swapped stays refused while the audit is owed",
     "swapped-flags", ar_swapped_flags),
    ("compaction-audit: control, the remedy chained with && stays refused while the audit is owed",
     "and-chain", ar_and_chain),
    ("compaction-audit: control, the remedy chained with ; stays refused while the audit is owed",
     "semi-chain", ar_semi_chain),
    ("compaction-audit: control, the remedy piped into a write stays refused while the audit is owed",
     "pipe", ar_pipe),
    ("compaction-audit: control, the remedy with a command substitution in its handoff stays refused while owed",
     "substitution", ar_substitution),
    ("compaction-audit: control, the remedy behind an environment prefix stays refused while the audit is owed",
     "env-prefix", ar_env_prefix),
)
AR_REFUSED_LINK_CASES = (
    ("compaction-audit: control, a symlink named as the helper, in another folder, to another script stays refused",
     "symlink-other", ar_symlink_other),
)
NO_LINK_FOR_AR = "this host gives no symlink, so the symlink spelling of the remedy does not run here"


AR_CHECKS = (
    tuple((label, (lambda slug=slug, spell=spell: ar_pass_check(slug, spell))) for label, slug, spell in AR_ANCHOR_CASES)
    + tuple((label, (lambda slug=slug, spell=spell: ar_pass_check(slug, spell))) for label, slug, spell in AR_PASS_CASES)
    + tuple((label, (lambda slug=slug, spell=spell: ar_refused_check(slug, spell)))
            for label, slug, spell in AR_REFUSED_CASES)
    + tuple((label, (lambda slug=slug, spell=spell: ar_refused_check(slug, spell)))
            for label, slug, spell in AR_BARE_WIN_CASES)
)
if LINKS_MADE:   # the symlink cases need the privilege s00442 probes at import, and skip where it is missing
    AR_CHECKS = AR_CHECKS + tuple(
        (label, (lambda slug=slug, spell=spell: ar_pass_check(slug, spell))) for label, slug, spell in AR_PASS_LINK_CASES
    ) + tuple(
        (label, (lambda slug=slug, spell=spell: ar_refused_check(slug, spell))) for label, slug, spell in AR_REFUSED_LINK_CASES
    )
else:
    for _label, _slug, _spell in AR_PASS_LINK_CASES + AR_REFUSED_LINK_CASES:
        skip_case(_label, NO_LINK_FOR_AR)

LOG_CHECKS = LOG_CHECKS + AR_CHECKS
for _label, _check in AR_CHECKS:
    LOG_FAMILY[_label] = FAMILY


# The owed refusal (decision precompact-handoff, item 16) carries the remedy. Its command runs alone, in its own call: not chained,
# and not beside another call. The case asserts that phrase, not the bare word "alone": the handoff and transcript paths the
# refusal prints could carry that word.
AR_ALONE_OWED_LABEL = ("compaction-audit: the owed refusal says the audit-brief command runs alone, in its own call: "
                       "not chained")


def ar_alone_owed():
    """The refusal of an ordinary Bash call while the audit is owed says the audit-brief command runs alone. -> (ok, why)."""
    folder = ca_copy("intact", drop_layout=False)
    cfg = ca_config("ar-brief-owed-cfg", None)
    _, why = ca_owed(folder, cfg)
    if why:
        return False, "setup: %s" % why
    decision, reason, crashed = ar_judge(folder, cfg, CA_BASH["command"])
    if crashed:
        return False, "the guard crashed on the ordinary call, so it was not judged: %s" % ca_crash_line(cfg)
    why = ov_want(decision, reason, "deny", AR_RULE)
    if why:
        return False, "the ordinary call while the audit is owed was not refused: %s" % why
    if "in its own call: not chained" not in reason:
        return False, ("the owed refusal does not say the audit-brief command runs alone, in its own call: not chained: %s"
                       % reason[:120])
    return True, "the owed refusal says the audit-brief command runs alone, in its own call: not chained"


LOG_CHECKS = LOG_CHECKS + ((AR_ALONE_OWED_LABEL, ar_alone_owed),)
LOG_FAMILY[AR_ALONE_OWED_LABEL] = FAMILY


# The installed layouts, so the remedy is judged as a session meets it after hooks/stale_install.py reinstalled the
# hooks between the refusal and the rerun (install.sh, "cloud: one generation per run" and land_guard_set_open):
#   generations  installs/<id>/ holds real files; .cs-current names one; <config>/hooks/<file> links through it.
#   copies       a computer with no symlink right: <config>/hooks/ holds real files, and hooks/guard.d/<id>/ the guard
#                set of this install and of the one before.
#   clone        a computer with symlinks: <config>/hooks/<file> links into a checkout outside the config folder.
AR_HELPER = "swlshiv_precompaction.py"
AR_PLACEHOLDER = '# INSTALL_ID = "uninstalled"'
AR_ID_A, AR_ID_B = "202601010000001", "202601010000002"
AR_TAG = "compaction-audit: audit path: "


def ar_with_id(source, target, install_id):
    """A guard file as install.sh's stage_file lands it: the placeholder line holds the install id."""
    with open(source, encoding="utf-8", newline="") as handle:
        text = handle.read()
    with open(target, "w", encoding="utf-8", newline="") as handle:
        handle.write(text.replace("\n%s" % AR_PLACEHOLDER, '\nINSTALL_ID = "%s"' % install_id))


def ar_land(root, install_id, guard_set=True):
    """hooks/ and lint/ under `root`, from the suite's copy, with the guard set in hooks/guard.d/<id>/."""
    source = ca_copy("intact", drop_layout=False)
    hooks = os.path.join(root, "hooks")
    os.makedirs(hooks, exist_ok=True)
    names = [name for name in os.listdir(os.path.join(source, "hooks"))
             if os.path.isfile(os.path.join(source, "hooks", name))]
    for name in names:
        shutil.copy(os.path.join(source, "hooks", name), os.path.join(hooks, name))
    if not os.path.isdir(os.path.join(root, "lint")):
        shutil.copytree(os.path.join(source, "lint"), os.path.join(root, "lint"),
                        ignore=shutil.ignore_patterns("__pycache__"))
    if not guard_set:
        return
    with open(os.path.join(REPO, "hooks", "guard-set.txt"), encoding="utf-8") as handle:
        listed = {line.split("#")[0].strip() for line in handle}
    numbered = [name for name in names if name in ("guard.py", "launch_guard.py")
               or (name.startswith("guard_") and name.endswith(".py"))]
    for name in numbered:
        ar_with_id(os.path.join(source, "hooks", name), os.path.join(hooks, name), install_id)
    own = os.path.join(hooks, "guard.d", install_id)
    os.makedirs(own, exist_ok=True)
    for name in sorted(listed.union(numbered)):
        if name in names:
            shutil.copy(os.path.join(hooks, name), os.path.join(own, name))


def ar_switch(cfg, install_id):
    """A new generation, then .cs-current onto it and a link for each landed name."""
    ar_land(os.path.join(cfg, "installs", install_id), install_id)
    current = os.path.join(cfg, ".cs-current")
    os.symlink(os.path.join("installs", install_id), current + ".cs-new", target_is_directory=True)
    os.replace(current + ".cs-new", current)
    for name in os.listdir(os.path.join(current, "hooks")):
        ar_link(os.path.join(cfg, "hooks", name), os.path.join(current, "hooks", name))
    ar_link(os.path.join(cfg, "lint"), os.path.join(current, "lint"))


def ar_install(layout, cfg, install_id):
    """One install, or a reinstall, of `layout` in `cfg`."""
    if layout == "generations":
        ar_switch(cfg, install_id)
    elif layout == "copies":
        ar_land(cfg, install_id)
    else:
        clone = cfg + "-clone"
        if not os.path.isdir(clone):
            ar_land(clone, install_id, guard_set=False)
        for name in os.listdir(os.path.join(clone, "hooks")):
            ar_link(os.path.join(cfg, "hooks", name), os.path.join(clone, "hooks", name))
        ar_link(os.path.join(cfg, "lint"), os.path.join(clone, "lint"))


def ar_installed(name, layout, home=False):
    """A config folder with `layout` installed once and the audit owed. -> (cfg, home, why). With `home`, the folder is
    <user folder>/.claude and the session has no CLAUDE_CONFIG_DIR."""
    cfg = ca_config("ar-%s%s" % (name, "/.claude" if home else "-cfg"), None)
    user = os.path.dirname(cfg) if home else None
    ar_install(layout, cfg, AR_ID_A)
    _, why = ca_owed(cfg, cfg, user)   # the config folder holds hooks/, so it is the folder the hooks start from
    return cfg, user, why


def ar_at(cfg, *parts):
    """The remedy's words naming the helper under `parts` of `cfg`, for this session's handoff."""
    return 'python3 "%s" --audit-brief --handoff "%s"' % (
        os.path.join(cfg, *parts + (AR_HELPER,)), os.path.join(cfg, "handoffs", CA_SID + ".md"))


def ar_want(cfg, command, want, what, home=None):
    """'' when the config folder's own guard judges `command` as `want`, else why, naming `what`."""
    decision, reason, crashed = ar_judge(cfg, cfg, command, home=home)
    if crashed:
        return "%s: the guard crashed, so the call was not judged: %s" % (what, ca_crash_line(cfg))
    why = ov_want(decision, reason, want, AR_RULE)
    return "%s: want %s: %s" % (what, want, why) if why else ""


def ar_stable_why(cfg, command):
    """'' when the printed script is <config>/hooks/swlshiv_precompaction.py. The folder is compared by real path and the
    file is not, since in an installed layout the file is itself a link."""
    script = ar_words(command)[1]
    named = os.path.basename(script) == AR_HELPER
    if named and os.path.realpath(os.path.dirname(script)) == os.path.realpath(os.path.join(cfg, "hooks")):
        return ""
    return "the printed command does not name the installed top-level file under <config>/hooks: %s" % script


def ar_reinstall_check(layout):
    """The command printed before a reinstall is allowed after it, and runs."""
    cfg, _, why = ar_installed("rerun-%s" % layout, layout)
    if why:
        return False, why
    command, why = ar_remedy(cfg, cfg)
    if why:
        return False, why
    ar_install(layout, cfg, AR_ID_B)
    if not os.path.isfile(ar_words(command)[1]):
        return False, "setup: the reinstall removed the printed file"
    why = ar_want(cfg, command, "allow", "the command printed before the reinstall")
    if why:
        return False, why
    run = subprocess.run([sys.executable] + ar_words(command)[1:], input="", capture_output=True, text=True,
                         env=ca_env(cfg), timeout=120)
    if run.returncode != 0 or "Audit:" not in run.stdout:
        return False, "the allowed command did not print the brief: rc=%d %s" % (run.returncode, run.stderr[-200:])
    return True, "the command printed before the reinstall is allowed and prints the brief"


def ar_stable_check(layout, home):
    """The refusal prints the installed top-level file, and the guard allows that command."""
    cfg, user, why = ar_installed("stable-%s%s" % (layout, "-home" if home else ""), layout, home)
    if why:
        return False, why
    command, why = ar_remedy(cfg, cfg, user)
    if why:
        return False, why
    why = ar_stable_why(cfg, command) or ar_want(cfg, command, "allow", "the printed command", user)
    return (False, why) if why else (True, "the refusal prints <config>/hooks/%s, and it is allowed" % AR_HELPER)


def ar_fallback_check(layout):
    """With no top-level file, the refusal prints today's path: the guard set's copy, which exists and is allowed."""
    cfg, _, why = ar_installed("fallback-%s" % layout, layout)
    if why:
        return False, why
    os.remove(os.path.join(cfg, "hooks", AR_HELPER))
    command, why = ar_remedy(cfg, cfg)
    if why:
        return False, why
    script = ar_words(command)[1]
    if not os.path.isfile(script):
        return False, "with no top-level file, the printed script does not exist: %s" % script
    if os.path.basename(os.path.dirname(script)) != AR_ID_A:
        return False, "with no top-level file, the printed script is not the guard set's copy: %s" % script
    why = ar_want(cfg, command, "allow", "the printed command")
    return (False, why) if why else (True, "with no top-level file, the guard set's copy is printed and allowed")


def ar_stop_check(layout):
    """The Stop block's remedy, with no reinstall, is allowed by the guard."""
    cfg, _, why = ar_installed("stop-%s" % layout, layout)
    if why:
        return False, why
    run = ca_hook(cfg, "--stop", {"session_id": CA_SID, "hook_event_name": "Stop"}, cfg)
    try:
        block = json.loads(run.stdout)
    except ValueError:
        return False, "setup: the Stop hook printed no block: rc=%d %s" % (run.returncode, run.stderr[-200:])
    command, why = ar_printed(block.get("reason", ""))
    if why:
        return False, why
    why = ar_want(cfg, command, "allow", "the command the Stop block printed")
    return (False, why) if why else (True, "the command the Stop block printed is allowed")


def ar_earlier_check(layout, parts):
    """A command that names the helper in an earlier install's own folder is allowed while that file exists."""
    cfg, _, why = ar_installed("earlier-%s-%d" % (layout, len(parts)), layout)
    if why:
        return False, why
    ar_install(layout, cfg, AR_ID_B)
    if not os.path.isfile(os.path.join(cfg, *parts + (AR_HELPER,))):
        return False, "setup: the earlier install's file is not on disk"
    why = ar_want(cfg, ar_at(cfg, *parts), "allow", "the earlier install's command")
    return (False, why) if why else (True, "the earlier install's command is allowed while its file exists")


AR_EARLIER = ("installs", AR_ID_A, "hooks")
AR_EARLIER_SET = AR_EARLIER + ("guard.d", AR_ID_A)


def ar_two_installs(name, layout):
    """`layout` installed, then reinstalled, with the audit owed. The control is the live guard set's own command, so a
    refusal in the same folder is not the guard refusing everything. -> (cfg, why)."""
    cfg, _, why = ar_installed(name, layout)
    if why:
        return cfg, why
    ar_install(layout, cfg, AR_ID_B)
    live = (("installs", AR_ID_B) if layout == "generations" else ()) + ("hooks", "guard.d", AR_ID_B)
    return cfg, ar_want(cfg, ar_at(cfg, *live), "allow", "control, the live guard set's command")


def ar_refused_all(cfg, variants):
    """Every (what, command) is refused by compaction-audit. -> (ok, why), the first that is not."""
    for what, command in variants:
        why = ar_want(cfg, command, "deny", what)
        if why:
            return False, why
    return True, "refused: %s" % ", ".join(what for what, _ in variants)


def ar_words_check(layout):
    """Another session, extra argv and a shell operator, on the top-level path and on an earlier install's path."""
    cfg, why = ar_two_installs("words-%s" % layout, layout)
    if why:
        return False, why
    other = os.path.join(cfg, "handoffs", OTHER_SESSION + ".md")
    write(other, CA_HANDOFF)
    earlier = AR_EARLIER_SET if layout == "generations" else ("hooks", "guard.d", AR_ID_A)
    variants = []
    for where, parts in (("top-level", ("hooks",)), ("earlier install", earlier)):
        command = ar_at(cfg, *parts)
        variants += [
            ("another session's handoff, %s" % where,
             command.replace(os.path.join(cfg, "handoffs", CA_SID + ".md"), other)),
            ("an extra argument, %s" % where, command + " --session-end"),
            ("a chained command, %s" % where, command + "; echo done"),
            ("a command substitution, %s" % where, command + " $(echo x)"),
        ]
    return ar_refused_all(cfg, variants)


def ar_places_check(layout):
    """A real file of the helper's name outside the config folder's own install folders, and another script inside one."""
    cfg, why = ar_two_installs("places-%s" % layout, layout)
    if why:
        return False, why
    foreign = ca_config("ar-places-%s-foreign-cfg" % layout, None)
    ar_install(layout, foreign, AR_ID_A)
    source = os.path.join(cfg, "hooks", AR_HELPER)
    for parts in (("backups", "hooks"), ("state", "hooks", "guard.d", AR_ID_A)):
        os.makedirs(os.path.join(cfg, *parts), exist_ok=True)
        shutil.copy(source, os.path.join(cfg, *parts))
    handoff = os.path.join(cfg, "handoffs", CA_SID + ".md")
    outside = 'python3 "%s" --audit-brief --handoff "' + handoff + '"'
    variants = [
        ("another config folder's top-level file", outside % os.path.join(foreign, "hooks", AR_HELPER)),
        ("a hooks folder under backups/", ar_at(cfg, "backups", "hooks")),
        ("a guard.d folder under state/", ar_at(cfg, "state", "hooks", "guard.d", AR_ID_A)),
    ]
    earlier = ("hooks", "guard.d", AR_ID_A)
    if layout == "generations":
        variants.append(("another config folder's earlier install",
                         outside % os.path.join(foreign, *AR_EARLIER_SET + (AR_HELPER,))))
        earlier = AR_EARLIER_SET
    other = os.path.join(cfg, *earlier + ("reread_check.py",))
    if not os.path.isfile(other):
        return False, "setup: the earlier install holds no other script"
    variants.append(("another script of an earlier install", ar_at(cfg, *earlier).replace(AR_HELPER, "reread_check.py")))
    return ar_refused_all(cfg, variants)


def ar_links_check():
    """A symlink in an install folder that leads outside the config folder, or to a folder of it that is no install."""
    cfg, why = ar_two_installs("links-out", "generations")
    if why:
        return False, why
    elsewhere = os.path.join(ROOT, "ar-outside", "install")
    state = os.path.join(cfg, "state", "planted")
    for folder in (os.path.join(elsewhere, "hooks"), state):
        write(os.path.join(folder, AR_HELPER), "# not the audit helper\n")
    variants = []
    for number, (what, parts, target) in enumerate((
            ("a file link out of an earlier install", AR_EARLIER, os.path.join(elsewhere, "hooks", AR_HELPER)),
            ("a file link out of an earlier guard set", AR_EARLIER_SET, os.path.join(state, AR_HELPER)),
            ("an install folder that links outside", ("installs", "202601010000009", "hooks"), None),
            ("a guard set folder that links into state/", ("installs", AR_ID_A, "hooks", "guard.d", "planted"), None))):
        if number < 2:
            path = os.path.join(cfg, *parts + (AR_HELPER,))
            os.remove(path)
            os.symlink(target, path)
        elif number == 2:
            ar_link(os.path.join(cfg, *parts[:2]), elsewhere)
        else:
            ar_link(os.path.join(cfg, *parts), state)
        if not os.path.isfile(os.path.join(cfg, *parts + (AR_HELPER,))):
            return False, "setup: %s leads to no file" % what
        variants.append((what, ar_at(cfg, *parts)))
    return ar_refused_all(cfg, variants)


def ar_gone_check(layout):
    """An earlier install's command is refused once its file is gone."""
    cfg, why = ar_two_installs("gone-%s" % layout, layout)
    if why:
        return False, why
    parts = AR_EARLIER_SET if layout == "generations" else ("hooks", "guard.d", AR_ID_A)
    path = os.path.join(cfg, *parts + (AR_HELPER,))
    if not os.path.isfile(path):
        return False, "setup: the earlier install's file was not there to remove"
    os.remove(path)
    return ar_refused_all(cfg, [("an earlier install whose file is gone", ar_at(cfg, *parts))])


def ar_case(label, check, *args):
    return AR_TAG + label, (lambda: check(*args))


# Every computer can run the copies layout. The other two need a symlink, probed by s00442 as LINKS_MADE. The generations
# layout is what a cloud install builds, and a cloud session is Linux: Windows never has it, and refuses the rename over a
# directory link that ar_switch makes.
AR_PATH_CHECKS = (
    ar_case("copies: the command printed before a reinstall is allowed after it", ar_reinstall_check, "copies"),
    ar_case("copies: the refusal prints the top-level file", ar_stable_check, "copies", False),
    ar_case("copies: with no CLAUDE_CONFIG_DIR, the refusal prints the file under ~/.claude",
            ar_stable_check, "copies", True),
    ar_case("copies: an earlier guard set's command is allowed while its file exists",
            ar_earlier_check, "copies", ("hooks", "guard.d", AR_ID_A)),
    ar_case("copies: the Stop block's command is allowed", ar_stop_check, "copies"),
    ar_case("control, copies: with no top-level file, today's path is printed", ar_fallback_check, "copies"),
    ar_case("control, copies: another session, more argv or a shell operator stays refused", ar_words_check, "copies"),
    ar_case("control, copies: a path outside the install folders or another script stays refused",
            ar_places_check, "copies"),
    ar_case("control, copies: an earlier install whose file is gone stays refused", ar_gone_check, "copies"),
)
AR_PATH_CLONE_CHECKS = (
    ar_case("clone: the refusal prints the top-level file, a link out of the config folder",
            ar_stable_check, "clone", False),
)
AR_PATH_GENERATION_CHECKS = (
    ar_case("generations: the command printed before a reinstall is allowed after it",
            ar_reinstall_check, "generations"),
    ar_case("generations: the refusal prints the top-level file", ar_stable_check, "generations", False),
    ar_case("generations: an earlier install's top-level command is allowed while its file exists",
            ar_earlier_check, "generations", AR_EARLIER),
    ar_case("generations: an earlier install's guard set command is allowed while its file exists",
            ar_earlier_check, "generations", AR_EARLIER_SET),
    ar_case("generations: the Stop block's command is allowed", ar_stop_check, "generations"),
    ar_case("control, generations: with no top-level file, today's path is printed", ar_fallback_check, "generations"),
    ar_case("control, generations: another session, more argv or a shell operator stays refused",
            ar_words_check, "generations"),
    ar_case("control, generations: a path outside the install folders or another script stays refused",
            ar_places_check, "generations"),
    ar_case("control, generations: a symlink that leads out of an install folder stays refused", ar_links_check),
    ar_case("control, generations: an earlier install whose file is gone stays refused", ar_gone_check, "generations"),
)
NO_GENERATIONS_FOR_AR = "Windows never has the generations layout: only a cloud install builds it, and a cloud session is Linux"
if LINKS_MADE:
    AR_PATH_CHECKS += AR_PATH_CLONE_CHECKS
else:
    for _label, _check in AR_PATH_CLONE_CHECKS:
        skip_case(_label, NO_LINK_FOR_AR)
if LINKS_MADE and os.name != "nt":
    AR_PATH_CHECKS += AR_PATH_GENERATION_CHECKS
else:
    for _label, _check in AR_PATH_GENERATION_CHECKS:
        skip_case(_label, NO_GENERATIONS_FOR_AR if os.name == "nt" else NO_LINK_FOR_AR)

LOG_CHECKS = LOG_CHECKS + AR_PATH_CHECKS
for _label, _check in AR_PATH_CHECKS:
    LOG_FAMILY[_label] = FAMILY
