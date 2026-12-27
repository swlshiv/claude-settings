# section 43893
# The handoff-lost-ask rule (decision precompact-handoff). A write to a session handoff that removes a line makes one model
# call, which gives each removed line a verdict: kept, done or lost. A lost line refuses the write. The refusal names the
# line by its number, prints the override line from override.offer, and carries no model words. A model that fails or
# skips a line allows the write (wave2 cases: test_handoff_wave2.py).
#
# The model is the stub `claude` (testing/fake_claude.py). decide() puts it first on PATH for every handoff payload, so no
# case here makes a real model call. A case sets the stub's verdict for the line it removes by a phrase in that line. The
# stub answers each numbered line of its prompt, so the refusal's number is read from the prompt the stub was sent, never
# assumed to be 1.
#
# Cases: a lost line is refused on each write shape (Write, Edit, MultiEdit, a Bash `>` write, an agent's Write, a Bash
# `rm` of the handoff, a Bash `mv` of it away, an `unlink`, a glob `rm`), with a kept control beside each; a rewrite that
# keeps every ask after a `rm` is allowed, and one that drops an ask is refused; a `rm` written as text (in quotes, after a
# comment mark, in a heredoc body) is no removal; a move of a file no handoff names is free; a done line passes; a
# full-size handoff reaches the model whole, with every removed line; an owner override lifts one refusal and stores its
# cut, and a refused write stores none; the rule id is never granted in service; the judge prompt names the pointer forms
# that exempt a removal (a line filed in a named home, or replaced by a pointer).
import fake_claude  # noqa: E402  the one stub claude (testing/fake_claude.py)

FAMILY = "handoff-lost-ask"
LL_RULE = "handoff-lost-ask"
LL_SID = "7c1e4b20-0000-4000-8000-0000000a5c01"   # the session that writes
LL_AGENT = "a0f1e2d3c4b5a6978"                    # an agent's id on the payload, in the shape AGENT_ID accepts
LL_PHRASE = "the owner asked for the two-column layout"
LL_KEEP = "- `lane:keep-me` stays in the handoff"
LL_ASK = "- `lane:two-column` (approved 09:00 CST): " + LL_PHRASE
LL_OTHER = "- `lane:second-cut` (approved 10:00 CST): retired by the owner"
LL_OTHER_PHRASE = "retired by the owner"
LL_TAIL = "- `lane:tail-line` (approved 11:00 CST): the last line of the handoff"
LL_PLANTED = "PLANTED-WORDS"   # the stub's reply carries it as a field: the refusal must not repeat it
LL_SHAPES_ORDER = ("a Write", "an Edit", "a MultiEdit", "a Bash `>` write", "an agent's Write", "a Bash `rm`",
                   "a Bash `mv` away", "an `unlink`", "a glob `rm`")
# The pointer forms that exempt a removal: a line whose item is filed in a named home, or replaced by a pointer.
LL_POINTER_FORMS = ("page:N", "#N", "step:", "fb-")


def ll_stub():
    """The stub's folder: the one decide() puts on PATH for a handoff payload."""
    return os.path.join(ROOT, "fake-claude")


def ll_set(verdicts=None, skip=(), extra=None):
    """Clear the stub's calls and set its answer: a fresh count, and the verdicts a case names."""
    fake_claude.reset(ll_stub())
    fake_claude.configure(ll_stub(), verdicts=verdicts, skip=skip, extra=extra)


def ll_text(lines):
    """The six-section handoff (hs_text) with `lines` under Work in flight."""
    body = HS_BODIES["Work in flight"]
    return hs_text().replace(body, body + "".join(line + "\n" for line in lines), 1)


def ll_config(name, lines):
    """A config folder of its own: the prompt installed, and the session's handoff on disk holding `lines`."""
    config = os.path.join(ROOT, "ll-cfg", name)
    hs_install(config, hs_prompt_text())
    write(hs_handoff(config, LL_SID), ll_text(lines))
    return config


def ll_handoff(config):
    return hs_handoff(config, LL_SID)


def ll_call(config, tool, tool_input, agent_id=None):
    """The guard's answer to one call in `config`, at the override clock (ov_clock(0)), so an owner's grant made with
    ov_type reads as made in time."""
    case = hs_case(config, tool, tool_input, session=LL_SID)
    case["agent_id"] = agent_id
    case["env"] = {"LOCAL_TIME_NOW": ov_clock(0)}
    return decide(case)


def ll_line_number(prompt):
    """The number the prompt gives the line that holds LL_PHRASE, or None. The number is read as the stub reads it."""
    for line in prompt.splitlines():
        if LL_PHRASE in line and fake_claude.line_number(line) is not None:
            return fake_claude.line_number(line)
    return None


def ll_removal(config, shape):
    """The tool and input of one write that removes LL_ASK from the handoff on disk, in the write shape `shape`, and the
    agent id it carries (None for the session's own call)."""
    path = ll_handoff(config)
    if shape == "a Write":
        return "Write", {"file_path": path, "content": ll_text([LL_KEEP])}, None
    if shape == "an Edit":
        return "Edit", {"file_path": path, "old_string": LL_ASK + "\n", "new_string": "", "replace_all": False}, None
    if shape == "a MultiEdit":
        return "MultiEdit", {"file_path": path, "edits": [{"old_string": LL_ASK + "\n", "new_string": ""}]}, None
    if shape == "a Bash `>` write":
        return "Bash", {"command": "cat > '%s' <<'EOF'\n%sEOF\n" % (path, ll_text([LL_KEEP]))}, None
    if shape == "a Bash `rm`":
        return "Bash", {"command": "rm -f '%s'" % path}, None
    if shape == "a Bash `mv` away":
        return "Bash", {"command": "mv '%s' '%s'" % (path, os.path.join(ROOT, "ll-moved", "handoff.md"))}, None
    if shape == "an `unlink`":
        return "Bash", {"command": "unlink '%s'" % path}, None
    if shape == "a glob `rm`":   # the session's own handoff, named by a glob of its id's first eight characters
        return "Bash", {"command": 'rm -f "%s"/%s*.md' % (os.path.dirname(path), LL_SID[:8])}, None
    return "Write", {"file_path": path, "content": ll_text([LL_KEEP])}, LL_AGENT


def ll_shape_check(shape):
    """The same removal of a line the model reads as kept passes; read as lost, it is refused once, naming the line's
    number and the override line, and the refusal repeats neither the line nor the model's words."""
    def check():
        index = LL_SHAPES_ORDER.index(shape)
        # The control first: a kept line passes on every code, so the lost-ask assert below is the one that fails.
        kept_config = ll_config("shape-%d-kept" % index, [LL_KEEP, LL_ASK])
        tool, tool_input, agent_id = ll_removal(kept_config, shape)
        ll_set(verdicts={LL_PHRASE: "kept"})
        kept = ll_call(kept_config, tool, tool_input, agent_id)
        if kept[0] != "allow":
            return False, "%s: with the line read as kept, got %s (%s), want allowed" % (shape, kept[0], kept[1][:80])
        config = ll_config("shape-%d" % index, [LL_KEEP, LL_ASK])
        tool, tool_input, agent_id = ll_removal(config, shape)
        ll_set(verdicts={LL_PHRASE: "lost"}, extra={"why": LL_PLANTED})
        got = ll_call(config, tool, tool_input, agent_id)
        prompts = fake_claude.prompts(ll_stub())
        if len(prompts) != 1:
            return False, "%s: the model was called %d times, want 1" % (shape, len(prompts))
        if got[0] != "deny" or LL_RULE not in got[1]:
            return False, "%s: got %s (%s), want a refusal by %s" % (shape, got[0], got[1][:80], LL_RULE)
        number = ll_line_number(prompts[0])
        if number is None or not re.search(r"\b%d\b" % number, got[1]):
            return False, "%s: the refusal does not name the lost line's number %r: %s" % (shape, number, got[1][:120])
        if LL_PHRASE in got[1] or LL_PLANTED in got[1]:
            return False, "%s: the refusal repeats the line or the model's words" % shape
        import override as ll_override
        offer = ll_override.offer(LL_RULE).strip()
        if not got[1].rstrip().endswith(offer):
            return False, "%s: the refusal does not end with the override line %r" % (shape, offer)
        return True, "%s: a kept line passes, and a lost line is refused once, naming its number and the override line" % shape
    return check


def ll_done_check():
    """A removed line the model marks done passes, and the model is called once for it."""
    config = ll_config("done", [LL_KEEP, LL_ASK])
    tool, tool_input, agent_id = ll_removal(config, "a Write")
    ll_set(verdicts={LL_PHRASE: "done"})
    got = ll_call(config, tool, tool_input, agent_id)
    calls = fake_claude.count(ll_stub())
    if calls != 1:
        return False, "the model was called %d times for a removing write, want 1" % calls
    if got[0] != "allow":
        return False, "a line marked done got %s (%s), want allowed" % (got[0], got[1][:80])
    return True, "a line the model marks done passes, after one model call"


def ll_full_size_check():
    """At the size limit the model still gets the whole new handoff and every removed line: no line cap, no text cap."""
    import reread_check
    limit = reread_check.HANDOFF_MAX_TOKENS
    base = len(ll_text([LL_KEEP, LL_ASK, LL_OTHER, LL_TAIL]).encode("utf-8"))
    filler_words = max(0, (int(limit * 3.5 * 0.9) - base) // len("padding words "))
    filler = "- `lane:filler-line` " + "padding words " * filler_words
    config = ll_config("full", [LL_KEEP, filler, LL_ASK, LL_OTHER, LL_TAIL])
    path = ll_handoff(config)
    ll_set(verdicts={LL_PHRASE: "lost"})
    got = ll_call(config, "Write", {"file_path": path, "content": ll_text([LL_KEEP, filler, LL_TAIL])})
    prompts = fake_claude.prompts(ll_stub())
    if len(prompts) != 1:
        return False, "the model was called %d times, want 1" % len(prompts)
    missing = [name for name, text in (("the removed ask", LL_PHRASE), ("the second removed line", LL_OTHER_PHRASE),
                                       ("the new text's last line", LL_TAIL), ("the new text's filler", filler))
               if text not in prompts[0]]
    if missing:
        return False, "the prompt lacks %s" % ", ".join(missing)
    if got[0] != "deny" or LL_RULE not in got[1]:
        return False, "the lost ask in a full-size handoff got %s (%s), want a refusal" % (got[0], got[1][:80])
    return True, "at full size the model is sent every removed line and the whole new text, and the lost ask is refused"


def ll_cut_rows(config):
    """The rows of the session's cut file under `config`, read as the next compaction reads them (read_cuts). [] when
    there is none."""
    import swlshiv_precompaction as ll_swl
    with hu_config(config):
        found = ll_swl.read_cuts(LL_SID)
    return found[0] if found else []


def ll_override_check():
    """An owner's one-act override lifts one lost-ask refusal, and the next lost write is refused again. The lifted write
    stores its cut, and the refused one before it stores none."""
    config = ll_config("override", [LL_KEEP, LL_ASK])
    tool, tool_input, agent_id = ll_removal(config, "a Write")
    ll_set(verdicts={LL_PHRASE: "lost"})
    # One refused write before any grant: the override must have something to lift.
    before = ll_call(config, tool, tool_input, agent_id)
    problem = ov_want(before[0], before[1], "deny", LL_RULE)
    if problem:
        return False, "the lost write before the override: %s" % problem
    # A refused write stores no cut: the cut is kept only for a write that lands (the control for the lifted write below).
    if any(LL_PHRASE in " ".join(row) for row in ll_cut_rows(config)):
        return False, "the refused lost write stored a cut of the removed ask, want none"
    # The plain word, as the other override checks type it. The scoped form `override handoff-lost-ask` finds its refusal
    # row by the log's stamp, which guard_core.log_line writes from the real clock, while the grant reads the synthetic one.
    note = ov_type(config, LL_SID, "override")
    if note:
        return False, "the owner's override did not grant: %s" % note
    first = ll_call(config, tool, tool_input, agent_id)
    problem = ov_want(first[0], first[1], "allow", LL_RULE)
    if problem:
        return False, "the first lost write after the override: %s" % problem
    # The lifted write lands, so its cut is stored: the next compaction reports the removed ask.
    if not any(LL_PHRASE in " ".join(row) for row in ll_cut_rows(config)):
        return False, "the lifted lost write stored no cut of the removed ask in the session's cut file"
    second = ll_call(config, tool, tool_input, agent_id)
    problem = ov_want(second[0], second[1], "deny", LL_RULE)
    if problem:
        return False, "the second lost write after the override: %s" % problem
    return True, "an owner's override lifts the first lost-ask refusal, and the second is refused"


def ll_pointer_check():
    """The judge prompt names the pointer forms that exempt a removal: a line filed in a named home, or replaced by a
    pointer. The prompt is the only place that exemption lives, so the check reads what the model was sent."""
    config = ll_config("pointer", [LL_KEEP, LL_ASK])
    tool, tool_input, agent_id = ll_removal(config, "a Write")
    ll_set(verdicts={LL_PHRASE: "done"})
    ll_call(config, tool, tool_input, agent_id)
    prompts = fake_claude.prompts(ll_stub())
    if len(prompts) != 1:
        return False, "the model was called %d times, want 1" % len(prompts)
    missing = [form for form in LL_POINTER_FORMS if form not in prompts[0]]
    if "pointer" not in prompts[0].lower():
        missing.append("the word pointer")
    if missing:
        return False, "the judge prompt does not name %s" % ", ".join(missing)
    return True, "the judge prompt names the pointer forms page:N, #N, step: and fb- that exempt a removal"


def ll_other_move_check():
    """A move of a file that no handoff names stays free: the move is allowed and the model is not called. The command
    names the handoffs folder, so the handoff judge reads it, and the file is not the session's own handoff."""
    config = ll_config("other-move", [LL_KEEP, LL_ASK])
    source = os.path.join(config, "handoffs", "notes.txt")
    write(source, "scratch notes, no handoff\n")
    dest = os.path.join(ROOT, "ll-moved", "notes.txt")
    ll_set(verdicts={LL_PHRASE: "lost"})
    got = ll_call(config, "Bash", {"command": "mv '%s' '%s'" % (source, dest)})
    calls = fake_claude.count(ll_stub())
    if calls != 0:
        return False, "the model was called %d times for a move of a file no handoff names, want 0" % calls
    if got[0] != "allow":
        return False, "a move of a file no handoff names got %s (%s), want allowed" % (got[0], got[1][:80])
    return True, "a move of a file no handoff names is allowed, and the model is not called"


def ll_loop_move_check():
    """A looped move of handoffs out of the folder judges no handoff file by the model: the loop is read for what a
    command writes, and a command costs at most one model call."""
    second = "4b9d0f13-0000-4000-8000-0000000a5c02"
    config = ll_config("loop-move", [LL_KEEP, LL_ASK])
    write(hs_handoff(config, second), ll_text([LL_KEEP, LL_ASK]))
    folder = os.path.dirname(ll_handoff(config))
    ll_set(verdicts={LL_PHRASE: "lost"})
    got = ll_call(config, "Bash", {"command": "for i in %s %s; do mv %s/$i.md %s/$i.md; done"
                                   % (LL_SID, second, slash(folder), slash(os.path.join(ROOT, "ll-moved")))})
    calls = fake_claude.count(ll_stub())
    if calls != 0:
        return False, "the model was called %d times for a looped move out of the folder, want 0" % calls
    if got[0] != "allow":
        return False, "a looped move out of the folder got %s (%s), want allowed" % (got[0], got[1][:80])
    return True, "a looped move out of the folder is allowed, and the model is not called"


def ll_log_lines(config):
    """The rows of `config`'s guard.log, one string each; none when the log is missing."""
    try:
        with open(os.path.join(config, "guard.log"), encoding="utf-8", errors="replace") as handle:
            return [line.rstrip("\n") for line in handle if line.strip()]
    except OSError:
        return []


def ll_rule_of(line):
    """The rule field of a guard.log row: time, tool, decision, rule, matched, then the session."""
    fields = line.split("\t")
    return fields[3] if len(fields) > 3 else ""


def ll_budget_check():
    """The judge that reads a removal is granted the app's command-hook-timeout row less one full hang stop
    (cost_probe.judge_room). The clock is frozen at the hook's start, so no time is spent."""
    import time as ll_time
    import cost_probe as ll_probe
    import decision_watch as ll_judge
    import guard_merge as ll_merge
    config = os.path.join(ROOT, "ll-cfg", "budget")
    before, after = ll_text([LL_KEEP, LL_ASK]), ll_text([LL_KEEP])
    granted = []

    def ll_record(prompt, *args, **kwargs):
        granted.append(kwargs.get("timeout"))
        return None, "stub"

    saved = ll_time.monotonic, ll_merge.HOOK_START, ll_judge.invoke_model
    ll_time.monotonic, ll_merge.HOOK_START, ll_judge.invoke_model = (lambda: 1000.0), 1000.0, ll_record
    try:
        ll_lost_lines_here(config, before, after)
    finally:
        ll_time.monotonic, ll_merge.HOOK_START, ll_judge.invoke_model = saved
    if len(granted) != 1:
        return False, "the model was called %d times for a removing write, want 1" % len(granted)
    if granted[0] != ll_probe.judge_room():
        return False, "the judge was granted %s s, want the app's limit less one hang stop, %s s" % (
            granted[0], ll_probe.judge_room())
    return True, "the judge is granted %s s: the app's limit less one hang stop" % granted[0]


def ll_noted_rows(config):
    """The guard.log rows of `config` that are noted rows for handoff-lost-ask."""
    return [line for line in ll_log_lines(config) if ll_rule_of(line) == LL_RULE and line.split("\t")[2:3] == ["noted"]]


def ll_lost_lines_here(config, before, after):
    """handoff_lost_lines of one Write, in this process, with CLAUDE_CONFIG_DIR at `config`, where guard.log is written.
    Returns (lost, stderr text). The variable is restored on the way out."""
    import contextlib
    import io
    import guard_handoff as ll_guard
    saved = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = config
    out = io.StringIO()
    try:
        with contextlib.redirect_stderr(out):
            lost = ll_guard.handoff_lost_lines("Write", before, after, LL_SID)
    finally:
        if saved is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = saved
    return lost, out.getvalue()


def ll_no_time_check():
    """With no time left in the hook, a removing write is not judged: it is let through, and guard.log gets one noted row for
    handoff-lost-ask. The no-time path writes stderr only today, so the row is the proof that the path was taken."""
    import limits as ll_limits
    import swlshiv_precompaction as ll_swl
    config = os.path.join(ROOT, "ll-cfg", "no-time")
    before, after = ll_text([LL_KEEP, LL_ASK]), ll_text([LL_KEEP])
    if not ll_swl.removed_numbered(before, after):   # scope: the write removes a line, so the rule reaches its budget
        return False, "the test write removes no line, so the no-time path is not reached"
    real = ll_limits.seconds_left
    ll_limits.seconds_left = lambda budget, started, now=None: 0.0   # the hook's time is spent
    try:
        lost, _stderr = ll_lost_lines_here(config, before, after)
    finally:
        ll_limits.seconds_left = real
    if lost:
        return False, "with no time left the removing write had lines %s judged lost, want none judged" % lost
    rows = ll_noted_rows(config)
    if len(rows) != 1:
        return False, "guard.log has %d noted rows for handoff-lost-ask, want 1" % len(rows)
    return True, "with no time left a removing write is let through, and guard.log gets one noted row"


def ll_raises_check():
    """A judge call that raises is let through, and guard.log gets one noted row for handoff-lost-ask. The raise reaches the
    outer except, which writes stderr only today."""
    import decision_watch as ll_judge
    config = os.path.join(ROOT, "ll-cfg", "raises")
    before, after = ll_text([LL_KEEP, LL_ASK]), ll_text([LL_KEEP])
    reached = []
    real = ll_judge.invoke_model

    def raising(prompt, *args, **kwargs):
        reached.append(prompt)   # scope: the call was made
        raise RuntimeError("probe: the judge call failed")

    ll_judge.invoke_model = raising
    try:
        lost, _stderr = ll_lost_lines_here(config, before, after)
    finally:
        ll_judge.invoke_model = real
    if len(reached) != 1:
        return False, "the judge was called %d times, want 1" % len(reached)
    if lost:
        return False, "a judge call that raised had lines %s judged lost, want none" % lost
    rows = ll_noted_rows(config)
    if len(rows) != 1:
        return False, "guard.log has %d noted rows for handoff-lost-ask after the raise, want 1" % len(rows)
    return True, "a judge call that raises is let through, and guard.log gets one noted row"


def ll_quiet_check():
    """A removal the model reads as kept is judged and let through, and guard.log gets no noted row for handoff-lost-ask. The
    row marks a call that could not be judged, not each call that was."""
    config = ll_config("quiet", [LL_KEEP, LL_ASK])
    tool, tool_input, agent_id = ll_removal(config, "a Write")
    ll_set(verdicts={LL_PHRASE: "kept"})
    got = ll_call(config, tool, tool_input, agent_id)
    calls = fake_claude.count(ll_stub())
    if calls != 1:   # scope: the removal reached the judge
        return False, "the model was called %d times for a removing write, want 1" % calls
    if got[0] != "allow":
        return False, "a line the model reads as kept got %s (%s), want allowed" % (got[0], got[1][:80])
    rows = ll_noted_rows(config)
    if rows:
        return False, "guard.log has %d noted rows for handoff-lost-ask on a judged kept line, want none" % len(rows)
    return True, "a removal the model reads as kept is allowed and writes no noted row"


def ll_service_check():
    """The rule id is never granted in service: override.py refuses the name with its own reason."""
    import override as ll_override_module
    got = ll_override_module._service_refusal(LL_RULE)
    return got == "it never goes in service", "the in service refusal of %s is %r, want 'it never goes in service'" % (LL_RULE, got)


def ll_rewrite_check():
    """A Bash `rm` of the handoff, then a heredoc write of the same path, judges the write alone. Text that keeps every ask
    is allowed with no model call: the removal is undone by the write, so no line is lost. The control is the same pair
    with text that drops the ask: that write is refused."""
    config = ll_config("rewrite-drop", [LL_KEEP, LL_ASK])
    path = ll_handoff(config)
    ll_set(verdicts={LL_PHRASE: "lost"})
    dropped = "rm -f '%s' && cat > '%s' <<'EOF'\n%sEOF\n" % (path, path, ll_text([LL_KEEP]))
    got = ll_call(config, "Bash", {"command": dropped})
    if got[0] != "deny" or LL_RULE not in got[1]:
        return False, "a removal then a rewrite that drops the ask got %s (%s), want a refusal by %s" % (got[0], got[1][:80], LL_RULE)
    config = ll_config("rewrite", [LL_KEEP, LL_ASK])
    path = ll_handoff(config)
    ll_set(verdicts={LL_PHRASE: "lost"})
    kept = "rm -f '%s' && cat > '%s' <<'EOF'\n%sEOF\n" % (path, path, ll_text([LL_KEEP, LL_ASK]))
    got = ll_call(config, "Bash", {"command": kept})
    if got[0] != "allow":
        return False, "a removal then a rewrite that keeps every ask got %s (%s), want allowed" % (got[0], got[1][:80])
    calls = fake_claude.count(ll_stub())
    if calls != 0:
        return False, "the model was called %d times for a rewrite that keeps every line, want 0" % calls
    return True, "a removal then a rewrite that keeps every ask is allowed with no model call; one that drops the ask is refused"


def ll_not_removal(tag, name, command):
    """`command`, a call that names the session's handoff only as text (in quotes, after a comment mark or in a heredoc
    body), is allowed with no model call: no line is removed. The stub reads the ask as lost, so a text read as a
    removal is refused. `tag` names the config folder; `name` names the case in a failure."""
    config = ll_config("not-removal-" + tag, [LL_KEEP, LL_ASK])
    ll_set(verdicts={LL_PHRASE: "lost"})
    got = ll_call(config, "Bash", {"command": command % ll_handoff(config)})
    calls = fake_claude.count(ll_stub())
    if got[0] != "allow":
        return False, "%s got %s (%s), want allowed" % (name, got[0], got[1][:80])
    if calls != 0:
        return False, "%s called the model %d times, want 0" % (name, calls)
    return True, "%s is allowed with no model call" % name


def ll_quoted_check():
    """A `rm` of the handoff inside double quotes is text: an echo of it is allowed."""
    return ll_not_removal("quoted", "a `rm` of the handoff in double quotes", "printf '%%s\\n' \"rm -f '%s'\"")


def ll_comment_check():
    """A `rm` of the handoff after a comment mark is text, and a comment mark inside quotes starts no comment: the `rm`
    after `echo '#' &&` is a removal, so it is refused (the control)."""
    config = ll_config("comment-control", [LL_KEEP, LL_ASK])
    ll_set(verdicts={LL_PHRASE: "lost"})
    got = ll_call(config, "Bash", {"command": "echo '#' && rm -f '%s'" % ll_handoff(config)})
    if got[0] != "deny" or LL_RULE not in got[1]:
        return False, "a removal after a quoted mark got %s (%s), want a refusal by %s" % (got[0], got[1][:80], LL_RULE)
    return ll_not_removal("comment", "a `rm` of the handoff after a comment mark", "true # keep this; rm -f '%s'")


def ll_heredoc_check():
    """A `rm` of the handoff in the body of a heredoc that prints it is text, not a removal."""
    return ll_not_removal("heredoc", "a `rm` of the handoff in a heredoc body", "cat <<'EOF'\nrm -f '%s'\nEOF\n")


LL_CHECKS = [("handoff-lost-ask: %s that removes a lost ask is refused once, and the kept line passes" % _shape,
              ll_shape_check(_shape)) for _shape in LL_SHAPES_ORDER]
LL_CHECKS += [
    ("handoff-lost-ask: a move of a file no handoff names is free, and the model is not called", ll_other_move_check),
    ("handoff-lost-ask: a looped move of handoffs out of the folder calls no model", ll_loop_move_check),
    ("handoff-lost-ask: the judge that reads a removal is granted the app's limit less one hang stop",
     ll_budget_check),
    ("handoff-lost-ask: with no time left in the hook, a removing write is let through and writes one noted guard.log row",
     ll_no_time_check),
    ("handoff-lost-ask: a judge call that raises is let through and writes one noted guard.log row", ll_raises_check),
    ("handoff-lost-ask: a removal the model reads as kept writes no noted guard.log row", ll_quiet_check),
    ("handoff-lost-ask: a removed line the model marks done passes after one model call", ll_done_check),
    ("handoff-lost-ask: at full size the model is sent the whole handoff and every removed line", ll_full_size_check),
    ("handoff-lost-ask: an owner's override lifts one lost-ask refusal, then the next is refused", ll_override_check),
    ("handoff-lost-ask: the judge prompt names the pointer forms that exempt a removal", ll_pointer_check),
    ("handoff-lost-ask: the rule id is never granted in service", ll_service_check),
    ("handoff-lost-ask: a removal then a heredoc rewrite that keeps every ask is allowed with no model call",
     ll_rewrite_check),
    ("handoff-lost-ask: a `rm` of the handoff in double quotes is text, allowed with no model call", ll_quoted_check),
    ("handoff-lost-ask: a `rm` of the handoff after a comment mark is text, and a mark in quotes starts no comment",
     ll_comment_check),
    ("handoff-lost-ask: a `rm` of the handoff in a heredoc body is text, allowed with no model call", ll_heredoc_check),
]
# The join of LOG_CHECKS_EXTRA runs in section 40805, before this section, so these checks join LOG_CHECKS directly.
for _label, _check in LL_CHECKS:
    LOG_FAMILY[_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((_label, _check),)
