import subprocess, sys
def main_text(p):
    return subprocess.run(["git", "show", "MERGE_HEAD:" + p], capture_output=True, check=True).stdout.decode("utf-8")
def sub(text, old, new, path):
    assert text.count(old) == 1, (path, old, text.count(old))
    return text.replace(old, new)
def write(p, t):
    open(p, "w", encoding="utf-8", newline="\n").write(t)

p = "hooks/guard.py"; t = main_text(p)
t = sub(t, """                       deny. An Agent or Task spawn that sets model opus, unless Plan, designer,
                       refuter or an Explore's `Audit:` marker
                       covers it,""", """                       deny. An Agent or Task spawn that sets model opus, unless Plan, designer or
                       refuter covers it,""", p)
write(p, t)

p = "hooks/guard_review_policy.py"; write(p, main_text(p))

p = "hooks/shared_names.py"; t = main_text(p)
t = sub(t, "# A reviewer may run Sonnet, above its Haiku row, when its brief's first non-blank line starts with this marker: the brief is a fix check.\n",
        "# A reviewer brief whose first non-blank line starts with this marker is a fix check, which runs the fix verifier round row.\n", p)
write(p, t)

p = "hooks/guard_agent_spawn.py"; t = main_text(p)
t = sub(t, """    that starts with the marker, or the brief's first line, counts. An Agent or Task call with no model comes here filled (spawn_fill); a call
    left with none runs the reviewer's frontmatter haiku, so""", """    that starts with the marker, or the brief's first line, counts. An Agent or Task call with no model comes here filled (spawn_fill); a call
    left with none runs the reviewer's role row, so""", p)
t = sub(t, """        # A blank model runs the reviewer's role row (its agent file pins haiku), so it is below only a row above haiku.
        if want and ((not model and ROLE_MODEL_RANK.index(want) > 0)
                     or (named is not None and named < ROLE_MODEL_RANK.index(want))):
""", """        # A blank model runs the reviewer's role row, so it is below only a row above that one.
        ran = named
        if want and not model:
            own = (role_model_table(pointer_checkout()) or {}).get(role)
            ran = role_model_rank(own) if own else None
        if want and ran is not None and ran < ROLE_MODEL_RANK.index(want):
""", p)
t = sub(t, "# An Explore may run Sonnet, above its Haiku row, or Opus (opus_spawn_hit), only when its brief's first non-blank line carries\n",
        "# An Explore may run Sonnet, above its Haiku row, only when its brief's first non-blank line carries\n", p)
t = sub(t, """# Opus only: Plan, the designer, the refuter and the Audit: Explore are Opus grants, and none covers Fable.
MODEL_SPAWN_STANDING = (
    ", except Plan, the designer, the refuter and an Explore whose brief's first line carries the "
    "`%s` marker"
)
""", """# Opus only: Plan, the designer and the refuter are Opus grants, and none covers Fable.
MODEL_SPAWN_STANDING = ", except Plan, the designer and the refuter"
""", p)
t = sub(t, '''    text. Only an Opus spawn names the standing grants and the Audit: marker; no standing grant lifts Fable."""
    standing = "" if "fable" in model.lower() else MODEL_SPAWN_STANDING % EXPLORE_AUDIT_MARKER
''', '''    text. Only an Opus spawn names the standing grants; no standing grant lifts Fable."""
    standing = "" if "fable" in model.lower() else MODEL_SPAWN_STANDING
''', p)
t = sub(t, "    is the role Plan, designer or refuter, or an Explore whose brief's first non-blank line carries EXPLORE_AUDIT_MARKER (decision agent-model-cap).\n",
        "    is the role Plan, designer or refuter (decision agent-model-cap).\n", p)
t = sub(t, '''    role, brief = tool_input.get("subagent_type"), tool_input.get("prompt")
    if role in OPUS_STANDING_ROLES:
        return False
    # Only the Explore grant reads the role through role_key, as role_model_check does; the other standing roles
    # stay exact-case, as they were.
    if role_key(role) == role_key(EXPLORE_ROLE) and ("audit", None) in marker_hits(brief):
        return False
    return True''', '''    role, brief = tool_input.get("subagent_type"), tool_input.get("prompt")  # noqa: F841  the builder mutants of this clause read brief
    if role in OPUS_STANDING_ROLES:
        return False
    return True''', p)
write(p, t)

p = "hooks/call_judge.py"; t = main_text(p)
t = sub(t, """an `Audit:` brief, which the guard fills. That is the Explore row of agent-model-cap, a model guard. Every other refusal
is liftable.
""", """an `Audit:` brief, which the guard fills. That is the Explore row of agent-model-cap, a model guard. Every other refusal
is liftable, an `Audit:` Explore on Opus included.
""", p)
t = sub(t, '''"model field, since the spawn hook fills the model and effort (rule agent-model-cap, audit Explore row). Otherwise answer {\\"ok\\": true}. Block only on "
''', '''"model field, since the spawn hook fills the model and effort (rule agent-model-cap, audit Explore row). Also block an "
    "Explore spawn whose brief's first non-blank line carries the `" + EXPLORE_AUDIT_MARKER + "` marker and whose model "
    "field names opus: an audit Explore is sonnet only. Its fix is the same. Otherwise answer {\\"ok\\": true}. Block only on "
''', p)
t = sub(t, '''def filled_audit(args):''', '''def audit_on_opus(args):
    """True for a spawn on Opus whose brief's first non-blank line carries the audit marker. Its callers have checked the role."""
    if "opus" not in str(args.get("model") or "").lower():
        return False
    from guard_agent_spawn import marker_hits  # lazy: it imports guard_core, paid for only by an Explore on Opus
    return ("audit", None) in marker_hits(args.get("prompt"))


def filled_audit(args):''', p)
t = sub(t, '''    """True for the one spawn the model reads: an Explore spawn whose model field names haiku, or is missing with no audit
    marker (filled_audit), for the audit-Explore row of agent-model-cap. A builder, reviewer, test-author or any other
    role, and an Explore on sonnet, opus or any other model, pass with no call. explore_off_model is the wider test
    (neither sonnet nor opus, a filled audit aside) the override veto uses."""''', '''    """True for a spawn the model reads for the audit-Explore row of agent-model-cap: an Explore whose model field names
    haiku, or is missing with no audit marker (filled_audit), or an `Audit:` Explore on Opus. A builder, reviewer,
    test-author or any other role, and any other Explore, pass with no call. explore_off_model is the test the override
    veto uses: neither sonnet nor opus, a filled audit aside."""''', p)
t = sub(t, '''    return not model or "haiku" in model


def explore_off_model''', '''    return not model or "haiku" in model or audit_on_opus(args)


def explore_off_model''', p)
write(p, t)

p = "lint/rule_audit.py"; t = main_text(p)
start = t.index("def _label_wrappers(tree):")
end = t.index("def _log_row_labels(node):")
new = '''def _label_wrappers(tree):
    """{name: prefixes} of module-level defs that pass their own first parameter to a registrar as its label: a section file's
    `def tgt_send(name, ...): add(name, ...)`, prefix `""`. A def that builds the label as `"<prefix>: " + name` has that
    prefix. A def that passes it to another such def, at any depth, has that def's prefixes too. A call to one with a
    literal label registers a case of the prefix and the label, joined.
    A def that registers a fixed label, takes the label and registers nothing, or binds its first parameter anywhere (a normalizing wrapper reads as none: the safe side), is no wrapper."""
    found = {}
    grew = True
    while grew:
        grew = False
        for fn in tree.body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.args.args:
                continue
            first = fn.args.args[0].arg
            if any(isinstance(n, ast.Name) and n.id == first and isinstance(n.ctx, ast.Store) for n in ast.walk(fn)):
                continue
            for n in ast.walk(fn):
                if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args
                        and (n.func.id in CASE_REGISTRARS or n.func.id in found)):
                    continue
                inner = ("",) if n.func.id in CASE_REGISTRARS else tuple(found[n.func.id])
                label = n.args[0]
                if isinstance(label, ast.Name) and label.id == first:
                    prefix = ""
                elif (isinstance(label, ast.BinOp) and isinstance(label.op, ast.Add)
                        and isinstance(label.left, ast.Constant) and isinstance(label.left.value, str)
                        and isinstance(label.right, ast.Name) and label.right.id == first):
                    prefix = label.left.value
                else:
                    continue
                prefixes = found.get(fn.name, set())
                joined = {outer + prefix for outer in inner}
                if not joined <= prefixes:
                    found[fn.name] = prefixes | joined
                    grew = True
    return {name: tuple(sorted(prefixes)) for name, prefixes in found.items()}


'''
t = t[:start] + new + t[end:]
write(p, t)
